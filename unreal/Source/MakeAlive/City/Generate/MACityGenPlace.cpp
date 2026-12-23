// P370: which library building stands where. A wanted height falls away from the settlements' centres, with noise, and
// every front of street is filled with buildings near that height, of the district's kinds, that are not already in view.
#include "MACityGenInternal.h"
#include "MACityFacade.h"

namespace MACityGenDetail
{
	namespace
	{
		constexpr int32 TowerFloors = 8;

		struct FRoleWeight
		{
			const TCHAR* Role;
			double Weight;
		};

		/** The ordinary buildings of a district; the height wanted at the spot picks among them. */
		TArray<FRoleWeight> FabricOf(const FString& District)
		{
			if (District == TEXT("downtown"))
				return {{TEXT("office"), 5}, {TEXT("midrise"), 5}, {TEXT("flats"), 2}, {TEXT("tower_a"), 1}, {TEXT("tower_b"), 1},
					{TEXT("townhall"), 2.5}, {TEXT("slab"), 2.5}, {TEXT("walkup_c"), 3}, {TEXT("walkup_a"), 1.5}, {TEXT("walkup"), 1},
					{TEXT("walkup_d"), 0.6}, {TEXT("shop"), 0.8}, {TEXT("shop_house"), 0.6}, {TEXT("corner"), 3}, {TEXT("corner_r"), 3}};
			if (District == TEXT("old_town"))
				return {{TEXT("shop_house"), 3}, {TEXT("shop"), 2.5}, {TEXT("row_house"), 2.5}, {TEXT("walkup"), 2}, {TEXT("walkup_a"), 3},
					{TEXT("walkup_b"), 2.5}, {TEXT("walkup_c"), 0.6}, {TEXT("midrise"), 0.6}, {TEXT("corner"), 3}, {TEXT("corner_r"), 3}};
			if (District == TEXT("residential"))
				return {{TEXT("walkup_d"), 2.5}, {TEXT("row_house"), 2}, {TEXT("walkup"), 2}, {TEXT("walkup_b"), 2}, {TEXT("walkup_a"), 1.2},
					{TEXT("house"), 1.6}, {TEXT("house_c"), 0.8}, {TEXT("flats"), 2.5}, {TEXT("midrise"), 1}, {TEXT("shop_house"), 0.5},
					{TEXT("corner"), 1.5}, {TEXT("corner_r"), 1.5}};
			if (District == TEXT("suburbs"))
				return {{TEXT("house"), 8}, {TEXT("house_c"), 2.5}};
			if (District == TEXT("industrial"))
				return {{TEXT("depot"), 4}, {TEXT("fire_station"), 2.5}, {TEXT("warehouse"), 2}, {TEXT("barn"), 1.6}, {TEXT("factory"), 1.6},
					{TEXT("walkup_d"), 0.3}, {TEXT("midrise"), 0.3}};
			if (District == TEXT("harbour"))
				return {{TEXT("warehouse"), 3}, {TEXT("depot"), 3}, {TEXT("fire_station"), 1.5}, {TEXT("barn"), 1}, {TEXT("shop_house"), 1},
					{TEXT("shop"), 1}, {TEXT("walkup_c"), 1.2}, {TEXT("midrise"), 0.8}, {TEXT("corner"), 1}, {TEXT("corner_r"), 1}};
			if (District == TEXT("commercial_strip"))
				return {{TEXT("shop"), 2.5}, {TEXT("shop_house"), 1.5}, {TEXT("walkup_c"), 2}, {TEXT("midrise"), 2.5}, {TEXT("slab"), 1},
					{TEXT("townhall"), 1}, {TEXT("office"), 1.5}, {TEXT("depot"), 0.6}, {TEXT("supermarket"), 0.5}, {TEXT("corner"), 2}, {TEXT("corner_r"), 2}};
			return {{TEXT("townhall"), 3}, {TEXT("midrise"), 2.5}, {TEXT("office"), 1.5}, {TEXT("slab"), 1}, {TEXT("walkup_c"), 1.2},
				{TEXT("walkup_d"), 1}, {TEXT("corner"), 1}, {TEXT("corner_r"), 1}}; // civic
		}

		/** Storeys a district has far from any centre, and the most it goes up to near one. */
		void HeightsOf(const FString& District, double& Base, double& Cap)
		{
			struct FRow { const TCHAR* Name; double Base; double Cap; };
			static const FRow Rows[] = {
				{TEXT("downtown"), 4.6, 42.0}, {TEXT("old_town"), 3.5, 7.0}, {TEXT("residential"), 3.2, 9.0}, {TEXT("suburbs"), 1.6, 2.3},
				{TEXT("industrial"), 1.7, 3.4}, {TEXT("harbour"), 2.6, 8.0}, {TEXT("commercial_strip"), 2.8, 16.0}, {TEXT("civic"), 3.4, 14.0}};
			Base = 3.0;
			Cap = 6.0;
			for (const FRow& R : Rows)
			{
				if (District == R.Name)
				{
					Base = R.Base;
					Cap = R.Cap;
				}
			}
		}

		/** What a town has a few of. Rate is per 1000 building slots. */
		struct FWanted
		{
			const TCHAR* Role;     // a library role, or a program for the rebuilt shells
			int32 City, Town, Village; // at least
			double Rate;
			const TCHAR* Districts; // space separated, the first the likeliest
			int32 Where;           // 1 near the heart, 0 anywhere, -1 away from it
		};
		const FWanted Wanted[] = {
			{TEXT("landmark"), 4, 0, 0, 0.0, TEXT("downtown"), 1},
			{TEXT("town_hall"), 1, 1, 0, 0.0, TEXT("civic old_town downtown"), 1},
			{TEXT("library"), 1, 1, 0, 0.0, TEXT("civic old_town residential downtown"), 1},
			{TEXT("cinema"), 1, 0, 0, 0.4, TEXT("commercial_strip downtown old_town"), 0},
			{TEXT("hotel"), 2, 1, 0, 1.0, TEXT("downtown harbour civic commercial_strip"), 1},
			{TEXT("parking"), 2, 0, 0, 1.5, TEXT("downtown commercial_strip civic"), 0},
			{TEXT("bank"), 2, 1, 0, 1.5, TEXT("downtown civic old_town commercial_strip"), 0},
			{TEXT("church"), 1, 1, 1, 0.8, TEXT("old_town residential suburbs"), 0},
			{TEXT("motel"), 1, 1, 1, 0.8, TEXT("commercial_strip suburbs industrial"), -1},
			{TEXT("petrol"), 2, 1, 1, 1.2, TEXT("commercial_strip industrial suburbs residential"), -1},
			{TEXT("factory"), 1, 1, 0, 1.0, TEXT("industrial harbour"), -1},
			{TEXT("diner"), 2, 1, 1, 1.5, TEXT("commercial_strip suburbs residential industrial"), 0},
			{TEXT("garage"), 2, 1, 1, 2.0, TEXT("industrial commercial_strip residential suburbs"), 0},
			{TEXT("gym"), 1, 1, 0, 1.0, TEXT("commercial_strip residential downtown"), 0},
			{TEXT("hardware"), 1, 1, 1, 1.5, TEXT("old_town commercial_strip residential industrial"), 0},
			{TEXT("gun_shop"), 1, 1, 0, 0.8, TEXT("old_town commercial_strip industrial"), 0},
			{TEXT("laundromat"), 2, 1, 0, 2.5, TEXT("residential old_town commercial_strip"), 0},
			{TEXT("clothes"), 2, 1, 0, 2.5, TEXT("downtown old_town commercial_strip"), 0},
			{TEXT("pharmacy"), 1, 1, 0, 2.0, TEXT("old_town residential downtown commercial_strip"), 0},
			{TEXT("bar"), 3, 2, 1, 4.0, TEXT("old_town downtown harbour residential"), 0},
			{TEXT("burger"), 2, 1, 0, 1.6, TEXT("commercial_strip downtown old_town"), 0},
			{TEXT("pizza"), 2, 1, 0, 1.6, TEXT("old_town downtown commercial_strip residential"), 0},
			{TEXT("convenience"), 3, 1, 1, 3.0, TEXT("residential commercial_strip old_town industrial suburbs"), 0},
		};

		uint32 Mix(uint32 H)
		{
			H ^= H >> 16;
			H *= 0x7feb352du;
			H ^= H >> 15;
			H *= 0x846ca68bu;
			H ^= H >> 16;
			return H;
		}

		/** Smooth noise over the city, -1..1, one bump about every Cell metres. */
		double Noise(const FVector2D& P, double Cell, uint32 Salt)
		{
			const double X = P.X / Cell, Y = P.Y / Cell;
			const int32 Xi = FMath::FloorToInt32(X), Yi = FMath::FloorToInt32(Y);
			auto At = [&](int32 I, int32 J)
			{
				return (double)(Mix((uint32)(Xi + I) * 73856093u ^ (uint32)(Yi + J) * 19349663u ^ Salt) & 0xffff) / 32767.5 - 1.0;
			};
			const double Fx = X - Xi, Fy = Y - Yi;
			const double U = Fx * Fx * (3.0 - 2.0 * Fx), V = Fy * Fy * (3.0 - 2.0 * Fy);
			return (At(0, 0) * (1 - U) + At(1, 0) * U) * (1 - V) + (At(0, 1) * (1 - U) + At(1, 1) * U) * V;
		}

		/** How paved the ground round a building is: the sides' clearances of ComputeLimitBox come in three sizes. */
		int32 ClassOf(const FString& District)
		{
			if (District == TEXT("downtown") || District == TEXT("old_town") || District == TEXT("commercial_strip")) return 0;
			if (District == TEXT("residential") || District == TEXT("harbour") || District == TEXT("civic")) return 1;
			return 2;
		}

		struct FUnit
		{
			FString Id, Role;
			int32 Floors = 1;
			double W = 0.0, D = 0.0, Shift = 0.0, Need = 0.0; // Need: how deep a slot must be
			double Span[3] = {0.0, 0.0, 0.0}, Mid[3] = {0.0, 0.0, 0.0}; // the limit box along the street and its middle, by district class
			double Side[3] = {0.0, 0.0, 0.0}; // the least of its two side clearances, by district class
			bool bParty = false;   // blank side walls: it stands wall to wall with the next
			int32 Corner = 0;      // -1: its left side is a street front too, 1: its right side
			bool bUnique = false;  // placed by the list of what a town has, not by the filling
			int32 Count = 0;       // units of the same role
			TArray<FVector2D> At;  // where it stands already
			TArray<int32> Street;  // and on which street
		};

		/** A stretch of street front to fill. U runs along it from its middle. */
		struct FFront
		{
			FVector2D Mid = FVector2D::ZeroVector, Along = FVector2D::ZeroVector, In = FVector2D::ZeroVector;
			double U0 = 0.0, U1 = 0.0, Depth = 0.0;
			FString District;
			int32 Street = -1, Road = -1; // Road: -1 = the nearest of the street's
			double Storeys = 3.0, Fabric = 3.0; // wanted here; wanted between the towers
			bool bEstate = false, bPlace = false;
			double Rot = 0.0;
			FVector2D Tl = FVector2D::ZeroVector; // a building's own x axis (its right, seen from inside)
		};
	}

	struct FCityPlacer
	{
		FRollCity& C;
		FMAPyRandom Rng;
		TArray<FUnit> Units;
		TMap<FString, TArray<int32>> ByRole;
		TMap<FString, TArray<FVector2D>> RoleAt; // where each of the few-in-a-town roles stands
		struct FCentre { FVector2D At; double Peak; double Sigma; };
		TArray<FCentre> Centres;
		FVector2D Heart = FVector2D::ZeroVector;
		double Reach = 300.0; // the heart's sigma
		int32 Size = 0;       // 0 village, 1 town, 2 city
		int32 Plots = 0;      // the town plan's slots inside this city
		uint32 Salt = 0;
		TArray<FFront> Fronts;
		TMap<FString, int32> Placed;
		int32 Tries = 0;

		explicit FCityPlacer(FRollCity& In)
			: C(In), Rng(FString::Printf(TEXT("place:%d"), In.Seed)), Salt(Mix((uint32)In.Seed * 2654435761u + 17u))
		{
			for (const FLibraryEntry& E : C.Library.Entries)
			{
				const FSpec& Sp = C.Arch(E.Id);
				if (Sp.Footprint.Num() < 3) continue;
				FUnit U;
				U.Id = E.Id;
				U.Role = C.RoleOfArch(E.Id);
				U.Floors = E.Floors;
				const FBox B = BBoxOf(Sp.Footprint);
				U.W = B.X1 - B.X0;
				U.D = B.Z1 - B.Z0;
				// a paved front yard may run over the pavement, a front garden may not
				U.Shift = Sp.bLawn ? 0.0 : FMath::Max(0.0, FMath::Min(B.Z0, Sp.Apron) - 0.8);
				U.Need = B.Z1 - U.Shift;
				static const TCHAR* const Class[3] = {TEXT("downtown"), TEXT("residential"), TEXT("suburbs")};
				for (int32 K = 0; K < 3; ++K)
				{
					double Pad = 0.0;
					const TArray<FVector2D> Box = ComputeLimitBox(Sp, FPlacement(), Class[K], Pad);
					U.Span[K] = Box[1].X - Box[0].X;
					U.Mid[K] = (Box[1].X + Box[0].X) / 2.0;
					U.Side[K] = FMath::Min(B.X0 - Box[0].X, Box[1].X - B.X1);
				}
				U.bParty = IsPartyWalled(Sp);
				U.Corner = U.Role == TEXT("corner") ? -1 : U.Role == TEXT("corner_r") ? 1 : 0;
				for (const FWanted& W : Wanted) U.bUnique |= U.Role == W.Role;
				ByRole.FindOrAdd(U.Role).Add(Units.Add(U));
			}
			for (FUnit& U : Units) U.Count = ByRole[U.Role].Num();
		}

		static int32 SizeOf(const FString& Type)
		{
			if (Type == TEXT("port_city") || Type == TEXT("city")) return 2;
			if (Type == TEXT("river_town") || Type == TEXT("industrial_town") || Type == TEXT("market_town") || Type == TEXT("town")) return 1;
			return 0;
		}

		// ---------------------------------------------------------------- heights

		void SetCentres()
		{
			const FSettlementOut& Town = C.Settlements[C.TargetIdx];
			Size = Plots >= 1200 ? 2 : FMath::Max(SizeOf(Town.Type), Plots >= 400 ? 1 : 0);
			Heart = C.Heart();
			Reach = FMath::Clamp(0.22 * (Town.RadiusM > 0.0 ? Town.RadiusM : 600.0), 150.0, 330.0);
			// the bigger the city the higher its middle: 1,500 plots go up to about 22 floors, 3,700 to 40
			const double Peak = Size == 0 ? 3.2 : Size == 1 ? 11.0 : FMath::Clamp(10.0 + 0.0085 * Plots, 20.0, 42.0) * Rng.Uniform(0.9, 1.1);
			Centres.Add({Heart, Peak, Reach});
			for (int32 I : C.Included)
			{
				if (I == C.TargetIdx) continue;
				const int32 K = SizeOf(C.Settlements[I].Type);
				Centres.Add({C.WorldToLocal(C.Settlements[I].Centre), K == 2 ? 16.0 : K == 1 ? 8.0 : 3.0, 130.0});
			}
			if (Size < 2) return;
			// a big city has a second and a third knot of tall buildings, away from the first
			TArray<int32> Far;
			for (int32 I = 0; I < Fronts.Num(); ++I)
			{
				const FString& D = Fronts[I].District;
				if (D == TEXT("downtown") || D == TEXT("commercial_strip") || D == TEXT("civic") || D == TEXT("harbour")) Far.Add(I);
			}
			Rng.Shuffle(Far);
			int32 More = 0;
			for (int32 I : Far)
			{
				bool bFar = true;
				for (const FCentre& K : Centres) bFar &= Dist(Fronts[I].Mid, K.At) > 2.6 * K.Sigma;
				if (!bFar) continue;
				Centres.Add({Fronts[I].Mid, More == 0 ? 17.0 : 12.0, 125.0});
				if (++More == 2) break;
			}
		}

		void SetHeights(FFront& F) const
		{
			double Base = 3.0, Cap = 6.0;
			HeightsOf(F.District, Base, Cap);
			if (Size == 0) Cap = FMath::Min(Cap, 4.2);
			if (Size == 0) Base *= 0.75;
			if (Size == 1) Cap = FMath::Min(Cap, 11.5);
			double Up = 0.0;
			for (const FCentre& K : Centres)
			{
				const double D = Dist(F.Mid, K.At) / K.Sigma;
				Up = FMath::Max(Up, K.Peak * std::exp(-0.5 * D * D));
			}
			double T = FMath::Max(Base, Up);
			T *= std::exp(0.30 * Noise(F.Mid, 130.0, Salt) + 0.20 * Noise(F.Mid, 48.0, Salt ^ 77u));
			const FString& Kind = C.Town.Streets[F.Street].Kind;
			if (Kind == TEXT("main") || Kind == TEXT("highway")) T *= 1.15;
			// estates: a cluster of slabs and towers in the grass, out among the low houses
			if (F.District == TEXT("residential") && Size > 0 && Noise(F.Mid, 260.0, Salt ^ 991u) > (Size == 2 ? 0.50 : 0.66))
			{
				F.bEstate = true;
				T = Size == 2 ? 12.0 + 6.0 * Noise(F.Mid, 60.0, Salt ^ 5u) : 9.0;
				Cap = 19.0;
			}
			F.Storeys = FMath::Clamp(T, 1.0, Cap);
			F.Fabric = F.Storeys >= TowerFloors ? FMath::Clamp(F.Storeys * 0.5, 4.0, 7.4) * std::exp(0.22 * Noise(F.Mid, 33.0, Salt ^ 13u)) : F.Storeys;
		}

		// ---------------------------------------------------------------- one building

		void Orient(FFront& F) const
		{
			F.Rot = R2(Degrees(std::atan2(-F.In.X, -F.In.Y)));
			if (F.Rot <= -180.0) F.Rot = R2(F.Rot + 360.0);
			F.Tl = FVector2D(std::cos(Radians(F.Rot)), -std::sin(Radians(F.Rot)));
		}

		/** Is there another street just past this end (-1 or 1) of the front? */
		bool StreetPast(const FFront& F, int32 End) const
		{
			const double U = End < 0 ? F.U0 : F.U1;
			for (double D : {2.5, 5.0, 8.0, 11.0})
			{
				const int32 R = C.InCorridor(F.Mid + F.Along * (U + End * D) + F.In * 6.0);
				if (R >= 0 && C.Roads[R].Street != F.Street) return true;
			}
			return false;
		}

		/** Unit K with its limit box centred at U; fills G when it can stand there. */
		bool Stand(int32 K, const FFront& F, double U, FLot& G, bool bLoose = false)
		{
			++Tries;
			const FUnit& N = Units[K];
			const int32 Cl = ClassOf(F.District);
			const FVector2D At = F.Mid + F.Along * U;
			const FVector2D Origin = At - F.Tl * N.Mid[Cl] - F.In * N.Shift;
			FPlacement Pl;
			Pl.X = R2(Origin.X);
			Pl.Y = R2(-Origin.Y);
			Pl.Rot = F.Rot;
			const FSpec& Sp = C.Arch(N.Id);
			double Pad = 0.0;
			const TArray<FVector2D> Limit = ComputeLimitBox(Sp, Pl, F.District, Pad);
			for (const FVector2D& P : Limit)
			{
				if (!(C.MinX + 3.0 < P.X && P.X < C.MaxX - 3.0 && C.MinZ + 3.0 < P.Y && P.Y < C.MaxZ - 3.0)) return false;
			}
			TArray<FVector2D> Fp;
			for (const FVector2D& P : Sp.Footprint) Fp.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, P.X, P.Y));
			const TArray<int32> Near = C.LotIndex.Near(BBoxOf(Limit, 4.0));
			for (int32 LI : Near)
			{
				const FLot& O = C.Lots[LI];
				if (Overlaps(Limit, O.LimitBox, 0.02)) return false;
				const bool bBothParty = N.bParty && IsPartyWalled(C.Arch(O.Arch));
				// a terrace touches the next one; anything else leaves a gap a body fits through (CITYVALIDATE: 0.95 m, and
				// touching is under 0.09 m; the places are rounded afterwards, which moves a wall by up to 1.5 cm)
				const double Gap = PolyPolyDist(Fp, O.FpPoly);
				if (Gap < 0.975 && !(bBothParty && Gap > 0.02 && Gap < 0.07)) return false;
			}
			for (int32 RI : C.RoadIndex.Near(BBoxOf(Fp, 8.0)))
			{
				const FRoad& R = C.Roads[RI];
				if (PolySegDist(Fp, R.A, R.B) < R.RoadW * 0.5 + R.CurbW - 0.03) return false;
			}
			for (int32 Pz : C.PlazaIndex.Near(BBoxOf(Limit, 1.0)))
			{
				if (Overlaps(Limit, C.Plazas[Pz].Polygon)) return false;
			}
			if (C.bHasMilitaryPad && PolyPolyDist(Limit, C.MilitaryPad) < 1.0) return false;
			for (int32 FI : C.FarmIndex.Near(BBoxOf(Limit, 1.0)))
			{
				if (Overlaps(Limit, C.Farms[FI].Polygon, 0.5)) return false;
			}
			if (C.HitsWater(Limit, 1.0)) return false;

			int32 Road = F.Road;
			if (Road < 0)
			{
				Road = C.StreetRoads[F.Street][0];
				double Best = 1.0e18;
				for (int32 RI : C.StreetRoads[F.Street])
				{
					const double D = PointSegment(At, C.Roads[RI].A, C.Roads[RI].B);
					if (D < Best)
					{
						Best = D;
						Road = RI;
					}
				}
			}
			C.Geometry(N.Id, Pl, Road, G);
			G.LimitBox = Limit;
			G.LimitPadM = Pad;
			if (!C.DoorClear(G, Near)) return false;
			// the new box must not swallow a neighbour's front-door clearance
			const TArray<FEdge> Sides = EdgesOf(G.LimitBox);
			for (int32 LI : Near)
			{
				for (const FMACityDoor& D : C.Lots[LI].Fronts.Doors)
				{
					if (!D.bFront) continue;
					const FVector2D P(D.AtM.X, D.AtM.Z);
					const FVector2D Q0 = P + D.Normal * 0.1, Q1 = P + D.Normal * 2.5;
					if (Inside(Q0, G.LimitBox) || Inside(Q1, G.LimitBox)) return false;
					for (const FEdge& E : Sides)
					{
						if (SegmentsCross(Q0, Q1, E.A, E.B)) return false;
					}
				}
			}
			G.LotPoly = G.LimitBox;
			G.Centre = FVector2D::ZeroVector;
			for (const FVector2D& P : G.FpPoly) G.Centre += P / (double)G.FpPoly.Num();
			return true;
		}

		void Commit(int32 K, const FFront& F, const FLot& G, const FString& Id = FString(), const FString& Role = FString(),
			const FString& Label = FString(), const TArray<FString>& Needs = TArray<FString>())
		{
			const FString Sid = C.SettlementAt(G.Centre);
			C.PlaceLot(G, Id.IsEmpty() ? C.UniqueId(FString::Printf(TEXT("c%d_l%03d"), C.Seed, C.LotSeq++)) : Id,
				C.Roads[G.RoadIndex].bMainStreet, !Role.IsEmpty(), Role, Label, Needs,
				Sid.IsEmpty() ? C.Settlements[C.TargetIdx].Id : Sid);
			FUnit& U = Units[K];
			U.At.Add(G.Centre);
			U.Street.Add(F.Street);
			if (U.bUnique) RoleAt.FindOrAdd(U.Role).Add(G.Centre);
			Placed.FindOrAdd(U.Role)++;
		}

		// ---------------------------------------------------------------- choosing

		/** 0 when the unit already stands beside or opposite; less than 1 while one is in view. */
		double Fresh(const FUnit& U, const FVector2D& P, int32 Street) const
		{
			const double Big = FMath::Max(U.W, U.D);
			const double Soft = U.Floors >= TowerFloors ? 260.0 : U.Role == TEXT("house") ? 95.0 : 150.0;
			double Out = 1.0;
			for (int32 I = 0; I < U.At.Num(); ++I)
			{
				const double Dx = std::abs(U.At[I].X - P.X), Dy = std::abs(U.At[I].Y - P.Y);
				if (Dx > Soft || Dy > Soft) continue;
				const double D = std::hypot(Dx, Dy);
				// terraces repeat along their own side of the street, but never next door
				const double Hard = U.bParty && U.Street[I] == Street ? 1.6 * U.W : Big + 24.0;
				if (D < Hard) return 0.0;
				if (D < Soft) Out *= 0.12 + 0.88 * (D - Hard) / (Soft - Hard);
			}
			return Out;
		}

		/** The units to try at a spot, a weighted pick first. Room is what is left of the front. */
		TArray<int32> Choose(const FFront& F, double U, double Room, double Storeys, int32 PartyRun, int32 Corner, bool bTowers, int32 Most)
		{
			TArray<int32> Out;
			TArray<double> Weights;
			const int32 Cl = ClassOf(F.District);
			const FVector2D P = F.Mid + F.Along * U + F.In * 9.0;
			double Total = 0.0;
			const double Spread = bTowers ? 0.30 : 0.33;
			for (const FRoleWeight& R : FabricOf(F.District))
			{
				const TArray<int32>* List = ByRole.Find(R.Role);
				if (!List) continue;
				for (int32 K : *List)
				{
					const FUnit& N = Units[K];
					if (N.Corner != Corner || (N.Floors >= TowerFloors) != bTowers) continue;
					if (N.Span[Cl] > Room + 0.01 || (!bTowers && N.Need > F.Depth + 1.5)) continue;
					const double Off = std::log((N.Floors + 0.4) / (Storeys + 0.4)) / Spread;
					double W = R.Weight / std::sqrt((double)N.Count) * std::exp(-0.5 * Off * Off);
					if (W < 1e-4) continue;
					W *= Fresh(N, P, F.Street);
					if (!bTowers) W *= FMath::Clamp(N.Span[Cl] / 15.0, 0.4, 1.6); // by length of street, not by number
					if (PartyRun > 0 && N.bParty) W *= PartyRun < 6 ? 5.0 : 0.5; // a terrace goes on for a while
					if (W <= 0.0) continue;
					Out.Add(K);
					Weights.Add(W);
					Total += W;
				}
			}
			// weighted order: the first Most of a draw without replacement
			for (int32 I = 0; I < FMath::Min(Most, Out.Num()); ++I)
			{
				double Roll = Rng.Uniform(0.0, Total);
				int32 J = I;
				while (J + 1 < Out.Num() && Roll > Weights[J]) Roll -= Weights[J++];
				Total -= Weights[J];
				Out.Swap(I, J);
				Weights.Swap(I, J);
			}
			Out.SetNum(FMath::Min(Most, Out.Num()));
			return Out;
		}

		// ---------------------------------------------------------------- the passes

		/** The slots of the world's own places: hospital, police, school... */
		void Places(const TArray<int32>& Order, TArray<uint8>& Taken)
		{
			struct FPlaceRole { const TCHAR* Type; const TCHAR* Keys; const TCHAR* Role; const TCHAR* Label; bool bNumbered; };
			static const FPlaceRole Roles[] = {
				{TEXT("hospital"), TEXT("hospital"), TEXT("hospital"), TEXT("HOSPITAL"), false},
				{TEXT("police_station"), TEXT("police"), TEXT("police"), TEXT("POLICE"), true},
				{TEXT("fire_station"), TEXT("fire_house fire_station"), TEXT("fire_station"), TEXT("FIRE STATION"), false},
				{TEXT("school"), TEXT("school"), TEXT("school"), TEXT("SCHOOL"), true},
				{TEXT("supermarket"), TEXT("supermarket"), TEXT("supermarket"), TEXT("SUPERMARKET"), false},
				{TEXT("pharmacy"), TEXT("pharmacy shop"), TEXT("pharmacy"), TEXT("PHARMACY"), false},
				{TEXT("gas_station"), TEXT("petrol armory"), TEXT("gas_station"), TEXT("GAS"), false},
				{TEXT("mall"), TEXT("supermarket"), TEXT("mall"), TEXT("MALL"), false},
				{TEXT("church"), TEXT("church townhall"), TEXT("church"), TEXT("CHURCH"), false},
			};
			TMap<FString, int32> Counters;
			for (int32 I : Order)
			{
				const MACityStreets::FSlot& Slot = C.Town.Slots[I];
				if (Slot.Poi < 0) continue;
				const FPlaceRole* Place = nullptr;
				for (const FPlaceRole& R : Roles)
				{
					if (C.World.Pois[Slot.Poi].Type == R.Type) Place = &R;
				}
				if (!Place) continue;
				Taken[I] = 1;
				FFront F = FrontOf(Slot);
				TArray<FString> Keys;
				FString(Place->Keys).ParseIntoArray(Keys, TEXT(" "));
				bool bDone = false;
				double Left = 0.0, Right = 0.0; // the building's box along the front
				for (int32 KeyI = 0; KeyI < Keys.Num() && !bDone; ++KeyI)
				{
					const TArray<int32>* List = ByRole.Find(Keys[KeyI]);
					if (!List) continue;
					TArray<int32> Try = *List;
					Rng.Shuffle(Try);
					// the least used first
					Try.StableSort([this](int32 A, int32 B) { return Units[A].At.Num() < Units[B].At.Num(); });
					for (int32 K : Try)
					{
						const FUnit& N = Units[K];
						if (N.Need > Slot.DepthM + 1.5 || N.W > Slot.FrontM - 0.4) continue;
						FLot G;
						if (!Stand(K, F, 0.0, G)) continue;
						const int32 Count = ++Counters.FindOrAdd(Place->Role);
						TArray<FString> Needs;
						const FString Label = Place->bNumbered ? FString::Printf(TEXT("%s %d"), Place->Label, Count) : FString(Place->Label);
						C.ProvisionExtra(Place->Role, Label, Needs);
						Commit(K, F, G, C.UniqueId(Count == 1 && !Place->bNumbered ? FString::Printf(TEXT("prov_%s"), Place->Type)
							: FString::Printf(TEXT("prov_%s_%d"), Place->Type, Count)), Place->Role, Label, Needs);
						const double Half = N.Span[ClassOf(F.District)] / 2.0;
						Left = -Half;
						Right = Half;
						bDone = true;
						break;
					}
				}
				if (!bDone)
				{
					C.Gaps.Add(FString::Printf(TEXT("town POI slot %d (%s): no building fits the free space"), I, Place->Label));
					continue;
				}
				// what is left of a big place's ground: the mall's row of shops, a car park, a green
				const FString Type = Place->Type;
				if (Type == TEXT("mall"))
				{
					for (int32 Side = 0; Side < 2; ++Side)
					{
						FFront Row = F;
						Row.District = TEXT("commercial_strip");
						(Side == 0 ? Row.U1 : Row.U0) = Side == 0 ? Left : Right;
						if (Row.U1 - Row.U0 < 9.0) continue;
						Row.Storeys = Row.Fabric = 2.6;
						Fronts.Add(Row);
					}
				}
				else if (Type == TEXT("hospital") || Type == TEXT("supermarket") || Type == TEXT("school") || Type == TEXT("police_station")
					|| Type == TEXT("church"))
				{
					const bool bGreenRight = Rng.Random() < 0.5;
					for (int32 Side = 0; Side < 2; ++Side)
					{
						const double A = Side == 0 ? F.U0 : Right + 1.0, B = Side == 0 ? Left - 1.0 : F.U1;
						const bool bGreen = Type == TEXT("church") || ((Side == 1) == bGreenRight && Type != TEXT("supermarket") && Type != TEXT("police_station"));
						Open(F, A, B, bGreen ? TEXT("greensward") : TEXT("car_park"));
					}
				}
			}
		}

		/** An open lot over U A..B of a front, if it is free. */
		bool Open(const FFront& F, double A, double B, const TCHAR* Kind)
		{
			const double W = FMath::Min(B - A, 34.0);
			const bool bCars = FCString::Strcmp(Kind, TEXT("car_park")) == 0;
			if (W < (bCars ? 10.0 : 6.0)) return false;
			const double D = FMath::Min(F.Depth, bCars ? 34.0 : 26.0) - 0.4;
			const TArray<FVector2D> Poly = RectPoly(F.Mid + F.Along * ((A + B) / 2.0) + F.In * (D / 2.0 + 0.2), F.Along, W - 0.6, D);
			for (const FVector2D& P : Poly)
			{
				if (!(C.MinX + 3.0 < P.X && P.X < C.MaxX - 3.0 && C.MinZ + 3.0 < P.Y && P.Y < C.MaxZ - 3.0)) return false;
			}
			if (!C.AreaFree(Poly)) return false;
			C.AddPlaza(FString::Printf(TEXT("%s_%d"), Kind, C.Plazas.Num()), Kind, Poly, true, PavementY);
			Placed.FindOrAdd(Kind)++;
			return true;
		}

		FFront FrontOf(const MACityStreets::FSlot& Slot) const
		{
			FFront F;
			F.Mid = C.WorldToLocal((Slot.Corners[0] + Slot.Corners[1]) * 0.5);
			F.Along = Slot.Along;
			F.In = Slot.Inward;
			F.U0 = -Slot.FrontM * 0.5;
			F.U1 = Slot.FrontM * 0.5;
			F.Depth = Slot.DepthM;
			F.District = Slot.District;
			F.Street = Slot.Street;
			Orient(F);
			return F;
		}

		/** The few of a kind every town has, each in a district that suits it and away from the last one. */
		void Few()
		{
			for (const FWanted& W : Wanted)
			{
				const TArray<int32>* List = ByRole.Find(W.Role);
				if (!List) continue;
				const int32 Least = Size == 2 ? W.City : Size == 1 ? W.Town : W.Village;
				int32 Want = FMath::Max(Least, FMath::RoundToInt32(W.Rate * Plots / 1000.0));
				const bool bLandmark = FCString::Strcmp(W.Role, TEXT("landmark")) == 0;
				Want -= RoleAt.FindOrAdd(W.Role).Num();
				if (Size == 0 && Least == 0) continue;
				TArray<FString> Districts;
				FString(W.Districts).ParseIntoArray(Districts, TEXT(" "));
				TArray<TPair<double, int32>> Spots;
				for (int32 I = 0; I < Fronts.Num(); ++I)
				{
					const FFront& F = Fronts[I];
					const int32 Rank = Districts.IndexOfByKey(F.District);
					if (Rank == INDEX_NONE) continue;
					double Score = Rank * 0.35 + Rng.Uniform(0.0, 1.0);
					const double Away = Dist(F.Mid, Heart) / Reach;
					if (W.Where > 0) Score += 0.9 * FMath::Min(Away, 4.0);
					if (W.Where < 0) Score -= 0.5 * FMath::Min(Away, 4.0);
					Spots.Emplace(Score, I);
				}
				Spots.StableSort([](const TPair<double, int32>& A, const TPair<double, int32>& B) { return A.Key < B.Key; });
				TArray<int32> Kinds = *List;
				// landmarks: the tallest nearest the heart, each once
				if (bLandmark) Kinds.StableSort([this](int32 A, int32 B) { return Units[A].Floors > Units[B].Floors; });
				else Rng.Shuffle(Kinds);
				int32 Turn = 0;
				for (int32 S = 0, Tested = 0; S < Spots.Num() && Want > 0 && Tested < 220; ++S)
				{
					const FFront& F = Fronts[Spots[S].Value];
					const int32 K = Kinds[Turn % Kinds.Num()];
					const FUnit& N = Units[K];
					if (bLandmark && N.At.Num() > 0)
					{
						if (++Turn >= Kinds.Num()) break;
						--S;
						continue;
					}
					const double Span = N.Span[ClassOf(F.District)];
					if (Span > F.U1 - F.U0 + 0.01) continue;
					if (N.Floors < TowerFloors && N.Need > F.Depth + 14.0) continue; // first come: it may take from the yard behind
					bool bNear = false;
					for (const FVector2D& P : RoleAt.FindOrAdd(W.Role)) bNear |= Dist(P, F.Mid) < (bLandmark ? 75.0 : 190.0);
					if (bNear) continue;
					++Tested;
					FLot G;
					const bool bLeft = Rng.Random() < 0.5;
					if (!Stand(K, F, bLeft ? F.U0 + Span / 2.0 : F.U1 - Span / 2.0, G)) continue;
					Commit(K, F, G);
					++Turn;
					--Want;
				}
			}
		}

		/** The tall ones, before the ordinary buildings take their ground. */
		void Towers()
		{
			TArray<int32> Order;
			for (int32 I = 0; I < Fronts.Num(); ++I)
			{
				if (Fronts[I].Storeys >= 7.5) Order.Add(I);
			}
			Order.StableSort([this](int32 A, int32 B) { return Fronts[A].Storeys > Fronts[B].Storeys; });
			for (int32 I : Order)
			{
				FFront& F = Fronts[I];
				const double Chance = F.bEstate ? 0.8 : FMath::Clamp(0.28 + F.Storeys / 60.0, 0.3, 0.75);
				const double Wide = F.U1 - F.U0;
				for (int32 Turn = 0; Turn < 1 + FMath::FloorToInt32(Wide / 45.0); ++Turn)
				{
					if (Rng.Random() > Chance) continue;
					const double Storeys = F.Storeys * std::exp(Rng.Gauss(0.0, 0.16));
					for (int32 K : Choose(F, 0.0, Wide + 6.0, FMath::Max(Storeys, 8.0), 0, 0, true, 5))
					{
						const double Span = Units[K].Span[ClassOf(F.District)];
						const double Free = FMath::Max(0.0, Wide - Span);
						FLot G;
						bool bDone = false;
						for (double T : {Rng.Random() < 0.5 ? 0.0 : 1.0, 0.5, 1.0, 0.0})
						{
							if (Stand(K, F, F.U0 + Span / 2.0 + Free * T - (Wide < Span ? (Span - Wide) / 2.0 : 0.0), G))
							{
								bDone = true;
								break;
							}
							if (Free < 1.0) break;
						}
						if (bDone)
						{
							Commit(K, F, G);
							break;
						}
					}
				}
			}
		}

		/** A stretch of front from one end to the other. */
		void Fill(const FFront& F, bool bInfill)
		{
			const bool bSuburb = F.District == TEXT("suburbs");
			const bool bWorks = F.District == TEXT("industrial") || F.District == TEXT("harbour");
			double U0 = F.U0, U1 = F.U1;
			const int32 Cl = ClassOf(F.District);
			const int32 Most = bInfill ? 4 : 6;

			if (!bInfill && !bSuburb)
			{
				// corner houses where another street passes the end
				for (int32 End : {-1, 1})
				{
					if (!StreetPast(F, End) || Rng.Random() > 0.7) continue;
					const int32 Side = FVector2D::DotProduct(F.Tl, F.Along) * End > 0.0 ? 1 : -1;
					bool bDone = false;
					for (int32 K : Choose(F, End < 0 ? U0 + 8.0 : U1 - 8.0, U1 - U0, F.Fabric * 1.15, 0, Side, false, 3))
					{
						const double Span = Units[K].Span[Cl];
						// as near the crossing as the pavements let it
						for (double Out : {6.0, 4.0, 2.0, 0.0})
						{
							FLot G;
							if (!Stand(K, F, End < 0 ? U0 - Out + Span / 2.0 : U1 + Out - Span / 2.0, G)) continue;
							Commit(K, F, G);
							(End < 0 ? U0 : U1) += End < 0 ? Span - Out : Out - Span;
							bDone = true;
							break;
						}
						if (bDone) break;
					}
				}
			}

			double U = U0;
			int32 PartyRun = 0; // terraced houses since the last gap
			int32 Last = INDEX_NONE; // the building that ends at U
			// a house stands anywhere along its garden
			if (bSuburb) U += Rng.Uniform(0.0, 5.0);
			for (int32 Guard = 0; Guard < 200 && U < U1 - 5.0; ++Guard)
			{
				// taken already?
				const FVector2D Probe = F.Mid + F.Along * (U + 2.0) + F.In * 6.0;
				bool bTaken = false;
				for (int32 LI : C.LotIndex.Near(BBoxOfPoint(Probe, 0.5)))
				{
					if (Inside(Probe, C.Lots[LI].LimitBox)) bTaken = true;
				}
				if (bTaken)
				{
					U += 2.0;
					Last = INDEX_NONE;
					PartyRun = 0;
					continue;
				}
				int32 Got = INDEX_NONE;
				const double Storeys = F.Fabric * std::exp(Rng.Gauss(0.0, PartyRun > 0 ? 0.08 : 0.16));
				for (int32 K : Choose(F, U + 6.0, U1 - U, Storeys, PartyRun, 0, false, Most))
				{
					FLot G;
					const bool bTouch = PartyRun > 0 && Units[K].bParty;
					const double Air = Last == INDEX_NONE || bTouch ? 0.0 : FMath::Max(0.0, 0.97 - Units[Last].Side[Cl] - Units[K].Side[Cl]);
					if (U + Air + Units[K].Span[Cl] > U1 + 0.01 || !Stand(K, F, U + Air + Units[K].Span[Cl] / 2.0, G)) continue;
					Commit(K, F, G);
					U += Air;
					Got = K;
					break;
				}
				if (Got == INDEX_NONE)
				{
					U += bInfill ? 2.5 : 1.5;
					Last = INDEX_NONE;
					PartyRun = 0;
					continue;
				}
				U += Units[Got].Span[Cl];
				PartyRun = Units[Got].bParty ? PartyRun + 1 : 0;
				Last = Got;
				if (PartyRun > 0) continue;
				// the air between: alleys downtown, side gardens in the suburbs, yards round the works
				const double Roll = Rng.Random();
				const double Before = U;
				if (bSuburb) U += Rng.Uniform(5.0, 13.0);
				else if (F.bEstate) U += Rng.Uniform(4.0, 11.0);
				else if (bWorks) U += Roll < 0.5 ? Rng.Uniform(2.0, 9.0) : 0.0;
				else if (F.District == TEXT("residential")) U += Roll < 0.3 ? Rng.Uniform(2.0, 6.0) : 0.0;
				else U += Roll < 0.12 ? Rng.Uniform(1.5, 3.5) : 0.0;
				if (U > Before) Last = INDEX_NONE;
			}
		}

		/** Now and then a lot nobody built on: a car park, a small green, a yard. */
		void OpenLots()
		{
			for (int32 I = 0; I < Fronts.Num(); ++I)
			{
				const FFront& F = Fronts[I];
				const FString& D = F.District;
				const double Chance = D == TEXT("downtown") ? 0.05 : D == TEXT("commercial_strip") ? 0.12 : D == TEXT("industrial") ? 0.08
					: D == TEXT("harbour") ? 0.07 : D == TEXT("suburbs") ? 0.03 : D == TEXT("old_town") ? 0.03 : 0.045;
				if (Rng.Random() > (F.bEstate ? 0.35 : Chance * (F.U1 - F.U0) / 30.0)) continue;
				const double Wide = F.U1 - F.U0;
				const double W = FMath::Min(Wide, Rng.Uniform(16.0, 30.0));
				const bool bLeft = Rng.Random() < 0.5;
				const double Green = F.bEstate ? 0.7 : D == TEXT("residential") || D == TEXT("suburbs") || D == TEXT("civic") ? 0.65 : D == TEXT("old_town") ? 0.5 : 0.15;
				Open(F, bLeft ? F.U0 : F.U1 - W, bLeft ? F.U0 + W : F.U1, Rng.Random() < Green ? TEXT("greensward") : TEXT("car_park"));
			}
		}

		/** The faces, ends and gaps the slots left: both sides of every town road once more. */
		int32 Infill()
		{
			const int32 Before = C.Lots.Num();
			for (int32 RI = 0; RI < C.Roads.Num(); ++RI)
			{
				const FRoad R = C.Roads[RI];
				if (R.bBridge || R.bFarmTrack || R.Kind != TEXT("asphalt") || R.Street < 0) continue;
				const double Len = Dist(R.A, R.B);
				if (Len < 7.0) continue;
				const FVector2D Dir = (R.B - R.A) / Len;
				for (int32 Side = -1; Side <= 1; Side += 2)
				{
					FFront F;
					F.Along = Dir;
					F.In = FVector2D(-Dir.Y * Side, Dir.X * Side);
					F.Street = R.Street;
					F.Road = RI;
					F.Depth = 21.0;
					Orient(F);
					// in pieces, so the district and the height follow the road
					for (double T = 0.0; T < Len - 6.0; T += 45.0)
					{
						const double T1 = FMath::Min(Len, T + 45.0);
						F.Mid = R.A + Dir * ((T + T1) / 2.0) + F.In * (R.RoadW * 0.5 + R.CurbW + 0.35);
						F.U0 = -(T1 - T) / 2.0;
						F.U1 = -F.U0;
						const FVector2D P = F.Mid + F.In * 8.0;
						if (!(C.MinX + 3.0 < P.X && P.X < C.MaxX - 3.0 && C.MinZ + 3.0 < P.Y && P.Y < C.MaxZ - 3.0)) continue;
						F.District = C.DistrictAt(P);
						if (F.District != TEXT("downtown") && F.District != TEXT("old_town") && F.District != TEXT("commercial_strip")
							&& F.District != TEXT("residential") && F.District != TEXT("harbour") && F.District != TEXT("civic")) continue;
						F.bEstate = false;
						SetHeights(F);
						if (F.bEstate) continue; // its open grass stays open
						Fill(F, true);
					}
				}
			}
			return C.Lots.Num() - Before;
		}

		/** A look for every building: not its neighbours', and not its twin's while the twin is in view. */
		void Facades()
		{
			FMAPyRandom RngF(FString::Printf(TEXT("facade:%d"), C.Seed));
			TArray<int32> Options[(int32)MACityFacade::EWall::Num];
			for (int32 W = 0; W < (int32)MACityFacade::EWall::Num; ++W) Options[W] = MACityFacade::LooksOf((MACityFacade::EWall)W);
			TMap<FString, TArray<int32>> Twins;
			for (int32 I = 0; I < C.Lots.Num(); ++I)
			{
				FLot& L = C.Lots[I];
				L.Facade = INDEX_NONE;
				const TArray<int32>& From = Options[(int32)MACityFacade::KindOf(C.Arch(L.Arch).Wall)];
				TArray<double> Cost;
				for (int32 K = 0; K < From.Num(); ++K) Cost.Add(RngF.Uniform(0.0, 1.0));
				for (int32 O : C.LotIndex.Near(BBoxOfPoint(L.Centre, 40.0)))
				{
					const int32 Slot = O < I ? From.IndexOfByKey(C.Lots[O].Facade) : INDEX_NONE;
					if (Slot != INDEX_NONE) Cost[Slot] += 2.0 * FMath::Max(0.0, 1.0 - Dist(C.Lots[O].Centre, L.Centre) / 45.0);
				}
				TArray<int32>& Same = Twins.FindOrAdd(L.Arch);
				for (int32 O : Same)
				{
					const int32 Slot = From.IndexOfByKey(C.Lots[O].Facade);
					if (Slot != INDEX_NONE) Cost[Slot] += 3.0 * FMath::Max(0.0, 1.0 - Dist(C.Lots[O].Centre, L.Centre) / 260.0);
				}
				int32 Best = 0;
				for (int32 K = 1; K < From.Num(); ++K)
				{
					if (Cost[K] < Cost[Best]) Best = K;
				}
				L.Facade = From[Best];
				Same.Add(I);
			}
		}

		/** Slots side by side on one straight stretch of street become one front, so wide buildings find room. */
		void Join(const TArray<int32>& Order, const TArray<uint8>& Taken)
		{
			const TArray<MACityStreets::FSlot>& Slots = C.Town.Slots;
			TArray<uint8> Free;
			Free.SetNumZeroed(Slots.Num());
			for (int32 I : Order) Free[I] = Taken[I] == 0;
			// the plan lays the slots of one side of a street one after the other
			auto Follows = [&](int32 I)
			{
				if (I < 0 || I + 1 >= Slots.Num() || !Free[I] || !Free[I + 1]) return false;
				const MACityStreets::FSlot &A = Slots[I], &B = Slots[I + 1];
				if (A.Street != B.Street || A.District != B.District) return false;
				if (FVector2D::DotProduct(A.Along, B.Along) < 0.9995 || FVector2D::DotProduct(A.Inward, B.Inward) < 0.99) return false;
				const FVector2D To = B.Corners[0] - A.Corners[1];
				const double Gap = FVector2D::DotProduct(To, A.Along);
				return Gap > -0.5 && Gap < 7.0 && std::abs(FVector2D::DotProduct(To, A.Inward)) < 0.35; // a side street is wider
			};
			for (int32 I : Order)
			{
				if (!Free[I]) continue;
				int32 From = I, To = I;
				auto Long = [&]() { return Dist(Slots[From].Corners[0], Slots[To].Corners[1]) > 62.0; };
				while (!Long() && Follows(To)) ++To;
				while (!Long() && Follows(From - 1)) --From;
				FFront F = FrontOf(Slots[I]);
				if (From != To)
				{
					const FVector2D A = C.WorldToLocal(Slots[From].Corners[0]), B = C.WorldToLocal(Slots[To].Corners[1]);
					const double Len = Dist(A, B);
					F.Mid = (A + B) * 0.5;
					F.Along = (B - A) / Len;
					const FVector2D Across(-F.Along.Y, F.Along.X);
					F.In = FVector2D::DotProduct(Across, F.In) > 0.0 ? Across : -Across;
					F.U1 = Len * 0.5;
					F.U0 = -F.U1;
					for (int32 K = From; K <= To; ++K) F.Depth = FMath::Max(F.Depth, Slots[K].DepthM);
					Orient(F);
				}
				for (int32 K = From; K <= To; ++K) Free[K] = 0;
				// the plan's rows are thin: the yards behind them are free too (Stand looks at what is there)
				F.Depth += F.District == TEXT("suburbs") ? 2.0 : F.District == TEXT("old_town") ? 4.0 : F.District == TEXT("industrial") ? 0.0 : 7.0;
				Fronts.Add(F);
			}
		}

		void Run(const TArray<int32>& Order)
		{
			TArray<uint8> Taken;
			Taken.SetNumZeroed(C.Town.Slots.Num());
			// the ground of the world's places first: nothing else may stand there
			Places(Order, Taken);
			const int32 Rows = Fronts.Num(); // the malls' rows
			Plots = Order.Num();
			Join(Order, Taken);
			SetCentres();
			for (int32 I = Rows; I < Fronts.Num(); ++I) SetHeights(Fronts[I]);
			Few();
			OpenLots();
			Towers();
			for (const FFront& F : Fronts) Fill(F, false);
			const int32 Slots = C.Lots.Num();
			const int32 More = Infill();

			int32 ByHeight[5] = {0, 0, 0, 0, 0};
			for (const FLot& L : C.Lots)
			{
				const int32 N = C.Arch(L.Arch).Floors;
				ByHeight[N <= 2 ? 0 : N <= 4 ? 1 : N <= 7 ? 2 : N <= 15 ? 3 : 4]++;
			}
			Facades();
			C.Notes.Add(FString::Printf(TEXT("streets: %d buildings on the slots, %d between them (%d tries); floors 1-2: %d, 3-4: %d, 5-7: %d, 8-15: %d, 16 up: %d"),
				Slots, More, Tries, ByHeight[0], ByHeight[1], ByHeight[2], ByHeight[3], ByHeight[4]));
		}
	};

	bool IsPartyWalled(const FSpec& S)
	{
		return S.Footprint.Num() == 4 && S.EdgeClear.Num() == 4 && S.EdgeClear[1] <= 0.1 && S.EdgeClear[3] <= 0.1;
	}

	void FRollCity::FillSlots(const TArray<int32>& Order)
	{
		FCityPlacer(*this).Run(Order);
	}
}
