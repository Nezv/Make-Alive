#include "Interfaces/IPluginManager.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "ShaderCore.h"

/** Makes Shaders/*.ush includable by the materials as /Plugin/MALighting/<name>.ush (the buildings' surfaces, F006). */
class FMALightingShadersModule : public IModuleInterface
{
	virtual void StartupModule() override
	{
		const TSharedPtr<IPlugin> Plugin = IPluginManager::Get().FindPlugin(TEXT("MALighting"));
		AddShaderSourceDirectoryMapping(TEXT("/Plugin/MALighting"), FPaths::Combine(Plugin->GetBaseDir(), TEXT("Shaders")));
	}
};

IMPLEMENT_MODULE(FMALightingShadersModule, MALightingShaders)
