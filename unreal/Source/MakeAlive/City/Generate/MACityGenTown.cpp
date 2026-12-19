// P314: the city's streets and buildings, from MACityStreets' streets and typed slots: the streets become road segments
// inside the crop, and each slot gets a library building that fits it.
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

		// which buildings a district's slots take
		struct FPick
		{
			const TCHAR* Role;
			double Weight;
		};
		TArray<FPick> PoolFor(const FString& District)
		{
			if (District == TEXT("downtown")) return {{TEXT("tower_a"), 2}, {TEXT("tower_b"), 2}, {TEXT("slab"), 3}, {TEXT("walkup_c"), 3}, {TEXT("walkup_d"), 1}, {TEXT("walkup_a"), 1}};
			if (District == TEXT("old_town")) return {{TEXT("shop"), 3}, {TEXT("walkup_a"), 4}, {TEXT("walkup_b"), 3}};
			if (District == TEXT("residential")) return {{TEXT("walkup_b"), 3}, {TEXT("walkup_d"), 3}, {TEXT("walkup_a"), 1}, {TEXT("house_c"), 2}};
			if (District == TEXT("suburbs")) return {{TEXT("house_c"), 8}, {TEXT("walkup_b"), 1}, {TEXT("walkup_d"), 0.5}};
			if (District == TEXT("industrial")) return {{TEXT("warehouse"), 3}, {TEXT("barn"), 2}};
			if (District == TEXT("harbour")) return {{TEXT("warehouse"), 3}, {TEXT("barn"), 1}, {TEXT("walkup_c"), 1}, {TEXT("shop"), 1}};
			if (District == TEXT("commercial_strip")) return {{TEXT("supermarket"), 2}, {TEXT("shop"), 3}, {TEXT("walkup_c"), 2}, {TEXT("slab"), 1}};
			return {{TEXT("townhall"), 3}, {TEXT("walkup_d"), 1}, {TEXT("slab"), 1}}; // civic
		}

		/** Districts whose slots are paved edge to edge; the others keep grass round the building. */
		bool Paved(const FString& District)
		{
			return District == TEXT("downtown") || District == TEXT("old_town") || District == TEXT("industrial")
				|| District == TEXT("harbour") || District == TEXT("commercial_strip");
		}

		struct FFit
		{
			FString Id;
			double Cx = 0.0, W = 0.0, MinY = 0.0, MaxY = 0.0;
			double Shift() const { return FMath::Max(0.0, MinY - 0.8); } // how far the front yard runs over the slot's front
		};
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
				RoleOf.Add(E.Id, E.Role);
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
				FString Err, Err2;
				if (Beside.Num() == 0
					|| (!Search(RoleToArch.FindRef(FarmN % 2 == 1 ? TEXT("barn") : TEXT("house_c")), Fs.At, Beside, LotId, true,
							TEXT("farmstead"), Label, FarmNeeds(), false, false, &Within, false, 80.0, false, nullptr, Err)
						&& !Search(RoleToArch.FindRef(TEXT("house_c")), Fs.At, Beside, LotId, true, TEXT("farmstead"), Label,
							FarmNeeds(), false, false, &Within, false, 120.0, false, nullptr, Err2)))
				{
					Gaps.Add(FString::Printf(TEXT("farmstead %s: no room inside its field"), *LotId));
				}
			}
		}

		// every library building that may fill a slot, by role: businesses with their own signs come later
		TMap<FString, TArray<FFit>> ByRole;
		for (const FLibraryEntry& E : Library.Entries)
		{
			if (E.bHasProgram && (E.Program == TEXT("burger") || E.Program == TEXT("pizza") || E.Program == TEXT("convenience"))) continue;
			const FSpec& Sp = Arch(E.Id);
			if (Sp.Footprint.Num() < 3) continue;
			FFit F;
			F.Id = E.Id;
			double MinX2 = Sp.Footprint[0].X, MaxX2 = MinX2;
			F.MinY = F.MaxY = Sp.Footprint[0].Y;
			for (const FVector2D& P : Sp.Footprint)
			{
				MinX2 = FMath::Min(MinX2, P.X);
				MaxX2 = FMath::Max(MaxX2, P.X);
				F.MinY = FMath::Min(F.MinY, P.Y);
				F.MaxY = FMath::Max(F.MaxY, P.Y);
			}
			F.Cx = (MinX2 + MaxX2) / 2.0;
			F.W = MaxX2 - MinX2;
			ByRole.FindOrAdd(E.Role).Add(F);
		}

		struct FPlaceRole { const TCHAR* Type; const TCHAR* Key; const TCHAR* Role; const TCHAR* Label; bool bNumbered; };
		static const FPlaceRole PlaceRoles[] = {
			{TEXT("hospital"), TEXT("hospital"), TEXT("hospital"), TEXT("HOSPITAL"), false},
			{TEXT("police_station"), TEXT("police"), TEXT("police"), TEXT("POLICE"), true},
			{TEXT("fire_station"), TEXT("fire_station"), TEXT("fire_station"), TEXT("FIRE STATION"), false},
			{TEXT("school"), TEXT("school"), TEXT("school"), TEXT("SCHOOL"), true},
			{TEXT("supermarket"), TEXT("supermarket"), TEXT("supermarket"), TEXT("SUPERMARKET"), false},
			{TEXT("pharmacy"), TEXT("shop"), TEXT("pharmacy"), TEXT("PHARMACY"), false},
			{TEXT("gas_station"), TEXT("armory"), TEXT("gas_station"), TEXT("GAS"), false},
			{TEXT("mall"), TEXT("supermarket"), TEXT("mall"), TEXT("MALL"), false},
			{TEXT("church"), TEXT("townhall"), TEXT("church"), TEXT("CHURCH"), false},
		};

		// the slots inside the crop, the nearest the spawn first
		const FVector2D Spawn2D(SpawnAt.X, SpawnAt.Z);
		auto CentreOf = [this](const MACityStreets::FSlot& S)
		{
			return WorldToLocal((S.Corners[0] + S.Corners[1] + S.Corners[2] + S.Corners[3]) * 0.25);
		};
		TArray<int32> Order;
		for (int32 I = 0; I < Town.Slots.Num(); ++I)
		{
			bool bInside = true;
			for (const FVector2D& C : Town.Slots[I].Corners)
			{
				const FVector2D P = WorldToLocal(C);
				bInside &= MinX + 3.0 < P.X && P.X < MaxX - 3.0 && MinZ + 3.0 < P.Y && P.Y < MaxZ - 3.0;
			}
			if (bInside) Order.Add(I);
		}
		Order.StableSort([&](int32 A, int32 B) { return Dist(CentreOf(Town.Slots[A]), Spawn2D) < Dist(CentreOf(Town.Slots[B]), Spawn2D); });

		FMAPyRandom RngL(FString::Printf(TEXT("slots:%d"), Seed));
		TMap<FString, int32> Counters;
		TMap<int32, FString> Previous; // the last building of each street, not to repeat it next door
		int32 Empty = 0;
		for (int32 SlotIndex : Order)
		{
			const MACityStreets::FSlot& Slot = Town.Slots[SlotIndex];
			if (StreetRoads[Slot.Street].Num() == 0) continue;
			const FPlaceRole* Place = nullptr;
			if (Slot.Poi >= 0)
			{
				for (const FPlaceRole& P : PlaceRoles)
				{
					if (World.Pois[Slot.Poi].Type == P.Type) Place = &P;
				}
			}
			TArray<FPick> Pool = Place ? TArray<FPick>{{Place->Key, 1.0}} : PoolFor(Slot.District);

			// every candidate that fits the slot's depth, with the width its limit box needs
			struct FCand { FFit F; double Weight = 1.0; double Span = 0.0; };
			TArray<FCand> All;
			for (const FPick& P : Pool)
			{
				const TArray<FFit>* List = ByRole.Find(P.Role);
				if (!List) continue;
				for (const FFit& F : *List)
				{
					if (!(F.MaxY - F.Shift() <= Slot.DepthM + 1.5)) continue;
					double Pad = 0.0;
					FPlacement Dummy;
					ComputeLimitBox(Arch(F.Id), Dummy, Slot.District, Pad);
					const double Span = F.W + 2.0 * Pad;
					if (Place ? F.W > Slot.FrontM - 0.4 : Span > Slot.FrontM + 0.01) continue;
					FCand C;
					C.F = F;
					C.Weight = P.Weight;
					C.Span = Span;
					All.Add(C);
				}
			}
			if (All.Num() == 0)
			{
				if (Place)
				{
					Gaps.Add(FString::Printf(TEXT("town POI slot %d (%s): no building fits its depth/frontage"), SlotIndex, Place->Label));
				}
				++Empty;
				continue;
			}

			const FVector2D FrontMid = WorldToLocal((Slot.Corners[0] + Slot.Corners[1]) * 0.5);
			const FVector2D Along = Slot.Along, In = Slot.Inward;
			double Rot = R2(Degrees(std::atan2(-In.X, -In.Y)));
			if (Rot <= -180.0) Rot = R2(Rot + 360.0);
			const FVector2D Tl(std::cos(Radians(Rot)), -std::sin(Radians(Rot)));

			// try one building with its footprint centred U metres along the slot; fills G on success
			const double MinGap = (Slot.District == TEXT("downtown") || Slot.District == TEXT("old_town") || Slot.District == TEXT("commercial_strip")) ? 1.0 : 1.35;
			auto TryPlace = [&](const FCand& C, double Uc, FLot& G, int32& Road) -> bool
			{
				const FFit& F = C.F;
				const FVector2D At = FrontMid + Along * Uc;
				const FVector2D Origin = At - Tl * F.Cx - In * F.Shift();
				Road = StreetRoads[Slot.Street][0];
				for (int32 RI : StreetRoads[Slot.Street])
				{
					if (PointSegment(At, Roads[RI].A, Roads[RI].B) < PointSegment(At, Roads[Road].A, Roads[Road].B)) Road = RI;
				}
				FPlacement Pl;
				Pl.X = R2(Origin.X);
				Pl.Y = R2(-Origin.Y);
				Pl.Rot = Rot;
				Geometry(F.Id, Pl, Road, G);
				G.LimitBox = ComputeLimitBox(Arch(F.Id), Pl, Slot.District, G.LimitPadM);
				const TArray<FVector2D> Ground = RectPoly(At + In * (Slot.DepthM / 2.0), Along, C.Span, Slot.DepthM);
				if (HitsWater(G.FpPoly, 1.0) || HitsWater(G.LimitBox, 1.0)) return false;
				if (bHasMilitaryPad && PolyPolyDist(Ground, MilitaryPad) < 1.0) return false;
				for (int32 RI : RoadIndex.Near(BBoxOf(G.FpPoly, 8.0)))
				{
					if (PolySegDist(G.FpPoly, Roads[RI].A, Roads[RI].B) < Roads[RI].RoadW * 0.5 + Roads[RI].CurbW - 0.03) return false;
				}
				for (int32 Pz : PlazaIndex.Near(BBoxOf(G.LimitBox, 1.0)))
				{
					if (Overlaps(G.LimitBox, Plazas[Pz].Polygon)) return false;
				}
				for (int32 FI : FarmIndex.Near(BBoxOf(Ground, 1.0)))
				{
					if (Overlaps(Ground, Farms[FI].Polygon, 0.5)) return false;
				}
				for (int32 Pz : PlazaIndex.Near(BBoxOf(Ground, 1.0)))
				{
					if (Overlaps(G.FpPoly, Plazas[Pz].Polygon)) return false;
				}
				const TArray<int32> Near = LotIndex.Near(BBoxOf(G.LimitBox, 4.0));
				for (int32 LI : Near)
				{
					if (Overlaps(G.FpPoly, Lots[LI].FpPoly)) return false;
					if (PolyPolyDist(G.FpPoly, Lots[LI].FpPoly) < MinGap) return false;
					if (Overlaps(G.LimitBox, Lots[LI].LimitBox, 0.02)) return false;
				}
				if (!DoorClear(G, Near)) return false;
				// the new box must not swallow a neighbour's front-door clearance
				for (int32 LI : Near)
				{
					for (const FMACityDoor& D : Lots[LI].Fronts.Doors)
					{
						if (!D.bFront) continue;
						const FVector2D P(D.AtM.X, D.AtM.Z);
						const FVector2D Q0 = P + D.Normal * 0.1, Q1 = P + D.Normal * 2.5;
						if (Inside(Q0, G.LimitBox) || Inside(Q1, G.LimitBox)) return false;
						for (const FEdge& E : EdgesOf(G.LimitBox))
						{
							if (SegmentsCross(Q0, Q1, E.A, E.B)) return false;
						}
					}
				}
				G.LotPoly = G.LimitBox;
				G.Centre = FVector2D::ZeroVector;
				for (const FVector2D& P : G.FpPoly) G.Centre += P / (double)G.FpPoly.Num();
				return true;
			};

			auto Commit = [&](const FCand& C, FLot& G, int32 Road)
			{
				FString Id, Role, Label;
				TArray<FString> Needs;
				if (Place)
				{
					Role = Place->Role;
					const int32 Count = ++Counters.FindOrAdd(Role);
					Label = Place->bNumbered ? FString::Printf(TEXT("%s %d"), Place->Label, Count) : FString(Place->Label);
					Id = UniqueId(Count == 1 && !Place->bNumbered ? FString::Printf(TEXT("prov_%s"), Place->Type)
						: FString::Printf(TEXT("prov_%s_%d"), Place->Type, Count));
					ProvisionExtra(Role, Label, Needs);
				}
				else
				{
					Id = UniqueId(FString::Printf(TEXT("c%d_l%03d"), Seed, LotSeq++));
				}
				const FString Sid = SettlementAt(G.Centre);
				PlaceLot(G, Id, Roads[Road].bMainStreet, Place != nullptr, Role, Label, Needs, Sid.IsEmpty() ? Settlements[TargetIdx].Id : Sid);
				Previous.Add(Slot.Street, C.F.Id);
			};

			// a candidate order: a weighted random pick (not the last building of the street), then the narrower ones
			auto Order2 = [&](double Remaining) -> TArray<FCand>
			{
				TArray<FCand> Fit = All.FilterByPredicate([&](const FCand& C) { return C.Span <= Remaining + 0.01; });
				TArray<FCand> Out;
				if (Fit.Num() == 0) return Out;
				const FString Last = Previous.FindRef(Slot.Street);
				TArray<FCand> Fresh = Fit.FilterByPredicate([&](const FCand& C) { return C.F.Id != Last; });
				TArray<FCand>& From = Fresh.Num() > 0 ? Fresh : Fit;
				double Total = 0.0;
				for (const FCand& C : From) Total += C.Weight;
				double Roll = RngL.Uniform(0.0, Total);
				int32 K = 0;
				while (K + 1 < From.Num() && Roll > From[K].Weight) Roll -= From[K++].Weight;
				const FCand First = From[K];
				Out.Add(First);
				TArray<FCand> Rest = Fit.FilterByPredicate([&](const FCand& C) { return C.F.Id != First.F.Id && C.Span < First.Span; });
				Rest.StableSort([](const FCand& A, const FCand& B) { return A.Span > B.Span; });
				Out.Append(Rest);
				return Out;
			};

			int32 Placed = 0;
			if (Place)
			{
				for (const FCand& C : Order2(Slot.FrontM))
				{
					FLot G;
					int32 Road = 0;
					if (TryPlace(C, 0.0, G, Road))
					{
						Commit(C, G, Road);
						++Placed;
						break;
					}
				}
				if (Placed == 0)
				{
					Gaps.Add(FString::Printf(TEXT("town POI slot %d (%s): no building fits the free space"), SlotIndex, Place->Label));
				}
			}
			else
			{
				double U = -Slot.FrontM * 0.5;
				for (int32 Guard = 0; Guard < 200 && U < Slot.FrontM * 0.5; ++Guard)
				{
					const double Remaining = Slot.FrontM * 0.5 - U;
					bool bDone = false;
					for (const FCand& C : Order2(Remaining))
					{
						FLot G;
						int32 Road = 0;
						if (TryPlace(C, U + C.Span * 0.5, G, Road))
						{
							Commit(C, G, Road);
							++Placed;
							U += C.Span;
							bDone = true;
							break;
						}
					}
					if (!bDone) U += 1.0;
				}
			}
			if (Placed == 0) ++Empty;
		}

		// Pass 2: street-edge infill. Walk both sides of every urban asphalt road and drop compact buildings into
		// the faces, corners and gaps the slots left, with the same safety checks as the slots.
		{
			int32 Infill = 0;
			auto IsUrban = [](const FString& D)
			{
				return D == TEXT("downtown") || D == TEXT("old_town") || D == TEXT("commercial_strip") || D == TEXT("residential")
					|| D == TEXT("harbour") || D == TEXT("suburbs") || D == TEXT("civic") || D == TEXT("industrial");
			};
			for (const FRoad& R : Roads)
			{
				if (R.bBridge || R.bFarmTrack || R.Kind != TEXT("asphalt") || R.Street < 0) continue;
				const double Len = Dist(R.A, R.B);
				if (Len < 5.0) continue;
				const FVector2D Dir = (R.B - R.A) / Len;
				const double NearEdge = R.RoadW * 0.5 + R.CurbW + 0.35;
				for (int32 Side = -1; Side <= 1; Side += 2)
				{
					const FVector2D In(-Dir.Y * Side, Dir.X * Side);
					for (double T = 2.5; T < Len; T += 5.0)
					{
						const FVector2D At = R.A + Dir * T + In * NearEdge;
						if (!(MinX + 3.0 < At.X && At.X < MaxX - 3.0 && MinZ + 3.0 < At.Y && At.Y < MaxZ - 3.0)) continue;
						const FString District = DistrictAt(At + In * 8.0);
						if (!IsUrban(District)) continue;
						TArray<const FFit*> Cands;
						const bool bCivicOrInd = District == TEXT("civic") || District == TEXT("industrial");
						const double MaxW = bCivicOrInd ? 26.0 : 18.0;
						for (const FPick& P : PoolFor(District))
						{
							const TArray<FFit>* List = ByRole.Find(P.Role);
							if (!List) continue;
							for (const FFit& F : *List)
							{
								if (F.W <= MaxW) Cands.Add(&F);
							}
						}
						if (Cands.Num() == 0 && District == TEXT("civic"))
						{
							// fallback to compact compatible urban buildings when civic pool entries are wider than the gap
							for (const TCHAR* Role : {TEXT("walkup_d"), TEXT("walkup_c"), TEXT("walkup_b"), TEXT("shop")})
							{
								if (const TArray<FFit>* List = ByRole.Find(Role))
								{
									for (const FFit& F : *List)
									{
										if (F.W <= 18.0) Cands.Add(&F);
									}
								}
							}
						}
						if (Cands.Num() == 0 && District == TEXT("industrial"))
						{
							for (const FPick& P : PoolFor(District))
							{
								if (const TArray<FFit>* List = ByRole.Find(P.Role))
								{
									for (const FFit& F : *List) Cands.Add(&F);
								}
							}
						}
						if (Cands.Num() == 0) continue;
						double Rot = R2(Degrees(std::atan2(-In.X, -In.Y)));
						if (Rot <= -180.0) Rot = R2(Rot + 360.0);
						const FVector2D Tl(std::cos(Radians(Rot)), -std::sin(Radians(Rot)));
						const double MinGapI = (District == TEXT("downtown") || District == TEXT("old_town") || District == TEXT("commercial_strip")) ? 1.0 : 1.35;
						const int32 Tries = FMath::Min(bCivicOrInd ? 12 : 8, Cands.Num());
						for (int32 K = 0; K < Tries; ++K)
						{
							const int32 Pick = (int32)RngL.Uniform(0.0, (double)Cands.Num() - 0.001);
							const FFit& F = *Cands[FMath::Clamp(Pick, 0, Cands.Num() - 1)];
							const FVector2D Origin = At - Tl * F.Cx - In * F.Shift();
							FPlacement Pl;
							Pl.X = R2(Origin.X);
							Pl.Y = R2(-Origin.Y);
							Pl.Rot = Rot;
							FLot G;
							Geometry(F.Id, Pl, R.Index, G);
							G.LimitBox = ComputeLimitBox(Arch(F.Id), Pl, District, G.LimitPadM);
							if (HitsWater(G.FpPoly, 1.0) || HitsWater(G.LimitBox, 1.0)) continue;
							if (bHasMilitaryPad && PolyPolyDist(G.LimitBox, MilitaryPad) < 1.0) continue;
							bool bOk = true;
							for (int32 RI : RoadIndex.Near(BBoxOf(G.FpPoly, 8.0)))
							{
								if (PolySegDist(G.FpPoly, Roads[RI].A, Roads[RI].B) < Roads[RI].RoadW * 0.5 + Roads[RI].CurbW - 0.03) { bOk = false; break; }
							}
							if (!bOk) continue;
							for (int32 Pz : PlazaIndex.Near(BBoxOf(G.LimitBox, 1.0)))
							{
								if (Overlaps(G.LimitBox, Plazas[Pz].Polygon) || Overlaps(G.FpPoly, Plazas[Pz].Polygon)) { bOk = false; break; }
							}
							if (!bOk) continue;
							for (int32 FI : FarmIndex.Near(BBoxOf(G.LimitBox, 1.0)))
							{
								if (Overlaps(G.LimitBox, Farms[FI].Polygon, 0.5)) { bOk = false; break; }
							}
							if (!bOk) continue;
							const TArray<int32> NearLots = LotIndex.Near(BBoxOf(G.LimitBox, 4.0));
							for (int32 LI : NearLots)
							{
								if (Overlaps(G.FpPoly, Lots[LI].FpPoly) || PolyPolyDist(G.FpPoly, Lots[LI].FpPoly) < MinGapI
									|| Overlaps(G.LimitBox, Lots[LI].LimitBox, 0.02)) { bOk = false; break; }
							}
							if (!bOk || !DoorClear(G, NearLots)) continue;
							for (int32 LI : NearLots)
							{
								for (const FMACityDoor& D : Lots[LI].Fronts.Doors)
								{
									if (!D.bFront) continue;
									const FVector2D P(D.AtM.X, D.AtM.Z);
									const FVector2D Q0 = P + D.Normal * 0.1, Q1 = P + D.Normal * 2.5;
									if (Inside(Q0, G.LimitBox) || Inside(Q1, G.LimitBox)) bOk = false;
									for (const FEdge& E : EdgesOf(G.LimitBox))
									{
										if (SegmentsCross(Q0, Q1, E.A, E.B)) bOk = false;
									}
								}
							}
							if (!bOk) continue;
							G.LotPoly = G.LimitBox;
							G.Centre = FVector2D::ZeroVector;
							for (const FVector2D& P : G.FpPoly) G.Centre += P / (double)G.FpPoly.Num();
							const FString Id = UniqueId(FString::Printf(TEXT("c%d_l%03d"), Seed, LotSeq++));
							const FString Sid = SettlementAt(G.Centre);
							PlaceLot(G, Id, R.bMainStreet, false, FString(), FString(), TArray<FString>(), Sid.IsEmpty() ? Settlements[TargetIdx].Id : Sid);
							++Infill;
							break;
						}
					}
				}
			}
			Notes.Add(FString::Printf(TEXT("streets: pass 2 infill added %d buildings"), Infill));
		}

		// each harbour gets its warehouse
		int32 Harbours = 0;
		for (const FMAWorldPoiOut& P : World.Pois)
		{
			if (P.Type != TEXT("harbour_port")) continue;
			const FVector2D At = WorldToLocal(P.At);
			int32 Best = INDEX_NONE;
			for (int32 I = 0; I < Lots.Num(); ++I)
			{
				if (Lots[I].bHasProvision || RoleOfArch(Lots[I].Arch) != TEXT("warehouse") || Dist(Lots[I].Centre, At) > 900.0) continue;
				if (Best == INDEX_NONE || Dist(Lots[I].Centre, At) < Dist(Lots[Best].Centre, At)) Best = I;
			}
			if (Best == INDEX_NONE) continue;
			FLot& L = Lots[Best];
			L.bHasProvision = true;
			L.ProvisionRole = TEXT("harbour_warehouse");
			L.ProvisionLabel = FString::Printf(TEXT("HARBOUR %d"), ++Harbours);
			ProvisionExtra(L.ProvisionRole, L.ProvisionLabel, L.ProvisionNeeds);
		}
		Notes.Add(FString::Printf(TEXT("streets: %d over the world, %d slots, %d in this crop, %d left empty, %d buildings"),
			Town.Streets.Num(), Town.Slots.Num(), Order.Num(), Empty, Lots.Num()));
		return true;
	}
}
