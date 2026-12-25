#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "MADoorSettings.generated.h"

class UMaterialInterface;

/** P377: how doors look, in DefaultGame.ini [/Script/MakeAlive.MADoorSettings] and Project Settings > Game > Doors. */
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Doors"))
class MAKEALIVE_API UMADoorSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	/** On every leaf without a mesh of its own. It reads the leaf's own space: a 1 m cube, X from the hinge, Z up. */
	UPROPERTY(Config, EditAnywhere, Category = "Doors")
	TSoftObjectPtr<UMaterialInterface> LeafMaterial;
};
