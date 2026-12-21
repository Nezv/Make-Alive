#include "City/Runtime/MACityCorridorProps.h"
#include "City/Runtime/MACityRuntimeParts.h"

#include "City/Generate/MACityLayout.h"
#include "City/Generate/MACityTerrain.h"
#include "City/Generate/MACityWater.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Math/RandomStream.h"

#include <cmath>

using namespace MACityParts;

namespace
{
	// ---------------------------------------------------------------- tuning (metres unless said)

	const int32 MaxTrees = 20000;           // P347: was 24000; far belt thinned below
	const double TreeRoadClearM = 3.9;      // trunk centre beyond the sidewalk's outer edge (3.5-4.5: trunks frame the street, no clipping)
	const double TreeRoadsideM = 8.0;       // within this of a road: tall slender pine/spruce only, fat low-branched fir stays back
	const double TreeLotMarginM = 2.5;      // beyond a lot's edge
	const double TreeSpacingM = 2.6;        // nearest neighbour
	const double EdgeBeltM = 95.0;          // the misty treeline: this deep inside the ground's edge
	const double EdgeCoreM = 45.0;          // where it is nearly solid
	const double RoadReachM = 45.0;         // roads further than this do not matter to a tree
	const double CollideNearRoadM = 40.0;   // trees this close to a road get a trunk
	// P347: tightened render cull distances per tier, in cm (near/mid used to share 600 m, far 1600 m!)
	const double NearCullCm = 6000.0;   // 60 m
	const double MidCullCm = 5000.0;    // 50 m
	const double FarCullCm = 40000.0;   // 400 m: horizon belt still shows, far past it is cut
	// P347: wind WPO shuts off beyond these distances per tier (cm); near trees keep their wind
	const int32 NearWindCm = 12000;
	const int32 MidWindCm = 3500;
	const int32 FarWindCm = 2500;
	const int32 ForestWindCm = 3500;
	const int32 ForestCullCm = 6000;
	const double PoleSpacingMin = 38.0;
	const double PoleSpacingMax = 45.0;
	const int32 WireSegments = 8;
	const int32 WiresPerSpan = 4;

	struct FSpecies
	{
		const TCHAR* Id;
		double HeightM;   // trees.json bounds.height_m at scale 1
	};
	const FSpecies GSpecies[7] = {
		{TEXT("spruce_tall"), 18.33},
		{TEXT("pine_tall"), 17.44},
		{TEXT("fir_dense"), 12.84},
		{TEXT("pine_sapling"), 5.32},
		// P341: Poly Haven pine card trees (slots trunk + needles, keep their own M_PineTrunk / M_PineNeedles)
		{TEXT("pine_01_a"), 19.80},
		{TEXT("pine_01_b"), 15.25},
		{TEXT("pine_01_c"), 17.81},
	};
	const int32 NumSpecies = (int32)(sizeof(GSpecies) / sizeof(GSpecies[0]));

	enum ETreeClass : int32 { ClassNear = 0, ClassMid = 1, ClassFar = 2 };

	// rich deep Pacific Northwest evergreens: bark, foliage_dark, foliage_light (linear). Near/mid: dark slot ~ sRGB #1c2c1f
	// (deep spruce), light slot ~ #2e412c-#37502c (olive pine), clearly apart so crowns have depth. The far class is lighter
	// and a cool green-grey so the belt fades into the fog like hills.
	const FLinearColor GTreeTint[3][3] = {
		{FLinearColor(0.040f, 0.030f, 0.022f), FLinearColor(0.0116f, 0.0252f, 0.0137f), FLinearColor(0.030f, 0.060f, 0.026f)},
		{FLinearColor(0.040f, 0.030f, 0.022f), FLinearColor(0.0135f, 0.0290f, 0.0160f), FLinearColor(0.034f, 0.066f, 0.029f)},
		{FLinearColor(0.040f, 0.036f, 0.032f), FLinearColor(0.026f, 0.048f, 0.040f), FLinearColor(0.044f, 0.076f, 0.060f)},
	};
	const TCHAR* GTreeParents[3] = {TEXT("MI_Tree_bark"), TEXT("MI_Tree_foliage_dark"), TEXT("MI_Tree_foliage_light")};

	// ---------------------------------------------------------------- small geometry helpers

	bool IsDenseUrban(const FMACityBuilding& B)
	{
		const FString& D = B.WorldDistrict.IsEmpty() ? B.District : B.WorldDistrict;
		return D == TEXT("downtown") || D == TEXT("old_town") || D == TEXT("commercial_strip")
			|| D == TEXT("civic") || D == TEXT("harbour") || D == TEXT("industrial") || B.HeightM >= 10.0;
	}

	bool IsUrbanCoast(const FMACityCoastSegment& Seg)
	{
		return Seg.CoastType == TEXT("promenade") || Seg.CoastType == TEXT("quay") || Seg.CoastType == TEXT("bridge_abutment");
	}

	double SegDist(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		return FVector2D::Distance(P, FMath::ClosestPointOnSegment2D(P, A, B));
	}

	bool InPoly(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		bool bIn = false;
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[J];
			if ((A.Y > P.Y) != (B.Y > P.Y) && P.X < (B.X - A.X) * (P.Y - A.Y) / (B.Y - A.Y) + A.X)
			{
				bIn = !bIn;
			}
		}
		return bIn;
	}

	double PolyEdgeDist(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		double Best = 1e9;
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			Best = FMath::Min(Best, SegDist(P, Poly[I], Poly[J]));
		}
		return Best;
	}

	bool Bounds(const TArray<FVector2D>& Poly, FVector2D& Min, FVector2D& Max)
	{
		if (Poly.Num() < 3)
		{
			return false;
		}
		Min = Max = Poly[0];
		for (const FVector2D& P : Poly)
		{
			Min.X = FMath::Min(Min.X, P.X);
			Min.Y = FMath::Min(Min.Y, P.Y);
			Max.X = FMath::Max(Max.X, P.X);
			Max.Y = FMath::Max(Max.Y, P.Y);
		}
		return true;
	}

	/** Indices by the cells their (padded) box touches. */
	struct FCellGrid
	{
		double Cell = 32.0;
		TMap<FIntPoint, TArray<int32>> Map;

		FIntPoint Key(double X, double Z) const { return FIntPoint(FMath::FloorToInt32(X / Cell), FMath::FloorToInt32(Z / Cell)); }

		void AddBox(const FVector2D& Min, const FVector2D& Max, double Pad, int32 Id)
		{
			const FIntPoint K0 = Key(Min.X - Pad, Min.Y - Pad);
			const FIntPoint K1 = Key(Max.X + Pad, Max.Y + Pad);
			for (int32 Z = K0.Y; Z <= K1.Y; ++Z)
			{
				for (int32 X = K0.X; X <= K1.X; ++X)
				{
					Map.FindOrAdd(FIntPoint(X, Z)).Add(Id);
				}
			}
		}

		const TArray<int32>* Find(const FVector2D& P) const { return Map.Find(Key(P.X, P.Y)); }
	};

	/** Discs (x, z, radius) to keep clear. */
	struct FPointGrid
	{
		double Cell = 24.0;
		TMap<FIntPoint, TArray<FVector>> Map;

		FIntPoint Key(double X, double Z) const { return FIntPoint(FMath::FloorToInt32(X / Cell), FMath::FloorToInt32(Z / Cell)); }
		void Add(const FVector2D& P, double R) { Map.FindOrAdd(Key(P.X, P.Y)).Add(FVector(P.X, P.Y, R)); }
		bool Hit(const FVector2D& P) const
		{
			const FIntPoint K = Key(P.X, P.Y);
			for (int32 Dz = -1; Dz <= 1; ++Dz)
			{
				for (int32 Dx = -1; Dx <= 1; ++Dx)
				{
					if (const TArray<FVector>* A = Map.Find(FIntPoint(K.X + Dx, K.Y + Dz)))
					{
						for (const FVector& V : *A)
						{
							if (FVector2D::DistSquared(P, FVector2D(V.X, V.Y)) < V.Z * V.Z)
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

	/** Door / shopfront / garage mouths: an oriented box in front (and a little behind and beside) each; radial if no normal. */
	struct FOpeningGrid
	{
		struct FMouth
		{
			FVector2D At = FVector2D::ZeroVector;
			FVector2D N = FVector2D::ZeroVector;
			double HalfW = 2.6;
			bool bNormal = false;
		};
		static constexpr double ForwardM = 4.5;  // clear ahead of the opening
		static constexpr double BackM = 2.5;     // behind / beside
		static constexpr double LateralM = 2.6;  // minimum half width
		static constexpr double RadialM = 4.5;   // no outward normal known
		double Cell = 12.0;
		TArray<FMouth> Mouths;
		TMap<FIntPoint, TArray<int32>> Map;

		FIntPoint Key(double X, double Z) const { return FIntPoint(FMath::FloorToInt32(X / Cell), FMath::FloorToInt32(Z / Cell)); }

		void Add(const FVector2D& At, const FVector2D& Normal, double WidthM)
		{
			FMouth M;
			M.At = At;
			const double Len = Normal.Size();
			M.bNormal = Len > 0.2;
			M.N = M.bNormal ? Normal / Len : FVector2D::ZeroVector;
			M.HalfW = FMath::Max(LateralM, WidthM * 0.5 + 1.0);
			Map.FindOrAdd(Key(At.X, At.Y)).Add(Mouths.Add(M));
		}

		bool Hit(const FVector2D& P) const
		{
			const FIntPoint K = Key(P.X, P.Y);
			for (int32 Dz = -1; Dz <= 1; ++Dz)
			{
				for (int32 Dx = -1; Dx <= 1; ++Dx)
				{
					const TArray<int32>* A = Map.Find(FIntPoint(K.X + Dx, K.Y + Dz));
					if (!A)
					{
						continue;
					}
					for (int32 Id : *A)
					{
						const FMouth& M = Mouths[Id];
						const FVector2D D = P - M.At;
						if (!M.bNormal)
						{
							if (D.SizeSquared() < RadialM * RadialM)
							{
								return true;
							}
							continue;
						}
						const double Fwd = FVector2D::DotProduct(D, M.N);
						const double Lat = FMath::Abs(D.X * -M.N.Y + D.Y * M.N.X);
						if (Fwd >= -BackM && Fwd <= ForwardM + 0.5 && Lat <= M.HalfW)
						{
							return true;
						}
						if (D.SizeSquared() < BackM * BackM)
						{
							return true;
						}
					}
				}
			}
			return false;
		}
	};

	struct FRoadRef
	{
		FVector2D A = FVector2D::ZeroVector;
		FVector2D B = FVector2D::ZeroVector;
		/** Half the carriageway plus the sidewalk: the corridor's half width. */
		double Outer = 0.0;
		bool bPoleRoad = false;
	};

	struct FCityPoly
	{
		const TArray<FVector2D>* P = nullptr;
		FVector2D Min = FVector2D::ZeroVector;
		FVector2D Max = FVector2D::ZeroVector;
		bool Near(const FVector2D& Q, double Pad) const
		{
			return Q.X >= Min.X - Pad && Q.X <= Max.X + Pad && Q.Y >= Min.Y - Pad && Q.Y <= Max.Y + Pad;
		}
	};

	struct FWorldCtx
	{
		const FMACityLayout& L;
		const FMACityWater& Water;
		const FMACityTerrain& Terrain;

		TArray<FRoadRef> Roads;
		FCellGrid RoadGrid;
		TArray<FCityPoly> Lots;        // per building: the lot (or the footprint when it has no lot)
		TArray<FCityPoly> Footprints;  // per building: the footprint (or the lot)
		FCellGrid LotGrid;
		TArray<FCityPoly> Plazas;
		TArray<bool> PlazaIsPark;
		TArray<FCityPoly> Farms;
		TArray<FCityPoly> Wave3;
		TArray<FVector2D> Wave3Centre;
		TArray<double> Wave3Radius;
		FPointGrid TreeBlock;
		FPointGrid PoleBlock;
		/** Exterior keep-out in front of doors, shopfronts, garages (trees and poles never stand there). */
		FOpeningGrid OpeningBlock;
		/** Dense urban buildings (multi-story / urban districts): 26 m corridor tree exclusion around lot/footprint. */
		FCellGrid DenseGrid;
		struct FCoastSegRef
		{
			FVector2D A = FVector2D::ZeroVector;
			FVector2D B = FVector2D::ZeroVector;
			FVector2D NA = FVector2D::ZeroVector;
			FVector2D NB = FVector2D::ZeroVector;
			bool bHasNormals = false;
			double Reach = 0.0;
		};
		TArray<FCoastSegRef> UrbanCoast;
		FCellGrid CoastGrid;
		static constexpr double DenseUrbanPadM = 26.0;

		FWorldCtx(const FMACityLayout& InL, const FMACityWater& InW, const FMACityTerrain& InT) : L(InL), Water(InW), Terrain(InT) {}

		void Build()
		{
			for (const FMACityRoad& R : L.Roads)
			{
				if (FVector2D::Distance(R.A, R.B) < 0.5)
				{
					continue;
				}
				FRoadRef Ref;
				Ref.A = R.A;
				Ref.B = R.B;
				Ref.Outer = R.RoadWidthM * 0.5 + FMath::Max(0.0, R.CurbWidthM);
				Ref.bPoleRoad = R.Kind == TEXT("asphalt") && R.Tier >= 1 && R.Tier <= 3 && !R.bBridge && !R.bFarmTrack
					&& !R.bMilitaryAccess && !R.bMilitaryParade;
				const int32 Id = Roads.Add(Ref);
				RoadGrid.AddBox(FVector2D(FMath::Min(R.A.X, R.B.X), FMath::Min(R.A.Y, R.B.Y)),
					FVector2D(FMath::Max(R.A.X, R.B.X), FMath::Max(R.A.Y, R.B.Y)), RoadReachM + Ref.Outer, Id);
			}
			for (const FMACityBuilding& B : L.Buildings)
			{
				FCityPoly Lot, Foot;
				const TArray<FVector2D>& LotPoly = B.Lot.Num() >= 3 ? B.Lot : B.Footprint;
				const TArray<FVector2D>& FootPoly = B.Footprint.Num() >= 3 ? B.Footprint : B.Lot;
				if (Bounds(LotPoly, Lot.Min, Lot.Max))
				{
					Lot.P = &LotPoly;
					Bounds(FootPoly, Foot.Min, Foot.Max);
					Foot.P = &FootPoly;
					const int32 Id = Lots.Add(Lot);
					Footprints.Add(Foot);
					LotGrid.AddBox(Lot.Min, Lot.Max, TreeLotMarginM + 1.0, Id);
					if (IsDenseUrban(B))
					{
						const FVector2D DMin = FVector2D::Min(Lot.Min, Foot.Min);
						const FVector2D DMax = FVector2D::Max(Lot.Max, Foot.Max);
						DenseGrid.AddBox(DMin, DMax, DenseUrbanPadM, Id);
					}
				}
			}
			for (const FMACityCoastSegment& Seg : L.CoastSegments)
			{
				if (!IsUrbanCoast(Seg) || Seg.BankLine.Num() < 2)
				{
					continue;
				}
				const double Reach = FMath::Max(0.0, Seg.WidthM) + 3.0;
				const bool bHasNormals = Seg.LandNormals.Num() == Seg.BankLine.Num();
				for (int32 I = 0; I + 1 < Seg.BankLine.Num(); ++I)
				{
					FCoastSegRef Ref;
					Ref.A = Seg.BankLine[I];
					Ref.B = Seg.BankLine[I + 1];
					if (bHasNormals)
					{
						Ref.NA = Seg.LandNormals[I];
						Ref.NB = Seg.LandNormals[I + 1];
						Ref.bHasNormals = true;
					}
					Ref.Reach = Reach;
					const int32 Id = UrbanCoast.Add(Ref);
					CoastGrid.AddBox(FVector2D::Min(Ref.A, Ref.B), FVector2D::Max(Ref.A, Ref.B), Reach, Id);
				}
			}
			for (const FMACityPlaza& P : L.Plazas)
			{
				FCityPoly Q;
				if (Bounds(P.Polygon, Q.Min, Q.Max))
				{
					Q.P = &P.Polygon;
					Plazas.Add(Q);
					PlazaIsPark.Add(P.Kind == TEXT("school_yard") || P.Kind == TEXT("greensward"));
				}
			}
			for (const FMACityFarm& F : L.Farms)
			{
				FCityPoly Q;
				if (Bounds(F.Polygon, Q.Min, Q.Max))
				{
					Q.P = &F.Polygon;
					Farms.Add(Q);
				}
			}
			for (const FMACityWave3Lot& W : L.Wave3Lots)
			{
				FCityPoly Q;
				if (Bounds(W.Polygon, Q.Min, Q.Max))
				{
					Q.P = &W.Polygon;
				}
				Wave3.Add(Q);
				Wave3Centre.Add(W.Center);
				Wave3Radius.Add(FMath::Max(2.0, FMath::Min(W.WidthM, W.DepthM) * 0.45));
			}
			// things a tree or a pole must not grow through
			for (const FMACityLamp& Lamp : L.Lamps)
			{
				TreeBlock.Add(FVector2D(Lamp.AtM.X, Lamp.AtM.Z), 2.2);
				PoleBlock.Add(FVector2D(Lamp.AtM.X, Lamp.AtM.Z), 1.8);
			}
			for (const FMACityTree& T : L.Forest)
			{
				TreeBlock.Add(FVector2D(T.AtM.X, T.AtM.Z), 3.6);
			}
			for (const FMACityBarricade& B : L.Barricades)
			{
				const double R = FMath::Max(3.0, FMath::Max(B.SizeM.X, B.SizeM.Y) * 0.6);
				TreeBlock.Add(FVector2D(B.AtM.X, B.AtM.Z), R + 1.0);
				PoleBlock.Add(FVector2D(B.AtM.X, B.AtM.Z), R + 1.0);
			}
			// buildings' openings (the layout carries no fire-escape landing field, so none is added)
			for (const FMACityBuilding& B : L.Buildings)
			{
				for (const FMACityDoor& D : B.Doors)
				{
					OpeningBlock.Add(FVector2D(D.AtM.X, D.AtM.Z), D.Normal, D.WidthM);
				}
				for (const FMACityDoor& D : B.Shopfronts)
				{
					OpeningBlock.Add(FVector2D(D.AtM.X, D.AtM.Z), D.Normal, D.WidthM);
				}
				for (const FMACityPhysicsDoor& D : B.PhysicsDoors)
				{
					if (D.Kind != TEXT("inner"))
					{
						OpeningBlock.Add(FVector2D(D.AtM.X, D.AtM.Z), FVector2D::ZeroVector, D.WidthM);
					}
				}
			}
			for (const FMACityProp& Pr : L.Props)
			{
				if (Pr.Subtype == TEXT("alley_wire") || Pr.Category == TEXT("alley_wire"))
				{
					continue;
				}
				TreeBlock.Add(FVector2D(Pr.AtM.X, Pr.AtM.Z), 1.8);
				PoleBlock.Add(FVector2D(Pr.AtM.X, Pr.AtM.Z), 1.5);
			}
			for (const FMACityCover& Cv : L.Cover)
			{
				TreeBlock.Add(FVector2D(Cv.AtM.X, Cv.AtM.Z), 2.2);
				PoleBlock.Add(FVector2D(Cv.AtM.X, Cv.AtM.Z), 1.8);
			}
			TreeBlock.Add(FVector2D(L.Spawn.AtM.X, L.Spawn.AtM.Z), 14.0);
			PoleBlock.Add(FVector2D(L.Spawn.AtM.X, L.Spawn.AtM.Z), 3.0);
			if (L.GateWidthM > 0.0 && !L.GateAtM.IsZero())
			{
				TreeBlock.Add(L.GateAtM, FMath::Max(14.0, L.GateWidthM * 1.2));
			}
		}

		/** Distance from P to the nearest sidewalk's outer edge (negative inside a road corridor). Skip: road ids to ignore. */
		double RoadEdgeDist(const FVector2D& P, const TSet<int32>* Skip = nullptr) const
		{
			double Best = 1e9;
			if (const TArray<int32>* C = RoadGrid.Find(P))
			{
				for (int32 Id : *C)
				{
					if (Skip && Skip->Contains(Id))
					{
						continue;
					}
					const FRoadRef& R = Roads[Id];
					Best = FMath::Min(Best, SegDist(P, R.A, R.B) - R.Outer);
				}
			}
			return Best;
		}

		bool InLot(const FVector2D& P, double Margin) const
		{
			if (const TArray<int32>* C = LotGrid.Find(P))
			{
				for (int32 Id : *C)
				{
					const FCityPoly& Q = Lots[Id];
					if (Q.Near(P, Margin) && (InPoly(P, *Q.P) || PolyEdgeDist(P, *Q.P) < Margin))
					{
						return true;
					}
				}
			}
			return false;
		}

		bool InDenseUrban(const FVector2D& P, double Margin = DenseUrbanPadM) const
		{
			if (const TArray<int32>* C = DenseGrid.Find(P))
			{
				for (int32 Id : *C)
				{
					const FCityPoly& Lot = Lots[Id];
					if (Lot.P && Lot.Near(P, Margin) && (InPoly(P, *Lot.P) || PolyEdgeDist(P, *Lot.P) < Margin))
					{
						return true;
					}
					const FCityPoly& Foot = Footprints[Id];
					if (Foot.P && Foot.Near(P, Margin) && (InPoly(P, *Foot.P) || PolyEdgeDist(P, *Foot.P) < Margin))
					{
						return true;
					}
				}
			}
			return false;
		}

		bool InUrbanCoast(const FVector2D& P) const
		{
			if (const TArray<int32>* C = CoastGrid.Find(P))
			{
				for (int32 Id : *C)
				{
					const FCoastSegRef& Ref = UrbanCoast[Id];
					const FVector2D Q = FMath::ClosestPointOnSegment2D(P, Ref.A, Ref.B);
					if (FVector2D::DistSquared(P, Q) > Ref.Reach * Ref.Reach)
					{
						continue;
					}
					if (Ref.bHasNormals)
					{
						const double SegLenSq = FVector2D::DistSquared(Ref.A, Ref.B);
						const double T = SegLenSq > 1e-6 ? FMath::Clamp(FVector2D::DotProduct(P - Ref.A, Ref.B - Ref.A) / SegLenSq, 0.0, 1.0) : 0.0;
						const FVector2D N = FMath::Lerp(Ref.NA, Ref.NB, T).GetSafeNormal();
						if (!N.IsNearlyZero() && FVector2D::DotProduct(P - Q, N) < -1.0)
						{
							continue;
						}
					}
					return true;
				}
			}
			return false;
		}

		bool InFootprint(const FVector2D& P, double Margin) const
		{
			if (const TArray<int32>* C = LotGrid.Find(P))
			{
				for (int32 Id : *C)
				{
					const FCityPoly& Q = Footprints[Id];
					if (Q.P && Q.Near(P, Margin) && (InPoly(P, *Q.P) || PolyEdgeDist(P, *Q.P) < Margin))
					{
						return true;
					}
				}
			}
			return false;
		}

		bool WetNear(const FVector2D& P, double R) const
		{
			if (!Water.HasWater())
			{
				return false;
			}
			return Water.IsWet(P) || Water.IsWet(P + FVector2D(R, 0.0)) || Water.IsWet(P - FVector2D(R, 0.0))
				|| Water.IsWet(P + FVector2D(0.0, R)) || Water.IsWet(P - FVector2D(0.0, R));
		}

		bool InWave3(const FVector2D& P) const
		{
			for (int32 I = 0; I < Wave3.Num(); ++I)
			{
				if (Wave3[I].P)
				{
					if (Wave3[I].Near(P, 0.0) && InPoly(P, *Wave3[I].P))
					{
						return true;
					}
				}
				else if (FVector2D::Distance(P, Wave3Centre[I]) < Wave3Radius[I])
				{
					return true;
				}
			}
			return false;
		}

		double GroundYAtTree(const FVector2D& P) const
		{
			const double H = Terrain.HeightAt(P);
			const double Rise = H - L.Ground.YM;
			// sink 0.25 m at most, never above the ground: on a shore ramp below the datum Rise < 0, so use |Rise|
			const double Sink = FMath::Min(FMath::Abs(Rise), 0.25);
			return H - Sink;
		}
	};

	// ---------------------------------------------------------------- materials

	UMaterialInstanceDynamic* MakeMid(UObject* Outer, const TCHAR* ParentName, const FLinearColor& Tint, double Wind)
	{
		const FString Path = FString::Printf(TEXT("/Game/CityKit/Trees/%s.%s"), ParentName, ParentName);
		UMaterialInterface* Parent = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (!Parent)
		{
			return nullptr;
		}
		UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Parent, Outer);
		if (Mid)
		{
			Mid->SetVectorParameterValue(TEXT("Tint"), Tint);
			if (Wind >= 0.0)
			{
				Mid->SetScalarParameterValue(TEXT("WindStrength"), (float)Wind);
			}
		}
		return Mid;
	}

	/** 0 bark, 1 foliage_dark, 2 foliage_light, -1 unknown. */
	int32 TreeSlotKey(const FString& Name)
	{
		const FString N = Name.ToLower();
		if (N.Contains(TEXT("foliage_light"))) return 2;
		if (N.Contains(TEXT("foliage_dark"))) return 1;
		if (N.Contains(TEXT("bark"))) return 0;
		return -1;
	}

	struct FTreeMats
	{
		UObject* Outer = nullptr;
		TMap<int32, UMaterialInstanceDynamic*> Cache;

		UMaterialInstanceDynamic* Get(int32 Class, int32 Key)
		{
			const int32 Id = Class * 3 + Key;
			if (UMaterialInstanceDynamic** Found = Cache.Find(Id))
			{
				return *Found;
			}
			UMaterialInstanceDynamic* Mid = MakeMid(Outer, GTreeParents[Key], GTreeTint[Class][Key], -1.0);
			Cache.Add(Id, Mid);
			return Mid;
		}

		/** Returns the number of slots set. */
		int32 Dress(UHierarchicalInstancedStaticMeshComponent* Comp, int32 Class)
		{
			UStaticMesh* Mesh = Comp ? Comp->GetStaticMesh() : nullptr;
			if (!Mesh)
			{
				return 0;
			}
			int32 Done = 0;
			const TArray<FStaticMaterial>& Slots = Mesh->GetStaticMaterials();
			for (int32 I = 0; I < Slots.Num(); ++I)
			{
				int32 Key = TreeSlotKey(Slots[I].ImportedMaterialSlotName.ToString());
				if (Key < 0)
				{
					Key = TreeSlotKey(Slots[I].MaterialSlotName.ToString());
				}
				if (Key < 0 && Slots[I].MaterialInterface)
				{
					Key = TreeSlotKey(Slots[I].MaterialInterface->GetName());
				}
				if (Key >= 0)
				{
					if (UMaterialInstanceDynamic* Mid = Get(Class, Key))
					{
						Comp->SetMaterial(I, Mid);
						++Done;
					}
				}
			}
			return Done;
		}
	};

	UStaticMesh* LoadTree(const TCHAR* Id)
	{
		const FString Path = FString::Printf(TEXT("/Game/CityKit/Trees/%s/%s.%s"), Id, Id, Id);
		return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
	}

	FTransform CmTransform(const FRotator& Rot, double X, double Z, double YUp, const FVector& ScaleM)
	{
		return FTransform(Rot, FVector(X * 100.0, Z * 100.0, YUp * 100.0), ScaleM);
	}
}

namespace MACityCorridorProps
{
	namespace
	{
		struct FTreeGroup
		{
			TArray<FTransform> T;
		};

		// ------------------------------------------------------------ trees

		void PlaceTrees(FWorldCtx& C, AActor* Actor, FTreeMats& Mats, FStats& Stats)
		{
			const FMACityLayout& L = C.L;
			const FVector2D Min = L.Ground.MinM;
			const FVector2D Max = L.Ground.MaxM;
			if (Max.X <= Min.X || Max.Y <= Min.Y)
			{
				return;
			}
			FRandomStream Rng(L.Seed * 7919 + 4241);
			const double Area = (Max.X - Min.X) * (Max.Y - Min.Y);
			const double Step = FMath::Clamp(FMath::Sqrt(Area / 260000.0), 4.0, 7.5);

			FPointGrid Placed;
			TMap<int32, FTreeGroup> Groups; // species * 3 + class
			int32 Total = 0;

			// Visit the grid cells in a strided, scrambled order: hitting MaxTrees thins the whole map evenly
			// instead of leaving the far rows treeless.
			const int64 NX = FMath::Max<int64>(1, (int64)FMath::CeilToInt((Max.X - Min.X - Step * 0.5) / Step));
			const int64 NZ = FMath::Max<int64>(1, (int64)FMath::CeilToInt((Max.Y - Min.Y - Step * 0.5) / Step));
			const int64 NCells = NX * NZ;
			int64 Stride = FMath::Max<int64>(1, (int64)((double)NCells * 0.6180339887));
			auto Gcd = [](int64 A, int64 B) { while (B != 0) { const int64 T = A % B; A = B; B = T; } return A; };
			while (Stride > 1 && Gcd(Stride, NCells) != 1)
			{
				--Stride;
			}
			for (int64 Visit = 0; Visit < NCells && Total < MaxTrees; ++Visit)
			{
				const int64 Cell = (Visit * Stride) % NCells;
				const double Z = Min.Y + Step * 0.5 + Step * (double)(Cell / NX);
				const double X = Min.X + Step * 0.5 + Step * (double)(Cell % NX);
				{
					const FVector2D P(X + Rng.FRandRange(-0.38f, 0.38f) * Step, Z + Rng.FRandRange(-0.38f, 0.38f) * Step);
					const double Roll = Rng.FRand(); // always drawn: the layout of the rest does not shift with the rules
					const double Pick = Rng.FRand();
					const double DEdge = FMath::Min(FMath::Min(P.X - Min.X, Max.X - P.X), FMath::Min(P.Y - Min.Y, Max.Y - P.Y));
					if (DEdge < 1.5)
					{
						continue;
					}
					const double RoadD = C.RoadEdgeDist(P);
					if (RoadD < TreeRoadClearM)
					{
						continue;
					}
					if (C.InLot(P, TreeLotMarginM) || C.TreeBlock.Hit(P) || C.OpeningBlock.Hit(P) || C.WetNear(P, 4.0))
					{
						continue;
					}

					double Prob = 0.17; // P347: was 0.24 (thins open-ground mid/far trees, roads keep their odds)
					bool bPlazaEdge = false;
					bool bBlocked = false;
					for (int32 I = 0; I < C.Plazas.Num() && !bBlocked; ++I)
					{
						const FCityPoly& Q = C.Plazas[I];
						if (!Q.Near(P, 1.5))
						{
							continue;
						}
						const bool bIn = InPoly(P, *Q.P);
						const double Edge = PolyEdgeDist(P, *Q.P);
						if (C.PlazaIsPark[I])
						{
							if (bIn && Edge >= 1.5 && Edge <= 7.0)
							{
								bPlazaEdge = true;
							}
							else if (bIn || Edge < 1.5)
							{
								bBlocked = true;
							}
						}
						else if (bIn || Edge < 1.0)
						{
							bBlocked = true;
						}
					}
					if (bBlocked)
					{
						continue;
					}
					if (C.InUrbanCoast(P))
					{
						continue; // promenade, quay and bridge_abutment stay clear for the Waterfront spawner
					}
					if (!bPlazaEdge && C.InDenseUrban(P))
					{
						continue; // dense urban canyons stay clear of corridor trees (parks excepted)
					}
					bool bFarmEdge = false;
					for (const FCityPoly& Q : C.Farms)
					{
						if (!Q.Near(P, 14.0))
						{
							continue;
						}
						const bool bIn = InPoly(P, *Q.P);
						const double Edge = PolyEdgeDist(P, *Q.P);
						if (bIn || Edge < 1.5)
						{
							bBlocked = true;
							break;
						}
						if (Edge <= 14.0)
						{
							bFarmEdge = true;
						}
					}
					if (bBlocked)
					{
						continue;
					}

					const bool bWave3 = C.InWave3(P);
					if (bWave3) Prob = FMath::Max(Prob, 0.7);
					if (bPlazaEdge) Prob = FMath::Max(Prob, 0.6);
					if (bFarmEdge) Prob = FMath::Max(Prob, 0.55);
					if (RoadD <= 9.0) Prob = FMath::Max(Prob, 0.8);
					else if (RoadD <= 18.0) Prob = FMath::Max(Prob, 0.45);
					const bool bEdge = DEdge <= EdgeBeltM;
					if (DEdge <= EdgeCoreM) Prob = FMath::Max(Prob, 0.78); // P347: was 0.96
					else if (bEdge) Prob = FMath::Max(Prob, 0.60);          // P347: was 0.85
					if (Roll > Prob || Placed.Hit(P))
					{
						continue;
					}

					// species, height, class
					int32 Sp;
					// P347: pine_01 share eased a little (edge 32%, open 41%) to cut masked card overdraw
					if (bEdge)
					{
						Sp = Pick < 0.22 ? 0 : (Pick < 0.44 ? 1 : (Pick < 0.60 ? 2 : (Pick < 0.68 ? 3 : (Pick < 0.79 ? 4 : (Pick < 0.90 ? 5 : 6)))));
					}
					else
					{
						Sp = Pick < 0.20 ? 0 : (Pick < 0.40 ? 1 : (Pick < 0.53 ? 2 : (Pick < 0.59 ? 3 : (Pick < 0.73 ? 4 : (Pick < 0.87 ? 5 : 6)))));
					}
					const bool bRoadside = RoadD <= TreeRoadsideM;
					if (bRoadside && Sp == 2)
					{
						// fat low-branched fir stays back from the curb: tall pine or spruce instead (same draws, layout unchanged)
						const double R = FMath::Frac(Pick * 13.0);
						Sp = R < 0.34 ? 1 : (R < 0.67 ? 4 : 5);
					}
					const bool bTall = Sp != 2 && Sp != 3;
					double HeightM;
					const double H1 = Rng.FRand();
					if (Sp == 3) HeightM = 4.6 + 3.4 * H1;
					else if (Sp == 2) HeightM = 12.0 + 5.5 * H1;
					else if (bEdge && DEdge <= 30.0) HeightM = 20.0 + 6.0 * H1;
					else if (bEdge) HeightM = 16.0 + 8.0 * H1;
					else HeightM = 12.0 + 14.0 * FMath::Pow(H1, 0.85);
					if (bRoadside && bTall)
					{
						HeightM = FMath::Max(HeightM, 17.0 + 3.0 * H1); // tall roadside trunks: high bare stems, sky between them
					}
					const double S = HeightM / GSpecies[Sp].HeightM;
					const double Slim = (Sp == 3 ? 1.0 : Rng.FRandRange(0.8f, 1.0f)) * (HeightM > 20.0 ? 0.92 : 1.0) * (bRoadside && bTall ? 0.84 : 1.0);
					const FRotator Rot(Rng.FRandRange(-2.5f, 2.5f), Rng.FRandRange(0.f, 360.f), Rng.FRandRange(-2.5f, 2.5f));

					int32 Class;
					if (bEdge && RoadD > 25.0) Class = ClassFar;
					else if (RoadD <= CollideNearRoadM) Class = ClassNear;
					else Class = ClassMid;

					const double Y = C.GroundYAtTree(P);
					Groups.FindOrAdd(Sp * 3 + Class).T.Add(CmTransform(Rot, P.X, P.Y, Y, FVector(S * Slim, S * Slim, S)));
					Placed.Add(P, TreeSpacingM);
					++Total;
					if (Class == ClassNear) ++Stats.TreesNear;
					else if (Class == ClassMid) ++Stats.TreesMid;
					else ++Stats.TreesFar;
				}
			}

			for (int32 Sp = 0; Sp < NumSpecies; ++Sp)
			{
				UStaticMesh* Mesh = nullptr;
				for (int32 Class = 0; Class < 3; ++Class)
				{
					FTreeGroup* G = Groups.Find(Sp * 3 + Class);
					if (!G || G->T.Num() == 0)
					{
						continue;
					}
					if (!Mesh)
					{
						Mesh = LoadTree(GSpecies[Sp].Id);
					}
					if (!Mesh)
					{
						UE_LOG(LogTemp, Warning, TEXT("CITYRUNTIME CorridorProps: no /Game/CityKit/Trees/%s: run tools\\city.ps1 -Only kit"), GSpecies[Sp].Id);
						break;
					}
					const bool bFar = Class == ClassFar;
					const TCHAR* Profile = Class == ClassNear ? TEXT("BlockAll") : TEXT("NoCollision");
					const FString Name = FString::Printf(TEXT("Corridor_%s_%d"), GSpecies[Sp].Id, Class);
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, Name, Mesh, Profile, true, !bFar))
					{
						// P347: tiered cull, LOD floor (mid never LOD0, far only LOD2 ~140 tris) and wind WPO cutoff
						const double Cull = Class == ClassNear ? NearCullCm : (Class == ClassMid ? MidCullCm : FarCullCm);
						Comp->SetCullDistances(0, (int32)Cull);
						if (Class != ClassNear)
						{
							Comp->bOverrideMinLOD = true;
							Comp->MinLOD = bFar ? 2 : 1;
							Comp->MarkRenderStateDirty();
						}
						Comp->SetWorldPositionOffsetDisableDistance(
							Class == ClassNear ? NearWindCm : (Class == ClassMid ? MidWindCm : FarWindCm));
						Mats.Dress(Comp, Class);
						Comp->AddInstances(G->T, false, false, Class == ClassNear);
					}
				}
			}
		}

		// ------------------------------------------------------------ poles and wires

		struct FPiece
		{
			FVector2D A = FVector2D::ZeroVector;
			FVector2D B = FVector2D::ZeroVector;
			double Outer = 0.0;
			double Start = 0.0;
			double Len = 0.0;
		};

		struct FChain
		{
			TArray<FPiece> Pieces;
			TSet<int32> Roads;
			double Total = 0.0;
		};

		struct FPole
		{
			FVector2D At = FVector2D::ZeroVector;
			FVector2D Dir = FVector2D(1.0, 0.0);
			double BaseY = 0.0;
			double HeightM = 10.5;
		};

		const double GPinAcross[WiresPerSpan] = {-1.1, -0.45, 0.45, 1.1};
		const double GArmDrop = 0.45;   // the crossarm's centre below the pole's top

		FVector2D AcrossOf(const FPole& P) { return FVector2D(-P.Dir.Y, P.Dir.X); }

		FVector PinCm(const FPole& P, int32 W)
		{
			const FVector2D Ac = AcrossOf(P);
			const double Top = P.BaseY + P.HeightM - GArmDrop + 0.07 + 0.22 + 0.02;
			return FVector((P.At.X + Ac.X * GPinAcross[W]) * 100.0, (P.At.Y + Ac.Y * GPinAcross[W]) * 100.0, Top * 100.0);
		}

		bool SampleChain(const FChain& Ch, double S, FVector2D& Pos, FVector2D& Dir, double& Outer)
		{
			for (const FPiece& Pc : Ch.Pieces)
			{
				if (S <= Pc.Start + Pc.Len)
				{
					const double T = Pc.Len > 1e-6 ? (S - Pc.Start) / Pc.Len : 0.0;
					Pos = Pc.A + (Pc.B - Pc.A) * FMath::Clamp(T, 0.0, 1.0);
					Dir = (Pc.B - Pc.A) / FMath::Max(Pc.Len, 1e-6);
					Outer = Pc.Outer;
					return true;
				}
			}
			return false;
		}

		/** Streets as chains of straight-continuing road segments (same shared end, within ~20 degrees). */
		void BuildChains(const FWorldCtx& C, TArray<FChain>& Chains)
		{
			TArray<int32> Sel;
			for (int32 I = 0; I < C.Roads.Num(); ++I)
			{
				if (C.Roads[I].bPoleRoad)
				{
					Sel.Add(I);
				}
			}
			const int32 N = Sel.Num();
			auto EndPt = [&](int32 Code) { const FRoadRef& R = C.Roads[Sel[Code >> 1]]; return (Code & 1) ? R.B : R.A; };
			auto OutDir = [&](int32 Code)
			{
				const FRoadRef& R = C.Roads[Sel[Code >> 1]];
				const FVector2D D = (Code & 1) ? (R.B - R.A) : (R.A - R.B);
				return D / FMath::Max(D.Size(), 1e-6);
			};
			TMap<FIntPoint, TArray<int32>> EndGrid;
			for (int32 Code = 0; Code < N * 2; ++Code)
			{
				const FVector2D P = EndPt(Code);
				EndGrid.FindOrAdd(FIntPoint(FMath::FloorToInt32(P.X / 2.0), FMath::FloorToInt32(P.Y / 2.0))).Add(Code);
			}
			TArray<int32> Link;
			Link.Init(-1, N * 2);
			for (int32 Code = 0; Code < N * 2; ++Code)
			{
				const FVector2D P = EndPt(Code);
				const FIntPoint K(FMath::FloorToInt32(P.X / 2.0), FMath::FloorToInt32(P.Y / 2.0));
				double BestDot = -0.94;
				for (int32 Dz = -1; Dz <= 1; ++Dz)
				{
					for (int32 Dx = -1; Dx <= 1; ++Dx)
					{
						const TArray<int32>* Others = EndGrid.Find(FIntPoint(K.X + Dx, K.Y + Dz));
						if (!Others)
						{
							continue;
						}
						for (int32 O : *Others)
						{
							if ((O >> 1) == (Code >> 1) || FVector2D::Distance(EndPt(O), P) > 0.8)
							{
								continue;
							}
							const double Dot = FVector2D::DotProduct(OutDir(Code), OutDir(O));
							if (Dot < BestDot)
							{
								BestDot = Dot;
								Link[Code] = O;
							}
						}
					}
				}
			}
			for (int32 Code = 0; Code < N * 2; ++Code)
			{
				if (Link[Code] >= 0 && Link[Link[Code]] != Code)
				{
					Link[Code] = -1;
				}
			}
			// a mutual pairing can still leave a loose end paired twice if two ends were equally straight: drop it
			TArray<bool> Done;
			Done.Init(false, N);
			for (int32 S = 0; S < N; ++S)
			{
				if (Done[S])
				{
					continue;
				}
				// back to the street's start
				int32 Cur = S, Ent = 0;
				for (int32 Guard = 0; Guard < N; ++Guard)
				{
					const int32 Back = Link[Cur * 2 + Ent];
					if (Back < 0)
					{
						break;
					}
					Cur = Back >> 1;
					Ent = 1 - (Back & 1);
					if (Cur == S)
					{
						break;
					}
				}
				FChain Chain;
				double Along = 0.0;
				int32 Walk = Cur;
				int32 Enter = Ent;
				for (int32 Guard = 0; Guard < N + 1 && !Done[Walk]; ++Guard)
				{
					Done[Walk] = true;
					const FRoadRef& R = C.Roads[Sel[Walk]];
					FPiece Pc;
					Pc.A = Enter == 0 ? R.A : R.B;
					Pc.B = Enter == 0 ? R.B : R.A;
					Pc.Outer = R.Outer;
					Pc.Len = FVector2D::Distance(Pc.A, Pc.B);
					Pc.Start = Along;
					Along += Pc.Len;
					Chain.Pieces.Add(Pc);
					Chain.Roads.Add(Sel[Walk]);
					const int32 Next = Link[Walk * 2 + (1 - Enter)];
					if (Next < 0)
					{
						break;
					}
					Walk = Next >> 1;
					Enter = Next & 1;
				}
				Chain.Total = Along;
				if (Chain.Total > 14.0)
				{
					Chains.Add(MoveTemp(Chain));
				}
			}
		}

		bool PoleOk(const FWorldCtx& C, const FChain& Ch, const FVector2D& P)
		{
			if (P.X < C.L.Ground.MinM.X + 2.0 || P.X > C.L.Ground.MaxM.X - 2.0 || P.Y < C.L.Ground.MinM.Y + 2.0 || P.Y > C.L.Ground.MaxM.Y - 2.0)
			{
				return false;
			}
			if (C.Water.HasWater() && C.Water.IsWet(P))
			{
				return false;
			}
			if (C.PoleBlock.Hit(P) || C.OpeningBlock.Hit(P) || C.InFootprint(P, 1.5))
			{
				return false;
			}
			return C.RoadEdgeDist(P, &Ch.Roads) > 0.4;
		}

		void PlacePoles(FWorldCtx& C, AActor* Actor, FStats& Stats)
		{
			TArray<FChain> Chains;
			BuildChains(C, Chains);
			if (Chains.Num() == 0)
			{
				return;
			}
			FRandomStream Rng(C.L.Seed * 104729 + 17);

			TArray<TArray<FPole>> PoleRuns;
			int32 PoleCount = 0;
			for (const FChain& Ch : Chains)
			{
				double Side = Rng.FRand() < 0.5 ? 1.0 : -1.0;
				TArray<FPole> Run;
				double S = 6.0 + Rng.FRand() * 8.0;
				while (S < Ch.Total - 4.0 && PoleCount < 6000)
				{
					const double Spacing = PoleSpacingMin + Rng.FRand() * (PoleSpacingMax - PoleSpacingMin);
					const double Slide[5] = {0.0, 3.0, -3.0, 6.0, 9.0};
					bool bPlaced = false;
					for (int32 Flip = 0; Flip < 2 && !bPlaced; ++Flip)
					{
						const double UseSide = Flip == 0 ? Side : -Side;
						for (double Off : Slide)
						{
							const double At = S + Off;
							FVector2D Pos, Dir;
							double Outer;
							if (At < 3.0 || At > Ch.Total - 3.0 || !SampleChain(Ch, At, Pos, Dir, Outer))
							{
								continue;
							}
							const FVector2D Perp(-Dir.Y, Dir.X);
							const FVector2D P = Pos + Perp * UseSide * (Outer + 0.9);
							if (!PoleOk(C, Ch, P))
							{
								continue;
							}
							FPole Pole;
							Pole.At = P;
							Pole.Dir = Dir;
							Pole.BaseY = C.Terrain.HeightAt(P) - 0.05;
							Pole.HeightM = 11.5 + Rng.FRand() * 1.5; // 11.5-13 m: cables sweep high against the sky
							Run.Add(Pole);
							++PoleCount;
							Side = UseSide;
							S = At;
							bPlaced = true;
							break;
						}
					}
					if (!bPlaced && Run.Num() > 0)
					{
						PoleRuns.Add(MoveTemp(Run)); // a gap: the wire does not jump it
						Run.Reset();
					}
					S += Spacing;
				}
				if (Run.Num() > 0)
				{
					PoleRuns.Add(MoveTemp(Run));
				}
			}
			if (PoleCount == 0)
			{
				return;
			}

			UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
			UStaticMesh* Cyl = LoadBasicShape(TEXT("Cylinder"));
			if (!Cube || !Cyl)
			{
				return;
			}

			TArray<FTransform> Body, Arms, Braces, Insul, Wires;
			for (const TArray<FPole>& Run : PoleRuns)
			{
				for (int32 I = 0; I < Run.Num(); ++I)
				{
					const FPole& P = Run[I];
					const FVector2D Ac = AcrossOf(P);
					const double Yaw = FMath::RadiansToDegrees(std::atan2(Ac.Y, Ac.X));
					const double H = P.HeightM;
					// the pole, sunk 0.3 m, and a thicker stub at its foot
					Body.Add(CmTransform(FRotator::ZeroRotator, P.At.X, P.At.Y, P.BaseY + (H - 0.3) * 0.5, FVector(0.26, 0.26, H + 0.3)));
					Body.Add(CmTransform(FRotator::ZeroRotator, P.At.X, P.At.Y, P.BaseY + 0.35, FVector(0.34, 0.34, 1.3)));
					const double ArmY = P.BaseY + H - GArmDrop;
					Arms.Add(CmTransform(FRotator(0.0, Yaw, 0.0), P.At.X, P.At.Y, ArmY, FVector(2.6, 0.11, 0.15)));
					for (int32 Sgn = -1; Sgn <= 1; Sgn += 2)
					{
						Braces.Add(CmTransform(FRotator(Sgn * 42.0, Yaw, 0.0), P.At.X + Ac.X * 0.55 * Sgn, P.At.Y + Ac.Y * 0.55 * Sgn,
							ArmY - 0.36, FVector(0.95, 0.06, 0.09)));
					}
					for (int32 W = 0; W < WiresPerSpan; ++W)
					{
						Insul.Add(CmTransform(FRotator::ZeroRotator, P.At.X + Ac.X * GPinAcross[W], P.At.Y + Ac.Y * GPinAcross[W],
							ArmY + 0.075 + 0.11, FVector(0.07, 0.07, 0.22)));
					}
					++Stats.Poles;

					if (I + 1 < Run.Num())
					{
						const FPole& Q = Run[I + 1];
						const double Span = FVector2D::Distance(P.At, Q.At);
						if (Span > 110.0 || Span < 5.0)
						{
							continue;
						}
						++Stats.Spans;
						for (int32 W = 0; W < WiresPerSpan; ++W)
						{
							const FVector A = PinCm(P, W);
							const FVector B = PinCm(Q, W);
							const double Sag = FMath::Clamp(Span * 0.022, 0.4, 2.2) * (0.9 + 0.05 * W);
							FVector Prev = A;
							for (int32 K = 1; K <= WireSegments; ++K)
							{
								const double T = (double)K / (double)WireSegments;
								FVector Next = FMath::Lerp(A, B, T);
								Next.Z -= 4.0 * Sag * T * (1.0 - T) * 100.0;
								const FVector D = Next - Prev;
								const double Len = D.Size();
								if (Len > 1.0)
								{
									const FQuat Q2 = FQuat::FindBetweenNormals(FVector::UpVector, D / Len);
									Wires.Add(FTransform(Q2, (Prev + Next) * 0.5, FVector(0.013, 0.013, Len / 100.0) /* 1.3 cm cable */));
									++Stats.WireSegments;
								}
								Prev = Next;
							}
						}
					}
				}
			}

			UMaterialInstanceDynamic* Wood = MakeMid(Actor, TEXT("MI_Tree_bark"), FLinearColor(0.050f, 0.040f, 0.032f), 0.0);
			UMaterialInstanceDynamic* Wire = MakeMid(Actor, TEXT("MI_Tree_bark"), FLinearColor(0.010f, 0.010f, 0.011f), 0.0);
			UMaterialInstanceDynamic* Glass = MakeMid(Actor, TEXT("MI_Tree_bark"), FLinearColor(0.060f, 0.075f, 0.075f), 0.0);

			auto Add = [&](const TCHAR* Name, UStaticMesh* Mesh, const TCHAR* Profile, bool bShadow, UMaterialInterface* Mat,
				const TArray<FTransform>& T, double CullCm)
			{
				if (T.Num() == 0)
				{
					return;
				}
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, Name, Mesh, Profile, true, bShadow))
				{
					if (Mat)
					{
						Comp->SetMaterial(0, Mat);
					}
					if (CullCm > 0.0)
					{
						Comp->SetCullDistances(0, (int32)CullCm);
					}
					Comp->AddInstances(T, false, false, false);
				}
			};
			Add(TEXT("PoleBody"), Cyl, TEXT("BlockAll"), true, Wood, Body, 0.0);
			Add(TEXT("PoleArms"), Cube, TEXT("NoCollision"), true, Wood, Arms, 0.0);
			Add(TEXT("PoleBraces"), Cube, TEXT("NoCollision"), false, Wood, Braces, 0.0);
			Add(TEXT("PoleInsulators"), Cyl, TEXT("NoCollision"), false, Glass, Insul, 0.0);
			Add(TEXT("PowerLines"), Cyl, TEXT("NoCollision"), false, Wire, Wires, 120000.0);
		}
	}

	FStats Spawn(UWorld* World, const FMACityLayout& Layout, const FMACityWater& Water, const FMACityTerrain& Terrain,
		TArray<TObjectPtr<AActor>>& Tracked)
	{
		FStats Stats;
		if (!World)
		{
			return Stats;
		}
		const double T0 = FPlatformTime::Seconds();
		FWorldCtx Ctx(Layout, Water, Terrain);
		Ctx.Build();

		FTreeMats Mats;
		AActor* TreeActor = SpawnStageActor(World);
		if (TreeActor)
		{
			Tracked.Add(TreeActor);
			Mats.Outer = TreeActor;
			// the forest the city spawner already made gets the same dark evergreen look
			for (AActor* Existing : Tracked)
			{
				if (!IsValid(Existing) || Existing == TreeActor)
				{
					continue;
				}
				TArray<UHierarchicalInstancedStaticMeshComponent*> Comps;
				Existing->GetComponents<UHierarchicalInstancedStaticMeshComponent>(Comps);
				for (UHierarchicalInstancedStaticMeshComponent* Comp : Comps)
				{
					if (Comp && Comp->GetName().StartsWith(TEXT("Trees_")))
					{
						// P347: forest HISMs (owned by MACityRuntime, 420 m cull there) cut to 60 m and wind off past 35 m
						Comp->SetCullDistances(0, ForestCullCm);
						Comp->SetWorldPositionOffsetDisableDistance(ForestWindCm);
						if (Mats.Dress(Comp, ClassNear) > 0)
						{
							++Stats.Retinted;
						}
					}
				}
			}
			PlaceTrees(Ctx, TreeActor, Mats, Stats);
		}
		if (AActor* PoleActor = SpawnStageActor(World))
		{
			Tracked.Add(PoleActor);
			PlacePoles(Ctx, PoleActor, Stats);
		}
		Stats.Ms = (FPlatformTime::Seconds() - T0) * 1000.0;
		UE_LOG(LogTemp, Display,
			TEXT("CITYRUNTIME stage CorridorProps: trees near=%d mid=%d far=%d retinted_forest=%d poles=%d spans=%d wire_pieces=%d %.1f ms"),
			Stats.TreesNear, Stats.TreesMid, Stats.TreesFar, Stats.Retinted, Stats.Poles, Stats.Spans, Stats.WireSegments, Stats.Ms);
		return Stats;
	}
}
