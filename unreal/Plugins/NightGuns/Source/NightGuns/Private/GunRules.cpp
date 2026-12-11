// The guns' default numbers (carried over from the first version of the game), and the runtime bridge that overwrites them.
#include "GunRules.h"
#include "GunData.gen.h"
#include "NightGunsDataBridge.h"

namespace NightGuns
{
	// name, interval, mag, reload, shells, cycle, pellets, pellet spread, spread, ads spread, recoil, side, ads fov,
	// scoped, carry high, range, push, draw, raise, lower, flash, casing, modes, mode count, calibre
	// The fallback when no weapon data asset is present.
	FGunDef Defs[NumGuns] = {
		{ TEXT("P19"), 0.14f, 15, 1.4f, false, ECycle::Blowback, 1, 0.f, 0.012f, 0.003f, 0.012f, 0.5f, 62, false, true, 80, 0.55f, 0.25f, 0.16f, 0.11f, EFlash::Round, ECasing::Pistol, { EMode::Semi }, 1, 0 },
		{ TEXT("P90"), 0.067f, 50, 2.2f, false, ECycle::Blowback, 1, 0.f, 0.022f, 0.008f, 0.006f, 0.8f, 60, false, true, 90, 0.45f, 0.3f, 0.19f, 0.12f, EFlash::Round, ECasing::Pistol, { EMode::Auto, EMode::Semi }, 2, 1 },
		{ TEXT("Type 95"), 0.092f, 30, 2.4f, false, ECycle::Blowback, 1, 0.f, 0.016f, 0.004f, 0.009f, 0.5f, 55, false, true, 120, 0.7f, 0.35f, 0.22f, 0.14f, EFlash::Forked, ECasing::Rifle, { EMode::Auto, EMode::Semi, EMode::Burst }, 3, 2 },
		{ TEXT("AK47"), 0.1f, 30, 2.5f, false, ECycle::Blowback, 1, 0.f, 0.02f, 0.005f, 0.013f, 0.7f, 55, false, false, 120, 0.85f, 0.35f, 0.24f, 0.15f, EFlash::Forked, ECasing::Rifle, { EMode::Auto, EMode::Semi }, 2, 3 },
		{ TEXT("AS Val"), 0.067f, 20, 2.2f, false, ECycle::Blowback, 1, 0.f, 0.014f, 0.003f, 0.007f, 0.4f, 55, false, true, 90, 0.65f, 0.33f, 0.21f, 0.13f, EFlash::None, ECasing::Rifle, { EMode::Auto, EMode::Semi }, 2, 4 },
		{ TEXT("USAS-12"), 0.24f, 10, 3.0f, false, ECycle::Blowback, 7, 0.07f, 0.01f, 0.005f, 0.03f, 0.6f, 62, false, false, 40, 0.5f, 0.48f, 0.3f, 0.18f, EFlash::Ball, ECasing::Shell, { EMode::Auto, EMode::Semi }, 2, 5 },
		{ TEXT("SPAS-12"), 0.75f, 8, 0.5f, true, ECycle::Pump, 8, 0.055f, 0.01f, 0.005f, 0.045f, 0.4f, 62, false, false, 40, 0.55f, 0.45f, 0.3f, 0.18f, EFlash::Ball, ECasing::Shell, { EMode::Semi }, 1, 5 },
		{ TEXT("Orsis T-5000"), 1.3f, 5, 3.2f, false, ECycle::Bolt, 1, 0.f, 0.03f, 0.f, 0.06f, 0.3f, 18, true, false, 250, 3.2f, 0.55f, 0.36f, 0.2f, EFlash::Jets, ECasing::Sniper, { EMode::Semi }, 1, 6 },
		{ TEXT("Dragunov"), 0.38f, 10, 2.8f, false, ECycle::Blowback, 1, 0.f, 0.025f, 0.0005f, 0.035f, 0.4f, 22, true, false, 250, 2.2f, 0.5f, 0.32f, 0.19f, EFlash::Jets, ECasing::Sniper, { EMode::Semi }, 1, 7 },
	};

	// Names handed over at runtime must outlive the asset that sent them, so Defs[].Name points in here.
	static FString NameStorage[NumGuns];
	static uint32 AppliedMask = 0;

	bool ApplyWeaponDataOverride(FName WeaponId, const FNightGunDataOverride& InData)
	{
		if (WeaponId.IsNone()) { return false; }
		int32 Id = INDEX_NONE;
		for (int32 i = 0; i < NumGuns; ++i)
		{
			if (FName(GunAnchors[i].Id) == WeaponId) { Id = i; break; }
		}
		if (Id == INDEX_NONE) { return false; }

		FGunDef& D = Defs[Id];
		if (!InData.DisplayName.IsEmpty())
		{
			NameStorage[Id] = InData.DisplayName;
			D.Name = *NameStorage[Id];
		}
		D.Interval = FMath::Max(0.02f, InData.Interval);
		D.Mag = FMath::Max(1, InData.Mag);
		D.Reload = FMath::Max(0.05f, InData.Reload);
		D.bShells = InData.bShells;
		D.Cycle = static_cast<ECycle>(FMath::Clamp<uint8>(InData.Cycle, 0, 2));
		D.Pellets = FMath::Max(1, InData.Pellets);
		D.PelletSpread = FMath::Max(0.f, InData.PelletSpread);
		D.Spread = FMath::Max(0.f, InData.Spread);
		D.AdsSpread = FMath::Max(0.f, InData.AdsSpread);
		D.Recoil = FMath::Max(0.f, InData.Recoil);
		D.RecoilSide = FMath::Max(0.f, InData.RecoilSide);
		D.AdsFov = FMath::Clamp(InData.AdsFov, 1.f, 120.f);
		D.bScoped = InData.bScoped;
		D.bCarryHigh = InData.bCarryHigh;
		D.Range = FMath::Max(1.f, InData.Range);
		D.Push = FMath::Max(0.f, InData.Push);
		D.Draw = FMath::Max(0.05f, InData.Draw);
		D.AdsRaise = FMath::Max(0.02f, InData.AdsRaise);
		D.AdsLower = FMath::Max(0.02f, InData.AdsLower);
		D.Flash = static_cast<EFlash>(FMath::Clamp<uint8>(InData.Flash, 0, 4));
		D.Casing = static_cast<ECasing>(FMath::Clamp<uint8>(InData.Casing, 0, 3));
		if (InData.Modes.Num() > 0)
		{
			const int32 Count = FMath::Clamp(InData.Modes.Num(), 1, 3);
			for (int32 M = 0; M < Count; ++M)
			{
				D.Modes[M] = static_cast<EMode>(FMath::Clamp<uint8>(InData.Modes[M], 0, 2));
			}
			D.ModeCount = Count;
		}
		D.Ammo = FMath::Clamp(InData.AmmoCalibreIndex, 0, 7);

		AppliedMask |= (1u << Id);
		return true;
	}

	int32 AppliedWeaponOverrideCount()
	{
		return static_cast<int32>(FMath::CountBits(static_cast<uint64>(AppliedMask)));
	}
}
