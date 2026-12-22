// P325: the props loot check in the game. Exists only with -MALootProbe on the command line, beside -MAVerify=<folder>
// (which takes the menu to a city and names the folder): a drawer cabinet and an archive shelving are put in front of
// the survivor, and the survivor's own E (ASurvivorCharacter::Use) scavenges them (the countdown, the noise hook),
// takes their items (the guns and ammo) and walks off one scavenge to stop it. Then the same E on the nearest door and
// at a car (P351), and on a fallen companion's pack up and down a fire
// escape, through a window, and "Talk" to a companion (P355). Pictures and a LOOTPROBE log with an ok or FAILED line for each expectation; quits.
// tools/P325_PropsLoot_WaveOne/loot_probe.py runs it.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MALootProbe.generated.h"

class ALootContainer;
class AClimbRoute;
class AMABreakableWindowActor;
class AMADroppedPack;
class ASurvivorCharacter;

UCLASS()
class MAKEALIVE_API UMALootProbeSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual bool IsTickable() const override { return !bFinished; }
	virtual TStatId GetStatId() const override;

private:
	ALootContainer* Place(const FString& Model, const FVector& At, float Yaw);
	/** The survivor stands Away cm in front of Container and looks at Target. */
	void StandAt(ALootContainer* Container, float Away, const FVector& Target);
	void Look(const FVector& Target);
	void Press();
	/** Logs whether E would now do Verb with Target. */
	void ExpectFocus(const AActor* Target, FName Verb);
	void Expect(bool bOk, const TCHAR* What);
	bool HasItem(FName ItemId) const;
	/** The pictures' own camera, 1 m in front of and above Container, looking at it; Back returns to the survivor's. */
	void Close(ALootContainer* Container);
	void CloseAt(const FVector& Target, const FVector& From);
	void Back();
	FVector ItemCentre(ALootContainer* Container, FName ItemId) const;
	void Shot(const FString& Name) const;
	void Report() const;
	void Next() { ++Step; Since = FPlatformTime::Seconds(); }
	void Finish(const TCHAR* Why);

	ASurvivorCharacter* Survivor() const;

	UPROPERTY() TObjectPtr<ALootContainer> Drawers;
	UPROPERTY() TObjectPtr<ALootContainer> Shelf;
	UPROPERTY() TObjectPtr<class AMADoorActor> Door;
	UPROPERTY() TObjectPtr<class AMADrivableVehicle> Car;
	UPROPERTY() TObjectPtr<class ACameraActor> Camera;
	UPROPERTY() TObjectPtr<ASurvivorCharacter> Fallen;
	UPROPERTY() TObjectPtr<AMADroppedPack> GroundPack;
	UPROPERTY() TObjectPtr<AClimbRoute> Escape;
	bool bShotOnTheWay = false;
	UPROPERTY() TObjectPtr<AMABreakableWindowActor> Window;
	float SillSide = 1.f;
	UPROPERTY() TObjectPtr<ASurvivorCharacter> Friend;
	FVector FriendAt = FVector::ZeroVector;
	bool bWalkedIn = false;
	FVector Start = FVector::ZeroVector;
	int32 Failures = 0;
	FString OutDir;
	double Since = 0.0;
	int32 Step = 0;
	int32 Noises = 0;
	int32 Done = 0;
	bool bFinished = false;
	FDelegateHandle NoiseHandle;
	FDelegateHandle DoneHandle;
};
