#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "MAEditorTools.generated.h"

/** P377: the little of C++ that our toolset in Epic's registry (tools/mcp/make_alive_tools.py) needs. */
UCLASS()
class UMAEditorTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Runs one of the game's own commandlets (MACityLayoutDump, ...) in the open editor instead of starting another. -1: no such one. */
	UFUNCTION(BlueprintCallable, Category = "Make Alive")
	static int32 RunGameCommandlet(const FString& Name, const FString& Params);
};
