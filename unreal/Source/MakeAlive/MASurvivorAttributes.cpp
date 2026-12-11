#include "MASurvivorAttributes.h"

#include "Data/MADataRegistry.h"
#include "Data/MASurvivorData.h"
#include "Dice.h"
#include "GameplayEffectExtension.h"
#include "Net/UnrealNetwork.h"

UMASurvivorAttributeSet::UMASurvivorAttributeSet()
{
	InitMaxHealth(100.f);
	InitHealth(100.f);
	InitMaxStamina(100.f);
	InitStamina(100.f);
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
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Cardio, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Wits, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Fighting, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(UMASurvivorAttributeSet, Shooting, COND_None, REPNOTIFY_Always);
}

void UMASurvivorAttributeSet::PreAttributeChange(const FGameplayAttribute& Attribute, float& NewValue)
{
	Super::PreAttributeChange(Attribute, NewValue);

	if (Attribute == GetHealthAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, GetMaxHealth());
	}
	else if (Attribute == GetStaminaAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, GetMaxStamina());
	}
}

void UMASurvivorAttributeSet::PostGameplayEffectExecute(const FGameplayEffectModCallbackData& Data)
{
	Super::PostGameplayEffectExecute(Data);

	if (Data.EvaluatedData.Attribute == GetHealthAttribute())
	{
		SetHealth(FMath::Clamp(GetHealth(), 0.f, GetMaxHealth()));
	}
	else if (Data.EvaluatedData.Attribute == GetStaminaAttribute())
	{
		SetStamina(FMath::Clamp(GetStamina(), 0.f, GetMaxStamina()));
	}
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
	InitCardio(static_cast<float>(Profile.Cardio));
	InitWits(static_cast<float>(Profile.Wits));
	InitFighting(static_cast<float>(Profile.Fighting));
	InitShooting(static_cast<float>(Profile.Shooting));
}

void UMASurvivorAttributeSet::OnRep_Health(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Health, OldValue);
}

void UMASurvivorAttributeSet::OnRep_MaxHealth(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, MaxHealth, OldValue);
}

void UMASurvivorAttributeSet::OnRep_Stamina(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, Stamina, OldValue);
}

void UMASurvivorAttributeSet::OnRep_MaxStamina(const FGameplayAttributeData& OldValue)
{
	GAMEPLAYATTRIBUTE_REPNOTIFY(UMASurvivorAttributeSet, MaxStamina, OldValue);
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
