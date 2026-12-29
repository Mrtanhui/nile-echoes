#include "Game.hpp"
#include <cstdio>
#include <functional>
#include <cstring>
// Deterministic lens and motion pass for renderer-only experiments. It measures
// real command buffer execution, not display intervals. The shipped app has a separate probe.
struct Sample {
    const char* name; int era,day,hero; V2 p;float yaw;int special;
};
static const Sample scenes[]={
    {"street",1,0,0,{340.2f,-230.27f},.22f,0},
    {"river",0,0,2,Jetty,PI/2,1},
    {"hero",1,0,3,{340.2f,-230.27f},.22f,2},
    {"night",1,2,1,{367.7f,-225.6f},PI/2,0},
    {"car",1,0,0,{337.08,-232.74},-.075f,3},
    {"dusk",0,1,0,Jetty,1.91f,4},
    {"stable",0,0,2,{250.69f,-238.11f},-2.99f,0},
    {"quay",0,2,0,Jetty,1.91f,0},
    {"desert",0,0,0,Jetty,PI,5},
    {"interior",1,0,0,{369.65872f,-241.62682f},0,6},
    {"street_sun",1,1,0,{340.2f,-230.27f},.22f,0},
    {"gallery",1,0,1,{367.7f,-225.6f},PI/2,0}
};
static Camera lens(const Sample& scene,Game& g,Camera cam){
    switch(scene.special){
        case 1: return Camera::look(V3{358,-228,3.4},V3{353,-211,0},76);
        case 2: {Mat m=place(g.pos,g.yaw);return Camera::look(point(m,V3{1.32f,1.01f,1.69f}),point(m,V3{0,0,1.42f}),49);}
        case 3: return Camera::look(V3{340.9,-232.06,3.4},V3{336.9,-234.55,2.95},56);
        case 4: return Camera::look(V3{361.38,-224.52,2.12},V3{330,-209,1.1},73);
        case 5: return Camera::look(V3{448,-265,67},V3{-366,-222,24},67);
    }
    return cam;
}
static double percentile(vector<double> values,float fraction){
    std::sort(values.begin(),values.end());
    return values.at(int((values.size()-1)*fraction));
}
#include "MotionBench.inl"
int main(int argc,char** argv){
    @autoreleasepool{
        if(argc!=7)return 64;
        try{
            root=ns(argv[1]);
            NSString* out=ns(argv[2]);
            int w=atoi(argv[3]),h=w*9/16,n=atoi(argv[4]),count=atoi(argv[5]),quality=atoi(argv[6]);
            bool moving=string(argv[5])=="motion";
            if(moving)count=6;
            check(w>0&&h>0&&n>=4&&count>0&&count<=int(std::size(scenes)),"dimensions");
            Renderer r;Game g;
            g.configure([out stringByAppendingString:@"/TestProfile"]);g.settings.quality=quality;
            for(int i:{1,0}){r.load(i);g.link(r.world[i]);}
#if NILE_CURRENT
            if(getenv("NILE_BENCH_NO_COAT")) r.glass.coat=nil;
            if(getenv("NILE_BENCH_NO_TRACE")) r.glass.enabled=false;
#endif
            r.resize(w,h);
            if(moving)return motionTest(r,g,out,n,quality);
            auto file=fopen([[out stringByAppendingString:@"/render.csv"]fileSystemRepresentation],"w");
            check(file,"csv");fprintf(file,"shot,index,ms_cpu,ms_gpu,calls,triangles,actors,era,day,w,h\n");
            for(int j=0;j<count;++j)@autoreleasepool{
                const auto& s=scenes[j];
                g.hero=s.hero;g.freeExplore();g.warp(s.p,s.yaw,s.era);g.t=7;g.day=s.day;g.fade=0;g.cut=true;
                if(s.special==6){g.camYaw=-PI/2;g.pitch=-.214f;}
                vector<double> gpu,cpu;
                for(int k=0;k<n;++k)@autoreleasepool{
                    double a=now();Frame f(r.world[s.era]);g.present(f,1.f/60);
                    f.cam=lens(s,g,f.cam);
                    auto cmd=[r.gpu.queue commandBuffer];
                    r.encode(f,cmd); double b=now();
                    r.gpu.checkDone(cmd);double ms=1000.*(cmd.GPUEndTime-cmd.GPUStartTime);
                    if(k>=n/3){gpu.push_back(ms);cpu.push_back(1000.*(b-a));}
                    fprintf(file,"%s,%d,%.4f,%.4f,%d,%zu,%zu,%d,%d,%d,%d\n",s.name,k,(b-a)*1000.,ms,r.calls,r.triangles,f.items.size(),s.era,s.day,w,h);
                }
                fflush(file);
                fprintf(stderr,"BENCH %s p50gpu=%.4f p95gpu=%.4f p50cpu=%.4f draws=%d triangles=%zu\n",s.name,percentile(gpu,.5),percentile(gpu,.95),percentile(cpu,.5),r.calls,r.triangles);
                if(!getenv("NILE_NO_IMAGES"))r.capture([out stringByAppendingPathComponent:ns(string(s.name)+".png")]);
            }
            fclose(file);
            return 0;
        }catch(const std::exception& e){fprintf(stderr,"ERROR %s\n",e.what());return 4;}
    }
}
