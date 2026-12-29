#pragma once
// After the glass BVH and culling catalog have read the authoring stream,
// compact the drawable indices without changing any triangle or its ordering.
// Shared LODs keep sharing a byte range. Old starts remain the basis for
// culling, and extra geometry and split windows stay in their own buffers.
inline void compactIndices(GPU& gpu,World& world){
    const bool enabled=getenv("NILE_WIDE_INDICES")==nullptr;
    struct Slice {uint32_t count=0,offset=0;};
    std::map<std::pair<uint32_t,bool>,Slice> items;
    for(auto& model:world.models){
        model.narrow=enabled&&!model.extension&&model.count>0&&model.count<=65535;
        for(int k=0;k<3;k++){
            auto first=model.first[k],count=model.length[k];
            model.byteOffset[k]=first*4;
            if(!enabled||model.extension||!count)continue;
            check((uint64_t(first)+count)*4<=world.indices.length,"source index range");
            auto& part=items[{first,model.narrow}];
            part.count=std::max(part.count,count);
        }
    }
    if(!enabled||items.empty())return;
    size_t bytes=0;
    for(auto& [key,part]:items){
        bytes=(bytes+3)&~size_t(3); // Metal index offsets stay 4-byte aligned.
        part.offset=uint32_t(bytes);
        bytes+=size_t(part.count)*(key.second?2:4);
    }
    bytes=(bytes+3)&~size_t(3);
    check(bytes<=UINT32_MAX,"packed index range");
    auto data=gpu.buffer(bytes);
    auto* output=static_cast<uint8_t*>(data.contents);
    const auto* input=static_cast<const uint32_t*>(world.indices.contents);
    const bool validate=getenv("NILE_VERIFY_INDICES")!=nullptr;
    for(const auto& [key,part]:items){
        const auto* source=input+key.first;
        auto* destination=output+part.offset;
        if(key.second){
            auto* packed=reinterpret_cast<uint16_t*>(destination);
            uint32_t high=0;
            for(uint32_t j=0;j<part.count;j++){
                high|=source[j];packed[j]=uint16_t(source[j]);
            }
            check(high<65536,"index precision");
            if(validate)check(std::equal(packed,packed+part.count,source),"packed index mismatch");
        }else{
            memcpy(destination,source,part.count*4ull);
            if(validate)check(memcmp(destination,source,part.count*4ull)==0,"wide index mismatch");
        }
    }
    for(auto& model:world.models)if(!model.extension){
        for(int k=0;k<3;k++)model.byteOffset[k]=model.length[k]?
            items.at({model.first[k],model.narrow}).offset:0;
    }
    fprintf(stderr,"INDICES era=%d %lu -> %lu bytes (%zu ranges%s)\n",world.era,
        (unsigned long)world.indices.length,(unsigned long)data.length,items.size(),validate?", verified":"");
    world.indices=data;
}
