// P367: litter on the floors of looted buildings (MACityLootedLitter.h).
#include "City/Runtime/MACityLootedLitter.h"

#include "City/Runtime/MACityInteriorLook.h"
#include "City/Runtime/MACityLibrary.h"
#include "City/Runtime/MACityLooted.h"
#include "City/Runtime/MACityRuntime.h"
#include "City/Runtime/MACityRuntimeParts.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"

namespace
{
	using MACityInteriorLook::ERoomClass;

	const TCHAR* PlaceOf(ERoomClass Class, const FString& Program)
	{
		if ((Program == TEXT("supermarket") || Program == TEXT("convenience")) && (Class == ERoomClass::Home || Class == ERoomClass::Passage))
		{
			return TEXT("market");
		}
		switch (Class)
		{
		case ERoomClass::Kitchen: return TEXT("kitchen");
		case ERoomClass::Bath: return TEXT("bath");
		case ERoomClass::Office: return TEXT("office");
		case ERoomClass::Shop: return TEXT("market");
		case ERoomClass::Store:
		case ERoomClass::Garage: return TEXT("store");
		case ERoomClass::Hospital: return TEXT("hospital");
		case ERoomClass::School: return TEXT("school");
		case ERoomClass::Passage: return TEXT("passage");
		case ERoomClass::Eatery: return TEXT("eatery");
		case ERoomClass::Guard: return TEXT("guard");
		default: return TEXT("home");
		}
	}

	/** How much of the usual litter this kind of room gets. */
	float MuchOf(const TCHAR* Place)
	{
		const FString P(Place);
		return P == TEXT("market") ? 1.4f : P == TEXT("passage") ? 0.35f : P == TEXT("bath") ? 0.5f : P == TEXT("store") ? 0.8f : 1.f;
	}

	bool Inside(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		bool bIn = false;
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			if ((Poly[I].Y > P.Y) != (Poly[J].Y > P.Y)
				&& P.X < (Poly[J].X - Poly[I].X) * (P.Y - Poly[I].Y) / (Poly[J].Y - Poly[I].Y) + Poly[I].X)
			{
				bIn = !bIn;
			}
		}
		return bIn;
	}

	double EdgeDistance(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		double Best = TNumericLimits<double>::Max();
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			const FVector2D D = Poly[I] - Poly[J];
			const double L2 = D.SizeSquared();
			const double T = L2 > 1e-9 ? FMath::Clamp(FVector2D::DotProduct(P - Poly[J], D) / L2, 0.0, 1.0) : 0.0;
			Best = FMath::Min(Best, FVector2D::Distance(P, Poly[J] + D * T));
		}
		return Best;
	}

	double AreaM2(const TArray<FVector2D>& Poly)
	{
		double Twice = 0.0;
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			Twice += Poly[J].X * Poly[I].Y - Poly[I].X * Poly[J].Y;
		}
		return FMath::Abs(Twice) * 0.5 / 10000.0;
	}

	FTransform OfBuilding(const FMACityBuilding& B)
	{
		return FTransform(FRotator(0.0, -B.RotationYDeg, 0.0), FVector(B.OriginM.X * 100.0, B.OriginM.Z * 100.0, B.OriginM.Y * 100.0));
	}
}

bool UMACityLitterSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && World->GetNetMode() != NM_DedicatedServer && Super::ShouldCreateSubsystem(Outer);
}

TStatId UMACityLitterSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMACityLitterSubsystem, STATGROUP_Tickables);
}

void UMACityLitterSubsystem::Deinitialize()
{
	Buildings.Empty();
	Made.Empty();
	Super::Deinitialize();
}

void UMACityLitterSubsystem::Drop()
{
	for (const TPair<int32, TObjectPtr<AActor>>& Pair : Made)
	{
		if (IsValid(Pair.Value))
		{
			Pair.Value->Destroy();
		}
	}
	Made.Empty();
}

void UMACityLitterSubsystem::SetCity(const FMACityLayout& Layout)
{
	Drop();
	Seed = Layout.Seed;
	Buildings.Reset();
	Radius.Reset();
	Library = LoadObject<UMACityLibrary>(nullptr, UMACityLibrary::AssetPath());
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		const FMACityLibraryEntry* Entry = B.Looted > 0 && Library ? Library->Find(B.MeshId()) : nullptr;
		if (Entry)
		{
			Buildings.Add(B);
			Radius.Add(50.f * FVector2D(Entry->FootprintWidthM, Entry->FootprintDepthM).Size());
		}
	}
	const UMACityLitterSettings* Settings = GetDefault<UMACityLitterSettings>();
	int32 Ready = 0;
	for (const FMACityLitterItem& Item : Settings->Items)
	{
		Ready += Load(Item.Mesh) ? 1 : 0;
	}
	if (Ready < Settings->Items.Num() || Settings->Items.Num() == 0)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYLITTER %d of %d litter meshes (DefaultGame.ini [/Script/MakeAlive.MACityLitterSettings], tools\\city.ps1 -Only kit)"),
			Ready, Settings->Items.Num());
	}
	UE_LOG(LogTemp, Display, TEXT("CITYLITTER looted_buildings=%d items=%d"), Buildings.Num(), Ready);
}

UStaticMesh* UMACityLitterSubsystem::Load(const TSoftObjectPtr<UStaticMesh>& Ref)
{
	const FString Key = Ref.ToString();
	if (const TObjectPtr<UStaticMesh>* Found = Meshes.Find(Key))
	{
		return *Found;
	}
	return Meshes.Add(Key, Ref.LoadSynchronous());
}

UStaticMesh* UMACityLitterSubsystem::Prop(const FString& Model)
{
	const FString Folder = GetDefault<UMACityLitterSettings>()->PropFolder;
	return Load(TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(FString::Printf(TEXT("%s/%s/%s.%s"), *Folder, *Model, *Model, *Model))));
}

void UMACityLitterSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	Since += DeltaTime;
	if (Since < 0.4f)
	{
		return;
	}
	Since = 0.f;
	const UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(GetWorld());
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Runtime || !Player || !Library)
	{
		return;
	}
	if (!Runtime->IsSpawned())
	{
		Drop(); // the city was cleared
		return;
	}
	FVector View;
	FRotator Look;
	Player->GetPlayerViewPoint(View, Look);
	const double Near = GetDefault<UMACityLitterSettings>()->NearM * 100.0;
	TArray<TPair<double, int32>> Wanted;
	for (int32 I = 0; I < Buildings.Num(); ++I)
	{
		const FMACityBuilding& B = Buildings[I];
		const double Away = FVector2D::Distance(FVector2D(View), FVector2D(B.OriginM.X * 100.0, B.OriginM.Z * 100.0)) - Radius[I];
		if (Away < Near && !Made.Contains(I))
		{
			Wanted.Emplace(Away, I);
		}
		else if (Away > Near + 1500.0 && Made.Contains(I))
		{
			if (AActor* Actor = Made.FindAndRemoveChecked(I))
			{
				Actor->Destroy();
			}
		}
	}
	// the nearest first, two a turn: no hitch on arriving in a dense street
	Wanted.Sort([](const TPair<double, int32>& A, const TPair<double, int32>& B) { return A.Key < B.Key; });
	for (int32 N = 0; N < Wanted.Num() && N < 2; ++N)
	{
		const int32 I = Wanted[N].Value;
		int32 Count = 0;
		Made.Add(I, Make(Buildings[I], *Library->Find(Buildings[I].MeshId()), Count));
		UE_LOG(LogTemp, Display, TEXT("CITYLITTER %s %s level=%d items=%d"), *Buildings[I].Id, *Buildings[I].MeshId(), Buildings[I].Looted, Count);
	}
}

AActor* UMACityLitterSubsystem::Make(const FMACityBuilding& B, const FMACityLibraryEntry& Entry, int32& OutCount)
{
	const UMACityLitterSettings* Settings = GetDefault<UMACityLitterSettings>();
	const FTransform Building = OfBuilding(B);
	const uint32 RoomSeed = MACityLooted::RoomSeed(Seed, B.Id);
	const double Storey = Entry.FloorHeightM > 0.f ? Entry.FloorHeightM * 100.0 : 330.0;
	const double Ground = Entry.GroundHeightM > 0.f ? Entry.GroundHeightM * 100.0 : Storey;
	TMap<UStaticMesh*, TArray<FTransform>> Placed;
	const auto WantedIn = [&](int32 R) -> int32
	{
		const FMACityLibraryRoom& Room = Entry.Rooms[R];
		if (Room.Polygon.Num() < 3 || Room.Kind == TEXT("stair") || Room.Floor < 0)
		{
			return 0;
		}
		const int32 Level = MACityLooted::RoomLevel(B.Looted, RoomSeed, R);
		const float Per = Settings->Density.IsValidIndex(Level) ? Settings->Density[Level] : 0.f;
		const TCHAR* Place = PlaceOf(MACityInteriorLook::ClassOf(Room.Kind, Entry.Program), Entry.Program);
		return FMath::Min(FMath::RoundToInt(Per * MuchOf(Place) * AreaM2(Room.Polygon)), Settings->MaxPerRoom);
	};
	// A building over its limit is thinned alike everywhere, so its upper floors are not left bare.
	int32 All = 0;
	for (int32 R = 0; R < Entry.Rooms.Num(); ++R)
	{
		All += WantedIn(R);
	}
	const float Thin = All > Settings->MaxPerBuilding ? float(Settings->MaxPerBuilding) / All : 1.f;
	for (int32 R = 0; R < Entry.Rooms.Num() && OutCount < Settings->MaxPerBuilding; ++R)
	{
		const FMACityLibraryRoom& Room = Entry.Rooms[R];
		if (Room.Polygon.Num() < 3 || Room.Kind == TEXT("stair") || Room.Floor < 0)
		{
			continue;
		}
		const int32 Level = MACityLooted::RoomLevel(B.Looted, RoomSeed, R);
		const TCHAR* Place = PlaceOf(MACityInteriorLook::ClassOf(Room.Kind, Entry.Program), Entry.Program);
		TArray<const FMACityLitterItem*> Pool;
		float Total = 0.f;
		for (const FMACityLitterItem& Item : Settings->Items)
		{
			TArray<FString> Places;
			Item.Places.ParseIntoArray(Places, TEXT(","), true);
			if (Level >= Item.MinLevel && Places.Contains(Place))
			{
				Pool.Add(&Item);
				Total += Item.Weight;
			}
		}
		const int32 Want = FMath::RoundToInt(WantedIn(R) * Thin);
		if (Want <= 0 || Total <= 0.f)
		{
			continue;
		}
		const double Floor = Room.Floor == 0 ? 0.0 : Ground + (Room.Floor - 1) * Storey;

		// what stands on this floor, as boxes in building space
		TArray<TPair<FBox, FTransform>> Stands;
		for (int32 F = 0; F < Entry.Furniture.Num(); ++F)
		{
			const FMACityLibraryFurniture& Piece = Entry.Furniture[F];
			if (Piece.Room != Room.Id)
			{
				continue;
			}
			UStaticMesh* Mesh = Prop(Piece.Model);
			if (!Mesh)
			{
				continue;
			}
			FTransform World = FTransform(FRotator(0.0, Piece.Yaw, 0.0), Piece.At) * Building;
			MACityLooted::Disturb(World, Seed, B, Entry, F, Mesh);
			const FTransform Local = World.GetRelativeTransform(Building);
			const FBox Box = Mesh->GetBoundingBox();
			if (Box.TransformBy(Local).Min.Z < Floor + 40.0) // what hangs on a wall covers no floor
			{
				Stands.Emplace(Box, Local);
			}
		}
		FBox2D Bounds(ForceInit);
		for (const FVector2D& P : Room.Polygon)
		{
			Bounds += P;
		}
		FRandomStream Stream(static_cast<int32>(MACityLooted::Hash(Seed, B.Id, 5000 + R)));
		const auto Anywhere = [&Stream, &Bounds]()
		{
			return FVector2D(Stream.FRandRange(Bounds.Min.X, Bounds.Max.X), Stream.FRandRange(Bounds.Min.Y, Bounds.Max.Y));
		};
		TArray<FVector2D> Heaps;
		for (int32 H = 0; H <= Want / 12; ++H)
		{
			Heaps.Add(Anywhere());
		}
		for (int32 N = 0, Tries = 0; N < Want && Tries < Want * 8 && OutCount < Settings->MaxPerBuilding; ++Tries)
		{
			// a weighted pick first, so a room that rejects many spots still draws the same things
			float Pick = Stream.FRand() * Total;
			const FMACityLitterItem* Item = Pool.Last();
			for (const FMACityLitterItem* Candidate : Pool)
			{
				Pick -= Candidate->Weight;
				if (Pick < 0.f)
				{
					Item = Candidate;
					break;
				}
			}
			FVector2D At = Anywhere();
			if (Stream.FRand() < 0.5f)
			{
				const FVector2D& Heap = Heaps[Stream.RandRange(0, Heaps.Num() - 1)];
				At = Heap + FVector2D(Stream.FRandRange(-60.f, 60.f), Stream.FRandRange(-60.f, 60.f));
			}
			const float Yaw = Stream.FRandRange(0.f, 360.f);
			const float Size = Stream.FRandRange(0.9f, 1.12f);
			UStaticMesh* Mesh = Load(Item->Mesh);
			if (!Mesh)
			{
				continue;
			}
			const FBox Box = Mesh->GetBoundingBox();
			const double Half = 0.5 * FMath::Max(Box.GetSize().X, Box.GetSize().Y) * Size;
			if (!Inside(At, Room.Polygon) || EdgeDistance(At, Room.Polygon) < Half * 0.8 + 5.0)
			{
				continue;
			}
			// never in a doorway
			bool bClear = true;
			for (const FMACityLibraryDoor& Door : Entry.Doors)
			{
				if (FMath::Abs(Door.Position.Z - Floor) < 250.0
					&& FVector2D::Distance(At, FVector2D(Door.Position)) < FMath::Max(85.0, Door.Width * 0.5 + 45.0) + Half)
				{
					bClear = false;
					break;
				}
			}
			for (const TPair<FBox, FTransform>& Stand : Stands)
			{
				if (!bClear)
				{
					break;
				}
				const FVector In = Stand.Value.InverseTransformPosition(FVector(At.X, At.Y, Floor + 1.0));
				const FBox Around = Stand.Key.ExpandBy(FVector(Half * 0.6 + 3.0, Half * 0.6 + 3.0, 0.0));
				// a tipped piece's floor side is another of its faces: test all three axes, loosely upward
				bClear = !(In.X > Around.Min.X && In.X < Around.Max.X && In.Y > Around.Min.Y && In.Y < Around.Max.Y
					&& In.Z > Around.Min.Z - 10.0 && In.Z < Around.Max.Z + 10.0);
			}
			if (!bClear)
			{
				continue;
			}
			// lifted a hair, and unevenly, so flat things do not flicker against the floor or each other
			const FVector Spot(At.X, At.Y, Floor + 0.3 + Stream.FRandRange(0.f, 0.9f));
			Placed.FindOrAdd(Mesh).Add(FTransform(FRotator(0.f, Yaw, 0.f), Spot, FVector(Size)) * Building);
			++N;
			++OutCount;
		}
	}
	if (Placed.Num() == 0)
	{
		return nullptr;
	}
	AActor* Actor = MACityParts::SpawnStageActor(GetWorld());
	if (!Actor)
	{
		return nullptr;
	}
	for (const TPair<UStaticMesh*, TArray<FTransform>>& Pair : Placed)
	{
		const FVector Extent = Pair.Key->GetBoundingBox().GetSize();
		const bool bShadow = Extent.Z > 25.0;
		if (UHierarchicalInstancedStaticMeshComponent* Comp = MACityParts::MakeHism(Actor,
			FString::Printf(TEXT("Litter_%s"), *Pair.Key->GetName()), Pair.Key, TEXT("NoCollision"), true, bShadow))
		{
			Comp->SetCanEverAffectNavigation(false);
			Comp->SetCullDistances(0, Extent.GetMax() < 14.0 ? 2200 : 4500);
			Comp->AddInstances(Pair.Value, false, false, false);
		}
	}
	return Actor;
}
