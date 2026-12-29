#include "../Bridge/Core/FramePacing.hpp"
#include <cassert>
#include <cstdio>
int main(){
    for(int rate:{30,40,60}){
        FramePacing control;
        control.reset(1);
        double end=100,period=1./rate;
        auto frames=[&](int n,double busy,double gap){
            for(int i=0;i<n;i++){
                end+=period*gap;
                control.completion->finish(end-period*busy,end,rate/60.);
                control.update(control.quality,true);
            }
        };
        // Long but overlapping command buffers on a GPU in low power mode.
        frames(300,1.12,1.0);assert(control.level==0);
        frames(1,3.,3.);frames(200,.72,1.);
        assert(control.level==0);
        // A one-time interruption followed by close-to-budget frames.
        frames(70,.97,1.);frames(1,2.40,2.40);frames(60,.97,1.);
        assert(control.level==0);
        auto oldShot=control.completion;
        control.update(1,true,true);
        oldShot->finish(end,end+.11,rate/60.);
        assert(control.completion!=oldShot&&control.completion->sample.load()==0);
        frames(42,1.18,1.14);assert(control.level>0);
        int limited=control.level;
        control.update(1,true,true);
        assert(control.level==limited);
        frames(300,1.04,1.11);assert(control.level==4);
        assert(control.scene(1920,1080,false).w==1376);
        assert(control.scene(1280,720,false).w==1280);
        frames(1100,.72,1.);assert(control.level==0);
        frames(16,2.,2.);assert(control.level>=2);
        auto old=control.completion;
        control.reset(2);
        old->finish(end,end+1.,rate/60.);
        frames(320,2.,2.);assert(!control.level);
        assert(control.scene(2560,1440,false).w==2560);
        control.reset(0);
        frames(240,2.,2.);assert(control.level==2);
        assert(control.scene(1920,1080,false).w==1056);
        frames(520,.65,1.);assert(control.level==0);
        assert(control.scene(1920,1080,false).w==1200);
        control.reset(1);
        control.transition(0,true,rate,1920,false);
        assert(control.scene(1920,1080,false).w==1920);
        auto oldEra=control.completion;
        control.transition(1,true,rate,1920,false);
        oldEra->finish(end,end+.25,rate/60.);
        assert(control.scene(1920,1080,false).w==(rate==60?1536:1920));
        assert(control.scene(1920,1080,true).w==1920);
        for(int i=0;i<14;i++){control.update(1,true);control.transition(1,true,rate,1920,false);}
        assert(control.settle==0&&control.scene(1920,1080,false).w==1920);
        control.transition(0,true,rate,1920,false);
        assert(control.scene(1920,1080,false).w==(rate==60?1664:1920));
        control.transition(1,true,rate,1920,true);
        assert(!control.settle);
        control.transition(0,true,rate,1280,false);assert(!control.settle);
        control.reset(2);control.transition(1,true,rate,2560,false);assert(!control.settle);
        printf("PASS %d Hz: overlapping, spike, sustained, recovery, preset change, native size, era transitions and portraits\n",rate);
    }
}
