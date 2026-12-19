// P018 (PHYS-04): the flinch of a non-lethal bullet or melee hit.
//
// Upgraded to UPhysicsControlComponent with overlapping per-chain reactions: each chain root (spine_02 for the torso
// and head, clavicle/upperarm for a shoulder or arm hit) tracks its own blend-out age and control/modifier set. Rapid
// or shotgun hits can punch an arm and torque the torso simultaneously without cancelling the previous chain or snapping.
// For any bone belonging to multiple active chains (e.g. an arm inside the torso subtree), the highest active blend
// weight wins, and a body only returns to kinematic when no active chain still owns it.
//
// Multiplayer: ReactToHit runs on the server, quantizes the hit (FMAQuantizedImpulse, shared with the ragdoll) and sends
// one unreliable multicast; the server and every client play the same dequantized numbers. A dedicated server plays
// nothing. When idle, both this component and UPhysicsControlComponent have tick disabled.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Physics/MARagdollComponent.h"
#include "PhysicsEngine/PhysicalAnimationComponent.h"
#include "MAPhysicalHitReactionComponent.generated.h"

class UPhysicsControlComponent;
class USkeletalMeshComponent;

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMAPhysicalHitReactionComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMAPhysicalHitReactionComponent();

	/**
	 * Server: a non-lethal hit on HitBone with a world-space impulse (kg*cm/s, direction and size). Plays on the server and,
	 * through one unreliable multicast, on every client. Ignored while the body is ragdolling or that same chain was hit
	 * again within MinRetriggerSeconds (different chains may trigger simultaneously).
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MA|Physics")
	void ReactToHit(FName HitBone, FVector ImpulseVector);

	/** Local: ends every active flinch at once and gives all bones back to the animation. Safe when idle. */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	void CancelReaction();

	UFUNCTION(BlueprintPure, Category = "MA|Physics")
	bool IsReacting() const { return !ActiveChains.IsEmpty(); }

	/** Number of simultaneously active hit-reaction chains (e.g. torso + arm = 2). */
	UFUNCTION(BlueprintPure, Category = "MA|Physics")
	int32 GetActiveChainCount() const { return ActiveChains.Num(); }

	/** The mesh to flinch: the ACharacter's mesh, else the owner's first skeletal mesh. Overridable. */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	void SetTargetMesh(USkeletalMeshComponent* InMesh) { TargetMesh = InMesh; }

	// ---- Tuning -------------------------------------------------------------------------------------------------

	/** Root of the simulated chain for a hit on the torso, head or anywhere not an arm: everything below it simulates. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|HitReaction")
	FName TorsoRootBone;

	/** A hit on a bone below one of these simulates only from this bone down: the shoulder and the arm flinch alone. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|HitReaction")
	TArray<FName> ArmRootBones;

	/** The physics blend weight falls from PeakBlendWeight to 0.0 over this long (SPECS: 0.28 s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|HitReaction", meta = (ClampMin = "0.05"))
	float BlendOutSeconds = 0.28f;

	/** Physics blend weight the instant the hit lands. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|HitReaction", meta = (ClampMin = "0", ClampMax = "1"))
	float PeakBlendWeight = 1.f;

	/** The hit's impulse is multiplied by this; a flinch should not be a shove. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|HitReaction", meta = (ClampMin = "0"))
	float ImpulseScale = 0.35f;

	/** The server drops a repeat hit on the same chain sooner than this (s); distinct chains may overlap freely. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|HitReaction", meta = (ClampMin = "0"))
	float MinRetriggerSeconds = 0.06f;

	/** Spring parameters mapped onto UPhysicsControlComponent's parent-space angular drives. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|HitReaction")
	FPhysicalAnimationData MotorSpring;

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
	struct FActiveChain
	{
		FName RootBone = NAME_None;
		FName SetName = NAME_None;
		float Age = 0.f;
		float Weight = 0.f;
		TArray<FName> Bones;
		TArray<FName> ControlNames;
		TArray<FName> ModifierNames;
	};

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayHit(const FMAQuantizedImpulse& Hit);

	void PlayHit(const FMAQuantizedImpulse& Hit);
	void EnsureControlComponent(USkeletalMeshComponent* Mesh);
	void ActivateChain(USkeletalMeshComponent* Mesh, FName Root);
	void EndChain(FName Root);
	void EndAllReactions();
	void RecomputeBlends(USkeletalMeshComponent* Mesh);
	void CollectSimulatedBonesBelow(const USkeletalMeshComponent* Mesh, FName Root, TArray<FName>& OutBones) const;
	FName PickRootBone(const USkeletalMeshComponent* Mesh, FName BodyBone) const;
	USkeletalMeshComponent* GetTargetMesh() const;

	/** Made on first use (not on a dedicated server), driven by this component only. */
	UPROPERTY(Transient)
	TObjectPtr<UPhysicsControlComponent> PhysicsControl;

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> TargetMesh;

	TMap<FName, FActiveChain> ActiveChains;
	TMap<FName, double> LastChainHitTime;
	bool bSavedBlendPhysics = false;
	/** A flinch ended and PhysicsControl should tick once to release state before switching off. */
	bool bReleasePending = false;
};
