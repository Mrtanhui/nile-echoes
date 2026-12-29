#include "NileViewport.h"
#include "Async/Async.h"
#include "ImageUtils.h"
#include "Engine/Texture2D.h"
#include <atomic>
#include "NilePresentation.h"
#include "NilePacer.h"
#include "NileBridge.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Engine/PointLight.h"
#include "Components/PointLightComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "GenericPlatform/GenericWindow.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/SWindow.h"
#include "CanvasItem.h"
#include "CanvasTypes.h"
#include "InputKeyEventArgs.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/Parse.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformProcess.h"
#include "HAL/PlatformMisc.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogNile,Log,All);

static int32 NileScan(const FKey& Key)
{
    // The internal control map uses physical Mac key positions. UE supplies the logical FKey.
    static const TMap<FKey,int32> Keys = {
        {EKeys::A,0},{EKeys::S,1},{EKeys::D,2},{EKeys::F,3},{EKeys::H,4},{EKeys::G,5},
        {EKeys::Z,6},{EKeys::X,7},{EKeys::C,8},{EKeys::V,9},{EKeys::B,11},{EKeys::Q,12},
        {EKeys::W,13},{EKeys::E,14},{EKeys::R,15},{EKeys::Y,16},{EKeys::T,17},
        {EKeys::One,18},{EKeys::Two,19},{EKeys::Three,20},{EKeys::Four,21},{EKeys::Six,22},
        {EKeys::Five,23},{EKeys::Equals,24},{EKeys::Nine,25},{EKeys::Seven,26},{EKeys::Hyphen,27},
        {EKeys::Eight,28},{EKeys::Zero,29},{EKeys::RightBracket,30},{EKeys::O,31},{EKeys::U,32},
        {EKeys::LeftBracket,33},{EKeys::I,34},{EKeys::P,35},{EKeys::Enter,36},{EKeys::L,37},
        {EKeys::J,38},{EKeys::K,40},{EKeys::Semicolon,41},{EKeys::Backslash,42},{EKeys::Comma,43},
        {EKeys::Slash,44},{EKeys::N,45},{EKeys::M,46},{EKeys::Period,47},{EKeys::Tab,48},
        {EKeys::SpaceBar,49},{EKeys::Tilde,50},{EKeys::BackSpace,51},{EKeys::Escape,53},
        {EKeys::LeftShift,56},{EKeys::RightShift,56},{EKeys::F4,118},{EKeys::Left,123},{EKeys::Right,124},
        {EKeys::Down,125},{EKeys::Up,126}
    };
    auto* Code=Keys.Find(Key);
    return Code ? *Code : -1;
}

struct FNileLoadResult
{
    NileBridge* Scene=nullptr;
    FString Error;
};
struct FNileSession
{
    TFuture<FNileLoadResult> Future;
    std::atomic<int> BootStage{0};
    bool CapturedOpening=false;
    double LaunchTime=0;
    FNileScreen Screen;
    FNilePacer Pacer;
    NileBridge* Sim=nullptr;
    NileState State{};
    FNileSnapshot Last{};
    NileView Views[4]{};
    int32 Cameras=0,SourceLights=0;
    uint64 StepSubmitted=0;
    bool bWithLights=true;
    void LoadStage(UWorld* World)
    {
        if(!World || !Sim)return;
        TArray<NileLight> Sources;
        for(TActorIterator<APointLight> It(World);It;++It)
        {
            if(!It->ActorHasTag(TEXT("Nile.Glow")))continue;
            auto* L=Cast<UPointLightComponent>(It->GetLightComponent());
            if(!L||!L->IsVisible())continue;
            const FVector C=L->GetComponentLocation()*.01;
            FLinearColor Color=L->GetLightColor();
            const float Radiance=FMath::Clamp(L->Intensity*.0048f,0.f,50.f);
            NileLight& A=Sources.AddDefaulted_GetRef();
            A.era=It->ActorHasTag(TEXT("Nile.Modern"))?1:0;
            A.position[0]=C.X;A.position[1]=-C.Y;A.position[2]=C.Z;
            A.radius=L->AttenuationRadius*.01f;
            A.color[0]=Color.R; A.color[1]=Color.G; A.color[2]=Color.B;
            A.energy[0]=0.f; A.energy[1]=Radiance*.45f; A.energy[2]=Radiance;
        }
        for(TActorIterator<ACameraActor> It(World);It;++It)
        {
            for(int Index=0;Index<4;++Index)
            {
                if(!It->ActorHasTag(FName(*FString::Printf(TEXT("Nile.Shot.%d"),Index))))continue;
                const FVector P=It->GetActorLocation()*.01;
                const FVector D=It->GetActorForwardVector();
                auto& V=Views[Index];
                V.eye[0]=P.X; V.eye[1]=-P.Y;V.eye[2]=P.Z;
                V.aim[0]=D.X; V.aim[1]=-D.Y; V.aim[2]=D.Z;
                V.fov=It->GetCameraComponent()->FieldOfView;
                ++Cameras;
            }
        }
        SourceLights=Sources.Num();
        NileSetGallery(Sim,Views,4);
        if(bWithLights)NileSetLights(Sim,Sources.GetData(),Sources.Num());
        UE_LOG(LogNile,Display,TEXT("NILE LEVEL %s : %d cameras %d lights, attached=%d"),*World->GetMapName(),Cameras,SourceLights,int32(bWithLights));
    }
    FString Folder,Failure,Script,Rows,Profile,LastCapture,Checks,Memory;
    bool MemoryTest=false;
    double NextMemory=0.;
    bool Focus=true,Ordered=false,Stats=false,Testing=false,LeftButton=false,Shots=false,Measuring=false;
    bool Stop=false,AutoKey=false,SavedLast=false,PhotoStarted=false,Extended=false,CastShots=false;
    int MovieFrames=360,MovieRate=60,MovieIndex=0,MovieRoute=-1;
    int32 CaptureMode=-1,Cap=-1,Frame=0,Spot=0,Step=-1,CheckRoute=-1,Loops=1;
    int32 MaxWidth=0,ForcedQuality=-1;
    float Detail=.30f,Grade=.83f,Duration=0.f,ExitAfter=0.f;
    double Started=0,Elapsed=0,LastFrame=0,Segment=0,StepStart=0,LastStats=0;
    float Dx=0,Dy=0,EngineMs=0;
    uint64 LastSerial=0;
    double Smoothed=0.;
    float Intervals[96]{}, SceneRate=0.f, P95=0.f;
    int32 Count=0;
    void DrawMeter(FCanvas* Canvas,FIntPoint Size)
    {
        if(Elapsed>=LastStats+.18||!Count)
        {
            LastStats=Elapsed;
            Count=NileReadCadence(Sim,Intervals,96);
            if(Count>0){
                TArray<float,TInlineAllocator<96>> Copy;
                Copy.Append(Intervals,Count);
                float Sum=0; for(float Value:Copy)Sum+=Value;
                Copy.Sort();
                P95=Copy[FMath::Clamp(FMath::CeilToInt(Count*.95f)-1,0,Count-1)];
                SceneRate=1000.f*Count/FMath::Max(.1f,Sum);
            }
        }
        const float Scale=FMath::Max(.58f,FMath::Min(Size.X/1780.f,Size.Y/1000.f));
        const FVector2D At(Size.X-360.f*Scale,Size.Y*.201);
        const FLinearColor Text(.95f,.88f,.69f),Soft(.65f,.77f,.75f),Mint(.33f,.84f,.69f);
        auto Rect=[&](float X,float Y,float W,float H,FLinearColor Color){
            FCanvasTileItem Tile(At+FVector2D(X*Scale,Y*Scale),FVector2D(W*Scale,H*Scale),Color);
            Tile.BlendMode=SE_BLEND_Translucent;
            Canvas->DrawItem(Tile);
        };
        auto Line=[&](float X,float Y,const FString& Value,float Factor,FLinearColor Color){
            FCanvasTextItem Item(At+FVector2D(X*Scale,Y*Scale),FText::FromString(Value),GEngine->GetMediumFont(),Color);
            Item.Scale=FVector2D(Factor*Scale);Canvas->DrawItem(Item);
        };
        Rect(0,0,322,155,FLinearColor(.004f,.013f,.021f,.91f));
        Rect(0,0,3,155,Mint);
        Line(16,10,FString::Printf(TEXT("SCENE   %.1f fps"),SceneRate),1.28f,Text);
        Line(201,13,FString::Printf(TEXT("UE  %.1f Hz"),1000./FMath::Max(1.,Smoothed)),1.f,Soft);
        const float Budget=1000.f/FMath::Max(1,State.targetFPS);
        for(int I=0;I<Count;I++){
            float Ms=Intervals[I],H=FMath::Clamp(Ms*1.08f,1.f,46.f);
            Rect(16+(96-Count+I)*3,86-H,2,H,Ms>Budget*1.5f+.05f?FLinearColor(1.f,.38f,.14f):Mint);
        }
        Rect(16,86-FMath::Min(46.f,Budget*1.08f),288,1,FLinearColor(1.f,.97f,.86f,.53f));
        Line(16,95,FString::Printf(TEXT("P95   %.1f ms      GPU   %.1f ms"),P95,State.gpuMS),1.f,Soft);
        Line(16,121,FString::Printf(TEXT("%d x %d    >    %d x %d"),State.sceneWidth,State.sceneHeight,Size.X,Size.Y),1.f,Text);
    }
    bool DidStart=false;
    FIntPoint Output{1920,1080};
    void Checkpoint(const FString& Label)
    {
        if(Folder.IsEmpty())return;
        if(Checks.IsEmpty())Checks=TEXT("shot,frame,submitted,page,era,day,mode,hero,stage,story,slot,first_person,quality,target_fps,scene_w,scene_h,eye_x,eye_y,eye_z,aim_x,aim_y,aim_z,fov,portrait,clean,gaze,aperture,gallery,stats,grade,game_seconds,render_busy,photo_index\n");
        const auto& A=State;
        Checks+=FString::Printf(TEXT("%s,%d,%llu,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%.6f,%.6f,%.6f,%.7f,%.7f,%.7f,%.4f,%d,%d,%d,%.2f,%d,%d,%.3f,%.5f,%d,%d\n"),
            *Label,Frame,(uint64)A.submitted,A.page,A.era,A.day,A.mode,A.hero,A.stage,A.story,A.slot,A.firstPerson,
            A.quality,A.targetFPS,A.sceneWidth,A.sceneHeight,A.eye[0],A.eye[1],A.eye[2],A.aim[0],A.aim[1],A.aim[2],
            A.fov,A.portraitMode,A.clean,A.looking,A.aperture,A.galleryMode,int32(Stats),Grade,A.seconds,A.renderBusy,A.photoIndex);
        UE_LOG(LogNile,Display,TEXT("NILE QA %s page=%d era=%d day=%d mode=%d hero=%d active=%d slot=%d stage=%d"),
            *Label,State.page,State.era,State.day,State.mode,State.hero,State.active,State.slot,State.stage);
        if(Shots)
        {
            const FString File=FPaths::Combine(Folder, Label+TEXT(".png"));
            FScreenshotRequest::RequestScreenshot(File,false,false);
        }
    }
};

ANileGameMode::ANileGameMode()
{
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.bStartWithTickEnabled=true;
    DefaultPawnClass=APawn::StaticClass();

}
void ANileGameMode::StartPlay()
{
    Super::StartPlay();
    auto* World=GetWorld();
    if(!World || IsRunningCommandlet() || World->GetNetMode()==NM_DedicatedServer) return;
    if(!World->GetMapName().EndsWith(TEXT("TwoStars")))return;
    Client=Cast<UNileViewport>(World->GetGameViewport());
    if(!Client)return;
    Camera=World->SpawnActor<ACameraActor>();
    if(Camera)
    {
        Camera->GetCameraComponent()->bConstrainAspectRatio=false;
        Camera->Tags.Add(TEXT("Nile.LiveCamera"));
        if(auto* Pc=World->GetFirstPlayerController())
        {
            Pc->bAutoManageActiveCameraTarget=false;
            Pc->SetViewTarget(Camera);
        }
    }
    Client->OpenJourney();
}
void ANileGameMode::Tick(float Dt)
{
    Super::Tick(Dt);
    if(Client) Client->Advance(Dt,this);
}
void ANileGameMode::EndPlay(const EEndPlayReason::Type Reason)
{
    if(Client) Client->CloseJourney();
    Client=nullptr;
    Super::EndPlay(Reason);
}

static FVector NileSpace(const float* P)
{
    return FVector(100.0*P[0],-100.0*P[1],100.0*P[2]);
}

void UNileViewport::OpenJourney()
{
    if(Journey)return;
    Journey=MakeShared<FNileSession>();
    auto& S=*Journey;
    const TCHAR* Cmd=FCommandLine::Get();
    FParse::Value(Cmd,TEXT("NileReport="),S.Folder);
    FParse::Value(Cmd,TEXT("NileSpot="),S.Spot);
    FParse::Value(Cmd,TEXT("NileQuality="),S.ForcedQuality);
    FParse::Value(Cmd,TEXT("NileSeconds="),S.ExitAfter);
    FParse::Value(Cmd,TEXT("NileDetail="),S.Detail);
    FParse::Value(Cmd,TEXT("NileGrade="),S.Grade);
    FParse::Value(Cmd,TEXT("NileWidth="),S.MaxWidth);
    FParse::Value(Cmd,TEXT("NileRouteSeconds="),S.Duration);
    FParse::Value(Cmd,TEXT("NileLoops="),S.Loops);
    FParse::Value(Cmd,TEXT("NileProbe="),S.Script);
    S.Stats=FParse::Param(Cmd,TEXT("NileStats"));
    S.bWithLights=!FParse::Param(Cmd,TEXT("NileSkipLights"));
    S.Shots=FParse::Param(Cmd,TEXT("NileShots"));
    S.Measuring=FParse::Param(Cmd,TEXT("NileMeasure"));
    S.MemoryTest=FParse::Param(Cmd,TEXT("NileMemory"));
    S.Extended=FParse::Param(Cmd,TEXT("NileExtended"));
    S.CastShots=FParse::Param(Cmd,TEXT("NileCast"));
    S.Testing=!S.Folder.IsEmpty() || S.Duration>0 || !S.Script.IsEmpty() || S.ExitAfter>0;
    S.Loops=FMath::Clamp(S.Loops,1,40);
    FParse::Value(Cmd,TEXT("NileMovieFrames="),S.MovieFrames);
    FParse::Value(Cmd,TEXT("NileMovieRate="),S.MovieRate);
    FParse::Value(Cmd,TEXT("NileMovieRoute="),S.MovieRoute);
    S.MovieRate=FMath::Clamp(S.MovieRate,24,60);
    S.MovieFrames=FMath::Clamp(S.MovieFrames,1,9*S.MovieRate);
    S.MovieRoute=FMath::Clamp(S.MovieRoute,-1,S.CastShots?7:5);
    if(S.Testing)
    {
        if(S.Folder.IsEmpty())S.Folder=FPaths::Combine(FPaths::ProjectSavedDir(),TEXT("NileQA"),FDateTime::Now().ToString(TEXT("%Y%m%d-%H%M%S")));
        S.Folder=FPaths::ConvertRelativePathToFull(S.Folder);
        IFileManager::Get().MakeDirectory(*S.Folder,true);
        S.Rows=TEXT("engine_s,local_s,route,frame,submitted,done,skipped,engine_ms,scene_gpu_ms,out_w,out_h,scene_w,scene_h,quality,page,era,day,mode,hero,chapter,first_person,reflection,draws,triangles,x,y,z,speed,slot,story,stage\n");
        S.Rows.Reserve(2400000);
    }
    FString Root=FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir()/TEXT("River"));
    FString Profile=S.Testing ? (S.Folder/TEXT("TestProfile")) :
        FPaths::Combine(FPlatformProcess::UserSettingsDir(),TEXT("NileEchoes-UE59"));
    FPaths::CollapseRelativeDirectories(Root);
    Profile=FPaths::ConvertRelativePathToFull(Profile);
    FPaths::CollapseRelativeDirectories(Profile);
    S.Profile=Profile;
    void* Queue=FParse::Param(Cmd,TEXT("NileSeparateQueue"))?nullptr:FNileScreen::SharedQueue();
    S.Ordered=Queue!=nullptr;
    NileOptions Opt{};
    Opt.commandQueue=Queue;
    Opt.progress=[](void* Context,int Stage){
        static_cast<std::atomic<int>*>(Context)->store(Stage,std::memory_order_relaxed);
    };
    Opt.progressContext=&S.BootStage;
    if(S.Script==TEXT("photo"))S.Spot=7;
    Opt.startSpot=S.Spot;
    Opt.quality=S.ForcedQuality;
    Opt.muted=S.Testing || FParse::Param(Cmd,TEXT("nosound"));
    Opt.bare=FParse::Param(Cmd,TEXT("NileBare"));
    Opt.background=S.Testing;
    int ForcedFPS=0;
    if(S.Testing)FParse::Value(Cmd,TEXT("NileRate="),ForcedFPS);
    Opt.targetFPS=ForcedFPS==60||ForcedFPS==40||ForcedFPS==30?ForcedFPS:0;
    UE_LOG(LogNile,Display,TEXT("NILE BOOT UE %s | asset root %s | profile %s | queue %d | spot %d"),
        *FEngineVersion::Current().ToString(),*Root,*Profile,S.Ordered?1:0,S.Spot);
    S.LaunchTime=FPlatformTime::Seconds();
    // Hold no UObjects in the worker. It constructs only the Mac simulation and
    // Metal data. The viewport receives exclusive ownership when the future ends.
    S.Future=Async(EAsyncExecution::Thread,[Root,Profile,Opt]() mutable {
        const auto Assets=StringCast<UTF8CHAR>(*Root);
        const auto Saves=StringCast<UTF8CHAR>(*Profile);
        Opt.resources=reinterpret_cast<const char*>(Assets.Get());
        Opt.saves=reinterpret_cast<const char*>(Saves.Get());
        char Error[2048]={};
        FNileLoadResult Value;
        Value.Scene=NileCreate(&Opt,Error,sizeof(Error));
        if(!Value.Scene)Value.Error=UTF8_TO_TCHAR(Error);
        return Value;
    });
    OpeningArt=FImageUtils::ImportFileAsTexture2D(Root/TEXT("Cinema/cover.png"));
}
void UNileViewport::ResumeJourney()
{
    auto& S=*Journey;
    FNileLoadResult Result=S.Future.Get();
    S.Future=TFuture<FNileLoadResult>();
    S.Sim=Result.Scene;
    if(!S.Sim)
    {
        S.Failure=Result.Error;
        UE_LOG(LogNile,Error,TEXT("NILE BOOT FAILED %s"),*S.Failure);
        if(S.Testing)FPlatformMisc::RequestExitWithStatus(false,2);
        return;
    }
    if(!FParse::Param(FCommandLine::Get(),TEXT("NileDefaultPacing")))S.Pacer.Initialize();
    S.LoadStage(GetWorld());
    if(S.Testing&&S.Script==TEXT("roll"))NileTraceCues(S.Sim);
    NileGetState(S.Sim,&S.State);
    if(S.Testing&&S.Measuring)
    {
        NileTraceGPU(S.Sim);
        TSharedPtr<SWindow> Window=GetWindow();
        if(Window.IsValid() && Window->GetNativeWindow().IsValid())
            NileVerification::Install(Window->GetNativeWindow()->GetOSWindowHandle(),S.Folder/TEXT("present.csv"));
    }
    S.Started=FPlatformTime::Seconds();
    S.LastFrame=S.Started;
    UE_LOG(LogNile,Display,TEXT("NILE ASSETS %.3fs"),S.Started-S.LaunchTime);
    UE_LOG(LogNile,Display,TEXT("NILE READY active=%d hero=%d quality=%d game=%d"),S.State.active,S.State.hero,S.State.quality,S.State.page);
}

void UNileViewport::Advance(float Dt,ANileGameMode* GM)
{
    if(!Journey||!Viewport)return;
    auto& S=*Journey;
    if(!S.Sim){
        if(!S.Future.IsValid()||!S.Future.IsReady())return;
        ResumeJourney();
        if(!S.Sim)return;
    }
    if(S.Stop)return;
    const FIntPoint Actual=Viewport->GetSizeXY();
    if(Actual.X<256||Actual.Y<168)return;
    const double Now=FPlatformTime::Seconds();
    if(!S.LastCapture.IsEmpty()&&!FScreenshotRequest::IsScreenshotRequested())
    {
        const bool Ok=IFileManager::Get().FileSize(*S.LastCapture)>0;
        NileCaptureResult(S.Sim,int(Ok));
        S.LastCapture.Reset();
    }
    if(!S.DidStart){S.Started=Now; S.DidStart=true;}
    S.Elapsed=Now-S.Started;
    S.EngineMs=float((Now-S.LastFrame)*1000.);S.LastFrame=Now;
    if(S.EngineMs>0 && S.EngineMs<150)S.Smoothed=S.Smoothed==0?S.EngineMs:S.Smoothed*.93+S.EngineMs*.07;
    if(S.Duration>0)
    {
        const double T=FMath::Max(0.,S.Elapsed-1.25);
        const int32 RouteIndex=int32(T/S.Duration);
        if(RouteIndex>=6*S.Loops) S.Stop=true;
        else
        {
            S.CheckRoute=RouteIndex;
            S.Segment=S.Elapsed<1.25?0.:T-RouteIndex*S.Duration;
            const float A=float(S.Segment*9.0/S.Duration);
            NileRoute(S.Sim,RouteIndex%6+(S.Extended?6:0),A);
            if(S.Step!=RouteIndex){S.Step=RouteIndex;S.SavedLast=false;}
            if(S.Segment>=S.Duration*.43&&!S.SavedLast)
            {
                S.Checkpoint(FString::Printf(TEXT("route-%02d"),RouteIndex));
                S.SavedLast=true;
            }
        }
    }
    if(S.Script==TEXT("stills"))
    {
        if(S.Step<0 || (S.SavedLast && S.State.submitted>S.StepSubmitted+5 && !FScreenshotRequest::IsScreenshotRequested()))
        {
            ++S.Step;
            if(S.Step>=4) S.Stop=true;
            else
            {
                S.SavedLast=false; S.StepStart=Now; S.StepSubmitted=S.State.submitted;
                NilePhotoSpot(S.Sim,S.Step);
                const auto& View=S.Views[S.Step];
                if(View.fov>1.f)NileSetView(S.Sim,&View);
                UE_LOG(LogNile,Display,TEXT("NILE PLATE %d eye=%.4f,%.4f,%.4f fov=%.2f"),S.Step,View.eye[0],View.eye[1],View.eye[2],View.fov);
            }
        }
        if(!S.Stop && !S.SavedLast && S.State.submitted>=S.StepSubmitted+48)
        {
            static const TCHAR* Names[]={TEXT("street"),TEXT("river"),TEXT("hero"),TEXT("night")};
            S.Checkpoint(Names[S.Step]);
            S.SavedLast=true; S.StepSubmitted=S.State.submitted;
            UE_LOG(LogNile,Display,TEXT("NILE PLATE %d day=%d light_count=%d eye=%.4f,%.4f,%.4f fov=%.2f render=%d/%d"),S.Step,S.State.day,
                NileVisibleLights(S.Sim),S.State.eye[0],S.State.eye[1],S.State.eye[2],S.State.fov,S.State.sceneWidth,S.State.sceneHeight);
        }
    }
    if(S.Script==TEXT("roll"))
    {
        // Deterministic replay for inspection videos only, independent of the
        // wall-time performance probe. No interpolation or generated frames.
        if(S.MovieIndex>=S.MovieFrames*(S.MovieRoute<0?(S.CastShots?8:6):1))S.Stop=true;
        else if(!FScreenshotRequest::IsScreenshotRequested())
        {
            S.CheckRoute=S.MovieRoute<0?S.MovieIndex/S.MovieFrames:S.MovieRoute;
            S.Segment=double(S.MovieIndex%S.MovieFrames)/S.MovieRate;
            NileRoute(S.Sim,S.CheckRoute+(S.CastShots?12:S.Extended?6:0),float(S.Segment));
            Dt=1.f/float(S.MovieRate);
        }
    }
    if(S.Script==TEXT("cast"))
    {
        if(S.Step<0||(S.SavedLast&&S.State.submitted>S.StepSubmitted+3&&!FScreenshotRequest::IsScreenshotRequested())){
            S.Step++;S.StepSubmitted=S.State.submitted;S.SavedLast=false;
        }
        if(S.Step>=8)S.Stop=true;
        else{
            NileRoute(S.Sim,S.Step+12,1.6f);
            if(!S.SavedLast&&S.State.submitted>S.StepSubmitted+27){
                S.Checkpoint(FString::Printf(TEXT("cast-%02d"),S.Step));
                S.SavedLast=true;S.StepSubmitted=S.State.submitted;
            }
        }
    }
    if(S.Script==TEXT("input")||S.Script==TEXT("gallery")||S.Script==TEXT("photo")||S.Script==TEXT("lighting")||S.Script==TEXT("portrait")||S.Script==TEXT("lens"))
    {
        // Route simulated key presses through the exact same Unreal viewport input methods.
        auto Tap=[this](FKey K){
            TGuardValue<bool> IsAuto(Journey->AutoKey,true);
            for(EInputEvent E:{IE_Pressed,IE_Released})
                InputKey(FInputKeyEventArgs::CreateSimulated(K,E,E==IE_Pressed?1.f:0.f,-1,INPUTDEVICEID_NONE,false,Viewport));
        };
        int32 Id=S.Step;
        if(S.Step<0 || (S.SavedLast && S.State.submitted>S.StepSubmitted+5 && !FScreenshotRequest::IsScreenshotRequested()))++Id;
        if(S.Step!=Id)
        {
            S.Step=Id; S.SavedLast=false; S.StepStart=Now;S.StepSubmitted=S.State.submitted;
            if(S.Script==TEXT("gallery")){
                switch(Id){
                    case 0:Tap(EKeys::V);break;
                    case 1:Tap(EKeys::Tab);break;
                    case 2:Tap(EKeys::Right);break;
                    case 3:Tap(EKeys::Tab);break;
                    case 4:Tap(EKeys::Tab);break;
                    case 5:Tap(EKeys::Three);break;
                    case 6:Tap(EKeys::Tab);break;
                    case 7:Tap(EKeys::Four);break;
                    case 8:Tap(EKeys::SpaceBar);break;
                    case 9:Tap(EKeys::SpaceBar);Tap(EKeys::Tab);Tap(EKeys::Tab);break;
                    case 10:Tap(EKeys::Escape);break;
                    case 11:for(int n=0;n<4;n++)Tap(EKeys::Down);Tap(EKeys::Enter);break;
                    case 12:Tap(EKeys::Right);break;
                    case 13:Tap(EKeys::Left);Tap(EKeys::Left);break;
                    case 14:Tap(EKeys::Right);Tap(EKeys::Down);Tap(EKeys::Left);break;
                    case 15:Tap(EKeys::Left);break;
                    case 16:Tap(EKeys::Left);for(int n=0;n<8;n++)Tap(EKeys::Down);Tap(EKeys::Enter);break;
                    case 17:Tap(EKeys::Down);Tap(EKeys::Right);break;
                    case 18:Tap(EKeys::Right);break;
                    case 19:Tap(EKeys::Right);break;
                    case 20:Tap(EKeys::Escape);break;
                    case 21:Tap(EKeys::Seven);Tap(EKeys::F3);break;
                    default:S.Stop=true;break;
                }
            }
            else if(S.Script==TEXT("portrait")){
                switch(Id){
                    case 0:Tap(EKeys::Zero);break;
                    case 1:Tap(EKeys::V);break;
                    case 2:Tap(EKeys::Right);break;
                    case 3:Tap(EKeys::Three);break;
                    case 4:Tap(EKeys::Right);break;
                    case 5:Tap(EKeys::SpaceBar);break;
                    case 6:Tap(EKeys::Escape);Tap(EKeys::T);break;
                    case 7:Tap(EKeys::Escape);break;
                    case 8:Tap(EKeys::Nine);Tap(EKeys::F);Tap(EKeys::X);break;
                    case 9:Tap(EKeys::N);break;
                    case 10:Tap(EKeys::N);break;
                    case 11:Tap(EKeys::F3);break;
                    default:S.Stop=true;break;
                }
            }
            else if(S.Script==TEXT("lighting")){
                auto Hold=[this](FKey K,bool Down){
                    TGuardValue<bool> IsAuto(Journey->AutoKey,true);
                    InputKey(FInputKeyEventArgs::CreateSimulated(K,Down?IE_Pressed:IE_Released,Down?1.f:0.f,-1,INPUTDEVICEID_NONE,false,Viewport));
                };
                switch(Id){
                    case 0:NileJump(S.Sim,9);Tap(EKeys::F);break;
                    case 1:Tap(EKeys::N);break;
                    case 2:Tap(EKeys::N);break;
                    case 3:Hold(EKeys::SpaceBar,true);break;
                    case 4:Hold(EKeys::SpaceBar,false);Tap(EKeys::X);break;
                    case 5:Tap(EKeys::X);Tap(EKeys::N);Tap(EKeys::F);NileJump(S.Sim,8);Tap(EKeys::F);break;
                    case 6:Tap(EKeys::N);Hold(EKeys::W,true);break;
                    case 7:Hold(EKeys::A,true);break;
                    case 8:Hold(EKeys::W,false);Hold(EKeys::A,false);break;
                    case 9:Tap(EKeys::F3);break;
                    case 10:Tap(EKeys::F3);Tap(EKeys::F2);break;
                    default:S.Stop=true;break;
                }
            }
            else if(S.Script==TEXT("lens")){
                switch(Id){
                    case 0:Tap(EKeys::Seven);Tap(EKeys::F4);break;
                    case 1:Tap(EKeys::SpaceBar);Tap(EKeys::F10);break;
                    case 2:NileMouse(S.Sim,NILE_MOVE,0,0,215,32);Tap(EKeys::N);Tap(EKeys::G);break;
                    case 3:Tap(EKeys::Tab);Tap(EKeys::Tab);Tap(EKeys::N);Tap(EKeys::G);break;
                    case 4:Tap(EKeys::Tab);NileMouse(S.Sim,NILE_WHEEL,0,0,0,12);break;
                    case 5:Tap(EKeys::Escape);break;
                    case 6:Tap(EKeys::N);Tap(EKeys::Eight);Tap(EKeys::X);Tap(EKeys::F4);break;
                    case 7:Tap(EKeys::SpaceBar);Tap(EKeys::N);break;
                    case 8:Tap(EKeys::F4);break;
                    case 9:Tap(EKeys::F);Tap(EKeys::F4);break;
                    case 10:Tap(EKeys::F);Tap(EKeys::Escape);break;
                    default:S.Stop=true;break;
                }
            }
            else if(S.Script==TEXT("photo")){
                if(Id==0&&FParse::Param(FCommandLine::Get(),TEXT("NilePortraitPhoto")))Tap(EKeys::F4);
                if(Id==0&&FParse::Param(FCommandLine::Get(),TEXT("NileDriverPhoto"))){
                    NileJump(S.Sim,9);Tap(EKeys::F);Tap(EKeys::N);Tap(EKeys::N);
                }
                if(Id==0&&FParse::Param(FCommandLine::Get(),TEXT("NileRiverPhoto"))){
                    NileJump(S.Sim,8);Tap(EKeys::F);Tap(EKeys::N);Tap(EKeys::G);
                }
                if(Id==1)Tap(EKeys::M);
                if(Id>1)S.Stop=true;
            }
            else switch(Id)
            {
                case 0:break;
                case 1:Tap(EKeys::Enter);break;
                case 2:Tap(EKeys::Right);Tap(EKeys::Enter);break;
                case 3:Tap(EKeys::E);break;
                case 4:NileJump(S.Sim,7);break;
                case 5:Tap(EKeys::Nine);Tap(EKeys::F);break;
                case 6:Tap(EKeys::X);Tap(EKeys::N);break;
                case 7:Tap(EKeys::X);Tap(EKeys::F);break;
                case 8:Tap(EKeys::Eight);Tap(EKeys::F);break;
                case 9:Tap(EKeys::N);Tap(EKeys::X);break;
                case 10:Tap(EKeys::Escape);break;
                case 11:Tap(EKeys::P);break;
                case 12:Tap(EKeys::Escape);NileJump(S.Sim,6);break;
                case 13:Tap(EKeys::F);break;
                case 14:NileJump(S.Sim,0);break;
                case 15:Tap(EKeys::Enter);break;
                default:S.Stop=true;break;
            }
        }
        if(S.State.renderBusy)S.PhotoStarted=true;
        const bool WaitingForPhoto=S.Script==TEXT("photo")&&Id==1&&(!S.PhotoStarted||S.State.renderBusy);
        if(!S.Stop && !S.SavedLast && !WaitingForPhoto && Now-S.StepStart>.9 && S.State.submitted>=S.StepSubmitted+15){
            S.Checkpoint(FString::Printf(TEXT("%s-%02d"),*S.Script,Id));S.SavedLast=true;S.StepSubmitted=S.State.submitted;
        }
    }
    if(S.ExitAfter>0 && S.Elapsed>=S.ExitAfter)S.Stop=true;
    if(S.Stop)
    {
        UE_LOG(LogNile,Display,TEXT("NILE FINISHED %d frames in %.3fs"),S.Frame,S.Elapsed);
        FPlatformMisc::RequestExit(false);
        return;
    }
    if(S.Shots && S.Duration<=0 && S.Script.IsEmpty() && !S.SavedLast && S.Elapsed>2.)
    {
        S.Checkpoint(TEXT("first")); S.SavedLast=true;
    }
    if(S.Dx!=0||S.Dy!=0)
    {
        if(S.State.active||S.LeftButton)NileMouse(S.Sim,S.LeftButton?NILE_DRAG:NILE_MOVE,0,0,S.Dx,S.Dy);
        S.Dx=S.Dy=0;
    }
    // Avoid reallocation on small shifts in the Retina window while preserving aspect ratio.
    int MaxX=S.State.quality==2?2560:1920;
    if(S.State.page>=12&&S.State.page<=15)MaxX=2560;
    if(S.MaxWidth>0)MaxX=FMath::Min(MaxX,FMath::Max(640,S.MaxWidth));
    const float Ratio=FMath::Min3(1.f,float(MaxX)/Actual.X,1600.f/Actual.Y);
    S.Output={2*FMath::RoundToInt(Actual.X*Ratio*.5f),2*FMath::RoundToInt(Actual.Y*Ratio*.5f)};
    const int32 Code=NileTick(S.Sim,FMath::Clamp(Dt,.001f,.069f),S.Focus?1:0,S.Output.X,S.Output.Y);
    if(Code<0)
    {
        S.Failure=UTF8_TO_TCHAR(NileError(S.Sim));
        UE_LOG(LogNile,Error,TEXT("NILE FRAME FAILED %s"),*S.Failure);
        S.Stop=true;
        if(S.Testing)FPlatformMisc::RequestExitWithStatus(false,3);
        return;
    }
    NileGetState(S.Sim,&S.State);
    const auto& A=S.State;
    if(A.wantsExit){FPlatformMisc::RequestExit(false);return;}
    if(A.wantsFullscreen && NileConsumeFullscreen(S.Sim))HandleToggleFullscreenCommand();
    const int32 Cap=(!S.Focus&&!S.Testing)?12:(A.active||S.Testing||A.page==4?A.targetFPS:30);
    if(Cap!=S.Cap&&GEngine){GEngine->SetMaxFPS(float(Cap));S.Cap=Cap;}
    if(GM)
    {
        GM->TravellerLocation=NileSpace(A.player); GM->Era=A.era; GM->Chapter=A.chapter;
        GM->TravelMode=A.mode;GM->Daylight=A.day;GM->Lead=A.hero;
        if(GM->Camera && A.fov>1.f)
        {
            GM->Camera->SetActorLocationAndRotation(NileSpace(A.eye),NileSpace(A.aim).Rotation());
            GM->Camera->GetCameraComponent()->SetFieldOfView(A.fov);
        }
    }
    if(!S.Testing && S.CaptureMode!=A.active && S.Focus)
    {
        if(auto* PC=GetWorld()?GetWorld()->GetFirstPlayerController():nullptr)
        {
            S.CaptureMode=A.active;
            PC->bShowMouseCursor=!A.active;
            if(A.active)
            {
                FInputModeGameOnly Game;
                Game.SetConsumeCaptureMouseDown(false);
                PC->SetInputMode(Game);
            }
            else
            {
                FInputModeGameAndUI UI;
                UI.SetHideCursorDuringCapture(false).SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
                PC->SetInputMode(UI);
            }
        }
    }
    S.Frame++;
    const auto& P=A.player;
    S.Last={S.CheckRoute,S.Output.X,S.Output.Y,A.sceneWidth,A.sceneHeight,A.mode,A.page,A.day,A.era,A.quality,
            S.Segment,S.Elapsed,(uint64)A.submitted,A.gpuMS,S.EngineMs,A.drawCalls,A.triangles,P[0],P[1],P[2]};
    if(S.Testing)
    {
        S.Rows+=FString::Printf(TEXT("%.8f,%.6f,%d,%d,%llu,%llu,%llu,%.4f,%.4f,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%.4f,%.4f,%.4f,%.4f,%d,%d,%d\n"),
            S.Elapsed,S.Segment,S.CheckRoute,S.Frame,(uint64)A.submitted,(uint64)A.completed,(uint64)A.skipped,S.EngineMs,A.gpuMS,A.width,A.height,A.sceneWidth,A.sceneHeight,A.quality,A.page,A.era,A.day,A.mode,A.hero,A.chapter,A.firstPerson,A.reflection,A.drawCalls,A.triangles,P[0],P[1],P[2],A.speed,A.slot,A.story,A.stage);
        // Keep disk activity out of timed routes. The final CSV is written
        // after the rendering thread and Metal queue have both drained.
        if(!S.Measuring&&S.Frame%360==0)FFileHelper::SaveStringToFile(S.Rows,*(S.Folder/TEXT("engine.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        if(S.MemoryTest && S.Elapsed>=S.NextMemory){
            if(S.Memory.IsEmpty())S.Memory=TEXT("engine_s,route,frame,metal_bytes,physical_bytes,peak_physical_bytes\n");
            const FPlatformMemoryStats Footprint=FPlatformMemory::GetStats();
            S.Memory+=FString::Printf(TEXT("%.5f,%d,%d,%llu,%llu,%llu\n"),S.Elapsed,S.CheckRoute,S.Frame,
                (uint64)NileAllocation(S.Sim),(uint64)Footprint.UsedPhysical,(uint64)Footprint.PeakUsedPhysical);
            S.NextMemory=S.Elapsed+1.;
        }
    }
}

void UNileViewport::Draw(FViewport* Vp,FCanvas* Canvas)
{
    if(!Journey){Super::Draw(Vp,Canvas);return;}
    auto& S=*Journey;
    if(!S.Failure.IsEmpty())
    {
        Canvas->Clear(FLinearColor(.02f,.02f,.02f));
        if(GEngine)Canvas->DrawShadowedString(48,48,*S.Failure,GEngine->GetLargeFont(),FLinearColor::White);
        return;
    }
    if(!S.Sim)
    {
        const FVector2D Screen(Vp->GetSizeXY());
        Canvas->Clear(FLinearColor(.003f,.009f,.016f));
        if(OpeningArt&&OpeningArt->GetResource())
        {
            const double Factor=FMath::Max(Screen.X/16.,Screen.Y/9.);
            const FVector2D Size(16.*Factor,9.*Factor);
            FCanvasTileItem Background((Screen-Size)*.5,OpeningArt->GetResource(),Size,FLinearColor(.59f,.61f,.65f));
            Canvas->DrawItem(Background);
        }
        const int32 Part=FMath::Clamp(S.BootStage.load(),0,3);
        const float Unit=FMath::Min(Screen.X/1600.,Screen.Y/900.);
        const FVector2D Anchor(Screen.X*.077,Screen.Y*.79);
        FCanvasTileItem Band(FVector2D(0.,Screen.Y*.74),FVector2D(Screen.X,Screen.Y*.26),FLinearColor(.003f,.013f,.021f,.87f));
        Band.BlendMode=SE_BLEND_Translucent;
        Canvas->DrawItem(Band);
        if(GEngine)
        {
            const TCHAR* Names[]={TEXT("METAL"),TEXT("CAIRO"),TEXT("GIZA"),TEXT("NILE SKY")};
            FCanvasTextItem Name(Anchor,FText::FromString(TEXT("N I L E    E C H O E S")),GEngine->GetLargeFont(),FLinearColor(.989f,.843f,.597f));
            Name.Scale=FVector2D(Unit*1.65f); Canvas->DrawItem(Name);
            FCanvasTextItem Step(Anchor+FVector2D(0.,53*Unit),
                FText::FromString(FString::Printf(TEXT("0%d   /   04          %s"),Part+1,Names[Part])),
                GEngine->GetMediumFont(),FLinearColor(.736f,.797f,.78f));
            Step.Scale=FVector2D(Unit*1.18);Canvas->DrawItem(Step);
        }
        for(int I=0;I<4;I++){
            float Strength=I<Part?1.f:I==Part?.70f+.25f*FMath::Sin(float(FPlatformTime::Seconds()-S.LaunchTime)*3.f):.16f;
            FCanvasTileItem Mark(Anchor+FVector2D(Screen.X*(.56+.073*I),27*Unit),
                FVector2D(Screen.X*.066,3*Unit),FLinearColor(.95f*Strength,.63f*Strength,.27f*Strength));
            Canvas->DrawItem(Mark);
        }
        if(S.Shots&&!S.CapturedOpening && FPlatformTime::Seconds()-S.LaunchTime>.32){
            S.CapturedOpening=true;S.Checkpoint(TEXT("boot"));
        }
        return;
    }
    NileFrame Frame{};
    if(S.Sim && NileAcquire(S.Sim,&Frame,S.Ordered))
    {
        auto Snap=S.Last;
        Snap.Serial=Frame.serial;
        Snap.SceneW=Frame.sceneWidth;Snap.SceneH=Frame.sceneHeight;
        if(OpeningArt)OpeningArt=nullptr;
        bool RealTime=Snap.Page==1||(Snap.Page==15&&Frame.sceneWidth>0);
        const float Upscale=S.Output.X>Frame.sceneWidth && S.Detail>0.f?.13f:0.f;
        S.Screen.Present(Vp,Frame,Snap,RealTime?S.Detail+Upscale:0.f,RealTime?S.Grade:0.f);
        if(S.Script==TEXT("roll") && Frame.serial>S.LastSerial && !FScreenshotRequest::IsScreenshotRequested())
        {
            const FString Filename=S.Folder/FString::Printf(TEXT("frame-%06d.png"),S.MovieIndex++);
            FScreenshotRequest::RequestScreenshot(Filename,false,false);
        }
        S.LastSerial=Frame.serial;
    }
    else Canvas->Clear(FLinearColor(.008f,.015f,.022f));
    if(S.Stats&&S.Sim&&GEngine&&S.Smoothed>0.) S.DrawMeter(Canvas,Vp->GetSizeXY());
}
void UNileViewport::CloseJourney()
{
    if(!Journey)return;
    auto S=Journey;
    S->Pacer.Stop();
    Journey.Reset();
    if(S->Future.IsValid())S->Sim=S->Future.Get().Scene;
    OpeningArt=nullptr;
    if(S->Sim)
    {
        S->Screen.Finish();
        NileDrain(S->Sim);
        if(S->Testing)
        {
            FFileHelper::SaveStringToFile(S->Rows,*(S->Folder/TEXT("engine.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
            if(!S->Checks.IsEmpty())FFileHelper::SaveStringToFile(S->Checks,*(S->Folder/TEXT("checkpoints.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
            if(!S->Memory.IsEmpty())FFileHelper::SaveStringToFile(S->Memory,*(S->Folder/TEXT("memory.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
            if(S->Script==TEXT("roll"))
            {
                const FString Cues=S->Folder/TEXT("cues.csv");
                NileWriteCues(S->Sim,TCHAR_TO_UTF8(*Cues));
            }
            if(S->Measuring){
                NileVerification::Flush();
                const FString Timing=S->Folder/TEXT("metal.csv");
                NileWriteTrace(S->Sim,TCHAR_TO_UTF8(*Timing));
            }
        }
        UE_LOG(LogNile,Display,TEXT("NILE CLOSE read=%llu rendered=%llu finished=%llu skipped=%llu"),
            S->LastSerial,(uint64)S->State.submitted,(uint64)S->State.completed,(uint64)S->State.skipped);
        NileDestroy(S->Sim);
    }
}
void UNileViewport::BeginDestroy(){CloseJourney();Super::BeginDestroy();}
void UNileViewport::CloseRequested(FViewport* Vp){CloseJourney();Super::CloseRequested(Vp);}
void UNileViewport::LostFocus(FViewport* Vp)
{
    if(Journey)
    {
        if(Journey->Sim&&!Journey->Testing)NileFocusLost(Journey->Sim);
        Journey->Focus=false; Journey->LeftButton=false; Journey->CaptureMode=-1;
        Journey->Dx=Journey->Dy=0;
    }
    Super::LostFocus(Vp);
}
void UNileViewport::ReceivedFocus(FViewport* Vp)
{
    if(Journey){Journey->Focus=true; Journey->CaptureMode=-1;}
    Super::ReceivedFocus(Vp);
}
EMouseCursor::Type UNileViewport::GetCursor(FViewport* Vp,int32 X,int32 Y)
{
    if(!Journey)return Super::GetCursor(Vp,X,Y);
    return Journey->State.active&&Journey->Focus&&!Journey->Testing?EMouseCursor::None:EMouseCursor::Default;
}
static void NilePointer(NileBridge* Sim,FViewport* Vp,int32 Event,int32 X,int32 Y,float Dy=0)
{
    const auto Size=Vp->GetSizeXY();
    if(Size.X&&Size.Y)NileMouse(Sim,Event,float(X)/Size.X,float(Y)/Size.Y,0,Dy);
}
void UNileViewport::MouseMove(FViewport* Vp,int32 X,int32 Y)
{
    if(Journey&&Journey->Sim&&!Journey->Testing&&!Journey->State.active)NilePointer(Journey->Sim,Vp,NILE_MOVE,X,Y);
}
void UNileViewport::CapturedMouseMove(FViewport* Vp,int32 X,int32 Y){MouseMove(Vp,X,Y);}
bool UNileViewport::InputKey(const FInputKeyEventArgs& Args)
{
    if(!Journey||!Journey->Sim)return Super::InputKey(Args);
    auto& S=*Journey;
    const FKey& K=Args.Key;
    if(S.Testing && !S.AutoKey)return true;
    if(Args.Event==IE_Repeat)return true;
    const bool Down=Args.Event==IE_Pressed||Args.Event==IE_DoubleClick;
    if(K==EKeys::F3){if(Down)S.Stats=!S.Stats;return true;}
    if(K==EKeys::F11){if(Down)HandleToggleFullscreenCommand();return true;}
    if(K==EKeys::F10)
    {
        if(Down && !FScreenshotRequest::IsScreenshotRequested() && S.LastCapture.IsEmpty()){
            const FString Path=S.Profile/TEXT("Blender 相册")/TEXT("实机截图");
            IFileManager::Get().MakeDirectory(*Path,true);
            const FDateTime Stamp=FDateTime::Now();
            const FString Stem=Path/(TEXT("两颗星-")+Stamp.ToString(TEXT("%Y%m%d-%H%M%S"))+FString::Printf(TEXT("-%03d"),Stamp.GetMillisecond()));
            S.LastCapture=Stem+TEXT(".png");
            for(int Index=2;IFileManager::Get().FileExists(*S.LastCapture);++Index)
                S.LastCapture=Stem+FString::Printf(TEXT("-%d.png"),Index);
            FScreenshotRequest::RequestScreenshot(S.LastCapture,false,false);
        }
        return true;
    }
    if(K==EKeys::F2)
    {
        if(Down) {const bool Enabled=S.Grade>.01f;S.Grade=Enabled?0.f:.83f;S.Detail=Enabled?0.f:.30f;}
        return true;
    }
    if(K==EKeys::LeftMouseButton||K==EKeys::RightMouseButton||K==EKeys::MouseScrollUp||K==EKeys::MouseScrollDown)
    {
        const bool Left=K==EKeys::LeftMouseButton,Right=K==EKeys::RightMouseButton;
        if(Left)S.LeftButton=Down;
        FIntPoint Mouse{};
        if(Viewport)Viewport->GetMousePos(Mouse);
        const int32 Action=Left?(Down?NILE_LEFT_DOWN:NILE_LEFT_UP):Right?(Down?NILE_RIGHT_DOWN:NILE_RIGHT_UP):NILE_WHEEL;
        if(Viewport && (Left||Right||Down))NilePointer(S.Sim,Viewport,Action,Mouse.X,Mouse.Y,K==EKeys::MouseScrollUp?3.f:-3.f);
        return true;
    }
    if(Down&&S.State.page==0&&(K==EKeys::Seven||K==EKeys::Eight||K==EKeys::Nine||K==EKeys::Six))
    {
        NileJump(S.Sim,K==EKeys::Nine?9:K==EKeys::Eight?8:K==EKeys::Seven?7:6);
        return true;
    }
    int32 Key=NileScan(K);
    if(Key>=0){NileKey(S.Sim,Key,Down);return true;}
    return Super::InputKey(Args);
}
bool UNileViewport::InputAxis(const FInputKeyEventArgs& Args)
{
    if(!Journey||!Journey->Sim)return Super::InputAxis(Args);
    if(Journey->Testing || !Journey->Focus || Journey->CaptureMode==-1) return true;
    if(FMath::Abs(Args.AmountDepressed)>320.f) return true;
    if(Args.Key==EKeys::MouseX){Journey->Dx+=Args.AmountDepressed;return true;}
    if(Args.Key==EKeys::MouseY){Journey->Dy-=Args.AmountDepressed;return true;}
    return Super::InputAxis(Args);
}
