// P314: the city's streets and buildings, from MACityStreets' streets and typed slots: the streets become road segments
// inside the crop; the military's and the farms' buildings stand here, the slots' in MACityGenPlace.cpp.
#include "MACityGenInternal.h"

namespace MACityGenDetail
{
	namespace
	{
		const double CurbM = 1.8;

		bool IsMajor(const FString& Kind) { return Kind == TEXT("highway") || Kind == TEXT("main"); }

		int32 TierOf(const FString& Kind)
		{
			if (IsMajor(Kind)) return 2;
			return Kind == TEXT("residential") || Kind == TEXT("suburbs") ? 4 : 3;
		}

		/** Douglas-Peucker that keeps the marked points, so a street that ends on another still meets it. */
		void Simplify(const TArray<FVector2D>& P, TArray<uint8>& Keep, int32 A, int32 B, double Tolerance)
		{
			int32 Worst = INDEX_NONE;
			double Off = Tolerance;
			for (int32 I = A + 1; I < B; ++I)
			{
				const double D = PointSegment(P[I], P[A], P[B]);
				if (D > Off)
				{
					Off = D;
					Worst = I;
				}
			}
			if (Worst == INDEX_NONE) return;
			Keep[Worst] = 1;
			Simplify(P, Keep, A, Worst, Tolerance);
			Simplify(P, Keep, Worst, B, Tolerance);
		}
	}

	// ------------------------------------------------------------------ streets

	void FRollCity::BuildStreets()
	{
		Town = MACityStreets::Grow(World);
		StreetRoads.Reset();
		StreetRoads.SetNum(Town.Streets.Num());

		// points two streets share must survive simplifying; a street that stops just short of another is run onto it
		auto Key = [](const FVector2D& P) { return FIntPoint(FMath::RoundToInt32(P.X * 100.0), FMath::RoundToInt32(P.Y * 100.0)); };
		TMap<FIntPoint, TArray<int32>> Points; // 16 m buckets: street, point
		for (int32 S = 0; S < Town.Streets.Num(); ++S)
		{
			for (const FVector2D& P : Town.Streets[S].Points)
			{
				Points.FindOrAdd(FIntPoint(FMath::FloorToInt32(P.X / 16.0), FMath::FloorToInt32(P.Y / 16.0)))
					.Add(S * 4096 + (int32)(&P - Town.Streets[S].Points.GetData()));
			}
		}
		for (int32 S = 0; S < Town.Streets.Num(); ++S)
		{
			TArray<FVector2D>& Line = Town.Streets[S].Points;
			for (int32 End = 0; End < 2; ++End)
			{
				const FVector2D P = End == 0 ? Line[0] : Line.Last();
				double Best = 7.0;
				FVector2D To = P;
				for (int32 Dx = -1; Dx <= 1; ++Dx)
				{
					for (int32 Dy = -1; Dy <= 1; ++Dy)
					{
						const TArray<int32>* List = Points.Find(FIntPoint(FMath::FloorToInt32(P.X / 16.0) + Dx, FMath::FloorToInt32(P.Y / 16.0) + Dy));
						if (!List) continue;
						for (int32 Code : *List)
						{
							if (Code / 4096 == S) continue;
							const FVector2D Q = Town.Streets[Code / 4096].Points[Code % 4096];
							if (Dist(P, Q) < Best)
							{
								Best = Dist(P, Q);
								To = Q;
							}
						}
					}
				}
				if (To != P && Best > 0.05)
				{
					if (End == 0) Line.Insert(To, 0);
					else Line.Add(To);
				}
			}
		}
		TMap<FIntPoint, int32> Uses;
		for (const MACityStreets::FStreet& S : Town.Streets)
		{
			for (const FVector2D& P : S.Points) Uses.FindOrAdd(Key(P))++;
		}

		for (int32 S = 0; S < Town.Streets.Num(); ++S)
		{
			const MACityStreets::FStreet& Street = Town.Streets[S];
			const TArray<FVector2D>& Line = Street.Points;
			if (Line.Num() < 2) continue;
			TArray<uint8> Keep;
			Keep.SetNumZeroed(Line.Num());
			Keep[0] = Keep.Last() = 1;
			for (int32 K = 0; K < Line.Num(); ++K)
			{
				if (Uses[Key(Line[K])] > 1) Keep[K] = 1;
			}
			for (const TPair<FVector2D, FVector2D>& Span : Street.Bridges)
			{
				for (const FVector2D& E : {Span.Key, Span.Value})
				{
					int32 Near = 0;
					for (int32 K = 1; K < Line.Num(); ++K)
					{
						if (Dist(Line[K], E) < Dist(Line[Near], E)) Near = K;
					}
					Keep[Near] = 1;
				}
			}
			for (int32 A = 0, B = 1; B < Line.Num(); ++B)
			{
				if (!Keep[B]) continue;
				Simplify(Line, Keep, A, B, 0.35);
				A = B;
			}

			double Along = 0.0;
			int32 Last = 0;
			for (int32 K = 1; K < Line.Num(); ++K)
			{
				if (!Keep[K]) continue;
				const FVector2D From = WorldToLocal(Line[Last]), To = WorldToLocal(Line[K]);
				Last = K;
				const double Length = Dist(From, To);
				FVector2D A, B;
				if (Length >= 0.5 && ClipSegment(From, To, GroundBounds, A, B) && Dist(A, B) >= 0.5)
				{
					const FVector2D Mid = (A + B) * 0.5;
					bool bBridge = false;
					for (const TPair<FVector2D, FVector2D>& Span : Street.Bridges)
					{
						bBridge |= PointSegment(Mid, WorldToLocal(Span.Key), WorldToLocal(Span.Value)) < 2.0;
					}
					FRoad R;
					R.Index = Roads.Num();
					R.Id = FString::Printf(TEXT("r_gen_%04d"), ++RoadSeq);
					const FString Sid = SettlementAt(Mid);
					R.Settlement = Sid.IsEmpty() ? Settlements[TargetIdx].Id : Sid;
					R.Tier = TierOf(Street.Kind);
					FString Town_ = Settlements[TargetIdx].Name;
					for (const FSettlementOut& O : Settlements)
					{
						if (O.Id == R.Settlement) Town_ = O.Name;
					}
					R.Name = Street.Kind == TEXT("highway") ? FString(TEXT("Highway"))
						: Street.Kind == TEXT("main") ? FString(TEXT("Main Road"))
						: FString::Printf(TEXT("%s %s"), *Town_, R.Tier == 4 ? TEXT("Lane") : TEXT("Street"));
					R.A = FVector2D(R2(A.X), R2(A.Y));
					R.B = FVector2D(R2(B.X), R2(B.Y));
					R.RoadW = Street.WidthM;
					R.CurbW = !IsMajor(Street.Kind) || InUrbanCell(Mid) ? CurbM : 0.0;
					R.Kind = TEXT("asphalt");
					R.WorldRoad = FString::Printf(TEXT("st_%d"), S);
					R.WorldClass = IsMajor(Street.Kind) ? Street.Kind : FString();
					R.WorldDistrict = DistrictAt(Mid);
					R.bBridge = bBridge;
					R.Street = S;
					R.Along = Along;
					const int32 Idx = Roads.Add(R);
					RoadIndex.Add(Idx, BBoxOfTwo(R.A, R.B, R.RoadW / 2.0 + R.CurbW));
					StreetRoads[S].Add(Idx);
				}
				Along += Length;
			}
		}
	}

	/** The middle of the downtown's blocks, where its buildings are thickest; a town without one has its centre
	 *  (which on a port is down on the waterfront). */
	FVector2D FRollCity::Heart() const
	{
		const FVector2D Centre = WorldToLocal(Settlements[TargetIdx].Centre);
		TArray<FVector2D> Downtown;
		for (const MACityStreets::FSlot& S : Town.Slots)
		{
			const FVector2D P = WorldToLocal((S.Corners[0] + S.Corners[2]) * 0.5);
			if (S.District == TEXT("downtown") && Dist(P, Centre) < 1500.0) Downtown.Add(P);
		}
		FVector2D Best = Centre;
		int32 Most = 0;
		for (const FVector2D& P : Downtown)
		{
			int32 Count = 0;
			for (const FVector2D& Q : Downtown) Count += Dist(P, Q) < 200.0 ? 1 : 0;
			if (Count > Most)
			{
				Most = Count;
				Best = P;
			}
		}
		return Best;
	}

	bool FRollCity::PromoteMainStreet()
	{
		// the street with the most of itself round the town's heart, a downtown one by preference
		const FVector2D Center = Heart();
		const double Reach = 250.0;
		int32 Best = INDEX_NONE;
		double BestScore = 0.0;
		for (int32 S = 0; S < Town.Streets.Num(); ++S)
		{
			double Length = 0.0, Close = 1e9;
			for (int32 I : StreetRoads[S])
			{
				const FRoad& R = Roads[I];
				Close = FMath::Min(Close, PointSegment(Center, R.A, R.B));
				if (Dist((R.A + R.B) * 0.5, Center) < Reach && !R.bBridge) Length += Dist(R.A, R.B);
			}
			if (Length < 60.0) continue;
			const FString& Kind = Town.Streets[S].Kind;
			const double Score = Length * (Kind == TEXT("downtown") ? 1.5 : IsMajor(Kind) ? 0.7 : 1.0) - Close;
			if (Best == INDEX_NONE || Score > BestScore)
			{
				Best = S;
				BestScore = Score;
			}
		}
		if (Best == INDEX_NONE) return false;
		bool bAny = false;
		for (int32 I : StreetRoads[Best])
		{
			FRoad& R = Roads[I];
			if (Dist((R.A + R.B) * 0.5, Center) < Reach)
			{
				R.Tier = 1;
				R.Name = TEXT("Central Spine");
				R.bMainStreet = true;
				bAny = true;
			}
		}
		return bAny;
	}

	// ------------------------------------------------------------------ lots

	bool FRollCity::BuildLots(FString& OutError)
	{
		UsedIds.Reset();
		// every library building is an archetype, not only one per role: a town of this size would repeat itself
		for (const FLibraryEntry& E : Library.Entries)
		{
			if (!ArchIndex.Contains(E.Id))
			{
				ArchIndex.Add(E.Id, Archetypes.Num());
				Archetypes.Add(E.Spec);
			}
			// a shell rebuilt for a business is that business, not the block it was
			const bool bBusiness = E.bHasProgram && (E.Program == TEXT("burger") || E.Program == TEXT("pizza") || E.Program == TEXT("convenience"));
			RoleOf.Add(E.Id, bBusiness ? E.Program : E.Role);
			if (!RoleToArch.Contains(RoleOf[E.Id]))
			{
				RolePairs.Emplace(RoleOf[E.Id], E.Id);
				RoleToArch.Add(RoleOf[E.Id], E.Id);
			}
		}

		const FVector2D Center = Heart();
		bool bSpawn = false;
		double Near = 0.0;
		for (const FRoad& R : Roads)
		{
			if (!R.bMainStreet || R.bBridge) continue;
			const FVector2D U = (R.B - R.A) / Dist(R.A, R.B);
			const double T = FMath::Clamp(FVector2D::DotProduct(Center - R.A, U), 0.0, Dist(R.A, R.B));
			const FVector2D P = R.A + U * T;
			if (WaterCharAt(P) == TEXT(".") && (!bSpawn || Dist(P, Center) < Near))
			{
				bSpawn = true;
				Near = Dist(P, Center);
				SpawnAt = FVector(R2(P.X), RoadY, R2(P.Y));
				SpawnFacing = FVector2D(R2(U.X), R2(U.Y));
			}
		}
		if (!bSpawn)
		{
			OutError = FString::Printf(TEXT("city %d: no Central Spine road"), Seed);
			return false;
		}

		if (bHasMilitaryPad)
		{
			struct FMilRole { const TCHAR* Label; const TCHAR* Key; };
			static const FMilRole MilRoles[4] = {
				{TEXT("MILITARY HQ"), TEXT("military_hq")}, {TEXT("ARMORY"), TEXT("armory")},
				{TEXT("BARRACKS 1"), TEXT("barracks")}, {TEXT("BARRACKS 2"), TEXT("barracks")}};
			TArray<int32> MilRoads;
			for (int32 I = 0; I < Roads.Num(); ++I)
			{
				if (Roads[I].bMilitaryAccess || Roads[I].bMilitaryParade) MilRoads.Add(I);
			}
			for (int32 K = 0; K < 4; ++K)
			{
				const FVector2D Target = K < MilitaryCandidates.Num() ? MilitaryCandidates[K] : Center;
				const FString Key = MilRoles[K].Key;
				const FString LotId = UniqueId(Key == TEXT("barracks")
					? FString::Printf(TEXT("prov_military_%s_%d"), *Key, K + 1)
					: FString::Printf(TEXT("prov_military_%s"), *Key));
				TArray<FString> Needs;
				ProvisionExtra(TEXT("military"), MilRoles[K].Label, Needs);
				FString Err;
				if (!Search(RoleToArch.FindRef(Key), Target, MilRoads, LotId, true, TEXT("military"), MilRoles[K].Label, Needs,
					false, true, nullptr, false, 80.0, false, nullptr, Err))
				{
					Gaps.Add(FString::Printf(TEXT("military provision %s could not be placed inside the compound"), MilRoles[K].Label));
				}
			}
		}

		// farmsteads from the rolled farm fields
		{
			TArray<int32> FarmOrder;
			for (int32 I = 0; I < FarmSteads.Num(); ++I) FarmOrder.Add(I);
			FarmOrder.StableSort([this](int32 IA, int32 IB)
			{
				const int32 C = FarmSteads[IA].Id.Compare(FarmSteads[IB].Id, ESearchCase::CaseSensitive);
				if (C != 0) return C < 0;
				return FarmSteads[IA].At.X < FarmSteads[IB].At.X;
			});
			int32 FarmN = 0;
			for (int32 FI : FarmOrder)
			{
				const FFarmStead& Fs = FarmSteads[FI];
				++FarmN;
				const FString LotId = UniqueId(FString::Printf(TEXT("prov_farmstead_%d"), FarmN));
				TArray<int32> Beside;
				for (int32 RI : RoadIndex.Near(BBoxOfPoint(Fs.At, 180.0)))
				{
					if (PointSegment(Fs.At, Roads[RI].A, Roads[RI].B) < 180.0) Beside.Add(RI);
				}
				if (Beside.Num() == 0)
				{
					for (int32 I = 0; I < Roads.Num(); ++I)
					{
						if (Roads[I].bFarmTrack) Beside.Add(I);
					}
				}
				const TArray<FVector2D> Within = InsetPoly(Farms[Fs.FarmIndex].Polygon, 2.5);
				const FString Label = FString::Printf(TEXT("FARM %d"), FarmN);
				// the farmhouse, then its barn when the yard has room for both
				const FString* House = RoleToArch.Find(TEXT("farmhouse"));
				const FString* Barn = RoleToArch.Find(TEXT("farm_barn"));
				if (!House) House = RoleToArch.Find(TEXT("house_c"));
				if (!Barn) Barn = RoleToArch.Find(TEXT("barn"));
				FString Err;
				auto Stands = [&](const FString* Kind, const FString& Id, bool bProvision, double MaxOff)
				{
					return Kind && Beside.Num() > 0 && Search(*Kind, Fs.At, Beside, Id, bProvision, bProvision ? TEXT("farmstead") : FString(),
						bProvision ? Label : FString(), bProvision ? FarmNeeds() : TArray<FString>(), false, false, &Within, false, MaxOff, false, nullptr, Err);
				};
				if (Stands(House, LotId, true, 120.0))
				{
					Stands(Barn, UniqueId(FString::Printf(TEXT("farm_barn_%d"), FarmN)), false, 60.0);
				}
				else if (!Stands(Barn, LotId, true, 120.0))
				{
					Gaps.Add(FString::Printf(TEXT("farmstead %s: no room inside its field"), *LotId));
				}
			}
		}

		// the slots inside the crop, the nearest the spawn first
		const FVector2D Spawn2D(SpawnAt.X, SpawnAt.Z);
		auto CentreOf = [this](const MACityStreets::FSlot& S)
		{
			return WorldToLocal((S.Corners[0] + S.Corners[1] + S.Corners[2] + S.Corners[3]) * 0.25);
		};
		TArray<int32> Order;
		for (int32 I = 0; I < Town.Slots.Num(); ++I)
		{
			bool bInside = StreetRoads[Town.Slots[I].Street].Num() > 0;
			for (const FVector2D& C : Town.Slots[I].Corners)
			{
				const FVector2D P = WorldToLocal(C);
				bInside &= MinX + 3.0 < P.X && P.X < MaxX - 3.0 && MinZ + 3.0 < P.Y && P.Y < MaxZ - 3.0;
			}
			if (bInside) Order.Add(I);
		}
		Order.StableSort([&](int32 A, int32 B) { return Dist(CentreOf(Town.Slots[A]), Spawn2D) < Dist(CentreOf(Town.Slots[B]), Spawn2D); });

		FillSlots(Order);

		// each harbour gets its warehouse
		int32 Harbours = 0;
		for (const FMAWorldPoiOut& P : World.Pois)
		{
			if (P.Type != TEXT("harbour_port")) continue;
			const FVector2D At = WorldToLocal(P.At);
			int32 Best = INDEX_NONE;
			for (int32 I = 0; I < Lots.Num(); ++I)
			{
				if (Lots[I].bHasProvision || (RoleOfArch(Lots[I].Arch) != TEXT("warehouse") && RoleOfArch(Lots[I].Arch) != TEXT("depot")) || Dist(Lots[I].Centre, At) > 900.0) continue;
				if (Best == INDEX_NONE || Dist(Lots[I].Centre, At) < Dist(Lots[Best].Centre, At)) Best = I;
			}
			if (Best == INDEX_NONE) continue;
			FLot& L = Lots[Best];
			L.bHasProvision = true;
			L.ProvisionRole = TEXT("harbour_warehouse");
			L.ProvisionLabel = FString::Printf(TEXT("HARBOUR %d"), ++Harbours);
			ProvisionExtra(L.ProvisionRole, L.ProvisionLabel, L.ProvisionNeeds);
		}
		Notes.Add(FString::Printf(TEXT("streets: %d over the world, %d slots, %d in this crop, %d buildings"),
			Town.Streets.Num(), Town.Slots.Num(), Order.Num(), Lots.Num()));
		return true;
	}
}
