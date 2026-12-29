#include "NileWorkshopHost.h"
#include "Modules/ModuleManager.h"
#include "Engine/Texture2DArray.h"
#include "Engine/StaticMesh.h"
#include "MeshDescription.h"
#include "StaticMeshAttributes.h"
#include "Materials/MaterialInterface.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "AssetCompilingManager.h"
#include "ShaderCompiler.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkyLightComponent.h"
#include "Engine/World.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "UObject/Package.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, NileWorkshopHost, "NileWorkshopHost");

namespace NileWorkshop
{
    template<typename T>
    T* BeginAsset(const FString& Path)
    {
        if(!Path.StartsWith(TEXT("/Game/NileWorkshop/")) || !FPackageName::IsValidLongPackageName(Path) || FPackageName::DoesPackageExist(Path)) return nullptr;
        UPackage* Package=CreatePackage(*Path);
        T* Asset=NewObject<T>(Package,FName(*FPackageName::GetLongPackageAssetName(Path)),RF_Public|RF_Standalone|RF_Transactional);
        FAssetRegistryModule::AssetCreated(Asset);
        return Asset;
    }

    struct FWorkshopVertex
    {
        float X,Y,Z;
        float Nx,Ny,Nz;
        float Tx,Ty,Tz,Sign;
        float U,V;
        float Layer,Bump;
        float Rough,Metal;
        float Emission,GlossMix;
        uint8 R,G,B,A;
    };
    static_assert(sizeof(FWorkshopVertex)==76);
}

UTexture2DArray* UNileWorkshopHost::MakeAtlas(const FString& PackagePath, const FString& RawPath, bool bLinear)
{
    TArray<uint8> Bytes;
    const bool bAlbum=PackagePath.EndsWith(TEXT("/T_NileAlbum"));
    const int32 Width=bAlbum?1600:1024, Height=bAlbum?1066:1024;
    const int32 SliceSize=Width*Height*4;
    if(!FFileHelper::LoadFileToArray(Bytes,*RawPath) || !Bytes.Num() || Bytes.Num()%SliceSize!=0 || Bytes.Num()/SliceSize>96) return nullptr;
    UTexture2DArray* Tex=NileWorkshop::BeginAsset<UTexture2DArray>(PackagePath);
    if(!Tex)return nullptr;
    for(int32 i=0;i<Bytes.Num();i+=4) Swap(Bytes[i],Bytes[i+2]);
    Tex->PreEditChange(nullptr);
    Tex->bSourceGeneratedFromSourceTexturesArray=false;
    Tex->SRGB=!bLinear;
    Tex->CompressionSettings=bLinear?TC_Masks:TC_Default;
    Tex->AddressX=TA_Wrap; Tex->AddressY=TA_Wrap; Tex->AddressZ=TA_Clamp;
    Tex->MipGenSettings=TMGS_SimpleAverage;
    Tex->Filter=TF_Default;
    Tex->NeverStream=true;
    if(bAlbum)
    {
        Tex->AddressX=Tex->AddressY=Tex->AddressZ=TA_Clamp;
        Tex->MipGenSettings=TMGS_NoMipmaps;
        Tex->CompressionNone=true;
        Tex->Filter=TF_Bilinear;
    }
    Tex->Source.Init(Width,Height,Bytes.Num()/SliceSize,1,TSF_BGRA8,Bytes.GetData());
    Tex->PostEditChange();
    Tex->MarkPackageDirty();
    return Tex;
}

UStaticMesh* UNileWorkshopHost::MakeMesh(const FString& PackagePath, const FString& RawPath, UMaterialInterface* Material)
{
    using namespace NileWorkshop;
    TArray<uint8> Data;
    if(!Material || !FFileHelper::LoadFileToArray(Data,*RawPath) || Data.Num()<16)return nullptr;
    const uint32* H=reinterpret_cast<const uint32*>(Data.GetData());
    const int32 Nv=H[1],Nt=H[2];
    if(H[0]!=0x344C494E || H[3]!=sizeof(FWorkshopVertex) || Nv<=0 || Nv>2000000 || Nt<=0 || Nt>2000000 ||
       int64(16)+int64(Nv)*sizeof(FWorkshopVertex)+int64(Nt)*12!=static_cast<uint64>(Data.Num()))return nullptr;
    const FWorkshopVertex* Input=reinterpret_cast<const FWorkshopVertex*>(Data.GetData()+16);
    const uint32* Indices=reinterpret_cast<const uint32*>(Input+Nv);
    for(int32 j=0;j<3*Nt;++j) if(Indices[j]>=uint32(Nv)) return nullptr;
    UStaticMesh* Mesh=BeginAsset<UStaticMesh>(PackagePath);
    if(!Mesh)return nullptr;
    Mesh->InitResources();
    FStaticMeshSourceModel& Lod=Mesh->AddSourceModel();
    Lod.BuildSettings.bGenerateLightmapUVs=false;
    Lod.BuildSettings.bBuildReversedIndexBuffer=false;
    Lod.BuildSettings.bRecomputeNormals=false;
    Lod.BuildSettings.bRecomputeTangents=false;
    Lod.BuildSettings.bUseMikkTSpace=false;
    Lod.BuildSettings.bUseFullPrecisionUVs=true;
    Lod.BuildSettings.bRemoveDegenerates=true;
    Lod.BuildSettings.DistanceFieldResolutionScale=0.f;
    FName SlotName=TEXT("NilePBR");
    Mesh->GetStaticMaterials().Emplace(Material,SlotName,SlotName);
    Mesh->SetLightMapCoordinateIndex(0);
    FMeshDescription D;
    FStaticMeshAttributes A(D);
    A.Register();
    auto Pos=A.GetVertexPositions();
    auto Norm=A.GetVertexInstanceNormals();
    auto Tangent=A.GetVertexInstanceTangents();
    auto Sign=A.GetVertexInstanceBinormalSigns();
    auto Color=A.GetVertexInstanceColors();
    auto UV=A.GetVertexInstanceUVs();
    UV.SetNumChannels(4);
    D.ReserveNewVertices(Nv);D.ReserveNewVertexInstances(Nv);
    D.ReserveNewEdges(Nt*2);D.ReserveNewTriangles(Nt);D.ReserveNewPolygons(Nt);
    FPolygonGroupID Group=D.CreatePolygonGroup();
    A.GetPolygonGroupMaterialSlotNames()[Group]=SlotName;
    for(int32 i=0;i<Nv;++i)
    {
        const auto& V=Input[i];
        const FVertexID Id=D.CreateVertex();
        Pos[Id]=FVector3f(V.X,V.Y,V.Z);
        const FVertexInstanceID P=D.CreateVertexInstance(Id);
        Norm[P]=FVector3f(V.Nx,V.Ny,V.Nz);
        Tangent[P]=FVector3f(V.Tx,V.Ty,V.Tz);
        Sign[P]=V.Sign;
        Color[P]=FVector4f(V.R,V.G,V.B,V.A)/255.f;
        UV.Set(P,0,FVector2f(V.U,V.V));
        UV.Set(P,1,FVector2f(V.Layer,V.Bump));
        UV.Set(P,2,FVector2f(V.Rough,V.Metal));
        UV.Set(P,3,FVector2f(V.Emission,V.GlossMix));
    }
    for(int32 i=0;i<Nt;++i)
    {
        const uint32* F=Indices+3*i;
        if(F[0]==F[1] || F[1]==F[2] || F[0]==F[2])continue;
        const FVertexInstanceID Face[]{FVertexInstanceID(F[0]),FVertexInstanceID(F[1]),FVertexInstanceID(F[2])};
        D.CreateTriangle(Group,MakeArrayView(Face));
    }
    Mesh->CreateMeshDescription(0,MoveTemp(D));
    Mesh->CommitMeshDescription(0);
    Mesh->Build(true);
    Mesh->MarkPackageDirty();
    return Mesh;
}

void UNileWorkshopHost::WaitForBuilds()
{
    if(GShaderCompilingManager)GShaderCompilingManager->FinishAllCompilation();
    FAssetCompilingManager::Get().FinishAllCompilation();
    FlushRenderingCommands();
}
void UNileWorkshopHost::FixExposure(USceneCaptureComponent2D* Camera, float Exposure)
{
    if(!Camera)return;
    auto& S=Camera->PostProcessSettings;
    S.bOverride_AutoExposureMethod=true;S.AutoExposureMethod=AEM_Manual;
    S.bOverride_AutoExposureApplyPhysicalCameraExposure=true;S.AutoExposureApplyPhysicalCameraExposure=false;
    S.bOverride_AutoExposureBias=true;S.AutoExposureBias=Exposure;
    S.bOverride_MotionBlurAmount=true;S.MotionBlurAmount=0.f;
    S.bOverride_VignetteIntensity=true;S.VignetteIntensity=0.16f;
    S.bOverride_BloomIntensity=true;S.BloomIntensity=.22f;
    Camera->PostProcessBlendWeight=1.f;
    Camera->bCameraCutThisFrame=true;
}
int32 UNileWorkshopHost::MeshTriangles(UStaticMesh* Mesh)
{
    return Mesh?Mesh->GetNumTriangles(0):0;
}

UTexture2D* UNileWorkshopHost::MakeDome(const FString& PackagePath, const FString& RawPath)
{
    TArray<uint8> Bytes;
    if(!FFileHelper::LoadFileToArray(Bytes,*RawPath) || Bytes.Num()!=4096*1024*8) return nullptr;
    UTexture2D* Tex=NileWorkshop::BeginAsset<UTexture2D>(PackagePath);
    if(!Tex)return nullptr;
    Tex->PreEditChange(nullptr);
    Tex->SRGB=false;
    Tex->CompressionSettings=TC_HDR;
    Tex->AddressX=TA_Wrap;Tex->AddressY=TA_Clamp;
    Tex->MipGenSettings=TMGS_SimpleAverage;
    Tex->Filter=TF_Default;
    Tex->NeverStream=true;
    Tex->Source.Init(4096,1024,1,1,TSF_RGBA16F,Bytes.GetData());
    Tex->PostEditChange();
    Tex->MarkPackageDirty();
    return Tex;
}

void UNileWorkshopHost::RefreshSky(UWorld* World)
{
    if(!World || !FApp::CanEverRender())return;
    World->SendAllEndOfFrameUpdates();
    USkyLightComponent::UpdateSkyCaptureContents(World);
    FlushRenderingCommands();
}

int32 UNileWorkshopHost::SeparateGlass(UStaticMesh* Mesh, UMaterialInterface* Glass)
{
    if(!Mesh || !Glass || !Mesh->GetPathName().StartsWith(TEXT("/Game/NileWorkshop/Meshes/Cairo/")))return -1;
    if(Mesh->GetStaticMaterials().Num()>1)return Mesh->GetMaterial(1)==Glass?0:-1;
    FMeshDescription* D=Mesh->GetMeshDescription(0);
    if(!D)return -1;
    FStaticMeshAttributes A(*D);
    auto UV=A.GetVertexInstanceUVs();
    TArray<FPolygonID> Polygons;
    for(FTriangleID Tri:D->Triangles().GetElementIDs())
    {
        auto Points=D->GetTriangleVertexInstances(Tri);
        const FVector2f Pbr=UV.Get(Points[0],2);
        if(FMath::Abs(Pbr.X-.119f)<.0001f && FMath::Abs(Pbr.Y-.51f)<.0001f)Polygons.Add(D->GetTrianglePolygon(Tri));
    }
    if(!Polygons.Num())return 0;
    FName Slot=TEXT("NileGlass");
    Mesh->Modify();
    Mesh->GetStaticMaterials().Emplace(Glass,Slot,Slot);
    FPolygonGroupID Group=D->CreatePolygonGroup();
    A.GetPolygonGroupMaterialSlotNames()[Group]=Slot;
    for(FPolygonID P:Polygons)D->SetPolygonPolygonGroup(P,Group);
    Mesh->CommitMeshDescription(0);
    Mesh->Build(true);
    Mesh->MarkPackageDirty();
    return Polygons.Num();
}

int32 UNileWorkshopHost::SeparatePrints(UStaticMesh* Mesh, UMaterialInterface* Paper, const FString& LayerPath)
{
    if(!Mesh || !Paper || !Mesh->GetPathName().StartsWith(TEXT("/Game/NileWorkshop/Meshes/Cairo/")))return -1;
    for(const auto& Slot:Mesh->GetStaticMaterials())if(Slot.MaterialInterface==Paper)return 0;
    FMeshDescription* D=Mesh->GetMeshDescription(0);
    if(!D)return -1;
    TArray<uint8> Layers;
    if(!FFileHelper::LoadFileToArray(Layers,*LayerPath) || Layers.Num()!=D->VertexInstances().Num())return -2;
    FStaticMeshAttributes A(*D);
    auto UV=A.GetVertexInstanceUVs();
    TArray<FPolygonID> Faces;
    for(FTriangleID Tri:D->Triangles().GetElementIDs())
    {
        auto P=D->GetTriangleVertexInstances(Tri);
        if(!Layers.IsValidIndex(P[0].GetValue()) || !Layers.IsValidIndex(P[1].GetValue()) || !Layers.IsValidIndex(P[2].GetValue()))return -3;
        uint8 L=Layers[P[0].GetValue()];
        if(L>3 || L!=Layers[P[1].GetValue()] || L!=Layers[P[2].GetValue()])return -4;
        if(!L)continue;
        const FVector2f Pbr=UV.Get(P[0],2);
        if(FMath::Abs(Pbr.X-(L==3?.381f:.336f))>.0001f)return -5;
        Faces.Add(D->GetTrianglePolygon(Tri));
    }
    if(!Faces.Num())return -6;
    Mesh->Modify();
    for(FVertexInstanceID ID:D->VertexInstances().GetElementIDs())
    {
        const uint8 L=Layers[ID.GetValue()];
        if(L)UV.Set(ID,1,FVector2f(float(L-1),0.f));
    }
    FName Slot=TEXT("NilePhoto");
    Mesh->GetStaticMaterials().Emplace(Paper,Slot,Slot);
    FPolygonGroupID Group=D->CreatePolygonGroup();
    A.GetPolygonGroupMaterialSlotNames()[Group]=Slot;
    for(FPolygonID P:Faces)D->SetPolygonPolygonGroup(P,Group);
    Mesh->CommitMeshDescription(0);
    Mesh->Build(true);
    Mesh->MarkPackageDirty();
    return Faces.Num();
}
