// P294: the in-game check of the runtime city. Runs only with -MACityProbe=<folder> on the command line
// (never in a normal game): once the loader is done and a survivor stands in the city, it takes one short
// scripted walk and writes screenshots and CITYPROBE log lines:
//   spawn view -> standing on the street -> nearest door opened -> inner stair walked up -> fire-escape climb
//   started -> a navmesh path from the survivor -> a vehicle's glovebox searched.
// -MACityProbeQuit asks the game to exit when the walk is over.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MACityProbe.generated.h"

class ASurvivorCharacter;

UCLASS()
class MAKEALIVE_API UMACityProbeSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override { return bWanted && !bFinished; }
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

private:
	void Shot(const TCHAR* Name);
	void Teleport(ASurvivorCharacter* Pawn, const FVector& FeetCm, float YawDeg);
	void Next(float Wait = 1.5f) { ++Phase; Clock = -Wait; }

	bool bWanted = false;
	bool bFinished = false;
	FString OutDir;
	int32 Phase = 0;
	float Clock = 0.f;
	float SinceControl = 0.f;
	float NavWait = 0.f;
	float NavGap = 0.f; // since the first path test that found holes
	bool bControlSeen = false;

	// stair walk
	TArray<FVector> StairPoints;
	int32 StairTarget = 0;
	float StairStartZ = 0.f;
	float StairTime = 0.f;
	float StairLimit = 40.f;
	TArray<FString> StairModels; // still to walk, by library id
	bool bStairListRead = false;
	float StairBestZ = 0.f;
	// climb
	float ClimbTime = 0.f;
	bool bClimbStarted = false;
	float ClimbBestZ = 0.f;
	float ClimbRouteTopZ = 0.f;
	TWeakObjectPtr<class AClimbRoute> ClimbRoute;
};
