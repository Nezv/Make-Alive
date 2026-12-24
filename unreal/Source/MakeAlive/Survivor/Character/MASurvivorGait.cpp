#include "Survivor/Character/MASurvivorGait.h"

#include "Animation/AnimCurveTypes.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AttributesRuntime.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Engine/SkeletalMesh.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAGait, Log, All);

float FMAGaitClip::Length() const
{
	return Clip ? Clip->GetPlayLength() : 0.f;
}

float FMAGaitClip::TimeAt(double Phase) const
{
	const int32 Steps = Plants.Num();
	const double Wrapped = Phase - FMath::FloorToDouble(Phase / Steps) * Steps;
	const int32 Step = FMath::Min(static_cast<int32>(Wrapped), Steps - 1);
	const float Next = Step + 1 < Steps ? Plants[Step + 1] : Plants[0] + Length();
	return FMath::Fmod(FMath::Lerp(Plants[Step], Next, static_cast<float>(Wrapped - Step)), Length());
}

float FMAGaitClip::StayAt(double Phase, int32 Foot) const
{
	const int64 Step = 2 * static_cast<int64>(FMath::FloorToDouble((Phase - Foot) / 2.)) + Foot;
	return Stays[static_cast<int32>((Step + Stays.Num()) % Stays.Num())];
}

const FMAGaitClips& UMASurvivorGaitSet::Of(EMASurvivorGait Gait) const
{
	switch (Gait)
	{
	case EMASurvivorGait::Sneak: return Sneak;
	case EMASurvivorGait::Walk: return Walk;
	case EMASurvivorGait::Sprint: return Sprint;
	default: return Run;
	}
}

#if WITH_EDITOR
namespace
{
	constexpr int32 PerSecond = 120;
	constexpr float NearGround = 2.5f; // cm: the ball of a foot that surely stands, over the lowest it gets
	constexpr float Rolling = 4.f;     // and of one that comes down or is about to leave, while it still goes back with the ground
	constexpr double GoesBack = 0.35;  // at least this share of the ground's speed
	const TCHAR* const Balls[2] = { TEXT("ball_l"), TEXT("ball_r") };

	struct FFeet
	{
		TArray<FVector> Ball[2]; // in the body's own space, a sample every 1 / PerSecond
		float Leg = 0.f;
	};

	FFeet ReadFeet(const UAnimSequence& Clip, const FBoneContainer& Bones, const FReferenceSkeleton& Skeleton)
	{
		FFeet Out;
		const int32 Samples = FMath::Max(2, FMath::RoundToInt32(Clip.GetPlayLength() * PerSecond));
		for (int32 I = 0; I < Samples; ++I)
		{
			FMemMark Mark(FMemStack::Get());
			FCompactPose Pose;
			Pose.SetBoneContainer(&Bones);
			FBlendedCurve Curve;
			Curve.InitFrom(Bones);
			UE::Anim::FStackAttributeContainer Attributes;
			FAnimationPoseData Data(Pose, Curve, Attributes);
			Clip.GetAnimationPose(Data, FAnimExtractContext(static_cast<double>(I) / PerSecond, false));
			FCSPose<FCompactPose> Whole;
			Whole.InitPose(MoveTemp(Pose));
			auto At = [&](const TCHAR* Name)
			{
				const FCompactPoseBoneIndex Bone = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Skeleton.FindBoneIndex(Name)));
				return Whole.GetComponentSpaceTransform(Bone).GetLocation();
			};
			for (int32 Side = 0; Side < 2; ++Side)
			{
				Out.Ball[Side].Add(At(Balls[Side]));
			}
			if (I == 0)
			{
				const FVector Knee = At(TEXT("calf_l"));
				Out.Leg = FVector::Dist(At(TEXT("thigh_l")), Knee) + FVector::Dist(Knee, At(TEXT("foot_l")));
			}
		}
		return Out;
	}

	bool MeasureClip(FMAGaitClip& Out, const FFeet& Feet)
	{
		// the body looks along +Y in its own space, its right is -X
		const FVector Way(-Out.Way.Y, Out.Way.X, 0.);
		const int32 Samples = Feet.Ball[0].Num();
		struct FSpell { int32 From, Count; };
		TArray<FSpell> Spells[2];
		double Lowest[2] = { MAX_dbl, MAX_dbl };
		TArray<double> Backs;
		auto Back = [&](int32 Side, int32 I) // how far a foot goes back by the next sample; over the loop's seam, as the one before
		{
			const TArray<FVector>& Ball = Feet.Ball[Side];
			const int32 From = FMath::Min(I, Samples - 2);
			return -FVector::DotProduct(Ball[From + 1] - Ball[From], Way);
		};
		for (int32 Side = 0; Side < 2; ++Side)
		{
			for (const FVector& At : Feet.Ball[Side]) { Lowest[Side] = FMath::Min(Lowest[Side], At.Z); }
			for (int32 I = 0; I < Samples; ++I)
			{
				if (Feet.Ball[Side][I].Z < Lowest[Side] + NearGround && Back(Side, I) > 0.) { Backs.Add(Back(Side, I)); }
			}
		}
		Backs.Sort();
		const double Ground = Backs.Num() ? Backs[Backs.Num() / 2] : 0.;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const TArray<FVector>& Ball = Feet.Ball[Side];
			TArray<bool> bDown;
			for (int32 I = 0; I < Samples; ++I)
			{
				bDown.Add(Ball[I].Z < Lowest[Side] + Rolling && Back(Side, I) > GoesBack * Ground);
			}
			// gaps and touches shorter than this are the noise of a rolling foot
			const int32 Short = PerSecond / 20;
			for (const bool bFill : { true, false })
			{
				const TArray<bool> Was = bDown;
				for (int32 I = 0; I < Samples; ++I)
				{
					if (Was[I] == bFill || Was[(I + Samples - 1) % Samples] != bFill) { continue; }
					int32 Run = 0;
					while (Run <= Short && Was[(I + Run) % Samples] != bFill) { ++Run; }
					for (int32 J = 0; Run <= Short && J < Run; ++J) { bDown[(I + J) % Samples] = bFill; }
				}
			}
			for (int32 I = 0; I < Samples; ++I)
			{
				if (!bDown[I] || bDown[(I + Samples - 1) % Samples]) { continue; }
				FSpell& Spell = Spells[Side].Add_GetRef({ I, 0 });
				while (Spell.Count < Samples && bDown[(I + Spell.Count) % Samples]) { ++Spell.Count; }
			}
		}
		if (Spells[0].Num() == 0 || Spells[0].Num() != Spells[1].Num())
		{
			UE_LOG(LogMAGait, Error, TEXT("GAIT %s does not walk: the left foot comes down %d times, the right %d"),
				*GetNameSafe(Out.Clip), Spells[0].Num(), Spells[1].Num());
			return false;
		}
		Out.Speed = static_cast<float>(Ground * PerSecond);
		Out.Plants.Reset();
		TArray<int32> Counts;
		for (int32 I = 0; I < Spells[0].Num(); ++I)
		{
			const int32 Left = Spells[0][I].From;
			const int32 NextLeft = I + 1 < Spells[0].Num() ? Spells[0][I + 1].From : Spells[0][0].From + Samples;
			int32 Right = INDEX_NONE, RightCount = 0;
			for (const FSpell& Spell : Spells[1])
			{
				for (const int32 At : { Spell.From, Spell.From + Samples })
				{
					if (At > Left && At < NextLeft) { Right = At; RightCount = Spell.Count; }
				}
			}
			if (Right == INDEX_NONE)
			{
				UE_LOG(LogMAGait, Error, TEXT("GAIT %s does not walk: no right step after the left one at %.2f s"), *GetNameSafe(Out.Clip), float(Left) / PerSecond);
				return false;
			}
			Out.Plants.Add(static_cast<float>(Left) / PerSecond);
			Out.Plants.Add(static_cast<float>(Right) / PerSecond);
			Counts.Add(Spells[0][I].Count);
			Counts.Add(RightCount);
		}
		// the seconds a foot is down, counted in the steps that follow
		Out.Stays.Reset();
		const int32 Steps = Out.Plants.Num();
		FString Said;
		for (int32 I = 0; I < Steps; ++I)
		{
			auto PlantAt = [&](int32 Step) { return Out.Plants[Step % Steps] + Step / Steps * Out.Length(); };
			const float Leaves = Out.Plants[I] + static_cast<float>(Counts[I]) / PerSecond;
			int32 Step = I;
			while (Step < I + 2 && PlantAt(Step + 1) <= Leaves) { ++Step; }
			const float Stay = Step - I + (Leaves - PlantAt(Step)) / FMath::Max(PlantAt(Step + 1) - PlantAt(Step), 0.01f);
			Out.Stays.Add(FMath::Min(Stay, 1.9f));
			Said += FString::Printf(TEXT(" %.2f"), Out.Stays.Last());
		}
		UE_LOG(LogMAGait, Display, TEXT("GAIT %s: way (%.1f, %.1f), %.0f cm/s, %d steps of %.0f cm in %.2f s (%.1f a second), feet down for%s steps"),
			*GetNameSafe(Out.Clip), Out.Way.X, Out.Way.Y, Out.Speed, Out.Plants.Num(), Out.Step(), Out.Length(), Out.Plants.Num() / Out.Length(), *Said);
		return true;
	}
}
#endif

bool UMASurvivorGaitSet::Measure(USkeletalMesh* Body)
{
#if WITH_EDITOR
	if (!Body || !Body->GetSkeleton())
	{
		UE_LOG(LogMAGait, Error, TEXT("GAIT no body to measure the clips on"));
		return false;
	}
	const FReferenceSkeleton& Skeleton = Body->GetRefSkeleton();
	TArray<FBoneIndexType> All;
	for (int32 I = 0; I < Skeleton.GetNum(); ++I)
	{
		All.Add(static_cast<FBoneIndexType>(I));
	}
	FBoneContainer Bones;
	Bones.InitializeTo(All, UE::Anim::FCurveFilterSettings(UE::Anim::ECurveFilterMode::DisallowAll), *Body);
	bool bAll = true;
	for (FMAGaitClips* Gait : { &Sneak, &Walk, &Run, &Sprint })
	{
		for (FMAGaitClip& One : Gait->Ways)
		{
			if (!One.Clip)
			{
				UE_LOG(LogMAGait, Error, TEXT("GAIT %s has a way without a clip"), *GetName());
				bAll = false;
				continue;
			}
			const FFeet Feet = ReadFeet(*One.Clip, Bones, Skeleton);
			Leg = Feet.Leg;
			bAll &= MeasureClip(One, Feet);
		}
	}
	return bAll;
#else
	return false;
#endif
}
