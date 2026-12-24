#include "Dev/MAVerify.h"

#include "Camera/CameraActor.h"
#include "EngineUtils.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UnrealClient.h"

#include "Survivor/Character/MASurvivorCharacter.h"
#include "Game/Modes.h"
#include "City/Generate/MACityLayout.h"
#include "City/Runtime/MACityGameplay.h"
#include "City/Runtime/MACityLoader.h"
#include "City/Runtime/MACityRuntime.h"
#include "UI/Loading/MALoadingScreenSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogVerify, Log, All);

namespace
{
	using FWriter = TSharedRef<TJsonWriter<>>;

	// P360: the camera moved by the frame, so two runs of a pan see the same poses (popping in of what was hidden).
	float PanDegrees = 0.f, PanCm = 0.f;
	int32 PanFrames = 0, PanFrame = 0;
	FAutoConsoleCommand PanCommand(TEXT("MA.Verify.Pan"),
		TEXT("MA.Verify.Pan <degrees a frame> <cm sideways a frame> <frames>: moves the verify camera, then puts it back."),
		FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args)
		{
			if (Args.Num() == 3)
			{
				PanDegrees = FCString::Atof(*Args[0]);
				PanCm = FCString::Atof(*Args[1]);
				PanFrames = FCString::Atoi(*Args[2]);
				PanFrame = 0;
			}
		}));

	void Point(const FWriter& W, const TCHAR* Key, const FVector& P)
	{
		W->WriteArrayStart(Key);
		W->WriteValue(P.X);
		W->WriteValue(P.Y);
		W->WriteValue(P.Z);
		W->WriteArrayEnd();
	}

	void Point(const FWriter& W, const TCHAR* Key, const FVector2D& P)
	{
		W->WriteArrayStart(Key);
		W->WriteValue(P.X);
		W->WriteValue(P.Y);
		W->WriteArrayEnd();
	}

	void Polygon(const FWriter& W, const TCHAR* Key, const TArray<FVector2D>& Poly)
	{
		W->WriteArrayStart(Key);
		for (const FVector2D& P : Poly)
		{
			W->WriteArrayStart();
			W->WriteValue(P.X);
			W->WriteValue(P.Y);
			W->WriteArrayEnd();
		}
		W->WriteArrayEnd();
	}

	bool Numbers(const TSharedPtr<FJsonObject>& Object, const TCHAR* Key, int32 Count, double* Out)
	{
		const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
		if (!Object->TryGetArrayField(Key, Values) || Values->Num() < Count)
		{
			return false;
		}
		for (int32 I = 0; I < Count; ++I)
		{
			Out[I] = (*Values)[I]->AsNumber();
		}
		return true;
	}
}

bool UMAVerifySubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
#if UE_BUILD_SHIPPING
	return false;
#else
	const UWorld* World = Cast<UWorld>(Outer);
	FString Dir;
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE)
		&& FParse::Value(FCommandLine::Get(), TEXT("MAVerify="), Dir) && Super::ShouldCreateSubsystem(Outer);
#endif
}

void UMAVerifySubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FString Dir;
	FParse::Value(FCommandLine::Get(), TEXT("MAVerify="), Dir);
	OutDir = FPaths::ConvertRelativePathToFull(Dir.TrimQuotes());
	IFileManager::Get().MakeDirectory(*OutDir, true);
	bMenu = GetWorld()->GetMapName().Contains(TEXT("Menu"));
	Since = FPlatformTime::Seconds();
}

TStatId UMAVerifySubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAVerifySubsystem, STATGROUP_Tickables);
}

void UMAVerifySubsystem::Shot(const FString& Name, bool bUI) const
{
	const FString File = OutDir / (Name + TEXT(".png"));
	FScreenshotRequest::RequestScreenshot(File, bUI, false);
	UE_LOG(LogVerify, Display, TEXT("VERIFY shot %s"), *File);
}

void UMAVerifySubsystem::Finish(const TCHAR* Why)
{
	UE_LOG(LogVerify, Display, TEXT("VERIFY end: %s"), Why);
	bFinished = true;
	FPlatformMisc::RequestExit(false);
}

void UMAVerifySubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const double Waited = FPlatformTime::Seconds() - Since;
	if (bMenu)
	{
		TickMenu(Waited);
	}
	else
	{
		TickCity(Waited);
	}
	if (Camera && PanFrames > 0)
	{
		if (PanFrame == 0)
		{
			PanFrom = Camera->GetActorTransform();
		}
		const bool bOver = ++PanFrame > PanFrames;
		FRotator Turn = PanFrom.Rotator();
		Turn.Yaw += bOver ? 0.f : PanDegrees * PanFrame;
		const FVector Side = PanFrom.GetRotation().GetRightVector() * (bOver ? 0.f : PanCm * PanFrame);
		Camera->SetActorLocationAndRotation(PanFrom.GetLocation() + Side, Turn);
		PanFrames = bOver ? 0 : PanFrames;
	}
}

void UMAVerifySubsystem::TickMenu(double Waited)
{
	AMenuMode* Menu = GetWorld()->GetAuthGameMode<AMenuMode>();
	if (!Menu)
	{
		if (Waited > 60.0)
		{
			Finish(TEXT("FAILED, the Menu map has no menu game mode"));
		}
		return;
	}
	if (bGarments)
	{
		TickGarments(*Menu, Waited);
		return;
	}
	// The waits let the three survivors' meshes and textures stream in before each picture.
	switch (Phase)
	{
	case 0:
		if (Waited > 3.0)
		{
			Menu->ShowDice(); // New Game
			Next();
		}
		break;
	case 1:
		if (Waited > 4.0)
		{
			int32 Seed = 0;
			Menu->Roll(FParse::Value(FCommandLine::Get(), TEXT("MAVerifyGroup="), Seed) ? Seed : FMath::RandRange(1, 999999));
			Next();
		}
		break;
	case 2:
		// P258: and until the Mutable wardrobes have built (the map roll builds its city meanwhile, and Mutable shares the CPU with it).
		if (WardrobesSettled(Waited))
		{
			Shot(TEXT("1_group"), true);
			Next();
			bGarments = ReadGarmentRounds();
		}
		break;
	case 3:
		if (Waited > 2.0)
		{
			int32 Seed = 0;
			Menu->RollMap(FParse::Value(FCommandLine::Get(), TEXT("MAVerifyCity="), Seed) ? Seed : FMath::RandRange(1, 999999));
			Next();
		}
		break;
	case 4:
		if (Waited > 2.0)
		{
			Shot(TEXT("2_map"), true);
			Next();
		}
		break;
	default:
		if (Waited > 2.0)
		{
			bFinished = true; // the city's own subsystem carries on
			Menu->Start();
		}
		break;
	}
}

void UMAVerifySubsystem::TickCity(double Waited)
{
	UWorld* World = GetWorld();
	const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(World);
	UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(World);
	APlayerController* Player = World->GetFirstPlayerController();

	// Under the loading screen the world is not drawn: a view taken then is black.
	const UMALoadingScreenSubsystem* Loading = UMALoadingScreenSubsystem::Get(GetWorld());
	const bool bScreenUp = Loading && Loading->IsShowing();
	switch (Phase)
	{
	case 0: // the city and a survivor in it
		// The world routine has a fly camera instead of a survivor.
		if (Loader && Gameplay && Loader->IsDone() && Player
			&& (MACityLoader::IsWorldOnly() ? Player->GetPawn() != nullptr : Cast<ASurvivorCharacter>(Player->GetPawn()) != nullptr))
		{
			UE_LOG(LogVerify, Display, TEXT("VERIFY control after %.1f s, seed %d"), Waited, Loader->GetSeed());
			Next();
		}
		else if (Waited > 600.0)
		{
			Finish(TEXT("FAILED, no survivor in a city after 10 minutes"));
		}
		break;
	case 1: // doors, windows and furniture streamed in, then the layout for whoever picks the views
		if ((!Gameplay->IsStreaming() && !bScreenUp && Waited > 5.0) || Waited > 360.0)
		{
			UE_LOG(LogVerify, Display, TEXT("VERIFY streaming %s after %.0f s (%d buildings left)"),
				Gameplay->IsStreaming() ? TEXT("STILL ON") : TEXT("done"), Waited, Gameplay->StreamPending());
			if (!WriteLayout())
			{
				Finish(TEXT("FAILED, could not write layout.json"));
				break;
			}
			UE_LOG(LogVerify, Display, TEXT("VERIFY ready: waiting for %s"), *(OutDir / TEXT("views.json")));
			Next();
		}
		break;
	case 2:
		if (ReadViews())
		{
			Next();
		}
		else if (Waited > 900.0)
		{
			Finish(TEXT("FAILED, no views.json in 15 minutes"));
		}
		else if (FPlatformTime::Seconds() - LastNote > 30.0)
		{
			LastNote = FPlatformTime::Seconds();
			UE_LOG(LogVerify, Display, TEXT("VERIFY waiting for views.json"));
		}
		break;
	default:
		if (!Views.IsValidIndex(ViewIndex))
		{
			if (Waited > 2.0)
			{
				Finish(TEXT("done"));
			}
			break;
		}
		if (bAimed && WalkerSubject.IsValid() && Camera)
		{
			Camera->SetActorRotation((WalkerSubject->GetActorLocation() - Camera->GetActorLocation()).Rotation());
		}
		if (!bAimed)
		{
			Aim(Views[ViewIndex]);
			bAimed = true;
			Since = FPlatformTime::Seconds();
		}
		else if (!bShot && Waited > 6.0) // exposure, textures and temporal AA settle
		{
			if (Views[ViewIndex].bWalkers)
			{
				// P324: which mesh LOD each zombie actor draws in this picture.
				int32 PerLod[4] = {};
				for (TActorIterator<AMAZombieCharacter> It(GetWorld()); It; ++It)
				{
					if (It->IsActivated() && !It->IsHidden())
					{
						++PerLod[FMath::Clamp(It->GetMesh()->GetPredictedLODLevel(), 0, 3)];
					}
				}
				const AMAZombieCharacter* Subject = Cast<AMAZombieCharacter>(WalkerSubject.Get());
				UE_LOG(LogVerify, Display, TEXT("VERIFY lods %s: subject LOD%d at %.1f m; actors at LOD0 %d, LOD1 %d, LOD2 %d, LOD3 %d"),
					*Views[ViewIndex].Name, Subject ? Subject->GetMesh()->GetPredictedLODLevel() : -1,
					Subject && Camera ? FVector::Dist(Subject->GetActorLocation(), Camera->GetActorLocation()) / 100.0 : -1.0,
					PerLod[0], PerLod[1], PerLod[2], PerLod[3]);
			}
			Shot(FString::Printf(TEXT("%d_%s"), ViewIndex + 3, *Views[ViewIndex].Name), false);
			bShot = true;
			Since = FPlatformTime::Seconds();
		}
		else if (bShot && Waited > 1.5)
		{
			bAimed = bShot = false;
			++ViewIndex;
			Since = FPlatformTime::Seconds();
		}
		break;
	}
}

void UMAVerifySubsystem::Aim(const FView& View)
{
	UWorld* World = GetWorld();
	APlayerController* Player = World->GetFirstPlayerController();
	if (!Player)
	{
		return;
	}
	FVector CamCm = View.Cam * 100.0;
	FVector LookCm = View.Look * 100.0;
	WalkerSubject.Reset();
	if (View.bWalkers)
	{
		// Choose a real moving subject with a clear view. Never move or direct the crowd.
		TArray<AMAZombieCharacter*> Active;
		for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
		{
			if (It->IsActivated() && !It->IsHidden() && !It->IsDead() && It->GetMesh()->GetSingleNodeInstance())
			{
				Active.Add(*It);
			}
		}
		double Best = -1.e9;
		for (AMAZombieCharacter* Z : Active)
		{
			const FVector Centre = Z->GetActorLocation();
			const FVector Forward = Z->GetActorForwardVector();
			FCollisionQueryParams Params(SCENE_QUERY_STAT(WalkerView), false, Z);
			for (int32 I = 0; I < 12; ++I)
			{
				const FVector Offset = View.Cam.RotateAngleAxis(Forward.Rotation().Yaw + 30.f * I, FVector::UpVector) * 100.;
				const FVector Candidate = Centre + Offset;
				if (World->LineTraceTestByChannel(Centre, Candidate, ECC_Visibility, Params)) { continue; }
				double Score = 2. * FVector::DotProduct(Offset.GetSafeNormal2D(), Forward);
				Score += Z->GetVelocity().Size2D() > 14. ? 2. : 0.;
				for (AMAZombieCharacter* Other : Active)
				{
					if (Other == Z) { continue; }
					const FVector Delta = Other->GetActorLocation() - Candidate;
					if (Delta.Size() < 170.) { Score -= 8.; }
					if (FVector::DotProduct(Delta.GetSafeNormal(), -Offset.GetSafeNormal()) > .86
						&& !World->LineTraceTestByChannel(Candidate, Other->GetActorLocation(), ECC_WorldStatic, Params))
					{
						Score += 1.;
					}
				}
				if (Score > Best)
				{
					Best = Score;
					CamCm = Candidate;
					LookCm = Centre;
					WalkerSubject = Z;
				}
			}
		}
		UE_LOG(LogVerify, Display, TEXT("VERIFY walkers %d active, subject %s"), Active.Num(), *GetNameSafe(WalkerSubject.Get()));
	}
	if (!Camera)
	{
		Camera = World->SpawnActor<ACameraActor>();
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
	}
	Camera->SetActorLocationAndRotation(CamCm, (LookCm - CamCm).Rotation());
	Camera->GetCameraComponent()->SetFieldOfView(View.Fov);
	if (ASurvivorCharacter* Pawn = Cast<ASurvivorCharacter>(Player->GetPawn()); Pawn && View.bStand)
	{
		const FVector Above(View.Stand.X * 100.0, View.Stand.Y * 100.0, View.StandUp > 1.0 ? View.StandUp * 100.0 + 150.0 : 300.0);
		FHitResult Hit;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(MAVerify), false, Pawn);
		const bool bHit = World->LineTraceSingleByChannel(Hit, Above, Above - FVector(0, 0, 600), ECC_Visibility, Query);
		const FVector Feet(Above.X, Above.Y, bHit ? Hit.Location.Z : 0.0);
		UE_LOG(LogVerify, Display, TEXT("VERIFY stand %s: floor at %.2f m, on %s"), *View.Name, Feet.Z / 100.0, *GetNameSafe(Hit.GetComponent()));
		const float Half = Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		const FRotator Facing(0.0, (CamCm - Feet).Rotation().Yaw, 0.0);
		Pawn->SetActorLocationAndRotation(Feet + FVector(0, 0, Half + 4.f), Facing, false, nullptr, ETeleportType::TeleportPhysics);
		Pawn->GetCharacterMovement()->Velocity = FVector::ZeroVector;
		Player->SetControlRotation(Facing);
	}
	Player->SetViewTarget(Camera);
	TArray<FString> Commands;
	View.Cmd.ParseIntoArray(Commands, TEXT(";"));
	for (const FString& Command : Commands)
	{
		Player->ConsoleCommand(Command.TrimStartAndEnd());
	}
	UE_LOG(LogVerify, Display, TEXT("VERIFY view %s: camera (%.1f, %.1f, %.1f) looking at (%.1f, %.1f, %.1f)"), *View.Name,
		View.Cam.X, View.Cam.Y, View.Cam.Z, View.Look.X, View.Look.Y, View.Look.Z);
}

bool UMAVerifySubsystem::ReadViews()
{
	FString Text;
	const FString File = OutDir / TEXT("views.json");
	if (!IFileManager::Get().FileExists(*File) || !FFileHelper::LoadFileToString(Text, *File))
	{
		return false;
	}
	TSharedPtr<FJsonObject> Root;
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid() || !Root->TryGetArrayField(TEXT("views"), List))
	{
		return false; // half written: read it again next tick
	}
	for (const TSharedPtr<FJsonValue>& Value : *List)
	{
		const TSharedPtr<FJsonObject> Object = Value->AsObject();
		FView View;
		double Cam[3], Look[3], Stand[2];
		if (!Object.IsValid() || !Numbers(Object, TEXT("cam"), 3, Cam) || !Numbers(Object, TEXT("look"), 3, Look))
		{
			UE_LOG(LogVerify, Warning, TEXT("VERIFY a view without cam [x,z,height] and look [x,z,height] is skipped"));
			continue;
		}
		View.Name = Object->HasField(TEXT("name")) ? Object->GetStringField(TEXT("name")) : TEXT("view");
		View.Cam = FVector(Cam[0], Cam[1], Cam[2]);
		View.Look = FVector(Look[0], Look[1], Look[2]);
		if (Numbers(Object, TEXT("stand"), 2, Stand))
		{
			View.Stand = FVector2D(Stand[0], Stand[1]);
			View.bStand = true;
			Object->TryGetNumberField(TEXT("stand_up"), View.StandUp);
		}
		double Fov = 0.0;
		if (Object->TryGetNumberField(TEXT("fov"), Fov))
		{
			View.Fov = static_cast<float>(Fov);
		}
		Object->TryGetBoolField(TEXT("walkers"), View.bWalkers);
		Object->TryGetStringField(TEXT("cmd"), View.Cmd);
		Views.Add(View);
	}
	return Views.Num() > 0;
}

bool UMAVerifySubsystem::WriteLayout() const
{
	const UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(GetWorld());
	if (!Gameplay)
	{
		return false;
	}
	// The same frame as city.json: metres, x east, z south, y up.
	const FMACityLayout& L = Gameplay->GetLayout();
	FString Text;
	const FWriter W = TJsonWriterFactory<>::Create(&Text);
	W->WriteObjectStart();
	W->WriteValue(TEXT("seed"), L.Seed);
	W->WriteValue(TEXT("name"), L.Name);
	Point(W, TEXT("spawn"), L.Spawn.AtM);
	if (const UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(GetWorld()))
	{
		const FVector2D Peak = Runtime->GetTerrain().Peak();
		Point(W, TEXT("peak"), FVector(Peak.X, Runtime->GetTerrain().TopM(), Peak.Y));
	}
	W->WriteArrayStart(TEXT("vehicles"));
	for (const FMACityBarricade& Item : L.Barricades)
	{
		if (Item.Kind != TEXT("vehicle")) { continue; }
		W->WriteObjectStart();
		W->WriteValue(TEXT("model"), Item.Model);
		Point(W, TEXT("at"), Item.AtM);
		Point(W, TEXT("dir"), Item.Dir);
		W->WriteObjectEnd();
	}
	W->WriteArrayEnd();
	W->WriteArrayStart(TEXT("buildings"));
	for (const FMACityBuilding& B : L.Buildings)
	{
		W->WriteObjectStart();
		W->WriteValue(TEXT("id"), B.Id);
		W->WriteValue(TEXT("use"), B.Use);
		W->WriteValue(TEXT("role"), B.Role);
		W->WriteValue(TEXT("mesh"), B.MeshId());
		W->WriteValue(TEXT("height"), B.HeightM);
		W->WriteValue(TEXT("rotation"), B.RotationYDeg);
		Point(W, TEXT("origin"), B.OriginM);
		Polygon(W, TEXT("footprint"), B.Footprint);
		W->WriteArrayStart(TEXT("doors"));
		for (const FMACityDoor& D : B.Doors)
		{
			W->WriteObjectStart();
			Point(W, TEXT("at"), D.AtM);
			Point(W, TEXT("normal"), D.Normal);
			W->WriteValue(TEXT("front"), D.bFront);
			W->WriteObjectEnd();
		}
		W->WriteArrayEnd();
		W->WriteObjectEnd();
	}
	W->WriteArrayEnd();
	W->WriteArrayStart(TEXT("roads"));
	for (const FMACityRoad& R : L.Roads)
	{
		W->WriteObjectStart();
		Point(W, TEXT("a"), R.A);
		Point(W, TEXT("b"), R.B);
		W->WriteValue(TEXT("width"), R.RoadWidthM);
		W->WriteValue(TEXT("main"), R.bMainStreet);
		W->WriteObjectEnd();
	}
	W->WriteArrayEnd();
	W->WriteArrayStart(TEXT("plazas"));
	for (const FMACityPlaza& P : L.Plazas)
	{
		W->WriteObjectStart();
		Polygon(W, TEXT("polygon"), P.Polygon);
		W->WriteObjectEnd();
	}
	W->WriteArrayEnd();
	W->WriteArrayStart(TEXT("farms"));
	for (const FMACityFarm& F : L.Farms)
	{
		W->WriteObjectStart();
		W->WriteValue(TEXT("kind"), F.Kind);
		Polygon(W, TEXT("polygon"), F.Polygon);
		W->WriteObjectEnd();
	}
	W->WriteArrayEnd();
	W->WriteArrayStart(TEXT("rivers"));
	for (const FMACityRiver& R : L.Rivers)
	{
		W->WriteObjectStart();
		Polygon(W, TEXT("points"), R.Points);
		W->WriteObjectEnd();
	}
	W->WriteArrayEnd();
	W->WriteObjectEnd();
	W->Close();
	// Written aside then renamed, so a reader never sees half a file.
	const FString File = OutDir / TEXT("layout.json");
	const FString Temp = File + TEXT(".tmp");
	return FFileHelper::SaveStringToFile(Text, *Temp, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)
		&& IFileManager::Get().Move(*File, *Temp);
}
