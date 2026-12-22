#include "Dev/DevSpace.h"

#include "AbilitySystemComponent.h"
#include "City/Interactables/ClimbRoute.h"
#include "Algo/Sort.h" // P272
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h" // P272: was Components/..., which does not exist
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LightComponent.h"
#include "Survivor/Creation/Dice.h"
#include "Engine/DirectionalLight.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "MALightingRig.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "MassEntityManager.h"
#include "MassEntityUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "NightGunsComponent.h"
#include "NightRain.h"
#include "Game/Options.h"
#include "Game/MAWorldKind.h"
#include "UObject/UObjectIterator.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Body/MAZombiePoolSubsystem.h"
#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"

DEFINE_LOG_CATEGORY_STATIC(LogDevSpace, Log, All);

namespace
{
	/** MA.Dev.Show 1 (default): the Dev page is in the options while this is on. A console variable, so
	 *  `MA.Dev.Show 0` in the console or in -ExecCmds hides it again without a rebuild. */
	TAutoConsoleVariable<int32> CVarDevShow(TEXT("MA.Dev.Show"), 1,
		TEXT("1: the Options Dev page (P240) is shown; 0: hidden."), ECVF_Default);

	/** The options of World's game instance. Null without one (the editor's own world). */
	UMAOptionsSubsystem* OptionsOf(const UWorld* World)
	{
		const UGameInstance* Game = World ? World->GetGameInstance() : nullptr;
		return Game ? Game->GetSubsystem<UMAOptionsSubsystem>() : nullptr;
	}

	/** -MATime= / -MARain= given at launch: an explicit launch asks for that look, so a saved dev
	 *  time or rain does not take it over at a start (the page and MA.Dev.* still change it live). */
	bool LaunchGiven(const TCHAR* Name)
	{
		FString Ignored;
		return FParse::Value(FCommandLine::Get(), Name, Ignored);
	}
	bool LaunchTimeGiven() { static const bool bGiven = LaunchGiven(TEXT("MATime=")); return bGiven; }
	bool LaunchRainGiven() { static const bool bGiven = LaunchGiven(TEXT("MARain=")); return bGiven; }

	/** The hour's part of the rig's day. The rig knows noon, sunrise and night only, so the evening
	 *  (dusk) takes the sunrise preset: a low warm sun, which is what dusk wants. */
	EMATime SegmentForHour(float Hour)
	{
		if (Hour >= 8.5f && Hour < 17.f)
		{
			return EMATime::Noon;
		}
		if ((Hour >= 4.5f && Hour < 8.5f) || (Hour >= 17.f && Hour < 20.5f))
		{
			return EMATime::Sunrise;
		}
		return EMATime::Night;
	}

	/** The hour the slider shows for a rig time of day when no hour was ever chosen. */
	float PresetHourFor(EMATime Time)
	{
		return Time == EMATime::Noon ? 12.f : Time == EMATime::Sunrise ? 7.5f : 0.f;
	}

	/** The sun's lux of a rig preset (MALightingRig::Preset), to scale the rig's own sun by the hour's curve. */
	float PresetLuxFor(EMATime Time)
	{
		return Time == EMATime::Noon ? 6.f : Time == EMATime::Sunrise ? 3.2f : 0.f;
	}

	/** Seconds 0 switches at once, otherwise the rig blends. Nothing when the rig is already on the hour's part. */
	void ApplyTimeSegmentToRig(AMALightingRig* Rig, float Hour, float BlendSeconds)
	{
		if (Rig && Rig->GetTime() != SegmentForHour(Hour))
		{
			Rig->SetTime(SegmentForHour(Hour), BlendSeconds);
		}
	}

	void ApplyTimeSegment(UWorld* World, float Hour, float BlendSeconds)
	{
		for (TActorIterator<AMALightingRig> Rig(World); Rig; ++Rig)
		{
			ApplyTimeSegmentToRig(*Rig, Hour, BlendSeconds);
		}
	}

	/** The dev sun's place for an hour: up from 6 to 12 (46 degrees, the rig's noon) and down to 18, under the
	 *  horizon at night. The azimuth runs east to west through the rig's noon azimuth. */
	float SunElevationForHour(float Hour)
	{
		return Hour >= 6.f && Hour <= 18.f ? 46.f * FMath::Sin(PI * (Hour - 6.f) / 12.f) : -25.f;
	}
	float SunAzimuthForHour(float Hour)
	{
		if (Hour < 6.f || Hour > 18.f)
		{
			return 285.f; // the rig's night azimuth; the sun is down then anyway
		}
		return Hour < 12.f ? FMath::Lerp(82.f, 215.f, (Hour - 6.f) / 6.f) : FMath::Lerp(215.f, 348.f, (Hour - 12.f) / 6.f);
	}
	/** The sun's lux of the hour itself, peaking at the rig's noon lux: continuous across the presets' steps. */
	float HourLuxFor(float Hour)
	{
		if (Hour < 6.f || Hour > 18.f)
		{
			return 0.f;
		}
		return 6.f * FMath::Pow(FMath::Max(0.f, FMath::Sin(PI * (Hour - 6.f) / 12.f)), 0.8f);
	}

	/** Toward the sun, from an elevation and azimuth (the lighting rig's own convention). */
	FVector TowardSky(float Elevation, float Azimuth)
	{
		const float El = FMath::DegreesToRadians(Elevation), Az = FMath::DegreesToRadians(Azimuth);
		return FVector(FMath::Sin(Az) * FMath::Cos(El), -FMath::Cos(Az) * FMath::Cos(El), FMath::Sin(El));
	}

	void Store(UMAOptionsSubsystem* Options, const TCHAR* Key, int32 Value, bool bSave)
	{
		if (bSave)
		{
			Options->Keep(Key, Value);
		}
		else
		{
			Options->Stage(Key, Value); // a slider drag: held in memory, written when the drag ends
		}
	}

	bool IsNumberWord(const FString& Word)
	{
		return Word.Len() > 0 && (FChar::IsDigit(Word[0]) || Word[0] == TEXT('-') || Word[0] == TEXT('.'));
	}

	/** The world's dev helper, made if it is not there. One per world: it tick-owns the overrides.
	 *  The last one made is remembered: a slider drag asks on every mouse move, in the same world. */
	ADevSpaceActor* EnsureHelper(UWorld* World)
	{
		if (!World || !World->IsGameWorld())
		{
			return nullptr;
		}
		static TWeakObjectPtr<ADevSpaceActor> Last;
		if (ADevSpaceActor* Living = Last.Get(); Living && Living->GetWorld() == World)
		{
			return Living;
		}
		for (TActorIterator<ADevSpaceActor> It(World); It; ++It)
		{
			Last = *It;
			return *It;
		}
		Last = World->SpawnActor<ADevSpaceActor>();
		return Last.Get();
	}

	// ---- P274: the gameplay cheats and their enforcement (ADevSpaceActor::Apply drives these every tick) ----

	void SetCVarIntValue(const TCHAR* Name, int32 Value)
	{
		if (IConsoleVariable* Found = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			Found->Set(*FString::FromInt(Value), ECVF_SetByCode);
		}
	}

	int32 GetCVarIntValue(const TCHAR* Name, int32 Fallback)
	{
		const IConsoleVariable* Found = IConsoleManager::Get().FindConsoleVariable(Name);
		return Found ? static_cast<int32>(Found->GetFloat()) : Fallback;
	}

	APawn* LocalPawn(const UWorld* World)
	{
		APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
		return Player ? Player->GetPawn() : nullptr;
	}

	ASurvivorCharacter* LocalSurvivor(const UWorld* World)
	{
		return Cast<ASurvivorCharacter>(LocalPawn(World));
	}

	/** God mode (P274): the damage hooks (ApplyWound and friends) live in the attribute set and the zombie
	 *  combat code, outside this task's files, so god mode holds the survivor at full health instead: trauma
	 *  cleared, bleeding stopped, Health back to the effective ceiling the moment a hit lands. */
	void ApplyGodMode(UWorld* World)
	{
		ASurvivorCharacter* Survivor = LocalSurvivor(World);
		UMASurvivorAttributeSet* Attr = Survivor ? Survivor->GetAttributes() : nullptr;
		UAbilitySystemComponent* Asc = Survivor ? Survivor->GetAbilitySystemComponent() : nullptr;
		if (!Attr || !Asc)
		{
			return;
		}
		if (Attr->GetTrauma() > 0.01f)
		{
			Asc->SetNumericAttributeBase(UMASurvivorAttributeSet::GetTraumaAttribute(), 0.f);
		}
		if (Attr->GetInfection() > 0.01f)
		{
			Asc->SetNumericAttributeBase(UMASurvivorAttributeSet::GetInfectionAttribute(), 0.f); // no fever while god is on
		}
		if (Attr->IsBleeding())
		{
			Attr->SetBleeding(false);
		}
		const float Max = Attr->GetEffectiveMaxHealth();
		if (Attr->GetHealth() < Max - 0.01f)
		{
			Asc->SetNumericAttributeBase(UMASurvivorAttributeSet::GetHealthAttribute(), Max);
		}
	}

	/** Fly now (P274): the local character flies, or walks again. No-clip while flying (capsule collision
	 *  off, so walls do not stop the dev camera); walking again puts it back. The tick re-applies the flying
	 *  half, so a possession switch or the climbing code putting the pawn back to Falling does not lose it. */
	void ApplyFlyMode(UWorld* World, bool bOn)
	{
		ACharacter* Char = Cast<ACharacter>(LocalPawn(World));
		UCharacterMovementComponent* Movement = Char ? Char->GetCharacterMovement() : nullptr;
		if (Movement && Movement->MovementMode != (bOn ? MOVE_Flying : MOVE_Walking))
		{
			Movement->SetMovementMode(bOn ? MOVE_Flying : MOVE_Walking);
		}
		if (UCapsuleComponent* Capsule = Char ? Char->GetCapsuleComponent() : nullptr)
		{
			const ECollisionEnabled::Type Want = bOn ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics;
			if (Capsule->GetCollisionEnabled() != Want)
			{
				Capsule->SetCollisionEnabled(Want);
			}
		}
	}

	/** Infinite ammo (P274): NightGuns has no infinite-ammo switch, but Refill() is public - while the cheat
	 *  is on the helper refills the local pawn's guns (every mag full, every reserve back to its start). */
	void ApplyInfiniteAmmo(UWorld* World)
	{
		ASurvivorCharacter* Survivor = LocalSurvivor(World);
		if (UNightGunsComponent* Guns = Survivor ? Survivor->FindComponentByClass<UNightGunsComponent>() : nullptr)
		{
			Guns->Refill();
		}
	}

	/** Freeze (P274): every spawned zombie actor stops - no tick, no time, movement stopped. Actors spawned
	 *  while frozen are caught on the next sweep. The Mass entities still move underneath (their processors
	 *  are outside this task's files), so a frozen Medium zombie can still be carried by its entity. */
	void ApplyFreeze(UWorld* World)
	{
		for (TActorIterator<AMAZombieCharacter> Zombie(World); Zombie; ++Zombie)
		{
			if (Zombie->CustomTimeDilation != 0.f)
			{
				Zombie->CustomTimeDilation = 0.f;
			}
			if (Zombie->IsActorTickEnabled())
			{
				Zombie->SetActorTickEnabled(false);
			}
			if (UCharacterMovementComponent* Movement = Zombie->GetCharacterMovement())
			{
				Movement->StopMovementImmediately();
			}
		}
	}

	void ApplyUnfreeze(UWorld* World)
	{
		for (TActorIterator<AMAZombieCharacter> Zombie(World); Zombie; ++Zombie)
		{
			Zombie->CustomTimeDilation = 1.f;
			Zombie->SetActorTickEnabled(true);
		}
	}

	/** Despawn now (P274, zombies off): activated pooled zombie actors go back to the pool, the way the
	 *  representation processor releases them (ReturnToPool, then the pool parks the actor hidden).
	 *  FLASH-05: actors the representation processor links to a Mass entity go through its DemoteEntity first, which
	 *  reads the live state (position, health, wounds, anger) back into the entity and drops the link; only the
	 *  actors left (no entity) are parked directly. Parking a linked actor would let the next representation pass
	 *  sync the park transform and the reset masks into the entity and strand it. */
	int32 DespawnZombiesNow(UWorld* World)
	{
		int32 Count = 0;
		if (FMassEntityManager* Manager = UE::Mass::Utils::GetEntityManager(World))
		{
			for (TObjectIterator<UMAZombieRepresentationProcessor> Rep; Rep; ++Rep)
			{
				if (!Rep->HasAnyFlags(RF_ClassDefaultObject) && Rep->GetWorld() == World)
				{
					Count += Rep->DemoteAllActors(*Manager);
				}
			}
		}
		TArray<AMAZombieCharacter*> Live;
		for (TActorIterator<AMAZombieCharacter> Zombie(World); Zombie; ++Zombie)
		{
			if (Zombie->IsActivated())
			{
				Live.Add(*Zombie); // collected first: releasing parks the actor while we walk
			}
		}
		UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(World);
		for (AMAZombieCharacter* Zombie : Live)
		{
			Zombie->ReturnToPool();
			if (Pool && Pool->ReleaseZombie(Zombie))
			{
				++Count;
			}
		}
		return Count;
	}

	// The cap and pool size zombies-off found, so turning it off puts them back (defaults: Modes.cpp's pool 56,
	// the horde director's cap 20).
	int32 GPrevZombieCap = 20;
	int32 GPrevZombiePool = 56;
	bool bHasPrevZombieValues = false;

	bool ToggleArg(const TArray<FString>& Args, int32 Index, bool bCurrent)
	{
		return Args.Num() > Index ? FCString::Atoi(*Args[Index]) != 0 : !bCurrent;
	}

	FAutoConsoleCommandWithWorldAndArgs DevTimeCommand(TEXT("MA.Dev.Time"), TEXT("MA.Dev.Time <0..24|noon|dusk|night|off>: Dev page time of day (P240)"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			UMAOptionsSubsystem* Options = OptionsOf(World);
			if (!Options || Args.Num() < 1)
			{
				UE_LOG(LogDevSpace, Warning, TEXT("MA.Dev.Time needs an hour 0..24 or noon|dusk|night|off"));
				return;
			}
			const FString& Word = Args[0];
			if (Word.Equals(TEXT("off"), ESearchCase::IgnoreCase))
			{
				MADevSpace::ClearTimeHour(Options);
				UE_LOG(LogDevSpace, Display, TEXT("DEV time off: the shipped time of day is in charge again"));
				return;
			}
			float Hour = 0.f;
			if (Word.Equals(TEXT("noon"), ESearchCase::IgnoreCase) || Word.Equals(TEXT("day"), ESearchCase::IgnoreCase))
			{
				Hour = 12.f;
			}
			else if (Word.Equals(TEXT("dusk"), ESearchCase::IgnoreCase) || Word.Equals(TEXT("sunrise"), ESearchCase::IgnoreCase))
			{
				Hour = Word.Equals(TEXT("dusk"), ESearchCase::IgnoreCase) ? 17.5f : 7.5f;
			}
			else if (Word.Equals(TEXT("night"), ESearchCase::IgnoreCase))
			{
				Hour = 0.f;
			}
			else if (IsNumberWord(Word))
			{
				Hour = FCString::Atof(*Word);
			}
			else
			{
				UE_LOG(LogDevSpace, Warning, TEXT("MA.Dev.Time needs an hour 0..24 or noon|dusk|night|off, not %s"), *Word);
				return;
			}
			MADevSpace::SetTimeHour(Options, Hour, World, true);
			UE_LOG(LogDevSpace, Display, TEXT("DEV time %.1f h"), FMath::Clamp(Hour, 0.f, 24.f));
		}));

	FAutoConsoleCommandWithWorldAndArgs DevRainCommand(TEXT("MA.Dev.Rain"), TEXT("MA.Dev.Rain <0..1>: Dev page rain (P240)"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			UMAOptionsSubsystem* Options = OptionsOf(World);
			if (!Options || Args.Num() < 1 || !IsNumberWord(Args[0]))
			{
				UE_LOG(LogDevSpace, Warning, TEXT("MA.Dev.Rain needs a number 0..1"));
				return;
			}
			const float Amount = FMath::Clamp(FCString::Atof(*Args[0]), 0.f, 1.f);
			MADevSpace::SetRain(Options, Amount, World, true);
			UE_LOG(LogDevSpace, Display, TEXT("DEV rain %.2f"), Amount);
		}));

	FAutoConsoleCommandWithWorldAndArgs DevFogCommand(TEXT("MA.Dev.FogDensity"), TEXT("MA.Dev.FogDensity <0..3>: Dev page fog density multiplier (P240)"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			UMAOptionsSubsystem* Options = OptionsOf(World);
			if (!Options || Args.Num() < 1 || !IsNumberWord(Args[0]))
			{
				UE_LOG(LogDevSpace, Warning, TEXT("MA.Dev.FogDensity needs a number 0..3"));
				return;
			}
			const float Multiplier = FMath::Clamp(FCString::Atof(*Args[0]), 0.f, 3.f);
			MADevSpace::SetFogMultiplier(Options, Multiplier, World, true);
			UE_LOG(LogDevSpace, Display, TEXT("DEV fog density x%.1f"), Multiplier);
		}));

	FAutoConsoleCommandWithWorldAndArgs DevSunCommand(TEXT("MA.Dev.SunIntensity"), TEXT("MA.Dev.SunIntensity <0..4>: Dev page sun/key-light intensity multiplier (P240)"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			UMAOptionsSubsystem* Options = OptionsOf(World);
			if (!Options || Args.Num() < 1 || !IsNumberWord(Args[0]))
			{
				UE_LOG(LogDevSpace, Warning, TEXT("MA.Dev.SunIntensity needs a number 0..4"));
				return;
			}
			const float Multiplier = FMath::Clamp(FCString::Atof(*Args[0]), 0.f, 4.f);
			MADevSpace::SetSunMultiplier(Options, Multiplier, World, true);
			UE_LOG(LogDevSpace, Display, TEXT("DEV sun intensity x%.1f"), Multiplier);
		}));

	FAutoConsoleCommandWithWorldAndArgs DevNeutralCommand(TEXT("MA.Dev.NeutralLight"), TEXT("MA.Dev.NeutralLight <0|1>: neutral white daylight on the new-game screen (P240); no argument toggles"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			UMAOptionsSubsystem* Options = OptionsOf(World);
			if (!Options)
			{
				return;
			}
			const bool bOn = Args.Num() > 0 ? FCString::Atoi(*Args[0]) != 0 : !Options->DevNeutralLight();
			MADevSpace::SetNeutralLight(Options, bOn, World, true);
			UE_LOG(LogDevSpace, Display, TEXT("DEV neutral light on the new-game screen: %s"), bOn ? TEXT("on") : TEXT("off"));
		}));

	// P274: one MA.Dev.* command per Dev page cheat. No argument toggles the on/off ones. All of them are
	// session only: the switches live in the options subsystem's memory, never in options.txt.

	FAutoConsoleCommandWithWorldAndArgs DevGodCommand(TEXT("MA.Dev.GodMode"), TEXT("MA.Dev.GodMode <0|1>: local survivor takes no damage (P274); no argument toggles"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UMAOptionsSubsystem* Options = OptionsOf(World))
			{
				const bool bOn = ToggleArg(Args, 0, Options->DevGodMode());
				MADevSpace::SetGodMode(Options, bOn, World);
				UE_LOG(LogDevSpace, Display, TEXT("DEV god mode: %s"), bOn ? TEXT("on") : TEXT("off"));
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs DevZombiesOffCommand(TEXT("MA.Dev.ZombiesOff"), TEXT("MA.Dev.ZombiesOff <0|1>: no zombies (pool and active cap 0, despawned now; P274); no argument toggles"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UMAOptionsSubsystem* Options = OptionsOf(World))
			{
				const bool bOn = ToggleArg(Args, 0, Options->DevZombiesOff());
				MADevSpace::SetZombiesOff(Options, bOn, World);
				UE_LOG(LogDevSpace, Display, TEXT("DEV zombies off: %s"), bOn ? TEXT("on") : TEXT("off"));
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs DevFreezeCommand(TEXT("MA.Dev.FreezeZombies"), TEXT("MA.Dev.FreezeZombies <0|1>: spawned zombie actors stop (P274); no argument toggles"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UMAOptionsSubsystem* Options = OptionsOf(World))
			{
				const bool bOn = ToggleArg(Args, 0, Options->DevFreezeZombies());
				MADevSpace::SetFreezeZombies(Options, bOn, World);
				UE_LOG(LogDevSpace, Display, TEXT("DEV freeze zombies: %s"), bOn ? TEXT("on") : TEXT("off"));
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs DevFlyCommand(TEXT("MA.Dev.Fly"), TEXT("MA.Dev.Fly <0|1>: the local pawn flies (P274); no argument toggles"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UMAOptionsSubsystem* Options = OptionsOf(World))
			{
				const bool bOn = ToggleArg(Args, 0, Options->DevFly());
				MADevSpace::SetFly(Options, bOn, World);
				UE_LOG(LogDevSpace, Display, TEXT("DEV fly: %s"), bOn ? TEXT("on") : TEXT("off"));
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs DevAmmoCommand(TEXT("MA.Dev.InfiniteAmmo"), TEXT("MA.Dev.InfiniteAmmo <0|1>: the local pawn's guns never run dry (P274); no argument toggles"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UMAOptionsSubsystem* Options = OptionsOf(World))
			{
				const bool bOn = ToggleArg(Args, 0, Options->DevInfiniteAmmo());
				MADevSpace::SetInfiniteAmmo(Options, bOn, World);
				UE_LOG(LogDevSpace, Display, TEXT("DEV infinite ammo: %s"), bOn ? TEXT("on") : TEXT("off"));
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs DevTimeScaleCommand(TEXT("MA.Dev.TimeScale"), TEXT("MA.Dev.TimeScale <0.25..2>: global time dilation (P274); 1 is as shipped"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UMAOptionsSubsystem* Options = OptionsOf(World))
			{
				if (Args.Num() < 1 || !IsNumberWord(Args[0]))
				{
					UE_LOG(LogDevSpace, Warning, TEXT("MA.Dev.TimeScale needs a number 0.25..2"));
					return;
				}
				const float Scale = FMath::Clamp(FCString::Atof(*Args[0]), 0.25f, 2.f);
				MADevSpace::SetTimeScale(Options, Scale, World);
				UE_LOG(LogDevSpace, Display, TEXT("DEV time scale x%.2f"), Scale);
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs DevTeleportCommand(TEXT("MA.Dev.Teleport"), TEXT("MA.Dev.Teleport <spawn|district_name|stair N>: move the local pawn there (P274); MA.Dev.TeleportList lists the spots"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (Args.Num() < 1)
			{
				UE_LOG(LogDevSpace, Warning, TEXT("MA.Dev.Teleport needs a spot: spawn, a district name, or stair N (MA.Dev.TeleportList)"));
				return;
			}
			FString Id = Args[0];
			if (Id.Equals(TEXT("stair"), ESearchCase::IgnoreCase) && Args.Num() > 1)
			{
				Id = FString::Printf(TEXT("stair:%d"), FCString::Atoi(*Args[1]) - 1); // stairs are numbered from 1 on the page
			}
			if (!MADevSpace::TeleportToSpot(World, Id))
			{
				UE_LOG(LogDevSpace, Warning, TEXT("MA.Dev.Teleport: no spot %s (MA.Dev.TeleportList) or no local pawn"), *Id);
			}
		}));

	FAutoConsoleCommandWithWorld DevTeleportListCommand(TEXT("MA.Dev.TeleportList"), TEXT("Lists the teleport spots (spawn, districts, stairs) for MA.Dev.Teleport (P274)"),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			for (const MADevSpace::FDevTeleportSpot& Spot : MADevSpace::TeleportSpots(World))
			{
				UE_LOG(LogDevSpace, Display, TEXT("  %-28s %s"), *Spot.Id, *Spot.Label);
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs DevDebugCommand(TEXT("MA.Dev.Debug"), TEXT("MA.Dev.Debug <CVarName> <0|1>: a debug overlay by its real name, e.g. MA.Dev.Debug MA.Zombie.HordeDebug 1 (P274); no value toggles"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (Args.Num() < 1)
			{
				UE_LOG(LogDevSpace, Warning, TEXT("MA.Dev.Debug needs a CVar name (MA.Companion.Debug, MA.NPC.Debug, MA.Zombie.HordeDebug, MA.Zombie.SightDebug, MA.Zombie.AngerDebug, MA.Acoustic.Debug)"));
				return;
			}
			const FString& Name = Args[0];
			const bool bOn = ToggleArg(Args, 1, MADevSpace::DebugOverlayOn(*Name));
			MADevSpace::SetDebugOverlay(*Name, bOn);
			UE_LOG(LogDevSpace, Display, TEXT("DEV %s: %s"), *Name, bOn ? TEXT("on") : TEXT("off"));
		}));

	FAutoConsoleCommandWithWorldAndArgs DevCitySeedCommand(TEXT("MA.Dev.CitySeed"), TEXT("MA.Dev.CitySeed <seed|0>: the city seed the next New Game rolls (P292, runtime city); 0 clears the typed seed"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UMAOptionsSubsystem* Options = OptionsOf(World))
			{
				const int32 Seed = Args.Num() > 0 ? FCString::Atoi(*Args[0]) : 0;
				MADevSpace::SetCitySeed(Options, Seed, true);
				UE_LOG(LogDevSpace, Display, TEXT("DEV city seed: %s"), Seed > 0 ? *FString::FromInt(Seed) : TEXT("off (New Game rolls its own)"));
			}
		}));
}

bool MADevSpace::ShowPage()
{
	return CVarDevShow.GetValueOnGameThread() != 0;
}

float MADevSpace::TimeHourForDisplay(const UMAOptionsSubsystem* Options, UWorld* World)
{
	if (Options)
	{
		const float Hour = Options->DevTimeHour();
		if (Hour >= 0.f)
		{
			return Hour;
		}
	}
	for (TActorIterator<AMALightingRig> Rig(World); Rig; ++Rig)
	{
		return PresetHourFor(Rig->GetTime());
	}
	return 0.f;
}

float MADevSpace::RainForDisplay(const UMAOptionsSubsystem* Options, UWorld* World)
{
	if (Options)
	{
		const float Rain = Options->DevRain();
		if (Rain >= 0.f)
		{
			return Rain;
		}
	}
	if (const ANightRain* Rain = ANightRain::Find(World))
	{
		return Rain->GetRain();
	}
	return 0.f;
}

void MADevSpace::SetTimeHour(UMAOptionsSubsystem* Options, float Hour, UWorld* World, bool bSave)
{
	if (!Options)
	{
		return;
	}
	const float Clamped = FMath::Clamp(Hour, 0.f, 24.f);
	Store(Options, TEXT("DevHour"), FMath::RoundToInt(Clamped * 10.f), bSave);
	if (World)
	{
		EnsureHelper(World);
		ApplyTimeSegment(World, Clamped, 0.8f); // a short blend when the drag crosses into another part of the day
	}
}

void MADevSpace::ClearTimeHour(UMAOptionsSubsystem* Options)
{
	if (Options)
	{
		Options->Forget(TEXT("DevHour"));
	}
}

void MADevSpace::SetRain(UMAOptionsSubsystem* Options, float Amount, UWorld* World, bool bSave)
{
	if (!Options)
	{
		return;
	}
	const float Clamped = FMath::Clamp(Amount, 0.f, 1.f);
	Store(Options, TEXT("DevRain"), FMath::RoundToInt(Clamped * 100.f), bSave);
	if (World)
	{
		EnsureHelper(World);
		if (ANightRain* Rain = ANightRain::Find(World))
		{
			Rain->SetRain(Clamped); // the weather join tells the ground water and the rig's rain amount
		}
	}
}

void MADevSpace::SetFogMultiplier(UMAOptionsSubsystem* Options, float Multiplier, UWorld* World, bool bSave)
{
	if (!Options)
	{
		return;
	}
	Store(Options, TEXT("DevFog"), FMath::RoundToInt(FMath::Clamp(Multiplier, 0.f, 3.f) * 10.f), bSave);
	if (World)
	{
		EnsureHelper(World); // the helper writes the multiplier over the rig's fog every frame
	}
}

void MADevSpace::SetSunMultiplier(UMAOptionsSubsystem* Options, float Multiplier, UWorld* World, bool bSave)
{
	if (!Options)
	{
		return;
	}
	Store(Options, TEXT("DevSun"), FMath::RoundToInt(FMath::Clamp(Multiplier, 0.f, 4.f) * 10.f), bSave);
	if (World)
	{
		EnsureHelper(World);
	}
}

void MADevSpace::SetNeutralLight(UMAOptionsSubsystem* Options, bool bOn, UWorld* World, bool bSave)
{
	if (!Options)
	{
		return;
	}
	Store(Options, TEXT("DevNeutral"), bOn ? 1 : 0, bSave);
	if (World)
	{
		EnsureHelper(World); // the helper whites (or restores) the stage's lights on its next tick
	}
}

void MADevSpace::SetGodMode(UMAOptionsSubsystem* Options, bool bOn, UWorld* World)
{
	if (Options)
	{
		Options->SetDevGodMode(bOn);
	}
	if (bOn && World)
	{
		ApplyGodMode(World);
	}
}

void MADevSpace::SetZombiesOff(UMAOptionsSubsystem* Options, bool bOn, UWorld* World)
{
	if (Options)
	{
		Options->SetDevZombiesOff(bOn);
	}
	if (bOn)
	{
		// MA.Zombie.PoolSize is read once at the street's warm-up (Modes.cpp), so 0 lands at the next start;
		// the active cap and the despawn land now.
		const int32 Cap = GetCVarIntValue(TEXT("MA.Zombie.ActiveCap"), 20);
		if (Cap != 0)
		{
			GPrevZombieCap = Cap;
		}
		const int32 Pool = GetCVarIntValue(TEXT("MA.Zombie.PoolSize"), 56);
		if (Pool != 0)
		{
			GPrevZombiePool = Pool;
		}
		bHasPrevZombieValues = true;
		SetCVarIntValue(TEXT("MA.Zombie.PoolSize"), 0);
		SetCVarIntValue(TEXT("MA.Zombie.ActiveCap"), 0);
		if (World)
		{
			const int32 Count = DespawnZombiesNow(World);
			UE_LOG(LogDevSpace, Display, TEXT("DEV zombies off: pool and active cap 0, %d zombie actor(s) returned to the pool"), Count);
		}
	}
	else
	{
		SetCVarIntValue(TEXT("MA.Zombie.ActiveCap"), bHasPrevZombieValues ? GPrevZombieCap : 20);
		SetCVarIntValue(TEXT("MA.Zombie.PoolSize"), bHasPrevZombieValues ? GPrevZombiePool : 56);
		bHasPrevZombieValues = false;
	}
}

void MADevSpace::SetFreezeZombies(UMAOptionsSubsystem* Options, bool bOn, UWorld* World)
{
	if (Options)
	{
		Options->SetDevFreezeZombies(bOn);
	}
	if (!World)
	{
		return;
	}
	if (bOn)
	{
		ApplyFreeze(World);
	}
	else
	{
		ApplyUnfreeze(World);
	}
}

void MADevSpace::SetFly(UMAOptionsSubsystem* Options, bool bOn, UWorld* World)
{
	if (Options)
	{
		Options->SetDevFly(bOn);
	}
	if (World)
	{
		ApplyFlyMode(World, bOn);
	}
}

void MADevSpace::SetInfiniteAmmo(UMAOptionsSubsystem* Options, bool bOn, UWorld* World)
{
	if (Options)
	{
		Options->SetDevInfiniteAmmo(bOn);
	}
	if (bOn && World)
	{
		ApplyInfiniteAmmo(World); // topped up now; the tick keeps it topped
	}
}

void MADevSpace::SetTimeScale(UMAOptionsSubsystem* Options, float Scale, UWorld* World)
{
	if (Options)
	{
		Options->SetDevTimeScale(Scale);
	}
	if (World)
	{
		UGameplayStatics::SetGlobalTimeDilation(World, FMath::Clamp(Scale, 0.25f, 2.f));
	}
}

int32 MADevSpace::CitySeedOverride(const UMAOptionsSubsystem* Options)
{
	if (!Options)
	{
		return 0;
	}
	const int32* Typed = Options->SavedValue(TEXT("DevCitySeed"));
	return Typed ? *Typed : 0;
}

void MADevSpace::SetCitySeed(UMAOptionsSubsystem* Options, int32 Seed, bool bSave)
{
	if (!Options)
	{
		return;
	}
	if (Seed <= 0)
	{
		Options->Forget(TEXT("DevCitySeed")); // 0 clears: the dice screen's roll is in charge again
		return;
	}
	Store(Options, TEXT("DevCitySeed"), Seed, bSave);
}

void MADevSpace::SetDebugOverlay(const TCHAR* CVarName, bool bOn)
{
	SetCVarIntValue(CVarName, bOn ? 1 : 0);
}

bool MADevSpace::DebugOverlayOn(const TCHAR* CVarName)
{
	return GetCVarIntValue(CVarName, 0) != 0;
}

TArray<MADevSpace::FDevTeleportSpot> MADevSpace::TeleportSpots(UWorld* World)
{
	TArray<FDevTeleportSpot> Spots;
	if (!World)
	{
		return Spots;
	}
	// The spawn: the map's PlayerStart when there is one, else city_layout's SPAWN (the horde
	// director's PlayerSpawnCm, in Unreal cm).
	FVector SpawnLocation(0.0, -200.0, 0.0);
	for (TActorIterator<APlayerStart> Start(World); Start; ++Start)
	{
		SpawnLocation = Start->GetActorLocation();
		break;
	}
	Spots.Add({ TEXT("Spawn"), TEXT("spawn"), SpawnLocation });
	// Each district centre: mirrored from MAHordeDirectorSubsystem.cpp's DistrictPlans (name and anchor only).
	struct FDistrictSpot
	{
		const TCHAR* Name;
		FVector AnchorCm;
	};
	static const FDistrictSpot DistrictSpots[] = {
		{ TEXT("main_street"),      FVector(0.0, -6000.0, 0.0) },
		{ TEXT("centre_downtown"),  FVector(0.0, -12500.0, 0.0) },
		{ TEXT("hospital"),         FVector(12500.0, -17500.0, 0.0) },
		{ TEXT("military_outpost"), FVector(34500.0, -37000.0, 0.0) },
		{ TEXT("police_central"),   FVector(2600.0, -2800.0, 0.0) },
		{ TEXT("police_west"),      FVector(-23500.0, 1500.0, 0.0) },
		{ TEXT("police_east"),      FVector(26500.0, -15500.0, 0.0) },
		{ TEXT("old_town"),         FVector(-18000.0, -8000.0, 0.0) },
		{ TEXT("glassfield"),       FVector(-19000.0, -24000.0, 0.0) },
		{ TEXT("northway"),         FVector(14000.0, -21000.0, 0.0) },
		{ TEXT("charforge"),        FVector(21000.0, -9500.0, 0.0) },
		{ TEXT("pear_harbour"),     FVector(9000.0, 0.0, 0.0) },
		{ TEXT("west_district"),    FVector(-31000.0, -1000.0, 0.0) },
		{ TEXT("the_star"),         FVector(0.0, -29500.0, 0.0) },
		{ TEXT("se_peninsula"),     FVector(30000.0, 11000.0, 0.0) },
		{ TEXT("privlands"),        FVector(32000.0, -6000.0, 0.0) },
		{ TEXT("farm_belt"),        FVector(-30000.0, -43000.0, 0.0) },
		{ TEXT("forest"),           FVector(43000.0, 9000.0, 0.0) },
	};
	for (const FDistrictSpot& District : DistrictSpots)
	{
		FString Label = District.Name;
		for (int32 I = 0; I < Label.Len(); ++I)
		{
			if (Label[I] == TEXT('_'))
			{
				Label[I] = TEXT(' ');
			}
		}
		Spots.Add({ FString::Printf(TEXT("District · %s"), *Label), District.Name, District.AnchorCm });
	}
	// Each building with a stair: its fire-escape route's ground point (AClimbRoute), sorted by place so the
	// list (and stair:<n>) reads the same way every time the page is built.
	TArray<AClimbRoute*> Routes;
	for (TActorIterator<AClimbRoute> Route(World); Route; ++Route)
	{
		Routes.Add(*Route);
	}
	Algo::Sort(Routes, [](const AClimbRoute* A, const AClimbRoute* B) // P272: TArray<T*>::Sort hands the predicate references
	{
		const FVector& PA = A->GetActorLocation();
		const FVector& PB = B->GetActorLocation();
		return PA.X != PB.X ? PA.X < PB.X : PA.Y < PB.Y;
	});
	for (int32 I = 0; I < Routes.Num(); ++I)
	{
		const AClimbRoute* Route = Routes[I];
		const FVector At = Route->Points.Num() > 0 ? Route->Points[0] : Route->GetActorLocation();
		Spots.Add({ FString::Printf(TEXT("Stair %d · %s"), I + 1, *Route->GetName()), FString::Printf(TEXT("stair:%d"), I), At });
	}
	return Spots;
}

bool MADevSpace::TeleportToSpot(UWorld* World, const FString& Id)
{
	const TArray<FDevTeleportSpot> Spots = TeleportSpots(World);
	const FDevTeleportSpot* Spot = Spots.FindByPredicate([&Id](const FDevTeleportSpot& One) { return One.Id.Equals(Id, ESearchCase::IgnoreCase); });
	APawn* Pawn = LocalPawn(World);
	if (!Spot || !Pawn)
	{
		return false;
	}
	// 150 cm up, so the pawn spawns clear of the ground and falls the short way (on a roof stair alike).
	Pawn->SetActorLocationAndRotation(Spot->Location + FVector(0.0, 0.0, 150.0), Pawn->GetActorRotation(), false, nullptr, ETeleportType::TeleportPhysics);
	if (ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (UCharacterMovementComponent* Movement = Char->GetCharacterMovement())
		{
			Movement->Velocity = FVector::ZeroVector;
		}
	}
	UE_LOG(LogDevSpace, Display, TEXT("DEV teleport to %s"), *Spot->Label);
	return true;
}

void MADevSpace::ApplyWorld(UMAOptionsSubsystem* Options, UWorld* World)
{
	if (!World || !World->IsGameWorld())
	{
		return;
	}
	EnsureHelper(World); // up before the stage or the rig BeginPlay settles, so nothing is missed
	if (!Options)
	{
		return;
	}
	if (const int32* Rain = Options->SavedValue(TEXT("DevRain")); Rain && !LaunchRainGiven())
	{
		if (ANightRain* Actor = ANightRain::Find(World))
		{
			Actor->SetRain(FMath::Clamp(*Rain, 0, 100) / 100.f);
		}
	}
	const float Hour = Options->DevTimeHour();
	if (Hour >= 0.f && !LaunchTimeGiven())
	{
		ApplyTimeSegment(World, Hour, 0.f);
	}
	if (!FMath::IsNearlyEqual(Options->DevTimeScale(), 1.f, 0.01f))
	{
		UGameplayStatics::SetGlobalTimeDilation(World, Options->DevTimeScale()); // P274: a travelled-to world starts at 1
	}
}

ADevSpaceActor::ADevSpaceActor()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork; // after the rig, which reapplies its sky at TG_PrePhysics
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ADevSpaceActor::Refresh(UWorld& World)
{
	for (int32 I = Parts.Num() - 1; I >= 0; --I)
	{
		if (!Parts[I].Key.IsValid())
		{
			Parts.RemoveAtSwap(I);
		}
	}
	for (TActorIterator<AMALightingRig> Rig(&World); Rig; ++Rig)
	{
		AMALightingRig* RigActor = *Rig;
		FDevRigParts* Found = nullptr;
		for (TPair<TWeakObjectPtr<AMALightingRig>, FDevRigParts>& Pair : Parts)
		{
			if (Pair.Key == TWeakObjectPtr<AMALightingRig>(RigActor))
			{
				Found = &Pair.Value;
				break;
			}
		}
		if (!Found)
		{
			Parts.Emplace();
			Parts.Last().Key = TWeakObjectPtr<AMALightingRig>(RigActor);
			Found = &Parts.Last().Value;
		}
		if (Found->Sun.IsValid() && Found->Moon.IsValid() && Found->Fog.IsValid())
		{
			continue;
		}
		TInlineComponentArray<UDirectionalLightComponent*> Dirs(RigActor);
		for (UDirectionalLightComponent* Dir : Dirs)
		{
			if (Dir->GetAtmosphereSunLightIndex() == 0)
			{
				Found->Sun = Dir;
			}
			else if (Dir->GetAtmosphereSunLightIndex() == 1)
			{
				Found->Moon = Dir;
			}
		}
		TInlineComponentArray<UExponentialHeightFogComponent*> Fogs(RigActor);
		if (Fogs.Num() > 0)
		{
			Found->Fog = Fogs[0];
		}
	}

	bHasStage = false;
	for (TActorIterator<ADiceStage> Stage(&World); Stage; ++Stage)
	{
		bHasStage = true;
		break;
	}
	DiceLights.Reset();
	if (bHasStage)
	{
		for (TActorIterator<ADirectionalLight> Light(&World); Light; ++Light)
		{
			if (ULightComponent* Component = Light->GetLightComponent())
			{
				const TWeakObjectPtr<ULightComponent> Weak(Component);
				DiceLights.Add(Weak);
				bool bSeen = false;
				for (const TPair<TWeakObjectPtr<ULightComponent>, FDevLightOrig>& Pair : DiceOrig)
				{
					bSeen = bSeen || Pair.Key == Weak;
				}
				if (!bSeen) // remembered as built, so neutral light off puts the screen back as it was
				{
					FDevLightOrig Orig;
					Orig.Intensity = Component->Intensity;
					Orig.Colour = Component->GetLightColor();
					DiceOrig.Emplace();
					DiceOrig.Last().Key = Weak;
					DiceOrig.Last().Value = Orig;
				}
			}
		}
	}
}

void ADevSpaceActor::Apply(UMAOptionsSubsystem* Options, UWorld& World)
{
	// The saved rain, once the rain actor is there to take it (ApplyWorld may have run before it was made).
	if (!bRainSeeded)
	{
		const float SavedRain = Options->DevRain();
		if (SavedRain < 0.f || LaunchRainGiven() || !MAWorld::IsPlayable(&World))
		{
			bRainSeeded = true;
		}
		else if (ANightRain* Rain = ANightRain::Find(&World))
		{
			Rain->SetRain(SavedRain);
			bRainSeeded = true;
		}
	}

	const float Hour = Options->DevTimeHour();
	const bool bHasHour = Hour >= 0.f && !LaunchTimeGiven();
	const float SunMult = Options->DevSunMultiplier();
	const float FogMult = Options->DevFogMultiplier();
	for (const TPair<TWeakObjectPtr<AMALightingRig>, FDevRigParts>& Pair : Parts)
	{
		AMALightingRig* Rig = Pair.Key.Get();
		if (!Rig)
		{
			continue;
		}
		// The rig's BeginPlay may settle after the options did: hold the dev hour's part of the day.
		if (bHasHour)
		{
			ApplyTimeSegmentToRig(Rig, Hour, 0.f);
		}
		if (UDirectionalLightComponent* Sun = Pair.Value.Sun.Get())
		{
			if (bHasHour)
			{
				Sun->SetWorldRotation((-TowardSky(SunElevationForHour(Hour), SunAzimuthForHour(Hour))).Rotation());
				const float PresetLux = PresetLuxFor(SegmentForHour(Hour));
				if (PresetLux > 0.01f) // at night the rig's sun is already off; its moon is the key light below
				{
					Sun->SetIntensity(Sun->Intensity * (HourLuxFor(Hour) / PresetLux) * SunMult);
				}
			}
			else if (!FMath::IsNearlyEqual(SunMult, 1.f))
			{
				Sun->SetIntensity(Sun->Intensity * SunMult);
			}
		}
		if (UDirectionalLightComponent* Moon = Pair.Value.Moon.Get(); Moon && !FMath::IsNearlyEqual(SunMult, 1.f))
		{
			Moon->SetIntensity(Moon->Intensity * SunMult);
		}
		if (UExponentialHeightFogComponent* Fog = Pair.Value.Fog.Get(); Fog && !FMath::IsNearlyEqual(FogMult, 1.f))
		{
			Fog->SetFogDensity(Fog->FogDensity * FogMult);
		}
	}

	// The new-game screen: neutral white daylight over the stage's warm key and cool fills, in the same
	// strengths (a little brighter), so skin tones and hair dyes read as they are. Off puts them back.
	const bool bNeutral = Options->DevNeutralLight() && bHasStage;
	if (bNeutral)
	{
		bNeutralApplied = true;
		for (const TWeakObjectPtr<ULightComponent>& Light : DiceLights)
		{
			ULightComponent* Component = Light.Get();
			if (!Component)
			{
				continue;
			}
			float Scale = 1.25f;
			for (const TPair<TWeakObjectPtr<ULightComponent>, FDevLightOrig>& Pair : DiceOrig)
			{
				if (Pair.Key == Light)
				{
					Scale = Pair.Value.Intensity * 1.25f;
					break;
				}
			}
			Component->SetIntensity(Scale);
			Component->SetLightColor(FLinearColor::White);
		}
	}
	else if (bNeutralApplied)
	{
		bNeutralApplied = false;
		for (const TWeakObjectPtr<ULightComponent>& Light : DiceLights)
		{
			ULightComponent* Component = Light.Get();
			if (!Component)
			{
				continue;
			}
			for (const TPair<TWeakObjectPtr<ULightComponent>, FDevLightOrig>& Pair : DiceOrig)
			{
				if (Pair.Key == Light)
				{
					Component->SetIntensity(Pair.Value.Intensity);
					Component->SetLightColor(Pair.Value.Colour, false); // already linear, as captured
					break;
				}
			}
		}
	}

	// P274 cheats: held on every tick, so they survive possession switches, spawns and travel. God mode and
	// fly are per-frame (cheap checks); the sweeps that walk every zombie actor run with Refresh's 30 ticks.
	if (Options->DevGodMode())
	{
		ApplyGodMode(&World);
	}
	if (Options->DevFly())
	{
		ApplyFlyMode(&World, true);
	}
	const float TimeScale = Options->DevTimeScale();
	if (!FMath::IsNearlyEqual(TimeScale, 1.f, 0.01f) && !FMath::IsNearlyEqual(UGameplayStatics::GetGlobalTimeDilation(&World), TimeScale, 0.01f))
	{
		UGameplayStatics::SetGlobalTimeDilation(&World, TimeScale);
	}
	if (Ticks != 0 && Ticks % 30 == 0)
	{
		if (Options->DevInfiniteAmmo())
		{
			ApplyInfiniteAmmo(&World);
		}
		if (Options->DevFreezeZombies())
		{
			ApplyFreeze(&World);
		}
		if (Options->DevZombiesOff())
		{
			DespawnZombiesNow(&World);
		}
	}
}

void ADevSpaceActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UWorld* World = GetWorld();
	if (!World || !World->IsGameWorld())
	{
		return;
	}
	UMAOptionsSubsystem* Options = CachedOptions.Get();
	if (!Options)
	{
		const UGameInstance* Game = World->GetGameInstance();
		Options = Game ? Game->GetSubsystem<UMAOptionsSubsystem>() : nullptr;
		CachedOptions = Options;
	}
	if (!Options)
	{
		return;
	}
	if (++Ticks == 1 || Ticks % 30 == 0)
	{
		Refresh(*World);
	}
	Apply(Options, *World);
}
