#include "WaterField.h"

namespace
{
	constexpr float KerbMin = 6.f, KerbMax = 30.f; // a step this high is a kerb
	constexpr float GutterWide = 40.f;
	constexpr float DrainEvery = 1400.f;

	float Hash(int32 X, int32 Y, int32 Seed)
	{
		uint32 H = uint32(X) * 374761393u + uint32(Y) * 668265263u + uint32(Seed) * 2246822519u;
		H = (H ^ (H >> 13)) * 1274126177u;
		return float((H ^ (H >> 16)) & 0xffffff) / float(0xffffff);
	}

	float Noise(FVector2D P, int32 Seed)
	{
		const int32 X = FMath::FloorToInt32(P.X), Y = FMath::FloorToInt32(P.Y);
		const float FX = float(P.X - X), FY = float(P.Y - Y);
		const float U = FX * FX * (3 - 2 * FX), V = FY * FY * (3 - 2 * FY);
		return FMath::Lerp(FMath::Lerp(Hash(X, Y, Seed), Hash(X + 1, Y, Seed), U),
			FMath::Lerp(Hash(X, Y + 1, Seed), Hash(X + 1, Y + 1, Seed), U), V);
	}
}

void FWaterField::Init(int32 InWidth, int32 InHeight, float InCell, FVector2D InOrigin, float InBaseZ)
{
	Width = InWidth;
	Height = InHeight;
	Cell = InCell;
	Origin = InOrigin;
	BaseZ = InBaseZ;
	Gutter = 0.f;
	Cells.Reset();
	Cells.SetNum(Width * Height);
	Basins.Reset();
}

void FWaterField::SetSurvey(int32 Index, bool bGround, float GroundZ, float CoverZ)
{
	FCell& C = Cells[Index];
	C.bGround = bGround;
	C.Bed = GroundZ;
	C.Cover = CoverZ;
	C.Open = CoverZ - GroundZ > 100.f ? 0.f : 1.f;
}

int32 FWaterField::IndexAt(FVector2D At) const
{
	const int32 X = FMath::FloorToInt32((At.X - Origin.X) / Cell), Y = FMath::FloorToInt32((At.Y - Origin.Y) / Cell);
	return X >= 0 && Y >= 0 && X < Width && Y < Height ? Y * Width + X : -1;
}

void FWaterField::Build(int32 Seed)
{
	// Soften the cover's edge: rain blows a little way under.
	for (int32 Pass = 0; Pass < 2; ++Pass)
	{
		TArray<float> Open;
		Open.SetNumUninitialized(Cells.Num());
		for (int32 Y = 0; Y < Height; ++Y)
		{
			for (int32 X = 0; X < Width; ++X)
			{
				float Sum = 0;
				for (int32 DY = -1; DY <= 1; ++DY)
				{
					for (int32 DX = -1; DX <= 1; ++DX)
					{
						Sum += Cells[FMath::Clamp(Y + DY, 0, Height - 1) * Width + FMath::Clamp(X + DX, 0, Width - 1)].Open;
					}
				}
				Open[Y * Width + X] = Sum / 9.f;
			}
		}
		for (int32 I = 0; I < Cells.Num(); ++I)
		{
			Cells[I].Open = Open[I];
		}
	}
	FindKerbs();
	Shape(Seed);
	Flood();
}

/** Distance to the nearest kerb on both sides of it, the gutter's direction and its drains. */
void FWaterField::FindKerbs()
{
	TArray<FIntPoint> Nearest;
	Nearest.Init(FIntPoint(-1, -1), Cells.Num());
	TArray<FVector2f> Away; // from the kerb into the cell's own side
	Away.Init(FVector2f::ZeroVector, Cells.Num());
	TArray<int32> Queue;
	for (int32 Y = 1; Y < Height - 1; ++Y)
	{
		for (int32 X = 1; X < Width - 1; ++X)
		{
			const int32 I = Y * Width + X;
			if (!Cells[I].bGround)
			{
				continue;
			}
			FVector2f Out = FVector2f::ZeroVector;
			int32 Low = 0, High = 0;
			for (int32 DY = -1; DY <= 1; ++DY)
			{
				for (int32 DX = -1; DX <= 1; ++DX)
				{
					const FCell& N = Cells[I + DY * Width + DX];
					const float Step = N.Bed - Cells[I].Bed;
					if (N.bGround && Step > KerbMin && Step < KerbMax)
					{
						Out -= FVector2f(DX, DY);
						++Low;
					}
					else if (N.bGround && -Step > KerbMin && -Step < KerbMax)
					{
						Out -= FVector2f(DX, DY);
						++High;
					}
				}
			}
			if (Low || High)
			{
				Nearest[I] = FIntPoint(X, Y);
				Away[I] = Out.GetSafeNormal();
				Cells[I].bRoad = Low > 0;
				Cells[I].KerbDist = Cell * 0.5f;
				Queue.Add(I);
			}
		}
	}
	// Spread outwards over ground of the same height.
	for (int32 Head = 0; Head < Queue.Num(); ++Head)
	{
		const int32 I = Queue[Head];
		const int32 X = I % Width, Y = I / Width;
		for (int32 DY = -1; DY <= 1; ++DY)
		{
			for (int32 DX = -1; DX <= 1; ++DX)
			{
				const int32 NX = X + DX, NY = Y + DY;
				if (NX < 0 || NY < 0 || NX >= Width || NY >= Height)
				{
					continue;
				}
				const int32 N = NY * Width + NX;
				if (!Cells[N].bGround || FMath::Abs(Cells[N].Bed - Cells[I].Bed) > 3.f)
				{
					continue;
				}
				const FIntPoint From = Nearest[I];
				const float Dist = (FMath::Sqrt(float(FMath::Square(NX - From.X) + FMath::Square(NY - From.Y))) + 0.5f) * Cell;
				if (Dist < 500.f && Dist < Cells[N].KerbDist - 0.01f)
				{
					Cells[N].KerbDist = Dist;
					Cells[N].bRoad = Cells[I].bRoad;
					Nearest[N] = From;
					Away[N] = Away[From.Y * Width + From.X];
					Queue.Add(N);
				}
			}
		}
	}
	for (int32 I = 0; I < Cells.Num(); ++I)
	{
		FCell& C = Cells[I];
		if (C.KerbDist >= 1e4f)
		{
			// Far from any kerb: the road's middle if it lies at road height.
			C.bRoad = C.bGround && C.Bed < BaseZ + 5.f && C.Bed > BaseZ - 3.f;
			continue;
		}
		if (!C.bRoad)
		{
			C.KerbDist = -C.KerbDist;
		}
		else if (C.KerbDist < GutterWide)
		{
			// Along the kerb, toward the nearest drain.
			FVector2f Along(-Away[I].Y, Away[I].X);
			if (Along.X + Along.Y < 0)
			{
				Along = -Along;
			}
			const FVector2D At = Origin + FVector2D((I % Width + 0.5) * Cell, (I / Width + 0.5) * Cell);
			const float Side = Away[I].X + Away[I].Y > 0 ? 500.f : 1200.f; // the two sides' drains are staggered
			const float S = float(At.X * Along.X + At.Y * Along.Y) - Side;
			const float Past = S - DrainEvery * FMath::RoundToFloat(S / DrainEvery); // > 0 past the drain
			C.Flow = Past > 0 ? -Along : Along;
			if (FMath::Abs(Past) < 30.f && C.KerbDist < 36.f)
			{
				C.bDrain = true;
				C.Flow = Along * 2.f;
			}
		}
	}
}

/** The surveyed ground is flat slabs: give it the small shape that decides where water lies. */
void FWaterField::Shape(int32 Seed)
{
	FRandomStream Random(Seed);
	for (int32 I = 0; I < Cells.Num(); ++I)
	{
		FCell& C = Cells[I];
		if (!C.bGround)
		{
			continue;
		}
		const FVector2D At = Origin + FVector2D((I % Width + 0.5) * Cell, (I / Width + 0.5) * Cell);
		const float Fine = (Noise(At / 23.0, Seed + 1) - 0.5f) * 0.25f;
		const float Broad = Noise(At / 260.0, Seed + 2) - 0.5f;
		const float Mid = Noise(At / 90.0, Seed + 3) - 0.5f;
		float H = Fine;
		if (C.bRoad)
		{
			const float K = FMath::Min(C.KerbDist, 400.f);
			H += 0.004f * K + Broad * 1.9f + Mid * 0.8f; // the camber, and a surface that has settled
			if (C.KerbDist < GutterWide)
			{
				H -= 0.8f * (1.f - C.KerbDist / GutterWide);
			}
			// Two wheel ruts in the lane by this kerb.
			const float Rut = FMath::Min(FMath::Abs(C.KerbDist - 120.f), FMath::Abs(C.KerbDist - 285.f));
			H -= 0.7f * FMath::Max(0.f, 1.f - Rut / 35.f) * Noise(At / 340.0, Seed + 4);
		}
		else
		{
			// Paving slabs 60 cm square, some sunk.
			const int32 SX = FMath::FloorToInt32(At.X / 60.0), SY = FMath::FloorToInt32(At.Y / 60.0);
			H += (Hash(SX, SY, Seed + 5) - 0.5f) * 0.35f + Broad * 0.9f + Mid * 0.35f;
			H += C.KerbDist > -1e4f && C.KerbDist < 0 ? 0.003f * FMath::Min(-C.KerbDist, 300.f) : 0.f;
			if (Hash(SX, SY, Seed + 6) > 0.93f)
			{
				const float FX = float(At.X / 60.0 - SX), FY = float(At.Y / 60.0 - SY);
				H -= 1.1f * (0.4f + 0.6f * FX) * (0.4f + 0.6f * FY);
			}
		}
		C.Bed += H;
		C.DrySeconds = 150.f + 260.f * Noise(At / 55.0, Seed + 7);
	}
	// Potholes: round hollows, shallower on the pavement.
	const int32 Count = FMath::RoundToInt32(Width * Height * Cell * Cell / 1.0e5f);
	for (int32 N = 0; N < Count; ++N)
	{
		const float CX = Random.FRand() * Width, CY = Random.FRand() * Height;
		const float Radius = Random.FRandRange(30.f, 95.f) / Cell;
		const float Deep = Random.FRandRange(0.8f, 2.4f);
		const float Stretch = Random.FRandRange(0.6f, 1.7f);
		const int32 R = FMath::CeilToInt32(Radius * 2.f);
		for (int32 Y = FMath::Max(0, int32(CY) - R); Y < FMath::Min(Height, int32(CY) + R); ++Y)
		{
			for (int32 X = FMath::Max(0, int32(CX) - R); X < FMath::Min(Width, int32(CX) + R); ++X)
			{
				FCell& C = Cells[Y * Width + X];
				const float D = FMath::Sqrt(FMath::Square(X - CX) + FMath::Square((Y - CY) / Stretch)) / Radius
					+ (Noise(FVector2D(X, Y) / 3.0, Seed + 8) - 0.5f) * 0.5f;
				if (C.bGround && D < 1.f)
				{
					C.Bed -= Deep * (C.bRoad ? 1.f : 0.45f) * (1.f - D * D);
				}
			}
		}
	}
}

/** Priority flood (Barnes et al. 2014) from the outlets: spill heights, the way water runs, then the hollows. */
void FWaterField::Flood()
{
	struct FOpen
	{
		float Level;
		int32 Index;
		bool operator<(const FOpen& Other) const { return Level < Other.Level || (Level == Other.Level && Index < Other.Index); }
	};
	TArray<float> Filled;
	Filled.SetNumZeroed(Cells.Num());
	TArray<int32> Down, Order;
	Down.Init(-1, Cells.Num());
	Order.Reserve(Cells.Num());
	TBitArray<> Seen(false, Cells.Num());
	TArray<FOpen> Heap;
	for (int32 I = 0; I < Cells.Num(); ++I)
	{
		const int32 X = I % Width, Y = I / Width;
		if (Cells[I].bGround && (Cells[I].bDrain || X == 0 || Y == 0 || X == Width - 1 || Y == Height - 1))
		{
			Seen[I] = true;
			Filled[I] = Cells[I].Bed;
			Heap.HeapPush({ Filled[I], I });
		}
	}
	const int32 Steps[4] = { -1, 1, -Width, Width };
	while (Heap.Num())
	{
		FOpen Top;
		Heap.HeapPop(Top, EAllowShrinking::No);
		Order.Add(Top.Index);
		const int32 X = Top.Index % Width;
		for (int32 K = 0; K < 4; ++K)
		{
			const int32 N = Top.Index + Steps[K];
			if ((K == 0 && X == 0) || (K == 1 && X == Width - 1) || !Cells.IsValidIndex(N) || Seen[N] || !Cells[N].bGround)
			{
				continue;
			}
			Seen[N] = true;
			Filled[N] = FMath::Max(Cells[N].Bed, Top.Level);
			Down[N] = Top.Index;
			Heap.HeapPush({ Filled[N], N });
		}
	}
	// A hollow: touching cells that lie under the same spill height.
	constexpr float Shallow = 0.08f;
	TArray<int32> Stack;
	for (const int32 Start : Order)
	{
		if (Cells[Start].Basin >= 0 || Filled[Start] - Cells[Start].Bed < Shallow)
		{
			continue;
		}
		const int32 Id = Basins.AddDefaulted();
		FBasin& Basin = Basins[Id];
		Basin.Spill = Filled[Start];
		Cells[Start].Basin = Id;
		Stack.Add(Start);
		while (Stack.Num())
		{
			const int32 I = Stack.Pop(EAllowShrinking::No);
			Basin.Beds.Add(Cells[I].Bed);
			const int32 X = I % Width;
			for (int32 K = 0; K < 4; ++K)
			{
				const int32 N = I + Steps[K];
				if ((K == 0 && X == 0) || (K == 1 && X == Width - 1) || !Cells.IsValidIndex(N) || !Cells[N].bGround
					|| Cells[N].Basin >= 0 || Filled[N] - Cells[N].Bed < Shallow || FMath::Abs(Filled[N] - Basin.Spill) > 0.02f)
				{
					continue;
				}
				Cells[N].Basin = Id;
				Stack.Add(N);
			}
		}
	}
	// Whose rain ends up where: follow the way down to the first hollow. Order has the outlets first.
	TArray<int32> Into;
	Into.Init(-1, Cells.Num());
	for (const int32 I : Order)
	{
		Into[I] = Cells[I].Basin >= 0 ? Cells[I].Basin : (Down[I] >= 0 ? Into[Down[I]] : -1);
		if (Into[I] >= 0 && Cells[I].Open > 0.5f)
		{
			++Basins[Into[I]].Catchment;
		}
	}
	for (FBasin& Basin : Basins)
	{
		Basin.Beds.Sort();
		Basin.Sums.Reserve(Basin.Beds.Num());
		double Sum = 0;
		for (const float Bed : Basin.Beds)
		{
			Sum += Bed;
			Basin.Sums.Add(Sum);
		}
		Basin.Capacity = (double(Basin.Spill) * Basin.Beds.Num() - Sum) * Cell * Cell;
		Level(Basin);
	}
}

/** The level that holds the basin's volume. */
void FWaterField::Level(FBasin& Basin) const
{
	const double Water = Basin.Volume / (Cell * Cell);
	int32 Low = 1, High = Basin.Beds.Num();
	while (Low < High) // how many cells are under water
	{
		const int32 Mid = (Low + High + 1) / 2;
		const double ToReach = double(Basin.Beds[Mid - 1]) * Mid - Basin.Sums[Mid - 1];
		if (ToReach <= Water)
		{
			Low = Mid;
		}
		else
		{
			High = Mid - 1;
		}
	}
	Basin.WetCells = Basin.Volume > 0 ? Low : 0;
	Basin.Level = Basin.Volume > 0 ? float((Water + Basin.Sums[Low - 1]) / Low) : Basin.Beds[0];
}

void FWaterField::Step(float Seconds, float Rain, float Drying)
{
	Rain = FMath::Clamp(Rain, 0.f, 1.f);
	const float Dry = Rain > 0.02f ? 0.f : Drying;
	for (FBasin& Basin : Basins)
	{
		const double Gain = double(Rain) * Rates.Rain * Basin.Catchment;
		const double Loss = double(Dry) * Rates.Evaporate * Basin.WetCells;
		Basin.Volume = FMath::Clamp(Basin.Volume + (Gain - Loss) * Cell * Cell * Seconds, 0.0, Basin.Capacity);
		Level(Basin);
	}
	for (FCell& C : Cells)
	{
		if (!C.bGround)
		{
			continue;
		}
		const bool bUnder = C.Basin >= 0 && Basins[C.Basin].Volume > 0 && Basins[C.Basin].Level - C.Bed > -0.2f;
		if (bUnder)
		{
			C.Film = 1.f;
		}
		else if (Rain > 0.02f && C.Open > 0.01f)
		{
			// Never past what its share of the sky gives it.
			C.Film = FMath::Max(C.Film, FMath::Min(C.Open, C.Film + Seconds * Rain * C.Open / Rates.WetSeconds));
		}
		else
		{
			C.Film = FMath::Max(0.f, C.Film - Seconds * Drying / C.DrySeconds);
		}
	}
	const float Tau = Rain > Gutter ? Rates.GutterRise : Rates.GutterFall;
	Gutter += (Rain - Gutter) * (1.f - FMath::Exp(-Seconds / Tau));
}

void FWaterField::Clear()
{
	for (FBasin& Basin : Basins)
	{
		Basin.Volume = 0;
		Level(Basin);
	}
	for (FCell& C : Cells)
	{
		C.Film = 0.f;
	}
	Gutter = 0.f;
}

float FWaterField::SignedDepth(int32 Index) const
{
	const FCell& C = Cells[Index];
	if (C.Basin >= 0)
	{
		return Basins[C.Basin].Volume > 0 ? Basins[C.Basin].Level - C.Bed : -1.f;
	}
	// Beside a hollow: how far this ground is above its water, so the edge falls between the cells.
	float Out = -1.f;
	const int32 X = Index % Width;
	const int32 Near[4] = { Index - 1, Index + 1, Index - Width, Index + Width };
	for (const int32 N : Near)
	{
		if (Cells.IsValidIndex(N) && FMath::Abs(N % Width - X) <= 1 && Cells[N].Basin >= 0 && Basins[Cells[N].Basin].Volume > 0)
		{
			Out = FMath::Max(Out, FMath::Min(-0.02f, Basins[Cells[N].Basin].Level - C.Bed));
		}
	}
	return Out;
}

float FWaterField::Depth(int32 Index) const
{
	return FMath::Max(0.f, SignedDepth(Index));
}
