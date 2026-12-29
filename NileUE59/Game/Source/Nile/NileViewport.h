#pragma once

#include "CoreMinimal.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/GameModeBase.h"
#include "NileViewport.generated.h"

class ACameraActor;
struct FNileSession;

// One Unreal game mode drives the simulation, camera rig and custom render path.
// Other editor worlds can still use Unreal's regular scene renderer.
UCLASS()
class NILE_API ANileGameMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ANileGameMode();
    virtual void StartPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Nile")
    FVector TravellerLocation = FVector::ZeroVector;
    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Nile")
    int32 Era = 1;
    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Nile")
    int32 Chapter = 0;
    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Nile")
    int32 TravelMode = 0;
    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Nile")
    int32 Daylight = 0;
    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Nile")
    int32 Lead = 0;
    UPROPERTY(Transient)
    TObjectPtr<ACameraActor> Camera;
private:
    UPROPERTY(Transient)
    TObjectPtr<class UNileViewport> Client;
};

UCLASS(Transient)
class NILE_API UNileViewport final : public UGameViewportClient
{
    GENERATED_BODY()
public:
    void OpenJourney();
    void Advance(float Dt, ANileGameMode* GameMode);
    void CloseJourney();
    virtual void Draw(FViewport* Vp,FCanvas* SceneCanvas) override;
    virtual bool InputKey(const FInputKeyEventArgs& Args) override;
    virtual bool InputAxis(const FInputKeyEventArgs& Args) override;
    virtual void MouseMove(FViewport* Vp, int32 X, int32 Y) override;
    virtual void CapturedMouseMove(FViewport* Vp, int32 X, int32 Y) override;
    virtual EMouseCursor::Type GetCursor(FViewport* Vp, int32 X, int32 Y) override;
    virtual void LostFocus(FViewport* Vp) override;
    virtual void ReceivedFocus(FViewport* Vp) override;
    virtual void BeginDestroy() override;
    virtual void CloseRequested(FViewport* Vp) override;
private:
    UPROPERTY(Transient)
    TObjectPtr<class UTexture2D> OpeningArt;
    void ResumeJourney();
    TSharedPtr<FNileSession> Journey;
};
