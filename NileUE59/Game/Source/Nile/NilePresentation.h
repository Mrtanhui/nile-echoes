#pragma once

#include "CoreMinimal.h"
#include "NileBridge.h"
#include "RHIResources.h"
class FViewport;

struct FNileSnapshot
{
    int32 Route=-1;
    int32 Width=0,Height=0,SceneW=0,SceneH=0;
    int32 Mode=0,Page=0,Day=0,Era=0,Quality=1;
    double LocalTime=0,EngineTime=0;
    uint64 Serial=0;
    float GpuMS=0,EngineMS=0;
    int32 Draws=0,Triangles=0;
    float X=0,Y=0,Z=0;
};

class FNileScreen
{
public:
    // Called on the game thread. All view and lease bookkeeping is on the render thread.
    void Present(FViewport* Target,NileFrame Frame,const FNileSnapshot& Shot,float Detail,float Grade);
    void Finish();
    static void* SharedQueue();
private:
    struct FRead
    {
        FGPUFenceRHIRef Fence;
        void* Lease=nullptr;
        int32 Check=INDEX_NONE;
    };
    TArray<FRead> Pending;
    TMap<void*,FTextureRHIRef> Imported;
    void Retire(bool bAll);
};

namespace NileVerification
{
    void Install(void* Window,const FString& Name);
    void SetFrame(const FNileSnapshot& Frame);
    int32 RecordPass(const FNileSnapshot& Frame,FIntPoint Destination);
    void CompletePass(int32 Index,bool Drain);
    void Flush();
}
