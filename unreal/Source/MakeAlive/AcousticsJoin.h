#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "AcousticsJoin.generated.h"

class AActor;
class UAudioComponent;
class UGunSoundSubsystem;
class USceneComponent;
class USoundBase;
class USoundWave;
class UMASurvivorStressComponent;

/** StreetAcoustics (S090) joined to the game: every audible world sound goes through the street / room / stairwell
 *  reverb and wall muffling, spatialized in 3D around the listener. Gun sounds are handed over the moment they
 *  start; gameplay foley that has no imported asset (footsteps, gunless doors, impacts, and the survivor voice
 *  barks until P198 imports the banks) is synthesized here and played as a spatial sound through the same path,
 *  so the street is audible without dead air and stops doubling a bank the moment it is imported.
 *  `MA.Acoustics 0|1` turns the reverb and the muffling off and on; `MA.Acoustics.Foley 0|1` turns the fallback
 *  foley cues off and on. Made in every running game world, never in the menu. */
UCLASS()
class UAcousticsJoinSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	/** Lets go of the gun sounds' and walkers' delegates before the map goes. */
	virtual void Deinitialize() override;

	/** Play an existing sound as a 3D spatial sound in the street acoustics (attenuated around the listener, with
	 *  the place's reverb and wall muffling from its first sample). Returns the component, or nullptr with no sound. */
	UFUNCTION(BlueprintCallable, Category = "Acoustics")
	UAudioComponent* PlaySpatialSound(USoundBase* Sound, const FVector& Location, float Volume = 1.f, float Pitch = 1.f,
		float InnerRadiusCm = 150.f, float FalloffCm = 4000.f);

	/** Play a spatial sound on a moving component (a survivor's voice on their body, a radio in a car). */
	UFUNCTION(BlueprintCallable, Category = "Acoustics")
	UAudioComponent* PlaySpatialSoundAttached(USoundBase* Sound, USceneComponent* AttachTo, float Volume = 1.f, float Pitch = 1.f,
		float InnerRadiusCm = 150.f, float FalloffCm = 4000.f);

private:
	void Push(bool bOn);
	/** Synthesize a one-shot PCM cue, spawn it at Location as a spatial sound and keep the wave alive while it plays. */
	UAudioComponent* PlayProcedural(const TArray<int16>& Pcm, const FVector& Location, float Volume, float Pitch,
		float InnerRadiusCm, float FalloffCm);
	bool HasFootstepBank(uint8 Set);
	bool HasVoiceBanks();
	void ScanVoices();
	void PlayVoiceFallback(UMASurvivorStressComponent* Stress, FName VoiceBankId, FName LineId);
	/** FLASH-01: keep the acoustic bus's openings in step with open/broken doors and shattered windows. */
	void SyncAcousticOpenings();
	void ClearAcousticOpenings();

	struct FAcousticOpening
	{
		TWeakObjectPtr<AActor> Actor;
		int32 Handle = 0;
	};
	TArray<FAcousticOpening> AcousticOpenings;
	double NextOpeningScan = 0.0;

	struct FVoiceBinding
	{
		TWeakObjectPtr<UMASurvivorStressComponent> Component;
		FDelegateHandle Handle;
	};
	TArray<FVoiceBinding> VoiceBindings;
	TMap<TWeakObjectPtr<UMASurvivorStressComponent>, double> NextVoiceTime;
	TMap<uint8, bool> FootstepBankPresent;
	int8 VoiceBankState = 0; // 0 unknown, 1 banks imported, -1 none
	UPROPERTY() TArray<TObjectPtr<USoundWave>> GeneratedWaves;
	FDelegateHandle FootstepHandle;
	FDelegateHandle BusHandle;
	double NextVoiceScan = 0.0;
	int32 GeneratedCount = 0;

	FDelegateHandle SoundHandle;
	TWeakObjectPtr<UGunSoundSubsystem> Sounds;
	int32 Adopted = 0;
	int32 Applied = -1; // the last MA.Acoustics value pushed to StreetAcoustics
};
