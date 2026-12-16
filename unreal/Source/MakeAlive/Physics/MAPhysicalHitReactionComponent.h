// P018 (PHYS-04): the flinch of a non-lethal bullet or melee hit.
//
// UMAPhysicalHitReactionComponent wraps UPhysicalAnimationComponent. A hit makes the bodies below a root bone
// (spine_02 for the torso and head, the clavicle for a shoulder or arm hit) simulate for a moment: strong
// physical-animation motors keep them following the animation while the hit's impulse shoves them off it, and the
// physics blend weight then falls from its peak to 0.0 over BlendOutSeconds (0.28 s), handing the bones back to the
// animation. Lethal hits go to UMARagdollComponent instead; this one steps aside as soon as a ragdoll begins.
//
// Multiplayer: ReactToHit runs on the server, quantizes the hit (FMAQuantizedImpulse, shared with the ragdoll) and sends
// one unreliable multicast; the server and every client play the same dequantized numbers. A dedicated server plays
// nothing. A hit costs a few bodies' worth of Chaos for 0.28 s and nothing between hits (the tick is off when idle).
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Physics/MARagdollComponent.h"
#include "PhysicsEngine/PhysicalAnimationComponent.h"
#include "MAPhysicalHitReactionComponent.generated.h"

class USkeletalMeshComponent;

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMAPhysicalHitReactionComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMAPhysicalHitReactionComponent();

	/**
	 * Server: a non-lethal hit on HitBone with a world-space impulse (kg*cm/s, direction and size). Plays on the server and,
	 * through one unreliable multicast, on every client. Ignored while the body is ragdolling or hit again within
	 * MinRetriggerSeconds.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MA|Physics")
	void ReactToHit(FName HitBone, FVector ImpulseVector);

	/** Local: ends a flinch at once and gives the bones back to the animation. Safe when idle. */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	void CancelReaction();

	UFUNCTION(BlueprintPure, Category = "MA|Physics")
	bool IsReacting() const { return bReacting; }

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

	/** The server drops a hit that comes sooner than this after the last one (s): bounds the multicast rate under automatic fire. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|HitReaction", meta = (ClampMin = "0"))
	float MinRetriggerSeconds = 0.06f;

	/** The strong motor springs that pull the simulated bodies back to the animated pose (local-space orientation drives). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA|HitReaction")
	FPhysicalAnimationData MotorSpring;

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayHit(const FMAQuantizedImpulse& Hit);

	void PlayHit(const FMAQuantizedImpulse& Hit);
	void EndReaction();
	FName PickRootBone(const USkeletalMeshComponent* Mesh, FName BodyBone) const;
	USkeletalMeshComponent* GetTargetMesh() const;
	void ApplyBlend(float Alpha) const;

	/** Made on first use (not on a dedicated server), driven by this component only. */
	UPROPERTY(Transient)
	TObjectPtr<UPhysicalAnimationComponent> PhysicalAnimation;

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> TargetMesh;

	bool bReacting = false;
	bool bSavedBlendPhysics = false;
	/** The flinch is over but the motor component must tick once more to release its drives, then it is switched off. */
	bool bReleasePending = false;
	FName ActiveRoot = NAME_None;
	float ReactionAge = 0.f;
	double LastHitTime = -1000.0;
};
