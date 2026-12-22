// Recoil (P365). Each shot: the aim climbs (part of it stays for you to pull down, and comes back when you stop),
// the game's camera is jolted (CameraKick, joined outside this plugin), the gun kicks back, up and round in the
// hands on a spring, and the shoulders and spine give a little. Less crouched, aiming or skilled. No traces, no
// allocations of its own; the game thread's cost is logged after each burst.
#include "NightGunsComponent.h"

#include "Components/PoseableMeshComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "GunRules.h"

using namespace NightGuns;

namespace
{
	constexpr float SpringK = 350.f, SpringD = 24.f;  // the gun in the hands: back in about a third of a second
	constexpr float SpeedForPeak = 39.f;              // the speed that peaks at 1 with this spring
	constexpr float CrouchRecoil = 0.75f;
	constexpr float Recovers = 0.8f;                  // the share of the climb that comes back when firing stops
	constexpr float RecoverRate = 6.f;

	/** Adds the time of a scope to this frame's recoil cost. */
	struct FCostScope
	{
		double& Into;
		const uint64 From = FPlatformTime::Cycles64();
		~FCostScope() { Into += FPlatformTime::ToMilliseconds64(FPlatformTime::Cycles64() - From); }
	};
}

void UNightGunsComponent::RecoilShot()
{
	const FCostScope Cost{ CostNow };
	const FGunDef& Def = State->Def();
	const ACharacter* Walker = Cast<ACharacter>(GetOwner());
	const float M = (Aim > 0.8f ? AdsRecoilMult : 1.f) * (Walker && Walker->bIsCrouched ? CrouchRecoil : 1.f) * SkillRecoilMultiplier;

	// The pattern: a first jump, then a climb that steepens over the first eight rounds while drifting from side to side.
	if (SinceMyShot > FMath::Max(0.25f, Def.Interval * 2.2f)) { SprayShot = 0; }
	const int32 N = SprayShot++;
	SinceMyShot = 0.f;
	const float Climb = Def.Recoil * M * (N == 0 ? 1.2f : 0.8f + 0.4f * FMath::Min(N / 8.f, 1.f)) * Random.FRandRange(1.f - RecoilJitter, 1.f + RecoilJitter);
	const float Side = Def.Recoil * M * Def.RecoilSide * (0.6f * FMath::Sin(N * 0.55f + State->Current * 1.9f) + 0.5f * Random.FRandRange(-1.f, 1.f));

	if (APlayerController* Player = Cast<APlayerController>(Walker ? Walker->GetController() : nullptr); Player && Player->IsLocalController())
	{
		FRotator View = Player->GetControlRotation();
		const float Before = FRotator::NormalizeAxis(View.Pitch);
		const float Up = FMath::Clamp(Before + FMath::RadiansToDegrees(Climb) * RecoilStays, -89.f, 89.f);
		View.Pitch = Up;
		View.Yaw -= FMath::RadiansToDegrees(Side) * RecoilStays;
		Climbed.X += Up - Before;
		Climbed.Y -= FMath::RadiansToDegrees(Side) * RecoilStays;
		Player->SetControlRotation(View);
		ViewPitchLeft = Up;
	}
	if (CameraKick)
	{
		CameraKick(FVector2D(FMath::RadiansToDegrees(Climb), -FMath::RadiansToDegrees(Side)) * (1.f - RecoilStays), 1.f);
	}

	// The gun in the hands: cm back, degrees up and degrees of roll at the peak of this shot.
	const float Strength = FMath::Clamp(Def.Recoil * 5.f, 0.03f, 0.3f) * M * (1.f - 0.3f * Aim);
	KickSpeed += FVector(1.5f + Strength * 22.f, Strength * 55.f, Strength * 30.f * Random.FRandRange(-1.f, 1.f)) * SpeedForPeak;
}

void UNightGunsComponent::RecoilTick(float Dt)
{
	const FCostScope Cost{ CostNow };
	SinceMyShot += Dt;
	// Small steps: the spring is stiff and a slow frame would shake it apart.
	for (float Left = Dt; Left > 0.f; Left -= 0.008f)
	{
		const float H = FMath::Min(Left, 0.008f);
		KickSpeed += (-KickAt * SpringK - KickSpeed * SpringD) * H;
		KickAt += KickSpeed * H;
	}
	KickAt = KickAt.BoundToBox(FVector(-3.f, -4.f, -8.f), FVector(9.f, 16.f, 8.f));

	const APawn* Pawn = Cast<APawn>(GetOwner());
	APlayerController* Player = Cast<APlayerController>(Pawn ? Pawn->GetController() : nullptr);
	if (Player && Player->IsLocalController() && !Climbed.IsNearlyZero(0.01))
	{
		FRotator View = Player->GetControlRotation();
		// What you have already pulled down yourself is not given back a second time.
		const float Pulled = FRotator::NormalizeAxis(View.Pitch) - ViewPitchLeft;
		if (Pulled < 0.f) { Climbed.X = FMath::Max(0.0, Climbed.X + Pulled); }
		if (SinceMyShot > FMath::Max(0.18f, State->Def().Interval * 1.5f))
		{
			const FVector2D Back = Climbed * (1.f - FMath::Exp(-RecoverRate * Dt));
			View.Pitch = FRotator::NormalizeAxis(View.Pitch) - Back.X * Recovers;
			View.Yaw -= Back.Y * Recovers;
			Climbed -= Back;
			Player->SetControlRotation(View);
		}
		ViewPitchLeft = FRotator::NormalizeAxis(View.Pitch);
	}
}

/** Seen from behind: the upper spine and the firing shoulder go back with the gun. */
void UNightGunsComponent::RecoilBody(UPoseableMeshComponent* Body, const FTransform& Frame)
{
	if (FMath::Abs(KickAt.X) < 0.05f)
	{
		return;
	}
	const FCostScope Cost{ CostNow };
	const FQuat ToBody = Body->GetComponentQuat().Inverse();
	const FVector Across = ToBody.RotateVector(Frame.GetUnitAxis(EAxis::Y)), Up = ToBody.RotateVector(Frame.GetUnitAxis(EAxis::Z));
	auto Turn = [&](FName Bone, const FVector& Axis, float Degrees)
	{
		if (Body->GetBoneIndex(Bone) == INDEX_NONE) { return; }
		FTransform T = Body->GetBoneTransformByName(Bone, EBoneSpaces::ComponentSpace);
		T.SetRotation(FQuat(Axis, FMath::DegreesToRadians(Degrees)) * T.GetRotation());
		Body->SetBoneTransformByName(Bone, T, EBoneSpaces::ComponentSpace);
	};
	static const FName Low(TEXT("spine_03")), High(TEXT("spine_05")), Shoulder(TEXT("clavicle_r"));
	Turn(Low, Across, -0.35f * KickAt.X);
	Turn(High, Across, -0.3f * KickAt.X);
	Turn(Shoulder, Up, 0.9f * KickAt.X);
}

/** What recoil cost this burst, per frame of firing, said once when it ends. */
void UNightGunsComponent::RecoilCost()
{
	if (SinceMyShot < 0.4f)
	{
		CostSum += CostNow;
		CostMax = FMath::Max(CostMax, CostNow);
		++CostFrames;
	}
	else if (CostFrames > 0)
	{
		UE_LOG(LogNightGuns, Display, TEXT("NG recoil %s: %d rounds, game thread %.4f ms a frame (most %.4f) over %d frames"),
			GunAnchors[State->Current].Id, SprayShot, CostSum / CostFrames, CostMax, CostFrames);
		CostSum = CostMax = 0.0;
		CostFrames = 0;
	}
	CostNow = 0.0;
}
