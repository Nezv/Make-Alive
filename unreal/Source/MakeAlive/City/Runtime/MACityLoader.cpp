#include "City/Runtime/MACityLoader.h"

#include "Dev/DevSpace.h"
#include "Survivor/Creation/Dice.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Game/Options.h"
#include "Game/MAWorldKind.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Text/STextBlock.h"
#include "City/Generate/MABarricadeGen.h"
#include "City/Generate/MACityGen.h"
#include "City/Runtime/MACityGameplay.h"
#include "City/Runtime/MACityRuntime.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "GameFramework/FloatingPawnMovement.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpectatorPawn.h"

namespace
{
	UMAOptionsSubsystem* OptionsOf(const UWorld* World)
	{
		return World && World->GetGameInstance() ? World->GetGameInstance()->GetSubsystem<UMAOptionsSubsystem>() : nullptr;
	}

	/** -MACitySeed= on the command line; 0 while none. */
	int32 CommandLineCitySeed()
	{
		int32 Seed = 0;
		return FParse::Value(FCommandLine::Get(), TEXT("MACitySeed="), Seed) ? Seed : 0;
	}

	/** The seed this world's build uses when nothing was carried over: cmdline, Dev-page typed, else 2611. */
	int32 ResolveSeed(const UWorld* World)
	{
		if (World && World->GetGameInstance())
		{
			if (const USurvivorGroup* Kept = World->GetGameInstance()->GetSubsystem<USurvivorGroup>(); Kept && Kept->CitySeed > 0)
			{
				return Kept->CitySeed;
			}
		}
		if (const int32 Seed = CommandLineCitySeed(); Seed > 0)
		{
			return Seed;
		}
		if (const int32 Typed = MADevSpace::CitySeedOverride(OptionsOf(World)); Typed > 0)
		{
			return Typed;
		}
		return 2611;
	}

	/**
	 * Generation inputs for this build: cmdline -MACityRules=/-MACityLibrary=, else the staged copy in
	 * Content/Authored/CityGen (world_rules.json, library.json and the library sidecars beside it; the
	 * package stages that folder as UFS), else empty, which is MACityGen's repository defaults.
	 */
	void ResolveDataPaths(FString& OutRules, FString& OutLibrary)
	{
		OutRules.Empty();
		OutLibrary.Empty();
		FParse::Value(FCommandLine::Get(), TEXT("MACityRules="), OutRules);
		FParse::Value(FCommandLine::Get(), TEXT("MACityLibrary="), OutLibrary);
		if (!OutRules.IsEmpty() && !OutLibrary.IsEmpty())
		{
			return;
		}
		const FString Staged = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Authored/CityGen"));
		const FString Rules = FPaths::Combine(Staged, TEXT("world_rules.json"));
		const FString Library = FPaths::Combine(Staged, TEXT("library.json"));
		if (FPaths::FileExists(Rules) && FPaths::FileExists(Library))
		{
			OutRules = Rules;
			OutLibrary = Library;
		}
	}
}

bool MACityLoader::IsWorldOnly()
{
	return FParse::Param(FCommandLine::Get(), TEXT("MAWorld"));
}

bool MACityLoader::AreBuildingsDrawn()
{
	if (int32 Typed = 0; FParse::Value(FCommandLine::Get(), TEXT("MABuildings="), Typed))
	{
		return Typed != 0;
	}
	if (!IsWorldOnly())
	{
		return true;
	}
	bool bDrawn = false;
	return GConfig && GConfig->GetBool(TEXT("MAWorld"), TEXT("bBuildings"), bDrawn, GGameIni) && bDrawn;
}

bool MACityLoader::IsRuntimeCityEnabled()
{
	bool bEnabled = false; // [MACity] bRuntimeCity, default false: the baked Street map stays
	return GConfig && GConfig->GetBool(TEXT("MACity"), TEXT("bRuntimeCity"), bEnabled, GGameIni) ? bEnabled : false;
}

int32 MACityLoader::CitySeedForRoll(const UWorld* World, int32 SurvivorSeed)
{
	if (const int32 Typed = MADevSpace::CitySeedOverride(OptionsOf(World)); Typed > 0)
	{
		return Typed;
	}
	if (const int32 Seed = CommandLineCitySeed(); Seed > 0)
	{
		return Seed;
	}
	return SurvivorSeed > 0 ? SurvivorSeed : Dice::RollCitySeed();
}

bool UMACityLoaderSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE
		|| World->WorldType == EWorldType::Editor) && Super::ShouldCreateSubsystem(Outer);
}

void UMACityLoaderSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	const UWorld* World = GetWorld();
	bWantsRun = MAWorld::KindOf(World) == EMAWorldKind::City;
}

void UMACityLoaderSubsystem::Deinitialize()
{
	DropProgressWidget();
	Super::Deinitialize();
}

TStatId UMACityLoaderSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMACityLoaderSubsystem, STATGROUP_Tickables);
}

void UMACityLoaderSubsystem::StartLoad(int32 WithSeed)
{
	Seed = WithSeed;
	Stage = EStage::Generate;
	bStageAnnounced = false;
	bRunning = true;
	bDone = false;
	bFailed = false;
	bWantsRun = true;
	GenMs = BarricadeMs = RuntimeMs = GameplayMs = 0.0;
	Layout = FMACityLayout();
	ResolveDataPaths(RulesPath, LibraryPath);
	StartSeconds = FPlatformTime::Seconds();
	EnsureProgressWidget();
	SetProgressText(StageLine());
	UE_LOG(LogTemp, Display, TEXT("CITYLOADER loading seed %d (rules %s, library %s)"), Seed,
		*RulesPath, *LibraryPath);
}

void UMACityLoaderSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!bRunning)
	{
		if (bWantsRun && !bDone)
		{
			StartLoad(ResolveSeed(GetWorld()));
		}
		return;
	}
	if (!bStageAnnounced)
	{
		// The line goes up one tick, the stage runs the next: a frame renders in between.
		SetProgressText(StageLine());
		bStageAnnounced = true;
		return;
	}
	bStageAnnounced = false;
	switch (Stage)
	{
	case EStage::Generate: RunGenerate(); break;
	case EStage::Barricades: RunBarricades(); break;
	case EStage::Runtime: RunRuntime(); break;
	case EStage::Gameplay: RunGameplay(); break;
	default: break;
	}
}

FString UMACityLoaderSubsystem::StageLine() const
{
	const double Elapsed = FPlatformTime::Seconds() - StartSeconds;
	const TCHAR* What = TEXT("Building the city");
	switch (Stage)
	{
	case EStage::Generate: What = TEXT("Generating the city"); break;
	case EStage::Barricades: What = TEXT("Placing the barricades"); break;
	case EStage::Runtime: What = TEXT("Building roads and buildings"); break;
	case EStage::Gameplay: What = TEXT("Doors, windows, furniture and loot"); break;
	case EStage::Done: What = TEXT("Done"); break;
	case EStage::Failed: What = TEXT("Failed"); break;
	}
	return FString::Printf(TEXT("%s (seed %d)  %.1f s"), What, Seed, Elapsed);
}

void UMACityLoaderSubsystem::RunGenerate()
{
	const double Start = FPlatformTime::Seconds();
	FString Error;
	USurvivorGroup* Kept = GetWorld() && GetWorld()->GetGameInstance() ? GetWorld()->GetGameInstance()->GetSubsystem<USurvivorGroup>() : nullptr;
	if (Kept && Kept->bHasPreviewLayout && Kept->PreviewLayoutSeed == Seed)
	{
		Layout = MoveTemp(Kept->PreviewLayout);
		Kept->PreviewLayout = FMACityLayout();
		Kept->bHasPreviewLayout = false;
		UE_LOG(LogTemp, Display, TEXT("CITYLOADER reused previewed layout seed=%d (1:1 parity)"), Seed);
	}
	else if (!MACityGen::Generate(Seed, RulesPath, LibraryPath, Layout, Error))
	{
		Fail(Error);
		return;
	}
	GenMs =(FPlatformTime::Seconds() - Start) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYLOADER stage Generate: seed=%d name=%s buildings=%d roads=%d %.1f ms"),
		Seed, *Layout.Name, Layout.Buildings.Num(), Layout.Roads.Num(), GenMs);
	Stage = EStage::Barricades;
}

void UMACityLoaderSubsystem::RunBarricades()
{
	const double Start = FPlatformTime::Seconds();
	FMABarricadesData Data;
	FString Error;
	if (!MABarricadeGen::Build(Layout, LibraryPath, Data, Error))
	{
		Fail(Error);
		return;
	}
	BarricadeMs = (FPlatformTime::Seconds() - Start) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYLOADER stage Barricades: items=%d clusters=%d %.1f ms"),
		Layout.Barricades.Num(), Data.Clusters.Num(), BarricadeMs);
	Stage = EStage::Runtime;
}

void UMACityLoaderSubsystem::RunRuntime()
{
	UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(GetWorld());
	if (!Runtime)
	{
		Fail(TEXT("no runtime-city subsystem in this world"));
		return;
	}
	if (!Runtime->SpawnFromLayout(Layout))
	{
		Fail(TEXT("the runtime spawner refused the layout"));
		return;
	}
	RuntimeMs = Runtime->GetStats().TotalMs;
	UE_LOG(LogTemp, Display, TEXT("CITYLOADER stage Runtime: buildings=%d roads=%d trees=%d lamps=%d %.1f ms"),
		Runtime->GetStats().Buildings, Runtime->GetStats().Roads, Runtime->GetStats().Trees,
		Runtime->GetStats().Lamps, RuntimeMs);
	Stage = EStage::Gameplay;
}

void UMACityLoaderSubsystem::RunGameplay()
{
	UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(GetWorld());
	if (!Gameplay || !Gameplay->SpawnGameplayForRuntimeCity())
	{
		Fail(TEXT("the gameplay stage found no spawned runtime city"));
		return;
	}
	GameplayMs = Gameplay->GetStats().TotalMs;
	UE_LOG(LogTemp, Display, TEXT("CITYLOADER stage Gameplay: door_leaves=%d windows=%d furniture=%d vehicles=%d %.1f ms"),
		Gameplay->GetStats().DoorLeaves, Gameplay->GetStats().Windows, Gameplay->GetStats().FurniturePlaced,
		Gameplay->GetStats().Vehicles, GameplayMs);
	Finish();
}

void UMACityLoaderSubsystem::Finish()
{
	Stage = EStage::Done;
	bRunning = false;
	bDone = true;
	const double TotalMs = (FPlatformTime::Seconds() - StartSeconds) * 1000.0;
	UE_LOG(LogTemp, Display,
		TEXT("CITYLOADER OK seed=%d name=%s gen=%.1f ms barricades=%.1f ms runtime=%.1f ms gameplay=%.1f ms total=%.1f ms"),
		Seed, *Layout.Name, GenMs, BarricadeMs, RuntimeMs, GameplayMs, TotalMs);
	DropProgressWidget();
}

void UMACityLoaderSubsystem::Fail(const FString& Error)
{
	Stage = EStage::Failed;
	bRunning = false;
	bDone = true;
	bFailed = true;
	UE_LOG(LogTemp, Error, TEXT("CITYLOADER FAIL seed=%d: %s (the survivors spawn in the empty map)"), Seed, *Error);
	DropProgressWidget();
}

void UMACityLoaderSubsystem::EnsureProgressWidget()
{
	if (ProgressWidget || !GEngine || !GEngine->GameViewport)
	{
		return;
	}
	const UWorld* World = GetWorld();
	if (!World || !World->IsGameWorld())
	{
		return;
	}
	ProgressWidget = SNew(SBorder)
		.BorderImage(FCoreStyle::Get().GetBrush(TEXT("WhiteBrush")))
		.BorderBackgroundColor(FLinearColor::Black)
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Center)
		.Visibility(EVisibility::HitTestInvisible)
		[
			SAssignNew(ProgressText, STextBlock)
			.Text(FText::FromString(TEXT("Building the city...")))
			.Font(FCoreStyle::GetDefaultFontStyle(TEXT("Bold"), 22))
			.ColorAndOpacity(FLinearColor::White)
			.Justification(ETextJustify::Center)
		];
	// Above the street mode's black gate (z 100), so the line reads while the city builds.
	GEngine->GameViewport->AddViewportWidgetContent(ProgressWidget.ToSharedRef(), 200);
}

void UMACityLoaderSubsystem::SetProgressText(const FString& Text)
{
	if (ProgressText)
	{
		ProgressText->SetText(FText::FromString(Text));
	}
}

void UMACityLoaderSubsystem::DropProgressWidget()
{
	if (ProgressWidget && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(ProgressWidget.ToSharedRef());
	}
	ProgressWidget.Reset();
	ProgressText.Reset();
}

namespace
{
	FAutoConsoleCommandWithWorldAndArgs CityLoadCommand(TEXT("MA.City.Load"),
		TEXT("P292: MA.City.Load <seed>: build the runtime city in this world behind the progress screen."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(World))
			{
				const int32 Seed = Args.Num() > 0 ? FCString::Atoi(*Args[0]) : 0;
				Loader->StartLoad(Seed > 0 ? Seed : ResolveSeed(World));
			}
		}));
}

AMACityRuntimeMode::AMACityRuntimeMode()
{
	PrimaryActorTick.bCanEverTick = true;
}

void AMACityRuntimeMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	Super::InitGame(MapName, Options, ErrorMessage);
	if (MACityLoader::IsWorldOnly())
	{
		PlayerControllerClass = APlayerController::StaticClass(); // no survivor HUD or keys
	}
}

void AMACityRuntimeMode::BeginPlay()
{
	// Not the street's BeginPlay yet: no survivors until the city (and its PlayerStart) exist.
}

void AMACityRuntimeMode::PostLogin(APlayerController* NewPlayer)
{
	if (!bStreetBegun || MACityLoader::IsWorldOnly())
	{
		return; // deferred: the street's BeginPlay loop assigns every waiting player its survivor
	}
	AStreetMode::PostLogin(NewPlayer);
}

void AMACityRuntimeMode::Tick(float DeltaSeconds)
{
	AStreetMode::Tick(DeltaSeconds);
	if (!bStreetBegun)
	{
		WaitedSeconds += DeltaSeconds;
		BeginStreetIfReady();
	}
	else if (MACityLoader::IsWorldOnly())
	{
		TickWorldView();
	}
}

void AMACityRuntimeMode::BeginWorldView()
{
	AGameModeBase::BeginPlay();
	UWorld* World = GetWorld();
	MAOptions::Begin(World);
	const UMACityRuntimeSubsystem* City = UMACityRuntimeSubsystem::Get(World);
	const FVector At = (City ? City->GetSpawnLocationCm() : FVector::ZeroVector) + FVector(0.0, 0.0, 6000.0);
	const FRotator Facing(-25.0, City ? City->GetSpawnYawDegrees() : 0.0, 0.0);
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* Player = It->Get();
		if (!Player)
		{
			continue;
		}
		if (ASpectatorPawn* Camera = World->SpawnActor<ASpectatorPawn>(At, Facing))
		{
			Player->Possess(Camera);
			Player->SetControlRotation(Facing);
			Player->SetInputMode(FInputModeGameOnly());
			Player->bShowMouseCursor = false;
		}
	}
	UE_LOG(LogTemp, Display, TEXT("WORLD view: WASD and mouse, E up, Q down, Shift fast, Esc quits (buildings %s)"),
		MACityLoader::AreBuildingsDrawn() ? TEXT("on") : TEXT("off"));
}

void AMACityRuntimeMode::TickWorldView()
{
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	const APawn* Camera = Player ? Player->GetPawn() : nullptr;
	if (!Camera)
	{
		return;
	}
	if (UFloatingPawnMovement* Movement = Cast<UFloatingPawnMovement>(Camera->GetMovementComponent()))
	{
		Movement->MaxSpeed = Player->IsInputKeyDown(EKeys::LeftShift) ? 30000.f : 5000.f; // 300 or 50 m/s
		Movement->Acceleration = Movement->MaxSpeed * 4.f;
		Movement->Deceleration = Movement->MaxSpeed * 4.f;
	}
	if (Player->WasInputKeyJustPressed(EKeys::Escape))
	{
		UKismetSystemLibrary::QuitGame(this, nullptr, EQuitPreference::Quit, false);
	}
}

void AMACityRuntimeMode::BeginStreetIfReady()
{
	const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(GetWorld());
	// WaitedSeconds > 600: a build that never finishes must not hold the player on the progress screen.
	if (Loader && Loader->IsBusy() && WaitedSeconds <= 600.f)
	{
		return;
	}
	bStreetBegun = true;
	if (!Loader || !Loader->IsDone() || Loader->HasFailed())
	{
		UE_LOG(LogTemp, Error, TEXT("CITYLOADER city unavailable after %.1f s, returning to menu"), WaitedSeconds);
		UGameplayStatics::OpenLevel(this, TEXT("/Game/Maps/Menu"));
		return;
	}
	if (MACityLoader::IsWorldOnly())
	{
		BeginWorldView();
		return;
	}
	AStreetMode::BeginPlay();
}

UMACityLoadCheckCommandlet::UMACityLoadCheckCommandlet(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	LogToConsole = true;
	UseCommandletResultAsExitCode = true;
}

int32 UMACityLoadCheckCommandlet::Main(const FString& Params)
{
	int32 Seed = 2611;
	FParse::Value(*Params, TEXT("seed="), Seed);

	IConsoleVariable* NavVar = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.City.RuntimeNav"));
	if (NavVar)
	{
		NavVar->Set(TEXT("0"), ECVF_SetByCode); // the transient world has no navigation system, as in MACitySpawnCheck
	}

	FString RulesPath, LibraryPath;
	ResolveDataPaths(RulesPath, LibraryPath);
	const double TotalStart = FPlatformTime::Seconds();

	FMACityLayout Layout;
	FString Error;
	if (!MACityGen::Generate(Seed, RulesPath, LibraryPath, Layout, Error))
	{
		UE_LOG(LogTemp, Error, TEXT("CITYLOADCHECK FAIL generate seed=%d: %s"), Seed, *Error);
		return 1;
	}
	const double GenMs = (FPlatformTime::Seconds() - TotalStart) * 1000.0;

	const double BarricadeStart = FPlatformTime::Seconds();
	FMABarricadesData Data;
	if (!MABarricadeGen::Build(Layout, LibraryPath, Data, Error))
	{
		UE_LOG(LogTemp, Error, TEXT("CITYLOADCHECK FAIL barricades seed=%d: %s"), Seed, *Error);
		return 1;
	}
	const double BarricadeMs = (FPlatformTime::Seconds() - BarricadeStart) * 1000.0;

	int32 Result = 1;
	if (!GEngine)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYLOADCHECK FAIL no engine"));
	}
	else
	{
		FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
		UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MACityLoadCheckWorld"));
		if (!World)
		{
			UE_LOG(LogTemp, Error, TEXT("CITYLOADCHECK FAIL could not create a transient world"));
		}
		else
		{
			WorldContext.SetCurrentWorld(World);
			World->InitializeActorsForPlay(FURL());
			World->BeginPlay();

			UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(World);
			UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(World);
			if (!Runtime || !Gameplay)
			{
				UE_LOG(LogTemp, Error, TEXT("CITYLOADCHECK FAIL no runtime/gameplay subsystem"));
			}
			else if (!Runtime->SpawnFromLayout(Layout))
			{
				UE_LOG(LogTemp, Error, TEXT("CITYLOADCHECK FAIL runtime spawn seed=%d"), Seed);
			}
			else if (!Gameplay->SpawnGameplayForRuntimeCity())
			{
				UE_LOG(LogTemp, Error, TEXT("CITYLOADCHECK FAIL gameplay stage seed=%d"), Seed);
			}
			else
			{
				const double ControlMs = (FPlatformTime::Seconds() - TotalStart) * 1000.0;
				UE_LOG(LogTemp, Display, TEXT("CITYLOADCHECK control-ready seed=%d after %.1f ms (the rest streams over frames)"), Seed, ControlMs);
				Gameplay->StreamAllNow(); // a transient world does not tick: finish the stream here for the totals
				const double TotalMs = (FPlatformTime::Seconds() - TotalStart) * 1000.0;
				UE_LOG(LogTemp, Display,
					TEXT("CITYLOADCHECK OK seed=%d name=%s buildings=%d roads=%d gen=%.1f ms barricades=%.1f ms runtime=%.1f ms gameplay=%.1f ms total=%.1f ms"),
					Seed, *Layout.Name, Layout.Buildings.Num(), Layout.Roads.Num(), GenMs, BarricadeMs,
					Runtime->GetStats().TotalMs, Gameplay->GetStats().TotalMs, TotalMs);
				Result = 0;
			}
			World->DestroyWorld(false);
			GEngine->DestroyWorldContext(World);
		}
	}

	if (NavVar)
	{
		NavVar->Set(TEXT("1"), ECVF_SetByCode);
	}
	return Result;
}
