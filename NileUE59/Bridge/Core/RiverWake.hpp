#pragma once
// Track the stern in world space so that after a turn or a full stop the wake
// stays where the boat was. Only redraw foam in the (small) affected patch.
struct RiverWake {
    static constexpr int Capacity=12;
    struct Track {
        V2 stern={};
        float speed=0, halfWidth=0;
        int id=-1;
        // x,y are water-plane intersections, z is the depth of the blade tip.
        V3 blade[2]{};
        bool rowing=false;
    };
    V4 samples[Capacity]{};
    V4 impacts[4]{};
    float lastDepth[2]{};
    int count=0,owner=-1;
    float last=0,stored=0;
    void prepare(const Track& boat,float time,Uniform& u) {
        if(boat.id<0||!std::isfinite(time)){
            count=0;owner=-1;return;
        }
        float gain=ease((boat.speed-.26f)/3.4f);
        V4 now={boat.stern.x,boat.stern.y,time,gain};
        if(owner!=boat.id||!count||time<last||time>last+1.f||
            simd_distance_squared(samples[0].xy,boat.stern)>36.f){
            count=1;stored=time;samples[0]=now;owner=boat.id;
            for(auto& v:impacts)v={};
            for(auto& z:lastDepth)z=0;
        }
        // Deposit a ring at each water entry. When the boat moves the rings
        // keep expanding at that location, including while the blades recover.
        int rings=0;
        if(boat.rowing)for(int j=0;j<2;j++){
            auto p=boat.blade[j];
            float immersion=ease((p.z+.015f)/.098f);
            if(p.z>.008f&&lastDepth[j]<=.008f){
                impacts[2*j+1]=impacts[2*j];
                float velocity=(p.z-lastDepth[j])/std::max(.0083f,time-last);
                impacts[2*j]={p.x,p.y,time,.32f+.68f*ease(velocity/1.12f)};
            }
            if(immersion>.001f)u.ripples[rings++]={p.x,p.y,-1.f,immersion*(.31f+.69f*gain)};
            lastDepth[j]=p.z;
        }
        for(const auto& v:impacts)if(v.w>0.f&&time>=v.z&&time-v.z<1.34f)
            u.ripples[rings++]={v.x,v.y,time-v.z,v.w};
        u.wakeData.w=float(rings);
        u.track[0]=now;
        last=time;
        if(time-stored>.255f || count==1){
            count=std::min(count+1,Capacity);
            for(int k=count-1;k>0;k--)samples[k]=samples[k-1];
            stored=time;
        }
        samples[0]=now;
        float radius=0, active=0;
        while(count>1&&time-samples[count-1].z>3.1f)--count;
        for(int i=0;i<count;i++){
            u.track[i]=samples[i];
            active=std::max(active,samples[i].w);
            radius=std::max(radius,simd_distance_squared(boat.stern,samples[i].xy));
        }
        if(active<.001f||radius<.0016f)return;
        radius=sqrtf(radius)+6+boat.halfWidth;
        u.wakeData=V4{float(count),boat.halfWidth,radius*radius,float(rings)};
    }
};
