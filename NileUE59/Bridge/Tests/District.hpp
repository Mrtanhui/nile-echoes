#pragma once
#include "../Core/Game.hpp"
namespace Checks{
inline int district(NSString *dest){
    Game g;g.configure(dest);g.freeExplore();int faults=0,count=0;
    for(int e=0;e<2;++e){
        for(const auto& r:g.map.rooms[e]){
            ++count;
            V2 facing={0.f,r.facing};
            V2 street=r.door-facing*1.26f;
            V2 center=r.door+facing*std::min(3.f,r.depth*.61f);
            if(g.map.solid(e,street))street=g.nearbyGround(e,street,.788);
            g.warp(street,angle(facing),e);
            auto path=[&](V2 a,V2 b){
                g.pathfind.clear();g.leg=0;
                bool ok=g.search(a,b,.293);
                return ok&&!g.pathfind.empty()&&distance(g.pathfind.back(),b)<.414f;
            };
            bool in=path(street,center),out=path(center,street);
            int open=0,hits=0;
            for(int i=-15;i<=15;i++){
                bool clear=true;
                for(int j=-9;j<24;j++){
                    V2 p=r.door+V2{i*.042f,j*.071f*r.facing};
                    clear&=!g.map.solid(e,p)&&fabsf(g.height(p)-r.z)<.254f;
                }
                if(clear)open++;
            }
            for(int i=-9;i<=26;i++){
                auto p=r.door+V2{.0f,i*.119f*r.facing};
                if(g.map.solid(e,p)||fabsf(g.height(p)-r.z)>.307f)hits++;
            }
            g.pos=vec(center,r.z);bool indoor=g.inside()&&g.inside()->key==r.key;
            bool valid=in&&out&&indoor&&open>=12;
            fprintf(stderr,"%s era%d %-11s · enter %d exit %d camera %d free-strip %.2fm axisHits=%d\n",
                    valid?"OK":"BAD",e,r.key.c_str(),in,out,indoor,open*.042,hits);
            if(!valid)faults++;
        }
    }
    if(faults||count!=36)return 2;
    fprintf(stderr,"PASS %d rooms · two-way pathfinding · interior cameras\n",count);return 0;
}
}
