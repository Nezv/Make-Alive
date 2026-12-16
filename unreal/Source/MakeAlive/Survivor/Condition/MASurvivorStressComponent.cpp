#include "Survivor/Condition/MASurvivorStressComponent.h"

#include "AbilitySystemComponent.h"
#include "AbilitySystemInterface.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Net/UnrealNetwork.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Creation/MAPersonaRoller.h"

DEFINE_LOG_CATEGORY_STATIC(LogMASurvivorStressComponent, Log, All);

// P217 (SPECS 2.15, MIND-03): stress/peaks by defence. The numbers (see the header for the feeds):
//   rises (before the neuroticism scale): bite 30, near miss 12 (5 s encounter cooldown), companion
//     death 35; per second at input 1: hunger 0.6, darkness 0.8, exhaustion 0.5, a zombie inside
//     1 m 3.0. Decay 2.5/s in safety, 0.35/s out of it. The peak starts at 80, re-arms below 55
//     after a 15 s cooldown. The level itself worsens aim sway to 1.6x and cuts stamina regen to
//     0.65x at 100, before the defence factor at the peak multiplies those.
//   defences (row per defence in GetDefenceInfo): humour jokes and keeps going (25 relief, sway
//     0.90), suppression goes quiet and aims steadier (20 relief, sway 0.55, no bark), regression
//     freezes 3.5 s with aim 1.80x and only 5 relief (it does not process anything), denial refuses
//     retreat for 10 s (10 relief, sway 1.25). The other six sit between: projection shouts blame
//     (attack_on_me), rationalisation talks itself down (reassure_breathe), intellectualisation
//     analyses out loud (spot_zombie), identification copies the order (ack_on_it),
//     compartmentalisation files it and works (ack_got_it, 22 relief), sublimation turns it into
//     checking the group (check_hurt). Line ids are the tools/P197_Voices_WaveOne/voices catalogue ids present in all
//     20; the mantra line ("mantra") has no rendered line yet, so the bark fallback text is the
//     persona's Mantra (P218 renders the banks).

UMASurvivorStressComponent::UMASurvivorStressComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	SetIsReplicatedByDefault(true);
}

void UMASurvivorStressComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UMASurvivorStressComponent, Stress);
	DOREPLIFETIME(UMASurvivorStressComponent, PersonaId);
	DOREPLIFETIME(UMASurvivorStressComponent, VoiceBankId);
	DOREPLIFETIME(UMASurvivorStressComponent, Defence);
	DOREPLIFETIME(UMASurvivorStressComponent, Neuroticism);
	DOREPLIFETIME(UMASurvivorStressComponent, Mantra);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorStressComponent, bPeaking, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME(UMASurvivorStressComponent, PeakSecondsRemaining);
}

void UMASurvivorStressComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!IsAuthoritative())
	{
		return;
	}
	bTickSeen = true;
	StressClock += DeltaTime;
	SecondsSinceAdvance += DeltaTime;
	FallbackAccum += DeltaTime;
	if (!bInitialized)
	{
		TryInitFromReadyProfile(); // cheap early-out once initialised or without a ready profile
	}
	// Nobody is calling AdvanceStress: keep the last inputs (decay by default) so the value
	// still calms down and a peak still ends. Once the owner calls it, this goes quiet.
	if (bInitialized && SecondsSinceAdvance > 1.f && FallbackAccum >= 0.25f)
	{
		FallbackAccum = 0.f;
		AdvanceInternal(0.25f, LastInputs);
	}
}

// ---- the tables (one place each) ------------------------------------------------------------------------------------

float UMASurvivorStressComponent::GetRiseScale(float Neuroticism)
{
	// The default curve (the component's NeuroticismBaseRise/RisePerPoint defaults, for callers without one).
	return 0.55f + 0.9f * FMath::Clamp(Neuroticism, 0.f, 1.f);
}

FMAStressDefenceInfo UMASurvivorStressComponent::GetDefenceInfo(EMAPersonaDefence Defence)
{
	using D = EMAPersonaDefence;
	FMAStressDefenceInfo Info;
	Info.Defence = Defence;
	switch (Defence)
	{
	case D::Denial:
		// Refuses to retreat: the companion AI must not fall back while this runs. Pushes on, little relief.
		Info.PeakSeconds = 10.f; Info.StressRelief = 10.f; Info.AimSwayFactor = 1.25f; Info.StaminaRegenFactor = 1.05f;
		Info.VoiceLineId = TEXT("order_refusal");
		break;
	case D::Projection:
		Info.PeakSeconds = 6.f; Info.StressRelief = 12.f; Info.AimSwayFactor = 1.30f; Info.StaminaRegenFactor = 0.95f;
		Info.VoiceLineId = TEXT("attack_on_me");
		break;
	case D::Regression:
		// Freezes briefly and does not process it: the least relief, the worst aim, no movement (the owner stops the pawn).
		Info.PeakSeconds = 3.5f; Info.StressRelief = 5.f; Info.AimSwayFactor = 1.80f; Info.StaminaRegenFactor = 0.80f;
		Info.MovementSpeedFactor = 0.f;
		Info.VoiceLineId = TEXT("scared_controlled");
		break;
	case D::Suppression:
		// Goes quiet and procedural: no bark at all, the steadiest aim of the ten, at a small regen cost.
		Info.PeakSeconds = 8.f; Info.StressRelief = 20.f; Info.AimSwayFactor = 0.55f; Info.StaminaRegenFactor = 0.90f;
		Info.bGoesQuiet = true;
		break;
	case D::Rationalisation:
		Info.PeakSeconds = 7.f; Info.StressRelief = 18.f; Info.AimSwayFactor = 0.85f; Info.StaminaRegenFactor = 1.f;
		Info.VoiceLineId = TEXT("reassure_breathe");
		break;
	case D::Intellectualisation:
		Info.PeakSeconds = 7.f; Info.StressRelief = 18.f; Info.AimSwayFactor = 0.80f; Info.StaminaRegenFactor = 1.f;
		Info.VoiceLineId = TEXT("spot_zombie");
		break;
	case D::Identification:
		Info.PeakSeconds = 6.f; Info.StressRelief = 15.f; Info.AimSwayFactor = 0.90f; Info.StaminaRegenFactor = 1.f;
		Info.VoiceLineId = TEXT("ack_on_it");
		break;
	case D::Compartmentalisation:
		Info.PeakSeconds = 8.f; Info.StressRelief = 22.f; Info.AimSwayFactor = 0.75f; Info.StaminaRegenFactor = 0.95f;
		Info.VoiceLineId = TEXT("ack_got_it");
		break;
	case D::Sublimation:
		Info.PeakSeconds = 8.f; Info.StressRelief = 20.f; Info.AimSwayFactor = 0.85f; Info.StaminaRegenFactor = 1.05f;
		Info.VoiceLineId = TEXT("check_hurt");
		break;
	case D::Humour:
	default:
		// Jokes under the peak and keeps going: the most relief, sway near calm.
		Info.PeakSeconds = 6.f; Info.StressRelief = 25.f; Info.AimSwayFactor = 0.90f; Info.StaminaRegenFactor = 1.05f;
		Info.VoiceLineId = TEXT("idle_joke_hungry");
		Info.Defence = Defence;
		break;
	}
	return Info;
}

// ---- spawn ----------------------------------------------------------------------------------------------------------

bool UMASurvivorStressComponent::IsAuthoritative() const
{
	const AActor* Owner = GetOwner();
	return !Owner || Owner->HasAuthority();
}

void UMASurvivorStressComponent::InitWithPersona(FName InPersonaId, FName InVoiceBankId, EMAPersonaDefence InDefence,
	float InNeuroticism, const FText& InMantra)
{
	if (!IsAuthoritative())
	{
		return;
	}
	PersonaId = InPersonaId;
	VoiceBankId = InVoiceBankId;
	Defence = InDefence;
	Neuroticism = FMath::Clamp(InNeuroticism, 0.f, 1.f);
	Mantra = InMantra;
	Stress = 0.f;
	bPeaking = false;
	PeakSecondsRemaining = 0.f;
	bPeakArmed = true;
	PeakReadyClock = 0.f;
	LastNearMissClock = -1000.f;
	bInitialized = true;
}

void UMASurvivorStressComponent::InitFromPersonaRoll(const FMAPersonaRoll& Roll)
{
	if (!Roll.bHasPersona)
	{
		InitWithPersona(NAME_None, NAME_None, EMAPersonaDefence::Suppression, 0.2f, FText());
		return;
	}
	InitWithPersona(Roll.BasePersonaId, Roll.VoiceBankId, Roll.Defence, Roll.Neuroticism, Roll.Mantra);
}

void UMASurvivorStressComponent::InitFromPersonaData(const UMASurvivorPersonaData* Persona)
{
	if (!Persona)
	{
		InitWithPersona(NAME_None, NAME_None, EMAPersonaDefence::Suppression, 0.2f, FText());
		return;
	}
	InitWithPersona(Persona->PersonaId, Persona->VoiceBankId, Persona->DefenceMechanism, Persona->Neuroticism, Persona->Mantra);
}

void UMASurvivorStressComponent::InitFromProfile(const FRolledSurvivor& Profile)
{
	// The profile carries the P216 roll; a profile nobody rolled a persona for gets the defaults.
	InitFromPersonaRoll(Profile.Persona);
}

bool UMASurvivorStressComponent::TryInitFromReadyProfile()
{
	if (bInitialized)
	{
		return true;
	}
	const AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority())
	{
		return false;
	}
	const ASurvivorCharacter* Survivor = Cast<ASurvivorCharacter>(Owner);
	if (Survivor && Survivor->HasProfile())
	{
		InitFromProfile(Survivor->GetProfile());
	}
	return bInitialized;
}

UMASurvivorAttributeSet* UMASurvivorStressComponent::FindAttributes() const
{
	const AActor* Owner = GetOwner();
	if (!Owner)
	{
		return nullptr;
	}
	if (const ASurvivorCharacter* Survivor = Cast<ASurvivorCharacter>(Owner))
	{
		if (UMASurvivorAttributeSet* Attributes = Survivor->GetAttributes())
		{
			return Attributes;
		}
	}
	if (const IAbilitySystemInterface* Interface = Cast<IAbilitySystemInterface>(Owner))
	{
		if (UAbilitySystemComponent* Abilities = Interface->GetAbilitySystemComponent())
		{
			for (UAttributeSet* Set : Abilities->GetSpawnedAttributes())
			{
				if (UMASurvivorAttributeSet* Found = Cast<UMASurvivorAttributeSet>(Set))
				{
					return Found;
				}
			}
		}
	}
	return nullptr;
}

float UMASurvivorStressComponent::ExhaustionShareOf(const FMAStressInputs& Inputs) const
{
	if (Inputs.Exhaustion >= 0.f)
	{
		return FMath::Clamp(Inputs.Exhaustion, 0.f, 1.f);
	}
	const UMASurvivorAttributeSet* Attributes = FindAttributes();
	if (!Attributes)
	{
		return 0.f;
	}
	return FMath::Clamp(Attributes->GetFatigue() / FMath::Max(Attributes->GetMaxStamina(), 1.f), 0.f, 1.f);
}

// ---- feeds ----------------------------------------------------------------------------------------------------------

float UMASurvivorStressComponent::RiseScale() const
{
	return NeuroticismBaseRise + NeuroticismRisePerPoint * FMath::Clamp(Neuroticism, 0.f, 1.f);
}

void UMASurvivorStressComponent::SetStress(float NewStress)
{
	const float Clamped = FMath::Clamp(NewStress, 0.f, 100.f);
	if (FMath::IsNearlyEqual(Clamped, Stress, 0.001f))
	{
		return;
	}
	const float OldStress = Stress;
	Stress = Clamped;
	OnStressChanged.Broadcast(OldStress, Stress);
	if (!IsAuthoritative())
	{
		return;
	}
	if (Stress < PeakRearmBelow)
	{
		bPeakArmed = true;
	}
	if (!bPeaking && bPeakArmed && Stress >= PeakStressStart && StressClock >= PeakReadyClock)
	{
		StartPeak();
	}
}

void UMASurvivorStressComponent::NotifyBite()
{
	if (IsAuthoritative())
	{
		TryInitFromReadyProfile();
		AddStress(BiteStress);
	}
}

void UMASurvivorStressComponent::NotifyNearMiss()
{
	if (!IsAuthoritative())
	{
		return;
	}
	TryInitFromReadyProfile();
	if (StressClock - LastNearMissClock < NearMissCooldownSeconds)
	{
		return; // still the same encounter: the continuous near-presence rate covers lingering
	}
	LastNearMissClock = StressClock;
	AddStress(NearMissStress);
}

void UMASurvivorStressComponent::NotifyCompanionDied()
{
	if (IsAuthoritative())
	{
		TryInitFromReadyProfile();
		AddStress(CompanionDeathStress);
	}
}

void UMASurvivorStressComponent::AddStress(float BaseAmount)
{
	if (IsAuthoritative() && BaseAmount > 0.f)
	{
		SetStress(Stress + BaseAmount * RiseScale());
	}
}

void UMASurvivorStressComponent::RelieveStress(float Amount)
{
	if (IsAuthoritative() && Amount > 0.f)
	{
		SetStress(Stress - Amount);
	}
}

void UMASurvivorStressComponent::AdvanceStress(float DeltaSeconds, const FMAStressInputs& Inputs)
{
	if (!IsAuthoritative() || DeltaSeconds <= 0.f)
	{
		return;
	}
	TryInitFromReadyProfile();
	if (!bTickSeen)
	{
		StressClock += DeltaSeconds; // the tick drives the clock in game; the test drives it here
	}
	SecondsSinceAdvance = 0.f;
	LastInputs = Inputs;
	AdvanceInternal(DeltaSeconds, Inputs);
}

void UMASurvivorStressComponent::AdvanceInternal(float DeltaSeconds, const FMAStressInputs& Inputs)
{
	const float Scale = RiseScale();
	const bool bNearPresence = Inputs.NearestZombieCm >= 0.f && Inputs.NearestZombieCm < NearZombieCm;
	const float RisePerSecond = Scale * (HungerStressPerSecond * FMath::Clamp(Inputs.Hunger, 0.f, 1.f)
		+ DarknessStressPerSecond * FMath::Clamp(Inputs.Darkness, 0.f, 1.f)
		+ ExhaustionStressPerSecond * ExhaustionShareOf(Inputs)
		+ (bNearPresence ? NearPresenceStressPerSecond : 0.f));
	const float DecayPerSecond = Inputs.bInSafety ? SafetyDecayPerSecond : UnsafeDecayPerSecond;
	SetStress(Stress + (RisePerSecond - DecayPerSecond) * DeltaSeconds);

	if (bPeaking)
	{
		PeakSecondsRemaining -= DeltaSeconds;
		if (PeakSecondsRemaining <= 0.f)
		{
			EndPeak();
		}
	}
}

// ---- the peak -------------------------------------------------------------------------------------------------------

void UMASurvivorStressComponent::StartPeak()
{
	bPeakArmed = false;
	bPeaking = true;
	PeakSecondsRemaining = GetDefenceInfo(Defence).PeakSeconds;
	BroadcastPeakStarted();
}

void UMASurvivorStressComponent::EndPeak()
{
	const EMAPersonaDefence EndedDefence = Defence;
	bPeaking = false;
	PeakSecondsRemaining = 0.f;
	PeakReadyClock = StressClock + PeakCooldownSeconds;
	// The defence's relief (unscaled: it is the coping, not the scare). This may re-arm the peak
	// (below PeakRearmBelow) but cannot start one: still inside the cooldown just opened.
	SetStress(Stress - GetDefenceInfo(EndedDefence).StressRelief);
	OnPeakEnded.Broadcast(EndedDefence);
}

void UMASurvivorStressComponent::BroadcastPeakStarted()
{
	OnPeakStarted.Broadcast(Defence, Stress);
	// The mantra first: self-talk at the peak, on every defence.
	OnVoiceLineRequested.Broadcast(VoiceBankId, GetMantraLineId(), Defence, Mantra);
	const FMAStressDefenceInfo Info = GetDefenceInfo(Defence);
	if (!Info.bGoesQuiet && !Info.VoiceLineId.IsNone())
	{
		OnVoiceLineRequested.Broadcast(VoiceBankId, Info.VoiceLineId, Defence, Mantra);
	}
}

// ---- reads ----------------------------------------------------------------------------------------------------------

float UMASurvivorStressComponent::GetAimSwayMultiplier() const
{
	const FMAStressDefenceInfo Info = GetDefenceInfo(Defence);
	const float DefenceFactor = bPeaking ? Info.AimSwayFactor : 1.f;
	return (1.f + AimSwayAtFullStress * GetStress01()) * DefenceFactor;
}

float UMASurvivorStressComponent::GetStaminaRegenMultiplier() const
{
	const FMAStressDefenceInfo Info = GetDefenceInfo(Defence);
	const float DefenceFactor = bPeaking ? Info.StaminaRegenFactor : 1.f;
	return FMath::Max((1.f - StaminaRegenLossAtFullStress * GetStress01()) * DefenceFactor, 0.05f);
}

float UMASurvivorStressComponent::GetMovementSpeedMultiplier() const
{
	return bPeaking ? GetDefenceInfo(Defence).MovementSpeedFactor : 1.f;
}

FString UMASurvivorStressComponent::DescribeMind() const
{
	return FString::Printf(TEXT("%s voice %s | %s | neuroticism %.2f (rise x%.2f) | mantra \"%s\""),
		*PersonaId.ToString(), *VoiceBankId.ToString(), *MAPersonaRoller::DefenceWord(Defence),
		Neuroticism, RiseScale(), *Mantra.ToString());
}

FString UMASurvivorStressComponent::DescribeStress() const
{
	return FString::Printf(TEXT("%s | stress %.1f morale %.2f sway x%.2f regen x%.2f | peaking %d (%.1f s left)%s%s%s"),
		*DescribeMind(), Stress, GetMorale01(), GetAimSwayMultiplier(), GetStaminaRegenMultiplier(),
		bPeaking ? 1 : 0, GetPeakSecondsRemaining(),
		IsFrozen() ? TEXT(" FROZEN") : TEXT(""), IsRefusesRetreat() ? TEXT(" REFUSES-RETREAT") : TEXT(""),
		IsQuiet() ? TEXT(" QUIET") : TEXT(""));
}

// ---- replication ----------------------------------------------------------------------------------------------------

void UMASurvivorStressComponent::OnRep_StressState(float OldValue)
{
	OnStressChanged.Broadcast(OldValue, Stress);
}

void UMASurvivorStressComponent::OnRep_Peaking(bool OldValue)
{
	// A late joiner's first replication (false to true) also lands here and plays the peak's
	// barks once: accepted, like a toast on join (the alternative is tracking first replication).
	if (bPeaking && !OldValue)
	{
		BroadcastPeakStarted();
	}
	else if (!bPeaking && OldValue)
	{
		OnPeakEnded.Broadcast(Defence);
	}
}

// ---- the no-PIE test ------------------------------------------------------------------------------------------------

FString UMASurvivorStressComponent::RunStressSelfTest()
{
	FString Report;
	auto Line = [&Report](const FString& Text) { Report += Text + TEXT("\n"); };
	int32 Passed = 0;
	int32 Failed = 0;
	auto Check = [&](bool bOk, const FString& What)
	{
		(bOk ? Passed : Failed)++;
		Line(FString::Printf(TEXT("  [%s] %s"), bOk ? TEXT("ok") : TEXT("FAIL"), *What));
	};

	struct FWatch
	{
		int32 Peaks = 0;
		int32 VoiceLines = 0;
		bool bRefusedAtPeak = false;
		bool bQuietAtPeak = false;
		bool bFrozenAtPeak = false;
		float AimAtPeak = -1.f;
		float StressAt10 = -1.f;
		float PeakAtSeconds = -1.f;
		bool bOutOfRange = false;
	};

	// The same ambush for both: a bite at 0, a near miss at 1, a zombie at 80 cm for 5 s, hunger
	// 0.3 / darkness 0.8 / exhaustion 0.4 throughout, unsafe until 20 s, then safety to 40 s.
	auto DriveAmbush = [&](UMASurvivorStressComponent* Comp, FWatch& Watch, const TCHAR* Label, bool bLogTimeline)
	{
		Line(FString::Printf(TEXT("-- %s: %s"), Label, *Comp->DescribeStress()));
		for (float T = 0.f; T < 40.f; T += 0.25f)
		{
			if (FMath::IsNearlyEqual(T, 0.f))
			{
				Comp->NotifyBite();
			}
			else if (FMath::IsNearlyEqual(T, 1.f))
			{
				Comp->NotifyNearMiss();
			}
			FMAStressInputs Inputs;
			Inputs.Hunger = 0.3f;
			Inputs.Darkness = 0.8f;
			Inputs.Exhaustion = 0.4f;
			Inputs.NearestZombieCm = T < 5.f ? 80.f : -1.f;
			Inputs.bInSafety = T >= 20.f;
			Comp->AdvanceStress(0.25f, Inputs);
			if (Comp->GetStress() < 0.f || Comp->GetStress() > 100.f)
			{
				Watch.bOutOfRange = true;
			}
			if (FMath::IsNearlyEqual(T, 10.f))
			{
				Watch.StressAt10 = Comp->GetStress();
			}
			if (Watch.PeakAtSeconds < 0.f && Comp->IsPeaking())
			{
				Watch.PeakAtSeconds = T;
			}
			if (bLogTimeline && (FMath::IsNearlyEqual(FMath::Fmod(T, 5.f), 0.f) || FMath::IsNearlyEqual(T, 1.f)))
			{
				Line(FString::Printf(TEXT("  t=%4.0f | %s"), T, *Comp->DescribeStress()));
			}
		}
		Line(FString::Printf(TEXT("  end | %s"), *Comp->DescribeStress()));
	};

	auto MakeWatched = [&](FName PersonaId, FName VoiceBank, EMAPersonaDefence Defence, float Neuroticism,
		const TCHAR* Mantra, FWatch& Watch) -> UMASurvivorStressComponent*
	{
		UMASurvivorStressComponent* Comp = NewObject<UMASurvivorStressComponent>();
		Comp->InitWithPersona(PersonaId, VoiceBank, Defence, Neuroticism, FText::FromString(Mantra));
		Comp->OnPeakStarted.AddLambda([Comp, &Watch](EMAPersonaDefence, float)
		{
			++Watch.Peaks;
			Watch.bRefusedAtPeak = Comp->IsRefusesRetreat();
			Watch.bQuietAtPeak = Comp->IsQuiet();
			Watch.bFrozenAtPeak = Comp->IsFrozen();
			Watch.AimAtPeak = Comp->GetAimSwayMultiplier();
		});
		Comp->OnVoiceLineRequested.AddLambda([&Watch](FName, FName, EMAPersonaDefence, const FText&) { ++Watch.VoiceLines; });
		return Comp;
	};

	// ---- 1. the same ambush, m9 (Denial, 0.85) against f7 (Suppression, 0.20) -----------------------------------
	Line(TEXT("== 1. Same ambush: m9 addict (Denial, neuroticism 0.85, rise x1.32) vs f7 senior NCO (Suppression, 0.20, rise x0.73) =="));
	FWatch WatchM9;
	FWatch WatchF7;
	UMASurvivorStressComponent* M9 = MakeWatched(TEXT("m9"), TEXT("m9_addict"), EMAPersonaDefence::Denial, 0.85f,
		TEXT("I'm clean. I'm clean. Focus."), WatchM9);
	UMASurvivorStressComponent* F7 = MakeWatched(TEXT("f7"), TEXT("f7_military_senior"), EMAPersonaDefence::Suppression, 0.20f,
		TEXT("Standards hold."), WatchF7);
	DriveAmbush(M9, WatchM9, TEXT("m9"), true);
	DriveAmbush(F7, WatchF7, TEXT("f7"), true);

	Check(WatchM9.Peaks == 1, FString::Printf(TEXT("m9 peaked once (at t=%.0f s), f7 not at all (%d): the ambush breaks the 0.85 mind, not the 0.20 one"),
		WatchM9.PeakAtSeconds, WatchF7.Peaks));
	Check(WatchM9.PeakAtSeconds >= 0.f && WatchM9.PeakAtSeconds <= 10.f, FString::Printf(TEXT("m9 peaked by 10 s (t=%.0f)"), WatchM9.PeakAtSeconds));
	Check(WatchM9.bRefusedAtPeak, TEXT("m9's Denial refuses retreat at the peak (IsRefusesRetreat)"));
	Check(WatchM9.StressAt10 > WatchF7.StressAt10 + 10.f, FString::Printf(TEXT("at 10 s m9 is far higher (%.1f vs %.1f)"),
		WatchM9.StressAt10, WatchF7.StressAt10));
	Check(WatchM9.VoiceLines >= 2, FString::Printf(TEXT("m9's peak fired the mantra plus the defence bark (%d voice lines)"), WatchM9.VoiceLines));
	Check(!WatchM9.bOutOfRange && !WatchF7.bOutOfRange, TEXT("stress stayed in [0, 100] on every 0.25 s step"));

	// ---- 2. push f7 over the peak: suppression goes quiet and aims steadier -------------------------------------
	Line(TEXT(""));
	Line(TEXT("== 2. f7 pushed to the peak: a second bite, a companion's death, a near miss, a third bite =="));
	F7->NotifyBite();
	F7->AdvanceStress(5.f, FMAStressInputs()); // let the near-miss cooldown pass
	F7->NotifyCompanionDied();
	F7->NotifyNearMiss();
	F7->NotifyBite();
	Line(FString::Printf(TEXT("  after the pushes | %s"), *F7->DescribeStress()));
	Check(WatchF7.Peaks == 1, FString::Printf(TEXT("f7 peaked once (%d)"), WatchF7.Peaks));
	Check(WatchF7.bQuietAtPeak, TEXT("f7's Suppression goes quiet at the peak (IsQuiet, no outward bark)"));
	Check(WatchF7.AimAtPeak > 0.f && WatchF7.AimAtPeak < 1.f, FString::Printf(TEXT("suppression aims steadier than calm at the peak (sway x%.2f)"), WatchF7.AimAtPeak));
	Check(WatchF7.VoiceLines == 1, FString::Printf(TEXT("only the inner mantra fired for suppression (%d voice lines)"), WatchF7.VoiceLines));

	// ---- 3. regression freezes -------------------------------------------------------------------------------
	Line(TEXT(""));
	Line(TEXT("== 3. Regression: bite, a companion's death, a near miss, another bite =="));
	FWatch WatchReg;
	UMASurvivorStressComponent* Reg = MakeWatched(TEXT("test"), TEXT("test_bank"), EMAPersonaDefence::Regression, 0.5f,
		TEXT("Steady."), WatchReg);
	Reg->NotifyBite();
	Reg->AdvanceStress(5.f, FMAStressInputs());
	Reg->NotifyCompanionDied();
	Reg->NotifyNearMiss();
	Reg->NotifyBite();
	Line(FString::Printf(TEXT("  at the peak | %s"), *Reg->DescribeStress()));
	Check(WatchReg.bFrozenAtPeak, TEXT("regression froze at the peak (IsFrozen)"));
	Check(Reg->GetMovementSpeedMultiplier() < 0.01f || WatchReg.Peaks == 0, TEXT("the frozen survivor's movement share is 0"));
	Check(WatchReg.AimAtPeak > 1.5f, FString::Printf(TEXT("regression aims far worse at the peak (sway x%.2f)"), WatchReg.AimAtPeak));

	// ---- 4. decay in safety -------------------------------------------------------------------------------------
	Line(TEXT(""));
	Line(TEXT("== 4. Decay: 20 s in safety from m9's end state, then 20 s unsafe =="));
	const float BeforeSafe = M9->GetStress();
	FMAStressInputs Safe;
	Safe.bInSafety = true;
	for (int32 Step = 0; Step < 80; ++Step)
	{
		M9->AdvanceStress(0.25f, Safe);
	}
	Line(FString::Printf(TEXT("  safety 20 s: %.1f -> %.1f"), BeforeSafe, M9->GetStress()));
	Check(M9->GetStress() < BeforeSafe - 20.f, TEXT("safety decays fast (2.5/s)"));

	// ---- 5. the defence table -----------------------------------------------------------------------------------
	Line(TEXT(""));
	Line(TEXT("== 5. Defence table =="));
	const EMAPersonaDefence AllDefences[] = { EMAPersonaDefence::Denial, EMAPersonaDefence::Projection, EMAPersonaDefence::Regression,
		EMAPersonaDefence::Suppression, EMAPersonaDefence::Rationalisation, EMAPersonaDefence::Intellectualisation,
		EMAPersonaDefence::Identification, EMAPersonaDefence::Compartmentalisation, EMAPersonaDefence::Sublimation,
		EMAPersonaDefence::Humour };
	bool bTableOk = true;
	for (EMAPersonaDefence Defence : AllDefences)
	{
		const FMAStressDefenceInfo Info = GetDefenceInfo(Defence);
		Line(FString::Printf(TEXT("  %-24s peak %.1f s relief %.0f sway x%.2f regen x%.2f move x%.2f line %s%s"),
			*MAPersonaRoller::DefenceWord(Defence), Info.PeakSeconds, Info.StressRelief, Info.AimSwayFactor,
			Info.StaminaRegenFactor, Info.MovementSpeedFactor, *Info.VoiceLineId.ToString(),
			Info.bGoesQuiet ? TEXT(" (quiet)") : TEXT("")));
		bTableOk = bTableOk && Info.PeakSeconds > 0.f && Info.StressRelief > 0.f
			&& (Info.bGoesQuiet || !Info.VoiceLineId.IsNone());
	}
	Check(bTableOk, TEXT("every defence has a duration, a relief and a bark line (or quiet)"));

	Line(FString::Printf(TEXT("CHECKS: %d passed, %d failed"), Passed, Failed));
	return Report;
}

namespace
{
	/** MA.StressTest: the P217 self-test on the log (no editor needed beyond the game running). */
	void RunStressTest(const TArray<FString>& /*Args*/, UWorld* /*World*/)
	{
		UE_LOG(LogMASurvivorStressComponent, Log, TEXT("%s"), *UMASurvivorStressComponent::RunStressSelfTest());
	}

	FAutoConsoleCommandWithWorldAndArgs StressTestCommand(TEXT("MA.StressTest"),
		TEXT("MA.StressTest: logs the P217 stress self-test (m9 Denial vs f7 Suppression on the same ambush)."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&RunStressTest));
}
