#include "City/Generate/MACityGroundMap.h"

#include "City/Generate/MACityTerrain.h"
#include "City/Generate/MACityWater.h"

namespace
{
	/** Lawn reaches this far from a lot, metres. */
	const double TownM = 22.0;
	/** Forest floor lies this far round a tree (its grass), and blends out to twice as far (its texture). */
	const double CrownM = 4.5;
	/** Grass is kept this far off a road, past its kerb. */
	const double VergeM = 0.35;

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

	// what grows: town lawn, then forest floor, then the shores
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		if (B.Lot.Num() >= 3)
		{
			const FBox2D Box(B.Lot);
			Paint(Box.Min - FVector2D(TownM, TownM), Box.Max + FVector2D(TownM, TownM), EMACityCover::Lawn, All);
		}
	}
	for (const FMACityTree& Tree : Layout.Forest)
	{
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
		PastureY = bCrop ? PastureY : FMath::Max(PastureY, Farm.YM);
		// the slab drawn is the polygon's box
		const FBox2D Box(Farm.Polygon);
		Paint(Box.Min, Box.Max, bCrop ? EMACityCover::None : EMACityCover::Pasture, All);
	}
	for (const FMACityPlaza& Plaza : Layout.Plazas)
	{
		if (Plaza.Polygon.Num() < 3)
		{
			continue;
		}
		const bool bGreen = Plaza.Kind == TEXT("greensward");
		GreenY = bGreen ? FMath::Max(GreenY, Plaza.YM) : GreenY;
		const FBox2D Box(Plaza.Polygon);
		Paint(Box.Min, Box.Max, bGreen ? EMACityCover::Green : EMACityCover::None, All);
	}
	for (const FMACityRoad& Road : Layout.Roads)
	{
		const double Half = Road.RoadWidthM * 0.5 + (Road.Kind == TEXT("asphalt") ? Road.CurbWidthM : 0.0) + VergeM;
		const FVector2D Reach(Half, Half);
		Paint(FVector2D::Min(Road.A, Road.B) - Reach, FVector2D::Max(Road.A, Road.B) + Reach, EMACityCover::None,
			[&Road, Half](const FVector2D& P, EMACityCover) { return SegmentDistance(P, Road.A, Road.B) < Half; });
	}
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		PaintPolygon(B.Lot, EMACityCover::None);
		PaintPolygon(B.Footprint, EMACityCover::None);
	}

	// the textures' blend, on the drawn ground's own corners
	TArray<float> Town, Forest, Track;
	Town.Init(0.f, CornersX * CornersZ);
	Forest.Init(0.f, CornersX * CornersZ);
	Track.Init(0.f, CornersX * CornersZ);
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
		if (B.Lot.Num() >= 3)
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
		const FVector2D C(Tree.AtM.X, Tree.AtM.Z);
		Stamp(Forest, C, C, CrownM * 2.0, [&C](const FVector2D& P, float& V)
		{
			V = FMath::Min(1.f, V + static_cast<float>(FMath::Max(0.0, 1.0 - FVector2D::Distance(P, C) / (CrownM * 2.5))));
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
			const float Dirt = FMath::Max(Track[N] * (1.f - Town[N]) * 0.7f, Patch * 0.8f) * (1.f - Shore) * (1.f - Wood);
			const float Lawn = Town[N] * (1.f - Shore) * (1.f - Wood) * (1.f - Dirt);
			auto Byte = [](float V) { return static_cast<uint8>(FMath::RoundToInt32(FMath::Clamp(V, 0.f, 1.f) * 255.f)); };
			Blends[N] = FColor(Byte(Lawn), Byte(Wood), Byte(Shore), Byte(Dirt));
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
