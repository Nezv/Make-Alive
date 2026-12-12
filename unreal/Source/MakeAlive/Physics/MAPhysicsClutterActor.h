// P021 (PHYS-07): kickable, noisy street and room clutter.
//
// AMAPhysicsClutterActor is one small loose prop (tin can, paint bucket, bottle, overturned office chair, cardboard
// box). It is a simulating UStaticMeshComponent on the MA_PhysicsClutter profile (MAPhysicsTypes.h) that STARTS ASLEEP:
// a sleeping Chaos body costs no solver time, the actor never ticks and no timer runs, so 500 cans on a street are
// 0 ms idle. It wakes when
//   - a character (survivor or zombie) runs into it above SprintBumpMinSpeedCmS (a sensor sphere; the profile itself
//     ignores the capsules, "nobody walks into it", so walking past never moves it),
//   - it is shot or struck (TakeDamage: FPointDamageEvent) or caught in an explosion (FRadialDamageEvent),
//   - another body hits it (Chaos wakes the body, OnComponentWake starts the watch), or code calls Kick().
// While awake a 5 Hz timer watches it: after SleepAfterSeconds (2.0) below the rest speeds it is put back to sleep
// (PutRigidBodyToSleep), on top of aggressive Chaos sleep thresholds (SleepFamily Custom, multiplier 4) and extra
// damping; MaxAwakeSeconds is the safety net for a prop that rolls forever on a slope.
//
// Noise: every real impact (OnComponentHit, gated by MinImpactSpeedCmS and a HitCooldownSeconds debounce, so a can
// sliding on asphalt never spams) plays a surface-dependent clatter locally and, on the authority, broadcasts
// OnMakeClutterNoise(Location, LoudnessDb) and the static OnAnyClutterNoise (Phase 2's zombie hearing subscribes to
// that one, no actor reference needed). The loudness comes from the clutter kind, the impact speed and the surface the
// prop hit (UMASurfaceImpactData::ImpactLoudnessDb, via the other body's UPhysicalMaterial).
//
// Multiplayer: the actor replicates once (spawn transform + PlacementSeed, which picks the mesh variant / yaw / scale
// identically everywhere); movement is NOT replicated. The authority (server, also a dedicated one: zombies hear on the
// server) applies every kick and multicasts the same quantized velocity change, unreliable, so clients tumble the prop
// the same way locally (the resting pose differs a little between machines, as with any cosmetic client physics).
// Audio is skipped on a dedicated server.
#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "TimerManager.h"
#include "../Data/MASurfaceImpactData.h"
#include "MAPhysicsClutterActor.generated.h"

class AActor;
class AController;
class USoundAttenuation;
class USoundBase;
class USphereComponent;
class UStaticMesh;
class UStaticMeshComponent;
class AMAPhysicsClutterActor;

/** What the prop is. Sets the default mass, loudness and fallback surface (see AMAPhysicsClutterActor::GetKindDefaults). */
UENUM(BlueprintType)
enum class EMAClutterKind : uint8
{
	Generic,
	TinCan,
	PaintBucket,
	Bottle,
	OfficeChair,
	CardboardBox,
};

/** (Location, LoudnessDb in dB SPL at 1 m) of one clutter impact. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMAClutterNoiseSignature, FVector, Location, float, LoudnessDb);

/** The same event for native listeners that follow every clutter actor at once (Phase 2 zombie hearing). Authority only. */
DECLARE_MULTICAST_DELEGATE_ThreeParams(FMAAnyClutterNoise, const AMAPhysicsClutterActor* /*Source*/, const FVector& /*Location*/, float /*LoudnessDb*/);

UCLASS(BlueprintType, Blueprintable, ClassGroup = (MakeAlive))
class MAKEALIVE_API AMAPhysicsClutterActor : public AActor
{
	GENERATED_BODY()

public:
	AMAPhysicsClutterActor();

	// ---- Gameplay API --------------------------------------------------------------------------------------------

	/**
	 * Wake the prop and change its velocity by VelocityChange (cm/s, world space) applied at WorldLocation (an off-centre
	 * point makes it tumble). Authority only: the server applies it and tells every client. Safe on an already-awake prop.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Clutter")
	void Kick(FVector VelocityChange, FVector WorldLocation);

	/** Explosion helper: kicks away from Origin, PeakSpeedCmS at the origin falling linearly to 0 at Radius. Authority only. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Clutter")
	void ApplyRadialBlast(FVector Origin, float Radius, float PeakSpeedCmS);

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Clutter")
	bool IsClutterAwake() const;

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Clutter")
	UStaticMeshComponent* GetClutterMesh() const { return Mesh; }

	/** Fired on the authority (and in standalone) for every impact loud enough to be heard. */
	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Clutter")
	FMAClutterNoiseSignature OnMakeClutterNoise;

	/** Native firehose of the same events from every clutter actor. Authority only. */
	static FMAAnyClutterNoise OnAnyClutterNoise;

	// ---- Setup ---------------------------------------------------------------------------------------------------

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter")
	EMAClutterKind Kind = EMAClutterKind::Generic;

	/** Picks the mesh variant, scale jitter and (optionally) yaw. 0 on the authority: derived from the placement. Replicated. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_PlacementSeed, Category = "MakeAlive|Clutter")
	int32 PlacementSeed = 0;

	/** Variants the seed chooses from. Empty: the mesh set on the component is used. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter")
	TArray<TObjectPtr<UStaticMesh>> MeshVariants;

	/** +-fraction of uniform scale from the seed, 0 = none. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter", meta = (ClampMin = "0", ClampMax = "0.5"))
	float ScaleJitter = 0.f;

	/** Spin the prop to a random yaw from the seed (scatter). Off keeps the placed rotation. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter")
	bool bRandomizeYawFromSeed = false;

	/** 0: the kind's mass. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter", meta = (ClampMin = "0", Units = "kg"))
	float MassKgOverride = 0.f;

	/** 0: the kind's loudness at the reference impact speed, dB SPL at 1 m. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Noise", meta = (ClampMin = "0", ClampMax = "140", Units = "dB"))
	float LoudnessDbOverride = 0.f;

	// ---- Waking --------------------------------------------------------------------------------------------------

	/** A character below this speed (cm/s) walks through its sensor without effect. Walk is 500, sprint 800. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Wake", meta = (ClampMin = "0", Units = "cm/s"))
	float SprintBumpMinSpeedCmS = 650.f;

	/** Fraction of the runner's speed the prop is kicked with (before the mass falloff). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Wake", meta = (ClampMin = "0", ClampMax = "2"))
	float BumpSpeedTransfer = 0.7f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Wake", meta = (ClampMin = "0", Units = "s"))
	float BumpCooldownSeconds = 0.5f;

	/** Sensor radius beyond the mesh bounds. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Wake", meta = (ClampMin = "0", Units = "cm"))
	float SensorMarginCm = 12.f;

	/** Velocity change of a shot or blow at 20 damage (scaled by damage 0.5..2x, and by 1/(1 + mass/8)). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Wake", meta = (ClampMin = "0", Units = "cm/s"))
	float HitKickSpeedCmS = 450.f;

	/** Velocity change an explosion (FRadialDamageEvent) gives at its origin. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Wake", meta = (ClampMin = "0", Units = "cm/s"))
	float ExplosionKickSpeedCmS = 1400.f;

	// ---- Sleeping ------------------------------------------------------------------------------------------------

	/** Below both rest speeds for this long, back to sleep. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Sleep", meta = (ClampMin = "0.1", Units = "s"))
	float SleepAfterSeconds = 2.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Sleep", meta = (ClampMin = "0", Units = "cm/s"))
	float RestLinearSpeedCmS = 8.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Sleep", meta = (ClampMin = "0", Units = "deg/s"))
	float RestAngularSpeedDeg = 25.f;

	/** Forced to sleep after this long awake whatever it is doing (a can rolling down a slope). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Sleep", meta = (ClampMin = "1", Units = "s"))
	float MaxAwakeSeconds = 20.f;

	// ---- Noise ---------------------------------------------------------------------------------------------------

	/** An impact slower than this along the contact normal (cm/s) is a slide or a roll: no sound, no event. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Noise", meta = (ClampMin = "0", Units = "cm/s"))
	float MinImpactSpeedCmS = 70.f;

	/** At most one clatter per this many seconds per prop (debounce for bounces and chatter). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Noise", meta = (ClampMin = "0", Units = "s"))
	float HitCooldownSeconds = 0.25f;

	/** The impact speed the kind's loudness is given for; 6 dB per doubling above and below. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Noise", meta = (ClampMin = "1", Units = "cm/s"))
	float ReferenceImpactSpeedCmS = 300.f;

	/** Quieter than this is not broadcast (still plays its sound). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Noise", meta = (ClampMin = "0", Units = "dB"))
	float MinBroadcastLoudnessDb = 35.f;

	/** Where the surface's ImpactLoudnessDb comes from (DA_SurfaceImpacts, P016). Empty or missing: the kind's own number. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Noise")
	TSoftObjectPtr<UMASurfaceImpactData> SurfaceData;

	/** Played on any surface without its own entry below. Empty: silent (the noise event is still sent). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Noise")
	TObjectPtr<USoundBase> ClatterSound;

	/** Per surface the prop hit (not its own): wood, metal, concrete... */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Noise")
	TMap<EMASurfaceType, TObjectPtr<USoundBase>> SurfaceClatterSounds;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Clutter|Noise")
	TObjectPtr<USoundAttenuation> ClatterAttenuation;

	// ---- Engine --------------------------------------------------------------------------------------------------

	virtual float TakeDamage(float DamageAmount, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	UFUNCTION()
	void OnRep_PlacementSeed();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Kick(FVector_NetQuantize10 VelocityChange, FVector_NetQuantize10 WorldLocation);

	UFUNCTION()
	void OnMeshHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit);

	UFUNCTION()
	void OnMeshWake(UPrimitiveComponent* WakingComponent, FName BoneName);

	UFUNCTION()
	void OnMeshSleep(UPrimitiveComponent* SleepingComponent, FName BoneName);

	UFUNCTION()
	void OnSensorBeginOverlap(UPrimitiveComponent* OverlappedComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);

private:
	struct FKindDefaults
	{
		float MassKg;
		float LoudnessDb;
		EMASurfaceType Surface;
	};
	static FKindDefaults GetKindDefaults(EMAClutterKind InKind);

	void ApplySeedVariation();
	void SizeSensor();
	void ApplyKickLocal(const FVector& VelocityChange, const FVector& WorldLocation);
	void SendToSleep();
	void StartRestWatch();
	void StopRestWatch();
	void RestWatchTick();
	float GetMassKg() const;

	UPROPERTY(VisibleAnywhere, Category = "MakeAlive|Clutter")
	TObjectPtr<UStaticMeshComponent> Mesh;

	/** Query-only sphere around the prop that overlaps the capsules (the profile ignores them). */
	UPROPERTY(VisibleAnywhere, Category = "MakeAlive|Clutter")
	TObjectPtr<USphereComponent> KickSensor;

	FTimerHandle RestTimer;
	float RestSeconds = 0.f;
	float AwakeSeconds = 0.f;
	float LastHitTime = -1000.f;
	float LastBumpTime = -1000.f;

	bool bBegunPlay = false;
	int32 AppliedSeed = 0;
	FVector BaseScale = FVector::OneVector;
	FRotator BaseRotation = FRotator::ZeroRotator;
	TObjectPtr<UMASurfaceImpactData> LoadedSurfaceData;
};
