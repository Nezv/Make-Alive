#include "City/Generate/MACityCoastGen.h"

#include "City/Generate/MACityLayout.h"

#include <initializer_list>

namespace
{
	constexpr double kSampleStepM = 12.0;
	constexpr double kBankOutsetM = 1.5;

	constexpr double kBridgeRadiusM = 14.0;
	constexpr double kPromenadeDistM = 80.0;
	constexpr double kPromenadeDenseDistM = 65.0;
	constexpr double kPromenadeDenseHeightM = 8.0;
	constexpr double kQuayDistM = 80.0;
	constexpr double kParkDistM = 85.0;

	enum class ECoastKind : uint8
	{
		WildBank = 0,
		ParkBank,
		Quay,
		Promenade,
		BridgeAbutment
	};

	const TCHAR* CoastTypeName(ECoastKind Kind)
	{
		switch (Kind)
		{
		case ECoastKind::BridgeAbutment: return TEXT("bridge_abutment");
		case ECoastKind::Promenade:      return TEXT("promenade");
		case ECoastKind::Quay:           return TEXT("quay");
		case ECoastKind::ParkBank:       return TEXT("park_bank");
		default:                         return TEXT("wild_bank");
		}
	}

	double CoastWidthM(ECoastKind Kind)
	{
		switch (Kind)
		{
		case ECoastKind::BridgeAbutment: return 7.0;
		case ECoastKind::Promenade:      return 9.0;
		case ECoastKind::Quay:           return 8.0;
		case ECoastKind::ParkBank:       return 4.5;
		default:                         return 0.0;
		}
	}

	FORCEINLINE int64 CellKey(int32 Ix, int32 Iz)
	{
		return (static_cast<int64>(Ix) << 32) ^ static_cast<int64>(static_cast<uint32>(Iz));
	}

	struct FSpatialGrid
	{
		double CellSize = 40.0;
		TMap<int64, TArray<int32>> Cells;

		explicit FSpatialGrid(double InCellSize) : CellSize(FMath::Max(1.0, InCellSize)) {}

		void AddBox(const FVector2D& MinP, const FVector2D& MaxP, int32 Id)
		{
			const int32 X0 = FMath::FloorToInt32(MinP.X / CellSize);
			const int32 X1 = FMath::FloorToInt32(MaxP.X / CellSize);
			const int32 Z0 = FMath::FloorToInt32(MinP.Y / CellSize);
			const int32 Z1 = FMath::FloorToInt32(MaxP.Y / CellSize);
			for (int32 Ix = X0; Ix <= X1; ++Ix)
			{
				for (int32 Iz = Z0; Iz <= Z1; ++Iz)
				{
					Cells.FindOrAdd(CellKey(Ix, Iz)).Add(Id);
				}
			}
		}

		template <typename Fn>
		void QueryBox(const FVector2D& MinP, const FVector2D& MaxP, Fn&& Visitor) const
		{
			const int32 X0 = FMath::FloorToInt32(MinP.X / CellSize);
			const int32 X1 = FMath::FloorToInt32(MaxP.X / CellSize);
			const int32 Z0 = FMath::FloorToInt32(MinP.Y / CellSize);
			const int32 Z1 = FMath::FloorToInt32(MaxP.Y / CellSize);
			for (int32 Ix = X0; Ix <= X1; ++Ix)
			{
				for (int32 Iz = Z0; Iz <= Z1; ++Iz)
				{
					if (const TArray<int32>* Bucket = Cells.Find(CellKey(Ix, Iz)))
					{
						for (int32 Id : *Bucket)
						{
							Visitor(Id);
						}
					}
				}
			}
		}
	};

	struct FBuildingInfo
	{
		FVector2D Center = FVector2D::ZeroVector;
		double RadiusM = 0.0;
		double HeightM = 0.0;
		FString DistrictLabel;
		bool bPromenadeDistrict = false;
		bool bQuayDistrict = false;
		bool bParkDistrict = false;
	};

	bool ContainsAny(const FString& Lower, std::initializer_list<const TCHAR*> Keywords)
	{
		if (Lower.IsEmpty())
		{
			return false;
		}
		for (const TCHAR* Kw : Keywords)
		{
			if (Lower.Contains(Kw))
			{
				return true;
			}
		}
		return false;
	}

	bool IsGreenswardPlaza(const FString& Kind)
	{
		const FString K = Kind.ToLower();
		return ContainsAny(K, {
			TEXT("greensward"), TEXT("green"), TEXT("park"), TEXT("garden"),
			TEXT("lawn"), TEXT("grass"), TEXT("meadow"), TEXT("commons")
		});
	}

	double PointSegDistSq(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		const FVector2D AB = B - A;
		const double LenSq = AB.SizeSquared();
		if (LenSq <= 1e-12)
		{
			return (P - A).SizeSquared();
		}
		const double T = FMath::Clamp(FVector2D::DotProduct(P - A, AB) / LenSq, 0.0, 1.0);
		return (P - (A + AB * T)).SizeSquared();
	}

	bool PointInPoly(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		const int32 N = Poly.Num();
		if (N < 3)
		{
			return false;
		}
		bool bInside = false;
		for (int32 I = 0, J = N - 1; I < N; J = I++)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[J];
			if ((A.Y > P.Y) != (B.Y > P.Y))
			{
				const double XInt = A.X + (P.Y - A.Y) * (B.X - A.X) / (B.Y - A.Y);
				if (P.X < XInt)
				{
					bInside = !bInside;
				}
			}
		}
		return bInside;
	}

	double PointToPolyDist(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		const int32 N = Poly.Num();
		if (N == 0)
		{
			return TNumericLimits<double>::Max();
		}
		if (N >= 3 && PointInPoly(P, Poly))
		{
			return 0.0;
		}
		double BestSq = TNumericLimits<double>::Max();
		for (int32 I = 0; I < N; ++I)
		{
			BestSq = FMath::Min(BestSq, PointSegDistSq(P, Poly[I], Poly[(I + 1) % N]));
		}
		return FMath::Sqrt(BestSq);
	}

	struct FSamplePt
	{
		FVector2D Pos = FVector2D::ZeroVector;
		double WidthM = 0.0;
	};

	void ResampleRiver(const FMACityRiver& River, TArray<FSamplePt>& OutSamples)
	{
		OutSamples.Reset();
		const int32 N = River.Points.Num();
		if (N < 2)
		{
			return;
		}

		TArray<double> CumLen;
		CumLen.SetNum(N);
		CumLen[0] = 0.0;
		for (int32 I = 1; I < N; ++I)
		{
			CumLen[I] = CumLen[I - 1] + FVector2D::Distance(River.Points[I - 1], River.Points[I]);
		}
		const double TotalLen = CumLen.Last();
		if (TotalLen < 1.0)
		{
			return;
		}

		auto WidthAt = [&](int32 Idx) -> double
		{
			return River.WidthsM.IsValidIndex(Idx) ? FMath::Max(2.0, River.WidthsM[Idx]) : 14.0;
		};

		const int32 Steps = FMath::Max(1, FMath::CeilToInt32(TotalLen / kSampleStepM));
		OutSamples.Reserve(Steps + 1);

		int32 SegIdx = 0;
		for (int32 S = 0; S <= Steps; ++S)
		{
			const double Dist = (S == Steps) ? TotalLen : (TotalLen * (static_cast<double>(S) / static_cast<double>(Steps)));
			while (SegIdx + 1 < N - 1 && CumLen[SegIdx + 1] < Dist)
			{
				++SegIdx;
			}
			const double SegLen = CumLen[SegIdx + 1] - CumLen[SegIdx];
			const double T = (SegLen > 1e-6) ? FMath::Clamp((Dist - CumLen[SegIdx]) / SegLen, 0.0, 1.0) : 0.0;

			FSamplePt Pt;
			Pt.Pos = FMath::Lerp(River.Points[SegIdx], River.Points[SegIdx + 1], T);
			Pt.WidthM = FMath::Lerp(WidthAt(SegIdx), WidthAt(SegIdx + 1), T);
			OutSamples.Add(Pt);
		}
	}
}

void MACityCoastGen::Build(FMACityLayout& Layout)
{
	Layout.CoastSegments.Reset();

	if (Layout.Rivers.Num() == 0)
	{
		UE_LOG(LogTemp, Display,
			TEXT("CITYGEN coast: segments=0 (promenade=0 park_bank=0 quay=0 bridge_abutment=0 wild_bank=0)"));
		return;
	}

	const bool bHasBounds = (Layout.Ground.MaxM.X > Layout.Ground.MinM.X)
		&& (Layout.Ground.MaxM.Y > Layout.Ground.MinM.Y);

	// 1. Index buildings for fast proximity classification.
	TArray<FBuildingInfo> Buildings;
	Buildings.Reserve(Layout.Buildings.Num());
	FSpatialGrid BuildingGrid(45.0);

	for (const FMACityBuilding& B : Layout.Buildings)
	{
		FBuildingInfo Info;
		Info.HeightM = B.HeightM;
		if (B.Footprint.Num() > 0)
		{
			FVector2D Sum = FVector2D::ZeroVector;
			for (const FVector2D& V : B.Footprint)
			{
				Sum += V;
			}
			Info.Center = Sum / static_cast<double>(B.Footprint.Num());
			double MaxRSq = 0.0;
			for (const FVector2D& V : B.Footprint)
			{
				MaxRSq = FMath::Max(MaxRSq, (V - Info.Center).SizeSquared());
			}
			Info.RadiusM = FMath::Sqrt(MaxRSq);
		}
		else
		{
			Info.Center = FVector2D(B.OriginM.X, B.OriginM.Z);
		}

		const FString DistL = B.District.ToLower();
		const FString WDistL = B.WorldDistrict.ToLower();
		Info.DistrictLabel = !B.District.IsEmpty() ? B.District : B.WorldDistrict;

		Info.bPromenadeDistrict = ContainsAny(DistL, { TEXT("downtown"), TEXT("old_town"), TEXT("commercial_strip"), TEXT("civic") })
			|| ContainsAny(WDistL, { TEXT("downtown"), TEXT("old_town"), TEXT("commercial_strip"), TEXT("civic") });
		Info.bQuayDistrict = ContainsAny(DistL, { TEXT("harbour"), TEXT("harbor"), TEXT("industrial") })
			|| ContainsAny(WDistL, { TEXT("harbour"), TEXT("harbor"), TEXT("industrial") });
		Info.bParkDistrict = ContainsAny(DistL, { TEXT("residential"), TEXT("suburbs") })
			|| ContainsAny(WDistL, { TEXT("residential"), TEXT("suburbs") });

		const int32 Id = Buildings.Add(MoveTemp(Info));
		const FVector2D Pad(Buildings[Id].RadiusM, Buildings[Id].RadiusM);
		BuildingGrid.AddBox(Buildings[Id].Center - Pad, Buildings[Id].Center + Pad, Id);
	}

	// 2. Index bridge road segments.
	TArray<int32> BridgeRoadIds;
	FSpatialGrid BridgeGrid(30.0);
	for (int32 I = 0; I < Layout.Roads.Num(); ++I)
	{
		const FMACityRoad& R = Layout.Roads[I];
		if (!R.bBridge)
		{
			continue;
		}
		BridgeRoadIds.Add(I);
		const FVector2D MinP(FMath::Min(R.A.X, R.B.X), FMath::Min(R.A.Y, R.B.Y));
		const FVector2D MaxP(FMath::Max(R.A.X, R.B.X), FMath::Max(R.A.Y, R.B.Y));
		BridgeGrid.AddBox(MinP, MaxP, I);
	}

	// 3. Index greensward plazas.
	TArray<int32> GreenPlazaIds;
	TArray<FBox2D> GreenPlazaBoxes;
	FSpatialGrid GreenGrid(45.0);
	for (int32 I = 0; I < Layout.Plazas.Num(); ++I)
	{
		const FMACityPlaza& Pl = Layout.Plazas[I];
		if (Pl.Polygon.Num() < 3 || !IsGreenswardPlaza(Pl.Kind))
		{
			continue;
		}
		const FBox2D Box(Pl.Polygon);
		const int32 Entry = GreenPlazaIds.Add(I);
		GreenPlazaBoxes.Add(Box);
		GreenGrid.AddBox(Box.Min, Box.Max, Entry);
	}

	// Scratch set for deduplicated grid queries.
	TSet<int32> Seen;
	const double MaxBldgSearchM = FMath::Max(kPromenadeDistM, FMath::Max(kQuayDistM, kParkDistM));
	const FVector2D BldgPad(MaxBldgSearchM, MaxBldgSearchM);
	const FVector2D BridgePad(kBridgeRadiusM, kBridgeRadiusM);
	const FVector2D GreenPad(kParkDistM, kParkDistM);

	auto ClassifyPoint = [&](const FVector2D& P, FString& OutDistrict) -> ECoastKind
	{
		OutDistrict.Empty();

		// Priority 1: bridge_abutment
		bool bNearBridge = false;
		const double BridgeSq = kBridgeRadiusM * kBridgeRadiusM;
		BridgeGrid.QueryBox(P - BridgePad, P + BridgePad, [&](int32 RoadIdx)
		{
			if (bNearBridge)
			{
				return;
			}
			const FMACityRoad& R = Layout.Roads[RoadIdx];
			if (PointSegDistSq(P, R.A, R.B) <= BridgeSq)
			{
				bNearBridge = true;
			}
		});
		if (bNearBridge)
		{
			return ECoastKind::BridgeAbutment;
		}

		// Single spatial query over buildings for promenade / quay / park_bank.
		Seen.Reset();
		bool bPromenadeDist = false;
		bool bQuayDist = false;
		bool bParkDist = false;
		int32 DenseCount = 0;
		bool bDenseHasTall = false;
		double BestDist = TNumericLimits<double>::Max();

		BuildingGrid.QueryBox(P - BldgPad, P + BldgPad, [&](int32 BldgIdx)
		{
			if (Seen.Contains(BldgIdx))
			{
				return;
			}
			Seen.Add(BldgIdx);
			const FBuildingInfo& B = Buildings[BldgIdx];
			const double Dist = FMath::Max(0.0, FVector2D::Distance(P, B.Center) - B.RadiusM);

			if (Dist <= kPromenadeDistM && B.bPromenadeDistrict)
			{
				bPromenadeDist = true;
			}
			if (Dist <= kPromenadeDenseDistM)
			{
				++DenseCount;
				if (B.HeightM >= kPromenadeDenseHeightM)
				{
					bDenseHasTall = true;
				}
			}
			if (Dist <= kQuayDistM && B.bQuayDistrict)
			{
				bQuayDist = true;
			}
			if (Dist <= kParkDistM && B.bParkDistrict)
			{
				bParkDist = true;
			}
			if (Dist < BestDist && !B.DistrictLabel.IsEmpty())
			{
				BestDist = Dist;
				OutDistrict = B.DistrictLabel;
			}
		});

		// Priority 2: promenade
		if (bPromenadeDist || (DenseCount >= 2 && bDenseHasTall))
		{
			return ECoastKind::Promenade;
		}

		// Priority 3: quay
		if (bQuayDist)
		{
			return ECoastKind::Quay;
		}

		// Priority 4: park_bank (residential/suburbs or greensward plaza)
		if (bParkDist)
		{
			return ECoastKind::ParkBank;
		}

		bool bNearGreen = false;
		Seen.Reset();
		GreenGrid.QueryBox(P - GreenPad, P + GreenPad, [&](int32 EntryIdx)
		{
			if (bNearGreen || Seen.Contains(EntryIdx))
			{
				return;
			}
			Seen.Add(EntryIdx);
			const FBox2D& Box = GreenPlazaBoxes[EntryIdx];
			if (P.X < Box.Min.X - kParkDistM || P.X > Box.Max.X + kParkDistM
				|| P.Y < Box.Min.Y - kParkDistM || P.Y > Box.Max.Y + kParkDistM)
			{
				return;
			}
			const int32 PlazaIdx = GreenPlazaIds[EntryIdx];
			if (PointToPolyDist(P, Layout.Plazas[PlazaIdx].Polygon) <= kParkDistM)
			{
				bNearGreen = true;
			}
		});
		if (bNearGreen)
		{
			return ECoastKind::ParkBank;
		}

		// Priority 5: wild_bank (outside city — clear district label)
		OutDistrict.Empty();
		return ECoastKind::WildBank;
	};

	int32 CountPromenade = 0;
	int32 CountPark = 0;
	int32 CountQuay = 0;
	int32 CountBridge = 0;
	int32 CountWild = 0;

	TArray<FSamplePt> Samples;
	TArray<FVector2D> Tangents;
	TArray<FVector2D> BankPts;
	TArray<FVector2D> LandNorms;
	TArray<ECoastKind> Kinds;
	TArray<FString> Districts;

	for (int32 RiverIdx = 0; RiverIdx < Layout.Rivers.Num(); ++RiverIdx)
	{
		const FMACityRiver& River = Layout.Rivers[RiverIdx];
		ResampleRiver(River, Samples);
		const int32 NS = Samples.Num();
		if (NS < 2)
		{
			continue;
		}

		const FString RiverTag = River.Id.IsEmpty() ? FString::Printf(TEXT("river_%d"), RiverIdx) : River.Id;

		Tangents.SetNum(NS);
		for (int32 I = 0; I < NS; ++I)
		{
			FVector2D Tan;
			if (I == 0)
			{
				Tan = Samples[1].Pos - Samples[0].Pos;
			}
			else if (I == NS - 1)
			{
				Tan = Samples[NS - 1].Pos - Samples[NS - 2].Pos;
			}
			else
			{
				Tan = Samples[I + 1].Pos - Samples[I - 1].Pos;
			}
			Tangents[I] = Tan.SizeSquared() > 1e-12 ? Tan.GetSafeNormal() : FVector2D(1.0, 0.0);
		}

		for (const int32 Side : { -1, 1 })
		{
			BankPts.SetNum(NS);
			LandNorms.SetNum(NS);
			Kinds.SetNum(NS);
			Districts.SetNum(NS);

			for (int32 I = 0; I < NS; ++I)
			{
				const FVector2D Normal = FVector2D(-Tangents[I].Y, Tangents[I].X) * static_cast<double>(Side);
				FVector2D BP = Samples[I].Pos + Normal * (Samples[I].WidthM * 0.5 + kBankOutsetM);
				if (bHasBounds)
				{
					BP.X = FMath::Clamp(BP.X, Layout.Ground.MinM.X, Layout.Ground.MaxM.X);
					BP.Y = FMath::Clamp(BP.Y, Layout.Ground.MinM.Y, Layout.Ground.MaxM.Y);
				}
				BankPts[I] = BP;
				LandNorms[I] = Normal;
				Kinds[I] = ClassifyPoint(BP, Districts[I]);
			}

			// Smooth isolated 1-sample blips.
			for (int32 I = 1; I + 1 < NS; ++I)
			{
				if (Kinds[I - 1] == Kinds[I + 1] && Kinds[I] != Kinds[I - 1])
				{
					Kinds[I] = Kinds[I - 1];
					Districts[I] = Districts[I - 1];
				}
			}

			// Merge contiguous runs of the same CoastType into Layout.CoastSegments.
			int32 RunIdx = 0;
			int32 Start = 0;
			while (Start < NS)
			{
				int32 End = Start;
				while (End + 1 < NS && Kinds[End + 1] == Kinds[Start])
				{
					++End;
				}

				// Share the boundary vertex with the following run so slabs meet seamlessly.
				const int32 LastVert = (End + 1 < NS) ? (End + 1) : End;
				if (LastVert > Start)
				{
					const ECoastKind Kind = Kinds[Start];
					FMACityCoastSegment Seg;
					Seg.Id = FString::Printf(TEXT("%s_%s_%d"), *RiverTag, (Side > 0) ? TEXT("R") : TEXT("L"), RunIdx++);
					Seg.CoastType = CoastTypeName(Kind);
					Seg.Side = Side;
					Seg.WidthM = CoastWidthM(Kind);

					for (int32 K = Start; K <= End; ++K)
					{
						if (!Districts[K].IsEmpty())
						{
							Seg.District = Districts[K];
							break;
						}
					}

					Seg.BankLine.Reserve(LastVert - Start + 1);
					Seg.LandNormals.Reserve(LastVert - Start + 1);
					for (int32 K = Start; K <= LastVert; ++K)
					{
						Seg.BankLine.Add(BankPts[K]);
						Seg.LandNormals.Add(LandNorms[K]);
					}

					Layout.CoastSegments.Add(MoveTemp(Seg));

					switch (Kind)
					{
					case ECoastKind::Promenade:      ++CountPromenade; break;
					case ECoastKind::ParkBank:       ++CountPark;      break;
					case ECoastKind::Quay:           ++CountQuay;      break;
					case ECoastKind::BridgeAbutment: ++CountBridge;    break;
					default:                         ++CountWild;      break;
					}
				}

				Start = End + 1;
			}
		}
	}

	UE_LOG(LogTemp, Display,
		TEXT("CITYGEN coast: segments=%d (promenade=%d park_bank=%d quay=%d bridge_abutment=%d wild_bank=%d)"),
		Layout.CoastSegments.Num(), CountPromenade, CountPark, CountQuay, CountBridge, CountWild);
}
