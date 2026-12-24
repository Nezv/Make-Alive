#include "Game/MASaveSurvivor.h"

#include "AbilitySystemComponent.h"
#include "Combat/MAMeleeCombatComponent.h"
#include "Data/MAWeaponData.h"
#include "Game/MASaveJson.h"
#include "Items/MAInventoryComponent.h"
#include "NightGunsComponent.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Condition/MAPlagueReanimationSubsystem.h"
#include "Survivor/Condition/MASurvivorSkillsComponent.h"
#include "Survivor/Condition/MASurvivorStressComponent.h"

// NightGuns keeps the rounds and the silencers private and has no way to hand them out. Read here through the
// standard's one door (an explicit instantiation may name a private member) until the plugin grows a save/load of
// its own; a change to these members stops the compile, it does not lose ammunition quietly.
#include "../../../Plugins/NightGuns/Source/NightGuns/Private/GunRules.h"

DEFINE_LOG_CATEGORY_STATIC(LogMASaveSurvivor, Log, All);

namespace MASaveGunAccess
{
	template <typename TTag, typename TTag::Type Member>
	struct TOpen
	{
		friend typename TTag::Type Get(TTag) { return Member; }
	};
	struct FState
	{
		using Type = TSharedPtr<NightGuns::FWeaponState> UNightGunsComponent::*;
		friend Type Get(FState);
	};
	struct FOwned
	{
		using Type = bool (UNightGunsComponent::*)[NightGuns::NumGuns];
		friend Type Get(FOwned);
	};
	struct FFitted
	{
		using Type = bool (UNightGunsComponent::*)[NightGuns::NumGuns];
		friend Type Get(FFitted);
	};
	template struct TOpen<FState, &UNightGunsComponent::State>;
	template struct TOpen<FOwned, &UNightGunsComponent::bOwnSilencer>;
	template struct TOpen<FFitted, &UNightGunsComponent::bFitted>;
}

namespace
{
	const TCHAR* SkillProperties[] = { TEXT("CardioStars"), TEXT("WitsStars"), TEXT("FightingStars"), TEXT("ShootingStars"),
		TEXT("CardioXP"), TEXT("WitsXP"), TEXT("FightingXP"), TEXT("ShootingXP") };

	/** A replicated number a component keeps private, by its name. */
	void SaveProperty(const UObject& Object, const TCHAR* Name, FJsonObject& Out)
	{
		if (const FNumericProperty* Property = FindFProperty<FNumericProperty>(Object.GetClass(), Name))
		{
			const void* Value = Property->ContainerPtrToValuePtr<void>(&Object);
			Out.SetNumberField(Name, Property->IsFloatingPoint() ? Property->GetFloatingPointPropertyValue(Value)
				: static_cast<double>(Property->GetSignedIntPropertyValue(Value)));
			return;
		}
		UE_LOG(LogMASaveSurvivor, Error, TEXT("SAVE %s has no number %s"), *Object.GetClass()->GetName(), Name);
	}

	void LoadProperty(UObject& Object, const TCHAR* Name, const FJsonObject& In)
	{
		double Saved = 0.0;
		const FNumericProperty* Property = FindFProperty<FNumericProperty>(Object.GetClass(), Name);
		if (!Property || !In.TryGetNumberField(Name, Saved))
		{
			UE_LOG(LogMASaveSurvivor, Warning, TEXT("SAVE %s not restored: %s"), Name, Property ? TEXT("not in the save") : TEXT("no such number"));
			return;
		}
		void* Value = Property->ContainerPtrToValuePtr<void>(&Object);
		if (Property->IsFloatingPoint())
		{
			Property->SetFloatingPointPropertyValue(Value, Saved);
		}
		else
		{
			Property->SetIntPropertyValue(Value, static_cast<int64>(FMath::RoundToInt(Saved)));
		}
	}

	/** Every attribute, the ceilings first: what is set under them is clamped to them. */
	TArray<FProperty*> Attributes()
	{
		const TCHAR* First[] = { TEXT("MaxHealth"), TEXT("MaxStamina"), TEXT("Trauma"), TEXT("Fatigue") };
		TArray<FProperty*> Out;
		for (const TCHAR* Name : First)
		{
			if (FProperty* Property = FindFProperty<FProperty>(UMASurvivorAttributeSet::StaticClass(), Name))
			{
				Out.Add(Property);
			}
		}
		for (TFieldIterator<FStructProperty> It(UMASurvivorAttributeSet::StaticClass()); It; ++It)
		{
			if (It->Struct->IsChildOf(FGameplayAttributeData::StaticStruct()))
			{
				Out.AddUnique(*It);
			}
		}
		return Out;
	}

	FName WeaponIdOf(const UMAWeaponData* Weapon)
	{
		return !Weapon ? NAME_None : Weapon->WeaponId.IsNone() ? Weapon->GetFName() : Weapon->WeaponId;
	}

	/** The survivor's own cycle (V), asked for each place in turn until it holds the saved weapon. */
	void EquipMelee(ASurvivorCharacter& Survivor, FName Weapon)
	{
		UFunction* Equip = Survivor.FindFunction(TEXT("Server_EquipMeleeByIndex"));
		const UMAMeleeCombatComponent* Melee = Survivor.GetMelee();
		if (!Equip || !Melee)
		{
			UE_LOG(LogMASaveSurvivor, Error, TEXT("SAVE cannot equip %s: no Server_EquipMeleeByIndex"), *Weapon.ToString());
			return;
		}
		for (int32 Index = 0; Index < 16; ++Index)
		{
			int32 Param = Index;
			Survivor.ProcessEvent(Equip, &Param);
			if (WeaponIdOf(Melee->GetEquippedWeapon()) == Weapon)
			{
				return;
			}
		}
		int32 Bare = -1;
		Survivor.ProcessEvent(Equip, &Bare);
		UE_LOG(LogMASaveSurvivor, Warning, TEXT("SAVE no melee weapon %s any more: bare hands"), *Weapon.ToString());
	}
}

void MASaveSurvivor::Gather(ASurvivorCharacter& Survivor, FJsonObject& Out)
{
	Out.SetField(TEXT("profile"), MASaveJson::Struct(Survivor.GetProfile()));
	Out.SetStringField(TEXT("name"), Survivor.GetProfile().FullName());

	const TSharedRef<FJsonObject> Vitals = MakeShared<FJsonObject>();
	const UMASurvivorAttributeSet* Set = Survivor.GetAttributes();
	for (FProperty* Property : Attributes())
	{
		if (Set)
		{
			Vitals->SetNumberField(Property->GetName(), Survivor.GetAbilitySystemComponent()->GetNumericAttributeBase(FGameplayAttribute(Property)));
		}
	}
	Out.SetObjectField(TEXT("vitals"), Vitals);

	if (const UMAPlagueReanimationSubsystem* Plague = UMAPlagueReanimationSubsystem::Get(Survivor.GetWorld()); Plague && Plague->HasPlagueFever(&Survivor))
	{
		Out.SetNumberField(TEXT("fever"), Plague->GetPlagueFeverSecondsRemaining(&Survivor));
	}

	if (const UMASurvivorSkillsComponent* Skills = Survivor.GetSkills())
	{
		const TSharedRef<FJsonObject> Kept = MakeShared<FJsonObject>();
		for (const TCHAR* Name : SkillProperties)
		{
			SaveProperty(*Skills, Name, *Kept);
		}
		Out.SetObjectField(TEXT("skills"), Kept);
	}
	if (const UMASurvivorStressComponent* Stress = Survivor.GetStressComponent())
	{
		Out.SetNumberField(TEXT("stress"), Stress->GetStress());
	}
	if (const UMAInventoryComponent* Pack = Survivor.GetInventory())
	{
		MASaveJson::SetStructs(Out, TEXT("pack"), Pack->GetItems());
	}
	if (const UMAMeleeCombatComponent* Melee = Survivor.GetMelee(); Melee && Melee->GetEquippedWeapon())
	{
		Out.SetStringField(TEXT("melee"), WeaponIdOf(Melee->GetEquippedWeapon()).ToString());
	}
}

bool MASaveSurvivor::Apply(ASurvivorCharacter& Survivor, const FJsonObject& In)
{
	FRolledSurvivor Profile;
	if (!MASaveJson::ReadStruct(MASaveJson::Text(In, TEXT("profile")), Profile))
	{
		UE_LOG(LogMASaveSurvivor, Error, TEXT("SAVE a survivor's profile cannot be read"));
		return false;
	}
	Survivor.SetSurvivorProfile(Profile); // looks, clothes, traits, persona, and the attributes, skills and mind it seeds

	const TSharedPtr<FJsonObject>* Vitals = nullptr;
	UAbilitySystemComponent* Ability = Survivor.GetAbilitySystemComponent();
	if (Ability && In.TryGetObjectField(TEXT("vitals"), Vitals))
	{
		for (FProperty* Property : Attributes())
		{
			double Value = 0.0;
			if ((*Vitals)->TryGetNumberField(Property->GetName(), Value))
			{
				Ability->SetNumericAttributeBase(FGameplayAttribute(Property), static_cast<float>(Value));
			}
		}
	}

	// the fever starts again, then runs on to where it was (the saved MaxHealth is the drained one)
	double Remaining = 0.0;
	if (UMAPlagueReanimationSubsystem* Plague = UMAPlagueReanimationSubsystem::Get(Survivor.GetWorld());
		Plague && In.TryGetNumberField(TEXT("fever"), Remaining) && Survivor.GetAttributes())
	{
		const float Elapsed = FMath::Clamp(Plague->FeverDurationSeconds - static_cast<float>(Remaining), 0.f, Plague->FeverDurationSeconds - 1.f);
		const float Drained = Survivor.GetAttributes()->GetMaxHealth();
		const float Share = 1.f - Plague->FeverMaxHealthDrainShare * Elapsed / Plague->FeverDurationSeconds;
		const float Health = Survivor.GetAttributes()->GetHealth();
		Ability->SetNumericAttributeBase(UMASurvivorAttributeSet::GetMaxHealthAttribute(), Drained / FMath::Max(Share, 0.05f));
		if (Plague->StartPlagueFever(&Survivor))
		{
			Plague->Tick(Elapsed);
			Ability->SetNumericAttributeBase(UMASurvivorAttributeSet::GetHealthAttribute(), Health);
		}
		else
		{
			Ability->SetNumericAttributeBase(UMASurvivorAttributeSet::GetMaxHealthAttribute(), Drained);
		}
	}

	const TSharedPtr<FJsonObject>* Skills = nullptr;
	if (UMASurvivorSkillsComponent* Component = Survivor.GetSkills(); Component && In.TryGetObjectField(TEXT("skills"), Skills))
	{
		for (const TCHAR* Name : SkillProperties)
		{
			LoadProperty(*Component, Name, **Skills);
		}
	}
	if (UMASurvivorStressComponent* Stress = Survivor.GetStressComponent())
	{
		double Value = MASaveJson::Number(In, TEXT("stress"));
		const TSharedRef<FJsonObject> Kept = MakeShared<FJsonObject>();
		Kept->SetNumberField(TEXT("Stress"), Value);
		LoadProperty(*Stress, TEXT("Stress"), *Kept);
	}
	if (UMAInventoryComponent* Pack = Survivor.GetInventory())
	{
		for (const FMAInventoryItem& Item : TArray<FMAInventoryItem>(Pack->GetItems()))
		{
			Pack->RemoveItem(Item.ItemId, Item.Quantity);
		}
		for (const FMAInventoryItem& Item : MASaveJson::Structs<FMAInventoryItem>(In, TEXT("pack")))
		{
			Pack->AddItem(Item.ItemId, Item.DisplayName, Item.Quantity);
		}
	}
	if (const FString Weapon = MASaveJson::Text(In, TEXT("melee")); !Weapon.IsEmpty())
	{
		EquipMelee(Survivor, FName(*Weapon));
	}
	return true;
}

UNightGunsComponent* MASaveSurvivor::Guns(const ASurvivorCharacter& Survivor)
{
	return Survivor.FindComponentByClass<UNightGunsComponent>();
}

TSharedPtr<FJsonObject> MASaveSurvivor::GatherGuns(UNightGunsComponent& Component)
{
	const TSharedPtr<NightGuns::FWeaponState>& State = Component.*Get(MASaveGunAccess::FState());
	if (!State.IsValid())
	{
		return nullptr;
	}
	auto Numbers = [](const int32* Values, int32 Count)
	{
		TArray<TSharedPtr<FJsonValue>> Out;
		for (int32 I = 0; I < Count; ++I)
		{
			Out.Add(MakeShared<FJsonValueNumber>(Values[I]));
		}
		return Out;
	};
	const TSharedRef<FJsonObject> Out = MakeShared<FJsonObject>();
	Out->SetNumberField(TEXT("current"), State->Current);
	Out->SetArrayField(TEXT("rounds"), Numbers(State->Rounds, UE_ARRAY_COUNT(State->Rounds)));
	Out->SetArrayField(TEXT("reserve"), Numbers(State->Reserve, UE_ARRAY_COUNT(State->Reserve)));
	Out->SetArrayField(TEXT("mode"), Numbers(State->ModeAt, UE_ARRAY_COUNT(State->ModeAt)));
	int32 Owned = 0, Fitted = 0;
	for (int32 I = 0; I < NightGuns::NumGuns; ++I)
	{
		Owned |= (Component.*Get(MASaveGunAccess::FOwned()))[I] ? 1 << I : 0;
		Fitted |= (Component.*Get(MASaveGunAccess::FFitted()))[I] ? 1 << I : 0;
	}
	Out->SetNumberField(TEXT("silencers"), Owned);
	Out->SetNumberField(TEXT("fitted"), Fitted);
	Out->SetBoolField(TEXT("holstered"), Component.IsHolstered());
	Out->SetBoolField(TEXT("drawn"), Component.IsDrawn());
	return Out;
}

bool MASaveSurvivor::ApplyGuns(UNightGunsComponent& Component, const FJsonObject& In)
{
	const TSharedPtr<NightGuns::FWeaponState>& State = Component.*Get(MASaveGunAccess::FState());
	if (!State.IsValid() || !Component.HasBegunPlay())
	{
		return false;
	}
	auto Read = [&In](const TCHAR* Name, int32* Values, int32 Count)
	{
		const TArray<TSharedPtr<FJsonValue>>* Saved = nullptr;
		if (In.TryGetArrayField(Name, Saved))
		{
			for (int32 I = 0; I < FMath::Min(Count, Saved->Num()); ++I)
			{
				Values[I] = static_cast<int32>((*Saved)[I]->AsNumber());
			}
		}
	};
	Read(TEXT("rounds"), State->Rounds, UE_ARRAY_COUNT(State->Rounds));
	Read(TEXT("reserve"), State->Reserve, UE_ARRAY_COUNT(State->Reserve));
	Read(TEXT("mode"), State->ModeAt, UE_ARRAY_COUNT(State->ModeAt));
	const int32 Owned = static_cast<int32>(MASaveJson::Number(In, TEXT("silencers")));
	const int32 Fitted = static_cast<int32>(MASaveJson::Number(In, TEXT("fitted")));
	for (int32 I = 0; I < NightGuns::NumGuns; ++I)
	{
		(Component.*Get(MASaveGunAccess::FOwned()))[I] = (Owned >> I) & 1;
		(Component.*Get(MASaveGunAccess::FFitted()))[I] = (Fitted >> I) & 1;
	}
	Component.SelectGun(FMath::Clamp(static_cast<int32>(MASaveJson::Number(In, TEXT("current"))), 0, NightGuns::NumGuns - 1));
	Component.ToggleSilencer(); // twice: the silencer on the gun in hand is drawn anew
	Component.ToggleSilencer();
	Component.SetDrawn(MASaveJson::Flag(In, TEXT("drawn"))); // P372: in the hands or put away; picking the gun above drew it
	Component.SetHolstered(MASaveJson::Flag(In, TEXT("holstered")));
	return true;
}
