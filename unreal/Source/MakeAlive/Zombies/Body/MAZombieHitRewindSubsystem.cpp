#include "Zombies/Body/MAZombieHitRewindSubsystem.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Zombies/Body/MAZombieCharacter.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAHitRewind, Log, All);

static TAutoConsoleVariable<int32> CVarHitRewind(
	TEXT("MA.HitRewind"), 1,
	TEXT("1: enable server-side analytical hitbox rewind for LAN hitreg. 0: live Chaos trace only."),
	ECVF_Default);

static TAutoConsoleVariable<float> CVarHitRewindMaxMs(
	TEXT("MA.HitRewind.MaxMs"), 1000.f,
	TEXT("Maximum rewind window in milliseconds (clamped to 1000 ms)."),
	ECVF_Default);

namespace
{
	// Matches build_human_physics_asset.py's 17 bodies (never face/twist/cloth/finger bones).
	const FName KHitboxBoneNames[UMAZombieHitRewindSubsystem::NumHitboxBones] = {
		FName(TEXT("pelvis")),       // 0
		FName(TEXT("spine_02")),     // 1
		FName(TEXT("spine_04")),     // 2
		FName(TEXT("neck_01")),      // 3
		FName(TEXT("head")),         // 4
		FName(TEXT("upperarm_l")),   // 5
		FName(TEXT("lowerarm_l")),   // 6
		FName(TEXT("hand_l")),       // 7
		FName(TEXT("upperarm_r")),   // 8
		FName(TEXT("lowerarm_r")),   // 9
		FName(TEXT("hand_r")),       // 10
		FName(TEXT("thigh_l")),      // 11
		FName(TEXT("calf_l")),       // 12
		FName(TEXT("foot_l")),       // 13
		FName(TEXT("thigh_r")),      // 14
		FName(TEXT("calf_r")),       // 15
		FName(TEXT("foot_r")),       // 16
	};

	struct FCapsuleDef
	{
		int32 BoneA;
		int32 BoneB;
		float RadiusCm;
		int32 HitBoneIdx;
	};

	// Slightly padded simplified capsules spanning the 17 hitbox bones.
	const FCapsuleDef KCapsules[] = {
		{ 0,  1,  17.0f, 0 },  // pelvis -> spine_02
		{ 1,  2,  16.5f, 1 },  // spine_02 -> spine_04
		{ 2,  3,  16.0f, 2 },  // spine_04 -> neck_01 (upper chest)
		{ 3,  4,  7.0f,  3 },  // neck_01 -> head
		{ 4,  4,  11.5f, 4 },  // head (padded sphere/capsule)
		{ 5,  6,  6.5f,  5 },  // upperarm_l -> lowerarm_l
		{ 6,  7,  5.2f,  6 },  // lowerarm_l -> hand_l
		{ 8,  9,  6.5f,  8 },  // upperarm_r -> lowerarm_r
		{ 9,  10, 5.2f,  9 },  // lowerarm_r -> hand_r
		{ 11, 12, 9.5f,  11 }, // thigh_l -> calf_l
		{ 12, 13, 7.0f,  12 }, // calf_l -> foot_l
		{ 14, 15, 9.5f,  14 }, // thigh_r -> calf_r
		{ 15, 16, 7.0f,  15 }, // calf_r -> foot_r
	};

	bool RayVsSphere(const FVector& Origin, const FVector& Dir, float MaxDist, const FVector& Center, float Radius, float& OutDist)
	{
		const FVector M = Origin - Center;
		const float B = FVector::DotProduct(M, Dir);
		const float C = FVector::DotProduct(M, M) - Radius * Radius;
		if (C > 0.f && B > 0.f)
		{
			return false;
		}
		const float Disc = B * B - C;
		if (Disc < 0.f)
		{
			return false;
		}
		const float T = FMath::Max(0.f, -B - FMath::Sqrt(Disc));
		if (T > MaxDist)
		{
			return false;
		}
		OutDist = T;
		return true;
	}
}

bool UMAZombieHitRewindSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && Super::ShouldCreateSubsystem(Outer);
}

TStatId UMAZombieHitRewindSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAZombieHitRewindSubsystem, STATGROUP_Tickables);
}

void UMAZombieHitRewindSubsystem::Deinitialize()
{
	Tracks.Empty();
	Super::Deinitialize();
}

void UMAZombieHitRewindSubsystem::RegisterZombie(AMAZombieCharacter* Zombie)
{
	if (!Zombie || !GetWorld() || GetWorld()->GetNetMode() == NM_Client)
	{
		return;
	}
	if (!Tracks.Contains(Zombie))
	{
		FZombieTrack Track;
		Track.Zombie = Zombie;
		Tracks.Add(Zombie, Track);
	}
}

void UMAZombieHitRewindSubsystem::UnregisterZombie(AMAZombieCharacter* Zombie)
{
	if (Zombie)
	{
		Tracks.Remove(Zombie);
	}
}

void UMAZombieHitRewindSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_Client || CVarHitRewind.GetValueOnGameThread() == 0)
	{
		return;
	}

	Accumulator += DeltaTime;
	if (Accumulator < SampleIntervalSeconds)
	{
		return;
	}
	Accumulator = FMath::Fmod(Accumulator, SampleIntervalSeconds);
	const double Now = World->GetTimeSeconds();

	for (auto It = Tracks.CreateIterator(); It; ++It)
	{
		AMAZombieCharacter* Zombie = It->Key.Get();
		if (!Zombie || Zombie->IsDead() || Zombie->IsHidden())
		{
			if (!Zombie)
			{
				It.RemoveCurrent();
			}
			continue;
		}
		RecordSample(It->Value, Now);
	}
}

void UMAZombieHitRewindSubsystem::RecordSample(FZombieTrack& Track, double Now)
{
	AMAZombieCharacter* Zombie = Track.Zombie.Get();
	USkeletalMeshComponent* Mesh = Zombie ? Zombie->GetMesh() : nullptr;
	if (!Mesh || !Mesh->GetSkeletalMeshAsset())
	{
		return;
	}

	if (!Track.bIndicesResolved)
	{
		Track.bIndicesResolved = true;
		for (int32 i = 0; i < NumHitboxBones; ++i)
		{
			Track.BoneIndices[i] = Mesh->GetBoneIndex(KHitboxBoneNames[i]);
		}
	}

	FPoseSample& Sample = Track.Samples[Track.WriteIndex];
	Sample.Timestamp = Now;

	const FTransform& CompToWorld = Mesh->GetComponentTransform();
	const TArray<FTransform>& CSTransforms = Mesh->GetComponentSpaceTransforms();
	const FVector FallbackPos = Zombie->GetActorLocation();

	FVector MinBounds(BIG_NUMBER);
	FVector MaxBounds(-BIG_NUMBER);
	bool bAnyValid = false;

	for (int32 i = 0; i < NumHitboxBones; ++i)
	{
		const int32 Idx = Track.BoneIndices[i];
		FVector WorldPos = FallbackPos;
		if (Idx != INDEX_NONE && CSTransforms.IsValidIndex(Idx))
		{
			WorldPos = CompToWorld.TransformPosition(CSTransforms[Idx].GetLocation());
			MinBounds = MinBounds.ComponentMin(WorldPos);
			MaxBounds = MaxBounds.ComponentMax(WorldPos);
			bAnyValid = true;
		}
		Sample.BoneWorldPos[i] = WorldPos;
	}

	if (bAnyValid)
	{
		Sample.BoundCenter = (MinBounds + MaxBounds) * 0.5f;
		Sample.BoundRadius = static_cast<float>((MaxBounds - MinBounds).Size() * 0.5f) + 22.f;
	}
	else
	{
		Sample.BoundCenter = FallbackPos;
		Sample.BoundRadius = 110.f;
	}

	Track.WriteIndex = (Track.WriteIndex + 1) % RingCapacity;
	Track.SampleCount = FMath::Min(Track.SampleCount + 1, RingCapacity);
}

bool UMAZombieHitRewindSubsystem::SampleAtTime(
	const FZombieTrack& Track,
	double TargetTime,
	FVector OutPos[NumHitboxBones],
	FVector& OutCenter,
	float& OutRadius) const
{
	if (Track.SampleCount <= 0)
	{
		return false;
	}

	const int32 OldestIdx = (Track.WriteIndex - Track.SampleCount + RingCapacity) % RingCapacity;
	const FPoseSample* Prev = &Track.Samples[OldestIdx];

	if (TargetTime <= Prev->Timestamp || Track.SampleCount == 1)
	{
		for (int32 i = 0; i < NumHitboxBones; ++i)
		{
			OutPos[i] = Prev->BoneWorldPos[i];
		}
		OutCenter = Prev->BoundCenter;
		OutRadius = Prev->BoundRadius;
		return true;
	}

	for (int32 s = 1; s < Track.SampleCount; ++s)
	{
		const int32 Idx = (OldestIdx + s) % RingCapacity;
		const FPoseSample* Curr = &Track.Samples[Idx];
		if (Curr->Timestamp >= TargetTime)
		{
			const double Span = FMath::Max(Curr->Timestamp - Prev->Timestamp, 1e-5);
			const float Alpha = static_cast<float>(FMath::Clamp((TargetTime - Prev->Timestamp) / Span, 0.0, 1.0));
			for (int32 i = 0; i < NumHitboxBones; ++i)
			{
				OutPos[i] = FMath::Lerp(Prev->BoneWorldPos[i], Curr->BoneWorldPos[i], Alpha);
			}
			OutCenter = FMath::Lerp(Prev->BoundCenter, Curr->BoundCenter, Alpha);
			OutRadius = FMath::Lerp(Prev->BoundRadius, Curr->BoundRadius, Alpha);
			return true;
		}
		Prev = Curr;
	}

	// TargetTime is newer than the newest sample: return newest.
	for (int32 i = 0; i < NumHitboxBones; ++i)
	{
		OutPos[i] = Prev->BoneWorldPos[i];
	}
	OutCenter = Prev->BoundCenter;
	OutRadius = Prev->BoundRadius;
	return true;
}

bool UMAZombieHitRewindSubsystem::RayVsCapsule(
	const FVector& Origin,
	const FVector& Dir,
	float MaxDist,
	const FVector& SegA,
	const FVector& SegB,
	float Radius,
	float& OutDist,
	FVector& OutPoint,
	FVector& OutNormal)
{
	const FVector AB = SegB - SegA;
	const float ABLenSq = AB.SizeSquared();
	if (ABLenSq < 1e-4f)
	{
		float HitT = 0.f;
		if (!RayVsSphere(Origin, Dir, MaxDist, SegA, Radius, HitT))
		{
			return false;
		}
		OutDist = HitT;
		OutPoint = Origin + Dir * HitT;
		OutNormal = (OutPoint - SegA).GetSafeNormal(UE_SMALL_NUMBER, -Dir);
		return true;
	}

	// Analytical infinite cylinder + end-cap spheres test.
	const float InvABLen = 1.f / FMath::Sqrt(ABLenSq);
	const FVector Axis = AB * InvABLen;
	const float SegLen = ABLenSq * InvABLen;

	const FVector AO = Origin - SegA;
	const float DirDotAxis = FVector::DotProduct(Dir, Axis);
	const float AODotAxis = FVector::DotProduct(AO, Axis);

	const FVector DPerp = Dir - Axis * DirDotAxis;
	const FVector AOPerp = AO - Axis * AODotAxis;

	float BestT = MaxDist + 1.f;
	bool bFound = false;

	// Cylinder body quadratic: |AOPerp + t * DPerp|^2 = Radius^2
	const float A = DPerp.SizeSquared();
	const float B = FVector::DotProduct(AOPerp, DPerp);
	const float C = AOPerp.SizeSquared() - Radius * Radius;
	if (A > 1e-6f)
	{
		const float Disc = B * B - A * C;
		if (Disc >= 0.f)
		{
			const float T = (-B - FMath::Sqrt(Disc)) / A;
			if (T >= 0.f && T < BestT)
			{
				const float Proj = AODotAxis + T * DirDotAxis;
				if (Proj >= 0.f && Proj <= SegLen)
				{
					BestT = T;
					bFound = true;
				}
			}
		}
	}

	// End cap spheres
	float CapT = 0.f;
	if (RayVsSphere(Origin, Dir, FMath::Min(MaxDist, BestT), SegA, Radius, CapT) && CapT < BestT)
	{
		BestT = CapT;
		bFound = true;
	}
	if (RayVsSphere(Origin, Dir, FMath::Min(MaxDist, BestT), SegB, Radius, CapT) && CapT < BestT)
	{
		BestT = CapT;
		bFound = true;
	}

	if (!bFound || BestT > MaxDist)
	{
		return false;
	}

	OutDist = BestT;
	OutPoint = Origin + Dir * BestT;
	const float ProjClamped = FMath::Clamp(FVector::DotProduct(OutPoint - SegA, Axis), 0.f, SegLen);
	const FVector ClosestOnSeg = SegA + Axis * ProjClamped;
	OutNormal = (OutPoint - ClosestOnSeg).GetSafeNormal(UE_SMALL_NUMBER, -Dir);
	return true;
}

bool UMAZombieHitRewindSubsystem::TraceRewound(
	const FVector& Origin,
	const FVector& Direction,
	float RangeCm,
	double ClientTimestamp,
	const AActor* IgnoredActor,
	const TArray<TObjectPtr<AActor>>& IgnoredActors,
	FMARewindHitResult& OutHit) const
{
	OutHit = FMARewindHitResult();
	UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_Client || CVarHitRewind.GetValueOnGameThread() == 0 || Direction.IsNearlyZero())
	{
		return false;
	}

	const double Now = World->GetTimeSeconds();
	const double MaxRewindSec = FMath::Clamp(static_cast<double>(CVarHitRewindMaxMs.GetValueOnGameThread()) * 0.001, 0.0, 1.0);
	const double TargetTime = FMath::Clamp(ClientTimestamp, Now - MaxRewindSec, Now);
	const FVector Dir = Direction.GetSafeNormal();

	float BestDist = RangeCm;
	FVector BonePos[NumHitboxBones];

	for (const TPair<TWeakObjectPtr<AMAZombieCharacter>, FZombieTrack>& Pair : Tracks)
	{
		AMAZombieCharacter* Zombie = Pair.Key.Get();
		if (!Zombie || Zombie == IgnoredActor || Zombie->IsDead() || Zombie->IsHidden())
		{
			continue;
		}
		if (IgnoredActors.Contains(Zombie))
		{
			continue;
		}

		FVector BoundCenter;
		float BoundRadius;
		if (!SampleAtTime(Pair.Value, TargetTime, BonePos, BoundCenter, BoundRadius))
		{
			continue;
		}

		// Broad-phase sphere check before testing the 13 capsules.
		float SphereDist = 0.f;
		if (!RayVsSphere(Origin, Dir, BestDist, BoundCenter, BoundRadius, SphereDist))
		{
			continue;
		}

		for (const FCapsuleDef& Cap : KCapsules)
		{
			float CapDist = 0.f;
			FVector HitPt, HitNorm;
			if (RayVsCapsule(Origin, Dir, BestDist, BonePos[Cap.BoneA], BonePos[Cap.BoneB], Cap.RadiusCm, CapDist, HitPt, HitNorm))
			{
				BestDist = CapDist;
				OutHit.bHit = true;
				OutHit.Zombie = Zombie;
				OutHit.BoneName = KHitboxBoneNames[Cap.HitBoneIdx];
				OutHit.ImpactPoint = HitPt;
				OutHit.ImpactNormal = HitNorm;
				OutHit.DistanceCm = CapDist;
				OutHit.bHeadBone = (Cap.HitBoneIdx == 4);
			}
		}
	}

	return OutHit.bHit;
}
