#include "DevSpace.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LightComponent.h"
#include "Dice.h"
#include "Engine/DirectionalLight.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "MALightingRig.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "NightRain.h"
#include "Options.h"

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
		if (SavedRain < 0.f || LaunchRainGiven() || !World.GetName().Contains(TEXT("Street")))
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
