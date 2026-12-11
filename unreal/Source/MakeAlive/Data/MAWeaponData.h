#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "UObject/SoftObjectPtr.h"
#include "MAWeaponData.generated.h"

class USkeletalMesh;

UENUM(BlueprintType)
enum class EMAWeaponFireMode : uint8
{
	Auto,
	Semi,
	Burst,
};

/** How the action cycles between shots. */
UENUM(BlueprintType)
enum class EMAWeaponCycle : uint8
{
	Blowback,
	Pump,
	Bolt,
};

UENUM(BlueprintType)
enum class EMAWeaponFlash : uint8
{
	None,
	Round,
	Forked,
	Ball,
	Jets,
};

UENUM(BlueprintType)
enum class EMAWeaponCasing : uint8
{
	Pistol,
	Rifle,
	Shell,
	Sniper,
};

/** S123: one gun's numbers and model. The ids are the keys of assets/guns/guns.json ("p19", "ak47"). */
UCLASS(BlueprintType)
class MAKEALIVE_API UMAWeaponData : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	/** The asset's own name is used when this is not set. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon")
	FName WeaponId;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon")
	FText DisplayName;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Ammo", meta = (ClampMin = "0"))
	int32 MagazineSize = 15;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Ammo")
	FName AmmoType;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing", meta = (ClampMin = "0"))
	float BaseDamage = 35.f;

	/** Rounds a minute. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing", meta = (ClampMin = "0"))
	float FireRateRpm = 600.f;

	/** Seconds from the hip to the sights. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Aiming", meta = (ClampMin = "0"))
	float AdsRaiseSeconds = 0.22f;

	/** Seconds from the sights back to the hip. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Aiming", meta = (ClampMin = "0"))
	float AdsLowerSeconds = 0.16f;

	/** 1: no magnification. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Aiming", meta = (ClampMin = "1"))
	float ScopeMagnification = 1.f;

	/** Takes a silencer (SPECS 4.4). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing")
	bool bCanSuppress = false;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Look")
	TSoftObjectPtr<USkeletalMesh> WeaponMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Ammo", meta = (ClampMin = "0"))
	float ReloadSeconds = 2.0f;

	/** Reloads one shell at a time (a pump shotgun). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Ammo")
	bool bReloadSingleShell = false;

	/** Which of the eight calibres' sounds and casings (0 to 7). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Ammo", meta = (ClampMin = "0", ClampMax = "7"))
	int32 AmmoCalibreIndex = 0;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing")
	EMAWeaponCycle CycleType = EMAWeaponCycle::Blowback;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing", meta = (ClampMin = "1"))
	int32 Pellets = 1;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing", meta = (ClampMin = "0"))
	float PelletSpread = 0.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing", meta = (ClampMin = "0"))
	float HipSpread = 0.015f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing", meta = (ClampMin = "0"))
	float AdsSpread = 0.004f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing", meta = (ClampMin = "0"))
	float RecoilPitch = 0.015f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing", meta = (ClampMin = "0"))
	float RecoilSide = 0.5f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing", meta = (ClampMin = "0"))
	float RangeMeters = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing", meta = (ClampMin = "0"))
	float ImpulsePush = 0.7f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing")
	EMAWeaponFlash FlashType = EMAWeaponFlash::Forked;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing")
	EMAWeaponCasing CasingType = EMAWeaponCasing::Rifle;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Firing")
	TArray<EMAWeaponFireMode> FireModes;

	/** Degrees, in the sights. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Aiming", meta = (ClampMin = "1", ClampMax = "120"))
	float AdsFov = 55.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Aiming")
	bool bScoped = false;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Aiming")
	bool bCarryHigh = false;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Aiming", meta = (ClampMin = "0"))
	float DrawSeconds = 0.35f;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;
};
