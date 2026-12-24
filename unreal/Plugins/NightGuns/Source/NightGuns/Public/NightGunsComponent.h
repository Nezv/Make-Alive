#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "GameFramework/Actor.h"
#include "NightGunsEvents.h"
#include "NightGunsComponent.generated.h"

class ANightGunFx;
class UAnimSequence;
class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class UInputComponent;
class ULocalPlayer;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UPoseableMeshComponent;
class USkeletalMeshComponent;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;
class SNightGunsHud;

namespace NightGuns { struct FWeaponState; }

/** A hand's grip in the world: the way the fingers point, the way the palm faces, how far the fingers close (0 to 1). */
struct FGripWorld { FVector Fingers, Palm; float Curl; };

/** Where a hand goes on the gun (the gun's frame, cm) and how it is turned there. */
struct FGunHand { FVector At, Fingers, Palm; float Curl; };

/** One pickup spawned on the street for NightGuns. */
struct FNightGunsLootPiece
{
	TWeakObjectPtr<AActor> Piece;
	bool bSilencer = false;
	int32 Index = 0;
};

/** How the gun is shown (NightGunsHold.cpp). */
enum class EGunHold : uint8
{
	Hidden,   // nothing of it: a melee weapon is in hand, nobody carries it, or it is put away and seen from the eyes
	Stowed,   // put away: on the back or at the thigh of the walker's own body
	Eyes,     // in the first-person arms
	Shoulder  // in the hands of the body seen from outside, lowered or at the shoulder
};

/** The guns one survivor carries. UNightGunsSubsystem puts one on the local player's pawn by itself:
 *  LMB fire, RMB aim, R reload, B selector, 1-9 or the wheel switch. On anybody else the game puts one with GiveTo and works it. */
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
	UFUNCTION(BlueprintCallable, Category = "Guns") void SetAim(bool bDown);
	bool IsAimHeld() const { return bAimHeld; }
	UFUNCTION(BlueprintCallable, Category = "Guns") void Reload();
	UFUNCTION(BlueprintCallable, Category = "Guns") void SelectGun(int32 Id);
	UFUNCTION(BlueprintCallable, Category = "Guns") void NextGun(int32 Step);
	UFUNCTION(BlueprintCallable, Category = "Guns") void CycleMode();
	/** X: fit the silencer of the gun in hand, or take it off (once one has been picked up). */
	UFUNCTION(BlueprintCallable, Category = "Guns") void ToggleSilencer();
	UFUNCTION(BlueprintCallable, Category = "Guns") void GiveSilencer(int32 Gun);
	UFUNCTION(BlueprintCallable, Category = "Guns") void AddAmmo(int32 Calibre, int32 Rounds);
	UFUNCTION(BlueprintPure, Category = "Guns") bool HasSilencer(int32 Gun) const;
	UFUNCTION(BlueprintPure, Category = "Guns") bool IsSilenced() const;
	/** A line shown for a few seconds at the bottom of the screen ("+10 7.62"). */
	void Notice(const FString& Text);
	FString NoticeText;
	float NoticeLeft = 0.f;
	/** The pieces lying on the street (the checks walk onto one). */
	int32 LootCount() const { return ActiveLoot().Num(); }
	bool LootInfo(int32 Which, FVector& At, bool& bSilencer, int32& Index) const;

	/** Activates or deactivates local HUD, input, lights, and viewmodels on possession switch. */
	void SetLocallyActive(bool bActive);
	bool IsLocallyActive() const { return bLocallyActive; }

	/** W002: one held weapon. While holstered the gun is put away (hidden, cannot fire, aim, reload or cycle) but the
	 *  slot and wheel keys stay bound: drawing a gun (SelectGun/NextGun) un-holsters. The survivor holsters when a
	 *  melee weapon is readied, so LMB swings or fires, never both. */
	void SetHolstered(bool bNewHolstered);
	UFUNCTION(BlueprintPure, Category = "Guns") bool IsHolstered() const { return bHolstered; }

	/** P372: drawn is in the hands (lowered until aimed or fired), else it is on the back or at the thigh. The player's
	 *  trigger, sights, reload and slot keys draw it; nobody else's gun is drawn by anything but this. */
	UFUNCTION(BlueprintCallable, Category = "Guns") void SetDrawn(bool bNewDrawn);
	UFUNCTION(BlueprintPure, Category = "Guns") bool IsDrawn() const { return bDrawn && !bHolstered; }

	/** P372: this pawn's guns, made when it has none: seen in its hands and worked through this component by whoever steers the pawn. */
	static UNightGunsComponent* GiveTo(APawn& Pawn);
	/** Somebody other than the local player carries it (GiveTo sets it; false hides it, for the dead). */
	void SetCarried(bool bNewCarried);
	/** Where a shot starts: the camera, or the eyes of whoever carries it. It goes the way of the pawn's control rotation. */
	FVector EyePoint() const;

	// W004: the Shooting skill star and trait multipliers, composed by the owner pawn (the MakeAlive module;
	// this plugin cannot depend on it) and pushed here each tick. 1 is no change. Recoil scales the kick in
	// Fire() and the view-model strength in Pose(); reload time is handed to the weapon state in Reload();
	// sway scales the view-lag sway in Pose().
	float SkillRecoilMultiplier = 1.f;
	float SkillReloadTimeMultiplier = 1.f;
	float SkillScopeSwayMultiplier = 1.f;
	void SetSkillMultipliers(float Recoil, float ReloadTime, float ScopeSway)
	{
		SkillRecoilMultiplier = FMath::Max(Recoil, 0.05f);
		SkillReloadTimeMultiplier = FMath::Max(ReloadTime, 0.05f);
		SkillScopeSwayMultiplier = FMath::Max(ScopeSway, 0.f);
	}

	// What others may read (scopes, HUD, sounds).
	UFUNCTION(BlueprintPure, Category = "Guns") int32 GunIndex() const;
	UFUNCTION(BlueprintPure, Category = "Guns") FName GunId() const;
	UFUNCTION(BlueprintPure, Category = "Guns") FString GunName() const;
	UFUNCTION(BlueprintPure, Category = "Guns") int32 RoundsInGun() const;
	UFUNCTION(BlueprintPure, Category = "Guns") int32 RoundsInReserve() const;
	UFUNCTION(BlueprintPure, Category = "Guns") int32 MagazineSize() const;
	UFUNCTION(BlueprintPure, Category = "Guns") FString ModeName() const;
	UFUNCTION(BlueprintPure, Category = "Guns") bool IsReloading() const;
	/** 0 to 1 through the reload (one shell of a tube), 1 when not reloading. */
	UFUNCTION(BlueprintPure, Category = "Guns") float ReloadProgress() const;
	/** 0 at the hip, 1 with the sights up (eased). */
	UFUNCTION(BlueprintPure, Category = "Guns") float AimAlpha() const;
	/** 0 put away or lowered, 1 at the shoulder. */
	UFUNCTION(BlueprintPure, Category = "Guns") float Raised() const { return FMath::Min(Raise, Ready); }
	UFUNCTION(BlueprintPure, Category = "Guns") bool SeenFromBehind() const { return bViewThird; }
	/** The scoped guns' eyepiece in the world; false on a gun without a scope. */
	UFUNCTION(BlueprintPure, Category = "Guns") bool ScopeLens(FTransform& Out) const;
	UFUNCTION(BlueprintPure, Category = "Guns") FTransform Muzzle() const;

	/** The scoped guns zoom the whole view and draw a flat scope over it. A real scope plugin turns this off. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Guns") bool bFlatScope = true;

	/** The reload clips the torso follows (rifles, pistols) and the game's camera jolt for recoil
	 *  (degrees up and right, strength). The game sets them; the hands and the gun work without. */
	UPROPERTY() TObjectPtr<UAnimSequence> ReloadClipRifle;
	UPROPERTY() TObjectPtr<UAnimSequence> ReloadClipPistol;
	TFunction<void(FVector2D, float)> CameraKick;

	// The checks look at these.
	UPROPERTY() TObjectPtr<UStaticMeshComponent> BodyMesh;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> MagMesh;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> ActionMesh;
	UPROPERTY() TObjectPtr<UPointLightComponent> FlashLight;
	/** A faint light that only the gun and the arms take (lighting channel 1): their shape reads at night. */
	UPROPERTY() TObjectPtr<UPointLightComponent> GunFill;
	UPROPERTY() TObjectPtr<UPointLightComponent> ArmFill; // the arms' own, weaker and warmer (lighting channel 2): the gun's cold fill made them glow white
	UPROPERTY() TObjectPtr<ANightGunFx> Fx;
	FVector SightInCamera() const;
	float FlashLeft = 0.f;
	/** 1 at night, 0.12 under a full sun: the flash light's share of its candelas. */
	float FlashDay = 1.f;
	/** 0 in daylight, 1 at night (from the sun's light), updated twice a second. */
	float NightAmount = 1.f;
	/** Set to make every bullet and casing the same from run to run. */
	void Seed(int32 Value) { Random.Initialize(Value); }
	void SetModeIndex(int32 Index);
	void Refill();
	void Drain();

private:
	void BuildViewModel();
	void SpawnLoot();
	void TickLoot(float Dt);
	TArray<FNightGunsLootPiece>& ActiveLoot();
	const TArray<FNightGunsLootPiece>& ActiveLoot() const;
	void ShowSilencer();
	// The body in the guns' hands: arms from the eyes, the whole body from behind (NightGunsBody.cpp).
	void BuildBody();
	// How it is held (NightGunsHold.cpp).
	void RefreshHold();
	void SetHold(EGunHold To);
	void Stow();
	bool DrawnToUse();
	void Rest();
	void PlaceFrame(float Up);
	FTransform Lowered() const;
	void ZoomView(bool bLens, float AdsFov);
	void PoseBody(const FGunHand& Right, const FGunHand& Left, const FTransform& Frame, float Hands);
	static FGunHand GripHand(bool bRight);
	static FGunHand OpenHand(const FVector& At);
	FVector PalmAt(UPoseableMeshComponent* Body, bool bRight) const;
	// Reloading (NightGunsReload.cpp).
	FVector ReloadBring() const;
	void ReloadHands(float Cycle, const FTransform& Held, FGunHand& Left, FGunHand& Right);
	void TorsoLayer(UPoseableMeshComponent* Body);
	void MeasureReach(UPoseableMeshComponent* Body);
	// Recoil (NightGunsRecoil.cpp).
	void RecoilShot();
	void RecoilTick(float Dt);
	void RecoilBody(UPoseableMeshComponent* Body, const FTransform& Frame);
	void RecoilCost();
	/** Seen from behind: where the gun is at the shoulder (in the eyes' frame), and where it is carried when put away. */
	FVector AtShoulder() const;
	FTransform PutAway() const;
	float ButtX() const;
	void SolveArm(UPoseableMeshComponent* Body, bool bRight, const FVector& PointWorld, const FGripWorld& Grip, const FVector& PoleWorld, float Protraction);
	void ShowGun(int32 Id);
	void BindInput();
	void Fire();
	void Eject();
	void Pose(float Dt);
	void HandlingEvents(float Dt, float Cycle);
	void Send(ENightGunEvent Type, const FTransform& At, FName Detail = NAME_None);
	UStaticMeshComponent* Part(const TCHAR* Name, USceneComponent* Parent, UStaticMesh* Mesh);

	void OnFireDown() { SetTrigger(true); }
	void OnFireUp() { SetTrigger(false); }
	void OnAimDown() { SetAim(true); }
	void OnAimUp() { SetAim(false); }
	// The tag: the game is using the wheel for something else (choosing a survivor, S031).
	void OnWheelUp() { if (!GetOwner()->ActorHasTag(TEXT("WheelTaken"))) { NextGun(-1); } }
	void OnWheelDown() { if (!GetOwner()->ActorHasTag(TEXT("WheelTaken"))) { NextGun(1); } }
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
	UPROPERTY() TObjectPtr<UPoseableMeshComponent> ArmsFP;  // the arms alone, drawn with the gun from the eyes
	UPROPERTY() TObjectPtr<UPoseableMeshComponent> BodyTP;  // the whole body, seen from behind
	UPROPERTY() TObjectPtr<USceneComponent> GunFrameTP;     // where the eyes would be, for the gun seen from behind
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> OwnerMesh;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> SilenceMesh;           // the silencer on the gun in hand
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> SilencerMeshes;          // one for each gun that takes one
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> AmmoBoxes;               // one for each calibre
	TArray<FNightGunsLootPiece> Loot;
	bool bOwnSilencer[9] = {}, bFitted[9] = {};
	float SilencerLength = 0.f;
	FVector HandFingers[2], HandPalm[2]; // in each hand bone's own frame; [1] is the right
	float HandLength[2] = { 9.f, 9.f };  // wrist to the middle of the palm, in the body's own units
	bool bViewThird = false;
	bool bLocallyActive = false;
	bool bCarried = false; // P372: in somebody else's hands (GiveTo)
	bool bDrawn = false;   // P372: see SetDrawn
	EGunHold Hold = EGunHold::Hidden;
	bool bHoldSet = false;
	int32 DrawsTold = 0;
	bool bHolstered = false; // W002: put away for a melee weapon in hand (see SetHolstered)
	bool bHudInViewport = false;
	TWeakObjectPtr<UInputComponent> BoundInputComponent;
	TWeakObjectPtr<ULocalPlayer> BoundLocalPlayer;
	float Raise = 0.f, Ready = 0.f, UpHold = 0.f; // out of its place into the hands; from lowered to the shoulder, and for how much longer it stays there
	UPROPERTY() TObjectPtr<USceneComponent> FlashRoot;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> FlashPlanes;
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> GunMeshes; // body, mag, action for each of the nine
	UPROPERTY() TObjectPtr<UInputMappingContext> Mapping;
	UPROPERTY() TArray<TObjectPtr<UInputAction>> Actions;

	FRandomStream Random;
	int32 Shown = -1, Pending = -1;
	bool bBound = false, bFireHeld = false, bAimHeld = false, bClicked = false, bEjectPending = false;
	bool bWasReloading = false, bCycleArmed = false;
	float ClickAge = 0.f, Aim = 0.f, Sprint = 0.f, ReloadWeight = 0.f, Bob = 0.f, IdleTime = 0.f;
	float Dry = 0.f, Selector = 0.f, PumpForwardIn = -1.f, BaseFov = 105.f, LastFov = 0.f;
	float SunCheck = 0.f;
	int32 LastRounds = -1;
	uint32 ReloadDone = 0, CycleDone = 0;
	FVector KickAt = FVector::ZeroVector, KickSpeed = FVector::ZeroVector; // the gun's kick: cm back, degrees up, degrees rolled
	FVector2D Climbed = FVector2D::ZeroVector; // degrees the recoil has added to the view and not yet given back
	float ViewPitchLeft = 0.f, SinceMyShot = 99.f;
	int32 SprayShot = 0, CostFrames = 0;
	double CostNow = 0.0, CostSum = 0.0, CostMax = 0.0;
	FGunHand ReloadLeftAt = { FVector::ZeroVector, FVector::ForwardVector, FVector::UpVector, 0.f };
	float ReloadClipAt = 0.f, PumpAge = -1.f, ReachGrab = -1.f, ReachInsert = -1.f;
	bool bMagAway = false;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> ShellMesh;
	FVector2D Sway = FVector2D::ZeroVector;
	FRotator LastView = FRotator::ZeroRotator;
};
