#include "Dev/MALootProbe.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

#include "City/Interactables/ClimbRoute.h"
#include "City/Interactables/MABreakableWindowActor.h"
#include "City/Interactables/MADoorActor.h"
#include "City/Runtime/MACityGameplay.h"
#include "City/Runtime/MACityLoader.h"
#include "Combat/MASurvivorGrappleComponent.h"
#include "EngineUtils.h"
#include "Interaction/MAInteractionComponent.h"
#include "Game/MAGameState.h"
#include "Items/Loot.h"
#include "Items/MADroppedPack.h"
#include "Items/MAInventoryComponent.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Character/MASurvivorPlayerController.h"
#include "Vehicles/MADrivableVehicle.h"

DEFINE_LOG_CATEGORY_STATIC(LogLootProbe, Log, All);

namespace
{
	const FName ProbeCan(TEXT("probe_can"));
}

bool UMALootProbeSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
#if UE_BUILD_SHIPPING
	return false;
#else
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE)
		&& FParse::Param(FCommandLine::Get(), TEXT("MALootProbe")) && !World->GetMapName().Contains(TEXT("Menu"))
		&& Super::ShouldCreateSubsystem(Outer);
#endif
}

void UMALootProbeSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FString Dir;
	FParse::Value(FCommandLine::Get(), TEXT("MAVerify="), Dir);
	OutDir = FPaths::ConvertRelativePathToFull(Dir.TrimQuotes());
	IFileManager::Get().MakeDirectory(*OutDir, true);
	Since = FPlatformTime::Seconds();
	NoiseHandle = ALootContainer::OnAnyScavengeNoise().AddLambda([this](ALootContainer* C, AActor* Who, float Range, float Loud)
	{
		++Noises;
		UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE noise hook: %s by %s, %.0f m, loudness %.2f"), *C->GetName(),
			Who ? *Who->GetName() : TEXT("nobody"), Range, Loud);
	});
	DoneHandle = ALootContainer::OnAnyScavengeDone().AddLambda([this](ALootContainer* C, AActor* Who) { ++Done; });
}

void UMALootProbeSubsystem::Deinitialize()
{
	ALootContainer::OnAnyScavengeNoise().Remove(NoiseHandle);
	ALootContainer::OnAnyScavengeDone().Remove(DoneHandle);
	Super::Deinitialize();
}

TStatId UMALootProbeSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMALootProbeSubsystem, STATGROUP_Tickables);
}

ASurvivorCharacter* UMALootProbeSubsystem::Survivor() const
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	return PC ? Cast<ASurvivorCharacter>(PC->GetPawn()) : nullptr;
}

void UMALootProbeSubsystem::Shot(const FString& Name) const
{
	const FString File = OutDir / (Name + TEXT(".png"));
	FScreenshotRequest::RequestScreenshot(File, true, false);
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE shot %s (view %s)"), *File, PC && PC->GetViewTarget() ? *PC->GetViewTarget()->GetName() : TEXT("-"));
}

void UMALootProbeSubsystem::Finish(const TCHAR* Why)
{
	UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE end: %s"), Why);
	bFinished = true;
	FPlatformMisc::RequestExit(false);
}

ALootContainer* UMALootProbeSubsystem::Place(const FString& Model, const FVector& At, float Yaw)
{
	UWorld* World = GetWorld();
	auto Load = [](const FString& Name)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Props/%s/%s.%s"), *Name, *Name, *Name), nullptr, LOAD_Quiet | LOAD_NoWarn);
	};
	UStaticMesh* Shut = Load(Model + TEXT("_closed"));
	UStaticMesh* Open = Load(Model + TEXT("_open"));
	if (!Shut || !Open)
	{
		UE_LOG(LogLootProbe, Error, TEXT("LOOTPROBE no /Game/Props/%s_closed or _open"), *Model);
		return nullptr;
	}
	FVector Feet = At;
	FHitResult Hit;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(LootProbe), false, Survivor());
	if (World->LineTraceSingleByChannel(Hit, At + FVector(0, 0, 200), At - FVector(0, 0, 400), ECC_Visibility, Query))
	{
		Feet.Z = Hit.ImpactPoint.Z;
	}
	const FTransform Where(FRotator(0.f, Yaw, 0.f), Feet);
	// as UMACityGameplaySubsystem::SpawnContainer places a searchable piece of furniture
	ALootContainer* Container = World->SpawnActorDeferred<ALootContainer>(ALootContainer::StaticClass(), Where, nullptr, nullptr,
		ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	Container->LootedMesh = Open;
	Container->LootTableId = TEXT("Default");
	const bool bProfile = Container->ApplyProfileFor(Model + TEXT("_closed"));
	Container->FinishSpawning(Where);
	Container->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
	Container->GetStaticMeshComponent()->SetStaticMesh(Shut);
	Container->Tags.AddUnique(TEXT("MARooms"));
	UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE placed %s at (%.0f, %.0f, %.0f) yaw %.0f: profile %s, %.1f s, noise %.0f m %.2f every %.1f s, %d spots, %d placed items"),
		*Model, Feet.X, Feet.Y, Feet.Z, Yaw, bProfile ? TEXT("yes") : TEXT("NO"), Container->ScavengeSeconds, Container->NoiseRangeMeters,
		Container->NoiseLoudness, Container->NoiseIntervalSeconds, Container->ItemSpots.Num(), Container->PlacedLoot.Num());
	return Container;
}

void UMALootProbeSubsystem::StandAt(ALootContainer* Container, float Away, const FVector& Target)
{
	ASurvivorCharacter* Pawn = Survivor();
	if (!Pawn || !Container)
	{
		return;
	}
	FVector Feet = Container->GetActorLocation() + Container->GetActorRightVector() * Away; // a prop's front at yaw 0
	const float Half = Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	Pawn->SetActorLocation(Feet + FVector(0, 0, Half + 4.f), false, nullptr, ETeleportType::TeleportPhysics);
	Pawn->GetCharacterMovement()->Velocity = FVector::ZeroVector;
	Look(Target);
}

void UMALootProbeSubsystem::Look(const FVector& Target)
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const ASurvivorCharacter* Pawn = Survivor();
	if (!PC || !Pawn)
	{
		return;
	}
	// from the camera the player sees through (third person: over the shoulder), so what is aimed at is what E picks
	const FVector Eye = PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : Pawn->GetPawnViewLocation();
	PC->SetControlRotation((Target - Eye).Rotation());
}

void UMALootProbeSubsystem::Press()
{
	if (ASurvivorCharacter* Pawn = Survivor())
	{
		UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE E"));
		Pawn->Use(); // the E key's own handler
	}
}

void UMALootProbeSubsystem::Expect(bool bOk, const TCHAR* What)
{
	Failures += bOk ? 0 : 1;
	UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE %s: %s"), bOk ? TEXT("ok") : TEXT("FAILED"), What);
}

void UMALootProbeSubsystem::ExpectFocus(const AActor* Target, FName Verb)
{
	const ASurvivorCharacter* Pawn = Survivor();
	const UMAInteractionComponent* Hand = Pawn ? Pawn->GetInteraction() : nullptr;
	const AActor* Focused = Hand ? Hand->GetFocusedActor() : nullptr;
	const FMAInteractionOption Option = Focused ? Hand->GetFocusedOption() : FMAInteractionOption();
	Expect(Focused == Target && Option.Verb == Verb, *FString::Printf(TEXT("focus wanted %s %s, is %s %s '%s'"), *Verb.ToString(),
		*GetNameSafe(Target), *Option.Verb.ToString(), *GetNameSafe(Focused), *Option.Prompt.ToString()));
}

bool UMALootProbeSubsystem::HasItem(FName ItemId) const
{
	const ASurvivorCharacter* Pawn = Survivor();
	return Pawn && Pawn->GetInventory() && Pawn->GetInventory()->GetItems().ContainsByPredicate(
		[ItemId](const FMAInventoryItem& Item) { return Item.ItemId == ItemId; });
}

void UMALootProbeSubsystem::Close(ALootContainer* Container)
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC || !Container)
	{
		return;
	}
	const FBox Box = Container->GetReachBox();
	const FVector Target(Box.GetCenter().X, Box.GetCenter().Y, Box.Min.Z + Box.GetSize().Z * 0.62f);
	CloseAt(Target, Target + Container->GetActorRightVector() * 120.f - Container->GetActorForwardVector() * 35.f + FVector(0, 0, 70.f));
}

void UMALootProbeSubsystem::CloseAt(const FVector& Target, const FVector& Cam)
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC)
	{
		return;
	}
	if (!Camera)
	{
		Camera = GetWorld()->SpawnActor<ACameraActor>();
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
		Camera->GetCameraComponent()->SetFieldOfView(60.f);
	}
	Camera->SetActorLocationAndRotation(Cam, (Target - Cam).Rotation());
	PC->SetViewTarget(Camera);
	PC->bAutoManageActiveCameraTarget = false; // the survivor's possession and camera code keep it otherwise
}

void UMALootProbeSubsystem::Back()
{
	if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
	{
		PC->SetViewTarget(PC->GetPawn());
	}
}

FVector UMALootProbeSubsystem::ItemCentre(ALootContainer* Container, FName ItemId) const
{
	if (Container)
	{
		const TArray<FMALootItemSlot>& Items = Container->GetItems();
		for (int32 I = 0; I < Items.Num(); ++I)
		{
			if (Items[I].ItemId == ItemId && !Items[I].bTaken)
			{
				return Container->ItemBox(I).GetCenter();
			}
		}
		return Container->GetReachBox().GetCenter();
	}
	return FVector::ZeroVector;
}

void UMALootProbeSubsystem::Report() const
{
	for (const ALootContainer* C : { Drawers.Get(), Shelf.Get() })
	{
		if (!C)
		{
			continue;
		}
		FString Lying;
		for (int32 I = 0; I < C->GetItems().Num(); ++I)
		{
			const FMALootItemSlot& S = C->GetItems()[I];
			const FBox Box = C->ItemBox(I);
			Lying += FString::Printf(TEXT(" %s x%d%s%s;"), *S.ItemId.ToString(), S.Quantity, S.bTaken ? TEXT(" (taken)") : TEXT(""),
				Box.IsValid ? *FString::Printf(TEXT(" %.0fx%.0fx%.0f cm"), Box.GetSize().X, Box.GetSize().Y, Box.GetSize().Z) : TEXT(""));
		}
		UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE %s: looted %d, %d of %d items left:%s"), *C->GetName(), C->IsLooted(), C->ItemsLeft(),
			C->GetItems().Num(), *Lying);
	}
	if (const ASurvivorCharacter* Pawn = Survivor(); Pawn && Pawn->GetInventory())
	{
		FString Pack;
		for (const FMAInventoryItem& Item : Pawn->GetInventory()->GetItems())
		{
			Pack += FString::Printf(TEXT(" %s x%d;"), *Item.ItemId.ToString(), Item.Quantity);
		}
		UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE pack:%s"), *Pack);
	}
	UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE noise hooks %d, scavenges done %d"), Noises, Done);
}

void UMALootProbeSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* World = GetWorld();
	const double Waited = FPlatformTime::Seconds() - Since;
	if (Step > 0 && Waited > 60.0)
	{
		Report();
		Finish(TEXT("FAILED, a step took over a minute"));
		return;
	}
	ASurvivorCharacter* Pawn = Survivor();
	if (UMASurvivorGrappleComponent* Grip = Pawn ? Pawn->GetGrapple() : nullptr)
	{
		// the city's zombies are not what is checked here: E is a struggle tap while one of them holds on
		if (Grip->IsGrappled())
		{
			Grip->AuthorityEndGrapple(EMAGrappleBreakReason::Ended, true);
		}
		Grip->GrantGrappleImmunity();
	}
	switch (Step)
	{
	case 0: // a survivor in a streamed city
	{
		const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(World);
		const UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(World);
		if (Loader && Gameplay && Loader->IsDone() && Pawn && !Gameplay->IsStreaming() && Waited > 8.0)
		{
			const FVector Base = Start = Pawn->GetActorLocation();
			const FVector Ahead = FRotator(0.f, Pawn->GetActorRotation().Yaw, 0.f).Vector();
			const FVector Side = FVector::CrossProduct(FVector::UpVector, Ahead);
			const FVector DrawersAt = Base + Ahead * 260.f;
			const FVector ShelfAt = DrawersAt + Side * 170.f;
			// fronts (the right vector) turned to where the survivor stood
			const float Yaw = (-Ahead).Rotation().Yaw - 90.f;
			Drawers = Place(TEXT("drawers"), DrawersAt, Yaw);
			Shelf = Place(TEXT("archive_shelving"), ShelfAt, Yaw);
			if (!Drawers || !Shelf)
			{
				Finish(TEXT("FAILED, the props are not in the content"));
				return;
			}
			Next();
		}
		else if (Waited > 900.0)
		{
			Finish(TEXT("FAILED, no survivor in a city"));
		}
		break;
	}
	case 1:
		if (Waited > 1.0)
		{
			StandAt(Drawers, 120.f, Drawers->GetReachBox().GetCenter());
			Next();
		}
		break;
	case 2:
		Look(Drawers->GetReachBox().GetCenter());
		if (Waited > 4.0)
		{
			Shot(TEXT("1_closed"));
			ExpectFocus(Drawers, TEXT("Search"));
			Press();
			Expect(Drawers->IsScavenging(), TEXT("E starts the scavenge of the drawers"));
			UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE drawers scavenging %d (by %s)"), Drawers->IsScavenging(),
				Drawers->GetScavenger() ? *Drawers->GetScavenger()->GetName() : TEXT("nobody"));
			Next();
		}
		break;
	case 3:
		if (Waited > 1.6)
		{
			UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE drawers %.0f%% scavenged"), Drawers->ScavengeProgress() * 100.f);
			Shot(TEXT("2_scavenging"));
			Next();
		}
		break;
	case 4:
		if (Drawers->IsLooted() && Waited > 1.0)
		{
			UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE drawers open after %.1f s more"), Waited);
			Report();
			Next();
		}
		break;
	case 5:
		Look(ItemCentre(Drawers, TEXT("p19")));
		if (Waited > 2.5)
		{
			Shot(TEXT("3_open"));
			Close(Drawers);
			Next();
		}
		break;
	case 6:
		if (Waited > 2.0)
		{
			Shot(TEXT("3b_open_close"));
			Back();
			Next();
		}
		break;
	case 7:
		Look(ItemCentre(Drawers, TEXT("p19")));
		if (Waited > 1.0)
		{
			ExpectFocus(Drawers, TEXT("Take"));
			Press(); // looking at the pistol: takes it
			Expect(HasItem(TEXT("p19")), TEXT("E on the pistol puts it in the pack"));
			Next();
		}
		break;
	case 8:
		if (Waited > 1.0)
		{
			Close(Drawers);
			Next();
		}
		break;
	case 9:
		if (Waited > 2.0)
		{
			Shot(TEXT("4_took_p19_close"));
			Back();
			Report();
			StandAt(Shelf, 125.f, Shelf->GetReachBox().GetCenter());
			Next();
		}
		break;
	case 10:
		Look(Shelf->GetReachBox().GetCenter());
		if (Waited > 1.5)
		{
			Press();
			Next();
		}
		break;
	case 11: // walking off stops the scavenge
		if (Waited > 1.2)
		{
			const bool bWas = Shelf->IsScavenging();
			Pawn->SetActorLocation(Pawn->GetActorLocation() + Shelf->GetActorRightVector() * 400.f, false, nullptr, ETeleportType::TeleportPhysics);
			UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE shelf scavenging %d, walking 4 m off"), bWas);
			Next();
		}
		break;
	case 12:
		if (Waited > 1.0)
		{
			UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE shelf after walking off: scavenging %d, looted %d"), Shelf->IsScavenging(), Shelf->IsLooted());
			Expect(!Shelf->IsScavenging() && !Shelf->IsLooted(), TEXT("walking off stops the scavenge"));
			StandAt(Shelf, 125.f, Shelf->GetReachBox().GetCenter());
			Next();
		}
		break;
	case 13:
		Look(Shelf->GetReachBox().GetCenter());
		if (Waited > 1.5)
		{
			Press();
			Next();
		}
		break;
	case 14:
		if (Waited > 2.0)
		{
			Shot(TEXT("5_shelf_scavenging"));
			Next();
		}
		break;
	case 15:
		if (Shelf->IsLooted() && Waited > 1.0)
		{
			Next();
		}
		break;
	case 16:
		Look(ItemCentre(Shelf, TEXT("ak47")));
		if (Waited > 2.5)
		{
			Shot(TEXT("6_shelf_open"));
			Close(Shelf);
			Next();
		}
		break;
	case 17:
		if (Waited > 2.0)
		{
			Shot(TEXT("6b_shelf_open_close"));
			Back();
			Next();
		}
		break;
	case 18:
		Look(ItemCentre(Shelf, TEXT("ak47")));
		if (Waited > 1.0)
		{
			Press(); // the rifle
			Expect(HasItem(TEXT("ak47")), TEXT("E on the rifle puts it in the pack"));
			Close(Shelf);
			Next();
		}
		break;
	case 19:
		if (Waited > 2.0)
		{
			Shot(TEXT("7_took_ak47_close"));
			Back();
			Next();
		}
		break;
	case 20: // P351: the nearest door, from the side the survivor can stand on
	{
		double Nearest = TNumericLimits<double>::Max();
		for (TActorIterator<AMADoorActor> It(World); It; ++It)
		{
			const double Away = FVector::Dist(It->GetActorLocation(), Start);
			if (It->IsClosed() && Away < Nearest)
			{
				Nearest = Away;
				Door = *It;
			}
		}
		Expect(Door != nullptr, TEXT("there is a closed door"));
		if (Door)
		{
			const FTransform T = Door->GetActorTransform();
			Pawn->SetActorLocation(T.TransformPosition(FVector(Door->DoorWidth * 0.5f, -110.f, Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 5.f)),
				false, nullptr, ETeleportType::TeleportPhysics);
			Pawn->GetCharacterMovement()->Velocity = FVector::ZeroVector;
			Next();
		}
		else
		{
			Step = 23;
		}
		break;
	}
	case 21:
		Look(Door->GetActorTransform().TransformPosition(FVector(Door->DoorWidth * 0.5f, 0.f, 120.f)));
		if (Waited > 1.5)
		{
			ExpectFocus(Door, TEXT("Open"));
			Shot(TEXT("8_door"));
			Press();
			Expect(!Door->IsClosed(), TEXT("E opens the door"));
			Next();
		}
		break;
	case 22:
		if (Waited > 1.5)
		{
			ExpectFocus(Door, TEXT("Close"));
			Press();
			Expect(Door->IsClosed(), TEXT("E again closes it"));
			Next();
		}
		break;
	case 23: // a car on the open ground where the survivor began
	{
		Pawn->SetActorLocation(Start, false, nullptr, ETeleportType::TeleportPhysics);
		const FRotator Yaw(0.f, Pawn->GetActorRotation().Yaw, 0.f);
		Car = AMADrivableVehicle::SpawnDrivable(World, TEXT("sedan"), FTransform(Yaw, Start - Yaw.Vector() * 700.f
			- FVector(0.f, 0.f, Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - 20.f)));
		Expect(Car != nullptr, TEXT("a car can be put down"));
		Next();
		break;
	}
	case 24:
		if (!Car)
		{
			Step = 27;
		}
		else if (Waited > 2.0)
		{
			const FVector At = Car->GetDriverDoorLocation() - Car->GetActorRightVector() * 35.f - FVector(0.f, 0.f, 90.f);
			Pawn->TeleportTo(FVector(At.X, At.Y, At.Z + Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 12.f), Pawn->GetActorRotation());
			Next();
		}
		break;
	case 25:
		Look(Car->GetActorLocation() + FVector(0.f, 0.f, 90.f));
		if (Waited > 1.5)
		{
			ExpectFocus(Car, TEXT("Enter"));
			Shot(TEXT("9_car"));
			Press();
			Expect(Car->GetDriver() == Pawn, TEXT("E at the driver's door gets in"));
			Next();
		}
		break;
	case 26:
		if (Waited > 1.5)
		{
			ExpectFocus(Car, TEXT("Exit"));
			Press();
			Expect(Car->GetDriver() == nullptr, TEXT("E at the wheel gets out"));
			Next();
		}
		break;
	case 27: // P355: a companion with something in their pack stands beside the survivor
	{
		Pawn->SetActorLocation(Start, false, nullptr, ETeleportType::TeleportPhysics);
		const AMAGameState* State = World->GetGameState<AMAGameState>();
		Fallen = State ? State->FindNextLiving(Pawn) : nullptr;
		Expect(Fallen != nullptr, TEXT("there is a companion"));
		if (!Fallen)
		{
			Step = 32;
			break;
		}
		Fallen->GetInventory()->AddItem(ProbeCan, FText::FromString(TEXT("probe can")), 2);
		const FVector Ahead = FRotator(0.f, Pawn->GetActorRotation().Yaw, 0.f).Vector();
		Fallen->TeleportTo(Start - Ahead * 220.f, Pawn->GetActorRotation());
		Next();
		break;
	}
	case 28: // and dies
		if (Waited > 1.5)
		{
			Fallen->DieFromVitals(TEXT("the pack probe"));
			Next();
		}
		break;
	case 29:
		if (Waited > 4.0)
		{
			for (TActorIterator<AMADroppedPack> It(World); It; ++It)
			{
				GroundPack = *It;
			}
			Expect(GroundPack != nullptr, TEXT("a fallen survivor leaves a pack"));
			if (!GroundPack)
			{
				Step = 32;
				break;
			}
			const FVector Toward = (Start - GroundPack->GetActorLocation()).GetSafeNormal2D();
			const FVector Feet = GroundPack->GetActorLocation() + Toward * 90.f;
			Pawn->TeleportTo(Feet + FVector(0.f, 0.f, Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 10.f), (-Toward).Rotation());
			Next();
		}
		break;
	case 30:
		Look(GroundPack->GetActorLocation() + FVector(0.f, 0.f, 25.f));
		if (Waited > 2.0)
		{
			ExpectFocus(GroundPack, TEXT("TakePack"));
			Shot(TEXT("10_pack"));
			Next();
		}
		break;
	case 31:
		Look(GroundPack->GetActorLocation() + FVector(0.f, 0.f, 25.f));
		if (Waited > 1.0)
		{
			Press();
			Expect(HasItem(ProbeCan) && !IsValid(GroundPack), TEXT("E takes the pack and it is gone"));
			Next();
		}
		break;
	case 32: // P355: the nearest fire escape, at its foot, facing the wall
	{
		double Nearest = TNumericLimits<double>::Max();
		for (TActorIterator<AClimbRoute> It(World); It; ++It)
		{
			const double Away = It->Points.Num() > 1 ? FVector::Dist(It->Points[0], Start) : Nearest;
			if (Away < Nearest)
			{
				Nearest = Away;
				Escape = *It;
			}
		}
		if (!Escape)
		{
			UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE note: this city has no fire escape"));
			Step = 36;
			Next();
			break;
		}
		const FVector Out = Escape->Out.GetSafeNormal2D();
		Pawn->TeleportTo(Escape->Points[0] + Out * 45.f + FVector(0.f, 0.f, Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 10.f),
			(-Out).Rotation());
		Next();
		break;
	}
	case 33:
		Look(Escape->Points[0] + FVector(0.f, 0.f, 90.f));
		if (Waited > 1.0 && Waited < 2.0)
		{
			Pawn->Push(FVector2D(0.f, 1.f)); // walking into it no longer gets one on
		}
		else if (Waited > 2.5 && !bWalkedIn)
		{
			Expect(!Pawn->IsClimbing(), TEXT("walking into the fire escape does not climb it"));
			bWalkedIn = true;
			const FVector Foot = Escape->Points[0] + Escape->Out.GetSafeNormal2D() * 45.f;
			UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE note: the walk ended %.0f cm from the foot"), FVector::Dist2D(Pawn->GetActorLocation(), Foot));
			// the walk may slide along the rails: the next look is from the foot again
			Pawn->TeleportTo(Foot + FVector(0.f, 0.f, Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 10.f),
				(-Escape->Out.GetSafeNormal2D()).Rotation());
		}
		else if (Waited > 3.5)
		{
			ExpectFocus(Escape, TEXT("Climb"));
			Shot(TEXT("11_escape"));
			Press();
			Expect(Pawn->IsClimbing(), TEXT("E at its foot gets on"));
			bShotOnTheWay = false;
			Next();
		}
		break;
	case 34: // forward leads up
	case 36: // and, got on at the top, down
	{
		Pawn->Push(FVector2D(0.f, 1.f));
		if (Step == 34 && !bShotOnTheWay && Waited > 1.5)
		{
			Shot(TEXT("12_climbing"));
			bShotOnTheWay = true;
		}
		if (!Pawn->IsClimbing())
		{
			const FVector End = Step == 34 ? Escape->Points.Last() : Escape->Points[0];
			const double Feet = Pawn->GetActorLocation().Z - Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
			UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE off the fire escape after %.1f s, feet %.0f, end %.0f"), Waited, Feet, End.Z);
			Expect(FMath::Abs(Feet - End.Z) < 60.0, Step == 34 ? TEXT("climbing forward comes off at the top") : TEXT("and comes off at the foot"));
			Next();
		}
		break;
	}
	case 35:
		Look(Escape->Points.Last() + FVector(0.f, 0.f, 90.f));
		if (Waited > 2.0)
		{
			ExpectFocus(Escape, TEXT("Climb"));
			Shot(TEXT("13_escape_top"));
			Press();
			Expect(Pawn->IsClimbing(), TEXT("E at its top gets on"));
			Next();
		}
		break;
	case 37: // P355: the nearest window with a way through from one of its sides
	{
		TArray<AMABreakableWindowActor*> Windows;
		for (TActorIterator<AMABreakableWindowActor> It(World); It; ++It)
		{
			Windows.Add(*It);
		}
		Windows.Sort([this](const AMABreakableWindowActor& A, const AMABreakableWindowActor& B)
		{
			return FVector::DistSquared(A.GetActorLocation(), Start) < FVector::DistSquared(B.GetActorLocation(), Start);
		});
		const float Half = Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		TArray<FMAInteractionOption> Options;
		int32 Tried = 0;
		for (AMABreakableWindowActor* Candidate : Windows)
		{
			++Tried;
			for (const float Side : { 1.f, -1.f })
			{
				const FVector Before = Candidate->GetActorLocation() + Candidate->GetActorForwardVector() * (Side * 70.f);
				FHitResult Floor;
				FCollisionQueryParams Query(SCENE_QUERY_STAT(LootProbeSill), false, Pawn);
				Query.AddIgnoredActor(Candidate);
				if (Candidate->IsShattered() || !World->LineTraceSingleByChannel(Floor, Before, Before - FVector(0.f, 0.f, 500.f), ECC_Visibility, Query))
				{
					continue;
				}
				Pawn->SetActorLocation(Floor.ImpactPoint + FVector(0.f, 0.f, Half + 3.f), false, nullptr, ETeleportType::TeleportPhysics);
				Pawn->SetActorRotation((Candidate->GetActorForwardVector() * -Side).Rotation());
				Options.Reset();
				Candidate->GetInteractions(*Pawn, Options);
				if (Options.Num() > 0)
				{
					Window = Candidate;
					SillSide = Side;
					UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE window %s from %s, %.0f m off: sill %.0f cm above the feet (%d of %d tried)"),
						*Candidate->GetName(), Side > 0.f ? TEXT("outside") : TEXT("inside"), FVector::Dist(Candidate->GetActorLocation(), Start) / 100.f,
						Candidate->GetActorLocation().Z - Candidate->GetPaneSize().Y * 0.5 - Floor.ImpactPoint.Z, Tried, Windows.Num());
					break;
				}
			}
			if (Window)
			{
				break;
			}
		}
		Expect(Window != nullptr, TEXT("a window can be climbed through"));
		if (!Window)
		{
			Step = 41; // to what follows the window's steps
		}
		else
		{
			Window->CutChanceFreshBreak = 1.f; // the cut, without the luck
		}
		Next();
		break;
	}
	case 38:
		Look(Window->GetActorLocation());
		if (Waited > 2.0)
		{
			ExpectFocus(Window, TEXT("ClimbThrough"));
			Shot(TEXT("14_window"));
			Press();
			Expect(Window->IsShattered(), TEXT("E breaks the whole pane"));
			Expect(Pawn->IsClimbing(), TEXT("and the survivor goes over the sill"));
			Next();
		}
		break;
	case 39:
		if (Waited > 2.0)
		{
			const double Now = Window->GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation()).X;
			Expect(!Pawn->IsClimbing() && Now * SillSide < 0.0, TEXT("and lands on the other side"));
			Expect(Pawn->GetAttributes()->GetBleeding() > 0.5f, TEXT("a cut on the shards starts the bleeding"));
			Pawn->GetAttributes()->SetBleeding(false);
			Pawn->SetActorRotation((Window->GetActorForwardVector() * SillSide).Rotation());
			Next();
		}
		break;
	case 40:
		Look(Window->GetActorLocation());
		if (Waited > 1.5)
		{
			const FVector At = Window->GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation());
			const double SillZ = Window->GetActorLocation().Z - Window->GetPaneSize().Y * 0.5;
			UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE note: %.0f cm behind the pane, the sill %.0f cm above the feet inside"),
				FMath::Abs(At.X), SillZ - (Pawn->GetActorLocation().Z - Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
			ExpectFocus(Window, TEXT("ClimbThrough"));
			Shot(TEXT("15_window_broken"));
			Press();
			Next();
		}
		break;
	case 41:
		if (Waited > 2.0)
		{
			Expect(Window && Window->GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation()).X * SillSide > 0.0,
				TEXT("and back through the broken one"));
			Next();
		}
		break;
	case 42: // P355: a companion stands in front of the survivor
	{
		Pawn->SetActorLocation(Start, false, nullptr, ETeleportType::TeleportPhysics);
		const AMAGameState* State = World->GetGameState<AMAGameState>();
		Friend = State ? State->FindNextLiving(Pawn) : nullptr;
		Expect(Friend != nullptr, TEXT("there is a companion to talk to"));
		if (!Friend)
		{
			Step = 45; // to the end
		}
		else
		{
			FriendAt = Start + FRotator(0.f, Pawn->GetActorRotation().Yaw, 0.f).Vector() * 140.f;
			bShotOnTheWay = false;
		}
		Next();
		break;
	}
	case 43:
		// a companion does not stand about (the dead are in the street by now): held in front until asked
		Friend->SetActorLocationAndRotation(FriendAt, (Start - FriendAt).Rotation(), false, nullptr, ETeleportType::TeleportPhysics);
		Look(Friend->GetActorLocation() + FVector(0.f, 0.f, 30.f));
		if (Waited > 2.0 && !bShotOnTheWay)
		{
			Shot(TEXT("16_talk")); // the prompt: the press waits, or the card is what gets pictured
			bShotOnTheWay = true;
		}
		else if (Waited > 3.0)
		{
			TArray<FMAInteractionOption> Options;
			Friend->GetInteractions(*Pawn, Options);
			UE_LOG(LogLootProbe, Display, TEXT("LOOTPROBE note: the companion is %.0f cm off and offers %d thing(s)"),
				FVector::Dist2D(Friend->GetActorLocation(), Pawn->GetActorLocation()), Options.Num());
			ExpectFocus(Friend, TEXT("Talk"));
			Press();
			Next();
		}
		break;
	case 44:
		if (Waited > 1.5)
		{
			const AMASurvivorPlayerController* PC = Cast<AMASurvivorPlayerController>(World->GetFirstPlayerController());
			Expect(PC && PC->IsDialogueOpen() && PC->GetTalkSpeaker() == Friend, TEXT("E opens the talk card"));
			Shot(TEXT("17_talk_card"));
			Next();
		}
		break;
	case 45:
		if (Waited > 1.0)
		{
			if (AMASurvivorPlayerController* PC = Cast<AMASurvivorPlayerController>(World->GetFirstPlayerController()))
			{
				PC->CloseDialogue();
			}
			Next();
		}
		break;
	default:
		if (Waited > 1.5)
		{
			Report();
			Finish(Failures == 0 ? TEXT("done") : TEXT("FAILED expectations above"));
		}
		break;
	}
}
