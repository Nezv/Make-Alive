#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemInterface.h"
#include "Dice.h"
#include "GameFramework/Character.h"
#include "MASurvivorCharacter.generated.h"

class AClimbRoute;
class ALootContainer;
class UAbilitySystemComponent;
class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class UMAInventoryComponent;
class UMARagdollComponent;
class UMASurvivorAttributeSet;
class UPoseableMeshComponent;
class USkeletalMeshComponent;
class USpringArmComponent;
struct FInputActionValue;
struct FMATraversalResult;

/** P028: a hard landing (>= 8.5 m/s), on the server and every client. Damage is what the server took off Health. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAHardLandingSignature, float, ImpactSpeedCmS, float, Damage, bool, bLethal);

/**
 * Unified, replicated survivor pawn (S125): replaces AWalker + ACompanion + UGroupPlay look-swapping.
 * Carries GAS attributes, replicated inventory, MetaHuman appearance (with standard-mesh fallback),
 * third-person SOD2 shoulder camera, fire-escape climbing, and server-validated container looting.
 */
UCLASS()
class MAKEALIVE_API ASurvivorCharacter : public ACharacter, public IAbilitySystemInterface
{
	GENERATED_BODY()

public:
	ASurvivorCharacter();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void PawnClientRestart() override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void UnPossessed() override;
	virtual void OnRep_Controller() override;
	virtual void OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	virtual void OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	/** P028: server-authoritative fall damage, landing stagger and the lethal fall (see ApplyFallDamage). */
	virtual void Landed(const FHitResult& Hit) override;

	virtual UAbilitySystemComponent* GetAbilitySystemComponent() const override { return AbilitySystem; }

	/** Assigns the rolled profile on authority, seeds GAS attributes, and applies MetaHuman/fallback appearance. */
	void SetSurvivorProfile(const FRolledSurvivor& InProfile);

	/** MA.Clothes changed: the look is made again from the profile (P006). */
	void ReapplyAppearance() { if (bHasProfile && HasActorBegunPlay()) ApplyAppearance(); }
	const FRolledSurvivor& GetProfile() const { return Profile; }
	bool HasProfile() const { return bHasProfile; }
	UMAInventoryComponent* GetInventory() const { return Inventory; }
	UMASurvivorAttributeSet* GetAttributes() const { return Attributes; }
	AActor* GetLookActor() const { return Look; }

	/** From the eyes and from behind. The game stays behind for now (SPECS 2.13): no key does this. */
	void ToggleView();
	/** The movement keys, X right and Y forward: walking, or climbing when on a fire escape. */
	void Push(const FVector2D& Wish);
	bool IsClimbing() const { return Route != nullptr || bRemoteClimbing; }
	/** For the check and picture runs: how far the camera is behind the eyes, and whether the body is on. */
	float CameraDistance() const;
	/** How far the camera really is behind the eyes (cm), with any wall in the way. */
	float DrawnOut() const { return Drawn; }
	bool Wearing() const;
	bool Dressed() const;
	FVector FootPlace() const;
	/** The camera is in the head, so it is not drawn for you. */
	bool InOwnHead() const { return bInHead; }
	/** After a switch of survivor: the camera is where the new one's eyes are, with no gliding there. */
	void SettleView() { EyeOffset = 0.f; }

	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Head;

	// ---- P028: falls and ledges -----------------------------------------------------------------------------------

	/** Fired on every machine when a landing was hard enough to hurt (>= SafeLandingSpeed): hook the thud sound and the camera shake here. */
	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Fall")
	FMAHardLandingSignature OnHardLanding;

	/** Fall injury that stays after the Health is gone (0 to 100, replicated). The attribute set has no Trauma yet, so it lives here. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Fall")
	float GetTrauma() const { return Trauma; }
	/** Slowed by the last hard landing (replicated). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Fall")
	bool IsStaggered() const { return bStaggered; }
	UMARagdollComponent* GetRagdoll() const { return Ragdoll; }

	/** Below this landing speed (cm/s) nothing happens: stairs, steps and normal jumps (JumpZ 700 lands at about 7 m/s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0", Units = "cm/s"))
	float SafeLandingSpeed = 850.f;
	/** Landing faster than this (cm/s) is a lethal fall: Health to 0 and the ragdoll. Damage between the two is quadratic: MaxHealth * t^2. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "1", Units = "cm/s"))
	float LethalLandingSpeed = 1650.f;
	/** Share of the Health damage that also becomes Trauma. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0"))
	float TraumaFraction = 0.5f;
	/** The thud's hearing range (cm): 18 m. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0", Units = "cm"))
	float LandingNoiseRange = 1800.f;
	/** Stagger lasts this long (s) at the safe limit and StaggerMaxSeconds at the lethal one. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0", Units = "s"))
	float StaggerMinSeconds = 0.8f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0", Units = "s"))
	float StaggerMaxSeconds = 2.5f;
	/** Ground speed while staggered, as a share of the usual. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0.05", ClampMax = "1"))
	float StaggerSpeedScale = 0.4f;

	/** The pure numbers of a landing: 0 below SafeLandingSpeed, then MaxHealth * t^2 with t from 0 (safe) to 1 (lethal speed). Deterministic, no side effects. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Fall")
	float FallDamageForSpeed(float ImpactSpeedCmS, float MaxHealth) const;

	/**
	 * Looks ahead (Direction, or the way the body faces when zero) for a 60 to 125 cm obstacle: a thin barrier to
	 * vault, a solid ledge to mantle. Result is ready for Phase 3 MotionWarping. Pure query, safe on any machine.
	 */
	bool ProbeTraversal(FMATraversalResult& Out, const FVector& Direction = FVector::ZeroVector) const;

private:
	void ApplyAppearance();
	void ApplyStandardFallback();
	void DressHands();
	void HideOwnHead(bool bHide);
	void SyncNightGunsAppearance();
	void HandlePossessionLost();

	void PlaceCamera(float DeltaSeconds);
	void TickClimb(float DeltaSeconds);
	void LetGo(const FVector& Feet);

	void Move(const FInputActionValue& Value);
	void LookInput(const FInputActionValue& Value);
	void StartSprint();
	void StopSprint();
	void StartCrouch();
	void StopCrouch();
	void OpenOptions();
	void Search();
	void ApplyGroundSpeed();

	/** Server: the whole landing rule for one impact speed (cm/s, downward positive). */
	void ApplyFallDamage(float ImpactSpeedCmS);
	void EndStagger();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_HardLanding(float ImpactSpeedCmS, float Damage, bool bLethal);

	UFUNCTION()
	void OnRep_Staggered();

	UFUNCTION(Server, Reliable)
	void Server_SearchContainer(ALootContainer* Container);

	UFUNCTION(Server, Reliable)
	void Server_StartClimb();

	UFUNCTION(Server, Unreliable)
	void Server_UpdateClimb(const FVector& NewLocation);

	UFUNCTION(Server, Reliable)
	void Server_StopClimb(const FVector& Feet);

	UFUNCTION()
	void OnRep_Profile();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Abilities", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UAbilitySystemComponent> AbilitySystem;

	UPROPERTY()
	TObjectPtr<UMASurvivorAttributeSet> Attributes;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Inventory", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMAInventoryComponent> Inventory;

	UPROPERTY() TObjectPtr<USpringArmComponent> Arm;
	UPROPERTY() TObjectPtr<UCameraComponent> Camera;

	UPROPERTY(ReplicatedUsing = OnRep_Profile)
	FRolledSurvivor Profile;

	UPROPERTY(ReplicatedUsing = OnRep_Profile)
	bool bHasProfile = false;

	/** P028: the death of a lethal fall (permadeath is the death's own rule: nothing resets it). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Fall", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMARagdollComponent> Ragdoll;

	UPROPERTY(Replicated) float Trauma = 0.f;
	UPROPERTY(ReplicatedUsing = OnRep_Staggered) bool bStaggered = false;
	FTimerHandle StaggerTimer;
	float FallPeakSpeed = 0.f;
	bool bSprinting = false;

	UPROPERTY(Transient) TObjectPtr<AActor> Look;
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Sleeve;
	TWeakObjectPtr<UPoseableMeshComponent> FromBehind;
	TWeakObjectPtr<UPoseableMeshComponent> Arms;

	UPROPERTY() TObjectPtr<AClimbRoute> Route;
	bool bRemoteClimbing = false;
	bool bPendingAppearance = false;
	bool bFallbackApplied = false;
	bool bHeld = false;
	bool bInHead = true;
	bool bLastHiddenHead = false;
	bool bBehind = true;
	float Behind = 1.f;
	float Drawn = 0.f, Squeeze = 1.f;
	float EyeOffset = 0.f;

	FVector Pushing = FVector::ZeroVector;
	float PushForward = 0.f;
	float Along = 0.f, Sense = 1.f, SinceClimb = 1.f;

	UPROPERTY() TObjectPtr<UInputMappingContext> Mapping;
	UPROPERTY() TObjectPtr<UInputAction> MoveAction;
	UPROPERTY() TObjectPtr<UInputAction> LookAction;
	UPROPERTY() TObjectPtr<UInputAction> JumpAction;
	UPROPERTY() TObjectPtr<UInputAction> SprintAction;
	UPROPERTY() TObjectPtr<UInputAction> CrouchAction;
	UPROPERTY() TObjectPtr<UInputAction> MenuAction;
	UPROPERTY() TObjectPtr<UInputAction> SearchAction;
};
