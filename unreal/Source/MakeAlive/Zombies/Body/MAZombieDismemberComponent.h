// P047 Wave Two: mid-limb dismemberment for the zombie's body (Zombie.md, "Dismemberment & Gore").
//
// The damage component decides WHAT comes off (MAZombieDamageComponent.cpp: limb meters, head pop, neck cut) and the character
// records it in its replicated SeveredLimbsMask. This component decides how it LOOKS, on every machine:
//   - the body is cut at a fixed cross-section (mid upper arm, mid thigh, mid neck): each material slot is swapped for a masked
//     copy that discards the bind-pose vertices beyond the cut plane inside the limb's capsule chain, with a jagged edge
//     (M_WalkerCut / M_BootsCut, made by tools/P047_Dismember_WaveTwo/gore_ue.py); the child bone is hidden;
//   - a body-side stump cap (a small skeletal mesh on the same skeleton, leader-posed to the body) closes the hole;
//   - the cut-off part flies as its own skeletal mesh piece (UMADismemberFxSubsystem: pooled, ragdolled from the body's pose);
//   - blood: a cheap pooled spray; a popped head bursts into chunks.
// A mesh it has no cut material for keeps the character's old whole-limb hide (the fallback in ApplySeveredLimbs).

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Data/MAZombieData.h"
#include "MAZombieDismemberComponent.generated.h"

class AMAZombieCharacter;
class UMARagdollComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USkeletalMesh;
class USkeletalMeshComponent;

/** How the head came off; the damage component sets it on the authority before AMAZombieCharacter::SeverLimb(Head). */
UENUM(BlueprintType)
enum class EMAHeadLoss : uint8
{
	None,
	Decapitated, // cut at the neck: the head flies as a piece
	Exploded,    // HeadPop: the head bursts into chunks
};

/** One cut: the bones that define its plane and the capsule chain of the bind pose that the cut material removes. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMACutSpec
{
	GENERATED_BODY()

	/** The bone cut in its middle (upperarm_l, thigh_r, neck_01...). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	FName CutBone;

	/** Its child joint: the plane's normal points from CutBone to it, and it is hidden on the body (the part below collapses). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	FName JointBone;

	/** The chain's end (hand, foot); none for the neck (the head's chain runs along the neck). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	FName EndBone;

	/** The chain's tip bone (middle_03, ball) and the bone before it: the tip runs on by TipExtraCm along that direction. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	FName TipBone;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	FName TipParentBone;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	float TipExtraCm = 0.f;

	/** Capsule radii (cm) of the chain's three segments: cut -> joint -> end -> tip. Measured on SK_SlowWalker's skin weights
	 *  by tools/P047_Dismember_WaveTwo/bake_gore.py (work/gated/dismember/bake/cuts.json): every limb vertex beyond the plane
	 *  is inside, and no more than 6 body vertices are. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	FVector RadiiCm = FVector(12.f);

	/** The cut-off part (its own vertices beyond the plane and a bloody cap), skinned to the body's skeleton. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	TSoftObjectPtr<USkeletalMesh> Piece;

	/** The body-side cap, skinned 100 % to CutBone. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	TSoftObjectPtr<USkeletalMesh> Stump;
};

/** A body material and its masked cut copy (same textures, plus the cut). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMACutMaterialPair
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	TSoftObjectPtr<UMaterialInterface> Source;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	TSoftObjectPtr<UMaterialInterface> Cut;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAOnDismemberLimbSevered, EMAZombieLimb, Limb, FName, CutBone, FVector, Impulse);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAOnDismemberHeadDestroyed, FVector, Impulse);

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMAZombieDismemberComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMAZombieDismemberComponent();

	/** The zombie's dismember component (a default subobject of AMAZombieCharacter). */
	static UMAZombieDismemberComponent* Get(const AActor* Zombie);

	/** Called by AMAZombieCharacter::ApplySeveredLimbs on every machine. Mask is everything severed, Added what came off just
	 *  now (bQuiet: nothing comes off visibly, e.g. a pooled zombie re-shown). Returns true when this component draws Mask on
	 *  the body (false for a clean body or a mesh it cannot cut); the character then skips its whole-limb hide, its stump meshes and its flying cylinder. */
	bool ApplySevered(uint8 Mask, uint8 Added, bool bQuiet, const FVector& Impulse);

	/** Authority: how the head comes off, set right before SeverLimb(Head). Replicated. */
	void SetHeadLoss(EMAHeadLoss Loss);

	EMAHeadLoss GetHeadLoss() const { return HeadLoss; }

	/** A limb came off (cut bone: upperarm_l/r, thigh_l/r, neck_01). Not for a popped head: OnHeadDestroyed. */
	UPROPERTY(BlueprintAssignable, Category = "Dismember")
	FMAOnDismemberLimbSevered OnLimbSevered;

	/** The head burst (HeadPop). The zombie is dying; the character's OnDied follows. */
	UPROPERTY(BlueprintAssignable, Category = "Dismember")
	FMAOnDismemberHeadDestroyed OnHeadDestroyed;

	/** Indexed by EMAZombieLimb (Head = the neck cut, LeftArm, RightArm, LeftLeg, RightLeg). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	TArray<FMACutSpec> Cuts;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	TArray<FMACutMaterialPair> CutMaterials;

	/** Noise on the cut plane's distance (cm): the jagged edge. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember", meta = (ClampMin = "0"))
	float CutJaggednessCm = 1.6f;

	/** Blood droplets thrown on a cut (each side), and on a popped head. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember", meta = (ClampMin = "0"))
	int32 SeverDroplets = 18;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember", meta = (ClampMin = "0"))
	int32 HeadPopDroplets = 46;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember", meta = (ClampMin = "0"))
	int32 HeadPopChunks = 9;

	/** Turns the whole system off (the character's old whole-limb fallback draws the cuts). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dismember")
	bool bEnabled = true;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	UFUNCTION()
	void OnRep_HeadLoss();

	UFUNCTION()
	void HandleZombieDied(AMAZombieCharacter* Zombie);

	UFUNCTION()
	void HandleRagdollFrozen(UMARagdollComponent* Ragdoll);

	void HandleRagdollChange();
	void DimBodies(USkeletalMeshComponent* Body, uint8 Mask);

	AMAZombieCharacter* GetZombie() const;
	USkeletalMeshComponent* GetBody() const;

	/** The cut materials are on every slot (their MIDs made once); false when a slot has no cut copy. */
	bool EnsureCutMaterials(USkeletalMeshComponent* Body);
	void RestoreMaterials(USkeletalMeshComponent* Body);
	void UpdateCutParameters(USkeletalMeshComponent* Body, uint8 Mask);
	void SetStump(USkeletalMeshComponent* Body, int32 LimbIndex, bool bOn);
	void SetChildHidden(USkeletalMeshComponent* Body, int32 LimbIndex, bool bHidden);
	void ThrowPiece(USkeletalMeshComponent* Body, int32 LimbIndex, const FVector& Impulse);
	void BurstHead(USkeletalMeshComponent* Body, const FVector& Impulse);
	void SprayCut(USkeletalMeshComponent* Body, int32 LimbIndex, const FVector& Impulse);
	void ResetAll(USkeletalMeshComponent* Body);

	/** The cut's plane and chain in the mesh's bind pose (component space, cm): A cut point, B joint, C end, D tip. */
	bool GetChain(const USkeletalMeshComponent* Body, int32 LimbIndex, FVector& A, FVector& B, FVector& C, FVector& D) const;

	UPROPERTY(ReplicatedUsing = OnRep_HeadLoss)
	EMAHeadLoss HeadLoss = EMAHeadLoss::None;

	/** What this component has drawn on the body. */
	uint8 DrawnMask = 0;

	/** The mesh it was drawn on: a new mesh starts from nothing. */
	TWeakObjectPtr<USkeletalMesh> DrawnOnMesh;

	/** The slots' materials before the cut copies went on (null: the mesh's own), restored on a clean zombie. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInterface>> OriginalMaterials;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> CutMids;

	UPROPERTY(Transient)
	TArray<TObjectPtr<USkeletalMeshComponent>> Stumps;

	/** The cuts whose hidden part's bodies ignore every channel and weigh 2 %. */
	uint8 DimmedMask = 0;

	bool bMaterialsSwapped = false;
};
