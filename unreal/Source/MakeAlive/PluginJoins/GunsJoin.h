// P365: the guns (plugin NightGuns) joined to the game: the reload clips, and a shot's kick to the camera.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "Subsystems/WorldSubsystem.h"
#include "GunsJoin.generated.h"

class UAnimSequence;
class UNightGunsComponent;

/** [/Script/MakeAlive.MAGunsSettings] in DefaultGame.ini. */
UCLASS(Config = Game, DefaultConfig)
class UMAGunsSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	/** Mannequin clips whose shoulders and head a reload borrows; the hands are placed on each gun by the plugin. */
	UPROPERTY(Config, EditAnywhere, Category = "MakeAlive|Guns")
	TSoftObjectPtr<UAnimSequence> ReloadClipRifle;

	UPROPERTY(Config, EditAnywhere, Category = "MakeAlive|Guns")
	TSoftObjectPtr<UAnimSequence> ReloadClipPistol;
};

/** Finds the local player's guns and hands them what only the game knows. */
UCLASS()
class UGunsJoin : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UGunsJoin, STATGROUP_Tickables); }

private:
	TWeakObjectPtr<UNightGunsComponent> Joined;
};
