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
class UMASurvivorAttributeSet;
class UPoseableMeshComponent;
class USkeletalMeshComponent;
class USpringArmComponent;
struct FInputActionValue;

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

	virtual UAbilitySystemComponent* GetAbilitySystemComponent() const override { return AbilitySystem; }

	/** Assigns the rolled profile on authority, seeds GAS attributes, and applies MetaHuman/fallback appearance. */
	void SetSurvivorProfile(const FRolledSurvivor& InProfile);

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
