// P321 HR: the hit reactions' and the crawler's in-game check (Zombie.md, "Hit Reactions & Crawler"). Dev builds only.
//
// UnrealEditor.exe MakeAlive.uproject /Game/Maps/Street -game -MAHitReactTest=<dir> (tools/P321_ZombieMotion_WaveTwo/hitreact_test.py)
// spawns zombies in front of a camera and, through the real damage component: shoots a thigh (knockdown, get-up), the chest and an
// arm of a walking zombie (stagger, slow), the head (ragdoll death), severs a leg (drop, crawl) and drives a Crawler-class zombie
// into a gallop and a pounce. Frames go into <dir> as <case>_<n>.png; every step logs "HITREACT TEST ..."; the game quits at the end.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MAHitReactTest.generated.h"

class ACameraActor;
class AMAZombieCharacter;

UCLASS()
class MAKEALIVE_API UMAHitReactTestSubsystem : public UTickableWorldSubsystem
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
	AMAZombieCharacter* SpawnZombie(const FVector& Ground, bool bCrawlerClass = false);
	void Frame(const FVector& Target, float Distance, float Height, float YawOffset = 70.f);
	void Shoot(AMAZombieCharacter* Zombie, FName Bone, float Damage);
	void Shot(const FString& Name);
	void Report(const FString& What, AMAZombieCharacter* Zombie);
	void Add(double Delay, TFunction<void()> Do);
	/** Count pictures, Gap seconds apart, each with a report line (clip, speed, offset) for the zombie. */
	void Film(const FString& Name, AMAZombieCharacter* Zombie, int32 Count, double Gap);

	FString OutDir;
	double Started = -1.0;
	double Cursor = 0.0;
	bool bSetUp = false;
	bool bWarm = false;
	double WarmStarted = 0.0;
	int32 NextStep = 0;
	TArray<FStep> Steps;
	FVector Ground = FVector::ZeroVector;
	FVector Facing = FVector::ForwardVector;
	FVector Side = FVector::RightVector;

	/** Zombies walked by the test (no AI): the direction each is pushed along every frame. */
	TMap<TWeakObjectPtr<AMAZombieCharacter>, FVector> Drive;
	TMap<TWeakObjectPtr<AMAZombieCharacter>, FVector> ShotFrom;

	UPROPERTY(Transient)
	TObjectPtr<ACameraActor> Camera;

	UPROPERTY(Transient)
	TArray<TObjectPtr<AMAZombieCharacter>> Zombies;
};
