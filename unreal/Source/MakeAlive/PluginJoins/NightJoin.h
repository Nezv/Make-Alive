#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "NightGunsEvents.h"
#include "NightJoin.generated.h"

/** The night's plugins joined (S097): at the start of the street it is night with the lamps on (S089), and the
 *  gun events of the guns (S095) are passed on to the gun sounds (S096). It is not made in the menu. */
UCLASS()
class UNightJoin : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;

	/** One gun event of the guns, told to the gun sounds. */
	UFUNCTION() void Heard(const FNightGunEvent& Event);

	virtual void Deinitialize() override;

private:
	int32 Told = 0, Played = 0; // gun events passed on, sounds that started
};
