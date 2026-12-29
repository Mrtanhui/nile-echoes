#pragma once
// The player can cross eras in one simulation step. Ask Metal to prepare
// the immutable bindings in advance without pinning CPU pages, copying the
// meshes, or attaching anything to UE's shared command queue.
// The SDK handles the normal encoder bindings even when hints are unavailable.
struct EraResidency {
    id hint=nil;
    bool holding=false;
    dispatch_source_t pressure=nil;
    // Dispatch serializes events from this source. Only this small counter
    // crosses threads. The render owner acquires/releases resources itself.
    // A warning increments the epoch even if it is cleared between two ticks.
    struct Pressure {
        std::atomic<uint64_t> state{0};
        void receive(unsigned long bits){
            if(bits&(DISPATCH_MEMORYPRESSURE_WARN|DISPATCH_MEMORYPRESSURE_CRITICAL)){
                auto v=state.load(std::memory_order_relaxed);
                state.store((v&~uint64_t(1))+3,std::memory_order_release);
            }else if(bits&DISPATCH_MEMORYPRESSURE_NORMAL){
                state.fetch_and(~uint64_t(1),std::memory_order_release);
            }
        }
    };
    std::shared_ptr<Pressure> signals;
    uint64_t observed=0;
    double checkAfter=0;
    static constexpr double stableSeconds=30;
    static bool fits(uint64_t limit,uint64_t current,uint64_t requested){
        return requested && limit && current<=limit/2 && requested<=limit/4;
    }
    // Reuse only native small-window render targets and at most two old
    // sizes. A size change still clears the temporal match and cuts the lens.
    struct Targets {
        Tex scene=nil,attr=nil,depth=nil,toned=nil,histA=nil,histB=nil;
        Tex output=nil,refl=nil,reflAttr=nil,reflZ=nil,glare=nil;
        int w=0,h=0;
        void exchange(Renderer& r){
            using std::swap;
            swap(w,r.width);swap(h,r.height);
            swap(scene,r.scene);swap(attr,r.attr);swap(depth,r.depth);swap(toned,r.toned);
            swap(histA,r.history[0]);swap(histB,r.history[1]);swap(output,r.output);
            swap(refl,r.refl);swap(reflAttr,r.reflAttr);swap(reflZ,r.reflZ);swap(glare,r.glare);
            r.previousEra=-1;
        }
        bool matches(int x,int y)const{return scene&&w==x&&h==y;}
    };
    Targets spare[2];
    int next=0;
    void releaseTargets(){
        spare[0]=Targets{};spare[1]=Targets{};
        next=0;
    }
    void resize(Renderer&r,int w,int h){
        if(!holding){r.resize(w,h);return;}
        if(r.width==w&&r.height==h)return;
        auto accepted=[](int a,int b){return a>0&&b>0&&a<=1920&&b<=1280&&a*b<=1920*1080;};
        if(!accepted(w,h)||!accepted(r.width,r.height)){
            releaseTargets();r.resize(w,h);return;
        }
        for(int i=0;i<2;i++)if(spare[i].matches(w,h)){
            spare[i].exchange(r);next=1-i;return;
        }
        spare[next].exchange(r);next=1-next;
        r.resize(w,h);
    }
    void bind(Command cmd){
        if(holding){
            if(@available(macOS 15.0,*))[cmd useResidencySet:hint];
        }
    }
    EraResidency()=default;
    EraResidency(const EraResidency&)=delete;
    EraResidency&operator=(const EraResidency&)=delete;
    void active(bool wanted,double testTime=-1){
        if(!hint)return;
        if(@available(macOS 15.0,*)){
            auto signal=signals->state.load(std::memory_order_acquire);
            bool enable=wanted && !(signal&1);
            if(observed==signal&&checkAfter<=0.&&enable==holding)return;
            id<MTLResidencySet> set=hint;
            if(observed!=signal||checkAfter>0){
                const double stamp=testTime>=0?testTime:now();
                if(observed!=signal){
                    observed=signal;
                    checkAfter=(signal&1)?0.:stamp+stableSeconds;
                }
                // No retry under warning/critical pressure, while unfocused,
                // during a photo, or until an explicit normal event has held.
                if(enable&&stamp>=checkAfter){
                    id<MTLDevice> device=set.device;
                    if(fits(device.recommendedMaxWorkingSetSize,device.currentAllocatedSize,set.allocatedSize)
                        &&signals->state.load(std::memory_order_acquire)==observed){
                        checkAfter=0;
                        fprintf(stderr,"NILE STREAM resumed after normal pressure\n");
                    }else checkAfter=stamp+stableSeconds;
                }
                if(checkAfter>0)enable=false;
            }
            if(enable==holding)return;
            if(enable)[set requestResidency];else [set endResidency];
            if(!enable)releaseTargets();
            holding=enable;
        }
    }
    void start(Renderer& renderer,bool allow){
        if(!allow||hint)return;
        if(@available(macOS 15.0,*)){
            id<MTLDevice> device=renderer.gpu.device;
            constexpr uint64_t GiB=1024ull*1024*1024;
            if(![device supportsFamily:MTLGPUFamilyApple6]||!device.hasUnifiedMemory||
               NSProcessInfo.processInfo.physicalMemory<24*GiB)return;
            auto limit=device.recommendedMaxWorkingSetSize;
            if(!limit||device.currentAllocatedSize>limit/2)return;
            MTLResidencySetDescriptor *desc=[MTLResidencySetDescriptor new];
            desc.label=@"Nile • two eras";
            desc.initialCapacity=40;
            NSError *error=nil;
            auto set=[device newResidencySetWithDescriptor:desc error:&error];
            if(!set)return;
            auto keep=[&](id<MTLAllocation> item){if(item)[set addAllocation:item];};
            for(const World&w:renderer.world){
                keep(w.vertices);keep(w.indices);keep(w.exVertices);keep(w.exIndices);
                keep(w.motion);keep(w.surfaces);keep(w.extras);keep(w.shadowPanels);
                keep(w.gi);keep(w.directions);keep(w.occlusion);keep(w.proof);
                keep(w.plateau);keep(w.sillShadows);keep(w.receiver);
            }
            keep(renderer.glass.face);keep(renderer.glass.scene);
            for(auto texture:renderer.sky)keep(texture);
            [set commit];
            fprintf(stderr,"NILE STREAM immutable=%.2f MiB, allocations=%lu, current=%.2f MiB, budget=%.2f MiB\n",
                    double(set.allocatedSize)/1048576.,(unsigned long)set.allocationCount,
                    double(device.currentAllocatedSize)/1048576.,double(limit)/1048576.);
            if(!set.allocationCount||!fits(limit,device.currentAllocatedSize,set.allocatedSize))return;
            // The event block retains neither the source nor the renderer.
            pressure=dispatch_source_create(DISPATCH_SOURCE_TYPE_MEMORYPRESSURE,0,
                    DISPATCH_MEMORYPRESSURE_WARN|DISPATCH_MEMORYPRESSURE_CRITICAL|DISPATCH_MEMORYPRESSURE_NORMAL,
                    dispatch_get_global_queue(QOS_CLASS_UTILITY,0));
            if(!pressure)return;
            signals=std::make_shared<Pressure>();
            auto output=signals;
            __weak dispatch_source_t weakSource=pressure;
            dispatch_source_set_event_handler(pressure,^{
                dispatch_source_t source=weakSource;
                if(source)output->receive(dispatch_source_get_data(source));
            });
            dispatch_resume(pressure);
            hint=set;
            active(true);
            fprintf(stderr,"NILE STREAM requested\n");
        }
    }
    ~EraResidency(){
        active(false);
        if(pressure)dispatch_source_cancel(pressure);
    }
};
