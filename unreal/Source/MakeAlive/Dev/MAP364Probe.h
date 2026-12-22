// P364, P366: the camera check in the game. Exists only with -MAP364 on the command line, beside -MAVerify=<folder> (which
// takes the menu to a city and names the folder). The survivor is put at the same places every run: the street, a wall,
// a real front door (walked and sprinted through, at 60 and at 25 frames), a companion in the way, five zombies round
// the survivor, and a test corridor, room, stairs, corner, cover, edge and low ceiling built from engine cubes high
// over the city. Pictures and a CAMPROBE log with the camera's largest jump in one frame on each
// walk; quits. tools/P364_Camera_WaveOne/camera_probe.py runs it.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MAP364Probe.generated.h"

class ASurvivorCharacter;
class APlayerController;

UCLASS()
class MAKEALIVE_API UMAP364ProbeSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float DeltaTime) override;
	virtual bool IsTickable() const override { return !bFinished; }
	virtual TStatId GetStatId() const override;

private:
	struct FStep
	{
		float Seconds = 0.f;
		TFunction<void()> Begin;
		TFunction<void(float)> Each; // seconds into the step
		FString Shot;                // taken when the step ends
		FString Walk;                // the camera's jumps are measured under this name
	};

	bool Ready();
	void Plan();
	void BuildGym(const FVector& At);
	void Box(const FVector& Centre, const FVector& Size, float Shade);
	void Lamp(const FVector& Centre);
	bool FindDoor();
	/** Stands the survivor with feet at Feet, looking along Yaw. */
	void Stand(const FVector& Feet, float Yaw, float Pitch = -6.f);
	void Put(ASurvivorCharacter* Who, const FVector& Feet, float Yaw);
	void Surround();
	void Key(const FKey& Which, bool bDown);
	void Aim(bool bOn);
	void Add(float Seconds, TFunction<void()> Begin, const FString& Shot = FString(), TFunction<void(float)> Each = nullptr, const FString& Walk = FString());
	void Still(const FString& Name, const FVector& Feet, float Yaw, float Pitch = -6.f, TFunction<void()> Also = nullptr);
	void Measure(const FString& Walk, float DeltaTime);
	void Take(const FString& Name) const;

	ASurvivorCharacter* Survivor() const;
	APlayerController* Player() const;

	TArray<FStep> Steps;
	int32 Index = -1;
	float Clock = 0.f, Waited = 0.f;
	bool bFinished = false, bPlanned = false, bShotAsked = false, bKeepZombies = true;
	FString OutDir;
	FVector Gym = FVector::ZeroVector, Home = FVector::ZeroVector;
	float HomeYaw = 0.f;
	/** The real door: its middle at the floor, and the unit direction from outside to inside. */
	FVector Door = FVector::ZeroVector, In = FVector::ForwardVector;
	TWeakObjectPtr<class AMADoorActor> DoorActor;

	FString Walking;
	FVector LastBoom = FVector::ZeroVector, FirstBoom = FVector::ZeroVector;
	float MostJump = 0.f, MostOwn = 0.f, LastYaw = 0.f, MostDrift = 0.f, MostJumpAt = 0.f, Frames = 0.f, FrameTime = 0.f;
};
