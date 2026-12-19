// Server-side hitbox rewind for LAN hitreg.
//
// Records a 1-second ring buffer (32 samples at 30 Hz) of the 17 canonical hitbox bone positions per active
// AMAZombieCharacter on the authority (never face, twist, cloth, or finger bones). When a shot arrives with a
// client timestamp, TraceRewound interpolates the bracketing samples and runs analytical ray-vs-capsule checks
// against the rewound poses without mutating the live Chaos physics scene.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MAZombieHitRewindSubsystem.generated.h"

class AMAZombieCharacter;

/** Result of an analytical ray-vs-capsule trace against rewound zombie hitboxes. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMARewindHitResult
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|HitRewind")
	bool bHit = false;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|HitRewind")
	TObjectPtr<AMAZombieCharacter> Zombie = nullptr;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|HitRewind")
	FName BoneName = NAME_None;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|HitRewind")
	FVector ImpactPoint = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|HitRewind")
	FVector ImpactNormal = FVector::UpVector;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|HitRewind")
	float DistanceCm = 0.f;

	/** True when the hit landed on the head capsule (for PM_HeadBone semantics). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|HitRewind")
	bool bHeadBone = false;
};

UCLASS()
class MAKEALIVE_API UMAZombieHitRewindSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMAZombieHitRewindSubsystem* Get(const UWorld* World)
	{
		return World ? World->GetSubsystem<UMAZombieHitRewindSubsystem>() : nullptr;
	}

	/** Canonical hitbox bones matching PA_MetaHuman_Human (17 bodies, no face/twist/cloth bones). */
	static constexpr int32 NumHitboxBones = 17;
	static constexpr int32 RingCapacity = 32; // ~1.06 s at 30 Hz
	static constexpr float SampleIntervalSeconds = 1.f / 30.f;

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual void Deinitialize() override;

	void RegisterZombie(AMAZombieCharacter* Zombie);
	void UnregisterZombie(AMAZombieCharacter* Zombie);

	/**
	 * Analytical ray-vs-capsule test against rewound zombie bone transforms at ClientTimestamp.
	 * Clamps rewind depth to MA.HitRewind.MaxMs (default 1000 ms). Never mutates the live Chaos scene.
	 */
	bool TraceRewound(
		const FVector& Origin,
		const FVector& Direction,
		float RangeCm,
		double ClientTimestamp,
		const AActor* IgnoredActor,
		const TArray<TObjectPtr<AActor>>& IgnoredActors,
		FMARewindHitResult& OutHit) const;

	int32 GetTrackedZombieCount() const { return Tracks.Num(); }

private:
	struct FPoseSample
	{
		double Timestamp = -1.0;
		FVector BoundCenter = FVector::ZeroVector;
		float BoundRadius = 110.f;
		FVector BoneWorldPos[NumHitboxBones];
	};

	struct FZombieTrack
	{
		TWeakObjectPtr<AMAZombieCharacter> Zombie;
		int32 BoneIndices[NumHitboxBones];
		bool bIndicesResolved = false;
		int32 WriteIndex = 0;
		int32 SampleCount = 0;
		FPoseSample Samples[RingCapacity];

		FZombieTrack()
		{
			for (int32 i = 0; i < NumHitboxBones; ++i)
			{
				BoneIndices[i] = INDEX_NONE;
			}
		}
	};

	void RecordSample(FZombieTrack& Track, double Now);
	bool SampleAtTime(const FZombieTrack& Track, double TargetTime, FVector OutPos[NumHitboxBones], FVector& OutCenter, float& OutRadius) const;

	/** Exact analytical ray vs finite capsule (segment A->B with radius R). Returns true if hit in [0, MaxDist]. */
	static bool RayVsCapsule(
		const FVector& Origin,
		const FVector& Dir,
		float MaxDist,
		const FVector& SegA,
		const FVector& SegB,
		float Radius,
		float& OutDist,
		FVector& OutPoint,
		FVector& OutNormal);

	TMap<TWeakObjectPtr<AMAZombieCharacter>, FZombieTrack> Tracks;
	double Accumulator = 0.0;
};
