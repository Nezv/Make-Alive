#include "NightGunsComponent.h"

#include "Camera/CameraComponent.h"
#include "Components/InputComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Components/LightComponent.h"
#include "Engine/DirectionalLight.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "GunRules.h"
#include "NightGunFx.h"
#include "NightGunsHud.h"
#include "NightGunsSubsystem.h"

using namespace NightGuns;

namespace
{
	const TCHAR* ModeNames[3] = { TEXT("AUTO"), TEXT("SEMI"), TEXT("BURST") };
	const TCHAR* PartNames[3] = { TEXT("body"), TEXT("mag"), TEXT("action") };
	const TCHAR* CasingWords[4] = { TEXT("pistol"), TEXT("rifle"), TEXT("shell"), TEXT("sniper") };

	/** How far a muzzle flash reaches (cm), and its candelas by kind of flame: a street lamp is 26. */
	constexpr float FlashReach = 560.f;
	constexpr float FlashRound = 3.f, FlashForked = 4.2f, FlashBall = 6.5f, FlashJets = 5.2f;
	/** ng.FlashOld 1: last night's flash (62 candelas over 15 m), for the pictures that show what it was. */
	TAutoConsoleVariable<int32> CVarFlashOld(TEXT("ng.FlashOld"), 0, TEXT("1 puts back the muzzle flash that lit the whole street (F007 before and after pictures)"));
	/** The gun's fill at night, in candelas. */
	constexpr float FillNight = 0.4f;
	TAutoConsoleVariable<float> CVarArmFill(TEXT("ng.ArmFill"), 0.1f, TEXT("candelas of the light that lights the arms and the body at night (the gun has its own)"));
	constexpr float MetalHeldBack = 0.55f;
	/** The camera is out behind past this (cm): the body is seen and holds the gun at the shoulder. */
	constexpr float ThirdFrom = 60.f, EyesAheadThird = 18.f;
	/** From the eyes the gun is brought in this much (cm) at the hip. */
	constexpr float HipPull = 10.f;
	/** From behind: the butt this far ahead of the head's middle, this far right, the sights this far under the eyes. */
	constexpr float ButtAhead = -2.f, ShoulderRight = 11.f, SightUnderEye = 6.f;
	/** The gun stays up this long after the last aim or shot (s), and takes this long to come up and to go away. */
	constexpr float StaysUp = 2.f, ComesUp = 0.12f, GoesAway = 0.3f;

	float Ease(float X) { return X * X * (3.f - 2.f * X); }
	float Smooth(float From, float To, float X) { return Ease(FMath::Clamp((X - From) / (To - From), 0.f, 1.f)); }
	float Pulse(float X, float From, float To) { return FMath::Sin(FMath::Clamp((X - From) / (To - From), 0.f, 1.f) * PI); }
	float Toward(float Value, float Goal, float Step) { return FMath::FInterpConstantTo(Value, Goal, 1.f, Step); }
	FRotator Mix(const FRotator& A, const FRotator& B, float W) { return FRotator(FMath::Lerp(A.Pitch, B.Pitch, W), FMath::Lerp(A.Yaw, B.Yaw, W), FMath::Lerp(A.Roll, B.Roll, W)); }

	/** The horizontal field of view at 16:9 for a vertical one. */
	float Across(float Vertical) { return FMath::RadiansToDegrees(2.f * FMath::Atan(FMath::Tan(FMath::DegreesToRadians(Vertical) / 2.f) * 16.f / 9.f)); }

	void FirstPerson(UPrimitiveComponent* Part)
	{
		Part->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
		Part->SetLightingChannels(true, true, false); // the street's lights and the gun's own fill
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCastShadow(false);
		Part->bReceivesDecals = false;
	}

	APlayerController* LocalControllerOf(const AActor* Owner)
	{
		const APawn* Pawn = Cast<APawn>(Owner);
		APlayerController* PC = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
		return (PC && PC->IsLocalController()) ? PC : nullptr;
	}
}

UNightGunsComponent::UNightGunsComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PrePhysics;
	State = MakeShared<FWeaponState>();
	Random.Initialize(FPlatformTime::Cycles());
}

void UNightGunsComponent::BeginPlay()
{
	Super::BeginPlay();
	Camera = GetOwner()->FindComponentByClass<UCameraComponent>();
	if (!Camera)
	{
		UE_LOG(LogNightGuns, Error, TEXT("no camera on %s: no guns"), *GetOwner()->GetName());
		SetComponentTickEnabled(false);
		return;
	}
	AddTickPrerequisiteActor(GetOwner()); // after the walker has placed the eyes
	BaseFov = Camera->FieldOfView;
	// Unreal's first person pass: the gun is drawn shrunk toward the eye, so it never cuts into a wall.
	Camera->SetEnableFirstPersonScale(true);
	Camera->SetFirstPersonScale(0.4f);
	bLocallyActive = (LocalControllerOf(GetOwner()) != nullptr);
	if (APlayerController* Player = LocalControllerOf(GetOwner()))
	{
		Player->ConsoleCommand(TEXT("r.SetNearClipPlane 3"));
		LastView = Player->GetControlRotation();
	}
	for (int32 i = 0; i < NumGuns; ++i)
	{
		const FString Id = GunAnchors[i].Id;
		for (const TCHAR* Which : PartNames)
		{
			const FString Name = FString::Printf(TEXT("%s_%s"), *Id, Which);
			const FString Path = FString::Printf(TEXT("/NightGuns/Guns/%s/%s.%s"), *Id, *Name, *Name);
			const bool bExists = FCString::Strcmp(Which, TEXT("mag")) != 0 || GunAnchors[i].bHasMag;
			UStaticMesh* Mesh = bExists ? LoadObject<UStaticMesh>(nullptr, *Path) : nullptr;
			if (bExists && !Mesh)
			{
				UE_LOG(LogNightGuns, Warning, TEXT("missing %s (build it: tools/P253_Weapons_WaveTwo/S095/build_content.py)"), *Path);
			}
			GunMeshes.Add(Mesh);
		}
	}
	// The silencers (one for each gun that takes one) and the boxes of ammo (one for each calibre).
	static const TCHAR* Calibres[8] = { TEXT("9x19"), TEXT("57x28"), TEXT("58x42"), TEXT("762x39"), TEXT("9x39"), TEXT("12ga"), TEXT("338"), TEXT("762x54r") };
	for (int32 i = 0; i < NumGuns; ++i)
	{
		const FString Name = FString::Printf(TEXT("sil_%s"), GunAnchors[i].Id);
		SilencerMeshes.Add(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/NightGuns/Loot/%s.%s"), *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet));
	}
	for (const TCHAR* Calibre : Calibres)
	{
		const FString Name = FString::Printf(TEXT("box_%s"), Calibre);
		AmmoBoxes.Add(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/NightGuns/Loot/%s.%s"), *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet));
	}
	if (UNightGunsSubsystem* Sub = GetWorld()->GetSubsystem<UNightGunsSubsystem>())
	{
		if (!Sub->SharedFx)
		{
			Sub->SharedFx = GetWorld()->SpawnActor<ANightGunFx>();
		}
		Fx = Sub->SharedFx;
	}
	else
	{
		Fx = GetWorld()->SpawnActor<ANightGunFx>();
	}
	BuildViewModel();
	BuildBody();
	ShowGun(State->Current);
	SpawnLoot();
	if (GetWorld()->GetGameViewport())
	{
		SAssignNew(Hud, SNightGunsHud, this);
		if (bLocallyActive)
		{
			GetWorld()->GetGameViewport()->AddViewportWidgetContent(Hud.ToSharedRef(), 5);
			bHudInViewport = true;
		}
	}
	if (!bLocallyActive)
	{
		SetLocallyActive(false);
	}
}

void UNightGunsComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	if (ULocalPlayer* LP = BoundLocalPlayer.Get())
	{
		if (auto* Sub = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(LP))
		{
			if (Mapping)
			{
				Sub->RemoveMappingContext(Mapping);
			}
		}
	}
	BoundLocalPlayer.Reset();
	BoundInputComponent.Reset();
	if (bHudInViewport && Hud && GetWorld() && GetWorld()->GetGameViewport())
	{
		GetWorld()->GetGameViewport()->RemoveViewportWidgetContent(Hud.ToSharedRef());
	}
	bHudInViewport = false;
	Hud.Reset();
	Super::EndPlay(Reason);
}

void UNightGunsComponent::SetLocallyActive(bool bActive)
{
	const bool bWasActive = bLocallyActive;
	bLocallyActive = bActive;

	if (!bActive)
	{
		bHolstered = false; // W002: possession loss forgets the holster; the survivor's poll reapplies it if a melee weapon is still out
		bFireHeld = false;
		bAimHeld = false;
		bClicked = false;
		FlashLeft = 0.f;
		Aim = 0.f;
		Sprint = 0.f;
		ReloadWeight = 0.f;
		Raise = 0.f;
		UpHold = 0.f;
		bViewThird = false;

		if (ULocalPlayer* LP = BoundLocalPlayer.Get())
		{
			if (auto* Sub = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(LP))
			{
				if (Mapping)
				{
					Sub->RemoveMappingContext(Mapping);
				}
			}
		}
		BoundLocalPlayer.Reset();
		BoundInputComponent.Reset();

		if (OwnerMesh)
		{
			OwnerMesh->SetVisibility(true);
			OwnerMesh->SetCastShadow(true);
			OwnerMesh->UnHideBoneByName(TEXT("upperarm_l"));
			OwnerMesh->UnHideBoneByName(TEXT("upperarm_r"));
		}
		for (UStaticMeshComponent* Mesh : { BodyMesh.Get(), MagMesh.Get(), ActionMesh.Get(), SilenceMesh.Get() })
		{
			if (Mesh) { Mesh->SetVisibility(false); }
		}
		for (UStaticMeshComponent* Sheet : FlashPlanes)
		{
			if (Sheet) { Sheet->SetVisibility(false); }
		}
		if (ArmsFP) { ArmsFP->SetVisibility(false); }
		if (BodyTP) { BodyTP->SetVisibility(false); }
		if (FlashLight) { FlashLight->SetIntensity(0.f); FlashLight->SetVisibility(false); }
		if (GunFill) { GunFill->SetIntensity(0.f); GunFill->SetVisibility(false); }
		if (ArmFill) { ArmFill->SetIntensity(0.f); ArmFill->SetVisibility(false); }
		if (bHudInViewport && Hud && GetWorld() && GetWorld()->GetGameViewport())
		{
			GetWorld()->GetGameViewport()->RemoveViewportWidgetContent(Hud.ToSharedRef());
			bHudInViewport = false;
		}
		return;
	}

	if (!bWasActive)
	{
		bViewThird = false;
		if (OwnerMesh && ArmsFP)
		{
			OwnerMesh->HideBoneByName(TEXT("upperarm_l"), PBO_None);
			OwnerMesh->HideBoneByName(TEXT("upperarm_r"), PBO_None);
		}
		for (UStaticMeshComponent* Mesh : { BodyMesh.Get(), MagMesh.Get(), ActionMesh.Get() })
		{
			if (Mesh) { Mesh->SetVisibility(true); }
		}
		ShowSilencer();
	}
	if (APlayerController* PC = LocalControllerOf(GetOwner()))
	{
		PC->ConsoleCommand(TEXT("r.SetNearClipPlane 3"));
		LastView = PC->GetControlRotation();
	}
	if (!bHudInViewport && Hud && GetWorld() && GetWorld()->GetGameViewport())
	{
		GetWorld()->GetGameViewport()->AddViewportWidgetContent(Hud.ToSharedRef(), 5);
		bHudInViewport = true;
	}
}

// W002: put the gun away for a melee weapon in hand (one held weapon: LMB swings or fires, never both). Unlike
// SetLocallyActive(false) the input mapping stays: slot and wheel keys draw the gun again (SelectGun un-holsters),
// and Tick skips firing/posing while holstered. Only the local player's gun is ever holstered in practice; on a
// pawn that is not locally active this just records the flag.
void UNightGunsComponent::SetHolstered(bool bNewHolstered)
{
	if (bHolstered == bNewHolstered)
	{
		return;
	}
	bHolstered = bNewHolstered;
	if (!bLocallyActive)
	{
		return;
	}

	if (bHolstered)
	{
		bFireHeld = false;
		bAimHeld = false;
		bClicked = false;
		FlashLeft = 0.f;
		Aim = 0.f;
		Sprint = 0.f;
		ReloadWeight = 0.f;
		Raise = 0.f;
		UpHold = 0.f;
		bViewThird = false;

		if (OwnerMesh)
		{
			OwnerMesh->SetVisibility(true);
			OwnerMesh->SetCastShadow(true);
			OwnerMesh->UnHideBoneByName(TEXT("upperarm_l"));
			OwnerMesh->UnHideBoneByName(TEXT("upperarm_r"));
		}
		for (UStaticMeshComponent* Mesh : { BodyMesh.Get(), MagMesh.Get(), ActionMesh.Get(), SilenceMesh.Get() })
		{
			if (Mesh) { Mesh->SetVisibility(false); }
		}
		for (UStaticMeshComponent* Sheet : FlashPlanes)
		{
			if (Sheet) { Sheet->SetVisibility(false); }
		}
		if (ArmsFP) { ArmsFP->SetVisibility(false); }
		if (BodyTP) { BodyTP->SetVisibility(false); }
		if (FlashLight) { FlashLight->SetIntensity(0.f); FlashLight->SetVisibility(false); }
		if (GunFill) { GunFill->SetIntensity(0.f); GunFill->SetVisibility(false); }
		if (ArmFill) { ArmFill->SetIntensity(0.f); ArmFill->SetVisibility(false); }
		if (bHudInViewport && Hud && GetWorld() && GetWorld()->GetGameViewport())
		{
			GetWorld()->GetGameViewport()->RemoveViewportWidgetContent(Hud.ToSharedRef());
			bHudInViewport = false;
		}
		return;
	}

	// Drawn again: Tick poses and shows everything next frame; bones and the HUD come back now.
	if (OwnerMesh && ArmsFP)
	{
		OwnerMesh->HideBoneByName(TEXT("upperarm_l"), PBO_None);
		OwnerMesh->HideBoneByName(TEXT("upperarm_r"), PBO_None);
	}
	for (UStaticMeshComponent* Mesh : { BodyMesh.Get(), MagMesh.Get(), ActionMesh.Get() })
	{
		if (Mesh) { Mesh->SetVisibility(true); }
	}
	ShowSilencer();
	if (!bHudInViewport && Hud && GetWorld() && GetWorld()->GetGameViewport())
	{
		GetWorld()->GetGameViewport()->AddViewportWidgetContent(Hud.ToSharedRef(), 5);
		bHudInViewport = true;
	}
}

UStaticMeshComponent* UNightGunsComponent::Part(const TCHAR* Name, USceneComponent* Parent, UStaticMesh* Mesh)
{
	UStaticMeshComponent* Made = NewObject<UStaticMeshComponent>(GetOwner(), Name);
	Made->SetStaticMesh(Mesh);
	Made->SetupAttachment(Parent);
	FirstPerson(Made);
	Made->RegisterComponent();
	return Made;
}

void UNightGunsComponent::BuildViewModel()
{
	auto Node = [this](const TCHAR* Name, USceneComponent* Parent)
	{
		USceneComponent* Made = NewObject<USceneComponent>(GetOwner(), Name);
		Made->SetupAttachment(Parent);
		Made->RegisterComponent();
		return Made;
	};
	Pivot = Node(TEXT("GunPivot"), Camera);
	BodyMesh = Part(TEXT("GunBody"), Pivot, nullptr);
	MagMesh = Part(TEXT("GunMag"), Pivot, nullptr);
	ActionMesh = Part(TEXT("GunAction"), Pivot, nullptr);
	SilenceMesh = Part(TEXT("GunSilencer"), Pivot, nullptr);
	SilenceMesh->SetVisibility(false);
	// The imported models point along -Y: a quarter turn points them along the view.
	for (UStaticMeshComponent* Mesh : { BodyMesh.Get(), MagMesh.Get(), ActionMesh.Get(), SilenceMesh.Get() })
	{
		Mesh->SetRelativeRotation(FRotator(0, 90, 0));
	}
	GunFrameTP = Node(TEXT("GunFrameThird"), GetOwner()->GetRootComponent());

	FlashRoot = Node(TEXT("MuzzleFlash"), Pivot);
	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	UMaterialInterface* Flame = LoadObject<UMaterialInterface>(nullptr, TEXT("/NightGuns/Materials/M_NG_Flash.M_NG_Flash"));
	for (int32 i = 0; i < 4; ++i) // a face-on burst and three tongues
	{
		UStaticMeshComponent* Sheet = Part(*FString::Printf(TEXT("Flame%d"), i), FlashRoot, Plane);
		Sheet->SetMaterial(0, Flame);
		Sheet->SetVisibility(false);
		FlashPlanes.Add(Sheet);
	}
	// The flash's light is an ordinary world light with shadows, but a small one: the shooter, the gun and a few
	// metres around. Across the road it is dark again.
	FlashLight = NewObject<UPointLightComponent>(GetOwner(), TEXT("MuzzleLight"));
	FlashLight->SetupAttachment(Pivot);
	FlashLight->SetMobility(EComponentMobility::Movable);
	FlashLight->SetIntensityUnits(ELightUnits::Candelas);
	FlashLight->SetIntensity(0.f);
	FlashLight->SetLightColor(FLinearColor(1.f, 0.6f, 0.24f), false);
	FlashLight->SetAttenuationRadius(FlashReach);
	FlashLight->SetSourceRadius(3.f);
	FlashLight->SetCastShadows(true);
	FlashLight->SetVisibility(false);
	FlashLight->RegisterComponent();

	// The gun's own fill: the guns are dark metal, and under a night sky nothing makes them read. This light
	// lights lighting channel 1 only, which only the gun and the arms are on.
	GunFill = NewObject<UPointLightComponent>(GetOwner(), TEXT("GunFill"));
	GunFill->SetupAttachment(Pivot);
	GunFill->SetMobility(EComponentMobility::Movable);
	GunFill->SetIntensityUnits(ELightUnits::Candelas);
	GunFill->SetIntensity(0.f);
	GunFill->SetLightColor(FLinearColor(0.62f, 0.74f, 1.f), false);
	GunFill->SetAttenuationRadius(220.f);
	GunFill->SetSourceRadius(6.f);
	GunFill->SetCastShadows(false);
	GunFill->SetLightingChannels(false, true, false);
	GunFill->SetRelativeLocation(FVector(-45.f, -30.f, 55.f)); // above, behind and left of the gun
	GunFill->RegisterComponent();

	// The arms get a light of their own: the gun's cold fill, on pale skin, made them glow.
	ArmFill = NewObject<UPointLightComponent>(GetOwner(), TEXT("ArmFill"));
	ArmFill->SetupAttachment(Pivot);
	ArmFill->SetMobility(EComponentMobility::Movable);
	ArmFill->SetIntensityUnits(ELightUnits::Candelas);
	ArmFill->SetIntensity(0.f);
	ArmFill->SetLightColor(FLinearColor(1.f, 0.78f, 0.58f), false);
	ArmFill->SetAttenuationRadius(220.f);
	ArmFill->SetSourceRadius(6.f);
	ArmFill->SetCastShadows(false);
	ArmFill->SetLightingChannels(false, false, true);
	ArmFill->SetRelativeLocation(FVector(-45.f, -30.f, 55.f));
	ArmFill->RegisterComponent();
}

void UNightGunsComponent::ShowGun(int32 Id)
{
	const bool bFirst = Shown < 0;
	Shown = Id;
	Pending = -1;
	BodyMesh->SetStaticMesh(GunMeshes[Id * 3]);
	MagMesh->SetStaticMesh(GunMeshes[Id * 3 + 1]);
	ActionMesh->SetStaticMesh(GunMeshes[Id * 3 + 2]);
	BodyMesh->EmptyOverrideMaterials();
	MagMesh->EmptyOverrideMaterials();
	ActionMesh->EmptyOverrideMaterials();
	// Bare metal shows only what it reflects, and a night sky gives it nothing: it reads as a black cut-out.
	// Held back from a mirror, it keeps its colour in the light of a lamp or a flash.
	for (UStaticMeshComponent* Mesh : { BodyMesh.Get(), MagMesh.Get(), ActionMesh.Get() })
	{
		for (int32 Slot = 0; Slot < Mesh->GetNumMaterials(); ++Slot)
		{
			if (UMaterialInstanceDynamic* Mid = Mesh->CreateAndSetMaterialInstanceDynamic(Slot))
			{
				float Metallic = 0.f;
				if (Mid->GetScalarParameterValue(TEXT("Metallic"), Metallic) && Metallic > 0.5f)
				{
					Mid->SetScalarParameterValue(TEXT("Metallic"), MetalHeldBack);
				}
			}
		}
	}
	bCycleArmed = bEjectPending = false;
	ShowSilencer();
	const FVector MuzzleAt = GunAnchors[Id].Muzzle;
	FlashRoot->SetRelativeLocation(MuzzleAt + FVector(2, 0, 0));
	FlashLight->SetRelativeLocation(MuzzleAt + FVector(32, 0, 6));
	if (!bFirst)
	{
		Send(ENightGunEvent::Handling, Pivot->GetComponentTransform(), TEXT("draw"));
	}
}

void UNightGunsComponent::BindInput()
{
	APawn* Pawn = Cast<APawn>(GetOwner());
	APlayerController* Player = LocalControllerOf(Pawn);
	if (!Player || !Player->GetLocalPlayer())
	{
		return;
	}
	auto* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(Player->GetLocalPlayer());
	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(Pawn->InputComponent);
	if (!Subsystem || !Input)
	{
		return;
	}
	if (!Mapping)
	{
		Mapping = NewObject<UInputMappingContext>(this);
		auto Action = [this](const FKey& Key)
		{
			UInputAction* Made = NewObject<UInputAction>(this);
			Made->ValueType = EInputActionValueType::Boolean;
			Mapping->MapKey(Made, Key);
			Actions.Add(Made);
			return Made;
		};
		const FKey Keys[] = { EKeys::LeftMouseButton, EKeys::RightMouseButton, EKeys::R, EKeys::B, EKeys::MouseScrollUp, EKeys::MouseScrollDown,
			EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine, EKeys::X };
		for (const FKey& Key : Keys)
		{
			Action(Key);
		}
	}
	if (BoundInputComponent.Get() != Input)
	{
		auto Down = [&](int32 At, void (UNightGunsComponent::*Do)()) { Input->BindAction(Actions[At], ETriggerEvent::Started, this, Do); };
		auto Up = [&](int32 At, void (UNightGunsComponent::*Do)()) { Input->BindAction(Actions[At], ETriggerEvent::Completed, this, Do); };
		Down(0, &UNightGunsComponent::OnFireDown);
		Up(0, &UNightGunsComponent::OnFireUp);
		Down(1, &UNightGunsComponent::OnAimDown);
		Up(1, &UNightGunsComponent::OnAimUp);
		Down(2, &UNightGunsComponent::Reload);
		Down(3, &UNightGunsComponent::CycleMode);
		Down(4, &UNightGunsComponent::OnWheelUp);
		Down(5, &UNightGunsComponent::OnWheelDown);
		void (UNightGunsComponent::*Slots[9])() = { &UNightGunsComponent::OnSlot1, &UNightGunsComponent::OnSlot2, &UNightGunsComponent::OnSlot3,
			&UNightGunsComponent::OnSlot4, &UNightGunsComponent::OnSlot5, &UNightGunsComponent::OnSlot6, &UNightGunsComponent::OnSlot7,
			&UNightGunsComponent::OnSlot8, &UNightGunsComponent::OnSlot9 };
		for (int32 i = 0; i < 9; ++i)
		{
			Down(6 + i, Slots[i]);
		}
		Down(15, &UNightGunsComponent::ToggleSilencer);
		BoundInputComponent = Input;
		bBound = true;
	}
	BoundLocalPlayer = Player->GetLocalPlayer();
	// The survivor clears every mapping when possessed, so ours is put back whenever it is gone.
	if (!Subsystem->HasMappingContext(Mapping))
	{
		Subsystem->AddMappingContext(Mapping, 1);
	}
}

void UNightGunsComponent::SetTrigger(bool bDown)
{
	if (bHolstered)
	{
		bFireHeld = false; // W002: LMB swings the melee weapon instead; a release still clears the trigger
		bClicked = false;
		return;
	}
	if (bDown && !bFireHeld)
	{
		bClicked = true;
		ClickAge = 0.f;
	}
	bFireHeld = bDown;
}

void UNightGunsComponent::Reload()
{
	if (bHolstered) { return; } // W002: put away for a melee weapon in hand
	State->ReloadTimeMultiplier = SkillReloadTimeMultiplier; // W004: snapshot the owner's multiplier for this reload
	if (State->StartReload())
	{
		ReloadDone = 0;
		Send(ENightGunEvent::ReloadStart, Pivot->GetComponentTransform(), State->bReloadEmpty ? TEXT("empty") : TEXT("partial"));
	}
}

void UNightGunsComponent::SelectGun(int32 Id)
{
	SetHolstered(false); // W002: drawing a gun (slot, wheel, code) puts the melee weapon away: one held weapon
	if (State->SwitchTo(Id))
	{
		Pending = Id;
		bClicked = false;
		Send(ENightGunEvent::Handling, Pivot->GetComponentTransform(), TEXT("holster"));
	}
}

void UNightGunsComponent::NextGun(int32 Step) { SelectGun((State->Current + Step + NumGuns) % NumGuns); }

void UNightGunsComponent::CycleMode()
{
	if (bHolstered) { return; } // W002: put away for a melee weapon in hand
	if (State->CycleMode())
	{
		Selector = 1.f;
		Send(ENightGunEvent::Handling, Pivot->GetComponentTransform(), TEXT("selector"));
	}
}

void UNightGunsComponent::SetModeIndex(int32 Index) { State->ModeAt[State->Current] = FMath::Clamp(Index, 0, State->Def().ModeCount - 1); }
void UNightGunsComponent::Refill()
{
	for (int32 i = 0; i < NumGuns; ++i) { State->Rounds[i] = Defs[i].Mag; }
	for (int32 i = 0; i < 8; ++i) { State->Reserve[i] = Ammo[i].Start; }
}
void UNightGunsComponent::Drain() { State->Rounds[State->Current] = 0; }
int32 UNightGunsComponent::GunIndex() const { return State->Current; }
FName UNightGunsComponent::GunId() const { return FName(GunAnchors[State->Current].Id); }
FString UNightGunsComponent::GunName() const { return State->Def().Name; }
int32 UNightGunsComponent::RoundsInGun() const { return State->InGun(); }
int32 UNightGunsComponent::RoundsInReserve() const { return State->InReserve(); }
FString UNightGunsComponent::ModeName() const { return State->Def().Cycle == ECycle::Pump ? TEXT("PUMP") : State->Def().Cycle == ECycle::Bolt ? TEXT("BOLT") : ModeNames[(int32)State->Mode()]; }
bool UNightGunsComponent::IsReloading() const { return State->IsReloading(); }

/** The back end of the gun in hand, cm along it from where it is held in the models (they point along -Y). */
float UNightGunsComponent::ButtX() const
{
	const UStaticMesh* Mesh = BodyMesh->GetStaticMesh();
	return Mesh ? -Mesh->GetBoundingBox().Max.Y : -25.f;
}

FVector UNightGunsComponent::AtShoulder() const
{
	const FGunAnchors& A = GunAnchors[Shown];
	if (State->Def().Casing == ECasing::Pistol && A.Muzzle.X < 20.f)
	{
		return FVector(46.f - EyesAheadThird, 5.f, -9.f) - A.Sight; // a pistol, at arm's length
	}
	// The butt in the shoulder, the sights just under the eye.
	return FVector(ButtAhead - EyesAheadThird - ButtX(), ShoulderRight, -SightUnderEye - A.Sight.Z);
}

/** Put away: a long gun slung across the back, a pistol at the right thigh. In the world. */
FTransform UNightGunsComponent::PutAway() const
{
	const FGunAnchors& A = GunAnchors[Shown];
	const FVector Ahead = GetOwner()->GetActorForwardVector(), Right = GetOwner()->GetActorRightVector(), Top = FVector::UpVector;
	const bool bPistol = State->Def().Casing == ECasing::Pistol && A.Muzzle.X < 20.f;
	const FName Bone = bPistol ? TEXT("thigh_r") : TEXT("spine_04");
	const FVector On = OwnerMesh ? OwnerMesh->GetSocketLocation(Bone) : GetOwner()->GetActorLocation();
	const FVector Point = bPistol ? On + Right * 9.f - Top * 14.f : On - Ahead * 16.f;
	const FVector Barrel = bPistol ? -Top : (Top * 0.82f - Right * 0.57f).GetSafeNormal();
	const FVector Sights = bPistol ? Ahead : (Right * 0.82f + Top * 0.57f).GetSafeNormal();
	const FQuat Turn = FRotationMatrix::MakeFromXZ(Barrel, Sights).ToQuat();
	const float Middle = bPistol ? A.Muzzle.X * 0.5f : (ButtX() + A.Muzzle.X) * 0.5f;
	return FTransform(Turn, Point - Turn.RotateVector(FVector(Middle, 0.f, 0.f)));
}

float UNightGunsComponent::AimAlpha() const
{
	const float X = FMath::Clamp(Aim, 0.f, 1.f);
	return X * X * X * (X * (X * 6.f - 15.f) + 10.f);
}

bool UNightGunsComponent::ScopeLens(FTransform& Out) const
{
	if (Shown < 0 || !GunAnchors[Shown].bHasLens || !Pivot)
	{
		return false;
	}
	Out = FTransform(Pivot->GetComponentQuat(), Pivot->GetComponentTransform().TransformPosition(GunAnchors[Shown].Lens));
	return true;
}

FTransform UNightGunsComponent::Muzzle() const
{
	if (!Pivot || Shown < 0)
	{
		return FTransform::Identity;
	}
	return FTransform(Pivot->GetComponentQuat(), Pivot->GetComponentTransform().TransformPosition(GunAnchors[Shown].Muzzle + FVector(SilencerLength, 0.f, 0.f)));
}

FVector UNightGunsComponent::SightInCamera() const
{
	const FGunAnchors& A = GunAnchors[Shown];
	return Camera->GetComponentTransform().InverseTransformPosition(
		Pivot->GetComponentTransform().TransformPosition(A.bHasLens ? A.Lens : A.Sight));
}

void UNightGunsComponent::Send(ENightGunEvent Type, const FTransform& At, FName Detail)
{
	if (UNightGunEvents* Events = GetWorld()->GetSubsystem<UNightGunEvents>())
	{
		FNightGunEvent Event;
		Event.Type = Type;
		Event.GunId = GunId();
		Event.Transform = At;
		Event.Detail = Detail;
		Event.Shooter = GetOwner();
		Event.bSuppressed = State->Def().Flash == EFlash::None || IsSilenced();
		Events->Send(Event);
	}
}

void UNightGunsComponent::Fire()
{
	const FGunDef& Def = State->Def();
	const FVector Eye = Camera->GetComponentLocation();
	const FVector Forward = Camera->GetForwardVector();
	const ACharacter* Walker = Cast<ACharacter>(GetOwner());
	const float Moving = FMath::Clamp<float>(GetOwner()->GetVelocity().Size2D() / 800.f, 0.f, 1.f);
	const bool bCrouched = Walker && Walker->bIsCrouched;
	const float Cone = (Aim > 0.8f ? Def.AdsSpread : Def.Spread) * (1.f + Moving * MoveSpread) * (bCrouched ? CrouchSpread : 1.f);

	const FTransform MuzzleAt = Muzzle();
	Send(ENightGunEvent::Shot, FTransform(Forward.Rotation(), MuzzleAt.GetLocation()));

	auto Scatter = [this](const FVector& Way, float Angle)
	{
		if (Angle <= 0.f) { return Way; }
		FVector U, V;
		Way.FindBestAxisVectors(U, V);
		const float R = FMath::Tan(Angle * FMath::Sqrt(Random.GetFraction()));
		const float A = Random.GetFraction() * 2.f * PI;
		return (Way + U * (FMath::Cos(A) * R) + V * (FMath::Sin(A) * R)).GetSafeNormal();
	};
	const FVector Aimed = Scatter(Forward, Cone);
	for (int32 Pellet = 0; Pellet < Def.Pellets; ++Pellet)
	{
		const FVector Way = Def.Pellets > 1 ? Scatter(Aimed, Def.PelletSpread) : Aimed;
		const FVector End = Eye + Way * Def.Range * 100.f;
		FHitResult Hit;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(NightGunShot), true, GetOwner());
		Query.bReturnPhysicalMaterial = true;
		const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, Eye, End, NightGuns::BulletChannel, Query);
		if (bHit)
		{
			Fx->Impact(Hit, Way, Def.Push);
			if (AActor* Target = Hit.GetActor())
			{
				static const float Damage[NumGuns] = { 22, 17, 28, 34, 26, 13, 15, 240, 110 };
				UGameplayStatics::ApplyPointDamage(Target, Damage[State->Current], Way, Hit,
					Cast<APawn>(GetOwner()) ? Cast<APawn>(GetOwner())->GetController() : nullptr, GetOwner(), nullptr);
			}
			if (UNightGunEvents* Events = GetWorld()->GetSubsystem<UNightGunEvents>())
			{
				FNightGunEvent Event;
				Event.Type = ENightGunEvent::Impact;
				Event.GunId = GunId();
				Event.Transform = FTransform(Hit.ImpactNormal.Rotation(), Hit.ImpactPoint);
				Event.HitActor = Hit.GetActor();
				Event.HitBone = Hit.BoneName; // W004: the survivor's Shooting XP tells a headshot by this bone
				Event.Surface = Hit.PhysMaterial.IsValid() ? (uint8)Hit.PhysMaterial->SurfaceType : 0;
				Events->Send(Event);
			}
		}
		if (Pellet < 3) // a few streaks stand for a shotgun's fan
		{
			Fx->Tracer(MuzzleAt.GetLocation(), bHit ? Hit.ImpactPoint : End);
		}
	}

	// The kick: part of it stays for you to pull down, the rest springs back.
	const float M = Aim > 0.8f ? AdsRecoilMult : 1.f;
	// W004: the owner's Shooting skill x traits multiplier (pushed by the pawn) scales the whole kick.
	const float Climb = Def.Recoil * M * SkillRecoilMultiplier * Random.FRandRange(1.f - RecoilJitter, 1.f + RecoilJitter);
	const float Side = Def.Recoil * M * SkillRecoilMultiplier * Def.RecoilSide * Random.FRandRange(-1.f, 1.f);
	if (APlayerController* Player = LocalControllerOf(GetOwner()))
	{
		FRotator View = Player->GetControlRotation();
		View.Pitch = FMath::Clamp<double>(FRotator::NormalizeAxis(View.Pitch) + FMath::RadiansToDegrees(Climb) * RecoilStays, -89.0, 89.0);
		View.Yaw -= FMath::RadiansToDegrees(Side) * RecoilStays;
		Player->SetControlRotation(View);
	}
	PunchSpeed += FVector2D(Climb, Side) * (1.f - RecoilStays) * RecoilImpulse;

	Kick = 1.f;
	KickRot = FVector(1.f, Random.FRandRange(-1.f, 1.f), Random.FRandRange(-1.f, 1.f));
	bCycleArmed = Def.Cycle != ECycle::Blowback;
	CycleDone = 0;
	const bool bSuppressed = Def.Flash == EFlash::None || IsSilenced();
	if (!bSuppressed)
	{
		FlashLeft = 0.045f;
		// By day the flash is a faint warm tint, at night it lights the street: it follows the sun's strength.
		float Sun = 0.f;
		for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
		{
			Sun = FMath::Max(Sun, It->GetLightComponent()->Intensity);
		}
		FlashDay = FMath::Lerp(1.f, 0.12f, FMath::Clamp<float>(Sun / 2.f, 0.f, 1.f));
		// The flame by kind of gun: how wide the burst is, how long the tongues, how many.
		const float Wide = Def.Flash == EFlash::Ball ? 30.f : Def.Flash == EFlash::Forked ? 17.f : Def.Flash == EFlash::Jets ? 14.f : 13.f;
		const float Long = Def.Flash == EFlash::Ball ? 36.f : Def.Flash == EFlash::Forked ? 34.f : Def.Flash == EFlash::Jets ? 26.f : 18.f;
		const float Roll = Random.FRandRange(0.f, 360.f);
		const float Grow = Random.FRandRange(0.8f, 1.2f);
		FlashPlanes[0]->SetRelativeTransform(FTransform(FRotator(90.f, 0.f, 0.f).Quaternion() * FRotator(0, Roll, 0).Quaternion(),
			FVector(3, 0, 0), FVector(Wide, Wide, 100.f) * Grow / 100.f));
		for (int32 i = 1; i < 4; ++i)
		{
			float Turn = Roll + 60.f * i;
			float Spread = 0.f;
			if (Def.Flash == EFlash::Forked) { Turn = 90.f + 120.f * i + Roll * 0.1f; Spread = 22.f; }
			if (Def.Flash == EFlash::Jets) { Turn = i == 1 ? 0.f : i == 2 ? 180.f : 90.f; Spread = i == 3 ? 0.f : 65.f; }
			const FQuat Around = FRotator(0, 0, Turn).Quaternion();
			const FQuat Out = Around * FRotator(0, Spread, 0).Quaternion();
			const float Length = Long * Grow * Random.FRandRange(0.75f, 1.2f);
			FlashPlanes[i]->SetRelativeTransform(FTransform(Out, Out.GetForwardVector() * Length * 0.45f,
				FVector(Length, Wide * 0.55f, 100.f) / 100.f));
		}
	}
	Fx->Smoke(MuzzleAt.GetLocation() + Forward * 8.f, Forward * 70.f + GetOwner()->GetVelocity(), bSuppressed ? 1 : 3, bSuppressed ? 2.f : 3.5f);
	if (Def.Cycle == ECycle::Blowback)
	{
		Eject();
	}
	else
	{
		bEjectPending = true;
	}
}

void UNightGunsComponent::Eject()
{
	bEjectPending = false;
	const FGunPose& P = NightGuns::Pose(State->Current);
	const FTransform Frame = Pivot->GetComponentTransform();
	const FTransform At(Frame.GetRotation(), Frame.TransformPosition(P.EjectAt));
	FVector Velocity = Frame.TransformVectorNoScale(P.EjectDir.GetSafeNormal()) * P.EjectSpeed * 100.f;
	Velocity += FVector(Random.FRandRange(-20, 20), Random.FRandRange(-20, 20), Random.FRandRange(-20, 20)) + GetOwner()->GetVelocity();
	const int32 Kind = (int32)State->Def().Casing;
	Send(ENightGunEvent::Casing, At, CasingWords[Kind]);
	Fx->Casing(GunId(), Kind, At, Velocity, Random);
	Fx->Smoke(At.GetLocation(), FVector::ZeroVector, 1, 1.5f);
}

/** Each part of a reload, a pump or a bolt says so once, as it happens. */
void UNightGunsComponent::HandlingEvents(float Dt, float Cycle)
{
	const FGunDef& Def = State->Def();
	const bool bReloading = State->IsReloading();
	const FTransform At = Pivot->GetComponentTransform();
	auto Say = [&](const TCHAR* What) { Send(ENightGunEvent::Handling, At, What); };
	if (bReloading && !Def.bShells)
	{
		struct FStep { float At; const TCHAR* What; };
		static const FStep Empty[] = { { 0.05f, TEXT("mag_release") }, { 0.13f, TEXT("mag_out") }, { 0.5f, TEXT("mag_in") }, { 0.62f, TEXT("mag_slap") }, { 0.86f, TEXT("bolt_rack") } };
		static const FStep Partial[] = { { 0.06f, TEXT("mag_release") }, { 0.16f, TEXT("mag_out") }, { 0.6f, TEXT("mag_in") }, { 0.74f, TEXT("mag_slap") } };
		const FStep* Steps = State->bReloadEmpty ? Empty : Partial;
		const int32 Num = State->bReloadEmpty ? 5 : 4;
		const float U = State->ReloadProgress();
		for (int32 i = 0; i < Num; ++i)
		{
			if (U >= Steps[i].At && !(ReloadDone & (1u << i)))
			{
				ReloadDone |= 1u << i;
				Say(Steps[i].What);
				if (i == 1 && MagMesh->GetStaticMesh())
				{
					const FTransform Frame = Pivot->GetComponentTransform();
					const FTransform MagAt(Frame.GetRotation() * FRotator(0, 90, 0).Quaternion(),
						Frame.TransformPosition(NightGuns::Pose(State->Current).MagOut * 0.35f));
					Fx->DropMagazine(GunId(), MagMesh->GetStaticMesh(), MagAt,
						Frame.TransformVectorNoScale(FVector(-30, 20, -120)) + GetOwner()->GetVelocity());
				}
			}
		}
	}
	if (Def.bShells && (bReloading || bWasReloading))
	{
		if (LastRounds >= 0 && State->InGun() > LastRounds) { Say(TEXT("shell_in")); }
		if (bWasReloading && !bReloading && Def.Cycle == ECycle::Pump && State->SinceShot > Def.Interval)
		{
			Say(TEXT("pump_back"));
			PumpForwardIn = 0.15f;
		}
	}
	if (PumpForwardIn >= 0.f && (PumpForwardIn -= Dt) < 0.f) { Say(TEXT("pump_fwd")); }
	if (bWasReloading && !bReloading && State->SinceShot > 0.05f && Pending < 0 && State->DrawLeft <= 0.f)
	{
		Send(ENightGunEvent::ReloadEnd, At);
	}
	bWasReloading = bReloading;
	LastRounds = State->InGun();
	if (bCycleArmed)
	{
		const float A = 0.18f, B = Def.Interval - 0.12f;
		const bool bBolt = Def.Cycle == ECycle::Bolt;
		const float Times[4] = { bBolt ? A : A + 0.25f * (B - A), bBolt ? A + 0.3f * (B - A) : A + 0.65f * (B - A), A + 0.6f * (B - A), B - 0.05f };
		const TCHAR* Words[4] = { bBolt ? TEXT("bolt_up") : TEXT("pump_back"), bBolt ? TEXT("bolt_back") : TEXT("pump_fwd"), TEXT("bolt_fwd"), TEXT("bolt_down") };
		bool bAll = true;
		for (int32 i = 0; i < (bBolt ? 4 : 2); ++i)
		{
			if (CycleDone & (1u << i)) { continue; }
			if (State->SinceShot >= Times[i]) { CycleDone |= 1u << i; Say(Words[i]); }
			else { bAll = false; }
		}
		if (bAll) { bCycleArmed = false; }
	}
}

void UNightGunsComponent::Recoil(float Dt)
{
	APlayerController* Player = LocalControllerOf(GetOwner());
	const FVector2D Before = Punch;
	// Small steps: the spring is stiff and a slow frame would shake it apart.
	for (float Left = Dt; Left > 0.f; Left -= 0.008f)
	{
		const float H = FMath::Min(Left, 0.008f);
		PunchSpeed += (-Punch * RecoilK - PunchSpeed * RecoilD) * H;
		Punch += PunchSpeed * H;
	}
	if (Player)
	{
		const FVector2D Moved = Punch - Before;
		FRotator View = Player->GetControlRotation();
		View.Pitch = FMath::Clamp<double>(FRotator::NormalizeAxis(View.Pitch) + FMath::RadiansToDegrees(Moved.X), -89.0, 89.0);
		View.Yaw -= FMath::RadiansToDegrees(Moved.Y);
		Player->SetControlRotation(View);
	}
}

void UNightGunsComponent::Pose(float Dt)
{
	const FGunDef& Def = State->Def();
	if (Pending >= 0 && State->DrawLeft / State->DrawTotal <= 0.5f)
	{
		ShowGun(Pending);
	}
	const NightGuns::FGunPose& P = NightGuns::Pose(Shown);
	const FGunAnchors& A = GunAnchors[Shown];
	const bool bReloading = State->IsReloading();

	// From behind (a camera arm drawn out) the gun is held at the shoulder in a frame of its own, not on the camera.
	const USceneComponent* EyeParent = Camera->GetAttachParent();
	const APawn* Pawn = Cast<APawn>(GetOwner());
	// A game that keeps the view behind tags its pawn: a camera pushed in by a wall is still behind.
	const bool bThird = EyeParent && (GetOwner()->ActorHasTag(TEXT("SeenFromBehind"))
		|| FVector::Dist(Camera->GetComponentLocation(), EyeParent->GetComponentLocation()) > ThirdFrom);
	if (bThird != bViewThird)
	{
		SetView(bThird);
	}
	bBehind = bThird;
	if (bThird && Pawn)
	{
		const FRotator View = Pawn->GetControlRotation();
		const FVector Eyes = EyeParent->GetComponentLocation() + FRotator(0.f, View.Yaw, 0.f).RotateVector(FVector(EyesAheadThird, 0.f, 0.f));
		GunFrameTP->SetWorldLocationAndRotation(Eyes, View);
	}
	const float Draw = FMath::Clamp(State->DrawLeft / State->DrawTotal, 0.f, 1.f);
	const float Lower = FMath::Clamp(Pending >= 0 ? (1.f - Draw) * 2.f : Draw * 2.f, 0.f, 1.f);

	ACharacter* Walker = Cast<ACharacter>(GetOwner());
	const float Speed = GetOwner()->GetVelocity().Size2D() / 100.f; // m/s
	const APlayerController* Player = LocalControllerOf(GetOwner());
	const bool bShift = Player && Player->IsInputKeyDown(EKeys::LeftShift);
	const bool bAiming = bAimHeld && !bReloading && Pending < 0;
	const bool bSprinting = bShift && Speed > 5.5f && !bAiming && !bReloading && State->SinceShot > SprintFireHold && !bFireHeld;
	Aim = Toward(Aim, bAiming ? 1.f : 0.f, Dt / (bAiming ? Def.AdsRaise : Def.AdsLower));
	Sprint = Toward(Sprint, bSprinting ? 1.f : 0.f, Dt / SprintPoseTime);
	ReloadWeight = Toward(ReloadWeight, bReloading ? 1.f : 0.f, Dt / 0.2f);

	// Aiming walks slower; the walker keeps its own speeds otherwise.
	if (Walker)
	{
		UCharacterMovementComponent* Move = Walker->GetCharacterMovement();
		if (bAimHeld && !bSlowed) { bSlowed = true; WalkSpeed = 500.f; Move->MaxWalkSpeed = WalkSpeed * 0.55f; }
		else if (!bAimHeld && bSlowed) { bSlowed = false; Move->MaxWalkSpeed = bShift ? 800.f : WalkSpeed; }
	}

	// Working a bolt takes the eye off the sights for a moment.
	const float ScopeBreak = Def.Cycle == ECycle::Bolt ? Pulse(State->SinceShot, 0.18f, Def.Interval - 0.12f) : 0.f;
	const float Aimed = AimAlpha() * (1.f - 0.85f * ScopeBreak);

	const FVector Eye = A.bHasLens ? A.Lens : A.Sight;
	const FVector AdsAt = -Eye + FVector(P.AdsDist, 0, 0);
	FVector Pos = FMath::Lerp(P.Hip, AdsAt, Aimed);
	Pos.X -= HipPull * (1.f - Aimed); // the gun is brought in toward the body, where arms can hold it
	if (bThird) { Pos = AtShoulder(); } // aimed or not, it is up at the shoulder
	FRotator Rot = FRotator::ZeroRotator;
	float W = Ease(Sprint);
	Pos = FMath::Lerp(Pos, Def.bCarryHigh ? G(0.13f, -0.3f, -0.44f) : G(0.2f, -0.42f, -0.55f), W);
	Rot = Mix(Rot, Def.bCarryHigh ? GRot(1.f, 0.25f, -0.15f) : GRot(-0.5f, 0.55f, 0.2f), W);
	W = Ease(ReloadWeight);
	Pos = FMath::Lerp(Pos, P.Hip + G(-0.03f, 0.03f, 0.03f), W);
	Rot = Mix(Rot, P.ReloadRot, W);
	W = Ease(Lower);
	Pos = FMath::Lerp(Pos, P.Hip + G(0, -0.3f, 0.05f), W);
	Rot = Mix(Rot, GRot(-0.9f, 0, 0), W);

	// The action: a slide or handle snaps back, a pump or bolt is worked by hand.
	float Cycle = Def.Cycle == ECycle::Blowback
		? Pulse(State->SinceShot, 0.f, FMath::Min(0.08f, Def.Interval))
		: Pulse(State->SinceShot, 0.18f, Def.Interval - 0.12f);
	const float U = State->ReloadProgress();
	if (bReloading && !Def.bShells && State->bReloadEmpty)
	{
		Cycle = FMath::Max(Cycle, Pulse(U, 0.84f, 0.97f)); // an empty gun: rack it after the new magazine
	}
	HandlingEvents(Dt, Cycle);
	ActionMesh->SetRelativeLocation(P.ActionTravel * Cycle);
	if (bEjectPending && Cycle >= 0.6f)
	{
		Eject();
	}
	if (Def.Cycle == ECycle::Bolt)
	{
		Rot += GRot(0.06f, 0, -0.3f) * (Cycle * (1.f - Aim));
	}

	// The magazine: out, away, a fresh one back in.
	float Out = 0.f;
	float Slap = 0.f;
	if (bReloading && !Def.bShells)
	{
		if (State->bReloadEmpty)
		{
			Out = Smooth(0.12f, 0.3f, U) - Smooth(0.42f, 0.6f, U);
			Slap = Pulse(U, 0.6f, 0.7f);
		}
		else
		{
			Out = Smooth(0.14f, 0.34f, U) - Smooth(0.52f, 0.76f, U);
			Slap = Pulse(U, 0.74f, 0.84f);
		}
	}
	MagMesh->SetRelativeLocation(P.MagOut * Out);
	Rot += GRot(0.12f, 0, 0) * Slap;

	// The gun's own kick, the click on empty, the selector, breathing, the walk and lagging behind the view.
	Kick = FMath::Max(0.f, Kick - Dt * 12.f * Kick - Dt * 0.5f);
	const float Strength = FMath::Clamp(Def.Recoil * 5.f, 0.03f, 0.22f) * (1.f - 0.5f * Aim) * SkillRecoilMultiplier; // W004: same kick, seen from behind
	Pos.X -= Kick * (0.03f + Strength * 0.25f) * 100.f;
	Pos.Z += Kick * 1.2f * Aimed;
	Rot += GRot(KickRot.X, KickRot.Y * 0.35f, KickRot.Z * 0.5f) * (Kick * Strength);
	Dry = FMath::Max(0.f, Dry - Dt / 0.14f);
	Rot += GRot(-1.f, 0, 0.6f) * (0.03f * FMath::Sin(Dry * PI) * (1.f - 0.5f * Aim));
	Selector = FMath::Max(0.f, Selector - Dt / 0.22f);
	Rot += GRot(-0.2f, 0, 1.f) * (0.09f * FMath::Sin(Selector * PI) * (1.f - 0.6f * Aim));
	IdleTime += Dt;
	const float Calm = (1.f - Aimed) * (1.f - FMath::Clamp<float>(Speed / 2.f, 0.f, 1.f));
	Pos.Z += FMath::Sin(IdleTime * 1.7f) * 0.35f * Calm;
	Bob += Dt * Speed * 1.6f;
	const float Amount = FMath::Min(Speed / 5.f, 1.6f) * (1.f - 0.85f * Aimed);
	Pos.Y += FMath::Cos(Bob) * 1.2f * Amount;
	Pos.Z += FMath::Abs(FMath::Sin(Bob)) * 1.5f * Amount;
	if (Player && Dt > 0.f)
	{
		const FRotator View = Player->GetControlRotation();
		const FVector2D Turn(FMath::FindDeltaAngleDegrees(LastView.Yaw, View.Yaw), FMath::FindDeltaAngleDegrees(LastView.Pitch, View.Pitch));
		LastView = View;
		const FVector2D Want = (Turn / Dt * 0.012f).ClampAxes(-3.4f, 3.4f);
		Sway = FMath::Lerp(Sway, Want, 1.f - FMath::Exp(-10.f * Dt));
	}
	Rot += FRotator(-Sway.Y, -Sway.X, Sway.X * 0.5f) * (1.f - 0.7f * Aimed) * SkillScopeSwayMultiplier; // W004: Shooting sway

	// Aimed, the gun turns about the eye point, so the sight stays on the eye line whatever tilts it.
	const FQuat Turned = Rot.Quaternion();
	FVector At = Pos + (Eye - Turned.RotateVector(Eye)) * (bThird ? 0.f : Aimed);
	Pivot->SetRelativeLocationAndRotation(At, Turned);
	const FTransform Held = Pivot->GetComponentTransform(); // where the hands go to
	const float Hands = bThird ? Ease(Raise) : 1.f;
	if (bThird && Raise < 1.f)
	{
		FTransform Carried = PutAway();
		Carried.BlendWith(Held, Hands);
		Pivot->SetWorldLocationAndRotation(Carried.GetLocation(), Carried.GetRotation());
	}

	// Hands: the right on the grip (or the bolt), the left on the front, the pump, the magazine or the port.
	FVector Right = A.Grip, Left = A.Support;
	if (Def.Cycle == ECycle::Pump) { Left += P.ActionTravel * Cycle; }
	else if (Def.Cycle == ECycle::Bolt) { Right = FMath::Lerp(Right, G(0.06f, 0.04f, 0.11f) + P.ActionTravel * Cycle, Cycle); }
	if (bReloading && !Def.bShells)
	{
		const float Grab = Smooth(0.04f, 0.14f, U) - Smooth(0.76f, 0.9f, U);
		Left = FMath::Lerp(Left, A.MagAt + P.MagOut * Out, Grab);
	}
	else if (bReloading)
	{
		Left = FMath::Lerp(A.Port + G(-0.05f, -0.28f, 0.1f), A.Port, Pulse(U, 0.f, 1.f));
	}
	const bool bPalmOpen = bReloading && Def.bShells;
	PoseBody(Right, Left, bPalmOpen, Def.Cycle == ECycle::Bolt && Cycle > 0.3f, Held, Hands);

	// The view zooms with the sights.
	// A walker that sets its own field of view each frame (S097) keeps it: the sights zoom from where it put it.
	if (!FMath::IsNearlyEqual(Camera->FieldOfView, LastFov, 0.01f)) { BaseFov = Camera->FieldOfView; }
	// From behind the camera's own closing in is the zoom; only a scope narrows the view further.
	const float Zoomed = bThird ? BaseFov * (A.bHasLens ? 0.7f : 1.f) : Across(Def.AdsFov);
	LastFov = FMath::Lerp(BaseFov, Zoomed, AimAlpha());
	Camera->SetFieldOfView(LastFov);
	const bool bScoped = bFlatScope && A.bHasLens && Aimed > 0.92f && !bThird;
	for (UStaticMeshComponent* Mesh : { BodyMesh.Get(), MagMesh.Get(), ActionMesh.Get() })
	{
		Mesh->SetVisibility(!bScoped);
	}
	SilenceMesh->SetVisibility(!bScoped && IsSilenced());
	if (ArmsFP) { ArmsFP->SetVisibility(!bScoped && !bThird); }
}

void UNightGunsComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	const bool bLocalNow = LocalControllerOf(GetOwner()) != nullptr;
	if (bLocalNow != bLocallyActive)
	{
		SetLocallyActive(bLocalNow);
	}
	if (!bLocallyActive)
	{
		return;
	}
	if (!ArmsFP && OwnerMesh && OwnerMesh->GetSkeletalMeshAsset())
	{
		BuildBody();
	}
	BindInput();
	const float Dt = FMath::Min(DeltaTime, 0.05f);
	if (bHolstered)
	{
		TickLoot(Dt); // W002: put away (a melee weapon is in hand): keys stay bound so a draw works, but nothing poses or fires
		return;
	}

	// The flash lasts a frame or two: it goes out before this frame's shot may light it again.
	if (FlashLeft > 0.f)
	{
		FlashLeft -= Dt;
	}

	const float CarriedCooldown = State->Cooldown - Dt;
	State->Step(Dt);
	if (bClicked && (ClickAge += Dt) > 0.2f)
	{
		bClicked = false;
	}
	// Seen from behind, the gun comes up to be aimed or fired (it fires once it is up) and is put away again.
	UpHold = bFireHeld || bClicked || bAimHeld || State->IsReloading() ? StaysUp : FMath::Max(0.f, UpHold - DeltaTime); // real seconds
	Raise = Toward(Raise, UpHold > 0.f ? 1.f : 0.f, Dt / (UpHold > 0.f ? ComesUp : GoesAway));
	if (Pending < 0 && (!bViewThird || Raise > 0.9f) && State->Pulls(bFireHeld, bClicked))
	{
		if (State->TryFire())
		{
			bClicked = false;
			// Keep the gun's rate when frames do not land on it.
			if (CarriedCooldown < 0.f && CarriedCooldown > -Dt) { State->Cooldown += CarriedCooldown; }
			Fire();
		}
		else if (bClicked && State->InGun() <= 0 && !State->IsReloading() && State->DrawLeft <= 0.f)
		{
			bClicked = false;
			Dry = 1.f;
			Send(ENightGunEvent::DryClick, Pivot->GetComponentTransform());
		}
	}
	Recoil(Dt);
	Pose(Dt);
	TickLoot(Dt);

	const bool bLit = FlashLeft > 0.f;
	for (UStaticMeshComponent* Sheet : FlashPlanes)
	{
		Sheet->SetVisibility(bLit);
	}
	const FGunDef& Def = State->Def();
	// Brighter for a shotgun's ball and a sniper's brake, and dying away over its few frames.
	const bool bOld = CVarFlashOld.GetValueOnGameThread() != 0;
	float Candelas = Def.Flash == EFlash::Ball ? FlashBall : Def.Flash == EFlash::Jets ? FlashJets : Def.Flash == EFlash::Forked ? FlashForked : FlashRound;
	if (bOld) { Candelas = Def.Flash == EFlash::Ball ? 100.f : Def.Flash == EFlash::Jets ? 85.f : Def.Flash == EFlash::Forked ? 62.f : 40.f; }
	FlashLight->SetAttenuationRadius(bOld ? 1500.f : FlashReach);
	FlashLight->SetIntensity(bLit ? Candelas * FlashDay * (bOld ? 1.f : 0.45f + 0.55f * FMath::Clamp(FlashLeft / 0.045f, 0.f, 1.f)) : 0.f);
	FlashLight->SetVisibility(bLit);
	// The sun's light twice a second: the fill is for the dark.
	if ((SunCheck -= Dt) <= 0.f)
	{
		SunCheck = 0.5f;
		float Sun = 0.f;
		for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
		{
			Sun = FMath::Max(Sun, It->GetLightComponent()->IsVisible() ? It->GetLightComponent()->Intensity : 0.f);
		}
		NightAmount = 1.f - FMath::Clamp<float>(Sun / 2.f, 0.f, 1.f);
	}
	GunFill->SetIntensity(FillNight * (0.15f + 0.85f * NightAmount));
	GunFill->SetVisibility(true);
	ArmFill->SetIntensity(CVarArmFill.GetValueOnGameThread() * (0.15f + 0.85f * NightAmount));
	ArmFill->SetVisibility(true);
}
