#include "City/Interactables/MADoorActor.h"

#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/EngineTypes.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Kismet/GameplayStatics.h"
#include "StreetAcousticsSubsystem.h"
#include "Items/Loot.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "NavAreas/NavArea_Default.h"
#include "NavModifierComponent.h"
#include "Net/UnrealNetwork.h"
#include "Perception/AISense_Hearing.h"
#include "Physics/MAPhysicsTypes.h"
#include "Zombies/AI/MAAcousticSubsystem.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float ReachCm = 170.f;       // the user's flat distance to the doorway, to use it
	constexpr float ServerSlackCm = 260.f; // what the server accepts, for lag
	constexpr float LateJoinSeconds = 1.f; // OnReps this soon after BeginPlay are the level's state arriving, not a change
	constexpr float UseCooldown = 0.3f;

	/** P031: the automation runs (-MakeAliveCheck=, -MAWalk=, the shot runs) have a walker that cannot press E: a
	 *  survivor that walks up to a closed door in such a run opens it the quiet way, like a player's E. */
	bool AutomationRun()
	{
		static const bool bRun = []()
		{
			FString Ignored;
			return FParse::Value(FCommandLine::Get(), TEXT("MakeAliveCheck="), Ignored) || FParse::Value(FCommandLine::Get(), TEXT("MAWalk="), Ignored)
				|| FParse::Value(FCommandLine::Get(), TEXT("MakeAliveShots="), Ignored) || FParse::Value(FCommandLine::Get(), TEXT("MAGroupShots="), Ignored);
		}();
		return bRun;
	}
}

UMANavArea_DoorClosed::UMANavArea_DoorClosed()
{
	// A zombie goes round a shut door if there is any way round (cost is per cm travelled) and bashes it when there is none.
	DefaultCost = 40.f;
	FixedAreaEnteringCost = 3000.f;
	DrawColor = FColor(190, 90, 30);
}

UMADoorUserComponent::UMADoorUserComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UMADoorUserComponent::Server_UseDoor_Implementation(AMADoorActor* Door)
{
	if (APawn* Pawn = Cast<APawn>(GetOwner()))
	{
		if (Door)
		{
			Door->Interact(Pawn);
		}
	}
}

AMADoorActor::AMADoorActor()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false; // runs only while something is near or the leaf swings
	bReplicates = true;
	SetReplicateMovement(false);
	SetNetUpdateFrequency(10.f);

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Movable);
	SetRootComponent(Root);

	Hinge = CreateDefaultSubobject<USceneComponent>(TEXT("Hinge"));
	Hinge->SetupAttachment(Root);
	Hinge->SetMobility(EComponentMobility::Movable);

	Leaf = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Leaf"));
	Leaf->SetupAttachment(Hinge);
	Leaf->SetMobility(EComponentMobility::Movable);
	Leaf->SetCollisionEnabled(ECollisionEnabled::NoCollision); // the box below is the leaf's collision
	Leaf->SetCanEverAffectNavigation(false);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (Cube.Succeeded())
	{
		Leaf->SetStaticMesh(Cube.Object);
	}

	// The leaf's one clean box: it turns with the hinge, so a half-open door is a wall at that angle.
	LeafBox = CreateDefaultSubobject<UBoxComponent>(TEXT("LeafBox"));
	LeafBox->SetupAttachment(Hinge);
	LeafBox->SetMobility(EComponentMobility::Movable);
	LeafBox->SetCollisionProfileName(MAPhysics::Profile::SimpleWorld);
	LeafBox->SetCanEverAffectNavigation(false); // the NavBox below carries the navigation
	LeafBox->SetGenerateOverlapEvents(false);

	// Who is near: survivors (to use it, to barge it) and zombies (to bash it).
	Trigger = CreateDefaultSubobject<UBoxComponent>(TEXT("Trigger"));
	Trigger->SetupAttachment(Root);
	Trigger->SetMobility(EComponentMobility::Movable);
	Trigger->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Trigger->SetCollisionObjectType(ECC_WorldDynamic);
	Trigger->SetCollisionResponseToAllChannels(ECR_Ignore);
	Trigger->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
	Trigger->SetCollisionResponseToChannel(MAPhysics::ECC_Survivor, ECR_Overlap);
	Trigger->SetCollisionResponseToChannel(MAPhysics::ECC_Zombie, ECR_Overlap);
	Trigger->SetGenerateOverlapEvents(true);
	Trigger->SetCanEverAffectNavigation(false);

	// The doorway as the navigation sees it: fixed (the leaf moves), touching nothing (it only gives the modifier its bounds).
	NavBox = CreateDefaultSubobject<UBoxComponent>(TEXT("NavBox"));
	NavBox->SetupAttachment(Root);
	NavBox->SetMobility(EComponentMobility::Movable);
	NavBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	NavBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	NavBox->SetGenerateOverlapEvents(false);
	NavBox->SetCanEverAffectNavigation(true);

	NavModifier = CreateDefaultSubobject<UNavModifierComponent>(TEXT("NavModifier"));

	ClosedNavArea = UMANavArea_DoorClosed::StaticClass();
	DoorHealth = MaxDoorHealth;
	Layout();
}

void AMADoorActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMADoorActor, DoorState);
	DOREPLIFETIME(AMADoorActor, DoorHealth);
}

void AMADoorActor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Layout();
}

void AMADoorActor::Layout()
{
	const FVector Half(DoorWidth * 0.5f, DoorThickness * 0.5f, DoorHeight * 0.5f);
	const FVector Middle(Half.X, 0.f, Half.Z);
	if (LeafMesh)
	{
		Leaf->SetStaticMesh(LeafMesh);
		Leaf->SetRelativeLocation(FVector::ZeroVector);
		Leaf->SetRelativeScale3D(FVector::OneVector);
	}
	else
	{
		Leaf->SetRelativeLocation(Middle);
		Leaf->SetRelativeScale3D(FVector(DoorWidth, DoorThickness, DoorHeight) / 100.f); // the engine cube is 1 m
	}
	LeafBox->SetBoxExtent(Half);
	LeafBox->SetRelativeLocation(Middle);
	Trigger->SetBoxExtent(FVector(Half.X + 70.f, 130.f, Half.Z));
	Trigger->SetRelativeLocation(Middle);
	NavBox->SetBoxExtent(FVector(Half.X, Half.Y + 10.f, Half.Z));
	NavBox->SetRelativeLocation(Middle);
}

void AMADoorActor::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority())
	{
		DoorHealth = MaxDoorHealth;
	}
	Trigger->OnComponentBeginOverlap.AddDynamic(this, &AMADoorActor::OnTriggerBegin);
	Trigger->OnComponentEndOverlap.AddDynamic(this, &AMADoorActor::OnTriggerEnd);
	Shown = DoorState;
	Settle(true);
}

float AMADoorActor::AngleFor(EMADoorState State) const
{
	switch (State)
	{
	case EMADoorState::OpenPos: return OpenAngle;
	case EMADoorState::OpenNeg: return -OpenAngle;
	case EMADoorState::BargedPos: return BargeAngle;
	case EMADoorState::BargedNeg: return -BargeAngle;
	default: return 0.f;
	}
}

bool AMADoorActor::IsZombie(const AActor* Actor)
{
	if (!Actor)
	{
		return false;
	}
	if (Actor->ActorHasTag(TEXT("Zombie")))
	{
		return true;
	}
	const ACharacter* Character = Cast<ACharacter>(Actor);
	return Character && Character->GetCapsuleComponent() && Character->GetCapsuleComponent()->GetCollisionObjectType() == MAPhysics::ECC_Zombie;
}

bool AMADoorActor::IsSprinting(const AActor* Actor)
{
	const ACharacter* Character = Cast<ACharacter>(Actor);
	if (!Character || !Character->GetCharacterMovement())
	{
		return false;
	}
	// The survivor's walk is 500 and its sprint 800 (MASurvivorCharacter.cpp): holding Shift sets the top speed,
	// but only moving fast says it is being used.
	return Character->GetCharacterMovement()->MaxWalkSpeed >= 700.f && Character->GetVelocity().Size2D() >= 650.f;
}

FVector AMADoorActor::LeafCentre() const
{
	return LeafBox->GetComponentLocation();
}

bool AMADoorActor::Wanted() const
{
	return SwingTime < SwingLength || Nearby.Num() > 0;
}

bool AMADoorActor::ReachedBy(const AActor* User, float Slack) const
{
	if (!User)
	{
		return false;
	}
	// In the doorway's own space, against the closed leaf's footprint: it stays the doorway however far the leaf has swung.
	const FVector Local = GetActorTransform().InverseTransformPosition(User->GetActorLocation());
	const float X = FMath::Clamp(Local.X, 0.f, DoorWidth);
	const float Y = FMath::Clamp(Local.Y, -DoorThickness * 0.5f, DoorThickness * 0.5f);
	return FVector2D::Distance(FVector2D(Local.X, Local.Y), FVector2D(X, Y)) <= Slack && Local.Z > -90.f && Local.Z < DoorHeight + 90.f;
}

bool AMADoorActor::Blocked() const
{
	const UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_Pawn);
	Objects.AddObjectTypesToQuery(MAPhysics::ECC_Survivor);
	Objects.AddObjectTypesToQuery(MAPhysics::ECC_Zombie);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MADoorBlocked), false, this);
	const FVector Extent(DoorWidth * 0.5f, DoorThickness * 0.5f + 8.f, DoorHeight * 0.5f - 6.f);
	const FVector Centre = GetActorTransform().TransformPosition(FVector(DoorWidth * 0.5f, 0.f, DoorHeight * 0.5f));
	return World->OverlapAnyTestByObjectType(Centre, GetActorQuat(), Objects, FCollisionShape::MakeBox(Extent), Params);
}

void AMADoorActor::Noise(float Range, AActor* Who) const
{
	if (HasAuthority() && Range > 0.f)
	{
		UAISense_Hearing::ReportNoiseEvent(GetWorld(), LeafCentre(), 1.f, Who, Range, TEXT("MADoor"));

		// P062: the same report onto the acoustic bus (P055), so every caller here is heard by Mass zombies too:
		// a quiet creak (CreakNoiseRange, 800 cm = 8 m) is Custom at its own range, a barge (BargeNoiseRange,
		// 3500 cm = 35 m, the bus's DoorBarge calibration) is DoorBarge. BashDoor passes BashNoiseRange, which is
		// 0 (silent) by default, so bashing stays as quiet as P024 left it until a door is tuned otherwise.
		const FVector Origin = LeafCentre();
		const UWorld* World = GetWorld();
		const UMAAcousticSubsystem* Bus = World ? World->GetSubsystem<UMAAcousticSubsystem>() : nullptr;
		if (Range >= 3000.f)
		{
			UMAAcousticSubsystem::Emit(this, EMAAcousticKind::DoorBarge, Origin, Who, Bus && Bus->IsIndoor(Origin), 1.f, Range * 0.01f);
		}
		else
		{
			UMAAcousticSubsystem::Emit(this, EMAAcousticKind::Custom, Origin, Who, Bus && Bus->IsIndoor(Origin),
				FMath::Clamp(Range / 3500.f, 0.15f, 1.f), Range * 0.01f);
		}
	}
}

void AMADoorActor::Play(USoundBase* Sound) const
{
	if (Sound && !IsNetMode(NM_DedicatedServer))
	{
		const FVector At = LeafCentre();
		if (UStreetAcousticsSubsystem* Acoustics = GetWorld() ? GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>() : nullptr)
		{
			Acoustics->PlaySpatialSound(Sound, At, 1.f, 1.f, 150.f, 3500.f);
		}
		else
		{
			UGameplayStatics::PlaySoundAtLocation(this, Sound, At);
		}
	}
}

// ---- The swing: each machine animates the leaf from the replicated state ----

void AMADoorActor::StartSwing(float ToAngle, float Seconds)
{
	SwingFrom = LeafAngle;
	SwingTo = ToAngle;
	SwingTime = 0.f;
	SwingLength = FMath::Max(Seconds, KINDA_SMALL_NUMBER);
	SetActorTickEnabled(true);
}

void AMADoorActor::ApplyLeaf()
{
	Hinge->SetRelativeRotation(FRotator(0.f, LeafAngle, 0.f));
}

void AMADoorActor::ApplyNav()
{
	const bool bBlocking = DoorState == EMADoorState::Closed;
	NavModifier->SetAreaClass(bBlocking ? (ClosedNavArea ? ClosedNavArea : TSubclassOf<UNavArea>(UMANavArea_DoorClosed::StaticClass())) : TSubclassOf<UNavArea>(UNavArea_Default::StaticClass()));
}

void AMADoorActor::Settle(bool bSnap)
{
	const bool bBroken = DoorState == EMADoorState::Broken;
	Leaf->SetVisibility(!bBroken);
	LeafBox->SetCollisionEnabled(bBroken ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
	ApplyNav();
	if (bSnap || bBroken)
	{
		LeafAngle = bBroken ? 0.f : AngleFor(DoorState);
		SwingFrom = SwingTo = LeafAngle;
		SwingTime = SwingLength = 0.f;
		ApplyLeaf();
	}
}

void AMADoorActor::OnRep_DoorState()
{
	const EMADoorState Old = Shown;
	Shown = DoorState;
	const bool bLate = !HasAuthority() && GetGameTimeSinceCreation() < LateJoinSeconds;
	if (bLate || !bShownOnce)
	{
		bShownOnce = true;
		if (bLate)
		{
			Settle(true);
			return;
		}
	}
	if (Old == DoorState)
	{
		return;
	}
	Settle(DoorState == EMADoorState::Broken);
	switch (DoorState)
	{
	case EMADoorState::Broken:
		Play(SplinterSound);
		break;
	case EMADoorState::BargedPos:
	case EMADoorState::BargedNeg:
		StartSwing(AngleFor(DoorState), BargeSeconds);
		Play(BargeSound);
		break;
	default:
		StartSwing(AngleFor(DoorState), SwingSeconds);
		Play(CreakSound);
		break;
	}
}

void AMADoorActor::OnRep_DoorHealth()
{
	const bool bLate = !HasAuthority() && GetGameTimeSinceCreation() < LateJoinSeconds;
	if (!bLate && DoorState == EMADoorState::Closed && DoorHealth < MaxDoorHealth)
	{
		Play(BashSound);
	}
}

void AMADoorActor::SetDoorState(EMADoorState NewState)
{
	if (!HasAuthority() || DoorState == NewState)
	{
		return;
	}
	DoorState = NewState;
	OnRep_DoorState(); // the server is not told of its own change
	ForceNetUpdate();
}

// ---- Server decisions ----

bool AMADoorActor::Interact(AActor* User)
{
	if (!HasAuthority() || !User || IsBroken() || !ReachedBy(User, ServerSlackCm))
	{
		return false;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	if (Now - LastUse < UseCooldown)
	{
		return false;
	}
	LastUse = Now;
	if (IsClosed())
	{
		if (IsSprinting(User))
		{
			return Barge(User);
		}
		const bool bPositive = GetActorTransform().InverseTransformPosition(User->GetActorLocation()).Y < 0.f; // swing away from the user
		SetDoorState(bPositive ? EMADoorState::OpenPos : EMADoorState::OpenNeg);
		Noise(CreakNoiseRange, User);
		return true;
	}
	if (Blocked())
	{
		return false; // someone stands in the doorway
	}
	SetDoorState(EMADoorState::Closed);
	Noise(CreakNoiseRange, User);
	return true;
}

bool AMADoorActor::Barge(AActor* Barger)
{
	if (!HasAuthority() || !IsClosed() || !Barger)
	{
		return false;
	}
	LastUse = GetWorld()->GetTimeSeconds();
	const bool bPositive = GetActorTransform().InverseTransformPosition(Barger->GetActorLocation()).Y < 0.f;
	SetDoorState(bPositive ? EMADoorState::BargedPos : EMADoorState::BargedNeg);
	StaggerBehind(bPositive, Barger);
	Noise(BargeNoiseRange, Barger);
	return true;
}

void AMADoorActor::StaggerBehind(bool bPositive, AActor* Barger)
{
	UWorld* World = GetWorld();
	const float Side = bPositive ? 1.f : -1.f;
	// The quarter the leaf sweeps, as a box on the far side of the doorway.
	const FVector Centre = GetActorTransform().TransformPosition(FVector(DoorWidth * 0.5f, Side * (DoorWidth * 0.5f + 6.f), DoorHeight * 0.5f));
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(MAPhysics::ECC_Zombie);
	TArray<FOverlapResult> Overlaps;
	World->OverlapMultiByObjectType(Overlaps, Centre, GetActorQuat(), Objects,
		FCollisionShape::MakeBox(FVector(DoorWidth * 0.5f, DoorWidth * 0.5f, DoorHeight * 0.5f)), FCollisionQueryParams(SCENE_QUERY_STAT(MADoorStagger), false, this));
	TSet<ACharacter*> Hit;
	for (const FOverlapResult& Overlap : Overlaps)
	{
		if (ACharacter* Zombie = Cast<ACharacter>(Overlap.GetActor()))
		{
			Hit.Add(Zombie);
		}
	}
	const FVector Away = (GetActorRightVector() * Side + GetActorForwardVector() * 0.3f).GetSafeNormal();
	for (ACharacter* Zombie : Hit)
	{
		Zombie->LaunchCharacter(Away * StaggerKnockback + FVector(0.f, 0.f, 120.f), true, true);
		if (AController* Brain = Zombie->GetController())
		{
			Brain->StopMovement();
		}
		// The zombie's AI reads this tag (and OnDoorStagger) to play its stagger and hold its attack.
		Zombie->Tags.AddUnique(TEXT("MAStaggered"));
		FTimerHandle Handle;
		World->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(Zombie, [Zombie] { Zombie->Tags.Remove(TEXT("MAStaggered")); }), StaggerSeconds, false);
		OnDoorStagger.Broadcast(this, Zombie, Barger);
	}
}

bool AMADoorActor::BashDoor(float Damage, AActor* Basher)
{
	if (!HasAuthority() || !IsClosed() || Damage <= 0.f)
	{
		return false;
	}
	DoorHealth = FMath::Max(0.f, DoorHealth - Damage);
	Noise(BashNoiseRange, Basher);
	if (DoorHealth <= 0.f)
	{
		SetDoorState(EMADoorState::Broken);
		OnDoorBroken.Broadcast(this);
		return true;
	}
	OnRep_DoorHealth();
	return false;
}

float AMADoorActor::TakeDamage(float Damage, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	const float Taken = Super::TakeDamage(Damage, DamageEvent, EventInstigator, DamageCauser);
	if (HasAuthority() && IsClosed())
	{
		BashDoor(Taken > 0.f ? Taken : Damage, DamageCauser);
	}
	return Taken;
}

void AMADoorActor::ResetDoor()
{
	if (!HasAuthority())
	{
		return;
	}
	DoorHealth = MaxDoorHealth;
	if (DoorState == EMADoorState::Broken)
	{
		// the leaf comes back at once: Broken snapped it away, Closed is its own
		DoorState = EMADoorState::Closed;
		Shown = EMADoorState::Closed;
		Settle(true);
		ForceNetUpdate();
		return;
	}
	SetDoorState(EMADoorState::Closed);
}

// ---- Who is near ----

void AMADoorActor::OnTriggerBegin(UPrimitiveComponent*, AActor* Other, UPrimitiveComponent*, int32, bool, const FHitResult&)
{
	APawn* Pawn = Cast<APawn>(Other);
	if (!Pawn)
	{
		return;
	}
	Nearby.AddUnique(Pawn);
	if (HasAuthority() && Cast<ASurvivorCharacter>(Pawn) && !Pawn->FindComponentByClass<UMADoorUserComponent>())
	{
		// so that the survivor's own client can send its E (the door has no owner to send it through)
		UMADoorUserComponent* User = NewObject<UMADoorUserComponent>(Pawn, TEXT("MADoorUser"));
		User->SetIsReplicated(true);
		User->RegisterComponent();
	}
	SetActorTickEnabled(true);
}

void AMADoorActor::OnTriggerEnd(UPrimitiveComponent*, AActor* Other, UPrimitiveComponent*, int32)
{
	if (APawn* Pawn = Cast<APawn>(Other))
	{
		Nearby.RemoveSingleSwap(Pawn);
	}
}

void AMADoorActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UWorld* World = GetWorld();

	// The leaf: smoothstep for a quiet swing, an ease-out for the barge (it leaves the shoulder fast and slams to rest).
	if (SwingTime < SwingLength)
	{
		SwingTime = FMath::Min(SwingTime + DeltaSeconds, SwingLength);
		const float T = SwingTime / SwingLength;
		const bool bBarged = DoorState == EMADoorState::BargedPos || DoorState == EMADoorState::BargedNeg;
		const float Eased = bBarged ? 1.f - FMath::Pow(1.f - T, 3.f) : FMath::SmoothStep(0.f, 1.f, T);
		LeafAngle = FMath::Lerp(SwingFrom, SwingTo, Eased);
		ApplyLeaf();
	}

	Nearby.RemoveAll([](const TWeakObjectPtr<APawn>& P) { return !P.IsValid(); });

	if (HasAuthority() && IsClosed())
	{
		int32 Bashers = 0;
		for (const TWeakObjectPtr<APawn>& Weak : Nearby)
		{
			APawn* Pawn = Weak.Get();
			if (!Pawn || !IsClosed())
			{
				continue;
			}
			if (IsZombie(Pawn))
			{
				Bashers += ReachedBy(Pawn, 70.f) ? 1 : 0;
			}
			else if (Cast<ASurvivorCharacter>(Pawn) && AutomationRun() && !IsSprinting(Pawn) && ReachedBy(Pawn, 120.f))
			{
				const FVector Toward = (GetActorTransform().TransformPosition(FVector(DoorWidth * 0.5f, 0.f, 0.f)) - Pawn->GetActorLocation()).GetSafeNormal2D();
				if (FVector::DotProduct(Pawn->GetVelocity().GetSafeNormal2D(), Toward) > 0.3f)
				{
					Interact(Pawn);
				}
			}
			else if (Cast<ASurvivorCharacter>(Pawn) && IsSprinting(Pawn) && ReachedBy(Pawn, 110.f))
			{
				// running into it: the velocity has to point at the door, not along it
				const FVector Toward = (GetActorTransform().TransformPosition(FVector(DoorWidth * 0.5f, 0.f, 0.f)) - Pawn->GetActorLocation()).GetSafeNormal2D();
				if (FVector::DotProduct(Pawn->GetVelocity().GetSafeNormal2D(), Toward) > 0.5f)
				{
					Barge(Pawn);
				}
			}
		}
		BashClock = Bashers > 0 ? BashClock + DeltaSeconds : 0.f;
		if (Bashers > 0 && BashClock >= BashInterval && IsClosed())
		{
			BashClock = 0.f;
			APawn* Who = nullptr;
			for (const TWeakObjectPtr<APawn>& Weak : Nearby)
			{
				if (Weak.IsValid() && IsZombie(Weak.Get()))
				{
					Who = Weak.Get();
					break;
				}
			}
			BashDoor(ZombieBashDamage * Bashers, Who);
		}
	}

	// E from the survivor this machine plays: the nearest door in front takes it (a container in front keeps the E for itself).
	if (!IsNetMode(NM_DedicatedServer) && !Nearby.IsEmpty() && !IsBroken())
	{
		for (const TWeakObjectPtr<APawn>& Weak : Nearby)
		{
			APawn* Pawn = Weak.Get();
			APlayerController* PC = Pawn && Pawn->IsLocallyControlled() ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
			if (!PC || !Cast<ASurvivorCharacter>(Pawn) || !PC->WasInputKeyJustPressed(EKeys::E))
			{
				continue;
			}
			const FVector Looking = FRotator(0.f, PC->GetControlRotation().Yaw, 0.f).Vector();
			const FVector Doorway = GetActorTransform().TransformPosition(FVector(DoorWidth * 0.5f, 0.f, 0.f));
			const FVector ToDoor = (Doorway - Pawn->GetActorLocation()).GetSafeNormal2D();
			if (FVector::DotProduct(Looking, ToDoor) < 0.3f || !ReachedBy(Pawn, ReachCm) || ALootContainer::Reached(World, Pawn->GetActorLocation(), Looking, Pawn))
			{
				continue;
			}
			if (HasAuthority())
			{
				Interact(Pawn);
			}
			else if (UMADoorUserComponent* User = Pawn->FindComponentByClass<UMADoorUserComponent>())
			{
				User->Server_UseDoor(this);
			}
			break;
		}
	}

	if (!Wanted())
	{
		SetActorTickEnabled(false);
	}
}
