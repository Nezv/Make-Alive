#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Walker.generated.h"

class UCameraComponent;
class USpringArmComponent;
class UInputAction;
class UInputMappingContext;
struct FInputActionValue;

/** The player on foot: Unreal's own character movement (walking, steps, jump, crouch), animated by the mannequin's
 *  own Animation Blueprint, seen from behind over the right shoulder on Unreal's camera arm: farther back walking,
 *  close in aiming (S112). WASD, mouse, right button aim, Shift sprint, Space jump, Ctrl or C crouch, E searches, Esc options.
 *  Walking into a fire escape gets on it: keep holding to climb, the other way to go back. */
UCLASS()
class AWalker : public ACharacter
{
	GENERATED_BODY()

public:
	AWalker();
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void PawnClientRestart() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	virtual void OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	virtual void BeginPlay() override;

	/** From the eyes and from behind. The game stays behind for now (SPECS 2.13): no key does this. */
	void ToggleView();
	/** The movement keys, X right and Y forward: walking, or climbing when on a fire escape. */
	void Push(const FVector2D& Wish);
	bool IsClimbing() const { return Route != nullptr; }
	/** For the check and picture runs: how far the camera is behind the eyes, and whether the body is on. */
	float CameraDistance() const;
	/** How far the camera really is behind the eyes (cm), with any wall in the way. */
	float DrawnOut() const { return Drawn; }
	bool Wearing() const;
	FVector FootPlace() const;
	/** The camera is in the head, so it is not drawn for you. */
	bool InOwnHead() const { return bInHead; }
	/** After a switch of survivor: the camera is where the new one's eyes are, with no gliding there. */
	void SettleView() { EyeOffset = 0.f; }
	/** The other two and TAB, when New Game chose a group. */
	class UGroupPlay* Group() const { return With; }

	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Head;

private:
	void PlaceCamera(float DeltaSeconds);
	void TickClimb(float DeltaSeconds);
	void LetGo(const FVector& Feet);

	UPROPERTY() TObjectPtr<class AClimbRoute> Route; // the fire escape being climbed, if any
	UPROPERTY() TObjectPtr<class UGroupPlay> With;
	bool bInHead = true;
	FVector Pushing = FVector::ZeroVector; // this frame's keys, in the world
	float PushForward = 0.f;
	float Along = 0.f, Sense = 1.f, SinceClimb = 1.f;
	void Move(const FInputActionValue& Value);
	void Look(const FInputActionValue& Value);
	void StartSprint();
	void StopSprint();
	void StartCrouch();
	void StopCrouch();
	void OpenOptions();
	void Search();

	UPROPERTY() TObjectPtr<USpringArmComponent> Arm;
	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	bool bBehind = true;
	float Behind = 1.f; // 0 at the eyes, 1 behind: the camera glides between
	float Drawn = 0.f, Squeeze = 1.f; // how far out the arm really is (a wall pulls it in), and its share of the way out
	UPROPERTY() TObjectPtr<UInputMappingContext> Mapping;
	UPROPERTY() TObjectPtr<UInputAction> MoveAction;
	UPROPERTY() TObjectPtr<UInputAction> LookAction;
	UPROPERTY() TObjectPtr<UInputAction> JumpAction;
	UPROPERTY() TObjectPtr<UInputAction> SprintAction;
	UPROPERTY() TObjectPtr<UInputAction> CrouchAction;
	UPROPERTY() TObjectPtr<UInputAction> MenuAction;
	UPROPERTY() TObjectPtr<UInputAction> SearchAction;
	float EyeOffset = 0.f; // the view still catching up after the capsule changed height
};
