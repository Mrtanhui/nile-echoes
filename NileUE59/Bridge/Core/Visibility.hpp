#pragma once
// Tighten the existing object bounds for broad plazas, sand, river and architecture.
// Ranges refer to the original triangle stream. No vertex moves, no index rewrite,
// no change in in-frustum tessellation and no per-frame allocation of geometry.
namespace NileSpatial {
struct Box {
    V3 center, extent;
};
struct Planes {
    V3 axis[5], magnitude[5], origin;
    float offset[5];
    int n;
    void plane(int j,V3 dir,float d) {
        axis[j]=dir; magnitude[j]=simd_abs(dir); offset[j]=d;
    }
    void camera(const Uniform& u,bool reflected=false) {
        origin=u.eye.xyz;
        V3 aim=u.aim.xyz,r=u.right.xyz,b=u.up.xyz;
        if(reflected){origin.z=-origin.z;aim.z=-aim.z;r.z=-r.z;b.z=-b.z;}
        // Keep the complete render footprint, including the jitter sequence and
        // the lower-resolution mirror pass, at the edge of the screen.
        float x=u.right.w*(1+4*u.viewport.z),y=u.up.w*(1+4*u.viewport.w);
        n=5;plane(0,aim,0);plane(1,x*aim+r,0);plane(2,x*aim-r,0);
        plane(3,y*aim+b,0);plane(4,y*aim-b,0);
    }
    void sun(Mat m) {
        Mat mt=simd_transpose(m);origin={};n=4;
        for(int k=0;k<2;++k){
            V4 row=mt.columns[k];
            plane(k*2,row.xyz,1.002f+row.w);
            plane(k*2+1,-row.xyz,1.002f-row.w);
        }
    }
    inline bool visible(const Box& b) const {
        V3 rel=b.center-origin;
        for(int k=0;k<n;++k)if(simd_dot(axis[k],rel)+offset[k]+simd_dot(magnitude[k],b.extent)<0)return false;
        return true;
    }
};
struct Piece {Box bounds; uint32_t first,count;};
struct Span {uint32_t start=0,count=0;};
struct Entry {
    Box bounds;
    Span streams[3]{};
    int key=0,mesh=0;
    bool still=false;
};
struct Catalog {
    vector<Entry> items;
    vector<Piece> pieces;
    void build(World& w) {
        items.clear();pieces.clear();items.resize(w.fixed.size());
        for(size_t slot=0;slot<w.fixed.size();slot++){
            int id=w.fixed[slot];const auto&obj=w.objects[id];
            const auto&m=w.models[obj.mesh];auto& rec=items[slot];
            if(m.pose>=0&&m.steps>0)continue;
            if((m.type>=1&&m.type<=4)||m.type==13||m.glass||m.hair)continue;
            // Leaf sway max measured analytically on each axis is under 14cm.
            float pad=m.type==5?.24f:m.type==10?.18f:.055f;
            const Mat& transform=obj.matrix;
            V3 e=(m.hi-m.lo)*.5f;
            rec.bounds={point(transform,m.center),simd_abs(transform.columns[0].xyz)*e.x+
                simd_abs(transform.columns[1].xyz)*e.y+simd_abs(transform.columns[2].xyz)*e.z+pad};
            rec.key=id+1;rec.mesh=obj.mesh;rec.still=m.type!=5&&m.type!=10;
            if(m.radius<1.85f||m.length[0]<3*2048)continue;
            Buf vb=m.extension?w.exVertices:w.vertices;
            Buf ib=m.extension?w.exIndices:w.indices;
            auto v=static_cast<const uint8_t*>(vb.contents);
            auto i=static_cast<const uint32_t*>(ib.contents);
            check(m.begin>=0&&m.count>=0&&24ull*(m.begin+m.count)<=vb.length,"vertex bounds");
            for(int lod=0;lod<3;++lod) {
                if(m.length[lod]<3*1536)continue;
                if(lod>0&&m.first[lod]==m.first[0]&&m.length[lod]==m.length[0]){
                    rec.streams[lod]=rec.streams[0];continue;
                }
                auto& span=rec.streams[lod];span.start=uint32_t(pieces.size());
                uint32_t stop=m.first[lod]+m.length[lod];
                check(stop*4ull<=ib.length&&m.length[lod]%3==0,"index bounds");
                const uint32_t block=3*(m.type==8||m.type==9||m.type==10?384:768);
                for(uint32_t start=m.first[lod];start<stop;start+=block){
                    uint32_t end=std::min(start+block,stop);
                    V3 low={1.e19f,1.e19f,1.e19f},high=-low;
                    for(uint32_t j=start;j<end;++j){
                        uint32_t idx=i[j];if(idx>=uint32_t(m.count))throw std::runtime_error("invalid local index");
                        const float* xyz=reinterpret_cast<const float*>(v+24ull*(idx+m.begin));
                        V3 p=point(transform,V3{xyz[0],xyz[1],xyz[2]});
                        low=simd_min(p,low);high=simd_max(p,high);
                    }
                    pieces.push_back({{(low+high)*.5f,(high-low)*.5f+pad},start,end-start});
                    ++span.count;
                }
            }
        }
    }
    inline const Entry* lookup(const Frame& f,int index) const {
        if(index>=f.fixedPrefix||size_t(index)>=items.size())return nullptr;
        const auto& entry=items[index];const auto& p=f.items[index];
        return entry.key==p.key&&entry.mesh==p.mesh?&entry:nullptr;
    }
};
struct DrawItem {int i;uint32_t offset,count;bool windows,narrow;};
using List=vector<DrawItem>;
// Depth and shadow passes still consume the complete original index range.
// Only split unpartitioned mobile meshes, never stationary spatial chunks.
inline void collectMobile(List& opaque,List& masked,int i,const Model& m,int lod){
    const uint32_t stride=m.narrow?2:4;
    const auto begin=m.maskedBegin[lod],end=m.maskedEnd[lod],total=m.length[lod];
    const auto emit=[&](List& list,uint32_t first,uint32_t len){
        if(len)list.push_back({i,m.byteOffset[lod]+first*stride,len,false,m.narrow});
    };
    emit(opaque,0,begin);
    emit(masked,begin,end-begin);
    emit(opaque,end,total-end);
}
// Collapse adjacent visible pieces back into a single indexed submission.
// Never merge over a culled piece or across model / material boundaries.
inline void collect(List& list,int i,const Model& m,int lod,const Catalog& db,
                    const Entry* entry,const Planes& plane,bool windows=false){
    uint32_t first=windows?m.windowStart[lod]:m.first[lod];
    uint32_t count=windows?m.windowCount[lod]:m.length[lod];
    if(!count)return;
    auto emit=[&](uint32_t start,uint32_t len){
        const bool narrow=!windows&&m.narrow;
        uint32_t offset=windows?start*4:m.byteOffset[lod]+(start-first)*(narrow?2u:4u);
        list.push_back({i,offset,len,windows,narrow});
    };
    if(entry){
        if(!plane.visible(entry->bounds))return;
        const auto& span=entry->streams[lod];
        if(!windows&&span.count){
            uint32_t start=0,len=0;
            for(uint32_t k=span.start,end=k+span.count;k<end;k++){
                const auto&part=db.pieces[k];
                if(plane.visible(part.bounds)){
                    if(!len)start=part.first;
                    len+=part.count;
                }else if(len){emit(start,len);len=0;}
            }
            if(len)emit(start,len);
            return;
        }
    }
    emit(first,count);
}
}
