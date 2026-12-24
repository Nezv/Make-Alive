#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "MASurvivorGait.generated.h"

class UAnimSequence;
class USkeletalMesh;

/** P362: how a survivor moves. ASurvivorCharacter::GetGait() says which one, SpeedOf() how fast each is. */
UENUM(BlueprintType)
enum class EMASurvivorGait : uint8
{
	Sneak,  // crouched
	Walk,   // slow and upright: the walk key, aiming, staggered
	Run,    // what the movement keys do
	Sprint,
};

/** P362: one clip of a gait. Clip and Way are set by the import script, the rest is measured from the clip (Measure). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAGaitClip
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait")
	TObjectPtr<UAnimSequence> Clip;

	/** Where the body goes, X forward and Y right, as a unit vector. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait")
	FVector2D Way = FVector2D(1., 0.);

	/** How fast the standing foot goes back at play rate 1 (cm/s): the speed this clip walks. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait")
	float Speed = 0.f;

	/** The seconds a foot comes down: left, right, left, right. The first left one is within the clip, later ones may lie past its end. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait")
	TArray<float> Plants;

	/** For each of those, how long that foot then stays down, in steps (two are a whole stride): about one walking, half of one running. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait")
	TArray<float> Stays;

	bool IsUsable() const { return Clip && Speed > 1.f && Plants.Num() >= 2 && Plants.Num() % 2 == 0 && Stays.Num() == Plants.Num(); }
	float Length() const;
	/** How far one step takes the body, cm. */
	float Step() const { return Speed * Length() / FMath::Max(1, Plants.Num()); }
	/** The second of the clip at a phase counted in steps (even: the left foot comes down). */
	float TimeAt(double Phase) const;
	/** Stays of the step a foot (0 left, 1 right) took last at a phase. */
	float StayAt(double Phase, int32 Foot) const;
};

/** P362: the clips of one gait, one for each way it was made for. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAGaitClips
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait")
	TArray<FMAGaitClip> Ways;
};

/**
 * P362: what survivors move with. Made by tools/P362_Walking_WaveOne/import_gaits.py; do not edit it by hand.
 * The clips are Epic's (the engine's own mannequin animations) and stay out of git; this asset is in it.
 */
UCLASS(BlueprintType)
class MAKEALIVE_API UMASurvivorGaitSet : public UDataAsset
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait") FMAGaitClips Sneak;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait") FMAGaitClips Walk;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait") FMAGaitClips Run;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait") FMAGaitClips Sprint;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait") TObjectPtr<UAnimSequence> Idle;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait") TObjectPtr<UAnimSequence> CrouchIdle;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait") TObjectPtr<UAnimSequence> Jump;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait") TObjectPtr<UAnimSequence> Fall;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait") TObjectPtr<UAnimSequence> Land;

	/** Thigh and shin (cm) of the body the clips were measured on: a longer leg takes the same clip further. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Gait") float Leg = 0.f;

	const FMAGaitClips& Of(EMASurvivorGait Gait) const;

	/** Editor only: reads Speed, Plants and Stays of every clip off the feet of Body. False, with an Error for each, when a clip does not walk. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Gait")
	bool Measure(USkeletalMesh* Body);
};
