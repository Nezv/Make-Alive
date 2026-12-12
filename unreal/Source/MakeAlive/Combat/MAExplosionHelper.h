// P029 (PHYS-15): one call for a blast. UMAExplosionHelper::DetonateRadial (server only) finds what the shock reaches
// with a sphere overlap, then asks each candidate whether the blast really gets to it: a line on the Bullet channel
// (MAPhysics::ECC_Bullet, the same one the bullets use) from the origin to several points of the target. A target whose
// every line is stopped by a wall is shielded: no damage, no impulse. A wall blocks at once when it is concrete, brick,
// asphalt or metal at any thickness; glass, wood and the doors/panes themselves do not shield (they break instead).
//
//   - damage: inverse square, Damage at InnerRadius and Damage * (Inner/d)^2 beyond it, 0 at Radius (the sphere);
//     UGameplayStatics::ApplyPointDamage-like, via TakeDamage with an FRadialDamageEvent;
//   - Chaos impulse: ragdolls (UMARagdollComponent::StartRagdoll, or AddImpulse on a simulating skeletal mesh) and
//     AMAPhysicsClutterActor (Kick) get an impulse that also falls with the inverse square;
//   - AMADoorActor: bashed with enough damage to splinter inside DoorBreakFraction of the radius, closer than that
//     the leaf is flung open (barge) when it survives;
//   - AMABreakableWindowActor: every pane inside the radius breaks (cause Explosion), shielded or not by walls is checked
//     the same way, a pane being glass never shields itself;
//   - dismemberment: a pawn that takes at least DismemberDamage reports OnLimbBlast (Actor, nearest bone, impulse) for
//     the dismemberment system to bind; nothing here cuts a limb itself;
//   - sound: a 180 m hearing noise (UAISense_Hearing) and a multicast FX cue (sound/Niagara by soft ref, skipped if empty).
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "GameFramework/Actor.h"
#include "UObject/SoftObjectPtr.h"
#include "MAExplosionHelper.generated.h"

class USoundBase;
class AController;

USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAExplosionParams
{
	GENERATED_BODY()

	/** Hit points at InnerRadius. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Explosion") float Damage = 250.f;
	/** Full damage inside this (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Explosion") float InnerRadius = 150.f;
	/** Nothing is reached beyond this (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Explosion") float Radius = 900.f;
	/** Impulse (kg*cm/s) on a ragdoll at InnerRadius, inverse square beyond. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Explosion") float ImpulseAtInner = 90000.f;
	/** Velocity change (cm/s) a clutter prop gets at InnerRadius, inverse square beyond. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Explosion") float ClutterSpeedAtInner = 2200.f;
	/** Upward share added to every push (0..1), so things are lifted and thrown. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Explosion") float UpwardBias = 0.35f;
	/** Doors inside this fraction of Radius splinter; the rest of the doors in range are flung open. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Explosion") float DoorBreakFraction = 0.5f;
	/** A pawn with at least this much damage gets the limb hook. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Explosion") float DismemberDamage = 120.f;
	/** The hearing noise (cm). 180 m. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Explosion") float NoiseRangeCm = 18000.f;
	/** Windows: broken within this (cm); 0 = the whole Radius times WindowRadiusScale. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Explosion") float WindowRadiusScale = 1.5f;
};

/** Server: a pawn took a dismembering blast. Bone is the one nearest the origin (NAME_None if unknown), Impulse in kg*cm/s. */
DECLARE_MULTICAST_DELEGATE_FourParams(FMAExplosionLimbBlast, AActor* /*Victim*/, FName /*Bone*/, const FVector& /*Impulse*/, float /*Damage*/);
/** Every machine: where it went off, for the dust/flash/sound. */
DECLARE_MULTICAST_DELEGATE_TwoParams(FMAExplosionCue, const FVector& /*Origin*/, float /*Radius*/);

/** What one detonation did (server). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAExplosionResult
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Explosion") int32 ActorsDamaged = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Explosion") int32 Shielded = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Explosion") int32 RagdollsPushed = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Explosion") int32 ClutterPushed = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Explosion") int32 DoorsBroken = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Explosion") int32 DoorsFlung = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Explosion") int32 WindowsBroken = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Explosion") int32 LimbHooks = 0;
};

UCLASS()
class MAKEALIVE_API UMAExplosionHelper : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMAExplosionHelper* Get(const UWorld* World) { return World ? World->GetSubsystem<UMAExplosionHelper>() : nullptr; }

	/** Server only (a client call does nothing and returns an empty result). Causer: the grenade/barrel; Instigator: who gets the blame. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Explosion")
	FMAExplosionResult DetonateRadial(FVector Origin, const FMAExplosionParams& Params, AActor* Causer = nullptr, AController* InstigatorController = nullptr);

	/** Static convenience: finds the world's helper. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Explosion", meta = (WorldContext = "WorldContextObject"))
	static FMAExplosionResult Detonate(UObject* WorldContextObject, FVector Origin, const FMAExplosionParams& Params, AActor* Causer = nullptr, AController* InstigatorController = nullptr);

	/** Does the blast from Origin reach Target? (lines to the centre, top and bottom of its bounds; a hard wall in the way
	 *  of all of them shields it.) Public so AI and the checks can ask. */
	bool IsExposed(const FVector& Origin, const AActor* Target, const AActor* Causer) const;

	/** Inverse-square scale: 1 inside InnerRadius, (Inner/d)^2 beyond, 0 at or beyond Radius. */
	static float Falloff(float Distance, float InnerRadius, float Radius);

	/** Bind the dismemberment system here. */
	FMAExplosionLimbBlast OnLimbBlast;
	/** Server and clients (called by the multicast). */
	FMAExplosionCue OnCue;

	/** MA.Explosion.Log 1 logs each detonation. */
	void Cue(const FVector& Origin, float Radius);

	UPROPERTY(EditAnywhere, Category = "Explosion|Cue") TSoftObjectPtr<USoundBase> BoomSound;
};

/** The replicated flash of one blast: spawned by the server at the origin, every machine plays the cue in BeginPlay
 *  (UMAExplosionHelper::Cue: the boom and OnCue for dust/flash listeners) and it removes itself after a few seconds. */
UCLASS(NotBlueprintable)
class MAKEALIVE_API AMAExplosionCueActor : public AActor
{
	GENERATED_BODY()
public:
	AMAExplosionCueActor();
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	UPROPERTY(Replicated) float BlastRadius = 900.f;
};
