#include "Dev/MAP364Probe.h"

#include "Camera/CameraComponent.h"
#include "City/Interactables/MADoorActor.h"
#include "City/Runtime/MACityGameplay.h"
#include "City/Runtime/MACityLoader.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dev/DevSpace.h"
#include "Components/PointLightComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/PointLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TargetPoint.h"
#include "EngineGlobals.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Game/Options.h"
#include "GameFramework/Controller.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "InputKeyEventArgs.h"
#include "MALightingRig.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "NightGunsComponent.h"
#include "Survivor/Camera/MASurvivorCameraComponent.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "UnrealClient.h"
#include "Zombies/Body/MAZombieCharacter.h"

DEFINE_LOG_CATEGORY_STATIC(LogCamProbe, Log, All);

namespace
{
	/** Every frame is this long to the game, so a walk at 25 and one at 60 are the same walk. */
	void FrameRate(float Value)
	{
		GEngine->bUseFixedFrameRate = true;
		GEngine->FixedFrameRate = Value;
	}
}

bool UMAP364ProbeSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
#if UE_BUILD_SHIPPING
	return false;
#else
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->WorldType == EWorldType::Game && FParse::Param(FCommandLine::Get(), TEXT("MAP364"))
		&& !World->GetMapName().Contains(TEXT("Menu")) && Super::ShouldCreateSubsystem(Outer);
#endif
}

TStatId UMAP364ProbeSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAP364ProbeSubsystem, STATGROUP_Tickables);
}

APlayerController* UMAP364ProbeSubsystem::Player() const
{
	return GetWorld()->GetFirstPlayerController();
}

ASurvivorCharacter* UMAP364ProbeSubsystem::Survivor() const
{
	const APlayerController* PC = Player();
	return PC ? Cast<ASurvivorCharacter>(PC->GetPawn()) : nullptr;
}

bool UMAP364ProbeSubsystem::Ready()
{
	const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(GetWorld());
	const UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(GetWorld());
	if (!Loader || !Gameplay || !Loader->IsDone() || !Survivor() || !Survivor()->Wearing())
	{
		Waited = 0.f;
		return false;
	}
	return Waited > 8.f && (!Gameplay->IsStreaming() || Waited > 240.f);
}

void UMAP364ProbeSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	Waited += DeltaTime;
	if (!bPlanned)
	{
		if (Ready())
		{
			bPlanned = true;
			Plan();
		}
		return;
	}
	if (!Survivor())
	{
		UE_LOG(LogCamProbe, Error, TEXT("CAMPROBE end: the survivor is gone"));
		bFinished = true;
		FPlatformMisc::RequestExit(false);
		return;
	}
	if (Index >= 0 && Steps.IsValidIndex(Index))
	{
		FStep& Now = Steps[Index];
		Clock += DeltaTime;
		if (!Now.Walk.IsEmpty())
		{
			Measure(Now.Walk, DeltaTime);
		}
		if (Now.Each)
		{
			Now.Each(Clock);
		}
		if (Clock < Now.Seconds)
		{
			return;
		}
		// the picture is of the frame drawn after it is asked for: the next step waits one tick, or it would be in it
		if (!Now.Shot.IsEmpty() && !bShotAsked)
		{
			bShotAsked = true;
			Take(Now.Shot);
			return;
		}
		if (!Now.Walk.IsEmpty())
		{
			// a walk goes on over several steps: the line of the last one counts
			UE_LOG(LogCamProbe, Display, TEXT("CAMPROBE walk %s: largest camera jump %.1f cm in a frame (at %.2f s), %.1f without the mouse's swing, moved %.1f cm against the survivor, %d frames, %.0f fps, %.3f ms"),
				*Now.Walk, MostJump, MostJumpAt, MostOwn, MostDrift, int32(Frames), FrameTime > 0.f ? Frames / FrameTime : 0.f,
				Survivor()->GetSurvivorCamera()->CostMs());
			if (!Steps.IsValidIndex(Index + 1) || Steps[Index + 1].Walk != Now.Walk)
			{
				Walking.Reset();
			}
		}
	}
	if (++Index >= Steps.Num())
	{
		UE_LOG(LogCamProbe, Display, TEXT("CAMPROBE camera update: %.3f ms of game thread (running mean)"), Survivor()->GetSurvivorCamera()->CostMs());
		UE_LOG(LogCamProbe, Display, TEXT("CAMPROBE end: done"));
		bFinished = true;
		FPlatformMisc::RequestExit(false);
		return;
	}
	Clock = 0.f;
	bShotAsked = false;
	if (Steps[Index].Begin)
	{
		Steps[Index].Begin();
	}
}

/** The camera against the survivor, frame to frame: what a player sees as a pop. */
void UMAP364ProbeSubsystem::Measure(const FString& Walk, float DeltaTime)
{
	const ASurvivorCharacter* Pawn = Survivor();
	const UCameraComponent* Eyes = Pawn->FindComponentByClass<UCameraComponent>();
	const FVector Boom = Eyes->GetComponentLocation() - Pawn->GetActorLocation();
	if (Walking != Walk)
	{
		Walking = Walk;
		MostJump = MostJumpAt = MostOwn = Frames = FrameTime = MostDrift = 0.f;
		FirstBoom = Boom;
	}
	else
	{
		MostDrift = FMath::Max(MostDrift, float(FVector::Dist(Boom, FirstBoom)));
		// without the arm's own swing with the mouse: what is left is the camera's doing
		const FRotator Swung(0.f, FRotator::NormalizeAxis(Pawn->GetControlRotation().Yaw - LastYaw), 0.f);
		MostOwn = FMath::Max(MostOwn, float(FVector::Dist(Boom, Swung.RotateVector(LastBoom))));
		const float Jump = FVector::Dist(Boom, LastBoom);
		if (Jump > 8.f)
		{
			const FRotator Level(0.f, Pawn->GetControlRotation().Yaw, 0.f);
			const FVector Now = Level.UnrotateVector(Boom), Was = Level.UnrotateVector(LastBoom);
			UE_LOG(LogCamProbe, Display, TEXT("CAMPROBE jump %s at %.2f s: %.1f cm, camera from (%.0f, %.0f, %.0f) to (%.0f, %.0f, %.0f), speed %.0f, on %s"),
				*Walk, Clock, Jump, Was.X, Was.Y, Was.Z, Now.X, Now.Y, Now.Z, Pawn->GetVelocity().Size(),
				Pawn->GetCharacterMovement()->IsMovingOnGround() ? TEXT("the ground") : TEXT("no ground"));
		}
		if (Jump > MostJump)
		{
			MostJump = Jump;
			MostJumpAt = Clock;
		}
		Frames += 1.f;
		FrameTime += DeltaTime;
	}
	LastBoom = Boom;
	LastYaw = Pawn->GetControlRotation().Yaw;
}

void UMAP364ProbeSubsystem::Take(const FString& Name) const
{
	const ASurvivorCharacter* Pawn = Survivor();
	const UCameraComponent* Eyes = Pawn->FindComponentByClass<UCameraComponent>();
	const FVector Head = Pawn->GetActorLocation() + FVector(0, 0, Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - 15.f);
	FScreenshotRequest::RequestScreenshot(OutDir / (Name + TEXT(".png")), true, false);
	if (const UNightGunsComponent* Guns = Pawn->FindComponentByClass<UNightGunsComponent>())
	{
		UE_LOG(LogCamProbe, Display, TEXT("CAMPROBE gun %s: %s, aim %.2f"), *Name, *Guns->GunName(), Guns->AimAlpha());
	}
	const FVector Off = Eyes->GetComponentLocation() - Head;
	const FRotator Level(0.f, Pawn->GetControlRotation().Yaw, 0.f);
	const FVector Local = Level.UnrotateVector(Off);
	UE_LOG(LogCamProbe, Display, TEXT("CAMPROBE shot %s: camera %.0f cm back, %.0f right, %.0f above the head, fov %.1f, pitch %.1f, own head %s"), *Name,
		-Local.X, Local.Y, Local.Z, Eyes->FieldOfView, FRotator::NormalizeAxis(Pawn->GetControlRotation().Pitch),
		Pawn->InOwnHead() ? TEXT("hidden") : TEXT("drawn"));
}

void UMAP364ProbeSubsystem::Stand(const FVector& Feet, float Yaw, float Pitch)
{
	ASurvivorCharacter* Pawn = Survivor();
	Pawn->SetActorLocation(Feet + FVector(0, 0, Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 4.f), false, nullptr, ETeleportType::TeleportPhysics);
	Pawn->GetCharacterMovement()->Velocity = FVector::ZeroVector;
	Player()->SetControlRotation(FRotator(Pitch, Yaw, 0.f));
	Pawn->SetActorRotation(FRotator(0.f, Yaw, 0.f));
	if (!bKeepZombies)
	{
		for (TActorIterator<AMAZombieCharacter> It(GetWorld()); It; ++It)
		{
			It->Destroy(); // the pictures are of the camera
		}
	}
}

/** A companion stands here and stays: nobody drives them. */
void UMAP364ProbeSubsystem::Put(ASurvivorCharacter* Who, const FVector& Feet, float Yaw)
{
	if (!Who)
	{
		return;
	}
	if (AController* Driver = Who->GetController())
	{
		Driver->UnPossess();
	}
	Who->GetCharacterMovement()->StopMovementImmediately();
	Who->GetCharacterMovement()->DisableMovement();
	Who->SetActorLocationAndRotation(Feet + FVector(0, 0, Who->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2.f), FRotator(0.f, Yaw, 0.f),
		false, nullptr, ETeleportType::TeleportPhysics);
}

/** Five dormant shamblers round Home, then held still. */
void UMAP364ProbeSubsystem::Surround()
{
	UMAOptionsSubsystem* Options = GetWorld()->GetGameInstance()->GetSubsystem<UMAOptionsSubsystem>();
	MADevSpace::SetZombiesOff(Options, false, GetWorld());
	const FRotator Facing(0.f, HomeYaw, 0.f);
	TArray<AActor*> Points;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		It->Tags.Remove(TEXT("ZombieSpawn")); // the map's own spawn places would share the five
	}
	for (const FVector& Where : { FVector(60, -260, 0), FVector(-120, -200, 0), FVector(40, 270, 0), FVector(280, 120, 0), FVector(230, -130, 0) })
	{
		ATargetPoint* Point = GetWorld()->SpawnActor<ATargetPoint>(Home + Facing.RotateVector(Where) + FVector(0, 0, 50), Facing);
		Point->Tags.Add(TEXT("ZombieSpawn"));
		Points.Add(Point);
	}
	GEngine->Exec(GetWorld(), TEXT("MA.SpawnZombies 5 shambler"));
	for (AActor* Point : Points)
	{
		Point->Destroy();
	}
}

void UMAP364ProbeSubsystem::Key(const FKey& Which, bool bDown)
{
	Player()->InputKey(FInputKeyEventArgs::CreateSimulated(Which, bDown ? IE_Pressed : IE_Released, bDown ? 1.f : 0.f));
}

void UMAP364ProbeSubsystem::Aim(bool bOn)
{
	if (UNightGunsComponent* Guns = Survivor()->FindComponentByClass<UNightGunsComponent>())
	{
		Guns->SetAim(bOn);
	}
}

void UMAP364ProbeSubsystem::Add(float Seconds, TFunction<void()> Begin, const FString& Shot, TFunction<void(float)> Each, const FString& Walk)
{
	Steps.Add({ Seconds, MoveTemp(Begin), MoveTemp(Each), Shot, Walk });
}

void UMAP364ProbeSubsystem::Still(const FString& Name, const FVector& Feet, float Yaw, float Pitch, TFunction<void()> Also)
{
	Add(2.5f, [this, Feet, Yaw, Pitch, Also]()
	{
		Stand(Feet, Yaw, Pitch);
		if (Also)
		{
			Also();
		}
	}, Name);
}

void UMAP364ProbeSubsystem::Box(const FVector& Centre, const FVector& Size, float Shade)
{
	AStaticMeshActor* Actor = GetWorld()->SpawnActor<AStaticMeshActor>(Gym + Centre, FRotator::ZeroRotator);
	UStaticMeshComponent* Part = Actor->GetStaticMeshComponent();
	Part->SetMobility(EComponentMobility::Movable);
	Part->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	Actor->SetActorScale3D(Size / 100.f);
	if (UMaterialInstanceDynamic* Paint = Part->CreateAndSetMaterialInstanceDynamic(0))
	{
		Paint->SetVectorParameterValue(TEXT("Color"), FLinearColor(Shade, Shade * 0.92f, Shade * 0.82f));
	}
}

void UMAP364ProbeSubsystem::Lamp(const FVector& Centre)
{
	APointLight* Actor = GetWorld()->SpawnActor<APointLight>(Gym + Centre, FRotator::ZeroRotator);
	UPointLightComponent* Light = Cast<UPointLightComponent>(Actor->GetLightComponent());
	Light->SetMobility(EComponentMobility::Movable);
	Light->SetIntensityUnits(ELightUnits::Candelas);
	Light->SetAttenuationRadius(900.f);
	Light->SetIntensity(5.f);
}

void UMAP364ProbeSubsystem::BuildGym(const FVector& At)
{
	Gym = At;
	Box(FVector(600, 400, -25), FVector(3200, 3200, 50), 0.12f); // floor
	// a corridor 150 wide, 280 high
	for (const float Side : { -85.f, 85.f })
	{
		Box(FVector(450, Side, 140), FVector(900, 20, 280), 0.35f);
	}
	Box(FVector(450, 0, 290), FVector(900, 190, 20), 0.2f);
	// a room 300 x 300 with a doorway 110 wide toward -X
	Box(FVector(1760, 0, 135), FVector(20, 340, 270), 0.4f);
	Box(FVector(1600, -160, 135), FVector(300, 20, 270), 0.3f);
	Box(FVector(1600, 160, 135), FVector(300, 20, 270), 0.3f);
	for (const float Side : { -112.5f, 112.5f })
	{
		Box(FVector(1440, Side, 135), FVector(20, 115, 270), 0.4f);
	}
	Box(FVector(1440, 0, 245), FVector(20, 110, 50), 0.4f);
	Box(FVector(1600, 0, 280), FVector(340, 340, 20), 0.2f);
	// stairs between two walls: 14 steps of 20 up, 30 along
	for (int32 I = 0; I < 14; ++I)
	{
		Box(FVector(200 + 30 * I + 15, 700, 10.f * (I + 1)), FVector(30, 140, 20.f * (I + 1)), I % 2 ? 0.25f : 0.18f);
	}
	Box(FVector(720, 700, 140), FVector(200, 140, 280), 0.2f);
	for (const float Side : { 620.f, 780.f })
	{
		Box(FVector(410, Side, 260), FVector(820, 20, 520), 0.35f);
	}
	// a ceiling at 135 to crouch under, between two walls
	Box(FVector(350, 1400, 145), FVector(600, 260, 20), 0.2f);
	for (const float Side : { 1280.f, 1520.f })
	{
		Box(FVector(350, Side, 68), FVector(600, 20, 136), 0.35f);
	}
	// a wall to put the back against
	Box(FVector(250, -700, 150), FVector(600, 20, 300), 0.35f);
	// a corner: a wall ahead on the right of who stands at (1000, -900) looking along X, open to the left
	Box(FVector(1090, -730, 150), FVector(20, 320, 300), 0.35f);
	// low cover ahead of (1800, -900), and a block 300 high with its edge ahead of (1590, -350)
	Box(FVector(1880, -900, 45), FVector(30, 220, 90), 0.3f);
	Box(FVector(1500, -350, 150), FVector(240, 240, 300), 0.22f);
	for (const FVector& Where : { FVector(900, -950, 280), FVector(1750, -950, 260), FVector(1500, -250, 480), FVector(150, 0, 250), FVector(600, 0, 250), FVector(1600, 0, 240), FVector(250, 700, 380), FVector(600, 700, 450),
		FVector(350, 1400, 120), FVector(250, -560, 250) })
	{
		Lamp(Where);
	}
}

/** The front door nearest the spawn, at street level: a roof on one side only says which side is inside. */
bool UMAP364ProbeSubsystem::FindDoor()
{
	const ASurvivorCharacter* Pawn = Survivor();
	const float Floor = Home.Z;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(CamProbe), false, Pawn);
	double Best = 1e18;
	for (TActorIterator<AMADoorActor> It(GetWorld()); It; ++It)
	{
		const FTransform T = It->GetActorTransform();
		const FVector Middle = T.TransformPosition(FVector(It->DoorWidth * 0.5f, 0.f, 0.f));
		const double Far = FVector::DistSquared2D(Middle, Home);
		if (Far >= Best || FMath::Abs(Middle.Z - Floor) > 80.f || !It->IsClosed())
		{
			continue;
		}
		const FVector Normal = T.GetUnitAxis(EAxis::Y);
		FHitResult Hit;
		auto Roofed = [&](const FVector& P) { return GetWorld()->LineTraceSingleByChannel(Hit, P + FVector(0, 0, 150), P + FVector(0, 0, 1500), ECC_Visibility, Query); };
		const bool bPlus = Roofed(Middle + Normal * 130.f), bMinus = Roofed(Middle - Normal * 130.f);
		if (bPlus == bMinus)
		{
			continue;
		}
		const FVector Inward = bPlus ? Normal : -Normal;
		// room to walk into, and ground to stand on outside
		if (GetWorld()->LineTraceSingleByChannel(Hit, Middle + Inward * 40.f + FVector(0, 0, 100), Middle + Inward * 250.f + FVector(0, 0, 100), ECC_Camera, Query)
			|| GetWorld()->LineTraceSingleByChannel(Hit, Middle - Inward * 30.f + FVector(0, 0, 100), Middle - Inward * 330.f + FVector(0, 0, 100), ECC_Camera, Query))
		{
			continue;
		}
		Best = Far;
		Door = Middle;
		In = Inward;
		DoorActor = *It;
	}
	return DoorActor.IsValid();
}

void UMAP364ProbeSubsystem::Plan()
{
	FString Dir;
	FParse::Value(FCommandLine::Get(), TEXT("MAVerify="), Dir);
	OutDir = FPaths::ConvertRelativePathToFull(Dir.TrimQuotes());
	ASurvivorCharacter* Pawn = Survivor();
	Home = Pawn->GetActorLocation() - FVector(0, 0, Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	HomeYaw = Pawn->GetActorRotation().Yaw;
	UMAOptionsSubsystem* Options = GetWorld()->GetGameInstance()->GetSubsystem<UMAOptionsSubsystem>();
	MADevSpace::SetZombiesOff(Options, true, GetWorld());
	MADevSpace::SetGodMode(Options, true, GetWorld());
	for (TActorIterator<AMALightingRig> Rig(GetWorld()); Rig; ++Rig)
	{
		Rig->SetTime(EMATime::Noon, 0.f);
	}
	BuildGym(Home + FVector(0, 0, 5000));
	const bool bDoor = FindDoor();
	UE_LOG(LogCamProbe, Display, TEXT("CAMPROBE home (%.0f, %.0f, %.0f) yaw %.0f, door %s at (%.0f, %.0f, %.0f)"), Home.X, Home.Y, Home.Z, HomeYaw,
		bDoor ? *DoorActor->GetName() : TEXT("NOT FOUND"), Door.X, Door.Y, Door.Z);
	FrameRate(60.f);
	GAreScreenMessagesEnabled = false; // the pictures are of the camera
	const FVector G = Gym;
	auto Walk = [this](float Forward) { return [this, Forward](float) { Survivor()->Push(FVector2D(0.f, Forward)); }; };

	// the others wait out of the way (on the gym floor) until a picture wants one
	TArray<ASurvivorCharacter*> Others;
	for (TActorIterator<ASurvivorCharacter> It(GetWorld()); It; ++It)
	{
		if (*It != Pawn)
		{
			Others.Add(*It);
		}
	}
	for (int32 I = 0; I < Others.Num(); ++I)
	{
		Put(Others[I], G + FVector(-900.f + 120.f * I, -1150.f, 0.f), 0.f);
	}
	const TWeakObjectPtr<ASurvivorCharacter> Friend = Others.Num() > 0 ? Others[0] : nullptr;
	if (!Friend.IsValid())
	{
		UE_LOG(LogCamProbe, Error, TEXT("CAMPROBE no companion: the companion pictures are of nothing"));
	}

	// Five round the survivor, first: destroying a pooled zombie later would leave the pool short.
	Add(6.f, [this]() { Stand(Home, HomeYaw); Key(EKeys::F, true); }); // shaders and textures; the flashlight
	Add(0.3f, [this]() { Key(EKeys::F, false); Surround(); });
	Add(2.5f, [this]() { MADevSpace::SetFreezeZombies(GetWorld()->GetGameInstance()->GetSubsystem<UMAOptionsSubsystem>(), true, GetWorld()); }, TEXT("15_surrounded"));
	Add(0.5f, [this]()
	{
		UMAOptionsSubsystem* Kept = GetWorld()->GetGameInstance()->GetSubsystem<UMAOptionsSubsystem>();
		MADevSpace::SetFreezeZombies(Kept, false, GetWorld());
		MADevSpace::SetZombiesOff(Kept, true, GetWorld());
		bKeepZombies = false;
	});
	Still(TEXT("01_street"), Home, HomeYaw);
	Add(0.6f, [this]() { Stand(Home, HomeYaw); Survivor()->Crouch(); });
	Add(1.6f, nullptr, TEXT("01c_crouch"));
	Add(0.6f, [this]() { Survivor()->UnCrouch(); });
	const FRotator Facing(0.f, HomeYaw, 0.f);
	Still(TEXT("13_companion"), Home, HomeYaw, -6.f, [this, Friend, Facing]() { Put(Friend.Get(), Home + Facing.RotateVector(FVector(-145, 55, 0)), HomeYaw); });
	Add(1.3f, [this]() { Key(EKeys::G, true); }, TEXT("13b_companion_focus"));
	Add(0.3f, [this, Friend, G]() { Key(EKeys::G, false); Put(Friend.Get(), G + FVector(-900, -1150, 0), 0.f); });
	// walking, stopping, sprinting in the open: the weight
	Add(1.6f, [this]() { Stand(Home, HomeYaw); }, TEXT("01b_sprint"), [this](float T)
	{
		if (T < 0.1f) { Key(EKeys::LeftShift, true); }
		Survivor()->Push(FVector2D(0.f, 1.f));
	}, TEXT("sprint"));
	Add(1.0f, [this]() { Key(EKeys::LeftShift, false); }, FString(), nullptr, TEXT("stop"));
	Add(1.5f, [this]() { Stand(Home + FVector(0, 0, 250), HomeYaw); }, FString(), nullptr, TEXT("landing"));
	if (bDoor)
	{
		const float Yaw = In.Rotation().Yaw;
		const FVector Along = FVector::CrossProduct(FVector::UpVector, In);
		const FVector Ground(Door.X, Door.Y, Door.Z);
		Still(TEXT("02_wall_street"), Ground - In * 58.f + Along * 190.f, Yaw + 180.f);
		Still(TEXT("04_doorway"), Ground - In * 30.f, Yaw, -6.f);
		for (const int32 Fps : { 60, 25 })
		{
			const FString Name = FString::Printf(TEXT("door%d"), Fps);
			Add(3.f, [this, Ground, Yaw, Fps]()
			{
				FrameRate(float(Fps));
				if (DoorActor.IsValid() && DoorActor->IsClosed())
				{
					DoorActor->Interact(Survivor());
				}
				Stand(Ground - In * 320.f, Yaw);
			});
			// 8 pictures over the walk at 60 frames: the contact sheet
			for (int32 Part = 0; Part < 8; ++Part)
			{
				Add(0.3f, nullptr, Fps == 60 ? FString::Printf(TEXT("walk_%d"), Part) : FString(), Walk(0.45f), Name);
			}
			Add(1.f, nullptr, FString(), nullptr, Name);
		}
		// sprinting in through the same door, 8 pictures
		for (const int32 Fps : { 60, 25 })
		{
			const FString Name = FString::Printf(TEXT("sprintdoor%d"), Fps);
			Add(2.f, [this, Ground, Yaw, Fps]()
			{
				FrameRate(float(Fps));
				Stand(Ground - In * 520.f, Yaw);
			});
			Add(0.35f, [this]() { Key(EKeys::LeftShift, true); }, FString(), Walk(1.f), Name);
			for (int32 Part = 0; Part < 8; ++Part)
			{
				Add(0.08f, nullptr, Fps == 60 ? FString::Printf(TEXT("sprintdoor_%d"), Part) : FString(), Walk(1.f), Name);
			}
			Add(1.f, [this]() { Key(EKeys::LeftShift, false); }, FString(), nullptr, Name);
		}
		Add(0.1f, [this]() { FrameRate(60.f); });
		// inside: back toward the door, and turning round
		Still(TEXT("05b_indoors_real"), Ground + In * 190.f, Yaw + 180.f);
		Add(2.f, [this, Ground, Yaw]() { Stand(Ground + In * 150.f, Yaw + 90.f); }, FString(), [this, Yaw](float T)
		{
			Player()->SetControlRotation(FRotator(-6.f, Yaw + 90.f + 180.f * T, 0.f));
		}, TEXT("turn_indoors"));
	}
	Still(TEXT("02b_wall_back"), G + FVector(250, -645, 0), 90.f);
	Still(TEXT("03_corridor"), G + FVector(350, 0, 0), 0.f);
	Add(2.f, [this, G]() { Stand(G + FVector(60, 30, 0), 0.f); }, FString(), Walk(0.6f), TEXT("corridor"));
	Still(TEXT("05_small_room"), G + FVector(1620, 60, 0), 25.f);
	Add(2.5f, [this, G]() { Stand(G + FVector(1150, 0, 0), 0.f); }, FString(), [this](float T) { if (T < 1.4f) { Survivor()->Push(FVector2D(0.f, 0.6f)); } }, TEXT("room_door"));
	Still(TEXT("08_aim_room"), G + FVector(1600, 60, 0), 160.f, -4.f, [this]() { Aim(true); });
	Add(0.5f, [this]() { Aim(false); });
	Add(2.6f, [this, G]() { Stand(G + FVector(60, 700, 0), 0.f, -6.f); }, TEXT("06b_stairs_walk"), Walk(0.5f), TEXT("stairs"));
	Still(TEXT("06_stairs"), G + FVector(380, 700, 130), 0.f, 8.f);
	Add(1.f, [this, G]() { Stand(G + FVector(-40, 1400, 0), 0.f); Survivor()->Crouch(); });
	Add(1.4f, nullptr, FString(), Walk(1.f), TEXT("crouch"));
	Add(1.2f, nullptr, TEXT("07_crouched"));
	Add(0.3f, [this]() { Survivor()->UnCrouch(); });
	Still(TEXT("16_corner"), G + FVector(1000, -900, 0), 0.f);
	Add(0.6f, [this, G]() { Stand(G + FVector(1800, -900, 0), 0.f); Survivor()->Crouch(); });
	Add(1.6f, nullptr, TEXT("17_cover"));
	Add(0.3f, [this]() { Survivor()->UnCrouch(); });
	Still(TEXT("14_edge"), G + FVector(1585, -350, 300), 0.f);
	Still(TEXT("09_first_person"), Home, HomeYaw, -6.f, [this]() { Key(EKeys::T, true); });
	Still(TEXT("09b_first_person_down"), Home, HomeYaw, -55.f, [this]() { Key(EKeys::T, false); });
	Still(TEXT("09c_first_person_aim"), Home, HomeYaw, -4.f, [this]() { Aim(true); });
	// a scoped rifle (the Dragunov, ninth of guns.json) at the eye, then the AK back
	auto Draw = [this](int32 Gun) { if (UNightGunsComponent* Guns = Survivor()->FindComponentByClass<UNightGunsComponent>()) { Guns->SelectGun(Gun); } };
	Add(2.f, [this, Draw]() { Aim(false); Draw(8); });
	Still(TEXT("09d_first_person_scope"), Home, HomeYaw, -2.f, [this]() { Aim(true); });
	Add(2.f, [this, Draw]() { Aim(false); Draw(3); });
	Add(0.5f, [this]() { Key(EKeys::T, true); });
	Add(1.f, [this]() { Key(EKeys::T, false); });
	Still(TEXT("10_focus_off"), Home, HomeYaw);
	Add(0.3f, [this]() { Key(EKeys::G, true); }, TEXT("11_focus_half"));
	Add(1.2f, nullptr, TEXT("11_focus_on"));
	Add(1.2f, [this]() { Key(EKeys::G, false); }, TEXT("12_focus_released"));
}
