#include "Survivor/Character/MASurvivorAnimInstance.h"

#include "Animation/AnimMontage.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Character/MASurvivorGait.h"

namespace
{
	constexpr float StillSpeed = 8.f;                     // cm/s: under this the body stands
	constexpr float WalkTop = 330.f, RunFrom = 430.f;     // from a walk into a run
	constexpr float RunTop = 610.f, SprintFrom = 740.f;   // from a run into a sprint
	constexpr float SprintTurn = 50.f;                    // degrees off straight ahead: further round there is no sprint clip, it runs fast
	constexpr float MoveSeconds = 0.16f, CrouchSeconds = 0.22f, AirSeconds = 0.1f, LandSeconds = 0.35f;
	constexpr float HoldMoving = 12.f, HoldStill = 14.f;  // cm a held foot may be off the clip's place for it
	constexpr float SettleCm = 4.f, SettleAfter = 0.3f;   // standing still this long, a foot further off than this steps into place
	constexpr float StepSeconds = 0.24f, StepLift = 5.f;
	constexpr float LetGoSeconds = 0.07f;
	constexpr float SneakDrop = 10.f; // cm the hips go lower than the crouched walk's clips have them: the head keeps nearer the crouched capsule

	/** A bone against the body, from the pose's local transforms. */
	FTransform InBody(const FCompactPose& Pose, FCompactPoseBoneIndex Bone)
	{
		FTransform Out = Pose[Bone];
		for (FCompactPoseBoneIndex Up = Pose.GetParentBoneIndex(Bone); Up.IsValid(); Up = Pose.GetParentBoneIndex(Up))
		{
			Out *= Pose[Up];
		}
		return Out;
	}
}

// ---------------------------------------------------------------------------------------------------------------------

void FMASurvivorAnimProxy::PreUpdate(UAnimInstance* Instance, float DeltaSeconds)
{
	Super::PreUpdate(Instance, DeltaSeconds);
	const ASurvivorCharacter* Who = Cast<ASurvivorCharacter>(Instance->TryGetPawnOwner());
	const UCharacterMovementComponent* Movement = Who ? Who->GetCharacterMovement() : nullptr;
	if (!Movement)
	{
		return;
	}
	Gait.Frame.Gaits = Who->GetGaitSet();
	Gait.Frame.Body = Instance->GetSkelMeshComponent()->GetComponentTransform();
	const FVector Local = Who->GetActorTransform().InverseTransformVectorNoScale(Movement->Velocity);
	Gait.Frame.Velocity = FVector2D(Local.X, Local.Y);
	Gait.Frame.Rising = Movement->Velocity.Z;
	Gait.Frame.bCrouched = Who->IsCrouched();
	Gait.Frame.bAir = Movement->IsFalling();
}

FAnimInstanceProxy* UMASurvivorAnimInstance::CreateAnimInstanceProxy()
{
	return new FMASurvivorAnimProxy(this);
}

float UMASurvivorAnimInstance::GetClipSpeed() const
{
	return GetProxyOnGameThread<FMASurvivorAnimProxy>().Gait.ClipSpeed;
}

float UMASurvivorAnimInstance::GetGaitPlayRate() const
{
	return GetProxyOnGameThread<FMASurvivorAnimProxy>().Gait.PlayRate;
}

// ---------------------------------------------------------------------------------------------------------------------

void FAnimNode_MASurvivorGait::Initialize_AnyThread(const FAnimationInitializeContext& Context)
{
	FAnimNode_Base::Initialize_AnyThread(Context);
	Slot.Reset();
	if (!SlotCounter.IsSynchronized_Counter(Context.AnimInstanceProxy->GetSlotNodeInitializationCounter()))
	{
		SlotCounter.SynchronizeWith(Context.AnimInstanceProxy->GetSlotNodeInitializationCounter());
		Context.AnimInstanceProxy->RegisterSlotNodeWithAnimInstance(FAnimSlotGroup::DefaultSlotName);
	}
	bFresh = true;
}

void FAnimNode_MASurvivorGait::CacheBones_AnyThread(const FAnimationCacheBonesContext& Context)
{
	const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
	Pelvis = FBoneReference(TEXT("pelvis"));
	Pelvis.Initialize(Bones);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const TCHAR* End = Side == 0 ? TEXT("l") : TEXT("r");
		auto Find = [&](FBoneReference& Bone, const TCHAR* Name)
		{
			Bone = FBoneReference(FName(*FString::Printf(TEXT("%s_%s"), Name, End)));
			Bone.Initialize(Bones);
		};
		Find(Legs[Side].Thigh, TEXT("thigh"));
		Find(Legs[Side].Calf, TEXT("calf"));
		Find(Legs[Side].Foot, TEXT("foot"));
		Find(Legs[Side].Ball, TEXT("ball"));
	}
}

void FAnimNode_MASurvivorGait::AddClip(const UAnimSequence* Clip, double Time, float Weight, bool bLoop)
{
	if (Clip && Weight > 0.01f)
	{
		const float Length = Clip->GetPlayLength();
		Samples.Add({ Clip, bLoop ? static_cast<float>(FMath::Fmod(Time, static_cast<double>(Length))) : FMath::Min(static_cast<float>(Time), Length), Weight });
	}
}

/** The two clips of the gait on either side of the way the body goes. */
void FAnimNode_MASurvivorGait::AddGait(const FMAGaitClips& Gait, float Weight, FStride& Stride)
{
	if (Weight <= 0.01f)
	{
		return;
	}
	const FMAGaitClip* Near[2] = { nullptr, nullptr };
	float Off[2] = { 360.f, 360.f };
	for (const FMAGaitClip& One : Gait.Ways)
	{
		if (!One.IsUsable())
		{
			continue;
		}
		float Turn = FRotator::ClampAxis(static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(One.Way.Y, One.Way.X))) - Heading);
		if (Turn > 359.9f) { Turn = 0.f; } // a hair under a full turn rounds to one
		if (Turn < Off[0]) { Off[0] = Turn; Near[0] = &One; }
		if (360.f - Turn < Off[1] || Turn == 0.f) { Off[1] = Turn == 0.f ? 0.f : 360.f - Turn; Near[1] = &One; }
	}
	if (!Near[0])
	{
		return;
	}
	const float First = Near[0] == Near[1] ? 1.f : Off[1] / FMath::Max(Off[0] + Off[1], 0.001f);
	for (int32 I = 0; I < 2; ++I)
	{
		const float Share = Weight * (I == 0 ? First : 1.f - First);
		if (Share > 0.01f)
		{
			const FMAGaitClip& One = *Near[I];
			AddClip(One.Clip, One.TimeAt(Phase), Share, true);
			Stride.Weight += Share;
			Stride.Step += Share * One.Step();
			Stride.Rate += Share * One.Plants.Num() / One.Length();
			Stride.Speed += Share * One.Speed;
			for (int32 Foot = 0; Foot < 2; ++Foot) { Stride.Stay[Foot] += Share * One.StayAt(Phase, Foot); }
		}
	}
}

void FAnimNode_MASurvivorGait::Update_AnyThread(const FAnimationUpdateContext& Context)
{
	Delta = Context.GetDeltaTime();
	Samples.Reset();
	const UMASurvivorGaitSet* Gaits = Frame.Gaits;
	if (Gaits)
	{
		const float Now = static_cast<float>(Frame.Velocity.Size());
		const bool bMoves = Now > StillSpeed && !Frame.bAir;
		if (bFresh || FVector::DistSquared(LastPlace, Frame.Body.GetLocation()) > FMath::Square(FMath::Max(100.f, Now * Delta * 3.f)))
		{
			for (FLeg& Leg : Legs) { Leg.bHeld = false; Leg.Offset = FVector::ZeroVector; Leg.Stepping = 0.f; } // put somewhere else
			if (bFresh) { Crouched = Frame.bCrouched ? 1.f : 0.f; }
			bFresh = false;
		}
		LastPlace = Frame.Body.GetLocation();

		Moving = FMath::FInterpConstantTo(Moving, bMoves ? 1.f : 0.f, Delta, 1.f / MoveSeconds);
		Crouched = FMath::FInterpConstantTo(Crouched, Frame.bCrouched ? 1.f : 0.f, Delta, 1.f / CrouchSeconds);
		Air = FMath::FInterpConstantTo(Air, Frame.bAir ? 1.f : 0.f, Delta, 1.f / AirSeconds);
		StillTime = bMoves || Frame.bAir ? 0.f : StillTime + Delta;
		IdleTime += Delta;
		if (bMoves)
		{
			// a new start takes the new way at once, a turn on the move bends into it
			const float Wish = static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(Frame.Velocity.Y, Frame.Velocity.X)));
			const float Off = FMath::FindDeltaAngleDegrees(Heading, Wish);
			Heading = FRotator::NormalizeAxis(Heading + Off * (Moving < 0.3f ? 1.f : FMath::Clamp(Delta * 14.f, 0.f, 1.f)));
			Speed = Moving < 0.3f ? Now : FMath::FInterpTo(Speed, Now, Delta, 12.f);
		}

		if (Frame.bAir)
		{
			if (AirTime == 0.f) { bJumped = Frame.Rising > 100.f; }
			AirTime += Delta;
			LandTime = -1.f;
		}
		else if (AirTime > 0.f)
		{
			LandTime = AirTime > 0.3f ? 0.f : -1.f;
			AirTime = 0.f;
		}
		if (LandTime >= 0.f && (LandTime += Delta) > LandSeconds) { LandTime = -1.f; }

		// which clips, and how much of each
		const float Ground = 1.f - Air, Stand = Ground * (1.f - Crouched), Low = Ground * Crouched;
		const float Running = FMath::SmoothStep(WalkTop, RunFrom, Speed);
		const float Sprinting = FMath::SmoothStep(RunTop, SprintFrom, Speed) * (1.f - FMath::SmoothStep(SprintTurn - 20.f, SprintTurn, FMath::Abs(Heading)));
		FStride Stride;
		AddGait(Gaits->Walk, Moving * Stand * (1.f - Running), Stride);
		AddGait(Gaits->Run, Moving * Stand * Running * (1.f - Sprinting), Stride);
		AddGait(Gaits->Sprint, Moving * Stand * Running * Sprinting, Stride);
		AddGait(Gaits->Sneak, Moving * Low, Stride);
		const float Landing = LandTime >= 0.f ? 1.f - FMath::SmoothStep(LandSeconds * 0.4f, LandSeconds, LandTime) : 0.f;
		AddClip(Gaits->Land, LandTime, (1.f - Moving) * Stand * Landing, false);
		AddClip(Gaits->Idle, IdleTime, (1.f - Moving) * Stand * (1.f - Landing), true);
		AddClip(Gaits->CrouchIdle, IdleTime, (1.f - Moving) * Low, true);
		const float Leaving = bJumped && Gaits->Jump ? 1.f - FMath::SmoothStep(Gaits->Jump->GetPlayLength() - 0.2f, Gaits->Jump->GetPlayLength(), AirTime) : 0.f;
		AddClip(Gaits->Jump, AirTime, Air * Leaving, false);
		AddClip(Gaits->Fall, IdleTime, Air * (1.f - Leaving), true);

		// the steps go as fast as the ground does
		ClipSpeed = PlayRate = 0.f;
		if (Stride.Weight > 0.f)
		{
			const float Size = LegScale * Frame.Body.GetScale3D().Z;
			const float StepsPerSecond = Now / FMath::Max(Stride.Step / Stride.Weight * Size, 1.f);
			Phase = FMath::Fmod(Phase + StepsPerSecond * Delta, 27720.); // a multiple of every clip's number of steps
			for (int32 Foot = 0; Foot < 2; ++Foot) { Stay[Foot] = Stride.Stay[Foot] / Stride.Weight; }
			ClipSpeed = Stride.Speed / Stride.Weight * Size;
			PlayRate = StepsPerSecond / FMath::Max(Stride.Rate / Stride.Weight, 0.01f);
		}
	}

	// montages (the melee swings), as the engine's own slot node does it
	FAnimInstanceProxy& Proxy = *Context.AnimInstanceProxy;
	Proxy.GetSlotWeight(FAnimSlotGroup::DefaultSlotName, Slot.SlotNodeWeight, Slot.SourceWeight, Slot.TotalNodeWeight);
	Proxy.UpdateSlotNodeWeight(FAnimSlotGroup::DefaultSlotName, Slot.SlotNodeWeight, Context.GetFinalBlendWeight());
}

void FAnimNode_MASurvivorGait::Evaluate_AnyThread(FPoseContext& Output)
{
	if (Slot.SlotNodeWeight <= ZERO_ANIMWEIGHT_THRESH)
	{
		Locomotion(Output);
		return;
	}
	FPoseContext Source(Output);
	if (Slot.SourceWeight > ZERO_ANIMWEIGHT_THRESH)
	{
		Locomotion(Source);
	}
	else
	{
		Source.ResetToRefPose();
	}
	const FAnimationPoseData From(Source);
	FAnimationPoseData To(Output);
	Output.AnimInstanceProxy->SlotEvaluatePose(FAnimSlotGroup::DefaultSlotName, From, Slot.SourceWeight, To, Slot.SlotNodeWeight, Slot.TotalNodeWeight);
}

void FAnimNode_MASurvivorGait::Locomotion(FPoseContext& Output)
{
	float Total = 0.f;
	for (const FSample& One : Samples) { Total += One.Weight; }
	if (Total <= 0.f)
	{
		Output.ResetToRefPose(); // no gait set: the character has said so in the log
		return;
	}
	if (Samples.Num() == 1)
	{
		FAnimationPoseData Data(Output);
		Samples[0].Clip->GetAnimationPose(Data, FAnimExtractContext(static_cast<double>(Samples[0].Time), false));
	}
	else
	{
		const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
		TArray<FCompactPose, TInlineAllocator<16>> Poses;
		TArray<FBlendedCurve, TInlineAllocator<16>> Curves;
		TArray<UE::Anim::FStackAttributeContainer, TInlineAllocator<16>> Attributes;
		TArray<const UE::Anim::FStackAttributeContainer*, TInlineAllocator<16>> AttributePtrs;
		TArray<float, TInlineAllocator<16>> Weights;
		Poses.SetNum(Samples.Num());
		Curves.SetNum(Samples.Num());
		Attributes.SetNum(Samples.Num());
		for (int32 I = 0; I < Samples.Num(); ++I)
		{
			Poses[I].SetBoneContainer(&Bones);
			Curves[I].InitFrom(Output.Curve);
			FAnimationPoseData Data(Poses[I], Curves[I], Attributes[I]);
			Samples[I].Clip->GetAnimationPose(Data, FAnimExtractContext(static_cast<double>(Samples[I].Time), false));
			AttributePtrs.Add(&Attributes[I]);
			Weights.Add(Samples[I].Weight / Total);
		}
		FAnimationPoseData Data(Output);
		FAnimationRuntime::BlendPosesTogether(Poses, Curves, AttributePtrs, Weights, Data);
	}
	HoldFeet(Output.Pose);
}

/**
 * The ball of a foot that is down stays where it came down, whatever the blend of clips or a turn of the body would do
 * with it. On the move the clips say when a foot is down. Standing, both are; one that ends up too far off (the body
 * turned on the spot, or has just stopped) is lifted and put right, one at a time.
 */
void FAnimNode_MASurvivorGait::HoldFeet(FCompactPose& Pose)
{
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	for (const FLeg& Leg : Legs)
	{
		if (!Leg.Thigh.IsValidToEvaluate(Bones) || !Leg.Calf.IsValidToEvaluate(Bones) || !Leg.Foot.IsValidToEvaluate(Bones) || !Leg.Ball.IsValidToEvaluate(Bones))
		{
			return;
		}
	}
	if (Frame.Gaits && Frame.Gaits->Leg > 1.f)
	{
		const FVector Shin = Pose[Legs[0].Calf.GetCompactPoseIndex(Bones)].GetLocation(), Ankle = Pose[Legs[0].Foot.GetCompactPoseIndex(Bones)].GetLocation();
		LegScale = static_cast<float>(Shin.Size() + Ankle.Size()) / Frame.Gaits->Leg;
	}

	// the hips lower, the feet where they were
	const float Drop = SneakDrop * Moving * Crouched * (1.f - Air);
	const FVector Balls[2] = { Frame.Body.TransformPosition(InBody(Pose, Legs[0].Ball.GetCompactPoseIndex(Bones)).GetLocation()),
		Frame.Body.TransformPosition(InBody(Pose, Legs[1].Ball.GetCompactPoseIndex(Bones)).GetLocation()) };
	if (Drop > 0.f && Pelvis.IsValidToEvaluate(Bones))
	{
		const FCompactPoseBoneIndex Hips = Pelvis.GetCompactPoseIndex(Bones);
		const FTransform Above = InBody(Pose, Pose.GetParentBoneIndex(Hips));
		Pose[Hips].AddToTranslation(Above.InverseTransformVector(FVector(0., 0., -Drop)));
	}

	const bool bWalks = Moving > 0.5f;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		FLeg& Leg = Legs[Side];
		const FVector& Ball = Balls[Side];
		const double Stride = FMath::Fmod(Phase + Side, 2.);
		const bool bDown = Air < 0.05f && Leg.Stepping <= 0.f && (!bWalks || Stride < Stay[Side]);
		float Lift = 0.f;
		if (bDown)
		{
			if (!Leg.bHeld)
			{
				Leg.bHeld = true;
				Leg.Place = Ball + Leg.Offset;
			}
			FVector Off(Leg.Place.X - Ball.X, Leg.Place.Y - Ball.Y, 0.);
			const float Most = (bWalks ? HoldMoving : HoldStill) * Frame.Body.GetScale3D().Z;
			const float Far = static_cast<float>(Off.Size());
			const bool bWrong = Far > Most || (StillTime > SettleAfter && StillTime < 1.5f && Far > SettleCm);
			if (!bWalks && bWrong && Legs[1 - Side].Stepping <= 0.f)
			{
				Leg.Stepping = StepSeconds;
			}
			if (Far > Most)
			{
				Off *= Most / Far;
				Leg.Place = Ball + Off;
			}
			Leg.Offset = Off;
		}
		else
		{
			Leg.bHeld = false;
			Leg.Offset *= FMath::Exp(-Delta / LetGoSeconds);
			if (Leg.Stepping > 0.f)
			{
				Lift = StepLift * FMath::Sin(PI * Leg.Stepping / StepSeconds);
				Leg.Stepping = bWalks || Air > 0.05f ? 0.f : FMath::Max(0.f, Leg.Stepping - Delta);
			}
		}
		const FVector By = Frame.Body.InverseTransformVector(Leg.Offset + FVector(0., 0., Lift)) + FVector(0., 0., Drop);
		if (By.SizeSquared() > 0.01)
		{
			MoveFoot(Pose, Leg, By);
		}
	}
}

/** Two bones: the hip stays, the ankle goes By further, the knee bends the way it was bent, the foot keeps its own turn. */
void FAnimNode_MASurvivorGait::MoveFoot(FCompactPose& Pose, FLeg& Leg, const FVector& By) const
{
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	const FCompactPoseBoneIndex ThighAt = Leg.Thigh.GetCompactPoseIndex(Bones), CalfAt = Leg.Calf.GetCompactPoseIndex(Bones), FootAt = Leg.Foot.GetCompactPoseIndex(Bones);
	const FTransform Above = InBody(Pose, Pose.GetParentBoneIndex(ThighAt));
	FTransform Thigh = Pose[ThighAt] * Above;
	FTransform Calf = Pose[CalfAt] * Thigh;
	FTransform Foot = Pose[FootAt] * Calf;
	const FVector Hip = Thigh.GetLocation(), Knee = Calf.GetLocation(), Ankle = Foot.GetLocation();
	const double A = FVector::Dist(Hip, Knee), B = FVector::Dist(Knee, Ankle);
	FVector Reach = Ankle + By - Hip;
	const double Far = FMath::Clamp(Reach.Size(), FMath::Abs(A - B) + 0.5, (A + B) * 0.9995);
	Reach = Reach.GetSafeNormal();
	const FVector Straight = (Ankle - Hip).GetSafeNormal();
	FVector Bend = (Knee - Hip) - Straight * FVector::DotProduct(Knee - Hip, Straight);
	Bend = (Bend - Reach * FVector::DotProduct(Bend, Reach)).GetSafeNormal();
	if (Bend.IsNearlyZero())
	{
		Bend = FVector::YAxisVector; // a straight leg bends forward
	}
	const double Along = (A * A - B * B + Far * Far) / (2. * Far);
	const FVector NewKnee = Hip + Reach * Along + Bend * FMath::Sqrt(FMath::Max(0., A * A - Along * Along));
	const FVector NewAnkle = Hip + Reach * Far;

	const FQuat ThighTurn = FQuat::FindBetweenNormals((Knee - Hip).GetSafeNormal(), (NewKnee - Hip).GetSafeNormal());
	Thigh.SetRotation((ThighTurn * Thigh.GetRotation()).GetNormalized());
	const FVector OldShin = ThighTurn.RotateVector((Ankle - Knee).GetSafeNormal());
	const FQuat CalfTurn = FQuat::FindBetweenNormals(OldShin, (NewAnkle - NewKnee).GetSafeNormal()) * ThighTurn;
	Calf.SetRotation((CalfTurn * Calf.GetRotation()).GetNormalized());
	Calf.SetLocation(NewKnee);
	Foot.SetLocation(NewAnkle);
	Pose[ThighAt] = Thigh.GetRelativeTransform(Above);
	Pose[CalfAt] = Calf.GetRelativeTransform(Thigh);
	Pose[FootAt] = Foot.GetRelativeTransform(Calf);
	Pose[ThighAt].NormalizeRotation();
	Pose[CalfAt].NormalizeRotation();
	Pose[FootAt].NormalizeRotation();
}
