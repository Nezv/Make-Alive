#include "NightJoin.h"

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

DEFINE_LOG_CATEGORY_STATIC(LogNightJoin, Log, All);

bool UNightJoin::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && World->GetName().Contains(TEXT("Street"));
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
	// Night, at once, unless the command line names a time (-MATime=noon|sunrise|night).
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
