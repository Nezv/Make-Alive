#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "AcousticsJoin.generated.h"

class UGunSoundSubsystem;

/** StreetAcoustics (S090) joined to the game: the gun sounds' audio components take their street / room / stairwell
 *  reverb and wall muffling the moment they start (footsteps, voices and anything else with an audio component are found
 *  by StreetAcoustics itself on its next tick). `MA.Acoustics 0|1` turns the reverb and the muffling off and on.
 *  Made on the street only (never the menu), and only where the MakeAlive module sees the StreetAcoustics module
 *  (P012 adds it to MakeAlive.Build.cs); without it this is an empty shell that is not created. */
UCLASS()
class UAcousticsJoinSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	/** Lets go of the gun sounds' delegate before the map goes. */
	virtual void Deinitialize() override;

private:
	void Push(bool bOn);

	FDelegateHandle SoundHandle;
	TWeakObjectPtr<UGunSoundSubsystem> Sounds;
	int32 Adopted = 0;
	int32 Applied = -1; // the last MA.Acoustics value pushed to StreetAcoustics
};
