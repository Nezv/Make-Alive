// P045 (ZOM-11 / S045): the replicated GAS attributes of one zombie.
//
// Health, MaxHealth and MoveSpeed replicate (they drive the death, the health bar of a debug view and the animation's
// speed). Anger and the two attack damages are server-only: the zombie's AI and its attacks read them on the authority
// and no client ever needs them, so they cost no bandwidth.
#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemComponent.h"
#include "AttributeSet.h"
#include "MAZombieAttributeSet.generated.h"

class UMAZombieArchetypeData;

#ifndef ATTRIBUTE_ACCESSORS
#define ATTRIBUTE_ACCESSORS(ClassName, PropertyName) \
	GAMEPLAYATTRIBUTE_PROPERTY_GETTER(ClassName, PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_GETTER(PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_SETTER(PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_INITTER(PropertyName)
#endif

UCLASS()
class MAKEALIVE_API UMAZombieAttributeSet : public UAttributeSet
{
	GENERATED_BODY()

public:
	UMAZombieAttributeSet();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PreAttributeChange(const FGameplayAttribute& Attribute, float& NewValue) override;
	virtual void PostGameplayEffectExecute(const FGameplayEffectModCallbackData& Data) override;

	/**
	 * Gives every attribute the clean value of a freshly spawned zombie: MaxHealth and Health from the archetype, MoveSpeed its
	 * walk speed, Anger 0, the attack damages from the archetype. A null archetype (its DataAsset is not seeded) gives the
	 * built-in defaults (the Shambler's). Writes the values directly (Init*), for the constructor; the pawn's pool reset goes through the ability system instead (SetNumericAttributeBase), so the aggregators agree.
	 */
	void ResetToArchetype(const UMAZombieArchetypeData* Archetype);

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Zombie|Attributes", ReplicatedUsing = OnRep_Health)
	FGameplayAttributeData Health;
	ATTRIBUTE_ACCESSORS(UMAZombieAttributeSet, Health)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Zombie|Attributes", ReplicatedUsing = OnRep_MaxHealth)
	FGameplayAttributeData MaxHealth;
	ATTRIBUTE_ACCESSORS(UMAZombieAttributeSet, MaxHealth)

	/** Ground speed it moves at now, cm/s (walk or chase speed of its archetype, times the crawl scale of a lost leg). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Zombie|Attributes", ReplicatedUsing = OnRep_MoveSpeed)
	FGameplayAttributeData MoveSpeed;
	ATTRIBUTE_ACCESSORS(UMAZombieAttributeSet, MoveSpeed)

	/** 0 to 100, the AI's anger (SPECS 4.2). Server only, not replicated. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Zombie|Attributes")
	FGameplayAttributeData Anger;
	ATTRIBUTE_ACCESSORS(UMAZombieAttributeSet, Anger)

	/** Server only, not replicated. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Zombie|Attributes")
	FGameplayAttributeData BiteDamage;
	ATTRIBUTE_ACCESSORS(UMAZombieAttributeSet, BiteDamage)

	/** Server only, not replicated. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Zombie|Attributes")
	FGameplayAttributeData ClawDamage;
	ATTRIBUTE_ACCESSORS(UMAZombieAttributeSet, ClawDamage)

protected:
	UFUNCTION() void OnRep_Health(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_MaxHealth(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_MoveSpeed(const FGameplayAttributeData& OldValue);
};
