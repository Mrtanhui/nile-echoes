#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "NileWorkshopHost.generated.h"

class UTexture2D;
class UTexture2DArray;
class UStaticMesh;
class UMaterialInterface;
class USceneCaptureComponent2D;

UCLASS()
class UNileWorkshopHost : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="Nile")
    static UTexture2DArray* MakeAtlas(const FString& PackagePath, const FString& RawPath, bool bLinear);
    UFUNCTION(BlueprintCallable, Category="Nile")
    static UTexture2D* MakeDome(const FString& PackagePath, const FString& RawPath);
    UFUNCTION(BlueprintCallable, Category="Nile")
    static UStaticMesh* MakeMesh(const FString& PackagePath, const FString& RawPath, UMaterialInterface* Material);
    UFUNCTION(BlueprintCallable, Category="Nile")
    static void WaitForBuilds();
    UFUNCTION(BlueprintCallable, Category="Nile")
    static void FixExposure(USceneCaptureComponent2D* Camera, float Exposure);
    UFUNCTION(BlueprintCallable, Category="Nile")
    static int32 MeshTriangles(UStaticMesh* Mesh);
    UFUNCTION(BlueprintCallable, Category="Nile")
    static void RefreshSky(UWorld* World);
    UFUNCTION(BlueprintCallable, Category="Nile")
    static int32 SeparateGlass(UStaticMesh* Mesh, UMaterialInterface* Glass);
    UFUNCTION(BlueprintCallable, Category="Nile")
    static int32 SeparatePrints(UStaticMesh* Mesh, UMaterialInterface* Paper, const FString& LayerPath);
};
