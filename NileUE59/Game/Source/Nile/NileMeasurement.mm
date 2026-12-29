#include "NilePresentation.h"
#include "Mac/CocoaThread.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/ScopeLock.h"
#include "HAL/CriticalSection.h"
#include <atomic>
#import <Metal/Metal.h>
#import <QuartzCore/CAMetalLayer.h>
#import <objc/runtime.h>

namespace NileVerification
{
    struct FRecord { FNileSnapshot Shot; double Presented; double Requested; int32 Width,Height; double Callback; };
    struct FPassProof { FNileSnapshot Frame; FIntPoint View; double Submit=0,Poll=0; bool Drain=false; };
    struct FMeasurements
    {
        FCriticalSection Lock;
        FString Output;
        TArray<FRecord> Displayed;
        TArray<FPassProof> Passes;
        FNileSnapshot Latest;
        std::atomic<bool> Active{false},Recording{false};
    };
    // Process-lifetime storage avoids capturing a UObject in the Apple presentation callback.
    static FMeasurements& Data(){static FMeasurements Storage;return Storage;}
    // Both functions run on the render thread. Completion is observed at a
    // normal fence poll, so it proves the draw completed but does not give
    // an exact GPU timestamp. Neither time is a physical presentation time.
    int32 RecordPass(const FNileSnapshot& Frame,FIntPoint Destination)
    {
        auto& S=Data();
        if(!S.Recording.load(std::memory_order_acquire))return INDEX_NONE;
        return S.Passes.Add(FPassProof{Frame,Destination,CACurrentMediaTime()});
    }
    void CompletePass(int32 Index,bool Drain)
    {
        auto& Entry=Data().Passes[Index];
        Entry.Poll=CACurrentMediaTime();
        Entry.Drain=Drain;
    }
    void SetFrame(const FNileSnapshot& Frame)
    {
        auto& S=Data();
        if(!S.Active.load(std::memory_order_relaxed))return;
        FScopeLock Lock(&S.Lock);
        S.Latest=Frame;
    }
    static void Watch(id<CAMetalDrawable> Target)
    {
        auto& S=Data();
        if(!Target||!S.Active.load(std::memory_order_relaxed))return;
        FNileSnapshot Shot;
        {FScopeLock Lock(&S.Lock);Shot=S.Latest;}
        const int32 Width=int32(Target.texture.width), Height=int32(Target.texture.height);
        const double Requested=CACurrentMediaTime();
        [Target addPresentedHandler:^(id<MTLDrawable> D){
            const double Callback=CACurrentMediaTime();
            auto& Records=Data();
            FScopeLock Lock(&Records.Lock);
            if(Records.Active.load())Records.Displayed.Add({Shot,D.presentedTime,Requested,Width,Height,Callback});
        }];
    }
}

// Opt-in, test window only. Do not wrap, replace or re-time the engine's command buffers.
// The subclass adds no state and calls CAMetalLayer's own nextDrawable, once.
@interface NileObservedLayer : CAMetalLayer
@end
@implementation NileObservedLayer
- (id<CAMetalDrawable>)nextDrawable
{
    id<CAMetalDrawable> Target=[super nextDrawable];
    NileVerification::Watch(Target);
    return Target;
}
@end
namespace NileVerification
{
    static CAMetalLayer* Observed=nil;
    static CAMetalLayer* Locate(NSView* View)
    {
        if(object_getClass(View.layer)==CAMetalLayer.class && View.layer.opaque)
            return (CAMetalLayer*)View.layer;
        for(NSView* Part in View.subviews)if(CAMetalLayer* Layer=Locate(Part))return Layer;
        return nil;
    }
    void Install(void* Window,const FString& Name)
    {
        auto& S=Data();
        S.Output=Name;
        S.Displayed.Reset();S.Displayed.Reserve(24000);
        S.Passes.Reset();S.Passes.Reserve(24000);
        S.Recording.store(true,std::memory_order_release);
        NSWindow* W=(__bridge NSWindow*)Window;
        MainThreadCall(^{
            CAMetalLayer* Layer=Locate(W.contentView);
            if(Layer && class_getInstanceSize(NileObservedLayer.class)==class_getInstanceSize(CAMetalLayer.class))
            {
                Observed=[Layer retain];
                object_setClass(Layer,NileObservedLayer.class);
            }
        },true);
        S.Active.store(Observed!=nil);
        UE_LOG(LogTemp,Display,TEXT("NILE OBSERVER attached=%d"),int32(S.Active.load()));
    }
    void Flush()
    {
        auto& S=Data();
        S.Active.store(false);
        S.Recording.store(false);
        const bool Attached=Observed!=nil;
        if(Observed)
        {
            MainThreadCall(^{
                if(object_getClass(Observed)==NileObservedLayer.class)object_setClass(Observed,CAMetalLayer.class);
                [Observed release];
                Observed=nil;
            },true);
        }
        FScopeLock Lock(&S.Lock);
        FString Out=TEXT("present_s,request_s,engine_s,local_s,route,serial,display_w,display_h,output_w,output_h,scene_w,scene_h,quality,mode,era,day,page,scene_gpu_ms,engine_ms,draws,triangles,x,y,z,callback_s\n");
        Out.Reserve(S.Displayed.Num()*190+256);
        for(const FRecord& R:S.Displayed)
        {
            const auto& F=R.Shot;
            Out+=FString::Printf(TEXT("%.9f,%.9f,%.8f,%.6f,%d,%llu,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%.4f,%.4f,%d,%d,%.4f,%.4f,%.4f,%.9f\n"),
                R.Presented,R.Requested,F.EngineTime,F.LocalTime,F.Route,F.Serial,R.Width,R.Height,F.Width,F.Height,F.SceneW,F.SceneH,
                F.Quality,F.Mode,F.Era,F.Day,F.Page,F.GpuMS,F.EngineMS,F.Draws,F.Triangles,F.X,F.Y,F.Z,R.Callback);
        }
        FFileHelper::SaveStringToFile(Out,*S.Output,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        FString Record=TEXT("render_thread_s,poll_s,drain,engine_s,local_s,route,serial,view_w,view_h,out_w,out_h,scene_w,scene_h,quality,mode,era,day,page\n");
        Record.Reserve(S.Passes.Num()*160+256);
        for(const FPassProof& P:S.Passes){
            const auto& F=P.Frame;
            Record+=FString::Printf(TEXT("%.9f,%.9f,%d,%.8f,%.6f,%d,%llu,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n"),
                P.Submit,P.Poll,int32(P.Drain),F.EngineTime,F.LocalTime,F.Route,F.Serial,P.View.X,P.View.Y,
                F.Width,F.Height,F.SceneW,F.SceneH,F.Quality,F.Mode,F.Era,F.Day,F.Page);
        }
        FFileHelper::SaveStringToFile(Record,*(FPaths::GetPath(S.Output)/TEXT("finish.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        const FString Observer=FString::Printf(TEXT("{\"attached\":%d,\"callbacks\":%d,\"passes\":%d}\n"),int32(Attached),S.Displayed.Num(),S.Passes.Num());
        FFileHelper::SaveStringToFile(Observer,*(FPaths::GetPath(S.Output)/TEXT("observer.json")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        UE_LOG(LogTemp,Display,TEXT("NILE PRESENTED callbacks=%d"),S.Displayed.Num());
    }
}
