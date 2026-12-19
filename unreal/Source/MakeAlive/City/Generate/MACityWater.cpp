#include "City/Generate/MACityWater.h"

namespace
{
	/** The water cells of the world roll are 50 m. */
	const double WaterCellM = 50.0;
}

void FMACityWater::Init(const FMACityLayout& Layout, double InStepM)
{
	Min = Layout.Ground.MinM;
	Max = Layout.Ground.MaxM;
	StepM = InStepM;
	CountX = FMath::Max(0, FMath::CeilToInt32((Max.X - Min.X) / StepM));
	CountZ = FMath::Max(0, FMath::CeilToInt32((Max.Y - Min.Y) / StepM));
	bWater = false;
	bSea = false;
	Value.Init(-1000.f, (CountX + 1) * (CountZ + 1));
	SeaValue.Reset();
	if (CountX == 0 || CountZ == 0)
	{
		return;
	}

	// sea and lakes (and the river cells of a layout that carries no river curves)
	const int32 MaskX = FMath::CeilToInt32((Max.X - Min.X) / WaterCellM);
	const int32 MaskZ = FMath::CeilToInt32((Max.Y - Min.Y) / WaterCellM);
	TArray<uint8> Mask;
	Mask.Init(0, MaskX * MaskZ);
	bool bMask = false;
	for (const FMACityWaterGroup& Group : Layout.Waters)
	{
		if (Group.Kind == TEXT("river") && Layout.Rivers.Num() > 0)
		{
			continue;
		}
		for (const TArray<FVector2D>& Poly : Group.Polygons)
		{
			const FBox2D Box(Poly);
			for (int32 K = FMath::Max(0, FMath::RoundToInt32((Box.Min.Y - Min.Y) / WaterCellM)); K < FMath::Min(MaskZ, FMath::RoundToInt32((Box.Max.Y - Min.Y) / WaterCellM)); ++K)
			{
				for (int32 I = FMath::Max(0, FMath::RoundToInt32((Box.Min.X - Min.X) / WaterCellM)); I < FMath::Min(MaskX, FMath::RoundToInt32((Box.Max.X - Min.X) / WaterCellM)); ++I)
				{
					Mask[K * MaskX + I] = 1;
					bMask = true;
				}
			}
		}
	}
	if (bMask)
	{
		auto Cell = [&](int32 I, int32 K) -> double
		{
			return Mask[FMath::Clamp(K, 0, MaskZ - 1) * MaskX + FMath::Clamp(I, 0, MaskX - 1)];
		};
		for (int32 K = 0; K <= CountZ; ++K)
		{
			for (int32 I = 0; I <= CountX; ++I)
			{
				const FVector2D P = Corner(I, K);
				const double U = (P.X - Min.X) / WaterCellM - 0.5, V = (P.Y - Min.Y) / WaterCellM - 0.5;
				const int32 C = FMath::FloorToInt32(U), R = FMath::FloorToInt32(V);
				const double Share = FMath::Lerp(FMath::Lerp(Cell(C, R), Cell(C + 1, R), U - C),
					FMath::Lerp(Cell(C, R + 1), Cell(C + 1, R + 1), U - C), V - R);
				Value[K * (CountX + 1) + I] = static_cast<float>((Share - 0.5) * WaterCellM);
			}
		}
	}
	SeaValue = Value;
	for (const float V : SeaValue)
	{
		if (V > 0.f)
		{
			bSea = true;
			break;
		}
	}

	// rivers: half the width less the distance to the curve, on the corners near each stretch of it
	for (const FMACityRiver& River : Layout.Rivers)
	{
		for (int32 S = 0; S + 1 < River.Points.Num(); ++S)
		{
			const FVector2D A = River.Points[S], B = River.Points[S + 1];
			const double Half = (River.WidthsM[S] + River.WidthsM[S + 1]) * 0.25;
			const double Reach = Half + 2.0 * StepM;
			const int32 I0 = FMath::Max(0, FMath::FloorToInt32((FMath::Min(A.X, B.X) - Reach - Min.X) / StepM));
			const int32 I1 = FMath::Min(CountX, FMath::CeilToInt32((FMath::Max(A.X, B.X) + Reach - Min.X) / StepM));
			const int32 K0 = FMath::Max(0, FMath::FloorToInt32((FMath::Min(A.Y, B.Y) - Reach - Min.Y) / StepM));
			const int32 K1 = FMath::Min(CountZ, FMath::CeilToInt32((FMath::Max(A.Y, B.Y) + Reach - Min.Y) / StepM));
			for (int32 K = K0; K <= K1; ++K)
			{
				for (int32 I = I0; I <= I1; ++I)
				{
					const FVector2D P = Corner(I, K);
					const FVector2D Near = FMath::ClosestPointOnSegment2D(P, A, B);
					float& V = Value[K * (CountX + 1) + I];
					V = FMath::Max(V, static_cast<float>(Half - FVector2D::Distance(P, Near)));
				}
			}
		}
	}

	for (const float V : Value)
	{
		if (V > 0.f)
		{
			bWater = true;
			break;
		}
	}
}

FVector2D FMACityWater::Corner(int32 I, int32 K) const
{
	return FVector2D(FMath::Min(Min.X + I * StepM, Max.X), FMath::Min(Min.Y + K * StepM, Max.Y));
}

float FMACityWater::Sample(const FVector2D& P) const
{
	if (CountX == 0 || CountZ == 0)
	{
		return -1000.f;
	}
	const double U = FMath::Clamp((P.X - Min.X) / StepM, 0.0, static_cast<double>(CountX));
	const double V = FMath::Clamp((P.Y - Min.Y) / StepM, 0.0, static_cast<double>(CountZ));
	const int32 I = FMath::Min(FMath::FloorToInt32(U), CountX - 1), K = FMath::Min(FMath::FloorToInt32(V), CountZ - 1);
	const float Fu = static_cast<float>(U - I), Fv = static_cast<float>(V - K);
	return FMath::Lerp(FMath::Lerp(At(I, K), At(I + 1, K), Fu), FMath::Lerp(At(I, K + 1), At(I + 1, K + 1), Fu), Fv);
}
