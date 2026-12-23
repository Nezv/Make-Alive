// Visuals 4: gritty facades and street furniture (MACityStreetFurniture.h).
#include "City/Runtime/MACityStreetFurniture.h"
#include "City/Runtime/MACityInteriorLook.h"
#include "City/Runtime/MACityRuntimeParts.h"

#include "City/Generate/MACityFacade.h"
#include "City/Generate/MACityLayout.h"
#include "City/Generate/MACityTerrain.h"
#include "City/Generate/MACityWater.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"

using namespace MACityParts;

namespace
{
	// ---- facades -----------------------------------------------------------------------------------------------------

	// P370: what a building's walls look like is the generator's choice (MACityFacade.h, FMACityBuilding::Facade): a look
	// of its own wall kind that its neighbours do not have. Here the look becomes materials.

	/** Far is the one material of the whole building at the distances where it is a few hundred triangles. */
	enum class ERole : uint8 { Wall, WallAlt, Trim, Roof, Metal, Ground, Glass, Far };

	struct FLook
	{
		FLinearColor Color;
		float Rough = 0.85f;
		float Metal = 0.f;
		float Grime = 0.65f; // M_Building GrimeStrength / M_Glass dust
		int32 Pattern = 0;   // M_Building Pattern: bricks, boards, panels (MACityFacade::EPattern)
	};

	/** The ground's height in Unreal cm (Layout.Ground.YM * 100): the foot of the materials' grime band. Set by Build. */
	double GGroundZCm = 0.0;

	FLinearColor Srgb(const TCHAR* Hex)
	{
		return FLinearColor::FromSRGBColor(FColor::FromHex(Hex));
	}

	FLinearColor SfScaled(const FLinearColor& C, float K)
	{
		return FLinearColor(FMath::Min(1.f, C.R * K), FMath::Min(1.f, C.G * K), FMath::Min(1.f, C.B * K), 1.f);
	}

	uint32 SfMix(uint32 H)
	{
		H ^= H >> 16;
		H *= 0x7feb352du;
		H ^= H >> 15;
		H *= 0x846ca68bu;
		H ^= H >> 16;
		return H;
	}

	/** A stable hash of a place in city metres (0.1 m), so the same city weathers the same way every run. */
	uint32 HashPlace(double X, double Z, uint32 Salt = 0)
	{
		const uint32 A = (uint32)FMath::RoundToInt(X * 10.0);
		const uint32 B = (uint32)FMath::RoundToInt(Z * 10.0);
		return SfMix(A * 73856093u ^ B * 19349663u ^ (Salt * 83492791u + 0x9e3779b9u));
	}

	double SfUnit(uint32 H) { return (double)(H & 0xffffff) / (double)0x1000000; }

	/** The game's picture grading raises the colours' strength a lot (a muted ochre came out mustard): half of it goes. */
	FLinearColor SfWeathered(const TCHAR* Hex)
	{
		return Srgb(Hex).Desaturate(0.5f);
	}

	FLook LookFor(ERole Role, int32 Variant, bool bLow)
	{
		const MACityFacade::FLook& P = MACityFacade::Looks()[Variant];
		const FLinearColor Wall = SfWeathered(P.WallHex);
		FLook L;
		L.Grime = P.Grime;
		switch (Role)
		{
		case ERole::Wall:    L.Color = Wall; L.Rough = P.Rough; L.Pattern = P.Pattern; break;
		case ERole::WallAlt: L.Color = SfScaled(Wall, 1.12f); L.Rough = FMath::Max(0.60f, P.Rough - 0.03f); break;
		case ERole::Trim:    L.Color = SfWeathered(P.TrimHex); L.Rough = FMath::Min(0.92f, P.Rough + 0.04f); L.Grime = FMath::Min(1.f, P.Grime + 0.2f); break; // grimy base and trim
		case ERole::Roof:    // the pattern only shows on a pitch; what is tall has a flat roof
			L.Color = SfWeathered(bLow ? P.RoofHex : TEXT("383b3c")); L.Rough = 0.90f; L.Grime = 0.4f; L.Pattern = MACityFacade::Shingles; break;
		case ERole::Far:     L.Color = Wall; L.Rough = P.Rough; break;
		case ERole::Metal:   L.Color = Srgb(TEXT("1b1d1f")); L.Rough = 0.50f; L.Metal = 0.6f; L.Grime = 0.5f; break;
		case ERole::Ground:  L.Color = Srgb(TEXT("454849")); L.Rough = 0.92f; L.Grime = 0.95f; break; // plinth / pad: dark weathered concrete
		case ERole::Glass:
		{
			// dark moody dusty glass 0d1216-151c20, slightly reflective (metallic 0.15), roughness 0.12-0.18
			static const TCHAR* const Tints[] = { TEXT("0d1216"), TEXT("11171a"), TEXT("151c20") };
			L.Color = Srgb(Tints[Variant % 3]); L.Rough = 0.12f + 0.03f * (float)(Variant % 3); L.Metal = 0.15f; L.Grime = 0.55f + 0.08f * (float)(Variant % 4); break;
		}
		}
		return L;
	}

	ERole SfRoleOf(const FStaticMaterial& Slot)
	{
		const FString Slotted = Slot.MaterialSlotName.ToString().ToLower();
		const FString Mat = Slot.MaterialInterface ? Slot.MaterialInterface->GetName().ToLower() : FString();
		if (Slotted == TEXT("far_frame")) return ERole::Far; // city_library.py FAR_SLOT
		if (Slotted.Contains(TEXT("glass")) || Slotted.Contains(TEXT("pane")) || Mat == TEXT("m_glass")) return ERole::Glass;
		if (Slotted.Contains(TEXT("trim"))) return ERole::Trim;
		if (Slotted.Contains(TEXT("roof"))) return ERole::Roof;
		if (Slotted.Contains(TEXT("metal")) || Slotted.Contains(TEXT("frame"))) return ERole::Metal;
		if (Slotted.Contains(TEXT("ground")) || Slotted.Contains(TEXT("floor")) || Slotted.Contains(TEXT("plinth"))
			|| Slotted.Contains(TEXT("pad")) || Slotted.Contains(TEXT("slab")) || Slotted.Contains(TEXT("step"))
			|| Slotted.Contains(TEXT("foundation")) || Slotted.Contains(TEXT("podium")) || Slotted.Contains(TEXT("paving"))
			|| Slotted.Contains(TEXT("pavement")) || (Slotted.Contains(TEXT("base")) && !Slotted.Contains(TEXT("wall")))) return ERole::Ground;
		if (Slotted.Contains(TEXT("wall_alt"))) return ERole::WallAlt;
		return ERole::Wall;
	}

	bool HasVector(UMaterialInterface* Material, const FName& Name)
	{
		TArray<FMaterialParameterInfo> Infos;
		TArray<FGuid> Ids;
		Material->GetAllVectorParameterInfo(Infos, Ids);
		return Infos.ContainsByPredicate([&Name](const FMaterialParameterInfo& I) { return I.Name == Name; });
	}

	/** A dynamic instance of Parent in this look; null when the material has no colour parameter to set. */
	UMaterialInstanceDynamic* MakeMid(UMaterialInterface* Parent, UObject* Outer, const FLook& Look)
	{
		if (!Parent)
		{
			return nullptr;
		}
		const FName Base(TEXT("BaseColor")), Plain(TEXT("Color"));
		const FName ColorName = HasVector(Parent, Base) ? Base : HasVector(Parent, Plain) ? Plain : NAME_None;
		if (ColorName.IsNone())
		{
			return nullptr;
		}
		UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Parent, Outer);
		if (Mid)
		{
			Mid->SetVectorParameterValue(ColorName, Look.Color);
			Mid->SetScalarParameterValue(TEXT("Roughness"), Look.Rough);
			Mid->SetScalarParameterValue(TEXT("Metallic"), Look.Metal);
			Mid->SetScalarParameterValue(TEXT("GrimeStrength"), Look.Grime); // ignored by a material without it
			Mid->SetScalarParameterValue(TEXT("Pattern"), (float)Look.Pattern);
			Mid->SetScalarParameterValue(TEXT("GroundZ"), (float)GGroundZCm);
		}
		return Mid;
	}

	/** A building's place in 0.1 m: what an instance of its mesh is found by. */
	FIntPoint SfPlaceKey(double X, double Z)
	{
		return FIntPoint(FMath::RoundToInt(X * 10.0), FMath::RoundToInt(Z * 10.0));
	}

	/** Splits every drawn building HISM into the looks its buildings have and gives each its own materials. */
	int32 WeatherFacades(UWorld* World, const FMACityLayout& Layout, UStaticMesh* Cube)
	{
		const int32 NumLooks = MACityFacade::Looks().Num();
		TMap<FIntPoint, int32> FacadeAt;
		FacadeAt.Reserve(Layout.Buildings.Num());
		for (const FMACityBuilding& B : Layout.Buildings)
		{
			if (B.Facade >= 0 && B.Facade < NumLooks)
			{
				FacadeAt.Add(SfPlaceKey(B.OriginM.X, B.OriginM.Z), B.Facade);
			}
		}
		TArray<UHierarchicalInstancedStaticMeshComponent*> Targets;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			if (!It->ActorHasTag(TEXT("MACityRuntime")))
			{
				continue;
			}
			TArray<UHierarchicalInstancedStaticMeshComponent*> Comps;
			It->GetComponents(Comps);
			for (UHierarchicalInstancedStaticMeshComponent* Comp : Comps)
			{
				// Drawn_<id>: the library meshes; Grey_<id>: the engine-cube boxes that stand in for a missing library mesh
				if (Comp && (Comp->GetName().StartsWith(TEXT("Drawn_")) || Comp->GetName().StartsWith(TEXT("Grey_"))))
				{
					Targets.Add(Comp);
				}
			}
		}

		UMaterialInterface* BasicShape = Cube ? Cube->GetMaterial(0) : nullptr;
		TMap<TTuple<int32, int32, const UMaterialInterface*>, UMaterialInstanceDynamic*> Cache;
		int32 Buildings = 0, Parts = 0, ParamMids = 0, FallbackMids = 0, NoMids = 0, Logged = 0;
		for (UHierarchicalInstancedStaticMeshComponent* Comp : Targets)
		{
			UStaticMesh* Mesh = Comp->GetStaticMesh();
			AActor* Owner = Comp->GetOwner();
			if (!Mesh || !Owner || Comp->GetInstanceCount() == 0)
			{
				continue;
			}
			TArray<TArray<FTransform>> Buckets;
			Buckets.SetNum(NumLooks);
			const bool bLow = Mesh->GetBounds().BoxExtent.Z < 700.0; // under 14 m a roof may be pitched
			for (int32 I = 0; I < Comp->GetInstanceCount(); ++I)
			{
				FTransform T;
				if (Comp->GetInstanceTransform(I, T, false))
				{
					const FVector P = T.GetLocation() / 100.0;
					const int32* Chosen = FacadeAt.Find(SfPlaceKey(P.X, P.Y)); // a grey box stands at its middle: any look
					Buckets[Chosen ? *Chosen : (int32)(HashPlace(P.X, P.Y) % NumLooks)].Add(T);
					++Buildings;
				}
			}
			const FString Profile = Comp->GetCollisionProfileName().ToString();
			const bool bShadow = Comp->CastShadow != 0;
			const FString BaseName = Comp->GetName();
			const TArray<FStaticMaterial>& Slots = Mesh->GetStaticMaterials();
			if (Logged < 6) // what the slots are called and what they hold, so a role that never matches shows in the log
			{
				++Logged;
				for (int32 S = 0; S < Slots.Num(); ++S)
				{
					UMaterialInterface* M = Slots[S].MaterialInterface;
					UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME facade slots %s[%d]: slot='%s' material='%s' params=%d role=%d"), *BaseName, S,
						*Slots[S].MaterialSlotName.ToString(), M ? *M->GetName() : TEXT("none"),
						M && HasVector(M, TEXT("BaseColor")) ? 1 : 0, (int32)SfRoleOf(Slots[S]));
				}
			}
			Comp->ClearInstances();
			bool bFirst = true;
			for (int32 V = 0; V < NumLooks; ++V)
			{
				if (Buckets[V].Num() == 0)
				{
					continue;
				}
				UHierarchicalInstancedStaticMeshComponent* Target = Comp;
				if (!bFirst)
				{
					Target = MakeHism(Owner, FString::Printf(TEXT("%s_w%d"), *BaseName, V), Mesh, *Profile, true, bShadow);
					if (!Target)
					{
						Target = Comp;
					}
				}
				bFirst = false;
				++Parts;
				if (Mesh->GetNumLODs() >= 3)
				{
					Target->SetCullDistances(0, 0); // the far version is a few hundred triangles in one draw: the skyline stays
				}
				else if (Target != Comp)
				{
					Target->SetCullDistances(Comp->InstanceStartCullDistance, Comp->InstanceEndCullDistance);
				}
				for (int32 S = 0; S < Slots.Num(); ++S)
				{
					if (MACityInteriorLook::IsInteriorSlot(Slots[S]))
					{
						continue; // P367: rooms keep their own look, not the facade's palette and grime
					}
					const ERole Role = SfRoleOf(Slots[S]);
					UMaterialInterface* Parent = Slots[S].MaterialInterface;
					const FLook Look = LookFor(Role, V, bLow);
					UMaterialInstanceDynamic*& Mid = Cache.FindOrAdd(MakeTuple(V, (int32)Role * 2 + (bLow ? 1 : 0), (const UMaterialInterface*)Parent));
					if (!Mid)
					{
						Mid = MakeMid(Parent, Owner, Look);
						if (Mid)
						{
							++ParamMids;
						}
						else
						{
							// an older library without M_Building's / M_Glass's parameters: the engine shape's colour only (glass
							// too: an opaque dark pane beats the old frosted grey)
							Mid = MakeMid(BasicShape, Owner, Look);
							++(Mid ? FallbackMids : NoMids);
						}
					}
					if (Mid)
					{
						Target->SetMaterial(S, Mid);
					}
				}
				Target->AddInstances(Buckets[V], false, false, true);
			}
		}
		UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME facades: components=%d parts=%d instances=%d chosen=%d material_instances parameterised=%d basic_shape_fallback=%d none=%d"),
			Targets.Num(), Parts, Buildings, FacadeAt.Num(), ParamMids, FallbackMids, NoMids);
		return Buildings;
	}

	// ---- placement helpers -------------------------------------------------------------------------------------------

	double SfSegDist(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		const FVector2D D = B - A;
		const double L2 = D.X * D.X + D.Y * D.Y;
		const double T = L2 > 1e-18 ? FMath::Clamp(FVector2D::DotProduct(P - A, D) / L2, 0.0, 1.0) : 0.0;
		return FVector2D::Distance(P, A + D * T);
	}

	bool InPolygon(const FVector2D& P, const TArray<FVector2D>& Poly)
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

	/** A square-cell index of boxes: what is near a point. */
	struct FBins
	{
		double Cell = 24.0;
		TMap<FIntPoint, TArray<int32>> Cells;

		FIntPoint Key(double X, double Z) const { return FIntPoint(FMath::FloorToInt32(X / Cell), FMath::FloorToInt32(Z / Cell)); }
		void Add(const FVector2D& Min, const FVector2D& Max, int32 Index)
		{
			const FIntPoint A = Key(Min.X, Min.Y), B = Key(Max.X, Max.Y);
			for (int32 X = A.X; X <= B.X; ++X)
			{
				for (int32 Y = A.Y; Y <= B.Y; ++Y)
				{
					Cells.FindOrAdd(FIntPoint(X, Y)).Add(Index);
				}
			}
		}
		const TArray<int32>* At(const FVector2D& P) const { return Cells.Find(Key(P.X, P.Y)); }
	};

	/** Points (doors, lamps) with a "anything within R" query, R up to one cell. */
	struct FPointBins
	{
		double Cell = 12.0;
		TArray<FVector2D> Points;
		TMap<FIntPoint, TArray<int32>> Cells;

		void Add(const FVector2D& P)
		{
			Cells.FindOrAdd(FIntPoint(FMath::FloorToInt32(P.X / Cell), FMath::FloorToInt32(P.Y / Cell))).Add(Points.Add(P));
		}
		bool Near(const FVector2D& P, double R) const
		{
			const int32 CX = FMath::FloorToInt32(P.X / Cell), CZ = FMath::FloorToInt32(P.Y / Cell);
			for (int32 X = CX - 1; X <= CX + 1; ++X)
			{
				for (int32 Z = CZ - 1; Z <= CZ + 1; ++Z)
				{
					if (const TArray<int32>* Found = Cells.Find(FIntPoint(X, Z)))
					{
						for (int32 I : *Found)
						{
							if (FVector2D::Distance(P, Points[I]) < R)
							{
								return true;
							}
						}
					}
				}
			}
			return false;
		}
	};

	bool SfHasText(const FString& Hay, const TCHAR* Needle) { return Hay.Contains(Needle, ESearchCase::IgnoreCase); }

	/** Hospital, civic and commercial buildings: the ones whose raised lot pad gets a pipe railing. The generator's
	 *  free-text fields (use, sector, zone, role, district, provision role) are matched by keyword; a building with
	 *  shopfronts, a civic provision block or on the main street counts too. */
	bool IsRailedUse(const FString& S, bool bCivicOnly)
	{
		static const TCHAR* const Civic[] = {
			TEXT("hospital"), TEXT("clinic"), TEXT("medic"), TEXT("health"), TEXT("civic"), TEXT("hall"), TEXT("police"),
			TEXT("fire"), TEXT("school"), TEXT("library"), TEXT("court"), TEXT("govern"), TEXT("municipal"), TEXT("church"),
			TEXT("public") };
		static const TCHAR* const Commercial[] = {
			TEXT("commerc"), TEXT("retail"), TEXT("shop"), TEXT("store"), TEXT("market"), TEXT("office"), TEXT("mall"),
			TEXT("bank"), TEXT("hotel"), TEXT("restaurant"), TEXT("cafe"), TEXT("pharmac"), TEXT("downtown"), TEXT("main"),
			TEXT("mixed") };
		for (const TCHAR* W : Civic)
		{
			if (SfHasText(S, W))
			{
				return true;
			}
		}
		if (!bCivicOnly)
		{
			for (const TCHAR* W : Commercial)
			{
				if (SfHasText(S, W))
				{
					return true;
				}
			}
		}
		return false;
	}

	bool IsIndustrial(const FString& S)
	{
		return SfHasText(S, TEXT("industr")) || SfHasText(S, TEXT("warehouse")) || SfHasText(S, TEXT("storage"))
			|| SfHasText(S, TEXT("depot")) || SfHasText(S, TEXT("factory")) || SfHasText(S, TEXT("garage")) || SfHasText(S, TEXT("yard"));
	}

	/** The furniture's instances, by mesh and by what it is made of. */
	struct FBatches
	{
		TArray<FTransform> SolidCyl;   // lamp bases and poles, fence pipes: block the player
		TArray<FTransform> DetailCyl;  // railings, lamp collars and finials: no collision
		TArray<FTransform> DetailCube; // lamp lanterns
		TArray<FTransform> WireCyl;    // fence wire, galvanised grey

		static FTransform Post(const FVector2D& P, double YM, double DiaCm, double FromCm, double ToCm)
		{
			return FTransform(FRotator::ZeroRotator, FVector(P.X * 100.0, P.Y * 100.0, YM * 100.0 + (FromCm + ToCm) * 0.5),
				FVector(DiaCm / 100.0, DiaCm / 100.0, (ToCm - FromCm) / 100.0));
		}
		static FTransform Beam(const FVector& P, const FVector& Q, double DiaCm)
		{
			const FVector D = Q - P;
			return FTransform(FRotationMatrix::MakeFromZ(D.GetSafeNormal()).ToQuat(), (P + Q) * 0.5,
				FVector(DiaCm / 100.0, DiaCm / 100.0, D.Size() / 100.0));
		}
		static FVector At(const FVector2D& P, double YM, double ZCm) { return FVector(P.X * 100.0, P.Y * 100.0, YM * 100.0 + ZCm); }
	};

	/** Walks a plan edge in 0.5 m steps and hands over each run of allowed samples, cut into panels of about PanelM. */
	void WalkEdge(const FVector2D& A, const FVector2D& B, double Phase, double Period, double Gap, double PanelM,
		TFunctionRef<bool(const FVector2D&)> Allowed, TFunctionRef<void(const FVector2D&, const FVector2D&, bool)> Panel)
	{
		const double Len = FVector2D::Distance(A, B);
		if (Len < 1.0)
		{
			return;
		}
		const FVector2D U = (B - A) / Len;
		const int32 Steps = FMath::CeilToInt32(Len / 0.5);
		double RunStart = -1.0, RunEnd = -1.0;
		auto Flush = [&]()
		{
			if (RunStart >= 0.0 && RunEnd - RunStart >= 1.0)
			{
				const int32 N = FMath::Max(1, FMath::RoundToInt32((RunEnd - RunStart) / PanelM));
				for (int32 K = 0; K < N; ++K)
				{
					const double S0 = RunStart + (RunEnd - RunStart) * K / N, S1 = RunStart + (RunEnd - RunStart) * (K + 1) / N;
					Panel(A + U * S0, A + U * S1, K == N - 1);
				}
			}
			RunStart = RunEnd = -1.0;
		};
		for (int32 K = 0; K <= Steps; ++K)
		{
			const double S = FMath::Min(Len, K * 0.5);
			const bool bGap = FMath::Fmod(S + Phase, Period) < Gap;
			if (!bGap && Allowed(A + U * S))
			{
				if (RunStart < 0.0)
				{
					RunStart = S;
				}
				RunEnd = S;
			}
			else
			{
				Flush();
			}
		}
		Flush();
	}
}

TArray<AActor*> MACityStreetFurniture::Build(UWorld* World, const FMACityLayout& Layout, const FMACityWater& Water, const FMACityTerrain& Terrain)
{
	TArray<AActor*> Made;
	if (!World)
	{
		return Made;
	}
	UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
	UStaticMesh* Cylinder = LoadBasicShape(TEXT("Cylinder"));
	GGroundZCm = Layout.PavementY * 100.0; // the walls stand on the lot pads: the materials' grime band starts there
	const int32 Weathered = WeatherFacades(World, Layout, Cube);

	// ---- the roads, buildings and doors the furniture keeps clear of ----
	FBins RoadBins;
	for (int32 I = 0; I < Layout.Roads.Num(); ++I)
	{
		const FMACityRoad& R = Layout.Roads[I];
		const double Pad = R.RoadWidthM * 0.5 + R.CurbWidthM + 2.0;
		RoadBins.Add(FVector2D(FMath::Min(R.A.X, R.B.X) - Pad, FMath::Min(R.A.Y, R.B.Y) - Pad),
			FVector2D(FMath::Max(R.A.X, R.B.X) + Pad, FMath::Max(R.A.Y, R.B.Y) + Pad), I);
	}
	FBins BuildingBins;
	FPointBins Doors, Lamps, Props;
	for (int32 I = 0; I < Layout.Buildings.Num(); ++I)
	{
		const FMACityBuilding& B = Layout.Buildings[I];
		if (B.Footprint.Num() >= 3)
		{
			FVector2D Min = B.Footprint[0], Max = B.Footprint[0];
			for (const FVector2D& P : B.Footprint)
			{
				Min = FVector2D(FMath::Min(Min.X, P.X), FMath::Min(Min.Y, P.Y));
				Max = FVector2D(FMath::Max(Max.X, P.X), FMath::Max(Max.Y, P.Y));
			}
			BuildingBins.Add(Min, Max, I);
		}
		for (const FMACityDoor& D : B.Doors) Doors.Add(FVector2D(D.AtM.X, D.AtM.Z));
		for (const FMACityDoor& D : B.Shopfronts) Doors.Add(FVector2D(D.AtM.X, D.AtM.Z));
		for (const FMACityPhysicsDoor& D : B.PhysicsDoors) Doors.Add(FVector2D(D.AtM.X, D.AtM.Z));
	}
	for (const FMACityLamp& L : Layout.Lamps)
	{
		Lamps.Add(FVector2D(L.AtM.X, L.AtM.Z));
	}
	for (const FMACityProp& Pr : Layout.Props)
	{
		Props.Add(FVector2D(Pr.AtM.X, Pr.AtM.Z));
	}
	auto OnRoad = [&](const FVector2D& P, double MarginM, int32 Skip)
	{
		if (const TArray<int32>* Close = RoadBins.At(P))
		{
			for (const int32 J : *Close)
			{
				const FMACityRoad& R = Layout.Roads[J];
				if (J != Skip && SfSegDist(P, R.A, R.B) < R.RoadWidthM * 0.5 + MarginM)
				{
					return true;
				}
			}
		}
		return false;
	};
	auto InBuilding = [&](const FVector2D& P)
	{
		if (const TArray<int32>* Close = BuildingBins.At(P))
		{
			for (const int32 J : *Close)
			{
				if (InPolygon(P, Layout.Buildings[J].Footprint))
				{
					return true;
				}
			}
		}
		return false;
	};
	auto Usable = [&](const FVector2D& P)
	{
		return P.X > Layout.Ground.MinM.X && P.X < Layout.Ground.MaxM.X && P.Y > Layout.Ground.MinM.Y && P.Y < Layout.Ground.MaxM.Y
			&& !Water.IsWet(P) && Terrain.HeightAt(P) - Layout.Ground.YM < 0.4 && !InBuilding(P);
	};

	FBatches Batch;
	int32 Railings = 0, FencePanels = 0, LampPosts = 0;

	// ---- vintage iron lamp posts along the pavements ----
	{
		const double SpacingM = 30.0;
		for (int32 I = 0; I < Layout.Roads.Num(); ++I)
		{
			const FMACityRoad& R = Layout.Roads[I];
			const double Len = FVector2D::Distance(R.A, R.B);
			if (R.Kind != TEXT("asphalt") || R.Tier < 3 || R.Tier > 4 || R.bBridge || R.bFarmTrack || R.CurbWidthM < 1.5 || Len < 12.0)
			{
				continue;
			}
			const FVector2D U = (R.B - R.A) / Len;
			const FVector2D N(-U.Y, U.X);
			for (int32 SideIndex = 0; SideIndex < 2; ++SideIndex)
			{
				const double Off = (SideIndex == 0 ? -1.0 : 1.0) * (R.RoadWidthM * 0.5 + R.CurbWidthM - 0.45);
				const double First = 6.0 + SfUnit(HashPlace(R.A.X, R.A.Y, 11 + SideIndex)) * 8.0 + (SideIndex == 1 ? SpacingM * 0.5 : 0.0);
				for (double S = First; S < Len - 5.0; S += SpacingM)
				{
					const FVector2D P = R.A + U * S + N * Off;
					if (!Usable(P) || OnRoad(P, 0.3, I) || Doors.Near(P, 3.5) || Lamps.Near(P, 10.0) || Props.Near(P, 2.0))
					{
						continue;
					}
					Lamps.Add(P);
					const double Y = Layout.PavementY;
					const double Yaw = 45.0 * (double)(HashPlace(P.X, P.Y, 3) % 4);
					const FVector At = FBatches::At(P, Y, 0.0);
					auto Cube3 = [&](double ZCm, double W, double D, double H, double RotYaw)
					{
						return FTransform(FRotator(0.0, Yaw + RotYaw, 0.0), At + FVector(0.0, 0.0, ZCm), FVector(W / 100.0, D / 100.0, H / 100.0));
					};
					Batch.SolidCyl.Add(FBatches::Post(P, Y, 36.0, 0.0, 30.0));   // plinth
					Batch.SolidCyl.Add(FBatches::Post(P, Y, 26.0, 30.0, 80.0));  // base
					Batch.SolidCyl.Add(FBatches::Post(P, Y, 11.0, 80.0, 380.0)); // pole
					Batch.DetailCyl.Add(FBatches::Post(P, Y, 16.0, 108.0, 116.0));
					Batch.DetailCyl.Add(FBatches::Post(P, Y, 17.0, 380.0, 388.0));
					Batch.DetailCube.Add(Cube3(408.0, 30.0, 30.0, 38.0, 0.0));   // lantern
					Batch.DetailCube.Add(Cube3(430.0, 44.0, 44.0, 6.0, 45.0));   // cap
					Batch.DetailCube.Add(Cube3(438.0, 24.0, 24.0, 10.0, 45.0));  // crown
					Batch.DetailCyl.Add(FBatches::Post(P, Y, 4.5, 440.0, 464.0)); // finial
					++LampPosts;
				}
			}
		}
	}

	// ---- pipe railings along paved plazas, with openings ----
	for (const FMACityPlaza& Plaza : Layout.Plazas)
	{
		if (Plaza.Kind == TEXT("greensward") || Plaza.Kind == TEXT("military_pad") || Plaza.Polygon.Num() < 3 || Railings > 6000)
		{
			continue;
		}
		const double Y = Plaza.YM;
		for (int32 I = 0; I < Plaza.Polygon.Num(); ++I)
		{
			const FVector2D& A = Plaza.Polygon[I];
			const FVector2D& B = Plaza.Polygon[(I + 1) % Plaza.Polygon.Num()];
			WalkEdge(A, B, SfUnit(HashPlace(A.X, A.Y, 5)) * 16.0, 16.0, 3.0, 2.2,
				[&](const FVector2D& P) { return Usable(P) && !OnRoad(P, 0.6, -1) && !Doors.Near(P, 3.5); },
				[&](const FVector2D& P, const FVector2D& Q, bool bLast)
				{
						for (const FVector2D& T : { P, (P + Q) * 0.5, Q })
						{
							if (Doors.Near(T, 3.5) || OnRoad(T, 0.6, -1))
							{
								return;
							}
						}
					Batch.DetailCyl.Add(FBatches::Post(P, Y, 6.0, 0.0, 105.0));
					if (bLast)
					{
						Batch.DetailCyl.Add(FBatches::Post(Q, Y, 6.0, 0.0, 105.0));
					}
					Batch.DetailCyl.Add(FBatches::Beam(FBatches::At(P, Y, 100.0), FBatches::At(Q, Y, 100.0), 4.8));
					Batch.DetailCyl.Add(FBatches::Beam(FBatches::At(P, Y, 55.0), FBatches::At(Q, Y, 55.0), 3.6));
					++Railings;
				});
		}
	}

	// ---- pipe railings along the raised lot pads of hospital / civic / commercial buildings (Pass 2B) ----
	// Every lot stands on a pad whose top is Layout.PavementY. The railing runs round the pad edge, 0.3 m inside it, as
	// 2.2 m panels with a 3.5 m opening every 14 m, no railing within 5 m of a door or shopfront, over a road or in a
	// building. Industrial lots keep their wire fence; 30 % of the commercial ones stay open.
	int32 PadRailings = 0, RailedLots = 0;
	{
		for (const FMACityBuilding& B : Layout.Buildings)
		{
			if (Railings + PadRailings > 9000 || B.Lot.Num() < 3)
			{
				break;
			}
			const bool bIndustrial = IsIndustrial(B.Use) || IsIndustrial(B.Sector) || IsIndustrial(B.Zone) || IsIndustrial(B.Role) || IsIndustrial(B.District);
			// hospital / civic (a provision block, or a civic word in any of the building's labels): always railed
			const bool bCivic = B.bHasProvision || !B.ProvisionRole.IsEmpty()
				|| IsRailedUse(B.Use, true) || IsRailedUse(B.Sector, true) || IsRailedUse(B.Zone, true) || IsRailedUse(B.Role, true)
				|| IsRailedUse(B.District, true);
			// commercial (shopfronts, the main street, a commercial word): 70 % of them, so the street is not caged
			const bool bCommercial = B.Shopfronts.Num() > 0 || B.bMainStreet
				|| IsRailedUse(B.Use, false) || IsRailedUse(B.Sector, false) || IsRailedUse(B.Zone, false) || IsRailedUse(B.Role, false)
				|| IsRailedUse(B.District, false);
			if (bIndustrial || !(bCivic || (bCommercial && HashPlace(B.OriginM.X, B.OriginM.Z, 21) % 100 < 70)))
			{
				continue;
			}
			FVector2D Center = FVector2D::ZeroVector;
			for (const FVector2D& P : B.Lot)
			{
				Center += P;
			}
			Center /= (double)B.Lot.Num();
			TArray<FVector2D> Edge; // the pad's outline pulled 0.3 m onto the pad
			for (const FVector2D& P : B.Lot)
			{
				const FVector2D In = Center - P;
				const double L = In.Size();
				Edge.Add(L > 1.0 ? P + In * (0.3 / L) : P);
			}
			const double Y = Layout.PavementY;
			const int32 Before = PadRailings;
			for (int32 I = 0; I < Edge.Num(); ++I)
			{
				const FVector2D& A = Edge[I];
				const FVector2D& C = Edge[(I + 1) % Edge.Num()];
				WalkEdge(A, C, SfUnit(HashPlace(A.X, A.Y, 23)) * 14.0, 14.0, 3.5, 2.2,
					[&](const FVector2D& P) { return Usable(P) && !OnRoad(P, 0.6, -1) && !Doors.Near(P, 5.0); },
					[&](const FVector2D& P, const FVector2D& Q, bool bLast)
					{
						Batch.DetailCyl.Add(FBatches::Post(P, Y, 6.0, 0.0, 105.0));
						if (bLast)
						{
							Batch.DetailCyl.Add(FBatches::Post(Q, Y, 6.0, 0.0, 105.0));
						}
						Batch.DetailCyl.Add(FBatches::Beam(FBatches::At(P, Y, 100.0), FBatches::At(Q, Y, 100.0), 4.8));
						Batch.DetailCyl.Add(FBatches::Beam(FBatches::At(P, Y, 55.0), FBatches::At(Q, Y, 55.0), 3.6));
						++PadRailings;
					});
			}
			if (PadRailings > Before)
			{
				++RailedLots;
			}
		}
		Railings += PadRailings;
	}

	// ---- post-and-wire fences round industrial lots and some empty parcels ----
	{
		auto Fence = [&](const TArray<FVector2D>& Poly)
		{
			const double Y = Layout.PavementY;
			for (int32 I = 0; I < Poly.Num(); ++I)
			{
				const FVector2D& A = Poly[I];
				const FVector2D& B = Poly[(I + 1) % Poly.Num()];
				const FVector2D EdgeDir = (B - A).GetSafeNormal();
				const FVector2D EdgeN(-EdgeDir.Y, EdgeDir.X);
				// alley mouth: buildings within ~2.4 m on both sides of the edge (gap < 5 m) keep a >= 2.5 m opening
				auto AlleyMouth = [&](const FVector2D& T)
				{
					for (double Along = -1.25; Along <= 1.26; Along += 1.25)
					{
						const FVector2D C = T + EdgeDir * Along;
						if (InBuilding(C + EdgeN * 2.4) && InBuilding(C - EdgeN * 2.4))
						{
							return true;
						}
					}
					return false;
				};
				WalkEdge(A, B, SfUnit(HashPlace(A.X, A.Y, 7)) * 26.0, 26.0, 4.5, 3.0,
					[&](const FVector2D& P)
					{
						return Usable(P) && !OnRoad(P, 1.0, -1) && !Doors.Near(P, 4.5)
							&& FVector2D::Distance(P, FVector2D(Layout.Spawn.AtM.X, Layout.Spawn.AtM.Z)) > 7.0;
					},
					[&](const FVector2D& P, const FVector2D& Q, bool bLast)
					{
						for (const FVector2D& T : { P, (P + Q) * 0.5, Q })
						{
							if (Doors.Near(T, 3.5) || AlleyMouth(T))
							{
								return;
							}
						}
						Batch.SolidCyl.Add(FBatches::Post(P, Y, 7.6, 0.0, 195.0));
						if (bLast)
						{
							Batch.SolidCyl.Add(FBatches::Post(Q, Y, 7.6, 0.0, 195.0));
						}
						Batch.SolidCyl.Add(FBatches::Beam(FBatches::At(P, Y, 190.0), FBatches::At(Q, Y, 190.0), 4.2));
						Batch.SolidCyl.Add(FBatches::Beam(FBatches::At(P, Y, 100.0), FBatches::At(Q, Y, 100.0), 3.0));
						Batch.DetailCyl.Add(FBatches::Beam(FBatches::At(P, Y, 14.0), FBatches::At(Q, Y, 14.0), 3.0));
						Batch.WireCyl.Add(FBatches::Beam(FBatches::At(P, Y, 14.0), FBatches::At(Q, Y, 190.0), 1.2));
						Batch.WireCyl.Add(FBatches::Beam(FBatches::At(Q, Y, 14.0), FBatches::At(P, Y, 190.0), 1.2));
						++FencePanels;
					});
			}
		};
		for (const FMACityBuilding& B : Layout.Buildings)
		{
			if (FencePanels < 4000 && B.Lot.Num() >= 3
				&& (IsIndustrial(B.Use) || IsIndustrial(B.Sector) || IsIndustrial(B.Zone) || IsIndustrial(B.Role) || IsIndustrial(B.District)))
			{
				Fence(B.Lot);
			}
		}
		for (const FMACityWave3Lot& Lot : Layout.Wave3Lots)
		{
			const bool bPick = IsIndustrial(Lot.Sector) || IsIndustrial(Lot.District) || HashPlace(Lot.Center.X, Lot.Center.Y, 9) % 100 < 45;
			if (FencePanels < 4000 && bPick && Lot.Polygon.Num() >= 3)
			{
				Fence(Lot.Polygon);
			}
		}
	}

	// ---- the instances ----
	const bool bAny = Batch.SolidCyl.Num() + Batch.DetailCyl.Num() + Batch.DetailCube.Num() + Batch.WireCyl.Num() > 0;
	AActor* Actor = bAny ? SpawnStageActor(World) : nullptr;
	if (Actor)
	{
		Made.Add(Actor);
		const FLook Iron{ Srgb(TEXT("1c1e20")), 0.55f, 0.35f };
		const FLook Galvanised{ Srgb(TEXT("575b5d")), 0.60f, 0.5f };
		auto Add = [&](UStaticMesh* Mesh, const TCHAR* Name, const TCHAR* Profile, bool bShadow, const FLook& Look,
			const TArray<FTransform>& Transforms, int32 CullCm)
		{
			if (!Mesh || Transforms.Num() == 0)
			{
				return;
			}
			if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, Name, Mesh, Profile, true, bShadow))
			{
				if (UMaterialInstanceDynamic* Mid = MakeMid(Mesh->GetMaterial(0), Actor, Look))
				{
					Comp->SetMaterial(0, Mid);
				}
				if (CullCm > 0)
				{
					Comp->SetCullDistances(0, CullCm);
				}
				Comp->AddInstances(Transforms, false, false, true);
			}
		};
		Add(Cylinder, TEXT("FurnitureSolid"), TEXT("BlockAll"), true, Iron, Batch.SolidCyl, 0);
		Add(Cylinder, TEXT("FurnitureIron"), TEXT("NoCollision"), true, Iron, Batch.DetailCyl, 0);
		Add(Cube, TEXT("FurnitureLantern"), TEXT("NoCollision"), true, Iron, Batch.DetailCube, 0);
		Add(Cylinder, TEXT("FurnitureWire"), TEXT("NoCollision"), false, Galvanised, Batch.WireCyl, 15000);

		// the layout's own lamp posts (engine shapes, no material) are dark iron too
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			if (!It->ActorHasTag(TEXT("MACityRuntime")))
			{
				continue;
			}
			TArray<UHierarchicalInstancedStaticMeshComponent*> Comps;
			It->GetComponents(Comps);
			for (UHierarchicalInstancedStaticMeshComponent* Comp : Comps)
			{
				const FString Name = Comp ? Comp->GetName() : FString();
				if (Name.StartsWith(TEXT("Lamp")) && !Name.StartsWith(TEXT("LampGlow")) && Comp->GetStaticMesh())
				{
					if (UMaterialInstanceDynamic* Mid = MakeMid(Comp->GetStaticMesh()->GetMaterial(0), *It, Iron))
					{
						Comp->SetMaterial(0, Mid);
					}
				}
			}
		}
	}
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage StreetFurniture: weathered_buildings=%d lamp_posts=%d railing_panels=%d (pad_railing_panels=%d on %d lots, plazas=%d) fence_panels=%d"),
		Weathered, LampPosts, Railings, PadRailings, RailedLots, Layout.Plazas.Num(), FencePanels);
	return Made;
}
