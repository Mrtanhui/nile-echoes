using UnrealBuildTool;
public class NileWorkshopHost : ModuleRules
{
    public NileWorkshopHost(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new [] { "Core", "CoreUObject", "Engine" });
        PrivateDependencyModuleNames.AddRange(new [] { "UnrealEd", "AssetRegistry", "MeshDescription", "StaticMeshDescription", "RenderCore", "RHI", "ImageWrapper", "ImageCore", "EditorScriptingUtilities" });
    }
}
