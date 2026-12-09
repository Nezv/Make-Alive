#include "Walker.h"

#include "Animation/AnimInstance.h"
#include "Camera/CameraComponent.h"
#include "ClimbRoute.h"
#include "EngineUtils.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "Group.h"
#include "Survivor.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Loot.h"
#include "NightGunsComponent.h"
#include "Options.h"
#include "ScopeLookModifier.h"

namespace
{
	constexpr float Radius = 40.f, HalfHeight = 90.f, CrouchedHalf = 55.f;
	constexpr float StandEye = 165.f - HalfHeight, CrouchEye = 100.f - CrouchedHalf; // above the capsule's centre
	constexpr float WalkSpeed = 500.f, SprintSpeed = 800.f, CrouchSpeed = 250.f;
	constexpr float DegreesPerPixel = 0.126f;
	constexpr float ClimbSpeed = 220.f;
	constexpr float EyesAhead = 18.f; // clear of the chest and neck
	constexpr float LeanOut = 22.f;   // further forward when looking straight down
	// Over the right shoulder, measured from Nez's two pictures (SPECS 2.13): walking, and aiming.
	// Behind the head, right of it and above the eyes (cm), and the view's width.
	struct FView { float Back, Right, Up, Fov; };
	constexpr FView Walking = { 245.f, 45.f, -8.f, 80.f }, Aiming = { 122.f, 41.f, 8.f, 70.f };
	constexpr float EyesFov = 105.f;
}

AWalker::AWalker()
{
	PrimaryActorTick.bCanEverTick = true;
	GetCapsuleComponent()->InitCapsuleSize(Radius, HalfHeight);
	bUseControllerRotationYaw = true;
	// Set here too: crouching places the mesh from the class's own default.
	GetMesh()->SetRelativeLocationAndRotation(FVector(0, 0, -HalfHeight), FRotator(0, -90, 0));

	// One camera on Unreal's arm: no length at the eyes, drawn out behind in third person, pulled in by walls.
	Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("Arm"));
	Arm->SetupAttachment(GetCapsuleComponent());
	Arm->SetRelativeLocation(FVector(EyesAhead, 0, StandEye));
	Arm->TargetArmLength = 0.f;
	Arm->bUsePawnControlRotation = true;
	Arm->bDoCollisionTest = false;
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Eyes"));
	Camera->SetupAttachment(Arm, USpringArmComponent::SocketName);
	Camera->SetFieldOfView(EyesFov);

	Head = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Head"));
	Head->SetupAttachment(GetMesh());
	Head->SetOwnerNoSee(true); // you do not see your own head from inside it; its shadow stays
	Head->bCastHiddenShadow = true;

	UCharacterMovementComponent* Movement = GetCharacterMovement();
	Movement->MaxWalkSpeed = WalkSpeed;
	Movement->MaxWalkSpeedCrouched = CrouchSpeed;
	Movement->JumpZVelocity = 700.f;
	Movement->GravityScale = 2200.f / 980.f;
	Movement->MaxStepHeight = 45.f;
	Movement->MaxAcceleration = 4000.f;
	Movement->BrakingDecelerationWalking = 3000.f;
	Movement->AirControl = 0.35f;
	Movement->SetCrouchedHalfHeight(CrouchedHalf);
	Movement->NavAgentProps.bCanCrouch = true;
}

void AWalker::BeginPlay()
{
	Super::BeginPlay();
	Tags.AddUnique(TEXT("SeenFromBehind")); // the gun is held and carried to be seen from there
	// New Game's three: this pawn is one of them at a time. Without them (a map started directly) the standard man.
	// Before the gun comes, which copies whatever body it finds.
	const USurvivorGroup* Chosen = GetGameInstance() ? GetGameInstance()->GetSubsystem<USurvivorGroup>() : nullptr;
	if (Chosen && Chosen->Chosen.Num() == 3)
	{
		With = NewObject<UGroupPlay>(this, TEXT("Group"));
		With->RegisterComponent();
		if (!With->Begin(Chosen->Chosen))
		{
			With->DestroyComponent();
			With = nullptr;
		}
	}
	if (!With)
	{
		DressSurvivor(this, Head, false);
	}
	// Idle, eight ways of walking and jogging, jump, fall and land, feet on the ground: all Unreal's.
	if (UClass* Moves = LoadClass<UAnimInstance>(nullptr,
		TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed.ABP_Unarmed_C")))
	{
		GetMesh()->SetAnimInstanceClass(Moves);
	}
}

void AWalker::ToggleView()
{
	bBehind = !bBehind;
}

void AWalker::PlaceCamera(float DeltaSeconds)
{
	const float Shift = With ? With->EyeShift() : 0.f;
	const UNightGunsComponent* Guns = FindComponentByClass<UNightGunsComponent>();
	const float Close = Guns ? Guns->AimAlpha() : 0.f;
	const FView View = { FMath::Lerp(Walking.Back, Aiming.Back, Close), FMath::Lerp(Walking.Right, Aiming.Right, Close),
		FMath::Lerp(Walking.Up, Aiming.Up, Close), FMath::Lerp(Walking.Fov, Aiming.Fov, Close) };
	// A wall close behind pushes the camera in along its arm; it never gives the view up.
	Behind = FMath::FInterpTo(Behind, bBehind ? 1.f : 0.f, DeltaSeconds, 10.f);
	const float Eye = (IsCrouched() ? CrouchEye : StandEye) + EyeOffset + Shift;
	// Looking down, the eyes lean out past the chest, so the legs and feet show.
	const float Down = FMath::Max(0.f, -FRotator::NormalizeAxis(GetControlRotation().Pitch)) / 90.f;
	Arm->SetRelativeLocation(FVector((EyesAhead + LeanOut * Down) * (1.f - Behind), 0, Eye));
	Arm->TargetArmLength = View.Back * Behind;
	Arm->bDoCollisionTest = Behind > 0.05f;
	Arm->ProbeSize = 14.f;
	// How long the arm really is, once a wall has pulled it in: the shoulder offset shrinks with it, so a camera
	// against a wall comes back to the eyes and never ends up beside the head or inside the body.
	const FVector Rel = Camera->GetComponentLocation() - Arm->GetComponentLocation();
	const FVector Off = Arm->GetComponentQuat().RotateVector(Arm->SocketOffset);
	Drawn = FMath::Clamp(-FVector::DotProduct(Rel - Off, Arm->GetForwardVector()), 0.f, Walking.Back);
	const float Free = Arm->TargetArmLength > 1.f ? FMath::Clamp(Drawn / Arm->TargetArmLength, 0.f, 1.f) : 1.f;
	Squeeze = FMath::FInterpTo(Squeeze, Free, DeltaSeconds, 14.f);
	Arm->SocketOffset = FVector(0, View.Right, View.Up) * Behind * Squeeze;
	Camera->SetFieldOfView(FMath::Lerp(EyesFov, View.Fov, Behind));
	// The head shows once the camera is out of it.
	bInHead = Drawn < 60.f || Behind < 0.2f;
	Head->SetOwnerNoSee(bInHead);
}

float AWalker::CameraDistance() const
{
	return FVector::Dist(Camera->GetComponentLocation(), Arm->GetComponentLocation());
}

bool AWalker::Wearing() const
{
	return GetMesh()->GetSkeletalMeshAsset() && GetMesh()->GetAnimInstance()
		&& (With ? With->Dressed() : Head->GetSkeletalMeshAsset() != nullptr);
}

FVector AWalker::FootPlace() const
{
	return GetMesh()->GetSocketTransform(TEXT("foot_l"), RTS_Component).GetLocation();
}

void AWalker::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	Mapping = NewObject<UInputMappingContext>(this);
	auto Action = [this](EInputActionValueType Type)
	{
		UInputAction* Made = NewObject<UInputAction>(this);
		Made->ValueType = Type;
		return Made;
	};
	MoveAction = Action(EInputActionValueType::Axis2D);
	LookAction = Action(EInputActionValueType::Axis2D);
	JumpAction = Action(EInputActionValueType::Boolean);
	SprintAction = Action(EInputActionValueType::Boolean);
	CrouchAction = Action(EInputActionValueType::Boolean);
	MenuAction = Action(EInputActionValueType::Boolean);
	SearchAction = Action(EInputActionValueType::Boolean);

	// X is right, Y is forward.
	auto Direction = [this](const FKey& Key, bool bForward, bool bBack)
	{
		FEnhancedActionKeyMapping& Made = Mapping->MapKey(MoveAction, Key);
		if (bForward)
		{
			Made.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(this));
		}
		if (bBack)
		{
			Made.Modifiers.Add(NewObject<UInputModifierNegate>(this));
		}
	};
	Direction(EKeys::W, true, false);
	Direction(EKeys::S, true, true);
	Direction(EKeys::D, false, false);
	Direction(EKeys::A, false, true);
	// Through a scope the mouse turns as many times slower as the scope magnifies (S091).
	Mapping->MapKey(LookAction, EKeys::Mouse2D).Modifiers.Add(NewObject<UScopeLookModifier>(this));
	Mapping->MapKey(JumpAction, EKeys::SpaceBar);
	Mapping->MapKey(SprintAction, EKeys::LeftShift);
	Mapping->MapKey(CrouchAction, EKeys::LeftControl);
	Mapping->MapKey(CrouchAction, EKeys::C);
	Mapping->MapKey(MenuAction, EKeys::Escape);
	Mapping->MapKey(SearchAction, EKeys::E);

	UEnhancedInputComponent* Input = CastChecked<UEnhancedInputComponent>(PlayerInputComponent);
	Input->BindAction(MoveAction, ETriggerEvent::Triggered, this, &AWalker::Move);
	Input->BindAction(LookAction, ETriggerEvent::Triggered, this, &AWalker::Look);
	Input->BindAction(JumpAction, ETriggerEvent::Started, static_cast<ACharacter*>(this), &ACharacter::Jump);
	Input->BindAction(JumpAction, ETriggerEvent::Completed, static_cast<ACharacter*>(this), &ACharacter::StopJumping);
	Input->BindAction(SprintAction, ETriggerEvent::Started, this, &AWalker::StartSprint);
	Input->BindAction(SprintAction, ETriggerEvent::Completed, this, &AWalker::StopSprint);
	Input->BindAction(CrouchAction, ETriggerEvent::Started, this, &AWalker::StartCrouch);
	Input->BindAction(CrouchAction, ETriggerEvent::Completed, this, &AWalker::StopCrouch);
	Input->BindAction(MenuAction, ETriggerEvent::Started, this, &AWalker::OpenOptions);
	Input->BindAction(SearchAction, ETriggerEvent::Started, this, &AWalker::Search);
}

void AWalker::PawnClientRestart()
{
	Super::PawnClientRestart();
	APlayerController* Player = Cast<APlayerController>(GetController());
	if (!Player || !Mapping)
	{
		return;
	}
	if (auto* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(Player->GetLocalPlayer()))
	{
		Subsystem->ClearAllMappings();
		Subsystem->AddMappingContext(Mapping, 0);
	}
	Player->SetInputMode(FInputModeGameOnly());
	Player->bShowMouseCursor = false;
}

void AWalker::Move(const FInputActionValue& Value)
{
	Push(Value.Get<FVector2D>().GetSafeNormal());
}

void AWalker::Push(const FVector2D& Wish)
{
	const FRotationMatrix Facing(FRotator(0, GetControlRotation().Yaw, 0));
	Pushing = Facing.GetUnitAxis(EAxis::X) * Wish.Y + Facing.GetUnitAxis(EAxis::Y) * Wish.X;
	PushForward = Wish.Y;
	if (!Route)
	{
		AddMovementInput(Pushing);
	}
}

void AWalker::TickClimb(float DeltaSeconds)
{
	const float Half = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	SinceClimb += DeltaSeconds;
	if (Route)
	{
		const float Top = Route->Length();
		Along += PushForward * Sense * ClimbSpeed * DeltaSeconds;
		if (Along <= 0.f || Along >= Top)
		{
			LetGo(Route->At(Along <= 0.f ? 0.f : Top));
		}
		else
		{
			SetActorLocation(Route->At(Along) + FVector(0, 0, Half), false, nullptr, ETeleportType::TeleportPhysics);
		}
	}
	else if (SinceClimb > 0.4f && !Pushing.IsNearlyZero())
	{
		const FVector Feet = GetActorLocation() - FVector(0, 0, Half);
		for (TActorIterator<AClimbRoute> It(GetWorld()); It; ++It)
		{
			// The ground end is walked into against the wall, the roof end outwards over the edge.
			for (int32 End = 0; End < 2; ++End)
			{
				const float Where = End ? It->Length() : 0.f;
				const FVector Spot = It->At(Where);
				const FVector Into = End ? It->Out : -It->Out;
				if (FVector::Dist2D(Feet, Spot) < 90.f && FMath::Abs(Feet.Z - Spot.Z) < 120.f
					&& FVector::DotProduct(Pushing.GetSafeNormal(), Into) > 0.5f)
				{
					Route = *It;
					Along = End ? Where - 1.f : 1.f;
					// The key that took you there keeps you going.
					Sense = (End ? -1.f : 1.f) * (PushForward < 0.f ? -1.f : 1.f);
					UnCrouch();
					GetCharacterMovement()->StopMovementImmediately();
					GetCharacterMovement()->DisableMovement();
					SetActorEnableCollision(false); // the line runs through the grating and the rails
					break;
				}
			}
			if (Route)
			{
				break;
			}
		}
	}
	Pushing = FVector::ZeroVector;
	PushForward = 0.f;
}

void AWalker::LetGo(const FVector& Feet)
{
	Route = nullptr;
	SinceClimb = 0.f;
	SetActorLocation(Feet + FVector(0, 0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 3.f), false, nullptr,
		ETeleportType::TeleportPhysics);
	SetActorEnableCollision(true);
	GetCharacterMovement()->SetMovementMode(MOVE_Falling);
}

void AWalker::Look(const FInputActionValue& Value)
{
	if (!Controller)
	{
		return;
	}
	const FVector2D Mouse = Value.Get<FVector2D>() * DegreesPerPixel;
	FRotator Aim = Controller->GetControlRotation();
	Aim.Yaw += Mouse.X;
	Aim.Pitch = FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch) + Mouse.Y, -89.f, 89.f);
	Controller->SetControlRotation(Aim);
}

void AWalker::StartSprint() { GetCharacterMovement()->MaxWalkSpeed = SprintSpeed; }
void AWalker::StopSprint() { GetCharacterMovement()->MaxWalkSpeed = WalkSpeed; }
void AWalker::StartCrouch() { Crouch(); }
void AWalker::StopCrouch() { UnCrouch(); }
void AWalker::OpenOptions() { MAOptions::Open(GetWorld(), true); } // its page has the way to the main menu

void AWalker::Search()
{
	const FVector Looking = FRotator(0.f, GetControlRotation().Yaw, 0.f).Vector();
	if (ALootContainer* Found = ALootContainer::Reached(GetWorld(), GetActorLocation(), Looking, this))
	{
		Found->Search();
	}
}

void AWalker::OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnStartCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	EyeOffset += ScaledHalfHeightAdjust + StandEye - CrouchEye;
}

void AWalker::OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnEndCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	EyeOffset -= ScaledHalfHeightAdjust + StandEye - CrouchEye;
}

void AWalker::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	EyeOffset = FMath::FInterpTo(EyeOffset, 0.f, DeltaSeconds, 14.f);
	TickClimb(DeltaSeconds);
	PlaceCamera(DeltaSeconds);
	if (GetActorLocation().Z < -2000.f) // fell out of the world: back to the start
	{
		SetActorLocation(FVector(0, 320, 120));
		GetCharacterMovement()->Velocity = FVector::ZeroVector;
	}
}
