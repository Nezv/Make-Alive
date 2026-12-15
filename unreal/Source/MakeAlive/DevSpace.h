#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "DevSpace.generated.h"

class UMAOptionsSubsystem;
class UWorld;
class AMALightingRig;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class ULightComponent;

/** P240: one per game world, made by MADevSpace::ApplyWorld. It ticks after the lighting rig
 *  (TG_PostUpdateWork, the rig ticks at TG_PrePhysics and reapplies its sky every frame), so the
 *  dev sun angle, sun multiplier and fog multiplier it writes are the ones the frame is drawn with.
 *  It also holds what the new-game screen's lights were, so the neutral-light toggle can put them back. */
UCLASS()
class MAKEALIVE_API ADevSpaceActor : public AActor
{
	GENERATED_BODY()

public:
	ADevSpaceActor();

	virtual void Tick(float DeltaSeconds) override;

private:
	struct FDevRigParts
	{
		TWeakObjectPtr<UDirectionalLightComponent> Sun, Moon;
		TWeakObjectPtr<UExponentialHeightFogComponent> Fog;
	};
	struct FDevLightOrig
	{
		float Intensity = 1.f;
		FLinearColor Colour = FLinearColor::White;
	};

	/** Finds the street's rig(s) and, on the new-game screen, its stage and lights. Called now and then, not every tick. */
	void Refresh(UWorld& World);
	/** The dev values, written over the rig's fresh ones (and the dice lights, when neutral light is on). */
	void Apply(UMAOptionsSubsystem* Options, UWorld& World);

	TWeakObjectPtr<UMAOptionsSubsystem> CachedOptions;
	/** One entry per lighting rig in the world, with its sun, moon and fog components. */
	TArray<TPair<TWeakObjectPtr<AMALightingRig>, FDevRigParts>> Parts;
	/** The new-game screen's directional lights, and what each had before neutral light touched it. */
	TArray<TWeakObjectPtr<ULightComponent>> DiceLights;
	TArray<TPair<TWeakObjectPtr<ULightComponent>, FDevLightOrig>> DiceOrig;
	bool bHasStage = false;
	bool bNeutralApplied = false;
	bool bRainSeeded = false; // the saved rain was put on the rain actor (see the tick; the actor may not exist at Begin yet)
	int32 Ticks = 0;
};

/** The Options Dev page (P240): values live in the options subsystem's save beside the other choices
 *  (DevHour in tenths of an hour, DevRain in percent, DevFog and DevSun in tenths, DevNeutral 0/1),
 *  and every setter changes the running world at once. Time and rain go through the rig's and the
 *  rain actor's own setters; the continuous hour, the multipliers and the neutral screen light are
 *  held on the world by ADevSpaceActor, because the rig reapplies its sky over one-shot writes. */
namespace MADevSpace
{
	/** MA.Dev.Show (default 1): the Dev page is in the options when this is on. */
	bool ShowPage();

	/** What the time slider shows: the saved hour, else the hour of the rig's current time of day. */
	float TimeHourForDisplay(const UMAOptionsSubsystem* Options, UWorld* World);
	/** What the rain slider shows: the saved rain, else what the street's rain actor has now. */
	float RainForDisplay(const UMAOptionsSubsystem* Options, UWorld* World);

	/** The hour of day, 0 to 24. Puts the rig on that hour's part of the day (noon, sunrise/dusk or night)
	 *  and lets the helper turn its sun. With bSave false (a slider drag) nothing is written to the file yet. */
	void SetTimeHour(UMAOptionsSubsystem* Options, float Hour, UWorld* World, bool bSave);
	/** Forgets the saved hour: the rig keeps its current time of day and MA.Time / NightJoin are in charge again. */
	void ClearTimeHour(UMAOptionsSubsystem* Options);
	/** How hard it rains, 0 to 1, on the street's rain actor (the weather join tells the ground and the sky). */
	void SetRain(UMAOptionsSubsystem* Options, float Amount, UWorld* World, bool bSave);
	/** Fog density as a multiplier of what the rig asks for now, 0 to 3 (1: as shipped for this time and rain). */
	void SetFogMultiplier(UMAOptionsSubsystem* Options, float Multiplier, UWorld* World, bool bSave);
	/** Sun (and, at night, moon) intensity as a multiplier of the rig's, 0 to 4 (1: as shipped). */
	void SetSunMultiplier(UMAOptionsSubsystem* Options, float Multiplier, UWorld* World, bool bSave);
	/** Neutral white daylight on the new-game screen instead of its warm/cool studio lights, so skin and hair read true. */
	void SetNeutralLight(UMAOptionsSubsystem* Options, bool bOn, UWorld* World, bool bSave);

	// P274: the Dev page's gameplay cheats. Session only (the Options subsystem holds the switches in memory,
	// never in the save file, so they are off at every launch) and each one also has an MA.Dev.* command.
	// ADevSpaceActor enforces them every tick, so they survive possession switches and spawns.
	/** No damage to the local survivor: held at full health, bleeding stopped, trauma cleared. */
	void SetGodMode(UMAOptionsSubsystem* Options, bool bOn, UWorld* World);
	/** Zombies off: MA.Zombie.PoolSize 0 and the active cap 0 from now on (the pool is read at the next start),
	 *  and the activated pooled zombie actors are returned to the pool now. Off restores the cap and pool size. */
	void SetZombiesOff(UMAOptionsSubsystem* Options, bool bOn, UWorld* World);
	/** Freeze zombies: the spawned zombie actors stop (tick off, time dilation 0, movement stopped). The Mass
	 *  entities behind them are not paused - no processor hook exists outside their own files (P274 report). */
	void SetFreezeZombies(UMAOptionsSubsystem* Options, bool bOn, UWorld* World);
	/** Fly: the local pawn flies (MOVE_Flying, capsule collision off: no-clip through walls). */
	void SetFly(UMAOptionsSubsystem* Options, bool bOn, UWorld* World);
	/** Infinite ammo: the local pawn's NightGuns component is refilled while this is on. */
	void SetInfiniteAmmo(UMAOptionsSubsystem* Options, bool bOn, UWorld* World);
	/** Global time dilation, 0.25 to 2 (1: as shipped). */
	void SetTimeScale(UMAOptionsSubsystem* Options, float Scale, UWorld* World);
	/** A debug overlay CVar by its real name (MA.Companion.Debug and friends), set directly. */
	void SetDebugOverlay(const TCHAR* CVarName, bool bOn);
	bool DebugOverlayOn(const TCHAR* CVarName);

	// P292: the city seed typed on the Dev page for the runtime city (New Game's [MACity] bRuntimeCity).
	/** The typed city seed (saved "DevCitySeed"); 0 while none is typed, so New Game rolls its own each roll. */
	int32 CitySeedOverride(const UMAOptionsSubsystem* Options);
	/** Types the next New Game's city seed; 0 clears it (the roll is in charge again). Saved when bSave. */
	void SetCitySeed(UMAOptionsSubsystem* Options, int32 Seed, bool bSave);

	/** One teleport destination for the Dev page list and MA.Dev.Teleport. Id is spawn, a district name
	 *  (centre_downtown and friends), or stair:<n> (n-th AClimbRoute by position). */
	struct FDevTeleportSpot
	{
		FString Label;
		FString Id;
		FVector Location;
	};
	/** Spawn, each district centre (mirrored from the horde director's seeding table), and each building
	 *  with a stair or fire escape in this world (its AClimbRoutes, sorted by place). */
	TArray<FDevTeleportSpot> TeleportSpots(UWorld* World);
	/** Puts the local pawn at the spot (150 cm up, velocity cleared). False when there is no pawn or no spot. */
	bool TeleportToSpot(UWorld* World, const FString& Id);

	/** Puts the world's helper up and applies the saved rain and time of day once. Called from the options' Apply,
	 *  so a fresh start opens on the dev settings; -MARain= and -MATime= on the command line still win at a start. */
	void ApplyWorld(UMAOptionsSubsystem* Options, UWorld* World);
}
