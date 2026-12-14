// The guns' numbers (carried over from the first version of the game) and what one player holds.
#pragma once

#include "CoreMinimal.h"
#include "GunData.gen.h"

namespace NightGuns
{
	enum class EMode : uint8 { Auto, Semi, Burst };
	enum class ECycle : uint8 { Blowback, Pump, Bolt };
	enum class EFlash : uint8 { None, Round, Forked, Ball, Jets };
	enum class ECasing : uint8 { Pistol, Rifle, Shell, Sniper };

	constexpr int32 NumGuns = 9;
	constexpr int32 DefaultGun = 3; // ak47
	constexpr int32 BurstRounds = 3;
	constexpr float BurstPause = 0.18f, BurstStale = 0.15f, AdsRecoilMult = 0.6f, RecoilJitter = 0.35f;
	constexpr float RecoilStays = 0.35f, RecoilImpulse = 30.f, RecoilK = 400.f, RecoilD = 22.f;
	constexpr float MoveSpread = 1.f, CrouchSpread = 0.7f, SprintPoseTime = 0.22f, SprintFireHold = 0.3f;

	struct FGunDef
	{
		const TCHAR* Name;
		float Interval; int32 Mag; float Reload; bool bShells; ECycle Cycle;
		int32 Pellets; float PelletSpread, Spread, AdsSpread, Recoil, RecoilSide;
		float AdsFov;   // vertical, degrees (not Unreal's horizontal one)
		bool bScoped, bCarryHigh;
		float Range;    // metres
		float Push;     // m/s of shove per bullet
		float Draw, AdsRaise, AdsLower;
		EFlash Flash; ECasing Casing;
		EMode Modes[3]; int32 ModeCount;
		int32 Ammo;
	};

	// name, interval, mag, reload, shells, cycle, pellets, pellet spread, spread, ads spread, recoil, side, ads fov,
	// scoped, carry high, range, push, draw, raise, lower, flash, casing, modes, mode count, calibre
	// The one shared table, defined in GunRules.cpp (defaults there; NightGunsDataBridge.h overwrites it at runtime).
	extern FGunDef Defs[NumGuns];

	struct FAmmoDef { const TCHAR* Name; int32 Start, Max; };
	static const FAmmoDef Ammo[8] = {
		{ TEXT("9 mm"), 45, 150 }, { TEXT("5.7"), 100, 250 }, { TEXT("5.8"), 90, 240 }, { TEXT("7.62"), 90, 240 },
		{ TEXT("9x39"), 60, 160 }, { TEXT("12 gauge"), 24, 64 }, { TEXT(".338"), 15, 40 }, { TEXT("7.62R"), 30, 80 },
	};

	/** Where a gun sits and how its parts move , camera axes in cm. Rotations: (pitch, yaw, roll). */
	struct FGunPose
	{
		FVector Hip; float AdsDist; FVector MagOut, ActionTravel; FRotator ReloadRot;
		FVector EjectAt, EjectDir; float EjectSpeed; // m/s
	};

	/** Gun axes (glTF's: x right, y up, z back, metres) to camera axes (cm). */
	inline FVector G(float X, float Y, float Z) { return FVector(-Z * 100.f, X * 100.f, Y * 100.f); }
	inline FVector GDir(float X, float Y, float Z) { return FVector(-Z, X, Y); }
	/** A gun-axes euler (up, left, left-side-down; radians) to a rotator. */
	inline FRotator GRot(float X, float Y, float Z) { return FRotator(FMath::RadiansToDegrees(X), -FMath::RadiansToDegrees(Y), -FMath::RadiansToDegrees(Z)); }

	inline const FGunPose& Pose(int32 Id)
	{
		static const FRotator Tilt = GRot(0.28f, 0.1f, -0.5f);
		static const FGunPose Poses[NumGuns] = {
			{ G(0.15f, -0.15f, -0.5f), 40, G(0, -0.28f, 0.06f), G(0, 0, 0.035f), Tilt, G(0.015f, 0.05f, -0.06f), GDir(1, 0.7f, 0.2f), 2.2f },
			{ G(0.17f, -0.16f, -0.45f), 30, G(-0.05f, 0.14f, 0.18f), G(0, 0, 0.05f), GRot(-0.2f, 0.25f, 0.35f), G(0, -0.06f, 0.06f), GDir(0.05f, -1, 0.15f), 1.4f },
			{ G(0.17f, -0.17f, -0.4f), 30, G(0, -0.3f, 0.04f), G(0, 0, 0.07f), Tilt, G(0.035f, 0.04f, 0.12f), GDir(1, 0.5f, 0.3f), 3.0f },
			{ G(0.19f, -0.19f, -0.52f), 42, G(0, -0.3f, -0.06f), G(0, 0, 0.08f), Tilt, G(0.035f, 0.06f, -0.1f), GDir(1, 0.55f, 0.25f), 3.2f },
			{ G(0.19f, -0.19f, -0.5f), 42, G(0, -0.28f, -0.04f), G(0, 0, 0.07f), Tilt, G(0.03f, 0.05f, -0.08f), GDir(1, 0.5f, 0.25f), 2.6f },
			{ G(0.19f, -0.2f, -0.5f), 30, G(0, -0.34f, 0), G(0, 0, 0.08f), Tilt, G(0.04f, 0.06f, -0.12f), GDir(1, 0.45f, 0.2f), 2.6f },
			{ G(0.19f, -0.2f, -0.5f), 38, FVector::ZeroVector, G(0, 0, 0.085f), GRot(0.35f, 0.15f, -0.7f), G(0.04f, 0.05f, -0.1f), GDir(1, 0.6f, 0.1f), 2.2f },
			{ G(0.19f, -0.2f, -0.55f), 7, G(0, -0.25f, 0), G(0, 0, 0.09f), Tilt, G(0.03f, 0.07f, -0.05f), GDir(0.8f, 0.9f, 0.3f), 1.4f },
			{ G(0.19f, -0.2f, -0.55f), 7, G(0, -0.3f, -0.03f), G(0, 0, 0.09f), Tilt, G(0.035f, 0.06f, -0.08f), GDir(1, 0.6f, 0.25f), 2.8f },
		};
		return Poses[Id];
	}

	/** What one player holds: rounds in each gun, reserve by calibre, and the timers. Pure logic. */
	struct FWeaponState
	{
		int32 Current = DefaultGun;
		int32 Rounds[NumGuns];
		int32 Reserve[8];
		int32 ModeAt[NumGuns];
		float Cooldown = 0, ReloadLeft = 0, DrawLeft = 0.35f, DrawTotal = 0.35f, SinceShot = 99;
		bool bReloadEmpty = false;
		int32 BurstLeft = 0;
		// W004: the owner's Shooting reload-time multiplier (skills x traits), snapshotted by Reload() at reload start.
		float ReloadTimeMultiplier = 1.f;
		float EffectiveReloadSeconds() const { return FMath::Max(0.05f, Def().Reload * FMath::Max(ReloadTimeMultiplier, 0.05f)); }

		FWeaponState()
		{
			for (int32 i = 0; i < NumGuns; ++i) { Rounds[i] = Defs[i].Mag; ModeAt[i] = 0; }
			for (int32 i = 0; i < 8; ++i) { Reserve[i] = Ammo[i].Start; }
		}
		const FGunDef& Def() const { return Defs[Current]; }
		EMode Mode() const { return Def().Modes[ModeAt[Current]]; }
		int32 InGun() const { return Rounds[Current]; }
		int32 InReserve() const { return Reserve[Def().Ammo]; }
		bool IsReloading() const { return ReloadLeft > 0; }
		float ReloadProgress() const { return IsReloading() ? FMath::Clamp(1.f - ReloadLeft / EffectiveReloadSeconds(), 0.f, 1.f) : 1.f; }
		bool Pulls(bool bHeld, bool bClicked) const { return BurstLeft > 0 || (bHeld && (bClicked || Mode() == EMode::Auto)); }

		bool CycleMode()
		{
			if (Def().ModeCount < 2) { return false; }
			ModeAt[Current] = (ModeAt[Current] + 1) % Def().ModeCount;
			BurstLeft = 0;
			return true;
		}
		int32 Take(int32 Want)
		{
			int32& Have = Reserve[Def().Ammo];
			const int32 Got = FMath::Min(Want, Have);
			Have -= Got;
			return Got;
		}
		void Step(float Dt)
		{
			Cooldown = FMath::Max(0.f, Cooldown - Dt);
			DrawLeft = FMath::Max(0.f, DrawLeft - Dt);
			SinceShot += Dt;
			if (BurstLeft > 0 && SinceShot > Def().Interval + BurstStale) { BurstLeft = 0; }
			if (ReloadLeft <= 0) { return; }
			ReloadLeft -= Dt;
			if (ReloadLeft > 0) { return; }
			if (Def().bShells)
			{
				Rounds[Current] = FMath::Min(Rounds[Current] + Take(1), Def().Mag);
				ReloadLeft = (InGun() < Def().Mag && InReserve() > 0) ? ReloadLeft + EffectiveReloadSeconds() : 0.f;
			}
			else
			{
				Rounds[Current] += Take(Def().Mag - Rounds[Current]);
				ReloadLeft = 0;
			}
		}
		bool TryFire()
		{
			if (DrawLeft > 0 || Cooldown > 0 || InGun() <= 0) { return false; }
			if (IsReloading())
			{
				if (!Def().bShells) { return false; }
				ReloadLeft = 0; // a shotgun can stop loading and shoot what it has
			}
			--Rounds[Current];
			// The cooldown is counted from when the shot was due, so a slow frame does not slow the gun.
			Cooldown = Def().Interval;
			SinceShot = 0;
			if (Mode() == EMode::Burst)
			{
				BurstLeft = (BurstLeft > 0 ? BurstLeft : BurstRounds) - 1;
				if (InGun() == 0) { BurstLeft = 0; }
				if (BurstLeft == 0) { Cooldown = Def().Interval + BurstPause; }
			}
			return true;
		}
		bool StartReload()
		{
			if (IsReloading() || DrawLeft > 0 || InGun() >= Def().Mag || InReserve() <= 0) { return false; }
			ReloadLeft = EffectiveReloadSeconds();
			bReloadEmpty = InGun() == 0;
			BurstLeft = 0;
			return true;
		}
		bool SwitchTo(int32 Id)
		{
			if (Id < 0 || Id >= NumGuns || Id == Current) { return false; }
			Current = Id;
			BurstLeft = 0;
			ReloadLeft = 0;
			Cooldown = 0;
			SinceShot = 99;
			DrawTotal = DrawLeft = Defs[Id].Draw;
			return true;
		}
	};
}
