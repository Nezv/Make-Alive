#pragma once

#include "CoreMinimal.h"
#include "ISubmixBufferListener.h"
#include "Subsystems/WorldSubsystem.h"
#include "AcousticsDemo.generated.h"

class UAudioComponent;
class USoundAttenuation;
class USoundWaveProcedural;

/** Keeps what comes out of the main mix while armed. */
class FAcousticsTape : public ISubmixBufferListener
{
public:
	virtual void OnNewSubmixBuffer(const USoundSubmix*, float* AudioData, int32 NumSamples, int32 NumChannels, const int32 SampleRate, double) override;
	virtual bool IsRenderingAudio() const override { return true; } // silence is part of the recording

	FCriticalSection Lock;
	TArray<float> Stereo;
	int32 Rate = 48000;
	int64 Frames = 0; // rendered since the start, kept or not
	bool bArmed = false;
	int64 Onset = -1; // stereo sample index (frame*2) of the first sound heard since armed, -1 while silent
	float Peak = 0.f;
};

/**
 * Only with -AcousticsDemo=<folder> -deterministicaudio: the engine renders its own mix without a sound
 * card, this plays the takes in the street, writes a .wav for each and a map of the places, and quits.
 */
UCLASS()
class UAcousticsDemo : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual TStatId GetStatId() const override;

private:
	struct FTake
	{
		FString Name;
		FString Dry;
		FVector Source;
		FVector Ear;
		bool bReverb = true;
		bool bMuffle = true;
		float Seconds = 3.5f;
	};

	bool Plan();
	void Check();
	void Map() const;
	void Play(const FTake& Take);
	void Save(const FTake& Take);

	UPROPERTY() TObjectPtr<UAudioComponent> Playing;
	UPROPERTY() TObjectPtr<USoundWaveProcedural> Wave;
	UPROPERTY() TObjectPtr<USoundAttenuation> Falloff;

	TSharedPtr<FAcousticsTape, ESPMode::ThreadSafe> Tape;
	TArray<FTake> Takes;
	FString Out;
	FString Report;
	int32 Index = 0;
	int32 Wait = 120; // frames before the next thing
	int64 Until = 0;
	double Started = 0.0;
	bool bRecording = false;
	bool bBegun = false;
};
