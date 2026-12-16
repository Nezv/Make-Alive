// P284: replays library/gated/runtime_city/pyrandom_vectors.json against FMAPyRandom.
//
//   UnrealEditor-Cmd.exe MakeAlive.uproject -run=MAPyRandomCheck [-in=<json>] -unattended -nop4 -nosplash -NullRHI
//
// Prints `PYRANDOM OK n of n` on success, or the first mismatch and returns 1.
#pragma once

#include "CoreMinimal.h"
#include "Commandlets/Commandlet.h"
#include "MAPyRandomCheckCommandlet.generated.h"

UCLASS()
class UMAPyRandomCheckCommandlet : public UCommandlet
{
	GENERATED_BODY()

public:
	UMAPyRandomCheckCommandlet(const FObjectInitializer& ObjectInitializer);

	virtual int32 Main(const FString& Params) override;
};
