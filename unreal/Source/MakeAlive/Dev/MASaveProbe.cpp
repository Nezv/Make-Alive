#include "Dev/MASaveProbe.h"

#include "AbilitySystemComponent.h"
#include "City/Interactables/MABreakableWindowActor.h"
#include "City/Interactables/MADoorActor.h"
#include "City/Runtime/MACityGameplay.h"
#include "Components/CapsuleComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "Game/MAGameState.h"
#include "Game/MASaveFile.h"
#include "Game/MASaveJson.h"
#include "Game/MASaveSubsystem.h"
#include "Game/Modes.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Items/Loot.h"
#include "Items/MADroppedPack.h"
#include "Items/MAInventoryComponent.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet/GameplayStatics.h"
#include "MALightingRig.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "NightGunsComponent.h"
#include "Physics/MARagdollComponent.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Companions/MASurvivorAIController.h"
#include "Survivor/Condition/MASurvivorSkillsComponent.h"
#include "Survivor/Condition/MASurvivorStressComponent.h"
#include "UnrealClient.h"
#include "Vehicles/MADrivableVehicle.h"
#include "Vehicles/MAVehicleLoot.h"

DEFINE_LOG_CATEGORY_STATIC(LogMASaveProbe, Log, All);

namespace
{
	UWorld* TheWorld(const UGameInstanceSubsystem& Of)
	{
		return Of.GetGameInstance()->GetWorld();
	}

	APawn* Player(UWorld* World)
	{
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		return PC ? PC->GetPawn() : nullptr;
	}

	template <typename T>
	TArray<T*> Near(UWorld* World, const FVector& From)
	{
		TArray<T*> Out;
		for (TActorIterator<T> It(World); It; ++It)
		{
			Out.Add(*It);
		}
		Out.Sort([From](const T& A, const T& B) { return FVector::DistSquared(A.GetActorLocation(), From) < FVector::DistSquared(B.GetActorLocation(), From); });
		return Out;
	}

	template <typename T>
	T* At(UWorld* World, const FVector& Where)
	{
		const TArray<T*> All = Near<T>(World, Where);
		return All.Num() > 0 && FVector::Dist(All[0]->GetActorLocation(), Where) < 30.f ? All[0] : nullptr;
	}

	/** The survivor's middle standing on whatever is under Where. */
	FVector Standing(UWorld* World, const FVector& Where)
	{
		FHitResult Hit;
		FCollisionQueryParams Query;
		Query.AddIgnoredActor(Player(World));
		if (World->LineTraceSingleByChannel(Hit, Where + FVector(0, 0, 150), Where - FVector(0, 0, 600), ECC_Visibility, Query))
		{
			return Hit.Location + FVector(0, 0, 92);
		}
		return Where;
	}

	void LookFrom(UWorld* World, const FVector& Stand, const FVector& LookAt)
	{
		if (APawn* Pawn = Player(World))
		{
			Pawn->SetActorLocation(Standing(World, Stand), false, nullptr, ETeleportType::TeleportPhysics);
			const FRotator Facing = (LookAt - Pawn->GetActorLocation()).Rotation();
			Pawn->SetActorRotation(FRotator(0, Facing.Yaw, 0));
			World->GetFirstPlayerController()->SetControlRotation(FRotator(-8.f, Facing.Yaw, 0));
		}
	}

	TArray<TSharedPtr<FJsonValue>> Point(const FVector& V)
	{
		return { MakeShared<FJsonValueNumber>(V.X), MakeShared<FJsonValueNumber>(V.Y), MakeShared<FJsonValueNumber>(V.Z) };
	}

	FString Text(const TSharedRef<FJsonObject>& Object)
	{
		FString Out;
		FJsonSerializer::Serialize(Object, TJsonWriterFactory<>::Create(&Out));
		return Out;
	}

	TArray<ASurvivorCharacter*> Community(UWorld* World)
	{
		TArray<ASurvivorCharacter*> Out;
		if (const AMAGameState* GS = World->GetGameState<AMAGameState>())
		{
			for (const TObjectPtr<ASurvivorCharacter>& Member : GS->GetCommunity())
			{
				Out.Add(Member);
			}
		}
		return Out;
	}

	AMALightingRig* Lights(UWorld* World)
	{
		return Cast<AMALightingRig>(UGameplayStatics::GetActorOfClass(World, AMALightingRig::StaticClass()));
	}
}

bool UMASaveProbe::ShouldCreateSubsystem(UObject* Outer) const
{
	FString Ignored;
	return FParse::Value(FCommandLine::Get(), TEXT("MASaveProbe="), Ignored);
}

TStatId UMASaveProbe::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMASaveProbe, STATGROUP_Tickables);
}

void UMASaveProbe::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FParse::Value(FCommandLine::Get(), TEXT("MASaveProbe="), Folder);
	FString Step;
	FParse::Value(FCommandLine::Get(), TEXT("MASaveStep="), Step);
	Spots = MakeShared<FJsonObject>();
	FString Saved;
	if (Step != TEXT("new") && FFileHelper::LoadFileToString(Saved, *(Folder / TEXT("spots.json"))))
	{
		FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Saved), Spots);
	}
	// no zombies: what is compared is the save, and a bite between two looks is not part of it
	if (IConsoleVariable* Cap = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.Zombie.ActiveCap")))
	{
		Cap->Set(0, ECVF_SetByCode);
	}
	if (Step == TEXT("new"))
	{
		PlanNew();
	}
	else
	{
		PlanLoad(Step);
	}
	UE_LOG(LogMASaveProbe, Display, TEXT("SAVEPROBE step %s -> %s"), *Step, *Folder);
}

void UMASaveProbe::Tick(float DeltaTime)
{
	if (!Steps.IsValidIndex(At))
	{
		return;
	}
	Age += FApp::GetDeltaTime();
	if (Steps[At](Age))
	{
		++At;
		Age = 0.f;
	}
}

void UMASaveProbe::Until(const TCHAR* What, TFunction<bool()> Ready, float Limit)
{
	const FString Name = What;
	Steps.Add([this, Name, Ready, Limit](float Seconds)
	{
		if (Ready())
		{
			UE_LOG(LogMASaveProbe, Display, TEXT("SAVEPROBE %s after %.1f s"), *Name, Seconds);
			return true;
		}
		if (Seconds > Limit)
		{
			UE_LOG(LogMASaveProbe, Error, TEXT("SAVEPROBE FAIL gave up waiting for %s"), *Name);
			FPlatformMisc::RequestExit(false);
		}
		return false;
	});
}

void UMASaveProbe::Shot(const TCHAR* Name)
{
	const FString File = Folder / Name + TEXT(".png");
	Do([File]() { FScreenshotRequest::RequestScreenshot(File, true, false); });
	Wait(1.f);
}

void UMASaveProbe::Quit()
{
	// as closing the window does: the save on the way out is the game's own
	Do([this]()
	{
		UE_LOG(LogMASaveProbe, Display, TEXT("SAVEPROBE quit"));
		UKismetSystemLibrary::QuitGame(TheWorld(*this), nullptr, EQuitPreference::Quit, false);
	});
}

void UMASaveProbe::PlanNew()
{
	Until(TEXT("the menu"), [this]() { return TheWorld(*this) && TheWorld(*this)->GetAuthGameMode<AMenuMode>(); });
	Wait(2.f);
	Do([this]() { TheWorld(*this)->GetAuthGameMode<AMenuMode>()->ShowDice(); });
	Wait(1.f);
	Do([this]()
	{
		AMenuMode* Menu = TheWorld(*this)->GetAuthGameMode<AMenuMode>();
		Menu->RollMap(2611);
		Menu->Start();
	});
	Until(TEXT("the run"), [this]() { const UMASaveSubsystem* Save = UMASaveSubsystem::Get(TheWorld(*this)); return Save && Save->IsRunInPlay(); }, 400.f);
	Wait(15.f); // the city streams in round the player
	PlanChanges();
}

void UMASaveProbe::PlanChanges()
{
	// the car first: it takes the player away, the rest is done at home
	Do([this]()
	{
		UWorld* World = TheWorld(*this);
		const FVector Home = Player(World)->GetActorLocation();
		Spots->SetArrayField(TEXT("home"), Point(Home));
		for (AStaticMeshActor* Static : Near<AStaticMeshActor>(World, Home))
		{
			const UStaticMesh* Mesh = Static->GetStaticMeshComponent()->GetStaticMesh();
			if (Static->ActorHasTag(TEXT("MAVehicle")) && Mesh && Mesh->GetName().EndsWith(TEXT("_intact")) && AMADrivableVehicle::HasAssets(FName(*Mesh->GetName().LeftChop(7))))
			{
				Spots->SetArrayField(TEXT("carhome"), Point(Static->GetActorLocation()));
				Player(World)->SetActorLocation(Standing(World, Static->GetActorLocation() + Static->GetActorRightVector() * 450.f), false, nullptr, ETeleportType::TeleportPhysics);
				break;
			}
		}
	});
	Until(TEXT("a drivable car"), [this]() { return Near<AMADrivableVehicle>(TheWorld(*this), Player(TheWorld(*this))->GetActorLocation()).Num() > 0; }, 30.f);
	Wait(3.f);
	Do([this]()
	{
		UWorld* World = TheWorld(*this);
		ASurvivorCharacter* Me = Cast<ASurvivorCharacter>(Player(World));
		AMADrivableVehicle* Car = Near<AMADrivableVehicle>(World, Me->GetActorLocation())[0];
		const FVector Door = Car->GetDriverDoorLocation();
		Me->SetActorLocation(FVector(Door.X, Door.Y, Me->GetActorLocation().Z), false, nullptr, ETeleportType::TeleportPhysics);
		const bool bIn = Car->Enter(Me);
		Car->SetScriptedInputs(true, 0.55f, 0.f, 0.15f, false);
		Spots->SetArrayField(TEXT("carfrom"), Point(Car->GetActorLocation()));
		UE_LOG(LogMASaveProbe, Display, TEXT("SAVEPROBE in the car: %d"), bIn);
	});
	Wait(3.f);
	Do([this]() { for (AMADrivableVehicle* Car : Near<AMADrivableVehicle>(TheWorld(*this), FVector::ZeroVector)) { if (Car->GetDriver()) { Car->SetScriptedInputs(true, 0.f, 0.f, 0.f, true); } } });
	Wait(5.f);
	Do([this]()
	{
		for (AMADrivableVehicle* Car : Near<AMADrivableVehicle>(TheWorld(*this), FVector::ZeroVector))
		{
			if (Car->GetDriver())
			{
				Car->SetScriptedInputs(false, 0.f, 0.f, 0.f, false);
				Car->SetHeadlights(true);
				Spots->SetArrayField(TEXT("car"), Point(Car->GetActorLocation()));
				const bool bOut = Car->Exit();
				UE_LOG(LogMASaveProbe, Display, TEXT("SAVEPROBE out of the car: %d"), bOut);
			}
		}
	});
	Wait(1.f);
	Do([this]()
	{
		UWorld* World = TheWorld(*this);
		FVector Home;
		MASaveJson::GetVector(*Spots, TEXT("home"), Home);
		Player(World)->SetActorLocation(Home, false, nullptr, ETeleportType::TeleportPhysics);
	});
	Wait(3.f);
	Do([this]()
	{
		UWorld* World = TheWorld(*this);
		ASurvivorCharacter* Me = Cast<ASurvivorCharacter>(Player(World));
		const FVector Home = Me->GetActorLocation();

		// ground floor panes with open air in front of them: the pictures are taken from there
		TArray<AMABreakableWindowActor*> Panes = Near<AMABreakableWindowActor>(World, Home);
		Panes.RemoveAll([World](const AMABreakableWindowActor* Pane)
		{
			const FVector From = Pane->GetActorLocation() + Pane->GetActorForwardVector() * 30.f;
			FHitResult Hit;
			return From.Z > 320.f || World->LineTraceSingleByChannel(Hit, From, From + Pane->GetActorForwardVector() * 800.f, ECC_Camera);
		});
		if (Panes.Num() >= 2)
		{
			AMABreakableWindowActor* Pane = Panes[0];
			Pane->Break(Pane->GetActorLocation(), -Pane->GetActorForwardVector(), EMAGlassBreakCause::Script, Me);
			Panes[1]->Break(Panes[1]->GetActorLocation(), -Panes[1]->GetActorForwardVector(), EMAGlassBreakCause::Script, Me);
			Panes[1]->ClearShards();
			Spots->SetArrayField(TEXT("pane"), Point(Pane->GetActorLocation()));
			Spots->SetArrayField(TEXT("pane2"), Point(Panes[1]->GetActorLocation()));
			Spots->SetArrayField(TEXT("stand"), Point(Pane->GetActorLocation() + Pane->GetActorForwardVector() * 380.f));
		}
		const TArray<AMADoorActor*> Doors = Near<AMADoorActor>(World, Home);
		if (Doors.Num() >= 2)
		{
			AMADoorActor* Door = Doors[0];
			const FVector Middle = Door->GetActorLocation() + Door->GetActorForwardVector() * (Door->DoorWidth * 0.5f);
			Me->SetActorLocation(Standing(World, Middle + Door->GetActorRightVector() * 100.f), false, nullptr, ETeleportType::TeleportPhysics);
			const bool bUsed = Door->Interact(Me);
			Doors[1]->BashDoor(40.f, Me);
			Spots->SetArrayField(TEXT("door"), Point(Door->GetActorLocation()));
			Spots->SetArrayField(TEXT("door2"), Point(Doors[1]->GetActorLocation()));
			UE_LOG(LogMASaveProbe, Display, TEXT("SAVEPROBE door used: %d"), bUsed);
		}

		int32 Opened = 0;
		for (ALootContainer* Box : Near<ALootContainer>(World, Home))
		{
			if (Box->IsA<AMAVehicleLootContainer>() || Box->IsLooted() || !Box->bShowItems)
			{
				continue;
			}
			Box->ScavengeSeconds = 0.f;
			if (!Box->TryBeginScavenge(Me))
			{
				continue;
			}
			if (Opened == 0 && Box->ItemsLeft() < 2)
			{
				continue; // one with something to take and something to leave
			}
			if (Opened == 0)
			{
				Box->ExecuteInteraction(*Me, FName(TEXT("Take")), 0);
				Spots->SetArrayField(TEXT("box"), Point(Box->GetActorLocation()));
			}
			else
			{
				Spots->SetArrayField(TEXT("box2"), Point(Box->GetActorLocation()));
			}
			if (++Opened == 2)
			{
				break;
			}
		}
		const TArray<AMAVehicleLootContainer*> Boots = Near<AMAVehicleLootContainer>(World, Home);
		for (AMAVehicleLootContainer* Boot : Boots)
		{
			if (Boot->SearchIntoPack(Me))
			{
				Spots->SetArrayField(TEXT("boot"), Point(Boot->GetActorLocation()));
				break;
			}
		}
		FFileHelper::SaveStringToFile(Text(Spots.ToSharedRef()), *(Folder / TEXT("spots.json")));
	});
	Wait(1.f);
	Do([this]()
	{
		// the survivors: me hurt and laden, one companion infected and told to guard, one dead with a pack
		UWorld* World = TheWorld(*this);
		const TArray<ASurvivorCharacter*> Group = Community(World);
		ASurvivorCharacter* Me = Cast<ASurvivorCharacter>(Player(World));
		int32 Others = 0;
		for (ASurvivorCharacter* One : Group)
		{
			UMASurvivorAttributeSet* Vitals = One->GetAttributes();
			if (One == Me)
			{
				Vitals->ApplyWound(32.f, EMAWoundKind::Fall);
				Vitals->AddFatigue(20.f);
				Me->GetStressComponent()->AddStress(30.f);
				Me->GetSkills()->AddXP(EMASurvivorSkill::Cardio, 140.f);
				Me->GetSkills()->AddXP(EMASurvivorSkill::Wits, 37.f);
				Me->GetInventory()->AddItem(TEXT("Bandage"), FText::FromString(TEXT("Bandage")), 3);
				continue;
			}
			if (++Others == 1)
			{
				Vitals->AddInfection(30.f);
				Vitals->SetBleeding(true);
				One->GetInventory()->AddItem(TEXT("CannedFood"), FText::FromString(TEXT("Canned food")), 5);
				if (AMASurvivorAIController* Brain = Cast<AMASurvivorAIController>(One->GetController()))
				{
					Brain->SetOrder(EMACompanionOrder::HoldAndGuardSpot);
				}
			}
			else
			{
				One->GetInventory()->AddItem(TEXT("Battery"), FText::FromString(TEXT("Battery")), 2);
				One->GetRagdoll()->StartRagdoll(NAME_None, FVector::ZeroVector);
				One->GetAbilitySystemComponent()->SetNumericAttributeBase(UMASurvivorAttributeSet::GetHealthAttribute(), 0.f);
			}
		}
	});
	// the guns: another one in hand, some rounds fired
	Do([this]() { if (UNightGunsComponent* Guns = Player(TheWorld(*this))->FindComponentByClass<UNightGunsComponent>()) { Guns->SelectGun(0); } });
	Wait(2.f);
	for (int32 Round = 0; Round < 3; ++Round)
	{
		Do([this]() { if (UNightGunsComponent* Guns = Player(TheWorld(*this))->FindComponentByClass<UNightGunsComponent>()) { Guns->SetTrigger(true); } });
		Wait(0.15f);
		Do([this]() { if (UNightGunsComponent* Guns = Player(TheWorld(*this))->FindComponentByClass<UNightGunsComponent>()) { Guns->SetTrigger(false); } });
		Wait(0.5f);
	}
	Do([this]()
	{
		UWorld* World = TheWorld(*this);
		FVector Stand, Pane;
		if (MASaveJson::GetVector(*Spots, TEXT("stand"), Stand) && MASaveJson::GetVector(*Spots, TEXT("pane"), Pane))
		{
			LookFrom(World, Stand, Pane);
		}
	});
	Wait(6.f);
	Shot(TEXT("before"));
	Do([this]() { Observe(TEXT("observed_before")); });
	Quit();
}

void UMASaveProbe::PlanLoad(const FString& Step)
{
	Until(TEXT("the menu"), [this]() { return TheWorld(*this) && TheWorld(*this)->GetAuthGameMode<AMenuMode>(); });
	Wait(2.f);
	if (Step == TEXT("load"))
	{
		Do([this]() { TheWorld(*this)->GetAuthGameMode<AMenuMode>()->ShowLoad(); });
		Wait(2.f);
		Shot(TEXT("load_screen"));
		// the broken ones are refused and the menu stays
		Do([this]()
		{
			AMenuMode* Menu = TheWorld(*this)->GetAuthGameMode<AMenuMode>();
			Menu->LoadSlot(FName(TEXT("MakeAlive_damaged")));
			Menu->LoadSlot(FName(TEXT("MakeAlive_older")));
		});
		Wait(1.f);
	}
	Do([this]()
	{
		FString Slot;
		FParse::Value(FCommandLine::Get(), TEXT("MASaveSlot="), Slot);
		TheWorld(*this)->GetAuthGameMode<AMenuMode>()->LoadSlot(FName(*Slot));
	});
	Until(TEXT("the loaded run"), [this]() { const UMASaveSubsystem* Save = UMASaveSubsystem::Get(TheWorld(*this)); return Save && Save->IsRunInPlay(); }, 400.f);
	Wait(2.f);
	if (Step == TEXT("load"))
	{
		Do([this]() { Observe(TEXT("observed_after")); });
		Wait(14.f);
		Do([this]() { Observe(TEXT("observed_settled")); });
		Shot(TEXT("after"));
		// the game's own periodic save, on the worker thread
		Do([]() { IConsoleManager::Get().FindConsoleVariable(TEXT("MA.Save.IntervalSeconds"))->Set(3.f, ECVF_SetByCode); });
		Wait(5.f);
		// and the way out through the main menu
		Do([this]() { UGameplayStatics::OpenLevel(TheWorld(*this), TEXT("/Game/Maps/Menu")); });
		Wait(3.f);
		Until(TEXT("the menu again"), [this]() { return TheWorld(*this) && TheWorld(*this)->GetAuthGameMode<AMenuMode>(); });
		Do([this]() { TheWorld(*this)->GetAuthGameMode<AMenuMode>()->ShowLoad(); });
		Wait(2.f);
		Shot(TEXT("load_screen_after"));
		Quit();
	}
	else if (Step == TEXT("car"))
	{
		// leave the game sitting in the car that was driven
		Do([this]()
		{
			UWorld* World = TheWorld(*this);
			ASurvivorCharacter* Me = Cast<ASurvivorCharacter>(Player(World));
			FVector Left;
			MASaveJson::GetVector(*Spots, TEXT("car"), Left);
			const TArray<AMADrivableVehicle*> Cars = Near<AMADrivableVehicle>(World, Left);
			if (Cars.Num() > 0)
			{
				const FVector Door = Cars[0]->GetDriverDoorLocation();
				Me->SetActorLocation(Standing(World, FVector(Door.X, Door.Y, Left.Z + 100.f)), false, nullptr, ETeleportType::TeleportPhysics);
				const bool bIn = Cars[0]->Enter(Me);
				UE_LOG(LogMASaveProbe, Display, TEXT("SAVEPROBE in the car: %d"), bIn);
			}
		});
		Do([this]()
		{
			// a time of day the game does not start with: the next step must find it
			if (AMALightingRig* Rig = Lights(TheWorld(*this)))
			{
				Rig->SetTime(EMATime::Sunrise, 0.f);
			}
		});
		Wait(3.f);
		Do([this]() { Observe(TEXT("observed_car")); });
		Quit();
	}
	else if (Step == TEXT("car2"))
	{
		Wait(3.f);
		Do([this]() { Observe(TEXT("observed_car2")); });
		Shot(TEXT("in_car"));
		Quit();
	}
	else if (Step == TEXT("wipe"))
	{
		Do([this]()
		{
			for (ASurvivorCharacter* One : Community(TheWorld(*this)))
			{
				if (One->GetAttributes()->GetHealth() > 0.f)
				{
					if (AMADrivableVehicle* Car = AMADrivableVehicle::FindSeatOf(One))
					{
						Car->Exit();
					}
					One->GetRagdoll()->StartRagdoll(NAME_None, FVector::ZeroVector);
					One->GetAbilitySystemComponent()->SetNumericAttributeBase(UMASurvivorAttributeSet::GetHealthAttribute(), 0.f);
				}
			}
		});
		Wait(4.f);
		Quit();
	}
}

void UMASaveProbe::Observe(const TCHAR* Name)
{
	UWorld* World = TheWorld(*this);
	const AMAGameState* GS = World->GetGameState<AMAGameState>();
	const TSharedRef<FJsonObject> Out = MakeShared<FJsonObject>();
	Out->SetNumberField(TEXT("time"), Lights(World) ? static_cast<int32>(Lights(World)->GetTime()) : -1);
	Out->SetNumberField(TEXT("played"), GS->GetTimeSurvivedSeconds());
	Out->SetNumberField(TEXT("searched"), GS->GetContainersSearched());

	for (ASurvivorCharacter* One : Community(World))
	{
		const TSharedRef<FJsonObject> S = MakeShared<FJsonObject>();
		const UMASurvivorAttributeSet* V = One->GetAttributes();
		const AMADrivableVehicle* Car = AMADrivableVehicle::FindSeatOf(One);
		S->SetBoolField(TEXT("dead"), GS->IsSurvivorDead(One));
		S->SetBoolField(TEXT("controlled"), One == Player(World));
		S->SetBoolField(TEXT("in_car"), Car != nullptr);
		S->SetArrayField(TEXT("at"), Point(Car ? Car->GetActorLocation() : One->GetActorLocation()));
		S->SetNumberField(TEXT("yaw"), One->GetActorRotation().Yaw);
		S->SetNumberField(TEXT("health"), V->GetHealth());
		S->SetNumberField(TEXT("max_health"), V->GetMaxHealth());
		S->SetNumberField(TEXT("trauma"), V->GetTrauma());
		S->SetNumberField(TEXT("fatigue"), V->GetFatigue());
		S->SetNumberField(TEXT("stamina"), V->GetStamina());
		S->SetNumberField(TEXT("infection"), V->GetInfection());
		S->SetNumberField(TEXT("bleeding"), V->GetBleeding());
		S->SetNumberField(TEXT("stress"), One->GetStressComponent()->GetStress());
		S->SetStringField(TEXT("skills"), One->GetSkills()->DescribeSkills());
		const FRolledSurvivor& Who = One->GetProfile();
		S->SetStringField(TEXT("looks"), FString::Printf(TEXT("male %d h %.1f skin %d hair %d/%d top %d/%d bottom %d/%d boots %d eyes %d age %d traits %d persona %s"),
			Who.bMale, Who.Height, Who.Skin, Who.Hair, Who.HairColour, Who.Top, Who.TopColour, Who.Bottom, Who.BottomColour, Who.BootColour, Who.Eyes, Who.Age,
			Who.Traits.Num(), *Who.Persona.BasePersonaId.ToString()));
		FString Pack;
		for (const FMAInventoryItem& Item : One->GetInventory()->GetItems())
		{
			Pack += FString::Printf(TEXT("%s x%d; "), *Item.ItemId.ToString(), Item.Quantity);
		}
		S->SetStringField(TEXT("pack"), Pack);
		if (const AMASurvivorAIController* Brain = GS->IsSurvivorDead(One) ? nullptr : Cast<AMASurvivorAIController>(One->GetController()))
		{
			S->SetStringField(TEXT("order"), AMASurvivorAIController::OrderWord(Brain->GetOrder()));
		}
		if (const UNightGunsComponent* Guns = One->FindComponentByClass<UNightGunsComponent>())
		{
			S->SetStringField(TEXT("gun"), FString::Printf(TEXT("%s %d+%d holstered %d"), *Guns->GunName(), Guns->RoundsInGun(), Guns->RoundsInReserve(), Guns->IsHolstered()));
		}
		Out->SetObjectField(Who.FullName(), S);
	}

	FVector Where;
	for (const TCHAR* Key : { TEXT("door"), TEXT("door2") })
	{
		const AMADoorActor* Door = MASaveJson::GetVector(*Spots, Key, Where) ? ::At<AMADoorActor>(World, Where) : nullptr;
		Out->SetStringField(Key, Door ? FString::Printf(TEXT("state %d health %.0f angle %.0f"), static_cast<int32>(Door->GetDoorState()), Door->GetDoorHealth(), Door->GetLeafAngle()) : TEXT("missing"));
	}
	for (const TCHAR* Key : { TEXT("pane"), TEXT("pane2") })
	{
		const AMABreakableWindowActor* Pane = MASaveJson::GetVector(*Spots, Key, Where) ? ::At<AMABreakableWindowActor>(World, Where) : nullptr;
		Out->SetStringField(Key, Pane ? FString::Printf(TEXT("shattered %d cleared %d"), Pane->IsShattered(), Pane->AreShardsCleared()) : TEXT("missing"));
	}
	for (const TCHAR* Key : { TEXT("box"), TEXT("box2"), TEXT("boot") })
	{
		const ALootContainer* Box = nullptr;
		if (MASaveJson::GetVector(*Spots, Key, Where))
		{
			for (const ALootContainer* One : Near<ALootContainer>(World, Where))
			{
				if (FVector::Dist(One->GetActorLocation(), Where) < 30.f && One->IsA<AMAVehicleLootContainer>() == (FString(Key) == TEXT("boot")))
				{
					Box = One;
					break;
				}
			}
		}
		FString Items;
		if (Box)
		{
			for (const FMALootItemSlot& Slot : Box->GetItems())
			{
				Items += FString::Printf(TEXT(" %s x%d%s"), *Slot.ItemId.ToString(), Slot.Quantity, Slot.bTaken ? TEXT("(taken)") : TEXT(""));
			}
		}
		Out->SetStringField(Key, Box ? FString::Printf(TEXT("looted %d mesh %s%s"), Box->IsLooted(),
			*GetNameSafe(Box->GetStaticMeshComponent()->GetStaticMesh()), *Items) : FString(TEXT("missing")));
	}
	if (MASaveJson::GetVector(*Spots, TEXT("car"), Where))
	{
		const TArray<AMADrivableVehicle*> Cars = Near<AMADrivableVehicle>(World, Where);
		if (Cars.Num() > 0)
		{
			Out->SetArrayField(TEXT("car_at"), Point(Cars[0]->GetActorLocation()));
			Out->SetNumberField(TEXT("car_yaw"), Cars[0]->GetActorRotation().Yaw);
			Out->SetNumberField(TEXT("car_fuel"), Cars[0]->GetFuelLitres());
			Out->SetBoolField(TEXT("car_lights"), Cars[0]->AreHeadlightsOn());
		}
	}
	int32 PackCount = 0;
	FString Packs;
	for (const AMADroppedPack* Pack : Near<AMADroppedPack>(World, FVector::ZeroVector))
	{
		++PackCount;
		for (const FMAInventoryItem& Item : Pack->GetItems())
		{
			Packs += FString::Printf(TEXT("%s x%d; "), *Item.ItemId.ToString(), Item.Quantity);
		}
	}
	Out->SetStringField(TEXT("ground_packs"), FString::Printf(TEXT("%d: %s"), PackCount, *Packs));

	FFileHelper::SaveStringToFile(Text(Out), *(Folder / Name + TEXT(".json")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	UE_LOG(LogMASaveProbe, Display, TEXT("SAVEPROBE observed %s"), Name);
}
