#include "Game/MASaveWorld.h"

#include "City/Interactables/MABreakableWindowActor.h"
#include "City/Interactables/MADoorActor.h"
#include "Game/MASaveJson.h"
#include "Items/Loot.h"
#include "Items/MADroppedPack.h"
#include "Vehicles/MAVehicleLoot.h"

namespace
{
	const TCHAR* Fields[] = { TEXT("doors"), TEXT("windows"), TEXT("containers") };
	constexpr double CellCm = 100.0;

	/** What tells two things at one place apart. */
	FString TagOf(const AActor& Actor)
	{
		if (const AMAVehicleLootContainer* Spot = Cast<AMAVehicleLootContainer>(&Actor))
		{
			return Spot->LootTableId.ToString() + TEXT("/") + AMAVehicleLootContainer::SpotName(Spot->GetSpot());
		}
		const ALootContainer* Container = Cast<ALootContainer>(&Actor);
		return Container ? Container->LootTableId.ToString() : FString();
	}
}

FIntVector FMASaveWorld::Cell(const FVector& At)
{
	return FIntVector(FMath::FloorToInt(At.X / CellCm), FMath::FloorToInt(At.Y / CellCm), FMath::FloorToInt(At.Z / CellCm));
}

void FMASaveWorld::Read(const FJsonObject& Data)
{
	for (int32 Kind = 0; Kind < static_cast<int32>(EKind::Num); ++Kind)
	{
		Records[Kind].Reset();
		Grid[Kind].Reset();
		for (const TSharedPtr<FJsonObject>& Object : MASaveJson::Objects(Data, Fields[Kind]))
		{
			FRecord Record;
			Record.Data = Object;
			if (MASaveJson::GetVector(*Object, TEXT("at"), Record.At))
			{
				Grid[Kind].Add(Cell(Record.At), Records[Kind].Add(Record));
			}
		}
	}
	SavedPacks = MASaveJson::Objects(Data, TEXT("packs"));
}

void FMASaveWorld::Spawned(AActor* Actor)
{
	if (Actor && (Actor->IsA<AMADoorActor>() || Actor->IsA<AMABreakableWindowActor>() || Actor->IsA<ALootContainer>() || Actor->IsA<AMADroppedPack>()))
	{
		New.Add(Actor);
	}
}

FMASaveWorld::FRecord* FMASaveWorld::Find(EKind Kind, const FString& Tag, const FVector& At)
{
	const int32 K = static_cast<int32>(Kind);
	FRecord* Best = nullptr;
	double BestSq = FMath::Square(MatchCm);
	const FIntVector Middle = Cell(At);
	TArray<int32> Here;
	for (int32 X = -1; X <= 1; ++X)
	{
		for (int32 Y = -1; Y <= 1; ++Y)
		{
			for (int32 Z = -1; Z <= 1; ++Z)
			{
				Here.Reset();
				Grid[K].MultiFind(Middle + FIntVector(X, Y, Z), Here);
				for (const int32 I : Here)
				{
					FRecord& Record = Records[K][I];
					const double Sq = FVector::DistSquared(Record.At, At);
					if (!Record.bUsed && Sq <= BestSq && MASaveJson::Text(*Record.Data, TEXT("tag")) == Tag)
					{
						Best = &Record;
						BestSq = Sq;
					}
				}
			}
		}
	}
	return Best;
}

void FMASaveWorld::Track(AActor& Actor)
{
	if (Actor.IsA<AMADroppedPack>())
	{
		Packs.Add(&Actor);
		return;
	}
	FTracked One;
	One.Actor = &Actor;
	One.At = Actor.GetActorLocation();
	ALootContainer* Container = Cast<ALootContainer>(&Actor);
	AMADoorActor* Door = Cast<AMADoorActor>(&Actor);
	AMABreakableWindowActor* Window = Cast<AMABreakableWindowActor>(&Actor);
	One.Kind = Door ? EKind::Door : Window ? EKind::Window : EKind::Container;
	One.bFoundSearched = Container && Container->IsLooted();
	Tracked.Add(One);

	FRecord* Record = Find(One.Kind, TagOf(Actor), One.At);
	if (!Record)
	{
		return;
	}
	Record->bUsed = true;
	const FJsonObject& Data = *Record->Data;
	if (Door)
	{
		Door->Restore(static_cast<EMADoorState>(static_cast<int32>(MASaveJson::Number(Data, TEXT("state")))),
			static_cast<float>(MASaveJson::Number(Data, TEXT("health"), Door->MaxDoorHealth)));
	}
	else if (Window)
	{
		FVector Point = One.At, Dir = -Window->GetActorForwardVector();
		MASaveJson::GetVector(Data, TEXT("point"), Point);
		MASaveJson::GetVector(Data, TEXT("dir"), Dir);
		Window->Restore(static_cast<int32>(MASaveJson::Number(Data, TEXT("seed"))), Point, Dir, MASaveJson::Flag(Data, TEXT("cleared")));
	}
	else
	{
		Container->Restore(MASaveJson::Structs<FMALootItemSlot>(Data, TEXT("items")));
	}
}

void FMASaveWorld::Settle()
{
	if (New.IsEmpty())
	{
		return;
	}
	TArray<TWeakObjectPtr<AActor>> Found = MoveTemp(New);
	New.Reset();
	for (const TWeakObjectPtr<AActor>& Weak : Found)
	{
		if (AActor* Actor = Weak.Get())
		{
			Track(*Actor);
		}
	}
}

void FMASaveWorld::DropPacks(UWorld& World)
{
	for (const TSharedPtr<FJsonObject>& Pack : SavedPacks)
	{
		FVector At;
		if (MASaveJson::GetVector(*Pack, TEXT("at"), At))
		{
			AMADroppedPack::Drop(&World, At + FVector(0.0, 0.0, 30.0), MASaveJson::Structs<FMAInventoryItem>(*Pack, TEXT("items")));
		}
	}
	SavedPacks.Reset();
}

void FMASaveWorld::Write(FJsonObject& Data)
{
	Settle();
	TArray<TSharedPtr<FJsonObject>> Out[static_cast<int32>(EKind::Num)];
	for (const FTracked& One : Tracked)
	{
		AActor* Actor = One.Actor.Get();
		if (!Actor)
		{
			continue;
		}
		TSharedPtr<FJsonObject> Change;
		auto Make = [&Change, &One, Actor]()
		{
			Change = MakeShared<FJsonObject>();
			MASaveJson::SetVector(*Change, TEXT("at"), One.At);
			if (const FString Tag = TagOf(*Actor); !Tag.IsEmpty())
			{
				Change->SetStringField(TEXT("tag"), Tag);
			}
		};
		if (const AMADoorActor* Door = Cast<AMADoorActor>(Actor))
		{
			if (!Door->IsClosed() || Door->GetDoorHealth() < Door->MaxDoorHealth)
			{
				Make();
				Change->SetNumberField(TEXT("state"), static_cast<int32>(Door->GetDoorState()));
				Change->SetNumberField(TEXT("health"), Door->GetDoorHealth());
			}
		}
		else if (const AMABreakableWindowActor* Window = Cast<AMABreakableWindowActor>(Actor))
		{
			if (Window->IsShattered())
			{
				Make();
				Change->SetNumberField(TEXT("seed"), Window->ShatterSeed);
				MASaveJson::SetVector(*Change, TEXT("point"), Window->ShatterPoint);
				MASaveJson::SetVector(*Change, TEXT("dir"), Window->ShatterDir);
				Change->SetBoolField(TEXT("cleared"), Window->AreShardsCleared());
			}
		}
		else if (const ALootContainer* Container = Cast<ALootContainer>(Actor))
		{
			if (Container->IsLooted() && !One.bFoundSearched)
			{
				Make();
				MASaveJson::SetStructs(*Change, TEXT("items"), Container->GetItems());
			}
		}
		if (Change)
		{
			Out[static_cast<int32>(One.Kind)].Add(Change);
		}
	}
	for (int32 Kind = 0; Kind < static_cast<int32>(EKind::Num); ++Kind)
	{
		for (const FRecord& Record : Records[Kind])
		{
			if (!Record.bUsed)
			{
				Out[Kind].Add(Record.Data);
			}
		}
		MASaveJson::SetObjects(Data, Fields[Kind], Out[Kind]);
	}

	TArray<TSharedPtr<FJsonObject>> Ground = SavedPacks;
	for (const TWeakObjectPtr<AActor>& Weak : Packs)
	{
		const AMADroppedPack* Pack = Cast<AMADroppedPack>(Weak.Get());
		if (Pack && !Pack->IsActorBeingDestroyed() && Pack->GetItems().Num() > 0)
		{
			const TSharedRef<FJsonObject> One = MakeShared<FJsonObject>();
			MASaveJson::SetVector(*One, TEXT("at"), Pack->GetActorLocation());
			MASaveJson::SetStructs(*One, TEXT("items"), Pack->GetItems());
			Ground.Add(One);
		}
	}
	MASaveJson::SetObjects(Data, TEXT("packs"), Ground);
}

void FMASaveWorld::Count(const FVector& At, double RadiusCm, int32& OutMatched, int32& OutUnmatchedNear, int32& OutWaiting) const
{
	OutMatched = OutUnmatchedNear = OutWaiting = 0;
	for (const TArray<FRecord>& Kind : Records)
	{
		for (const FRecord& Record : Kind)
		{
			if (Record.bUsed)
			{
				++OutMatched;
			}
			else if (FVector::Dist2D(Record.At, At) < RadiusCm)
			{
				++OutUnmatchedNear;
			}
			else
			{
				++OutWaiting;
			}
		}
	}
}
