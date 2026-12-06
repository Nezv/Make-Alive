#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Walker.generated.h"

class UCameraComponent;
class USpringArmComponent;
class UInputAction;
class UInputMappingContext;
struct FInputActionValue;

/** The player on foot: Unreal's own character movement (walking, steps, jump, crouch) in the standard man's body,
 *  animated by the mannequin's own Animation Blueprint, seen from the eyes or from behind on Unreal's camera arm.
 *  WASD, mouse, V first/third person, Shift sprint, Space jump, Ctrl or C crouch, Esc back to the menu.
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

	/** First person and third, one key (V). */
	void ToggleView();
	/** The movement keys, X right and Y forward: walking, or climbing when on a fire escape. */
	void Push(const FVector2D& Wish);
	bool IsClimbing() const { return Route != nullptr; }
	/** For the check and picture runs: how far the camera is behind the eyes, and whether the body is on. */
	float CameraDistance() const;
	/** How far the camera really is behind the eyes (cm), with any wall in the way. */
	float DrawnOut() const { return Drawn; }
	bool CameraCramped() const { return Cramped; }
	bool Wearing() const;
	FVector FootPlace() const;

	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Head;

private:
	void PlaceCamera(float DeltaSeconds);
	void TickClimb(float DeltaSeconds);
	void LetGo(const FVector& Feet);

	UPROPERTY() TObjectPtr<class AClimbRoute> Route; // the fire escape being climbed, if any
	FVector Pushing = FVector::ZeroVector; // this frame's keys, in the world
	float PushForward = 0.f;
	float Along = 0.f, Sense = 1.f, SinceClimb = 1.f;
	void Move(const FInputActionValue& Value);
	void Look(const FInputActionValue& Value);
	void StartSprint();
	void StopSprint();
	void StartCrouch();
	void StopCrouch();
	void ToMenu();

	UPROPERTY() TObjectPtr<USpringArmComponent> Arm;
	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<UInputAction> ViewAction;
	bool bBehind = false;
	float Behind = 0.f; // 0 at the eyes, 1 behind: the camera glides between
	bool Cramped = false; // a wall is close behind: the view from behind is given up for now
	float Drawn = 0.f, Squeeze = 1.f; // how far out the arm really is (a wall pulls it in), and its share of the way out
	UPROPERTY() TObjectPtr<UInputMappingContext> Mapping;
	UPROPERTY() TObjectPtr<UInputAction> MoveAction;
	UPROPERTY() TObjectPtr<UInputAction> LookAction;
	UPROPERTY() TObjectPtr<UInputAction> JumpAction;
	UPROPERTY() TObjectPtr<UInputAction> SprintAction;
	UPROPERTY() TObjectPtr<UInputAction> CrouchAction;
	UPROPERTY() TObjectPtr<UInputAction> MenuAction;
	float EyeOffset = 0.f; // the view still catching up after the capsule changed height
};
