#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <cstdint>
#include <cmath>
#include <memory>

// Only the scene resolution is variable. Text and overlays keep their own
// resolution. Ultra uses the full selected target. The Metal command buffers
// may overlap; elapsed work above budget alone need not mean a missed frame.
struct FramePacing {
    struct Completion {
        // Producer in the pool completion lock. A single packed value carries
        // both metrics to the game thread without stalling either thread.
        static constexpr size_t window=24;
        std::array<double,window> finished{};
        size_t count=0;
        double last=0;
        std::atomic<uint64_t> sample{0};
        void finish(double start,double end,double scale){
            if(!(end>start&&start>0.&&end>last&&std::isfinite(end)))return;
            if(end-last>.25)count=0;
            last=end;
            double work=(end-start)*1000.*scale;
            if(work<=.01||work>5000.)return;
            double interval=0.;
            if(count>=window){
                const double startTime=finished[count%window];
                const double unit=1000.*scale/window;
                interval=(end-startTime)*unit;
                if(interval>17.14){
                    // A single pause must not create 24 votes to reduce the
                    // resolution. Cap the largest gap at the second largest
                    // for the control signal only. Leave the raw traces intact.
                    double top=0.,next=0.,prior=startTime;
                    for(size_t i=1;i<=window;i++){
                        double current=i==window?end:finished[(count+i)%window];
                        double dt=current-prior;prior=current;
                        if(dt>=top){next=top;top=dt;}
                        else next=std::max(next,dt);
                    }
                    interval-=(top-next)*unit;
                }
            }
            finished[count++%window]=end;
            auto micros=[](double milliseconds){return uint64_t(std::min(milliseconds,100.)*1000.+.5);};
            sample.store(micros(work)|(micros(interval)<<32),std::memory_order_relaxed);
        }
    };
    std::shared_ptr<Completion> completion=std::make_shared<Completion>();
    int quality=-1,level=0,dwell=0,slow=0,light=0;
    float average=0;
    int lastEra=-1,settle=0,entryWidth=1536;
    void reset(int q){
        quality=q;level=0;average=0;slow=light=dwell=settle=0;lastEra=-1;
        // Discard all samples still in flight for the previous preset.
        completion=std::make_shared<Completion>();
    }
    void observe(float ms,float gap){
        if(quality<0||quality>1||!(ms>0.f))return;
        ms=std::min(ms,50.f);
        average=average>0.f?.90f*average+.10f*ms:ms;
        if(dwell){--dwell;return;}
        // Both times are scaled to a 60 Hz budget. Require sustained evidence
        // that completion is slipping, or a serious overload. This avoids
        // lowering image quality solely because the GPU has clocked down.
        bool pressure=(gap>17.14f&&average>14.4f&&ms>14.15f)||(average>22.5f&&ms>19.f);
        slow=pressure?slow+1:std::max(0,slow-2);
        bool spare=gap>0.f&&gap<17.17f&&average<15.25f;
        light=spare?light+1:std::max(0,light-4);
        int last=quality==0?2:4;
        if(level<last&&slow>=10){
            level=std::min(last,level+(average>25.f&&ms>24.f?2:1));
            dwell=36;
        }else if(level>0&&light>=120){
            --level;dwell=72;
        }else return;
        average=0;slow=light=0;
    }
    // Rebuilding both shadow maps and warming the two disjoint sets of
    // geometry and textures can fill the queue before adaptive feedback arrives.
    // Ease the initial scene cost for a fraction of a second across eras.
    // Keep the text raster, photo mode and fixed high-quality path untouched.
    void transition(int era,bool active,int hz,int width,bool portrait){
        if(!active||quality!=1||hz!=60||portrait||entryWidth<=0||width<=entryWidth){
            settle=0;
            if(active)lastEra=era;
            return;
        }
        if(lastEra>=0&&era!=lastEra){
            // An old low-cost interval is not a usable predictor for Cairo.
            // Retain the established resolution if already under load.
            completion=std::make_shared<Completion>();
            average=0;slow=light=0;
            settle=era==1?14:6;
        }else if(settle>0){
            if(--settle==0){
                completion=std::make_shared<Completion>();
                average=0;slow=light=0;
            }
        }
        lastEra=era;
    }
    void update(int q,bool playing,bool cameraCut=false){
        if(quality!=q)reset(q);
        else if(playing&&cameraCut&&!settle){
            // A cut invalidates the old feedback. Keep any downscale
            // already required by the device until new measurements arrive.
            completion=std::make_shared<Completion>();
            average=0;slow=light=0;
        }
        if(playing&&quality<2&&!settle){
            uint64_t pair=completion->sample.exchange(0,std::memory_order_relaxed);
            observe(.001f*uint32_t(pair),.001f*uint32_t(pair>>32));
        }
    }
    struct Size{int w,h;};
    Size scene(int w,int h,bool testing)const {
        if(testing||quality==2)return {w,h};
        constexpr int balanced[]={1920,1792,1664,1536,1376};
        constexpr int lightPreset[]={1200,1120,1056};
        int maxW=quality==0?lightPreset[level]:balanced[level];
        if(settle&&quality==1)maxW=std::min(maxW,lastEra==1?entryWidth:std::max(entryWidth,1664));
        if(w<=maxW)return {w,h};
        return {maxW,std::max(2,2*int(std::lround(.5*double(h)*maxW/w)))};
    }
};
