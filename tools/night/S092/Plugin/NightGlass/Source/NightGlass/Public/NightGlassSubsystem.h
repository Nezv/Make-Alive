#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Subsystems/WorldSubsystem.h"
#include "NightGlassSubsystem.generated.h"

class UMeshComponent;
class UMaterialInterface;

/** Gives meshes their glass and gun materials, by material slot name. No other plugin has to know about this one:
 *  every game world dresses what it holds, and whatever is spawned later. */
UCLASS()
class NIGHTGLASS_API UNightGlassSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;

	/** Dress one mesh component. Safe to call again, and for meshes made at run time. Returns the slots changed. */
	int32 Dress(UMeshComponent* Component);
	/** Dress every mesh of one actor. */
	int32 DressActor(AActor* Actor);
	/** Put the original materials back (for before/after comparisons). */
	void Undress();
	void DressAll();

private:
	UMaterialInterface* Material(const TCHAR* Name);

	UPROPERTY() TMap<FName, TObjectPtr<UMaterialInterface>> Materials;
	TMap<TWeakObjectPtr<UMeshComponent>, TMap<int32, TWeakObjectPtr<UMaterialInterface>>> Before;
	TArray<TWeakObjectPtr<AActor>> Pending;
	FDelegateHandle Spawned;
};

UCLASS()
class NIGHTGLASS_API UNightGlassLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** For a mesh whose materials are set after it was spawned (a gun loaded at run time). */
	UFUNCTION(BlueprintCallable, Category = "NightGlass")
	static int32 DressMesh(UMeshComponent* Component);
};
