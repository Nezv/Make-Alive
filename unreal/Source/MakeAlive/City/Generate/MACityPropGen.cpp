#include "MACityPropGen.h"

#include "MAPyRandom.h"

#include <algorithm>
#include <cmath>

// Seed-wired category props. All geometry is plain 2D in city metres: V2 = (x, z); a prop's height is its AtM.Y.
// Everything here is deterministic from one FMAPyRandom stream, drawn in a fixed order (category by category,
// buildings/roads/farms in layout order), so the same layout always yields the same props.

namespace
{
	using V2 = FVector2D;

	double Cross2(const V2& A, const V2& B) { return A.X * B.Y - A.Y * B.X; }
	double Dot2(const V2& A, const V2& B) { return A.X * B.X + A.Y * B.Y; }
	V2 Left(const V2& D) { return V2(-D.Y, D.X); }
	V2 Unit2(const V2& D)
	{
		const double L = std::sqrt(D.X * D.X + D.Y * D.Y);
		return L > 1e-9 ? V2(D.X / L, D.Y / L) : V2(1.0, 0.0);
	}
	double Len2(const V2& D) { return std::sqrt(D.X * D.X + D.Y * D.Y); }
	/** rot_y of a ground direction: local +X points along (cos, -sin) in (x, z). */
	double YawOf(const V2& D) { return FMath::RadiansToDegrees(std::atan2(-D.Y, D.X)); }

	double PointSeg(const V2& P, const V2& A, const V2& B, double* OutT = nullptr)
	{
		const V2 AB = B - A;
		const double L2 = Dot2(AB, AB);
		double T = L2 > 1e-12 ? Dot2(P - A, AB) / L2 : 0.0;
		T = FMath::Clamp(T, 0.0, 1.0);
		if (OutT) *OutT = T;
		return Len2(P - (A + AB * T));
	}

	bool InPoly(const V2& P, const TArray<V2>& Poly)
	{
		bool bIn = false;
		const int32 N = Poly.Num();
		for (int32 I = 0, J = N - 1; I < N; J = I++)
		{
			const V2& A = Poly[I];
			const V2& B = Poly[J];
			if (((A.Y > P.Y) != (B.Y > P.Y)) && (P.X < (B.X - A.X) * (P.Y - A.Y) / (B.Y - A.Y) + A.X))
			{
				bIn = !bIn;
			}
		}
		return bIn;
	}

	double PolyEdgeDist(const V2& P, const TArray<V2>& Poly)
	{
		double Best = 1e18;
		const int32 N = Poly.Num();
		for (int32 I = 0; I < N; ++I)
		{
			Best = FMath::Min(Best, PointSeg(P, Poly[I], Poly[(I + 1) % N]));
		}
		return Best;
	}

	double SignedArea(const TArray<V2>& Poly)
	{
		double A = 0.0;
		const int32 N = Poly.Num();
		for (int32 I = 0; I < N; ++I)
		{
			A += Cross2(Poly[I], Poly[(I + 1) % N]);
		}
		return 0.5 * A;
	}

	void BoxOf(const TArray<V2>& Poly, double& X0, double& Z0, double& X1, double& Z1)
	{
		X0 = Z0 = 1e18;
		X1 = Z1 = -1e18;
		for (const V2& P : Poly)
		{
			X0 = FMath::Min(X0, P.X);
			Z0 = FMath::Min(Z0, P.Y);
			X1 = FMath::Max(X1, P.X);
			Z1 = FMath::Max(Z1, P.Y);
		}
	}

	V2 Centroid(const TArray<V2>& Poly)
	{
		V2 C(0.0, 0.0);
		for (const V2& P : Poly) C += P;
		return Poly.Num() ? C / (double)Poly.Num() : C;
	}

	/** Uniform grid of ids keyed by cell. */
	struct FHash
	{
		double Cell = 16.0;
		TMap<int64, TArray<int32>> M;
		static int64 Key(int32 Ix, int32 Iy) { return ((int64)Ix << 32) ^ (int64)(uint32)Iy; }
		void AddBox(double X0, double Z0, double X1, double Z1, int32 Id)
		{
			const int32 Ix0 = (int32)std::floor(X0 / Cell), Ix1 = (int32)std::floor(X1 / Cell);
			const int32 Iy0 = (int32)std::floor(Z0 / Cell), Iy1 = (int32)std::floor(Z1 / Cell);
			if ((int64)(Ix1 - Ix0 + 1) * (int64)(Iy1 - Iy0 + 1) > 40000) return; // absurd polygon: skip
			for (int32 Ix = Ix0; Ix <= Ix1; ++Ix)
				for (int32 Iy = Iy0; Iy <= Iy1; ++Iy)
					M.FindOrAdd(Key(Ix, Iy)).Add(Id);
		}
		template <typename F>
		void Query(double X0, double Z0, double X1, double Z1, F Fn) const
		{
			const int32 Ix0 = (int32)std::floor(X0 / Cell), Ix1 = (int32)std::floor(X1 / Cell);
			const int32 Iy0 = (int32)std::floor(Z0 / Cell), Iy1 = (int32)std::floor(Z1 / Cell);
			for (int32 Ix = Ix0; Ix <= Ix1; ++Ix)
				for (int32 Iy = Iy0; Iy <= Iy1; ++Iy)
					if (const TArray<int32>* L = M.Find(Key(Ix, Iy)))
						for (int32 Id : *L) Fn(Id);
		}
	};

	struct FBld
	{
		const FMACityBuilding* B = nullptr;
		double X0 = 0, Z0 = 0, X1 = 0, Z1 = 0;
		V2 C;
		double Sign = 1.0; // +1: CCW footprint (outward normal of edge d is (d.Y, -d.X))
		bool bUrban = false; // downtown / old_town / commercial_strip
		bool bOld = false;   // downtown / old_town
	};

	struct FRoadSeg
	{
		const FMACityRoad* R = nullptr;
		V2 A, B, D;
		double Len = 0, Half = 0, Curb = 0;
		bool bAsph = false;
	};

	struct FCirc { V2 P; double R; };

	struct FSub { const TCHAR* Name; double W; double R; };

	struct FOpt
	{
		double Rb = 0.4;           // clearance to building footprints
		double RoadMargin = -1e9;  // min distance from a carriageway edge (-1e9: no test)
		bool bCurb = false;        // measure RoadMargin from the curb edge
		int32 ExceptRoad = -1;
		double DoorD = 0.0;
		bool bLimit = false;       // also stay out of the buildings' LimitBox
		bool bNoCirc = false;
		bool bRoadClutter = false; // also avoid Layout.Cover / Layout.Barricades pieces
	};

	struct FCtx
	{
		FMACityLayout& L;
		FMAPyRandom Rng;
		TArray<FBld> Blds;
		FHash BldH;
		TArray<FRoadSeg> Roads;
		FHash RoadH;
		TArray<const TArray<V2>*> Water;
		FHash WaterH;
		TArray<FCirc> Circs;
		FHash CircH;
		double MaxCircR = 1.0;
		TArray<V2> Doors;
		TArray<V2> DoorN; // outward normal per door
		FHash DoorH;
		TArray<V2> CoverPts; // street cover and barricade pieces that road props keep clear of
		TArray<double> CoverR;
		FHash CoverH;
		double MaxCoverR = 1.0;
		V2 Spawn;

		explicit FCtx(FMACityLayout& InL)
			: L(InL), Rng(FString::Printf(TEXT("cityprops:%d"), InL.Seed))
		{
			BldH.Cell = 16.0;
			RoadH.Cell = 32.0;
			WaterH.Cell = 64.0;
			CircH.Cell = 6.0;
			DoorH.Cell = 8.0;
			CoverH.Cell = 8.0;
			Spawn = V2(L.Spawn.AtM.X, L.Spawn.AtM.Z);
		}

		double U(double A, double B) { return Rng.Uniform(A, B); }
		double R01() { return Rng.Random(); }

		int32 Pick(const TArray<double>& W)
		{
			double S = 0.0;
			for (double V : W) S += V;
			if (S <= 0.0) return -1;
			double T = R01() * S;
			for (int32 I = 0; I < W.Num(); ++I)
			{
				T -= W[I];
				if (T < 0.0 && W[I] > 0.0) return I;
			}
			for (int32 I = W.Num() - 1; I >= 0; --I) if (W[I] > 0.0) return I;
			return -1;
		}

		// ---------------------------------------------------------------- index building
		void Index()
		{
			Blds.Reset();
			for (const FMACityBuilding& B : L.Buildings)
			{
				if (B.Footprint.Num() < 3) continue;
				FBld F;
				F.B = &B;
				BoxOf(B.Footprint, F.X0, F.Z0, F.X1, F.Z1);
				F.C = Centroid(B.Footprint);
				F.Sign = SignedArea(B.Footprint) >= 0.0 ? 1.0 : -1.0;
				F.bOld = B.WorldDistrict == TEXT("downtown") || B.WorldDistrict == TEXT("old_town");
				F.bUrban = F.bOld || B.WorldDistrict == TEXT("commercial_strip");
				const int32 Id = Blds.Add(F);
				BldH.AddBox(F.X0 - 1.0, F.Z0 - 1.0, F.X1 + 1.0, F.Z1 + 1.0, Id);
				auto AddDoor = [&](const V2& At, V2 Nrm)
				{
					if (Len2(Nrm) < 0.5) Nrm = Unit2(At - F.C);
					Doors.Add(At);
					DoorN.Add(Unit2(Nrm));
				};
				for (const FMACityDoor& D : B.Doors) AddDoor(V2(D.AtM.X, D.AtM.Z), D.Normal);
				for (const FMACityDoor& D : B.Shopfronts) AddDoor(V2(D.AtM.X, D.AtM.Z), D.Normal);
				for (const FMACityPhysicsDoor& D : B.PhysicsDoors) if (D.Kind != TEXT("inner")) AddDoor(V2(D.AtM.X, D.AtM.Z), V2(0.0, 0.0));
			}
			for (int32 I = 0; I < Doors.Num(); ++I)
			{
				DoorH.AddBox(Doors[I].X - 0.1, Doors[I].Y - 0.1, Doors[I].X + 0.1, Doors[I].Y + 0.1, I);
			}
			Roads.Reset();
			for (const FMACityRoad& R : L.Roads)
			{
				FRoadSeg S;
				S.R = &R;
				S.A = V2(R.A.X, R.A.Y);
				S.B = V2(R.B.X, R.B.Y);
				S.Len = Len2(S.B - S.A);
				if (S.Len < 0.5) continue;
				S.D = (S.B - S.A) / S.Len;
				S.Half = 0.5 * (R.RoadWidthM > 0.0 ? R.RoadWidthM : 6.0);
				S.Curb = R.CurbWidthM;
				S.bAsph = R.Kind == TEXT("asphalt");
				const int32 Id = Roads.Add(S);
				RoadH.AddBox(FMath::Min(S.A.X, S.B.X) - 10, FMath::Min(S.A.Y, S.B.Y) - 10,
					FMath::Max(S.A.X, S.B.X) + 10, FMath::Max(S.A.Y, S.B.Y) + 10, Id);
			}
			Water.Reset();
			for (const TArray<V2>& P : L.WaterPolygons)
			{
				if (P.Num() < 3) continue;
				double X0, Z0, X1, Z1;
				BoxOf(P, X0, Z0, X1, Z1);
				WaterH.AddBox(X0, Z0, X1, Z1, Water.Add(&P));
			}
			CoverPts.Reset();
			CoverR.Reset();
			for (const FMACityCover& Cv : L.Cover) CoverAdd(V2(Cv.AtM.X, Cv.AtM.Z), 1.8);
			for (const FMACityBarricade& Bc : L.Barricades)
			{
				CoverAdd(V2(Bc.AtM.X, Bc.AtM.Z), FMath::Max(1.5, 0.5 * FMath::Max(Bc.SizeM.X, Bc.SizeM.Z) + 0.5));
			}
			for (const FMACityLamp& Lp : L.Lamps) CircAdd(V2(Lp.AtM.X, Lp.AtM.Z), 0.8);
			for (const FMACityBarricade& Bc : L.Barricades)
			{
				CircAdd(V2(Bc.AtM.X, Bc.AtM.Z), FMath::Max(1.5, 0.5 * FMath::Max(Bc.SizeM.X, Bc.SizeM.Z) + 1.0));
			}
		}

		// ---------------------------------------------------------------- tests
		void CircAdd(const V2& P, double R)
		{
			MaxCircR = FMath::Max(MaxCircR, R);
			CircH.AddBox(P.X, P.Y, P.X, P.Y, Circs.Add({P, R}));
		}
		void CoverAdd(const V2& P, double R)
		{
			MaxCoverR = FMath::Max(MaxCoverR, R);
			const int32 Id = CoverPts.Add(P);
			CoverR.Add(R);
			CoverH.AddBox(P.X, P.Y, P.X, P.Y, Id);
		}
		bool CoverFree(const V2& P, double R) const
		{
			bool bFree = true;
			const double Q = R + MaxCoverR;
			CoverH.Query(P.X - Q, P.Y - Q, P.X + Q, P.Y + Q, [&](int32 Id)
			{
				if (Len2(CoverPts[Id] - P) < CoverR[Id] + R) bFree = false;
			});
			return bFree;
		}
		bool CircFree(const V2& P, double R) const
		{
			bool bFree = true;
			const double Q = R + MaxCircR;
			CircH.Query(P.X - Q, P.Y - Q, P.X + Q, P.Y + Q, [&](int32 Id)
			{
				const FCirc& C = Circs[Id];
				if (Len2(C.P - P) < C.R + R) bFree = false;
			});
			return bFree;
		}
		bool DoorClear(const V2& P, double D) const
		{
			bool bOk = true;
			DoorH.Query(P.X - D, P.Y - D, P.X + D, P.Y + D, [&](int32 Id)
			{
				if (Len2(Doors[Id] - P) < D) bOk = false;
			});
			return bOk;
		}
		/** Exterior door keep-out: 2.2 m radius, plus a 3.2 m cone in front of each door/shopfront (both grown by the prop radius). */
		bool DoorKeepOutClear(const V2& P, double R) const
		{
			bool bOk = true;
			const double Q = 3.2 + R + 1.0;
			DoorH.Query(P.X - Q, P.Y - Q, P.X + Q, P.Y + Q, [&](int32 Id)
			{
				if (!bOk) return;
				const V2 D = P - Doors[Id];
				const double Dist = Len2(D);
				if (Dist < 2.2 + R) { bOk = false; return; }
				const double Fwd = Dot2(D, DoorN[Id]);
				if (Fwd > 0.0 && Fwd < 3.2 + R && std::fabs(Cross2(DoorN[Id], D)) < 1.0 + 0.3 * Fwd + R) bOk = false;
			});
			return bOk;
		}
		bool InWater(const V2& P) const
		{
			bool bIn = false;
			WaterH.Query(P.X, P.Y, P.X, P.Y, [&](int32 Id)
			{
				if (!bIn && InPoly(P, *Water[Id])) bIn = true;
			});
			return bIn;
		}
		/** True when P is inside a footprint, within Rb of one, or (bLimit) inside a LimitBox. */
		bool BuildingBlocked(const V2& P, double Rb, bool bLimit) const
		{
			bool bBlock = false;
			BldH.Query(P.X - Rb, P.Y - Rb, P.X + Rb, P.Y + Rb, [&](int32 Id)
			{
				if (bBlock) return;
				const FBld& F = Blds[Id];
				if (P.X < F.X0 - Rb || P.X > F.X1 + Rb || P.Y < F.Z0 - Rb || P.Y > F.Z1 + Rb) return;
				if (InPoly(P, F.B->Footprint) || PolyEdgeDist(P, F.B->Footprint) < Rb) { bBlock = true; return; }
				if (bLimit && F.B->LimitBox.Num() >= 3 && InPoly(P, F.B->LimitBox)) bBlock = true;
			});
			return bBlock;
		}
		/** Min distance from P to a carriageway edge (curb edge with bCurb) of any road except one; 1e9 if none within Reach. */
		double RoadEdge(const V2& P, int32 Except = -1, double Reach = 12.0, bool bCurb = false) const
		{
			double Best = 1e9;
			RoadH.Query(P.X - Reach, P.Y - Reach, P.X + Reach, P.Y + Reach, [&](int32 Id)
			{
				if (Id == Except) return;
				const FRoadSeg& S = Roads[Id];
				const double D = PointSeg(P, S.A, S.B) - S.Half - (bCurb ? S.Curb : 0.0);
				Best = FMath::Min(Best, D);
			});
			return Best;
		}
		FString DistrictNear(const V2& P) const
		{
			double Best = 60.0;
			const FBld* Found = nullptr;
			BldH.Query(P.X - 40, P.Y - 40, P.X + 40, P.Y + 40, [&](int32 Id)
			{
				const double D = Len2(Blds[Id].C - P);
				if (D < Best) { Best = D; Found = &Blds[Id]; }
			});
			return Found ? Found->B->WorldDistrict : FString(TEXT("rural"));
		}
		const FBld* NearestBld(const V2& P, double Reach) const
		{
			double Best = Reach;
			const FBld* Found = nullptr;
			BldH.Query(P.X - Reach, P.Y - Reach, P.X + Reach, P.Y + Reach, [&](int32 Id)
			{
				const double D = PolyEdgeDist(P, Blds[Id].B->Footprint);
				if (D < Best) { Best = D; Found = &Blds[Id]; }
			});
			return Found;
		}
		bool NearRoadsMaybe() const { return Roads.Num() > 0; }

		// ---------------------------------------------------------------- placement
		bool Try(TArray<FMACityProp>& Out, const TCHAR* Cat, const FString& Sub, const V2& P, double Y, double Yaw, double R,
			const FOpt& O, const FString& Owner = FString(), double Scale = 1.0)
		{
			if (Len2(P - Spawn) < 10.0 + R) return false;
			if (InWater(P)) return false;
			if (BuildingBlocked(P, O.Rb, O.bLimit)) return false;
			if (O.RoadMargin > -1e8 && RoadEdge(P, O.ExceptRoad, 12.0, O.bCurb) < O.RoadMargin) return false;
			if (O.DoorD > 0.0 && !DoorClear(P, O.DoorD)) return false;
			if (Sub != TEXT("alley_wire") && !DoorKeepOutClear(P, R)) return false;
			if (O.bRoadClutter && !CoverFree(P, R + 1.0)) return false;
			if (!O.bNoCirc && !CircFree(P, R)) return false;
			if (!O.bNoCirc) CircAdd(P, R);
			FMACityProp Pr;
			Pr.Category = Cat;
			Pr.Subtype = Sub;
			Pr.AtM = FVector(P.X, Y, P.Y);
			Pr.YawDeg = Yaw;
			Pr.Scale = Scale;
			Pr.Zone = DistrictNear(P);
			Pr.OwnerId = Owner;
			Out.Add(MoveTemp(Pr));
			return true;
		}
	};

	// ------------------------------------------------------------------ spawn tables

	const FSub kAlley[] = {
		{TEXT("dumpster_closed"), 3.0, 1.0}, {TEXT("dumpster_open"), 2.0, 1.0}, {TEXT("trash_can"), 4.0, 0.4},
		{TEXT("trash_bag_pile"), 3.0, 0.6}, {TEXT("cardboard_stack"), 2.5, 0.6}, {TEXT("barrel_oil"), 2.0, 0.4},
		{TEXT("barrel_fire"), 1.1, 0.5}, {TEXT("pallet"), 2.0, 0.7}, {TEXT("crate_stack"), 2.0, 0.7},
		{TEXT("mailbox"), 1.0, 0.45},
	};
	const FSub kSidewalk[] = {
		{TEXT("mailbox"), 3.0, 0.45}, {TEXT("trash_can"), 4.0, 0.4}, {TEXT("bench"), 3.0, 1.0}, {TEXT("street_sign"), 3.0, 0.3},
		{TEXT("vending_machine"), 2.5, 0.7}, {TEXT("shopping_cart"), 1.5, 0.6}, {TEXT("traffic_cone"), 1.2, 0.3},
		{TEXT("barrel_hazard"), 0.8, 0.5},
	};
	const FSub kRoadVehicle[] = {
		{TEXT("vehicle_sedan"), 4.0, 2.6}, {TEXT("vehicle_pickup"), 2.5, 2.9}, {TEXT("vehicle_van"), 2.0, 3.0},
		{TEXT("vehicle_police"), 1.0, 2.6}, {TEXT("vehicle_truck"), 0.0, 4.5},
	};
	const FSub kIndustrial[] = {
		{TEXT("shipping_container"), 3.0, 3.2}, {TEXT("pallet"), 3.0, 0.8}, {TEXT("cable_reel"), 1.5, 1.0},
		{TEXT("generator"), 1.2, 1.2}, {TEXT("barrel_oil"), 3.0, 0.4}, {TEXT("crate_stack"), 3.0, 0.8},
		{TEXT("sandbag_wall"), 1.0, 1.6},
	};

	template <size_t N>
	TArray<double> Weights(const FSub (&T)[N])
	{
		TArray<double> W;
		for (const FSub& S : T) W.Add(S.W);
		return W;
	}

	/** Half width / half length of a vehicle footprint (m). */
	void VehicleSize(const FString& S, double& HalfW, double& HalfL)
	{
		if (S == TEXT("vehicle_truck")) { HalfW = 1.3; HalfL = 4.0; }
		else if (S == TEXT("vehicle_van")) { HalfW = 1.05; HalfL = 2.8; }
		else if (S == TEXT("vehicle_pickup")) { HalfW = 1.0; HalfL = 2.7; }
		else { HalfW = 0.95; HalfL = 2.3; }
	}

	// ------------------------------------------------------------------ alleys
	void GenAlley(FCtx& C, TArray<FMACityProp>& Out, int32 Cap)
	{
		const TArray<double> BaseW = Weights(kAlley);
		TMap<int64, int32> WireCount;
		TMap<int64, V2> WireLast;
		TArray<int32> PerBld;
		PerBld.SetNumZeroed(C.Blds.Num());
		for (int32 I = 0; I < C.Blds.Num() && Out.Num() < Cap; ++I)
		{
			const FBld& A = C.Blds[I];
			const TArray<V2>& Fp = A.B->Footprint;
			const int32 N = Fp.Num();
			for (int32 E = 0; E < N && Out.Num() < Cap; ++E)
			{
				const V2 Pa = Fp[E], Pb = Fp[(E + 1) % N];
				const double Len = Len2(Pb - Pa);
				if (Len < 2.5) continue;
				const V2 D = (Pb - Pa) / Len;
				const V2 Nrm = V2(D.Y, -D.X) * A.Sign;
				const int32 Ns = FMath::Max(1, (int32)std::floor(Len / 2.4));
				for (int32 K = 0; K < Ns; ++K)
				{
					const double T = FMath::Clamp((K + 0.5 + C.U(-0.35, 0.35)) / (double)Ns, 0.04, 0.96);
					const V2 P = Pa + D * (Len * T);
					// nearest facing wall along the outward normal
					double BestS = 1e9;
					int32 BestJ = -1;
					C.BldH.Query(P.X - 8.0, P.Y - 8.0, P.X + 8.0, P.Y + 8.0, [&](int32 J)
					{
						if (J == I) return;
						const FBld& Bj = C.Blds[J];
						const TArray<V2>& Fj = Bj.B->Footprint;
						const int32 Nj = Fj.Num();
						for (int32 F = 0; F < Nj; ++F)
						{
							const V2 Qa = Fj[F], Qb = Fj[(F + 1) % Nj];
							const V2 Ed = Qb - Qa;
							const double Den = Cross2(Nrm, Ed);
							if (std::fabs(Den) < 1e-9) continue;
							const double S = Cross2(Qa - P, Ed) / Den;
							const double U = Cross2(Qa - P, Nrm) / Den;
							if (S <= 0.05 || S > 7.6 || U < 0.0 || U > 1.0) continue;
							const V2 NJ = Unit2(V2(Ed.Y, -Ed.X) * Bj.Sign);
							if (Dot2(NJ, Nrm) > -0.7) continue; // not a facing wall
							if (S < BestS) { BestS = S; BestJ = J; }
						}
					});
					const bool bPair = BestJ >= 0 && BestS >= 1.8 && BestS <= 7.5;
					const bool bTight = BestJ >= 0 && BestS < 1.8;
					if (bTight) continue;
					const V2 Q = P + Nrm * 0.55 + D * C.U(-0.4, 0.4);
					if (bPair && BestJ > I && A.bOld && C.Blds[BestJ].bOld && BestS <= 6.5 && C.R01() < 0.30)
					{
						const FBld& Bj = C.Blds[BestJ];
						const double Hmin = FMath::Min(A.B->HeightM, Bj.B->HeightM);
						const int64 Key = (int64)I * 1000003LL + BestJ;
						int32& Cnt = WireCount.FindOrAdd(Key);
						const V2* Last = WireLast.Find(Key);
						bool bRoadCross = false;
						for (int32 Sm = 0; Sm <= 6 && !bRoadCross; ++Sm)
						{
							const V2 Sp = P + Nrm * (BestS * Sm / 6.0);
							if (C.RoadEdge(Sp, -1, 8.0) < 0.5) bRoadCross = true;
						}
						if (!bRoadCross && Hmin >= 6.0 && Cnt < 3 && (!Last || Len2(*Last - P) >= 3.5))
						{
							const V2 Hit = P + Nrm * BestS;
							FMACityProp W;
							W.Category = TEXT("alley");
							W.Subtype = TEXT("alley_wire");
							const double Y = FMath::Clamp(Hmin * C.U(0.55, 0.85), 5.5, 14.0);
							W.AtM = FVector(P.X, Y, P.Y);
							W.EndM = FVector(Hit.X, Y, Hit.Y);
							W.YawDeg = YawOf(Nrm);
							W.Zone = A.B->WorldDistrict;
							W.OwnerId = A.B->Id;
							Out.Add(MoveTemp(W));
							++Cnt;
							WireLast.Add(Key, P);
						}
					}
					double Prob = 0.0;
					if (bPair) Prob = A.bUrban ? 0.34 : 0.22;
					else if (C.RoadEdge(Q) > 4.0) Prob = A.bUrban ? 0.12 : 0.07; // side and rear walls: residential and single buildings too
					if (Prob <= 0.0 || PerBld[I] >= 12 || C.R01() >= Prob) continue;
					TArray<double> W = BaseW;
					W[6] = A.bOld ? 1.1 : 0.0; // barrel_fire only in downtown/old_town alleys (~5%)
						W[9] = A.bUrban ? 0.4 : 2.2; // mailboxes mostly on residential walls
					const double Gap = bPair ? BestS : 99.0;
					if (Gap < 3.2) { W[0] = 0.0; W[1] = 0.0; }
					const int32 Pi = C.Pick(W);
					if (Pi < 0) continue;
					const FSub& S = kAlley[Pi];
						if (bPair)
						{
							// keep a >= 1.1 m walkable channel between this wall's props and the opposite wall
							bool bChannel = false;
							for (double Tt = 0.55; Tt <= BestS - 0.55 && !bChannel; Tt += 0.25)
							{
								const V2 M = P + Nrm * Tt;
								if (Len2(M - Q) >= S.R + 0.55 && C.CircFree(M, 0.55)) bChannel = true;
							}
							if (!bChannel) continue;
						}
					FOpt O;
					O.Rb = 0.35;
					O.RoadMargin = 1.0;
					O.DoorD = 2.0;
					const bool bHeavy = Pi <= 1;
					const double Yaw = YawOf(D) + (bHeavy ? 0.0 : (C.R01() < 0.5 ? 180.0 : 0.0)) + (Pi == 5 || Pi == 6 ? C.U(0, 360) : C.U(-6, 6));
					if (C.Try(Out, TEXT("alley"), S.Name, Q, C.L.PavementY, Yaw, S.R, O, A.B->Id, C.U(0.95, 1.1)))
					{
						++PerBld[I];
					}
				}
			}
		}
	}

	// ------------------------------------------------------------------ intersections, sidewalks, traffic lights
	struct FArm { V2 Dir; int32 Tier; double Half; };
	struct FNode { V2 P; TArray<FArm> Arms; };

	void BuildNodes(FCtx& C, TArray<FNode>& Nodes)
	{
		FHash NH;
		NH.Cell = 6.0;
		auto NodeAt = [&](const V2& P) -> int32
		{
			int32 Found = -1;
			NH.Query(P.X - 2.2, P.Y - 2.2, P.X + 2.2, P.Y + 2.2, [&](int32 Id)
			{
				if (Found < 0 && Len2(Nodes[Id].P - P) < 2.2) Found = Id;
			});
			if (Found >= 0) return Found;
			FNode N;
			N.P = P;
			Found = Nodes.Add(N);
			NH.AddBox(P.X, P.Y, P.X, P.Y, Found);
			return Found;
		};
		for (int32 I = 0; I < C.Roads.Num(); ++I)
		{
			const FRoadSeg& S = C.Roads[I];
			if (!S.bAsph || S.R->bFarmTrack) continue;
			for (int32 End = 0; End < 2; ++End)
			{
				const V2 P = End ? S.B : S.A;
				const V2 Away = End ? -S.D : S.D;
				const int32 Ni = NodeAt(P);
				Nodes[Ni].Arms.Add({Away, S.R->Tier, S.Half});
				// T junction: this end touches the middle of another asphalt road
				C.RoadH.Query(P.X - 3, P.Y - 3, P.X + 3, P.Y + 3, [&](int32 J)
				{
					if (J == I) return;
					const FRoadSeg& O = C.Roads[J];
					if (!O.bAsph || O.R->bFarmTrack) return;
					double T = 0.0;
					const double D = PointSeg(P, O.A, O.B, &T);
					if (D < 1.0 + 0.3 * O.Half && T > 0.04 && T < 0.96 && O.Len * T > 3.0 && O.Len * (1.0 - T) > 3.0)
					{
						Nodes[Ni].Arms.Add({O.D, O.R->Tier, O.Half});
						Nodes[Ni].Arms.Add({-O.D, O.R->Tier, O.Half});
					}
				});
			}
		}
	}

	void GenSidewalk(FCtx& C, TArray<FMACityProp>& Out, int32 Cap, const TArray<FNode>& Nodes)
	{
		const TArray<double> BaseW = Weights(kSidewalk);
		for (int32 I = 0; I < C.Roads.Num() && Out.Num() < Cap; ++I)
		{
			const FRoadSeg& S = C.Roads[I];
			const FMACityRoad& R = *S.R;
			if (!S.bAsph || R.bBridge || R.bFarmTrack || R.Tier < 1 || R.Tier > 4 || R.CurbWidthM <= 0.0) continue;
			const double Dens = R.Tier == 1 ? 1.0 : R.Tier == 2 ? 0.9 : R.Tier == 3 ? 0.7 : 0.4;
			const V2 Nl = Left(S.D);
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				const V2 Sn = Nl * (double)Side;
				double T = C.U(6.0, 14.0);
				while (T < S.Len - 6.0 && Out.Num() < Cap)
				{
					const V2 Base = S.A + S.D * T;
					const FString Dist = C.DistrictNear(Base + Sn * (S.Half + 2.0));
					const bool bUrb = Dist == TEXT("downtown") || Dist == TEXT("old_town") || Dist == TEXT("commercial_strip");
					T += C.U(9.0, 22.0) / (Dens * (bUrb ? 1.3 : 1.0));
					TArray<double> W = BaseW;
					if (!bUrb) { W[4] = 0.0; }
					if (R.Tier > 3) { W[6] = 0.0; W[7] = 0.0; }
					const int32 Pi = C.Pick(W);
					if (Pi < 0) continue;
					const FSub& Sub = kSidewalk[Pi];
					const bool bStoreOnly = Pi == 2 || Pi == 4 || Pi == 5;
					const bool bCurbOnly = Pi == 3 || Pi == 6 || Pi == 7;
					const bool bStore = bStoreOnly || (!bCurbOnly && C.R01() < 0.45);
					const double Off = bStore ? S.Half + S.Curb - 0.35 : S.Half + 0.45;
					const V2 P = Base + Sn * Off;
					if (Pi == 5)
					{
						// carts only near a supermarket or the commercial strip
						const FBld* Nb = C.NearestBld(P, 25.0);
						if (!Nb || !(Nb->B->Role.Contains(TEXT("supermarket")) || Nb->B->WorldDistrict == TEXT("commercial_strip"))) continue;
					}
					FOpt O;
					O.Rb = bStore ? 0.35 : 0.6;
					O.DoorD = 2.2;
					O.ExceptRoad = I;
					O.RoadMargin = 3.0; // far from other roads' carriageways: no corner clutter
					bool bNearNode = false;
					for (const FNode& N : Nodes)
					{
						if (N.Arms.Num() >= 3 && Len2(N.P - P) < 10.0) { bNearNode = true; break; }
					}
					if (bNearNode) continue;
					const double Yaw = YawOf(-Sn) + C.U(-8.0, 8.0) + ((Pi == 0 || Pi == 1 || Pi == 4) ? 0.0 : 0.0);
					C.Try(Out, TEXT("sidewalk"), Sub.Name, P, C.L.PavementY, Yaw, Sub.R, O, R.Id, 1.0);
				}
			}
			// bus shelters on tier 1-2: one every ~90-140 m of road
			if (R.Tier <= 2 && R.CurbWidthM >= 2.0)
			{
				double T = C.U(0.0, 120.0);
				while (T < S.Len - 8.0)
				{
					if (T > 8.0)
					{
						const int32 Side = C.R01() < 0.5 ? -1 : 1;
						const V2 Sn = Left(S.D) * (double)Side;
						const V2 P = S.A + S.D * T + Sn * (S.Half + FMath::Min(S.Curb - 1.0, 1.7));
						FOpt O;
						O.Rb = 0.5;
						O.DoorD = 2.5;
						O.ExceptRoad = I;
						O.RoadMargin = 4.0;
						C.Try(Out, TEXT("sidewalk"), TEXT("bus_shelter"), P, C.L.PavementY, YawOf(-Sn), 2.0, O, R.Id);
					}
					T += C.U(90.0, 140.0);
				}
			}
		}
	}

	void GenTrafficLights(FCtx& C, TArray<FMACityProp>& Out, int32 Cap, const TArray<FNode>& Nodes)
	{
		for (const FNode& N : Nodes)
		{
			if (Out.Num() >= Cap) break;
			// unique arms of tier 1-3
			TArray<FArm> Arms;
			for (const FArm& A : N.Arms)
			{
				if (A.Tier > 3) continue;
				bool bDup = false;
				for (const FArm& B : Arms) if (Dot2(A.Dir, B.Dir) > 0.9) { bDup = true; break; }
				if (!bDup) Arms.Add(A);
			}
			bool bCross = false;
			for (int32 I = 0; I < Arms.Num() && !bCross; ++I)
				for (int32 J = I + 1; J < Arms.Num(); ++J)
					if (std::fabs(Cross2(Arms[I].Dir, Arms[J].Dir)) > 0.3) { bCross = true; break; }
			if (!bCross || Arms.Num() < 3) continue;
			double MaxHalf = 0.0;
			for (const FArm& A : Arms) MaxHalf = FMath::Max(MaxHalf, A.Half);
			int32 Placed = 0;
			for (const FArm& A : Arms)
			{
				if (Placed >= 4) break;
				const V2 P = N.P + A.Dir * (MaxHalf + 1.8) + Left(A.Dir) * (A.Half + 0.9);
				FOpt O;
				O.Rb = 0.3;
				O.RoadMargin = 0.3;
				if (C.Try(Out, TEXT("sidewalk"), TEXT("traffic_light"), P, C.L.PavementY, YawOf(A.Dir), 0.5, O)) ++Placed;
			}
		}
	}

	// ------------------------------------------------------------------ road clusters and vehicles
	void GenRoad(FCtx& C, TArray<FMACityProp>& Out, int32 Cap, const TArray<FNode>& Nodes)
	{
		const TArray<double> VehW = Weights(kRoadVehicle);
		double Carry = 0.0; // fractional expected clusters carried across short segments
		for (int32 I = 0; I < C.Roads.Num() && Out.Num() < Cap; ++I)
		{
			const FRoadSeg& S = C.Roads[I];
			const FMACityRoad& R = *S.R;
			if (!S.bAsph || R.bBridge || R.bFarmTrack || R.Tier < 1 || R.Tier > 4 || S.Len < 14.0) continue;
			const double PerM = R.Tier == 1 ? 1.0 / 110.0 : R.Tier == 2 ? 1.0 / 140.0 : R.Tier == 3 ? 1.0 / 190.0 : 1.0 / 320.0;
			Carry += (S.Len - 8.0) * PerM;
			int32 NCl = (int32)std::floor(Carry);
			Carry -= NCl;
			NCl = FMath::Min(NCl, 1 + (int32)(S.Len / 40.0));
			for (int32 K = 0; K < NCl && Out.Num() < Cap; ++K)
			{
				const double Pad = FMath::Min(12.0, 0.3 * S.Len);
				const double T = C.U(Pad, S.Len - Pad);
				const int32 Side = C.R01() < 0.5 ? -1 : 1;
				const V2 Sn = Left(S.D) * (double)Side;
				const V2 Base = S.A + S.D * T;
				if (Len2(Base - C.Spawn) < 26.0) continue;
				bool bNear = false;
				for (const FNode& N : Nodes) if (Len2(N.P - Base) < 9.0) { bNear = true; break; }
				if (bNear || !C.CoverFree(Base, 3.0) || C.RoadEdge(Base, I, 14.0) < 6.0) continue;
				const FString Dist = C.DistrictNear(Base);
				const double Roll = C.R01();
				const double RoadW = S.Half * 2.0;
				auto OnRoad = [&](double Lat) { return Base + Sn * Lat; };
				if (Roll < 0.40)
				{
					// abandoned vehicle (leaves >= 3.8 m clear on the opposite side)
					TArray<double> W = VehW;
					if (R.Tier == 1 && (Dist == TEXT("downtown") || Dist == TEXT("commercial_strip"))) W[4] = 0.5;
					const int32 Pi = C.Pick(W);
					if (Pi < 0) continue;
					const FSub& V = kRoadVehicle[Pi];
					double Hw, Hl;
					VehicleSize(V.Name, Hw, Hl);
					const double Ang = C.U(-12.0, 12.0);
					const double Sa = std::fabs(std::sin(FMath::DegreesToRadians(Ang))), Ca = std::cos(FMath::DegreesToRadians(Ang));
					const double Ext = Hw * Ca + Hl * Sa; // lateral half extent
					const double Lat = S.Half - Ext - 0.25;
					if (RoadW - (2.0 * Ext + 0.25) < 3.8) continue;
					FOpt O;
					O.Rb = 0.2;
					O.bRoadClutter = true;
					C.Try(Out, TEXT("road"), V.Name, OnRoad(Lat), C.L.RoadY, YawOf(S.D) + Ang + (C.R01() < 0.5 ? 180.0 : 0.0), V.R, O, R.Id);
				}
				else if (Roll < 0.82)
				{
					// work-zone cluster: 2-3 drums, a sawhorse, cones
					FOpt O;
					O.Rb = 0.2;
					O.bRoadClutter = true;
					const double Lat = S.Half - 0.9;
					const bool bHaz = C.R01() < 0.4;
					const int32 Nd = (int32)C.Rng.RandInt(2, 3);
					for (int32 D = 0; D < Nd; ++D)
					{
						const V2 P = OnRoad(Lat - C.U(0.0, 0.9)) + S.D * C.U(-1.4, 1.4);
						C.Try(Out, TEXT("road"), bHaz ? TEXT("barrel_hazard") : TEXT("barrel_oil"), P, C.L.RoadY, C.U(0, 360), 0.5, O, R.Id);
					}
					C.Try(Out, TEXT("road"), TEXT("sawhorse"), OnRoad(Lat - 0.4) + S.D * C.U(-3.0, 3.0), C.L.RoadY, YawOf(S.D) + 90.0 + C.U(-10, 10), 0.8, O, R.Id);
					const int32 Nc = (int32)C.Rng.RandInt(1, 3);
					for (int32 Cn = 0; Cn < Nc; ++Cn)
					{
						C.Try(Out, TEXT("road"), TEXT("traffic_cone"), OnRoad(Lat - C.U(0.0, 1.4)) + S.D * C.U(-4.5, 4.5), C.L.RoadY, C.U(0, 360), 0.35, O, R.Id);
					}
				}
				else if (Roll < 0.92)
				{
					// jersey barrier run along the kerb lane
					FOpt O;
					O.Rb = 0.2;
					O.bRoadClutter = true;
					const int32 Nj = (int32)C.Rng.RandInt(1, 3);
					for (int32 J = 0; J < Nj; ++J)
					{
						C.Try(Out, TEXT("road"), TEXT("jersey_barrier"), OnRoad(S.Half - 0.9) + S.D * (3.1 * (J - 0.5 * (Nj - 1))), C.L.RoadY, YawOf(S.D), 1.5, O, R.Id);
					}
				}
				else
				{
					FOpt O;
					O.Rb = 0.2;
					O.bRoadClutter = true;
					const double Lat = S.Half - 1.6;
					if (RoadW - 3.4 < 3.8) continue;
					C.Try(Out, TEXT("road"), TEXT("rubble_pile"), OnRoad(Lat), C.L.RoadY, C.U(0, 360), 1.5, O, R.Id, C.U(0.9, 1.3));
				}
			}
		}
	}

	// ------------------------------------------------------------------ farms
	void GenFarm(FCtx& C, TArray<FMACityProp>& Out, int32 Cap)
	{
		for (const FMACityFarm& F : C.L.Farms)
		{
			if (Out.Num() >= Cap) break;
			const TArray<V2>& Poly = F.Polygon;
			if (Poly.Num() < 3) continue;
			double X0, Z0, X1, Z1;
			BoxOf(Poly, X0, Z0, X1, Z1);
			const double Area = std::fabs(SignedArea(Poly));
			if (Area < 400.0) continue;
			auto RandIn = [&](double Edge, V2& P) -> bool
			{
				for (int32 A = 0; A < 24; ++A)
				{
					P = V2(C.U(X0, X1), C.U(Z0, Z1));
					if (InPoly(P, Poly) && PolyEdgeDist(P, Poly) >= Edge) return true;
				}
				return false;
			};
			FOpt O;
			O.Rb = 2.0;
			O.RoadMargin = 2.0;
			O.bCurb = true;
			O.bLimit = true;
			const int32 NTr = Area > 14000.0 ? (int32)C.Rng.RandInt(1, 2) : (C.R01() < 0.6 ? 1 : 0);
			for (int32 K = 0; K < NTr; ++K)
			{
				V2 P;
				if (RandIn(6.0, P))
				{
					C.Try(Out, TEXT("farm"), TEXT("tractor"), P, F.YM, -F.RowAngleDeg + (C.R01() < 0.5 ? 180.0 : 0.0), 2.6, O, F.Id);
				}
			}
			const int32 NBale = (int32)C.Rng.RandInt(4, 10);
			int32 Placed = 0;
			V2 Cc;
			if (RandIn(5.0, Cc))
			{
				for (int32 A = 0; A < NBale * 4 && Placed < NBale; ++A)
				{
					if (A % 5 == 4 && !RandIn(5.0, Cc)) continue; // second cluster
					const double Ang = C.U(0, 6.283), Rad = C.U(0.8, 4.5);
					const V2 P = Cc + V2(std::cos(Ang), std::sin(Ang)) * Rad;
					if (!InPoly(P, Poly)) continue;
					FOpt Ob = O;
					Ob.Rb = 1.2;
					if (C.Try(Out, TEXT("farm"), TEXT("hay_bale"), P, F.YM, C.U(0, 360), 1.1, Ob, F.Id, C.U(0.9, 1.15))) ++Placed;
				}
			}
			// wood fence along edges that face a road, with ~6 m gate gaps
			const double Sgn = SignedArea(Poly) >= 0.0 ? 1.0 : -1.0;
			int32 Fence = 0;
			for (int32 E = 0; E < Poly.Num() && Fence < 60; ++E)
			{
				const V2 A = Poly[E], B = Poly[(E + 1) % Poly.Num()];
				const double Len = Len2(B - A);
				if (Len < 10.0) continue;
				const V2 D = (B - A) / Len;
				const V2 Out2 = V2(D.Y, -D.X) * Sgn;
				const V2 Mid = (A + B) * 0.5;
				if (C.RoadEdge(Mid + Out2 * 4.0, -1, 26.0) > 22.0) continue;
				const double GateAt = Len > 24.0 ? C.U(0.25, 0.75) * Len : -100.0;
				const int32 Ns = (int32)std::ceil(Len / 10.0);
				const double Step = Len / Ns;
				for (int32 K = 0; K < Ns && Fence < 60; ++K)
				{
					const double S0 = K * Step, S1 = (K + 1) * Step;
					if (GateAt > -50.0 && S1 > GateAt - 3.0 && S0 < GateAt + 3.0) continue;
					const V2 Pa = A + D * S0, Pb = A + D * S1, Pm = (Pa + Pb) * 0.5;
					if (C.InWater(Pm) || C.BuildingBlocked(Pm, 1.5, false)) continue;
					if (C.RoadEdge(Pm, -1, 6.0) < 1.5 || C.RoadEdge(Pa, -1, 6.0) < 1.0 || C.RoadEdge(Pb, -1, 6.0) < 1.0) continue;
					if (Len2(Pm - C.Spawn) < 10.0) continue;
					FMACityProp P;
					P.Category = TEXT("farm");
					P.Subtype = TEXT("wood_fence");
					P.AtM = FVector(Pa.X, F.YM, Pa.Y);
					P.EndM = FVector(Pb.X, F.YM, Pb.Y);
					P.YawDeg = YawOf(D);
					P.Zone = TEXT("farm_belt");
					P.OwnerId = F.Id;
					Out.Add(MoveTemp(P));
					++Fence;
				}
			}
		}
		// farmsteads: silo beside the barn, crates, pallets and drums around the yard
		for (const FBld& Fb : C.Blds)
		{
			if (Out.Num() >= Cap) break;
			const FMACityBuilding& B = *Fb.B;
			if (!(B.bHasProvision && B.ProvisionRole == TEXT("farmstead"))) continue;
			const double R0 = 0.5 * FMath::Max(Fb.X1 - Fb.X0, Fb.Z1 - Fb.Z0) + 1.5;
			const bool bBarn = B.Role.Contains(TEXT("barn")) || B.Archetype.Contains(TEXT("barn")) || B.Use.Contains(TEXT("barn"));
			FOpt O;
			O.Rb = 1.2;
			O.DoorD = 2.5;
			O.RoadMargin = 1.5;
			O.bCurb = true;
			auto Around = [&](const TCHAR* Sub, double R, double MinD, double MaxD, int32 Tries) -> bool
			{
				for (int32 A = 0; A < Tries; ++A)
				{
					const double Ang = C.U(0, 6.283), Rad = R0 + C.U(MinD, MaxD);
					const V2 P = Fb.C + V2(std::cos(Ang), std::sin(Ang)) * Rad;
					FOpt Op = O;
					Op.Rb = FMath::Max(1.2, R * 0.7);
					if (C.Try(Out, TEXT("farm"), Sub, P, C.L.FloorY, C.U(0, 360), R, Op, B.Id)) return true;
				}
				return false;
			};
			if (bBarn || C.R01() < 0.35) Around(TEXT("silo"), 3.0, 2.0, 4.5, 14);
			const int32 Nc = (int32)C.Rng.RandInt(2, 4), Np = (int32)C.Rng.RandInt(1, 3), Nb = (int32)C.Rng.RandInt(1, 3);
			for (int32 K = 0; K < Nc; ++K) Around(TEXT("farm_crate"), 0.7, 1.0, 7.0, 6);
			for (int32 K = 0; K < Np; ++K) Around(TEXT("pallet"), 0.8, 1.0, 7.0, 6);
			for (int32 K = 0; K < Nb; ++K) Around(TEXT("barrel_oil"), 0.4, 1.0, 7.0, 6);
			if (C.R01() < 0.6) Around(TEXT("tractor"), 2.6, 4.0, 10.0, 8);
		}
	}

	// ------------------------------------------------------------------ car parks
	/** P370: rows of parked vehicles along the lot's street side, the bays 2.8 m apart, a second row behind when it is deep
	 *  enough for a lane between them. Corner 0 to 1 is the street side (FCityPlacer::Open). */
	void ParkCars(FCtx& C, TArray<FMACityProp>& Out, const FMACityPlaza& Pz, int32 Cap)
	{
		if (Pz.Polygon.Num() != 4) return;
		const V2 A = Pz.Polygon[0], Front = Pz.Polygon[1] - A, Side = Pz.Polygon[3] - A;
		const double Len = Len2(Front), Deep = Len2(Side);
		if (Len < 6.0 || Deep < 6.5) return;
		const V2 D = Front / Len, In = Side / Deep;
		const double Full = C.U(0.30, 0.55);
		const int32 Rows = Deep >= 17.0 ? 2 : 1;
		for (int32 Row = 0; Row < Rows; ++Row)
		{
			const double Back = Row == 0 ? Deep - 3.4 : 3.4;
			for (double T = 2.0; T <= Len - 2.0 && Out.Num() < Cap; T += 2.8)
			{
				if (C.R01() > Full) continue;
				const double Pick = C.R01();
				const TCHAR* Sub = Pick < 0.62 ? TEXT("vehicle_sedan") : Pick < 0.84 ? TEXT("vehicle_pickup") : TEXT("vehicle_van");
				const V2 P = A + D * (T + C.U(-0.15, 0.15)) + In * (Back + C.U(-0.35, 0.35));
				FOpt O;
				O.Rb = 1.2;
				O.RoadMargin = 0.6;
				O.DoorD = 2.4;
				C.Try(Out, TEXT("plaza"), Sub, P, Pz.YM, YawOf(C.R01() < 0.5 ? In : In * -1.0) + C.U(-4.0, 4.0), 1.25, O, Pz.Id);
			}
		}
	}

	// ------------------------------------------------------------------ plazas and parks
	void GenPlaza(FCtx& C, TArray<FMACityProp>& Out, int32 Cap)
	{
		// park trees are obstacles for furniture
		for (const FMACityTree& T : C.L.Forest)
		{
			if (!T.Park.IsEmpty()) C.CircAdd(V2(T.AtM.X, T.AtM.Z), 1.3);
		}
		const double WRim[5] = {4.0, 2.5, 0.7, 3.0, 1.5};
		const TCHAR* NamesRim[5] = {TEXT("bench"), TEXT("trash_can"), TEXT("notice_board"), TEXT("bollard"), TEXT("planter")};
		const double RadRim[5] = {1.0, 0.4, 0.6, 0.3, 0.7};
		const double WIn[5] = {3.0, 2.0, 1.0, 0.0, 2.0};
		const TCHAR* NamesIn[6] = {TEXT("bench"), TEXT("trash_can"), TEXT("notice_board"), TEXT("bollard"), TEXT("planter"), TEXT("crate_stack")};
		const double RadIn[6] = {1.0, 0.4, 0.6, 0.3, 0.7, 0.8};
		for (const FMACityPlaza& Pz : C.L.Plazas)
		{
			if (Out.Num() >= Cap) break;
			if (Pz.Polygon.Num() < 3 || Pz.Kind == TEXT("military_pad")) continue;
			if (Pz.Kind == TEXT("car_park"))
			{
				ParkCars(C, Out, Pz, Cap);
				continue;
			}
			const bool bPark = Pz.Kind == TEXT("park") || Pz.Kind == TEXT("greensward");
			const double Sgn = SignedArea(Pz.Polygon) >= 0.0 ? 1.0 : -1.0;
			const int32 N = Pz.Polygon.Num();
			int32 Count = 0;
			for (int32 E = 0; E < N && Count < 60; ++E)
			{
				const V2 A = Pz.Polygon[E], B = Pz.Polygon[(E + 1) % N];
				const double Len = Len2(B - A);
				if (Len < 3.0) continue;
				const V2 D = (B - A) / Len;
				const V2 In = V2(-D.Y, D.X) * Sgn;
				double T = C.U(1.0, 3.0);
				while (T < Len - 1.0 && Count < 60)
				{
					T += C.U(4.5, 7.5);
					const TArray<double> Wt = {WRim[0], WRim[1], WRim[2], WRim[3], WRim[4]};
					const int32 Pi = C.Pick(Wt);
					const V2 P = A + D * FMath::Min(T, Len - 0.5) + In * 0.8;
					FOpt O;
					O.Rb = 0.5;
					O.RoadMargin = 0.8;
					O.DoorD = 2.0;
					if (InPoly(P, Pz.Polygon) && C.Try(Out, TEXT("plaza"), NamesRim[Pi], P, Pz.YM, Pi == 0 || Pi == 2 ? YawOf(In) : C.U(0, 360), RadRim[Pi], O, Pz.Id)) ++Count;
				}
			}
			// interior furnishing
			double X0, Z0, X1, Z1;
			BoxOf(Pz.Polygon, X0, Z0, X1, Z1);
			const double Area = std::fabs(SignedArea(Pz.Polygon));
			const int32 Want = FMath::Clamp((int32)(Area / (bPark ? 260.0 : 150.0)), 2, 36);
			int32 Placed = 0;
			for (int32 A = 0; A < Want * 6 && Placed < Want && Out.Num() < Cap; ++A)
			{
				const V2 P(C.U(X0, X1), C.U(Z0, Z1));
				if (!InPoly(P, Pz.Polygon) || PolyEdgeDist(P, Pz.Polygon) < 2.0) continue;
				TArray<double> Wt;
				for (int32 K = 0; K < 6; ++K) Wt.Add(K < 5 ? WIn[K] : (bPark ? 0.0 : 0.8));
				const int32 Pi = C.Pick(Wt);
				if (Pi < 0) continue;
				FOpt O;
				O.Rb = 0.6;
				O.RoadMargin = 0.8;
				O.DoorD = 2.0;
				if (C.Try(Out, TEXT("plaza"), NamesIn[Pi], P, Pz.YM, C.U(0, 360), RadIn[Pi] + 1.2, O, Pz.Id)) ++Placed;
			}
		}
	}

	// ------------------------------------------------------------------ industrial yards
	void GenIndustrial(FCtx& C, TArray<FMACityProp>& Out, int32 Cap)
	{
		const TArray<double> BaseW = Weights(kIndustrial);
		auto Spawn = [&](const V2& P, double Yaw, const FString& Owner, double Y, bool bMil, int32& Containers) -> bool
		{
			TArray<double> W = BaseW;
			if (Containers >= 3) W[0] = 0.0;
			if (bMil) { W[6] = 4.0; W[3] = 2.0; W[1] = 0.5; }
			const int32 Pi = C.Pick(W);
			if (Pi < 0) return false;
			const FSub& S = kIndustrial[Pi];
			FOpt O;
			O.Rb = FMath::Max(1.0, S.R * 0.7);
			O.RoadMargin = 1.2;
			O.bCurb = true;
			O.DoorD = 2.5;
			O.bLimit = false;
			const double Y2 = Pi == 0 ? Yaw + (C.R01() < 0.5 ? 90.0 : 0.0) : C.U(0, 360);
			if (C.Try(Out, TEXT("industrial"), S.Name, P, Y, Y2, S.R, O, Owner, 1.0))
			{
				if (Pi == 0) ++Containers;
				return true;
			}
			return false;
		};
		for (const FBld& Fb : C.Blds)
		{
			if (Out.Num() >= Cap) break;
			const FMACityBuilding& B = *Fb.B;
			if (B.WorldDistrict != TEXT("industrial") && B.WorldDistrict != TEXT("harbour")) continue;
			const int32 Want = 2 + (int32)C.Rng.RandInt(0, 4);
			const double R0 = 0.5 * FMath::Max(Fb.X1 - Fb.X0, Fb.Z1 - Fb.Z0);
			const V2 E0 = B.Footprint.Num() >= 2 ? Unit2(B.Footprint[1] - B.Footprint[0]) : V2(1.0, 0.0);
			int32 Placed = 0, Containers = 0;
			double LX0 = 0, LZ0 = 0, LX1 = 0, LZ1 = 0;
			const bool bLot = B.Lot.Num() >= 3;
			if (bLot) BoxOf(B.Lot, LX0, LZ0, LX1, LZ1);
			for (int32 A = 0; A < Want * 6 && Placed < Want; ++A)
			{
				V2 P;
				if (bLot)
				{
					P = V2(C.U(LX0, LX1), C.U(LZ0, LZ1));
					if (!InPoly(P, B.Lot)) continue;
				}
				else
				{
					const double Ang = C.U(0, 6.283), Rad = R0 + C.U(2.0, 11.0);
					P = Fb.C + V2(std::cos(Ang), std::sin(Ang)) * Rad;
				}
				if (Spawn(P, YawOf(E0), B.Id, C.L.PavementY, false, Containers)) ++Placed;
			}
		}
		for (const FMACityPlaza& Pz : C.L.Plazas)
		{
			if (Out.Num() >= Cap) break;
			if (Pz.Kind != TEXT("military_pad") || Pz.Polygon.Num() < 3) continue;
			double X0, Z0, X1, Z1;
			BoxOf(Pz.Polygon, X0, Z0, X1, Z1);
			const int32 Want = FMath::Clamp((int32)(std::fabs(SignedArea(Pz.Polygon)) / 120.0), 6, 60);
			int32 Placed = 0, Containers = 0;
			for (int32 A = 0; A < Want * 6 && Placed < Want; ++A)
			{
				const V2 P(C.U(X0, X1), C.U(Z0, Z1));
				if (!InPoly(P, Pz.Polygon) || PolyEdgeDist(P, Pz.Polygon) < 2.0) continue;
				if (Spawn(P, C.U(0, 360), Pz.Id, Pz.YM, true, Containers)) ++Placed;
			}
		}
	}

	// ------------------------------------------------------------------ forest fringe, clearings, farmsteads
	void GenForest(FCtx& C, TArray<FMACityProp>& Out, int32 Cap)
	{
		const double ForestY = -0.05;
		TArray<V2> Trees;
		for (const FMACityTree& T : C.L.Forest)
		{
			if (T.Park.IsEmpty()) Trees.Add(V2(T.AtM.X, T.AtM.Z));
		}
		FHash TH;
		TH.Cell = 10.0;
		for (int32 I = 0; I < Trees.Num(); ++I) TH.AddBox(Trees[I].X, Trees[I].Y, Trees[I].X, Trees[I].Y, I);
		TArray<int32> Counts;
		Counts.SetNumZeroed(Trees.Num());
		for (int32 I = 0; I < Trees.Num(); ++I)
		{
			int32 N = 0;
			TH.Query(Trees[I].X - 10, Trees[I].Y - 10, Trees[I].X + 10, Trees[I].Y + 10, [&](int32 J)
			{
				if (J != I && Len2(Trees[J] - Trees[I]) < 10.0) ++N;
			});
			Counts[I] = N;
		}
		TArray<int32> Sorted = Counts;
		Sorted.Sort();
		const int32 Q75 = Sorted.Num() ? Sorted[(Sorted.Num() * 3) / 4] : 0;
		for (const V2& T : Trees) C.CircAdd(T, 1.0);
		// farmstead clearings first (they matter most near the player's likely routes)
		for (const FBld& Fb : C.Blds)
		{
			if (Out.Num() >= Cap) break;
			if (!(Fb.B->bHasProvision && Fb.B->ProvisionRole == TEXT("farmstead"))) continue;
			const int32 Want = (int32)C.Rng.RandInt(6, 10);
			int32 Placed = 0;
			for (int32 A = 0; A < Want * 5 && Placed < Want; ++A)
			{
				const double Ang = C.U(0, 6.283), Rad = C.U(10.0, 32.0);
				const V2 P = Fb.C + V2(std::cos(Ang), std::sin(Ang)) * Rad;
				FOpt O;
				O.Rb = 2.0;
				O.RoadMargin = 1.2;
				O.bCurb = true;
				O.bLimit = true;
				if (C.Try(Out, TEXT("forest"), TEXT("tree_stump"), P, ForestY, C.U(0, 360), 0.6, O, Fb.B->Id, C.U(0.8, 1.25))) ++Placed;
			}
			// logs and boulders around the clearing, plus short wood-fence runs along its edge
			for (int32 A = 0; A < 16; ++A)
			{
				const double Ang = C.U(0, 6.283), Rad = C.U(12.0, 30.0);
				const V2 P = Fb.C + V2(std::cos(Ang), std::sin(Ang)) * Rad;
				FOpt O;
				O.Rb = 2.0;
				O.RoadMargin = 1.2;
				O.bCurb = true;
				O.bLimit = true;
				if (A < 6) C.Try(Out, TEXT("forest"), TEXT("fallen_log"), P, ForestY, C.U(0, 360), 2.2, O, Fb.B->Id, C.U(0.85, 1.2));
				else if (A < 11) C.Try(Out, TEXT("forest"), TEXT("boulder"), P, ForestY, C.U(0, 360), 1.5, O, Fb.B->Id, C.U(0.7, 1.6));
			}
			const int32 NFence = (int32)C.Rng.RandInt(3, 6);
			for (int32 K = 0; K < NFence; ++K)
			{
				const double Ang = C.U(0, 6.283), Rad = C.U(15.0, 24.0);
				const V2 Mid = Fb.C + V2(std::cos(Ang), std::sin(Ang)) * Rad;
				const V2 Tn = V2(-std::sin(Ang), std::cos(Ang));
				const V2 Pa = Mid - Tn * 3.0, Pb = Mid + Tn * 3.0;
				if (C.InWater(Mid) || C.BuildingBlocked(Mid, 3.0, true) || C.BuildingBlocked(Pa, 2.0, true) || C.BuildingBlocked(Pb, 2.0, true)) continue;
				if (C.RoadEdge(Mid, -1, 8.0) < 2.0 || C.RoadEdge(Pa, -1, 8.0) < 1.5 || C.RoadEdge(Pb, -1, 8.0) < 1.5) continue;
				if (Len2(Mid - C.Spawn) < 12.0 || !C.DoorKeepOutClear(Mid, 3.0) || !C.CircFree(Mid, 3.0)) continue;
				FMACityProp Fp;
				Fp.Category = TEXT("forest");
				Fp.Subtype = TEXT("wood_fence");
				Fp.AtM = FVector(Pa.X, ForestY, Pa.Y);
				Fp.EndM = FVector(Pb.X, ForestY, Pb.Y);
				Fp.YawDeg = YawOf(Tn);
				Fp.Zone = TEXT("forest");
				Fp.OwnerId = Fb.B->Id;
				Out.Add(MoveTemp(Fp));
			}
		}
		int32 NStump = 0, NLog = 0, NRock = 0;
		for (int32 I = 0; I < Trees.Num() && Out.Num() < Cap; ++I)
		{
			const bool bFringe = Q75 >= 8 && Counts[I] < Q75 / 2;
			const double Rs = C.R01(), Rl = C.R01(), Rb = C.R01();
			const double Ang = C.U(0, 6.283), Rad = C.U(1.6, 5.0);
			const V2 P = Trees[I] + V2(std::cos(Ang), std::sin(Ang)) * Rad;
			FOpt O;
			O.Rb = 1.5;
			O.RoadMargin = 1.0;
			O.bCurb = true;
			O.bLimit = true;
			if (NStump < 900 && Rs < (bFringe ? 0.12 : 0.012))
			{
				if (C.Try(Out, TEXT("forest"), TEXT("tree_stump"), P, ForestY, C.U(0, 360), 0.6, O, FString(), C.U(0.8, 1.25))) ++NStump;
			}
			else if (NLog < 450 && Rl < (bFringe ? 0.05 : 0.008))
			{
				if (C.Try(Out, TEXT("forest"), TEXT("fallen_log"), P, ForestY, C.U(0, 360), 2.2, O, FString(), C.U(0.85, 1.2))) ++NLog;
			}
			else if (NRock < 450 && Rb < (bFringe ? 0.05 : 0.012))
			{
				if (C.Try(Out, TEXT("forest"), TEXT("boulder"), P, ForestY, C.U(0, 360), 1.5, O, FString(), C.U(0.7, 1.6))) ++NRock;
			}
		}
	}
}

namespace MACityPropGen
{
	void Generate(FMACityLayout& Layout)
	{
		Layout.Props.Reset();
		FCtx C(Layout);
		C.Index();
		TArray<FNode> Nodes;
		BuildNodes(C, Nodes);

		TArray<FMACityProp> Alley, Sidewalk, Road, Farm, Plaza, Industrial, Forest;
		GenAlley(C, Alley, 5200);
		GenSidewalk(C, Sidewalk, 3800, Nodes);
		GenTrafficLights(C, Sidewalk, 4200, Nodes);
		GenRoad(C, Road, 1600, Nodes);
		GenFarm(C, Farm, 1800);
		GenPlaza(C, Plaza, 700);
		GenIndustrial(C, Industrial, 1400);
		GenForest(C, Forest, 3000);

		// priority order: urban heart first, forest last, hard cap MaxProps
		const TArray<FMACityProp>* Order[] = {&Alley, &Sidewalk, &Road, &Farm, &Plaza, &Industrial, &Forest};
		for (const TArray<FMACityProp>* Cat : Order)
		{
			for (const FMACityProp& P : *Cat)
			{
				if (Layout.Props.Num() >= MaxProps) break;
				Layout.Props.Add(P);
			}
		}
		UE_LOG(LogTemp, Log, TEXT("MACityPropGen seed %d: %d props (alley %d, sidewalk %d, road %d, farm %d, plaza %d, industrial %d, forest %d)"),
			Layout.Seed, Layout.Props.Num(), Alley.Num(), Sidewalk.Num(), Road.Num(), Farm.Num(), Plaza.Num(), Industrial.Num(), Forest.Num());
	}
}
