#include "PluginJoins/NightJoin.h"

#include "Data/MADataRegistry.h"
#include "Combat/MABallisticsSubsystem.h"
#include "Data/MAWeaponData.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GunSoundSubsystem.h"
#include "MALightingRig.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "NightGunsDataBridge.h"
#include "Zombies/AI/MAAcousticSubsystem.h"
#include "Combat/MAExplosionHelper.h"

DEFINE_LOG_CATEGORY_STATIC(LogNightJoin, Log, All);

// P062: the acoustic kind of one NightGuns shot, by the gun's id (assets/guns: p19 p90 type95 ak47 asval usas12
// spas12 t5000 dragunov). A suppressed shot is quiet whatever the gun (20 m, against 90..145 m unsuppressed).
static EMAAcousticKind AcousticKindForGun(FName GunId, bool bSuppressed)
{
	if (bSuppressed) return EMAAcousticKind::GunSuppressed;
	if (GunId == TEXT("t5000") || GunId == TEXT("dragunov")) return EMAAcousticKind::GunSniper;
	if (GunId == TEXT("usas12") || GunId == TEXT("spas12")) return EMAAcousticKind::GunShotgun;
	if (GunId == TEXT("p19")) return EMAAcousticKind::GunPistol;
	return EMAAcousticKind::GunAssaultRifle; // p90, type95, ak47 and anything else
}

bool UNightJoin::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() &&
		(World->GetName().Contains(TEXT("Street")) || World->GetName().EndsWith(TEXT("RuntimeCity")));
}

void UNightJoin::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	// The weapon DataAssets' numbers go into NightGuns' tables. This runs before UNightGunsSubsystem::Tick creates the
	// guns' components and states, so every gun starts with its DataAsset's stats.
	int32 Synced = 0;
	const TArray<const UMAWeaponData*> Weapons = MAData::GetAllWeapons();
	for (const UMAWeaponData* Weapon : Weapons)
	{
		if (!Weapon)
		{
			continue;
		}
		NightGuns::FNightGunDataOverride Override;
		Override.DisplayName = Weapon->DisplayName.ToString();
		Override.Interval = Weapon->FireRateRpm > 0.f ? (60.f / Weapon->FireRateRpm) : 0.1f;
		Override.Mag = Weapon->MagazineSize;
		Override.Reload = Weapon->ReloadSeconds;
		Override.bShells = Weapon->bReloadSingleShell;
		Override.Cycle = static_cast<uint8>(Weapon->CycleType);
		Override.Pellets = Weapon->Pellets;
		Override.PelletSpread = Weapon->PelletSpread;
		Override.Spread = Weapon->HipSpread;
		Override.AdsSpread = Weapon->AdsSpread;
		Override.Recoil = Weapon->RecoilPitch;
		Override.RecoilSide = Weapon->RecoilSide;
		Override.AdsFov = Weapon->AdsFov;
		Override.bScoped = Weapon->bScoped;
		Override.bCarryHigh = Weapon->bCarryHigh;
		Override.Range = Weapon->RangeMeters;
		Override.Push = Weapon->ImpulsePush;
		Override.Draw = Weapon->DrawSeconds;
		Override.AdsRaise = Weapon->AdsRaiseSeconds;
		Override.AdsLower = Weapon->AdsLowerSeconds;
		Override.Flash = static_cast<uint8>(Weapon->FlashType);
		Override.Casing = static_cast<uint8>(Weapon->CasingType);
		for (EMAWeaponFireMode Mode : Weapon->FireModes)
		{
			Override.Modes.Add(static_cast<uint8>(Mode));
		}
		Override.AmmoCalibreIndex = Weapon->AmmoCalibreIndex;
		const FName Id = Weapon->WeaponId.IsNone() ? Weapon->GetFName() : Weapon->WeaponId;
		if (NightGuns::ApplyWeaponDataOverride(Id, Override))
		{
			++Synced;
		}
	}
	UE_LOG(LogNightJoin, Display, TEXT("NIGHT weapons synced from DataAssets: %d"), Synced);
	if (UNightGunEvents* Events = World.GetSubsystem<UNightGunEvents>())
	{
		Events->OnGunEvent.AddDynamic(this, &UNightJoin::Heard);
	}
	if (UGunSoundSubsystem* Sounds = World.GetSubsystem<UGunSoundSubsystem>())
	{
		Sounds->OnGunSound.AddLambda([this](UAudioComponent*, FName, const FVector&) { if (++Played <= 6) { UE_LOG(LogNightJoin, Display, TEXT("NIGHT sound %d started"), Played); } });
	}
	// P062: an explosion reaches zombie hearing (180 m) from the helper's cue alone. The helper file is not this
	// worker's to edit; its OnCue fires once per detonation on every machine, so the authority-side guard here
	// (never a pure client, where no zombie hearing runs) keeps it to one event.
	if (UMAExplosionHelper* Explosions = World.GetSubsystem<UMAExplosionHelper>())
	{
		Explosions->OnCue.AddLambda([this](const FVector& Origin, float /*Radius*/)
		{
			UWorld* CueWorld = GetWorld();
			if (CueWorld && CueWorld->GetNetMode() != NM_Client)
			{
				const UMAAcousticSubsystem* Bus = CueWorld->GetSubsystem<UMAAcousticSubsystem>();
				UMAAcousticSubsystem::Emit(this, EMAAcousticKind::Explosion, Origin, nullptr, Bus && Bus->IsIndoor(Origin), 1.f);
			}
		});
	}
	// RuntimeCity controls its own time of day. Only the old Street demo starts at night.
	if (!World.GetName().Contains(TEXT("Street")))
	{
		return;
	}
	FString Wanted;
	for (TActorIterator<AMALightingRig> Rig(&World); Rig; ++Rig)
	{
		if (!FParse::Value(FCommandLine::Get(), TEXT("MATime="), Wanted))
		{
			Rig->SetTime(EMATime::Night, 0.f);
		}
		UE_LOG(LogNightJoin, Display, TEXT("NIGHT start: %d lamps, %d lit windows"), Rig->CountLamps(), Rig->CountLitWindows());
	}
}

void UNightJoin::Heard(const FNightGunEvent& Event)
{
	// In ENightGunEvent's order; the gun sounds' own names for them.
	static const TCHAR* Types[] = { TEXT("shot"), TEXT("dry"), TEXT("reload_start"), TEXT("reload_end"),
		TEXT("handling"), TEXT("impact"), TEXT("casing"), TEXT("casing_land"), TEXT("mag_land") };
	// P026: a pellet that hit goes on to the ballistics (surface cue, pushes, penetration, ricochet); it is not a sound event
	// for the table below the way a shot is, but the gun sounds still hear it.
	if (Event.Type == ENightGunEvent::Impact)
	{
		if (UMABallisticsSubsystem* Ballistics = UMABallisticsSubsystem::Get(GetWorld()))
		{
			Ballistics->HandleGunImpact(Event);
		}
	}
	// P062: one acoustic event per trigger round (Shot is already per round, not per pellet; Impact never emits),
	// on the authority side only, so a shot is heard by zombies exactly once. No other live code emits gunshots
	// (the only other Emit of a gun kind is the anger processor's scripted test burst), so this cannot double-emit.
	if (Event.Type == ENightGunEvent::Shot)
	{
		if (UWorld* GunWorld = GetWorld(); GunWorld && GunWorld->GetNetMode() != NM_Client)
		{
			const FVector Muzzle = Event.Transform.GetLocation();
			const UMAAcousticSubsystem* Bus = GunWorld->GetSubsystem<UMAAcousticSubsystem>();
			UMAAcousticSubsystem::Emit(this, AcousticKindForGun(Event.GunId, Event.bSuppressed), Muzzle,
				Event.Shooter.Get(), Bus && Bus->IsIndoor(Muzzle), 1.f);
		}
	}
	UGunSoundSubsystem* Sounds = GetWorld()->GetSubsystem<UGunSoundSubsystem>();
	const int32 Type = static_cast<int32>(Event.Type);
	if (!Sounds || Type < 0 || Type >= UE_ARRAY_COUNT(Types))
	{
		return;
	}
	AActor* Shooter = Event.Shooter.Get();
	if (!Shooter)
	{
		for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
		{
			if (const APlayerController* Player = It->Get(); Player && Player->IsLocalController())
			{
				Shooter = Player->GetPawn();
				break;
			}
		}
	}
	const FName Detail = Event.Type == ENightGunEvent::Shot && Event.bSuppressed ? FName(TEXT("suppressed")) : Event.Detail;
	if (++Told <= 6) { UE_LOG(LogNightJoin, Display, TEXT("NIGHT gun event %d: %s"), Told, Types[Type]); }
	Sounds->GunEvent(Types[Type], Event.GunId, Event.Transform, Detail, Shooter);
}

void UNightJoin::Deinitialize()
{
	UE_LOG(LogNightJoin, Display, TEXT("NIGHT sounds: %d gun events told to the sounds, %d sounds started"), Told, Played);
	Super::Deinitialize();
}
