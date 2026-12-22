#include "City/Generate/MACityGen.h"

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Serialization/JsonWriter.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	using FVal = TSharedPtr<FJsonValue>;
	using FObj = TSharedPtr<FJsonObject>;

	FVal Num(double V) { return MakeShared<FJsonValueNumber>(V); }
	FVal Int(int32 V) { return MakeShared<FJsonValueNumber>((double)V); }
	FVal Str(const FString& V) { return MakeShared<FJsonValueString>(V); }
	FVal Bool(bool V) { return MakeShared<FJsonValueBoolean>(V); }
	FVal Null() { return MakeShared<FJsonValueNull>(); }

	FVal NumArr(std::initializer_list<double> Vals)
	{
		TArray<FVal> A;
		for (double V : Vals) A.Add(Num(V));
		return MakeShared<FJsonValueArray>(A);
	}

	FVal Point2(const FVector2D& P) { return NumArr({P.X, P.Y}); }
	FVal Point3(const FVector& P) { return NumArr({P.X, P.Y, P.Z}); }

	FVal Poly2(const TArray<FVector2D>& Poly)
	{
		TArray<FVal> A;
		A.Reserve(Poly.Num());
		for (const FVector2D& P : Poly) A.Add(Point2(P));
		return MakeShared<FJsonValueArray>(A);
	}

	FVal Poly3(const TArray<FVector>& Poly)
	{
		TArray<FVal> A;
		for (const FVector& P : Poly) A.Add(Point3(P));
		return MakeShared<FJsonValueArray>(A);
	}

	FObj FrontObj(const FMACityDoor& D)
	{
		FObj O = MakeShared<FJsonObject>();
		O->SetField(TEXT("id"), Str(D.Id));
		O->SetField(TEXT("kind"), Str(D.Kind));
		O->SetField(TEXT("edge"), Int(D.Edge));
		O->SetField(TEXT("w"), Num(D.WidthM));
		O->SetField(TEXT("h"), Num(D.HeightM));
		O->SetField(TEXT("at"), Point3(D.AtM));
		O->SetField(TEXT("normal"), Point2(D.Normal));
		O->SetField(TEXT("front"), Bool(D.bFront));
		return O;
	}

	TArray<FVal> WatersArray(const TArray<FMACityWaterGroup>& Waters)
	{
		TArray<FVal> Out;
		for (const FMACityWaterGroup& W : Waters)
		{
			FObj O = MakeShared<FJsonObject>();
			O->SetField(TEXT("id"), Str(W.Id));
			O->SetField(TEXT("kind"), Str(W.Kind));
			O->SetField(TEXT("y"), Num(W.YM));
			TArray<FVal> Polys;
			for (const TArray<FVector2D>& Poly : W.Polygons) Polys.Add(Poly2(Poly));
			O->SetField(TEXT("polygons"), MakeShared<FJsonValueArray>(Polys));
			Out.Add(MakeShared<FJsonValueObject>(O));
		}
		return Out;
	}
}

namespace MACityGen
{
	FString LayoutToJson(const FMACityLayout& L)
	{
		FObj Root = MakeShared<FJsonObject>();
		Root->SetField(TEXT("layout_type"), Str(L.LayoutType));
		Root->SetField(TEXT("name"), Str(L.Name));
		Root->SetField(TEXT("seed"), Int(L.Seed));
		Root->SetField(TEXT("generated_by"), Str(L.GeneratedBy));
		Root->SetField(TEXT("source_world_seed"), Int(L.SourceWorldSeed));
		Root->SetField(TEXT("source_region"), Str(L.SourceRegion));
		Root->SetField(TEXT("target_settlement"), Str(L.TargetSettlement));
		Root->SetField(TEXT("scale_m_per_px"), Num(1.5));
		Root->SetField(TEXT("origin_px"), NumArr({370.0, 392.0}));
		Root->SetField(TEXT("axes"), Str(TEXT("Y up, x east, z south; a glb is placed at placed.origin turned placed.rot_y degrees about Y")));
		Root->SetField(TEXT("floor_y"), Num(L.FloorY));
		Root->SetField(TEXT("pavement_y"), Num(L.PavementY));
		Root->SetField(TEXT("road_y"), Num(L.RoadY));
		Root->SetField(TEXT("road_half"), Num(L.RoadHalf));
		Root->SetField(TEXT("front_x"), Num(L.FrontX));
		{
			FObj S = MakeShared<FJsonObject>();
			S->SetField(TEXT("at"), Point3(L.Spawn.AtM));
			S->SetField(TEXT("facing"), Point2(L.Spawn.Facing));
			Root->SetField(TEXT("spawn"), MakeShared<FJsonValueObject>(S));
		}
		{
			TArray<FVal> Arch;
			for (const FString& Id : L.ArchetypeIds) Arch.Add(Str(Id));
			Root->SetField(TEXT("archetypes"), MakeShared<FJsonValueArray>(Arch));
		}
		{
			FObj Roles = MakeShared<FJsonObject>();
			for (const TPair<FString, FString>& P : L.ArchetypeRoles) Roles->SetField(P.Key, Str(P.Value));
			Root->SetField(TEXT("archetype_roles"), MakeShared<FJsonValueObject>(Roles));
		}
		Root->SetField(TEXT("library_mode"), Bool(L.bLibraryMode));

		// surfaces
		{
			FObj Surf = MakeShared<FJsonObject>();
			{
				FObj Base = MakeShared<FJsonObject>();
				Base->SetField(TEXT("min"), Point2(L.Ground.MinM));
				Base->SetField(TEXT("max"), Point2(L.Ground.MaxM));
				Base->SetField(TEXT("y"), Num(L.Ground.YM));
				Surf->SetField(TEXT("base"), MakeShared<FJsonValueObject>(Base));
			}
			{
				FObj Relief = MakeShared<FJsonObject>();
				Relief->SetField(TEXT("min"), Point2(L.Relief.MinM));
				Relief->SetField(TEXT("cell_m"), Num(L.Relief.CellM));
				Relief->SetField(TEXT("cols"), Int(L.Relief.Cols));
				Relief->SetField(TEXT("rows"), Int(L.Relief.Rows));
				TArray<FVal> Heights;
				for (const float H : L.Relief.HeightM) Heights.Add(Num(H));
				Relief->SetField(TEXT("height_m"), MakeShared<FJsonValueArray>(Heights));
				Surf->SetField(TEXT("relief"), MakeShared<FJsonValueObject>(Relief));
			}
			{
				TArray<FVal> Roads;
				for (const FMACityRoad& R : L.Roads)
				{
					FObj O = MakeShared<FJsonObject>();
					O->SetField(TEXT("id"), Str(R.Id));
					O->SetField(TEXT("name"), Str(R.Name));
					O->SetField(TEXT("tier"), Int(R.Tier));
					O->SetField(TEXT("a"), Point2(R.A));
					O->SetField(TEXT("b"), Point2(R.B));
					O->SetField(TEXT("road_w"), Num(R.RoadWidthM));
					O->SetField(TEXT("curb_w"), Num(R.CurbWidthM));
					O->SetField(TEXT("kind"), Str(R.Kind));
					if (!R.WorldRoad.IsEmpty()) O->SetField(TEXT("world_road"), Str(R.WorldRoad));
					if (!R.WorldClass.IsEmpty()) O->SetField(TEXT("world_class"), Str(R.WorldClass));
					if (R.bFarmTrack) O->SetField(TEXT("farm_track"), Bool(true));
					if (R.bMainStreet) O->SetField(TEXT("main_street"), Bool(true));
					if (R.bBridge) O->SetField(TEXT("bridge"), Bool(true));
					if (!R.Settlement.IsEmpty()) O->SetField(TEXT("settlement"), Str(R.Settlement));
					if (!R.WorldDistrict.IsEmpty()) O->SetField(TEXT("world_district"), Str(R.WorldDistrict));
					if (R.bMilitaryAccess) O->SetField(TEXT("military_access"), Bool(true));
					if (R.bMilitaryParade) O->SetField(TEXT("military_parade"), Bool(true));
					Roads.Add(MakeShared<FJsonValueObject>(O));
				}
				Surf->SetField(TEXT("roads"), MakeShared<FJsonValueArray>(Roads));
			}
			{
				TArray<FVal> Plazas;
				for (const FMACityPlaza& P : L.Plazas)
				{
					FObj O = MakeShared<FJsonObject>();
					O->SetField(TEXT("id"), Str(P.Id));
					O->SetField(TEXT("kind"), Str(P.Kind));
					O->SetField(TEXT("polygon"), Poly2(P.Polygon));
					O->SetField(TEXT("y"), Num(P.YM));
					Plazas.Add(MakeShared<FJsonValueObject>(O));
				}
				Surf->SetField(TEXT("plazas"), MakeShared<FJsonValueArray>(Plazas));
			}
			const TArray<FVal> WatersOut = WatersArray(L.Waters);
			{
				FObj W = MakeShared<FJsonObject>();
				W->SetField(TEXT("id"), Str(TEXT("water")));
				W->SetField(TEXT("polygon"), Poly2(L.WaterPolygon));
				W->SetField(TEXT("y"), Num(-1.60));
				TArray<FVal> Polys;
				for (const TArray<FVector2D>& Poly : L.WaterPolygons) Polys.Add(Poly2(Poly));
				W->SetField(TEXT("polygons"), MakeShared<FJsonValueArray>(Polys));
				W->SetField(TEXT("waters"), MakeShared<FJsonValueArray>(WatersOut));
				Surf->SetField(TEXT("water"), MakeShared<FJsonValueObject>(W));
			}
			Surf->SetField(TEXT("seawalls"), MakeShared<FJsonValueArray>(TArray<FVal>()));
			Surf->SetField(TEXT("piers"), MakeShared<FJsonValueArray>(TArray<FVal>()));
			{
				TArray<FVal> Walls;
				for (const FMACityWall& W : L.MilitaryWalls)
				{
					FObj O = MakeShared<FJsonObject>();
					O->SetField(TEXT("id"), Str(W.Id));
					O->SetField(TEXT("a"), Point2(W.A));
					O->SetField(TEXT("b"), Point2(W.B));
					O->SetField(TEXT("h"), Num(W.HeightM));
					O->SetField(TEXT("t"), Num(W.ThicknessM));
					Walls.Add(MakeShared<FJsonValueObject>(O));
				}
				Surf->SetField(TEXT("military_walls"), MakeShared<FJsonValueArray>(Walls));
			}
			{
				FObj G = MakeShared<FJsonObject>();
				G->SetField(TEXT("at"), Point2(L.GateAtM));
				G->SetField(TEXT("w"), Num(L.GateWidthM));
				G->SetField(TEXT("facing"), Point2(L.GateFacing));
				Surf->SetField(TEXT("military_gate"), MakeShared<FJsonValueObject>(G));
			}
			{
				TArray<FVal> Farms;
				for (const FMACityFarm& F : L.Farms)
				{
					FObj O = MakeShared<FJsonObject>();
					O->SetField(TEXT("id"), Str(F.Id));
					O->SetField(TEXT("region"), Str(F.Region));
					O->SetField(TEXT("polygon"), Poly2(F.Polygon));
					O->SetField(TEXT("kind"), Str(F.Kind));
					O->SetField(TEXT("y"), Num(F.YM));
					O->SetField(TEXT("row_angle_deg"), Num(F.RowAngleDeg));
					Farms.Add(MakeShared<FJsonValueObject>(O));
				}
				Surf->SetField(TEXT("farms"), MakeShared<FJsonValueArray>(Farms));
			}
			{
				TArray<FVal> Land;
				for (const TArray<FVector2D>& Poly : L.LandPolygons) Land.Add(Poly2(Poly));
				Surf->SetField(TEXT("land_polygons"), MakeShared<FJsonValueArray>(Land));
			}
			Surf->SetField(TEXT("waters"), MakeShared<FJsonValueArray>(WatersOut));
			{
				TArray<FVal> Rivers;
				for (const FMACityRiver& River : L.Rivers)
				{
					FObj O = MakeShared<FJsonObject>();
					O->SetField(TEXT("id"), Str(River.Id));
					TArray<FVal> Points;
					for (int32 K = 0; K < River.Points.Num(); ++K)
					{
						const TArray<FVal> Point = { Num(River.Points[K].X), Num(River.Points[K].Y), Num(River.WidthsM[K]) };
						Points.Add(MakeShared<FJsonValueArray>(Point));
					}
					O->SetField(TEXT("points"), MakeShared<FJsonValueArray>(Points));
					Rivers.Add(MakeShared<FJsonValueObject>(O));
				}
				Surf->SetField(TEXT("rivers"), MakeShared<FJsonValueArray>(Rivers));
			}
			{
				TArray<FVal> Urban;
				for (const TArray<FVector2D>& Poly : L.UrbanPolygons) Urban.Add(Poly2(Poly));
				Surf->SetField(TEXT("urban_polygons"), MakeShared<FJsonValueArray>(Urban));
			}
			{
				FObj H = MakeShared<FJsonObject>();
				H->SetField(TEXT("generic"), Bool(true));
				Surf->SetField(TEXT("horizon"), MakeShared<FJsonValueObject>(H));
			}
			Root->SetField(TEXT("surfaces"), MakeShared<FJsonValueObject>(Surf));
		}

		// buildings
		{
			TArray<FVal> Bs;
			Bs.Reserve(L.Buildings.Num());
			for (const FMACityBuilding& B : L.Buildings)
			{
				FObj O = MakeShared<FJsonObject>();
				O->SetField(TEXT("id"), Str(B.Id));
				O->SetField(TEXT("archetype"), Str(B.Archetype));
				O->SetField(TEXT("role"), Str(B.Role));
				O->SetField(TEXT("seed"), Int(B.Seed));
				O->SetField(TEXT("glb"), Str(B.Glb));
				O->SetField(TEXT("zone"), Str(B.Zone));
				O->SetField(TEXT("district"), Str(B.District));
				O->SetField(TEXT("world_district"), Str(B.WorldDistrict));
				O->SetField(TEXT("settlement_id"), Str(B.SettlementId));
				O->SetField(TEXT("road"), Str(B.RoadId));
				O->SetField(TEXT("sector"), Str(B.Sector));
				O->SetField(TEXT("use"), Str(B.Use));
				O->SetField(TEXT("size"), Int(B.Size));
				O->SetField(TEXT("floors"), Int(B.Floors));
				O->SetField(TEXT("corner"), B.Corner.IsEmpty() ? Null() : Str(B.Corner));
				O->SetField(TEXT("shape"), Str(B.Shape));
				O->SetField(TEXT("height"), Num(B.HeightM));
				O->SetField(TEXT("top"), Num(B.TopM));
				O->SetField(TEXT("roof"), Str(B.Roof));
				{
					FObj Pl = MakeShared<FJsonObject>();
					Pl->SetField(TEXT("x"), Num(B.Placement.X));
					Pl->SetField(TEXT("y"), Num(B.Placement.Y));
					Pl->SetField(TEXT("rot"), Num(B.Placement.Z));
					O->SetField(TEXT("placement"), MakeShared<FJsonValueObject>(Pl));
				}
				{
					FObj Placed = MakeShared<FJsonObject>();
					Placed->SetField(TEXT("origin"), Point3(B.OriginM));
					Placed->SetField(TEXT("rot_y"), Num(B.RotationYDeg));
					O->SetField(TEXT("placed"), MakeShared<FJsonValueObject>(Placed));
				}
				O->SetField(TEXT("lot"), Poly2(B.Lot));
				O->SetField(TEXT("footprint"), Poly2(B.Footprint));
				if (B.LimitBox.Num() > 0)
				{
					O->SetField(TEXT("limit_box"), Poly2(B.LimitBox));
				}
				O->SetField(TEXT("limit_pad_m"), Num(B.LimitPadM));
				O->SetField(TEXT("facade"), Num(B.Facade));
				O->SetField(TEXT("core"), Poly2(B.Core));
				{
					TArray<FVal> Doors, Shops, Blanks;
					for (const FMACityDoor& D : B.Doors) Doors.Add(MakeShared<FJsonValueObject>(FrontObj(D)));
					for (const FMACityDoor& D : B.Shopfronts) Shops.Add(MakeShared<FJsonValueObject>(FrontObj(D)));
					for (const FMACitySignBlank& S : B.SignBlanks)
					{
						FObj Bo = MakeShared<FJsonObject>();
						Bo->SetField(TEXT("id"), Str(S.Id));
						Bo->SetField(TEXT("w"), Num(S.WidthM));
						Bo->SetField(TEXT("h"), Num(S.HeightM));
						Bo->SetField(TEXT("at"), Point3(S.AtM));
						Bo->SetField(TEXT("normal"), Point2(S.Normal));
						Bo->SetField(TEXT("front"), Bool(S.bFront));
						Bo->SetField(TEXT("over"), Str(S.Over));
						if (!S.Kind.IsEmpty())
						{
							Bo->SetField(TEXT("kind"), Str(S.Kind));
							Bo->SetField(TEXT("shape"), Str(S.Shape));
							Bo->SetField(TEXT("mount"), Str(S.Mount));
							TArray<FVal> Uv;
							for (int32 K = 0; K < 4; ++K) Uv.Add(Num(S.Uv[K]));
							Bo->SetField(TEXT("uv"), MakeShared<FJsonValueArray>(Uv));
						}
						Blanks.Add(MakeShared<FJsonValueObject>(Bo));
					}
					O->SetField(TEXT("doors"), MakeShared<FJsonValueArray>(Doors));
					O->SetField(TEXT("shopfronts"), MakeShared<FJsonValueArray>(Shops));
					O->SetField(TEXT("sign_blanks"), MakeShared<FJsonValueArray>(Blanks));
				}
				O->SetField(TEXT("main_street"), Bool(B.bMainStreet));
				{
					FObj Wp = MakeShared<FJsonObject>();
					TArray<FVal> Doors, Wins;
					for (const FMACityPhysicsDoor& D : B.PhysicsDoors)
					{
						FObj Do = MakeShared<FJsonObject>();
						Do->SetField(TEXT("kind"), Str(D.Kind));
						Do->SetField(TEXT("at"), Point3(D.AtM));
						Do->SetField(TEXT("tan"), Point2(D.Tan));
						Do->SetField(TEXT("w"), Num(D.WidthM));
						Do->SetField(TEXT("h"), Num(D.HeightM));
						Do->SetField(TEXT("front"), Bool(D.bFront));
						Doors.Add(MakeShared<FJsonValueObject>(Do));
					}
					for (const FMACityPhysicsWindow& W : B.Windows)
					{
						FObj Wo = MakeShared<FJsonObject>();
						Wo->SetField(TEXT("at"), Point3(W.AtM));
						Wo->SetField(TEXT("n"), Point2(W.Normal));
						Wo->SetField(TEXT("w"), Num(W.WidthM));
						Wo->SetField(TEXT("h"), Num(W.HeightM));
						Wins.Add(MakeShared<FJsonValueObject>(Wo));
					}
					Wp->SetField(TEXT("doors"), MakeShared<FJsonValueArray>(Doors));
					Wp->SetField(TEXT("windows"), MakeShared<FJsonValueArray>(Wins));
					O->SetField(TEXT("world_physics"), MakeShared<FJsonValueObject>(Wp));
				}
				if (B.bHasProvision)
				{
					FObj Pr = MakeShared<FJsonObject>();
					Pr->SetField(TEXT("role"), Str(B.ProvisionRole));
					Pr->SetField(TEXT("label"), Str(B.ProvisionLabel));
					TArray<FVal> Needs;
					for (const FString& N : B.ProvisionNeeds) Needs.Add(Str(N));
					Pr->SetField(TEXT("needs"), MakeShared<FJsonValueArray>(Needs));
					O->SetField(TEXT("provision"), MakeShared<FJsonValueObject>(Pr));
				}
				O->SetField(TEXT("library"), Str(B.LibraryId));
				O->SetField(TEXT("check_door"), Bool(B.bCheckDoor));
				Bs.Add(MakeShared<FJsonValueObject>(O));
			}
			Root->SetField(TEXT("buildings"), MakeShared<FJsonValueArray>(Bs));
		}

		// world_physics
		{
			FObj Wp = MakeShared<FJsonObject>();
			TArray<FVal> Cover, Clutter;
			for (const FMACityCover& C : L.Cover)
			{
				FObj O = MakeShared<FJsonObject>();
				O->SetField(TEXT("model"), Str(C.Model));
				O->SetField(TEXT("at"), Point3(C.AtM));
				O->SetField(TEXT("dir"), Point2(C.Dir));
				O->SetField(TEXT("site"), Str(C.Site));
				Cover.Add(MakeShared<FJsonValueObject>(O));
			}
			for (const FMACityClutter& C : L.Clutter)
			{
				FObj O = MakeShared<FJsonObject>();
				O->SetField(TEXT("kind"), Str(C.Kind));
				O->SetField(TEXT("at"), Point3(C.AtM));
				O->SetField(TEXT("yaw"), Num(C.YawDeg));
				O->SetField(TEXT("where"), Str(C.Where));
				O->SetField(TEXT("building"), Str(C.Building));
				Clutter.Add(MakeShared<FJsonValueObject>(O));
			}
			Wp->SetField(TEXT("cover"), MakeShared<FJsonValueArray>(Cover));
			Wp->SetField(TEXT("clutter"), MakeShared<FJsonValueArray>(Clutter));
			Root->SetField(TEXT("world_physics"), MakeShared<FJsonValueObject>(Wp));
		}
		// wave3_lots
		{
			TArray<FVal> Ws;
			for (const FMACityWave3Lot& W : L.Wave3Lots)
			{
				FObj O = MakeShared<FJsonObject>();
				O->SetField(TEXT("id"), Str(W.Id));
				O->SetField(TEXT("center"), Point2(W.Center));
				O->SetField(TEXT("w"), Num(W.WidthM));
				O->SetField(TEXT("d"), Num(W.DepthM));
				O->SetField(TEXT("rot_y"), Num(W.RotYDeg));
				O->SetField(TEXT("district"), Str(W.District));
				O->SetField(TEXT("world_district"), Str(W.WorldDistrict));
				O->SetField(TEXT("settlement_id"), Str(W.SettlementId));
				O->SetField(TEXT("target_size"), Int(W.TargetSize));
				O->SetField(TEXT("sector"), Str(W.Sector));
				O->SetField(TEXT("road"), Str(W.RoadId));
				O->SetField(TEXT("polygon"), Poly2(W.Polygon));
				Ws.Add(MakeShared<FJsonValueObject>(O));
			}
			Root->SetField(TEXT("wave3_lots"), MakeShared<FJsonValueArray>(Ws));
		}
		// forest
		{
			TArray<FVal> Trees;
			for (const FMACityTree& T : L.Forest)
			{
				FObj O = MakeShared<FJsonObject>();
				O->SetField(TEXT("species"), Str(T.Species));
				O->SetField(TEXT("at"), Point3(T.AtM));
				O->SetField(TEXT("yaw"), Num(T.YawDeg));
				O->SetField(TEXT("scale"), Num(T.Scale));
				if (!T.Park.IsEmpty()) O->SetField(TEXT("park"), Str(T.Park));
				Trees.Add(MakeShared<FJsonValueObject>(O));
			}
			Root->SetField(TEXT("forest"), MakeShared<FJsonValueArray>(Trees));
		}
		// lamps
		{
			TArray<FVal> Lamps;
			for (const FMACityLamp& Lp : L.Lamps)
			{
				FObj O = MakeShared<FJsonObject>();
				O->SetField(TEXT("at"), Point3(Lp.AtM));
				O->SetField(TEXT("yaw"), Num(Lp.YawDeg));
				Lamps.Add(MakeShared<FJsonValueObject>(O));
			}
			Root->SetField(TEXT("lamps"), MakeShared<FJsonValueArray>(Lamps));
		}
		// ground_water / rain_cover
		{
			FObj G = MakeShared<FJsonObject>();
			G->SetField(TEXT("min_m"), Point2(L.GroundWaterMinM));
			G->SetField(TEXT("max_m"), Point2(L.GroundWaterMaxM));
			G->SetField(TEXT("cell_cm"), Num(L.GroundWaterCellCm));
			Root->SetField(TEXT("ground_water"), MakeShared<FJsonValueObject>(G));
		}
		{
			FObj R = MakeShared<FJsonObject>();
			R->SetField(TEXT("min_m"), Point2(L.RainCoverMinM));
			R->SetField(TEXT("max_m"), Point2(L.RainCoverMaxM));
			Root->SetField(TEXT("rain_cover"), MakeShared<FJsonValueObject>(R));
		}
		Root->SetField(TEXT("urban_outline"), Poly2(L.UrbanOutline));
		{
			TArray<FVal> Poly;
			for (const TArray<FVector2D>& P : L.UrbanPolygons) Poly.Add(Poly2(P));
			Root->SetField(TEXT("urban_polygons"), MakeShared<FJsonValueArray>(Poly));
		}
		{
			FObj Regions = MakeShared<FJsonObject>();
			TArray<FVal> PolyList;
			for (const FMACityFarmRegion& R : L.FarmRegions)
			{
				Regions->SetField(R.Id, Poly2(R.Polygon));
				PolyList.Add(Poly2(R.Polygon));
			}
			Root->SetField(TEXT("farm_regions"), MakeShared<FJsonValueObject>(Regions));
			Root->SetField(TEXT("farm_region_polygons"), MakeShared<FJsonValueArray>(PolyList));
		}
		// props
		{
			TArray<FVal> Ps;
			Ps.Reserve(L.Props.Num());
			for (const FMACityProp& P : L.Props)
			{
				FObj O = MakeShared<FJsonObject>();
				O->SetField(TEXT("category"), Str(P.Category));
				O->SetField(TEXT("subtype"), Str(P.Subtype));
				O->SetField(TEXT("at"), Point3(P.AtM));
				if (!P.EndM.IsNearlyZero())
				{
					O->SetField(TEXT("end"), Point3(P.EndM));
				}
				O->SetField(TEXT("yaw_deg"), Num(P.YawDeg));
				O->SetField(TEXT("scale"), Num(P.Scale));
				if (!P.Zone.IsEmpty())
				{
					O->SetField(TEXT("zone"), Str(P.Zone));
				}
				if (!P.OwnerId.IsEmpty())
				{
					O->SetField(TEXT("owner"), Str(P.OwnerId));
				}
				Ps.Add(MakeShared<FJsonValueObject>(O));
			}
			Root->SetField(TEXT("props"), MakeShared<FJsonValueArray>(Ps));
		}
		// city_gen metadata
		{
			FObj Cg = MakeShared<FJsonObject>();
			Cg->SetField(TEXT("region_name"), Str(L.RegionName));
			Cg->SetField(TEXT("world_seed"), Int(L.SourceWorldSeed));
			Cg->SetField(TEXT("target_settlement"), Str(L.TargetSettlement));
			Cg->SetField(TEXT("target_name"), Str(L.TargetName));
			Cg->SetField(TEXT("target_type"), Str(L.TargetType));
			Cg->SetField(TEXT("scope"), Str(L.Scope));
			TArray<FVal> CropM;
			CropM.Add(Point2(L.CropWorldMinM));
			CropM.Add(Point2(L.CropWorldMaxM));
			Cg->SetField(TEXT("crop_world_m"), MakeShared<FJsonValueArray>(CropM));
			Cg->SetField(TEXT("local_origin_world"), Point2(L.LocalOriginWorldM));
			{
				TArray<FVal> Ss;
				for (const FMACitySettlementMeta& S : L.Settlements)
				{
					FObj O = MakeShared<FJsonObject>();
					O->SetField(TEXT("id"), Str(S.Id));
					O->SetField(TEXT("name"), Str(S.Name));
					O->SetField(TEXT("type"), Str(S.Type));
					O->SetField(TEXT("centre"), Point2(S.Centre));
					O->SetField(TEXT("area_km2"), S.bHasArea ? Num(S.AreaKm2) : Null());
					O->SetField(TEXT("radius_m"), S.bHasRadius ? Num(S.RadiusM) : Null());
					O->SetField(TEXT("is_largest"), Bool(S.bIsLargest));
					TArray<FVal> Ds;
					for (const FMACityDistrictMeta& D : S.Districts)
					{
						FObj Do = MakeShared<FJsonObject>();
						Do->SetField(TEXT("type"), Str(D.Type));
						Do->SetField(TEXT("legacy_id"), Str(D.LegacyId));
						Do->SetField(TEXT("centre"), Point2(D.Centre));
						Do->SetField(TEXT("cells"), Int(D.Cells));
						Do->SetField(TEXT("share_pct"), Num(D.SharePct));
						Ds.Add(MakeShared<FJsonValueObject>(Do));
					}
					O->SetField(TEXT("districts"), MakeShared<FJsonValueArray>(Ds));
					Ss.Add(MakeShared<FJsonValueObject>(O));
				}
				Cg->SetField(TEXT("settlements"), MakeShared<FJsonValueArray>(Ss));
			}
			{
				TArray<FVal> Ps;
				for (const FMACityPoiMeta& P : L.Pois)
				{
					FObj O = MakeShared<FJsonObject>();
					O->SetField(TEXT("id"), Str(P.Id));
					O->SetField(TEXT("type"), Str(P.Type));
					O->SetField(TEXT("label"), Str(P.Label));
					O->SetField(TEXT("name"), Str(P.Name));
					O->SetField(TEXT("at"), Point2(P.AtM));
					O->SetField(TEXT("settlement_id"), P.bHasSettlementId ? Str(P.SettlementId) : Null());
					Ps.Add(MakeShared<FJsonValueObject>(O));
				}
				Cg->SetField(TEXT("pois"), MakeShared<FJsonValueArray>(Ps));
			}
			{
				FObj Ter = MakeShared<FJsonObject>();
				Ter->SetField(TEXT("heights"), Str(TEXT("level where built; hills grown towards surfaces.relief (City/Generate/MACityTerrain)")));
				Ter->SetField(TEXT("max_height_m"), Int(L.MaxHeightM));
				Cg->SetField(TEXT("terrain"), MakeShared<FJsonValueObject>(Ter));
			}
			{
				TArray<FVal> G;
				for (const FString& S : L.Gaps) G.Add(Str(S));
				Cg->SetField(TEXT("gaps"), MakeShared<FJsonValueArray>(G));
			}
			{
				TArray<FVal> N;
				for (const FString& S : L.Notes) N.Add(Str(S));
				Cg->SetField(TEXT("notes"), MakeShared<FJsonValueArray>(N));
			}
			Cg->SetField(TEXT("generator"), Str(L.Generator));
			Root->SetField(TEXT("city_gen"), MakeShared<FJsonValueObject>(Cg));
		}
		FString Out;
		const TSharedRef<TJsonWriter<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>> Writer = TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Out);
		FJsonSerializer::Serialize(Root.ToSharedRef(), Writer);
		return Out;
	}
}
