// What MakeAlive's weapon data assets push into the NightGuns tables at runtime. No MakeAlive dependency.
#pragma once

#include "CoreMinimal.h"

namespace NightGuns
{
	struct NIGHTGUNS_API FNightGunDataOverride
	{
		FString DisplayName;
		float Interval = 0.1f;
		int32 Mag = 15;
		float Reload = 2.0f;
		bool bShells = false;
		uint8 Cycle = 0; // 0=Blowback, 1=Pump, 2=Bolt (matches ECycle)
		int32 Pellets = 1;
		float PelletSpread = 0.f;
		float Spread = 0.015f;
		float AdsSpread = 0.004f;
		float Recoil = 0.015f;
		float RecoilSide = 0.5f;
		float AdsFov = 55.f;
		bool bScoped = false;
		bool bCarryHigh = false;
		float Range = 100.f;
		float Push = 0.7f;
		float Draw = 0.35f;
		float AdsRaise = 0.22f;
		float AdsLower = 0.16f;
		uint8 Flash = 2; // 0=None, 1=Round, 2=Forked, 3=Ball, 4=Jets (matches EFlash)
		uint8 Casing = 1; // 0=Pistol, 1=Rifle, 2=Shell, 3=Sniper (matches ECasing)
		TArray<uint8> Modes; // 0=Auto, 1=Semi, 2=Burst (matches EMode)
		int32 AmmoCalibreIndex = 0;
	};

	/** Overwrites one gun's numbers. WeaponId is the gun's model id ("p19", "ak47"...), any case. False if unknown. */
	NIGHTGUNS_API bool ApplyWeaponDataOverride(FName WeaponId, const FNightGunDataOverride& InData);
	/** How many guns have been overwritten so far. */
	NIGHTGUNS_API int32 AppliedWeaponOverrideCount();
}
