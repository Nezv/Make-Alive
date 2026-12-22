#include "Zombies/Body/MADismemberTest.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Game/MAWorldKind.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/BodySetup.h"
#include "Misc/CommandLine.h"
#include "Misc/Paths.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"
#include "Zombies/Body/MADismemberFxSubsystem.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Body/MAZombieDamageComponent.h"
#include "Zombies/Body/MAZombieDismemberComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogMADismemberTest, Log, All);

namespace
{
	/** Where a piece really is: its first simulating body (the cut bone), not its bounds (the parked rest of its skeleton). */
	FVector PieceSpot(const AMADismemberPieceActor* Piece, FName* OutBone = nullptr)
	{
		for (const FBodyInstance* Body : Piece->Mesh->Bodies)
		{
			if (Body && Body->IsInstanceSimulatingPhysics())
			{
				if (OutBone && Body->BodySetup.IsValid())
				{
					*OutBone = Body->BodySetup->BoneName;
				}
				return Body->GetUnrealWorldTransform().GetLocation();
			}
		}
		return Piece->Mesh->Bounds.Origin;
	}
}

bool UMADismemberTestSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
#if UE_BUILD_SHIPPING
	return false;
#else
	const UWorld* World = Cast<UWorld>(Outer);
	FString Dir;
	return World && World->WorldType == EWorldType::Game && MAWorld::KindOf(World) != EMAWorldKind::Menu
		&& FParse::Value(FCommandLine::Get(), TEXT("MADismemberTest="), Dir) && Super::ShouldCreateSubsystem(Outer);
#endif
}

void UMADismemberTestSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FString Dir;
	FParse::Value(FCommandLine::Get(), TEXT("MADismemberTest="), Dir);
	OutDir = FPaths::ConvertRelativePathToFull(Dir.TrimQuotes());
	IFileManager::Get().MakeDirectory(*OutDir, true);
}

TStatId UMADismemberTestSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMADismemberTestSubsystem, STATGROUP_Tickables);
}

void UMADismemberTestSubsystem::Add(double Delay, TFunction<void()> Do)
{
	Cursor += Delay;
	Steps.Add({Cursor, MoveTemp(Do)});
}

void UMADismemberTestSubsystem::Shot(const FString& Name)
{
	const FString File = OutDir / (Name + TEXT(".png"));
	FScreenshotRequest::RequestScreenshot(File, false, false);
	UE_LOG(LogMADismemberTest, Display, TEXT("DISMEMBER TEST shot %s"), *File);
}

void UMADismemberTestSubsystem::Burst(const FString& Name)
{
	// The pictures after a hit: the moment, the piece in the air, falling, landed, settled.
	const double Gaps[] = {0.04, 0.16, 0.3, 0.5, 0.9};
	for (int32 I = 0; I < UE_ARRAY_COUNT(Gaps); ++I)
	{
		Add(Gaps[I], [this, Name, I]() { Shot(FString::Printf(TEXT("%s_%d"), *Name, I)); });
	}
}

void UMADismemberTestSubsystem::Frame(const FVector& Target, float Distance, float Height, float YawOffset)
{
	if (!Camera)
	{
		return;
	}
	const FVector Dir = Facing.RotateAngleAxis(YawOffset, FVector::UpVector);
	const FVector Where = Target - Dir * Distance + FVector(0.f, 0.f, Height);
	Camera->SetActorLocationAndRotation(Where, (Target - Where).Rotation());
}

void UMADismemberTestSubsystem::FrameFrom(const FVector& Target, const FVector& From, float Distance, float Height)
{
	if (!Camera)
	{
		return;
	}
	FVector Dir = From.GetSafeNormal();
	if (Dir.IsNearlyZero())
	{
		Dir = -Facing;
	}
	// A little toward the main camera's side, so the view is never from behind a wall of the body.
	Dir = (Dir + (-Facing) * 0.6f).GetSafeNormal();
	const FVector Where = Target + Dir * Distance + FVector(0.f, 0.f, Height);
	Camera->SetActorLocationAndRotation(Where, (Target - Where).Rotation());
}

void UMADismemberTestSubsystem::WarmUp()
{
	// The gore materials drawn once, before any picture: an on-demand shader compile would draw the default material.
	UWorld* World = GetWorld();
	AMAZombieCharacter* Warm = SpawnZombie(Ground + Facing * 120.f + Side * 60.f);
	if (!Warm)
	{
		return;
	}
	Zombies.Remove(Warm);
	WarmActors.Add(Warm);
	USkeletalMeshComponent* Body = Warm->GetMesh();
	const TCHAR* Cut[] = {TEXT("/Game/Authored/Characters/SlowWalker/Gore/M_WalkerCut.M_WalkerCut"), TEXT("/Game/Authored/Characters/SlowWalker/Gore/M_BootsCut.M_BootsCut")};
	for (int32 I = 0; I < Body->GetNumMaterials() && I < 2; ++I)
	{
		UMaterialInterface* Base = Body->GetMaterial(I);
		const bool bBoots = Base && Base->GetName().Contains(TEXT("Boots"));
		Body->SetMaterial(I, LoadObject<UMaterialInterface>(nullptr, bBoots ? Cut[1] : Cut[0]));
	}
	for (const TCHAR* Name : {TEXT("SK_GorePiece_LegL"), TEXT("SK_GoreStump_ArmL")})
	{
		USkeletalMeshComponent* Extra = NewObject<USkeletalMeshComponent>(Warm);
		Extra->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("/Game/Authored/Characters/SlowWalker/Gore/%s.%s"), Name, Name)));
		Extra->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Extra->SetupAttachment(Body);
		Extra->RegisterComponent();
	}
	Frame(Warm->GetActorLocation(), 300.f, 30.f);
}

AMAZombieCharacter* UMADismemberTestSubsystem::SpawnZombie(const FVector& Spot)
{
	UWorld* World = GetWorld();
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Authored/Characters/SlowWalker/SK_SlowWalker.SK_SlowWalker"));
	if (!World || !Mesh)
	{
		UE_LOG(LogMADismemberTest, Error, TEXT("DISMEMBER TEST no world or no SK_SlowWalker"));
		return nullptr;
	}
	const FTransform Where((-Facing).Rotation(), Spot + FVector(0.f, 0.f, 95.f));
	AMAZombieCharacter* Zombie = World->SpawnActorDeferred<AMAZombieCharacter>(AMAZombieCharacter::StaticClass(), Where, nullptr, nullptr,
		ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
	if (!Zombie)
	{
		return nullptr;
	}
	Zombie->AutoPossessAI = EAutoPossessAI::Disabled; // it stands still for the camera
	Zombie->GetMesh()->SetSkeletalMesh(Mesh);
	Zombie->FinishSpawning(Where);
	if (UCharacterMovementComponent* Movement = Zombie->GetCharacterMovement())
	{
		Movement->StopMovementImmediately();
	}
	Zombies.Add(Zombie);
	return Zombie;
}

void UMADismemberTestSubsystem::Shoot(AMAZombieCharacter* Zombie, FName Bone, float Damage, int32 Rounds)
{
	UMAZombieDamageComponent* Damager = Zombie ? Zombie->GetDamageComponent() : nullptr;
	if (!Damager || !Camera)
	{
		UE_LOG(LogMADismemberTest, Error, TEXT("DISMEMBER TEST cannot shoot %s"), *Bone.ToString());
		return;
	}
	const FVector Point = Zombie->GetMesh()->GetBoneLocation(Bone, EBoneSpaces::WorldSpace);
	const FVector Dir = (Point - Camera->GetActorLocation()).GetSafeNormal();
	float Taken = 0.f;
	for (int32 I = 0; I < Rounds; ++I)
	{
		Taken += Damager->ApplyZombieDamage(Damage, Bone, Dir, Point, EMAZombieHitKind::Bullet);
	}
	UE_LOG(LogMADismemberTest, Display, TEXT("DISMEMBER TEST hit %s %s %d x %.0f -> taken %.1f"), *Zombie->GetName(), *Bone.ToString(), Rounds, Damage, Taken);
}

void UMADismemberTestSubsystem::Report(const TCHAR* What, AMAZombieCharacter* Zombie)
{
	if (!Zombie)
	{
		return;
	}
	FString Limbs;
	for (int32 I = 0; I < 5; ++I)
	{
		Limbs += Zombie->IsLimbSevered(static_cast<EMAZombieLimb>(I)) ? TEXT("1") : TEXT("0");
	}
	const UMAZombieDismemberComponent* Dismember = UMAZombieDismemberComponent::Get(Zombie);
	int32 Stumps = 0;
	TArray<USkeletalMeshComponent*> Meshes;
	Zombie->GetComponents(Meshes);
	for (const USkeletalMeshComponent* Mesh : Meshes)
	{
		Stumps += Mesh != Zombie->GetMesh() && Mesh->GetName().StartsWith(TEXT("GoreStump")) && !Mesh->bHiddenInGame ? 1 : 0;
	}
	UE_LOG(LogMADismemberTest, Display, TEXT("DISMEMBER TEST %s %s severed(head,armL,armR,legL,legR)=%s head=%d dead=%d crawler=%d stumps=%d material0=%s"),
		What, *Zombie->GetName(), *Limbs, Dismember ? static_cast<int32>(Dismember->GetHeadLoss()) : -1, Zombie->IsDead() ? 1 : 0,
		Zombie->IsCrawler() ? 1 : 0, Stumps, *GetNameSafe(Zombie->GetMesh()->GetMaterial(0)));
	if (const UMADismemberFxSubsystem* Fx = UMADismemberFxSubsystem::Get(this))
	{
		for (const AMADismemberPieceActor* Piece : Fx->GetPieces())
		{
			if (!Piece || !Piece->bActive)
			{
				continue;
			}
			const USkeletalMeshComponent* Mesh = Piece->Mesh;
			FName Root;
			const FVector Spot = PieceSpot(Piece, &Root);
			UE_LOG(LogMADismemberTest, Display, TEXT("DISMEMBER TEST   piece %s: %s at %s (%.0f cm above the ground) speed %.0f simulating=%d"),
				*GetNameSafe(Mesh->GetSkeletalMeshAsset()), *Root.ToString(), *Spot.ToCompactString(), Spot.Z - Ground.Z,
				Mesh->GetPhysicsLinearVelocity(Root).Size(), Mesh->IsAnySimulatingPhysics() ? 1 : 0);
		}
		UE_LOG(LogMADismemberTest, Display, TEXT("DISMEMBER TEST   pieces=%d particles=%d"), Fx->GetActivePieceCount(), Fx->GetLiveParticleCount());
	}
}

void UMADismemberTestSubsystem::Setup()
{
	UWorld* World = GetWorld();
	APlayerController* Player = World->GetFirstPlayerController();
	APawn* Pawn = Player ? Player->GetPawn() : nullptr;
	FVector Start = Pawn ? Pawn->GetActorLocation() : FVector::ZeroVector;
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
	}
	auto GroundAt = [World](const FVector& At) -> FVector
	{
		FHitResult Hit;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(MADismemberTest), false);
		if (World->LineTraceSingleByChannel(Hit, At + FVector(0, 0, 400), At - FVector(0, 0, 3000), ECC_WorldStatic, Query))
		{
			return FVector(Hit.ImpactPoint);
		}
		return At - FVector(0, 0, 90);
	};
	Ground = GroundAt(Start + Facing * 450.f);
	UE_LOG(LogMADismemberTest, Display, TEXT("DISMEMBER TEST ground %s facing %s pawn %s"), *Ground.ToCompactString(), *Facing.ToCompactString(), *GetNameSafe(Pawn));

	// The gore's shaders before the first picture (an on-demand compile would draw the default material).
	for (const TCHAR* Path : {TEXT("/Game/Authored/Characters/SlowWalker/Gore/M_WalkerCut.M_WalkerCut"), TEXT("/Game/Authored/Characters/SlowWalker/Gore/M_BootsCut.M_BootsCut"),
		TEXT("/Game/Authored/Characters/SlowWalker/Gore/M_GoreFlesh.M_GoreFlesh")})
	{
		UE_LOG(LogMADismemberTest, Display, TEXT("DISMEMBER TEST material %s: %s"), Path, LoadObject<UMaterialInterface>(nullptr, Path) ? TEXT("loaded") : TEXT("MISSING"));
	}

	FActorSpawnParameters Params;
	Camera = World->SpawnActor<ACameraActor>(Ground, FRotator::ZeroRotator, Params);
	Camera->GetCameraComponent()->SetFieldOfView(60.f);
	Camera->GetCameraComponent()->bConstrainAspectRatio = false;
	if (Player)
	{
		Player->bAutoManageActiveCameraTarget = false;
		Player->SetViewTarget(Camera);
	}

	AMAZombieCharacter* A = SpawnZombie(GroundAt(Ground));
	AMAZombieCharacter* B = SpawnZombie(GroundAt(Ground + Side * 320.f));
	AMAZombieCharacter* C = SpawnZombie(GroundAt(Ground + Side * 640.f));
	AMAZombieCharacter* D = SpawnZombie(GroundAt(Ground - Side * 320.f));
	AMAZombieCharacter* E = SpawnZombie(GroundAt(Ground - Side * 640.f)); // the leg: its own zombie, A dies of the two arms
	AMAZombieCharacter* F = SpawnZombie(GroundAt(Ground + Side * 960.f)); // the head pop on a whole zombie
	auto Body = [](AMAZombieCharacter* Z) { return Z ? Z->GetActorLocation() + FVector(0, 0, 10) : FVector::ZeroVector; };
	auto Bone = [](AMAZombieCharacter* Z, const TCHAR* Name) { return Z ? Z->GetMesh()->GetBoneLocation(Name, EBoneSpaces::WorldSpace) : FVector::ZeroVector; };
	auto LastPiece = [this]() -> FVector
	{
		const UMADismemberFxSubsystem* Fx = UMADismemberFxSubsystem::Get(this);
		const AMADismemberPieceActor* Best = nullptr;
		for (const AMADismemberPieceActor* Piece : Fx ? Fx->GetPieces() : TArray<TObjectPtr<AMADismemberPieceActor>>())
		{
			if (Piece && Piece->bActive && (!Best || Piece->SpawnTime > Best->SpawnTime))
			{
				Best = Piece;
			}
		}
		return Best ? PieceSpot(Best) : FVector::ZeroVector;
	};

	Cursor = 0.0;
	Add(0.5, [this, A, Body]() { Frame(Body(A), 340.f, 30.f); });
	Add(3.0, [this, A]() { Report(TEXT("start"), A); Shot(TEXT("00_A_whole")); });

	struct FHit { const TCHAR* Name; AMAZombieCharacter* Z; const TCHAR* Bone; float Damage; };
	const FHit Hits[] = {{TEXT("01_A_armL"), A, TEXT("upperarm_l"), 60.f}, {TEXT("02_A_armR"), A, TEXT("upperarm_r"), 60.f}, {TEXT("03_E_legL"), E, TEXT("thigh_l"), 70.f}};
	for (const FHit& Hit : Hits)
	{
		AMAZombieCharacter* Z = Hit.Z;
		const FString Name = Hit.Name;
		const FName HitBone = Hit.Bone;
		const float Damage = Hit.Damage;
		Add(1.0, [this, Z, Body]() { Frame(Body(Z), 340.f, 30.f); });
		Add(0.3, [this, Z, HitBone, Damage]() { Shoot(Z, HitBone, Damage); });
		Burst(Name);
		Add(0.6, [this, Z, Name]() { Report(*Name, Z); });
		Add(0.3, [this, LastPiece]() { Frame(LastPiece(), 130.f, 60.f, 40.f); });
		Add(0.3, [this, Name]() { Shot(Name + TEXT("_piece")); });
		Add(0.2, [this, Z, Bone, HitBone]() { FrameFrom(Bone(Z, *HitBone.ToString()), Bone(Z, *HitBone.ToString()) - Z->GetActorLocation(), 100.f, 20.f); });
		Add(0.4, [this, Name]() { Shot(Name + TEXT("_stump")); });
	}
	// The head pops: chunks, blood, a neck stump, the body ragdolls.
	Add(2.5, [this, F, Body]() { Frame(Body(F), 340.f, 30.f); });
	Add(0.5, [this, F]() { Report(TEXT("start"), F); Shoot(F, TEXT("head"), 95.f); });
	Burst(TEXT("04_F_headpop"));
	Add(0.3, [this, F]() { Report(TEXT("headpop"), F); });
	Add(2.5, [this, F, Bone]() { FrameFrom(Bone(F, TEXT("neck_01")), Bone(F, TEXT("neck_01")) - Bone(F, TEXT("pelvis")), 110.f, 10.f); });
	Add(0.4, [this]() { Shot(TEXT("04_F_headpop_stump")); });

	// The neck's own meter: the head is cut off and flies whole.
	Add(1.0, [this, B, Body]() { Frame(Body(B), 340.f, 30.f); });
	Add(1.0, [this, B]() { Report(TEXT("start"), B); Shot(TEXT("05_B_whole")); });
	Add(0.5, [this, B]() { Shoot(B, TEXT("neck_01"), 45.f); });
	Burst(TEXT("05_B_neck"));
	Add(0.4, [this, B]() { Report(TEXT("neck"), B); });
	Add(1.5, [this, LastPiece]() { Frame(LastPiece(), 120.f, 50.f, 40.f); });
	Add(0.4, [this]() { Shot(TEXT("05_B_neck_piece")); });

	// A shotgun's volley to the head: the first pellet kills, the rest pop it (HeadPopAfterDeathSeconds).
	Add(1.0, [this, C, Body]() { Frame(Body(C), 340.f, 30.f); });
	Add(1.0, [this, C]() { Shoot(C, TEXT("head"), 18.f, 7); });
	Burst(TEXT("06_C_shotgun"));
	Add(0.4, [this, C]() { Report(TEXT("shotgun"), C); });

	// A pistol round to the head: dead, the head stays on.
	Add(1.5, [this, D, Body]() { Frame(Body(D), 340.f, 30.f); });
	Add(1.0, [this, D]() { Shoot(D, TEXT("head"), 28.f); });
	Burst(TEXT("07_D_pistol"));
	Add(0.4, [this, D]() { Report(TEXT("pistol"), D); });

	// Everything settled: the pieces on the ground, the debris gone or going.
	Add(3.0, [this, A, Body]() { Frame(Body(A) + Side * 160.f - FVector(0, 0, 40), 620.f, 260.f, 10.f); });
	Add(0.5, [this, A]() { Shot(TEXT("08_all_settled")); Report(TEXT("end"), A); });
	Add(0.2, [this, E]() { Report(TEXT("end"), E); });
	Add(20.0, [this, A]() { Report(TEXT("after25s"), A); });
	Add(1.0, [this]() { UE_LOG(LogMADismemberTest, Display, TEXT("DISMEMBER TEST end")); FPlatformMisc::RequestExit(false); });
}

void UMADismemberTestSubsystem::Tick(float DeltaTime)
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
		WarmUp();
		WarmStarted = FPlatformTime::Seconds();
		return;
	}
	if (WarmActors.Num() > 0)
	{
		// Hold until the shaders are done (and at least 2 s of drawing the warm-up), 3 minutes at most.
		const double Waited = FPlatformTime::Seconds() - WarmStarted;
		const int32 Jobs = GShaderCompilingManager ? GShaderCompilingManager->GetNumRemainingJobs() : 0;
		if ((Jobs > 0 || Waited < 2.0) && Waited < 180.0)
		{
			return;
		}
		UE_LOG(LogMADismemberTest, Display, TEXT("DISMEMBER TEST shaders ready after %.1f s (%d jobs left)"), Waited, Jobs);
		for (AActor* Actor : WarmActors)
		{
			if (Actor)
			{
				Actor->Destroy();
			}
		}
		WarmActors.Reset();
		Started = World->GetTimeSeconds();
		return;
	}
	// One step a frame: two screenshots in one frame would be one picture.
	if (Steps.IsValidIndex(NextStep) && Now - Started >= Steps[NextStep].At)
	{
		Steps[NextStep++].Do();
	}
}
