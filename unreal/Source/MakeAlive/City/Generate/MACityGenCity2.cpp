#include "MACityGenInternal.h"
#include "MACityPropGen.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace MACityGenDetail
{
	static const FString FloorYStr = TEXT("0.42");

	// ------------------------------------------------------------------ storefronts + library reconcile

	void FRollCity::StorefrontAssign()
	{
		if (Lots.Num() == 0)
		{
			return;
		}
		TMap<FString, int32> Counts;
		for (const FLot& L : Lots)
		{
			Counts.FindOrAdd(L.Arch)++;
		}
		// supermarket gets its program so it is never taken as a storefront shell
		{
			const FString* Sup = RoleToArch.Find(TEXT("supermarket"));
			if (Sup)
			{
				FSpec& Sp = ArchMut(*Sup);
				Sp.Program = TEXT("supermarket");
				Sp.bHasProgram = true;
			}
		}
		auto Variant = [&](const FString& Program, const TArray<int32>& LotIdxs)
		{
			if (LotIdxs.Num() == 0)
			{
				return;
			}
			const FString Shell = Lots[LotIdxs[0]].Arch;
			FSpec Spec = Arch(Shell);
			const FString Key = Shell + TEXT("__store_") + Program;
			Spec.Id = Key;
			Spec.Program = Program;
			Spec.bHasProgram = true;
			const int32 NewIdx = Archetypes.Num();
			Archetypes.Add(Spec);
			ArchIndex.Add(Key, NewIdx);
			// roles[program] = key
			bool bFoundRole = false;
			for (TPair<FString, FString>& P : RolePairs)
			{
				if (P.Key == Program)
				{
					P.Value = Key;
					bFoundRole = true;
					break;
				}
			}
			if (!bFoundRole)
			{
				RolePairs.Add(TPair<FString, FString>(Program, Key));
			}
			RoleToArch.Add(Program, Key);
			Counts.FindOrAdd(Shell) -= LotIdxs.Num();
			RoleOf.Add(Key, Program);
			for (int32 LI : LotIdxs)
			{
				Lots[LI].Arch = Key;
			}
		};
		TArray<int32> Gas;
		for (int32 I = 0; I < Lots.Num(); ++I)
		{
			if (Lots[I].bHasProvision && Lots[I].ProvisionRole == TEXT("gas_station"))
			{
				Gas.Add(I);
			}
		}
		Variant(TEXT("convenience"), Gas);
		FMAPyRandom RngS(FString::Printf(TEXT("storefronts:%d"), Seed));
		TArray<TArray<int32>> Groups;
		const TCHAR* GroupRoles[6] = {TEXT("shop"), TEXT("walkup_a"), TEXT("walkup_c"), TEXT("slab"), TEXT("tower_b"), TEXT("tower_a")};
		for (const TCHAR* Role : GroupRoles)
		{
			TArray<int32> Pool;
			for (int32 I = 0; I < Lots.Num(); ++I)
			{
				const FLot& L = Lots[I];
				if (RoleOfArch(L.Arch) != Role || L.bHasProvision || L.bMainStreet)
				{
					continue;
				}
				const FSpec& Sp = Arch(L.Arch);
				if (Sp.bHasProgram)
				{
					continue;
				}
				Pool.Add(I);
			}
			Pool.StableSort([this](int32 IA, int32 IB)
			{
				return Lots[IA].Id.Compare(Lots[IB].Id, ESearchCase::CaseSensitive) < 0;
			});
			RngS.Shuffle(Pool);
			Groups.Add(MoveTemp(Pool));
		}
		TArray<FString> Programs;
		if (Gas.Num() > 0)
		{
			Programs.Add(TEXT("pizza"));
			Programs.Add(TEXT("burger"));
		}
		else
		{
			Programs.Add(TEXT("pizza"));
			Programs.Add(TEXT("burger"));
			Programs.Add(TEXT("convenience"));
		}
		for (const FString& Program : Programs)
		{
			bool bDone = false;
			for (TArray<int32>& Pool : Groups)
			{
				if (Pool.Num() > 0 && Counts.FindOrAdd(Lots[Pool[Pool.Num() - 1]].Arch) > 1)
				{
					const int32 Pick = Pool.Pop();
					TArray<int32> One;
					One.Add(Pick);
					Variant(Program, One);
					bDone = true;
					break;
				}
			}
			if (!bDone)
			{
				// Python raises ValueError here; the city cannot be built.
				Gaps.Add(FString::Printf(TEXT("No spare commercial lot for %s in seed %d"), *Program, Seed));
			}
		}
	}

	void FRollCity::ReconcileLibrary()
	{
		TSet<FString> Used;
		for (const FSpec& A : Archetypes)
		{
			if (Library.ById.Contains(A.Id))
			{
				Used.Add(A.Id);
			}
		}
		const int32 NumArch = Archetypes.Num();
		for (int32 I = 0; I < NumArch; ++I)
		{
			const FString OldId = Archetypes[I].Id;
			if (Library.ById.Contains(OldId))
			{
				continue;
			}
			const FSpec OldSpec = Archetypes[I];
			const FString Prog = OldSpec.bHasProgram ? OldSpec.Program : FString();
			const bool bHasProg = OldSpec.bHasProgram;
			TArray<const FLibraryEntry*> Cand;
			for (const FLibraryEntry& E : Library.Entries)
			{
				if (bHasProg && E.bHasProgram && E.Program == Prog && !Used.Contains(E.Id))
				{
					Cand.Add(&E);
				}
			}
			if (Cand.Num() == 0)
			{
				for (const FLibraryEntry& E : Library.Entries)
				{
					if (bHasProg && E.bHasProgram && E.Program == Prog && E.Id != OldId)
					{
						Cand.Add(&E);
					}
				}
			}
			if (Cand.Num() == 0)
			{
				Gaps.Add(FString::Printf(TEXT("library has no entry for business program %s (was %s)"), *Prog, *OldId));
				continue;
			}
			double FMinX = 0.0, FMaxX = 0.0, FMinY = 0.0, FMaxY = 0.0;
			if (OldSpec.Footprint.Num() > 0)
			{
				FMinX = FMaxX = OldSpec.Footprint[0].X;
				FMinY = FMaxY = OldSpec.Footprint[0].Y;
				for (const FVector2D& P : OldSpec.Footprint)
				{
					FMinX = FMath::Min(FMinX, P.X);
					FMaxX = FMath::Max(FMaxX, P.X);
					FMinY = FMath::Min(FMinY, P.Y);
					FMaxY = FMath::Max(FMaxY, P.Y);
				}
			}
			const double Fw = FMaxX - FMinX;
			const double Fd = FMaxY - FMinY;
			const double Lw = OldSpec.LotW;
			const double Ld = OldSpec.LotD;
			auto ScoreLess = [&](const FLibraryEntry* E, const FLibraryEntry* B)
			{
				int32 A0 = (E->Style == OldSpec.Sector) ? 0 : 1;
				int32 B0 = (B->Style == OldSpec.Sector) ? 0 : 1;
				if (A0 != B0) return A0 < B0;
				int32 A1 = (E->Use == OldSpec.Use) ? 0 : 1;
				int32 B1 = (B->Use == OldSpec.Use) ? 0 : 1;
				if (A1 != B1) return A1 < B1;
				int32 A2 = (E->Size == OldSpec.Size) ? 0 : 1;
				int32 B2 = (B->Size == OldSpec.Size) ? 0 : 1;
				if (A2 != B2) return A2 < B2;
				int32 A3 = (E->Shape == OldSpec.Shape) ? 0 : 1;
				int32 B3 = (B->Shape == OldSpec.Shape) ? 0 : 1;
				if (A3 != B3) return A3 < B3;
				const double A4 = R6(std::hypot(E->FpW - Fw, E->FpD - Fd));
				const double B4 = R6(std::hypot(B->FpW - Fw, B->FpD - Fd));
				if (A4 != B4) return A4 < B4;
				const double A5 = R6(std::hypot(E->LotW - Lw, E->LotD - Ld));
				const double B5 = R6(std::hypot(B->LotW - Lw, B->LotD - Ld));
				if (A5 != B5) return A5 < B5;
				return E->Id.Compare(B->Id, ESearchCase::CaseSensitive) < 0;
			};
			Cand.StableSort([&](const FLibraryEntry& A, const FLibraryEntry& B) { return ScoreLess(&A, &B); });
			const FLibraryEntry* Pick = Cand[0];
			const FSpec SpecBefore = Archetypes[I];

			// P326: swap, recompute the affected lots' boxes, and accept only a pick that creates no new overlap or door block
			auto TrySwap = [&](const FLibraryEntry* E, TArray<TPair<int32, FLot>>& Out, bool bForce) -> bool
			{
				Out.Reset();
				Archetypes[I] = E->Spec;
				ArchIndex.Remove(OldId);
				ArchIndex.Add(E->Id, I);
				bool bOk = true;
				for (int32 LIdx = 0; LIdx < Lots.Num() && (bOk || bForce); ++LIdx)
				{
					const FLot& L = Lots[LIdx];
					if (L.Arch != OldId) continue;
					FLot G;
					Geometry(E->Id, L.Pl, L.RoadIndex, G);
					const bool bTown = L.LotPoly.Num() == L.LimitBox.Num() && L.LotPoly.Num() > 0 && L.LotPoly[0] == L.LimitBox[0];
					if (bTown) G.LotPoly = G.LimitBox;
					G.Id = L.Id;
					G.Centre = L.Centre;
					G.RoadIndex = L.RoadIndex;
					const TArray<int32> Near = LotIndex.Near(BBoxOf(G.LimitBox, 4.0));
					TArray<int32> Others;
					for (int32 OI : Near)
					{
						if (OI == LIdx) continue;
						Others.Add(OI);
						const FLot& O = Lots[OI];
						if (Overlaps(G.FpPoly, O.FpPoly) || Overlaps(G.LimitBox, O.LimitBox, 0.02))
						{
							bOk = false;
							break;
						}
					}
					if (bOk && !DoorClear(G, Others)) bOk = false;
					Out.Emplace(LIdx, MoveTemp(G));
				}
				if (!bOk && !bForce)
				{
					Archetypes[I] = SpecBefore;
					ArchIndex.Remove(E->Id);
					ArchIndex.Add(OldId, I);
				}
				return bOk;
			};
			TArray<TPair<int32, FLot>> NewLots;
			bool bAccepted = false;
			for (const FLibraryEntry* E : Cand)
			{
				if (TrySwap(E, NewLots, false))
				{
					Pick = E;
					bAccepted = true;
					break;
				}
			}
			if (!bAccepted)
			{
				// try smaller matching-role / matching-use entries before giving up; never force-accept a colliding swap
				const FString OldRole = RoleOfArch(OldId);
				const double OldArea = FMath::Max(0.0, Fw) * FMath::Max(0.0, Fd);
				TArray<const FLibraryEntry*> Fallback;
				for (const FLibraryEntry& E : Library.Entries)
				{
					if (E.Id == OldId) continue;
					const bool bRoleMatch = (!OldRole.IsEmpty() && E.Role == OldRole) || (!OldSpec.Use.IsEmpty() && E.Use == OldSpec.Use);
					if (!bRoleMatch) continue;
					if (E.FpW * E.FpD <= OldArea + 1e-3 || (E.FpW <= Fw + 0.5 && E.FpD <= Fd + 0.5))
					{
						Fallback.Add(&E);
					}
				}
				Fallback.StableSort([&](const FLibraryEntry& A, const FLibraryEntry& B)
				{
					const int32 AU = Used.Contains(A.Id) ? 1 : 0;
					const int32 BU = Used.Contains(B.Id) ? 1 : 0;
					if (AU != BU) return AU < BU;
					const int32 AR = (!OldRole.IsEmpty() && A.Role == OldRole) ? 0 : 1;
					const int32 BR = (!OldRole.IsEmpty() && B.Role == OldRole) ? 0 : 1;
					if (AR != BR) return AR < BR;
					const double AA = A.FpW * A.FpD;
					const double BA = B.FpW * B.FpD;
					if (AA != BA) return AA < BA;
					return A.Id.Compare(B.Id, ESearchCase::CaseSensitive) < 0;
				});
				for (const FLibraryEntry* E : Fallback)
				{
					if (TrySwap(E, NewLots, false))
					{
						Pick = E;
						bAccepted = true;
						break;
					}
				}
			}
			if (!bAccepted)
			{
				// keep the non-overlapping original spec instead of introducing a collision
				Gaps.Add(FString::Printf(TEXT("library swap %s -> %s skipped: overlaps a neighbour or blocks a door"), *OldId, *Pick->Id));
				continue;
			}
			const FString NewId = Pick->Id;
			Used.Add(NewId);
			for (TPair<int32, FLot>& NL : NewLots)
			{
				FLot& L = Lots[NL.Key];
				L.Arch = NewId;
				L.LotPoly = NL.Value.LotPoly;
				L.FpPoly = NL.Value.FpPoly;
				L.LimitBox = NL.Value.LimitBox;
				L.LimitPadM = NL.Value.LimitPadM;
				L.Fronts = NL.Value.Fronts;
			}
			for (TPair<FString, FString>& P : RolePairs)
			{
				if (P.Value == OldId)
				{
					P.Value = NewId;
					RoleToArch.Add(P.Key, NewId);
				}
			}
			if (const FString* OldRole = RoleOf.Find(OldId))
			{
				const FString R = *OldRole;
				RoleOf.Remove(OldId);
				RoleOf.Add(NewId, R);
			}
		}
	}

	// ------------------------------------------------------------------ unique id

	FString FRollCity::UniqueId(const FString& Base)
	{
		if (!UsedIds.Contains(Base))
		{
			UsedIds.Add(Base);
			return Base;
		}
		int32 K = 2;
		while (UsedIds.Contains(FString::Printf(TEXT("%s_%d"), *Base, K)))
		{
			++K;
		}
		const FString Out = FString::Printf(TEXT("%s_%d"), *Base, K);
		UsedIds.Add(Out);
		return Out;
	}

	// ------------------------------------------------------------------ wave 3 parcels

	void FRollCity::BuildWave3()
	{
		FMAPyRandom RngW(FString::Printf(TEXT("wave3:%d"), Seed));
		struct FParcel
		{
			TArray<FVector2D> Poly;
			FVector2D C = FVector2D::ZeroVector;
			FVector2D U = FVector2D(1.0, 0.0);
			double W = 0.0;
			double D = 0.0;
			int32 Ts = 1;
			int32 Road = -1;
			int32 Side = 1;
		};
		TArray<FParcel> Parcels;
		FIndex Index;
		TArray<int32> RoadIdx;
		for (int32 I = 0; I < Roads.Num(); ++I)
		{
			const FRoad& R = Roads[I];
			if (R.Tier <= 4 && !R.bMilitaryAccess && !R.bMilitaryParade)
			{
				RoadIdx.Add(I);
			}
		}
		const int32 TargetN = ClampI((int32)((double)Lots.Num() * 2.0), 24, 200);
		if (Included.Num() == 0)
		{
			return;
		}
		auto Ok = [&](const TArray<FVector2D>& Poly)
		{
			for (const FVector2D& P : Poly)
			{
				if (!(MinX + 3.0 < P.X && P.X < MaxX - 3.0 && MinZ + 3.0 < P.Y && P.Y < MaxZ - 3.0))
				{
					return false;
				}
			}
			for (const FVector2D& P : Poly)
			{
				if (!InUrbanCell(P)) return false;
			}
			if (!AreaFree(Poly)) return false;
			for (int32 OI : LotIndex.Near(BBoxOf(Poly, 2.0)))
			{
				if (PolyPolyDist(Poly, Lots[OI].LotPoly) < 0.5) return false;
			}
			for (int32 OI : Index.Near(BBoxOf(Poly, 1.0)))
			{
				if (PolyPolyDist(Poly, Parcels[OI].Poly) < 0.3) return false;
			}
			return true;
		};
		auto SizeFor = [&](const FVector2D& C)
		{
			const FString Z = ZoneOf(C);
			if (Z == TEXT("core"))
			{
				static const int32 Opt[3] = {4, 5, 4};
				return Opt[RngW.ChoiceIndex(3)];
			}
			if (Z == TEXT("mid"))
			{
				static const int32 Opt[2] = {2, 3};
				return Opt[RngW.ChoiceIndex(2)];
			}
			return 1;
		};
		auto DimsOf = [](int32 Ts, double& Wl, double& Wh, double& Dl, double& Dh)
		{
			switch (Ts)
			{
			case 1: Wl = 12; Wh = 16; Dl = 14; Dh = 18; break;
			case 2: Wl = 14; Wh = 18; Dl = 16; Dh = 20; break;
			case 3: Wl = 16; Wh = 20; Dl = 18; Dh = 22; break;
			case 4: Wl = 19; Wh = 23; Dl = 20; Dh = 24; break;
			default: Wl = 22; Wh = 26; Dl = 22; Dh = 26; break;
			}
		};
		auto AddParcel = [&](const FVector2D& C, const FVector2D& U, double W, double D, int32 Ts, int32 Road, int32 Side) -> int32
		{
			const double Hw = W / 2.0, Hd = D / 2.0;
			const double Vx = -U.Y, Vz = U.X;
			TArray<FVector2D> Poly;
			Poly.Add(FVector2D(R2(C.X - U.X * Hw - Vx * Hd), R2(C.Y - U.Y * Hw - Vz * Hd)));
			Poly.Add(FVector2D(R2(C.X + U.X * Hw - Vx * Hd), R2(C.Y + U.Y * Hw - Vz * Hd)));
			Poly.Add(FVector2D(R2(C.X + U.X * Hw + Vx * Hd), R2(C.Y + U.Y * Hw + Vz * Hd)));
			Poly.Add(FVector2D(R2(C.X - U.X * Hw + Vx * Hd), R2(C.Y - U.Y * Hw + Vz * Hd)));
			if (!Ok(Poly))
			{
				return -1;
			}
			FParcel P;
			P.Poly = Poly;
			P.C = C;
			P.U = U;
			P.W = W;
			P.D = D;
			P.Ts = Ts;
			P.Road = Road;
			P.Side = Side;
			const int32 Idx = Parcels.Num();
			Parcels.Add(MoveTemp(P));
			Index.Add(Idx, BBoxOf(Parcels[Idx].Poly));
			return Idx;
		};
		for (int32 RI : RoadIdx)
		{
			if (Parcels.Num() >= TargetN) break;
			const FRoad& R = Roads[RI];
			const double L = Dist(R.A, R.B);
			if (L < 12.0) continue;
			const FVector2D U((R.B.X - R.A.X) / L, (R.B.Y - R.A.Y) / L);
			const double Hw = R.RoadW / 2.0 + R.CurbW;
			for (int32 Side : {-1, 1})
			{
				const FVector2D M(-U.Y * Side, U.X * Side);
				double T = 1.0;
				while (T < L - 6.0 && Parcels.Num() < TargetN)
				{
					const FVector2D F(R.A.X + U.X * T + M.X * Hw, R.A.Y + U.Y * T + M.Y * Hw);
					const int32 Ts = SizeFor(F);
					double Wl, Wh, Dl, Dh;
					DimsOf(Ts, Wl, Wh, Dl, Dh);
					const double W = R2(RngW.Uniform(Wl, Wh));
					const double D = R2(RngW.Uniform(Dl, Dh));
					const FVector2D C(F.X + U.X * W / 2.0 + M.X * (D / 2.0 + 0.05), F.Y + U.Y * W / 2.0 + M.Y * (D / 2.0 + 0.05));
					const int32 P = (T + W <= L) ? AddParcel(C, U, W, D, Ts, RI, Side) : -1;
					if (P >= 0)
					{
						T += W + 0.6;
					}
					else
					{
						T += 3.0;
					}
				}
			}
		}
		const int32 FrontCount = Parcels.Num();
		for (int32 I = 0; I < FrontCount; ++I)
		{
			if (Parcels.Num() >= TargetN) break;
			const FParcel P = Parcels[I];
			const int32 Side = P.Side;
			const FVector2D U = P.U;
			const FVector2D M(-U.Y * Side, U.X * Side);
			const double D2 = P.D;
			const FVector2D C(P.C.X + M.X * (P.D / 2.0 + 1.0 + D2 / 2.0), P.C.Y + M.Y * (P.D / 2.0 + 1.0 + D2 / 2.0));
			AddParcel(C, U, P.W, D2, FMath::Max(1, P.Ts - 1), P.Road, Side);
		}
		Wave3Lots.Reset();
		for (int32 K = 0; K < Parcels.Num(); ++K)
		{
			const FParcel& P = Parcels[K];
			const FVector2D U = P.U;
			const int32 Side = P.Side;
			const FVector2D N(U.Y * Side, -U.X * Side);
			double Rot = R2(Degrees(std::atan2(N.X, N.Y)));
			if (Rot <= -180.0) Rot = R2(Rot + 360.0);
			const FVector2D C = P.C;
			const FString Dist = DistrictLegacy(C);
			FWave3 W;
			W.Id = FString::Printf(TEXT("c%d_w3_%03d"), Seed, K);
			W.Center = FVector2D(R2(C.X), R2(C.Y));
			W.W = P.W;
			W.D = P.D;
			W.RotY = Rot;
			W.District = Dist;
			W.WorldDistrict = DistrictAt(C);
			const FString Sid = SettlementAt(C);
			W.SettlementId = Sid.IsEmpty() ? Settlements[TargetIdx].Id : Sid;
			W.TargetSize = P.Ts;
			W.Sector = DistrictSector(Dist);
			W.RoadId = Roads[P.Road].Id;
			W.Polygon = P.Poly;
			Wave3Lots.Add(MoveTemp(W));
		}
		Wave3Index.Reset(40.0);
		for (int32 I = 0; I < Wave3Lots.Num(); ++I)
		{
			Wave3Index.Add(I, BBoxOf(Wave3Lots[I].Polygon));
		}
	}

	// ------------------------------------------------------------------ forest

	bool FRollCity::TreeFree(const FVector2D& P) const
	{
		const double X = P.X, Z = P.Y;
		if (!(MinX + 4.0 < X && X < MaxX - 4.0 && MinZ + 4.0 < Z && Z < MaxZ - 4.0)) return false;
		if (IsWaterPoint(P)) return false;
		if (InCorridor(P, 2.0) >= 0) return false;
		if (bHasMilitaryPad && (Inside(P, MilitaryPad) || PointPolyDist(P, MilitaryPad) < 2.0)) return false;
		// P326: no forest inside any dense or commercial district (the alleys between its blocks included)
		auto IsDenseDistrict = [](const FString& Dst)
		{
			return Dst == TEXT("downtown") || Dst == TEXT("old_town") || Dst == TEXT("commercial_strip")
				|| Dst == TEXT("civic") || Dst == TEXT("harbour") || Dst == TEXT("industrial");
		};
		if (IsDenseDistrict(DistrictAt(P))) return false;
		for (int32 OI : LotIndex.Near(FBox{X - 24.0, Z - 24.0, X + 24.0, Z + 24.0}))
		{
			const FLot& L = Lots[OI];
			const double DistLot = Inside(P, L.LotPoly) ? 0.0 : PointPolyDist(P, L.LotPoly);
			if (DistLot < 2.5) return false;
			if (DistLot < 22.0)
			{
				// dense district or multi-storey (10 m and up, or three floors): 22 m clears every alley and gap between
				// two such blocks (26 m wide and less) as well as their setbacks and courtyards
				const bool bDenseDst = IsDenseDistrict(DistrictAt(L.Centre));
				const bool bTall = ArchIndex.Contains(L.Arch) && (SpecHeight(Arch(L.Arch)) >= 10.0 || Arch(L.Arch).Floors >= 3);
				if (bDenseDst || bTall) return false;
			}
			// P326: keep every exterior door and shopfront clear
			if (DistLot < 4.5)
			{
				for (const FMACityDoor& D : L.Fronts.Doors)
				{
					if (Dist(P, FVector2D(D.AtM.X, D.AtM.Z)) < 3.5) return false;
				}
				for (const FMACityDoor& D : L.Fronts.Shopfronts)
				{
					if (Dist(P, FVector2D(D.AtM.X, D.AtM.Z)) < 3.5) return false;
				}
			}
		}
		for (int32 OI : Wave3Index.Near(FBox{X - 2.0, Z - 2.0, X + 2.0, Z + 2.0}))
		{
			if (Inside(P, Wave3Lots[OI].Polygon) || PointPolyDist(P, Wave3Lots[OI].Polygon) < 1.0) return false;
		}
		for (int32 FI : FarmIndex.Near(FBox{X - 2.0, Z - 2.0, X + 2.0, Z + 2.0}))
		{
			if (Inside(P, Farms[FI].Polygon) || PointPolyDist(P, Farms[FI].Polygon) < 1.5) return false;
		}
		for (int32 PIdx : PlazaIndex.Near(FBox{X - 1.0, Z - 1.0, X + 1.0, Z + 1.0}))
		{
			if (Inside(P, Plazas[PIdx].Polygon)) return false;
		}
		for (int32 WI : BlockIndex.Near(FBox{X - 3.0, Z - 3.0, X + 3.0, Z + 3.0}))
		{
			const FWall& W = Walls[WI];
			if (PointSegment(P, W.A, W.B) < 2.0) return false;
		}
		return true;
	}

	void FRollCity::BuildForest()
	{
		FMAPyRandom RngF(FString::Printf(TEXT("forest:%d"), Seed));
		int32 FCells = 0;
		for (int32 R = 0; R < CropRows; ++R)
		{
			for (int32 C = 0; C < CropCols; ++C)
			{
				if (ForestMask[R][C] && WaterChar[R][C] == TEXT('.')) ++FCells;
			}
		}
		const double ForestAreaKm2 = (double)FCells * (double)CellM * (double)CellM / 1e6;
		// P347: 6500 -> 5600 trees per km2 (the runtime forest costs masked overdraw; ~15% fewer instances)
		int32 Target = ClampI(RoundInt(ForestAreaKm2 * 5600.0), 400, 9500);
		if (ForestAreaKm2 <= 1e-6) Target = 0;
		TArray<FVector2D> Pts;
		// P326: spatial hash so no two trees stand closer than MinTreeGap
		const double MinTreeGap = 2.6;
		TMap<int64, TArray<FVector2D>> Hash;
		auto CellKey = [&](int32 Cx, int32 Cz) -> int64 { return ((int64)Cx << 32) ^ (int64)(uint32)Cz; };
		auto TooClose = [&](const FVector2D& P) -> bool
		{
			const int32 Cx = (int32)std::floor(P.X / MinTreeGap), Cz = (int32)std::floor(P.Y / MinTreeGap);
			for (int32 Dx = -1; Dx <= 1; ++Dx)
			{
				for (int32 Dz = -1; Dz <= 1; ++Dz)
				{
					if (const TArray<FVector2D>* Cell = Hash.Find(CellKey(Cx + Dx, Cz + Dz)))
					{
						for (const FVector2D& Q : *Cell)
						{
							if (Dist(P, Q) < MinTreeGap) return true;
						}
					}
				}
			}
			return false;
		};
		auto HashAdd = [&](const FVector2D& P)
		{
			Hash.FindOrAdd(CellKey((int32)std::floor(P.X / MinTreeGap), (int32)std::floor(P.Y / MinTreeGap))).Add(P);
		};
		if (Target > 0)
		{
			int32 Attempts = 0;
			while (Pts.Num() < Target && Attempts < 3)
			{
				++Attempts;
				double Spacing = FMath::Max(3.0, std::sqrt(FMath::Max(ForestAreaKm2 * 1e6 / (double)FMath::Max(Target, 1), 1.0))
					* std::pow(0.9, (double)(Attempts - 1)));
				Spacing = FMath::Min(Spacing, 40.0);
				const int32 Nx = (int32)((MaxX - MinX) / Spacing) + 1;
				const int32 Nz = (int32)((MaxZ - MinZ) / Spacing) + 1;
				const double Ph = RngF.Uniform(0.0, 6.28);
				Pts.Reset();
				Hash.Reset();
				for (int32 J = 0; J < Nz; ++J)
				{
					for (int32 I = 0; I < Nx; ++I)
					{
						const double X = MinX + (I + 0.5 + RngF.Uniform(-0.42, 0.42)) * Spacing;
						const double Z = MinZ + (J + 0.5 + RngF.Uniform(-0.42, 0.42)) * Spacing;
						if (!ForestAt(FVector2D(X, Z))) continue;
						{
							const FString Dst = DistrictAt(FVector2D(X, Z));
							if (Dst == TEXT("downtown") || Dst == TEXT("old_town") || Dst == TEXT("commercial_strip") || Dst == TEXT("civic")
								|| Dst == TEXT("harbour") || Dst == TEXT("industrial")) continue;
						}
						// multi-frequency groves: dense conifer stands (G near 1) frame open clearings (G < -0.55)
						const double G = 0.50 * std::sin(X / 83.0 + Ph) * std::cos(Z / 71.0 - Ph * 1.3)
							+ 0.30 * std::sin((X + Z) / 37.0 + Ph * 0.7) + 0.20 * std::cos((X - Z) / 19.0 - Ph);
						if (G < -0.55) continue;
						const double Keep = FMath::Clamp(0.78 + 0.30 * G, 0.30, 1.0);
						if (RngF.Random() > Keep) continue;
						if (!TooClose(FVector2D(X, Z)) && TreeFree(FVector2D(X, Z)))
						{
							Pts.Add(FVector2D(X, Z));
							HashAdd(FVector2D(X, Z));
						}
					}
				}
				if ((double)Pts.Num() >= (double)Target * 0.8) break;
			}
		}
		if (Pts.Num() == 0)
		{
			const double FallbackSpacing = FMath::Max(18.0, std::sqrt((MaxX - MinX) * (MaxZ - MinZ) / 320.0));
			double X = MinX + FallbackSpacing * 0.5;
			while (X < MaxX - 3.0 && Pts.Num() < 320)
			{
				double Z = MinZ + FallbackSpacing * 0.5;
				while (Z < MaxZ - 3.0 && Pts.Num() < 320)
				{
					const double Px = X + RngF.Uniform(-0.3, 0.3) * FallbackSpacing;
					const double Pz = Z + RngF.Uniform(-0.3, 0.3) * FallbackSpacing;
					const FVector2D P(Px, Pz);
					if (!TooClose(P) && TreeFree(P) && !InUrbanCell(P))
					{
						Pts.Add(P);
						HashAdd(P);
					}
					Z += FallbackSpacing;
				}
				X += FallbackSpacing;
			}
			RngF.Shuffle(Pts);
			if (Pts.Num() > 320) Pts.SetNum(320);
			Pts.Sort([](const FVector2D& A, const FVector2D& B)
			{
				if (A.X != B.X) return A.X < B.X;
				return A.Y < B.Y;
			});
		}
		if (Pts.Num() > 9500)
		{
			RngF.Shuffle(Pts);
			Pts.SetNum(9500);
			Pts.Sort([](const FVector2D& A, const FVector2D& B)
			{
				if (A.X != B.X) return A.X < B.X;
				return A.Y < B.Y;
			});
		}
		TArray<FTree> Trees;
		for (const FVector2D& P : Pts)
		{
			const double X = P.X, Z = P.Y;
			int32 C = 0, R = 0;
			CellOfLocal(P, C, R);
			bool bFringe = false;
			const int32 Offs[8][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {2, 0}, {-2, 0}, {0, 2}, {0, -2}};
			for (const auto& Off : Offs)
			{
				const int32 Cc = C - CropC0 + Off[0];
				const int32 Rr = R - CropR0 + Off[1];
				if (!(0 <= Cc && Cc < CropCols && 0 <= Rr && Rr < CropRows) || !ForestMask[Rr][Cc])
				{
					bFringe = true;
					break;
				}
			}
			const TArray<double>& W = bFringe ? TreeWeightFringe() : TreeWeightInner();
			const int32 SpIdx = RngF.ChoicesWeighted(W.Num(), W, 1)[0];
			FTree T;
			T.Species = SpeciesList()[SpIdx];
			T.At = FVector(R2(X), ForestY, R2(Z));
			T.Yaw = R2(RngF.Uniform(0.0, 360.0));
			T.Scale = R2(RngF.Uniform(0.8, 1.25));
			Trees.Add(MoveTemp(T));
		}
		TArray<int32> Parks;
		for (int32 I = 0; I < Plazas.Num(); ++I)
		{
			const FString& K = Plazas[I].Kind;
			if (K == TEXT("school_yard") || K == TEXT("greensward"))
			{
				Parks.Add(I);
			}
		}
		Hash.Reset();
		for (const FVector2D& Q : Pts) HashAdd(Q);
		struct FAccent { FString PlazaId; FVector2D P; };
		TArray<FAccent> Accents;
		for (int32 PIdx : Parks)
		{
			const FPlaza& Pl = Plazas[PIdx];
			const TArray<FVector2D>& Poly = Pl.Polygon;
			const FBox B = BBoxOf(Poly);
			const int32 Want = Pl.Kind == TEXT("school_yard") ? 8 : (Pl.Kind == TEXT("greensward") ? 14 : 4);
			int32 Tries = 0, Got = 0;
			while (Got < Want && Tries < 300)
			{
				++Tries;
				const double Ax = RngF.Uniform(B.X0, B.X1);
				const double Az = RngF.Uniform(B.Z0, B.Z1);
				const FVector2D P(Ax, Az);
				if (!Inside(P, Poly) || PointPolyDist(P, Poly) < 3.0 || InCorridor(P, 1.0) >= 0) continue;
				bool bNear = false;
				for (const FAccent& A : Accents)
				{
					if (Dist(P, A.P) < 6.0)
					{
						bNear = true;
						break;
					}
				}
				if (bNear || TooClose(P)) continue;
				HashAdd(P);
				Accents.Add(FAccent{Pl.Id, P});
				++Got;
			}
		}
		for (const FAccent& A : Accents)
		{
			static const TCHAR* SpeciesOpt[5] = {TEXT("oak_broad"), TEXT("birch_slender"), TEXT("pine_sapling"), TEXT("pine_01_a"), TEXT("pine_01_c")};
			const int32 SpIdx = RngF.ChoiceIndex(5);
			FTree T;
			T.Species = SpeciesOpt[SpIdx];
			T.At = FVector(R2(A.P.X), PavementY, R2(A.P.Y));
			T.Yaw = R2(RngF.Uniform(0.0, 360.0));
			T.Scale = R2(RngF.Uniform(0.75, 1.05));
			T.Park = A.PlazaId;
			T.bHasPark = true;
			Trees.Add(MoveTemp(T));
		}
		// P326 farm patterns: orchard plots carry an oriented grid of fruit trees (22 m along the rows, 20 m across)
		for (const FFarm& Orch : Farms)
		{
			if (Orch.Kind != TEXT("orchard") || Orch.Polygon.Num() < 3) continue;
			const double RowRad = Radians(Orch.RowAngle);
			const FVector2D AxU(std::cos(RowRad), std::sin(RowRad));
			const FVector2D AxV(-AxU.Y, AxU.X);
			double UMin = 1e18, UMax = -1e18, VMin = 1e18, VMax = -1e18;
			for (const FVector2D& Vtx : Orch.Polygon)
			{
				const double Pu = FVector2D::DotProduct(Vtx, AxU);
				const double Pv = FVector2D::DotProduct(Vtx, AxV);
				UMin = FMath::Min(UMin, Pu);
				UMax = FMath::Max(UMax, Pu);
				VMin = FMath::Min(VMin, Pv);
				VMax = FMath::Max(VMax, Pv);
			}
			const double StepU = 22.0, StepV = 20.0;
			for (double Gu = UMin + StepU * 0.5; Gu < UMax; Gu += StepU)
			{
				for (double Gv = VMin + StepV * 0.5; Gv < VMax; Gv += StepV)
				{
					const FVector2D GridP = AxU * Gu + AxV * Gv;
					if (!Inside(GridP, Orch.Polygon) || PointPolyDist(GridP, Orch.Polygon) < 9.0) continue;
					if (InUrbanCell(GridP) || InCorridor(GridP, 3.0) >= 0) continue;
					TArray<FVector2D> WetBox;
					WetBox.Add(FVector2D(GridP.X - 3.0, GridP.Y - 3.0));
					WetBox.Add(FVector2D(GridP.X + 3.0, GridP.Y - 3.0));
					WetBox.Add(FVector2D(GridP.X + 3.0, GridP.Y + 3.0));
					WetBox.Add(FVector2D(GridP.X - 3.0, GridP.Y + 3.0));
					if (HitsWater(WetBox, 1.0)) continue;
					bool bNearLot = false;
					for (int32 LI : LotIndex.Near(BBoxOfPoint(GridP, 16.0)))
					{
						if (Inside(GridP, Lots[LI].LotPoly) || PointPolyDist(GridP, Lots[LI].LotPoly) < 14.0)
						{
							bNearLot = true;
							break;
						}
					}
					if (bNearLot) continue;
					FTree OrchTree;
					OrchTree.Species = RngF.Random() < 0.7 ? FString(TEXT("oak_broad")) : FString(TEXT("birch_slender"));
					OrchTree.At = FVector(R2(GridP.X), ForestY, R2(GridP.Y));
					OrchTree.Yaw = R2(RngF.Uniform(0.0, 360.0));
					OrchTree.Scale = R2(RngF.Uniform(0.58, 0.78));
					OrchTree.Park = TEXT("orchard");
					OrchTree.bHasPark = true;
					Trees.Add(MoveTemp(OrchTree));
				}
			}
		}
		Forest = MoveTemp(Trees);
	}

	// ------------------------------------------------------------------ lamps

	void FRollCity::BuildLamps()
	{
		struct FSpot { FVector2D P; FVector2D D; };
		TArray<FSpot> Spots;
		auto Along = [&](const TArray<int32>& Sel, double Step, bool bBoth, double Start)
		{
			for (int32 RI : Sel)
			{
				const FRoad& R = Roads[RI];
				if (R.bBridge || R.bFarmTrack) continue;
				const double L = Dist(R.A, R.B);
				if (L < 8.0) continue;
				const FVector2D U((R.B.X - R.A.X) / L, (R.B.Y - R.A.Y) / L);
				const double Off = R.RoadW / 2.0 + 0.7;
				const double First = Start + Step / 2.0;
				int32 K = FMath::Max(0, (int32)std::ceil((R.Along - First) / Step));
				double T = First + K * Step - R.Along;
				while (T < (R.Street >= 0 ? L : L - 4.0))
				{
					const int32 Side = bBoth ? (K % 2 == 0 ? 1 : -1) : 1;
					const FVector2D M(-U.Y * Side, U.X * Side);
					Spots.Add(FSpot{FVector2D(R.A.X + U.X * T + M.X * Off, R.A.Y + U.Y * T + M.Y * Off), FVector2D(-M.X, -M.Y)});
					T += Step;
					++K;
				}
			}
		};
		{
			TArray<int32> Sel;
			for (int32 I = 0; I < Roads.Num(); ++I) if (Roads[I].bMainStreet) Sel.Add(I);
			Along(Sel, 20.0, true, 0.0);
		}
		{
			TArray<int32> Sel;
			for (int32 I = 0; I < Roads.Num(); ++I)
			{
				const FRoad& R = Roads[I];
				if ((R.Tier == 2 || R.Tier == 3) && !R.bMilitaryAccess && !R.bMilitaryParade) Sel.Add(I);
			}
			Along(Sel, 46.0, false, 6.0);
		}
		for (const FPlaza& Pl : Plazas)
		{
			if (Pl.Kind != TEXT("greensward")) continue;
			const TArray<FVector2D>& Poly = Pl.Polygon;
			double Cx = 0.0, Cz = 0.0;
			for (const FVector2D& P : Poly)
			{
				Cx += P.X;
				Cz += P.Y;
			}
			Cx /= (double)Poly.Num();
			Cz /= (double)Poly.Num();
			for (const FVector2D& P : Poly)
			{
				const FVector2D V(Cx - P.X, Cz - P.Y);
				const double Len0 = std::hypot(V.X, V.Y);
				const double N = Len0 != 0.0 ? Len0 : 1.0;
				Spots.Add(FSpot{FVector2D(P.X + V.X / N * 2.0, P.Y + V.Y / N * 2.0), FVector2D(V.X / N, V.Y / N)});
			}
		}
		TArray<FLamp> LampsOut;
		for (const FSpot& S : Spots)
		{
			const FVector2D P = S.P;
			bool bSkip = false;
			for (int32 LI : LotIndex.Near(FBox{P.X - 1.0, P.Y - 1.0, P.X + 1.0, P.Y + 1.0}))
			{
				if (Inside(P, Lots[LI].LotPoly)) { bSkip = true; break; }
			}
			if (bSkip) continue;
			if (IsWaterPoint(P)) continue;
			// P326: clear of every nearby road, not just the one the lamp was laid along
			for (int32 RI : RoadIndex.Near(FBox{P.X - 12.0, P.Y - 12.0, P.X + 12.0, P.Y + 12.0}))
			{
				const FRoad& R = Roads[RI];
				if (PointSegment(P, R.A, R.B) < R.RoadW / 2.0 + 0.3) { bSkip = true; break; }
			}
			if (bSkip) continue;
			for (int32 LI : LotIndex.Near(FBox{P.X - 4.0, P.Y - 4.0, P.X + 4.0, P.Y + 4.0}))
			{
				for (const FMACityDoor& D : Lots[LI].Fronts.Doors)
				{
					if (Dist(P, FVector2D(D.AtM.X, D.AtM.Z)) < 3.0) bSkip = true;
				}
				for (const FMACityDoor& D : Lots[LI].Fronts.Shopfronts)
				{
					if (Dist(P, FVector2D(D.AtM.X, D.AtM.Z)) < 3.0) bSkip = true;
				}
				if (bSkip) break;
			}
			if (bSkip) continue;
			for (int32 FI : FarmIndex.Near(FBox{P.X - 1.0, P.Y - 1.0, P.X + 1.0, P.Y + 1.0}))
			{
				if (Inside(P, Farms[FI].Polygon)) { bSkip = true; break; }
			}
			if (bSkip) continue;
			for (const FLamp& L : LampsOut)
			{
				if (Dist(P, FVector2D(L.At.X, L.At.Z)) < 8.0) { bSkip = true; break; }
			}
			if (bSkip) continue;
			FLamp L;
			L.At = FVector(R2(P.X), PavementY, R2(P.Y));
			L.Yaw = R2(Degrees(std::atan2(S.D.X, S.D.Y)));
			LampsOut.Add(L);
		}
		FMAPyRandom RngL(FString::Printf(TEXT("lamps:%d"), Seed));
		const int32 Cap = ClampI(RoundInt((double)Lots.Num() * 0.5), 24, 700);
		while (LampsOut.Num() > Cap)
		{
			const int32 Idx = (int32)RngL.RandRange(LampsOut.Num());
			LampsOut.RemoveAt(Idx);
		}
		if (bHasMilitaryPad)
		{
			const double Gx = Gate.At.X, Gz = Gate.At.Y;
			const double Fx = Gate.Facing.X, Fz = Gate.Facing.Y;
			for (int32 Side : {1, -1})
			{
				const FVector2D P(Gx + Fx * 1.5 - Fz * Side * 5.0, Gz + Fz * 1.5 + Fx * Side * 5.0);
				const FVector2D D(Gx + Fx * 1.5 - P.X, Gz + Fz * 1.5 - P.Y);
				bool bSkip = IsWaterPoint(P);
				if (!bSkip)
				{
					for (int32 LI : LotIndex.Near(FBox{P.X - 1.0, P.Y - 1.0, P.X + 1.0, P.Y + 1.0}))
					{
						if (Inside(P, Lots[LI].LotPoly)) { bSkip = true; break; }
					}
				}
				if (!bSkip)
				{
					FLamp L;
					L.At = FVector(R2(P.X), PavementY, R2(P.Y));
					L.Yaw = R2(Degrees(std::atan2(D.X, D.Y)));
					LampsOut.Add(L);
				}
			}
		}
		Lamps = MoveTemp(LampsOut);
	}

	// ------------------------------------------------------------------ cover + clutter

	bool FRollCity::SitesFree(const FVector2D& P, double Radius, const FVector2D& Spawn2D, const FRoad* Road) const
	{
		const FBox Box{P.X - Radius, P.Y - Radius, P.X + Radius, P.Y + Radius};
		for (int32 LI : LotIndex.Near(GrowBox(Box, 1.0)))
		{
			if (Inside(P, Lots[LI].LotPoly) || PointPolyDist(P, Lots[LI].LotPoly) < Radius + 0.5) return false;
		}
		TArray<FVector2D> Wet;
		Wet.Add(FVector2D(P.X - Radius, P.Y - Radius));
		Wet.Add(FVector2D(P.X + Radius, P.Y - Radius));
		Wet.Add(FVector2D(P.X + Radius, P.Y + Radius));
		Wet.Add(FVector2D(P.X - Radius, P.Y + Radius));
		if (HitsWater(Wet, 1.0)) return false;
		for (int32 PIdx : PlazaIndex.Near(GrowBox(Box, 1.0)))
		{
			if (Inside(P, Plazas[PIdx].Polygon) || PointPolyDist(P, Plazas[PIdx].Polygon) < Radius + 0.4) return false;
		}
		for (int32 WI : BlockIndex.Near(GrowBox(Box, 2.0)))
		{
			const FWall& W = Walls[WI];
			if (PointSegment(P, W.A, W.B) < Radius + 0.6) return false;
		}
		for (int32 FI : FarmIndex.Near(GrowBox(Box, 1.0)))
		{
			if (Inside(P, Farms[FI].Polygon) || PointPolyDist(P, Farms[FI].Polygon) < Radius) return false;
		}
		if (Road)
		{
			const FVector2D Ra = Road->A, Rb = Road->B;
			const double L2raw = Dist(Ra, Rb) * Dist(Ra, Rb);
			const double L2 = L2raw != 0.0 ? L2raw : 1.0;
			const double Tt = FMath::Clamp(((P.X - Ra.X) * (Rb.X - Ra.X) + (P.Y - Ra.Y) * (Rb.Y - Ra.Y)) / L2, 0.0, 1.0);
			const FVector2D CenterP(Ra.X + (Rb.X - Ra.X) * Tt, Ra.Y + (Rb.Y - Ra.Y) * Tt);
			const double Dax = Rb.X - Ra.X, Day = Rb.Y - Ra.Y;
			const double La0 = std::hypot(Dax, Day);
			const double La = La0 != 0.0 ? La0 : 1.0;
			const FVector2D Da(Dax / La, Day / La);
			for (int32 RI : RoadIndex.Near(BBoxOfPoint(P, Radius + 16.0)))
			{
				const FRoad& R = Roads[RI];
				bool bSame = R.Id == Road->Id
					|| (!Road->WorldRoad.IsEmpty() && R.WorldRoad == Road->WorldRoad)
					|| (Road->bMainStreet && R.bMainStreet);
				if (!bSame)
				{
					const double Dbx = R.B.X - R.A.X, Dby = R.B.Y - R.A.Y;
					const double Lb0 = std::hypot(Dbx, Dby);
					const double Lb = Lb0 != 0.0 ? Lb0 : 1.0;
					const double Dot = std::abs((Da.X * Dbx + Da.Y * Dby) / Lb);
					if (Dot > 0.94 && PointSegment(CenterP, R.A, R.B) < 1.0)
					{
						bSame = true;
					}
				}
				if (!bSame && PointSegment(P, R.A, R.B) < R.RoadW / 2.0 + R.CurbW + Radius + 3.0)
				{
					return false;
				}
			}
		}
		if (Dist(P, Spawn2D) < 26.0) return false;
		for (int32 I = 0; I < SitePlacedPosList.Num(); ++I)
		{
			if (Dist(P, SitePlacedPosList[I]) < Radius + SitePlacedRadii[I]) return false;
		}
		return true;
	}

	void FRollCity::AddSite(FVector2D P, const FString& Model, FVector2D Dir, double Y, double Radius, const FString& Site)
	{
		FCover C;
		C.Model = Model;
		C.At = FVector(R2(P.X), R2(Y), R2(P.Y));
		C.Dir = FVector2D(R2(Dir.X), R2(Dir.Y));
		C.Site = Site;
		Cover.Add(C);
		SitePlacedPosList.Add(P);
		SitePlacedRadii.Add(Radius);
	}

	void FRollCity::BuildWorldCover(const TArray<FMACityBuilding>& Buildings)
	{
		FMAPyRandom RngP(FString::Printf(TEXT("worldphys:%d"), Seed));
		Cover.Reset();
		SitePlacedPosList.Reset();
		SitePlacedRadii.Reset();
		const FVector2D Spawn2D(SpawnAt.X, SpawnAt.Z);
		struct FRoadAlong
		{
			int32 Road;
			FVector2D P;
			FVector2D U;
		};
		auto AlongPoly = [&](const TArray<int32>& Sel, double Step, double Start)
		{
			TArray<FRoadAlong> Out;
			for (int32 RI : Sel)
			{
				const FRoad& R = Roads[RI];
				const double L = Dist(R.A, R.B);
				if (L < 0.5) continue;
				const FVector2D U((R.B.X - R.A.X) / L, (R.B.Y - R.A.Y) / L);
				double T = Start + FMath::Max(0.0, std::ceil((R.Along - Start) / Step)) * Step - R.Along;
				while (T <= (R.Street >= 0 ? L - 0.01 : L - 4.0))
				{
					Out.Add(FRoadAlong{RI, FVector2D(R.A.X + U.X * T, R.A.Y + U.Y * T), U});
					T += Step;
				}
			}
			return Out;
		};
		static const TCHAR* Cycle[7] = {TEXT("sedan_wreck"), TEXT("dumpster_closed"), TEXT("pickup_wreck"), TEXT("jersey_barrier"),
			TEXT("sedan_wreck"), TEXT("dumpster_open"), TEXT("pickup_wreck")};
		TArray<int32> Spine;
		for (int32 I = 0; I < Roads.Num(); ++I) if (Roads[I].bMainStreet) Spine.Add(I);
		{
			const TArray<FRoadAlong> List = AlongPoly(Spine, 34.0, 30.0);
			for (int32 K = 0; K < List.Num(); ++K)
			{
				const FRoadAlong& It = List[K];
				const FRoad& R = Roads[It.Road];
				if (!InUrbanCell(It.P)) continue;
				const FString Model = Cycle[K % 7];
				const int32 Side = K % 2 == 0 ? 1 : -1;
				const double Hw = R.RoadW / 2.0;
				double Lat, Jitter;
				FString Site;
				if (Model.StartsWith(TEXT("dumpster")))
				{
					Lat = Side * (Hw - 0.2);
					Jitter = 6.0;
					Site = TEXT("main_spine");
				}
				else if (Model == TEXT("jersey_barrier"))
				{
					Lat = Side * (Hw - 1.1);
					Jitter = 3.0;
					Site = TEXT("main_spine");
				}
				else
				{
					Lat = Side * (Hw - 2.4);
					Jitter = 14.0;
					Site = TEXT("main_spine");
				}
				const FVector2D Q(It.P.X - It.U.Y * Lat, It.P.Y + It.U.X * Lat);
				const FVector2D Sz = CoverSizes().FindRef(Model);
				const double Rad = FMath::Max(Sz.X, Sz.Y) * 0.5;
				const double Ang = Radians(RngP.Uniform(-Jitter, Jitter));
				const double C = std::cos(Ang), Sn = std::sin(Ang);
				const FVector2D D(It.U.X * C - It.U.Y * Sn, It.U.X * Sn + It.U.Y * C);
				if (SitesFree(Q, Rad, Spawn2D, &R))
				{
					AddSite(Q, Model, D, std::abs(Lat) < Hw ? RoadY : PavementY, Rad, Site);
				}
			}
		}
		{
			TArray<int32> Sel;
			for (int32 I = 0; I < Roads.Num(); ++I)
			{
				if (Roads[I].Tier == 2 || Roads[I].Tier == 3) Sel.Add(I);
			}
			static const TCHAR* Models[4] = {TEXT("shipping_container"), TEXT("dumpster_closed"), TEXT("sedan_wreck"), TEXT("pickup_wreck")};
			const TArray<FRoadAlong> List = AlongPoly(Sel, 58.0, 18.0);
			for (int32 K = 0, Put = 0; K < List.Num() && Put < 24; ++K)
			{
				const FRoadAlong& It = List[K];
				const FRoad& R = Roads[It.Road];
				if (!InUrbanCell(It.P)) continue;
				const FString Model = Models[K % 4];
				const double Lat = (K % 2 == 0 ? 1 : -1) * (R.RoadW / 2.0 - 1.8);
				const FVector2D Q(It.P.X - It.U.Y * Lat, It.P.Y + It.U.X * Lat);
				const FVector2D Sz = CoverSizes().FindRef(Model);
				const double Rad = FMath::Max(Sz.X, Sz.Y) * 0.5;
				if (SitesFree(Q, Rad, Spawn2D, &R))
				{
					AddSite(Q, Model, It.U, RoadY, Rad, TEXT("street_cover"));
					++Put;
				}
			}
		}
		for (const FMACityBuilding& B : Buildings)
		{
			if (!B.bHasProvision || B.ProvisionRole != TEXT("police")) continue;
			int32 RI = -1;
			for (int32 I = 0; I < Roads.Num(); ++I) { if (Roads[I].Id == B.RoadId) { RI = I; break; } }
			const FMACityDoor* Door = nullptr;
			for (const FMACityDoor& D : B.Doors) { if (D.bFront) { Door = &D; break; } }
			if (RI < 0 || !Door) continue;
			const FRoad& R = Roads[RI];
			const double L = Dist(R.A, R.B);
			if (L < 4.0) continue;
			const FVector2D U((R.B.X - R.A.X) / L, (R.B.Y - R.A.Y) / L);
			const FVector2D Dp(Door->AtM.X, Door->AtM.Z);
			const double T0 = (Dp.X - R.A.X) * U.X + (Dp.Y - R.A.Y) * U.Y;
			const double Hw = R.RoadW / 2.0;
			const int32 NBar = (int32)std::floor((R.RoadW - 2.8) / 3.2);
			const double Dts[6] = {16.0, -16.0, 24.0, -24.0, 32.0, -32.0};
			for (double Dt : Dts)
			{
				const double T = FMath::Min(FMath::Max(T0 + Dt, 3.0), L - 3.0);
				const FVector2D Centre(R.A.X + U.X * T, R.A.Y + U.Y * T);
				const int32 NC = FMath::Max(NBar, 1);
				bool bOk = true;
				for (int32 I = 0; I < NC; ++I)
				{
					const double Lat = -Hw + 1.6 + 3.2 * I;
					const FVector2D Q(Centre.X - U.Y * Lat, Centre.Y + U.X * Lat);
					if (!SitesFree(Q, 1.6, Spawn2D, &R)) { bOk = false; break; }
				}
				if (bOk)
				{
					for (int32 I = 0; I < NC; ++I)
					{
						const double Lat = -Hw + 1.6 + 3.2 * I;
						const FVector2D Q(Centre.X - U.Y * Lat, Centre.Y + U.X * Lat);
						AddSite(Q, TEXT("jersey_barrier"), FVector2D(-U.Y, U.X), RoadY, 1.6, TEXT("police_roadblock"));
					}
					const FVector2D Behind(Centre.X + U.X * 5.0, Centre.Y + U.Y * 5.0);
					const FVector2D Wreck(Behind.X - U.Y * (Hw - 1.6), Behind.Y + U.X * (Hw - 1.6));
					if (SitesFree(Wreck, 2.8, Spawn2D, &R))
					{
						const double C2 = std::cos(Radians(35.0)), S2 = std::sin(Radians(35.0));
						AddSite(Wreck, TEXT("sedan_wreck"), FVector2D(U.X * C2 - U.Y * S2, U.X * S2 + U.Y * C2), RoadY, 2.8, TEXT("police_roadblock"));
					}
					break;
				}
			}
		}
		if (bHasMilitaryPad)
		{
			const double Gx = Gate.At.X, Gz = Gate.At.Y;
			const double Fx = Gate.Facing.X, Fz = Gate.Facing.Y;
			const FVector2D Gl(-Fz, Fx);
			const double Half = Gate.W / 2.0;
			auto OutPt = [&](double DOut, double DSide) { return FVector2D(Gx + Fx * DOut + Gl.X * DSide, Gz + Fz * DOut + Gl.Y * DSide); };
			for (int32 Side : {1, -1})
			{
				for (double Off : {Half + 1.4, Half + 4.6})
				{
					const FVector2D Q = OutPt(1.9, Side * Off);
					if (SitesFree(Q, 1.6, Spawn2D, nullptr))
					{
						AddSite(Q, TEXT("sandbag_wall"), Gl, PavementY, 1.6, TEXT("military_gate"));
					}
				}
			}
			const double GateOffs[4][2] = {{9.0, 2.35}, {9.0, -2.35}, {12.4, 2.35}, {12.4, -2.35}};
			for (const auto& O : GateOffs)
			{
				const FVector2D Q = OutPt(O[0], O[1]);
				if (SitesFree(Q, 1.6, Spawn2D, nullptr))
				{
					AddSite(Q, TEXT("jersey_barrier"), FVector2D(-Fx, -Fz), RoadY, 1.6, TEXT("military_gate"));
				}
			}
			struct FMilCover { const TCHAR* Model; double DOut; double DSide; double Turn; double Y; };
			const FMilCover MilCovers[3] = {
				{TEXT("pickup_wreck"), 19.0, 5.2, 28.0, PavementY},
				{TEXT("shipping_container"), 6.5, -14.0, 0.0, ForestY},
				{TEXT("sedan_wreck"), 27.0, -3.4, -20.0, RoadY}};
			for (const FMilCover& Mc : MilCovers)
			{
				const FVector2D Sz = CoverSizes().FindRef(Mc.Model);
				const FVector2D Q = OutPt(Mc.DOut, Mc.DSide);
				const FVector2D Base(-Fx, -Fz);
				FVector2D D;
				if (Mc.Turn != 0.0)
				{
					const double Ang = Radians(Mc.Turn);
					D = FVector2D(Base.X * std::cos(Ang) - Base.Y * std::sin(Ang), Base.X * std::sin(Ang) + Base.Y * std::cos(Ang));
				}
				else if (FString(Mc.Model) == TEXT("shipping_container"))
				{
					D = Gl;
				}
				else
				{
					D = Base;
				}
				const double Rad = FMath::Max(Sz.X, Sz.Y) * 0.5;
				if (SitesFree(Q, Rad, Spawn2D, nullptr))
				{
					AddSite(Q, Mc.Model, D, Mc.Y, Rad, TEXT("military_gate"));
				}
			}
		}

		// clutter: alleys and back rooms
		Clutter.Reset();
		const TArray<FString>& Kinds = ClutterNames();
		const TArray<double>& Weights = ClutterWeights();
		for (const FMACityBuilding& B : Buildings)
		{
			if (B.Zone == TEXT("border") && !B.bHasProvision && RngP.Random() < 0.4)
			{
				continue;
			}
			const TArray<FVector2D>& Fp = B.Footprint;
			const TArray<FVector2D>& Lot = B.Lot;
			static const int32 WantOpt[6] = {0, 1, 1, 2, 2, 3};
			const int32 Want = WantOpt[RngP.ChoiceIndex(6)];
			TArray<FEdge> Edges = EdgesOf(Fp);
			RngP.Shuffle(Edges);
			int32 Got = 0;
			for (const FEdge& E : Edges)
			{
				if (Got >= Want) break;
				const FVector2D A = E.A, C = E.B;
				const double Length = Dist(A, C);
				if (Length < 2.5) continue;
				const double Dx = (C.X - A.X) / Length, Dz = (C.Y - A.Y) / Length;
				double Nx = Dz, Nz = -Dx;
				const FVector2D Mid((A.X + C.X) / 2.0, (A.Y + C.Y) / 2.0);
				if (Inside(FVector2D(Mid.X + Nx * 0.3, Mid.Y + Nz * 0.3), Fp))
				{
					Nx = -Nx;
					Nz = -Nz;
				}
				const double T = RngP.Uniform(0.2, 0.8);
				const double Off = RngP.Uniform(0.7, 1.6);
				const FVector2D P(A.X + (C.X - A.X) * T + Nx * Off, A.Y + (C.Y - A.Y) * T + Nz * Off);
				if (!Inside(P, Lot) || Inside(P, Fp))
				{
					continue;
				}
				double MinEdge = 1e30;
				for (const FEdge& Fe : EdgesOf(Fp))
				{
					MinEdge = FMath::Min(MinEdge, PointSegment(P, Fe.A, Fe.B));
				}
				if (MinEdge < 0.45) continue;
				bool bNear = false;
				for (const FClutter& Cl : Clutter)
				{
					if (Dist(P, FVector2D(Cl.At.X, Cl.At.Z)) < 0.8) { bNear = true; break; }
				}
				if (bNear) continue;
				const int32 KindIdx = RngP.ChoicesWeighted(4, Weights, 1)[0];
				FClutter Item;
				Item.Kind = Kinds[KindIdx];
				Item.At = FVector( R2(P.X), PavementY, R2(P.Y));
				Item.Yaw = R2(RngP.Uniform(0.0, 360.0));
				Item.Where = TEXT("alley");
				Item.Building = B.Id;
				Clutter.Add(Item);
				++Got;
			}
			const FTemplates& Tpl = TemplatesFor(B.Archetype);
			TArray<FVector2D> DoorPts;
			for (const FMACityPhysicsDoor& D : B.PhysicsDoors)
			{
				DoorPts.Add(FVector2D(D.AtM.X, D.AtM.Z));
			}
			TArray<FRoomSlot> Spots = Tpl.Rooms;
			RngP.Shuffle(Spots);
			static const int32 RoomChoice[4] = {0, 1, 1, 2};
			const int32 RoomN = RoomChoice[RngP.ChoiceIndex(4)];
			const int32 RoomTake = FMath::Min(RoomN, Spots.Num());
			FSpec Spec = Arch(B.Archetype);
			Spec.PlX = B.Placement.X;
			Spec.PlY = B.Placement.Y;
			Spec.PlRot = B.Placement.Z;
			for (int32 RI = 0; RI < RoomTake; ++RI)
			{
				const FRoomSlot& Room = Spots[RI];
				const double Lx = RngP.Uniform(Room.X0 + 0.7, Room.X1 - 0.7);
				const double Ly = RngP.Uniform(Room.Y0 + 0.7, Room.Y1 - 0.7);
				const FVector At = StreetPoint(Spec, Lx, Ly, 0.0);
				bool bDoorNear = false;
				for (const FVector2D& Dp : DoorPts)
				{
					if (Dist(FVector2D(At.X, At.Z), Dp) < 1.4) { bDoorNear = true; break; }
				}
				if (bDoorNear) continue;
				FClutter Item;
				if (Room.Kind == TEXT("storage"))
				{
					Item.Kind = TEXT("CardboardBox");
				}
				else
				{
					Item.Kind = Kinds[RngP.ChoicesWeighted(4, Weights, 1)[0]];
				}
				Item.At = At;
				Item.Yaw = R2(RngP.Uniform(0.0, 360.0));
				Item.Where = TEXT("room");
				Item.Building = B.Id;
				Clutter.Add(Item);
			}
		}
	}

	// ------------------------------------------------------------------ make / export

	bool FRollCity::Make(FMACityLayout& Out, FString& OutError)
	{
		const double TStart = FPlatformTime::Seconds();
		Out = FMACityLayout();
		if (Settlements.Num() == 0)
		{
			OutError = FString::Printf(TEXT("world seed %d has no settlements; cannot build a city"), Seed);
			return false;
		}
		if (!ChooseLibraryArchetypes(OutError))
		{
			return false;
		}
		InitCrop();
		RoadIndex.Reset(40.0);
		LotIndex.Reset(40.0);
		PlazaIndex.Reset(40.0);
		BlockIndex.Reset(40.0);
		FarmIndex.Reset(40.0);
		WaterIndex.Reset(40.0);
		Wave3Index.Reset(40.0);
		BuildLandWater();
		BuildStreets();
		if (!PromoteMainStreet())
		{
			OutError = FString::Printf(TEXT("city seed %d: could not lay a main street near the centre"), Seed);
			return false;
		}
		// P326 v3: the farm valley is laid against the real town street network
		BuildFarms();
		BuildFarmTracks();
		BuildMilitary();
		BuildSquare();
		if (!BuildLots(OutError))
		{
			return false;
		}
		BuildWave3();
		BuildForest();
		BuildLamps();
		StorefrontAssign();
		ReconcileLibrary();

		// building records
		Out.Buildings.Reset();
		for (const FLot& L : Lots)
		{
			const FSpec& ArchSpec = Arch(L.Arch);
			FSpec S = ArchSpec;
			S.PlX = L.Pl.X;
			S.PlY = L.Pl.Y;
			S.PlRot = L.Pl.Rot;
			const FFrFronts Fronts = StreetFronts(S, SidecarOf(L.Arch).Openings);
			const FString Key = RoleOfArch(L.Arch);
			const FVector2D Centre = L.Centre;
			FMACityBuilding B;
			B.Id = L.Id;
			B.Archetype = ArchSpec.Id;
			B.LibraryId = ArchSpec.Id;
			B.Role = Key;
			B.Seed = ArchSpec.Seed;
			B.Glb = ArchSpec.Id + TEXT(".glb");
			B.Zone = ZoneOf(Centre);
			B.District = DistrictLegacy(Centre);
			B.WorldDistrict = DistrictAt(Centre);
			const FString Sid = SettlementAt(Centre);
			B.SettlementId = Sid.IsEmpty() ? Settlements[TargetIdx].Id : Sid;
			B.RoadId = Roads[L.RoadIndex].Id;
			B.Sector = S.Sector;
			B.Use = S.Use;
			B.Size = S.Size;
			B.Floors = S.Floors;
			B.Corner = S.Corner;
			B.Shape = S.Shape;
			B.HeightM = R2(SpecHeight(S));
			B.TopM = R2(SpecTopHeight(S));
			B.Roof = S.RoofKind;
			B.Placement = FVector(L.Pl.X, L.Pl.Y, L.Pl.Rot);
			B.OriginM = FVector(L.Pl.X, FloorY, R2(-L.Pl.Y));
			B.RotationYDeg = L.Pl.Rot;
			for (const FVector2D& P : L.LotPoly)
			{
				B.Lot.Add(FVector2D(R2(P.X), R2(P.Y)));
			}
			for (const FVector2D& P : S.Footprint)
			{
				const FVector Sp = StreetPoint(S, P.X, P.Y, 0.0);
				B.Footprint.Add(FVector2D(Sp.X, Sp.Z));
			}
			for (const FVector2D& P : RectPoints(S.CoreX, S.CoreY, S.CoreW, S.CoreD))
			{
				const FVector Sp = StreetPoint(S, P.X, P.Y, 0.0);
				B.Core.Add(FVector2D(Sp.X, Sp.Z));
			}
			B.Doors = Fronts.Doors;
			B.Shopfronts = Fronts.Shopfronts;
			B.SignBlanks = Fronts.SignBlanks;
			B.bMainStreet = L.bMainStreet;
			FillWorldSlots(S, Fronts.Doors, TemplatesFor(L.Arch), B.PhysicsDoors, B.Windows);
			B.bHasProvision = L.bHasProvision;
			B.ProvisionRole = L.ProvisionRole;
			B.ProvisionLabel = L.ProvisionLabel;
			B.ProvisionNeeds = L.ProvisionNeeds;
			B.LimitBox = L.LimitBox;
			B.LimitPadM = L.LimitPadM;
			Out.Buildings.Add(MoveTemp(B));
		}
		BuildWorldCover(Out.Buildings);
		{
			TSet<FString> Seen;
			for (int32 I = 0; I < Out.Buildings.Num(); ++I)
			{
				FMACityBuilding& B = Out.Buildings[I];
				const bool bFirst = !Seen.Contains(B.Archetype);
				Seen.Add(B.Archetype);
				const bool bCivic = B.bHasProvision && (B.ProvisionRole == TEXT("hospital") || B.ProvisionRole == TEXT("school")
					|| B.ProvisionRole == TEXT("police") || B.ProvisionRole == TEXT("castle_townhall"));
				const bool bNearSpawn = B.bMainStreet && Dist(FVector2D(B.OriginM.X, B.OriginM.Z), FVector2D(SpawnAt.X, SpawnAt.Z)) <= 110.0;
				B.bCheckDoor = bFirst || bCivic || bNearSpawn || I == 0;
			}
		}

		// export the layout
		const FSettlementOut& Target = Settlements[TargetIdx];
		Out.LayoutType = TEXT("city");
		Out.Name = Target.Name;
		Out.Seed = Seed;
		Out.GeneratedBy = TEXT("MACityGen");
		Out.Generator = TEXT("MACityGen");
		Out.SourceWorldSeed = World.Seed;
		Out.SourceRegion = World.RegionName;
		Out.RegionName = World.RegionName;
		Out.TargetSettlement = Target.Id;
		Out.TargetName = Target.Name;
		Out.TargetType = Target.Type;
		Out.Scope = TEXT("settlement_with_hinterland");
		Out.FloorY = FloorY;
		Out.PavementY = PavementY;
		Out.RoadY = RoadY;
		Out.RoadHalf = 5.0;
		Out.FrontX = 8.5;
		Out.Spawn.AtM = SpawnAt;
		Out.Spawn.Facing = SpawnFacing;
		Out.Ground.MinM = FVector2D(R2(MinX), R2(MinZ));
		Out.Ground.MaxM = FVector2D(R2(MaxX), R2(MaxZ));
		Out.Ground.YM = ForestY;
		// the world's heights under the ground, a cell past it on every side
		Out.Relief = FMACityRelief();
		if (World.CellM > 0 && World.HeightRows.Num() > 0 && World.HeightRows[0].Num() > 0)
		{
			const int32 Across = World.HeightRows[0].Num(), Down = World.HeightRows.Num();
			const int32 C0 = FMath::Clamp(FMath::FloorToInt32((MinX + Ox) / World.CellM) - 1, 0, Across - 1);
			const int32 C1 = FMath::Clamp(FMath::CeilToInt32((MaxX + Ox) / World.CellM) + 1, C0 + 1, Across);
			const int32 R0 = FMath::Clamp(FMath::FloorToInt32((MinZ + Oz) / World.CellM) - 1, 0, Down - 1);
			const int32 R1 = FMath::Clamp(FMath::CeilToInt32((MaxZ + Oz) / World.CellM) + 1, R0 + 1, Down);
			Out.Relief.MinM = FVector2D(R2(C0 * World.CellM - Ox), R2(R0 * World.CellM - Oz));
			Out.Relief.CellM = World.CellM;
			Out.Relief.Cols = C1 - C0;
			Out.Relief.Rows = R1 - R0;
			for (int32 R = R0; R < R1; ++R)
			{
				for (int32 C = C0; C < C1; ++C)
				{
					Out.Relief.HeightM.Add(static_cast<float>(World.HeightRows[R][C]));
				}
			}
		}
		const FVector2D TargetLocal = WorldToLocal(Target.Centre);
		Out.GroundWaterMinM = FVector2D(R2(TargetLocal.X - 120.0), R2(TargetLocal.Y - 160.0));
		Out.GroundWaterMaxM = FVector2D(R2(TargetLocal.X + 120.0), R2(TargetLocal.Y + 160.0));
		Out.GroundWaterCellCm = 50.0;
		Out.RainCoverMinM = FVector2D(R2(MinX), R2(MinZ));
		Out.RainCoverMaxM = FVector2D(R2(MaxX), R2(MaxZ));
		Out.CropWorldMinM = FVector2D(R2(MinX + Ox), R2(MinZ + Oz));
		Out.CropWorldMaxM = FVector2D(R2(MaxX + Ox), R2(MaxZ + Oz));
		Out.LocalOriginWorldM = FVector2D(R2(Ox), R2(Oz));
		Out.MaxHeightM = World.MaxHeightM;
		Out.bLibraryMode = true;
		for (const FSpec& A : Archetypes)
		{
			Out.ArchetypeIds.Add(A.Id);
		}
		for (const TPair<FString, FString>& P : RolePairs)
		{
			Out.ArchetypeRoles.Add(P);
		}

		// roads
		Out.Roads.Reset();
		for (const FRoad& R : Roads)
		{
			FMACityRoad O;
			O.Id = R.Id;
			O.Name = R.Name;
			O.Tier = R.Tier;
			O.A = R.A;
			O.B = R.B;
			O.RoadWidthM = R.RoadW;
			O.CurbWidthM = R.CurbW;
			O.Kind = R.Kind;
			O.bFarmTrack = R.bFarmTrack;
			O.bMainStreet = R.bMainStreet;
			O.WorldClass = R.WorldClass;
			O.WorldRoad = R.WorldRoad;
			O.Settlement = R.Settlement;
			O.WorldDistrict = R.WorldDistrict;
			O.bMilitaryAccess = R.bMilitaryAccess;
			O.bMilitaryParade = R.bMilitaryParade;
			O.bBridge = R.bBridge;
			Out.Roads.Add(MoveTemp(O));
		}
		// plazas
		Out.Plazas.Reset();
		for (const FPlaza& P : Plazas)
		{
			FMACityPlaza O;
			O.Id = P.Id;
			O.Kind = P.Kind;
			O.Polygon = P.Polygon;
			O.YM = P.Y;
			Out.Plazas.Add(MoveTemp(O));
		}
		// farms / farm regions
		Out.Farms.Reset();
		Out.FarmRegions.Reset();
		for (const FFarm& F : Farms)
		{
			FMACityFarm O;
			O.Id = F.Id;
			O.Region = F.Region;
			O.Kind = F.Kind;
			O.YM = F.Y;
			O.RowAngleDeg = F.RowAngle;
			O.Polygon = F.Polygon;
			Out.Farms.Add(O);
			FMACityFarmRegion Rg;
			Rg.Id = F.Id;
			Rg.Polygon = F.Polygon;
			Out.FarmRegions.Add(MoveTemp(Rg));
		}
		// forest
		Out.Forest.Reset();
		for (const FTree& T : Forest)
		{
			FMACityTree O;
			O.Species = T.Species;
			O.AtM = T.At;
			O.YawDeg = T.Yaw;
			O.Scale = T.Scale;
			O.Park = T.Park;
			Out.Forest.Add(MoveTemp(O));
		}
		// lamps
		Out.Lamps.Reset();
		for (const FLamp& L : Lamps)
		{
			FMACityLamp O;
			O.AtM = L.At;
			O.YawDeg = L.Yaw;
			Out.Lamps.Add(O);
		}
		// wave3
		Out.Wave3Lots.Reset();
		for (const FWave3& W : Wave3Lots)
		{
			FMACityWave3Lot O;
			O.Id = W.Id;
			O.Center = W.Center;
			O.WidthM = W.W;
			O.DepthM = W.D;
			O.RotYDeg = W.RotY;
			O.District = W.District;
			O.WorldDistrict = W.WorldDistrict;
			O.SettlementId = W.SettlementId;
			O.TargetSize = W.TargetSize;
			O.Sector = W.Sector;
			O.RoadId = W.RoadId;
			O.Polygon = W.Polygon;
			Out.Wave3Lots.Add(MoveTemp(O));
		}
		// cover / clutter
		Out.Cover.Reset();
		for (const FCover& C : Cover)
		{
			FMACityCover O;
			O.Model = C.Model;
			O.AtM = C.At;
			O.Dir = C.Dir;
			O.Site = C.Site;
			Out.Cover.Add(MoveTemp(O));
		}
		Out.Clutter.Reset();
		for (const FClutter& C : Clutter)
		{
			FMACityClutter O;
			O.Kind = C.Kind;
			O.AtM = C.At;
			O.YawDeg = C.Yaw;
			O.Where = C.Where;
			O.Building = C.Building;
			Out.Clutter.Add(MoveTemp(O));
		}
		// water / land / urban
		Out.WaterPolygon.Reset();
		if (WaterLargestIdx >= 0)
		{
			for (const FVector2D& P : WaterPolys[WaterLargestIdx])
			{
				Out.WaterPolygon.Add(FVector2D(R2(P.X), R2(P.Y)));
			}
		}
		Out.WaterPolygons.Reset();
		for (const TArray<FVector2D>& Poly : WaterPolys)
		{
			TArray<FVector2D> Q;
			for (const FVector2D& P : Poly) Q.Add(FVector2D(R2(P.X), R2(P.Y)));
			Out.WaterPolygons.Add(MoveTemp(Q));
		}
		Out.Waters.Reset();
		for (const FMACityWaterGroup& W : Waters)
		{
			FMACityWaterGroup O;
			O.Id = W.Id;
			O.Kind = W.Kind;
			O.YM = W.YM;
			for (const TArray<FVector2D>& Poly : W.Polygons)
			{
				TArray<FVector2D> Q;
				for (const FVector2D& P : Poly) Q.Add(FVector2D(R2(P.X), R2(P.Y)));
				O.Polygons.Add(MoveTemp(Q));
			}
			Out.Waters.Add(MoveTemp(O));
		}
		// the rivers' curves, as far as they run over this ground
		Out.Rivers.Reset();
		for (const FMAWorldRiverOut& W : World.Rivers)
		{
			FMACityRiver Piece;
			Piece.Id = W.Id;
			auto Close = [&Out, &Piece]()
			{
				if (Piece.Points.Num() > 1) Out.Rivers.Add(Piece);
				Piece.Points.Reset();
				Piece.WidthsM.Reset();
			};
			for (int32 K = 0; K < W.Polyline.Num(); ++K)
			{
				const FVector2D P = WorldToLocal(W.Polyline[K]);
				if (P.X < MinX - 60.0 || P.X > MaxX + 60.0 || P.Y < MinZ - 60.0 || P.Y > MaxZ + 60.0)
				{
					Close();
					continue;
				}
				Piece.Points.Add(FVector2D(R2(P.X), R2(P.Y)));
				Piece.WidthsM.Add(R2(FMath::Lerp(W.WidthM, W.WidthDownstreamM, (double)K / FMath::Max(W.Polyline.Num() - 1, 1))));
			}
			Close();
		}
		Out.LandPolygons.Reset();
		for (const TArray<FVector2D>& Poly : LandPolygons)
		{
			TArray<FVector2D> Q;
			for (const FVector2D& P : Poly) Q.Add(FVector2D(R2(P.X), R2(P.Y)));
			Out.LandPolygons.Add(MoveTemp(Q));
		}
		// urban polygons: merged settlement cells in the crop
		{
			TArray<TArray<uint8>> UrbanMask;
			UrbanMask.SetNum(CropRows);
			for (int32 R = 0; R < CropRows; ++R)
			{
				UrbanMask[R].SetNumZeroed(CropCols);
			}
			for (const TPair<int64, FString>& Kv : CellOwner)
			{
				const int32 C = (int32)(Kv.Key >> 32);
				const int32 R = (int32)(Kv.Key & 0xFFFFFFFFLL);
				UrbanMask[R - CropR0][C - CropC0] = 1;
			}
			const double X0 = CropC0 * CellM - Ox;
			const double Z0 = CropR0 * CellM - Oz;
			const int32 Cm = CellM;
			for (const FRectRun& Run : RectPolys(UrbanMask))
			{
				const double Ax = X0 + Run.S * Cm, Az = Z0 + Run.R0 * Cm;
				const double Bx = X0 + (Run.E + 1) * Cm, Bz = Z0 + (Run.R1 + 1) * Cm;
				TArray<FVector2D> Q;
				Q.Add(FVector2D(R2(Ax), R2(Az)));
				Q.Add(FVector2D(R2(Bx), R2(Az)));
				Q.Add(FVector2D(R2(Bx), R2(Bz)));
				Q.Add(FVector2D(R2(Ax), R2(Bz)));
				Out.UrbanPolygons.Add(MoveTemp(Q));
			}
		}
		// urban outline: target settlement cells bbox
		{
			const TArray<int32>& TCells = Target.Cells;
			int32 MinC = 1000000, MaxC = -1000000, MinR = 1000000, MaxR = -1000000;
			for (int32 Cell : TCells)
			{
				const int32 C = Cell % Cols, R = Cell / Cols;
				MinC = FMath::Min(MinC, C);
				MaxC = FMath::Max(MaxC, C);
				MinR = FMath::Min(MinR, R);
				MaxR = FMath::Max(MaxR, R);
			}
			if (TCells.Num() == 0) MinC = MaxC = MinR = MaxR = 0;
			const double Cm = (double)CellM;
			Out.UrbanOutline.Add(FVector2D(R2(MinC * Cm - Ox), R2(MinR * Cm - Oz)));
			Out.UrbanOutline.Add(FVector2D(R2((MaxC + 1) * Cm - Ox), R2(MinR * Cm - Oz)));
			Out.UrbanOutline.Add(FVector2D(R2((MaxC + 1) * Cm - Ox), R2((MaxR + 1) * Cm - Oz)));
			Out.UrbanOutline.Add(FVector2D(R2(MinC * Cm - Ox), R2((MaxR + 1) * Cm - Oz)));
		}
		// military walls / gate
		Out.MilitaryWalls.Reset();
		for (const FWall& W : Walls)
		{
			FMACityWall O;
			O.Id = W.Id;
			O.A = W.A;
			O.B = W.B;
			O.HeightM = W.H;
			O.ThicknessM = W.T;
			Out.MilitaryWalls.Add(O);
		}
		Out.GateAtM = Gate.At;
		Out.GateWidthM = Gate.W;
		Out.GateFacing = Gate.Facing;
		// settlement / poi metadata
		Out.Settlements.Reset();
		for (int32 SI : Included)
		{
			const FSettlementOut& S = Settlements[SI];
			const FVector2D Sc = WorldToLocal(S.Centre);
			FMACitySettlementMeta M;
			M.Id = S.Id;
			M.Name = S.Name;
			M.Type = S.Type;
			M.Centre = FVector2D(R2(Sc.X), R2(Sc.Y));
			M.bHasArea = true;
			M.AreaKm2 = S.AreaKm2;
			M.bHasRadius = true;
			M.RadiusM = S.RadiusM;
			M.bIsLargest = S.bIsLargest;
			for (const FMAWorldDistrictOut& D : S.Districts)
			{
				TArray<FVector2D> Pts;
				for (int32 Cell : D.Cells)
				{
					if (InCropCell(Cell % Cols, Cell / Cols))
					{
						Pts.Add(FVector2D(((Cell % Cols) + 0.5) * CellM - Ox, ((Cell / Cols) + 0.5) * CellM - Oz));
					}
				}
				if (Pts.Num() == 0) continue;
				double Cx = 0.0, Cz = 0.0;
				for (const FVector2D& P : Pts) { Cx += P.X; Cz += P.Y; }
				Cx /= (double)Pts.Num();
				Cz /= (double)Pts.Num();
				FMACityDistrictMeta DM;
				DM.Type = D.Type;
				DM.LegacyId = WorldToLegacyDistrict(D.Type);
				DM.Centre = FVector2D(R2(Cx), R2(Cz));
				DM.Cells = Pts.Num();
				DM.SharePct = D.SharePct;
				M.Districts.Add(MoveTemp(DM));
			}
			Out.Settlements.Add(MoveTemp(M));
		}
		Out.Pois.Reset();
		for (const FMAWorldPoiOut& P : World.Pois)
		{
			const FVector2D L = WorldToLocal(P.At);
			if (MinX <= L.X && L.X <= MaxX && MinZ <= L.Y && L.Y <= MaxZ)
			{
				FMACityPoiMeta M;
				M.Id = P.Id;
				M.Type = P.Type;
				M.Label = P.Label;
				M.Name = P.Name;
				M.AtM = FVector2D(R2(L.X), R2(L.Y));
				M.bHasSettlementId = P.bHasSettlementId;
				M.SettlementId = P.SettlementId;
				Out.Pois.Add(MoveTemp(M));
			}
		}
		// seed-wired category props: every layout array (buildings, roads, farms, plazas, water, lamps) is filled by now
		MACityPropGen::Generate(Out);
		Out.Gaps = Gaps;
		Out.Notes = Notes;
		LastGenMs = (FPlatformTime::Seconds() - TStart) * 1000.0;
		return true;
	}

	bool FRollCity::Build(FMACityLayout& OutLayout, FString& OutError)
	{
		return Make(OutLayout, OutError);
	}
}
