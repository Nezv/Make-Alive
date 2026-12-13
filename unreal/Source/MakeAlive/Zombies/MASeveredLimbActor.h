// P047 (ZOM-13 / S055): the flying piece of a severed limb.
//
// AMASeveredLimbActor is one cosmetic, pooled, rigid body: the arm, the leg or the head that has just come off a zombie. It is
// never replicated: every machine with a screen makes its own from the replicated severed-limbs mask (AMAZombieCharacter calls
// SpawnLimb from ApplySeveredLimbs, the same way the ragdoll is a local simulation). A dedicated server makes none.
//
// What it is made of:
//   - the piece: the limb's authored flying mesh (AuthoredPieces, a static mesh with simple collision, origin on the cut,
//     +Z pointing out of the piece back at the body: the P038 convention), or, when none is set, an engine cylinder (a ball
//     for the head) scaled to the limb's length and radius;
//   - the cap: P038's SM_LimbCap_* (ragged skin, muscle, bone) on the cut end. Null-safe: no cap asset, no cap;
//   - the tint: FabricTint on the piece's material parameters "FabricTint" and "Color", SkinTint on "SkinTint" (the sleeve or
//     the trouser leg's colour, taken from the zombie's occupation; a parameter the material lacks is simply ignored).
//
// Life: Launch puts it at the bone's world transform with the hit's impulse and a spin. After SleepAfterSeconds (2.5 s) it is put
// to sleep once it has come to rest (or frozen where it lies after MaxAwakeSeconds), and after LifetimeSeconds it is parked again.
// Anything that falls KillBelowCm below where it started is parked at once. The pool keeps at most MaxActive limbs alive per
// world: the oldest is recycled for the next. Collision: the world only (static and dynamic), never a pawn.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "../Data/MAZombieData.h"
#include "MASeveredLimbActor.generated.h"

class UMaterialInstanceDynamic;
class UStaticMesh;
class UStaticMeshComponent;

/** Everything one flying limb needs to start. World space, centimetres. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMASeveredLimbLaunch
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb")
	EMAZombieLimb Limb = EMAZombieLimb::LeftArm;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb")
	bool bMale = false;

	/** Where the limb's root bone is (the cut). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb")
	FVector CutLocation = FVector::ZeroVector;

	/** Unit vector from the cut towards the limb's far end (shoulder to hand, hip to foot, neck up the head). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb")
	FVector Axis = FVector::UpVector;

	/** Reach of the limb along Axis. 0: the actor's default for the limb. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb", meta = (ClampMin = "0", Units = "cm"))
	float LengthCm = 0.f;

	/** Radius of the piece. 0: the actor's default for the limb. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb", meta = (ClampMin = "0", Units = "cm"))
	float RadiusCm = 0.f;

	/** The zombie's velocity: the limb starts with it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb")
	FVector InheritedVelocity = FVector::ZeroVector;

	/** The hit's impulse (kg*cm/s). Zero: the limb is thrown along OutwardDirection at the minimum speed. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb")
	FVector Impulse = FVector::ZeroVector;

	/** Away from the body (used when there is no impulse). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb")
	FVector OutwardDirection = FVector::ForwardVector;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb")
	FLinearColor FabricTint = FLinearColor(0.25f, 0.23f, 0.2f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Limb")
	FLinearColor SkinTint = FLinearColor(0.55f, 0.5f, 0.46f);
};

UCLASS(BlueprintType, Blueprintable, ClassGroup = (MakeAlive))
class MAKEALIVE_API AMASeveredLimbActor : public AActor
{
	GENERATED_BODY()

public:
	AMASeveredLimbActor();

	/**
	 * Takes a limb from the world's pool (a parked one, a new one while the pool is under MaxActive, else the oldest in flight),
	 * and launches it. Null on a world without a screen (dedicated server) or when the actor cannot be made. Class: null for
	 * AMASeveredLimbActor itself; a Blueprint child brings authored pieces, caps and sounds.
	 */
	static AMASeveredLimbActor* SpawnLimb(UWorld* World, TSubclassOf<AMASeveredLimbActor> Class, const FMASeveredLimbLaunch& Launch);

	/** Parks every pooled limb of the world now (map change, tests). */
	static void RecycleAll(UWorld* World);

	/** Limbs in flight or resting in the world right now. */
	static int32 GetActiveCount(UWorld* World);

	/** Puts this limb at the cut and throws it. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Limb")
	void Launch(const FMASeveredLimbLaunch& Launch);

	/** Hides it and takes it out of the simulation; the pool can hand it out again. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Limb")
	void Park();

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Limb")
	bool IsInUse() const { return bInUse; }

	/** True once it has been put to sleep (or frozen) where it landed. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Limb")
	bool IsAsleep() const { return bAsleep; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Limb")
	UStaticMeshComponent* GetPieceMesh() const { return Piece; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Limb")
	UStaticMeshComponent* GetCapMesh() const { return Cap; }

	// ---- Tuning: pieces ---------------------------------------------------------------------------------------------

	/** Authored flying pieces: a static mesh with simple collision, origin on the cut, +Z out of the piece. Missing or without collision: the engine cylinder. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Pieces")
	TMap<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>> AuthoredPiecesFemale;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Pieces")
	TMap<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>> AuthoredPiecesMale;

	/** P038's SM_LimbCap_<Limb>_<Sex>: the ragged end of the flying piece (origin on the cut, +Z out of the piece). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Pieces")
	TMap<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>> CapMeshesFemale;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Pieces")
	TMap<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>> CapMeshesMale;

	/** Length and radius of the engine-shape piece when the launch gives none, by EMAZombieLimb order (Head, L arm, R arm, L leg, R leg). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Pieces")
	TArray<float> DefaultLengthsCm = { 26.f, 62.f, 62.f, 88.f, 88.f };

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Pieces")
	TArray<float> DefaultRadiiCm = { 10.f, 4.2f, 4.2f, 6.5f, 6.5f };

	/** The mass of each, kg, in the same order (a gaunt zombie: lighter than a healthy body). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Pieces")
	TArray<float> MassesKg = { 3.8f, 2.4f, 2.4f, 6.5f, 6.5f };

	// ---- Tuning: launch ---------------------------------------------------------------------------------------------

	/** The slowest and fastest the limb leaves at (cm/s), whatever the impulse says. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Launch", meta = (ClampMin = "0", Units = "cm/s"))
	float MinLaunchSpeedCmS = 260.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Launch", meta = (ClampMin = "0", Units = "cm/s"))
	float MaxLaunchSpeedCmS = 850.f;

	/** Extra upward speed so it clears the zombie's own body. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Launch", meta = (ClampMin = "0", Units = "cm/s"))
	float UpKickCmS = 140.f;

	/** Spin, degrees per second: a random axis, a random speed between the two. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Launch", meta = (ClampMin = "0", Units = "deg/s"))
	float MinSpinDegS = 220.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Launch", meta = (ClampMin = "0", Units = "deg/s"))
	float MaxSpinDegS = 620.f;

	// ---- Tuning: life -----------------------------------------------------------------------------------------------

	/** Put to sleep this long after the launch (SPECS: 2.5 s), once it has come to rest. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Life", meta = (ClampMin = "0.25", Units = "s"))
	float SleepAfterSeconds = 2.5f;

	/** Still moving this long after the launch: frozen where it is. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Life", meta = (ClampMin = "1", Units = "s"))
	float MaxAwakeSeconds = 8.f;

	/** Below both of these it counts as at rest. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Life", meta = (ClampMin = "0", Units = "cm/s"))
	float RestLinearSpeedCmS = 25.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Life", meta = (ClampMin = "0", Units = "deg/s"))
	float RestAngularSpeedDeg = 60.f;

	/** Parked this long after the launch. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Life", meta = (ClampMin = "1", Units = "s"))
	float LifetimeSeconds = 40.f;

	/** Fallen this far below where it began: parked at once (it went through the floor). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Life", meta = (ClampMin = "100", Units = "cm"))
	float KillBelowCm = 1000.f;

	/** Limbs alive at once in one world; the next one recycles the oldest. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limb|Life", meta = (ClampMin = "1", ClampMax = "64"))
	int32 MaxActive = 14;

protected:
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	void Watch();
	void Sleep(bool bForce);
	void ClearTimer();
	void SetPhysicsLive(bool bLive);
	void ApplyTints(const FMASeveredLimbLaunch& L);

	UPROPERTY(VisibleAnywhere, Category = "MakeAlive|Zombie|Limb")
	TObjectPtr<UStaticMeshComponent> Piece;

	UPROPERTY(VisibleAnywhere, Category = "MakeAlive|Zombie|Limb")
	TObjectPtr<UStaticMeshComponent> Cap;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> TintMaterials;

	FTimerHandle WatchTimer;
	bool bInUse = false;
	bool bAsleep = false;
	/** The piece was built from the engine shape (its scale is not 1). */
	bool bShapeFallback = false;
	float AgeSeconds = 0.f;
	float StartZ = 0.f;
	uint32 UseSerial = 0;
};
