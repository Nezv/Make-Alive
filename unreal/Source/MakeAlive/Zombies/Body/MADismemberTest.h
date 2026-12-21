// P047 Wave Two: the dismemberment's in-game check (Zombie.md, "Dismemberment & Gore"). Dev builds only.
//
// UnrealEditor.exe MakeAlive.uproject /Game/Maps/Street -game -MADismemberTest=<dir> (tools/P047_Dismember_WaveTwo/run_test.py)
// spawns test zombies in front of a camera, shoots each upper arm, a thigh, the head (a pop), a neck (a cut), a shotgun volley
// and a pistol round to the head through the real damage component, and takes a burst of pictures after each hit into <dir>.
// Every step logs "DISMEMBER TEST ..." (the mask, the head, the pieces and where they lie); the game quits at the end.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MADismemberTest.generated.h"

class ACameraActor;
class AMAZombieCharacter;

UCLASS()
class MAKEALIVE_API UMADismemberTestSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

private:
	struct FStep
	{
		double At = 0.0;
		TFunction<void()> Do;
	};

	void Setup();
	AMAZombieCharacter* SpawnZombie(const FVector& Ground);
	void Frame(const FVector& Target, float Distance, float Height, float YawOffset = 25.f);
	void FrameFrom(const FVector& Target, const FVector& From, float Distance, float Height);
	void WarmUp();
	void Shoot(AMAZombieCharacter* Zombie, FName Bone, float Damage, int32 Rounds = 1);
	void Shot(const FString& Name);
	void Report(const TCHAR* What, AMAZombieCharacter* Zombie);
	void Add(double Delay, TFunction<void()> Do);
	void Burst(const FString& Name);

	FString OutDir;
	double Started = -1.0;
	double Cursor = 0.0;
	bool bSetUp = false;
	int32 NextStep = 0;
	TArray<FStep> Steps;
	FVector Ground = FVector::ZeroVector;
	FVector Facing = FVector::ForwardVector;
	FVector Side = FVector::RightVector;

	UPROPERTY(Transient)
	TObjectPtr<ACameraActor> Camera;

	UPROPERTY(Transient)
	TArray<TObjectPtr<AMAZombieCharacter>> Zombies;

	UPROPERTY(Transient)
	TArray<TObjectPtr<AActor>> WarmActors;

	double WarmStarted = 0.0;
};
