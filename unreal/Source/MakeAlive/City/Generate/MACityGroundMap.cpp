#include "City/Generate/MACityGroundMap.h"

#include "City/Generate/MACityTerrain.h"
#include "City/Generate/MACityWater.h"

namespace
{
	/** Lawn reaches this far from a house-level lot, metres. */
	const double TownM = 22.0;
	/** Concrete apron reaches this far beyond a dense urban lot anywhere, metres. */
	const double UrbanApronM = 7.0;
	/** Inside the town's urban polygons the bare ground reaches this far from a dense lot (P326): every alley, setback,
	 *  courtyard and gap between two dense blocks (up to 26 m wide) is paved, not lawn. */
	const double UrbanClearM = 18.0;
	/** The lawn texture fades out over this much past UrbanClearM. */
	const double UrbanFadeM = 6.0;
	/** Forest floor lies this far round a tree (its grass), and blends out to twice as far (its texture). */
	const double CrownM = 4.5;
	/** Grass is kept this far off a road, past its kerb. */
	const double VergeM = 0.35;

	// P333: the gravel and asphalt surfaces. Weights on the alpha (bare-ground) axis, read by M_CityLand's shader:
	// 0-0.70 earth coverage, 0.74-0.84 gravel, 0.88-0.94 worn asphalt, 0.955-1 damaged asphalt (the gaps between
	// the plateaus are the fades from one kind to the next). */
	const double EarthMax = 0.70;
	/** Gravel shoulder past a dirt road's carriageway: full out to GravelFullM, gone by GravelFadeM, metres.
	 *  P339: widened (was 0.7 / 1.9, track 0.5) so gravel verges and tracks read clearly in game. */
	const double GravelFullM = 1.0;
	const double GravelFadeM = 2.8;
	/** Farm tracks (the lanes to the fields) get a wider shoulder, metres. */
	const double TrackGravelM = 0.9;
	/** Worn asphalt beyond the foot of a pavement (town streets with a kerb), metres (P339: was 0.2 / 0.55). */
	const double KerbWornFullM = 0.4;
	const double KerbWornFadeM = 0.95;
	/** Worn asphalt past the carriageway edge of an asphalt road with no pavement (country roads, highways), metres
	 *  (P339: was 0.9 / 2.4). */
	const double EdgeWornFullM = 1.6;
	const double EdgeWornFadeM = 3.4;
	/** Worn/damaged asphalt lip round a house-level lot's pad, metres (P339: was 0.35 / 1.35). */
	const double LotWornFullM = 0.55;
	const double LotWornFadeM = 1.9;

	bool IsDenseUrban(const FMACityBuilding& B)
	{
		const FString& D = B.WorldDistrict.IsEmpty() ? B.District : B.WorldDistrict;
		return D == TEXT("downtown") || D == TEXT("old_town") || D == TEXT("commercial_strip")
			|| D == TEXT("civic") || D == TEXT("harbour") || D == TEXT("industrial") || B.HeightM >= 10.0 || B.Floors >= 3;
	}

	/** The lot (or else the footprint) a dense building stands on; null if it has neither. */
	const TArray<FVector2D>* DenseArea(const FMACityBuilding& B)
	{
		if (!IsDenseUrban(B))
		{
			return nullptr;
		}
		return B.Lot.Num() >= 3 ? &B.Lot : (B.Footprint.Num() >= 3 ? &B.Footprint : nullptr);
	}

	bool IsUrbanCoast(const FMACityCoastSegment& Seg)
	{
		return Seg.CoastType == TEXT("promenade") || Seg.CoastType == TEXT("quay") || Seg.CoastType == TEXT("bridge_abutment");
	}

	bool OnLandwardCoast(const FVector2D& P, const FVector2D& A, const FVector2D& B,
		const FVector2D* NA, const FVector2D* NB, double ReachM)
	{
		const FVector2D Q = FMath::ClosestPointOnSegment2D(P, A, B);
		if (FVector2D::DistSquared(P, Q) > ReachM * ReachM)
		{
			return false;
		}
		if (NA && NB)
		{
			const double SegLenSq = FVector2D::DistSquared(A, B);
			const double T = SegLenSq > 1e-6 ? FMath::Clamp(FVector2D::DotProduct(P - A, B - A) / SegLenSq, 0.0, 1.0) : 0.0;
			const FVector2D N = FMath::Lerp(*NA, *NB, T).GetSafeNormal();
			if (!N.IsNearlyZero() && FVector2D::DotProduct(P - Q, N) < -1.0)
			{
				return false;
			}
		}
		return true;
	}

	double SegmentDistance(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		return FVector2D::Distance(P, FMath::ClosestPointOnSegment2D(P, A, B));
	}

	bool Inside(const TArray<FVector2D>& Poly, const FVector2D& P)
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
}

void FMACityGroundMap::Init(const FMACityLayout& Layout, const FMACityWater& Water, const FMACityTerrain& Terrain)
{
	Land = &Terrain;
	Min = Layout.Ground.MinM;
	Width = FMath::Max(0, FMath::CeilToInt32(Layout.Ground.MaxM.X - Min.X));
	Depth = FMath::Max(0, FMath::CeilToInt32(Layout.Ground.MaxM.Y - Min.Y));
	Cells.Init(static_cast<uint8>(EMACityCover::Meadow), Width * Depth);
	PastureY = GreenY = Layout.Ground.YM;
	CornersX = Water.NumX() + 1;
	const int32 CornersZ = Water.NumZ() + 1;
	Blends.Init(FColor(0, 0, 0, 0), CornersX * CornersZ);
	if (Width == 0 || Depth == 0)
	{
		return;
	}

	// every cell of the box whose centre passes Keep
	auto Paint = [this](const FVector2D& Lo, const FVector2D& Hi, EMACityCover Cover, auto&& Keep)
	{
		const int32 X0 = FMath::Max(0, FMath::FloorToInt32(Lo.X - Min.X)), X1 = FMath::Min(Width - 1, FMath::CeilToInt32(Hi.X - Min.X));
		const int32 Z0 = FMath::Max(0, FMath::FloorToInt32(Lo.Y - Min.Y)), Z1 = FMath::Min(Depth - 1, FMath::CeilToInt32(Hi.Y - Min.Y));
		for (int32 Z = Z0; Z <= Z1; ++Z)
		{
			for (int32 X = X0; X <= X1; ++X)
			{
				uint8& Cell = Cells[Z * Width + X];
				if (Keep(FVector2D(Min.X + X + 0.5, Min.Y + Z + 0.5), static_cast<EMACityCover>(Cell)))
				{
					Cell = static_cast<uint8>(Cover);
				}
			}
		}
	};
	auto All = [](const FVector2D&, EMACityCover) { return true; };
	auto PaintPolygon = [&Paint](const TArray<FVector2D>& Poly, EMACityCover Cover)
	{
		if (Poly.Num() >= 3)
		{
			const FBox2D Box(Poly);
			Paint(Box.Min, Box.Max, Cover, [&Poly](const FVector2D& P, EMACityCover) { return Inside(Poly, P); });
		}
	};

	// what grows: house-level town lawn, then forest floor, then the shores
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		if (!IsDenseUrban(B) && B.Lot.Num() >= 3)
		{
			const FBox2D Box(B.Lot);
			Paint(Box.Min - FVector2D(TownM, TownM), Box.Max + FVector2D(TownM, TownM), EMACityCover::Lawn, All);
		}
	}
	for (const FMACityTree& Tree : Layout.Forest)
	{
		if (Tree.Park == TEXT("orchard"))
		{
			continue;   // P369: an orchard is mown grass with bare strips (below), not forest floor
		}
		const FVector2D C(Tree.AtM.X, Tree.AtM.Z);
		Paint(C - FVector2D(CrownM, CrownM), C + FVector2D(CrownM, CrownM), EMACityCover::Forest,
			[&C](const FVector2D& P, EMACityCover) { return FVector2D::DistSquared(P, C) < CrownM * CrownM; });
	}
	for (int32 K = 0; K < Water.NumZ(); ++K)
	{
		for (int32 I = 0; I < Water.NumX(); ++I)
		{
			const float Wettest = FMath::Max(FMath::Max(Water.At(I, K), Water.At(I + 1, K)), FMath::Max(Water.At(I, K + 1), Water.At(I + 1, K + 1)));
			if (Wettest > -10.f)
			{
				Paint(Water.Corner(I, K), Water.Corner(I + 1, K + 1), EMACityCover::Shore,
					[&Water](const FVector2D& P, EMACityCover) { return Water.Sample(P) > -5.f; });
				Paint(Water.Corner(I, K), Water.Corner(I + 1, K + 1), EMACityCover::None,
					[&Water](const FVector2D& P, EMACityCover) { return Water.IsWet(P + FVector2D(0.6, 0.0)) || Water.IsWet(P - FVector2D(0.6, 0.0)) || Water.IsWet(P + FVector2D(0.0, 0.6)) || Water.IsWet(P - FVector2D(0.0, 0.6)); });
			}
		}
	}

	// what is laid over it
	for (const FMACityFarm& Farm : Layout.Farms)
	{
		if (Farm.Polygon.Num() < 3)
		{
			continue;
		}
		const bool bCrop = Farm.Kind == TEXT("crop");
		// P369: no grass at all in a crop field; an orchard is mown, bare in a strip under each row of trees (rows
		// every 6 m, in step with MACityCropsGround.cpp)
		const bool bOrchard = Farm.Kind == TEXT("orchard");
		const double Rows = FMath::DegreesToRadians(Farm.RowAngleDeg);
		const FVector2D Across(-FMath::Sin(Rows), FMath::Cos(Rows));
		PastureY = bCrop ? PastureY : FMath::Max(PastureY, Farm.YM);
		// the slabs drawn follow the polygon (P322)
		// P326: never over wet cells, which the shore pass already cleared
		{
			const FBox2D FarmBox(Farm.Polygon);
			Paint(FarmBox.Min, FarmBox.Max, bCrop ? EMACityCover::None : bOrchard ? EMACityCover::Lawn : EMACityCover::Pasture,
				[&Farm, &Water](const FVector2D& P, EMACityCover Was) { return Was != EMACityCover::None && !Water.IsWet(P) && Inside(Farm.Polygon, P); });
			if (bOrchard)
			{
				Paint(FarmBox.Min, FarmBox.Max, EMACityCover::None, [&Farm, &Across](const FVector2D& P, EMACityCover)
				{
					const double V = FVector2D::DotProduct(P, Across);
					return FMath::Abs(V - FMath::RoundToDouble(V / 6.0) * 6.0) <= 0.9 && Inside(Farm.Polygon, P);
				});
			}
		}
	}
	for (const FMACityPlaza& Plaza : Layout.Plazas)
	{
		if (Plaza.Polygon.Num() < 3)
		{
			continue;
		}
		const bool bGreen = Plaza.Kind == TEXT("greensward");
		GreenY = bGreen ? FMath::Max(GreenY, Plaza.YM) : GreenY;
		// P326: the exact polygon, not its bounding box
		PaintPolygon(Plaza.Polygon, bGreen ? EMACityCover::Green : EMACityCover::None);
	}
	// reserved wave-3 pads and the military walls keep their ground bare
	for (const FMACityWave3Lot& Pad : Layout.Wave3Lots)
	{
		PaintPolygon(Pad.Polygon, EMACityCover::None);
	}
	for (const FMACityWall& Wall : Layout.MilitaryWalls)
	{
		const double Half = Wall.ThicknessM * 0.5 + 1.0;
		const FVector2D Reach(Half, Half);
		Paint(FVector2D::Min(Wall.A, Wall.B) - Reach, FVector2D::Max(Wall.A, Wall.B) + Reach, EMACityCover::None,
			[&Wall, Half](const FVector2D& P, EMACityCover) { return SegmentDistance(P, Wall.A, Wall.B) < Half; });
	}
	for (const FMACityRoad& Road : Layout.Roads)
	{
		const bool bAsphalt = Road.Kind == TEXT("asphalt");
		const bool bPavement = bAsphalt && Road.CurbWidthM > 0.0 && Road.Tier <= 4;
		// P333: grass stays off the gravel shoulders and the worn asphalt lips too, so no blades stand on them
		const double Bare = !bAsphalt ? GravelFullM + 0.75 * (GravelFadeM - GravelFullM) + (Road.bFarmTrack ? TrackGravelM : 0.0)
			: (bPavement ? FMath::Max(VergeM, KerbWornFullM + 0.75 * (KerbWornFadeM - KerbWornFullM))
				: EdgeWornFullM + 0.75 * (EdgeWornFadeM - EdgeWornFullM));
		const double Half = Road.RoadWidthM * 0.5 + (bAsphalt ? Road.CurbWidthM : 0.0) + Bare;
		const FVector2D Reach(Half, Half);
		Paint(FVector2D::Min(Road.A, Road.B) - Reach, FVector2D::Max(Road.A, Road.B) + Reach, EMACityCover::None,
			[&Road, Half](const FVector2D& P, EMACityCover) { return SegmentDistance(P, Road.A, Road.B) < Half; });
	}
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		PaintPolygon(B.Lot, EMACityCover::None);
		PaintPolygon(B.Footprint, EMACityCover::None);
	}
	// dense urban ground (P326): no grass blade between multi-storey or commercial buildings. A 7 m apron round every
	// dense lot, and inside the town's urban polygons (or everywhere, when the layout has none) out to 18 m, which
	// takes every alley, setback, courtyard and gap between two dense blocks. Parks (Green) and water stay.
	TArray<FBox2D> UrbanBoxes;
	for (const TArray<FVector2D>& Poly : Layout.UrbanPolygons)
	{
		if (Poly.Num() >= 3)
		{
			UrbanBoxes.Add(FBox2D(Poly));
		}
	}
	auto InUrban = [&Layout, &UrbanBoxes](const FVector2D& P)
	{
		if (UrbanBoxes.Num() == 0)
		{
			return true;
		}
		int32 Index = 0;
		for (const TArray<FVector2D>& Poly : Layout.UrbanPolygons)
		{
			if (Poly.Num() < 3)
			{
				continue;
			}
			if (UrbanBoxes[Index++].IsInside(P) && Inside(Poly, P))
			{
				return true;
			}
		}
		return false;
	};
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		const TArray<FVector2D>* Src = DenseArea(B);
		if (!Src)
		{
			continue;
		}
		const FBox2D Box(*Src);
		const FVector2D Pad(UrbanClearM, UrbanClearM);
		Paint(Box.Min - Pad, Box.Max + Pad, EMACityCover::None,
			[&Water, &Box, &InUrban](const FVector2D& P, EMACityCover Was)
			{
				if (Was == EMACityCover::None || Was == EMACityCover::Green || Water.IsWet(P))
				{
					return false;
				}
				const double DistSq = Box.ComputeSquaredDistanceToPoint(P);
				return DistSq < UrbanApronM * UrbanApronM || (DistSq < UrbanClearM * UrbanClearM && InUrban(P));
			});
	}
	// P333: no grass blades on the worn asphalt lip round a house-level lot's pad (the land ring beside the pad)
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		if (DenseArea(B) || B.Lot.Num() < 3)
		{
			continue;
		}
		const FBox2D Box(B.Lot);
		const double Lip = LotWornFullM + 0.75 * (LotWornFadeM - LotWornFullM);
		const FVector2D Pad(Lip, Lip);
		Paint(Box.Min - Pad, Box.Max + Pad, EMACityCover::None,
			[&Water, &Box, Lip](const FVector2D& P, EMACityCover Was)
			{
				return Was != EMACityCover::Green && !Water.IsWet(P) && Box.ComputeSquaredDistanceToPoint(P) <= Lip * Lip;
			});
	}
	// urban riverfronts: clear grass so the Waterfront spawner controls riverside plantings
	for (const FMACityCoastSegment& Seg : Layout.CoastSegments)
	{
		if (!IsUrbanCoast(Seg) || Seg.BankLine.Num() < 2)
		{
			continue;
		}
		const double Reach = FMath::Max(0.0, Seg.WidthM) + 1.0;
		const FVector2D Pad(Reach, Reach);
		const bool bHasNormals = Seg.LandNormals.Num() == Seg.BankLine.Num();
		for (int32 I = 0; I + 1 < Seg.BankLine.Num(); ++I)
		{
			const FVector2D& A = Seg.BankLine[I];
			const FVector2D& B = Seg.BankLine[I + 1];
			const FVector2D* NA = bHasNormals ? &Seg.LandNormals[I] : nullptr;
			const FVector2D* NB = bHasNormals ? &Seg.LandNormals[I + 1] : nullptr;
			Paint(FVector2D::Min(A, B) - Pad, FVector2D::Max(A, B) + Pad, EMACityCover::None,
				[&Water, &A, &B, NA, NB, Reach](const FVector2D& P, EMACityCover Was)
				{
					return Was != EMACityCover::Green && !Water.IsWet(P) && OnLandwardCoast(P, A, B, NA, NB, Reach);
				});
		}
	}

	// the textures' blend, on the drawn ground's own corners
	TArray<float> Town, Forest, Track, Dense, Gravel, Asphalt;
	Town.Init(0.f, CornersX * CornersZ);
	Forest.Init(0.f, CornersX * CornersZ);
	Track.Init(0.f, CornersX * CornersZ);
	Dense.Init(0.f, CornersX * CornersZ);
	// P333: gravel shoulders along dirt roads and farm tracks, worn/damaged asphalt along road edges and lots
	Gravel.Init(0.f, CornersX * CornersZ);
	Asphalt.Init(0.f, CornersX * CornersZ);
	const double Step = Water.Step();
	auto Stamp = [&](TArray<float>& Field, const FVector2D& Lo, const FVector2D& Hi, double Reach, auto&& Value)
	{
		const int32 I0 = FMath::Max(0, FMath::FloorToInt32((Lo.X - Reach - Min.X) / Step)), I1 = FMath::Min(CornersX - 1, FMath::CeilToInt32((Hi.X + Reach - Min.X) / Step));
		const int32 K0 = FMath::Max(0, FMath::FloorToInt32((Lo.Y - Reach - Min.Y) / Step)), K1 = FMath::Min(CornersZ - 1, FMath::CeilToInt32((Hi.Y + Reach - Min.Y) / Step));
		for (int32 K = K0; K <= K1; ++K)
		{
			for (int32 I = I0; I <= I1; ++I)
			{
				Value(Water.Corner(I, K), Field[K * CornersX + I]);
			}
		}
	};
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		// lawn only round house-level lots; dense and commercial blocks stand on concrete (P326)
		if (const TArray<FVector2D>* DenseSrc = DenseArea(B))
		{
			const FBox2D Box(*DenseSrc);
			Stamp(Dense, Box.Min, Box.Max, UrbanClearM + UrbanFadeM, [&Box](const FVector2D& P, float& V)
			{
				const double D = FMath::Sqrt(Box.ComputeSquaredDistanceToPoint(P));
				V = FMath::Max(V, static_cast<float>(FMath::Clamp((UrbanClearM + UrbanFadeM - D) / UrbanFadeM, 0.0, 1.0)));
			});
		}
		else if (B.Lot.Num() >= 3)
		{
			const FBox2D Box(B.Lot);
			Stamp(Town, Box.Min, Box.Max, TownM, [&Box](const FVector2D& P, float& V)
			{
				const double D = FMath::Sqrt(Box.ComputeSquaredDistanceToPoint(P));
				V = FMath::Max(V, static_cast<float>(FMath::Clamp((TownM - D) / 10.0, 0.0, 1.0)));
			});
		}
	}
	for (const FMACityTree& Tree : Layout.Forest)
	{
		if (Tree.Park == TEXT("orchard"))
		{
			continue;
		}
		const FVector2D C(Tree.AtM.X, Tree.AtM.Z);
		// P339: the forest floor spreads a little further from each tree in the wood so it reads clearly
		Stamp(Forest, C, C, CrownM * 2.4, [&C](const FVector2D& P, float& V)
		{
			V = FMath::Min(1.f, V + static_cast<float>(FMath::Max(0.0, 1.0 - FVector2D::Distance(P, C) / (CrownM * 2.9))));
		});
	}
	for (const FMACityRoad& Road : Layout.Roads)
	{
		const double Half = Road.RoadWidthM * 0.5 + Road.CurbWidthM;
		Stamp(Track, FVector2D::Min(Road.A, Road.B), FVector2D::Max(Road.A, Road.B), Half + 8.0, [&Road, Half](const FVector2D& P, float& V)
		{
			const double Off = SegmentDistance(P, Road.A, Road.B) - Half;
			V = FMath::Max(V, static_cast<float>(FMath::Clamp(1.0 - Off / 8.0, 0.0, 1.0)));
		});
	}
	// P333: the worn/damaged asphalt lip at the pad edge of every house-level (non-dense) lot: the land ring the
	// pad stands on. Dense and commercial lots stand on the concrete base and its lot pads (P326), left alone.
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		if (DenseArea(B) || B.Lot.Num() < 3)
		{
			continue;
		}
		const FBox2D Box(B.Lot);
		Stamp(Asphalt, Box.Min, Box.Max, LotWornFadeM + 0.5, [&Box](const FVector2D& P, float& V)
		{
			const double Off = FMath::Sqrt(Box.ComputeSquaredDistanceToPoint(P));
			V = FMath::Max(V, static_cast<float>(FMath::Clamp((LotWornFadeM - Off) / (LotWornFadeM - LotWornFullM), 0.0, 1.0)));
		});
	}
	// P333: the gravel shoulders of dirt roads and farm tracks
	for (const FMACityRoad& Road : Layout.Roads)
	{
		if (Road.Kind == TEXT("asphalt"))
		{
			continue;
		}
		const double Extra = Road.bFarmTrack ? TrackGravelM : 0.0;
		const double Full = GravelFullM + Extra, Fade = GravelFadeM + Extra, Base = Road.RoadWidthM * 0.5;
		Stamp(Gravel, FVector2D::Min(Road.A, Road.B), FVector2D::Max(Road.A, Road.B), Base + Fade + 0.5,
			[&Road, Base, Full, Fade](const FVector2D& P, float& V)
			{
				const double Off = SegmentDistance(P, Road.A, Road.B) - Base;
				V = FMath::Max(V, static_cast<float>(FMath::Clamp((Fade - Off) / (Fade - Full), 0.0, 1.0)));
			});
	}
	// P333: worn/damaged asphalt along asphalt road edges: at a pavement's foot in town, wider where there is none
	for (const FMACityRoad& Road : Layout.Roads)
	{
		if (Road.Kind != TEXT("asphalt"))
		{
			continue;
		}
		const bool bPavement = Road.CurbWidthM > 0.0 && Road.Tier <= 4;
		const double Base = Road.RoadWidthM * 0.5 + (bPavement ? Road.CurbWidthM : 0.0);
		const double Full = bPavement ? KerbWornFullM : EdgeWornFullM;
		const double Fade = bPavement ? KerbWornFadeM : EdgeWornFadeM;
		Stamp(Asphalt, FVector2D::Min(Road.A, Road.B), FVector2D::Max(Road.A, Road.B), Base + Fade + 0.5,
			[&Road, Base, Full, Fade](const FVector2D& P, float& V)
			{
				const double Off = SegmentDistance(P, Road.A, Road.B) - Base;
				V = FMath::Max(V, static_cast<float>(FMath::Clamp((Fade - Off) / (Fade - Full), 0.0, 1.0)));
			});
	}
	for (int32 K = 0; K < CornersZ; ++K)
	{
		for (int32 I = 0; I < CornersX; ++I)
		{
			const int32 N = K * CornersX + I;
			const FVector2D P = Water.Corner(I, K);
			const float Shore = Water.HasWater() ? FMath::Clamp((Water.At(I, K) + 14.f) / 9.f, 0.f, 1.f) : 0.f;
			const float Wood = Forest[N] * (1.f - Shore);
			// bare earth: worn verges in the country, and patches
			const float Patch = FMath::Clamp((FMath::PerlinNoise2D(P / 37.0) - 0.28f) * 3.f, 0.f, 1.f);
			// P333: the bare-ground axis in the alpha byte (M_CityLand: 0-0.70 earth, 0.70-0.74 fade to gravel,
			// 0.74-0.84 gravel, 0.84-0.88 fade to worn, 0.88-0.94 worn asphalt, 0.94-0.955 fade to damaged, 0.955-1
			// damaged). Each kind is laid over the one below it by a lerp of the axis, so a fade to grass wears
			// through the next (asphalt, gravel, earth) and nothing jumps at a fade's outer edge.
			const float Mask = (1.f - Shore) * (1.f - Wood);
			const float EarthRaw = FMath::Clamp(FMath::Max(Track[N] * (1.f - FMath::Max(Town[N], Dense[N])) * 0.7f, Patch * 0.8f), 0.f, 1.f);
			const float Earth = FMath::Clamp(EarthRaw, 0.f, static_cast<float>(EarthMax)) * Mask;
			const float Dirt = Earth / static_cast<float>(EarthMax);
			const float Gv = FMath::Clamp(Gravel[N], 0.f, 1.f) * Mask;
			const float As = FMath::Clamp(Asphalt[N], 0.f, 1.f) * Mask;
			const float Lawn = Town[N] * (1.f - Dense[N]) * Mask * (1.f - Dirt) * (1.f - FMath::Max(Gv, As));
			float E = Earth;
			E = FMath::Lerp(E, 0.80f, Gv);   // gravel plateau (0.74-0.84)
			E = FMath::Lerp(E, 0.90f, As);   // worn asphalt plateau (0.88-0.94)
			// broken patches: cracks and potholes of the damaged photo in the inner worn asphalt
			const float DmgNoise = FMath::PerlinNoise2D(P / 8.5 + FVector2D(11.0, 5.0)) * 0.6f + FMath::PerlinNoise2D(P / 2.9 + FVector2D(3.0, 17.0)) * 0.4f;
			// P339: broader, more frequent broken patches inside the worn asphalt so cracks show in game
			const float Dmg = FMath::Clamp((DmgNoise - 0.02f) * 2.8f, 0.f, 1.f) * FMath::Clamp((As - 0.25f) / 0.50f, 0.f, 1.f);
			E = FMath::Lerp(E, 0.98f, Dmg);  // damaged asphalt plateau (0.955-1)
			auto Byte = [](float V) { return static_cast<uint8>(FMath::RoundToInt32(FMath::Clamp(V, 0.f, 1.f) * 255.f)); };
			Blends[N] = FColor(Byte(Lawn), Byte(Wood), Byte(Shore), Byte(E));
		}
	}
}

EMACityCover FMACityGroundMap::At(const FVector2D& P, double& OutHeightM) const
{
	const int32 X = FMath::FloorToInt32(P.X - Min.X), Z = FMath::FloorToInt32(P.Y - Min.Y);
	if (!Land || X < 0 || Z < 0 || X >= Width || Z >= Depth)
	{
		OutHeightM = 0.0;
		return EMACityCover::None;
	}
	const EMACityCover Cover = static_cast<EMACityCover>(Cells[Z * Width + X]);
	OutHeightM = Land->HeightAt(P);
	if (Cover == EMACityCover::Pasture)
	{
		OutHeightM = FMath::Max(OutHeightM, PastureY);
	}
	else if (Cover == EMACityCover::Green)
	{
		OutHeightM = FMath::Max(OutHeightM, GreenY);
	}
	return Cover;
}

FColor FMACityGroundMap::Blend(int32 I, int32 K) const
{
	const int32 N = K * CornersX + I;
	return Blends.IsValidIndex(N) ? Blends[N] : FColor(0, 0, 0, 0);
}
