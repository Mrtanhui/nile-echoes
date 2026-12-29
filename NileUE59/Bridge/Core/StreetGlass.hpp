#pragma once
// Direct hit lighting reuses glassTraced in Light.metal. Only immobile geometry
// is baked here. Animated vehicles must not leave phantom reflections behind.
struct StreetGlass {
    struct Point3 { float x,y,z; };
    struct Face { __fp16 x,y,z; uint16_t material; };
    static_assert(sizeof(Face)==8 && sizeof(Point3)==12);
    id<MTLAccelerationStructure> scene=nil;
    Buf face=nil;
    Pass pass=nil,coat=nil;
    unsigned uses=0;
    bool enabled=true;
    void build(GPU &gpu,World &w) {
        if(!w.era||!gpu.device.supportsRaytracingFromRender)return;
        try {
            vector<Point3> triangle;
            vector<Face> faces;
            const V3 centre={355,-231,3};
            auto palette=static_cast<const Surface*>(w.surfaces.contents);
            for(int oid:w.fixed){
                const Object &obj=w.objects[oid];
                const Model &m=w.models[obj.mesh];
                if(m.glass||m.hair||m.type==1||m.type==2||m.type==3||m.type==4||m.type==10||m.type==13)continue;
                float gap=simd_distance(point(obj.matrix,m.center),centre)-m.radius*std::max({simd_length(obj.matrix.columns[0].xyz),simd_length(obj.matrix.columns[1].xyz),simd_length(obj.matrix.columns[2].xyz)});
                if(gap>140)continue;
                Buf vb=m.extension?w.exVertices:w.vertices;
                Buf ib=m.extension?w.exIndices:w.indices;
                int lod=(m.type==11&&gap<50)?1:2;
                if(!vb||!ib||!m.length[lod]||4ull*(m.first[lod]+m.length[lod])>ib.length)continue;
                auto indices=(const uint32_t*)ib.contents+m.first[lod];
                const auto bytes=(const uint8_t*)vb.contents;
                for(uint32_t k=0;k+2<m.length[lod];k+=3){
                    V3 v[3];unsigned material=0;bool valid=true;
                    for(int j=0;j<3;j++){
                        size_t offset=(size_t(m.begin)+indices[k+j])*24;
                        if(offset+24>vb.length){valid=false;break;}
                        const auto p=(const float*)(bytes+offset);
                        v[j]=point(obj.matrix,V3{p[0],p[1],p[2]});
                        if(!j)material=*(const uint16_t*)(bytes+offset+20);
                    }
                    if(!valid||(material+1)*sizeof(Surface)>w.surfaces.length||(int(palette[material].data.z)&512))continue;
                    V3 normal=simd_cross(v[1]-v[0],v[2]-v[0]);
                    float area2=simd_length_squared(normal);
                    if(!(area2>(m.type==5?.000009f:.000001f)))continue;
                    if(simd_distance_squared((v[0]+v[1]+v[2])/3.f,centre)>190.f*190.f&&area2<20000.f)continue;
                    normal=simd_normalize(normal);
                    for(auto x:v)triangle.push_back({x.x,x.y,x.z});
                    faces.push_back({(__fp16)normal.x,(__fp16)normal.y,(__fp16)normal.z,uint16_t(material)});
                }
            }
            check(!faces.empty(),"empty street mesh");
            Buf positions=gpu.bytes(triangle.data(),triangle.size()*sizeof(Point3));
            Buf props=gpu.bytes(faces.data(),faces.size()*sizeof(Face));
            auto geom=[MTLAccelerationStructureTriangleGeometryDescriptor descriptor];
            geom.vertexBuffer=positions;geom.vertexStride=12;geom.vertexFormat=MTLAttributeFormatFloat3;
            geom.triangleCount=faces.size();geom.opaque=YES;
            auto desc=[MTLPrimitiveAccelerationStructureDescriptor descriptor];
            desc.geometryDescriptors=@[geom];
            auto size=[gpu.device accelerationStructureSizesWithDescriptor:desc];
            auto accel=[gpu.device newAccelerationStructureWithSize:size.accelerationStructureSize];
            check(accel!=nil,"no acceleration memory");
            Buf scratch=gpu.buffer(size.buildScratchBufferSize);
            Command cmd=[gpu.queue commandBuffer];
            auto enc=[cmd accelerationStructureCommandEncoder];check(enc!=nil,"no acceleration encoder");
            [enc buildAccelerationStructure:accel descriptor:desc scratchBuffer:scratch scratchBufferOffset:0];
            Buf compact=gpu.buffer(16);
            [enc writeCompactedAccelerationStructureSize:accel toBuffer:compact offset:0];
            [enc endEncoding];gpu.checkDone(cmd);
            // The fixed city is built once. Discard acceleration scratch storage
            // and compact it if the Metal driver offers a smaller resident size.
            scratch=nil;positions=nil;
            auto desired=*static_cast<const uint32_t*>(compact.contents);
            if(desired>0&&desired<size.accelerationStructureSize){
                auto small=[gpu.device newAccelerationStructureWithSize:desired];
                if(small){
                    Command squeeze=[gpu.queue commandBuffer];
                    auto copy=[squeeze accelerationStructureCommandEncoder];
                    [copy copyAndCompactAccelerationStructure:accel toAccelerationStructure:small];
                    [copy endEncoding];[squeeze commit];[squeeze waitUntilCompleted];
                    if(!squeeze.error)accel=small;
                }
            }
            pass=gpu.pipeline(@"worldVertex",@"glassTraced",half4fmt,half4fmt,true);
            scene=accel;face=props;
            fprintf(stderr,"GLASS ready %zu static triangles, %.2f -> %.2f MiB\n",faces.size(),
                double(size.accelerationStructureSize)/1048576.,double(accel.size)/1048576.);
            coat=gpu.pipeline(@"worldVertex",@"paintTraced",half4fmt,half4fmt,true);
        }catch(const std::exception &e){fprintf(stderr,"GLASS fallback %s\n",e.what());}
    }
    bool bind(Draw encoder){
        if(!enabled||!pass||!scene||!face)return false;
        [encoder setFragmentAccelerationStructure:scene atBufferIndex:4];
        [encoder setFragmentBuffer:face offset:0 atIndex:5];uses++;return true;
    }
};
