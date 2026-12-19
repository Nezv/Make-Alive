// P018 (PHYS-04): lethal death ragdoll with a corpse sleep-freeze.
//
// UMARagdollComponent turns a dead character into a Chaos ragdoll on the human physics asset (P017), inheriting the
// character's velocity and the killing hit's impulse, then watches the bodies. Once every body has been slower than
// the settle thresholds for FreezeAfterSettledSeconds the ragdoll is FROZEN: the physics state of the mesh is destroyed
// and its tick switched off, so the corpse stays in the exact pose it came to rest in and costs no Chaos time and no
// animation time at all (40 dead zombies = 0.0 ms Chaos CPU). A frozen corpse no longer blocks bullet or melee traces.
//
// Multiplayer: the death is server-authoritative. The server quantizes the hit (FMAQuantizedImpulse: a 16-bit-per-axis
// direction, an 8-bit magnitude and the bone) and replicates it in one small struct; the server and every client then
// run the SAME quantized impulse through BeginRagdollLocal. The simulation itself is cosmetic and local (the final pose
// differs a little between machines, as with any client ragdoll); a dedicated server only disables the capsule and the
// movement and never simulates the mesh. Collision profile: MA_HitboxMesh (MAPhysicsTypes.h).
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/EngineTypes.h"
#include "Engine/NetSerialization.h"
#include "MARagdollComponent.generated.h"

class USceneComponent;
class USkeletalMeshComponent;
class UMARagdollComponent;

/**
 * A hit impulse squeezed for the network (and used identically by the hit reaction): direction 3 x 16 bit, magnitude
 * 8 bit in steps of Step (kg*cm/s, UE's AddImpulse unit), the bone's name. The sender dequantizes too, so server and
 * clients apply exactly the same numbers.
 */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAQuantizedImpulse
{
	GENERATED_BODY()

	/** kg*cm/s per magnitude step: 255 steps reach 10200, a rifle round into a 75 kg body is about 1000. */
	static constexpr float Step = 40.f;

	UPROPERTY()
	FVector_NetQuantizeNormal Direction = FVector_NetQuantizeNormal(FVector::ZeroVector);

	UPROPERTY()
	uint8 MagnitudeQ = 0;

	UPROPERTY()
	FName Bone = NAME_None;

	/** Quantizes Impulse (kg*cm/s, world space) aimed at Bone. A zero impulse gives IsZero(). */
	static FMAQuantizedImpulse Make(FName InBone, const FVector& Impulse);

	/** The impulse back in world space, kg*cm/s. */
	FVector GetImpulse() const { return FVector(Direction) * (static_cast<float>(MagnitudeQ) * Step); }
	bool IsZero() const { return MagnitudeQ == 0; }
};

/** What the server replicates about a death: active or not, and the quantized killing hit. */
USTRUCT()
struct MAKEALIVE_API FMARagdollNetState
{
	GENERATED_BODY()

	UPROPERTY()
	bool bActive = false;

	UPROPERTY()
	FMAQuantizedImpulse Impulse;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMARagdollFrozen, UMARagdollComponent*, Ragdoll);

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMARagdollComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMARagdollComponent();

	// ---- Gameplay API --------------------------------------------------------------------------------------------

	/**
	 * Server: kills the body. HitBone is the bone that was hit (any bone: it climbs to the nearest bone with a physics
	 * body), ImpulseVector the world-space impulse in kg*cm/s (direction and size; zero = fall without a push).
	 * Runs on the server at once and on every client through replication.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MA|Physics")
	void StartRagdoll(FName HitBone, FVector ImpulseVector);

	/** Server: brings the body back up (respawn, revive, tests): physics off, mesh back on the capsule, movement walking. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MA|Physics")
	void ResetRagdoll();

	/** The ragdoll has begun (and has not been reset): the body is dead and may still be moving. */
	UFUNCTION(BlueprintPure, Category = "MA|Physics")
	bool IsRagdolling() const { return bRagdolling; }

	/** The corpse has been frozen: no physics, no tick. */
	UFUNCTION(BlueprintPure, Category = "MA|Physics")
	bool IsFrozen() const { return bFrozen; }

	/** Seconds the bodies have been below the settle thresholds so far (0 after any movement). */
	UFUNCTION(BlueprintPure, Category = "MA|Physics")
	float GetSettledSeconds() const { return SettledSeconds; }

	/** Freezes the corpse now, wherever it lies. Local only (call it on every machine, or just let it settle). */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	void FreezeNow();

	/** Returns the world location of the pelvis bone (or owner location if unavailable). */
	UFUNCTION(BlueprintPure, Category = "MA|Physics")
	FVector GetPelvisLocation() const;

	/** True when the pelvis faces upward (lying on its back); false when lying face-down. */
	UFUNCTION(BlueprintPure, Category = "MA|Physics")
	bool IsFacingUp() const;

	/**
	 * Prepares a clean knockdown recovery: saves the settled ragdoll pose snapshot into the AnimInstance,
	 * determines face-up vs. face-down orientation, snaps the owner capsule onto the navmesh-projected pelvis,
	 * and calls ResetRagdoll() so the caller can blend directly into the matching get-up montage.
	 * Must be called on the authority (or standalone). Returns true if recovery succeeded.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MA|Physics")
	bool PrepareKnockdownRecovery(FName SnapshotName, bool& bOutFaceUp, FVector& OutCapsuleLocation);

	/** Fired on the machine that froze the corpse. */
	UPROPERTY(BlueprintAssignable, Category = "MA|Physics")
	FMARagdollFrozen OnFrozen;

	/** The mesh to ragdoll: the ACharacter's mesh, else the owner's first skeletal mesh. Overridable (SetTargetMesh). */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	void SetTargetMesh(USkeletalMeshComponent* InMesh) { TargetMesh = InMesh; }
	USkeletalMeshComponent* GetTargetMesh() const;

	/** The owner's body mesh (ACharacter::GetMesh, else the first USkeletalMeshComponent), or null. */
	static USkeletalMeshComponent* FindBodyMesh(const AActor* Owner);

	/** The bone itself if it has a physics body, else the nearest ancestor that has one, else NAME_None. */
	static FName ResolveBodyBone(const USkeletalMeshComponent* Mesh, FName Bone);

	/** How many ragdolls are simulating in the world right now (frozen ones do not count). */
	static int32 GetSimulatingCount() { return NumSimulating; }

	/** Hard cap on simultaneous live ragdolls (CVar MA.Ragdoll.MaxSimulating, default 8). */
	static int32 GetMaxSimulatingRagdolls();

	// ---- Tuning (defaults suit a 75 kg human on PA_MetaHuman_Human) -----------------------------------------------

	/** Every body slower than this (cm/s) counts as settled. 12, not 6: a lying body's legs creep and twitch at 5-14 cm/s for many seconds (P019 proof), invisible next to a roll or a slide. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll|Freeze", meta = (ClampMin = "0"))
	float SettleLinearSpeed = 12.f;

	/** Every body turning slower than this (degrees/s) counts as settled. 45, not 15: a corpse at rest still chatters at 13-22 deg/s on its joint limits
	 *  and floor contacts (hands, head; under 0.5 cm/s at the bone) and never got under 15 before the 15 s limit in the P019 proof. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll|Freeze", meta = (ClampMin = "0"))
	float SettleAngularSpeedDeg = 45.f;

	/** How long the corpse must stay settled before it freezes (SPECS: 3.5 s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll|Freeze", meta = (ClampMin = "0"))
	float FreezeAfterSettledSeconds = 3.5f;

	/** The settle clock does not run before this much simulation time (the impulse needs a moment to take hold). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll|Freeze", meta = (ClampMin = "0"))
	float MinSimulationSeconds = 1.f;

	/** A ragdoll that never quite settles (jitter, a pile of bodies) freezes anyway after this long. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll|Freeze", meta = (ClampMin = "1"))
	float MaxSimulationSeconds = 15.f;

	/** The bodies are inspected this often (s): the check walks ~20 bodies, no need for every frame. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll|Freeze", meta = (ClampMin = "0.016"))
	float CheckIntervalSeconds = 0.1f;

	/** When frozen, also stop the owner actor's tick and the movement component's (zombies yes; leave off for a player's death camera). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll|Freeze")
	bool bStopOwnerTickOnFreeze = false;

	/** Share of the character's velocity the body keeps when it goes limp (1 = all of it). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll", meta = (ClampMin = "0", ClampMax = "2"))
	float InheritVelocityScale = 1.f;

	/** The impulse of the killing hit is multiplied by this (a dead body flops a little more than a flinch). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll", meta = (ClampMin = "0"))
	float ImpulseScale = 1.f;

	/** Hard clamp on the scaled impulse magnitude (kg*cm/s) so shotgun/explosion blasts cannot tunnel bodies through thin _col walls. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll", meta = (ClampMin = "0"))
	float MaxImpulseMagnitude = 5000.f;

	/** If the scaled, clamped impulse exceeds this (kg*cm/s), enable CCD on the ragdoll bodies until freeze/reset. 0 = always off. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll", meta = (ClampMin = "0"))
	float CCDImpulseThreshold = 1800.f;

	/** Bone used for pelvis location/orientation checks during knockdown recovery. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|Ragdoll")
	FName PelvisBoneName = TEXT("pelvis");

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
	UFUNCTION()
	void OnRep_NetState();

	/** The death on this machine, from a (server- or client-side) quantized impulse. */
	void BeginRagdollLocal(const FMAQuantizedImpulse& Hit);
	void EndRagdollLocal();
	bool AreBodiesSettled() const;
	void SetBodiesCCD(bool bEnable) const;
	void RegisterSimulating();
	void UnregisterSimulating();
	static void EnforceSimulatingCap(const UWorld* World);

	UPROPERTY(ReplicatedUsing = OnRep_NetState)
	FMARagdollNetState NetState;

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> TargetMesh;

	bool bRagdolling = false;
	bool bFrozen = false;
	bool bSimulatedHere = false;
	bool bCCDActive = false;
	float SimSeconds = 0.f;
	float SettledSeconds = 0.f;
	float SinceCheck = 0.f;

	// What the body was before it died, for ResetRagdoll.
	FName SavedMeshProfile = NAME_None;
	FName SavedCapsuleProfile = NAME_None;
	FTransform SavedMeshRelative = FTransform::Identity;
	bool bSavedBlendPhysics = false;
	bool bSavedMeshTick = true;
	bool bSavedPauseAnims = false;
	TWeakObjectPtr<USceneComponent> SavedParent;
	FName SavedSocket = NAME_None;

	static int32 NumSimulating;
	static TArray<TWeakObjectPtr<UMARagdollComponent>> ActiveSimulating;
};
