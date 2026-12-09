#include "Group.h"

#include "Animation/AnimInstance.h"
#include "Cards.h"
#include "Components/CapsuleComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GroomComponent.h"
#include "UObject/UnrealType.h"
#include "Walker.h"

DEFINE_LOG_CATEGORY_STATIC(LogGroup, Log, All);

namespace
{
	constexpr float Ahead = 250.f, Aside = 120.f; // where the other two stand at the start
	constexpr float StandardEye = 165.f, EyeUnderCrown = 11.f;

	/** The unseen body that walks: her mesh with the mannequin's own animation, which the dressed one follows. */
	void Walks(ACharacter* Carrier, USkeletalMesh* Body)
	{
		USkeletalMeshComponent* Mesh = Carrier->GetMesh();
		Mesh->SetSkeletalMesh(Body);
		Mesh->SetHiddenInGame(true);
		Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		if (UClass* Moves = LoadClass<UAnimInstance>(nullptr,
			TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed.ABP_Unarmed_C")))
		{
			Mesh->SetAnimInstanceClass(Moves);
		}
		// That animation holds each foot on the mannequin's helper bone (ik_foot_l, ik_foot_r). A MetaHuman body has
		// none, so her feet would stay planted while she runs: the holding is turned off for her.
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

	/** Everything she wears poses with Body, her head with Head (which also carries the hair). */
	void Follow(AActor* Person, USkinnedMeshComponent* Body, USkinnedMeshComponent* Head)
	{
		TInlineComponentArray<USkeletalMeshComponent*> Meshes(Person);
		for (USkeletalMeshComponent* Mesh : Meshes)
		{
			if (Mesh->GetSkeletalMeshAsset())
			{
				Mesh->SetLeaderPoseComponent(Mesh->GetName() == TEXT("Face") ? Head : Body, true);
			}
		}
	}
}

ACompanion::ACompanion()
{
	GetCapsuleComponent()->InitCapsuleSize(40.f, 90.f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore); // your camera passes by them
	GetMesh()->SetRelativeLocationAndRotation(FVector(0, 0, -90), FRotator(0, -90, 0));
	AutoPossessAI = EAutoPossessAI::Disabled;
	bUseControllerRotationYaw = false;
	GetCharacterMovement()->bRunPhysicsWithNoController = true; // gravity, with nobody driving
}

UGroupPlay::UGroupPlay()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostPhysics; // the frame's keys are in by then
}

AWalker* UGroupPlay::Walker() const
{
	return Cast<AWalker>(GetOwner());
}

bool UGroupPlay::Begin(const TArray<FRolledSurvivor>& Three)
{
	Wardrobe = NewObject<UDiceWardrobe>(this);
	AWalker* Me = Walker();
	if (!Me || Three.Num() != 3 || !Wardrobe->Load())
	{
		return false;
	}
	Group = Three;
	Walks(Me, Wardrobe->BodyMesh());
	Size(Me, Group[0]);
	Look = Make(Group[0], Me);

	const FRotator Facing(0, Me->GetActorRotation().Yaw, 0);
	for (int32 I = 1; I < 3; ++I)
	{
		const FVector At = Me->GetActorLocation() + Facing.RotateVector(FVector(Ahead, I == 1 ? -Aside : Aside, 0));
		FActorSpawnParameters How;
		How.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		ACompanion* One = GetWorld()->SpawnActor<ACompanion>(At, FRotator(0, Facing.Yaw + 180.f, 0), How);
		if (!One)
		{
			continue;
		}
		One->Member = I;
		Walks(One, Wardrobe->BodyMesh());
		Size(One, Group[I]);
		One->Look = Make(Group[I], One);
		Others.Add(One);
	}
	UE_LOG(LogGroup, Display, TEXT("GROUP three in the street: %d beside the player"), Others.Num());
	return Look != nullptr;
}

/** Her height is her body's size: the capsule stays the same for all three. */
void UGroupPlay::Size(ACharacter* Carrier, const FRolledSurvivor& Who)
{
	Carrier->GetMesh()->SetRelativeScale3D(FVector(Who.Height / UDiceWardrobe::BuiltHeightOf(Who)));
}

AActor* UGroupPlay::Make(const FRolledSurvivor& Who, ACharacter* Carrier)
{
	AActor* Person = Wardrobe->Spawn(*GetWorld(), Carrier->GetMesh()->GetComponentTransform(), Who.bMale);
	if (Person)
	{
		Wardrobe->Dress(Person, Who, false);
		Person->SetActorEnableCollision(false);
		Give(Person, Carrier);
	}
	return Person;
}

/** The dressed one onto a walking body: the player's or a companion's. */
void UGroupPlay::Give(AActor* Person, ACharacter* Carrier)
{
	USkeletalMeshComponent* Pose = Carrier->GetMesh();
	Person->SetOwner(Carrier); // "the owner does not see it" is how you do not see your own head
	Person->AttachToComponent(Pose, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	Person->SetActorRelativeScale3D(FVector::OneVector);
	Follow(Person, Pose, Pose);
}

bool UGroupPlay::Dressed() const
{
	return Look && UDiceWardrobe::Part(Look, TEXT("Body")) && UDiceWardrobe::Part(Look, TEXT("Top"));
}

float UGroupPlay::EyeShift() const
{
	return Group.IsValidIndex(Mine) ? Group[Mine].Height - EyeUnderCrown - StandardEye : 0.f;
}

void UGroupPlay::HideOwnHead(bool bHide)
{
	bInHead = bHide;
	auto Hide = [](AActor* Person, bool bYes)
	{
		TInlineComponentArray<UPrimitiveComponent*> Parts(Person);
		for (UPrimitiveComponent* Piece : Parts)
		{
			if (Piece->GetName() == TEXT("Face") || Piece->IsA<UGroomComponent>())
			{
				Piece->bCastHiddenShadow = true; // its shadow stays
				Piece->SetOwnerNoSee(bYes);
			}
		}
	};
	if (Look)
	{
		Hide(Look, bHide);
	}
	for (ACompanion* One : Others)
	{
		if (One && One->Look)
		{
			Hide(One->Look, false);
		}
	}
}

/** The arms seen from the eyes get the skin of whoever is played, and their top's sleeves. */
void UGroupPlay::DressHands()
{
	USkeletalMeshComponent* Body = Look ? UDiceWardrobe::Part(Look, TEXT("Body")) : nullptr;
	if (!Arms || !Body)
	{
		return;
	}
	for (int32 I = 0; I < Body->GetNumMaterials(); ++I)
	{
		Arms->SetMaterial(I, Body->GetMaterial(I));
		Arms->SetOverlayMaterial(Body->GetOverlayMaterial(true, I), true, I);
	}
	if (!Sleeve)
	{
		Sleeve = NewObject<USkeletalMeshComponent>(GetOwner(), TEXT("ArmsSleeve"));
		Sleeve->SetupAttachment(Arms);
		Sleeve->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Sleeve->SetCastShadow(false);
		Sleeve->SetLightingChannels(true, false, true); // as the arms: not the gun's fill
		Sleeve->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
		Sleeve->bUseAttachParentBound = true;
		Sleeve->RegisterComponent();
	}
	Sleeve->EmptyOverrideMaterials();
	Sleeve->SetSkeletalMesh(Wardrobe->TopMesh(Group[Mine]));
	Sleeve->SetLeaderPoseComponent(Arms, true);
	for (int32 I = 0; I < Sleeve->GetNumMaterials(); ++I)
	{
		if (UMaterialInstanceDynamic* Cloth = Sleeve->CreateAndSetMaterialInstanceDynamic(I))
		{
			Cloth->SetVectorParameterValue(TEXT("Colour"), UDiceWardrobe::TopColour(Group[Mine]));
		}
	}
}

void UGroupPlay::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	AWalker* Me = Walker();
	APlayerController* Player = Me ? Cast<APlayerController>(Me->GetController()) : nullptr;
	if (!Me || !Look)
	{
		return;
	}
	// The gun makes its copies of the body once the player has the pawn: found here, then dressed.
	if (!Arms || !FromBehind)
	{
		TInlineComponentArray<UPoseableMeshComponent*> Posed(Me);
		for (UPoseableMeshComponent* One : Posed)
		{
			if (One->GetFName() == TEXT("BodyThird"))
			{
				FromBehind = One;
				One->SetHiddenInGame(true); // the dressed one is drawn in its place, in its pose
			}
			else if (One->GetFName() == TEXT("ArmsFirst"))
			{
				Arms = One;
			}
		}
		DressHands();
	}
	const bool bBehind = FromBehind && FromBehind->GetVisibleFlag();
	if (bBehind != bHeld)
	{
		bHeld = bBehind;
		Follow(Look, bBehind ? static_cast<USkinnedMeshComponent*>(FromBehind) : Me->GetMesh(), Me->GetMesh());
	}
	if (Sleeve && Arms)
	{
		Sleeve->SetVisibility(Arms->GetVisibleFlag());
	}
	if (Me->InOwnHead() != bInHead)
	{
		HideOwnHead(Me->InOwnHead());
	}

	if (!Player)
	{
		return;
	}
	if (!Menu && Player->WasInputKeyJustPressed(EKeys::Tab))
	{
		Open();
	}
	if (Menu)
	{
		const int32 Turn = (Player->WasInputKeyJustPressed(EKeys::MouseScrollDown) ? 1 : 0)
			- (Player->WasInputKeyJustPressed(EKeys::MouseScrollUp) ? 1 : 0);
		Choice = (Choice + Turn + 3) % 3;
		if (Player->WasInputKeyJustReleased(EKeys::Tab) || !Player->IsInputKeyDown(EKeys::Tab))
		{
			Close();
			SwitchTo(Choice);
		}
	}
}

/** The three cards, the one pointed at framed; the world goes on behind them. */
void UGroupPlay::Open()
{
	if (!GEngine || !GEngine->GameViewport)
	{
		return;
	}
	Choice = Mine;
	const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
	TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
	for (int32 I = 0; I < 3; ++I)
	{
		TWeakObjectPtr<UGroupPlay> Self(this);
		Row->AddSlot().AutoWidth().Padding(10, 0)
		[
			SNew(SBorder).BorderImage(White).Padding(4)
			.BorderBackgroundColor_Lambda([Self, I]() -> FSlateColor
				{ return Self.IsValid() && Self->Choice == I ? FLinearColor(1.f, 0.62f, 0.08f) : FLinearColor(0.f, 0.f, 0.f, 0.f); })
			[
				SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.f, 0.f, 0.f, 0.85f)).Padding(18, 14)
				[
					SNew(SBox).WidthOverride(250)
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
							[SurvivorCards::Words(I == Mine ? TEXT("You") : TEXT(" "), 16, FLinearColor(1.f, 0.62f, 0.08f), "Bold")]
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 2, 0, 8)
							[SurvivorCards::Words(UDiceWardrobe::Describe(Group[I]), 11, FLinearColor::White)]
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
							[SurvivorCards::Card(Group[I])]
					]
				]
			]
		];
	}
	Menu = SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0, 0, 0, 90))
		.Visibility(EVisibility::HitTestInvisible)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[Row]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 12, 0, 0)
				[SurvivorCards::Words(TEXT("Turn the mouse wheel to choose, let go of TAB to switch"), 13, FLinearColor(0.8f, 0.8f, 0.8f))]
		];
	GEngine->GameViewport->AddViewportWidgetContent(Menu.ToSharedRef(), 20);
	GetOwner()->Tags.AddUnique(TEXT("WheelTaken")); // the gun leaves the wheel alone meanwhile
}

void UGroupPlay::Close()
{
	if (Menu && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Menu.ToSharedRef());
	}
	Menu.Reset();
	if (GetOwner())
	{
		GetOwner()->Tags.Remove(TEXT("WheelTaken"));
	}
}

/** At once: the player's pawn and the companion trade places, and with them looks. */
bool UGroupPlay::SwitchTo(int32 Member)
{
	AWalker* Me = Walker();
	if (!Me || Member == Mine || Me->IsClimbing() || !Me->GetCharacterMovement()->IsMovingOnGround())
	{
		return false;
	}
	ACompanion* Other = nullptr;
	for (ACompanion* One : Others)
	{
		Other = One && One->Member == Member ? One : Other;
	}
	if (!Other || !Other->Look)
	{
		return false;
	}
	if (Me->IsCrouched())
	{
		Me->GetCharacterMovement()->bWantsToCrouch = false;
		Me->GetCharacterMovement()->UnCrouch(false);
		if (Me->IsCrouched()) // no room to stand up: stay
		{
			return false;
		}
	}
	const FVector MyPlace = Me->GetActorLocation(), TheirPlace = Other->GetActorLocation();
	const FRotator MyFacing(0, Me->GetControlRotation().Yaw, 0), TheirFacing(0, Other->GetActorRotation().Yaw, 0);
	Me->GetCharacterMovement()->StopMovementImmediately();
	Other->SetActorLocationAndRotation(MyPlace, MyFacing, false, nullptr, ETeleportType::TeleportPhysics);
	Me->SetActorLocationAndRotation(TheirPlace, TheirFacing, false, nullptr, ETeleportType::TeleportPhysics);
	if (AController* Control = Me->GetController())
	{
		Control->SetControlRotation(TheirFacing);
	}

	AActor* Mine_ = Look;
	Look = Other->Look;
	Other->Look = Mine_;
	Other->Member = Mine;
	Mine = Member;
	Size(Me, Group[Mine]);
	Size(Other, Group[Other->Member]);
	Give(Look, Me);
	Give(Other->Look, Other);
	bHeld = false;
	HideOwnHead(Me->InOwnHead());
	DressHands();
	Me->SettleView();
	UE_LOG(LogGroup, Display, TEXT("GROUP now playing number %d"), Mine + 1);
	return true;
}

void UGroupPlay::EndPlay(const EEndPlayReason::Type Reason)
{
	Close();
	Super::EndPlay(Reason);
}
