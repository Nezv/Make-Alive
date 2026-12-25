#include "Modules/ModuleManager.h"
#include "RenderingThread.h"
#include "UObject/UObjectGlobals.h"

class FMakeAliveModule : public FDefaultGameModuleImpl
{
public:
	virtual void StartupModule() override
	{
		// A map is torn down only when its last frames are drawn. Unreal does not wait for that: on the first start of a new build
		// (no pipelines cached, so the menu's first frame takes 5 to 12 s) it freed the dice screen's people under the drawing
		// threads, and about one start in nine died of damaged memory (P375, tools/P375_Port_WaveOne/new_games.py --cold).
		BeforeMap = FCoreUObjectDelegates::PreLoadMap.AddLambda([](const FString&) { FlushRenderingCommands(); });
	}
	virtual void ShutdownModule() override
	{
		FCoreUObjectDelegates::PreLoadMap.Remove(BeforeMap);
	}

private:
	FDelegateHandle BeforeMap;
};

IMPLEMENT_PRIMARY_GAME_MODULE(FMakeAliveModule, MakeAlive, "MakeAlive");
