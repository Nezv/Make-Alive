// P027 (PHYS-13): surface-driven footsteps, foley and the loudness radius a step carries to the zombies.
//
// UMAFootstepComponent goes on any ACharacter (survivor or zombie). A step is fired by
//   1. NotifyFootstep(bRightFoot): call it from an AnimNotify / the animation blueprint's foot-plant event, or
//   2. the distance fallback: while the owner moves on the ground, one step per StepDistance* of ground covered
//      (until Phase 3's animation blueprints land). The fallback pauses for NotifyGraceSeconds after every
//      NotifyFootstep, so a notify-driven rig never double-steps.
// Standing still costs nothing: Tick returns before touching anything when the owner is below MinMoveSpeedCmS,
// and a step does ONE line trace (down from the foot, returning the UPhysicalMaterial), never a per-frame one.
// SetFootstepsEnabled(false) (a corpse, a ragdoll) turns the tick off altogether.
//
// What a step does:
//   - finds the surface: the traced UPhysicalMaterial through DA_SurfaceImpacts (P016), else a component tag
//     "MA_Surface_<EMASurfaceType name>", else DefaultSurface;
//   - checks the street's AGroundWater: standing water over the ground surfaces (PuddleDepthCm) makes it a Puddle
//     step (splash audio + ripples), the Water surface likewise;
//   - checks the broken-glass floor zones (UMAFootstepSubsystem::AddBrokenGlassZone, which the window actor calls
//     when a pane shatters; or the tag "MA_BrokenGlass" on the hit component or actor; or the Glass surface);
//   - plays the matched sound bank (asphalt, concrete, hollow wood, metal stair, grass/dirt, glass crunch, puddle);
//   - computes the acoustic emission radius: Crouch 2.5 m, Walk 6 m, Sprint 14 m, +60 % on broken glass or on a
//     metal fire escape (Metal surface at/above FireEscapeMinZCm, or the tag "MA_FireEscape").
// A landing after a fall of LandMinSpeedCmS or more is a step as well (a hard one past LandHardSpeedCmS).
//
// Multiplayer: the component is not replicated; every machine runs its own off the (replicated) movement and plays
// its own audio, skipped on a dedicated server and beyond MaxAudibleDistanceCm of the listener (a client then does
// no trace either). The NOISE (OnFootstepNoise, the static OnAnyFootstepNoise) is raised on the owner's authority
// only: that is where zombies hear.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "GameplayTagContainer.h"
#include "Subsystems/WorldSubsystem.h"
#include "../Data/MASurfaceImpactData.h"
#include "MAFootstepComponent.generated.h"

class AGroundWater;
class ACharacter;
class USoundAttenuation;
class USoundBase;
class USoundConcurrency;
class UMAFootstepComponent;

/** How the owner moves; sets the step's loudness radius. */
UENUM(BlueprintType)
enum class EMAFootstepGait : uint8
{
	Crouch,
	Walk,
	Sprint,
};

/** The sound families a step can play. Several surfaces share one (Default, Flesh, HeadBone take DefaultSurface's). */
UENUM(BlueprintType)
enum class EMAFootstepSet : uint8
{
	Asphalt,
	Concrete,
	Wood,
	Metal,
	Dirt,
	Glass,
	Puddle,
};

/** Everything about one step, for FX, the HUD and the noise listeners. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAFootstepEvent
{
	GENERATED_BODY()

	/** On the ground, under the foot. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep")
	FVector Location = FVector::ZeroVector;

	/** The physical surface (Water for a puddle over the ground, Glass for broken glass). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep")
	EMASurfaceType Surface = EMASurfaceType::Default;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep")
	EMAFootstepSet Set = EMAFootstepSet::Concrete;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep")
	EMAFootstepGait Gait = EMAFootstepGait::Walk;

	/** Where a listener hears it: the gait's radius, times LoudSurfaceMultiplier on broken glass or a metal escape. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep", meta = (Units = "cm"))
	float RadiusCm = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep")
	bool bRightFoot = false;

	/** Standing water over the ground (or the Water surface). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep")
	bool bPuddle = false;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep")
	bool bBrokenGlass = false;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep")
	bool bMetalEscape = false;

	/** A landing, not a stride. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep")
	bool bLanding = false;

	/** The surface's MA.Footstep.* tag from DA_SurfaceImpacts, invalid when that asset is not there. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Footstep")
	FGameplayTag FootstepTag;
};

/** One step, on every machine (cosmetics: dust, ripples). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAFootstepSignature, const FMAFootstepEvent&, Step);

/** A step's noise: where, how far it carries, and the gait. Authority only. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAFootstepNoiseSignature, FVector, Location, float, RadiusCm, EMAFootstepGait, Gait);

/** The same for native listeners that follow every walker at once (Phase 2 zombie hearing). Authority only. */
DECLARE_MULTICAST_DELEGATE_TwoParams(FMAAnyFootstepNoise, const AActor* /*Source*/, const FMAFootstepEvent& /*Step*/);

/** One set's loaded sounds. */
USTRUCT()
struct FMAFootstepBank
{
	GENERATED_BODY()

	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> Sounds;

	int32 Last = -1;
	bool bResolved = false;
};

/**
 * What every footstep component of a world shares: the loaded sound banks, the broken-glass floor zones, the
 * DA_SurfaceImpacts asset and the (found once) AGroundWater.
 *
 * Sound assets are looked up by convention, /Game/Audio/Steps/SW_step_<key>_<1..8> (key: asphalt, concrete, wood,
 * metal, grass, gravel for Glass, slap for Puddle; assets/sounds/CREDITS.md lists the CC0 files), unless a bank was
 * given with SetBank. A set without sounds is silent (logged once) but its noise radius still goes out.
 */
UCLASS()
class MAKEALIVE_API UMAFootstepSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	/** The folder of the conventional sound assets. */
	static const FString& SoundFolder();

	/** Replaces a set's sounds (a Blueprint or a data asset that owns the audio assets). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Footstep")
	void SetBank(EMAFootstepSet Set, const TArray<USoundBase*>& Sounds);

	/** A random sound of the set, never the same one twice running; nullptr when it has none. */
	USoundBase* PickSound(EMAFootstepSet Set);

	/**
	 * A patch of broken glass on the floor (a shattered window's sill and the floor below it). Steps inside it crunch
	 * and are 60 % louder. Zones of a destroyed Owner vanish; LifetimeSeconds 0 keeps it for the level.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Footstep")
	void AddBrokenGlassZone(FVector Center, float RadiusCm, AActor* Owner = nullptr, float LifetimeSeconds = 0.f);

	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Footstep")
	void RemoveBrokenGlassZones(AActor* Owner);

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Footstep")
	bool IsOnBrokenGlass(FVector At) const;

	/** The shared DA_SurfaceImpacts, loaded on first use. nullptr if it is missing. */
	const UMASurfaceImpactData* GetSurfaceData();

	/** The street's water, searched at most every two seconds while there is none. nullptr if the map has none. */
	AGroundWater* GetWater();

	virtual void Deinitialize() override;

private:
	struct FGlassZone
	{
		FVector Center;
		float RadiusCm;
		float ExpireAt; // world seconds, 0 = never
		TWeakObjectPtr<AActor> Owner;
		bool bHasOwner;
	};

	void ResolveBank(EMAFootstepSet Set, FMAFootstepBank& Bank);

	UPROPERTY(Transient)
	TMap<EMAFootstepSet, FMAFootstepBank> Banks;

	UPROPERTY(Transient)
	TObjectPtr<UMASurfaceImpactData> SurfaceData;

	TWeakObjectPtr<AGroundWater> Water;
	TArray<FGlassZone> GlassZones;
	double NextWaterSearch = 0.0;
	bool bSurfaceDataTried = false;
};

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMAFootstepComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMAFootstepComponent();

	// ---- API -----------------------------------------------------------------------------------------------------

	/** A foot lands: call it from the AnimNotify (or the animation blueprint). Ignored when the owner is not moving on the ground. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Footstep")
	void NotifyFootstep(bool bRightFoot);

	/** Off for a corpse or a ragdoll: no tick, no steps. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Footstep")
	void SetFootstepsEnabled(bool bEnabled);

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Footstep")
	bool AreFootstepsEnabled() const { return bFootstepsEnabled; }

	/** Forces the gait (a zombie's shamble is always Walk, a stalking survivor always Crouch). ClearGaitOverride goes back to the movement. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Footstep")
	void SetGaitOverride(EMAFootstepGait Gait);

	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Footstep")
	void ClearGaitOverride() { bUseGaitOverride = false; }

	/** The gait the owner moves in now: the override, else crouching, else the speed against SprintSpeedThresholdCmS. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Footstep")
	EMAFootstepGait GetCurrentGait() const;

	/** The base radius of a gait, times LoudSurfaceMultiplier when bLoudSurface (broken glass, metal fire escape). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Footstep")
	float GetEmissionRadiusCm(EMAFootstepGait Gait, bool bLoudSurface) const;

	/** How far the owner is heard right now, in its gait, on the surface of its last step (0 when standing still). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Footstep")
	float GetCurrentEmissionRadiusCm() const;

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Footstep")
	const FMAFootstepEvent& GetLastStep() const { return LastStep; }

	/** One per step on every machine. */
	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Footstep")
	FMAFootstepSignature OnFootstep;

	/** One per step on the authority: where zombies hear. */
	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Footstep")
	FMAFootstepNoiseSignature OnFootstepNoise;

	/** Native firehose of every walker's steps. Authority only. */
	static FMAAnyFootstepNoise OnAnyFootstepNoise;

	// ---- Acoustic radius -----------------------------------------------------------------------------------------

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Noise", meta = (ClampMin = "0", Units = "cm"))
	float CrouchRadiusCm = 250.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Noise", meta = (ClampMin = "0", Units = "cm"))
	float WalkRadiusCm = 600.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Noise", meta = (ClampMin = "0", Units = "cm"))
	float SprintRadiusCm = 1400.f;

	/** Broken glass and metal fire escapes: +60 %. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Noise", meta = (ClampMin = "1"))
	float LoudSurfaceMultiplier = 1.6f;

	/** Metal at or above this world Z is a stair or fire escape, not a manhole (street level is Z 0). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Noise", meta = (Units = "cm"))
	float FireEscapeMinZCm = 150.f;

	// ---- Gait and the distance fallback -------------------------------------------------------------------------

	/** Ground speed at which Walk becomes Sprint (walk is 500 cm/s, sprint 800). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Gait", meta = (ClampMin = "0", Units = "cm/s"))
	float SprintSpeedThresholdCmS = 650.f;

	/** Below this ground speed the owner is standing: the tick does nothing. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Gait", meta = (ClampMin = "0", Units = "cm/s"))
	float MinMoveSpeedCmS = 20.f;

	/** While off, only NotifyFootstep makes steps. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Gait")
	bool bDistanceFallback = true;

	/** Ground covered between two steps, per gait (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Gait", meta = (ClampMin = "10", Units = "cm"))
	float StepDistanceCrouchCm = 90.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Gait", meta = (ClampMin = "10", Units = "cm"))
	float StepDistanceWalkCm = 170.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Gait", meta = (ClampMin = "10", Units = "cm"))
	float StepDistanceSprintCm = 240.f;

	/** The fallback keeps quiet this long after a NotifyFootstep (an animation that notifies is in charge). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Gait", meta = (ClampMin = "0", Units = "s"))
	float NotifyGraceSeconds = 0.6f;

	/** Two steps closer than this are one (a notify and the fallback, or both feet in one frame). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Gait", meta = (ClampMin = "0", Units = "s"))
	float MinStepIntervalSeconds = 0.12f;

	/** A fall at this speed or faster (cm/s) makes a landing step. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Gait", meta = (ClampMin = "0", Units = "cm/s"))
	float LandMinSpeedCmS = 300.f;

	/** A fall this fast (cm/s) lands as a Sprint step, below it as Walk. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Gait", meta = (ClampMin = "0", Units = "cm/s"))
	float LandHardSpeedCmS = 700.f;

	// ---- Surface -------------------------------------------------------------------------------------------------

	/** What a step is on when the trace finds no usable physical material (and for Flesh and HeadBone). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Surface")
	EMASurfaceType DefaultSurface = EMASurfaceType::Concrete;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Surface")
	TEnumAsByte<ECollisionChannel> TraceChannel = ECC_Visibility;

	/** The trace starts this far above the foot and ends TraceDownCm below it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Surface", meta = (ClampMin = "1", Units = "cm"))
	float TraceUpCm = 30.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Surface", meta = (ClampMin = "1", Units = "cm"))
	float TraceDownCm = 70.f;

	/** The foot bones the trace is taken under (MetaHuman). Missing: the owner's capsule. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Surface")
	FName LeftFootBone = TEXT("foot_l");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Surface")
	FName RightFootBone = TEXT("foot_r");

	/** Standing water at least this deep (AGroundWater::GetWaterDepth, cm) over the ground is a puddle. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Surface", meta = (ClampMin = "0", Units = "cm"))
	float PuddleDepthCm = 0.3f;

	/** The water only covers the street: feet higher than the water's BaseZ plus this are never in it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Surface", meta = (ClampMin = "0", Units = "cm"))
	float WaterMaxFootHeightCm = 40.f;

	// ---- Audio ---------------------------------------------------------------------------------------------------

	/** Nothing is played (and no client trace is made) for a step farther than this from the listener. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Audio", meta = (ClampMin = "0", Units = "cm"))
	float MaxAudibleDistanceCm = 3000.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Audio", meta = (ClampMin = "0", ClampMax = "2"))
	float VolumeCrouch = 0.3f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Audio", meta = (ClampMin = "0", ClampMax = "2"))
	float VolumeWalk = 0.65f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Audio", meta = (ClampMin = "0", ClampMax = "2"))
	float VolumeSprint = 1.f;

	/** Extra volume on broken glass and metal escapes. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Audio", meta = (ClampMin = "0", ClampMax = "2"))
	float LoudSurfaceVolumeScale = 1.25f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Audio", meta = (ClampMin = "0", ClampMax = "0.5"))
	float PitchJitter = 0.06f;

	/** Empty: the sounds' own attenuation. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Audio")
	TObjectPtr<USoundAttenuation> Attenuation;

	/** Empty: no limit on simultaneous steps. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Footstep|Audio")
	TObjectPtr<USoundConcurrency> Concurrency;

	// ---- Engine --------------------------------------------------------------------------------------------------

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	UFUNCTION()
	void HandleLanded(const FHitResult& Hit);

private:
	bool IsGrounded() const;
	float GroundSpeed() const;
	float StepDistanceCm(EMAFootstepGait Gait) const;
	float FeetZ() const;
	FVector FootLocation(bool bRightFoot) const;
	EMAFootstepSet SetOfSurface(EMASurfaceType Surface) const;

	/** One step: trace, classify, sound, noise. Returns false when it was debounced or culled. */
	bool FireStep(bool bRightFoot, EMAFootstepGait Gait, bool bLanding);

	TWeakObjectPtr<ACharacter> Character;
	FMAFootstepEvent LastStep;
	EMAFootstepGait GaitOverride = EMAFootstepGait::Walk;
	bool bUseGaitOverride = false;
	bool bFootstepsEnabled = true;
	bool bNextFootRight = false;
	bool bWasMoving = false;
	bool bHasLastStep = false;
	float AccumulatedCm = 0.f;
	float PeakFallSpeed = 0.f;
	float LastNotifyTime = -1000.f;
	float LastStepTime = -1000.f;
};
