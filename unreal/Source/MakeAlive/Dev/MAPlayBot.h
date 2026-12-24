#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MAPlayBot.generated.h"

class AMAZombieCharacter;
class ASurvivorCharacter;

/**
 * P360: plays the game for a frame-time measurement (-MAPlayBot with -MAVerify=<dir>; never in a normal game).
 * Kills zombies with the survivor's own gun (aim, bursts, reloads, backing off) and takes the next survivor every
 * few seconds through the TAB wheel. The first seconds are not measured; then the engine's CSV profiler runs.
 *   -MAPlayWarm=20 -MAPlaySeconds=60 -MAPlaySwitch=8 -MAPlayNear=12 (hunters kept near the player)
 */
UCLASS()
class UMAPlayBot : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual TStatId GetStatId() const override;
	virtual void Tick(float DeltaTime) override;

private:
	void Count(const APawn& Pawn);
	void Fight(APlayerController& PC, ASurvivorCharacter& Me, float DeltaTime);
	void Command(const TCHAR* Text) const;

	TWeakObjectPtr<AMAZombieCharacter> Target;
	TSet<TWeakObjectPtr<AMAZombieCharacter>> Alive;
	float Played = 0.f, Warm = 20.f, Seconds = 60.f, SwitchEvery = 8.f;
	float ToSwitch = 0.f, ToSpawn = 0.f, ToCount = 0.f, Burst = 0.f, Side = 0.f;
	int32 Want = 12, Near = 0, Kills = 0, Switches = 0, Shots = 0, Reloads = 0, LastRounds = -1;
	int32 Stage = 0; // 0 warming up, 1 measured, 2 pictures, 3 over
	int32 Pictures = 0;
	bool bWasReloading = false;
	TWeakObjectPtr<APawn> LastPawn;
};
