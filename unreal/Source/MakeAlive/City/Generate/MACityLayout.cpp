#include "City/Generate/MACityLayout.h"

#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	void ReadString(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FString& Out)
	{
		if (Obj.IsValid())
		{
			Obj->TryGetStringField(Field, Out);
		}
	}

	void ReadDouble(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, double& Out)
	{
		if (Obj.IsValid())
		{
			double Value = 0.0;
			if (Obj->TryGetNumberField(Field, Value))
			{
				Out = Value;
			}
		}
	}

	void ReadInt(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, int32& Out)
	{
		if (Obj.IsValid())
		{
			int32 Value = 0;
			if (Obj->TryGetNumberField(Field, Value))
			{
				Out = Value;
			}
		}
	}

	void ReadBool(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, bool& Out)
	{
		if (Obj.IsValid())
		{
			bool Value = false;
			if (Obj->TryGetBoolField(Field, Value))
			{
				Out = Value;
			}
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* ReadArray(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field)
	{
		const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
		if (Obj.IsValid() && Obj->TryGetArrayField(Field, Arr) && Arr)
		{
			return Arr;
		}
		return nullptr;
	}

	bool ReadPoint2(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FVector2D& Out)
	{
		const TArray<TSharedPtr<FJsonValue>>* Arr = ReadArray(Obj, Field);
		if (!Arr || Arr->Num() < 2 || (*Arr)[0]->Type != EJson::Number || (*Arr)[1]->Type != EJson::Number)
		{
			return false;
		}
		Out = FVector2D((*Arr)[0]->AsNumber(), (*Arr)[1]->AsNumber());
		return true;
	}

	bool ReadPoint3(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FVector& Out)
	{
		const TArray<TSharedPtr<FJsonValue>>* Arr = ReadArray(Obj, Field);
		if (!Arr || Arr->Num() < 3)
		{
			return false;
		}
		for (int32 i = 0; i < 3; ++i)
		{
			if ((*Arr)[i]->Type != EJson::Number)
			{
				return false;
			}
		}
		Out = FVector((*Arr)[0]->AsNumber(), (*Arr)[1]->AsNumber(), (*Arr)[2]->AsNumber());
		return true;
	}

	void ReadPolygon(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, TArray<FVector2D>& Out)
	{
		const TArray<TSharedPtr<FJsonValue>>* Arr = ReadArray(Obj, Field);
		if (!Arr)
		{
			return;
		}
		Out.Reserve(Arr->Num());
		for (const TSharedPtr<FJsonValue>& Value : *Arr)
		{
			const TArray<TSharedPtr<FJsonValue>>* Point = nullptr;
			if (Value.IsValid() && Value->TryGetArray(Point) && Point && Point->Num() >= 2
				&& (*Point)[0]->Type == EJson::Number && (*Point)[1]->Type == EJson::Number)
			{
				Out.Add(FVector2D((*Point)[0]->AsNumber(), (*Point)[1]->AsNumber()));
			}
		}
	}

	const TSharedPtr<FJsonObject>* ReadObject(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field)
	{
		const TSharedPtr<FJsonObject>* Found = nullptr;
		if (Obj.IsValid() && Obj->TryGetObjectField(Field, Found) && Found && Found->IsValid())
		{
			return Found;
		}
		return nullptr;
	}
}

bool FMACityLayout::LoadFromJson(const FString& Path)
{
	*this = FMACityLayout();

	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *Path))
	{
		UE_LOG(LogTemp, Warning, TEXT("CITYLAYOUT could not read %s"), *Path);
		return false;
	}
	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		UE_LOG(LogTemp, Warning, TEXT("CITYLAYOUT could not parse %s"), *Path);
		return false;
	}

	ReadString(Root, TEXT("layout_type"), LayoutType);
	ReadString(Root, TEXT("name"), Name);
	ReadString(Root, TEXT("generated_by"), GeneratedBy);
	ReadString(Root, TEXT("source_region"), SourceRegion);
	ReadString(Root, TEXT("target_settlement"), TargetSettlement);
	ReadInt(Root, TEXT("seed"), Seed);
	ReadDouble(Root, TEXT("floor_y"), FloorY);
	ReadDouble(Root, TEXT("pavement_y"), PavementY);
	ReadDouble(Root, TEXT("road_y"), RoadY);
	ReadDouble(Root, TEXT("road_half"), RoadHalf);
	ReadDouble(Root, TEXT("front_x"), FrontX);

	if (const TSharedPtr<FJsonObject>* SpawnObj = ReadObject(Root, TEXT("spawn")))
	{
		ReadPoint3(*SpawnObj, TEXT("at"), Spawn.AtM);
		ReadPoint2(*SpawnObj, TEXT("facing"), Spawn.Facing);
	}

	if (const TArray<TSharedPtr<FJsonValue>>* BuildingValues = ReadArray(Root, TEXT("buildings")))
	{
		Buildings.Reserve(BuildingValues->Num());
		for (const TSharedPtr<FJsonValue>& Value : *BuildingValues)
		{
			const TSharedPtr<FJsonObject> Obj = Value.IsValid() ? Value->AsObject() : nullptr;
			if (!Obj.IsValid())
			{
				continue;
			}
			FMACityBuilding B;
			ReadString(Obj, TEXT("id"), B.Id);
			ReadString(Obj, TEXT("archetype"), B.Archetype);
			ReadString(Obj, TEXT("library_id"), B.LibraryId);
			if (B.LibraryId.IsEmpty())
			{
				ReadString(Obj, TEXT("library"), B.LibraryId);
			}
			if (B.Archetype.IsEmpty())
			{
				B.Archetype = B.Id;
			}
			ReadString(Obj, TEXT("role"), B.Role);
			ReadString(Obj, TEXT("zone"), B.Zone);
			ReadString(Obj, TEXT("district"), B.District);
			ReadString(Obj, TEXT("glb"), B.Glb);
			ReadPolygon(Obj, TEXT("lot"), B.Lot);
			ReadPolygon(Obj, TEXT("footprint"), B.Footprint);
			ReadPolygon(Obj, TEXT("limit_box"), B.LimitBox);
			ReadDouble(Obj, TEXT("limit_pad_m"), B.LimitPadM);
			double Facade = -1.0;
			ReadDouble(Obj, TEXT("facade"), Facade);
			B.Facade = FMath::RoundToInt32(Facade);
			ReadBool(Obj, TEXT("main_street"), B.bMainStreet);

			bool bHasOrigin = false;
			if (const TSharedPtr<FJsonObject>* Placed = ReadObject(Obj, TEXT("placed")))
			{
				bHasOrigin = ReadPoint3(*Placed, TEXT("origin"), B.OriginM);
				ReadDouble(*Placed, TEXT("rot_y"), B.RotationYDeg);
			}
			if (!bHasOrigin)
			{
				if (const TSharedPtr<FJsonObject>* Placement = ReadObject(Obj, TEXT("placement")))
				{
					double Px = 0.0, Py = 0.0;
					ReadDouble(*Placement, TEXT("x"), Px);
					ReadDouble(*Placement, TEXT("y"), Py);
					B.OriginM = FVector(Px, FloorY, -Py);
					ReadDouble(*Placement, TEXT("rot"), B.RotationYDeg);
				}
			}
			ReadDouble(Obj, TEXT("height"), B.HeightM);
			double Top = 0.0;
			ReadDouble(Obj, TEXT("top"), Top);
			if (B.HeightM <= 0.0)
			{
				B.HeightM = Top > 0.0 ? Top - B.OriginM.Y : 0.0;
			}
			B.TopM = Top > 0.0 ? Top : B.OriginM.Y + B.HeightM;

			if (const TArray<TSharedPtr<FJsonValue>>* Doors = ReadArray(Obj, TEXT("doors")))
			{
				B.Doors.Reserve(Doors->Num());
				for (const TSharedPtr<FJsonValue>& DoorValue : *Doors)
				{
					const TSharedPtr<FJsonObject> DoorObj = DoorValue.IsValid() ? DoorValue->AsObject() : nullptr;
					if (!DoorObj.IsValid())
					{
						continue;
					}
					FMACityDoor D;
					ReadString(DoorObj, TEXT("id"), D.Id);
					ReadString(DoorObj, TEXT("kind"), D.Kind);
					ReadInt(DoorObj, TEXT("edge"), D.Edge);
					ReadDouble(DoorObj, TEXT("w"), D.WidthM);
					ReadDouble(DoorObj, TEXT("h"), D.HeightM);
					ReadPoint3(DoorObj, TEXT("at"), D.AtM);
					ReadPoint2(DoorObj, TEXT("normal"), D.Normal);
					ReadBool(DoorObj, TEXT("front"), D.bFront);
					B.Doors.Add(D);
				}
			}
			Buildings.Add(MoveTemp(B));
		}
	}

	if (const TSharedPtr<FJsonObject>* Surfaces = ReadObject(Root, TEXT("surfaces")))
	{
		if (const TArray<TSharedPtr<FJsonValue>>* RoadValues = ReadArray(*Surfaces, TEXT("roads")))
		{
			Roads.Reserve(RoadValues->Num());
			for (const TSharedPtr<FJsonValue>& Value : *RoadValues)
			{
				const TSharedPtr<FJsonObject> Obj = Value.IsValid() ? Value->AsObject() : nullptr;
				if (!Obj.IsValid())
				{
					continue;
				}
				FMACityRoad R;
				ReadString(Obj, TEXT("id"), R.Id);
				ReadString(Obj, TEXT("name"), R.Name);
				ReadInt(Obj, TEXT("tier"), R.Tier);
				ReadPoint2(Obj, TEXT("a"), R.A);
				ReadPoint2(Obj, TEXT("b"), R.B);
				ReadDouble(Obj, TEXT("road_w"), R.RoadWidthM);
				ReadDouble(Obj, TEXT("curb_w"), R.CurbWidthM);
				ReadString(Obj, TEXT("kind"), R.Kind);
				ReadBool(Obj, TEXT("farm_track"), R.bFarmTrack);
				ReadBool(Obj, TEXT("main_street"), R.bMainStreet);
				ReadString(Obj, TEXT("world_class"), R.WorldClass);
				ReadBool(Obj, TEXT("bridge"), R.bBridge);
				Roads.Add(R);
			}
		}
		if (const TSharedPtr<FJsonObject>* Base = ReadObject(*Surfaces, TEXT("base")))
		{
			ReadPoint2(*Base, TEXT("min"), Ground.MinM);
			ReadPoint2(*Base, TEXT("max"), Ground.MaxM);
			ReadDouble(*Base, TEXT("y"), Ground.YM);
		}
		if (const TSharedPtr<FJsonObject>* ReliefObj = ReadObject(*Surfaces, TEXT("relief")))
		{
			ReadPoint2(*ReliefObj, TEXT("min"), Relief.MinM);
			ReadDouble(*ReliefObj, TEXT("cell_m"), Relief.CellM);
			ReadInt(*ReliefObj, TEXT("cols"), Relief.Cols);
			ReadInt(*ReliefObj, TEXT("rows"), Relief.Rows);
			if (const TArray<TSharedPtr<FJsonValue>>* Heights = ReadArray(*ReliefObj, TEXT("height_m")))
			{
				for (const TSharedPtr<FJsonValue>& Value : *Heights)
				{
					Relief.HeightM.Add(Value.IsValid() ? static_cast<float>(Value->AsNumber()) : 0.f);
				}
			}
		}
		if (const TArray<TSharedPtr<FJsonValue>>* WaterValues = ReadArray(*Surfaces, TEXT("waters")))
		{
			for (const TSharedPtr<FJsonValue>& Value : *WaterValues)
			{
				const TSharedPtr<FJsonObject> Obj = Value.IsValid() ? Value->AsObject() : nullptr;
				const TArray<TSharedPtr<FJsonValue>>* PolyValues = Obj.IsValid() ? ReadArray(Obj, TEXT("polygons")) : nullptr;
				if (!PolyValues)
				{
					continue;
				}
				FMACityWaterGroup W;
				ReadString(Obj, TEXT("id"), W.Id);
				ReadString(Obj, TEXT("kind"), W.Kind);
				ReadDouble(Obj, TEXT("y"), W.YM);
				for (const TSharedPtr<FJsonValue>& PolyValue : *PolyValues)
				{
					const TArray<TSharedPtr<FJsonValue>>* Points = nullptr;
					if (!PolyValue.IsValid() || !PolyValue->TryGetArray(Points))
					{
						continue;
					}
					TArray<FVector2D> Poly;
					for (const TSharedPtr<FJsonValue>& Point : *Points)
					{
						const TArray<TSharedPtr<FJsonValue>>* Xz = nullptr;
						if (Point.IsValid() && Point->TryGetArray(Xz) && Xz->Num() >= 2)
						{
							Poly.Add(FVector2D((*Xz)[0]->AsNumber(), (*Xz)[1]->AsNumber()));
						}
					}
					W.Polygons.Add(MoveTemp(Poly));
				}
				Waters.Add(MoveTemp(W));
			}
		}
		if (const TArray<TSharedPtr<FJsonValue>>* RiverValues = ReadArray(*Surfaces, TEXT("rivers")))
		{
			for (const TSharedPtr<FJsonValue>& Value : *RiverValues)
			{
				const TSharedPtr<FJsonObject> Obj = Value.IsValid() ? Value->AsObject() : nullptr;
				const TArray<TSharedPtr<FJsonValue>>* Points = Obj.IsValid() ? ReadArray(Obj, TEXT("points")) : nullptr;
				if (!Points)
				{
					continue;
				}
				FMACityRiver River;
				ReadString(Obj, TEXT("id"), River.Id);
				for (const TSharedPtr<FJsonValue>& Point : *Points)
				{
					const TArray<TSharedPtr<FJsonValue>>* Xzw = nullptr;
					if (Point.IsValid() && Point->TryGetArray(Xzw) && Xzw->Num() >= 3)
					{
						River.Points.Add(FVector2D((*Xzw)[0]->AsNumber(), (*Xzw)[1]->AsNumber()));
						River.WidthsM.Add((*Xzw)[2]->AsNumber());
					}
				}
				Rivers.Add(MoveTemp(River));
			}
		}
		if (const TArray<TSharedPtr<FJsonValue>>* PlazaValues = ReadArray(*Surfaces, TEXT("plazas")))
		{
			for (const TSharedPtr<FJsonValue>& Value : *PlazaValues)
			{
				const TSharedPtr<FJsonObject> Obj = Value.IsValid() ? Value->AsObject() : nullptr;
				if (!Obj.IsValid())
				{
					continue;
				}
				FMACityPlaza P;
				ReadString(Obj, TEXT("id"), P.Id);
				ReadString(Obj, TEXT("kind"), P.Kind);
				ReadPolygon(Obj, TEXT("polygon"), P.Polygon);
				ReadDouble(Obj, TEXT("y"), P.YM);
				Plazas.Add(MoveTemp(P));
			}
		}
		if (const TArray<TSharedPtr<FJsonValue>>* FarmValues = ReadArray(*Surfaces, TEXT("farms")))
		{
			for (const TSharedPtr<FJsonValue>& Value : *FarmValues)
			{
				const TSharedPtr<FJsonObject> Obj = Value.IsValid() ? Value->AsObject() : nullptr;
				if (!Obj.IsValid())
				{
					continue;
				}
				FMACityFarm F;
				ReadString(Obj, TEXT("id"), F.Id);
				ReadString(Obj, TEXT("region"), F.Region);
				ReadString(Obj, TEXT("kind"), F.Kind);
				ReadDouble(Obj, TEXT("y"), F.YM);
				ReadDouble(Obj, TEXT("row_angle_deg"), F.RowAngleDeg);
				ReadPolygon(Obj, TEXT("polygon"), F.Polygon);
				Farms.Add(MoveTemp(F));
			}
		}
	}

	if (const TArray<TSharedPtr<FJsonValue>>* TreeValues = ReadArray(Root, TEXT("forest")))
	{
		Forest.Reserve(TreeValues->Num());
		for (const TSharedPtr<FJsonValue>& Value : *TreeValues)
		{
			const TSharedPtr<FJsonObject> Obj = Value.IsValid() ? Value->AsObject() : nullptr;
			if (!Obj.IsValid())
			{
				continue;
			}
			FMACityTree T;
			ReadString(Obj, TEXT("species"), T.Species);
			ReadPoint3(Obj, TEXT("at"), T.AtM);
			ReadDouble(Obj, TEXT("yaw"), T.YawDeg);
			T.Scale = 1.0;
			ReadDouble(Obj, TEXT("scale"), T.Scale);
			ReadString(Obj, TEXT("park"), T.Park);
			Forest.Add(MoveTemp(T));
		}
	}

	if (const TArray<TSharedPtr<FJsonValue>>* LampValues = ReadArray(Root, TEXT("lamps")))
	{
		Lamps.Reserve(LampValues->Num());
		for (const TSharedPtr<FJsonValue>& Value : *LampValues)
		{
			const TSharedPtr<FJsonObject> Obj = Value.IsValid() ? Value->AsObject() : nullptr;
			if (!Obj.IsValid())
			{
				continue;
			}
			FMACityLamp L;
			ReadPoint3(Obj, TEXT("at"), L.AtM);
			ReadDouble(Obj, TEXT("yaw"), L.YawDeg);
			Lamps.Add(MoveTemp(L));
		}
	}

	if (const TSharedPtr<FJsonObject>* BarricadesObj = ReadObject(Root, TEXT("barricades")))
	{
		if (const TArray<TSharedPtr<FJsonValue>>* ItemValues = ReadArray(*BarricadesObj, TEXT("items")))
		{
			Barricades.Reserve(ItemValues->Num());
			for (const TSharedPtr<FJsonValue>& Value : *ItemValues)
			{
				const TSharedPtr<FJsonObject> Obj = Value.IsValid() ? Value->AsObject() : nullptr;
				if (!Obj.IsValid())
				{
					continue;
				}
				FMACityBarricade B;
				ReadString(Obj, TEXT("id"), B.Id);
				ReadString(Obj, TEXT("cluster"), B.Cluster);
				ReadString(Obj, TEXT("kind"), B.Kind);
				ReadString(Obj, TEXT("model"), B.Model);
				ReadPoint3(Obj, TEXT("at"), B.AtM);
				ReadPoint2(Obj, TEXT("dir"), B.Dir);
				ReadDouble(Obj, TEXT("yaw_deg"), B.YawDeg);
				ReadPoint3(Obj, TEXT("size_m"), B.SizeM);
				ReadString(Obj, TEXT("road"), B.Road);
				ReadString(Obj, TEXT("species"), B.Species);
				ReadString(Obj, TEXT("state"), B.State);
				Barricades.Add(MoveTemp(B));
			}
		}
	}

	if (const TArray<TSharedPtr<FJsonValue>>* PropValues = ReadArray(Root, TEXT("props")))
	{
		Props.Reserve(PropValues->Num());
		for (const TSharedPtr<FJsonValue>& Value : *PropValues)
		{
			const TSharedPtr<FJsonObject> Obj = Value.IsValid() ? Value->AsObject() : nullptr;
			if (!Obj.IsValid())
			{
				continue;
			}
			FMACityProp P;
			ReadString(Obj, TEXT("category"), P.Category);
			ReadString(Obj, TEXT("subtype"), P.Subtype);
			ReadPoint3(Obj, TEXT("at"), P.AtM);
			ReadPoint3(Obj, TEXT("end"), P.EndM);
			ReadDouble(Obj, TEXT("yaw_deg"), P.YawDeg);
			ReadDouble(Obj, TEXT("scale"), P.Scale);
			ReadString(Obj, TEXT("zone"), P.Zone);
			ReadString(Obj, TEXT("owner"), P.OwnerId);
			Props.Add(MoveTemp(P));
		}
	}

	return true;
}

FString FMACityLayout::Summary() const
{
	int32 Doors = 0;
	for (const FMACityBuilding& B : Buildings)
	{
		Doors += B.Doors.Num();
	}
	return FString::Printf(TEXT("%s seed %d: %d buildings (%d doors), %d roads, %d plazas, %d farms, %d trees, %d lamps, %d barricades, %d props"),
		*Name, Seed, Buildings.Num(), Doors, Roads.Num(), Plazas.Num(), Farms.Num(), Forest.Num(), Lamps.Num(), Barricades.Num(), Props.Num());
}
