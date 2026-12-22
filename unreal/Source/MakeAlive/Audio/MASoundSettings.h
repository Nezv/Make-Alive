// P353: sound slots. A sound of the game is a name ("DoorOpen"); what it plays is a line in DefaultGame.ini
// [/Script/MakeAlive.MASoundSettings], so a sound is added or changed without C++. Code says MASound::Play(this, TEXT("DoorOpen"), At).
// The WAVs a line names are imported by tools/P353_SoundSlots_WaveOne/import_sounds.py.
// What zombies hear is another thing: UMAAcousticSubsystem.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "MASoundSettings.generated.h"

class USceneComponent;
class USoundBase;

/** One named sound. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMASoundSlot
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Sound")
	FName Name;

	/** One is picked at random each time, never the same twice in a row. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Sound")
	TArray<TSoftObjectPtr<USoundBase>> Sounds;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Sound", meta = (ClampMin = "0"))
	float Volume = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Sound", meta = (ClampMin = "0.1"))
	float PitchMin = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Sound", meta = (ClampMin = "0.1"))
	float PitchMax = 1.f;

	/** Full volume inside this. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Sound", meta = (ClampMin = "0", Units = "m"))
	float InnerMeters = 1.5f;

	/** Fades to nothing over this far past InnerMeters. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Sound", meta = (ClampMin = "1", Units = "m"))
	float FalloffMeters = 35.f;
};

/** DefaultGame.ini [/Script/MakeAlive.MASoundSettings] and Project Settings > Game > Sounds. */
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Sounds"))
class MAKEALIVE_API UMASoundSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	UPROPERTY(Config, EditAnywhere, Category = "Sounds")
	TArray<FMASoundSlot> Slots;

	virtual FName GetCategoryName() const override { return TEXT("Game"); }

	const FMASoundSlot* FindSlot(FName Name) const;
};

/** Plays slots on this machine, in the street's acoustics (reverb, muffled behind walls). Call it where the event
 *  happens on every machine (an OnRep or a multicast). On a dedicated server it does nothing. An unknown slot is one
 *  Error, a missing sound one Warning, then quiet. (UMASoundSubsystem does the work.) */
namespace MASound
{
	MAKEALIVE_API void Play(const UObject* World, FName Slot, const FVector& At);
	/** Follows AttachTo. */
	MAKEALIVE_API void PlayAttached(USceneComponent* AttachTo, FName Slot);
	/** Plays the slot's sounds one after another on AttachTo until StopLoop (or AttachTo goes). */
	MAKEALIVE_API void StartLoop(USceneComponent* AttachTo, FName Slot);
	MAKEALIVE_API void StopLoop(USceneComponent* AttachTo, FName Slot);
}
