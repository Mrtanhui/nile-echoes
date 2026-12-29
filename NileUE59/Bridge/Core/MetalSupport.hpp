#pragma once
#include "Base.hpp"
#include <cstdio>
#include <memory>
using Tex=id<MTLTexture>;using Buf=id<MTLBuffer>;using Device=id<MTLDevice>;using Command=id<MTLCommandBuffer>;
using Draw=id<MTLRenderCommandEncoder>;using Pass=id<MTLRenderPipelineState>;using Compute=id<MTLComputePipelineState>;
constexpr MTLPixelFormat half4fmt=MTLPixelFormatRGBA16Float, depthFmt=MTLPixelFormatDepth32Float;
constexpr MTLPixelFormat texFmt=MTLPixelFormatRGBA8Unorm,srgb=MTLPixelFormatRGBA8Unorm_sRGB,displayFmt=MTLPixelFormatBGRA8Unorm;
// Set only on the game thread while creating this renderer. Explicitly avoid
// treating MTL4CommandQueue as MTLCommandQueue, which has different semantics.
inline thread_local void *nileRequestedMetalQueue = nullptr;
// Read the three largest data streams directly into their final Metal
// allocations. Holding a mapped staging copy during compaction increases
// the high-water mark considerably on a unified-memory Mac.
struct SceneStream {
    std::unique_ptr<FILE,decltype(&std::fclose)> data{nullptr,&std::fclose};
    size_t length=0;
    explicit SceneStream(NSString *path) {
        data.reset(std::fopen(path.fileSystemRepresentation,"rb"));
        if(!data||std::fseek(data.get(),0,SEEK_END)!=0)
            throw std::runtime_error("无法读取场景文件 "+str(path));
        const long size=std::ftell(data.get());
        if(size<=0||size>INT32_MAX||std::fseek(data.get(),0,SEEK_SET)!=0)
            throw std::runtime_error("场景数据长度错误 "+str(path));
        length=size_t(size);
    }
    void fill(void* to) {
        if(!to||!data||std::fread(to,1,length,data.get())!=length)
            throw std::runtime_error("场景文件未完整读入");
        data.reset();
    }
};
struct GPU{
    Device device;id<MTLCommandQueue> queue;id<MTLLibrary> lib;
    GPU(){
        id requested=(__bridge id)nileRequestedMetalQueue;
        bool compatible=requested && [requested respondsToSelector:@selector(commandBuffer)] &&
            [requested respondsToSelector:@selector(device)] && [requested conformsToProtocol:@protocol(MTLCommandQueue)];
        queue=compatible?(id<MTLCommandQueue>)requested:nil;
        device=queue?queue.device:MTLCreateSystemDefaultDevice();
        check(device!=nil,"请允许程序使用 Metal 图形服务。");
        if(!queue)queue=[device newCommandQueue];
        check(queue!=nil,"无法建立 Metal 命令队列。");
        NSError *err=nil;
        // Bundled library removes the Metal front-end from normal startup. The
        // source is retained for local iteration and machines with newer drivers.
        NSString* binary=file(@"Nile.metallib");
        if([NSFileManager.defaultManager fileExistsAtPath:binary]){
            lib=[device newLibraryWithURL:[NSURL fileURLWithPath:binary] error:&err];
            if(lib){fprintf(stderr,"NILE SHADERS Metal 3.1 precompiled\n");return;}
        }
        NSString *src=[NSString stringWithContentsOfFile:file(@"Light.metal") encoding:NSUTF8StringEncoding error:&err];
        check(src!=nil,str(err.localizedDescription));
        MTLCompileOptions *opts=[MTLCompileOptions new];opts.languageVersion=MTLLanguageVersion3_1;
        lib=[device newLibraryWithSource:src options:opts error:&err];
        if(!lib)throw std::runtime_error(str(err.localizedDescription));
    }
    Buf buffer(size_t length){Buf b=[device newBufferWithLength:std::max(size_t(16),length) options:MTLResourceStorageModeShared];check(b!=nil,"内存不足");return b;}
    Buf bytes(const void*data,size_t length){auto b=buffer(length);if(length)memcpy(b.contents,data,length);return b;}
    Buf load(NSString *path){SceneStream d(path);auto target=buffer(d.length);d.fill(target.contents);return target;}
    Tex make(MTLPixelFormat f,int w,int h,int usage,bool mips=false,int slices=1,int depth=1,bool cpu=false){
        auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:f width:w height:h mipmapped:mips];
        if(slices>1){d.textureType=MTLTextureType2DArray;d.arrayLength=slices;}
        if(depth>1){d.textureType=MTLTextureType3D;d.depth=depth;if(mips)d.mipmapLevelCount=1+(int)log2(std::max({w,h,depth}));}
        d.usage=(MTLTextureUsage)(MTLTextureUsageShaderRead|usage);d.storageMode=cpu?MTLStorageModeShared:MTLStorageModePrivate;
        Tex t=[device newTextureWithDescriptor:d];check(t!=nil,"纹理分配失败");return t;
    }
    Tex screen(MTLPixelFormat f,int w,int h){return make(f,w,h,MTLTextureUsageRenderTarget);}
    // Shared, linear surface for the AppKit HUD. Keep CPU drawing and
    // Metal sampling on the same allocation on unified-memory devices.
    Tex canvas(Buf storage,int w,int h,size_t stride){
        auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:displayFmt width:w height:h mipmapped:NO];
        d.usage=MTLTextureUsageShaderRead;d.storageMode=MTLStorageModeShared;
        return [storage newTextureWithDescriptor:d offset:0 bytesPerRow:stride];
    }
    void mip(Command cmd,Tex t){
        auto e=[cmd blitCommandEncoder];[e generateMipmapsForTexture:t];[e endEncoding];
    }
    Tex texture(MTLPixelFormat f,int w,int h,const void*data,int slices=1,int depth=1,bool mips=true,bool forceArray=false){
        int b=f==half4fmt?8:f==MTLPixelFormatR16Float?2:f==MTLPixelFormatR8Unorm?1:4;
        int actual=forceArray?std::max(2,slices):slices;
        Tex tex=make(f,w,h,0,mips,actual,depth,true);
        for(int i=0;i<actual;i++){
            auto p=(const uint8_t*)data+(size_t)b*w*h*std::min(i,slices-1);
            [tex replaceRegion:MTLRegionMake3D(0,0,0,w,h,depth) mipmapLevel:0 slice:i withBytes:p bytesPerRow:w*b bytesPerImage:depth>1?w*h*b:0];
        }
        if(mips){auto cmd=[queue commandBuffer];mip(cmd,tex);[cmd commit];}
        return tex;
    }
    Pass pipeline(NSString *vs,NSString *fs, MTLPixelFormat primary,MTLPixelFormat aux=MTLPixelFormatInvalid,bool depth=true,int option=-1,int blend=0){
        NSError *err=nil;MTLRenderPipelineDescriptor *desc=[MTLRenderPipelineDescriptor new];
        desc.label=fs?:vs;desc.vertexFunction=[lib newFunctionWithName:vs];
        if(fs){
            if(option>=0){
                MTLFunctionConstantValues *c=[MTLFunctionConstantValues new];bool v=option&1;
                [c setConstantValue:&v type:MTLDataTypeBool atIndex:0];
                bool hasFace=option&2,hasRiver=option&4;
                [c setConstantValue:&hasFace type:MTLDataTypeBool atIndex:1];
                [c setConstantValue:&hasRiver type:MTLDataTypeBool atIndex:2];
                desc.fragmentFunction=[lib newFunctionWithName:fs constantValues:c error:&err];
            }else desc.fragmentFunction=[lib newFunctionWithName:fs];
            check(desc.fragmentFunction!=nil,str(fs)+" "+str(err.localizedDescription));
        }
        if(depth)desc.depthAttachmentPixelFormat=depthFmt;
        desc.colorAttachments[0].pixelFormat=primary;desc.colorAttachments[1].pixelFormat=aux;
        if([fs isEqualToString:@"paintTraced"])desc.colorAttachments[1].writeMask=MTLColorWriteMaskNone;
        if(blend){
            auto a=desc.colorAttachments[0];a.blendingEnabled=YES;
            a.sourceRGBBlendFactor=MTLBlendFactorOne;
            a.destinationRGBBlendFactor=blend==1?MTLBlendFactorOne:MTLBlendFactorOneMinusSourceAlpha;
            a.sourceAlphaBlendFactor=MTLBlendFactorZero;a.destinationAlphaBlendFactor=MTLBlendFactorOne;
        }
        Pass ret=[device newRenderPipelineStateWithDescriptor:desc error:&err];check(ret!=nil,str(err.localizedDescription));return ret;
    }
    id<MTLDepthStencilState> depth(MTLCompareFunction fn,bool write){
        MTLDepthStencilDescriptor *s=[MTLDepthStencilDescriptor new];s.depthCompareFunction=fn;s.depthWriteEnabled=write;
        return [device newDepthStencilStateWithDescriptor:s];
    }
    Compute kernel(NSString *name){
        NSError *err=nil;auto k=[device newComputePipelineStateWithFunction:[lib newFunctionWithName:name] error:&err];check(k!=nil,str(err.localizedDescription));return k;
    }
    void checkDone(Command cmd){
        [cmd commit];[cmd waitUntilCompleted];
        if(cmd.error)throw std::runtime_error(str(cmd.error.localizedDescription));
    }
};
inline MTLRenderPassDescriptor *renderPass(Tex color,Tex aux=nil,Tex z=nil,float clear=0,bool keep=false){
    MTLRenderPassDescriptor *r=[MTLRenderPassDescriptor renderPassDescriptor];
    if(z){r.depthAttachment.texture=z;r.depthAttachment.clearDepth=clear;r.depthAttachment.loadAction=keep?MTLLoadActionLoad:MTLLoadActionClear;r.depthAttachment.storeAction=MTLStoreActionStore;}
    for(int i=0;i<2;i++)if(i?aux:color){
        auto a=r.colorAttachments[i];a.texture=i?aux:color;a.loadAction=keep?MTLLoadActionLoad:MTLLoadActionClear;a.storeAction=MTLStoreActionStore;a.clearColor=MTLClearColorMake(0,0,0,0);
    }
    return r;
}
struct Uniform {
    Mat camera,nearSun,farSun;
    V4 eye,right,up,aim,sun,beam,zenith,air,ambient,bounce,params,viewport,weather,probeOrigin,probeScale,lightGrid;
    Mat previous;V4 temporal;Mat reflected;V4 hull[10],climate,contact[18];V4 wakeData,track[12],ripples[6],signals;
};
struct Instance{
    Mat model; U4 pose; V4 values;Mat last; U4 lastPose; V4 feet,priorFeet;
    U4 expression; V4 face;
    V4 neck,glance,oldNeck,oldGlance;
};
struct Focus{V4 pt,light,axis,shape;};
struct Tile{uint16_t count,lamp[32];};
struct Surface{V4 a,b,data,extra;};
struct Model{
    string name,kind;int type=0,begin=0,count=0,pose=-1,steps=0,idle=-1;uint32_t first[3],length[3];
    V3 center,lo,hi;float radius=0;bool extension=false,hair=false,alpha=false,glass=false;
    uint32_t windowStart[3]{},windowCount[3]{};
    uint32_t maskedBegin[3]{},maskedEnd[3]{};
    uint32_t coatBegin[3]{},coatCount[3]{};
    uint32_t byteOffset[3]{};
    bool narrow=false,hasFace=false,hasRiver=false;
    U4 expression={};
};
struct Object{
    string name,role;int mesh,group=-1;Mat matrix=I;
};
struct Group{
    string name,mode,ride,asset;
    Mat matrix;int actor=-1;bool moving=false;float phase=0,stride=1.1;
    vector<int> parts;V4 axis={};int vessel=-1;
};
struct LightSource {V3 position,color,dir;float radius,intensity,cone,size;int kind,layer;};
struct World{
    // Six pose slots leave space for temporal reprojection and queued Metal frames.
    static constexpr uint32_t pedalSlots=6,pedalStride=40960;
    uint32_t pedalBegin=0,pedalNext=0;
    std::array<int,4> trouserStart{};
    Mat pedalPark=I;
    int era; vector<Model> models;vector<Object> objects;vector<Group> groups;
    struct Fixture{V3 p,color,dir,power;float radius,size,cone;int type;};
    vector<Fixture> fixtures;
    vector<int> lighters;
    vector<int> fixed,player,boatman,bike,car;std::map<string,int> symbols;vector<LightSource> lightDefs;
    struct Lead{vector<int> foot,boat,bike,car,boatPOV,bikePOV,carPOV;};
    struct Seated {int object;float tempo,offset;};
    vector<Seated> resting;
    struct Spinner{int object;float speed;};
    vector<Spinner> rotors;
    std::array<Lead,4> protagonists;
    std::array<std::array<vector<int>,4>,10> wardrobes;
    const vector<int>& lead(int index)const{
        auto& list=protagonists.at(index).foot;
        return list.empty()?player:list;
    }
    Buf vertices,indices,exVertices,exIndices,motion,surfaces,extras;
    // Only the optional C inspection interface asks for widened indices.
    // The game normally keeps no second copy of these streams.
    mutable std::map<std::pair<uint32_t,uint32_t>,vector<uint32_t>> expanded;
    Tex gi,directions,occlusion,proof,plateau,sillShadows,receiver;bool contactBaked=false;
    Buf shadowPanels;
    unsigned roomCount=0;
    string revision;
    V4 probeOrigin,probeScale;
    NSString *folder;
    struct Actions {int begin;bool reactionOnly;};
    std::map<int,Actions> cast;
    std::map<string,vector<Mat>> sockets;
    Mat socket(const string&node,float pose)const{
        const auto &keys=sockets.at(node);
        int i=int(pose)%keys.size();float blend=pose-floorf(pose);
        Mat a=keys[i],b=keys[(i+1)%keys.size()];
        for(int j=0;j<4;j++)a.columns[j]+=(b.columns[j]-a.columns[j])*blend;
        return a;
    }
    std::array<std::array<V3,2>,16> grips={};
    V3 carSeat={};
    vector<int> distinctFacets;
    NSString *path(NSString *n){return [folder stringByAppendingPathComponent:n];}
    void load(GPU &gpu,int which){
        era=which;folder=file(era?@"Data/modern":@"Data/old");
        NSDictionary *data=jsonPath(path(@"world.json"));
        revision=str(data[@"workshop"][@"revision"]?:@"");
        vertices=gpu.load(path(@"world.raw"));indices=gpu.load(path(@"faces.raw"));NSString *castFile=which?@"Cast.modern":@"Cast.old";
        SceneStream source(path(@"motion.raw")),custom(file([castFile stringByAppendingPathExtension:@"raw"]));
        SceneStream gear(file(which?@"Driving.raw":@"Equipment.raw"));
        check(((source.length|custom.length|gear.length)&7u)==0,"pose stride");
        pedalBegin=uint32_t((source.length+custom.length+gear.length)/8);
        motion=gpu.buffer(source.length+custom.length+gear.length+(era?pedalStride*pedalSlots*8:0));
        source.fill(motion.contents);
        custom.fill((uint8_t*)motion.contents+source.length);
        gear.fill((uint8_t*)motion.contents+source.length+custom.length);
        NSDictionary *poseData=json([castFile stringByAppendingPathExtension:@"json"]);
        for(NSString *a in poseData){
            id data=poseData[a];bool citizen=[data isKindOfClass:NSDictionary.class];
            int offset=citizen?[data[@"reaction"] intValue]:[data intValue];
            cast[a.intValue]={int(source.length/8)+offset,citizen};
        }
        vector<Surface> mats;
        for(NSDictionary *m in data[@"materials"]){
            NSArray *v=m[@"v"];mats.push_back({v4(v),v4(v,4),v4(v,8),v4(v,12)});
        }
        surfaces=gpu.bytes(mats.data(),mats.size()*sizeof(Surface));
        auto vert=(const uint8_t*)vertices.contents;
        auto ind=(const uint32_t*)indices.contents;
        vector<uint32_t> spec;
        for(NSDictionary *src in data[@"meshes"]){
            Model m;m.name=str(src[@"name"]);m.kind=str(src[@"kind"]);m.begin=[src[@"begin"] intValue];m.count=[src[@"count"] intValue];
            m.pose=[src[@"pose"] intValue];m.steps=[src[@"ns"] intValue];if(src[@"idle"])m.idle=[src[@"idle"] intValue];
            if(NSArray *face=src[@"expression"]){
                uint32_t first=[face[0] unsignedIntValue],lids=[face[1] unsignedIntValue],len=[face[2] unsignedIntValue];
                check(lids<=len&&first+2*len<=m.count,"表情顶点超出角色范围");
                first+=m.begin;m.expression=U4{first,first+lids,first+len,len};
            }
            m.lo=v3(src[@"lo"]);m.hi=v3(src[@"hi"]);m.center=(m.lo+m.hi)*.5f;m.radius=simd_length(m.hi-m.center);
            static const std::map<string,int> types={{"prop",0},{"actor",1},{"boat",2},{"auto",3},{"tyre",4},{"green",5},{"pyramid",6},{"sphinx",7},{"land",8},{"floor",9},{"river",10},{"structure",11},{"sign",12},{"bird",13}};
            auto it=types.find(m.kind);if(it!=types.end())m.type=it->second;
            auto flags=[&](int k){return int(mats[*(const uint16_t*)(vert+(size_t)(k+m.begin)*24+20)].data.z);};
            bool anyGlass=false,onlyHair=true,allGlass=true;
            for(int j=0;j<m.count;j++){
                int ft=flags(j);anyGlass|=(ft&512)!=0;allGlass&=(ft&512)!=0;onlyHair&=(ft&32)!=0;m.alpha|=(ft&32)!=0;
                m.hasFace|=(ft&16)!=0;m.hasRiver|=(ft&64)!=0;
            }
            m.glass=allGlass;m.hair=onlyHair;m.hasFace|=m.type==1;
            for(int k=0;k<3;k++){
                NSArray *r=src[@"ranges"][k];m.first[k]=[r[0] intValue];m.length[k]=[r[1] intValue];
                check(4ull*(m.first[k]+m.length[k])<=indices.length,"bad face range");
                if(anyGlass&&!allGlass){
                    uint32_t *start=(uint32_t*)ind+m.first[k];
                    if(k>0&&m.first[k]==m.first[0]){m.length[k]=m.length[0];m.windowCount[k]=m.windowCount[0];m.windowStart[k]=m.windowStart[0];continue;}
                    int solid=0;m.windowStart[k]=(int)spec.size();
                    for(int j=0;j<m.length[k];j+=3){
                        if(flags(start[j])&512){spec.insert(spec.end(),start+j,start+j+3);}
                        else{memmove(start+solid,start+j,12);solid+=3;}
                    }
                    m.length[k]=solid;m.windowCount[k]=uint32_t(spec.size())-m.windowStart[k];
                }
            }
            // Eyebrows, fringes and decals occupy narrow contiguous regions
            // of the character/vehicle streams. Don't run a discard-capable
            // shader on an entire opaque body because of a handful of cards.
            // Keep the original index order, including the author's LODs.
            if(m.alpha&&!m.hair&&(m.type==1||m.type==3)){
                for(int k=0;k<3;k++){
                    uint32_t first=m.length[k],last=0;
                    for(uint32_t j=0;j+2<m.length[k];j+=3){
                        const auto *face=ind+m.first[k]+j;
                        if((flags(face[0])|flags(face[1])|flags(face[2]))&32){
                            first=std::min(first,j);last=j+3;
                        }
                    }
                    if(last){
                        // Both 16- and 32-bit streams retain 4-byte offsets.
                        if(first&1u)first-=3;
                        if((last&1u)&&last<m.length[k])last+=3;
                        m.maskedBegin[k]=first;m.maskedEnd[k]=last;
                    }
                }
            }
            if(era&&m.type==3&&!m.alpha&&!m.glass){
                // Preserve the exact clear-coat surface test in paintTraced.
                // Skip seats, bolts, trim etc. before any vertices are issued.
                auto coated=[&](uint32_t index){
                    const auto* at=vert+(size_t(index)+m.begin)*24+20;
                    const auto& surf=mats[*reinterpret_cast<const uint16_t*>(at)];
                    return uint32_t(surf.data.z)==0 && surf.a.w<.34f && surf.b.w>.11f &&
                           surf.b.w<.49f && std::max(surf.a.y,surf.b.y)>=.074f;
                };
                for(int k=0;k<3;k++){
                    m.coatBegin[k]=uint32_t(spec.size());
                    for(uint32_t j=0;j+2<m.length[k];j+=3){
                        const auto *face=ind+m.first[k]+j;
                        if(coated(face[0])||coated(face[1])||coated(face[2]))spec.insert(spec.end(),face,face+3);
                    }
                    m.coatCount[k]=uint32_t(spec.size())-m.coatBegin[k];
                }
            }
            models.push_back(m);
        }
        extras=gpu.bytes(spec.data(),spec.size()*4);
        for(NSDictionary *src in data[@"objects"]){
            Object o;o.name=str(src[@"name"]);o.role=str(src[@"coll"]);o.mesh=[src[@"mesh"] intValue];o.group=[src[@"group"] intValue];o.matrix=matrixOf(src[@"x"]);
            int oid=int(objects.size());objects.push_back(o);
            NSDictionary *meshInfo=data[@"meshes"][o.mesh];
            if(NSNumber *a=meshInfo[@"cast"])
                cast[oid]={a.intValue,[meshInfo[@"reactionOnly"] boolValue]};
            if(o.group!=-1)continue;
            if(!era&&has(o.name,"采石船 · 系泊")){
                lighters.push_back(oid);
                // Blender Freight appends the pier posts and lashings at
                // the end of each hull. Do not sail away with the pier.
                auto &m=models[o.mesh];int stop=m.count;
                for(int j=0;j<m.count;j++){
                    auto p=(const float*)(vert+size_t(j+m.begin)*24);
                    if(p[2]<-2.f){stop=j;break;}
                }
                check(stop>0&&stop<m.count,"mooring geometry");
                for(int level=0;level<3;level++){
                    if(level&&m.first[level]==m.first[0]){m.length[level]=m.length[0];continue;}
                    auto start=(uint32_t*)ind+m.first[level];int kept=0;
                    for(int j=0;j<m.length[level];j+=3){
                        if(std::max({start[j],start[j+1],start[j+2]})>=uint32_t(stop))continue;
                        memmove(start+kept,start+j,12);kept+=3;
                    }
                    check(kept>0,"freight hull");m.length[level]=kept;
                }
                continue;
            }
            if(NSNumber *who=src[@"cameraAvatar"]){
                auto& entries=protagonists.at(who.intValue);
                string op=str(src[@"roleMode"]);
                (op=="car"?entries.carPOV:op=="bike"?entries.bikePOV:entries.boatPOV).push_back(oid);
                continue;
            }
            if(era&&has(o.name,"自行车")&&!has(o.name,"单车修理行"))continue;
            if(NSNumber *who=src[@"avatar"]){
                if(era&&[src[@"roleMode"] isEqualToString:@"bike"])
                    trouserStart.at(who.intValue)=[meshInfo[@"sections"][@"牛仔裤"][0] intValue];
                auto& entries=protagonists.at(who.intValue);
                string op=str(src[@"roleMode"]);
                (op=="foot"?entries.foot:op=="car"?entries.car:op=="bike"?entries.bike:entries.boat).push_back(oid);
                continue;
            }
            if(has(o.role,"runtime only")){
                if(src[@"rotor"])rotors.push_back({oid,[src[@"rotor"] floatValue]});
                if(src[@"seat"])resting.push_back({oid,[src[@"tempo"] floatValue],[src[@"offset"] floatValue]});
                if(src[@"line"])symbols[str(src[@"line"])]=oid;
                if(starts(o.name,"古代 · ")||starts(o.name,"现代 · "))player.push_back(oid);
                if(starts(o.name,"EXP • Driver row"))boatman.push_back(oid);
                if(starts(o.name,"EXP • Driver car"))car.push_back(oid);
                if(starts(o.name,"EXP • Driver bike"))bike.push_back(oid);
                continue;
            }
            if(has(o.name,"road_wheels"))symbols["wheels"]=oid;
            else if(has(o.name,"road_cart"))symbols["cart"]=oid;
            else if(has(o.name,"Pair · bay"))symbols["team"]=oid;
            else if(has(o.name,"riding template"))symbols["horse"]=oid;
            else if(has(o.name,"Donkey · pack"))symbols["donkey"]=oid;
            else fixed.push_back(oid);
        }
        for(NSDictionary *src in data[@"groups"]){
            Group g;g.name=str(src[@"name"]);g.mode=str(src[@"mode"]);g.ride=str(src[@"ride"]);g.asset=str(src[@"asset"]);
            g.matrix=matrixOf(src[@"matrix"]);g.moving=[src[@"move"] boolValue];g.phase=[src[@"phase"] floatValue];
            if(src[@"vessel"])g.vessel=[src[@"vessel"] intValue];
            if(src[@"actor"])g.actor=[src[@"actor"] intValue];if(src[@"stride"])g.stride=[src[@"stride"] floatValue];if(src[@"walkAxis"])g.axis=v4(src[@"walkAxis"]);
            for(NSNumber *i in src[@"parts"])g.parts.push_back(i.intValue);if(!era&&groups.size()==19)g.matrix.columns[3].y+=34.2f;
            if(!era&&groups.size()==23)g.matrix.columns[3].y+=48.6f;
            if(!era&&groups.size()==26)g.matrix.columns[3].xy=V2{389.90,-205.16};
            groups.push_back(g);
        }
        // Presentation sets share the original walk and reaction streams. Load
        // by source part, so stable story, conversation and save IDs never move.
        for(int i=0;i<10;i++)for(auto& look:wardrobes[i])look=groups[i].parts;
        for(NSArray *cut in data[@"workshop"][@"attire"][@"removeForStyle"]){
            auto&look=wardrobes.at([cut[0] intValue]).at([cut[1] intValue]);
            for(NSNumber *source in cut[2])look.erase(std::remove(look.begin(),look.end(),source.intValue),look.end());
        }
        int item=0;
        for(NSDictionary *src in data[@"objects"]){
            int n=item++;
            if(!src[@"wardrobePart"])continue;
            auto &look=wardrobes.at([src[@"streetModel"] intValue]).at([src[@"outfit"] intValue]);
            int base=[src[@"wardrobePart"] intValue];
            if(base<0)look.push_back(n);
            else for(auto& p:look)if(p==base){p=n;break;}
        }
        {
            NSDictionary *gearData=json(era?@"Driving.json":@"Equipment.json");int offset=int((source.length+custom.length)/8);
            for(NSString *obj in gearData[@"ids"]){
                if([data[@"objects"][obj.intValue][@"edited"] boolValue])continue;
                auto &m=models[objects[obj.intValue].mesh];m.pose=offset+[gearData[@"ids"][obj] intValue];
            }
            if(era)carSeat=v3(gearData[@"offset"]);
            else{
                NSArray *dest=nil;
                if(!protagonists[0].boat.empty())dest=data[@"meshes"][objects[protagonists[0].boat[0]].mesh][@"grips"];
                for(int i=0;i<16;i++)for(int s=0;s<2;s++){
                    grips[i][s]=dest?v3(dest[1-s][i]):v3(gearData[@"hands"][i][s]);
                }
            }
        }
        if(!era){
            exVertices=gpu.load(file(@"West.raw"));exIndices=gpu.load(file(@"West.idx"));
            // A sidecar holds along- and cross-track coordinates in metres.
            // Only the spare UV pairs of the original five tracks are touched.
            if([NSFileManager.defaultManager fileExistsAtPath:file(@"Carriageway.bin")]){
                NSData* deltas=readData(file(@"Carriageway.bin"));
                const uint32_t* cursor=(const uint32_t*)deltas.bytes;
                auto end=cursor+deltas.length/4;
                for(Buf vb:{vertices,exVertices}){
                    check(cursor<end,"road data");
                    uint32_t count=*cursor++;
                    check(count<=(end-cursor)/2,"road coordinates");
                    for(uint32_t i=0;i<count;i++){
                        size_t offset=24ull*cursor[0];
                        check(offset+24<=vb.length,"road vertex");
                        auto v=(uint8_t*)vb.contents+offset;
                        uint16_t mat=*(uint16_t*)(v+20);
                        check(mat==345||mat==346,"road material");
                        memcpy(v+16,cursor+1,4);cursor+=2;
                    }
                }
                check(cursor==end,"road delta count");
            }
            NSDictionary *pins=json(@"Sockets.json");
            for(NSString *label in pins)for(NSArray *a in pins[label])sockets[str(label)].push_back(matrixOf(a));
            for(NSDictionary*src in json(@"West.json")){
                Model m;Object o;m.name=o.name=str(src[@"name"]);m.kind="prop";o.role=str(src[@"role"]);o.mesh=(int)models.size();
                m.lo=v3(src[@"lo"]);m.hi=v3(src[@"hi"]);m.center=(m.lo+m.hi)*.5f;m.radius=simd_length(m.hi-m.center);
                m.extension=true;m.count=[src[@"count"] intValue];m.begin=[src[@"begin"] intValue];
                for(int k=0;k<3;k++){m.first[k]=[src[@"start"] intValue];m.length[k]=m.count;}
                if(o.role=="fixed")fixed.push_back(int(objects.size()));else symbols[o.role]=(int)objects.size();
                objects.push_back(o);models.push_back(m);
            }
        }
        loadLighting(gpu,data);
        fprintf(stderr,"World %d · %zu meshes · %zu placed · %zu groups · player parts %zu\n",era,models.size(),objects.size(),groups.size(),player.size());
    }
    void loadLighting(GPU &gpu,NSDictionary *data){
        NSData *irr=readData(path(@"irradiance.bin"));auto a=(const unsigned char*)irr.bytes;auto q=(const int32_t*)(a+16);
        probeOrigin=*((const V4*)a);int X=q[0],Y=q[1],Z=q[2];
        probeScale=V4{1.f/X,1.f/Y,1.f/Z,0}/probeOrigin.w;
        gi=gpu.texture(texFmt,X,Y,a+32,1,Z,false);directions=gpu.texture(texFmt,X,Y,a+32+size_t(X)*Y*Z*4,1,Z,false);
        auto lamp=readData(path(@"fixtures.bin"));auto h=(const int32_t*)lamp.bytes;
        check(lamp.length==16ull+h[1]*h[2]*h[2]*2,"invalid light field");
        occlusion=gpu.texture(MTLPixelFormatR16Float,h[2],h[2],h+4,h[1],1,false);
        auto compressed=readData(path(@"plateau.bin"));vector<uint8_t> map(4096*4096*4);
        size_t wrote=compression_decode_buffer(map.data(),map.size(),(const uint8_t*)compressed.bytes+76,compressed.length-76,nullptr,COMPRESSION_LZFSE);
        if(wrote==map.size())plateau=gpu.texture(texFmt,4096,4096,map.data());else {uint32_t white=~0u;plateau=gpu.texture(texFmt,1,1,&white,1,1,false);}
        if(era){
            NSMutableData *proofs=[NSMutableData data];for(NSString *f in @[@"sheet00.rgba",@"sheet01.rgba"])[proofs appendData:readData(path(f))];
            [proofs appendData:readData(file(@"Prints.rgba"))];
            proof=gpu.texture(srgb,1600,1066,proofs.bytes,3);
        }else{uint32_t white=~0u;proof=gpu.texture(srgb,1,1,&white,1,1,false,true);}
        NSString *bakes=file(era?@"modern-shadows.raw":@"old-shadows.raw");
        if([NSFileManager.defaultManager fileExistsAtPath:bakes]){
            NSData *data=readData(bakes);const uint32_t *info=(const uint32_t*)data.bytes;
            int side=info[0];roomCount=info[1];size_t n=roomCount*sizeof(V4)*3;
            check(roomCount<=32&&side>=80&&data.length==8+n+5ull*roomCount*side*side,"bad baked room shadow field");
            shadowPanels=gpu.bytes(info+2,n);
            sillShadows=gpu.texture(MTLPixelFormatR8Unorm,side,side,(const uint8_t*)data.bytes+8+n,roomCount*5);
        }else{
            uint32_t white=~0u;
            sillShadows=gpu.texture(MTLPixelFormatR8Unorm,1,1,&white,1,1,false,true);
            shadowPanels=gpu.buffer(sizeof(V4)*3);
        }
        NSString *atlas=file(era?@"modern-contact.raw":@"old-contact.raw");
        if([NSFileManager.defaultManager fileExistsAtPath:atlas]){
            NSData *light=readData(atlas);const uint32_t *info=(const uint32_t*)light.bytes;
            check(light.length>=8&&info[0]==512&&info[1]==roomCount+36&&light.length==8+4ull*512*512*info[1],"contact atlas");
            receiver=gpu.texture(texFmt,512,512,info+2,info[1]);contactBaked=true;
        }else{
            uint32_t clear=~0u;receiver=gpu.texture(texFmt,1,1,&clear,1,1,false,true);
        }
        int i=0;
        for(NSDictionary *l in data[@"release"][@"lights"]){
            string type=str(l[@"type"]);int k=type=="oil"?1:type=="hearth"?2:type=="kiln"?3:type=="street"?5:type=="shop-sign"?7:type=="lantern"?9:4;
            float w=[l[@"watts"] floatValue],r=[l[@"radius"] floatValue],temp=[l[@"kelvin"] floatValue];
            V3 clr=temp<2100?V3{1,.356,.086}:temp<2850?V3{1,.58,.289}:temp<3600?V3{1,.71,.468}:temp<4400?V3{1,.827,.665}:V3{.92,.95,1};
            lightDefs.push_back({v3(l[@"position"]),clr,unit(v3(l[@"direction"])),r,w*(k<4?.021f:.035f),k<4?-1.f:(k==5?.12f:-.65f),k==1?.061f:k<4?.22f:.133f,i<h[1]?k:4,i<h[1]?i:-1});i++;
        }
        for(NSDictionary *l in data[@"workshop"][@"lights"]){
            bool area=[l[@"type"] isEqualToString:@"AREA"];
            fixtures.push_back({v3(l[@"p"]),v3(l[@"clr"]),unit(v3(l[@"aim"])),v3(l[@"power"]),
                [l[@"radius"] floatValue],std::min(.82f,[l[@"size"] floatValue]),area?-.13f:-1.f,area?11:4});
        }
        for(NSDictionary *l in data[@"areaSources"]){
            auto p=v3(l[@"center"]),c=v3(l[@"rgb"]);float pow=[l[@"power"] floatValue];
            lightDefs.push_back({p,c,v3(l[@"direction"]),5.4f,pow*.018f,-.28f,.47f,[l[@"kind"] isEqualToString:@"sky"]?10:11,-1});
        }
    }
};

