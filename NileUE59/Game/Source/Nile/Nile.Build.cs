using System.IO;
using UnrealBuildTool;

public class Nile : ModuleRules
{
    public Nile(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        bUseUnity = false;
        PublicDependencyModuleNames.AddRange(new [] { "Core", "CoreUObject", "Engine", "InputCore" });
        PrivateDependencyModuleNames.AddRange(new [] {
            "ApplicationCore", "Slate", "SlateCore", "RHI", "RenderCore", "Renderer", "MetalRHI", "Projects", "Json"
        });
        PrivateIncludePathModuleNames.Add("MetalCPP");
        string Bridge = Path.GetFullPath(Path.Combine(ModuleDirectory, "../../../Bridge"));
        PublicIncludePaths.Add(Bridge);
        PublicAdditionalLibraries.Add(Path.Combine(Bridge, "libNileBridge.a"));
        PublicFrameworks.AddRange(new [] { "Metal", "MetalKit", "QuartzCore", "Foundation", "AppKit",
            "AVFoundation", "CoreVideo", "CoreMedia", "AudioToolbox", "CoreGraphics", "CoreText", "ImageIO" });
        PublicSystemLibraries.Add("compression");
    }
}
