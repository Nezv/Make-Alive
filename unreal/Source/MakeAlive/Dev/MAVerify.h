// P307: the verification routine, driven by tools/verify.py. Exists only with -MAVerify=<folder> on the command line
// (never in a normal game): menu -> New Game -> roll the group (1_group.png) -> roll the map (2_map.png) -> Start ->
// write layout.json -> wait for views.json -> teleport to each view and photograph it -> quit.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MAVerify.generated.h"

class ACameraActor;
class AMenuMode;

UCLASS()
class MAKEALIVE_API UMAVerifySubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Tick(float DeltaTime) override;
	virtual bool IsTickable() const override { return !bFinished; }
	virtual TStatId GetStatId() const override;

private:
	/** Metres, city frame: X east, Y south, Z height above the ground (Unreal cm = this * 100). */
	struct FView
	{
		FString Name;
		FVector Cam = FVector::ZeroVector;
		FVector Look = FVector::ZeroVector;
		FVector2D Stand = FVector2D::ZeroVector;
		bool bStand = false;
		double StandUp = 0.0; // metres: the height of the floor to stand on, for a room upstairs
		float Fov = 75.f;
		bool bWalkers = false;
		/** P369: console commands run when the view is taken up, ";" between them. */
		FString Cmd;
	};

	void TickMenu(double Waited);
	void TickCity(double Waited);
	/** P258: the three on the new-game stage have built: 8 s at least, then 3 s with no wardrobe updating, at most 120 s. */
	bool WardrobesSettled(double Waited);
	/** P258: -MAVerifyGarments=<F or M>/<OuterLayer>/<Build+Build+Build>;...: pictures of each round's three, one at a time, instead of the city (MAVerifyGarments.cpp). */
	bool ReadGarmentRounds();
	void TickGarments(AMenuMode& Menu, double Waited);
	bool WriteLayout() const;
	bool ReadViews();
	void Aim(const FView& View);
	void Shot(const FString& Name, bool bUI) const;
	void Next() { ++Phase; Since = FPlatformTime::Seconds(); }
	void Finish(const TCHAR* Why);

	UPROPERTY() TObjectPtr<ACameraActor> Camera;
	FTransform PanFrom; // P360: MA.Verify.Pan goes back here
	TArray<FView> Views;
	TWeakObjectPtr<AActor> WalkerSubject;
	FString OutDir;
	double Since = 0.0;
	double LastNote = 0.0;
	int32 Phase = 0;
	int32 ViewIndex = 0;
	bool bMenu = false;
	bool bAimed = false;
	bool bShot = false;
	bool bFinished = false;
	TArray<FString> GarmentRounds;
	double LastBusy = 0.0;
	int32 Round = -1;
	int32 GarmentShot = -1;
	double GpuSum = 0.0; // ms, over the frames of the picture being taken
	int32 GpuFrames = 0;
	bool bGarments = false;
};
