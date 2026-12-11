#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemComponent.h"
#include "AttributeSet.h"
#include "MASurvivorAttributes.generated.h"

struct FRolledSurvivor;

#ifndef ATTRIBUTE_ACCESSORS
#define ATTRIBUTE_ACCESSORS(ClassName, PropertyName) \
	GAMEPLAYATTRIBUTE_PROPERTY_GETTER(ClassName, PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_GETTER(PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_SETTER(PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_INITTER(PropertyName)
#endif

/**
 * Replicated GAS attributes for a survivor (S125): vitals plus the four rolled skills (stars, 0 to 5).
 */
UCLASS()
class MAKEALIVE_API UMASurvivorAttributeSet : public UAttributeSet
{
	GENERATED_BODY()

public:
	UMASurvivorAttributeSet();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PreAttributeChange(const FGameplayAttribute& Attribute, float& NewValue) override;
	virtual void PostGameplayEffectExecute(const FGameplayEffectModCallbackData& Data) override;

	/** Seeds vitals and skill attributes from a rolled survivor profile (authority). */
	void InitFromProfile(const FRolledSurvivor& Profile);

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Health)
	FGameplayAttributeData Health;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Health)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_MaxHealth)
	FGameplayAttributeData MaxHealth;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, MaxHealth)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Stamina)
	FGameplayAttributeData Stamina;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Stamina)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_MaxStamina)
	FGameplayAttributeData MaxStamina;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, MaxStamina)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Cardio)
	FGameplayAttributeData Cardio;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Cardio)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Wits)
	FGameplayAttributeData Wits;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Wits)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Fighting)
	FGameplayAttributeData Fighting;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Fighting)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Shooting)
	FGameplayAttributeData Shooting;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Shooting)

protected:
	UFUNCTION() void OnRep_Health(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_MaxHealth(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Stamina(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_MaxStamina(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Cardio(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Wits(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Fighting(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Shooting(const FGameplayAttributeData& OldValue);
};
