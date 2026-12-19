// P307: the verification routine, driven by tools/verify.py. Exists only with -MAVerify=<folder> on the command line
// (never in a normal game): menu -> New Game -> roll the group (1_group.png) -> roll the map (2_map.png) -> Start ->
// write layout.json -> wait for views.json -> teleport to each view and photograph it -> quit.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MAVerify.generated.h"

class ACameraActor;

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
		float Fov = 75.f;
		bool bWalkers = false;
	};

	void TickMenu(double Waited);
	void TickCity(double Waited);
	bool WriteLayout() const;
	bool ReadViews();
	void Aim(const FView& View);
	void Shot(const FString& Name, bool bUI) const;
	void Next() { ++Phase; Since = FPlatformTime::Seconds(); }
	void Finish(const TCHAR* Why);

	UPROPERTY() TObjectPtr<ACameraActor> Camera;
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
};
