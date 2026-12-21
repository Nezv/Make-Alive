#include "Survivor/Character/MASurvivorCharacter.h"

#include "AbilitySystemComponent.h"
#include "Animation/AnimInstance.h"
#include "Camera/CameraComponent.h"
#include "City/Interactables/ClimbRoute.h"
#include "Combat/MAMeleeCombatComponent.h"
#include "MALightingRig.h" // W007: the street rig's night amount is the darkness feed
#include "Combat/MASurvivorGrappleComponent.h"
#include "Survivor/Creation/MAPersonaRoller.h" // W007: DefenceWord, for the mantra hook's log line
#include "Survivor/Condition/MAPlagueReanimationSubsystem.h" // W006 (P107): fever start, death cause, the vial cure
#include "Survivor/Condition/MASurvivorSkillsComponent.h"
#include "Survivor/Condition/MASurvivorStressComponent.h" // W007 (P217)
#include "Zombies/Body/MAZombieCharacter.h" // W007: nearest living zombie actor, for the near-presence feed
#include "Zombies/Body/MAZombieDamageComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "GameplayEffect.h"
#include "GameplayTagContainer.h"
#include "GameplayTagsManager.h"
#include "GroomComponent.h"
#include "Data/MALootTableData.h"
#include "Data/MAWeaponData.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Items/Loot.h"
#include "Game/MAGameState.h"
#include "Items/MAInventoryComponent.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorPlayerController.h"
#include "Net/UnrealNetwork.h"
#include "Perception/AISense_Hearing.h"
#include "Physics/MAFootstepComponent.h"
#include "Physics/MARagdollComponent.h"
#include "Physics/MATraversalPhysics.h"
#include "NightGunsComponent.h"
#include "Game/Options.h"
#include "ScopeLookModifier.h"
#include "Survivor/Character/Survivor.h"
#include "TimerManager.h"
#include "UObject/UnrealType.h"
#include "UObject/UObjectGlobals.h"

DEFINE_LOG_CATEGORY_STATIC(LogMASurvivor, Log, All);

namespace
{
	constexpr float Radius = 40.f, HalfHeight = 90.f, CrouchedHalf = 55.f;
	constexpr float StandEye = 165.f - HalfHeight, CrouchEye = 100.f - CrouchedHalf; // above the capsule's centre
	constexpr float StandardEye = 165.f, EyeUnderCrown = 11.f;
	constexpr float WalkSpeed = 500.f, SprintSpeed = 800.f, CrouchSpeed = 250.f;
	constexpr float DegreesPerPixel = 0.126f;
	constexpr float ClimbSpeed = 220.f;
	constexpr float EyesAhead = 18.f; // clear of the chest and neck
	constexpr float LeanOut = 22.f;   // further forward when looking straight down
	struct FView { float Back, Right, Up, Fov; };
	constexpr FView Walking = { 245.f, 45.f, -8.f, 80.f }, Aiming = { 122.f, 41.f, 8.f, 70.f };
	constexpr float EyesFov = 105.f;
	constexpr float MaxLootDistance2DCm = 250.f;
	// W001: the melee weapons V cycles through: the DA_Weapon_<id> assets under /Game/Authored/Data/Weapons.
	constexpr const TCHAR* MeleeWeaponIds[] = { TEXT("knife"), TEXT("machete"), TEXT("tire_iron"), TEXT("crowbar"), TEXT("katana"), TEXT("shovel"), TEXT("bat"), TEXT("fire_axe") };
	constexpr int32 MeleeWeaponCount = static_cast<int32>(sizeof(MeleeWeaponIds) / sizeof(MeleeWeaponIds[0]));

	/** The options of this actor's game instance. Null without one (the editor's own world, the checks). */
	UMAOptionsSubsystem* OptionsOf(const AActor* Actor)
	{
		const UWorld* World = Actor ? Actor->GetWorld() : nullptr;
		const UGameInstance* Game = World ? World->GetGameInstance() : nullptr;
		return Game ? Game->GetSubsystem<UMAOptionsSubsystem>() : nullptr;
	}

	void ApplyUnarmedAnimBlueprint(USkeletalMeshComponent* Mesh)
	{
		if (!Mesh)
		{
			return;
		}
		if (UClass* Moves = LoadClass<UAnimInstance>(nullptr,
			TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed.ABP_Unarmed_C")))
		{
			Mesh->SetAnimInstanceClass(Moves);
		}
		// ABP_Unarmed holds each foot on the mannequin's helper bone (ik_foot_l, ik_foot_r). A MetaHuman body has
		// none, so her feet would stay planted while she runs: the holding is turned off when absent.
		UAnimInstance* Anim = Mesh->GetAnimInstance();
		if (!Anim || Mesh->GetBoneIndex(TEXT("ik_foot_l")) != INDEX_NONE)
		{
			return;
		}
		for (TFieldIterator<FStructProperty> Node(Anim->GetClass()); Node; ++Node)
		{
			if (Node->Struct->GetName() == TEXT("AnimNode_ControlRig"))
			{
				if (const FFloatProperty* Alpha = CastField<FFloatProperty>(Node->Struct->FindPropertyByName(TEXT("Alpha"))))
				{
					Alpha->SetPropertyValue_InContainer(Node->ContainerPtrToValuePtr<void>(Anim), 0.f);
				}
			}
		}
	}

	void FollowTarget(AActor* Person, USkinnedMeshComponent* Body, USkinnedMeshComponent* HeadTarget)
	{
		if (!Person)
		{
			return;
		}
		TInlineComponentArray<USkeletalMeshComponent*> Meshes(Person);
		for (USkeletalMeshComponent* PartMesh : Meshes)
		{
			// Dice attaches HairMesh to the face head socket. Copying body bones rotates it twice.
			if (PartMesh->GetSkeletalMeshAsset() && PartMesh->GetFName() != TEXT("HairMesh"))
			{
				PartMesh->SetLeaderPoseComponent(PartMesh->GetName() == TEXT("Face") ? HeadTarget : Body, true);
			}
		}
	}
}

ASurvivorCharacter::ASurvivorCharacter()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);

	AutoPossessAI = EAutoPossessAI::Disabled;
	bUseControllerRotationYaw = false;

	GetCapsuleComponent()->InitCapsuleSize(Radius, HalfHeight);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore); // other survivors don't pull the camera arm in
	GetMesh()->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -HalfHeight), FRotator(0.f, -90.f, 0.f));

	Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("Arm"));
	Arm->SetupAttachment(GetCapsuleComponent());
	Arm->SetRelativeLocation(FVector(EyesAhead, 0.f, StandEye));
	Arm->TargetArmLength = 0.f;
	Arm->bUsePawnControlRotation = true;
	Arm->bDoCollisionTest = false;

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Eyes"));
	Camera->SetupAttachment(Arm, USpringArmComponent::SocketName);
	Camera->SetFieldOfView(EyesFov);

	Head = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Head"));
	Head->SetupAttachment(GetMesh());
	Head->SetOwnerNoSee(true);
	Head->bCastHiddenShadow = true;

	AbilitySystem = CreateDefaultSubobject<UAbilitySystemComponent>(TEXT("AbilitySystem"));
	AbilitySystem->SetIsReplicated(true);
	AbilitySystem->SetReplicationMode(EGameplayEffectReplicationMode::Mixed);

	Attributes = CreateDefaultSubobject<UMASurvivorAttributeSet>(TEXT("Attributes"));
	Inventory = CreateDefaultSubobject<UMAInventoryComponent>(TEXT("Inventory"));
	Ragdoll = CreateDefaultSubobject<UMARagdollComponent>(TEXT("Ragdoll"));
	Melee = CreateDefaultSubobject<UMAMeleeCombatComponent>(TEXT("Melee"));
	Grapple = CreateDefaultSubobject<UMASurvivorGrappleComponent>(TEXT("Grapple"));
	Skills = CreateDefaultSubobject<UMASurvivorSkillsComponent>(TEXT("Skills")); // W004 (P108)
	Stress = CreateDefaultSubobject<UMASurvivorStressComponent>(TEXT("Stress")); // W007 (P217)

	UCharacterMovementComponent* Movement = GetCharacterMovement();
	Movement->bRunPhysicsWithNoController = true;
	Movement->bOrientRotationToMovement = true;
	Movement->RotationRate = FRotator(0.f, 360.f, 0.f);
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

void ASurvivorCharacter::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASurvivorCharacter, Profile);
	DOREPLIFETIME(ASurvivorCharacter, bHasProfile);
	DOREPLIFETIME(ASurvivorCharacter, bStaggered);
	DOREPLIFETIME(ASurvivorCharacter, bExhausted);
	DOREPLIFETIME(ASurvivorCharacter, bSteadyScopeBreathing);
	DOREPLIFETIME(ASurvivorCharacter, bDeepSwimming);
}

void ASurvivorCharacter::BeginPlay()
{
	Super::BeginPlay();

	if (AbilitySystem)
	{
		AbilitySystem->InitAbilityActorInfo(this, this);
	}

	if (Attributes)
	{
		// W002 (P104): blood drips (the trail hook, and bleeding out) and the lethal infection (the death path).
		Attributes->OnBleedDrip.AddUObject(this, &ASurvivorCharacter::HandleBleedDrip);
		Attributes->OnInfectionLethal.AddUObject(this, &ASurvivorCharacter::HandleInfectionLethal);
	}

	// W007 (P217 hookups 2 and 10): a landed neck bite feeds the stress (the grapple's ended delegate says the
	// bite landed, after ApplyBite already applied it zombie-side), and the peak's voice lines are logged until
	// the P218 voice banks render them. Both delegates die with their components, like the attributes binds above.
	if (Grapple)
	{
		Grapple->OnGrappleEnded.AddDynamic(this, &ASurvivorCharacter::HandleGrappleEndedForStress);
	}
	if (Stress)
	{
		Stress->OnVoiceLineRequested.AddUObject(this, &ASurvivorCharacter::HandleStressVoiceLine);
	}

	// W006 (P107 hookup 3): the plague subsystem watches this survivor from spawn (its 0.5 s scan would too).
	if (UMAPlagueReanimationSubsystem* Plague = UMAPlagueReanimationSubsystem::Get(GetWorld()))
	{
		Plague->RegisterSurvivor(this);
	}

	// W004: Shooting XP rides the world's gun events (the NightJoin pattern): every survivor pawn listens and
	// only its own shots count (HandleGunEvent checks the shooter). Dynamic, so EndPlay unbinds by function.
	if (UWorld* World = GetWorld())
	{
		if (UNightGunEvents* Events = World->GetSubsystem<UNightGunEvents>())
		{
			GunEvents = Events;
			Events->OnGunEvent.AddDynamic(this, &ASurvivorCharacter::HandleGunEvent);
		}
	}

	// P325: a timed scavenge ends later, in the container: its Wits XP comes back through here (server)
	if (HasAuthority())
	{
		ScavengeDoneHandle = ALootContainer::OnAnyScavengeDone().AddUObject(this, &ASurvivorCharacter::HandleScavengeDone);
	}

	if (bHasProfile)
	{
		ApplyAppearance();
	}
	else
	{
		bPendingAppearance = true;
	}
}

void ASurvivorCharacter::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UNightGunEvents* Events = GunEvents.Get()) // W004: unbind the gun events (see BeginPlay)
	{
		Events->OnGunEvent.RemoveDynamic(this, &ASurvivorCharacter::HandleGunEvent);
	}
	GunEvents.Reset();
	ALootContainer::OnAnyScavengeDone().Remove(ScavengeDoneHandle); // P325 (see BeginPlay)
	if (ALootContainer* Focused = FocusedLoot.Get())
	{
		Focused->SetFocusedItem(INDEX_NONE);
	}
	if (Grapple) // W007: unbind the grapple-ended stress hook (see BeginPlay); the voice hook dies with Stress itself
	{
		Grapple->OnGrappleEnded.RemoveDynamic(this, &ASurvivorCharacter::HandleGrappleEndedForStress);
	}
	if (const UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(StaggerTimer);
		World->GetTimerManager().ClearTimer(ExhaustedTimer);
	}
	if (Look)
	{
		Look->Destroy();
		Look = nullptr;
	}
	Super::EndPlay(Reason);
}

void ASurvivorCharacter::SetSurvivorProfile(const FRolledSurvivor& InProfile)
{
	if (!HasAuthority())
	{
		return;
	}
	Profile = InProfile;
	bHasProfile = true;
	RefreshTraitModifiers();
	if (Attributes)
	{
		Attributes->InitFromProfile(Profile);
	}
	// W004: traits' cap points on the seeded bases, then the skills' per-star cap bonuses on top (P108/P109 order):
	// the skills component expects the maxima just seeded from the preset base (plus these trait points).
	ApplyTraitCaps();
	if (Skills)
	{
		Skills->InitFromProfile(Profile);
	}
	// W007 (P217 hookup 1): the mind takes the profile's persona (neuroticism, defence, voice bank, mantra)
	// explicit here, after the attributes seed; the component's tick fallback self-inits either way.
	if (Stress)
	{
		Stress->InitFromProfile(Profile);
	}
	if (HasActorBegunPlay())
	{
		ApplyAppearance();
	}
}

void ASurvivorCharacter::RefreshTraitModifiers()
{
	// The profile's 2 rolled traits summed through their preset (the built-in table before seeding, Dice's fallback).
	// Star modifiers are already on the profile stars; the multipliers are read from this cache at each drain site.
	TraitModifiers = Dice::TraitModifiersFor(Profile);
}

void ASurvivorCharacter::ApplyTraitCaps()
{
	if (!HasAuthority() || !AbilitySystem || !Attributes)
	{
		return;
	}
	// The traits' points on the preset bases (Profile.TraitMax*Modifier, summed at roll time), through the ability
	// system like the skills' cap bonuses: the maximum and the current value gain the same (never below a 1-point cap).
	auto AddCap = [this](const FGameplayAttribute& MaxAttribute, float CurrentMax, const FGameplayAttribute& CurrentAttribute, float Delta)
	{
		if (FMath::IsNearlyZero(Delta, 1e-6f))
		{
			return;
		}
		const float SafeDelta = FMath::Max(Delta, 1.f - CurrentMax);
		if (FMath::IsNearlyZero(SafeDelta, 1e-6f))
		{
			return;
		}
		AbilitySystem->ApplyModToAttribute(MaxAttribute, EGameplayModOp::Additive, SafeDelta);
		AbilitySystem->ApplyModToAttribute(CurrentAttribute, EGameplayModOp::Additive, SafeDelta);
	};
	AddCap(UMASurvivorAttributeSet::GetMaxHealthAttribute(), Attributes->GetMaxHealth(), UMASurvivorAttributeSet::GetHealthAttribute(), Profile.TraitMaxHealthModifier);
	AddCap(UMASurvivorAttributeSet::GetMaxStaminaAttribute(), Attributes->GetMaxStamina(), UMASurvivorAttributeSet::GetStaminaAttribute(), Profile.TraitMaxStaminaModifier);
}

void ASurvivorCharacter::OnRep_Profile()
{
	RefreshTraitModifiers(); // W004: clients cache the trait multipliers from the replicated profile too
	if (bHasProfile && HasActorBegunPlay())
	{
		ApplyAppearance();
	}
}

void ASurvivorCharacter::ApplyStandardFallback()
{
	bFallbackApplied = true;
	bPendingAppearance = false;
	if (Look)
	{
		Look->Destroy();
		Look = nullptr;
	}
	DressSurvivor(this, Head, Profile.bMale);
	GetMesh()->SetHiddenInGame(false);
	GetMesh()->SetRelativeScale3D(FVector::OneVector);
	Head->SetHiddenInGame(false);
	ApplyUnarmedAnimBlueprint(GetMesh());
	HideOwnHead(IsLocallyControlled() && InOwnHead());
}

void ASurvivorCharacter::ApplyAppearance()
{
	UWorld* World = GetWorld();
	AMAGameState* GS = World ? World->GetGameState<AMAGameState>() : nullptr;
	if (!GS)
	{
		// On a client the survivor may replicate a frame before GameState arrives; Tick retries cleanly.
		bPendingAppearance = true;
		return;
	}
	bPendingAppearance = false;

	UDiceWardrobe* Wardrobe = GS->GetOrLoadWardrobe();
	if (!Wardrobe || !Wardrobe->BodyMesh())
	{
		ApplyStandardFallback();
		return;
	}

	if (Look)
	{
		Look->Destroy();
		Look = nullptr;
	}

	USkeletalMeshComponent* BodyComp = GetMesh();
	BodyComp->SetSkeletalMesh(Wardrobe->BodyMesh());
	BodyComp->SetHiddenInGame(true);
	BodyComp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Head->SetSkeletalMesh(nullptr);
	Head->SetHiddenInGame(true);
	ApplyUnarmedAnimBlueprint(BodyComp);
	BodyComp->SetRelativeScale3D(FVector(Profile.Height / UDiceWardrobe::BuiltHeightOf(Profile)));

	Look = Wardrobe->Spawn(*World, BodyComp->GetComponentTransform(), Profile.bMale);
	if (Look)
	{
		Wardrobe->Dress(Look, Profile, false);
		Look->SetActorEnableCollision(false);
		Look->SetOwner(this);
		Look->AttachToComponent(BodyComp, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		Look->SetActorRelativeScale3D(FVector::OneVector);
		FollowTarget(Look, bHeld && FromBehind.IsValid() ? static_cast<USkinnedMeshComponent*>(FromBehind.Get()) : BodyComp, BodyComp);
	}
	else
	{
		ApplyStandardFallback();
		return;
	}

	HideOwnHead(IsLocallyControlled() && InOwnHead());
	DressHands();
	SettleView();
}

void ASurvivorCharacter::HideOwnHead(bool bHide)
{
	bLastHiddenHead = bHide;
	if (Look)
	{
		TInlineComponentArray<UPrimitiveComponent*> Parts(Look);
		for (UPrimitiveComponent* Piece : Parts)
		{
			if (Piece->GetFName() == TEXT("Face") || Piece->GetFName() == TEXT("HairMesh") || Piece->IsA<UGroomComponent>())
			{
				Piece->bCastHiddenShadow = true;
				Piece->SetOwnerNoSee(bHide);
			}
		}
		// Wave 2's head is part of the body mesh (its face is not drawn): hidden by its bone, for this player's own survivor alone.
		if (USkeletalMeshComponent* Torso = UDiceWardrobe::Part(Look, TEXT("Body")))
		{
			const USkeletalMeshComponent* Face = UDiceWardrobe::Part(Look, TEXT("Face"));
			if (bHide && Face && !Face->IsVisible())
			{
				Torso->HideBoneByName(TEXT("head"), PBO_None);
			}
			else
			{
				Torso->UnHideBoneByName(TEXT("head"));
			}
		}
	}
	if (Head)
	{
		Head->bCastHiddenShadow = true;
		Head->SetOwnerNoSee(bHide);
	}
}

void ASurvivorCharacter::DressHands()
{
	if (!Look || !Arms.IsValid())
	{
		return;
	}
	USkeletalMeshComponent* Body = UDiceWardrobe::Part(Look, TEXT("Body"));
	if (!Body)
	{
		return;
	}
	const AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	UDiceWardrobe* Wardrobe = GS ? const_cast<AMAGameState*>(GS)->GetOrLoadWardrobe() : nullptr;
	if (!Wardrobe)
	{
		return;
	}

	UPoseableMeshComponent* ArmsComp = Arms.Get();
	for (int32 I = 0; I < Body->GetNumMaterials(); ++I)
	{
		ArmsComp->SetMaterial(I, Body->GetMaterial(I));
		ArmsComp->SetOverlayMaterial(Body->GetOverlayMaterial(true, I), true, I);
	}
	if (!Sleeve)
	{
		Sleeve = NewObject<USkeletalMeshComponent>(this, TEXT("ArmsSleeve"));
		Sleeve->SetupAttachment(ArmsComp);
		Sleeve->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Sleeve->SetCastShadow(false);
		Sleeve->SetLightingChannels(true, false, true);
		Sleeve->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
		Sleeve->bUseAttachParentBound = true;
		Sleeve->RegisterComponent();
	}
	Sleeve->EmptyOverrideMaterials();
	Sleeve->SetSkeletalMesh(Wardrobe->TopMesh(Profile));
	Sleeve->SetLeaderPoseComponent(ArmsComp, true);
	// Wave 3 (MA.Clothes 3): the arms carry the colour of what their person wears outermost.
	FLinearColor SleeveColour = UDiceWardrobe::TopColour(Profile);
	if (UDiceWardrobe::WearsMutable(Look))
	{
		const FMutableWardrobeLook Worn = Profile.bHasWardrobe ? Profile.Wardrobe : Dice::WardrobeFor(Profile);
		SleeveColour = Worn.OuterLayer != TEXT("None") ? Worn.TintOuterLayer : Worn.FabricTint;
	}
	for (int32 I = 0; I < Sleeve->GetNumMaterials(); ++I)
	{
		if (UMaterialInstanceDynamic* Cloth = Sleeve->CreateAndSetMaterialInstanceDynamic(I))
		{
			Cloth->SetVectorParameterValue(TEXT("Colour"), SleeveColour);
		}
	}
}

void ASurvivorCharacter::SyncNightGunsAppearance()
{
	if (!Look)
	{
		return;
	}
	if (!Arms.IsValid() || !FromBehind.IsValid())
	{
		TInlineComponentArray<UPoseableMeshComponent*> Posed(this);
		for (UPoseableMeshComponent* One : Posed)
		{
			if (One->GetFName() == TEXT("BodyThird"))
			{
				FromBehind = One;
				One->SetHiddenInGame(true);
			}
			else if (One->GetFName() == TEXT("ArmsFirst"))
			{
				Arms = One;
			}
		}
		DressHands();
	}
	const bool bThirdGun = FromBehind.IsValid() && FromBehind->GetVisibleFlag();
	if (bThirdGun != bHeld)
	{
		bHeld = bThirdGun;
		FollowTarget(Look, bHeld ? static_cast<USkinnedMeshComponent*>(FromBehind.Get()) : GetMesh(), GetMesh());
	}
	if (Sleeve && Arms.IsValid())
	{
		Sleeve->SetVisibility(Arms->GetVisibleFlag());
	}
}

void ASurvivorCharacter::HandlePossessionLost()
{
	bUseControllerRotationYaw = false;
	if (UCharacterMovementComponent* Movement = GetCharacterMovement())
	{
		Movement->bOrientRotationToMovement = true;
		bSprinting = false;
		ApplyGroundSpeed();
		Movement->StopMovementImmediately();
	}
	Tags.Remove(TEXT("WheelTaken"));
	bGunWasHolstered = false; // W002: the gun's holster is forgotten with possession; TickHeldWeapon re-reads it
	bSuppressHolster = false;
	bMeleeHeld = Melee && Melee->GetEquippedWeapon() != nullptr;
	Pushing = FVector::ZeroVector;
	PushForward = 0.f;
	bHeld = false;
	if (Look)
	{
		FollowTarget(Look, GetMesh(), GetMesh());
	}
	if (Sleeve)
	{
		Sleeve->SetVisibility(false);
	}
	HideOwnHead(false);
	if (UNightGunsComponent* Guns = FindComponentByClass<UNightGunsComponent>())
	{
		Guns->SetLocallyActive(false);
	}
}

void ASurvivorCharacter::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);

	if (AbilitySystem)
	{
		AbilitySystem->InitAbilityActorInfo(this, this);
	}

	const bool bPlayerControlled = Cast<APlayerController>(NewController) != nullptr;
	bUseControllerRotationYaw = bPlayerControlled;
	if (UCharacterMovementComponent* Movement = GetCharacterMovement())
	{
		Movement->bOrientRotationToMovement = !bPlayerControlled;
	}

	if (bPlayerControlled)
	{
		Tags.AddUnique(TEXT("SeenFromBehind"));
		if (NewController->IsLocalController())
		{
			HideOwnHead(InOwnHead());
			DressHands();
			SettleView();
		}
	}
	else
	{
		HideOwnHead(false);
	}
}

void ASurvivorCharacter::UnPossessed()
{
	if (Route && !IsActorBeingDestroyed())
	{
		const float Half = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		LetGo(GetActorLocation() - FVector(0.f, 0.f, Half));
	}
	HandlePossessionLost();
	Super::UnPossessed();
}

void ASurvivorCharacter::OnRep_Controller()
{
	Super::OnRep_Controller();

	if (AbilitySystem)
	{
		AbilitySystem->InitAbilityActorInfo(this, this);
	}

	const bool bPlayerControlled = Cast<APlayerController>(GetController()) != nullptr;
	bUseControllerRotationYaw = bPlayerControlled;
	if (UCharacterMovementComponent* Movement = GetCharacterMovement())
	{
		Movement->bOrientRotationToMovement = !bPlayerControlled;
	}

	if (!IsLocallyControlled())
	{
		HandlePossessionLost();
	}
	else if (bPlayerControlled)
	{
		Tags.AddUnique(TEXT("SeenFromBehind"));
	}
}

void ASurvivorCharacter::PawnClientRestart()
{
	Super::PawnClientRestart();

	if (AbilitySystem)
	{
		AbilitySystem->InitAbilityActorInfo(this, this);
	}

	APlayerController* Player = Cast<APlayerController>(GetController());
	const bool bPlayerControlled = Player != nullptr;
	bUseControllerRotationYaw = bPlayerControlled;
	if (UCharacterMovementComponent* Movement = GetCharacterMovement())
	{
		Movement->bOrientRotationToMovement = !bPlayerControlled;
	}
	if (!Player)
	{
		return;
	}

	Tags.AddUnique(TEXT("SeenFromBehind"));

	if (Mapping)
	{
		if (auto* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(Player->GetLocalPlayer()))
		{
			Subsystem->ClearAllMappings();
			Subsystem->AddMappingContext(Mapping, 0);
		}
	}
	Player->SetInputMode(FInputModeGameOnly());
	Player->bShowMouseCursor = false;

	bHeld = false;
	if (Look)
	{
		FollowTarget(Look, GetMesh(), GetMesh());
	}
	HideOwnHead(InOwnHead());
	DressHands();
	SettleView();
}

void ASurvivorCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	if (!Mapping)
	{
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
		LightAttackAction = Action(EInputActionValueType::Boolean);
		ShoveAction = Action(EInputActionValueType::Boolean);
		EquipMeleeAction = Action(EInputActionValueType::Boolean);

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
		Mapping->MapKey(LookAction, EKeys::Mouse2D).Modifiers.Add(NewObject<UScopeLookModifier>(this));
		Mapping->MapKey(JumpAction, EKeys::SpaceBar);
		Mapping->MapKey(SprintAction, EKeys::LeftShift);
		Mapping->MapKey(CrouchAction, EKeys::LeftControl);
		Mapping->MapKey(CrouchAction, EKeys::C);
		Mapping->MapKey(MenuAction, EKeys::Escape);
		Mapping->MapKey(SearchAction, EKeys::E);
		// W001: melee. Left mouse is the guns' trigger too: the handler only swings with a melee weapon in hand,
		// so a gun keeps it otherwise; Q swings without firing. Middle mouse and Alt shove, V cycles the weapons.
		Mapping->MapKey(LightAttackAction, EKeys::LeftMouseButton);
		Mapping->MapKey(LightAttackAction, EKeys::Q);
		Mapping->MapKey(ShoveAction, EKeys::MiddleMouseButton);
		Mapping->MapKey(ShoveAction, EKeys::LeftAlt);
		Mapping->MapKey(EquipMeleeAction, EKeys::V);
	}

	UEnhancedInputComponent* Input = CastChecked<UEnhancedInputComponent>(PlayerInputComponent);
	Input->BindAction(MoveAction, ETriggerEvent::Triggered, this, &ASurvivorCharacter::Move);
	Input->BindAction(LookAction, ETriggerEvent::Triggered, this, &ASurvivorCharacter::LookInput);
	Input->BindAction(JumpAction, ETriggerEvent::Started, this, &ASurvivorCharacter::JumpOrStruggle);
	Input->BindAction(JumpAction, ETriggerEvent::Completed, static_cast<ACharacter*>(this), &ACharacter::StopJumping);
	Input->BindAction(SprintAction, ETriggerEvent::Started, this, &ASurvivorCharacter::StartSprint);
	Input->BindAction(SprintAction, ETriggerEvent::Completed, this, &ASurvivorCharacter::StopSprint);
	Input->BindAction(CrouchAction, ETriggerEvent::Started, this, &ASurvivorCharacter::StartCrouch);
	Input->BindAction(CrouchAction, ETriggerEvent::Completed, this, &ASurvivorCharacter::StopCrouch);
	Input->BindAction(MenuAction, ETriggerEvent::Started, this, &ASurvivorCharacter::OpenOptions);
	Input->BindAction(SearchAction, ETriggerEvent::Started, this, &ASurvivorCharacter::Search);
	Input->BindAction(LightAttackAction, ETriggerEvent::Started, this, &ASurvivorCharacter::LightAttack);
	Input->BindAction(ShoveAction, ETriggerEvent::Started, this, &ASurvivorCharacter::Shove);
	Input->BindAction(EquipMeleeAction, ETriggerEvent::Started, this, &ASurvivorCharacter::CycleMeleeWeapon);
}

void ASurvivorCharacter::ToggleView()
{
	bBehind = !bBehind;
}

void ASurvivorCharacter::PlaceCamera(float DeltaSeconds)
{
	const float Shift = (bHasProfile && Look) ? Profile.Height - EyeUnderCrown - StandardEye : 0.f;
	const UNightGunsComponent* Guns = FindComponentByClass<UNightGunsComponent>();
	const float Close = Guns ? Guns->AimAlpha() : 0.f;
	// W001: the options page, read live (Keep writes the choice at once; the subsystem has no changed delegate
	// to bind). ThirdPersonFov is the walking view's only: the eyes (105) and the aim zoom (70) stay as they
	// are. A left aim shoulder flips the side offset, walking and aiming alike.
	UMAOptionsSubsystem* Options = OptionsOf(this);
	const float WalkFov = Options ? Options->ThirdPersonFov() : Walking.Fov;
	const float ShoulderSign = (Options && Options->DefaultAimShoulder() == EMAAimShoulder::Left) ? -1.f : 1.f;
	const FView View = {
		FMath::Lerp(Walking.Back, Aiming.Back, Close),
		FMath::Lerp(Walking.Right, Aiming.Right, Close) * ShoulderSign,
		FMath::Lerp(Walking.Up, Aiming.Up, Close),
		FMath::Lerp(WalkFov, Aiming.Fov, Close)
	};
	Behind = FMath::FInterpTo(Behind, bBehind ? 1.f : 0.f, DeltaSeconds, 10.f);
	const float Eye = (IsCrouched() ? CrouchEye : StandEye) + EyeOffset + Shift;
	const float Down = FMath::Max(0.f, -FRotator::NormalizeAxis(GetControlRotation().Pitch)) / 90.f;
	Arm->SetRelativeLocation(FVector((EyesAhead + LeanOut * Down) * (1.f - Behind), 0.f, Eye));
	Arm->TargetArmLength = View.Back * Behind;
	Arm->bDoCollisionTest = Behind > 0.05f;
	Arm->ProbeSize = 14.f;

	const FVector Rel = Camera->GetComponentLocation() - Arm->GetComponentLocation();
	const FVector Off = Arm->GetComponentQuat().RotateVector(Arm->SocketOffset);
	Drawn = FMath::Clamp(-FVector::DotProduct(Rel - Off, Arm->GetForwardVector()), 0.f, Walking.Back);
	const float Free = Arm->TargetArmLength > 1.f ? FMath::Clamp(Drawn / Arm->TargetArmLength, 0.f, 1.f) : 1.f;
	Squeeze = FMath::FInterpTo(Squeeze, Free, DeltaSeconds, 14.f);
	Arm->SocketOffset = FVector(0.f, View.Right, View.Up) * Behind * Squeeze;
	Camera->SetFieldOfView(FMath::Lerp(EyesFov, View.Fov, Behind));

	bInHead = Drawn < 60.f || Behind < 0.2f;
	if (bInHead != bLastHiddenHead)
	{
		HideOwnHead(bInHead);
	}
}

float ASurvivorCharacter::CameraDistance() const
{
	return FVector::Dist(Camera->GetComponentLocation(), Arm->GetComponentLocation());
}

bool ASurvivorCharacter::Dressed() const
{
	return Look && UDiceWardrobe::Part(Look, TEXT("Body")) && (UDiceWardrobe::Part(Look, TEXT("Top")) || UDiceWardrobe::WearsMutable(Look));
}

bool ASurvivorCharacter::Wearing() const
{
	return GetMesh()->GetSkeletalMeshAsset() && GetMesh()->GetAnimInstance()
		&& (Look ? Dressed() : Head->GetSkeletalMeshAsset() != nullptr);
}

FVector ASurvivorCharacter::FootPlace() const
{
	return GetMesh()->GetSocketTransform(TEXT("foot_l"), RTS_Component).GetLocation();
}

void ASurvivorCharacter::Move(const FInputActionValue& Value)
{
	Push(Value.Get<FVector2D>().GetSafeNormal());
}

void ASurvivorCharacter::Push(const FVector2D& Wish)
{
	const FRotationMatrix Facing(FRotator(0.f, GetControlRotation().Yaw, 0.f));
	Pushing = Facing.GetUnitAxis(EAxis::X) * Wish.Y + Facing.GetUnitAxis(EAxis::Y) * Wish.X;
	PushForward = Wish.Y;
	if (!Route)
	{
		AddMovementInput(Pushing);
	}
}

void ASurvivorCharacter::TickClimb(float DeltaSeconds)
{
	const float Half = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	SinceClimb += DeltaSeconds;
	if (Route)
	{
		const float Top = Route->Length();
		Along += PushForward * Sense * ClimbSpeed * DeltaSeconds;
		if (Along <= 0.f || Along >= Top)
		{
			const FVector Feet = Route->At(Along <= 0.f ? 0.f : Top);
			LetGo(Feet);
			if (!HasAuthority())
			{
				Server_StopClimb(Feet);
			}
		}
		else
		{
			const FVector NextLoc = Route->At(Along) + FVector(0.f, 0.f, Half);
			SetActorLocation(NextLoc, false, nullptr, ETeleportType::TeleportPhysics);
			if (!HasAuthority())
			{
				Server_UpdateClimb(NextLoc);
			}
		}
	}
	else if (SinceClimb > 0.4f && !Pushing.IsNearlyZero())
	{
		const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, Half);
		for (TActorIterator<AClimbRoute> It(GetWorld()); It; ++It)
		{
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
					Sense = (End ? -1.f : 1.f) * (PushForward < 0.f ? -1.f : 1.f);
					UnCrouch();
					GetCharacterMovement()->StopMovementImmediately();
					GetCharacterMovement()->DisableMovement();
					SetActorEnableCollision(false);
					if (!HasAuthority())
					{
						Server_StartClimb();
					}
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

void ASurvivorCharacter::LetGo(const FVector& Feet)
{
	Route = nullptr;
	SinceClimb = 0.f;
	SetActorLocation(Feet + FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 3.f), false, nullptr,
		ETeleportType::TeleportPhysics);
	SetActorEnableCollision(true);
	GetCharacterMovement()->SetMovementMode(MOVE_Falling);
}

void ASurvivorCharacter::Server_StartClimb_Implementation()
{
	bRemoteClimbing = true;
	UnCrouch();
	GetCharacterMovement()->StopMovementImmediately();
	GetCharacterMovement()->DisableMovement();
	SetActorEnableCollision(false);
}

void ASurvivorCharacter::Server_UpdateClimb_Implementation(const FVector& NewLocation)
{
	if (!bRemoteClimbing)
	{
		return;
	}
	if (FVector::Dist(GetActorLocation(), NewLocation) <= 400.f)
	{
		SetActorLocation(NewLocation, false, nullptr, ETeleportType::TeleportPhysics);
	}
}

void ASurvivorCharacter::Server_StopClimb_Implementation(const FVector& Feet)
{
	if (!bRemoteClimbing)
	{
		return;
	}
	bRemoteClimbing = false;
	LetGo(Feet);
}

void ASurvivorCharacter::LookInput(const FInputActionValue& Value)
{
	if (!Controller)
	{
		return;
	}
	// W001: sensitivity scales the shipped step, Invert Y flips the pitch step. Read live, like PlaceCamera.
	UMAOptionsSubsystem* Options = OptionsOf(this);
	const float Sensitivity = Options ? Options->MouseSensitivity() : 1.f;
	const FVector2D Mouse = Value.Get<FVector2D>() * DegreesPerPixel * Sensitivity;
	const float PitchStep = (Options && Options->InvertY()) ? -Mouse.Y : Mouse.Y;
	FRotator Aim = Controller->GetControlRotation();
	Aim.Yaw += Mouse.X;
	Aim.Pitch = FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch) + PitchStep, -89.f, 89.f);
	Controller->SetControlRotation(Aim);
}

void ASurvivorCharacter::StartSprint() { bSprinting = true; ApplyGroundSpeed(); }
void ASurvivorCharacter::StopSprint() { bSprinting = false; ApplyGroundSpeed(); }

void ASurvivorCharacter::ApplyGroundSpeed()
{
	const float Scale = bStaggered ? StaggerSpeedScale : 1.f;
	// P105: Exhausted blocks the sprint speed (the sprint key may still be held; the speed comes back when it ends).
	const bool bSprintNow = bSprinting && !bExhausted;
	UCharacterMovementComponent* Movement = GetCharacterMovement();
	Movement->MaxWalkSpeed = (bSprintNow ? SprintSpeed : WalkSpeed) * Scale;
	Movement->MaxWalkSpeedCrouched = CrouchSpeed * Scale;
}
void ASurvivorCharacter::StartCrouch() { Crouch(); }
void ASurvivorCharacter::StopCrouch() { UnCrouch(); }

void ASurvivorCharacter::OpenOptions()
{
	if (AMASurvivorPlayerController* PC = Cast<AMASurvivorPlayerController>(GetController()))
	{
		PC->CloseSwitchMenu();
	}
	MAOptions::Open(GetWorld(), true);
}

void ASurvivorCharacter::JumpOrStruggle()
{
	// W003 (P060): Space is a struggle tap while a zombie holds this survivor; free, it jumps as before.
	if (Grapple && Grapple->IsGrappled())
	{
		Grapple->RequestStruggleTap();
		return;
	}
	Jump();
}

void ASurvivorCharacter::Search()
{
	if (!IsLocallyControlled())
	{
		return;
	}
	// W003 (P060): E is a struggle tap while grappled (no loot search then); free, it searches as before.
	if (Grapple && Grapple->IsGrappled())
	{
		Grapple->RequestStruggleTap();
		return;
	}
	// P325: an item lying in an opened prop, looked at, is taken first; else a shut prop in front is scavenged
	FVector Eye, Dir;
	int32 Item = INDEX_NONE;
	if (LootView(Eye, Dir))
	{
		if (ALootContainer* Holder = ALootContainer::ItemReached(GetWorld(), Eye, Dir, this, Item))
		{
			Server_TakeLootItem(Holder, Item);
			return;
		}
	}
	const FVector Looking = FRotator(0.f, GetControlRotation().Yaw, 0.f).Vector();
	if (ALootContainer* Found = ALootContainer::Reached(GetWorld(), GetActorLocation(), Looking, this))
	{
		Server_SearchContainer(Found);
	}
}

bool ASurvivorCharacter::LootView(FVector& Eye, FVector& Dir) const
{
	const AController* Held = GetController();
	if (!Held)
	{
		return false;
	}
	FRotator Rotation;
	Held->GetPlayerViewPoint(Eye, Rotation);
	Dir = Rotation.Vector();
	return true;
}

void ASurvivorCharacter::TickLootFocus(float DeltaSeconds)
{
	LootFocusWait -= DeltaSeconds;
	if (LootFocusWait > 0.f)
	{
		return;
	}
	LootFocusWait = 0.1f;
	FVector Eye, Dir;
	int32 Item = INDEX_NONE;
	ALootContainer* Holder = LootView(Eye, Dir) ? ALootContainer::ItemReached(GetWorld(), Eye, Dir, this, Item) : nullptr;
	if (ALootContainer* Was = FocusedLoot.Get(); Was && Was != Holder)
	{
		Was->SetFocusedItem(INDEX_NONE);
	}
	if (Holder)
	{
		Holder->SetFocusedItem(Item);
	}
	FocusedLoot = Holder;
}

void ASurvivorCharacter::Server_TakeLootItem_Implementation(ALootContainer* Container, int32 Index)
{
	FMALootItemSlot Taken;
	if (!Container || !Inventory || !Container->IsWithinReach(this) || !Container->TakeItem(Index, Taken))
	{
		return;
	}
	Inventory->AddItem(Taken.ItemId, Taken.DisplayName, Taken.Quantity);
}

void ASurvivorCharacter::HandleScavengeDone(ALootContainer* Container, AActor* Interactor)
{
	// W004 (P108): Wits XP for the completed search
	if (Interactor == this && Skills)
	{
		Skills->AwardSearchCompleted(false);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// W001: melee input and equip (the calls P099 left for the pawn). The component decides everything on the server:
// stamina, combo, the sweep and the damage. Here is only which key asks for what.

void ASurvivorCharacter::LightAttack()
{
	// Only with a weapon in hand: the left mouse is also the guns' trigger, and it keeps firing otherwise
	// (EquippedWeapon replicates, so a client knows without asking the server first).
	if (Melee && Melee->GetEquippedWeapon())
	{
		Melee->RequestLightAttack();
	}
}

void ASurvivorCharacter::Shove()
{
	if (Melee)
	{
		Melee->RequestShove();
	}
}

void ASurvivorCharacter::CycleMeleeWeapon()
{
	if (!IsLocallyControlled())
	{
		return;
	}
	MeleeCycleIndex = (MeleeCycleIndex + 1 >= MeleeWeaponCount) ? -1 : MeleeCycleIndex + 1;
	// W002: one held weapon. Heading for a melee weapon keeps the gun holstered (TickHeldWeapon once it replicates
	// in); heading for bare hands draws the gun back at once, and the suppress stops the poll re-holstering it
	// while the clear is still on its way to the server.
	bMeleeHeld = MeleeCycleIndex >= 0;
	bSuppressHolster = MeleeCycleIndex < 0;
	if (MeleeCycleIndex < 0)
	{
		if (UNightGunsComponent* Guns = FindComponentByClass<UNightGunsComponent>())
		{
			Guns->SetHolstered(false);
		}
	}
	if (HasAuthority())
	{
		EquipMeleeByIndex(MeleeCycleIndex);
	}
	else
	{
		Server_EquipMeleeByIndex(MeleeCycleIndex);
	}
}

void ASurvivorCharacter::EquipMeleeWeapon(const UMAWeaponData* Weapon, UMeshComponent* WeaponMesh)
{
	if (!Melee)
	{
		return;
	}
	Melee->SetEquippedWeapon(Weapon);
	Melee->SetWeaponMeshComponent(WeaponMesh);
	// W002: one held weapon, right away where this pawn is locally controlled and on the authority (listen host):
	// readied melee holsters the gun, putting it away draws the gun. A remote client's TickHeldWeapon does the
	// same once the equip replicates in. GetEquippedWeapon, not Weapon: the component ignores non-melee data.
	if (IsLocallyControlled())
	{
		if (UNightGunsComponent* Guns = FindComponentByClass<UNightGunsComponent>())
		{
			Guns->SetHolstered(Melee->GetEquippedWeapon() != nullptr);
		}
	}
}

void ASurvivorCharacter::EquipMeleeByIndex(int32 Index)
{
	const UMAWeaponData* Weapon = nullptr;
	if (Index >= 0 && Index < MeleeWeaponCount)
	{
		const TCHAR* Id = MeleeWeaponIds[Index];
		const FString Path = FString::Printf(TEXT("/Game/Authored/Data/Weapons/DA_Weapon_%s.DA_Weapon_%s"), Id, Id);
		Weapon = LoadObject<UMAWeaponData>(nullptr, *Path);
		if (!Weapon)
		{
			UE_LOG(LogMASurvivor, Warning, TEXT("MELEE weapon asset %s not found; bare hands"), *Path);
		}
	}
	// No held weapon mesh on the survivor yet: null gives the component's procedural arc (P099). Whoever adds
	// the mesh (inventory) passes it through EquipMeleeWeapon instead.
	EquipMeleeWeapon(Weapon, nullptr);
}

void ASurvivorCharacter::Server_EquipMeleeByIndex_Implementation(int32 Index)
{
	EquipMeleeByIndex(Index);
}

// W002: one held weapon on the local pawn, the poll behind EquipMeleeWeapon's listen-host shortcut. A melee
// weapon out holsters the gun (LMB then swings, and NightGuns cannot fire while holstered). The gun coming back
// out (a slot or wheel draw un-holsters it inside NightGuns) puts the melee weapon away instead. The edge matters:
// right after equipping melee the gun is still out for a tick, and that state must holster, not clear.
void ASurvivorCharacter::TickHeldWeapon()
{
	if (!IsLocallyControlled() || !Melee)
	{
		return;
	}
	UNightGunsComponent* Guns = FindComponentByClass<UNightGunsComponent>();
	if (!Guns)
	{
		return;
	}
	const bool bMeleeOut = Melee->GetEquippedWeapon() != nullptr;
	if (!bMeleeOut)
	{
		bSuppressHolster = false;
	}
	if (bMeleeOut && Guns->IsLocallyActive() && !Guns->IsHolstered())
	{
		if (bGunWasHolstered)
		{
			// Just drawn with a melee weapon out: the gun wins.
			bMeleeHeld = false;
			bSuppressHolster = true; // until the clear replicates in, do not holster the gun back again
			MeleeCycleIndex = -1;
			if (HasAuthority())
			{
				EquipMeleeByIndex(-1);
			}
			else
			{
				Server_EquipMeleeByIndex(-1);
			}
		}
		else if (!bSuppressHolster)
		{
			Guns->SetHolstered(true);
		}
	}
	else if (!bMeleeOut && !bMeleeHeld && Guns->IsHolstered())
	{
		Guns->SetHolstered(false); // bare hands again: the gun comes back out
	}
	bGunWasHolstered = Guns->IsHolstered();
}

void ASurvivorCharacter::Server_SearchContainer_Implementation(ALootContainer* Container)
{
	if (!Container || Container->IsLooted())
	{
		return;
	}

	const FVector MyLoc = GetActorLocation();
	const FVector ContainerLoc = Container->GetActorLocation();
	bool bWithinReach = FVector::Dist2D(MyLoc, ContainerLoc) <= MaxLootDistance2DCm;
	if (!bWithinReach && Container->GetStaticMeshComponent())
	{
		const FBox Box = Container->GetStaticMeshComponent()->Bounds.GetBox();
		bWithinReach = FVector2D(Box.GetClosestPointTo(MyLoc) - MyLoc).Size() <= MaxLootDistance2DCm;
	}
	if (!bWithinReach || FMath::Abs(MyLoc.Z - ContainerLoc.Z) > MaxLootDistance2DCm)
	{
		return;
	}

	// P325: a prop whose items lie in it is scavenged for a while, then opened; its items are taken one by one
	// (Server_TakeLootItem) and its Wits XP comes when it opens (HandleScavengeDone)
	if (Container->bShowItems)
	{
		Container->TryBeginScavenge(this);
		return;
	}

	if (!Container->TrySearch(this))
	{
		return;
	}

	FRandomStream Stream = Container->LootStream();

	if (Inventory)
	{
		if (const UMALootTableData* Table = Container->ResolveLootTable())
		{
			TArray<FMALootStack> Stacks;
			Table->RollLoot(Stream, Stacks);
			for (const FMALootStack& Stack : Stacks)
			{
				Inventory->AddItem(Stack.ItemId, Stack.DisplayName, Stack.Quantity);
			}
		}
		else
		{
			UE_LOG(LogMASurvivor, Warning, TEXT("LOOT no UMALootTableData found for %s (LootTableId=%s); giving fallback Bandage"),
				*Container->GetName(), *Container->LootTableId.ToString());
			Inventory->AddItem(FName(TEXT("Bandage")), FText::FromString(TEXT("Bandage")), 1);
		}
	}

	// W004 (P108): Wits XP for the completed search (this search is instant: there is no timed/fast search yet,
	// so the search-speed and crash-risk multipliers have no duration to scale here).
	if (Skills)
	{
		Skills->AwardSearchCompleted(false);
	}
}

void ASurvivorCharacter::HandleGunEvent(const FNightGunEvent& Event)
{
	// W004: this survivor's own landed shots pay Shooting XP on the authority (AddXP ignores clients). A hit
	// counts on a zombie (its damage component classifies the bone, the same Head rule the damage path uses);
	// walls and clutter pay nothing. One event per pellet, as the impact itself lands.
	if (Event.Type != ENightGunEvent::Impact || Event.Shooter.Get() != this || !Skills)
	{
		return;
	}
	UMAZombieDamageComponent* Damage = UMAZombieDamageComponent::FindOn(Event.HitActor.Get());
	if (!Damage)
	{
		return;
	}
	Skills->AwardShootingHit(Damage->ClassifyBone(Event.HitBone) == EMAZombieHitZone::Head);
}

void ASurvivorCharacter::OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnStartCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	EyeOffset += ScaledHalfHeightAdjust + StandEye - CrouchEye;
}

void ASurvivorCharacter::OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnEndCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	EyeOffset -= ScaledHalfHeightAdjust + StandEye - CrouchEye;
}

// ---------------------------------------------------------------------------------------------------------------------
// P028: falls and ledges

float ASurvivorCharacter::FallDamageForSpeed(float ImpactSpeedCmS, float MaxHealth) const
{
	return MATraversalPhysics::FallDamage(ImpactSpeedCmS, MaxHealth, SafeLandingSpeed, LethalLandingSpeed);
}

float ASurvivorCharacter::GetTrauma() const
{
	return Attributes ? Attributes->GetTrauma() : 0.f;
}

bool ASurvivorCharacter::ProbeTraversal(FMATraversalResult& Out, const FVector& Direction) const
{
	return FMATraversalProbe::FindVaultOrMantleLedge(this, Direction, FMATraversalParams(), Out);
}

void ASurvivorCharacter::Landed(const FHitResult& Hit)
{
	Super::Landed(Hit);

	// Downward speed at the touch-down: the larger of the movement component's velocity right now and the peak the tick
	// saw, because the velocity may already be cut by the time the landing is reported.
	const float Speed = FMath::Max(FallPeakSpeed, -GetCharacterMovement()->Velocity.Z);
	FallPeakSpeed = 0.f;
	if (HasAuthority() && !IsClimbing() && Speed >= SafeLandingSpeed)
	{
		ApplyFallDamage(Speed);
	}
}

void ASurvivorCharacter::ApplyFallDamage(float ImpactSpeedCmS)
{
	UMARagdollComponent* Body = Ragdoll;
	if (!AbilitySystem || !Attributes || (Body && Body->IsRagdolling()) || Attributes->GetHealth() <= 0.f)
	{
		return; // already dead
	}

	const float MaxHealth = Attributes->GetMaxHealth();
	const bool bLethal = ImpactSpeedCmS > LethalLandingSpeed;
	const float Severity = MATraversalPhysics::FallSeverity(ImpactSpeedCmS, SafeLandingSpeed, LethalLandingSpeed);
	const float Wanted = bLethal ? MaxHealth : FallDamageForSpeed(ImpactSpeedCmS, MaxHealth);

	// W002 (P104): the fall goes through the attribute set's ApplyWound(Fall): Health down, and the tuning's share
	// of it (FallTraumaShare, P028's 0.5) becomes Trauma, which shrinks the Health ceiling from here. Returns the
	// Health actually taken (the set clamps at 0 and at the shrinking ceiling).
	const float Taken = Attributes->ApplyWound(Wanted, EMAWoundKind::Fall);

	// The stagger: slow for a while, longer the harder the landing.
	if (!bLethal)
	{
		bStaggered = true;
		OnRep_Staggered();
		GetWorldTimerManager().SetTimer(StaggerTimer, this, &ASurvivorCharacter::EndStagger, FMath::Lerp(StaggerMinSeconds, StaggerMaxSeconds, Severity), false);
	}

	// The thud: heard 18 m around, and shown/heard on every machine.
	UAISense_Hearing::ReportNoiseEvent(GetWorld(), GetActorLocation(), 1.f, this, LandingNoiseRange, TEXT("FallThud"));
	Multicast_HardLanding(ImpactSpeedCmS, Taken, bLethal);

	// Death: a lethal speed, or the fall took the last Health. The ragdoll is the permadeath.
	if (bLethal || Attributes->GetHealth() <= 0.f)
	{
		GetWorldTimerManager().ClearTimer(StaggerTimer);
		UE_LOG(LogMASurvivor, Log, TEXT("%s died in a fall at %.0f cm/s."), *GetName(), ImpactSpeedCmS);
		DieFromVitals(nullptr); // nullptr: the fall's own line above is the log
	}
}

void ASurvivorCharacter::EndStagger()
{
	bStaggered = false;
	OnRep_Staggered();
}

void ASurvivorCharacter::OnRep_Staggered()
{
	ApplyGroundSpeed();
}

void ASurvivorCharacter::Multicast_HardLanding_Implementation(float ImpactSpeedCmS, float Damage, bool bLethal)
{
	OnHardLanding.Broadcast(ImpactSpeedCmS, Damage, bLethal);
}

// ---------------------------------------------------------------------------------------------------------------------
// P105: stamina exertion and Exhausted
//
// Every physical effort spends the one GAS Stamina (the attribute set clamps it to [0, EffectiveMaxStamina]): bursts
// through SpendStamina (a melee swing and the shove, via the melee component; a vault when traversal lands), continuous
// efforts through DrainStamina from TickStamina (sprinting at speed, moving along a climb route, a held scoped breath,
// deep swimming). Bursts are decided on the authority, so the melee RPCs call SpendStamina on the server. Any spend
// restarts the regen pause; the regen then runs to the current cap. Reaching 0 starts Exhausted (State.Exhausted):
// sprint blocked (ApplyGroundSpeed), melee swings slowed (the component reads IsExhausted), and the panting / vignette
// hooks fired through OnExhaustedChanged. The regen still runs during Exhausted once its pause is over.

bool ASurvivorCharacter::SpendStamina(float Amount)
{
	if (Amount <= 0.f)
	{
		return true;
	}
	if (!AbilitySystem || !Attributes)
	{
		return true; // no survivor attributes: the effort is free (the melee component's fallback, kept)
	}
	if (!HasAuthority() || Attributes->GetStamina() < Amount)
	{
		return false;
	}
	AbilitySystem->ApplyModToAttribute(UMASurvivorAttributeSet::GetStaminaAttribute(), EGameplayModOp::Additive, -Amount);
	NoteStaminaSpent();
	return true;
}

float ASurvivorCharacter::DrainStamina(float Amount)
{
	if (Amount <= 0.f)
	{
		return 0.f;
	}
	if (!AbilitySystem || !Attributes)
	{
		return Amount;
	}
	if (!HasAuthority())
	{
		return 0.f;
	}
	const float Drained = FMath::Min(Amount, Attributes->GetStamina());
	if (Drained <= 0.f)
	{
		return 0.f;
	}
	AbilitySystem->ApplyModToAttribute(UMASurvivorAttributeSet::GetStaminaAttribute(), EGameplayModOp::Additive, -Drained);
	NoteStaminaSpent();
	return Drained;
}

void ASurvivorCharacter::NoteStaminaSpent()
{
	const UWorld* World = GetWorld();
	const double Now = World ? World->GetTimeSeconds() : 0.0;
	StaminaRegenReadyTime = Now + StaminaRegenPauseSeconds;
	if (Attributes && Attributes->GetStamina() <= 0.f)
	{
		EnterExhausted();
	}
}

void ASurvivorCharacter::EnterExhausted()
{
	if (!HasAuthority())
	{
		return;
	}
	const bool bWasExhausted = bExhausted;
	bExhausted = true;
	OnRep_Exhausted(); // an already-exhausted survivor reaching 0 again only restarts the clock below
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(ExhaustedTimer, this, &ASurvivorCharacter::EndExhausted, ExhaustedSeconds, false);
	}
	if (!bWasExhausted)
	{
		Multicast_ExhaustedChanged(true);
	}
}

void ASurvivorCharacter::EndExhausted()
{
	if (!bExhausted)
	{
		return;
	}
	bExhausted = false;
	OnRep_Exhausted();
	Multicast_ExhaustedChanged(false);
}

void ASurvivorCharacter::OnRep_Exhausted()
{
	ApplyGroundSpeed(); // sprint comes back (or goes) with the flag, on the authority and every client alike
	RefreshExhaustedTag();
}

void ASurvivorCharacter::RefreshExhaustedTag()
{
	if (bExhausted)
	{
		Tags.AddUnique(TEXT("State.Exhausted"));
	}
	else
	{
		Tags.Remove(TEXT("State.Exhausted"));
	}
	if (!AbilitySystem)
	{
		return;
	}
	// The loose gameplay tag of the same name (registered in DefaultGameplayTags.ini since W002); IsExhausted()
	// and the actor tag above are the other readable flags.
	const FGameplayTag Tag = FGameplayTag::RequestGameplayTag(TEXT("State.Exhausted"), /*ErrorIfNotFound=*/false);
	if (!Tag.IsValid())
	{
		return;
	}
	if (bExhausted)
	{
		AbilitySystem->AddLooseGameplayTag(Tag);
	}
	else
	{
		AbilitySystem->RemoveLooseGameplayTag(Tag);
	}
}

void ASurvivorCharacter::Multicast_ExhaustedChanged_Implementation(bool bNowExhausted)
{
	OnExhaustedChanged.Broadcast(bNowExhausted);
}

void ASurvivorCharacter::SetSteadyScopeBreathing(bool bBreathing)
{
	if (bSteadyScopeBreathing == bBreathing)
	{
		return;
	}
	bSteadyScopeBreathing = bBreathing; // set here too, so a client's repeat calls dedupe and its "off" still goes up
	if (!HasAuthority())
	{
		Server_SetSteadyScopeBreathing(bBreathing);
	}
}

void ASurvivorCharacter::Server_SetSteadyScopeBreathing_Implementation(bool bBreathing)
{
	bSteadyScopeBreathing = bBreathing;
}

void ASurvivorCharacter::SetDeepSwimming(bool bInDeepSwimming)
{
	if (bDeepSwimming == bInDeepSwimming)
	{
		return;
	}
	bDeepSwimming = bInDeepSwimming; // set here too, so a client's repeat calls dedupe and its "off" still goes up
	if (!HasAuthority())
	{
		Server_SetDeepSwimming(bInDeepSwimming);
	}
}

void ASurvivorCharacter::Server_SetDeepSwimming_Implementation(bool bInDeepSwimming)
{
	bDeepSwimming = bInDeepSwimming;
}

void ASurvivorCharacter::TickStamina(float DeltaSeconds)
{
	if (!HasAuthority() || !AbilitySystem || !Attributes || DeltaSeconds <= 0.f)
	{
		return;
	}

	// W004 (P108+P109): every drain is composed once here: the Cardio skill getter for sprint/swim, then the
	// traits' StaminaCostMultiplier on every drain (sprint, climb, breath, swim). Cardio XP is paid for the
	// seconds actually spent sprinting, travelling a climb route, or deep swimming.
	const FMASurvivorTraitModifiers& Traits = TraitModifiers;
	float PerSecond = 0.f;
	// Sprinting: the key held is not enough, the body has to be moving at running speed (not crouched, not climbing).
	const bool bSprintingNow = bSprinting && !bExhausted && !IsClimbing() && GetCharacterMovement()->Velocity.Size2D() > WalkSpeed * 0.9f;
	if (bSprintingNow)
	{
		PerSecond += (Skills ? Skills->ScaleSprintStaminaCost(SprintStaminaPerSecond) : SprintStaminaPerSecond) * Traits.StaminaCostMultiplier;
	}
	// Climbing: charged while actually travelling along the route (the position moves on the authority either way:
	// TickClimb locally, Server_UpdateClimb for a remote pawn). No Cardio cost cut for climbing (P108), traits only.
	bool bClimbingNow = false;
	if (IsClimbing())
	{
		if (bHasLastClimbLocation && FVector::DistSquared(GetActorLocation(), LastClimbLocation) > 1.f)
		{
			bClimbingNow = true;
			PerSecond += LadderClimbStaminaPerSecond * Traits.StaminaCostMultiplier;
		}
		LastClimbLocation = GetActorLocation();
		bHasLastClimbLocation = true;
	}
	else
	{
		bHasLastClimbLocation = false;
	}
	if (bSteadyScopeBreathing)
	{
		PerSecond += SteadyScopeBreathStaminaPerSecond * Traits.StaminaCostMultiplier;
	}
	if (bDeepSwimming)
	{
		PerSecond += (Skills ? Skills->ScaleSwimStaminaCost(DeepSwimmingStaminaPerSecond) : DeepSwimmingStaminaPerSecond) * Traits.StaminaCostMultiplier;
	}
	if (Skills)
	{
		if (bSprintingNow) { Skills->AwardCardioSprint(DeltaSeconds); }
		if (bClimbingNow) { Skills->AwardCardioClimb(DeltaSeconds); }
		if (bDeepSwimming) { Skills->AwardCardioSwim(DeltaSeconds); }
	}
	if (PerSecond > 0.f)
	{
		DrainStamina(PerSecond * DeltaSeconds); // restarts the regen pause every tick it runs
		return;
	}

	const UWorld* World = GetWorld();
	const double Now = World ? World->GetTimeSeconds() : 0.0;
	const float Cap = Attributes->GetEffectiveMaxStamina();
	const float Current = Attributes->GetStamina();
	if (Now >= StaminaRegenReadyTime && Current < Cap)
	{
		// W007 (P217 hookup 7): stress slows the regen itself (to 0.65x at stress 100, then the peak defence's share).
		const float RegenPerSecond = Stress ? Stress->ScaleStaminaRegen(StaminaRegenPerSecond) : StaminaRegenPerSecond;
		const float Amount = FMath::Min(Cap - Current, RegenPerSecond * DeltaSeconds);
		if (Amount > 0.f)
		{
			AbilitySystem->ApplyModToAttribute(UMASurvivorAttributeSet::GetStaminaAttribute(), EGameplayModOp::Additive, Amount);
		}
	}
}

void ASurvivorCharacter::TickGunSkillMultipliers()
{
	// W004/W007: the local pawn's guns read their own multiplier fields (the plugin cannot see the skills or
	// stress components): Shooting stars x traits (x stress on the sway), pushed every tick so a level-up lands
	// at once. Other pawns' guns never act locally.
	if (!IsLocallyControlled())
	{
		return;
	}
	UNightGunsComponent* Guns = FindComponentByClass<UNightGunsComponent>();
	if (!Guns)
	{
		return;
	}
	// W007 (P217 hookup 6): stress scales the composed sway last, into the same SkillScopeSwayMultiplier the
	// NightGuns Pose reads (NightGunsComponent.cpp's sway line), so no plugin change is needed.
	Guns->SetSkillMultipliers(
		(Skills ? Skills->GetRecoilMultiplier() : 1.f) * TraitModifiers.RecoilMultiplier,
		(Skills ? Skills->GetReloadTimeMultiplier() : 1.f) * TraitModifiers.ReloadTimeMultiplier,
		(Skills ? Skills->GetScopeSwayMultiplier() : 1.f) * TraitModifiers.ScopeSwayMultiplier
			* (Stress ? Stress->GetAimSwayMultiplier() : 1.f));
}

void ASurvivorCharacter::TickCrouchNoise()
{
	// W004: Wits x traits on the crouch step radius, when this pawn carries a footstep component (the zombie
	// pawns create one; a survivor's comes from its Blueprint). The base radius is captured on first sight, so
	// a tuned value survives; without a component there is no step noise to scale.
	UMAFootstepComponent* Steps = Footsteps.Get();
	if (!Steps)
	{
		Steps = FindComponentByClass<UMAFootstepComponent>();
		if (!Steps)
		{
			return;
		}
		Footsteps = Steps;
		FootstepCrouchBaseCm = Steps->CrouchRadiusCm;
	}
	Steps->CrouchRadiusCm = FootstepCrouchBaseCm * (Skills ? Skills->GetCrouchNoiseMultiplier() : 1.f) * TraitModifiers.CrouchNoiseMultiplier;
}

// ---------------------------------------------------------------------------------------------------------------------
// W002: P104 vitals in the survivor. The attribute set owns the numbers (bleeding drains Health, Infection grows to
// lethal, effort and sickness add Fatigue, which shrinks the Stamina ceiling TickStamina regens to); the survivor
// owns the clock, the exertion and the death. Falls already go through ApplyWound(Fall) above, in ApplyFallDamage.

void ASurvivorCharacter::TickVitals(float DeltaSeconds)
{
	if (!HasAuthority() || !Attributes || DeltaSeconds <= 0.f || VitalsTickSeconds <= 0.f)
	{
		return;
	}
	if (Ragdoll && Ragdoll->IsRagdolling())
	{
		return; // permadeath already happened
	}
	VitalsAccum += DeltaSeconds;
	if (VitalsAccum < VitalsTickSeconds)
	{
		return;
	}
	const float Step = VitalsAccum;
	VitalsAccum = 0.f;
	Attributes->AdvanceVitals(Step, VitalExertion());
	TickStress(Step); // W007 (P217 hookup 5): the mind advances on the same ~0.25 s server cadence
	// OnInfectionLethal fired inside AdvanceVitals if Infection reached 100 (its handler starts the plague
	// fever now, W006); bleeding out to 0 ends here.
	if (Attributes->GetHealth() <= 0.f)
	{
		DieFromVitals(Attributes->IsBleeding() ? TEXT("bled out") : TEXT("their wounds"));
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// W007: P217 stress feeds in the survivor. The component owns the numbers (see MASurvivorStressComponent.h);
// this is only the pawn-side clock and sources: darkness from the lighting rig's already-measured night amount,
// exhaustion left at -1 (the component reads the Fatigue share itself), hunger 0 (no hunger attribute exists
// yet, so it stays caller-fed until one lands) and safety false (no safehouse volume exists yet, P117; the slow
// unsafe decay applies meanwhile). The near-presence feed needs the nearest living zombie actor: mass zombies
// have no actor to measure from, so only the actor form near the player counts here.

void ASurvivorCharacter::TickStress(float DeltaSeconds)
{
	if (!HasAuthority() || !Stress || DeltaSeconds <= 0.f)
	{
		return;
	}
	if (Ragdoll && Ragdoll->IsRagdolling())
	{
		return; // permadeath already happened
	}

	float NearestCm = -1.f;
	if (UWorld* World = GetWorld())
	{
		const FVector At = GetActorLocation();
		for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
		{
			AMAZombieCharacter* Zombie = *It;
			if (!Zombie || Zombie->IsDead())
			{
				continue;
			}
			const float Dist = FVector::Dist(At, Zombie->GetActorLocation());
			if (NearestCm < 0.f || Dist < NearestCm)
			{
				NearestCm = Dist;
			}
			if (NearestCm < Stress->NearZombieCm)
			{
				break; // inside the near-presence range either way: the exact distance changes nothing downstream
			}
		}
	}
	if (NearestCm >= 0.f && NearestCm < Stress->NearZombieCm)
	{
		Stress->NotifyNearMiss(); // one hit per encounter: the component's 5 s cooldown gates the repeat calls
	}

	FMAStressInputs Inputs;
	Inputs.Darkness = Darkness01();
	Inputs.NearestZombieCm = NearestCm;
	// Exhaustion stays -1 (the component reads the Fatigue share), Hunger 0 and bInSafety false: see above.
	Stress->AdvanceStress(DeltaSeconds, Inputs);
}

float ASurvivorCharacter::Darkness01()
{
	if (!LightingRig)
	{
		if (UWorld* World = GetWorld())
		{
			for (TActorIterator<AMALightingRig> It(World); It; ++It)
			{
				LightingRig = *It;
				break;
			}
		}
	}
	return LightingRig ? FMath::Clamp(LightingRig->GetNightAmount(), 0.f, 1.f) : 0.f;
}

void ASurvivorCharacter::HandleGrappleEndedForStress(AActor* /*Grappler*/, EMAGrappleBreakReason /*Reason*/, bool bBiteLanded)
{
	// The authority broadcast (clients hear it too, via the grapple's OnRep): NotifyBite itself is authority-only.
	if (bBiteLanded && Stress)
	{
		Stress->NotifyBite();
	}
}

void ASurvivorCharacter::HandleStressVoiceLine(FName VoiceBankId, FName LineId, EMAPersonaDefence Defence, FText Mantra)
{
	// Until the P218 banks render, the peak's self-talk is a log line: who, which bank and line category, the defence.
	UE_LOG(LogMASurvivor, Log, TEXT("STRESS voice %s: bank %s line %s (%s) mantra \"%s\""),
		*GetName(), *VoiceBankId.ToString(), *LineId.ToString(), *MAPersonaRoller::DefenceWord(Defence), *Mantra.ToString());
}

float ASurvivorCharacter::VitalExertion() const
{
	// About 1 while sprinting or fighting flat out, 0 at rest (AdvanceVitals clamps it to 0..1).
	float Exertion = 0.f;
	const float Speed = GetCharacterMovement()->Velocity.Size2D();
	if (Speed > WalkSpeed * 0.9f)
	{
		Exertion = FMath::Max(Exertion, 1.f); // at running speed, whatever set it (the sprint flag does not replicate)
	}
	else if (Speed > 10.f)
	{
		Exertion = FMath::Max(Exertion, 0.1f); // walking
	}
	if (IsClimbing())
	{
		Exertion = FMath::Max(Exertion, 0.8f); // on a route: hanging on and climbing is most of flat out
	}
	if (Melee && Melee->IsBusy())
	{
		Exertion = FMath::Max(Exertion, 1.f); // fighting: a swing or the shove is running (server state)
	}
	if (bDeepSwimming || bSteadyScopeBreathing)
	{
		Exertion = FMath::Max(Exertion, 0.5f);
	}
	return Exertion;
}

void ASurvivorCharacter::HandleBleedDrip(float /*HealthLost*/)
{
	// A drip of blood every tuning BleedDripInterval while bleeding (P104): the blood-trail system's hook is this
	// binding (there is no trail on the survivor yet). The drain is AdvanceVitals'; reaching 0 here is bleeding out.
	if (Attributes && Attributes->GetHealth() <= 0.f)
	{
		DieFromVitals(TEXT("bled out"));
	}
}

void ASurvivorCharacter::HandleInfectionLethal()
{
	// W006 (P107 hookup 1): Infection 100 starts the 180 s plague fever instead of dying here; the fever's own
	// countdown (or a cure vial) decides from here. HasPlagueFever covers the subsystem's own lethal binding
	// having started it already (StartPlagueFever then returns false, already fevered). Death stays the fallback.
	if (UMAPlagueReanimationSubsystem* Plague = UMAPlagueReanimationSubsystem::Get(GetWorld()))
	{
		if (Plague->StartPlagueFever(this) || Plague->HasPlagueFever(this))
		{
			return;
		}
	}
	DieFromVitals(TEXT("the infection turned them"));
}

bool ASurvivorCharacter::TryUsePlagueCureVial(FName ItemId)
{
	// W006 (P107 hookup 4): the pawn-side item use. The vial must be in the pack, and the subsystem decides
	// whether anything was cured; spending the vial itself waits for an inventory remove API (P111).
	if (!HasAuthority() || !Inventory || ItemId != UMAPlagueReanimationSubsystem::GetPlagueCureItemId())
	{
		return false;
	}
	bool bHasVial = false;
	for (const FMAInventoryItem& Item : Inventory->GetItems())
	{
		if (Item.ItemId == ItemId && Item.Quantity > 0)
		{
			bHasVial = true;
			break;
		}
	}
	if (!bHasVial)
	{
		return false;
	}
	UMAPlagueReanimationSubsystem* Plague = UMAPlagueReanimationSubsystem::Get(GetWorld());
	return Plague && Plague->TryUsePlagueCureVial(this, ItemId);
}

void ASurvivorCharacter::DieFromVitals(const TCHAR* Cause)
{
	if (!HasAuthority() || !Ragdoll || Ragdoll->IsRagdolling())
	{
		return;
	}
	GetWorldTimerManager().ClearTimer(StaggerTimer);
	// W006 (P107 hookup 2): name the observed death cause to the plague subsystem before the collapse, so it
	// snapshots profile and gear now (fever and bite deaths rise 12 s later; other deaths do nothing there).
	if (UMAPlagueReanimationSubsystem* Plague = UMAPlagueReanimationSubsystem::Get(GetWorld()))
	{
		Plague->NotifySurvivorDiedInferred(this);
	}
	Ragdoll->StartRagdoll(NAME_None, FVector::ZeroVector); // the ragdoll is the permadeath, as for a lethal fall
	// W007 (P217 hookup 4): the roster grieves. No group list exists yet (every survivor pawn is the community,
	// switchable roster), so every other living survivor pawn is a companion of this one and takes the hit.
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<ASurvivorCharacter> It(World); It; ++It)
		{
			ASurvivorCharacter* Other = *It;
			if (!Other || Other == this || (Other->Ragdoll && Other->Ragdoll->IsRagdolling()))
			{
				continue;
			}
			if (Other->Stress)
			{
				Other->Stress->NotifyCompanionDied();
			}
		}
	}
	if (Cause)
	{
		UE_LOG(LogMASurvivor, Log, TEXT("%s died: %s."), *GetName(), Cause);
	}
}

void ASurvivorCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	{
		const UCharacterMovementComponent* Movement = GetCharacterMovement();
		if (Movement->IsFalling() && !IsClimbing())
		{
			FallPeakSpeed = FMath::Max(FallPeakSpeed, -Movement->Velocity.Z);
		}
		else if (!Movement->IsFalling())
		{
			FallPeakSpeed = 0.f;
		}
	}

	if (bPendingAppearance)
	{
		if (bHasProfile)
		{
			ApplyAppearance();
		}
		else if (HasAuthority() && !bFallbackApplied)
		{
			ApplyStandardFallback();
		}
	}

	EyeOffset = FMath::FInterpTo(EyeOffset, 0.f, DeltaSeconds, 14.f);

	if (IsLocallyControlled())
	{
		TickClimb(DeltaSeconds);
		PlaceCamera(DeltaSeconds);
		TickLootFocus(DeltaSeconds); // P325
		SyncNightGunsAppearance();
	}

	TickStamina(DeltaSeconds); // P105: authority drains and regen (after TickClimb, so a climb step this tick counts)
	TickVitals(DeltaSeconds); // W002: P104 bleeding, infection and fatigue on the server, about every 0.25 s
	TickHeldWeapon(); // W002: one held weapon on the local pawn (gun holstered while a melee weapon is out)
	TickGunSkillMultipliers(); // W004: Shooting multipliers into the local pawn's guns
	TickCrouchNoise(); // W004: Wits crouch-noise multiplier on this pawn's footstep component, if it has one

	if (HasAuthority() && GetActorLocation().Z < -2000.f)
	{
		SetActorLocation(FVector(0.f, 320.f, 120.f));
		GetCharacterMovement()->Velocity = FVector::ZeroVector;
	}
}
