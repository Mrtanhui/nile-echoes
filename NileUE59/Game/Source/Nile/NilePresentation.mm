#include "NilePresentation.h"
#include "RHI.h"
#include "DynamicRHI.h"
#include "IMetalDynamicRHI.h"
#include "UnrealClient.h"
#include "GlobalShader.h"
#include "PixelShaderUtils.h"
#include "RenderGraphBuilder.h"
#include "RenderGraphUtils.h"
#include "RenderTargetPool.h"
#include "ShaderParameterStruct.h"
#include "RenderingThread.h"

class FNileFinishPS : public FGlobalShader
{
    DECLARE_GLOBAL_SHADER(FNileFinishPS);
    SHADER_USE_PARAMETER_STRUCT(FNileFinishPS,FGlobalShader);
public:
    BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
        SHADER_PARAMETER_RDG_TEXTURE(Texture2D, NileScene)
        SHADER_PARAMETER_SAMPLER(SamplerState, SceneSampler)
        SHADER_PARAMETER(FVector4f, PixelSize)
        SHADER_PARAMETER(FVector4f, Settings)
        RENDER_TARGET_BINDING_SLOTS()
    END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FNileFinishPS, "/Nile/NileFinish.usf", "MainPS", SF_Pixel);

void* FNileScreen::SharedQueue()
{
    if(!IsRHIMetal()) return nullptr;
    void* Queue=nullptr;
    ENQUEUE_RENDER_COMMAND(NileGetGraphicsQueue)([&Queue](FRHICommandListImmediate& Cmd){
        GetIMetalDynamicRHI()->RHIRunOnQueue([&Queue](MTL::CommandQueue* Native) { Queue=Native; },true);
    });
    FlushRenderingCommands();
    return Queue;
}

void FNileScreen::Retire(bool bAll)
{
    for(int32 Index=Pending.Num()-1;Index>=0;--Index)
    {
        if(bAll || (Pending[Index].Fence->NumPendingWriteCommands.GetValue()==0 && Pending[Index].Fence->Poll()))
        {
            if(Pending[Index].Check!=INDEX_NONE) NileVerification::CompletePass(Pending[Index].Check,bAll);
            NileRelease(Pending[Index].Lease);
            Pending.RemoveAtSwap(Index,1,EAllowShrinking::No);
        }
    }
}

void FNileScreen::Present(FViewport* Target,NileFrame Frame,const FNileSnapshot& Shot,float Detail,float Grade)
{
    ENQUEUE_RENDER_COMMAND(NilePresentScene)([this,Target,Frame,Shot,Detail,Grade](FRHICommandListImmediate& Cmd)
    {
        Retire(false);
        FTextureRHIRef Destination=Target->GetRenderTargetTexture();
        if(!Destination.IsValid() || !Frame.cvTexture || !IsRHIMetal())
        {
            NileRelease(Frame.lease);
            return;
        }
        if(Imported.Num()>=10 && !Imported.Contains(Frame.texture)) Imported.Empty();
        FTextureRHIRef& Source=Imported.FindOrAdd(Frame.texture);
        if(!Source.IsValid())
        {
            Source=GetIMetalDynamicRHI()->RHICreateTexture2DFromCVMetalTexture(
                PF_B8G8R8A8,TexCreate_ShaderResource,FClearValueBinding::None,
                static_cast<CVMetalTextureRef>(Frame.cvTexture));
            UE_LOG(LogTemp,Display,TEXT("NILE IMPORT %dx%d -> %dx%d, format %d, source %llu"),
                Frame.width,Frame.height,Destination->GetSizeX(),Destination->GetSizeY(),int32(Destination->GetFormat()),(uint64)Frame.serial);
        }
        if(!Source.IsValid())
        {
            NileRelease(Frame.lease);
            return;
        }
        const FIntPoint Size(Destination->GetSizeX(),Destination->GetSizeY());
        Cmd.EnqueueLambda([Shot](FRHICommandListBase&){ NileVerification::SetFrame(Shot); });
        {
            FRDGBuilder Graph(Cmd);
            FRDGTextureRef Image=Graph.RegisterExternalTexture(CreateRenderTarget(Source,TEXT("Nile.World")));
            FRDGTextureRef View=Graph.RegisterExternalTexture(CreateRenderTarget(Destination,TEXT("Nile.Screen")));
            auto* Params=Graph.AllocParameters<FNileFinishPS::FParameters>();
            Params->NileScene=Image;
            Params->SceneSampler=TStaticSamplerState<SF_Bilinear,AM_Clamp,AM_Clamp,AM_Clamp>::GetRHI();
            Params->PixelSize=FVector4f(1.f/Size.X,1.f/Size.Y,1.f/Frame.width,1.f/Frame.height);
            Params->Settings=FVector4f(Detail,Grade,float(Shot.Day),float(Shot.Era));
            Params->RenderTargets[0]=FRenderTargetBinding(View,ERenderTargetLoadAction::ENoAction);
            const FGlobalShaderMap* Map=GetGlobalShaderMap(GMaxRHIFeatureLevel);
            TShaderMapRef<FNileFinishPS> PixelShader(Map);
            FPixelShaderUtils::AddFullscreenPass(Graph,Map,RDG_EVENT_NAME("Nile / Unreal resolve and grade"),PixelShader,Params,FIntRect(FIntPoint::ZeroValue,Size));
            Graph.SetTextureAccessFinal(View,ERHIAccess::RTV);
            Graph.Execute();
        }
        FRead& Read=Pending.AddDefaulted_GetRef();
        Read.Fence=RHICreateGPUFence(TEXT("Nile.SamplingComplete"));
        Read.Lease=Frame.lease;
        Cmd.WriteGPUFence(Read.Fence);
        Read.Check=NileVerification::RecordPass(Shot,Size);
    });
}

void FNileScreen::Finish()
{
    ENQUEUE_RENDER_COMMAND(NileFinish)([this](FRHICommandListImmediate& Cmd){
        Cmd.SubmitAndBlockUntilGPUIdle();
        Retire(true);
        Imported.Empty();
    });
    FlushRenderingCommands();
}
