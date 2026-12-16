// P142 (FOL-02 / S051): the wind and the push of every bush, crop and tall grass. One world subsystem that, once per frame,
// writes the material parameter collection MPC_FoliageInteraction (/Game/Authored/Environment/Foliage/, made by
// tools/P141_Foliage_WaveOne/foliage_unreal/build_foliage_materials.py) that M_MAFoliage_Interactive reads:
//
//   WindDirectionSpeedGust    xy: unit direction the wind blows toward (world X, Y), z: speed in m/s, w: gustiness 0..1;
//   InteractorPosRadius_0..7  xyz: centre of a survivor or zombie (cm), w: the radius its body parts the leaves in (cm);
//                             w = 0 is an empty slot (the shader skips it).
//
// The eight slots hold the pawns nearest the camera. A pawn keeps its slot while it stays inside the range and a nearer one
// takes a free slot only: slots never swap places, so a bush does not jump when two zombies cross. A pawn that leaves
// fades its radius to 0 over FadeSeconds, a new one grows in over the same time: the foliage eases open and shut.
//
// Console: MA.Foliage 0 stops the push (slots go empty), MA.Wind.Dir <degrees, 0 = +X>, MA.Wind.Speed <m/s>, MA.Wind.Gust
// <0..1> set the wind, MA.Foliage.Probe "x y z [radius]" adds a made-up interactor in slot 7 (for pictures; "" removes it).
// MA.Wind.Weather 1 (default, P149): while a NightRain actor is in the world the wind follows its rain (MakeAlive reads
// NightRain, never the reverse) and writes the same vector to the rain's Wind so the streaks lean with the leaves;
// 0 leaves the MA.Wind.* values and the rain's own Wind alone.
// Not created on a dedicated server (nothing to draw).
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MAWindAndFoliageSubsystem.generated.h"

class ACharacter;
class APawn;
class UMaterialParameterCollection;

UCLASS()
class MAKEALIVE_API UMAWindAndFoliageSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMAWindAndFoliageSubsystem* Get(const UWorld* World) { return World ? World->GetSubsystem<UMAWindAndFoliageSubsystem>() : nullptr; }

	/** The number of interactor slots the material reads (InteractorPosRadius_0 .. _7). */
	static constexpr int32 MaxInteractors = 8;

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** Wind blowing toward DirectionDeg (0 = world +X, 90 = +Y), SpeedMS in m/s, Gust 0..1 (how much it surges). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Foliage")
	void SetWind(float DirectionDeg, float SpeedMS, float Gust);

	/** How many slots hold a pawn right now (a fading one counts), for the checks. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Foliage")
	int32 GetActiveInteractors() const;

	/** The collection the material reads; null when the foliage assets are not in this build. */
	UMaterialParameterCollection* GetCollection() const { return Collection.Get(); }

	// ---- Tuning -------------------------------------------------------------------------------------------------

	/** Only pawns this near the camera (cm) can take a slot: a bush farther off than this is out of view or tiny. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Foliage", meta = (ClampMin = "100", Units = "cm"))
	float RangeCm = 4000.f;

	/** The radius leaves are parted in, in capsule radii (a 34 cm capsule parts about 90 cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Foliage", meta = (ClampMin = "1"))
	float RadiusPerCapsuleRadius = 2.7f;

	/** P149: the wind in m/s when the rain scale is 1 (a dry night 0.25 = 3 m/s, a full storm 0.85 = about 10 m/s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wind", meta = (ClampMin = "0", Units = "m/s"))
	float WindScaleMS = 12.f;

	/** P149: how much of the wind's speed the rain's streaks lean (1 = they drift at the wind's speed). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wind", meta = (ClampMin = "0"))
	float RainLeanPerWind = 0.5f;

	/** The time a pawn takes to fade in or out of a slot, in seconds. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Foliage", meta = (ClampMin = "0.01", Units = "s"))
	float FadeSeconds = 0.25f;

private:
	struct FSlot
	{
		TWeakObjectPtr<APawn> Pawn;
		FVector Position = FVector::ZeroVector;
		float Radius = 0.f;   // the full radius of the pawn
		float Fade = 0.f;     // 0..1
	};

	void LoadCollection();
	bool CameraLocation(FVector& Out) const;

	TWeakObjectPtr<UMaterialParameterCollection> Collection;
	FSlot Slots[MaxInteractors];
	FName InteractorNames[MaxInteractors];
	TArray<TWeakObjectPtr<ACharacter>> Known;
	float KnownTimer = 0.f;
	FName WindName;
	// the last values written, so a quiet frame writes nothing
	FLinearColor Sent[MaxInteractors];
	FLinearColor SentWind = FLinearColor(-1.f, -1.f, -1.f, -1.f);
	bool bLoadTried = false;
	float WindClock = 0.f;
};
