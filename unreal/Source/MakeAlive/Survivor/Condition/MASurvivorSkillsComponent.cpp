#include "Survivor/Condition/MASurvivorSkillsComponent.h"

#include "AbilitySystemComponent.h"
#include "AbilitySystemInterface.h"
#include "GameFramework/Actor.h"
#include "Net/UnrealNetwork.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"

UMASurvivorSkillsComponent::UMASurvivorSkillsComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	SetIsReplicatedByDefault(true);
}

void UMASurvivorSkillsComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UMASurvivorSkillsComponent, CardioStars);
	DOREPLIFETIME(UMASurvivorSkillsComponent, WitsStars);
	DOREPLIFETIME(UMASurvivorSkillsComponent, FightingStars);
	DOREPLIFETIME(UMASurvivorSkillsComponent, ShootingStars);
	DOREPLIFETIME(UMASurvivorSkillsComponent, CardioXP);
	DOREPLIFETIME(UMASurvivorSkillsComponent, WitsXP);
	DOREPLIFETIME(UMASurvivorSkillsComponent, FightingXP);
	DOREPLIFETIME(UMASurvivorSkillsComponent, ShootingXP);
}

void UMASurvivorSkillsComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!bInitialized)
	{
		TryInitFromReadyProfile(); // cheap early-out once initialised or without a ready profile
	}
}

// ---- the curve (one place) ----------------------------------------------------------------------------------------

float UMASurvivorSkillsComponent::GetXPRequiredToNextStar(int32 CurrentStars)
{
	// XP to go from star N to N+1, N = 1..6. From 1 star: 100 XP to 2, and 3200 XP all the way to 7.
	// At the tuning awards that is roughly 17 melee hits or 10 searches for the first star, and a long grind after.
	static constexpr float Curve[] = { 100.f, 200.f, 350.f, 550.f, 800.f, 1200.f };
	const int32 Index = FMath::Clamp(CurrentStars, MinStars, MaxStars) - MinStars;
	return CurrentStars >= MaxStars ? 0.f : Curve[Index];
}

int32 UMASurvivorSkillsComponent::ClampStartingStars(int32 RolledStars)
{
	return FMath::Clamp(RolledStars, MinStars, MaxStars);
}

FString UMASurvivorSkillsComponent::GetSkillDisplayName(EMASurvivorSkill Skill)
{
	switch (Skill)
	{
	case EMASurvivorSkill::Cardio: return TEXT("Cardio");
	case EMASurvivorSkill::Wits: return TEXT("Wits");
	case EMASurvivorSkill::Fighting: return TEXT("Fighting");
	case EMASurvivorSkill::Shooting: return TEXT("Shooting");
	}
	return TEXT("Cardio");
}

// ---- spawn ----------------------------------------------------------------------------------------------------------

void UMASurvivorSkillsComponent::InitFromProfile(const FRolledSurvivor& Profile)
{
	const AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority())
	{
		return;
	}

	CardioStars = ClampStartingStars(Profile.Cardio);
	WitsStars = ClampStartingStars(Profile.Wits);
	FightingStars = ClampStartingStars(Profile.Fighting);
	ShootingStars = ClampStartingStars(Profile.Shooting);
	CardioXP = 0.f;
	WitsXP = 0.f;
	FightingXP = 0.f;
	ShootingXP = 0.f;
	bInitialized = true;

	// The caller seeds the GAS maxima from the preset base just before this (see the header), so the cap
	// bonuses applied here start from zero again even on a re-init.
	AppliedCardioBonus = 0.f;
	AppliedFightingBonus = 0.f;
	ApplyMaxBonusForStars(EMASurvivorSkill::Cardio, CardioStars);
	ApplyMaxBonusForStars(EMASurvivorSkill::Fighting, FightingStars);
	SyncAttributeStars();
}

bool UMASurvivorSkillsComponent::TryInitFromReadyProfile()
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

UMASurvivorAttributeSet* UMASurvivorSkillsComponent::FindAttributes() const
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

UAbilitySystemComponent* UMASurvivorSkillsComponent::FindAbilities() const
{
	const AActor* Owner = GetOwner();
	const IAbilitySystemInterface* Interface = Owner ? Cast<IAbilitySystemInterface>(Owner) : nullptr;
	return Interface ? Interface->GetAbilitySystemComponent() : nullptr;
}

bool UMASurvivorSkillsComponent::AddToAttribute(const FGameplayAttribute& Attribute, float Delta)
{
	if (FMath::IsNearlyZero(Delta, 1e-6f))
	{
		return true;
	}
	UAbilitySystemComponent* Abilities = FindAbilities();
	if (!Abilities)
	{
		return false; // no owning ability system: nothing to apply through (and GAS fatals on an unowned set)
	}
	Abilities->ApplyModToAttribute(Attribute, EGameplayModOp::Additive, Delta);
	return true;
}

void UMASurvivorSkillsComponent::ApplyMaxBonusForStars(EMASurvivorSkill Skill, int32 StarDelta)
{
	if (StarDelta == 0)
	{
		return;
	}
	if (Skill == EMASurvivorSkill::Cardio)
	{
		const float Bonus = CardioStaminaPerStar * static_cast<float>(StarDelta);
		if (AddToAttribute(UMASurvivorAttributeSet::GetMaxStaminaAttribute(), Bonus))
		{
			AppliedCardioBonus += Bonus;
			// The current value gains the same amount, so a spawn starts full at the boosted cap and a
			// level-up tops up (still clamped by the Fatigue ceiling in the attribute set).
			AddToAttribute(UMASurvivorAttributeSet::GetStaminaAttribute(), Bonus);
		}
	}
	else if (Skill == EMASurvivorSkill::Fighting)
	{
		const float Bonus = FightingHealthPerStar * static_cast<float>(StarDelta);
		if (AddToAttribute(UMASurvivorAttributeSet::GetMaxHealthAttribute(), Bonus))
		{
			AppliedFightingBonus += Bonus;
			AddToAttribute(UMASurvivorAttributeSet::GetHealthAttribute(), Bonus);
		}
	}
}

void UMASurvivorSkillsComponent::SyncAttributeStars()
{
	UMASurvivorAttributeSet* Attributes = FindAttributes();
	if (!Attributes)
	{
		return;
	}
	AddToAttribute(UMASurvivorAttributeSet::GetCardioAttribute(), static_cast<float>(CardioStars) - Attributes->GetCardio());
	AddToAttribute(UMASurvivorAttributeSet::GetWitsAttribute(), static_cast<float>(WitsStars) - Attributes->GetWits());
	AddToAttribute(UMASurvivorAttributeSet::GetFightingAttribute(), static_cast<float>(FightingStars) - Attributes->GetFighting());
	AddToAttribute(UMASurvivorAttributeSet::GetShootingAttribute(), static_cast<float>(ShootingStars) - Attributes->GetShooting());
}

// ---- XP -------------------------------------------------------------------------------------------------------------

int32& UMASurvivorSkillsComponent::StarsOf(EMASurvivorSkill Skill)
{
	switch (Skill)
	{
	case EMASurvivorSkill::Cardio: return CardioStars;
	case EMASurvivorSkill::Wits: return WitsStars;
	case EMASurvivorSkill::Fighting: return FightingStars;
	case EMASurvivorSkill::Shooting: return ShootingStars;
	}
	return CardioStars;
}

const int32& UMASurvivorSkillsComponent::StarsOf(EMASurvivorSkill Skill) const
{
	switch (Skill)
	{
	case EMASurvivorSkill::Cardio: return CardioStars;
	case EMASurvivorSkill::Wits: return WitsStars;
	case EMASurvivorSkill::Fighting: return FightingStars;
	case EMASurvivorSkill::Shooting: return ShootingStars;
	}
	return CardioStars;
}

float& UMASurvivorSkillsComponent::XPOf(EMASurvivorSkill Skill)
{
	switch (Skill)
	{
	case EMASurvivorSkill::Cardio: return CardioXP;
	case EMASurvivorSkill::Wits: return WitsXP;
	case EMASurvivorSkill::Fighting: return FightingXP;
	case EMASurvivorSkill::Shooting: return ShootingXP;
	}
	return CardioXP;
}

const float& UMASurvivorSkillsComponent::XPOf(EMASurvivorSkill Skill) const
{
	switch (Skill)
	{
	case EMASurvivorSkill::Cardio: return CardioXP;
	case EMASurvivorSkill::Wits: return WitsXP;
	case EMASurvivorSkill::Fighting: return FightingXP;
	case EMASurvivorSkill::Shooting: return ShootingXP;
	}
	return CardioXP;
}

bool UMASurvivorSkillsComponent::AddXP(EMASurvivorSkill Skill, float Amount)
{
	if (Amount <= 0.f || !TryInitFromReadyProfile())
	{
		return false; // clients, dead amounts and an uninitialised survivor bank nothing
	}
	int32& Stars = StarsOf(Skill);
	if (Stars >= MaxStars)
	{
		return false;
	}

	float& XP = XPOf(Skill);
	XP += Amount;
	while (Stars < MaxStars)
	{
		const float Required = GetXPRequiredToNextStar(Stars);
		if (XP < Required)
		{
			break;
		}
		XP -= Required;
		++Stars;
		ApplyMaxBonusForStars(Skill, 1);
		SyncAttributeStars();
		Multicast_SkillImproved(Skill, Stars);
	}
	if (Stars >= MaxStars)
	{
		XP = 0.f; // nothing more to bank toward
	}
	return true;
}

bool UMASurvivorSkillsComponent::AwardCardioSprint(float Seconds)
{
	return Seconds > 0.f && AddXP(EMASurvivorSkill::Cardio, Seconds * SprintXPPerSecond);
}

bool UMASurvivorSkillsComponent::AwardCardioClimb(float Seconds)
{
	return Seconds > 0.f && AddXP(EMASurvivorSkill::Cardio, Seconds * ClimbXPPerSecond);
}

bool UMASurvivorSkillsComponent::AwardCardioSwim(float Seconds)
{
	return Seconds > 0.f && AddXP(EMASurvivorSkill::Cardio, Seconds * SwimXPPerSecond);
}

bool UMASurvivorSkillsComponent::AwardSearchCompleted(bool bFastSearch)
{
	return AddXP(EMASurvivorSkill::Wits, bFastSearch ? FastSearchXP : SearchXP);
}

bool UMASurvivorSkillsComponent::AwardStealthKill()
{
	return AddXP(EMASurvivorSkill::Wits, StealthKillXP);
}

bool UMASurvivorSkillsComponent::AwardMeleeHit(bool bSevered, bool bKilled)
{
	float Amount = MeleeHitXP;
	if (bSevered)
	{
		Amount += MeleeSeverXP;
	}
	if (bKilled)
	{
		Amount += MeleeKillXP;
	}
	return AddXP(EMASurvivorSkill::Fighting, Amount);
}

bool UMASurvivorSkillsComponent::AwardShove(int32 TargetsPushed)
{
	return TargetsPushed > 0 && AddXP(EMASurvivorSkill::Fighting, static_cast<float>(TargetsPushed) * ShoveXPPerTarget);
}

bool UMASurvivorSkillsComponent::AwardShootingHit(bool bHeadshot)
{
	return AddXP(EMASurvivorSkill::Shooting, bHeadshot ? HeadshotXP : ShootingHitXP);
}

// ---- reads ----------------------------------------------------------------------------------------------------------

int32 UMASurvivorSkillsComponent::GetStars(EMASurvivorSkill Skill) const
{
	return StarsOf(Skill);
}

float UMASurvivorSkillsComponent::GetXP(EMASurvivorSkill Skill) const
{
	return XPOf(Skill);
}

float UMASurvivorSkillsComponent::GetXPToNext(EMASurvivorSkill Skill) const
{
	return GetXPRequiredToNextStar(GetStars(Skill));
}

float UMASurvivorSkillsComponent::GetProgressToNext(EMASurvivorSkill Skill) const
{
	const float Required = GetXPToNext(Skill);
	if (Required <= 0.f)
	{
		return 1.f; // at 7 stars there is no next star
	}
	return FMath::Clamp(GetXP(Skill) / Required, 0.f, 1.f);
}

FString UMASurvivorSkillsComponent::DescribeSkills() const
{
	auto One = [this](EMASurvivorSkill Skill) -> FString
	{
		return FString::Printf(TEXT("%s %d (%d/%d)"),
			*GetSkillDisplayName(Skill), GetStars(Skill),
			FMath::RoundToInt(GetXP(Skill)), FMath::RoundToInt(GetXPToNext(Skill)));
	};
	return FString::Printf(TEXT("%s  %s  %s  %s"),
		*One(EMASurvivorSkill::Cardio), *One(EMASurvivorSkill::Wits),
		*One(EMASurvivorSkill::Fighting), *One(EMASurvivorSkill::Shooting));
}

// ---- replication ----------------------------------------------------------------------------------------------------

void UMASurvivorSkillsComponent::OnRep_Skills()
{
	// Nothing to push: every effect getter derives from the replicated stars and XP, the GAS maxima replicate
	// with the attributes, and the improvement toast rides Multicast_SkillImproved (an OnRep here would also
	// fire for a late joiner's first replication).
}

void UMASurvivorSkillsComponent::Multicast_SkillImproved_Implementation(EMASurvivorSkill Skill, int32 NewStars)
{
	OnSkillImproved.Broadcast(Skill, NewStars);
}
