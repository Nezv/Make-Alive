#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "Engine/DeveloperSettings.h"
#include "MAPoseSet.generated.h"

class UAnimSequence;
class UMaterialInterface;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
struct FRolledSurvivor;

/** P363: a thing in a pose: the weapon in a hand, the crate somebody sits on. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAPoseItem
{
	GENERATED_BODY()

	/** The meshes that make it (a gun: body, magazine, action), all placed alike. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	TArray<TSoftObjectPtr<UStaticMesh>> Meshes;

	/** None: it stands on the ground, in the body's own frame. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	FName Bone;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	FTransform At;
};

/** P363: a pose on one of the two bodies. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAPoseOn
{
	GENERATED_BODY()

	/** A loop: breathing and a slow shift of the weight, feet and hands held in place. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	TSoftObjectPtr<UAnimSequence> Clip;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	TArray<FMAPoseItem> Items;
};

/** P363: one pose of the dictionary (assets/poses/dictionary/<Name>.json). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAPose
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	FName Name;

	/** calm, watchful, tired, wounded, guarding, threatening, leading: one or more. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	TArray<FName> Moods;

	/** standing, leaning, crouched, sitting. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	FName Stance;

	/** The weapon's id, as DA_Weapon_<id>; None for bare hands. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	FName Weapon;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	bool bGun = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	FMAPoseOn Her;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	FMAPoseOn His;
};

/**
 * P363: how survivors stand when they are shown (the dice screen). Made from the pose dictionary by
 * tools/P363_Poses_WaveOne/build_poses.py and import_poses.py; do not edit it by hand.
 */
UCLASS(BlueprintType)
class MAKEALIVE_API UMAPoseSet : public UDataAsset
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	TArray<FMAPose> Poses;

	/** Worn instead by the things of a pose: before the black of the dice screen bare metal has nothing to mirror and cannot be seen. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Pose")
	TMap<TSoftObjectPtr<UMaterialInterface>, TSoftObjectPtr<UMaterialInterface>> Skins;

	/** The set the project uses (UMAPoseSettings). Null, with one Error, when it is missing. */
	static const UMAPoseSet* Get();

	/**
	 * A pose for each of the group, as indices into Poses. Everybody gets another one, the same roll always gets the same. The persona's
	 * archetype and nerves decide the mood, the better of Fighting and Shooting leans it to a melee weapon or a gun, and the group
	 * does not carry the same weapon twice while there is another. Carried: each one's weapon id, None when they carry nothing
	 * decided yet (then the pose decides); it may be shorter than the group.
	 */
	TArray<int32> Deal(const TArray<FRolledSurvivor>& Group, const TArray<FName>& Carried = TArray<FName>()) const;

	/** Body plays pose Which from StartAt seconds on, with its things attached to it. Returns those; empty and an Error when the clip is missing. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Pose")
	TArray<UStaticMeshComponent*> Stand(USkeletalMeshComponent* Body, int32 Which, bool bMale, float StartAt) const;
};

/** DefaultGame.ini [/Script/MakeAlive.MAPoseSettings] and Project Settings > Game > Poses. */
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Poses"))
class MAKEALIVE_API UMAPoseSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	UPROPERTY(Config, EditAnywhere, Category = "Poses")
	TSoftObjectPtr<UMAPoseSet> Set;

	virtual FName GetCategoryName() const override { return TEXT("Game"); }
};
