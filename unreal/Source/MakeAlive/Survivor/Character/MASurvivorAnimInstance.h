#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeBase.h"
#include "BoneContainer.h"
#include "MASurvivorAnimInstance.generated.h"

class UAnimSequence;
class UMASurvivorGaitSet;
struct FMAGaitClips;

/** P362: what the body is doing this frame, read on the game thread. */
struct FMAGaitFrame
{
	const UMASurvivorGaitSet* Gaits = nullptr;
	FTransform Body;
	/** Over the ground against the body: X forward, Y right, cm/s. */
	FVector2D Velocity = FVector2D::ZeroVector;
	float Rising = 0.f;
	bool bCrouched = false;
	bool bAir = false;
};

/** P362: the whole of a survivor's movement as one node: which clips, how fast they play, and the feet held where they stand. */
USTRUCT(BlueprintInternalUseOnly)
struct FAnimNode_MASurvivorGait : public FAnimNode_Base
{
	GENERATED_BODY()

	FMAGaitFrame Frame;
	/** For the check and the debug: the speed the clips walk at rate 1, and the rate they play at. */
	float ClipSpeed = 0.f, PlayRate = 0.f;

	virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override;
	virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override;
	virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override;
	virtual void Evaluate_AnyThread(FPoseContext& Output) override;

private:
	struct FSample
	{
		const UAnimSequence* Clip;
		float Time, Weight;
	};
	struct FLeg
	{
		FBoneReference Thigh, Calf, Foot, Ball;
		bool bHeld = false;
		/** Where the ball of the foot stands in the world, and how far that is from where the clip has it. */
		FVector Place = FVector::ZeroVector, Offset = FVector::ZeroVector;
		/** Standing still, a foot that is too far off is lifted and put right: seconds left of that. */
		float Stepping = 0.f;
	};
	/** Sums over the clips that walk: what the steps of this blend are. */
	struct FStride
	{
		float Weight = 0.f, Step = 0.f, Rate = 0.f, Speed = 0.f, Stay[2] = { 0.f, 0.f };
	};

	void AddClip(const UAnimSequence* Clip, double Time, float Weight, bool bLoop);
	void AddGait(const FMAGaitClips& Gait, float Weight, FStride& Stride);
	void Locomotion(FPoseContext& Output);
	void HoldFeet(FCompactPose& Pose);
	void MoveFoot(FCompactPose& Pose, FLeg& Leg, const FVector& By) const;

	FBoneReference Pelvis;
	FLeg Legs[2];
	TArray<FSample, TInlineAllocator<16>> Samples;
	float Delta = 0.f;
	float Moving = 0.f, Crouched = 0.f, Air = 0.f, Speed = 0.f;
	/** How long each foot stays down after it came down, in steps. */
	float Stay[2] = { 1.f, 1.f };
	/** How long the pose's own legs are, over how long they were when the clips were measured. */
	float LegScale = 1.f;
	/** Where the body goes against the way it faces, degrees, right positive. */
	float Heading = 0.f;
	/** In steps: even, the left foot comes down. */
	double Phase = 0.;
	double IdleTime = 0.;
	float AirTime = 0.f, LandTime = -1.f, StillTime = 0.f;
	bool bJumped = false, bFresh = true;
	FVector LastPlace = FVector::ZeroVector;
	FSlotNodeWeightInfo Slot;
	FGraphTraversalCounter SlotCounter;
};

USTRUCT()
struct FMASurvivorAnimProxy : public FAnimInstanceProxy
{
	GENERATED_BODY()

	FMASurvivorAnimProxy() = default;
	explicit FMASurvivorAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual FAnimNode_Base* GetCustomRootNode() override { return &Gait; }
	virtual void GetCustomNodes(TArray<FAnimNode_Base*>& OutNodes) override { OutNodes.Add(&Gait); }
	virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override;

	FAnimNode_MASurvivorGait Gait;
};

/**
 * P362: how every survivor moves, the player's and the AI's. It follows the body's real velocity, so whatever moves the
 * body (keys, a path, the network) its feet go with it. The clips are the character's UMASurvivorGaitSet; montages play
 * over it in the default slot.
 */
UCLASS(Transient)
class MAKEALIVE_API UMASurvivorAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	/** The speed the playing clips are made for, on this body (cm/s); 0 standing. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gait") float GetClipSpeed() const;
	/** How fast they are played to match the body's speed: 1 as made. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gait") float GetGaitPlayRate() const;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
};
