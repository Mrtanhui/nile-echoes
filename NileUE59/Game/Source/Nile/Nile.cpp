#include "CoreMinimal.h"
#include "Modules/ModuleManager.h"
#include "Misc/Paths.h"
#include "ShaderCore.h"

class FNileModule final : public FDefaultGameModuleImpl
{
public:
    void StartupModule() override
    {
        FDefaultGameModuleImpl::StartupModule();
        if (!FPlatformProperties::RequiresCookedData())
        {
            AddShaderSourceDirectoryMapping(TEXT("/Nile"), FPaths::Combine(FPaths::ProjectDir(), TEXT("Shaders")));
        }
    }
};
IMPLEMENT_PRIMARY_GAME_MODULE(FNileModule, Nile, "Nile");
