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
			auto FitsIn = [&Slot](const FFit& F, double Front) { return F.W <= Front - 0.4 && F.MaxY - F.Shift() <= Slot.DepthM - 0.2; };
			Pool.RemoveAll([&](const FPick& P)
			{
				const TArray<FFit>* List = ByRole.Find(P.Role);
				return !List || !List->ContainsByPredicate([&](const FFit& F) { return FitsIn(F, Slot.FrontM); });
			});
			if (Pool.Num() == 0)
			{
				++Empty;
				continue;
			}
			double Total = 0.0;
			for (const FPick& P : Pool) Total += P.Weight;
			double Roll = RngL.Uniform(0.0, Total);
			int32 Chosen = 0;
			while (Chosen + 1 < Pool.Num() && Roll > Pool[Chosen].Weight) Roll -= Pool[Chosen++].Weight;
			TArray<FFit> Options = ByRole[Pool[Chosen].Role].FilterByPredicate([&](const FFit& F) { return FitsIn(F, Slot.FrontM); });
			const FString Last = Previous.FindRef(Slot.Street);
			if (Options.Num() > 1) Options.RemoveAll([&Last](const FFit& F) { return F.Id == Last; });
			const FFit F = Options[RngL.ChoiceIndex(Options.Num())];
			Previous.Add(Slot.Street, F.Id);

			// a wide frontage takes two of the same
			const int32 Copies = Place ? 1 : FMath::Clamp((int32)(Slot.FrontM / (F.W + 3.0)), 1, 2);
			const FVector2D FrontMid = WorldToLocal((Slot.Corners[0] + Slot.Corners[1]) * 0.5);
			const FVector2D Along = Slot.Along, In = Slot.Inward;
			double Rot = R2(Degrees(std::atan2(-In.X, -In.Y)));
			if (Rot <= -180.0) Rot = R2(Rot + 360.0);
			const FVector2D Tl(std::cos(Radians(Rot)), -std::sin(Radians(Rot)));
			for (int32 Copy = 0; Copy < Copies; ++Copy)
			{
				const double Width = Slot.FrontM / Copies;
				const FVector2D At = FrontMid + Along * (-Slot.FrontM / 2.0 + Width * (Copy + 0.5));
				const FVector2D Origin = At - Tl * F.Cx - In * F.Shift();
				int32 Road = StreetRoads[Slot.Street][0];
				for (int32 RI : StreetRoads[Slot.Street])
				{
					if (PointSegment(At, Roads[RI].A, Roads[RI].B) < PointSegment(At, Roads[Road].A, Roads[Road].B)) Road = RI;
				}
				FPlacement Pl;
				Pl.X = R2(Origin.X);
				Pl.Y = R2(-Origin.Y);
				Pl.Rot = Rot;
				FLot G;
				Geometry(F.Id, Pl, Road, G);
				const TArray<FVector2D> Ground = RectPoly(At + In * (Slot.DepthM / 2.0), Along, Width - 0.2, Slot.DepthM);
				bool bFree = !HitsWater(G.FpPoly, 1.0) && (!bHasMilitaryPad || PolyPolyDist(Ground, MilitaryPad) >= 1.0);
				for (int32 RI : RoadIndex.Near(BBoxOf(G.FpPoly, 8.0)))
				{
					bFree = bFree && PolySegDist(G.FpPoly, Roads[RI].A, Roads[RI].B) >= Roads[RI].RoadW / 2.0 + 0.2;
				}
				for (int32 LI : LotIndex.Near(BBoxOf(G.FpPoly, 2.0)))
				{
					bFree = bFree && !Overlaps(G.FpPoly, Lots[LI].FpPoly) && !Overlaps(G.FpPoly, Lots[LI].LotPoly, 0.5);
				}
				for (int32 FI : FarmIndex.Near(BBoxOf(Ground, 1.0)))
				{
					bFree = bFree && !Overlaps(Ground, Farms[FI].Polygon, 0.5);
				}
				for (int32 Pz : PlazaIndex.Near(BBoxOf(Ground, 1.0)))
				{
					bFree = bFree && !Overlaps(G.FpPoly, Plazas[Pz].Polygon);
				}
				if (!bFree)
				{
					++Empty;
					continue;
				}
				if (Paved(Slot.District) && !Place)
				{
					G.LotPoly = Ground;
				}
				else
				{
					const double Back = FMath::Min(F.MaxY - F.Shift() + 2.0, Slot.DepthM);
					G.LotPoly = RectPoly(At + In * (Back / 2.0), Along, FMath::Min(F.W + 4.0, Width - 0.2), Back);
				}
				G.Centre = FVector2D::ZeroVector;
				for (const FVector2D& P : G.FpPoly) G.Centre += P / (double)G.FpPoly.Num();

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
			}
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
