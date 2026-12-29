#pragma once
// Six control points per strand. The root IDs are absolute vertices in
// the source costume. This pass runs only with a close portrait lens.
struct PortraitHair{
    struct Entry {uint32_t mesh,begin,first,count;};
    static constexpr size_t stride=80;
    Entry entries[4]={};
    Buf guides=nil;
    void load(GPU& gpu,World& w){
        NSString* name=file(w.era?@"Groom-modern.raw":@"Groom-old.raw");
        if(![NSFileManager.defaultManager fileExistsAtPath:name])return;
        NSData* fileData=readData(name);
        const auto* h=static_cast<const uint32_t*>(fileData.bytes);
        static_assert(sizeof(Entry)==16);
        check(fileData.length>=80 && h[0]==0x52494148 && h[1]==1 && h[2]==stride &&
              fileData.length==80+stride*h[3],"portrait guides");
        memcpy(entries,h+4,sizeof(entries));
        for(const auto& e:entries){
            check(e.mesh<w.models.size()&&w.models[e.mesh].begin==int(e.begin)&&
                uint64_t(e.first)+e.count<=h[3],"portrait costume range");
            uint32_t end=e.begin+w.models[e.mesh].count;
            for(uint32_t k=e.first;k<e.first+e.count;++k){
                const auto* root=h+20+k*20;
                for(int v=0;v<3;v++)if(root[v]<e.begin||root[v]>=end)
                    throw std::runtime_error("invalid strand root");
            }
        }
        guides=gpu.bytes(h+20,fileData.length-80);
        fprintf(stderr,"PORTRAIT era=%d guides=%u\n",w.era,h[3]);
    }
    uint32_t draw(Draw en,Pass pipeline,Frame& f)const{
        if(!guides||f.lensFocus<=0.f||f.quality==0)return 0;
        for(uint32_t slot=f.fixedPrefix;slot<f.items.size();++slot){
            const auto& obj=f.items[slot];
            if(!obj.visible||obj.key/4096!=991)continue;
            for(const auto& e:entries)if(int(e.mesh)==obj.mesh){
                [en setRenderPipelineState:pipeline];
                [en setVertexBuffer:f.world->vertices offset:0 atIndex:0];
                [en setVertexBuffer:guides offset:e.first*stride atIndex:4];
                [en setVertexBytes:&slot length:sizeof(slot) atIndex:5];
                [en drawPrimitives:MTLPrimitiveTypeTriangleStrip vertexStart:0 vertexCount:12 instanceCount:e.count];
                return e.count;
            }
        }
        return 0;
    }
};
