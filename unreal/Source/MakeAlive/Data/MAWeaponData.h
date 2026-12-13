#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "UObject/SoftObjectPtr.h"
#include "MAWeaponData.generated.h"

class UAnimMontage;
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

/** P099: how a melee weapon is held. */
UENUM(BlueprintType)
enum class EMAMeleeStance : uint8
{
	OneHanded UMETA(DisplayName = "1H"),
	TwoHanded UMETA(DisplayName = "2H"),
};

/** P099: what the weapon's striking part does to a zombie. */
UENUM(BlueprintType)
enum class EMAMeleeEdge : uint8
{
	/** Bats, pipes, crowbars, shovel faces: no severing bonus, a big poise hit. */
	Blunt,
	/** Machete, knife, katana, axe: the DismemberBonus counts on limbs. */
	Bladed,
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

	// ---- P099: melee (assets/melee/melee.json; UMAMeleeCombatComponent reads all of it) ---------------------------------------

	/** A melee weapon: the gun fields above are unused. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee")
	bool bIsMelee = false;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee")
	EMAMeleeStance MeleeStance = EMAMeleeStance::OneHanded;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee")
	EMAMeleeEdge MeleeEdge = EMAMeleeEdge::Blunt;

	/** Stamina one swing costs (the survivor's Stamina attribute). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (ClampMin = "0"))
	float StaminaCost = 8.f;

	/** The most targets one swing can hit (a katana cleaves, a knife does not). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (ClampMin = "1", ClampMax = "8"))
	int32 MaxCleaveTargets = 1;

	/** Bladed only: extra damage on arms and legs, as a fraction (0.5: +50%), so the limb's sever threshold is reached sooner. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (ClampMin = "0"))
	float DismemberBonus = 0.f;

	/** Poise points a hit adds on top of the damage's own (the zombie's PoiseStaggerThreshold is about 30; a knockdown is 2.5x that). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (ClampMin = "0"))
	float PoiseStaggerDamage = 0.f;

	/** Hits the weapon takes before it breaks (a broken weapon deals the component's BrokenDamageScale, 0.35x, until repaired). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (ClampMin = "1"))
	float MaxDurability = 100.f;

	/** Seconds from the start of a light attack to its end (the next one of a combo can be pressed inside the component's combo window after). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (ClampMin = "0.1"))
	float SwingSeconds = 0.6f;

	/** The timer fallback of the hit window (what UANS_MAMeleeHitWindow will give once P092 is in): start and end as fractions of SwingSeconds. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (ClampMin = "0", ClampMax = "1"))
	float HitWindowStart = 0.25f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (ClampMin = "0", ClampMax = "1"))
	float HitWindowEnd = 0.65f;

	/** Where the striking part begins and ends, in cm along the handle from the grip (BladeBase and BladeTip of melee.json minus GripSocket). The sockets of the weapon mesh win when the component has one. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (Units = "cm"))
	float BladeBaseCm = 8.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (Units = "cm"))
	float BladeTipCm = 50.f;

	/** Radius of the swept capsule round the BladeBase to BladeTip line. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee", meta = (ClampMin = "1", Units = "cm"))
	float SweepRadiusCm = 6.f;

	/** The three light-attack montages (P082 fills them; empty: the component's procedural arc is the swing). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Weapon|Melee")
	TArray<TSoftObjectPtr<UAnimMontage>> LightAttackMontages;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;
};
