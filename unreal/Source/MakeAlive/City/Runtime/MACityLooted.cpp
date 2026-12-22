// P367: the five looted levels (MACityLooted.h).
#include "City/Runtime/MACityLooted.h"

#include "City/Generate/MACityLayout.h"
#include "City/Runtime/MACityInteriorLook.h"
#include "City/Runtime/MACityLibrary.h"
#include "City/Runtime/MACityLootedLitter.h"
#include "Items/Loot.h"

#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Crc.h"
#include "Misc/Parse.h"

namespace
{
	TAutoConsoleVariable<int32> CVarLootedForce(TEXT("MA.City.LootedForce"), -1,
		TEXT("P367: every building of the next city is this looted level (0..4); -1 = by seed."), ECVF_Default);

	uint32 Mix(uint32 H)
	{
		H ^= H >> 16;
		H *= 0x7feb352du;
		H ^= H >> 15;
		H *= 0x846ca68bu;
		H ^= H >> 16;
		return H;
	}

	float Unit(uint32 H) { return static_cast<float>(H & 0xffffff) / static_cast<float>(0x1000000); }

	int32 Forced()
	{
		int32 Level = -1;
		if (!FParse::Value(FCommandLine::Get(), TEXT("MALootedForce="), Level))
		{
			Level = CVarLootedForce.GetValueOnGameThread();
		}
		return Level < 0 ? -1 : FMath::Min(Level, MACityLooted::Levels - 1);
	}

	float At(const TArray<float>& Values, int32 Level) { return Values.IsValidIndex(Level) ? Values[Level] : 0.f; }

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
}

uint32 MACityLooted::Hash(int32 CitySeed, const FString& BuildingId, uint32 Salt)
{
	const uint32 Id = FCrc::StrCrc32(*BuildingId);
	return Mix(Mix(Id ^ static_cast<uint32>(CitySeed) * 2654435761u) ^ (Salt * 83492791u + 0x9e3779b9u));
}

uint32 MACityLooted::RoomSeed(int32 CitySeed, const FString& BuildingId)
{
	return Hash(CitySeed, BuildingId, 101) & 0xffffu;
}

int32 MACityLooted::RoomLevel(int32 BuildingLevel, uint32 Seed, int32 RoomIndex)
{
	// the same integer mix as the interior shader (tools/P367_Interiors_WaveOne/make_kit.py)
	const float F = static_cast<float>(Mix(Seed * 73856093u ^ static_cast<uint32>(RoomIndex) * 19349663u) & 0xffffu) / 65536.f;
	if (BuildingLevel <= 0)
	{
		return 0; // a tidy building is tidy throughout
	}
	const int32 Step = F < 0.15f ? -1 : (F > 0.85f ? 1 : 0);
	return FMath::Clamp(BuildingLevel + Step, 0, Levels - 1);
}

void MACityLooted::Assign(FMACityLayout& Layout)
{
	const UMACityLootedSettings* Settings = GetDefault<UMACityLootedSettings>();
	const UMACityLibrary* Library = LoadObject<UMACityLibrary>(nullptr, UMACityLibrary::AssetPath());
	if (Settings->Weights.Num() == 0)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYLOOTED no weights in DefaultGame.ini [/Script/MakeAlive.MACityLootedSettings]: every building stays at 0"));
		return;
	}
	const int32 Force = Forced();
	for (FMACityBuilding& B : Layout.Buildings)
	{
		if (Force >= 0)
		{
			B.Looted = Force;
			continue;
		}
		const FMACityLibraryEntry* Entry = Library ? Library->Find(B.MeshId()) : nullptr;
		FString Type = Entry && !Entry->Program.IsEmpty() ? Entry->Program : (Entry ? Entry->Use : B.Use);
		const FMACityLootedWeights* Row = Settings->Weights.FindByPredicate(
			[&Type](const FMACityLootedWeights& W) { return W.Type == Type; });
		if (!Row)
		{
			Row = Settings->Weights.FindByPredicate([](const FMACityLootedWeights& W) { return W.Type == TEXT("default"); });
		}
		if (!Row)
		{
			UE_LOG(LogTemp, Error, TEXT("CITYLOOTED no weights for '%s' and no 'default' row"), *Type);
			continue;
		}
		const FMACityLootedDistrict* District = Settings->Districts.FindByPredicate(
			[&B](const FMACityLootedDistrict& D) { return D.District == B.WorldDistrict; });
		const float Tilt = District ? District->Tilt : 1.f;
		float W[Levels] = { Row->L0, Row->L25, Row->L50, Row->L75, Row->L100 };
		float Sum = 0.f;
		for (int32 I = 0; I < Levels; ++I)
		{
			W[I] = FMath::Max(0.f, W[I]) * FMath::Pow(Tilt, static_cast<float>(I - 2));
			Sum += W[I];
		}
		float Pick = Unit(Hash(Layout.Seed, B.Id, 7)) * Sum;
		B.Looted = Levels - 1;
		for (int32 I = 0; I < Levels; ++I)
		{
			Pick -= W[I];
			if (Pick < 0.f)
			{
				B.Looted = I;
				break;
			}
		}
	}
	int32 N[Levels];
	Count(Layout, N);
	uint32 Digest = 0;
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		Digest = FCrc::MemCrc32(&B.Looted, sizeof(B.Looted), FCrc::StrCrc32(*B.Id, Digest));
	}
	UE_LOG(LogTemp, Display, TEXT("CITYLOOTED seed=%d buildings=%d l0=%d l25=%d l50=%d l75=%d l100=%d forced=%d hash=%08x"),
		Layout.Seed, Layout.Buildings.Num(), N[0], N[1], N[2], N[3], N[4], Force, Digest);
}

void MACityLooted::Count(const FMACityLayout& Layout, int32 (&Out)[Levels])
{
	FMemory::Memzero(Out, sizeof(Out));
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		++Out[FMath::Clamp(B.Looted, 0, Levels - 1)];
	}
}

void MACityLooted::Apply(UWorld* World, FMACityLayout& Layout, const TArray<TObjectPtr<AActor>>& Spawned)
{
	Assign(Layout);
	MACityInteriorLook::Dress(World, Layout, Spawned);
	if (UMACityLitterSubsystem* Litter = World ? World->GetSubsystem<UMACityLitterSubsystem>() : nullptr)
	{
		Litter->SetCity(Layout);
	}
}

void MACityLooted::Disturb(FTransform& World, int32 CitySeed, const FMACityBuilding& B,
	const FMACityLibraryEntry& Entry, int32 ItemIndex, const UStaticMesh* Mesh)
{
	if (B.Looted < 2 || !Mesh || !Entry.Furniture.IsValidIndex(ItemIndex))
	{
		return;
	}
	const UMACityLootedSettings* Settings = GetDefault<UMACityLootedSettings>();
	const FMACityLibraryFurniture& F = Entry.Furniture[ItemIndex];
	const int32 RoomIndex = Entry.Rooms.IndexOfByPredicate([&F](const FMACityLibraryRoom& R) { return R.Id == F.Room; });
	if (RoomIndex == INDEX_NONE)
	{
		return;
	}
	const int32 Level = RoomLevel(B.Looted, RoomSeed(CitySeed, B.Id), RoomIndex);
	if (Level < 3 || !Settings->Tippable.ContainsByPredicate([&F](const FString& Part) { return F.Model.Contains(Part); }))
	{
		return;
	}
	// never into a doorway
	for (const FMACityLibraryDoor& Door : Entry.Doors)
	{
		if (FMath::Abs(Door.Position.Z - F.At.Z) < 250.0 && FVector2D::Distance(FVector2D(Door.Position), FVector2D(F.At)) < 140.0)
		{
			return;
		}
	}
	const TArray<FVector2D>& Room = Entry.Rooms[RoomIndex].Polygon;
	const FTransform Building(FRotator(0.0, -B.RotationYDeg, 0.0),
		FVector(B.OriginM.X * 100.0, B.OriginM.Z * 100.0, B.OriginM.Y * 100.0));
	const FBox Local = Mesh->GetBoundingBox();
	const auto Fits = [&Room, &Building, &Local](const FTransform& T)
	{
		const FBox Box = Local.TransformBy(T);
		for (const FVector& Corner : { FVector(Box.Min.X, Box.Min.Y, 0), FVector(Box.Max.X, Box.Min.Y, 0),
			FVector(Box.Max.X, Box.Max.Y, 0), FVector(Box.Min.X, Box.Max.Y, 0) })
		{
			const FVector InBuilding = Building.InverseTransformPosition(FVector(Corner.X, Corner.Y, Box.Min.Z));
			if (!Inside(FVector2D(InBuilding), Room))
			{
				return false;
			}
		}
		return true;
	};
	FRandomStream Stream(static_cast<int32>(Hash(CitySeed, B.Id, 1000 + ItemIndex)));
	const FVector Centre = World.TransformPosition(Local.GetCenter());
	const double Base = Local.TransformBy(World).Min.Z;
	const auto Placed = [&Local, &Centre, Base](const FQuat& Turn, const FVector2D& Shift)
	{
		const FBox Turned = Local.TransformBy(FTransform(Turn));
		return FTransform(Turn, FVector(Centre.X + Shift.X - Turned.GetCenter().X, Centre.Y + Shift.Y - Turned.GetCenter().Y,
			Base - Turned.Min.Z));
	};
	const float Yaw = Stream.FRandRange(15.f, 75.f) * (Stream.FRand() < 0.5f ? -1.f : 1.f);
	const FVector2D Shift(Stream.FRandRange(-25.f, 25.f), Stream.FRandRange(-25.f, 25.f));
	const FQuat Turned = FQuat(FVector::UpVector, FMath::DegreesToRadians(Yaw)) * World.GetRotation();
	const bool bTip = Stream.FRand() < At(Settings->TipShare, Level);
	if (bTip)
	{
		for (const float Side : { 90.f, -90.f })
		{
			const FTransform Down = Placed(Turned * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Side)), Shift);
			if (Fits(Down))
			{
				World = Down;
				return;
			}
		}
	}
	const FTransform Shoved = Placed(Turned, Shift);
	if (Fits(Shoved))
	{
		World = Shoved;
	}
}

void MACityLooted::ApplyToContainer(ALootContainer& Container, int32 CitySeed, const FMACityBuilding& B, int32 ItemIndex)
{
	if (!Container.HasAuthority())
	{
		return;
	}
	const UMACityLootedSettings* Settings = GetDefault<UMACityLootedSettings>();
	const int32 Level = FMath::Clamp(B.Looted, 0, Levels - 1);
	if (Unit(Hash(CitySeed, B.Id, 2000 + ItemIndex)) < At(Settings->SearchedShare, Level))
	{
		Container.SetAlreadyLooted();
	}
	else if (Settings->KeepShare.IsValidIndex(Level))
	{
		Container.LootKeep = Settings->KeepShare[Level];
	}
}
