#include "Zombies/Body/MAZombieAttributeSet.h"

#include "Data/MAZombieData.h"
#include "GameplayEffectExtension.h"
#include "Net/UnrealNetwork.h"

UMAZombieAttributeSet::UMAZombieAttributeSet()
{
	ResetToArchetype(nullptr);
}

void UMAZombieAttributeSet::ResetToArchetype(const UMAZombieArchetypeData* Archetype)
{
	// The built-in defaults are UMAZombieArchetypeData's own member defaults, so a missing asset and a default asset agree.
	const float Max = Archetype ? Archetype->MaxHealth : 100.f;
	InitMaxHealth(Max);
	InitHealth(Max);
	InitMoveSpeed(Archetype ? Archetype->WalkSpeed : 90.f);
	InitAnger(0.f);
	InitBiteDamage(Archetype ? Archetype->BiteDamage : 15.f);
	InitClawDamage(Archetype ? Archetype->ClawDamage : 10.f);
}

void UMAZombieAttributeSet::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME_CONDITION_NOTIFY(UMAZombieAttributeSet, Health, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMAZombieAttributeSet, MaxHealth, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMAZombieAttributeSet, MoveSpeed, COND_None, REPNOTIFY_Always);
}

void UMAZombieAttributeSet::PreAttributeChange(const FGameplayAttribute& Attribute, float& NewValue)
{
	Super::PreAttributeChange(Attribute, NewValue);

	if (Attribute == GetHealthAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, GetMaxHealth());
	}
	else if (Attribute == GetMoveSpeedAttribute())
	{
		NewValue = FMath::Max(NewValue, 0.f);
	}
	else if (Attribute == GetAngerAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, 100.f);
	}
}

void UMAZombieAttributeSet::PostGameplayEffectExecute(const FGameplayEffectModCallbackData& Data)
{
	Super::PostGameplayEffectExecute(Data);

	if (Data.EvaluatedData.Attribute == GetHealthAttribute())
	{
		SetHealth(FMath::Clamp(GetHealth(), 0.f, GetMaxHealth()));
	}
	else if (Data.EvaluatedData.Attribute == GetAngerAttribute())
	{
		SetAnger(FMath::Clamp(GetAnger(), 0.f, 100.f));
	}
}

void UMAZombieAttributeSet::OnRep_Health(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMAZombieAttributeSet, Health, OldValue);
}

void UMAZombieAttributeSet::OnRep_MaxHealth(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMAZombieAttributeSet, MaxHealth, OldValue);
}

void UMAZombieAttributeSet::OnRep_MoveSpeed(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMAZombieAttributeSet, MoveSpeed, OldValue);
}
