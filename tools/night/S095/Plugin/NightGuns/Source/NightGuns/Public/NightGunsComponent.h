#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "NightGunsEvents.h"
#include "NightGunsComponent.generated.h"

class ANightGunFx;
class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;
class SNightGunsHud;

namespace NightGuns { struct FWeaponState; }

/** The guns in the player's hands. UNightGunsSubsystem puts one on the local player's pawn by itself.
 *  LMB fire, RMB aim, R reload, B selector, 1-9 or the wheel switch. */
UCLASS(ClassGroup = (Guns), meta = (BlueprintSpawnableComponent))
class NIGHTGUNS_API UNightGunsComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UNightGunsComponent();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	// What the player does (input calls these; so do the checks).
	UFUNCTION(BlueprintCallable, Category = "Guns") void SetTrigger(bool bDown);
	UFUNCTION(BlueprintCallable, Category = "Guns") void SetAim(bool bDown) { bAimHeld = bDown; }
	UFUNCTION(BlueprintCallable, Category = "Guns") void Reload();
	UFUNCTION(BlueprintCallable, Category = "Guns") void SelectGun(int32 Id);
	UFUNCTION(BlueprintCallable, Category = "Guns") void NextGun(int32 Step);
	UFUNCTION(BlueprintCallable, Category = "Guns") void CycleMode();

	// What others may read (scopes, HUD, sounds).
	UFUNCTION(BlueprintPure, Category = "Guns") int32 GunIndex() const;
	UFUNCTION(BlueprintPure, Category = "Guns") FName GunId() const;
	UFUNCTION(BlueprintPure, Category = "Guns") FString GunName() const;
	UFUNCTION(BlueprintPure, Category = "Guns") int32 RoundsInGun() const;
	UFUNCTION(BlueprintPure, Category = "Guns") int32 RoundsInReserve() const;
	UFUNCTION(BlueprintPure, Category = "Guns") FString ModeName() const;
	UFUNCTION(BlueprintPure, Category = "Guns") bool IsReloading() const;
	/** 0 at the hip, 1 with the sights up (eased). */
	UFUNCTION(BlueprintPure, Category = "Guns") float AimAlpha() const;
	/** The scoped guns' eyepiece in the world; false on a gun without a scope. */
	UFUNCTION(BlueprintPure, Category = "Guns") bool ScopeLens(FTransform& Out) const;
	UFUNCTION(BlueprintPure, Category = "Guns") FTransform Muzzle() const;

	/** The scoped guns zoom the whole view and draw a flat scope over it. A real scope plugin turns this off. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Guns") bool bFlatScope = true;

	// The checks look at these.
	UPROPERTY() TObjectPtr<UStaticMeshComponent> BodyMesh;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> MagMesh;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> ActionMesh;
	UPROPERTY() TObjectPtr<UPointLightComponent> FlashLight;
	UPROPERTY() TObjectPtr<ANightGunFx> Fx;
	FVector SightInCamera() const;
	float FlashLeft = 0.f;
	/** 1 at night, 0.12 under a full sun: the flash light's share of its candelas. */
	float FlashDay = 1.f;
	/** Set to make every bullet and casing the same from run to run. */
	void Seed(int32 Value) { Random.Initialize(Value); }
	void SetModeIndex(int32 Index);
	void Refill();
	void Drain();

private:
	void BuildViewModel();
	void ShowGun(int32 Id);
	void BindInput();
	void Fire();
	void Eject();
	void Pose(float Dt);
	void HandlingEvents(float Dt, float Cycle);
	void Recoil(float Dt);
	void Send(ENightGunEvent Type, const FTransform& At, FName Detail = NAME_None);
	UStaticMeshComponent* Part(const TCHAR* Name, USceneComponent* Parent, UStaticMesh* Mesh);

	void OnFireDown() { SetTrigger(true); }
	void OnFireUp() { SetTrigger(false); }
	void OnAimDown() { SetAim(true); }
	void OnAimUp() { SetAim(false); }
	void OnWheelUp() { NextGun(-1); }
	void OnWheelDown() { NextGun(1); }
	void OnSlot1() { SelectGun(0); }
	void OnSlot2() { SelectGun(1); }
	void OnSlot3() { SelectGun(2); }
	void OnSlot4() { SelectGun(3); }
	void OnSlot5() { SelectGun(4); }
	void OnSlot6() { SelectGun(5); }
	void OnSlot7() { SelectGun(6); }
	void OnSlot8() { SelectGun(7); }
	void OnSlot9() { SelectGun(8); }

	TSharedPtr<NightGuns::FWeaponState> State;
	TSharedPtr<SNightGunsHud> Hud;
	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<USceneComponent> Pivot;
	UPROPERTY() TObjectPtr<USceneComponent> ArmRight;
	UPROPERTY() TObjectPtr<USceneComponent> ArmLeft;
	UPROPERTY() TObjectPtr<USceneComponent> FlashRoot;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> FlashPlanes;
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> GunMeshes; // body, mag, action for each of the nine
	UPROPERTY() TObjectPtr<UInputMappingContext> Mapping;
	UPROPERTY() TArray<TObjectPtr<UInputAction>> Actions;

	FRandomStream Random;
	int32 Shown = -1, Pending = -1;
	bool bBound = false, bFireHeld = false, bAimHeld = false, bClicked = false, bEjectPending = false;
	bool bWasReloading = false, bCycleArmed = false;
	float ClickAge = 0.f, Aim = 0.f, Sprint = 0.f, ReloadWeight = 0.f, Kick = 0.f, Bob = 0.f, IdleTime = 0.f;
	float Dry = 0.f, Selector = 0.f, PumpForwardIn = -1.f, BaseFov = 105.f, WalkSpeed = 0.f;
	bool bSlowed = false;
	int32 LastRounds = -1;
	uint32 ReloadDone = 0, CycleDone = 0;
	FVector KickRot = FVector::ZeroVector;
	FVector2D Punch = FVector2D::ZeroVector, PunchSpeed = FVector2D::ZeroVector, Sway = FVector2D::ZeroVector;
	FRotator LastView = FRotator::ZeroRotator;
};
