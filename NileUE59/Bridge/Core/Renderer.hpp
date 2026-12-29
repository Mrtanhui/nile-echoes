#pragma once
#include "MetalSupport.hpp"
#include "IndexStreams.hpp"
#include "StreetGlass.hpp"
#include "DistrictDetail.hpp"
#include "RiverWake.hpp"

struct Place {
    int mesh;
    int key;
    Instance inst={};
    V3 center;
    float radius;
    bool casts=true,visible=true;
};
struct Frame {
    int era=0,timeOfDay=0,quality=1;float time=0,dt=1.f/30,dust=0;
    Camera cam;
    bool cut=false,printed=false;
    int souvenir=-1; // Exposed lead, independent of the currently playable role.
    vector<V4> feet,hulls;
    RiverWake::Track stern;
    V4 signals={};
    Camera rear;
    int mirrorGroup=-1;
    float steer=0,clipNear=.046f;
    // Metres along the optical axis. Zero keeps normal play at full depth.
    float lensFocus=0,lensStop=2.35f;
    vector<Focus> lights;
    vector<Place> items;int fixedPrefix=0;
    World *world;
    explicit Frame(World& w):era(w.era),world(&w){items.reserve(4000);}
    void object(int k,Mat model,int idKey=0,float pos=-1,bool idle=false,bool casts=true,V4 deformation={}){
        const Object &o=world->objects.at(k);
        auto &m=world->models[o.mesh];
        Place job={};job.key=idKey?idKey:k+1;job.mesh=o.mesh;job.casts=casts;
        job.center=point(model,m.center);job.radius=m.radius*std::max({simd_length(model.columns[0].xyz),simd_length(model.columns[1].xyz),simd_length(model.columns[2].xyz)});
        auto &a=job.inst;a.model=model;a.values.y=m.type;a.feet=deformation;
        if(m.pose>=0&&m.steps>0&&pos>=0){
            int t=int(pos)%m.steps;int t1=(t+1)%m.steps;
            int ia=idle&&m.idle>=0?m.idle:m.pose+t*m.count;
            int ib=idle&&m.idle>=0?m.idle:m.pose+t1*m.count;
            a.pose=U4{uint32_t(ia-m.begin),uint32_t(ib-m.begin),0u,1u};
            a.values.x=pos-floorf(pos);
        }
        if(m.expression.w&&a.pose.w){
            a.expression=m.expression;
            const int seed=job.key>=4096?job.key/4096:job.key;
            const float clock=time+.467183f*(seed%31);
            const float cycle=3.173f+float(seed%13)*.119f;
            float tick=fmodf(clock+cycle,cycle);
            // Fast close and slightly slower reopening. All parts of the same
            // face, including the lash line, follow one clock.
            float blink=ease(tick/.066f)*ease((.192f-tick)/.097f);
            a.face=V4{blink,0,blink,0};
        }
        if(m.type==13)a.values.x=float(k);
        a.last=a.model;a.lastPose=a.pose;a.values.z=a.values.x;
        items.push_back(job);
    }
    // Ease the walking cycle into the separate standing pose as a pedestrian slows.
    void walk(int j, Mat m,int key,float frame,float rest){
        object(j,m,key,frame,rest>.9999f);
        auto&item=items.back();auto&a=item.inst;auto&b=world->models[item.mesh];
        if(!a.pose.w||b.idle<0||rest<=0||rest>.9999f)return;
        rest=rest*rest*(3.f-2.f*rest);
        a.values.w=rest;a.pose.z=uint32_t(b.idle-b.begin);
        a.pose.w=1u+uint32_t(rest*65534.f+.5f);a.lastPose=a.pose;
    }
    // Mix from named Blender shapes, or from a stock animation at offset 'frame'.
    void person(int j, Mat m,int key,float frame,int shapeA,int shapeB,float mix,bool idle=false,bool steps=false){
        object(j,m,key,frame,idle);
        auto it=world->cast.find(j);
        if(it==world->cast.end()||shapeB<0)return;
        auto& item=items.back();auto& a=item.inst;auto& b=world->models[item.mesh];
        if(steps&&a.pose.w){
            // Keep the lower body's sampled gait while the upper body guards or hits.
            a.feet=V4{float(int32_t(a.pose.x)),float(int32_t(a.pose.y)),a.values.x,-1.f};
            a.priorFeet=a.feet;
        }
        if(it->second.reactionOnly){
            // The compact Blender bank contains rest, hit, fall and stand up.
            auto keyFor=[](int k){return k>=6&&k<=8?k-5:0;};
            if(shapeA>=0)shapeA=keyFor(shapeA);
            shapeB=keyFor(shapeB);
        }
        uint32_t offset=uint32_t(it->second.begin-b.begin);
        if(shapeA>=0)a.pose.x=offset+shapeA*b.count;
        a.pose.y=offset+shapeB*b.count;a.pose.w=1;
        a.values.x=clampf(mix);
        a.values.z=a.values.x;a.lastPose=a.pose;
        item.radius+=.48f;
    }
    // Per-world actor lists are immutable after the district and workshop
    // adjustments have been committed. Keep that prefix across ticks. The
    // dynamic tail is rebuilt, including wind, rotors and all sampled poses.
    void rewindForTick(){
        if(fixedPrefix<0||size_t(fixedPrefix)!=world->fixed.size()||size_t(fixedPrefix)>items.size())
            fixedPrefix=0;
        items.resize(fixedPrefix);
        feet.clear();hulls.clear();lights.clear();signals={};mirrorGroup=-1;steer=0;clipNear=.046f;
        lensFocus=0;lensStop=2.35f;
    }
    void fixed(){
        const bool atStart=items.empty();
        const bool reusable=!atStart&&fixedPrefix>0&&size_t(fixedPrefix)==items.size();
        if(!reusable)for(int i:world->fixed){
            object(i,world->objects[i].matrix);
            if(era&&i==2434)items.back().inst.values.w=-4;
        }
        if(atStart)fixedPrefix=int(items.size());
        for(auto &rotor:world->rotors){
            int j=rotor.object;
            Mat m=world->objects[j].matrix;
            if(simd_distance(origin(m),cam.eye)<112.f)object(j,m*R(time*rotor.speed));
        }
        for(auto &s:world->resting){
            const int i=s.object;
            auto &o=world->objects[i];
            float d=simd_length(origin(o.matrix)-cam.eye);
            if(d>124.f)continue;
            float phase=fmodf(s.tempo*time+s.offset,1.f)*world->models[o.mesh].steps;
            object(i,o.matrix,i+1,phase);
            if(d<6.1f)shadow(point(o.matrix,V3{.423,0,-.451}),.228f);
        }
    }
    void group(int i,Mat where,float frame=0,bool idle=false,int key=0,V4 deformation={}){
        for(int j:world->groups.at(i).parts)object(j,where*world->objects[j].matrix,(key?key:1+i)*4096+j,frame,idle,true,deformation);
    }
    void shadow(V3 p,float r){if(feet.size()<18)feet.push_back(vec(p,r));}
    void flame(V3 p,float strength){
        lights.push_back({vec(p,4.8),V4{1.f,.418f,.139f,0}*strength+V4{0,0,0,1},V4{0,0,-1,-1},V4{.097,-1,1,0}});
    }
};

#include "Visibility.hpp"
#include "PortraitHair.hpp"

class Renderer {
public:
    GPU gpu;World world[2];StreetGlass glass;RiverWake wake;
    PortraitHair hair[2];
    Tex albedo,detail,grain,lut,env,nearZ,farZ,black,sky[3]={nil,nil,nil};
    Tex scene,attr,depth,toned,history[2],refl,reflAttr,reflZ,glare;
    Tex printStock[6]={};
    Tex output,printSheet=nil;int width=0,height=0,frameNum=0;bool ready[2]={false,false},revealed=false;
    Tex relief=nil,handwork=nil;Tex studioPair=nil;int studioLead=-1;
    Compute environment,noise,glow,exposure;
    Pass mainPass,alphaPass,hairPass,glassPass,shadowPass,firePass,polish,resolve,composite;
    Pass faceOpaque,faceAlpha,liquidOpaque,liquidAlpha,reflectedSolid,reflectedCutout;
    Pass prepareLens,softLens,portraitStrands;
    id<MTLDepthStencilState> zWrite,zShadow,zTest,zMatch;
    Buf records[3],buckets[3],lamps[3],meter;
    Uniform u{};int previousEra=-1,previousSolar=-1;
    std::unordered_map<int,Instance> prev;
    int calls=0;size_t triangles=0;
    int environmentEra=-1,environmentDay=-1;
    // Static geometry is immutable during play. World changes, prop edits at load,
    // solar transitions and movement outside the covered area invalidate depth.
    using List=NileSpatial::List;
    NileSpatial::Catalog catalogs[2];
    array<List,8> draws;
    List shadows[2],stationary[2],mirror,mirrorAlpha,painted;
    Tex shadowBase[2]={nil,nil};
    V3 anchors[2]={};
    Mat cachedSun[2];
    bool refresh[2]={true,true};
    int shadowEra=-1,shadowDay=-1;
    int resident[3]={-1,-1,-1},residentSize[3]={};
    bool reuseShadows=getenv("NILE_REDRAW_SHADOWS")==nullptr;
    bool cullPieces=getenv("NILE_FULL_RANGES")==nullptr;
    Renderer(){
        auto t0=now();
        mainPass=gpu.pipeline(@"worldVertex",@"worldShade",half4fmt,half4fmt,true,0);
        alphaPass=gpu.pipeline(@"worldVertex",@"worldShade",half4fmt,half4fmt,true,1);
        faceOpaque=gpu.pipeline(@"worldVertex",@"worldShade",half4fmt,half4fmt,true,2);
        faceAlpha=gpu.pipeline(@"worldVertex",@"worldShade",half4fmt,half4fmt,true,3);
        liquidOpaque=gpu.pipeline(@"worldVertex",@"worldShade",half4fmt,half4fmt,true,6);
        liquidAlpha=gpu.pipeline(@"worldVertex",@"worldShade",half4fmt,half4fmt,true,7);
        reflectedSolid=gpu.pipeline(@"mirrorVertex",@"worldShade",half4fmt,half4fmt,true,2);
        reflectedCutout=gpu.pipeline(@"mirrorVertex",@"worldShade",half4fmt,half4fmt,true,3);
        hairPass=gpu.pipeline(@"worldVertex",@"strandShade",half4fmt,half4fmt,true);
        glassPass=gpu.pipeline(@"worldVertex",@"glassSimple",half4fmt,half4fmt,true);
        shadowPass=gpu.pipeline(@"shadowVertex",nil,MTLPixelFormatInvalid);
        firePass=gpu.pipeline(@"flameVertex",@"flameFragment",half4fmt,half4fmt,true,-1,1);
        polish=gpu.pipeline(@"fullscreen",@"finish",half4fmt,MTLPixelFormatInvalid,false);
        resolve=gpu.pipeline(@"fullscreen",@"resolveFrame",displayFmt,half4fmt,false);
        composite=gpu.pipeline(@"fullscreen",@"compositeUI",displayFmt,MTLPixelFormatInvalid,false);
        prepareLens=gpu.pipeline(@"fullscreen",@"prepareLens",half4fmt,MTLPixelFormatInvalid,false);
        softLens=gpu.pipeline(@"fullscreen",@"softLens",half4fmt,MTLPixelFormatInvalid,false);
        portraitStrands=gpu.pipeline(@"groomVertex",@"groomShade",half4fmt,half4fmt,true);
        environment=gpu.kernel(@"lightEnvironment");noise=gpu.kernel(@"spatialNoise");glow=gpu.kernel(@"optics");exposure=gpu.kernel(@"adaptEye");
        zMatch=gpu.depth(MTLCompareFunctionEqual,false);
        zWrite=gpu.depth(MTLCompareFunctionGreater,true);zTest=gpu.depth(MTLCompareFunctionGreaterEqual,false);zShadow=gpu.depth(MTLCompareFunctionLess,true);
        for(int i=0;i<3;i++){records[i]=gpu.buffer(11000*sizeof(Instance));buckets[i]=gpu.buffer(96*96*sizeof(Tile));lamps[i]=gpu.buffer(1024*sizeof(Focus));}
        V4 initial={1,0,0,0};meter=gpu.bytes(&initial,sizeof(initial));
        @autoreleasepool{
            NSData* tex=readData(file(@"Data/paint.raw"));
            albedo=gpu.texture(srgb,1024,1024,tex.bytes,(int)(tex.length>>22));
            tex=readData(file(@"Data/detail.raw"));detail=gpu.texture(texFmt,1024,1024,tex.bytes,(int)(tex.length>>22));
            if([NSFileManager.defaultManager fileExistsAtPath:file(@"Portrait-grade.raw")]){
                tex=readData(file(@"Portrait-grade.raw"));
                check(tex.length==512ull*512*6*4,"skin and garment maps");
                handwork=gpu.texture(texFmt,512,512,tex.bytes,6);
            }else{
                uint32_t neutral[6]={};
                handwork=gpu.texture(texFmt,1,1,neutral,6);
            }
            lut=gpu.texture(half4fmt,64,64,readData(file(@"Data/agx.lut")).bytes,1,64,false);
        }
        grain=gpu.make(texFmt,128,128,MTLTextureUsageShaderWrite,true,1,128);
        env=gpu.make(half4fmt,128,128,MTLTextureUsageShaderWrite,true);
        uint32_t zero=0;black=gpu.texture(texFmt,1,1,&zero,1,1,false);
        nearZ=gpu.screen(depthFmt,3072,3072);farZ=gpu.screen(depthFmt,2048,2048);
        if(reuseShadows){
            shadowBase[0]=gpu.screen(depthFmt,3072,3072);shadowBase[1]=gpu.screen(depthFmt,2048,2048);
        }
        auto cmd=[gpu.queue commandBuffer];auto c=[cmd computeCommandEncoder];
        [c setComputePipelineState:noise];[c setTexture:grain atIndex:0];
        [c dispatchThreads:MTLSizeMake(128,128,128) threadsPerThreadgroup:MTLSizeMake(8,8,4)];[c endEncoding];
        gpu.mip(cmd,grain);gpu.checkDone(cmd);
        fprintf(stderr,"Metal %s · pipelines %.2fs\n",gpu.device.name.UTF8String,now()-t0);
    }
    // These six wall prints are also switched by save restores and story
    // choices. Decode their full-resolution mipmaps once on the loader.
    void preparePrints(){
        if(printStock[5])return;
        auto loader=[[MTKTextureLoader alloc] initWithDevice:gpu.device];
        auto opts=@{MTKTextureLoaderOptionSRGB:@YES,MTKTextureLoaderOptionGenerateMipmaps:@YES};
        for(int i=0;i<6;i++)@autoreleasepool{
            NSString* path=i<2?(i==0?@"Cinema/empty.png":@"Cinema/portrait.png"):
                ns("Cinema/together"+std::to_string(i-2)+".png");
            NSError *error=nil;
            printStock[i]=[loader newTextureWithContentsOfURL:[NSURL fileURLWithPath:file(path)] options:opts error:&error];
            if(!printStock[i])throw std::runtime_error(str(error.localizedDescription));
        }
    }
    void load(int which){
        if(!relief){
            if([NSFileManager.defaultManager fileExistsAtPath:file(@"Relief.raw")]){
                NSData *samples=readData(file(@"Relief.raw"));
                const uint32_t *head=(const uint32_t*)samples.bytes;
                check(samples.length>=8&&head[0]==1536&&head[1]==3&&samples.length==8+4ull*1536*1536*3,"surface samples");
                relief=gpu.texture(texFmt,1536,1536,head+2,3);
            }else {uint32_t neutral[]={0x809e8080,0x809e8080,0x809e8080};relief=gpu.texture(texFmt,1,1,neutral,3);}
        }
        if(!ready[which])@autoreleasepool{
            auto& w=world[which];
            w.load(gpu,which);
            populateDistrict(gpu,w);
            catalogs[which].build(w);
            if(which){glass.build(gpu,w);preparePrints();}
            compactIndices(gpu,w);
            hair[which].load(gpu,w);
            ready[which]=true;
        }
    }
    void resize(int w,int h){
        if(w==width&&h==height)return;
        width=w;height=h;previousEra=-1;
        scene=gpu.screen(half4fmt,w,h);attr=gpu.screen(half4fmt,w,h);depth=gpu.screen(depthFmt,w,h);
        toned=gpu.screen(half4fmt,w,h);history[0]=gpu.screen(half4fmt,w,h);history[1]=gpu.screen(half4fmt,w,h);
        output=gpu.screen(displayFmt,w,h);
        refl=gpu.screen(half4fmt,w/2,h/2);reflAttr=gpu.screen(half4fmt,w/2,h/2);reflZ=gpu.screen(depthFmt,w/2,h/2);
        glare=gpu.make(half4fmt,w/4,h/4,MTLTextureUsageShaderWrite,true);
    }
    Mat sunMatrix(V3 pos,V3 sun,float halfW,float halfD,int res){
        V3 r=unit(simd_cross(sun,V3{0,0,1})),v=simd_cross(sun,r);
        float step=2*halfW/res;
        return rows(vec(r,-roundf(simd_dot(pos,r)/step)*step)/halfW,
            vec(v,-roundf(simd_dot(pos,v)/step)*step)/halfW,vec(-sun,simd_dot(pos,sun)+halfD)/(2*halfD),V4{0,0,0,1});
    }
    void skyFor(int day){
        if(!sky[day])@autoreleasepool{
            NSData *dome=readData(file(ns("Sky/West"+std::to_string(day)+".rgba16f")));
            check(dome.length==4096*1024*8,"环境光文件不完整");
            sky[day]=gpu.texture(half4fmt,4096,1024,dome.bytes);
        }
    }
    void prepare(Frame&f){
        int day=f.timeOfDay;
        skyFor(day);
        auto &c=f.cam;
        if(f.era){
            revealed=f.printed;
            printSheet=printStock[revealed?1:0];
        }
        studioLead=f.souvenir;
        studioPair=studioLead>=0&&studioLead<4?printStock[2+studioLead]:nil;
        Mat prevMatrix=u.camera;u=Uniform{};
        bool cut=f.cut||f.era!=previousEra||day!=previousSolar;
        previousEra=f.era;previousSolar=day;
        float asp=float(width)/height;
        u.camera=c.matrix(asp,f.clipNear);u.previous=cut?u.camera:prevMatrix;
        u.reflected=u.camera*scale3(V3{1,1,-1});
        u.eye=vec(c.eye,f.time);u.aim=vec(c.aim,f.clipNear);
        u.right=vec(c.right(),c.tangent());u.up=vec(c.up(),c.tangent()/asp);
        u.viewport=V4{float(width),float(height),1.f/width,1.f/height};
        u.params=V4{float(f.era),float(day),float(f.quality),f.dt};
        if(day==0){
            u.sun=vec(unit(V3{.63f,.474f,.71f}));u.beam=V4{3.68,3.38,2.93,.635};
            u.ambient=V4{.58,.804,1.09,0};u.bounce=V4{.98,.753,.491,0};
            u.air=V4{2.16,2.21,2.22,.00086};u.zenith=V4{.21,.55,1.39,0};
        }else if(day==1){
            u.sun=vec(unit(V3{-.946f,.289f,.17f}));u.beam=V4{4.20,1.88,.705,.88};
            u.air=V4{2.31,1.12,.671,.00112};u.zenith=V4{.131,.187,.43,0};
            u.ambient=V4{.456,.367,.43,0};u.bounce=V4{.474,.25,.136,0};
        }else{
            u.sun=vec(unit(V3{-.42f,.59f,.415f}));u.beam=V4{.091,.14,.22,1.65};
            u.air=V4{.107,.141,.232,.0018};u.zenith=V4{.006,.012,.028,0};
            u.ambient=V4{.045,.063,.111,0};u.bounce=V4{.041,.032,.031,0};
        }
        u.ambient.w=60.f/nearZ.width;u.bounce.w=426.f/farZ.width;
        for(int i=0;i<2;i++){
            V3 anchor=c.eye+c.aim*(i?52.f:9.f);
            float reach=i?12.f:1.75f;
            refresh[i]=!reuseShadows||shadowEra!=f.era||shadowDay!=day||
                simd_distance_squared(anchors[i],anchor)>reach*reach;
            if(refresh[i]){
                anchors[i]=anchor;
                cachedSun[i]=sunMatrix(anchor,u.sun.xyz,i?213:30,i?535:180,int(i?farZ.width:nearZ.width));
            }
        }
        shadowEra=f.era;shadowDay=day;
        u.nearSun=cachedSun[0];u.farSun=cachedSun[1];
        u.probeOrigin=f.world->probeOrigin;u.probeScale=f.world->probeScale;
        static constexpr float taps[]={0,0,-.25f,.167f,.25f,-.389f,-.375f,-.055f,.125f,.278f,-.125f,-.278f,.375f,.056f,-.438f,.389f};
        int idx=2*(frameNum%8);
        u.temporal=V4{taps[idx]/width,taps[idx+1]/height,cut?0.f:.815f,float(frameNum%16)};
        u.climate=V4{f.dust,float(f.feet.size()),float(f.world->roomCount),f.world->contactBaked?1.f:0.f};
        for(size_t j=0;j<f.feet.size()&&j<18;++j)u.contact[j]=f.feet[j];
        int hulls=std::min((int)f.hulls.size(),10);
        for(int j=0;j<hulls;j++)u.hull[j]=f.hulls[j];
        u.weather=V4{0,!f.era&&c.eye.y> -285&&c.eye.x> -248?1.f:0.f,float(hulls),1};
        wake.prepare(f.stern,f.time,u);
        u.signals=f.signals;
        if(cut)prev.clear();
    }
    int lighting(Frame&f,int slot){
        Tile* array=(Tile*)buckets[slot].contents;
        memset(array,0,buckets[slot].length);
        Focus *lights=(Focus*)lamps[slot].contents;int n=0;
        const float size=3.5f;V2 start=f.cam.eye.xy-48*size;
        u.lightGrid=V4{start.x,start.y,1/size,96};
        auto add=[&](Focus l){
            if(n>=1024)return;
            V2 m=(l.pt.xy-start)/size;float reach=l.pt.w/size;
            if(m.x< -reach||m.y< -reach||m.x>96+reach||m.y>96+reach)return;
            lights[n]=l;
            for(int y=std::max(0,int(m.y-reach));y<=std::min(95,int(m.y+reach));y++)
                for(int x=std::max(0,int(m.x-reach));x<=std::min(95,int(m.x+reach));x++){
                    Tile&t=array[x+y*96];if(t.count<32)t.lamp[t.count++]=n;
                }
            n++;
        };
        for(auto &o:f.lights)add(o);
        for(auto &lamp:f.world->fixtures){
            float energy=lamp.power[std::clamp(f.timeOfDay,0,2)]*(f.timeOfDay==2?.043f:.021f);
            if(energy<.001f)continue;
            add({vec(lamp.p,lamp.radius),vec(lamp.color*energy,float(lamp.type)),vec(lamp.dir,lamp.cone),V4{lamp.size,-1,energy,0}});
        }
        for(auto &l:f.world->lightDefs){
            float scale=1.f;
            if(l.kind==5&&f.timeOfDay==0)continue;
            if(l.kind==5)scale=.72;
            if(l.kind==10)scale=f.timeOfDay==0?1.f:f.timeOfDay==1?.38f:.031f;
            if(l.kind==4||l.kind==7)scale=f.timeOfDay==2?.95f:.45f;
            if(l.kind<=3)scale=f.timeOfDay==2?1.1f:.72f;
            add({vec(l.position,l.radius),vec(l.color*(l.intensity*scale),float(l.kind)),vec(l.dir,l.cone),V4{l.size,float(l.layer),l.intensity*scale,0}});
        }
        // Disable the grid entirely out on the open plateau.
        u.weather.w=n>0;return n;
    }
    void encode(Frame&f,Command cmd){
        auto &w=*f.world;
        int slot=frameNum%3;
        prepare(f);int nLights=lighting(f,slot);
        Buf jobs=records[slot];auto dest=(Instance*)jobs.contents;
        check(f.items.size()*sizeof(Instance)<jobs.length,"render list exceeded");
        calls=0;triangles=0;
        if(resident[slot]!=f.era||residentSize[slot]!=f.fixedPrefix){
            for(int k=0;k<f.fixedPrefix;k++)dest[k]=f.items[k].inst;
            resident[slot]=f.era;residentSize[slot]=f.fixedPrefix;
        }
        for(int k=f.fixedPrefix;k<f.items.size();k++){
            auto &job=f.items[k];auto& a=job.inst;
            if(auto it=prev.find(job.key);it!=prev.end()){
                auto &b=it->second;a.last=b.model;a.lastPose=b.pose;a.values.z=b.values.x;a.priorFeet=b.feet;a.face.zw=b.face.xy;
                a.oldNeck=b.neck;a.oldGlance=b.glance;
            }
            dest[k]=a;prev[job.key]=a;
        }
        id<MTLComputeCommandEncoder> e;
        // lightEnvironment integrates only the sky, era, and time-of-day constants.
        if(environmentEra!=f.era||environmentDay!=f.timeOfDay){
            e=[cmd computeCommandEncoder];[e setComputePipelineState:environment];
            [e setBytes:&u length:sizeof(u) atIndex:0];[e setTexture:env atIndex:0];
            [e setTexture:sky[f.timeOfDay] atIndex:1];
            [e dispatchThreads:MTLSizeMake(128,128,1) threadsPerThreadgroup:MTLSizeMake(8,8,1)];
            [e endEncoding];gpu.mip(cmd,env);
            environmentEra=f.era;environmentDay=f.timeOfDay;
        }
        for(auto&list:draws)list.clear();
        for(auto&list:shadows)list.clear();
        for(auto&list:stationary)list.clear();
        mirror.clear();mirrorAlpha.clear();painted.clear();
        const auto& db=catalogs[f.era];
        NileSpatial::Planes view,water,sunView[2];
        view.camera(u);water.camera(u,true);sunView[0].sun(u.nearSun);sunView[1].sun(u.farSun);
        bool rear=f.era&&f.mirrorGroup>0;
        Uniform reflection=u;
        if(rear){
            const auto& c=f.rear;
            // Use the half-size river attachment, which is idle in Cairo.
            float aspect=float(refl.width)/std::max(1.f,float(refl.height));
            u.weather.y=f.mirrorGroup==83?-2.f:-1.f;
            u.hull[0].x=f.steer;
            reflection.camera=c.matrix(aspect);
            reflection.eye=vec(c.eye,f.time);reflection.aim=vec(c.aim,.046f);
            reflection.right=vec(c.right(),c.tangent());
            reflection.up=vec(c.up(),c.tangent()/aspect);
            reflection.temporal.xy=V2{};
            reflection.viewport=V4{float(refl.width),float(refl.height),1.f/refl.width,1.f/refl.height};
            water.camera(reflection);
        }
        // Cull against the actual light projections rather than the player view.
        // Off-camera roofs, trees and walls can still cast visible shadows.
        auto castsInto=[&](V3 center,float radius,const Mat &matrix,float halfSpan){
            V4 uv=matrix*vec(center,1);
            return std::max(fabsf(uv.x),fabsf(uv.y))<=1.f+radius/halfSpan;
        };
        for(int i=0;i<f.items.size();i++){
            auto &p=f.items[i];auto &m=w.models[p.mesh];
            V3 to=p.center-f.cam.eye;float a=simd_dot(to,f.cam.aim),r=p.radius;
            float dist=simd_length(to),edge=std::max(0.f,dist-r);
            if(edge>2500||r<edge*.00072)continue;
            bool cam=a+r>.035&&fabsf(simd_dot(to,u.right.xyz))<a*u.right.w+1.55f*r&&fabsf(simd_dot(to,u.up.xyz))<a*u.up.w+1.5f*r;
            int lod=(edge>48.f?2:edge>14.f?1:0);
            if(m.type==8)lod=0;
            if(m.type==6||m.type==7)lod=edge>300.f?2:edge>64.f?1:0;
            if(r>1000&&m.type!=8)lod=1;
            const auto* info=db.lookup(f,i);
            const auto* box=cullPieces?info:nullptr;
            if(cam&&p.visible){
                int bin=m.glass?3:m.hair?2:(m.hasRiver?6:m.hasFace?4:0)+(m.alpha?1:0);
                if(!box&&!m.extension&&(m.type==1||m.type==3)&&(bin==1||bin==5))
                    NileSpatial::collectMobile(draws[bin-1],draws[bin],i,m,lod);
                else NileSpatial::collect(draws[bin],i,m,lod,db,box,view);
                if(f.era&&m.coatCount[lod]&&bin==0&&f.quality>0&&edge<(f.quality==2?28.f:10.f))
                    painted.push_back({i,4u*m.coatBegin[lod],m.coatCount[lod],true,false});
                if(m.windowCount[lod])NileSpatial::collect(draws[3],i,m,lod,db,box,view,true);
            }
            // Include extra room for animated vertices, wind and the sub-pixel jitter.
            float guard=r+(p.inst.pose.w||m.type==13?3.f:.45f);
            if(p.casts&&!m.glass&&!m.hair&&m.type!=10&&m.type!=8){
                bool locked=reuseShadows&&info&&info->still;
                if((!locked||refresh[0])&&edge<(locked?84.f:82.f)&&r>.033f&&castsInto(p.center,guard,u.nearSun,30.f))
                    NileSpatial::collect(locked?stationary[0]:shadows[0],i,m,std::max(lod,edge>12?2:1),db,box,sunView[0]);
                if((!locked||refresh[1])&&edge<(locked?452.f:440.f)&&r>1.6&&m.type!=1&&m.type!=13&&castsInto(p.center,guard,u.farSun,213.f))
                    NileSpatial::collect(locked?stationary[1]:shadows[1],i,m,2,db,box,sunView[1]);
            }
            if(rear){
                if(!p.visible||m.glass||m.hair||m.type==10||edge>116.f||
                    r<edge*.005f||p.key/4096==f.mirrorGroup+1)continue;
                V3 rel=p.center-f.rear.eye;float front=simd_dot(rel,f.rear.aim);
                if(front+guard>.04f&&fabsf(simd_dot(rel,reflection.right.xyz))<front*reflection.right.w+1.66f*guard&&
                    fabsf(simd_dot(rel,reflection.up.xyz))<front*reflection.up.w+1.33f*guard)
                    NileSpatial::collect(m.alpha?mirrorAlpha:mirror,i,m,2,db,box,water);
            }else if(u.weather.y>.5&&!m.glass&&m.type!=10&&m.type!=1&&edge<1700&&r>edge*.0035f&&a+r>-25){
                V3 delta=to;delta.z-=2.f*p.center.z;
                float front=simd_dot(delta,f.cam.aim);
                if(front+guard>.02f &&
                   fabsf(simd_dot(delta,u.right.xyz))<=front*u.right.w+1.65f*guard &&
                   fabsf(simd_dot(delta,u.up.xyz))<=front*u.up.w+2.4f*guard)
                    NileSpatial::collect(m.alpha?mirrorAlpha:mirror,i,m,2,db,box,water);
            }
        }
        auto bind=[&](Draw en,Uniform &frame,bool shadow){
            [en setVertexBuffer:w.vertices offset:0 atIndex:0];[en setVertexBuffer:jobs offset:0 atIndex:1];
            [en setVertexBuffer:w.motion offset:0 atIndex:2];[en setVertexBytes:&frame length:sizeof(frame) atIndex:3];
            if(shadow)return;
            [en setFragmentBytes:&frame length:sizeof(frame) atIndex:0];[en setFragmentBuffer:w.surfaces offset:0 atIndex:1];
            [en setFragmentBuffer:lamps[slot] offset:0 atIndex:2];[en setFragmentBuffer:buckets[slot] offset:0 atIndex:3];
            Tex textures[]={albedo,detail,nearZ,farZ,w.gi,w.directions,grain,w.occlusion,frame.weather.x>.5?black:refl,env,w.proof,w.plateau};
            for(int k=0;k<12;++k)[en setFragmentTexture:textures[k] atIndex:k];
            [en setFragmentTexture:(printSheet?:black) atIndex:12];[en setFragmentTexture:sky[f.timeOfDay] atIndex:13];
            [en setFragmentTexture:w.sillShadows atIndex:14];[en setFragmentBuffer:w.shadowPanels offset:0 atIndex:4];
            [en setFragmentTexture:(studioPair?:black) atIndex:15];
            [en setFragmentTexture:w.receiver atIndex:16];[en setFragmentTexture:relief atIndex:17];
            [en setFragmentTexture:handwork atIndex:18];
        };
        auto batch=[&](Draw en,List &items,Pass pass){
            if(items.empty())return;
            [en setRenderPipelineState:pass];
            bool ext=false;[en setVertexBuffer:w.vertices offset:0 atIndex:0];
            for(auto &pick:items){
                auto &m=w.models[f.items[pick.i].mesh];
                if(ext!=m.extension){ext=m.extension;[en setVertexBuffer:(ext?w.exVertices:w.vertices) offset:0 atIndex:0];}
                uint32_t len=pick.count;
                if(!len)continue;
                Buf index=pick.windows?w.extras:ext?w.exIndices:w.indices;
                MTLIndexType kind=pick.narrow?MTLIndexTypeUInt16:MTLIndexTypeUInt32;
                [en drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:len indexType:kind indexBuffer:index indexBufferOffset:pick.offset instanceCount:1 baseVertex:m.begin baseInstance:pick.i];
                ++calls;triangles+=len/3;
            }
        };
        auto depthPass=[&](uint32_t i,Tex target,List &items,bool load){
            auto en=[cmd renderCommandEncoderWithDescriptor:renderPass(nil,nil,target,1.f,load)];
            [en setDepthStencilState:zShadow];[en setDepthBias:.0000015f slopeScale:1.1f clamp:.00033f];bind(en,u,true);
            [en setVertexBytes:&i length:4 atIndex:4];
            batch(en,items,shadowPass);[en endEncoding];
        };
        if(reuseShadows){
            for(uint32_t i=0;i<2;i++)if(refresh[i])depthPass(i,shadowBase[i],stationary[i],false);
            // Clear moving shadows every frame with the last immutable atlas.
            // A blit and both overlay passes are ordered on the UE Metal queue.
            auto blit=[cmd blitCommandEncoder];
            [blit copyFromTexture:shadowBase[0] toTexture:nearZ];
            [blit copyFromTexture:shadowBase[1] toTexture:farZ];
            [blit endEncoding];
        }
        for(uint32_t i=0;i<2;i++)if(!reuseShadows||!shadows[i].empty())
            depthPass(i,i?farZ:nearZ,shadows[i],reuseShadows);
        if(u.weather.y>.5||rear){
            Uniform m=reflection;
            if(!rear){m.camera=m.reflected;m.eye.z=-m.eye.z;}
            m.weather.x=1;m.params.z=0;
            auto target=renderPass(refl,reflAttr,reflZ);
            // Only the reflected colour survives this render pass.
            target.depthAttachment.storeAction=MTLStoreActionDontCare;
            target.colorAttachments[1].storeAction=MTLStoreActionDontCare;
            auto en=[cmd renderCommandEncoderWithDescriptor:target];
            [en setDepthStencilState:zWrite];bind(en,m,false);batch(en,mirror,reflectedSolid);batch(en,mirrorAlpha,reflectedCutout);[en endEncoding];
        }
        auto en=[cmd renderCommandEncoderWithDescriptor:renderPass(scene,attr,depth)];
        [en setDepthStencilState:zWrite];bind(en,u,false);
        batch(en,draws[0],mainPass);batch(en,draws[4],faceOpaque);batch(en,draws[6],liquidOpaque);
        batch(en,draws[1],alphaPass);batch(en,draws[5],faceAlpha);batch(en,draws[7],liquidAlpha);
        batch(en,draws[2],hairPass);// Slot 4 previously contained the opaque indoor shadow field.
        bool trace=f.era && f.quality>=1 && (!draws[3].empty()||!painted.empty()) && glass.bind(en);
        if(trace&&glass.coat&&!painted.empty()){
            [en setDepthStencilState:zMatch];
            batch(en,painted,glass.coat);
            [en setDepthStencilState:zWrite];
        }
        batch(en,draws[3],trace?glass.pass:glassPass);
        if(f.lensFocus>0.f){
            if(auto strands=hair[f.era].draw(en,portraitStrands,f)){++calls;triangles+=strands*10ull;}
        }
        if(nLights){
            [en setDepthStencilState:zTest];[en setRenderPipelineState:firePass];
            [en setVertexBuffer:lamps[slot] offset:0 atIndex:0];[en setVertexBytes:&u length:sizeof(u) atIndex:1];
            [en drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:6 instanceCount:nLights];
        }
        [en endEncoding];
        e=[cmd computeCommandEncoder];[e setComputePipelineState:glow];
        [e setTexture:scene atIndex:0];[e setTexture:depth atIndex:1];[e setTexture:nearZ atIndex:2];[e setTexture:farZ atIndex:3];[e setTexture:glare atIndex:4];[e setTexture:grain atIndex:5];
        [e setBytes:&u length:sizeof(u) atIndex:0];
        [e dispatchThreads:MTLSizeMake(glare.width,glare.height,1) threadsPerThreadgroup:MTLSizeMake(8,8,1)];[e endEncoding];
        gpu.mip(cmd,glare);
        e=[cmd computeCommandEncoder];[e setComputePipelineState:exposure];[e setTexture:glare atIndex:0];
        [e setBytes:&u length:sizeof(u) atIndex:0];[e setBuffer:meter offset:0 atIndex:1];
        [e dispatchThreadgroups:MTLSizeMake(1,1,1) threadsPerThreadgroup:MTLSizeMake(256,1,1)];[e endEncoding];
        en=[cmd renderCommandEncoderWithDescriptor:renderPass(toned)];[en setRenderPipelineState:polish];
        [en setFragmentBytes:&u length:sizeof(u) atIndex:0];[en setFragmentBuffer:meter offset:0 atIndex:1];
        [en setFragmentTexture:scene atIndex:0];[en setFragmentTexture:depth atIndex:1];[en setFragmentTexture:lut atIndex:2];[en setFragmentTexture:attr atIndex:3];[en setFragmentTexture:glare atIndex:5];[en setFragmentTexture:sky[f.timeOfDay] atIndex:6];
        [en drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];[en endEncoding];
        en=[cmd renderCommandEncoderWithDescriptor:renderPass(output,history[frameNum&1])];
        [en setRenderPipelineState:resolve];[en setFragmentBytes:&u length:sizeof(u) atIndex:0];
        [en setFragmentTexture:toned atIndex:0];[en setFragmentTexture:attr atIndex:1];[en setFragmentTexture:history[1-(frameNum&1)] atIndex:2];[en setFragmentTexture:scene atIndex:3];
        [en drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];[en endEncoding];
        ++frameNum;
    }
    // Decode one full sphere at a time. Rapid navigation cancels pending exposures.
    // Blocks retain their own ticket, guard and Metal device, never the Renderer.
    struct LightTable {
        NSObject *guard=[NSObject new];size_t requested=0;
        Tex full=nil;bool failed=false;
    };
    dispatch_queue_t photoQueue=dispatch_queue_create("org.nile.print",DISPATCH_QUEUE_SERIAL);
    std::shared_ptr<LightTable> table=std::make_shared<LightTable>();
    Tex pano=nil;string activeView;bool waiting=false;
    static Tex readPhoto(Device device,NSString *name){
        @autoreleasepool{
            MTKTextureLoader *loader=[[MTKTextureLoader alloc]initWithDevice:device];
            NSError*error=nil;
            auto image=[loader newTextureWithContentsOfURL:[NSURL fileURLWithPath:name] options:@{MTKTextureLoaderOptionSRGB:@NO,MTKTextureLoaderOptionOrigin:MTKTextureLoaderOriginTopLeft} error:&error];
            if(!image)fprintf(stderr,"Photograph %s %s\n",name.lastPathComponent.UTF8String,error.localizedDescription.UTF8String);
            return image;
        }
    }
    void closePrint(){
        if(activeView.empty())return;
        @synchronized(table->guard){++table->requested;table->full=nil;table->failed=false;}
        activeView.clear();pano=nil;waiting=false;
    }
    Tex panorama(const string&key,bool background=false){
        if(key.empty()){closePrint();return black;}
        if(activeView==key&&pano){
            if(waiting){
                @synchronized(table->guard){
                    if(table->full){pano=table->full;table->full=nil;waiting=false;}
                    else if(table->failed)waiting=false;
                }
            }
            return pano;
        }
        closePrint();activeView=key;
        NSString *name=file(ns("Cinema/Album/"+key+".jpg"));
        if(background&&starts(key,"pano-")){
            pano=readPhoto(gpu.device,file(ns("Cinema/Small/"+key+".jpg")));
            if(pano){
                size_t ticket;auto status=table;Device d=gpu.device;
                @synchronized(status->guard){ticket=++status->requested;}
                waiting=true;
                dispatch_async(photoQueue,^{
                    @autoreleasepool{
                        @synchronized(status->guard){if(status->requested!=ticket)return;}
                        Tex value=readPhoto(d,name);
                        @synchronized(status->guard){
                            if(status->requested==ticket){status->failed=!value;status->full=value;}
                        }
                    }
                });
                return pano;
            }
        }
        pano=readPhoto(gpu.device,name);
        check(pano!=nil,"缺少相片 "+key);return pano;
    }
    void overlay(Command cmd,Tex target,Tex hud,V4 effect={},Tex worldImage=nil,const Frame* frame=nullptr){
        V4 lens={};
        if(frame&&frame->lensFocus>0.f&&frameNum>0&&!worldImage){
            // A 36 mm horizontal gate, with the same FOV and f-stop as the Blender camera.
            float focal=.018f/frame->cam.tangent(),focus=frame->lensFocus;
            float radius=width*focal*focal/(.072f*frame->lensStop*std::max(.1f,focus-focal));
            lens={focus,std::min(radius,width/143.f),1.f/width,1.f/height};
            // The last world pass has finished sampling the river / mirrors.
            // Reuse these two half-size attachments until the next frame.
            auto lensPass=[&](Pass state,Tex out,Tex input){
                auto lensEncoder=[cmd renderCommandEncoderWithDescriptor:renderPass(out)];
                [lensEncoder setRenderPipelineState:state];
                [lensEncoder setFragmentTexture:history[(frameNum-1)&1] atIndex:0];
                [lensEncoder setFragmentTexture:input atIndex:1];
                [lensEncoder setFragmentBytes:&lens length:sizeof(lens) atIndex:0];
                [lensEncoder drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
                [lensEncoder endEncoding];
            };
            lensPass(prepareLens,reflAttr,black);
            lensPass(softLens,refl,reflAttr);
        }
        auto en=[cmd renderCommandEncoderWithDescriptor:renderPass(target)];
        [en setRenderPipelineState:composite];[en setFragmentTexture:worldImage?worldImage:(output?:black) atIndex:0];[en setFragmentTexture:hud?:black atIndex:1];
        [en setFragmentBytes:&effect length:sizeof(effect) atIndex:0];
        [en setFragmentTexture:lens.x>0?history[(frameNum-1)&1]:black atIndex:2];
        [en setFragmentTexture:lens.x>0?refl:black atIndex:3];
        [en setFragmentBytes:&lens length:sizeof(lens) atIndex:1];
        [en drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];[en endEncoding];
    }
    void capture(NSString *filename,Tex tex=nil){
        Tex t=tex?:output;size_t row=(t.width*4+255)&~size_t(255);
        auto buf=gpu.buffer(row*t.height);auto cmd=[gpu.queue commandBuffer];auto blit=[cmd blitCommandEncoder];
        [blit copyFromTexture:t sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0) sourceSize:MTLSizeMake(t.width,t.height,1) toBuffer:buf destinationOffset:0 destinationBytesPerRow:row destinationBytesPerImage:row*t.height];
        [blit endEncoding];gpu.checkDone(cmd);
        auto rgb=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);auto ctx=CGBitmapContextCreate(buf.contents,t.width,t.height,8,row,rgb,kCGImageAlphaNoneSkipFirst|kCGBitmapByteOrder32Little);
        auto img=CGBitmapContextCreateImage(ctx);NSBitmapImageRep*rep=[[NSBitmapImageRep alloc]initWithCGImage:img];
        auto data=[rep representationUsingType:NSBitmapImageFileTypePNG properties:@{}];check([data writeToFile:filename atomically:YES],"无法写入截图");
        CGImageRelease(img);CGContextRelease(ctx);CGColorSpaceRelease(rgb);
    }
};
