// P288: dumps world_roll.py's world json from C++ (MAWorldRoll) for parity checks.
//
//   UnrealEditor-Cmd.exe MakeAlive.uproject -run=MACityWorldDump -seed=1 -out=<json> [-rules=<path>] -unattended -nop4 -nosplash -NullRHI
//   UnrealEditor-Cmd.exe MakeAlive.uproject -run=MACityWorldDump -seeds=1-20 -out=<dir> [-rules=<path>] -unattended -nop4 -nosplash -NullRHI
//
// Prints CITYWORLD OK ... on success and returns 1 on a read/roll/write failure.
#pragma once

#include "CoreMinimal.h"
#include "Commandlets/Commandlet.h"
#include "MACityWorldDumpCommandlet.generated.h"

UCLASS()
class UMACityWorldDumpCommandlet : public UCommandlet
{
	GENERATED_BODY()

public:
	UMACityWorldDumpCommandlet(const FObjectInitializer& ObjectInitializer);

	virtual int32 Main(const FString& Params) override;
};
