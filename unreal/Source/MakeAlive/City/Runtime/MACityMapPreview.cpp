#include "City/Runtime/MACityMapPreview.h"

#include "City/Generate/MACityGen.h"
#include "City/Generate/MACityLayout.h"
#include "City/Generate/MACityTerrain.h"
#include "City/Generate/MACityWater.h"
#include "City/Runtime/MACityValidator.h"

#include "Engine/Texture2D.h"
#include "HAL/FileManager.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "TextureResource.h"

namespace
{
	// Barkhead / Watabou parchment palette.
	const FColor kColParchment(230, 232, 212, 255);      // pale sage-cream sheet (ref_city_distribution)
	const FColor kColTitleBg(239, 232, 210, 230);        // #EFE8D2
	const FColor kColFrame(92, 82, 66, 255);             // #5C5242

	const FColor kColFarmFill(210, 218, 184, 255);       // warm light sage-cream (crop)
	const FColor kColFarmPasture(186, 204, 162, 255);    // warm meadow green (pasture)
	const FColor kColFarmOrchard(178, 198, 152, 255);    // rich fresh orchard green
	const FColor kColFarmHatch(148, 164, 118, 255);      // sharper parallel furrow lines
	const FColor kColOrchardDot(102, 132, 86, 255);      // orchard tree crown fill
	const FColor kColOrchardRim(68, 92, 56, 255);        // orchard tree crown ink rim
	const FColor kColFarmEdge(102, 116, 82, 255);        // crisp thin hedgerow edge
	const FColor kColFarmFence(74, 82, 58, 255);         // clean dark olive fence / hedgerow line

	const FColor kColWaterFill(111, 142, 137, 255);      // #6F8E89
	const FColor kColWaterShore(73, 96, 92, 255);        // #49605C
	const FColor kColWaterRing1(128, 157, 151, 255);     // #809D97
	const FColor kColWaterRing2(94, 123, 118, 255);      // #5E7B76

	const FColor kColCoastPromenade(230, 223, 206, 255); // #E6DFCE pale stone embankment strip
	const FColor kColCoastBike(186, 90, 72, 255);        // #BA5A48 terracotta bike-walk ribbon
	const FColor kColCoastRail(59, 53, 45, 255);         // #3B352D waterfront rail ink line
	const FColor kColCoastQuay(184, 179, 166, 255);      // #B8B3A6 muted concrete wharf
	const FColor kColCoastPark(220, 213, 190, 255);      // #DCD5BE soft park footpath
	const FColor kColCoastAbutment(207, 199, 181, 255);  // #CFC7B5 concrete bridge transition

	const FColor kColPlazaPaved(221, 212, 184, 255);     // #DDD4B8
	const FColor kColPlazaGreen(176, 194, 154, 255);     // botanical park green
	const FColor kColPlazaEdge(104, 120, 86, 255);       // crisp park border

	const FColor kColRoadCase(52, 46, 38, 255);          // bold dark charcoal-ink casing
	const FColor kColRoadFill(252, 250, 244, 255);       // bright ivory-white asphalt
	const FColor kColRoadDirt(242, 236, 218, 255);       // warm pale sand dirt lane
	const FColor kColBridgeRail(58, 48, 38, 255);        // #3A3026

	const FColor kColBldgCivic(176, 98, 74, 255);        // deep terracotta
	const FColor kColBldgDowntown(198, 134, 94, 255);    // warm burnt ochre / terracotta
	const FColor kColBldgOldTown(198, 174, 114, 255);    // golden sandstone
	const FColor kColBldgRes(192, 148, 116, 255);        // dusty warm terracotta-tan
	const FColor kColBldgInd(156, 144, 140, 255);        // muted warm slate-taupe
	const FColor kColBldgHarbour(138, 158, 166, 255);    // muted dusty harbour blue
	const FColor kColInk(42, 36, 30, 255);               // crisp deep charcoal-brown
	const FColor kColTreeInk(40, 54, 36, 255);           // forest-ink tree outline
	const FColor kColTreeFill(92, 132, 76, 255);         // rich botanical green
	const FColor kColTreeLight(124, 162, 102, 255);      // sunlit top-left highlight

	struct FMapTransform
	{
		int32 Size = 0;
		double OriginX = 0.0;
		double OriginZ = 0.0;
		double SpanM = 1000.0;
		double PxPerM = 1.0;
		double MPerPx = 1.0;

		FORCEINLINE FVector2D WorldToPx(const FVector2D& W) const
		{
			return FVector2D((W.X - OriginX) * PxPerM, (W.Y - OriginZ) * PxPerM);
		}

		FORCEINLINE FVector2D PxToWorld(double Px, double Py) const
		{
			return FVector2D(OriginX + (Px + 0.5) * MPerPx, OriginZ + (Py + 0.5) * MPerPx);
		}
	};

	FORCEINLINE void BlendPixel(FColor& Dst, const FColor& Src, float Alpha)
	{
		if (Alpha <= 0.0f)
		{
			return;
		}
		if (Alpha >= 1.0f)
		{
			Dst = FColor(Src.R, Src.G, Src.B, 255);
			return;
		}
		const float Inv = 1.0f - Alpha;
		Dst.R = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Dst.R * Inv + Src.R * Alpha), 0, 255));
		Dst.G = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Dst.G * Inv + Src.G * Alpha), 0, 255));
		Dst.B = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Dst.B * Inv + Src.B * Alpha), 0, 255));
		Dst.A = 255;
	}

	FORCEINLINE uint32 Hash2D(int32 X, int32 Y)
	{
		uint32 H = static_cast<uint32>(X) * 374761393u + static_cast<uint32>(Y) * 668265263u;
		H = (H ^ (H >> 13u)) * 1274126177u;
		return H ^ (H >> 16u);
	}

	// smooth value noise on a coarse grid: the soft mottled clouds of old paper
	float ParchmentCloud(float X, float Y, int32 CellPx)
	{
		const float Fx = X / static_cast<float>(CellPx);
		const float Fy = Y / static_cast<float>(CellPx);
		const int32 X0 = FMath::FloorToInt(Fx);
		const int32 Y0 = FMath::FloorToInt(Fy);
		const float Tx = Fx - static_cast<float>(X0);
		const float Ty = Fy - static_cast<float>(Y0);
		const float Sx = Tx * Tx * (3.0f - 2.0f * Tx);
		const float Sy = Ty * Ty * (3.0f - 2.0f * Ty);
		auto Corner = [](int32 Cx, int32 Cy) -> float
		{
			return static_cast<float>(Hash2D(Cx + 4001, Cy + 977) & 1023u) / 1023.0f;
		};
		const float Top = FMath::Lerp(Corner(X0, Y0), Corner(X0 + 1, Y0), Sx);
		const float Bot = FMath::Lerp(Corner(X0, Y0 + 1), Corner(X0 + 1, Y0 + 1), Sx);
		return FMath::Lerp(Top, Bot, Sy) * 2.0f - 1.0f; // [-1, 1]
	}

	void FillParchmentBackground(TArray<FColor>& Pixels, int32 Size)
	{
		const float Half = 0.5f * static_cast<float>(Size);
		const float InvHalf = (Half > 0.0f) ? (1.0f / Half) : 1.0f;
		const int32 CloudCell = FMath::Max(24, Size / 18);

		for (int32 Y = 0; Y < Size; ++Y)
		{
			const float Ny = (static_cast<float>(Y) - Half) * InvHalf;
			const int32 Fibre = static_cast<int32>((Hash2D(0, Y * 7 + 19) & 3u)) - 1;
			FColor* Row = Pixels.GetData() + static_cast<int64>(Y) * Size;
			for (int32 X = 0; X < Size; ++X)
			{
				const float Nx = (static_cast<float>(X) - Half) * InvHalf;
				const uint32 H = Hash2D(X, Y);
				const int32 Grain = static_cast<int32>(H % 13u) - 6; // [-6, +6] tactile paper grain
				const int32 Soft = static_cast<int32>(Hash2D(X >> 2, Y >> 2) & 7u) - 3;
				const float Cloud = 0.65f * ParchmentCloud(static_cast<float>(X), static_cast<float>(Y), CloudCell)
					+ 0.35f * ParchmentCloud(static_cast<float>(X) + 311.0f, static_cast<float>(Y) + 97.0f, CloudCell / 3 + 1);
				const int32 Mottle = FMath::RoundToInt(Cloud * 5.0f); // [-5, +5] low-frequency parchment clouds
				const float R2 = FMath::Min(1.6f, Nx * Nx + Ny * Ny);
				const int32 Vig = -static_cast<int32>(FMath::Max(0.0f, R2 - 0.55f) * 16.0f);
				const int32 Delta = Grain + (Soft >> 1) + (Fibre >> 1) + Mottle + Vig;

				// the vignette warms the edge: red holds, blue gives way
				Row[X] = FColor(
					static_cast<uint8>(FMath::Clamp(static_cast<int32>(kColParchment.R) + Delta - (Vig < 0 ? Vig / 4 : 0), 0, 255)),
					static_cast<uint8>(FMath::Clamp(static_cast<int32>(kColParchment.G) + Delta - (Vig < 0 ? 1 : 0), 0, 255)),
					static_cast<uint8>(FMath::Clamp(static_cast<int32>(kColParchment.B) + Delta + (Vig < 0 ? Vig / 2 : 0) - (Vig < 0 ? 2 : 0), 0, 255)),
					255);
			}
		}
	}

	void ExpandBox(FBox2D& Box, const TArray<FVector2D>& Poly)
	{
		for (const FVector2D& P : Poly)
		{
			Box += P;
		}
	}

	double BoxDistance(const FBox2D& A, const FBox2D& B)
	{
		const double Dx = FMath::Max(0.0, FMath::Max(A.Min.X - B.Max.X, B.Min.X - A.Max.X));
		const double Dy = FMath::Max(0.0, FMath::Max(A.Min.Y - B.Max.Y, B.Min.Y - A.Max.Y));
		return FMath::Sqrt(Dx * Dx + Dy * Dy);
	}

	FMapTransform ComputeBounds(const FMACityLayout& Layout, int32 Size)
	{
		FBox2D Core(ForceInit);
		for (const FMACityBuilding& B : Layout.Buildings)
		{
			if (B.Footprint.Num() > 0)
			{
				ExpandBox(Core, B.Footprint);
			}
			else
			{
				Core += FVector2D(B.OriginM.X, B.OriginM.Z);
			}
		}
		for (const FMACityRoad& R : Layout.Roads)
		{
			const double HalfW = FMath::Max(0.0, R.RoadWidthM * 0.5);
			Core += R.A - FVector2D(HalfW, HalfW);
			Core += R.A + FVector2D(HalfW, HalfW);
			Core += R.B - FVector2D(HalfW, HalfW);
			Core += R.B + FVector2D(HalfW, HalfW);
		}

		if (Core.bIsValid)
		{
			const FVector2D CoreSize = Core.GetSize();
			const double CoreSpan = FMath::Max(CoreSize.X, CoreSize.Y);
			const double FarmMargin = FMath::Max(150.0, CoreSpan * 0.35);
			FBox2D Combined = Core;
			for (const FMACityFarm& Farm : Layout.Farms)
			{
				if (Farm.Polygon.Num() < 3)
				{
					continue;
				}
				FBox2D FBox(ForceInit);
				ExpandBox(FBox, Farm.Polygon);
				if (FBox.bIsValid && BoxDistance(Core, FBox) <= FarmMargin)
				{
					Combined += FBox;
				}
			}
			Core = Combined;
		}
		else
		{
			for (const FMACityFarm& Farm : Layout.Farms)
			{
				ExpandBox(Core, Farm.Polygon);
			}
			for (const FMACityPlaza& Plaza : Layout.Plazas)
			{
				ExpandBox(Core, Plaza.Polygon);
			}
			if (!Core.bIsValid)
			{
				const FVector2D GSize = Layout.Ground.MaxM - Layout.Ground.MinM;
				if (GSize.X > 1.0 && GSize.Y > 1.0)
				{
					Core += Layout.Ground.MinM;
					Core += Layout.Ground.MaxM;
				}
				else
				{
					Core += FVector2D(-500.0, -500.0);
					Core += FVector2D(500.0, 500.0);
				}
			}
		}

		const FVector2D Center = Core.GetCenter();
		const FVector2D Extent = Core.GetSize();
		const double RawSpan = FMath::Max(Extent.X, Extent.Y);
		// ~8% padding on each side => * 1.16, clamped sanely.
		const double Span = FMath::Clamp(RawSpan * 1.16, 80.0, 12000.0);

		FMapTransform Xf;
		Xf.Size = Size;
		Xf.SpanM = Span;
		Xf.OriginX = Center.X - Span * 0.5;
		Xf.OriginZ = Center.Y - Span * 0.5;
		Xf.PxPerM = static_cast<double>(Size) / Span;
		Xf.MPerPx = Span / static_cast<double>(Size);
		return Xf;
	}

	/** Draws an anti-aliased capsule segment in pixel coordinates. */
	void DrawCapsuleAA(TArray<FColor>& Pixels, int32 Size, const FVector2D& A, const FVector2D& B,
		double HalfWidthPx, const FColor& Color, float MaxAlpha = 1.0f)
	{
		if (HalfWidthPx <= 0.0)
		{
			return;
		}
		const double Pad = HalfWidthPx + 1.25;
		const int32 X0 = FMath::Max(0, FMath::FloorToInt32(FMath::Min(A.X, B.X) - Pad));
		const int32 X1 = FMath::Min(Size - 1, FMath::CeilToInt32(FMath::Max(A.X, B.X) + Pad));
		const int32 Y0 = FMath::Max(0, FMath::FloorToInt32(FMath::Min(A.Y, B.Y) - Pad));
		const int32 Y1 = FMath::Min(Size - 1, FMath::CeilToInt32(FMath::Max(A.Y, B.Y) + Pad));
		if (X0 > X1 || Y0 > Y1)
		{
			return;
		}

		const double ABx = B.X - A.X;
		const double ABy = B.Y - A.Y;
		const double LenSq = ABx * ABx + ABy * ABy;
		const double InvLenSq = (LenSq > 1e-12) ? (1.0 / LenSq) : 0.0;
		const double RInner = HalfWidthPx - 0.5;
		const double ROuter = HalfWidthPx + 0.5;

		for (int32 Y = Y0; Y <= Y1; ++Y)
		{
			const double Py = static_cast<double>(Y) + 0.5;
			FColor* Row = Pixels.GetData() + static_cast<int64>(Y) * Size;
			for (int32 X = X0; X <= X1; ++X)
			{
				const double Px = static_cast<double>(X) + 0.5;
				double DistSq;
				if (InvLenSq > 0.0)
				{
					const double T = FMath::Clamp(((Px - A.X) * ABx + (Py - A.Y) * ABy) * InvLenSq, 0.0, 1.0);
					const double Dx = Px - (A.X + T * ABx);
					const double Dy = Py - (A.Y + T * ABy);
					DistSq = Dx * Dx + Dy * Dy;
				}
				else
				{
					const double Dx = Px - A.X;
					const double Dy = Py - A.Y;
					DistSq = Dx * Dx + Dy * Dy;
				}

				if (DistSq >= ROuter * ROuter)
				{
					continue;
				}
				float Coverage = 1.0f;
				if (DistSq > FMath::Max(0.0, RInner) * FMath::Max(0.0, RInner))
				{
					const double Dist = FMath::Sqrt(DistSq);
					Coverage = static_cast<float>(FMath::Clamp(ROuter - Dist, 0.0, 1.0));
				}
				BlendPixel(Row[X], Color, Coverage * MaxAlpha);
			}
		}
	}

	void DrawPolyOutline(TArray<FColor>& Pixels, int32 Size, const TArray<FVector2D>& PxPoly,
		double WidthPx, const FColor& Color, float MaxAlpha = 1.0f)
	{
		const int32 N = PxPoly.Num();
		if (N < 2)
		{
			return;
		}
		const double HalfW = WidthPx * 0.5;
		for (int32 I = 0; I < N; ++I)
		{
			DrawCapsuleAA(Pixels, Size, PxPoly[I], PxPoly[(I + 1) % N], HalfW, Color, MaxAlpha);
		}
	}

	/** Scanline even-odd polygon fill with optional crop-row hatch callback. */
	template <typename PixelFn>
	void FillPolygonScanline(int32 Size, const TArray<FVector2D>& PxPoly, PixelFn&& OnPixel)
	{
		const int32 N = PxPoly.Num();
		if (N < 3)
		{
			return;
		}
		double MinY = PxPoly[0].Y;
		double MaxY = PxPoly[0].Y;
		for (int32 I = 1; I < N; ++I)
		{
			MinY = FMath::Min(MinY, PxPoly[I].Y);
			MaxY = FMath::Max(MaxY, PxPoly[I].Y);
		}

		const int32 Y0 = FMath::Max(0, FMath::FloorToInt32(MinY));
		const int32 Y1 = FMath::Min(Size - 1, FMath::CeilToInt32(MaxY));
		if (Y0 > Y1)
		{
			return;
		}

		TArray<double> Nodes;
		Nodes.Reserve(16);

		for (int32 Y = Y0; Y <= Y1; ++Y)
		{
			const double Sy = static_cast<double>(Y) + 0.5;
			Nodes.Reset();
			for (int32 I = 0, J = N - 1; I < N; J = I++)
			{
				const double Yi = PxPoly[I].Y;
				const double Yj = PxPoly[J].Y;
				if ((Yi < Sy && Yj >= Sy) || (Yj < Sy && Yi >= Sy))
				{
					const double T = (Sy - Yi) / (Yj - Yi);
					Nodes.Add(PxPoly[I].X + T * (PxPoly[J].X - PxPoly[I].X));
				}
			}
			if (Nodes.Num() < 2)
			{
				continue;
			}
			Nodes.Sort();
			for (int32 K = 0; K + 1 < Nodes.Num(); K += 2)
			{
				const int32 X0 = FMath::Max(0, FMath::CeilToInt32(Nodes[K] - 0.5));
				const int32 X1 = FMath::Min(Size - 1, FMath::FloorToInt32(Nodes[K + 1] - 0.5));
				for (int32 X = X0; X <= X1; ++X)
				{
					OnPixel(X, Y);
				}
			}
		}
	}

	void DrawPolyFenceOutline(TArray<FColor>& Pixels, int32 Size, const TArray<FVector2D>& PxPoly,
		double WidthPx, double DashPx, double GapPx, double TickStepPx, double TickLenPx,
		const FColor& Color, float MaxAlpha = 0.92f)
	{
		const int32 N = PxPoly.Num();
		if (N < 2)
		{
			return;
		}
		const double HalfW = WidthPx * 0.5;
		const double Period = FMath::Max(2.0, DashPx + GapPx);

		for (int32 I = 0; I < N; ++I)
		{
			const FVector2D A = PxPoly[I];
			const FVector2D B = PxPoly[(I + 1) % N];
			const FVector2D Diff = B - A;
			const double Len = Diff.Size();
			if (Len < 1.0)
			{
				continue;
			}
			const FVector2D Dir = Diff / Len;
			const FVector2D Nrm(-Dir.Y, Dir.X);

			// Dashed fence line along field boundary.
			for (double S = 0.0; S < Len; S += Period)
			{
				const double S1 = FMath::Min(Len, S + DashPx);
				DrawCapsuleAA(Pixels, Size, A + Dir * S, A + Dir * S1, HalfW, Color, MaxAlpha);
			}

			// Small perpendicular post ticks along field boundary so adjacent parcels read crisply.
			if (TickStepPx > 1.0 && TickLenPx > 0.2)
			{
				for (double S = TickStepPx * 0.5; S < Len; S += TickStepPx)
				{
					const FVector2D C = A + Dir * S;
					DrawCapsuleAA(Pixels, Size, C - Nrm * TickLenPx, C + Nrm * TickLenPx,
						HalfW * 0.72, Color, MaxAlpha * 0.85f);
				}
			}
		}
	}

	bool PointInPoly2D(const FVector2D& P, const TArray<FVector2D>& Poly);

	double PointToPolyEdgeDist2D(const FVector2D& Pt, const TArray<FVector2D>& Poly)
	{
		double BestSq = 1e18;
		const int32 N = Poly.Num();
		for (int32 I = 0; I < N; ++I)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[(I + 1) % N];
			const FVector2D AB = B - A;
			const double L2 = AB.SizeSquared();
			const double T = (L2 > 1e-12) ? FMath::Clamp(FVector2D::DotProduct(Pt - A, AB) / L2, 0.0, 1.0) : 0.0;
			BestSq = FMath::Min(BestSq, (Pt - (A + AB * T)).SizeSquared());
		}
		return FMath::Sqrt(BestSq);
	}

	void DrawFarms(TArray<FColor>& Pixels, const FMACityLayout& Layout, const FMapTransform& Xf)
	{
		TArray<FVector2D> PxPoly;
		const double UiScale = FMath::Clamp(static_cast<double>(Xf.Size) / 1600.0, 0.5, 2.0);
		const double BaseSpacing = 5.0 * UiScale;

		for (const FMACityFarm& Farm : Layout.Farms)
		{
			if (Farm.Polygon.Num() < 3)
			{
				continue;
			}
			PxPoly.Reset(Farm.Polygon.Num());
			for (const FVector2D& Pt : Farm.Polygon)
			{
				PxPoly.Add(Xf.WorldToPx(Pt));
			}

			const bool bOrchard = Farm.Kind.Equals(TEXT("orchard"), ESearchCase::IgnoreCase);
			const bool bPasture = Farm.Kind.Equals(TEXT("pasture"), ESearchCase::IgnoreCase);
			const FColor FillCol = bOrchard ? kColFarmOrchard : (bPasture ? kColFarmPasture : kColFarmFill);
			const double Spacing = bPasture ? (BaseSpacing * 1.9) : BaseSpacing;
			const float HatchAlpha = bPasture ? 0.28f : 0.90f;
			const double Rad = FMath::DegreesToRadians(Farm.RowAngleDeg);
			const double Nx = -FMath::Sin(Rad);
			const double Ny = FMath::Cos(Rad);
			const double InvSpacing = 1.0 / FMath::Max(2.0, Spacing);
			const double LineHalf = bPasture ? 0.42 : 0.62;

			FillPolygonScanline(Xf.Size, PxPoly, [&](int32 X, int32 Y)
			{
				FColor& Dst = Pixels[static_cast<int64>(Y) * Xf.Size + X];
				Dst = FillCol;

				if (!bOrchard)
				{
					// Crisp anti-aliased parallel crop-row hatch lines.
					const double Coord = (static_cast<double>(X) + 0.5) * Nx + (static_cast<double>(Y) + 0.5) * Ny;
					const double Phase = Coord * InvSpacing;
					const double DistToLine = FMath::Abs(Phase - FMath::RoundToDouble(Phase)) * Spacing;
					if (DistToLine < LineHalf + 0.5)
					{
						const float Cov = static_cast<float>(FMath::Clamp((LineHalf + 0.5) - DistToLine, 0.0, 1.0));
						BlendPixel(Dst, kColFarmHatch, Cov * HatchAlpha);
					}
				}
			});

			if (bOrchard)
			{
				// Neat dotted orchard tree circles matching the 22 m x 20 m world tree grid.
				const FVector2D AxU(FMath::Cos(Rad), FMath::Sin(Rad));
				const FVector2D AxV(-AxU.Y, AxU.X);
				double UMin = 1e18, UMax = -1e18, VMin = 1e18, VMax = -1e18;
				for (const FVector2D& Wp : Farm.Polygon)
				{
					const double Pu = FVector2D::DotProduct(Wp, AxU);
					const double Pv = FVector2D::DotProduct(Wp, AxV);
					UMin = FMath::Min(UMin, Pu);
					UMax = FMath::Max(UMax, Pu);
					VMin = FMath::Min(VMin, Pv);
					VMax = FMath::Max(VMax, Pv);
				}
				const double StepU = 22.0;
				const double StepV = 20.0;
				const double OuterR = FMath::Max(1.6 * UiScale, 3.2 * Xf.PxPerM);
				const double InnerR = FMath::Max(1.0 * UiScale, OuterR - 0.7 * UiScale);
				for (double Gu = UMin + StepU * 0.5; Gu < UMax; Gu += StepU)
				{
					for (double Gv = VMin + StepV * 0.5; Gv < VMax; Gv += StepV)
					{
						const FVector2D Wp = AxU * Gu + AxV * Gv;
						if (!PointInPoly2D(Wp, Farm.Polygon) || PointToPolyEdgeDist2D(Wp, Farm.Polygon) < 8.0)
						{
							continue;
						}
						const FVector2D Pp = Xf.WorldToPx(Wp);
						DrawCapsuleAA(Pixels, Xf.Size, Pp, Pp, OuterR, kColOrchardRim, 0.90f);
						DrawCapsuleAA(Pixels, Xf.Size, Pp, Pp, InnerR, kColOrchardDot, 0.98f);
					}
				}
			}

			DrawPolyOutline(Pixels, Xf.Size, PxPoly, 0.90 * UiScale, kColFarmEdge, 0.70f);
			DrawPolyFenceOutline(Pixels, Xf.Size, PxPoly,
				1.20 * UiScale, 5.2 * UiScale, 2.8 * UiScale, 11.0 * UiScale, 1.35 * UiScale,
				kColFarmFence, 0.92f);
		}
	}

	void DrawWater(TArray<FColor>& Pixels, const FMACityWater& Water, const FMapTransform& Xf)
	{
		if (!Water.HasWater())
		{
			return;
		}
		const int32 Size = Xf.Size;
		const int32 Total = Size * Size;

		// Fast wet mask + chamfer distance from shoreline (units: 1 px = 3).
		constexpr int32 kInf = 10000;
		TArray<uint16> Dist;
		Dist.SetNumUninitialized(Total);

		bool bAnyWet = false;
		for (int32 Y = 0; Y < Size; ++Y)
		{
			const int64 RowOff = static_cast<int64>(Y) * Size;
			const double Wz = Xf.OriginZ + (static_cast<double>(Y) + 0.5) * Xf.MPerPx;
			for (int32 X = 0; X < Size; ++X)
			{
				const double Wx = Xf.OriginX + (static_cast<double>(X) + 0.5) * Xf.MPerPx;
				if (Water.IsWet(FVector2D(Wx, Wz)))
				{
					Dist[RowOff + X] = kInf;
					bAnyWet = true;
				}
				else
				{
					Dist[RowOff + X] = 0;
				}
			}
		}
		if (!bAnyWet)
		{
			return;
		}

		// Two-pass 3-4 Chamfer distance transform inside wet pixels (fast & exact rings for sea/lakes/rivers).
		const int32 Cap = 180; // 60 px
		for (int32 Y = 0; Y < Size; ++Y)
		{
			const int64 RowOff = static_cast<int64>(Y) * Size;
			for (int32 X = 0; X < Size; ++X)
			{
				int32 D = Dist[RowOff + X];
				if (D == 0)
				{
					continue;
				}
				if (X > 0)
				{
					D = FMath::Min(D, static_cast<int32>(Dist[RowOff + X - 1]) + 3);
				}
				if (Y > 0)
				{
					const int64 PrevRow = RowOff - Size;
					D = FMath::Min(D, static_cast<int32>(Dist[PrevRow + X]) + 3);
					if (X > 0)
					{
						D = FMath::Min(D, static_cast<int32>(Dist[PrevRow + X - 1]) + 4);
					}
					if (X + 1 < Size)
					{
						D = FMath::Min(D, static_cast<int32>(Dist[PrevRow + X + 1]) + 4);
					}
				}
				Dist[RowOff + X] = static_cast<uint16>(FMath::Min(D, Cap));
			}
		}
		for (int32 Y = Size - 1; Y >= 0; --Y)
		{
			const int64 RowOff = static_cast<int64>(Y) * Size;
			for (int32 X = Size - 1; X >= 0; --X)
			{
				int32 D = Dist[RowOff + X];
				if (D == 0)
				{
					continue;
				}
				if (X + 1 < Size)
				{
					D = FMath::Min(D, static_cast<int32>(Dist[RowOff + X + 1]) + 3);
				}
				if (Y + 1 < Size)
				{
					const int64 NextRow = RowOff + Size;
					D = FMath::Min(D, static_cast<int32>(Dist[NextRow + X]) + 3);
					if (X + 1 < Size)
					{
						D = FMath::Min(D, static_cast<int32>(Dist[NextRow + X + 1]) + 4);
					}
					if (X > 0)
					{
						D = FMath::Min(D, static_cast<int32>(Dist[NextRow + X - 1]) + 4);
					}
				}
				Dist[RowOff + X] = static_cast<uint16>(FMath::Min(D, Cap));
			}
		}

		const float UiScale = FMath::Clamp(static_cast<float>(Size) / 1600.0f, 0.5f, 2.0f);
		const float ShoreBand = 2.0f * UiScale;
		const float Ring1At = 6.5f * UiScale;
		const float Ring2At = 13.5f * UiScale;
		const float RingHalf = 0.9f * UiScale;

		for (int32 I = 0; I < Total; ++I)
		{
			const uint16 RawD = Dist[I];
			if (RawD == 0)
			{
				continue;
			}
			const float PxDist = static_cast<float>(RawD) * (1.0f / 3.0f);
			FColor& Dst = Pixels[I];

			if (PxDist <= ShoreBand)
			{
				Dst = kColWaterShore;
				continue;
			}

			// Base coastal teal.
			Dst = kColWaterFill;

			// Soft transition from shoreline edge.
			if (PxDist < ShoreBand + 1.1f)
			{
				const float A = 1.0f - (PxDist - ShoreBand) / 1.1f;
				BlendPixel(Dst, kColWaterShore, A * 0.65f);
			}

			// Concentric shoreline contour rings.
			const float D1 = FMath::Abs(PxDist - Ring1At);
			if (D1 < RingHalf + 0.6f)
			{
				const float A = FMath::Clamp((RingHalf + 0.6f - D1) / 1.0f, 0.0f, 1.0f);
				BlendPixel(Dst, kColWaterRing1, A * 0.78f);
			}
			const float D2 = FMath::Abs(PxDist - Ring2At);
			if (D2 < RingHalf + 0.6f)
			{
				const float A = FMath::Clamp((RingHalf + 0.6f - D2) / 1.0f, 0.0f, 1.0f);
				BlendPixel(Dst, kColWaterRing2, A * 0.65f);
			}
		}
	}

	void DrawCoastSegments(TArray<FColor>& Pixels, const FMACityLayout& Layout, const FMapTransform& Xf)
	{
		if (Layout.CoastSegments.Num() == 0)
		{
			return;
		}
		const double UiScale = FMath::Clamp(static_cast<double>(Xf.Size) / 1600.0, 0.5, 2.0);

		for (const FMACityCoastSegment& Seg : Layout.CoastSegments)
		{
			const int32 N = Seg.BankLine.Num();
			if (N < 2 || Seg.CoastType == TEXT("wild_bank"))
			{
				continue;
			}

			auto NormalAt = [&](int32 I) -> FVector2D
			{
				if (Seg.LandNormals.IsValidIndex(I))
				{
					return Seg.LandNormals[I].SizeSquared() > 1e-12 ? Seg.LandNormals[I].GetSafeNormal() : FVector2D(0.0, 1.0);
				}
				const int32 A = FMath::Max(0, I - 1);
				const int32 B = FMath::Min(N - 1, I + 1);
				const FVector2D RawT = Seg.BankLine[B] - Seg.BankLine[A];
				const FVector2D T = RawT.SizeSquared() > 1e-12 ? RawT.GetSafeNormal() : FVector2D(1.0, 0.0);
				return FVector2D(-T.Y, T.X) * static_cast<double>(Seg.Side >= 0 ? 1 : -1);
			};

			auto DrawBand = [&](double OffsetM, double HalfWidthPx, const FColor& Col, float Alpha = 1.0f)
			{
				for (int32 I = 0; I + 1 < N; ++I)
				{
					const FVector2D PA = Xf.WorldToPx(Seg.BankLine[I] + NormalAt(I) * OffsetM);
					const FVector2D PB = Xf.WorldToPx(Seg.BankLine[I + 1] + NormalAt(I + 1) * OffsetM);
					DrawCapsuleAA(Pixels, Xf.Size, PA, PB, HalfWidthPx, Col, Alpha);
				}
			};

			if (Seg.CoastType == TEXT("promenade"))
			{
				// Pale stone embankment strip (5.5 m wide) + terracotta bike-walk ribbon + waterfront rail ink line.
				const double DeckHalfPx = FMath::Max(2.2 * UiScale, 5.50 * Xf.PxPerM * 0.5);
				const double BikeHalfPx = FMath::Max(0.85 * UiScale, 2.00 * Xf.PxPerM * 0.5);
				DrawBand(2.75, DeckHalfPx, kColCoastPromenade, 0.96f);
				DrawBand(2.40, BikeHalfPx, kColCoastBike, 0.95f);
				DrawBand(0.25, 0.60 * UiScale, kColCoastRail, 0.95f);
			}
			else if (Seg.CoastType == TEXT("quay"))
			{
				// Muted concrete wharf (7.0 m wide) with crisp dark waterside edge.
				const double QuayHalfPx = FMath::Max(2.5 * UiScale, 7.00 * Xf.PxPerM * 0.5);
				DrawBand(3.50, QuayHalfPx, kColCoastQuay, 0.96f);
				DrawBand(0.15, 0.72 * UiScale, kColCoastRail, 0.95f);
			}
			else if (Seg.CoastType == TEXT("park_bank"))
			{
				// Soft warm footpath (3.0 m wide) with subtle outer edge.
				const double ParkHalfPx = FMath::Max(1.3 * UiScale, 3.00 * Xf.PxPerM * 0.5);
				DrawBand(2.00, ParkHalfPx, kColCoastPark, 0.92f);
				DrawBand(0.50, 0.40 * UiScale, kColPlazaEdge, 0.55f);
			}
			else if (Seg.CoastType == TEXT("bridge_abutment"))
			{
				const double AbutHalfPx = FMath::Max(2.5 * UiScale, 7.00 * Xf.PxPerM * 0.5);
				DrawBand(3.50, AbutHalfPx, kColCoastAbutment, 0.95f);
			}
		}
	}

	bool IsGreenswardPlaza(const FString& Kind)
	{
		const FString K = Kind.ToLower();
		return K.Contains(TEXT("green")) || K.Contains(TEXT("park")) || K.Contains(TEXT("garden"))
			|| K.Contains(TEXT("lawn")) || K.Contains(TEXT("grass")) || K.Contains(TEXT("meadow"))
			|| K.Contains(TEXT("commons"));
	}

	void DrawPlazas(TArray<FColor>& Pixels, const FMACityLayout& Layout, const FMapTransform& Xf)
	{
		TArray<FVector2D> PxPoly;
		const double UiScale = FMath::Clamp(static_cast<double>(Xf.Size) / 1600.0, 0.5, 2.0);
		for (const FMACityPlaza& Plaza : Layout.Plazas)
		{
			if (Plaza.Polygon.Num() < 3)
			{
				continue;
			}
			PxPoly.Reset(Plaza.Polygon.Num());
			for (const FVector2D& Pt : Plaza.Polygon)
			{
				PxPoly.Add(Xf.WorldToPx(Pt));
			}
			const FColor Fill = IsGreenswardPlaza(Plaza.Kind) ? kColPlazaGreen : kColPlazaPaved;
			FillPolygonScanline(Xf.Size, PxPoly, [&](int32 X, int32 Y)
			{
				Pixels[static_cast<int64>(Y) * Xf.Size + X] = Fill;
			});
			DrawPolyOutline(Pixels, Xf.Size, PxPoly, 1.1 * UiScale, kColPlazaEdge, 0.90f);
		}
	}

	void DrawRoads(TArray<FColor>& Pixels, const FMACityLayout& Layout, const FMapTransform& Xf)
	{
		if (Layout.Roads.Num() == 0)
		{
			return;
		}
		TArray<int32> Order;
		Order.Reserve(Layout.Roads.Num());
		for (int32 I = 0; I < Layout.Roads.Num(); ++I)
		{
			Order.Add(I);
		}
		// Draw bridges last and lower-importance roads earlier so main roads stay clean.
		Order.Sort([&](int32 A, int32 B)
		{
			const FMACityRoad& RA = Layout.Roads[A];
			const FMACityRoad& RB = Layout.Roads[B];
			if (RA.bBridge != RB.bBridge)
			{
				return !RA.bBridge;
			}
			if (RA.bMainStreet != RB.bMainStreet)
			{
				return !RA.bMainStreet;
			}
			return RA.RoadWidthM < RB.RoadWidthM;
		});

		const double UiScale = FMath::Clamp(static_cast<double>(Xf.Size) / 1600.0, 0.5, 2.0);

		// Pass 1: bold charcoal-ink casing so streets cut sharply across parchment and farms alike.
		for (int32 Idx : Order)
		{
			const FMACityRoad& R = Layout.Roads[Idx];
			const double CaseWidthPx = FMath::Max(3.0 * UiScale, (R.RoadWidthM + 2.4) * Xf.PxPerM);
			DrawCapsuleAA(Pixels, Xf.Size, Xf.WorldToPx(R.A), Xf.WorldToPx(R.B), CaseWidthPx * 0.5, kColRoadCase);
		}

		// Pass 2: bright ivory fill (sand for dirt lanes).
		for (int32 Idx : Order)
		{
			const FMACityRoad& R = Layout.Roads[Idx];
			const double FillWidthPx = FMath::Max(1.0 * UiScale, R.RoadWidthM * Xf.PxPerM);
			const bool bDirt = R.Kind.Equals(TEXT("dirt"), ESearchCase::IgnoreCase);
			DrawCapsuleAA(Pixels, Xf.Size, Xf.WorldToPx(R.A), Xf.WorldToPx(R.B), FillWidthPx * 0.5,
				bDirt ? kColRoadDirt : kColRoadFill);
		}

		// Pass 3: subtle dark parapet rails & edge ticks on bridges.
		const double TickStep = 6.0 * UiScale;
		for (int32 Idx : Order)
		{
			const FMACityRoad& R = Layout.Roads[Idx];
			if (!R.bBridge)
			{
				continue;
			}
			const FVector2D PA = Xf.WorldToPx(R.A);
			const FVector2D PB = Xf.WorldToPx(R.B);
			const FVector2D Diff = PB - PA;
			const double Len = Diff.Size();
			if (Len < 2.0)
			{
				continue;
			}
			const FVector2D Dir = Diff / Len;
			const FVector2D Nrm(-Dir.Y, Dir.X);
			const double HalfOuter = FMath::Max(1.4 * UiScale, (R.RoadWidthM + 1.6) * Xf.PxPerM * 0.5);
			const double TickOut = 2.0 * UiScale;

			DrawCapsuleAA(Pixels, Xf.Size, PA + Nrm * HalfOuter, PB + Nrm * HalfOuter, 0.7 * UiScale, kColBridgeRail);
			DrawCapsuleAA(Pixels, Xf.Size, PA - Nrm * HalfOuter, PB - Nrm * HalfOuter, 0.7 * UiScale, kColBridgeRail);

			const int32 Steps = FMath::Max(1, FMath::FloorToInt32(Len / TickStep));
			for (int32 S = 0; S <= Steps; ++S)
			{
				const FVector2D C = PA + Dir * (Len * (static_cast<double>(S) / static_cast<double>(Steps)));
				DrawCapsuleAA(Pixels, Xf.Size, C + Nrm * (HalfOuter - 0.5 * UiScale),
					C + Nrm * (HalfOuter + TickOut), 0.55 * UiScale, kColBridgeRail, 0.9f);
				DrawCapsuleAA(Pixels, Xf.Size, C - Nrm * (HalfOuter - 0.5 * UiScale),
					C - Nrm * (HalfOuter + TickOut), 0.55 * UiScale, kColBridgeRail, 0.9f);
			}
		}
	}

	bool ContainsAnyCivicKeyword(const FString& Lower)
	{
		if (Lower.IsEmpty())
		{
			return false;
		}
		static const TCHAR* const kKeywords[] = {
			TEXT("hospital"), TEXT("police"), TEXT("school"), TEXT("church"),
			TEXT("townhall"), TEXT("town_hall"), TEXT("supermarket"), TEXT("fire"),
			TEXT("bank"), TEXT("civic"), TEXT("clinic"), TEXT("station")
		};
		for (const TCHAR* Kw : kKeywords)
		{
			if (Lower.Contains(Kw))
			{
				return true;
			}
		}
		return false;
	}

	FColor ClassifyBuildingColor(const FMACityBuilding& B)
	{
		const FString UseL = B.Use.ToLower();
		const FString RoleL = B.Role.ToLower();
		const FString ProvL = B.ProvisionRole.ToLower();
		const FString DistL = B.District.ToLower();
		const FString WorldDistL = B.WorldDistrict.ToLower();
		const FString ZoneL = B.Zone.ToLower();
		const FString LibL = B.MeshId().ToLower();

		// 1. Civic landmarks
		if (ContainsAnyCivicKeyword(UseL) || ContainsAnyCivicKeyword(RoleL)
			|| ContainsAnyCivicKeyword(ProvL) || ContainsAnyCivicKeyword(LibL))
		{
			return kColBldgCivic;
		}

		// 2. Harbour / Industrial
		if (DistL.Contains(TEXT("harbour")) || DistL.Contains(TEXT("harbor"))
			|| WorldDistL.Contains(TEXT("harbour")) || WorldDistL.Contains(TEXT("harbor"))
			|| ZoneL.Contains(TEXT("harbour")) || ZoneL.Contains(TEXT("harbor"))
			|| RoleL.Contains(TEXT("harbour")) || RoleL.Contains(TEXT("harbor")))
		{
			return kColBldgHarbour;
		}
		if (DistL.Contains(TEXT("industrial")) || WorldDistL.Contains(TEXT("industrial"))
			|| ZoneL.Contains(TEXT("industrial")) || UseL.Contains(TEXT("industrial"))
			|| RoleL.Contains(TEXT("warehouse")) || RoleL.Contains(TEXT("factory"))
			|| RoleL.Contains(TEXT("industrial")))
		{
			return kColBldgInd;
		}

		// 3. Downtown / tall (>= 12 m)
		if (DistL.Contains(TEXT("downtown")) || WorldDistL.Contains(TEXT("downtown"))
			|| DistL.Contains(TEXT("centre")) || WorldDistL.Contains(TEXT("centre"))
			|| B.HeightM >= 12.0)
		{
			return kColBldgDowntown;
		}

		// 4. Old town / mid (>= 8 m)
		if (DistL.Contains(TEXT("old_town")) || WorldDistL.Contains(TEXT("old_town"))
			|| B.HeightM >= 8.0)
		{
			return kColBldgOldTown;
		}

		// 5. Residential / low
		return kColBldgRes;
	}

	void DrawBuildings(TArray<FColor>& Pixels, const FMACityLayout& Layout, const FMapTransform& Xf)
	{
		TArray<TArray<FVector2D>> Polys;
		TArray<FColor> Colors;
		Polys.Reserve(Layout.Buildings.Num());
		Colors.Reserve(Layout.Buildings.Num());

		for (const FMACityBuilding& B : Layout.Buildings)
		{
			if (B.Footprint.Num() < 3)
			{
				continue;
			}
			TArray<FVector2D>& PxPoly = Polys.AddDefaulted_GetRef();
			PxPoly.Reserve(B.Footprint.Num());
			for (const FVector2D& Pt : B.Footprint)
			{
				PxPoly.Add(Xf.WorldToPx(Pt));
			}
			Colors.Add(ClassifyBuildingColor(B));
		}

		// Pass 1: exact scanline fills for all buildings.
		for (int32 I = 0; I < Polys.Num(); ++I)
		{
			const FColor Fill = Colors[I];
			FillPolygonScanline(Xf.Size, Polys[I], [&](int32 X, int32 Y)
			{
				Pixels[static_cast<int64>(Y) * Xf.Size + X] = Fill;
			});
		}

		// Pass 2: crisp 1.5 px dark ink outlines so narrow 1.0-1.4 m alleys pop razor sharp.
		const double UiScale = FMath::Clamp(static_cast<double>(Xf.Size) / 1600.0, 0.75, 1.8);
		const double OutlineWidth = 1.5 * UiScale;
		for (int32 I = 0; I < Polys.Num(); ++I)
		{
			DrawPolyOutline(Pixels, Xf.Size, Polys[I], OutlineWidth, kColInk, 1.0f);
		}
	}

	// Built-in crisp 5x7 bitmap font for title strip, scale bar, and compass rose.
	void GetGlyph5x7(TCHAR C, uint8 OutRows[7])
	{
		const TCHAR U = FChar::ToUpper(C);
		auto Set = [&](uint8 R0, uint8 R1, uint8 R2, uint8 R3, uint8 R4, uint8 R5, uint8 R6)
		{
			OutRows[0] = R0; OutRows[1] = R1; OutRows[2] = R2; OutRows[3] = R3;
			OutRows[4] = R4; OutRows[5] = R5; OutRows[6] = R6;
		};
		switch (U)
		{
		case TEXT('A'): Set(0x0E,0x11,0x11,0x1F,0x11,0x11,0x11); break;
		case TEXT('B'): Set(0x1E,0x11,0x11,0x1E,0x11,0x11,0x1E); break;
		case TEXT('C'): Set(0x0E,0x11,0x10,0x10,0x10,0x11,0x0E); break;
		case TEXT('D'): Set(0x1C,0x12,0x11,0x11,0x11,0x12,0x1C); break;
		case TEXT('E'): Set(0x1F,0x10,0x10,0x1E,0x10,0x10,0x1F); break;
		case TEXT('F'): Set(0x1F,0x10,0x10,0x1E,0x10,0x10,0x10); break;
		case TEXT('G'): Set(0x0E,0x11,0x10,0x17,0x11,0x11,0x0F); break;
		case TEXT('H'): Set(0x11,0x11,0x11,0x1F,0x11,0x11,0x11); break;
		case TEXT('I'): Set(0x0E,0x04,0x04,0x04,0x04,0x04,0x0E); break;
		case TEXT('J'): Set(0x07,0x02,0x02,0x02,0x12,0x12,0x0C); break;
		case TEXT('K'): Set(0x11,0x12,0x14,0x18,0x14,0x12,0x11); break;
		case TEXT('L'): Set(0x10,0x10,0x10,0x10,0x10,0x10,0x1F); break;
		case TEXT('M'): Set(0x11,0x1B,0x15,0x15,0x11,0x11,0x11); break;
		case TEXT('N'): Set(0x11,0x19,0x15,0x13,0x11,0x11,0x11); break;
		case TEXT('O'): Set(0x0E,0x11,0x11,0x11,0x11,0x11,0x0E); break;
		case TEXT('P'): Set(0x1E,0x11,0x11,0x1E,0x10,0x10,0x10); break;
		case TEXT('Q'): Set(0x0E,0x11,0x11,0x11,0x15,0x12,0x0D); break;
		case TEXT('R'): Set(0x1E,0x11,0x11,0x1E,0x14,0x12,0x11); break;
		case TEXT('S'): Set(0x0F,0x10,0x10,0x0E,0x01,0x01,0x1E); break;
		case TEXT('T'): Set(0x1F,0x04,0x04,0x04,0x04,0x04,0x04); break;
		case TEXT('U'): Set(0x11,0x11,0x11,0x11,0x11,0x11,0x0E); break;
		case TEXT('V'): Set(0x11,0x11,0x11,0x11,0x11,0x0A,0x04); break;
		case TEXT('W'): Set(0x11,0x11,0x11,0x15,0x15,0x1B,0x11); break;
		case TEXT('X'): Set(0x11,0x11,0x0A,0x04,0x0A,0x11,0x11); break;
		case TEXT('Y'): Set(0x11,0x11,0x0A,0x04,0x04,0x04,0x04); break;
		case TEXT('Z'): Set(0x1F,0x01,0x02,0x04,0x08,0x10,0x1F); break;
		case TEXT('0'): Set(0x0E,0x11,0x13,0x15,0x19,0x11,0x0E); break;
		case TEXT('1'): Set(0x04,0x0C,0x04,0x04,0x04,0x04,0x0E); break;
		case TEXT('2'): Set(0x0E,0x11,0x01,0x02,0x04,0x08,0x1F); break;
		case TEXT('3'): Set(0x1E,0x01,0x01,0x0E,0x01,0x01,0x1E); break;
		case TEXT('4'): Set(0x02,0x06,0x0A,0x12,0x1F,0x02,0x02); break;
		case TEXT('5'): Set(0x1F,0x10,0x1E,0x01,0x01,0x11,0x0E); break;
		case TEXT('6'): Set(0x06,0x08,0x10,0x1E,0x11,0x11,0x0E); break;
		case TEXT('7'): Set(0x1F,0x01,0x02,0x04,0x08,0x08,0x08); break;
		case TEXT('8'): Set(0x0E,0x11,0x11,0x0E,0x11,0x11,0x0E); break;
		case TEXT('9'): Set(0x0E,0x11,0x11,0x0F,0x01,0x02,0x0C); break;
		case TEXT('-'): Set(0x00,0x00,0x00,0x1F,0x00,0x00,0x00); break;
		case TEXT('_'): Set(0x00,0x00,0x00,0x00,0x00,0x00,0x1F); break;
		case TEXT('.'): Set(0x00,0x00,0x00,0x00,0x00,0x0C,0x0C); break;
		case TEXT(','): Set(0x00,0x00,0x00,0x00,0x04,0x04,0x08); break;
		case TEXT(':'): Set(0x00,0x0C,0x0C,0x00,0x0C,0x0C,0x00); break;
		case TEXT('/'): Set(0x01,0x02,0x02,0x04,0x08,0x08,0x10); break;
		case TEXT('('): Set(0x02,0x04,0x08,0x08,0x08,0x04,0x02); break;
		case TEXT(')'): Set(0x08,0x04,0x02,0x02,0x02,0x04,0x08); break;
		case 0x00B7:    // middle dot ·
		case TEXT('*'): Set(0x00,0x00,0x04,0x0E,0x04,0x00,0x00); break;
		default:        Set(0x00,0x00,0x00,0x00,0x00,0x00,0x00); break;
		}
	}

	int32 MeasureTextPx(const FString& Text, int32 Scale)
	{
		if (Text.IsEmpty())
		{
			return 0;
		}
		return (Text.Len() * 6 - 1) * Scale;
	}

	void DrawText5x7(TArray<FColor>& Pixels, int32 Size, int32 X, int32 Y,
		const FString& Text, int32 Scale, const FColor& Color)
	{
		uint8 Rows[7];
		int32 CurX = X;
		for (int32 I = 0; I < Text.Len(); ++I)
		{
			GetGlyph5x7(Text[I], Rows);
			for (int32 Gy = 0; Gy < 7; ++Gy)
			{
				const uint8 Bits = Rows[Gy];
				for (int32 Gx = 0; Gx < 5; ++Gx)
				{
					if ((Bits & (1u << (4 - Gx))) == 0)
					{
						continue;
					}
					for (int32 Sy = 0; Sy < Scale; ++Sy)
					{
						const int32 Py = Y + Gy * Scale + Sy;
						if (Py < 0 || Py >= Size)
						{
							continue;
						}
						FColor* RowPtr = Pixels.GetData() + static_cast<int64>(Py) * Size;
						for (int32 Sx = 0; Sx < Scale; ++Sx)
						{
							const int32 Px = CurX + Gx * Scale + Sx;
							if (Px >= 0 && Px < Size)
							{
								RowPtr[Px] = Color;
							}
						}
					}
				}
			}
			CurX += 6 * Scale;
		}
	}

	void FillRect(TArray<FColor>& Pixels, int32 Size, int32 X0, int32 Y0, int32 X1, int32 Y1,
		const FColor& Color, float Alpha = 1.0f)
	{
		X0 = FMath::Max(0, X0);
		Y0 = FMath::Max(0, Y0);
		X1 = FMath::Min(Size - 1, X1);
		Y1 = FMath::Min(Size - 1, Y1);
		for (int32 Y = Y0; Y <= Y1; ++Y)
		{
			FColor* RowPtr = Pixels.GetData() + static_cast<int64>(Y) * Size;
			for (int32 X = X0; X <= X1; ++X)
			{
				BlendPixel(RowPtr[X], Color, Alpha);
			}
		}
	}

	void DrawRectBorder(TArray<FColor>& Pixels, int32 Size, int32 X0, int32 Y0, int32 X1, int32 Y1,
		int32 Thick, const FColor& Color, float Alpha = 1.0f)
	{
		FillRect(Pixels, Size, X0, Y0, X1, Y0 + Thick - 1, Color, Alpha);
		FillRect(Pixels, Size, X0, Y1 - Thick + 1, X1, Y1, Color, Alpha);
		FillRect(Pixels, Size, X0, Y0, X0 + Thick - 1, Y1, Color, Alpha);
		FillRect(Pixels, Size, X1 - Thick + 1, Y0, X1, Y1, Color, Alpha);
	}

	void DrawFilledCircleAA(TArray<FColor>& Pixels, int32 Size, double Cx, double Cy, double Radius,
		const FColor& Color, float MaxAlpha = 1.0f)
	{
		const int32 X0 = FMath::Max(0, FMath::FloorToInt32(Cx - Radius - 1.0));
		const int32 X1 = FMath::Min(Size - 1, FMath::CeilToInt32(Cx + Radius + 1.0));
		const int32 Y0 = FMath::Max(0, FMath::FloorToInt32(Cy - Radius - 1.0));
		const int32 Y1 = FMath::Min(Size - 1, FMath::CeilToInt32(Cy + Radius + 1.0));
		for (int32 Y = Y0; Y <= Y1; ++Y)
		{
			const double Dy = (static_cast<double>(Y) + 0.5) - Cy;
			FColor* RowPtr = Pixels.GetData() + static_cast<int64>(Y) * Size;
			for (int32 X = X0; X <= X1; ++X)
			{
				const double Dx = (static_cast<double>(X) + 0.5) - Cx;
				const double D = FMath::Sqrt(Dx * Dx + Dy * Dy);
				if (D <= Radius + 0.5)
				{
					const float Cov = static_cast<float>(FMath::Clamp(Radius + 0.5 - D, 0.0, 1.0));
					BlendPixel(RowPtr[X], Color, Cov * MaxAlpha);
				}
			}
		}
	}

	// Inked tree canopies as on the reference map: park trees plus a curated, spaced subset of the garden / hedgerow / rural
	// fringe trees (near a farm border or a green plaza). The dense forest carpet stays off so the parchment reads.
	double DistPointSeg2D(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		const FVector2D Ab = B - A;
		const double L2 = Ab.SizeSquared();
		const double T = L2 > 1e-9 ? FMath::Clamp(FVector2D::DotProduct(P - A, Ab) / L2, 0.0, 1.0) : 0.0;
		return FVector2D::Distance(P, A + Ab * T);
	}

	double DistPointPolyEdge2D(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		double Best = TNumericLimits<double>::Max();
		for (int32 I = 0; I < Poly.Num(); ++I)
		{
			Best = FMath::Min(Best, DistPointSeg2D(P, Poly[I], Poly[(I + 1) % Poly.Num()]));
		}
		return Best;
	}

	bool PointInPoly2D(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		bool bIn = false;
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			if (((Poly[I].Y > P.Y) != (Poly[J].Y > P.Y))
				&& (P.X < (Poly[J].X - Poly[I].X) * (P.Y - Poly[I].Y) / (Poly[J].Y - Poly[I].Y) + Poly[I].X))
			{
				bIn = !bIn;
			}
		}
		return bIn;
	}

	void DrawTrees(TArray<FColor>& Pixels, const FMACityLayout& Layout, const FMapTransform& Xf)
	{
		struct FTreeZone
		{
			const TArray<FVector2D>* Poly = nullptr;
			FBox2D Box;
		};
		constexpr double FringeM = 20.0;
		constexpr double SpacingM = 9.0;
		constexpr int32 MaxParkTrees = 300;
		constexpr int32 MaxTrees = 450;

		TArray<FTreeZone> EdgeZones; // farm borders and green plaza edges: hedgerow / garden trees stand along them
		TArray<FTreeZone> GreenZones; // green and school-yard plazas: trees stand inside them
		for (const FMACityFarm& Farm : Layout.Farms)
		{
			if (Farm.Polygon.Num() < 3) continue;
			FTreeZone Z;
			Z.Poly = &Farm.Polygon;
			Z.Box = FBox2D(ForceInit);
			ExpandBox(Z.Box, Farm.Polygon);
			EdgeZones.Add(Z);
		}
		for (const FMACityPlaza& Plaza : Layout.Plazas)
		{
			if (Plaza.Polygon.Num() < 3) continue;
			const FString KindL = Plaza.Kind.ToLower();
			if (!IsGreenswardPlaza(Plaza.Kind) && !KindL.Contains(TEXT("school_yard"))) continue;
			FTreeZone Z;
			Z.Poly = &Plaza.Polygon;
			Z.Box = FBox2D(ForceInit);
			ExpandBox(Z.Box, Plaza.Polygon);
			EdgeZones.Add(Z);
			GreenZones.Add(Z);
		}

		TMap<int64, TArray<FVector2D>> Spacing;
		auto SpaceKey = [](int32 Cx, int32 Cy) -> int64 { return (static_cast<int64>(Cx) << 32) ^ static_cast<int64>(static_cast<uint32>(Cy)); };
		auto TooClose = [&](const FVector2D& P) -> bool
		{
			const int32 Cx = FMath::FloorToInt32(P.X / SpacingM);
			const int32 Cy = FMath::FloorToInt32(P.Y / SpacingM);
			for (int32 Dy = -1; Dy <= 1; ++Dy)
			{
				for (int32 Dx = -1; Dx <= 1; ++Dx)
				{
					if (const TArray<FVector2D>* Bucket = Spacing.Find(SpaceKey(Cx + Dx, Cy + Dy)))
					{
						for (const FVector2D& Q : *Bucket)
						{
							if (FVector2D::DistSquared(P, Q) < SpacingM * SpacingM) return true;
						}
					}
				}
			}
			return false;
		};

		TArray<FVector2D> Picked;
		for (int32 Pass = 0; Pass < 2 && Picked.Num() < MaxTrees; ++Pass)
		{
			for (const FMACityTree& Tree : Layout.Forest)
			{
				if (Picked.Num() >= (Pass == 0 ? MaxParkTrees : MaxTrees)) break;
				const bool bPark = !Tree.Park.IsEmpty();
				if (bPark != (Pass == 0)) continue;
				const FVector2D P(Tree.AtM.X, Tree.AtM.Z);
				if (!bPark)
				{
					// a deterministic third of the fringe, then only those beside a farm border or a plaza edge
					if (Hash2D(FMath::RoundToInt32(P.X * 4.0), FMath::RoundToInt32(P.Y * 4.0)) % 3u != 0u) continue;
					bool bFringe = false;
					for (const FTreeZone& Z : GreenZones)
					{
						if (P.X < Z.Box.Min.X || P.X > Z.Box.Max.X || P.Y < Z.Box.Min.Y || P.Y > Z.Box.Max.Y) continue;
						if (PointInPoly2D(P, *Z.Poly))
						{
							bFringe = true;
							break;
						}
					}
					for (const FTreeZone& Z : EdgeZones)
					{
						if (bFringe) break;
						if (P.X < Z.Box.Min.X - FringeM || P.X > Z.Box.Max.X + FringeM
							|| P.Y < Z.Box.Min.Y - FringeM || P.Y > Z.Box.Max.Y + FringeM) continue;
						if (DistPointPolyEdge2D(P, *Z.Poly) <= FringeM)
						{
							bFringe = true;
							break;
						}
					}
					if (!bFringe) continue;
					// not on the crop itself: trees stand in the hedgerow, beside it
					bool bOnCrop = false;
					for (const FMACityFarm& Farm : Layout.Farms)
					{
						if (Farm.Polygon.Num() >= 3 && PointInPoly2D(P, Farm.Polygon)) { bOnCrop = true; break; }
					}
					if (bOnCrop) continue;
				}
				if (TooClose(P)) continue;
				Spacing.FindOrAdd(SpaceKey(FMath::FloorToInt32(P.X / SpacingM), FMath::FloorToInt32(P.Y / SpacingM))).Add(P);
				Picked.Add(P);
			}
		}

		const double UiScale = FMath::Clamp(static_cast<double>(Xf.Size) / 1600.0, 0.5, 2.0);
		struct FCanopy
		{
			FVector2D Px = FVector2D::ZeroVector;
			double Radius = 0.0;
		};
		TArray<FCanopy> Canopy;
		for (const FVector2D& P : Picked)
		{
			const FVector2D Centre = Xf.WorldToPx(P);
			if (Centre.X < -8.0 || Centre.Y < -8.0 || Centre.X > Xf.Size + 8.0 || Centre.Y > Xf.Size + 8.0) continue;
			const uint32 H = Hash2D(FMath::RoundToInt32(P.X * 3.0), FMath::RoundToInt32(P.Y * 3.0) + 17);
			const int32 Blobs = 2 + static_cast<int32>(H % 2u);
			Canopy.Reset();
			for (int32 K = 0; K < Blobs; ++K)
			{
				const uint32 Hk = Hash2D(static_cast<int32>(H & 0xFFFFu) + K * 131, K * 7 + 5);
				FCanopy C;
				C.Radius = (2.8 + 1.8 * static_cast<double>(Hk & 255u) / 255.0) * UiScale;
				const double Ox = K == 0 ? 0.0 : (static_cast<double>((Hk >> 8) & 255u) / 255.0 - 0.5) * 5.0 * UiScale;
				const double Oy = K == 0 ? 0.0 : (static_cast<double>((Hk >> 16) & 255u) / 255.0 - 0.5) * 5.0 * UiScale;
				C.Px = Centre + FVector2D(Ox, Oy);
				Canopy.Add(C);
			}
			// one ink outline round the whole clump, then the green, then a sunlit dot on each top-left
			for (const FCanopy& C : Canopy)
			{
				DrawFilledCircleAA(Pixels, Xf.Size, C.Px.X, C.Px.Y, C.Radius + 1.0 * UiScale, kColTreeInk);
			}
			for (const FCanopy& C : Canopy)
			{
				DrawFilledCircleAA(Pixels, Xf.Size, C.Px.X, C.Px.Y, C.Radius, kColTreeFill);
			}
			for (const FCanopy& C : Canopy)
			{
				DrawFilledCircleAA(Pixels, Xf.Size, C.Px.X - C.Radius * 0.32, C.Px.Y - C.Radius * 0.32, C.Radius * 0.36, kColTreeLight, 0.9f);
			}
		}
	}

	void DrawCircleRingAA(TArray<FColor>& Pixels, int32 Size, double Cx, double Cy, double Radius,
		double HalfThick, const FColor& Color, float MaxAlpha = 1.0f)
	{
		const int32 X0 = FMath::Max(0, FMath::FloorToInt32(Cx - Radius - HalfThick - 1.5));
		const int32 X1 = FMath::Min(Size - 1, FMath::CeilToInt32(Cx + Radius + HalfThick + 1.5));
		const int32 Y0 = FMath::Max(0, FMath::FloorToInt32(Cy - Radius - HalfThick - 1.5));
		const int32 Y1 = FMath::Min(Size - 1, FMath::CeilToInt32(Cy + Radius + HalfThick + 1.5));
		for (int32 Y = Y0; Y <= Y1; ++Y)
		{
			const double Dy = (static_cast<double>(Y) + 0.5) - Cy;
			FColor* RowPtr = Pixels.GetData() + static_cast<int64>(Y) * Size;
			for (int32 X = X0; X <= X1; ++X)
			{
				const double Dx = (static_cast<double>(X) + 0.5) - Cx;
				const double RingD = FMath::Abs(FMath::Sqrt(Dx * Dx + Dy * Dy) - Radius);
				if (RingD <= HalfThick + 0.6)
				{
					const float Cov = static_cast<float>(FMath::Clamp(HalfThick + 0.6 - RingD, 0.0, 1.0));
					BlendPixel(RowPtr[X], Color, Cov * MaxAlpha);
				}
			}
		}
	}

	void DrawTriangle(TArray<FColor>& Pixels, int32 Size, const FVector2D& P0, const FVector2D& P1, const FVector2D& P2,
		const FColor& Color)
	{
		TArray<FVector2D> Tri;
		Tri.Add(P0);
		Tri.Add(P1);
		Tri.Add(P2);
		FillPolygonScanline(Size, Tri, [&](int32 X, int32 Y)
		{
			Pixels[static_cast<int64>(Y) * Size + X] = Color;
		});
	}

	void DrawMapChrome(TArray<FColor>& Pixels, const FMACityLayout& Layout, const FMapTransform& Xf)
	{
		const int32 Size = Xf.Size;
		if (Size < 128)
		{
			return;
		}
		const double UiScale = FMath::Clamp(static_cast<double>(Size) / 1600.0, 0.5, 2.0);
		const int32 FontScale = FMath::Max(1, FMath::RoundToInt32(2.0 * UiScale));
		const int32 Inset = FMath::RoundToInt32(14.0 * UiScale);
		const int32 BorderT = FMath::Max(1, FMath::RoundToInt32(1.5 * UiScale));

		// Subtle double cartographic frame around the parchment sheet.
		DrawRectBorder(Pixels, Size, Inset, Inset, Size - 1 - Inset, Size - 1 - Inset, BorderT, kColFrame, 0.85f);
		const int32 Inset2 = Inset + FMath::Max(3, FMath::RoundToInt32(5.0 * UiScale));
		DrawRectBorder(Pixels, Size, Inset2, Inset2, Size - 1 - Inset2, Size - 1 - Inset2, 1, kColFrame, 0.45f);

		// 1. Top-left parchment title strip.
		{
			const FString CityName = Layout.Name.IsEmpty() ? TEXT("CITY") : Layout.Name;
			const FString Title = FString::Printf(TEXT("%s \u00B7 SEED %d \u00B7 %d BUILDINGS"),
				*CityName.ToUpper(), Layout.Seed, Layout.Buildings.Num());
			const int32 PadX = FMath::RoundToInt32(14.0 * UiScale);
			const int32 PadY = FMath::RoundToInt32(9.0 * UiScale);
			const int32 TextW = MeasureTextPx(Title, FontScale);
			const int32 TextH = 7 * FontScale;
			const int32 BoxX0 = Inset2 + FMath::RoundToInt32(14.0 * UiScale);
			const int32 BoxY0 = Inset2 + FMath::RoundToInt32(14.0 * UiScale);
			const int32 BoxX1 = BoxX0 + TextW + PadX * 2;
			const int32 BoxY1 = BoxY0 + TextH + PadY * 2;

			FillRect(Pixels, Size, BoxX0, BoxY0, BoxX1, BoxY1, kColTitleBg, 0.90f);
			DrawRectBorder(Pixels, Size, BoxX0, BoxY0, BoxX1, BoxY1, 1, kColFrame, 0.85f);
			DrawText5x7(Pixels, Size, BoxX0 + PadX, BoxY0 + PadY, Title, FontScale, kColInk);
		}

		// 2. Bottom-left scale bar (0 to 250 m).
		{
			double BarMeters = 250.0;
			double BarPx = BarMeters * Xf.PxPerM;
			if (BarPx > Size * 0.42)
			{
				BarMeters = 100.0;
				BarPx = BarMeters * Xf.PxPerM;
			}
			else if (BarPx < 48.0 * UiScale)
			{
				BarMeters = 500.0;
				BarPx = BarMeters * Xf.PxPerM;
			}
			const int32 BarLen = FMath::Clamp(FMath::RoundToInt32(BarPx), 36, Size / 2);
			const int32 BarH = FMath::Max(4, FMath::RoundToInt32(8.0 * UiScale));
			const int32 PadX = FMath::RoundToInt32(14.0 * UiScale);
			const int32 PadY = FMath::RoundToInt32(10.0 * UiScale);
			const int32 LabelScale = FMath::Max(1, FMath::RoundToInt32(1.5 * UiScale));
			const int32 LabelH = 7 * LabelScale;
			const FString ZeroStr = TEXT("0");
			const FString EndStr = FString::Printf(TEXT("%d M"), FMath::RoundToInt32(BarMeters));
			const int32 EndW = MeasureTextPx(EndStr, LabelScale);

			const int32 BoxX0 = Inset2 + FMath::RoundToInt32(14.0 * UiScale);
			const int32 BoxY1 = Size - 1 - Inset2 - FMath::RoundToInt32(14.0 * UiScale);
			const int32 BoxY0 = BoxY1 - (PadY * 2 + LabelH + 6 + BarH);
			const int32 BoxX1 = BoxX0 + PadX * 2 + BarLen + FMath::Max(0, EndW / 2 - PadX + 4);

			FillRect(Pixels, Size, BoxX0, BoxY0, BoxX1, BoxY1, kColTitleBg, 0.88f);
			DrawRectBorder(Pixels, Size, BoxX0, BoxY0, BoxX1, BoxY1, 1, kColFrame, 0.80f);

			const int32 BarX0 = BoxX0 + PadX;
			const int32 BarY0 = BoxY1 - PadY - BarH;
			const int32 SegCount = 4;
			for (int32 S = 0; S < SegCount; ++S)
			{
				const int32 SX0 = BarX0 + (BarLen * S) / SegCount;
				const int32 SX1 = BarX0 + (BarLen * (S + 1)) / SegCount;
				FillRect(Pixels, Size, SX0, BarY0, SX1, BarY0 + BarH, (S % 2 == 0) ? kColInk : kColRoadFill, 1.0f);
			}
			DrawRectBorder(Pixels, Size, BarX0, BarY0, BarX0 + BarLen, BarY0 + BarH, 1, kColInk, 1.0f);

			const int32 LabelY = BarY0 - LabelH - FMath::Max(3, FMath::RoundToInt32(5.0 * UiScale));
			DrawText5x7(Pixels, Size, BarX0, LabelY, ZeroStr, LabelScale, kColInk);
			DrawText5x7(Pixels, Size, BarX0 + BarLen - EndW / 2, LabelY, EndStr, LabelScale, kColInk);
		}

		// 3. Bottom-right minimalist compass rose (N).
		{
			const double Radius = 36.0 * UiScale;
			const double Cx = static_cast<double>(Size - Inset2) - FMath::RoundToInt32(56.0 * UiScale);
			const double Cy = static_cast<double>(Size - Inset2) - FMath::RoundToInt32(56.0 * UiScale);

			DrawFilledCircleAA(Pixels, Size, Cx, Cy, Radius * 1.18, kColTitleBg, 0.86f);
			DrawCircleRingAA(Pixels, Size, Cx, Cy, Radius * 0.96, 0.75 * UiScale, kColFrame, 0.85f);

			// Cardinal ticks.
			DrawCapsuleAA(Pixels, Size, FVector2D(Cx - Radius * 0.96, Cy), FVector2D(Cx + Radius * 0.96, Cy),
				0.55 * UiScale, kColFrame, 0.65f);
			DrawCapsuleAA(Pixels, Size, FVector2D(Cx, Cy - Radius * 0.96), FVector2D(Cx, Cy + Radius * 0.96),
				0.55 * UiScale, kColFrame, 0.65f);

			const double Tip = Radius * 0.76;
			const double Wing = Radius * 0.19;
			// East/West subtle diamond.
			DrawTriangle(Pixels, Size, FVector2D(Cx + Tip * 0.75, Cy), FVector2D(Cx, Cy - Wing * 0.75), FVector2D(Cx, Cy + Wing * 0.75), kColRoadFill);
			DrawTriangle(Pixels, Size, FVector2D(Cx - Tip * 0.75, Cy), FVector2D(Cx, Cy - Wing * 0.75), FVector2D(Cx, Cy + Wing * 0.75), kColRoadFill);
			// North arrow (split dark left, parchment right with ink border).
			DrawTriangle(Pixels, Size, FVector2D(Cx, Cy - Tip), FVector2D(Cx - Wing, Cy), FVector2D(Cx, Cy), kColInk);
			DrawTriangle(Pixels, Size, FVector2D(Cx, Cy - Tip), FVector2D(Cx, Cy), FVector2D(Cx + Wing, Cy), kColRoadFill);
			// South arrow.
			DrawTriangle(Pixels, Size, FVector2D(Cx, Cy + Tip), FVector2D(Cx, Cy), FVector2D(Cx - Wing, Cy), kColRoadFill);
			DrawTriangle(Pixels, Size, FVector2D(Cx, Cy + Tip), FVector2D(Cx + Wing, Cy), FVector2D(Cx, Cy), kColFrame);

			// Crisp ink outline around compass needle.
			const TArray<FVector2D> Needle = {
				FVector2D(Cx, Cy - Tip),
				FVector2D(Cx + Wing, Cy),
				FVector2D(Cx, Cy + Tip),
				FVector2D(Cx - Wing, Cy)
			};
			DrawPolyOutline(Pixels, Size, Needle, 1.0 * UiScale, kColInk, 0.95f);

			// 'N' label right above north point.
			const int32 NScale = FMath::Max(1, FMath::RoundToInt32(2.0 * UiScale));
			const int32 NW = MeasureTextPx(TEXT("N"), NScale);
			const int32 NH = 7 * NScale;
			DrawText5x7(Pixels, Size, FMath::RoundToInt32(Cx) - NW / 2,
				FMath::RoundToInt32(Cy - Radius * 1.18) - NH / 2 - FMath::RoundToInt32(2.0 * UiScale),
				TEXT("N"), NScale, kColInk);
		}
	}

	/** Mirrors MACityLoader::ResolveDataPaths: prefers Content/Authored/CityGen, else empty (MACityGen repo defaults). */
	void ResolveDataPaths(FString& OutRules, FString& OutLibrary)
	{
		OutRules.Empty();
		OutLibrary.Empty();
		const FString Staged = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Authored/CityGen"));
		const FString Rules = FPaths::Combine(Staged, TEXT("world_rules.json"));
		const FString Library = FPaths::Combine(Staged, TEXT("library.json"));
		if (FPaths::FileExists(Rules) && FPaths::FileExists(Library))
		{
			OutRules = Rules;
			OutLibrary = Library;
		}
	}

	FString ResolveOutputPath(const FString& InPath)
	{
		FString Path = InPath.TrimQuotes();
		if (!FPaths::IsRelative(Path))
		{
			FPaths::NormalizeFilename(Path);
			return Path;
		}
		const FString Repo = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("../")));
		FString Full = FPaths::Combine(Repo, Path);
		FPaths::CollapseRelativeDirectories(Full);
		return FPaths::ConvertRelativePathToFull(Full);
	}
}

void MACityMapPreview::RenderPixels(const FMACityLayout& Layout, const FMACityWater& Water, int32 Size, TArray<FColor>& OutPixels)
{
	OutPixels.Reset();
	if (Size <= 0 || static_cast<int64>(Size) * Size > MAX_int32)
	{
		return;
	}
	OutPixels.SetNumUninitialized(Size * Size);

	const FMapTransform Xf = ComputeBounds(Layout, Size);
	FillParchmentBackground(OutPixels, Size);
	DrawFarms(OutPixels, Layout, Xf);
	DrawWater(OutPixels, Water, Xf);
	DrawCoastSegments(OutPixels, Layout, Xf);
	DrawPlazas(OutPixels, Layout, Xf);
	DrawRoads(OutPixels, Layout, Xf);
	DrawBuildings(OutPixels, Layout, Xf);
	DrawTrees(OutPixels, Layout, Xf);
	DrawMapChrome(OutPixels, Layout, Xf);
}

UTexture2D* MACityMapPreview::BuildTexture(const FMACityLayout& Layout, const FMACityWater& Water, int32 Size)
{
	if (Size <= 0)
	{
		return nullptr;
	}
	TArray<FColor> Pixels;
	RenderPixels(Layout, Water, Size, Pixels);
	if (Pixels.Num() != static_cast<int64>(Size) * Size)
	{
		return nullptr;
	}

	UTexture2D* Texture = UTexture2D::CreateTransient(Size, Size, PF_B8G8R8A8);
	if (!Texture || !Texture->GetPlatformData() || Texture->GetPlatformData()->Mips.Num() == 0)
	{
		return nullptr;
	}

	FTexture2DMipMap& Mip = Texture->GetPlatformData()->Mips[0];
	void* Data = Mip.BulkData.Lock(LOCK_READ_WRITE);
	if (Data)
	{
		FMemory::Memcpy(Data, Pixels.GetData(), static_cast<SIZE_T>(Pixels.Num()) * sizeof(FColor));
	}
	Mip.BulkData.Unlock();

	Texture->SRGB = true;
	Texture->NeverStream = true;
	Texture->UpdateResource();
	return Texture;
}

bool MACityMapPreview::SavePng(const FMACityLayout& Layout, const FMACityWater& Water, int32 Size, const FString& FilePath)
{
	if (Size <= 0 || FilePath.IsEmpty())
	{
		return false;
	}

	TArray<FColor> Pixels;
	RenderPixels(Layout, Water, Size, Pixels);
	if (Pixels.Num() != static_cast<int64>(Size) * Size)
	{
		return false;
	}

	IImageWrapperModule& ImageWrapperModule = FModuleManager::LoadModuleChecked<IImageWrapperModule>(FName("ImageWrapper"));
	TSharedPtr<IImageWrapper> ImageWrapper = ImageWrapperModule.CreateImageWrapper(EImageFormat::PNG);
	if (!ImageWrapper.IsValid())
	{
		return false;
	}

	if (!ImageWrapper->SetRaw(Pixels.GetData(), static_cast<int64>(Pixels.Num()) * sizeof(FColor),
		Size, Size, ERGBFormat::BGRA, 8))
	{
		return false;
	}

	const TArray64<uint8> PngData = ImageWrapper->GetCompressed();
	if (PngData.Num() == 0)
	{
		return false;
	}

	const FString Dir = FPaths::GetPath(FilePath);
	if (!Dir.IsEmpty())
	{
		IFileManager::Get().MakeDirectory(*Dir, true);
	}
	return FFileHelper::SaveArrayToFile(PngData, *FilePath);
}

int32 UMACityMapPreviewCommandlet::Main(const FString& Params)
{
	LogToConsole = true;
	UseCommandletResultAsExitCode = true;

	int32 Seed = 710684;
	FParse::Value(*Params, TEXT("seed="), Seed);

	int32 Size = 1600;
	FParse::Value(*Params, TEXT("size="), Size);
	Size = FMath::Clamp(Size, 128, 4096);

	FString OutArg;
	if (!FParse::Value(*Params, TEXT("out="), OutArg) || OutArg.IsEmpty())
	{
		OutArg = FString::Printf(TEXT("work/gated/map_preview/map_%d.png"), Seed);
	}
	const FString OutPath = ResolveOutputPath(OutArg);

	FString RulesPath;
	FString LibraryPath;
	ResolveDataPaths(RulesPath, LibraryPath);

	struct FPreviewJob
	{
		int32 JobSeed = 0;
		FString JobRules;
		FString JobOut;
		FString JobLabel;
	};
	TArray<FPreviewJob> Jobs;

	FString BatchArg;
	if (FParse::Value(*Params, TEXT("batch="), BatchArg) && !BatchArg.IsEmpty())
	{
		const FString BatchFile = ResolveOutputPath(BatchArg);
		TArray<FString> Lines;
		if (!FFileHelper::LoadFileToStringArray(Lines, *BatchFile))
		{
			UE_LOG(LogTemp, Error, TEXT("MAPPREVIEW FAIL cannot read batch file: %s"), *BatchFile);
			return 1;
		}
		for (const FString& RawLine : Lines)
		{
			const FString Line = RawLine.TrimStartAndEnd();
			if (Line.IsEmpty() || Line.StartsWith(TEXT("#")))
			{
				continue;
			}
			TArray<FString> Cols;
			Line.ParseIntoArray(Cols, TEXT("\t"), false);
			if (Cols.Num() < 3)
			{
				continue;
			}
			FPreviewJob Job;
			Job.JobSeed = FCString::Atoi(*Cols[0].TrimStartAndEnd());
			const FString RArg = Cols[1].TrimStartAndEnd();
			Job.JobRules = RArg.IsEmpty() ? RulesPath : ResolveOutputPath(RArg);
			Job.JobOut = ResolveOutputPath(Cols[2].TrimStartAndEnd());
			Job.JobLabel = Cols.Num() >= 4 ? Cols[3].TrimStartAndEnd() : FString::Printf(TEXT("seed_%d"), Job.JobSeed);
			Jobs.Add(MoveTemp(Job));
		}
	}
	else
	{
		TArray<int32> Seeds;
		FString SeedsArg;
		if (FParse::Value(*Params, TEXT("seeds="), SeedsArg) && !SeedsArg.IsEmpty())
		{
			TArray<FString> Parts;
			SeedsArg.ParseIntoArray(Parts, TEXT("+"), true);
			for (const FString& Part : Parts)
			{
				const FString Trimmed = Part.TrimStartAndEnd();
				if (!Trimmed.IsEmpty())
				{
					Seeds.Add(FCString::Atoi(*Trimmed));
				}
			}
		}
		if (Seeds.Num() == 0)
		{
			Seeds.Add(Seed);
		}
		FString OutDirArg;
		const bool bHasOutDir = FParse::Value(*Params, TEXT("outdir="), OutDirArg) && !OutDirArg.IsEmpty();
		const bool bMulti = (Seeds.Num() > 1) || bHasOutDir;
		const FString OutDirResolved = bHasOutDir ? ResolveOutputPath(OutDirArg) : FString();
		for (int32 CurSeed : Seeds)
		{
			FPreviewJob Job;
			Job.JobSeed = CurSeed;
			Job.JobRules = RulesPath;
			Job.JobOut = bMulti
				? (bHasOutDir
					? FPaths::Combine(OutDirResolved, FString::Printf(TEXT("seed_%d.png"), CurSeed))
					: ResolveOutputPath(FString::Printf(TEXT("work/gated/map_preview/seed_%d.png"), CurSeed)))
				: OutPath;
			Job.JobLabel = FString::Printf(TEXT("seed_%d"), CurSeed);
			Jobs.Add(MoveTemp(Job));
		}
	}

	int32 Failures = 0;
	for (const FPreviewJob& Job : Jobs)
	{
		FMACityLayout Layout;
		FString Error;
		if (!MACityGen::Generate(Job.JobSeed, Job.JobRules, LibraryPath, Layout, Error))
		{
			UE_LOG(LogTemp, Error, TEXT("MAPPREVIEW FAIL label=%s seed=%d generate: %s"), *Job.JobLabel, Job.JobSeed, *Error);
			++Failures;
			continue;
		}

		FMACityWater Water;
		Water.Init(Layout);

		FMACityTerrain Terrain;
		Terrain.Init(Layout, Water);

		MACityValidator::Run(Layout, Water, Terrain);

		if (!MACityMapPreview::SavePng(Layout, Water, Size, Job.JobOut))
		{
			UE_LOG(LogTemp, Error, TEXT("MAPPREVIEW FAIL label=%s seed=%d save: %s"), *Job.JobLabel, Job.JobSeed, *Job.JobOut);
			++Failures;
			continue;
		}

		const double SpanW = Layout.Ground.MaxM.X - Layout.Ground.MinM.X;
		const double SpanH = Layout.Ground.MaxM.Y - Layout.Ground.MinM.Y;
		UE_LOG(LogTemp, Display, TEXT("MAPPREVIEW OK label=%s seed=%d name=%s span=%.2fx%.2fkm buildings=%d roads=%d farms=%d trees=%d out=%s"),
			*Job.JobLabel, Job.JobSeed, *Layout.Name, SpanW / 1000.0, SpanH / 1000.0,
			Layout.Buildings.Num(), Layout.Roads.Num(), Layout.Farms.Num(), Layout.Forest.Num(), *Job.JobOut);
	}
	return Failures == 0 ? 0 : 1;
}
