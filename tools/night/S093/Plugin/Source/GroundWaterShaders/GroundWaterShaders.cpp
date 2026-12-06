#include "Interfaces/IPluginManager.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "ShaderCore.h"

/** Makes Shaders/GroundWater.ush includable by the materials as /Plugin/GroundWater/GroundWater.ush. */
class FGroundWaterModule : public IModuleInterface
{
	virtual void StartupModule() override
	{
		const TSharedPtr<IPlugin> Plugin = IPluginManager::Get().FindPlugin(TEXT("GroundWater"));
		AddShaderSourceDirectoryMapping(TEXT("/Plugin/GroundWater"), FPaths::Combine(Plugin->GetBaseDir(), TEXT("Shaders")));
	}
};

IMPLEMENT_MODULE(FGroundWaterModule, GroundWaterShaders)
