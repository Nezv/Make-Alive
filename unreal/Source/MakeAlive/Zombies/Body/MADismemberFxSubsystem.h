// P047 Wave Two: the world's pooled dismemberment effects (Zombie.md, "Dismemberment & Gore").
//   - Pieces: a severed limb or head is its own skeletal mesh (SK_GorePiece_*, the body's skeleton and physics asset). It starts
//     in the body's pose of the moment (its chain's bodies are teleported to the body's bones), its cut joint is broken and the
//     chain ragdolls with the hit's velocity; the rest of its skeleton has no vertices and no collision. MaxPieces at most, the
//     oldest recycled; each one goes after PieceLifeSeconds.
//   - Blood and chunks: instanced meshes (one instanced component per mesh for the whole world) moved by a few lines of
//     ballistics against the ground under the burst (one trace per burst). Hard caps; nothing alive means nothing ticks.
// Cosmetic only: every machine runs its own (a dedicated server none).

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "MADismemberFxSubsystem.generated.h"

class UInstancedStaticMeshComponent;
class USkeletalMesh;
class USkeletalMeshComponent;
class UStaticMesh;

/** One pooled severed piece. */
UCLASS(NotPlaceable, Transient)
class MAKEALIVE_API AMADismemberPieceActor : public AActor
{
	GENERATED_BODY()

public:
	AMADismemberPieceActor();

	UPROPERTY(VisibleAnywhere, Category = "Dismember")
	TObjectPtr<USkeletalMeshComponent> Mesh;

	double SpawnTime = 0.0;
	bool bActive = false;
	bool bSlept = false;
};

UCLASS()
class MAKEALIVE_API UMADismemberFxSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMADismemberFxSubsystem* Get(const UObject* WorldContext);

	/** Throws PieceMesh from Body's current pose: the bones under CutBone ragdoll with Velocity (cm/s) and Spin (rad/s). */
	AMADismemberPieceActor* ThrowPiece(USkeletalMeshComponent* Body, USkeletalMesh* PieceMesh, FName CutBone, const FVector& Velocity, const FVector& Spin);

	/** Blood droplets from Origin into a cone around Direction. */
	void SprayBlood(const FVector& Origin, const FVector& Direction, int32 Count, float Speed, float ConeDegrees);

	/** Flesh and skull chunks from Origin (a popped head). */
	void BurstChunks(const FVector& Origin, const FVector& Direction, int32 Count, float Speed);

	/** How many pieces fly or lie now (the check script reads it). */
	int32 GetActivePieceCount() const;

	int32 GetLiveParticleCount() const { return Drops.Num() + Chunks.Num(); }

	/** The pool (active or parked), for the dev test (MADismemberTest.cpp). */
	const TArray<TObjectPtr<AMADismemberPieceActor>>& GetPieces() const { return Pieces; }

	// UTickableWorldSubsystem
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	static constexpr int32 MaxPieces = 10;
	static constexpr float PieceLifeSeconds = 25.f;
	static constexpr float PieceSleepSeconds = 7.f;
	static constexpr int32 MaxDrops = 384;
	static constexpr int32 MaxChunks = 72;

private:
	struct FParticle
	{
		FVector P = FVector::ZeroVector;
		FVector V = FVector::ZeroVector;
		FQuat R = FQuat::Identity;
		FVector Spin = FVector::ZeroVector; // axis * rad/s
		FVector Scale = FVector::OneVector;
		float Age = 0.f;
		float Life = 1.f;
		float GroundZ = -1.e6f;
		uint8 Variant = 0;
		bool bResting = false;
	};

	bool EnsureHost();
	float GroundUnder(const FVector& Origin) const;
	void StepParticles(TArray<FParticle>& Particles, float DeltaTime, bool bChunks);
	void PushInstances();
	void ParkPiece(AMADismemberPieceActor* Piece);

	TArray<FParticle> Drops;
	TArray<FParticle> Chunks;
	bool bInstancesDirty = false;
	int32 PushedDrops = 0;
	int32 PushedChunks[3] = {0, 0, 0};

	UPROPERTY(Transient)
	TObjectPtr<AActor> Host;

	UPROPERTY(Transient)
	TObjectPtr<UInstancedStaticMeshComponent> DropInstances;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> ChunkInstances;

	UPROPERTY(Transient)
	TArray<TObjectPtr<AMADismemberPieceActor>> Pieces;

	bool bHostTried = false;
	FRandomStream Random = FRandomStream(4711);
};
