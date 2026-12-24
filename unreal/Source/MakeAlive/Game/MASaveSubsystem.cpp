#include "Game/MASaveSubsystem.h"

#include "Async/Async.h"
#include "City/Runtime/MACityGameplay.h"
#include "City/Runtime/MACityLoader.h"
#include "City/Runtime/MACityRuntime.h"
#include "Components/CapsuleComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Game/MAGameState.h"
#include "Game/MASaveFile.h"
#include "Game/MASaveJson.h"
#include "Game/MASaveSurvivor.h"
#include "Game/MASaveWorld.h"
#include "Game/MAWorldKind.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Items/MAInventoryComponent.h"
#include "Kismet/GameplayStatics.h"
#include "MALightingRig.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "NightGunsComponent.h"
#include "Physics/MARagdollComponent.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Companions/MASurvivorAIController.h"
#include "Survivor/Condition/MAPlagueReanimationSubsystem.h"
#include "Survivor/Creation/Dice.h"
#include "UI/Loading/MALoadingScreenSubsystem.h"
#include "Vehicles/MADrivableVehicle.h"

DEFINE_LOG_CATEGORY_STATIC(LogMASave, Log, All);

namespace
{
	constexpr float FirstSaveAfter = 10.f; // a new game is in the list soon, not only after the first interval
	constexpr float DeathSaveAfter = 1.f;  // the pack is on the ground by then
	constexpr float PendingGiveUp = 30.f;

	TAutoConsoleVariable<float> CVarInterval(TEXT("MA.Save.IntervalSeconds"), 180.f, TEXT("P119: seconds between the game's own saves."));

	FAutoConsoleCommandWithWorld SaveCommand(TEXT("MA.Save.Now"), TEXT("P119: writes the game to its slot."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			if (UMASaveSubsystem* Save = UMASaveSubsystem::Get(World); !Save || !Save->SaveNow(TEXT("console"), true))
			{
				UE_LOG(LogMASave, Display, TEXT("SAVE nothing to save here"));
			}
		}));

	FString AsText(const TSharedPtr<FJsonObject>& Data)
	{
		FString Out;
		if (Data)
		{
			FJsonSerializer::Serialize(Data.ToSharedRef(), TJsonWriterFactory<>::Create(&Out));
		}
		return Out;
	}

	AMALightingRig* Rig(const UWorld& World)
	{
		return Cast<AMALightingRig>(UGameplayStatics::GetActorOfClass(&World, AMALightingRig::StaticClass()));
	}

	/** How much higher a standing capsule's middle is than a crouched one's. */
	float CrouchDrop(const ASurvivorCharacter& Survivor)
	{
		const ACharacter* Default = GetDefault<ASurvivorCharacter>();
		return Default->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - Survivor.GetCharacterMovement()->GetCrouchedHalfHeight();
	}
}

UMASaveSubsystem::UMASaveSubsystem() = default;
UMASaveSubsystem::~UMASaveSubsystem() = default;

UMASaveSubsystem* UMASaveSubsystem::Get(const UWorld* World)
{
	const UGameInstance* Instance = World ? World->GetGameInstance() : nullptr;
	return Instance ? Instance->GetSubsystem<UMASaveSubsystem>() : nullptr;
}

void UMASaveSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	MadeHandle = FWorldDelegates::OnPostWorldInitialization.AddUObject(this, &UMASaveSubsystem::HandleWorldMade);
	TearDownHandle = FWorldDelegates::OnWorldBeginTearDown.AddUObject(this, &UMASaveSubsystem::HandleWorldTearDown);
}

void UMASaveSubsystem::Deinitialize()
{
	FWorldDelegates::OnPostWorldInitialization.Remove(MadeHandle);
	FWorldDelegates::OnWorldBeginTearDown.Remove(TearDownHandle);
	LeaveWorld();
	WaitForWrite();
	Super::Deinitialize();
}

TStatId UMASaveSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMASaveSubsystem, STATGROUP_Tickables);
}

UWorld* UMASaveSubsystem::GetTickableGameObjectWorld() const
{
	return GetGameInstance() ? GetGameInstance()->GetWorld() : nullptr;
}

// ---- the menu --------------------------------------------------------------------------------------------------------

void UMASaveSubsystem::BeginNewGame()
{
	LeaveWorld();
	Loading.Reset();
	Slot = NAME_None;
	// a run without a player (the package's checks) would fill the player's list: it saves only into its own -UserDir
	if (FString Own; FApp::IsUnattended() && !FParse::Value(FCommandLine::Get(), TEXT("UserDir="), Own))
	{
		return;
	}
	Slot = FName(*(TEXT("MakeAlive_") + FDateTime::Now().ToString(TEXT("%Y%m%d_%H%M%S"))));
	UE_LOG(LogMASave, Display, TEXT("SAVE new game in slot %s"), *Slot.ToString());
}

bool UMASaveSubsystem::BeginLoad(FName FromSlot)
{
	WaitForWrite();
	bool bBackup = false;
	const MASaveFile::FRead Read = MASaveFile::Read(FromSlot, &bBackup);
	USurvivorGroup* Kept = GetGameInstance()->GetSubsystem<USurvivorGroup>();
	const TSharedPtr<FJsonObject>* Meta = nullptr;
	const int32 Seed = Read.State == MASaveFile::EState::Good && Read.Data->TryGetObjectField(TEXT("meta"), Meta)
		? static_cast<int32>(MASaveJson::Number(**Meta, TEXT("seed"))) : 0;
	if (!Kept || Seed <= 0)
	{
		UE_LOG(LogMASave, Warning, TEXT("LOAD %s refused (state %d)"), *FromSlot.ToString(), static_cast<int32>(Read.State));
		return false;
	}
	LeaveWorld();
	Loading = Read.Data;
	Slot = FromSlot;
	Kept->Chosen.Reset();
	Kept->CitySeed = Seed;
	Kept->bHasPreviewLayout = false;
	Kept->PreviewLayout = FMACityLayout();
	UE_LOG(LogMASave, Display, TEXT("LOAD slot %s, city seed %d%s"), *Slot.ToString(), Seed, bBackup ? TEXT(" (the backup: the last save is damaged)") : TEXT(""));
	return true;
}

// ---- the city --------------------------------------------------------------------------------------------------------

void UMASaveSubsystem::HandleWorldMade(UWorld* World, const UWorld::InitializationValues)
{
	if (!World || World->GetGameInstance() != GetGameInstance() || Slot.IsNone()
		|| MAWorld::KindOf(World) != EMAWorldKind::City || MACityLoader::IsWorldOnly() || World->GetNetMode() == NM_Client)
	{
		return;
	}
	City = World;
	World_ = MakeShared<FMASaveWorld>();
	const TSharedPtr<FJsonObject>* Changes = nullptr;
	if (Loading && Loading->TryGetObjectField(TEXT("world"), Changes))
	{
		World_->Read(**Changes);
	}
	SpawnedHandle = World->AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateWeakLambda(this, [this](AActor* Actor)
	{
		if (World_)
		{
			World_->Spawned(Actor);
		}
	}));
}

void UMASaveSubsystem::HandleWorldTearDown(UWorld* World)
{
	if (!World || World != City.Get())
	{
		return;
	}
	SaveNow(TEXT("leaving the city"), true);
	LeaveWorld();
	// back to the menu: the next game names its own slot
	Slot = NAME_None;
	Loading.Reset();
}

void UMASaveSubsystem::LeaveWorld()
{
	if (UWorld* World = City.Get())
	{
		World->RemoveOnActorSpawnedHandler(SpawnedHandle);
	}
	City.Reset();
	World_.Reset();
	bInPlay = bSpawned = bReported = false;
	SinceSave = ReportWait = PendingSeconds = 0.f;
	SaveSoon = -1.f;
	Preferred.Reset();
	Restored.Reset();
	RestoredData.Reset();
	PendingGuns.Reset();
	PendingDrivers.Reset();
	PendingCars.Reset();
	GearDropped.Reset();
}

void UMASaveSubsystem::SpawnSavedCommunity(AMAGameState& GameState)
{
	UWorld* World = GameState.GetWorld();
	if (!World || !Loading || !World_ || World != City.Get())
	{
		return;
	}
	World_->Settle(); // before any car moves: the vehicles' loot spots are known by where they stood

	for (const TSharedPtr<FJsonObject>& Data : MASaveJson::Objects(*Loading, TEXT("survivors")))
	{
		FVector At = FVector::ZeroVector;
		MASaveJson::GetVector(*Data, TEXT("at"), At);
		const FRotator Facing(0.0, MASaveJson::Number(*Data, TEXT("yaw")), 0.0);
		const bool bCrouched = MASaveJson::Flag(*Data, TEXT("crouched"));
		FActorSpawnParameters How;
		How.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		ASurvivorCharacter* Survivor = World->SpawnActor<ASurvivorCharacter>(At, Facing, How);
		if (!Survivor)
		{
			continue;
		}
		if (bCrouched)
		{
			Survivor->SetActorLocation(At + FVector(0.0, 0.0, CrouchDrop(*Survivor)));
			Survivor->Crouch();
		}
		GameState.RegisterSurvivor(Survivor);
		MASaveSurvivor::Apply(*Survivor, *Data);
		Restored.Add(Survivor);
		RestoredData.Add(Data);

		if (const TSharedPtr<FJsonObject>* Fallen = nullptr; Data->TryGetObjectField(TEXT("fallen"), Fallen))
		{
			GameState.RestoreFallen(Survivor, static_cast<EMASurvivorDeathCause>(static_cast<int32>(MASaveJson::Number(**Fallen, TEXT("cause")))),
				MASaveJson::Text(**Fallen, TEXT("text")), MASaveJson::Flag(**Fallen, TEXT("reanimated")));
			if (MASaveJson::Flag(**Fallen, TEXT("geardropped")))
			{
				GearDropped.Add(Survivor->GetProfile().FullName());
				for (const FMAInventoryItem& Item : TArray<FMAInventoryItem>(Survivor->GetInventory()->GetItems()))
				{
					Survivor->GetInventory()->RemoveItem(Item.ItemId, Item.Quantity);
				}
				Survivor->GetAbilitySystemComponent()->SetNumericAttributeBase(UMASurvivorAttributeSet::GetInfectionAttribute(), 0.f);
			}
			if (UMARagdollComponent* Ragdoll = Survivor->GetRagdoll())
			{
				Ragdoll->StartRagdoll(NAME_None, FVector::ZeroVector);
			}
			continue;
		}
		if (MASaveJson::Flag(*Data, TEXT("controlled")))
		{
			Preferred = Survivor;
		}
		// the order with the AI, before its first tick: a guard told to hold must not set off after the leader
		if (AMASurvivorAIController* Brain = World->SpawnActor<AMASurvivorAIController>())
		{
			Brain->Possess(Survivor);
			if (Data->HasField(TEXT("order")))
			{
				FVector Spot = At;
				MASaveJson::GetVector(*Data, TEXT("spot"), Spot);
				Brain->SetOrderAtSpot(static_cast<EMACompanionOrder>(static_cast<int32>(MASaveJson::Number(*Data, TEXT("order")))), Spot);
			}
		}
		const TSharedPtr<FJsonObject>* Guns = nullptr;
		if (Data->TryGetObjectField(TEXT("guns"), Guns))
		{
			PendingGuns.Add(Survivor, *Guns);
		}
	}

	const TSharedPtr<FJsonObject>* Run = nullptr;
	const TSharedPtr<FJsonObject>* Meta = nullptr;
	if (Loading->TryGetObjectField(TEXT("run"), Run) && Loading->TryGetObjectField(TEXT("meta"), Meta))
	{
		GameState.RestoreRun(MASaveJson::Number(**Meta, TEXT("played")), static_cast<int32>(MASaveJson::Number(**Run, TEXT("killed"))),
			static_cast<int32>(MASaveJson::Number(**Run, TEXT("searched"))));
		double Time = 0.0;
		if (AMALightingRig* Lights = Rig(*World); Lights && (*Run)->TryGetNumberField(TEXT("time"), Time))
		{
			Lights->SetTime(static_cast<EMATime>(static_cast<int32>(Time)), 0.f);
		}
		const UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(World);
		const int32 Buildings = static_cast<int32>(MASaveJson::Number(**Run, TEXT("buildings")));
		if (Runtime && Runtime->GetLayout().Buildings.Num() != Buildings)
		{
			UE_LOG(LogMASave, Warning, TEXT("LOAD the city differs from the saved one: %d buildings, %d when saved (%s build)"),
				Runtime->GetLayout().Buildings.Num(), Buildings, *MASaveJson::Text(**Meta, TEXT("build")));
		}
	}

	UMADrivableVehicleSubsystem* Vehicles = World->GetSubsystem<UMADrivableVehicleSubsystem>();
	for (const TSharedPtr<FJsonObject>& Saved : MASaveJson::Objects(*Loading, TEXT("cars")))
	{
		FMAKeptCar Car;
		FVector At = FVector::ZeroVector, Turn = FVector::ZeroVector;
		MASaveJson::GetVector(*Saved, TEXT("home"), Car.Home);
		MASaveJson::GetVector(*Saved, TEXT("at"), At);
		MASaveJson::GetVector(*Saved, TEXT("turn"), Turn);
		Car.At = FTransform(FRotator(Turn.X, Turn.Y, Turn.Z), At);
		Car.FuelLitres = static_cast<float>(MASaveJson::Number(*Saved, TEXT("fuel")));
		Car.bHeadlights = MASaveJson::Flag(*Saved, TEXT("lights"));
		AMADrivableVehicle* Drivable = Vehicles ? Vehicles->RestoreCar(Car) : nullptr;
		if (!Drivable)
		{
			PendingCars.Add(Saved);
			continue;
		}
		for (int32 I = 0; I < Restored.Num(); ++I)
		{
			if (FVector Home; MASaveJson::GetVector(*RestoredData[I], TEXT("car"), Home) && FVector::Dist(Home, Car.Home) < 30.f)
			{
				PendingDrivers.Emplace(Restored[I], Drivable);
			}
		}
	}
	UE_CLOG(PendingCars.Num() > 0, LogMASave, Warning, TEXT("LOAD %d saved cars are not in this city"), PendingCars.Num());
	World_->DropPacks(*World);
	bSpawned = true;
}

void UMASaveSubsystem::TryBegin(UWorld& World)
{
	const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(&World);
	AMAGameState* GameState = World.GetGameState<AMAGameState>();
	APlayerController* Player = World.GetFirstPlayerController();
	if (!Loader || !Loader->IsDone() || Loader->HasFailed() || !GameState || GameState->GetCommunity().IsEmpty()
		|| !Player || !Player->GetPawn() || (Loading && !bSpawned))
	{
		return;
	}
	// behind the loading screen nothing has happened yet: the old save stands until the player is in the game
	if (const UMALoadingScreenSubsystem* Screen = UMALoadingScreenSubsystem::Get(&World); Screen && Screen->IsShowing())
	{
		return;
	}

	for (int32 I = 0; I < Restored.Num(); ++I)
	{
		ASurvivorCharacter* Survivor = Restored[I].Get();
		if (!Survivor || GameState->IsSurvivorDead(Survivor))
		{
			continue;
		}
		const FJsonObject& Data = *RestoredData[I];
		if (Survivor == Player->GetPawn())
		{
			const FRotator View(MASaveJson::Number(Data, TEXT("viewpitch")), MASaveJson::Number(Data, TEXT("viewyaw")), 0.0);
			Player->SetControlRotation(View);
			Player->ClientSetRotation(View, false);
			Survivor->SettleView();
		}
	}

	GameState->SetActiveSaveSlot(Slot);
	GameState->OnSurvivorFallen.AddWeakLambda(this, [this](ASurvivorCharacter* Survivor, EMASurvivorDeathCause Cause)
	{
		HandleFallen(Survivor, static_cast<uint8>(Cause));
	});
	GameState->OnCommunityWiped.AddUObject(this, &UMASaveSubsystem::HandleWiped);
	if (UMAPlagueReanimationSubsystem* Plague = UMAPlagueReanimationSubsystem::Get(&World))
	{
		Plague->OnTurnedDown.AddUObject(this, &UMASaveSubsystem::HandleTurnedDown);
	}
	bInPlay = true;
	SinceSave = 0.f;
	SaveSoon = Loading ? -1.f : FirstSaveAfter;
	UE_LOG(LogMASave, Display, TEXT("SAVE the run is in play (slot %s, %s)"), *Slot.ToString(), Loading ? TEXT("loaded") : TEXT("new game"));
}

void UMASaveSubsystem::FinishPending(UWorld& World)
{
	// the guns come to a survivor when a player first has them
	for (auto It = PendingGuns.CreateIterator(); It; ++It)
	{
		const ASurvivorCharacter* Survivor = It.Key().Get();
		UNightGunsComponent* Guns = Survivor ? MASaveSurvivor::Guns(*Survivor) : nullptr;
		if (!Survivor || (Guns && MASaveSurvivor::ApplyGuns(*Guns, *It.Value())))
		{
			It.RemoveCurrent();
		}
	}
	PendingSeconds += World.GetDeltaSeconds();
	for (int32 I = PendingDrivers.Num() - 1; I >= 0; --I)
	{
		ASurvivorCharacter* Survivor = PendingDrivers[I].Key.Get();
		AMADrivableVehicle* Car = PendingDrivers[I].Value.Get();
		if (Survivor && Car)
		{
			const FVector Door = Car->GetDriverDoorLocation();
			Survivor->SetActorLocation(FVector(Door.X, Door.Y, Survivor->GetActorLocation().Z));
			if (!Car->Enter(Survivor) && PendingSeconds < PendingGiveUp)
			{
				continue; // the car is still settling onto the road
			}
			UE_CLOG(Car->GetDriver() != Survivor, LogMASave, Warning, TEXT("LOAD could not seat %s in their car"), *Survivor->GetName());
		}
		PendingDrivers.RemoveAt(I);
	}
}

void UMASaveSubsystem::ReportRestore(UWorld& World)
{
	const UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(&World);
	const APlayerController* Player = World.GetFirstPlayerController();
	const APawn* Pawn = Player ? Player->GetPawn() : nullptr;
	ReportWait += World.GetDeltaSeconds();
	if (!Gameplay || !Pawn || ReportWait < 3.f || Gameplay->IsStreaming())
	{
		return;
	}
	bReported = true;
	static const auto* Radius = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.City.GameplayRadiusM"));
	const double RadiusCm = Radius ? FMath::Abs(Radius->GetFloat()) * 100.0 : 10000.0;
	int32 Matched = 0, Unmatched = 0, Waiting = 0;
	// a little inside the streaming radius: a building at its edge may still be coming
	World_->Count(Pawn->GetActorLocation(), RadiusCm * 0.8, Matched, Unmatched, Waiting);
	UE_CLOG(Unmatched > 0, LogMASave, Warning, TEXT("LOAD %d saved changes near the player found nothing to change: the city differs"), Unmatched);
	UE_LOG(LogMASave, Display, TEXT("LOAD restored %d doors, windows and containers; %d unmatched near, %d far off (waiting for their buildings)"),
		Matched, Unmatched, Waiting);
}

void UMASaveSubsystem::Tick(float DeltaTime)
{
	UWorld* World = City.Get();
	if (!World || !World_ || World->bIsTearingDown)
	{
		return;
	}
	World_->Settle();
	if (!bInPlay)
	{
		TryBegin(*World);
		return;
	}
	FinishPending(*World);
	if (Loading && !bReported)
	{
		ReportRestore(*World);
	}
	const float Step = FApp::GetDeltaTime();
	SinceSave += Step;
	if (SaveSoon >= 0.f && (SaveSoon -= Step) < 0.f)
	{
		SaveNow(TEXT("soon"), false);
	}
	else if (SinceSave >= CVarInterval.GetValueOnGameThread())
	{
		SaveNow(TEXT("interval"), false);
	}
}

// ---- writing ---------------------------------------------------------------------------------------------------------

bool UMASaveSubsystem::IsGroupDying(const AMAGameState& GameState) const
{
	if (GameState.IsCommunityWiped())
	{
		return true;
	}
	for (const TObjectPtr<ASurvivorCharacter>& Member : GameState.GetCommunity())
	{
		const ASurvivorCharacter* Survivor = Member.Get();
		if (Survivor && !GameState.IsSurvivorDead(Survivor) && Survivor->GetAttributes() && Survivor->GetAttributes()->GetHealth() > 0.f
			&& !(Survivor->GetRagdoll() && Survivor->GetRagdoll()->IsRagdolling()))
		{
			return false;
		}
	}
	return true;
}

TSharedRef<FJsonObject> UMASaveSubsystem::GatherSurvivor(AMAGameState& GameState, ASurvivorCharacter& Survivor)
{
	const TSharedRef<FJsonObject> Out = MakeShared<FJsonObject>();
	MASaveSurvivor::Gather(Survivor, *Out);

	const AMADrivableVehicle* Car = AMADrivableVehicle::FindSeatOf(&Survivor);
	FVector At = Car ? Car->GetDriverDoorLocation() : Survivor.GetActorLocation();
	if (Car)
	{
		At.Z += 100.f; // beside the door, standing
		const UMADrivableVehicleSubsystem* Vehicles = Survivor.GetWorld()->GetSubsystem<UMADrivableVehicleSubsystem>();
		if (FVector Home; Vehicles && Vehicles->HomeOf(Car, Home))
		{
			MASaveJson::SetVector(*Out, TEXT("car"), Home);
		}
	}

	// whoever dies between the game state's scans counts as dead already
	const FMAFallenSurvivor* Fallen = GameState.FindFallen(&Survivor);
	const bool bGone = !Fallen && Survivor.GetAttributes() && Survivor.GetAttributes()->GetHealth() <= 0.f;
	if (Fallen || bGone)
	{
		const TSharedRef<FJsonObject> Death = MakeShared<FJsonObject>();
		Death->SetNumberField(TEXT("cause"), static_cast<int32>(Fallen ? Fallen->Cause : EMASurvivorDeathCause::Killed));
		Death->SetStringField(TEXT("text"), Fallen ? Fallen->CauseText : FString(TEXT("killed")));
		Death->SetBoolField(TEXT("reanimated"), Fallen && Fallen->bReanimated);
		Death->SetBoolField(TEXT("geardropped"), GearDropped.Contains(Survivor.GetProfile().FullName()));
		Out->SetObjectField(TEXT("fallen"), Death);
		At = Fallen ? Fallen->Location : At;
	}
	MASaveJson::SetVector(*Out, TEXT("at"), At);
	Out->SetNumberField(TEXT("yaw"), Survivor.GetActorRotation().Yaw);
	Out->SetBoolField(TEXT("crouched"), Survivor.bIsCrouched);
	if (const APlayerController* Player = Cast<APlayerController>(Survivor.GetController()))
	{
		Out->SetBoolField(TEXT("controlled"), true);
		Out->SetNumberField(TEXT("viewyaw"), Player->GetControlRotation().Yaw);
		Out->SetNumberField(TEXT("viewpitch"), Player->GetControlRotation().Pitch);
	}
	else if (const AMASurvivorAIController* Brain = Cast<AMASurvivorAIController>(Survivor.GetController()))
	{
		Out->SetNumberField(TEXT("order"), static_cast<int32>(Brain->GetOrder()));
		MASaveJson::SetVector(*Out, TEXT("spot"), Brain->GetTargetSpot());
	}

	UNightGunsComponent* Guns = MASaveSurvivor::Guns(Survivor);
	if (const TSharedPtr<FJsonObject>* Waiting = PendingGuns.Find(&Survivor))
	{
		Out->SetObjectField(TEXT("guns"), *Waiting);
	}
	else if (const TSharedPtr<FJsonObject> Held = Guns ? MASaveSurvivor::GatherGuns(*Guns) : nullptr)
	{
		Out->SetObjectField(TEXT("guns"), Held);
	}
	return Out;
}

TSharedPtr<FJsonObject> UMASaveSubsystem::Gather(UWorld& World)
{
	AMAGameState* GameState = World.GetGameState<AMAGameState>();
	const UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(&World);
	const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(&World);
	if (!bInPlay || !World_ || !GameState || !Runtime || !Loader || IsGroupDying(*GameState))
	{
		return nullptr;
	}
	const TSharedRef<FJsonObject> Out = MakeShared<FJsonObject>();

	TArray<TSharedPtr<FJsonObject>> Survivors;
	FString Names;
	for (const TObjectPtr<ASurvivorCharacter>& Member : GameState->GetCommunity())
	{
		if (ASurvivorCharacter* Survivor = Member.Get())
		{
			Survivors.Add(GatherSurvivor(*GameState, *Survivor));
			if (!Survivors.Last()->HasField(TEXT("fallen")) && !Survivor->GetProfile().GivenName.IsEmpty())
			{
				Names += (Names.IsEmpty() ? TEXT("") : TEXT(", ")) + Survivor->GetProfile().GivenName;
			}
		}
	}
	MASaveJson::SetObjects(*Out, TEXT("survivors"), Survivors);

	const TSharedRef<FJsonObject> Meta = MakeShared<FJsonObject>();
	Meta->SetStringField(TEXT("saved"), FDateTime::UtcNow().ToIso8601());
	Meta->SetStringField(TEXT("city"), Runtime->GetLayout().Name);
	Meta->SetNumberField(TEXT("seed"), Loader->GetSeed());
	Meta->SetStringField(TEXT("names"), Names);
	Meta->SetNumberField(TEXT("played"), GameState->GetTimeSurvivedSeconds());
	Meta->SetStringField(TEXT("build"), WITH_EDITOR ? TEXT("editor") : TEXT("packaged"));
	Out->SetObjectField(TEXT("meta"), Meta);

	const TSharedRef<FJsonObject> Run = MakeShared<FJsonObject>();
	if (const AMALightingRig* Lights = Rig(World))
	{
		Run->SetNumberField(TEXT("time"), static_cast<int32>(Lights->GetTime()));
	}
	Run->SetNumberField(TEXT("killed"), GameState->GetZombiesKilled());
	Run->SetNumberField(TEXT("searched"), GameState->GetContainersSearched());
	Run->SetNumberField(TEXT("buildings"), Runtime->GetLayout().Buildings.Num());
	Out->SetObjectField(TEXT("run"), Run);

	const TSharedRef<FJsonObject> Changes = MakeShared<FJsonObject>();
	World_->Write(*Changes);
	Out->SetObjectField(TEXT("world"), Changes);

	TArray<TSharedPtr<FJsonObject>> Cars = PendingCars;
	if (const UMADrivableVehicleSubsystem* Vehicles = World.GetSubsystem<UMADrivableVehicleSubsystem>())
	{
		for (const FMAKeptCar& Car : Vehicles->KeptCars())
		{
			const TSharedRef<FJsonObject> One = MakeShared<FJsonObject>();
			const FRotator Turn = Car.At.Rotator();
			MASaveJson::SetVector(*One, TEXT("home"), Car.Home);
			MASaveJson::SetVector(*One, TEXT("at"), Car.At.GetLocation());
			MASaveJson::SetVector(*One, TEXT("turn"), FVector(Turn.Pitch, Turn.Yaw, Turn.Roll));
			One->SetNumberField(TEXT("fuel"), Car.FuelLitres);
			One->SetBoolField(TEXT("lights"), Car.bHeadlights);
			Cars.Add(One);
		}
	}
	MASaveJson::SetObjects(*Out, TEXT("cars"), Cars);
	return Out;
}

FString UMASaveSubsystem::GameAsText()
{
	UWorld* World = City.Get();
	return World ? AsText(Gather(*World)) : FString();
}

void UMASaveSubsystem::WaitForWrite()
{
	if (Writing.IsValid())
	{
		Writing.Wait();
		Writing = TFuture<bool>();
	}
}

bool UMASaveSubsystem::SaveNow(const TCHAR* Why, bool bWait)
{
	UWorld* World = City.Get();
	if (!World || Slot.IsNone() || !bInPlay)
	{
		return false;
	}
	SinceSave = 0.f;
	SaveSoon = -1.f;
	const double Start = FPlatformTime::Seconds();
	const FString Text = AsText(Gather(*World));
	if (Text.IsEmpty())
	{
		UE_LOG(LogMASave, Display, TEXT("SAVE skipped (%s): the group is dying"), Why);
		return false;
	}
	const double GatherMs = (FPlatformTime::Seconds() - Start) * 1000.0;
	WaitForWrite();
	auto Write = [Text, To = Slot, GatherMs, Reason = FString(Why)]()
	{
		const double Begin = FPlatformTime::Seconds();
		const bool bOk = MASaveFile::Write(To, Text);
		UE_LOG(LogMASave, Display, TEXT("SAVE %s %s (%s): %d characters, %.2f ms on the game thread, %.2f ms to disk"), *To.ToString(),
			bOk ? TEXT("written") : TEXT("FAILED"), *Reason, Text.Len(), GatherMs, (FPlatformTime::Seconds() - Begin) * 1000.0);
		return bOk;
	};
	if (bWait)
	{
		return Write();
	}
	Writing = Async(EAsyncExecution::ThreadPool, MoveTemp(Write));
	return true;
}

// ---- deaths ----------------------------------------------------------------------------------------------------------

void UMASaveSubsystem::HandleFallen(ASurvivorCharacter*, uint8)
{
	SaveSoon = DeathSaveAfter; // the dead stay dead: quitting and loading does not bring them back
}

void UMASaveSubsystem::HandleWiped()
{
	WaitForWrite();
	const bool bDeleted = MASaveFile::Delete(Slot);
	UE_LOG(LogMASave, Display, TEXT("SAVE the group is dead: slot %s %s"), *Slot.ToString(), bDeleted ? TEXT("deleted") : TEXT("had no file"));
	bInPlay = false;
	World_.Reset();
	Slot = NAME_None;
}

void UMASaveSubsystem::HandleTurnedDown(AMAZombieCharacter*, const FMAPlagueTurnedInfo& Info)
{
	GearDropped.Add(Info.Profile.FullName());
}
