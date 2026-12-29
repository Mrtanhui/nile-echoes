#pragma once

#include "CoreMinimal.h"
#include "Performance/MaxTickRateHandlerModule.h"
#include <mach/mach_time.h>

// Game-only frame limiter. Wait on an absolute Mach clock deadline. An isolated
// small scheduling overrun no longer accumulates on every subsequent frame.
// A missed period re-anchors immediately, without a catch-up burst.
class FNilePacer final : public IMaxTickRateHandlerModule
{
    bool Enabled=false;
    bool Registered=false;
    uint32 Mode=0;
    uint64 Next=0,Delta=0;
    double TicksPerSecond=0;
public:
    virtual ~FNilePacer() { Stop(); }
    virtual void Initialize() override
    {
        if(Registered || GIsEditor || IsRunningCommandlet())return;
        mach_timebase_info_data_t Unit{};
        if(mach_timebase_info(&Unit)!=KERN_SUCCESS || !Unit.numer)return;
        TicksPerSecond=1.e9*double(Unit.denom)/double(Unit.numer);
        IModularFeatures::Get().RegisterModularFeature(GetModularFeatureName(),this);
        Enabled=Registered=true;
    }
    void Stop()
    {
        Enabled=false;
        if(Registered)IModularFeatures::Get().UnregisterModularFeature(GetModularFeatureName(),this);
        Registered=false;
        Next=Delta=0;
    }
    virtual void SetEnabled(bool bOn) override { Enabled=bOn; Next=0; }
    virtual bool GetEnabled() override { return Enabled; }
    virtual bool GetAvailable() override { return TicksPerSecond>0; }
    virtual void SetFlags(uint32 Flags) override { Mode=Flags; }
    virtual uint32 GetFlags() override { return Mode; }
    virtual bool HandleMaxTickRate(float Rate) override
    {
        if(!Enabled || !(Rate>=10.f && Rate<=150.f)) { Next=0; return false; }
        const uint64 Step=uint64(TicksPerSecond/Rate+.5);
        uint64 Now=mach_absolute_time();
        if(!Next || Delta!=Step || Next>Now+Step)
        {
            Next=Now+Step; Delta=Step;
            return false;
        }
        if(Now<Next)
        {
            // The OS is free to schedule other work; no spin loop.
            mach_wait_until(Next);
            Now=mach_absolute_time();
        }
        if(Now>Next+Step/4)Next=Now;
        Next+=Step;
        return true;
    }
};
