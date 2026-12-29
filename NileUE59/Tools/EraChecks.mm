// Pixel-level regression for image reuse across changes of internal size.
// Exercise the real Metal resources and command submission. Nothing is presented.
#include "Game.hpp"
#include "EraResidency.hpp"
#include <cstdio>
#include <memory>
#include <vector>
using Bytes=std::vector<unsigned char>;
struct ErrorRange {
    uint64_t n=0,bad=0,absolute=0,moreThanTwo=0; int peak=0;
    void one(const Bytes&a,const Bytes&b){
        check(a.size()==b.size(),"buffer shape");n+=a.size();
        for(size_t j=0;j<a.size();++j){
            int d=abs(int(a[j])-int(b[j]));
            bad+=(d!=0);absolute+=d;moreThanTwo+=(d>2);peak=std::max(peak,d);
        }
    }
};
// Nonidentical shading on successive runs occurs even on fresh uncached
// targets. Report every single-run delta as well as the persistent changes.
static Bytes median5(const Bytes* a){
    Bytes dst(a[0].size());
    for(size_t i=0;i<dst.size();++i){
        unsigned char x[]={a[0][i],a[1][i],a[2][i],a[3][i],a[4][i]};
        auto cmp=[&](int p,int q){
            auto l=std::min(x[p],x[q]),h=std::max(x[p],x[q]);x[p]=l;x[q]=h;
        };
        cmp(0,1);cmp(3,4);cmp(2,4);cmp(2,3);cmp(1,4);cmp(0,3);cmp(0,2);cmp(1,3);cmp(1,2);
        dst[i]=x[2];
    }
    return dst;
}
static Bytes render(Renderer& r,Frame& f,EraResidency& coast,int width, Bytes& geometry,bool verify){
    coast.resize(r,width,width*9/16);
    check(r.width==width&&r.height==width*9/16&&r.previousEra==-1,"target reuse");
    auto cmd=[r.gpu.queue commandBuffer];
    coast.bind(cmd);r.encode(f,cmd);
    check(r.u.temporal.z==0,"history leaked from old view");
    Tex t=r.output;
    const size_t row=t.width*4;
    check(t.width==width&&row%256==0,"readback alignment");
    auto b=r.gpu.buffer(row*t.height);
    auto copy=[cmd blitCommandEncoder];
    [copy copyFromTexture:t sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0)
        sourceSize:MTLSizeMake(t.width,t.height,1) toBuffer:b destinationOffset:0
        destinationBytesPerRow:row destinationBytesPerImage:row*t.height];
    const size_t bytes=row*t.height;
    auto state=r.gpu.buffer(bytes*3);
    for(int j=0;j<2;j++){
        Tex layer=j?r.attr:r.depth;
        auto pitch=row*(j+1);
        [copy copyFromTexture:layer sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0)
             sourceSize:MTLSizeMake(t.width,t.height,1) toBuffer:state destinationOffset:bytes*j
             destinationBytesPerRow:pitch destinationBytesPerImage:pitch*t.height];
    }
    [copy endEncoding];r.gpu.checkDone(cmd);
    if(verify){
        auto* layer=(unsigned char*)state.contents;
        if(geometry.empty())geometry.assign(layer,layer+bytes*3);
        else check(geometry.size()==bytes*3&&!memcmp(geometry.data(),layer,bytes*3),"geometry or attributes changed");
    }
    auto ptr=(unsigned char*)b.contents;
    return std::vector<unsigned char>(ptr,ptr+row*t.height);
}
int main(int argc,char** argv){
    @autoreleasepool{
        if(argc!=3)return 64;
        try{
            root=ns(argv[1]);
            Renderer r;Game g;EraResidency coast;
            g.configure([ns(argv[2]) stringByAppendingString:@"/TestProfile"]);
            g.settings.sound=false;g.settings.quality=1;
            for(int k:{1,0}){r.load(k);g.link(r.world[k]);}
            for(int k=0;k<3;k++)r.skyFor(k);
            coast.start(r,false);
            check(!coast.holding&&!coast.hint,"unavailable fallback");
            g.showTitle();g.hero=g.preferred=0;
            std::unique_ptr<Frame> scenes[2];
            for(int k:{1,0}){
                g.pilotSpot(k?7:8);g.day=k?2:1;g.fade=0;g.tick(1.f/60.f);
                check(g.era==k,"era fixture");
                scenes[k]=std::make_unique<Frame>(r.world[k]);
                g.present(*scenes[k],1.f/60.f);
                // Deliberately omit the explicit cut flag to test automatic reset.
                scenes[k]->cut=false;
            }
            struct Sample{int w,era;};
            constexpr Sample lens[]={{1920,1},{1664,0},{1920,0},{1536,1},{1920,1},{1664,0},
                                    {1536,1},{1664,1},{1920,0},{1536,0},{1920,1},{1664,0}};
            constexpr int Count=std::size(lens),Repeats=5;
            Bytes reference[Count],values[Count][Repeats],geometry[Count],cold[Count];
            ErrorRange raw[4],stable[4],start;
            int reused=0,returned=0;
            for(int group=-1;group<4;group++){
                // -1 first load, 0 reference, 1 repeat without reuse,
                // 2 normal reuse, 3 reuse following the warning sequence.
                if(group==2){
                    coast.start(r,true);
                    if(!coast.holding){fprintf(stderr,"SKIP: no residency budget on this device.\n");return 77;}
                }
                if(group==3){
                    // Inject synthetic status only in this test process. Never
                    // allocate extra memory to provoke a system warning.
                    auto signal=coast.signals;
                    check(signal->state.load()==0,"test interrupted by actual system pressure");
                    signal->receive(DISPATCH_MEMORYPRESSURE_WARN);
                    coast.active(true,10);coast.active(true,600);
                    check(!coast.holding&&!coast.spare[0].scene&&!coast.spare[1].scene,"release on pressure");
                    signal->receive(DISPATCH_MEMORYPRESSURE_NORMAL);
                    coast.active(true,601);coast.active(true,630.9);
                    check(!coast.holding,"premature restart");
                    signal->receive(DISPATCH_MEMORYPRESSURE_CRITICAL|DISPATCH_MEMORYPRESSURE_NORMAL);
                    coast.active(true,635);
                    check(!coast.holding,"ambiguous status remains suspended");
                    signal->receive(DISPATCH_MEMORYPRESSURE_NORMAL);
                    coast.active(false,640);coast.active(false,675);
                    check(!coast.holding,"recovery in background");
                    coast.active(true,676);check(coast.holding,"resume on active tick");
                    signal->receive(DISPATCH_MEMORYPRESSURE_WARN);
                    signal->receive(DISPATCH_MEMORYPRESSURE_NORMAL);
                    coast.active(true,678);coast.active(true,707);
                    check(!coast.holding,"missed warning between two ticks");
                    coast.active(true,708);
                    check(coast.holding,"normal release and recovery");
                    check(EraResidency::fits(100,50,25)&&!EraResidency::fits(100,51,25)
                            &&!EraResidency::fits(100,50,26)&&!EraResidency::fits(0,1,1)
                            &&!EraResidency::fits(100,0,0),"recovery budget guard");
                }

                for(int pass=0;pass<(group<0?1:Repeats);++pass){
                    r.previousEra=-1;r.shadowEra=-1;r.environmentEra=-1;r.frameNum=0;
                    r.previousSolar=-1;r.environmentDay=-1;r.shadowDay=-1;r.wake={};
                    r.prev.clear();r.u=Uniform{};
                    for(int& slot:r.resident)slot=-1;
                    *static_cast<V4*>(r.meter.contents)=V4{1,0,0,0};
                    int i=0;
                    for(const auto&s:lens)@autoreleasepool {
                        int h=s.w*9/16;
                        Tex expected=nil;
                        if(group>=2)for(const auto& x:coast.spare)if(x.matches(s.w,h))expected=x.scene;
                        auto instance=*scenes[s.era];
                        auto frame=render(r,instance,coast,s.w,geometry[i],group>=0);
                        if(expected){
                            check(r.scene==expected,"cache identity");
                            if(!pass){if(group==3)++returned;else ++reused;}
                        }
                        if(group<0)cold[i]=std::move(frame);
                        else values[i][pass]=std::move(frame);
                        ++i;
                    }
                }
                if(group<0)continue;
                for(int i=0;i<Count;++i){
                    auto med=median5(values[i]);
                    if(group==0){ reference[i]=med;start.one(cold[i],med); }
                    stable[group].one(reference[i],med);
                    for(auto& shot:values[i])raw[group].one(shot,reference[i]);
                }
                auto& e=raw[group];auto& m=stable[group];
                fprintf(stderr,"SERIES %d raw %llu/%llu delta %llu peak %d, median %llu/%llu peak %d\n",group,
                      (unsigned long long)e.bad,(unsigned long long)e.n,(unsigned long long)e.absolute,e.peak,
                      (unsigned long long)m.bad,(unsigned long long)m.n,m.peak);
            }
            check(reused>=9&&returned>=9,"target cache count");
            check(coast.spare[0].scene&&coast.spare[1].scene,"two entry limit");
            coast.active(false);
            check(!coast.holding&&!coast.spare[0].scene&&!coast.spare[1].scene,"dormant release");
            coast.active(true);check(coast.holding,"reactivate");
            coast.resize(r,1536,864);coast.resize(r,1920,1080);
            coast.resize(r,2560,1440);
            check(!coast.spare[0].scene&&!coast.spare[1].scene,"large screen fallback");
            coast.resize(r,1920,1080);coast.resize(r,1536,864);
            // Inject the in-process warning flag. Never apply real memory pressure.
            coast.signals->receive(DISPATCH_MEMORYPRESSURE_WARN);coast.active(true);coast.active(true);
            check(!coast.holding&&!coast.spare[0].scene&&!coast.spare[1].scene,"warning release");
            printf("{\"frames\":%d,\"repeats\":%d,\"reused\":%d,\"resumed_reuses\":%d,\"channels\":%llu,"
                   "\"different\":%llu,\"absolute\":%llu,\"max\":%d,\"fallbacks\":true,\"initial_difference\":%llu,"
                   "\"initial_max\":%d,\"repeat_difference\":%llu,\"repeat_max\":%d,\"resumed_different\":%llu,"
                   "\"resumed_peak\":%d,\"geometry_matches\":%d,\"pressure_test\":\"simulated flags\",\"cooldown\":30,\"individual\":[",
                Count,Repeats,reused,returned,(unsigned long long)stable[2].n,
                (unsigned long long)stable[2].bad,(unsigned long long)stable[2].absolute,stable[2].peak,
                (unsigned long long)start.bad,start.peak,(unsigned long long)stable[1].bad,stable[1].peak,
                (unsigned long long)stable[3].bad,stable[3].peak,Count*(4*Repeats-1));
            const char* label[]={"reference","reference-repeat","cache","resumed"};
            for(int i=0;i<4;++i)printf("%s{\"path\":\"%s\",\"channels\":%llu,\"different\":%llu,\"above2\":%llu,\"absolute\":%llu,\"peak\":%d}",
                i?",":"",label[i],(unsigned long long)raw[i].n,(unsigned long long)raw[i].bad,
                (unsigned long long)raw[i].moreThanTwo,(unsigned long long)raw[i].absolute,raw[i].peak);
            printf("]}\n");
            for(int i=0;i<4;++i){
                check(raw[i].n==stable[i].n*Repeats&&raw[i].absolute*1000<raw[i].n,"single pass mean channel delta");
                check(stable[i].n>0&&stable[i].absolute*1000<stable[i].n&&stable[i].peak<=2,"persistent image change");
            }
            return 0;
        }catch(const std::exception& ex){fprintf(stderr,"ERROR %s\n",ex.what());return 4;}
    }
}
