#include "Zombies/Body/MAHitReactTest.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Game/MAWorldKind.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Misc/CommandLine.h"
#include "Misc/Paths.h"
#include "Physics/MARagdollComponent.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"
#include "UObject/UnrealType.h"
#include "Zombies/Attacks/MAZombieCombatComponent.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Body/MAZombieDamageComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAHitReactTest, Log, All);

bool UMAHitReactTestSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
#if UE_BUILD_SHIPPING
	return false;
#else
	const UWorld* World = Cast<UWorld>(Outer);
	FString Dir;
	return World && World->WorldType == EWorldType::Game && MAWorld::KindOf(World) != EMAWorldKind::Menu
		&& FParse::Value(FCommandLine::Get(), TEXT("MAHitReactTest="), Dir) && Super::ShouldCreateSubsystem(Outer);
#endif
}

void UMAHitReactTestSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FString Dir;
	FParse::Value(FCommandLine::Get(), TEXT("MAHitReactTest="), Dir);
	OutDir = FPaths::ConvertRelativePathToFull(Dir.TrimQuotes());
	IFileManager::Get().MakeDirectory(*OutDir, true);
}

TStatId UMAHitReactTestSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAHitReactTestSubsystem, STATGROUP_Tickables);
}

void UMAHitReactTestSubsystem::Add(double Delay, TFunction<void()> Do)
{
	Cursor += Delay;
	Steps.Add({Cursor, MoveTemp(Do)});
}

void UMAHitReactTestSubsystem::Shot(const FString& Name)
{
	const FString File = OutDir / (Name + TEXT(".png"));
	FScreenshotRequest::RequestScreenshot(File, false, false);
}

void UMAHitReactTestSubsystem::Film(const FString& Name, AMAZombieCharacter* Zombie, int32 Count, double Gap)
{
	for (int32 I = 0; I < Count; ++I)
	{
		Add(I == 0 ? 0.02 : Gap, [this, Name, Zombie, I]()
		{
			const FString Frame = FString::Printf(TEXT("%s_%d"), *Name, I);
			Shot(Frame);
			Report(Frame, Zombie);
		});
	}
}

void UMAHitReactTestSubsystem::Frame(const FVector& Target, float Distance, float Height, float YawOffset)
{
	if (!Camera)
	{
		return;
	}
	const FVector Dir = Facing.RotateAngleAxis(YawOffset, FVector::UpVector);
	const FVector Where = Target - Dir * Distance + FVector(0.f, 0.f, Height);
	Camera->SetActorLocationAndRotation(Where, (Target - Where).Rotation());
}

AMAZombieCharacter* UMAHitReactTestSubsystem::SpawnZombie(const FVector& Spot, bool bCrawlerClass)
{
	UWorld* World = GetWorld();
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Authored/Characters/SlowWalker/SK_SlowWalker.SK_SlowWalker"));
	if (!World || !Mesh)
	{
		UE_LOG(LogMAHitReactTest, Error, TEXT("HITREACT TEST no world or no SK_SlowWalker"));
		return nullptr;
	}
	const FTransform Where((-Facing).Rotation(), Spot + FVector(0.f, 0.f, 95.f));
	AMAZombieCharacter* Zombie = World->SpawnActorDeferred<AMAZombieCharacter>(AMAZombieCharacter::StaticClass(), Where, nullptr, nullptr,
		ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
	if (!Zombie)
	{
		return nullptr;
	}
	Zombie->AutoPossessAI = EAutoPossessAI::Disabled; // the test walks it, no brain
	Zombie->GetMesh()->SetSkeletalMesh(Mesh);
	Zombie->FinishSpawning(Where);
	FMAZombieSpawnSpec Spec;
	Spec.VariantSeed = static_cast<uint16>(Zombies.Num());
	Spec.Archetype = bCrawlerClass ? EMAZombieClass::Crawler : EMAZombieClass::Shambler;
	Zombie->ActivateFromPool(Spec); // the archetype's health, speed and posture, as the horde gives them
	if (UCharacterMovementComponent* Movement = Zombie->GetCharacterMovement())
	{
		Movement->bRunPhysicsWithNoController = true; // walked by AddMovementInput without a controller
		Movement->StopMovementImmediately();
	}
	Zombies.Add(Zombie);
	return Zombie;
}

void UMAHitReactTestSubsystem::Shoot(AMAZombieCharacter* Zombie, FName Bone, float Damage)
{
	UMAZombieDamageComponent* Damager = Zombie ? Zombie->GetDamageComponent() : nullptr;
	if (!Damager)
	{
		UE_LOG(LogMAHitReactTest, Error, TEXT("HITREACT TEST cannot shoot %s"), *Bone.ToString());
		return;
	}
	// The shooter stands 6 m in front of the zombie: the round goes in through its front, the push is backwards.
	const FVector Point = Zombie->GetMesh()->GetBoneLocation(Bone, EBoneSpaces::WorldSpace);
	const FVector Muzzle = Zombie->GetActorLocation() + Zombie->GetActorForwardVector() * 600.f + FVector(0.f, 0.f, 60.f);
	const FVector Dir = (Point - Muzzle).GetSafeNormal();
	ShotFrom.Add(Zombie, Zombie->GetActorLocation());
	const float Taken = Damager->ApplyZombieDamage(Damage, Bone, Dir, Point, EMAZombieHitKind::Bullet);
	UE_LOG(LogMAHitReactTest, Display, TEXT("HITREACT TEST hit %s %s raw %.0f -> taken %.1f"), *Zombie->GetName(), *Bone.ToString(), Damage, Taken);
}

void UMAHitReactTestSubsystem::Report(const FString& What, AMAZombieCharacter* Zombie)
{
	if (!Zombie)
	{
		return;
	}
	USkeletalMeshComponent* Body = Zombie->GetMesh();
	const UCharacterMovementComponent* Movement = Zombie->GetCharacterMovement();
	const UMARagdollComponent* Ragdoll = Zombie->GetRagdoll();
	auto Height = [Body, this](const TCHAR* Bone)
	{
		return Body->GetBoneIndex(Bone) != INDEX_NONE ? Body->GetBoneLocation(Bone, EBoneSpaces::WorldSpace).Z - Ground.Z : 9999.f;
	};
	// The lowest contact of the body (hands, balls of the feet, knees): about 0 when it neither floats nor sinks.
	float Contact = 9999.f;
	for (const TCHAR* Bone : {TEXT("hand_l"), TEXT("hand_r"), TEXT("ball_l"), TEXT("ball_r"), TEXT("calf_l"), TEXT("calf_r"), TEXT("lowerarm_l"), TEXT("lowerarm_r")})
	{
		Contact = FMath::Min(Contact, Height(Bone));
	}
	const UCapsuleComponent* Capsule = Zombie->GetCapsuleComponent();
	const float CapsuleBottom = Capsule ? Capsule->GetComponentLocation().Z - Capsule->GetScaledCapsuleHalfHeight() - Ground.Z : 0.f;
	const FVector* From = ShotFrom.Find(Zombie);
	const float Moved = From ? FVector::Dist2D(*From, Zombie->GetActorLocation()) : 0.f;
	UE_LOG(LogMAHitReactTest, Display,
		TEXT("HITREACT TEST t=%.2f %s %s clip=%s speed=%.0f max=%.0f slow=%.2f stagger=%d moved=%.0f knocked=%d gettingup=%d crawler=%d dead=%d ragdoll=%d frozen=%d pelvis=%.0f contact=%.1f capsulebottom=%.1f settled=%.1f pelvisspeed=%.0f"),
		GetWorld()->GetTimeSeconds() - Started, *What, *Zombie->GetName(), *Zombie->GetCurrentClipName().ToString(), Zombie->GetVelocity().Size2D(), Movement ? Movement->MaxWalkSpeed : 0.f,
		Zombie->GetHitSlowScale(), Zombie->IsStaggered() ? 1 : 0, Moved, Zombie->IsKnockedDown() ? 1 : 0, Zombie->IsGettingUp() ? 1 : 0,
		Zombie->IsCrawler() ? 1 : 0, Zombie->IsDead() ? 1 : 0, Ragdoll && Ragdoll->IsRagdolling() ? 1 : 0, Ragdoll && Ragdoll->IsFrozen() ? 1 : 0,
		Height(TEXT("pelvis")), Contact, CapsuleBottom, Ragdoll ? Ragdoll->GetSettledSeconds() : 0.f,
		Body->IsSimulatingPhysics() ? Body->GetPhysicsLinearVelocity(TEXT("pelvis")).Size() : 0.f);
}

void UMAHitReactTestSubsystem::Setup()
{
	UWorld* World = GetWorld();
	APlayerController* Player = World->GetFirstPlayerController();
	APawn* Pawn = Player ? Player->GetPawn() : nullptr;
	const FVector Start = Pawn ? Pawn->GetActorLocation() : FVector::ZeroVector;
	Facing = Pawn ? Pawn->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector;
	if (Facing.IsNearlyZero())
	{
		Facing = FVector::ForwardVector;
	}
	Side = FVector::CrossProduct(FVector::UpVector, Facing);
	if (Pawn)
	{
		Pawn->SetActorHiddenInGame(true);
		Pawn->DisableInput(Player);
		Pawn->SetActorEnableCollision(false);
	}
	auto GroundAt = [World](const FVector& At) -> FVector
	{
		FHitResult Hit;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(MAHitReactTest), false);
		if (World->LineTraceSingleByChannel(Hit, At + FVector(0, 0, 400), At - FVector(0, 0, 3000), ECC_WorldStatic, Query))
		{
			return FVector(Hit.ImpactPoint);
		}
		return At - FVector(0, 0, 90);
	};
	Ground = GroundAt(Start + Facing * 650.f);
	UE_LOG(LogMAHitReactTest, Display, TEXT("HITREACT TEST ground %s facing %s pawn %s"), *Ground.ToCompactString(), *Facing.ToCompactString(), *GetNameSafe(Pawn));

	Camera = World->SpawnActor<ACameraActor>(Ground, FRotator::ZeroRotator, FActorSpawnParameters());
	Camera->GetCameraComponent()->SetFieldOfView(60.f);
	Camera->GetCameraComponent()->bConstrainAspectRatio = false;
	if (Player)
	{
		Player->bAutoManageActiveCameraTarget = false;
		Player->SetViewTarget(Camera);
	}

	// One zombie per case, 4 m apart; the walkers start 3 m further out so they walk into their spot.
	AMAZombieCharacter* Leg = SpawnZombie(GroundAt(Ground));
	AMAZombieCharacter* Chest = SpawnZombie(GroundAt(Ground + Side * 400.f + Facing * 250.f));
	AMAZombieCharacter* Arm = SpawnZombie(GroundAt(Ground + Side * 800.f + Facing * 250.f));
	AMAZombieCharacter* Head = SpawnZombie(GroundAt(Ground - Side * 400.f));
	AMAZombieCharacter* Sever = SpawnZombie(GroundAt(Ground - Side * 800.f));
	AMAZombieCharacter* Crawler = SpawnZombie(GroundAt(Ground - Side * 1200.f - Facing * 100.f), /*bCrawlerClass=*/true);
	auto At = [](AMAZombieCharacter* Z) { return Z ? Z->GetActorLocation() - FVector(0, 0, 30) : FVector::ZeroVector; };

	Cursor = 0.0;
	Add(0.3, [this, Leg, At]() { Frame(At(Leg), 420.f, 40.f); Report(TEXT("start"), Leg); });

	// 1. A leg shot: down in a short ragdoll, then the get-up clip.
	Add(1.0, [this, Leg]() { Shoot(Leg, TEXT("thigh_l"), 28.f); });
	Film(TEXT("01_leg_knockdown"), Leg, 40, 0.25);

	// 2. A chest shot on a walking zombie: the push back, then the slow.
	Add(0.5, [this, Chest, At]() { Drive.Add(Chest, -Facing); Frame(At(Chest) - Facing * 150.f, 450.f, 60.f, 35.f); });
	Add(1.6, [this, Chest]() { Report(TEXT("02_walking"), Chest); Shoot(Chest, TEXT("spine_03"), 45.f); });
	Film(TEXT("02_chest_stagger"), Chest, 24, 0.08);
	Add(0.5, [this, Chest]() { Report(TEXT("02_chest_after"), Chest); });
	Add(1.0, [this, Chest]() { Report(TEXT("02_chest_slow_over"), Chest); Drive.Remove(Chest); });

	// 3. An arm shot on a walking zombie: a smaller push (ArmStaggerScale).
	Add(0.3, [this, Arm, At]() { Drive.Add(Arm, -Facing); Frame(At(Arm) - Facing * 150.f, 450.f, 60.f, 35.f); });
	Add(1.6, [this, Arm]() { Report(TEXT("03_walking"), Arm); Shoot(Arm, TEXT("upperarm_r"), 28.f); });
	Film(TEXT("03_arm_stagger"), Arm, 24, 0.08);
	Add(1.5, [this, Arm]() { Report(TEXT("03_arm_after"), Arm); Drive.Remove(Arm); });

	// 4. A light pistol round to the head (under the head's sever threshold): the ragdoll death; then it settles and freezes.
	Add(0.3, [this, Head, At]() { Frame(At(Head), 420.f, 60.f); Report(TEXT("start"), Head); });
	Add(1.0, [this, Head]() { Shoot(Head, TEXT("head"), 10.f); });
	Film(TEXT("04_headshot_death"), Head, 30, 0.1);
	Add(3.0, [this, Head]() { Report(TEXT("04_headshot_6s"), Head); });
	Add(3.0, [this, Head]() { Report(TEXT("04_headshot_9s"), Head); Shot(TEXT("04_headshot_settled")); });
	Add(7.0, [this, Head]() { Report(TEXT("04_headshot_16s"), Head); });

	// 5. A thigh shot off: the drop onto the hands, then it crawls toward the camera.
	Add(0.3, [this, Sever, At]() { Frame(At(Sever), 420.f, 60.f); Report(TEXT("start"), Sever); });
	Add(1.0, [this, Sever]() { Shoot(Sever, TEXT("thigh_l"), 70.f); });
	Film(TEXT("05_sever_drop"), Sever, 20, 0.1);
	Add(0.3, [this, Sever]() { Drive.Add(Sever, -Facing); });
	Film(TEXT("05_sever_crawl"), Sever, 24, 0.15);
	Add(0.2, [this, Sever]() { Drive.Remove(Sever); });

	// 6. A Crawler-class zombie chasing: the gallop across the view, then a pounce.
	Add(0.3, [this, Crawler]()
	{
		Crawler->SetActorRotation(Side.Rotation());
		Crawler->SetChasing(true);
		Report(TEXT("start"), Crawler);
	});
	Add(0.5, [this, Crawler, At]() { Frame(At(Crawler) + Side * 300.f, 650.f, 80.f, 0.f); Drive.Add(Crawler, Side); });
	Film(TEXT("06_crawler_gallop"), Crawler, 30, 0.1);
	Add(0.1, [this, Crawler]()
	{
		Drive.Remove(Crawler);
		UMAZombieCombatComponent* Combat = Crawler->GetCombat();
		if (FIntProperty* Serial = FindFProperty<FIntProperty>(UMAZombieCombatComponent::StaticClass(), TEXT("AttackSerial")); Serial && Combat)
		{
			Serial->SetPropertyValue_InContainer(Combat, Serial->GetPropertyValue_InContainer(Combat) + 1); // the attack cue
		}
	});
	Film(TEXT("06_crawler_pounce"), Crawler, 14, 0.08);

	Add(1.0, [this, Leg]() { Report(TEXT("end"), Leg); });
	Add(0.5, [this]() { UE_LOG(LogMAHitReactTest, Display, TEXT("HITREACT TEST end")); FPlatformMisc::RequestExit(false); });
}

void UMAHitReactTestSubsystem::Tick(float DeltaTime)
{
	const UWorld* World = GetWorld();
	if (!World || !World->HasBegunPlay())
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	if (Started < 0.0)
	{
		Started = Now;
	}
	if (!bSetUp)
	{
		if (Now - Started < 4.0)
		{
			return;
		}
		bSetUp = true;
		Setup();
		WarmStarted = FPlatformTime::Seconds();
		return;
	}
	if (!bWarm)
	{
		// The zombies drawn until the shaders are done (2 s at least, 3 minutes at most).
		const double Waited = FPlatformTime::Seconds() - WarmStarted;
		const int32 Jobs = GShaderCompilingManager ? GShaderCompilingManager->GetNumRemainingJobs() : 0;
		if ((Jobs > 0 || Waited < 2.0) && Waited < 180.0)
		{
			return;
		}
		UE_LOG(LogMAHitReactTest, Display, TEXT("HITREACT TEST shaders ready after %.1f s (%d jobs left)"), Waited, Jobs);
		bWarm = true;
		Started = World->GetTimeSeconds();
		return;
	}
	for (auto It = Drive.CreateIterator(); It; ++It)
	{
		AMAZombieCharacter* Zombie = It.Key().Get();
		if (!Zombie || Zombie->IsDead())
		{
			It.RemoveCurrent();
			continue;
		}
		Zombie->AddMovementInput(It.Value(), 1.f);
	}
	// One step a frame: two screenshots in one frame would be one picture.
	if (Steps.IsValidIndex(NextStep) && Now - Started >= Steps[NextStep].At)
	{
		Steps[NextStep++].Do();
	}
}
