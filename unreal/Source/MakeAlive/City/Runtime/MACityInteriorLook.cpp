// P367: room surfaces on the library buildings (MACityInteriorLook.h).
#include "City/Runtime/MACityInteriorLook.h"

#include "City/Generate/MACityLayout.h"
#include "City/Runtime/MACityLibrary.h"
#include "City/Runtime/MACityLooted.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "TextureResource.h"

using MACityInteriorLook::ERoomClass;

namespace
{
	TAutoConsoleVariable<int32> CVarInteriors(TEXT("MA.City.Interiors"), 1,
		TEXT("P367: 1 = rooms have their own surfaces; 0 = as the facade code leaves them. Read when a city spawns."),
		ECVF_Default);

	constexpr double CellCm = 20.0;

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

	struct FRoomMap
	{
		UTexture2D* Texture = nullptr;
		FLinearColor Origin; // x0, y0, cell cm, 0
		FLinearColor Size;   // cells across, cells down, floor tiles across, floor tiles down
		FLinearColor Storeys; // ground storey cm, upper storey cm, floors, 0
	};

	/** One texel per 20 cm per floor, the floors side by side: R = room class, G = room index, 0 = not a room. */
	FRoomMap MakeRoomMap(const FMACityLibraryEntry& Entry)
	{
		FRoomMap Out;
		FBox2D Bounds(ForceInit);
		int32 Floors = FMath::Max(1, Entry.Floors);
		for (const FMACityLibraryRoom& Room : Entry.Rooms)
		{
			for (const FVector2D& P : Room.Polygon)
			{
				Bounds += P;
			}
			Floors = FMath::Max(Floors, Room.Floor + 1);
		}
		if (!Bounds.bIsValid)
		{
			return Out;
		}
		const FVector2D Origin = Bounds.Min - FVector2D(2 * CellCm);
		const FVector2D Extent = Bounds.Max - Origin + FVector2D(2 * CellCm);
		const int32 W = FMath::CeilToInt(Extent.X / CellCm);
		const int32 H = FMath::CeilToInt(Extent.Y / CellCm);
		const int32 Cols = FMath::CeilToInt(FMath::Sqrt(static_cast<float>(Floors)));
		const int32 Rows = FMath::DivideAndRoundUp(Floors, Cols);
		const int32 TexW = W * Cols;
		const int32 TexH = H * Rows;
		if (TexW > 8192 || TexH > 8192)
		{
			UE_LOG(LogTemp, Error, TEXT("CITYINTERIOR %s: room map %d x %d is too large"), *Entry.BuildingId, TexW, TexH);
			return Out;
		}
		TArray<FColor> Cells;
		Cells.Init(FColor(0, 0, 0, 255), TexW * TexH);
		const auto Index = [&](int32 Floor, int32 X, int32 Y) { return (Floor / Cols * H + Y) * TexW + Floor % Cols * W + X; };
		for (int32 R = 0; R < Entry.Rooms.Num(); ++R)
		{
			const FMACityLibraryRoom& Room = Entry.Rooms[R];
			if (Room.Polygon.Num() < 3 || Room.Floor < 0)
			{
				continue;
			}
			FBox2D Box(ForceInit);
			for (const FVector2D& P : Room.Polygon)
			{
				Box += P;
			}
			const FColor Value(static_cast<uint8>(MACityInteriorLook::ClassOf(Room.Kind, Entry.Program)), static_cast<uint8>(R & 255), 0, 255);
			for (int32 Y = FMath::Max(0, FMath::FloorToInt((Box.Min.Y - Origin.Y) / CellCm)); Y < H && Origin.Y + Y * CellCm < Box.Max.Y; ++Y)
			{
				for (int32 X = FMath::Max(0, FMath::FloorToInt((Box.Min.X - Origin.X) / CellCm)); X < W && Origin.X + X * CellCm < Box.Max.X; ++X)
				{
					if (Inside(Origin + FVector2D(X + 0.5, Y + 0.5) * CellCm, Room.Polygon))
					{
						Cells[Index(Room.Floor, X, Y)] = Value;
					}
				}
			}
		}
		// A wall's face can fall into a cell whose middle is just outside its room: grow rooms by one cell, but never
		// into the outer wall, where the facade is.
		const TArray<FColor> Before = Cells;
		for (int32 F = 0; F < Floors; ++F)
		{
			for (int32 Y = 1; Y < H - 1; ++Y)
			{
				for (int32 X = 1; X < W - 1; ++X)
				{
					if (Before[Index(F, X, Y)].R != 0)
					{
						continue;
					}
					const FVector2D Middle = Origin + FVector2D(X + 0.5, Y + 0.5) * CellCm;
					if (Entry.Footprint.Num() >= 3 && (!Inside(Middle, Entry.Footprint) || EdgeDistance(Middle, Entry.Footprint) < 25.0))
					{
						continue;
					}
					static const FIntPoint Around[] = { {1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {-1, -1}, {1, -1}, {-1, 1} };
					for (const FIntPoint& D : Around)
					{
						const FColor& Near = Before[Index(F, X + D.X, Y + D.Y)];
						if (Near.R != 0)
						{
							Cells[Index(F, X, Y)] = Near;
							break;
						}
					}
				}
			}
		}
		UTexture2D* Texture = UTexture2D::CreateTransient(TexW, TexH, PF_B8G8R8A8);
		if (!Texture)
		{
			return Out;
		}
		Texture->SRGB = false;
		Texture->Filter = TF_Nearest;
		Texture->AddressX = TA_Clamp;
		Texture->AddressY = TA_Clamp;
		FTexture2DMipMap& Mip = Texture->GetPlatformData()->Mips[0];
		FMemory::Memcpy(Mip.BulkData.Lock(LOCK_READ_WRITE), Cells.GetData(), Cells.Num() * sizeof(FColor));
		Mip.BulkData.Unlock();
		Texture->UpdateResource();
		Out.Texture = Texture;
		Out.Origin = FLinearColor(Origin.X, Origin.Y, CellCm, 0.f);
		Out.Size = FLinearColor(W, H, Cols, Rows);
		const float Storey = Entry.FloorHeightM > 0.f ? Entry.FloorHeightM * 100.f : 330.f;
		Out.Storeys = FLinearColor(Entry.GroundHeightM > 0.f ? Entry.GroundHeightM * 100.f : Storey, Storey, Floors, 0.f);
		return Out;
	}

	bool IsShellSlot(const FName& SlotName)
	{
		const FString Name = SlotName.ToString().ToLower();
		return !Name.Contains(TEXT("glass")) && !Name.Contains(TEXT("pane")) && !Name.Contains(TEXT("metal"))
			&& !Name.Contains(TEXT("frame"));
	}
}

MACityInteriorLook::ERoomClass MACityInteriorLook::ClassOf(const FString& Kind, const FString& Program)
{
	static const TMap<FString, ERoomClass> ByKind = {
		{ TEXT("living"), ERoomClass::Home }, { TEXT("bedroom"), ERoomClass::Home }, { TEXT("hall"), ERoomClass::Home },
		{ TEXT("single"), ERoomClass::Home }, { TEXT("linen"), ERoomClass::Home },
		{ TEXT("kitchen"), ERoomClass::Kitchen }, { TEXT("prep"), ERoomClass::Kitchen }, { TEXT("dishwash"), ERoomClass::Kitchen },
		{ TEXT("cold_storage"), ERoomClass::Kitchen }, { TEXT("coffee_station"), ERoomClass::Kitchen }, { TEXT("laundry"), ERoomClass::Kitchen },
		{ TEXT("bathroom"), ERoomClass::Bath }, { TEXT("toilet"), ERoomClass::Bath }, { TEXT("toilet_boys"), ERoomClass::Bath },
		{ TEXT("toilet_girls"), ERoomClass::Bath }, { TEXT("restroom"), ERoomClass::Bath }, { TEXT("shower_block"), ERoomClass::Bath },
		{ TEXT("office"), ERoomClass::Office }, { TEXT("office_open"), ERoomClass::Office }, { TEXT("meeting"), ERoomClass::Office },
		{ TEXT("chief_office"), ERoomClass::Office }, { TEXT("records"), ERoomClass::Office }, { TEXT("reception"), ERoomClass::Office },
		{ TEXT("briefing"), ERoomClass::Office }, { TEXT("briefing_room"), ERoomClass::Office }, { TEXT("bullpen"), ERoomClass::Office },
		{ TEXT("interview"), ERoomClass::Office }, { TEXT("radio_room"), ERoomClass::Office }, { TEXT("staff_room"), ERoomClass::Office },
		{ TEXT("sergeant_room"), ERoomClass::Office }, { TEXT("operations_room"), ERoomClass::Office }, { TEXT("staff_rest"), ERoomClass::Office },
		{ TEXT("break_room"), ERoomClass::Office }, { TEXT("customer_service"), ERoomClass::Office }, { TEXT("waiting"), ERoomClass::Office },
		{ TEXT("shop"), ERoomClass::Shop }, { TEXT("sales_floor"), ERoomClass::Shop }, { TEXT("checkout"), ERoomClass::Shop },
		{ TEXT("produce"), ERoomClass::Shop }, { TEXT("bakery"), ERoomClass::Shop },
		{ TEXT("storage"), ERoomClass::Store }, { TEXT("back_room"), ERoomClass::Store }, { TEXT("stockroom"), ERoomClass::Store },
		{ TEXT("plant"), ERoomClass::Store }, { TEXT("janitor"), ERoomClass::Store }, { TEXT("workshop"), ERoomClass::Store },
		{ TEXT("loading"), ERoomClass::Store }, { TEXT("computer_room"), ERoomClass::Office },
		{ TEXT("ward"), ERoomClass::Hospital }, { TEXT("nurse_station"), ERoomClass::Hospital }, { TEXT("nurse"), ERoomClass::Hospital },
		{ TEXT("exam"), ERoomClass::Hospital }, { TEXT("operating_room"), ERoomClass::Hospital }, { TEXT("scrub_room"), ERoomClass::Hospital },
		{ TEXT("medical_bay"), ERoomClass::Hospital }, { TEXT("icu"), ERoomClass::Hospital }, { TEXT("triage"), ERoomClass::Hospital },
		{ TEXT("imaging"), ERoomClass::Hospital }, { TEXT("morgue"), ERoomClass::Hospital }, { TEXT("pharmacy"), ERoomClass::Hospital },
		{ TEXT("recovery"), ERoomClass::Hospital },
		{ TEXT("classroom"), ERoomClass::School }, { TEXT("library"), ERoomClass::School }, { TEXT("science_lab"), ERoomClass::School },
		{ TEXT("gym"), ERoomClass::School }, { TEXT("canteen"), ERoomClass::School },
		{ TEXT("corridor"), ERoomClass::Passage }, { TEXT("stair"), ERoomClass::Passage }, { TEXT("entry"), ERoomClass::Passage },
		{ TEXT("entrance"), ERoomClass::Passage },
		{ TEXT("dining"), ERoomClass::Eatery }, { TEXT("seating"), ERoomClass::Eatery }, { TEXT("counter"), ERoomClass::Eatery },
		{ TEXT("cell"), ERoomClass::Guard }, { TEXT("armory"), ERoomClass::Guard }, { TEXT("weapons_vault"), ERoomClass::Guard },
		{ TEXT("ammo_store"), ERoomClass::Guard }, { TEXT("issue_counter"), ERoomClass::Guard }, { TEXT("evidence"), ERoomClass::Guard },
		{ TEXT("booking"), ERoomClass::Guard }, { TEXT("holding_corridor"), ERoomClass::Guard }, { TEXT("guard_room"), ERoomClass::Guard },
		{ TEXT("security"), ERoomClass::Guard }, { TEXT("dormitory"), ERoomClass::Guard }, { TEXT("locker_room"), ERoomClass::Guard },
		{ TEXT("mess_hall"), ERoomClass::Guard },
		{ TEXT("garage"), ERoomClass::Garage },
		// the rooms of P370's programs
		{ TEXT("hotel_room"), ERoomClass::Home }, { TEXT("motel_room"), ERoomClass::Home },
		{ TEXT("parking_deck"), ERoomClass::Garage }, { TEXT("repair_bay"), ERoomClass::Garage }, { TEXT("engine_bay"), ERoomClass::Garage },
		{ TEXT("factory_floor"), ERoomClass::Garage }, { TEXT("machine_shop"), ERoomClass::Garage }, { TEXT("warehouse_floor"), ERoomClass::Garage },
		{ TEXT("site_floor"), ERoomClass::Garage }, { TEXT("barn_floor"), ERoomClass::Garage },
		{ TEXT("tool_store"), ERoomClass::Store }, { TEXT("parts_store"), ERoomClass::Store }, { TEXT("stock_room"), ERoomClass::Store },
		{ TEXT("keg_room"), ERoomClass::Store }, { TEXT("gear_room"), ERoomClass::Store }, { TEXT("tack_room"), ERoomClass::Store },
		{ TEXT("hardware_floor"), ERoomClass::Store }, { TEXT("control_room"), ERoomClass::Store }, { TEXT("projection_room"), ERoomClass::Store },
		{ TEXT("dispensary"), ERoomClass::Hospital },
		{ TEXT("loading_office"), ERoomClass::Office }, { TEXT("site_office"), ERoomClass::Office }, { TEXT("motel_office"), ERoomClass::Office },
		{ TEXT("records_office"), ERoomClass::Office }, { TEXT("watch_room"), ERoomClass::Office }, { TEXT("booth"), ERoomClass::Office },
		{ TEXT("council_chamber"), ERoomClass::Office }, { TEXT("waiting_room"), ERoomClass::Office },
		{ TEXT("lobby"), ERoomClass::Passage }, { TEXT("hotel_lobby"), ERoomClass::Passage }, { TEXT("narthex"), ERoomClass::Passage },
		{ TEXT("vestry"), ERoomClass::Passage }, { TEXT("nave"), ERoomClass::Passage }, { TEXT("civic_hall"), ERoomClass::Passage },
		{ TEXT("banking_hall"), ERoomClass::Passage }, { TEXT("foyer"), ERoomClass::Passage }, { TEXT("auditorium"), ERoomClass::Passage },
		{ TEXT("clothes_floor"), ERoomClass::Shop }, { TEXT("fitting_room"), ERoomClass::Shop }, { TEXT("fuel_shop"), ERoomClass::Shop },
		{ TEXT("pharmacy_floor"), ERoomClass::Shop }, { TEXT("laundry_floor"), ERoomClass::Shop }, { TEXT("gun_shop_floor"), ERoomClass::Shop },
		{ TEXT("diner_floor"), ERoomClass::Eatery }, { TEXT("bar_room"), ERoomClass::Eatery }, { TEXT("mess"), ERoomClass::Eatery },
		{ TEXT("library_hall"), ERoomClass::School }, { TEXT("stacks"), ERoomClass::School }, { TEXT("reading_room"), ERoomClass::School },
		{ TEXT("gym_floor"), ERoomClass::School },
		{ TEXT("changing_room"), ERoomClass::Bath },
		{ TEXT("bank_vault"), ERoomClass::Guard }, { TEXT("gun_store"), ERoomClass::Guard }, { TEXT("gunsmith"), ERoomClass::Guard },
	};
	const ERoomClass* Found = ByKind.Find(Kind);
	ERoomClass Class = Found ? *Found : ERoomClass::Home;
	// a hospital's halls and waiting rooms are hospital; a shop's "hall" is not a home
	if (Program == TEXT("hospital") && (Class == ERoomClass::Home || Class == ERoomClass::Passage || Kind == TEXT("waiting")
		|| Kind == TEXT("reception")))
	{
		Class = ERoomClass::Hospital;
	}
	else if (!Program.IsEmpty() && Kind == TEXT("hall"))
	{
		Class = ERoomClass::Passage;
	}
	return Class;
}

bool MACityInteriorLook::IsInteriorSlot(const FStaticMaterial& Slot)
{
	static const FName Wall(TEXT("interior_wall")), Floor(TEXT("floor"));
	return Slot.MaterialSlotName == Wall || Slot.MaterialSlotName == Floor;
}

void MACityInteriorLook::Dress(UWorld* World, const FMACityLayout& Layout, const TArray<TObjectPtr<AActor>>& Spawned)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	if (CVarInteriors.GetValueOnGameThread() == 0 || FParse::Param(FCommandLine::Get(), TEXT("MAInteriorsOff")))
	{
		UE_LOG(LogTemp, Display, TEXT("CITYINTERIOR off"));
		return;
	}
	const UMACityInteriorSettings* Settings = GetDefault<UMACityInteriorSettings>();
	UMaterialInterface* Shell = Settings->Shell.LoadSynchronous();
	const UMACityLibrary* Library = LoadObject<UMACityLibrary>(nullptr, UMACityLibrary::AssetPath());
	if (!Shell || !Library)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYINTERIOR no %s (%s): rooms keep the facade's look"),
			Shell ? TEXT("city library") : TEXT("shell material"), *Settings->Shell.ToString());
		return;
	}
	const double Start = FPlatformTime::Seconds();
	TMap<FIntVector, int32> ByPlace;
	const auto Place = [](const FVector& Cm)
	{
		return FIntVector(FMath::RoundToInt(Cm.X / 10.0), FMath::RoundToInt(Cm.Y / 10.0), FMath::RoundToInt(Cm.Z / 10.0));
	};
	for (int32 I = 0; I < Layout.Buildings.Num(); ++I)
	{
		const FVector& M = Layout.Buildings[I].OriginM;
		ByPlace.Add(Place(FVector(M.X * 100.0, M.Z * 100.0, M.Y * 100.0)), I);
	}
	TMap<FString, FRoomMap> Maps;
	TMap<TPair<FString, const UMaterialInterface*>, UMaterialInstanceDynamic*> Cache;
	int32 Components = 0, Instances = 0, Unmatched = 0;
	for (const TObjectPtr<AActor>& Actor : Spawned)
	{
		if (!Actor)
		{
			continue;
		}
		TArray<UHierarchicalInstancedStaticMeshComponent*> Comps;
		Actor->GetComponents(Comps);
		for (UHierarchicalInstancedStaticMeshComponent* Comp : Comps)
		{
			UStaticMesh* Mesh = Comp && Comp->GetName().StartsWith(TEXT("Drawn_")) ? Comp->GetStaticMesh() : nullptr;
			const FMACityLibraryEntry* Entry = Mesh ? Library->Find(Mesh->GetName()) : nullptr;
			if (!Entry)
			{
				continue;
			}
			FRoomMap* Map = Maps.Find(Entry->BuildingId);
			if (!Map)
			{
				Map = &Maps.Add(Entry->BuildingId, MakeRoomMap(*Entry));
			}
			if (!Map->Texture)
			{
				continue;
			}
			const TArray<FStaticMaterial>& Slots = Mesh->GetStaticMaterials();
			for (int32 S = 0; S < Slots.Num(); ++S)
			{
				if (!IsShellSlot(Slots[S].MaterialSlotName))
				{
					continue;
				}
				UMaterialInterface* Facade = Comp->GetMaterial(S);
				UMaterialInstanceDynamic*& Mid = Cache.FindOrAdd(MakeTuple(Entry->BuildingId, static_cast<const UMaterialInterface*>(Facade)));
				if (!Mid)
				{
					Mid = UMaterialInstanceDynamic::Create(Shell, Comp->GetOwner());
					if (Facade)
					{
						// The facade's colour, roughness and grime, weathered instance or baked one alike.
						Mid->CopyMaterialUniformParameters(Facade);
					}
					Mid->SetTextureParameterValue(TEXT("RoomMap"), Map->Texture);
					Mid->SetVectorParameterValue(TEXT("MapOrigin"), Map->Origin);
					Mid->SetVectorParameterValue(TEXT("MapSize"), Map->Size);
					Mid->SetVectorParameterValue(TEXT("Storeys"), Map->Storeys);
					Mid->SetScalarParameterValue(TEXT("TrimSlot"),
						Slots[S].MaterialSlotName.ToString().Contains(TEXT("trim")) ? 1.f : 0.f);
				}
				Comp->SetMaterial(S, Mid);
			}
			Comp->SetNumCustomDataFloats(2);
			for (int32 I = 0; I < Comp->GetInstanceCount(); ++I)
			{
				FTransform T;
				const int32* Found = Comp->GetInstanceTransform(I, T, true) ? ByPlace.Find(Place(T.GetLocation())) : nullptr;
				if (!Found)
				{
					++Unmatched;
					continue;
				}
				const FMACityBuilding& B = Layout.Buildings[*Found];
				Comp->SetCustomDataValue(I, 0, static_cast<float>(B.Looted), false);
				Comp->SetCustomDataValue(I, 1, static_cast<float>(MACityLooted::RoomSeed(Layout.Seed, B.Id)), false);
				++Instances;
			}
			Comp->MarkRenderStateDirty();
			++Components;
		}
	}
	UE_LOG(LogTemp, Display, TEXT("CITYINTERIOR components=%d buildings=%d unmatched=%d materials=%d roommaps=%d %.0f ms"),
		Components, Instances, Unmatched, Cache.Num(), Maps.Num(), (FPlatformTime::Seconds() - Start) * 1000.0);
}
