#include "Items/Loot.h"

#include "Audio/MASoundSettings.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/StaticMeshComponent.h"
#include "Data/MADataRegistry.h"
#include "Data/MALootTableData.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/TextRenderComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "HAL/IConsoleManager.h"
#include "Interaction/MAInteractionComponent.h"
#include "Items/MAInventoryComponent.h"
#include "Net/UnrealNetwork.h"

namespace
{
	constexpr float SearchReachCm = 130.f; // flat, from the survivor's middle to the container's box
	constexpr float TakeReachCm = 190.f;   // to an item lying in it
	constexpr float LateJoinSeconds = 1.f; // OnReps this soon after it appears are its state arriving, not a change
	const FName VerbSearch(TEXT("Search"));
	const FName VerbTake(TEXT("Take"));

	FAutoConsoleCommandWithWorld SearchAll(TEXT("MA.SearchAll"), TEXT("Searches every container, to see looted rooms."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			int32 Count = 0;
			for (TActorIterator<ALootContainer> It(World); It; ++It)
			{
				It->Search();
				Count += It->IsLooted() ? 1 : 0;
			}
			UE_LOG(LogTemp, Display, TEXT("LOOT searched: %d"), Count);
		}));

	FAutoConsoleCommandWithWorld Check(TEXT("MA.LootCheck"), TEXT("Is every container reached from in front of it?"),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
			const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
			if (!Pawn)
			{
				return;
			}
			int32 Count = 0, Good = 0;
			for (TActorIterator<ALootContainer> It(World); It; ++It)
			{
				const FBox Box = It->GetReachBox();
				const FVector Front = It->GetActorRightVector(); // a prop's front at yaw 0
				FVector From = It->GetActorLocation() + Front * 90.f;
				From.Z = Box.Min.Z + 90.f;
				FMAInteractionOption Option;
				const AActor* Found = UMAInteractionComponent::FindBest(*Pawn, { From, From + FVector(0.f, 0.f, 60.f), -Front }, Option);
				++Count;
				Good += Found == *It ? 1 : 0;
				UE_LOG(LogTemp, Display, TEXT("SHOT LOOT %s reaches %s"), *It->GetActorNameOrLabel(),
					Found ? *Found->GetActorNameOrLabel() : TEXT("nothing"));
			}
			UE_LOG(LogTemp, Display, TEXT("SHOT LOOT CHECK: %d of %d reached"), Good, Count);
		}));
}

ALootContainer::ALootContainer()
{
	// P325: ticks only while it is being scavenged (the countdown over it)
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	// its mesh changes in play
	GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
	// it never moves; only whether it was searched goes over the network
	bReplicates = true;
	SetReplicateMovement(false);
}

void ALootContainer::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALootContainer, bLooted);
	DOREPLIFETIME(ALootContainer, ScavengeSeconds);
	DOREPLIFETIME(ALootContainer, ScavengeStart);
	DOREPLIFETIME(ALootContainer, Scavenger);
	DOREPLIFETIME(ALootContainer, Items);
}

void ALootContainer::SetAlreadyLooted()
{
	if (!HasAuthority() || bLooted || !LootedMesh)
	{
		return;
	}
	bLooted = true;
	GetStaticMeshComponent()->SetStaticMesh(LootedMesh);
}

void ALootContainer::Restore(const TArray<FMALootItemSlot>& Saved)
{
	if (!HasAuthority())
	{
		return;
	}
	bLooted = true;
	if (LootedMesh)
	{
		GetStaticMeshComponent()->SetStaticMesh(LootedMesh);
	}
	Items = Saved;
	OnRep_Items();
}

void ALootContainer::OnRep_Looted()
{
	if (bLooted && LootedMesh)
	{
		GetStaticMeshComponent()->SetStaticMesh(LootedMesh);
	}
	// a looted prop that only now reaches a client was not opened now
	if (bLooted && (HasAuthority() || GetGameTimeSinceCreation() >= LateJoinSeconds))
	{
		MASound::Play(this, TEXT("ContainerOpened"), GetReachBox().GetCenter());
	}
}

FBox ALootContainer::GetReachBox() const
{
	if (const UStaticMeshComponent* Mesh = GetStaticMeshComponent())
	{
		return Mesh->Bounds.GetBox();
	}
	const FVector At = GetActorLocation();
	return FBox(At, At);
}

bool ALootContainer::TrySearch(AActor* Interactor)
{
	if (!HasAuthority() || bLooted || (!LootedMesh && !bAllowSearchWithoutLootedMesh))
	{
		return false;
	}
	bLooted = true;
	OnRep_Looted(); // the server is not told of its own change
	UE_LOG(LogTemp, Display, TEXT("LOOT %s -> %s"), *GetName(), LootedMesh ? *LootedMesh->GetName() : TEXT("(no mesh to swap)"));
	OnLootSearched.Broadcast(this, Interactor);
	return true;
}

const UMALootTableData* ALootContainer::ResolveLootTable() const
{
	if (!LootTable.IsNull())
	{
		if (const UMALootTableData* Direct = LootTable.LoadSynchronous())
		{
			return Direct;
		}
	}
	if (!LootTableId.IsNone())
	{
		if (const UMALootTableData* ById = MAData::FindLootTable(LootTableId))
		{
			return ById;
		}
	}
	return MAData::FindLootTable(FName(TEXT("Default")));
}

FRandomStream ALootContainer::LootStream() const
{
	const FVector At = GetActorLocation();
	const uint32 LocHash = GetTypeHash(FIntVector(FMath::RoundToInt(At.X), FMath::RoundToInt(At.Y), FMath::RoundToInt(At.Z)));
	return FRandomStream(static_cast<int32>(HashCombine(LocHash, GetTypeHash(LootTableId.ToString()))));
}

void ALootContainer::Search()
{
	TrySearch(nullptr);
}

// ---------------------------------------------------------------------------------------------------------------------
// P325: scavenging, and the items that lie in an opened prop

namespace
{
	constexpr float ScavengeReachCm = 250.f; // the survivor's MaxLootDistance2DCm: flat to the box, and up or down
	constexpr float FallbackItemCm = 12.f;   // an item with no model is a small box

	FAutoConsoleCommandWithWorldAndArgs ScavengeNearest(TEXT("MA.Scavenge"),
		TEXT("Opens every container within N metres of the player (default 3) at once, items laid out (no pack)."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
			const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
			const float Range = (Args.Num() > 0 ? FCString::Atof(*Args[0]) : 3.f) * 100.f;
			for (TActorIterator<ALootContainer> It(World); It && Pawn; ++It)
			{
				if (FVector::Dist(It->GetActorLocation(), Pawn->GetActorLocation()) <= Range && It->bShowItems)
				{
					const float Was = It->ScavengeSeconds;
					It->ScavengeSeconds = 0.f;
					It->TryBeginScavenge(nullptr);
					It->ScavengeSeconds = Was;
				}
			}
		}));
}

FOnScavengeNoise& ALootContainer::OnAnyScavengeNoise()
{
	static FOnScavengeNoise Any;
	return Any;
}

FOnLootSearched& ALootContainer::OnAnyScavengeDone()
{
	static FOnLootSearched Any;
	return Any;
}

void ALootContainer::ApplyProfile(const FMAPropLootProfile& Profile)
{
	if (Profile.ScavengeSeconds >= 0.f) { ScavengeSeconds = Profile.ScavengeSeconds; }
	if (Profile.NoiseRangeMeters >= 0.f) { NoiseRangeMeters = Profile.NoiseRangeMeters; }
	if (Profile.NoiseLoudness >= 0.f) { NoiseLoudness = FMath::Clamp(Profile.NoiseLoudness, 0.f, 1.f); }
	if (Profile.NoiseIntervalSeconds >= 0.f) { NoiseIntervalSeconds = Profile.NoiseIntervalSeconds; }
	if (Profile.Spots.Num() > 0) { ItemSpots = Profile.Spots; }
	PlacedLoot.Append(Profile.PlacedLoot);
	bRollLootTable = Profile.bRollLootTable;
}

bool ALootContainer::ApplyProfileFor(const FString& PropModel)
{
	if (const FMAPropLootProfile* Profile = GetDefault<UMALootSettings>()->FindProfile(PropModel))
	{
		ApplyProfile(*Profile);
		return true;
	}
	return false;
}

float ALootContainer::Now() const
{
	const UWorld* World = GetWorld();
	if (!World)
	{
		return 0.f;
	}
	const AGameStateBase* State = World->GetGameState();
	return State ? static_cast<float>(State->GetServerWorldTimeSeconds()) : World->GetTimeSeconds();
}

float ALootContainer::ScavengeProgress() const
{
	if (bLooted)
	{
		return 1.f;
	}
	if (ScavengeStart < 0.f)
	{
		return 0.f;
	}
	return ScavengeSeconds <= 0.f ? 1.f : FMath::Clamp((Now() - ScavengeStart) / ScavengeSeconds, 0.f, 1.f);
}

bool ALootContainer::IsWithinReach(const AActor* Who) const
{
	if (!Who)
	{
		return false;
	}
	const FVector At = Who->GetActorLocation();
	const FBox Box = GetReachBox();
	return FVector2D(Box.GetClosestPointTo(At) - At).Size() <= ScavengeReachCm
		&& FMath::Abs(At.Z - GetActorLocation().Z) <= ScavengeReachCm;
}

bool ALootContainer::TryBeginScavenge(AActor* Interactor)
{
	if (!HasAuthority() || bLooted || IsScavenging() || (!LootedMesh && !bAllowSearchWithoutLootedMesh))
	{
		return false;
	}
	Scavenger = Interactor;
	ScavengeStart = Now();
	LastNoise = ScavengeStart;
	UE_LOG(LogTemp, Display, TEXT("LOOT scavenge %s: %.1f s, noise %.0f m"), *GetName(), ScavengeSeconds, NoiseRangeMeters);
	MakeScavengeNoise(Interactor);
	if (ScavengeSeconds <= 0.f)
	{
		CompleteScavenge();
		return true;
	}
	OnRep_Scavenge();
	return true;
}

void ALootContainer::CancelScavenge()
{
	if (!HasAuthority() || !IsScavenging())
	{
		return;
	}
	UE_LOG(LogTemp, Display, TEXT("LOOT scavenge %s stopped"), *GetName());
	ScavengeStart = -1.f;
	Scavenger = nullptr;
	OnRep_Scavenge();
}

void ALootContainer::MakeScavengeNoise(AActor* Interactor)
{
	UE_LOG(LogTemp, Verbose, TEXT("LOOT noise %s: %.0f m, %.2f"), *GetName(), NoiseRangeMeters, NoiseLoudness);
	OnScavengeNoise.Broadcast(this, Interactor, NoiseRangeMeters, NoiseLoudness);
	OnAnyScavengeNoise().Broadcast(this, Interactor, NoiseRangeMeters, NoiseLoudness);
}

void ALootContainer::CompleteScavenge()
{
	AActor* Who = Scavenger;
	ScavengeStart = -1.f;
	Scavenger = nullptr;
	bLooted = true;
	OnRep_Looted();
	FillItems();
	OnRep_Items();
	OnRep_Scavenge();
	UE_LOG(LogTemp, Display, TEXT("LOOT opened %s: %d items"), *GetName(), Items.Num());
	OnLootSearched.Broadcast(this, Who);
	OnAnyScavengeDone().Broadcast(this, Who);
}

void ALootContainer::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!IsScavenging())
	{
		SetActorTickEnabled(false);
		return;
	}
	if (HasAuthority())
	{
		const float T = Now();
		// the survivor walked off (or died): it stays shut, to be started again
		if (Scavenger && (!IsValid(Scavenger) || !IsWithinReach(Scavenger)))
		{
			CancelScavenge();
			return;
		}
		if (NoiseIntervalSeconds > 0.f && T - LastNoise >= NoiseIntervalSeconds)
		{
			LastNoise = T;
			MakeScavengeNoise(Scavenger);
		}
		if (T - ScavengeStart >= ScavengeSeconds)
		{
			CompleteScavenge();
			return;
		}
	}
	if (TimerText)
	{
		const float Left = FMath::Max(0.f, ScavengeSeconds * (1.f - ScavengeProgress()));
		const int32 Filled = FMath::RoundToInt(ScavengeProgress() * 10.f);
		TimerText->SetText(FText::FromString(FString::Printf(TEXT("%s%s  %.1f s"),
			*FString::ChrN(Filled, TEXT('|')), *FString::ChrN(10 - Filled, TEXT('.')), Left)));
		if (const APlayerController* PC = GetWorld()->GetFirstPlayerController(); PC && PC->PlayerCameraManager)
		{
			const FVector Cam = PC->PlayerCameraManager->GetCameraLocation();
			TimerText->SetWorldRotation(FRotator(0.f, (Cam - TimerText->GetComponentLocation()).Rotation().Yaw, 0.f));
		}
	}
}

void ALootContainer::OnRep_Scavenge()
{
	const bool bOn = IsScavenging();
	if (bOn != bRummaging)
	{
		bRummaging = bOn;
		if (bOn)
		{
			MASound::PlayAttached(GetRootComponent(), TEXT("ScavengeStart"));
			MASound::StartLoop(GetRootComponent(), TEXT("ScavengeLoop"));
		}
		else
		{
			MASound::StopLoop(GetRootComponent(), TEXT("ScavengeLoop"));
		}
	}
	if (bOn && !TimerText && GetNetMode() != NM_DedicatedServer)
	{
		TimerText = NewObject<UTextRenderComponent>(this, TEXT("ScavengeTimer"));
		TimerText->SetupAttachment(GetRootComponent());
		TimerText->SetHorizontalAlignment(EHTA_Center);
		TimerText->SetVerticalAlignment(EVRTA_TextCenter);
		TimerText->SetWorldSize(9.f);
		TimerText->SetTextRenderColor(FColor(255, 196, 80));
		TimerText->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		TimerText->SetCastShadow(false);
		TimerText->RegisterComponent();
	}
	if (TimerText)
	{
		const FBox Box = GetReachBox();
		TimerText->SetWorldLocation(FVector(Box.GetCenter().X, Box.GetCenter().Y, Box.Max.Z + 18.f));
		TimerText->SetVisibility(bOn);
	}
	SetActorTickEnabled(bOn);
}

void ALootContainer::FillItems()
{
	Items.Reset();
	const UMALootSettings* Settings = GetDefault<UMALootSettings>();
	auto Named = [Settings](FName Id, const FText& Given)
	{
		if (!Given.IsEmpty())
		{
			return Given;
		}
		const FMAItemModel* Model = Settings->FindItemModel(Id);
		return Model && !Model->DisplayName.IsEmpty() ? Model->DisplayName : FText::FromName(Id);
	};
	for (const FMAPlacedLoot& Placed : PlacedLoot)
	{
		if (!Placed.ItemId.IsNone())
		{
			FMALootItemSlot& Slot = Items.AddDefaulted_GetRef();
			Slot.ItemId = Placed.ItemId;
			Slot.DisplayName = Named(Placed.ItemId, Placed.DisplayName);
			Slot.Quantity = FMath::Max(1, Placed.Quantity);
			Slot.Spot = Placed.Spot;
		}
	}
	if (!bRollLootTable)
	{
		return;
	}
	const UMALootTableData* Table = ResolveLootTable();
	if (!Table)
	{
		UE_LOG(LogTemp, Warning, TEXT("LOOT no loot table %s, nor a Default, for %s"), *LootTableId.ToString(), *GetName());
		return;
	}
	FRandomStream Stream = LootStream();
	TArray<FMALootStack> Stacks;
	Table->RollLoot(Stream, Stacks);
	if (LootKeep < 1.f) // P367: others have been here: some of it is gone
	{
		for (int32 I = Stacks.Num() - 1; I >= 0; --I)
		{
			if (Stream.FRand() >= LootKeep)
			{
				Stacks.RemoveAt(I);
			}
		}
	}
	// with no spots of its own the items lie spread along the top of the (open) model
	FBox Local(ForceInit);
	if (const UStaticMesh* Mesh = GetStaticMeshComponent()->GetStaticMesh())
	{
		Local = Mesh->GetBoundingBox();
	}
	for (int32 I = 0; I < Stacks.Num(); ++I)
	{
		FMALootItemSlot& Slot = Items.AddDefaulted_GetRef();
		Slot.ItemId = Stacks[I].ItemId;
		Slot.DisplayName = Named(Stacks[I].ItemId, Stacks[I].DisplayName);
		Slot.Quantity = Stacks[I].Quantity;
		if (ItemSpots.Num() > 0)
		{
			Slot.Spot = ItemSpots[I % ItemSpots.Num()];
			Slot.Spot.Location.X += 9.f * (I / ItemSpots.Num()); // more items than spots: side by side
		}
		else if (Local.IsValid)
		{
			const float X = FMath::Lerp(Local.Min.X, Local.Max.X, (I + 1.f) / (Stacks.Num() + 1.f));
			Slot.Spot.Location = FVector(X, Local.GetCenter().Y, Local.Max.Z);
			Slot.Spot.Rotation = FRotator(0.f, Stream.FRandRange(-25.f, 25.f), 0.f);
		}
	}
}

int32 ALootContainer::ItemsLeft() const
{
	int32 Left = 0;
	for (const FMALootItemSlot& Slot : Items)
	{
		Left += Slot.bTaken ? 0 : 1;
	}
	return Left;
}

bool ALootContainer::TakeItem(int32 Index, FMALootItemSlot& Out)
{
	if (!HasAuthority() || !Items.IsValidIndex(Index) || Items[Index].bTaken)
	{
		return false;
	}
	Items[Index].bTaken = true;
	Out = Items[Index];
	OnRep_Items();
	UE_LOG(LogTemp, Display, TEXT("LOOT took %s x%d from %s (%d left)"), *Out.ItemId.ToString(), Out.Quantity, *GetName(), ItemsLeft());
	return true;
}

FBox ALootContainer::ItemBox(int32 Index) const
{
	const UStaticMeshComponent* Comp = ItemComps.IsValidIndex(Index) ? ItemComps[Index].Get() : nullptr;
	if (!Comp)
	{
		return Items.IsValidIndex(Index) ? FBox::BuildAABB(GetActorTransform().TransformPosition(Items[Index].Spot.Location), FVector(FallbackItemCm)) : FBox(ForceInit);
	}
	FBox Box = Comp->Bounds.GetBox();
	TArray<USceneComponent*> Parts;
	Comp->GetChildrenComponents(false, Parts);
	for (const USceneComponent* Part : Parts)
	{
		Box += Part->Bounds.GetBox();
	}
	return Box;
}

void ALootContainer::OnRep_Items()
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const UMALootSettings* Settings = GetDefault<UMALootSettings>();
	UMaterialInterface* Highlight = Settings->HighlightMaterial.LoadSynchronous();
	if (!Highlight && !Settings->HighlightMaterial.IsNull())
	{
		UE_LOG(LogTemp, Warning, TEXT("LOOT no highlight material %s"), *Settings->HighlightMaterial.ToString());
	}
	ItemComps.SetNum(Items.Num());
	for (int32 I = 0; I < Items.Num(); ++I)
	{
		const FMALootItemSlot& Slot = Items[I];
		TObjectPtr<UStaticMeshComponent>& Comp = ItemComps[I];
		if (Slot.bTaken)
		{
			if (Comp)
			{
				MASound::Play(this, TEXT("ItemTaken"), Comp->Bounds.Origin);
				TArray<USceneComponent*> Parts;
				Comp->GetChildrenComponents(false, Parts);
				for (USceneComponent* Part : Parts)
				{
					Part->DestroyComponent();
				}
				Comp->DestroyComponent();
				Comp = nullptr;
			}
			continue;
		}
		if (Comp)
		{
			continue;
		}
		const FMAItemModel* Model = Settings->FindItemModel(Slot.ItemId);
		UStaticMesh* Mesh = Model ? Model->Mesh.LoadSynchronous() : nullptr;
		FQuat Rest = Model ? FQuat(Model->Rotation) : FQuat::Identity;
		float Scale = Model ? Model->Scale : 1.f;
		if (!Mesh)
		{
			Mesh = Settings->FallbackItemMesh.LoadSynchronous();
			if (!Mesh)
			{
				Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"), nullptr, LOAD_Quiet | LOAD_NoWarn);
			}
			Rest = FQuat::Identity;
			Scale = Mesh ? FallbackItemCm / FMath::Max(1.f, static_cast<float>(Mesh->GetBounds().BoxExtent.GetMax() * 2.f)) : 1.f;
		}
		if (!Mesh)
		{
			continue;
		}
		Comp = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("Item_%d"), I));
		Comp->SetupAttachment(GetRootComponent());
		Comp->SetMobility(EComponentMobility::Movable);
		Comp->SetStaticMesh(Mesh);
		Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Comp->SetRelativeTransform(FTransform(FQuat(Slot.Spot.Rotation) * Rest, Slot.Spot.Location, FVector(Scale)));
		Comp->SetRenderCustomDepth(true);
		Comp->RegisterComponent();
		TArray<UStaticMeshComponent*> Pieces = { Comp };
		for (const TSoftObjectPtr<UStaticMesh>& Part : Model ? Model->Parts : TArray<TSoftObjectPtr<UStaticMesh>>())
		{
			if (UStaticMesh* PartMesh = Part.LoadSynchronous())
			{
				UStaticMeshComponent* Piece = NewObject<UStaticMeshComponent>(this);
				Piece->SetupAttachment(Comp);
				Piece->SetMobility(EComponentMobility::Movable);
				Piece->SetStaticMesh(PartMesh);
				Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Piece->SetRenderCustomDepth(true);
				Piece->RegisterComponent();
				Pieces.Add(Piece);
			}
		}
		// the spot is where the item's middle rests: whatever the model's pivot, its bottom sits on the spot
		const FVector Spot = GetActorTransform().TransformPosition(Slot.Spot.Location);
		FBox Box(ForceInit);
		for (const UStaticMeshComponent* Piece : Pieces)
		{
			Box += Piece->Bounds.GetBox();
		}
		Comp->AddWorldOffset(FVector(Spot.X - Box.GetCenter().X, Spot.Y - Box.GetCenter().Y, Spot.Z - Box.Min.Z + 0.2f));
		if (Highlight)
		{
			UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Highlight, Comp);
			for (UStaticMeshComponent* Piece : Pieces)
			{
				Piece->SetOverlayMaterial(Mid);
			}
		}
	}
	UE_LOG(LogTemp, Display, TEXT("LOOT %s draws %d items, highlight %s"), *GetName(), ItemsLeft(), Highlight ? *Highlight->GetName() : TEXT("none"));
	SetFocusedItem(FocusedItem);
}

void ALootContainer::SetFocusedItem(int32 Index)
{
	FocusedItem = Index;
	for (int32 I = 0; I < ItemComps.Num(); ++I)
	{
		if (const UStaticMeshComponent* Comp = ItemComps[I].Get())
		{
			if (UMaterialInstanceDynamic* Mid = Cast<UMaterialInstanceDynamic>(Comp->GetOverlayMaterial()))
			{
				Mid->SetScalarParameterValue(TEXT("Glow"), I == Index ? 2.f : 1.f);
			}
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// P351: E

void ALootContainer::GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Out) const
{
	if (!bLooted)
	{
		// the looted model is known to the server only: there, what cannot be opened offers nothing
		if (IsScavenging() || (HasAuthority() && !LootedMesh && !bAllowSearchWithoutLootedMesh))
		{
			return;
		}
		FMAInteractionOption& Option = Out.AddDefaulted_GetRef();
		Option.Verb = VerbSearch;
		Option.Prompt = NSLOCTEXT("MAInteract", "Search", "Search");
		Option.Bounds = GetReachBox();
		Option.ReachCm = SearchReachCm;
		Option.bNeedsSight = !bReachableThroughShell;
		return;
	}
	for (int32 I = 0; I < Items.Num(); ++I)
	{
		if (Items[I].bTaken)
		{
			continue;
		}
		FMAInteractionOption& Option = Out.AddDefaulted_GetRef();
		Option.Verb = VerbTake;
		Option.Index = I;
		Option.Prompt = Items[I].Quantity > 1
			? FText::Format(NSLOCTEXT("MAInteract", "TakeSome", "Take {0} x{1}"), Items[I].DisplayName, Items[I].Quantity)
			: FText::Format(NSLOCTEXT("MAInteract", "Take", "Take {0}"), Items[I].DisplayName);
		Option.Bounds = ItemBox(I);
		Option.ReachCm = TakeReachCm;
		Option.bAimed = true;
	}
}

bool ALootContainer::ExecuteInteraction(APawn& User, FName Verb, int32 Index)
{
	if (Verb == VerbSearch)
	{
		return bShowItems ? TryBeginScavenge(&User) : SearchIntoPack(&User);
	}
	UMAInventoryComponent* Pack = User.FindComponentByClass<UMAInventoryComponent>();
	FMALootItemSlot Taken;
	if (Verb != VerbTake || !Pack || !TakeItem(Index, Taken))
	{
		return false;
	}
	Pack->AddItem(Taken.ItemId, Taken.DisplayName, Taken.Quantity);
	return true;
}

bool ALootContainer::SearchIntoPack(AActor* Who)
{
	UMAInventoryComponent* Pack = Who ? Who->FindComponentByClass<UMAInventoryComponent>() : nullptr;
	if (!Pack || !TrySearch(Who))
	{
		return false;
	}
	FillItems();
	for (FMALootItemSlot& Slot : Items)
	{
		Pack->AddItem(Slot.ItemId, Slot.DisplayName, Slot.Quantity);
		Slot.bTaken = true;
	}
	OnAnyScavengeDone().Broadcast(this, Who); // the searcher's Wits XP
	return true;
}
