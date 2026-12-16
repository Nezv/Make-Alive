#include "Survivor/Character/MASurvivorAttributes.h"

#include "Data/MADataRegistry.h"
#include "Data/MASurvivorData.h"
#include "Survivor/Creation/Dice.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "AbilitySystemGlobals.h"
#include "GameplayEffect.h"
#include "GameplayEffectExtension.h"
#include "Net/UnrealNetwork.h"

UMASurvivorAttributeSet::UMASurvivorAttributeSet()
{
	InitMaxHealth(100.f);
	InitHealth(100.f);
	InitMaxStamina(100.f);
	InitStamina(100.f);
	InitTrauma(0.f);
	InitFatigue(0.f);
	InitInfection(0.f);
	InitBleeding(0.f);
	InitCardio(1.f);
	InitWits(1.f);
	InitFighting(1.f);
	InitShooting(1.f);
}

void UMASurvivorAttributeSet::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Health, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, MaxHealth, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Stamina, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, MaxStamina, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Trauma, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Fatigue, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Infection, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Bleeding, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Cardio, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Wits, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Fighting, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Shooting, COND_None, REPNOTIFY_Always);
}

namespace
{
	constexpr float VitalEpsilon = 0.001f;
}

UAbilitySystemComponent* UMASurvivorAttributeSet::FindAbility() const
{
	// Not GetOwningAbilitySystemComponent(): it casts the outer to an actor and fatals on a set that is not on one.
	const AActor* Owner = GetTypedOuter<AActor>();
	return Owner ? UAbilitySystemGlobals::GetAbilitySystemComponentFromActor(Owner) : nullptr;
}

bool UMASurvivorAttributeSet::IsAuthoritative() const
{
	const AActor* Owner = GetTypedOuter<AActor>();
	return !Owner || Owner->HasAuthority();
}

float UMASurvivorAttributeSet::GetEffectiveMaxHealth() const
{
	const float Most = GetMaxHealth();
	return FMath::Max(Most - GetTrauma(), Most * Tuning.MinEffectiveHealthShare);
}

float UMASurvivorAttributeSet::GetEffectiveMaxStamina() const
{
	const float Most = GetMaxStamina();
	return FMath::Max(Most - GetFatigue(), Most * Tuning.MinEffectiveStaminaShare);
}

void UMASurvivorAttributeSet::PreAttributeChange(const FGameplayAttribute& Attribute, float& NewValue)
{
	Super::PreAttributeChange(Attribute, NewValue);
	ClampVital(Attribute, NewValue);
}

void UMASurvivorAttributeSet::PreAttributeBaseChange(const FGameplayAttribute& Attribute, float& NewValue) const
{
	// Instant effects change the base value: it must stop at the same limits, or it runs on behind the clamped current value.
	Super::PreAttributeBaseChange(Attribute, NewValue);
	ClampVital(Attribute, NewValue);
}

void UMASurvivorAttributeSet::ClampVital(const FGameplayAttribute& Attribute, float& NewValue) const
{
	if (Attribute == GetHealthAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, GetEffectiveMaxHealth());
	}
	else if (Attribute == GetStaminaAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, GetEffectiveMaxStamina());
	}
	else if (Attribute == GetTraumaAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, GetMaxHealth() * (1.f - Tuning.MinEffectiveHealthShare));
	}
	else if (Attribute == GetFatigueAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, GetMaxStamina() * (1.f - Tuning.MinEffectiveStaminaShare));
	}
	else if (Attribute == GetInfectionAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, 100.f);
	}
	else if (Attribute == GetBleedingAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, 1.f);
	}
}

void UMASurvivorAttributeSet::PostAttributeChange(const FGameplayAttribute& Attribute, float OldValue, float NewValue)
{
	Super::PostAttributeChange(Attribute, OldValue, NewValue);

	if (Attribute == GetTraumaAttribute() || Attribute == GetFatigueAttribute() || Attribute == GetMaxHealthAttribute() || Attribute == GetMaxStaminaAttribute())
	{
		ReclampVitals();
	}
	if (IsAuthoritative() && !FMath::IsNearlyEqual(OldValue, NewValue, VitalEpsilon))
	{
		OnVitalChanged.Broadcast(Attribute, OldValue, NewValue);
	}
}

void UMASurvivorAttributeSet::PostGameplayEffectExecute(const FGameplayEffectModCallbackData& Data)
{
	Super::PostGameplayEffectExecute(Data);

	const FGameplayAttribute& Hit = Data.EvaluatedData.Attribute;
	if (Hit == GetHealthAttribute())
	{
		SetHealth(FMath::Clamp(GetHealth(), 0.f, GetEffectiveMaxHealth()));
	}
	else if (Hit == GetStaminaAttribute())
	{
		SetStamina(FMath::Clamp(GetStamina(), 0.f, GetEffectiveMaxStamina()));
	}
	else if (Hit == GetTraumaAttribute() || Hit == GetFatigueAttribute() || Hit == GetMaxHealthAttribute() || Hit == GetMaxStaminaAttribute())
	{
		ReclampVitals();
	}
}

void UMASurvivorAttributeSet::ReclampVitals()
{
	if (!FindAbility())
	{
		return; // the Set* below go through the ability system
	}
	const float HealthCap = GetEffectiveMaxHealth();
	if (GetHealth() > HealthCap)
	{
		SetHealth(HealthCap);
	}
	const float StaminaCap = GetEffectiveMaxStamina();
	if (GetStamina() > StaminaCap)
	{
		SetStamina(StaminaCap);
	}
}

void UMASurvivorAttributeSet::BroadcastRep(const FGameplayAttribute& Attribute, const FGameplayAttributeData& OldValue, const FGameplayAttributeData& NewValue)
{
	// A client's replication: the server's own changes broadcast from PostAttributeChange.
	OnVitalChanged.Broadcast(Attribute, OldValue.GetCurrentValue(), NewValue.GetCurrentValue());
}

// ---- changing the vitals --------------------------------------------------------------------------------------------

void UMASurvivorAttributeSet::AddToAttribute(const FGameplayAttribute& Attribute, float Delta)
{
	if (FMath::IsNearlyZero(Delta, 1e-6f))
	{
		return;
	}
	// No owning ability system (a set on no actor): nothing to apply through, and GAS fatals on an unowned set.
	if (UAbilitySystemComponent* Ability = FindAbility())
	{
		Ability->ApplyModToAttribute(Attribute, EGameplayModOp::Additive, Delta);
	}
}

void UMASurvivorAttributeSet::AddToAttributes(const TArray<TPair<FGameplayAttribute, float>>& Changes)
{
	UAbilitySystemComponent* Ability = FindAbility();
	if (!Ability)
	{
		return;
	}
	// One instant effect for the whole wound, in the order given (Health first, so the ceiling the Trauma lowers comes after).
	UGameplayEffect* Effect = NewObject<UGameplayEffect>(GetTransientPackage(), MakeUniqueObjectName(GetTransientPackage(), UGameplayEffect::StaticClass(), TEXT("GE_SurvivorWound")));
	Effect->DurationPolicy = EGameplayEffectDurationType::Instant;
	for (const TPair<FGameplayAttribute, float>& Change : Changes)
	{
		FGameplayModifierInfo& Mod = Effect->Modifiers.AddDefaulted_GetRef();
		Mod.Attribute = Change.Key;
		Mod.ModifierOp = EGameplayModOp::Additive;
		Mod.ModifierMagnitude = FGameplayEffectModifierMagnitude(FScalableFloat(Change.Value));
	}
	Ability->ApplyGameplayEffectToSelf(Effect, 1.f, Ability->MakeEffectContext());
}

float UMASurvivorAttributeSet::TraumaShareFor(EMAWoundKind Kind) const
{
	switch (Kind)
	{
	case EMAWoundKind::Claw: return Tuning.ClawTraumaShare;
	case EMAWoundKind::Bite: return Tuning.BiteTraumaShare;
	case EMAWoundKind::Fall: return Tuning.FallTraumaShare;
	case EMAWoundKind::Explosion: return Tuning.ExplosionTraumaShare;
	default: return 0.f;
	}
}

float UMASurvivorAttributeSet::ApplyWoundInternal(float Damage, EMAWoundKind Kind, float ExtraInfection, bool bStartBleed)
{
	const float HealthBefore = GetHealth();
	TArray<TPair<FGameplayAttribute, float>> Changes;

	if (Damage > 0.f)
	{
		Changes.Emplace(GetHealthAttribute(), -Damage);
		// A claw or other blunt hit only lingers when heavy; bites, falls and blasts always do.
		const bool bLingers = Kind != EMAWoundKind::Claw || Damage >= Tuning.HeavyHitShare * GetMaxHealth();
		const float TraumaAdd = bLingers ? Damage * TraumaShareFor(Kind) : 0.f;
		if (TraumaAdd > 0.f)
		{
			Changes.Emplace(GetTraumaAttribute(), TraumaAdd);
		}
	}
	if (ExtraInfection > 0.f)
	{
		Changes.Emplace(GetInfectionAttribute(), ExtraInfection);
	}
	if (bStartBleed && !IsBleeding())
	{
		Changes.Emplace(GetBleedingAttribute(), 1.f);
	}
	AddToAttributes(Changes);
	return HealthBefore - GetHealth();
}

float UMASurvivorAttributeSet::ApplyWound(float Damage, EMAWoundKind Kind)
{
	return ApplyWoundInternal(Damage, Kind, Kind == EMAWoundKind::Bile ? Tuning.BileInfection : 0.f, false);
}

float UMASurvivorAttributeSet::ApplyBite(float BiteDamage)
{
	return ApplyWoundInternal(BiteDamage, EMAWoundKind::Bite, Tuning.BiteInfection, true);
}

void UMASurvivorAttributeSet::AddInfection(float Amount)
{
	AddToAttribute(GetInfectionAttribute(), FMath::Max(Amount, 0.f));
}

void UMASurvivorAttributeSet::SetBleeding(bool bBleed)
{
	AddToAttribute(GetBleedingAttribute(), (bBleed ? 1.f : 0.f) - GetBleeding());
	if (!bBleed)
	{
		BleedDripClock = 0.f;
	}
}

void UMASurvivorAttributeSet::AddFatigue(float Amount)
{
	AddToAttribute(GetFatigueAttribute(), FMath::Max(Amount, 0.f));
}

void UMASurvivorAttributeSet::Bandage()
{
	SetBleeding(false);
}

void UMASurvivorAttributeSet::ApplyFirstAid()
{
	Bandage();
	AddToAttribute(GetTraumaAttribute(), -FMath::Min(GetTrauma(), Tuning.FirstAidTrauma));
}

void UMASurvivorAttributeSet::ApplyPlagueCure(float Amount)
{
	AddToAttribute(GetInfectionAttribute(), -FMath::Min(GetInfection(), FMath::Max(Amount, 0.f)));
	if (GetInfection() < 100.f)
	{
		bLethalAnnounced = false;
	}
}

void UMASurvivorAttributeSet::RestAtSafehouse(float Seconds)
{
	if (Seconds <= 0.f)
	{
		return;
	}
	AddToAttribute(GetTraumaAttribute(), -FMath::Min(GetTrauma(), Seconds * Tuning.RestTraumaPerSecond));
	AddToAttribute(GetFatigueAttribute(), -FMath::Min(GetFatigue(), Seconds * Tuning.RestFatiguePerSecond));
	if (!IsBleeding())
	{
		AddToAttribute(GetHealthAttribute(), Seconds * Tuning.RestHealthPerSecond);
	}
	AddToAttribute(GetStaminaAttribute(), GetEffectiveMaxStamina() - GetStamina());
}

void UMASurvivorAttributeSet::AdvanceVitals(float DeltaSeconds, float Exertion)
{
	if (DeltaSeconds <= 0.f)
	{
		return;
	}
	const float Effort = FMath::Clamp(Exertion, 0.f, 1.f);

	if (IsBleeding())
	{
		const float Drain = FMath::Min(GetHealth(), DeltaSeconds * Tuning.BleedHealthPerSecond);
		AddToAttribute(GetHealthAttribute(), -Drain);
		BleedDripClock += DeltaSeconds;
		while (BleedDripClock >= Tuning.BleedDripInterval)
		{
			BleedDripClock -= Tuning.BleedDripInterval;
			OnBleedDrip.Broadcast(Tuning.BleedDripInterval * Tuning.BleedHealthPerSecond);
		}
	}
	else
	{
		BleedDripClock = 0.f;
	}

	float FatigueRate = Effort * Tuning.FatiguePerExertionSecond;
	if (IsSymptomatic())
	{
		FatigueRate += Tuning.SickFatiguePerSecond;
	}
	AddToAttribute(GetFatigueAttribute(), DeltaSeconds * FatigueRate);

	if (GetInfection() > 0.f && GetInfection() < 100.f)
	{
		AddToAttribute(GetInfectionAttribute(), DeltaSeconds * Tuning.InfectionPerSecond);
	}
	if (GetInfection() >= 100.f && !bLethalAnnounced)
	{
		bLethalAnnounced = true;
		OnInfectionLethal.Broadcast();
	}
}

FString UMASurvivorAttributeSet::DescribeVitals() const
{
	return FString::Printf(TEXT("HP %.1f/%.1f (max %.0f)  ST %.1f/%.1f (max %.0f)  Trauma %.1f  Fatigue %.1f  Infection %.1f  Bleeding %d"),
		GetHealth(), GetEffectiveMaxHealth(), GetMaxHealth(), GetStamina(), GetEffectiveMaxStamina(), GetMaxStamina(),
		GetTrauma(), GetFatigue(), GetInfection(), IsBleeding() ? 1 : 0);
}

// ---- the no-PIE test ------------------------------------------------------------------------------------------------

FString UMASurvivorAttributeSet::RunVitalsSelfTest()
{
	FString Report;
	UWorld* World = nullptr;
	if (GEngine)
	{
		for (const FWorldContext& Context : GEngine->GetWorldContexts())
		{
			if (Context.World() && (Context.WorldType == EWorldType::Editor || Context.WorldType == EWorldType::Game || Context.WorldType == EWorldType::PIE))
			{
				World = Context.World();
				break;
			}
		}
	}
	if (!World)
	{
		return TEXT("CHECKS: 0 passed, 1 failed (no world to spawn the test actor in)\n");
	}
	// Every set under test lives on its own transient actor with an ability system, as on a survivor (GAS needs the owner).
	TArray<AActor*> TestActors;
	auto MakeSet = [&]() -> UMASurvivorAttributeSet*
	{
		FActorSpawnParameters Params;
		Params.ObjectFlags |= RF_Transient;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* Holder = World->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Params);
		TestActors.Add(Holder);
		UAbilitySystemComponent* Ability = NewObject<UAbilitySystemComponent>(Holder, TEXT("TestAbility"));
		Ability->RegisterComponent();
		Ability->InitAbilityActorInfo(Holder, Holder);
		UMASurvivorAttributeSet* Fresh = NewObject<UMASurvivorAttributeSet>(Holder);
		Ability->AddSpawnedAttribute(Fresh);
		return Fresh;
	};
	int32 Passed = 0;
	int32 Failed = 0;
	auto Line = [&Report](const FString& Text) { Report += Text + TEXT("\n"); };
	auto Check = [&](bool bOk, const FString& What)
	{
		(bOk ? Passed : Failed)++;
		Line(FString::Printf(TEXT("  [%s] %s"), bOk ? TEXT("ok") : TEXT("FAIL"), *What));
	};

	// Advances Seconds in quarter-second steps (the rate the survivor's tick should use) and checks the ceilings every step.
	int32 BrokenInvariants = 0;
	auto Run = [&BrokenInvariants](UMASurvivorAttributeSet* Vit, float Seconds, float Exertion)
	{
		for (float Done = 0.f; Done < Seconds - 1e-4f; Done += 0.25f)
		{
			Vit->AdvanceVitals(0.25f, Exertion);
			const bool bInRange = Vit->GetHealth() >= -1e-3f && Vit->GetHealth() <= Vit->GetEffectiveMaxHealth() + 1e-3f
				&& Vit->GetStamina() >= -1e-3f && Vit->GetStamina() <= Vit->GetEffectiveMaxStamina() + 1e-3f
				&& Vit->GetInfection() >= 0.f && Vit->GetInfection() <= 100.f + 1e-3f
				&& Vit->GetTrauma() >= 0.f && Vit->GetFatigue() >= 0.f;
			if (!bInRange)
			{
				++BrokenInvariants;
			}
		}
	};

	// ---- 1. a 30 minute outing with injuries, treatment and a safehouse rest ----------------------------------------
	Line(TEXT("== 1. Outing: 30 min at mixed exertion (walk 0.1 / fight 0.8 / sprint 1.0, ~0.37 on average), then 8 min of rest =="));
	UMASurvivorAttributeSet* Vit = MakeSet();
	int32 Drips = 0;
	int32 Changes = 0;
	Vit->OnBleedDrip.AddLambda([&Drips](float) { ++Drips; });
	Vit->OnVitalChanged.AddLambda([&Changes](const FGameplayAttribute&, float, float) { ++Changes; });

	struct FEvent { float AtSeconds; const TCHAR* Label; };
	const FEvent Events[] = {
		{ 180.f, TEXT("bite 12") }, { 190.f, TEXT("bandage") }, { 240.f, TEXT("heavy claw 26") }, { 250.f, TEXT("light claw 8") },
		{ 480.f, TEXT("fall 10") }, { 600.f, TEXT("explosion 12") }, { 1200.f, TEXT("plague cure 50") }, { 1500.f, TEXT("first aid kit") } };
	int32 NextEvent = 0;
	float TraumaBeforeClaw = 0.f;
	float TraumaAfterHeavy = 0.f;
	float TraumaAfterLight = 0.f;
	float FatigueAt600 = 0.f;
	float DrainSeen = 0.f;
	float InfectionAfterBite = 0.f;
	float PreBandageHealth = 0.f;
	Line(TEXT("  min | HP / ceiling | Stamina / ceiling | Trauma | Fatigue | Infection | bleeding | event"));
	Line(TEXT("  0   | ") + Vit->DescribeVitals());
	for (int32 Second = 0; Second < 1800; Second += 1)
	{
		FString Fired;
		while (NextEvent < static_cast<int32>(UE_ARRAY_COUNT(Events)) && Events[NextEvent].AtSeconds <= Second)
		{
			const FString Label = Events[NextEvent].Label;
			Fired += (Fired.IsEmpty() ? TEXT("") : TEXT(", ")) + Label;
			switch (NextEvent)
			{
			case 0: PreBandageHealth = Vit->GetHealth(); Vit->ApplyBite(12.f); InfectionAfterBite = Vit->GetInfection(); break;
			case 1: DrainSeen = PreBandageHealth - Vit->GetHealth(); Vit->Bandage(); break;
			case 2: TraumaBeforeClaw = Vit->GetTrauma(); Vit->ApplyWound(26.f, EMAWoundKind::Claw); TraumaAfterHeavy = Vit->GetTrauma(); break;
			case 3: Vit->ApplyWound(8.f, EMAWoundKind::Claw); TraumaAfterLight = Vit->GetTrauma(); break;
			case 4: Vit->ApplyWound(10.f, EMAWoundKind::Fall); break;
			case 5: Vit->ApplyWound(12.f, EMAWoundKind::Explosion); break;
			case 6: Vit->ApplyPlagueCure(50.f); break;
			case 7: Vit->ApplyFirstAid(); break;
			}
			++NextEvent;
		}
		// 60 s cycle: 40 s walking, 12 s sprinting, 8 s fighting.
		const int32 InCycle = Second % 60;
		const float Exertion = InCycle < 40 ? 0.1f : (InCycle < 52 ? 1.f : 0.8f);
		// Stamina is spent while sprinting and fighting, so the ceiling really clamps it: it refills in the walk.
		if (Exertion > 0.5f)
		{
			Vit->AddToAttribute(UMASurvivorAttributeSet::GetStaminaAttribute(), -3.f);
		}
		else
		{
			Vit->AddToAttribute(UMASurvivorAttributeSet::GetStaminaAttribute(), 3.f);
		}
		Run(Vit, 1.f, Exertion);
		if (Second == 599)
		{
			FatigueAt600 = Vit->GetFatigue();
		}
		if ((Second + 1) % 120 == 0 || !Fired.IsEmpty())
		{
			Line(FString::Printf(TEXT("  %-3.1f | %s%s"), (Second + 1) / 60.f, *Vit->DescribeVitals(), Fired.IsEmpty() ? TEXT("") : *(TEXT("  <- ") + Fired)));
		}
	}
	const float TraumaAtEnd = Vit->GetTrauma();
	const float FatigueAtEnd = Vit->GetFatigue();
	Vit->RestAtSafehouse(480.f);
	Line(TEXT("  rest 8 min: ") + Vit->DescribeVitals());

	Check(BrokenInvariants == 0, FString::Printf(TEXT("Health and Stamina stayed in [0, ceiling] on every 0.25 s step (%d broken)"), BrokenInvariants));
	Check(FMath::IsNearlyEqual(InfectionAfterBite, 25.f, 0.01f), FString::Printf(TEXT("a bite adds 25 Infection (%.2f)"), InfectionAfterBite));
	Check(FMath::IsNearlyEqual(DrainSeen, 12.f + 10.f * 1.5f, 0.6f), FString::Printf(TEXT("10 s of bleeding costs 15 HP on top of the bite's 12 (%.2f total)"), DrainSeen));
	Check(!Vit->IsBleeding(), TEXT("the bandage stopped the bleeding"));
	Check(Drips >= 12 && Drips <= 14, FString::Printf(TEXT("blood drips: 10 s / 0.75 s = ~13 (%d)"), Drips));
	Check(TraumaAfterHeavy - TraumaBeforeClaw > 6.f, FString::Printf(TEXT("a heavy claw (26 of 100) leaves Trauma (+%.2f)"), TraumaAfterHeavy - TraumaBeforeClaw));
	Check(FMath::IsNearlyEqual(TraumaAfterLight, TraumaAfterHeavy, 0.001f), TEXT("a light claw (8 of 100) leaves none"));
	Check(FMath::IsNearlyEqual(FatigueAt600, 0.15f * 600.f * 0.37f, 6.f), FString::Printf(TEXT("Fatigue after 10 min at ~0.37 exertion is ~33 (%.1f)"), FatigueAt600));
	Check(FatigueAtEnd > FatigueAt600, FString::Printf(TEXT("Fatigue keeps climbing over the outing (%.1f at 30 min, symptomatic sickness adds on top)"), FatigueAtEnd));
	Check(TraumaAtEnd < 1.f, FString::Printf(TEXT("the first-aid kit cleared the Trauma (%.2f left)"), TraumaAtEnd));
	Check(FMath::IsNearlyEqual(Vit->GetEffectiveMaxHealth(), Vit->GetMaxHealth() - Vit->GetTrauma(), 0.001f), TEXT("EffectiveMaxHealth = MaxHealth - Trauma"));
	Check(Vit->GetFatigue() < FatigueAtEnd - 100.f || Vit->GetFatigue() < 1.f, FString::Printf(TEXT("the rest cleared Fatigue (%.1f -> %.1f)"), FatigueAtEnd, Vit->GetFatigue()));
	Check(FMath::IsNearlyEqual(Vit->GetStamina(), Vit->GetEffectiveMaxStamina(), 0.01f), TEXT("the rest refilled Stamina to its ceiling"));
	Check(Vit->GetInfection() > 0.f, FString::Printf(TEXT("a rest does not cure Infection (%.1f)"), Vit->GetInfection()));
	Check(Changes > 20, FString::Printf(TEXT("OnVitalChanged fired for the HUD (%d changes)"), Changes));

	// ---- 2. an untreated bite: the clock to a lethal Infection ------------------------------------------------------
	Line(TEXT("== 2. Untreated bite: Infection 25, bandaged, no cure, standing still =="));
	UMASurvivorAttributeSet* Doomed = MakeSet();
	int32 LethalCalls = 0;
	Doomed->OnInfectionLethal.AddLambda([&LethalCalls]() { ++LethalCalls; });
	Doomed->ApplyBite(5.f);
	Doomed->Bandage();
	float LethalAt = -1.f;
	for (int32 Minute = 0; Minute <= 30; ++Minute)
	{
		if (Minute % 5 == 0)
		{
			Line(FString::Printf(TEXT("  %2d min | Infection %.1f  Fatigue %.1f  EffectiveMaxStamina %.1f"), Minute, Doomed->GetInfection(), Doomed->GetFatigue(), Doomed->GetEffectiveMaxStamina()));
		}
		Run(Doomed, 60.f, 0.f);
		if (LethalAt < 0.f && LethalCalls > 0)
		{
			LethalAt = Minute + 1.f;
		}
	}
	Check(LethalCalls == 1, FString::Printf(TEXT("OnInfectionLethal fired once (%d)"), LethalCalls));
	Check(LethalAt > 24.f && LethalAt < 27.f, FString::Printf(TEXT("lethal at ~25 min (75 points at 0.05/s = 1500 s): %.0f min"), LethalAt));
	Check(Doomed->GetFatigue() > 5.f, FString::Printf(TEXT("symptoms (Infection over 50) add Fatigue while standing still (%.1f)"), Doomed->GetFatigue()));
	Doomed->ApplyPlagueCure(100.f);
	Check(Doomed->GetInfection() < 0.01f, TEXT("a full Plague cure clears Infection"));

	// ---- 3. the floors and the ceilings ----------------------------------------------------------------------------
	Line(TEXT("== 3. Five blasts of 40: Trauma and the Health ceiling =="));
	UMASurvivorAttributeSet* Blasted = MakeSet();
	for (int32 Blast = 1; Blast <= 5; ++Blast)
	{
		Blasted->ApplyWound(40.f, EMAWoundKind::Explosion);
		Line(FString::Printf(TEXT("  blast %d | %s"), Blast, *Blasted->DescribeVitals()));
	}
	Check(Blasted->GetEffectiveMaxHealth() >= 10.f - 0.001f, FString::Printf(TEXT("Trauma never takes the ceiling under the 10%% floor (%.1f)"), Blasted->GetEffectiveMaxHealth()));
	Check(Blasted->GetHealth() <= Blasted->GetEffectiveMaxHealth() + 0.001f, TEXT("Health follows the ceiling down"));
	Blasted->RestAtSafehouse(480.f);
	Check(Blasted->GetHealth() <= Blasted->GetEffectiveMaxHealth() + 0.001f, FString::Printf(TEXT("a rest heals Health only to the ceiling: %s"), *Blasted->DescribeVitals()));
	for (int32 Fatigued = 0; Fatigued < 5; ++Fatigued)
	{
		Blasted->AddFatigue(100.f);
	}
	Check(Blasted->GetEffectiveMaxStamina() >= 25.f - 0.001f && Blasted->GetStamina() <= Blasted->GetEffectiveMaxStamina() + 0.001f,
		FString::Printf(TEXT("Fatigue floors the Stamina ceiling at 25%% and Stamina follows (%.1f/%.1f)"), Blasted->GetStamina(), Blasted->GetEffectiveMaxStamina()));

	// ---- 4. open wounds do not heal in the rest, bile infects, bleeding can kill ------------------------------------
	Line(TEXT("== 4. Bile, an open wound and bleeding out =="));
	UMASurvivorAttributeSet* Wounded = MakeSet();
	Wounded->ApplyWound(4.f, EMAWoundKind::Bile);
	Check(FMath::IsNearlyEqual(Wounded->GetInfection(), 10.f, 0.01f) && Wounded->GetTrauma() < 0.001f, TEXT("bile: 10 Infection, light damage, no Trauma"));
	Wounded->ApplyBite(10.f);
	Run(Wounded, 5.f, 0.f);
	const float BeforeRest = Wounded->GetHealth();
	Wounded->RestAtSafehouse(100.f);
	Check(FMath::IsNearlyEqual(Wounded->GetHealth(), BeforeRest, 0.01f), TEXT("a rest does not heal Health while the wound bleeds"));
	Run(Wounded, 120.f, 0.f);
	Check(Wounded->GetHealth() < 0.01f && Wounded->IsBleeding(), FString::Printf(TEXT("unbandaged, it bleeds the survivor to 0: %s"), *Wounded->DescribeVitals()));

	for (AActor* Holder : TestActors)
	{
		if (IsValid(Holder))
		{
			Holder->Destroy();
		}
	}
	Line(FString::Printf(TEXT("CHECKS: %d passed, %d failed"), Passed, Failed));
	return Report;
}
void UMASurvivorAttributeSet::InitFromProfile(const FRolledSurvivor& Profile)
{
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(Profile.bMale);
	const float MaxHp = Preset ? Preset->BaseMaxHealth : 100.f;
	const float MaxStam = Preset ? Preset->BaseMaxStamina : 100.f;
	InitMaxHealth(MaxHp);
	InitHealth(MaxHp);
	InitMaxStamina(MaxStam);
	InitStamina(MaxStam);
	InitTrauma(0.f);
	InitFatigue(0.f);
	InitInfection(0.f);
	InitBleeding(0.f);
	BleedDripClock = 0.f;
	bLethalAnnounced = false;
	InitCardio(static_cast<float>(Profile.Cardio));
	InitWits(static_cast<float>(Profile.Wits));
	InitFighting(static_cast<float>(Profile.Fighting));
	InitShooting(static_cast<float>(Profile.Shooting));
}

void UMASurvivorAttributeSet::OnRep_Health(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Health, OldValue);
	BroadcastRep(GetHealthAttribute(), OldValue, Health);
}

void UMASurvivorAttributeSet::OnRep_MaxHealth(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, MaxHealth, OldValue);
	BroadcastRep(GetMaxHealthAttribute(), OldValue, MaxHealth);
}

void UMASurvivorAttributeSet::OnRep_Stamina(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Stamina, OldValue);
	BroadcastRep(GetStaminaAttribute(), OldValue, Stamina);
}

void UMASurvivorAttributeSet::OnRep_MaxStamina(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, MaxStamina, OldValue);
	BroadcastRep(GetMaxStaminaAttribute(), OldValue, MaxStamina);
}

void UMASurvivorAttributeSet::OnRep_Trauma(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Trauma, OldValue);
	BroadcastRep(GetTraumaAttribute(), OldValue, Trauma);
}

void UMASurvivorAttributeSet::OnRep_Fatigue(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Fatigue, OldValue);
	BroadcastRep(GetFatigueAttribute(), OldValue, Fatigue);
}

void UMASurvivorAttributeSet::OnRep_Infection(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Infection, OldValue);
	BroadcastRep(GetInfectionAttribute(), OldValue, Infection);
}

void UMASurvivorAttributeSet::OnRep_Bleeding(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Bleeding, OldValue);
	BroadcastRep(GetBleedingAttribute(), OldValue, Bleeding);
}

void UMASurvivorAttributeSet::OnRep_Cardio(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Cardio, OldValue);
}

void UMASurvivorAttributeSet::OnRep_Wits(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Wits, OldValue);
}

void UMASurvivorAttributeSet::OnRep_Fighting(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Fighting, OldValue);
}

void UMASurvivorAttributeSet::OnRep_Shooting(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Shooting, OldValue);
}
