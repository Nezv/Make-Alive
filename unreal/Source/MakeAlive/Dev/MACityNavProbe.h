// P298: the in-game navmesh measurement of the runtime city. Runs only with -MACityNavProbe=<folder> on a RuntimeCity map
// (never in a normal game). Once a survivor stands in the city it logs CITYNAV lines:
//   - the time since control until the first complete path, and until 5 "zombies" (points 20-50 m from the survivor, eight
//     headings) each have a complete path to the survivor;
//   - tile counts and whether the navmesh is still building, every 5 s;
//   - frame hitches (frames over 33 / 50 / 100 ms, the probe's own path queries taken out) in the first 30 s and in total;
//   - one short walk forward after -MACityNavProbeWalkAt seconds (default 60) and the same path timing at its end.
// -MACityNavProbeSecs=<n> (default 100) ends the run; -MACityNavProbeQuit exits the game then. -MACityNavProbeShots takes
// a screenshot at the end.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MACityNavProbe.generated.h"

class ASurvivorCharacter;

UCLASS()
class MAKEALIVE_API UMACityNavProbeSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override { return bWanted && !bFinished; }

private:
	/** Zombie proxies: points on eight headings and three distances round Centre, projected to the navmesh when asked. */
	void ProbePaths(const FVector& CentreCm, double Now, const TCHAR* Tag);
	void StartRound(const FVector& CentreCm, double Now, const TCHAR* Tag);
	void Finish(UWorld* World);

	bool bWanted = false;
	bool bFinished = false;
	bool bControlSeen = false;
	double ControlTime = 0.0;
	float Secs = 100.f;
	float WalkAt = 60.f;
	FString OutDir;

	// rounds of path timing: 0 = standing at control, 1 = after the walk
	struct FRound
	{
		FString Tag;
		FVector Centre = FVector::ZeroVector;
		double Start = 0.0;
		double FirstPath = -1.0;
		double FivePaths = -1.0;
		double FirstRing[5] = { -1.0, -1.0, -1.0, -1.0, -1.0 };
		int32 BestOk = 0;
		bool bActive = false;
	};
	FRound Round;
	TArray<FString> RoundResults;
	double NextProbe = 0.0;
	double NextReport = 0.0;
	double LastProbeMs = 0.0;
	double TotalProbeMs = 0.0;
	int32 ProbeCalls = 0;

	// the walk
	bool bWalking = false;
	bool bWalked = false;
	double WalkEnd = 0.0;
	FVector WalkStart = FVector::ZeroVector;

	// hitches
	int32 Frames = 0;
	int32 Over33 = 0, Over50 = 0, Over100 = 0;
	int32 Over33Early = 0, Over50Early = 0, Over100Early = 0, FramesEarly = 0;
	double Worst = 0.0, WorstEarly = 0.0;
	int32 HitchLogs = 0;
};
