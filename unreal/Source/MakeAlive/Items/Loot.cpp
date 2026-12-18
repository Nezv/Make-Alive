#include "Items/Loot.h"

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
#include "Net/UnrealNetwork.h"

namespace
{
	constexpr float Reach = 130.f; // cm, flat, from the searcher's middle to the container's box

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
			int32 Count = 0, Good = 0;
			for (TActorIterator<ALootContainer> It(World); It; ++It)
			{
				const FBox Box = It->GetReachBox();
				const FVector Front = It->GetActorRightVector(); // a prop's front at yaw 0
				FVector From = It->GetActorLocation() + Front * 90.f;
				From.Z = Box.Min.Z + 90.f;
				const ALootContainer* Found = ALootContainer::Reached(World, From, -Front, nullptr);
				++Count;
				Good += Found ? 1 : 0;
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

void ALootContainer::OnRep_Looted()
{
	if (bLooted && LootedMesh)
	{
		GetStaticMeshComponent()->SetStaticMesh(LootedMesh);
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
	return FRandomStream(static_cast<int32>(HashCombine(LocHash, GetUniqueID())));
}

void ALootContainer::Search()
{
	TrySearch(nullptr);
}

ALootContainer* ALootContainer::Reached(const UWorld* World, const FVector& From, const FVector& Forward,
	const AActor* Self)
{
	if (!World)
	{
		return nullptr;
	}
	// Only what is around: a sphere wide enough for any container within reach, one floor up or down.
	TArray<FOverlapResult> Overlaps;
	FCollisionObjectQueryParams Objects(FCollisionObjectQueryParams::AllStaticObjects);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	World->OverlapMultiByObjectType(Overlaps, From, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Reach + 180.f),
		FCollisionQueryParams(SCENE_QUERY_STAT(Loot), false, Self));
	TSet<ALootContainer*> Around; // once each, however many of its shapes were touched
	for (const FOverlapResult& Overlap : Overlaps)
	{
		if (ALootContainer* Container = Cast<ALootContainer>(Overlap.GetActor()))
		{
			Around.Add(Container);
		}
	}
	ALootContainer* Best = nullptr;
	float BestAway = Reach;
	const FVector2D Ahead = FVector2D(Forward).GetSafeNormal();
	for (ALootContainer* It : Around)
	{
		if (It->IsLooted())
		{
			continue;
		}
		const FBox Box = It->GetReachBox();
		if (Box.Max.Z < From.Z - 120.f || Box.Min.Z > From.Z + 120.f)
		{
			continue; // another floor
		}
		const float Away = FVector2D(Box.GetClosestPointTo(From) - From).Size();
		const FVector2D Towards = FVector2D(Box.GetCenter() - From).GetSafeNormal();
		if (Away >= BestAway || FVector2D::DotProduct(Towards, Ahead) < 0.4f)
		{
			continue;
		}
		if (!It->bReachableThroughShell)
		{
			FHitResult Hit;
			FCollisionQueryParams Params(SCENE_QUERY_STAT(Loot), false, Self);
			bool bWalled = false;
			while (!bWalled && World->LineTraceSingleByChannel(Hit, From, Box.GetCenter(), ECC_Visibility, Params))
			{
				// furniture in between (the chair at a desk) does not hide a container; a wall does
				const AActor* Between = Hit.GetActor();
				bWalled = !Between || !Between->ActorHasTag(TEXT("MARooms"));
				if (!bWalled)
				{
					Params.AddIgnoredActor(Between);
				}
			}
			if (bWalled)
			{
				continue;
			}
		}
		// P241: a through-shell spot (a vehicle spot inside its hull, reached at arm's length) skips that trace:
		// the hull would always wall it off, and Reach above already bounds how far away it may be.
		Best = It;
		BestAway = Away;
	}
	return Best;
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
		return;
	}
	FRandomStream Stream = LootStream();
	TArray<FMALootStack> Stacks;
	Table->RollLoot(Stream, Stacks);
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
		return FBox(ForceInit);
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

ALootContainer* ALootContainer::ItemReached(const UWorld* World, const FVector& Eye, const FVector& Dir, const AActor* Self,
	int32& OutIndex, float ReachCm)
{
	OutIndex = INDEX_NONE;
	if (!World || !Self)
	{
		return nullptr;
	}
	const FVector From = Self->GetActorLocation();
	TArray<FOverlapResult> Overlaps;
	FCollisionObjectQueryParams Objects(FCollisionObjectQueryParams::AllStaticObjects);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	World->OverlapMultiByObjectType(Overlaps, From, FQuat::Identity, Objects, FCollisionShape::MakeSphere(ReachCm + 150.f),
		FCollisionQueryParams(SCENE_QUERY_STAT(LootItem), false, Self));
	TSet<ALootContainer*> Around;
	for (const FOverlapResult& Overlap : Overlaps)
	{
		if (ALootContainer* Container = Cast<ALootContainer>(Overlap.GetActor()); Container && Container->ItemsLeft() > 0)
		{
			Around.Add(Container);
		}
	}
	const FVector Ahead = Dir.GetSafeNormal();
	const FVector End = Eye + Ahead * 1500.f;
	ALootContainer* Best = nullptr;
	float BestScore = TNumericLimits<float>::Max();
	for (ALootContainer* It : Around)
	{
		for (int32 I = 0; I < It->Items.Num(); ++I)
		{
			const FBox Box = It->ItemBox(I);
			if (It->Items[I].bTaken || !Box.IsValid)
			{
				continue;
			}
			// in arm's reach: flat from the survivor's middle, from the floor up to above the head
			const FVector Near = Box.GetClosestPointTo(From);
			if (FVector2D(Near - From).Size() > ReachCm || Near.Z < From.Z - 140.f || Near.Z > From.Z + 140.f)
			{
				continue;
			}
			const FVector To = Box.GetCenter() - Eye;
			const float Away = To.Size();
			// pointed at: the nearest; else the one closest to the line of sight, within 10 degrees
			float Score;
			if (FMath::LineBoxIntersection(Box.ExpandBy(3.f), Eye, End, End - Eye))
			{
				Score = Away;
			}
			else
			{
				const float Degrees = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(To / FMath::Max(Away, 1.f), Ahead), -1.f, 1.f)));
				if (Degrees > 10.f)
				{
					continue;
				}
				Score = 10000.f + Degrees;
			}
			if (Score < BestScore)
			{
				BestScore = Score;
				Best = It;
				OutIndex = I;
			}
		}
	}
	return Best;
}
