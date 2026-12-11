#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "StreetAcousticsSubsystem.generated.h"

class UAudioComponent;
class UAudioImpulseResponse;
class USoundSubmix;
class USubmixEffectConvolutionReverbPreset;

/** The kinds of place that sound different. */
UENUM(BlueprintType)
enum class EAcousticSpace : uint8
{
	OpenStreet,
	BetweenBuildings,
	Room,
	Stairwell,
	Roof
};

/** What a point has around it, measured with traces against the world's collision. */
USTRUCT(BlueprintType)
struct STREETACOUSTICS_API FAcousticProbe
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Acoustics") float Roofed = 0.f;      // share of upward rays stopped within 9 m
	UPROPERTY(BlueprintReadOnly, Category = "Acoustics") float Sky = 1.f;         // share of upward rays that hit nothing
	UPROPERTY(BlueprintReadOnly, Category = "Acoustics") float NearMedian = 40.f; // metres, level rays
	UPROPERTY(BlueprintReadOnly, Category = "Acoustics") float Slanted = 0.f;     // share of hits on a slope: stair flights
	UPROPERTY(BlueprintReadOnly, Category = "Acoustics") float FloorZ = 0.f;      // metres, what is under the point

	/** One weight per EAcousticSpace, adding to 1: soft at the edges, so doorways cross-fade. */
	float Weights[5] = { 1.f, 0.f, 0.f, 0.f, 0.f };
	EAcousticSpace Strongest() const;
};

/** What stands between the ear and a sound. */
USTRUCT(BlueprintType)
struct STREETACOUSTICS_API FAcousticOcclusion
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Acoustics") int32 Walls = 0;     // on the straight line
	UPROPERTY(BlueprintReadOnly, Category = "Acoustics") float Around = 1.f;  // share of detours that get through
	UPROPERTY(BlueprintReadOnly, Category = "Acoustics") float Gain = 1.f;
	UPROPERTY(BlueprintReadOnly, Category = "Acoustics") float Cutoff = 20000.f; // Hz, low pass
};

/**
 * Put the plugin in and it works: every sound with an audio component (SpawnSound2D, SpawnSoundAtLocation,
 * a component on an actor) gets the reverb of where it and the ear are, and is muffled by walls in between.
 * UI sounds are left alone. Fire-and-forget PlaySoundAtLocation has no component and stays dry.
 */
UCLASS()
class STREETACOUSTICS_API UStreetAcousticsSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	/** Not on the menu (black screen, nothing to trace), unless the demo is asked for. */
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	/** Takes the submixes off the audio device before the map goes. */
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override;

	/** Take a sound in at once (otherwise the next tick finds it). */
	UFUNCTION(BlueprintCallable, Category = "Acoustics") void Adopt(UAudioComponent* Component);
	UFUNCTION(BlueprintCallable, Category = "Acoustics") FAcousticProbe Probe(const FVector& At) const;
	UFUNCTION(BlueprintCallable, Category = "Acoustics") FAcousticOcclusion Occlusion(const FVector& Ear, const FVector& Source) const;
	/** The place the ear is in now. */
	UFUNCTION(BlueprintCallable, Category = "Acoustics") EAcousticSpace ListenerSpace() const { return Listener.Strongest(); }

	/** Off for the dry halves of comparisons. */
	bool bReverb = true;
	bool bMuffle = true;
	/** The ear, when something other than the player's camera should hear (the demo). */
	TOptional<FVector> EarOverride;
	/** Smoothed values are jumped, not eased, on the next tick. */
	void Snap() { bSnap = true; }
	/** Forget every sound (the demo, between takes). */
	void Forget() { Heard.Reset(); }

	static const TCHAR* SpaceName(EAcousticSpace Space);

private:
	struct FHeard
	{
		TWeakObjectPtr<UAudioComponent> Component;
		FAcousticProbe At;
		FAcousticOcclusion Blocked;
		float Age = 0.f;
		bool bNew = true;
	};

	FVector Ear() const;
	bool Build();
	void Apply(FHeard& Sound);

	UPROPERTY() TArray<TObjectPtr<USoundSubmix>> Submixes;
	UPROPERTY() TArray<TObjectPtr<USubmixEffectConvolutionReverbPreset>> Presets;
	UPROPERTY() TArray<TObjectPtr<UAudioImpulseResponse>> Responses;

	TArray<FHeard> Heard;
	FAcousticProbe Listener;
	float ListenerAge = 1.f;
	bool bSnap = true;
	bool bBuilt = false;
};
