#include "City/Generate/MABarricadeGen.h"

#include "City/Generate/MACityGenInternal.h"
#include "City/Generate/MAPyRandom.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstdlib>
#include <string>
#include <limits>

// P290: tools/P242_City_WaveFour/buildings/barricades.py (build_barricades, dict/new-city path) transliterated to C++.
// The Python reference for generated cities is RollCity.make() -> build_barricades_for_city(result,
// existing=world_physics), so the context below is built from FMACityLayout exactly as that dict path
// builds it from city.json (roads/buildings sorted, rolled district labels, world_physics cover).
// Every random draw comes from FMAPyRandom in Python's order; floats are double throughout and
// Python 3.12's compensated sum() is replayed where barricades.py uses sum().

namespace
{
	using F2 = FVector2D; // ground plane: .X = city x (east), .Y = city z (south)

	const double Pi = 3.14159265358979323846;
	const double CoreCentreX = 0.0;
	const double CoreCentreY = -125.0;

	inline double R2(double V) { return MACityGenDetail::R2(V); }
	inline double R4(double V) { return MACityGenDetail::RoundDec(V, 4) + 0.0; }
	inline double ToDeg(double Rad) { return Rad * (180.0 / Pi); }
	inline double ToRad(double Deg) { return Deg * (Pi / 180.0); }

	// Python 3.12 sum() over floats: Neumaier compensated summation, bit-exact (verified against CPython).
	template <typename GetV>
	double PySumOf(int32 N, GetV Get)
	{
		double Sum = 0.0;
		double C = 0.0;
		for (int32 I = 0; I < N; ++I)
		{
			const double X = Get(I);
			const double T = Sum + X;
			if (std::abs(Sum) >= std::abs(X))
			{
				C += (Sum - T) + X;
			}
			else
			{
				C += (X - T) + Sum;
			}
			Sum = T;
		}
		return Sum + C;
	}

	// math.dist on 2-tuples == math.hypot(dx, dz) bit-for-bit in CPython (verified).
	inline double Dist2(const F2& A, const F2& B) { return std::hypot(B.X - A.X, B.Y - A.Y); }
	inline double Dot2(const F2& A, const F2& B) { return A.X * B.X + A.Y * B.Y; }
	F2 Unit2(const F2& V)
	{
		const double N = std::hypot(V.X, V.Y);
		return N > 1e-12 ? F2(V.X / N, V.Y / N) : F2(1.0, 0.0);
	}
	inline F2 Perp2(const F2& U) { return F2(-U.Y, U.X); }
	F2 Rotate2(const F2& U, double Degrees)
	{
		const double A = ToRad(Degrees);
		const double C = std::cos(A);
		const double S = std::sin(A);
		return F2(U.X * C - U.Y * S, U.X * S + U.Y * C);
	}
	double AngleDeg(const F2& D) { return R2(ToDeg(std::atan2(D.Y, D.X))); }

	struct FBoxB
	{
		double X0 = 0.0;
		double Z0 = 0.0;
		double X1 = 0.0;
		double Z1 = 0.0;
	};

	FBoxB BBoxOf(const TArray<F2>& Pts)
	{
		FBoxB B;
		if (Pts.Num() == 0)
		{
			return B;
		}
		B.X0 = B.X1 = Pts[0].X;
		B.Z0 = B.Z1 = Pts[0].Y;
		for (const F2& P : Pts)
		{
			B.X0 = std::min(B.X0, P.X);
			B.X1 = std::max(B.X1, P.X);
			B.Z0 = std::min(B.Z0, P.Y);
			B.Z1 = std::max(B.Z1, P.Y);
		}
		return B;
	}

	bool BBoxMeet(const FBoxB& A, const FBoxB& B, double Pad)
	{
		return A.X0 - Pad <= B.X1 && B.X0 - Pad <= A.X1 && A.Z0 - Pad <= B.Z1 && B.Z0 - Pad <= A.Z1;
	}

	bool Inside2(const F2& P, const TArray<F2>& Poly)
	{
		bool bHit = false;
		const int32 N = Poly.Num();
		for (int32 I = 0; I < N; ++I)
		{
			const F2& A = Poly[I];
			const F2& B = Poly[(I + 1) % N];
			if ((A.Y > P.Y) != (B.Y > P.Y) && P.X < A.X + (P.Y - A.Y) * (B.X - A.X) / (B.Y - A.Y))
			{
				bHit = !bHit;
			}
		}
		return bHit;
	}

	double PointSegment2(const F2& P, const F2& A, const F2& B)
	{
		const double Dx = B.X - A.X;
		const double Dz = B.Y - A.Y;
		const double Den = Dx * Dx + Dz * Dz;
		const double T = std::max(0.0, std::min(1.0, ((P.X - A.X) * Dx + (P.Y - A.Y) * Dz) / (Den != 0.0 ? Den : 1.0)));
		return std::hypot(P.X - A.X - T * Dx, P.Y - A.Y - T * Dz);
	}

	int32 SegSide(const F2& P, const F2& Q, const F2& R)
	{
		const double V = (Q.X - P.X) * (R.Y - P.Y) - (Q.Y - P.Y) * (R.X - P.X);
		return std::abs(V) < 1e-9 ? 0 : (V > 0.0 ? 1 : -1);
	}

	bool SegWithin(const F2& P, const F2& Q, const F2& R)
	{
		return std::min(P.X, Q.X) - 1e-9 <= R.X && R.X <= std::max(P.X, Q.X) + 1e-9
			&& std::min(P.Y, Q.Y) - 1e-9 <= R.Y && R.Y <= std::max(P.Y, Q.Y) + 1e-9;
	}

	bool SegmentsCross2(const F2& A, const F2& B, const F2& C, const F2& D)
	{
		const int32 S1 = SegSide(A, B, C);
		const int32 S2 = SegSide(A, B, D);
		const int32 S3 = SegSide(C, D, A);
		const int32 S4 = SegSide(C, D, B);
		if (S1 * S2 < 0 && S3 * S4 < 0)
		{
			return true;
		}
		return (S1 == 0 && SegWithin(A, B, C)) || (S2 == 0 && SegWithin(A, B, D))
			|| (S3 == 0 && SegWithin(C, D, A)) || (S4 == 0 && SegWithin(C, D, B));
	}

	double SegmentDistance2(const F2& A, const F2& B, const F2& C, const F2& D)
	{
		if (SegmentsCross2(A, B, C, D))
		{
			return 0.0;
		}
		return std::min(std::min(PointSegment2(A, C, D), PointSegment2(B, C, D)),
			std::min(PointSegment2(C, A, B), PointSegment2(D, A, B)));
	}

	bool PolysIntersect2(const TArray<F2>& PA, const TArray<F2>& PB)
	{
		if (PA.Num() == 0 || PB.Num() == 0)
		{
			return false;
		}
		const int32 NA = PA.Num();
		const int32 NB = PB.Num();
		for (int32 I = 0; I < NA; ++I)
		{
			for (int32 J = 0; J < NB; ++J)
			{
				if (SegmentsCross2(PA[I], PA[(I + 1) % NA], PB[J], PB[(J + 1) % NB]))
				{
					return true;
				}
			}
		}
		return Inside2(PA[0], PB) || Inside2(PB[0], PA);
	}

	double PolyDistance2(const TArray<F2>& PA, const TArray<F2>& PB)
	{
		if (PolysIntersect2(PA, PB))
		{
			return 0.0;
		}
		double Best = std::numeric_limits<double>::infinity();
		const int32 NA = PA.Num();
		const int32 NB = PB.Num();
		for (int32 I = 0; I < NA; ++I)
		{
			for (int32 J = 0; J < NB; ++J)
			{
				Best = std::min(Best, SegmentDistance2(PA[I], PA[(I + 1) % NA], PB[J], PB[(J + 1) % NB]));
			}
		}
		return Best;
	}

	double PointPolyDistance2(const F2& P, const TArray<F2>& Poly)
	{
		if (Inside2(P, Poly))
		{
			return 0.0;
		}
		double Best = std::numeric_limits<double>::infinity();
		const int32 N = Poly.Num();
		for (int32 I = 0; I < N; ++I)
		{
			Best = std::min(Best, PointSegment2(P, Poly[I], Poly[(I + 1) % N]));
		}
		return Best;
	}

	TArray<F2> RectPoly2(const F2& Centre, const F2& Direction, double Length, double Width)
	{
		const F2 U = Unit2(Direction);
		const F2 V = Perp2(U);
		const double HL = Length / 2.0;
		const double HW = Width / 2.0;
		const double Signs[4][2] = { {-1.0, -1.0}, {1.0, -1.0}, {1.0, 1.0}, {-1.0, 1.0} };
		TArray<F2> Out;
		Out.Reserve(4);
		for (const auto& S : Signs)
		{
			Out.Add(F2(Centre.X + U.X * HL * S[0] + V.X * HW * S[1],
				Centre.Y + U.Y * HL * S[0] + V.Y * HW * S[1]));
		}
		return Out;
	}

	bool SegIntersectionPoint(const F2& A, const F2& B, const F2& C, const F2& D, F2& Out)
	{
		const F2 R(B.X - A.X, B.Y - A.Y);
		const F2 S(D.X - C.X, D.Y - C.Y);
		const double Den = R.X * S.Y - R.Y * S.X;
		if (std::abs(Den) < 1e-12)
		{
			return false;
		}
		const F2 QP(C.X - A.X, C.Y - A.Y);
		const double T = (QP.X * S.Y - QP.Y * S.X) / Den;
		const double U = (QP.X * R.Y - QP.Y * R.X) / Den;
		if (-1e-9 <= T && T <= 1.0 + 1e-9 && -1e-9 <= U && U <= 1.0 + 1e-9)
		{
			const double Tc = std::max(0.0, std::min(1.0, T));
			Out = F2(A.X + R.X * Tc, A.Y + R.Y * Tc);
			return true;
		}
		return false;
	}

	// Python str(float) (shortest repr), needed for the district-centre tie-break key string.
	FString PyFloatRepr(double V)
	{
		if (V == 0.0)
		{
			return std::signbit(V) ? TEXT("-0.0") : TEXT("0.0");
		}
		const bool bNeg = V < 0.0;
		char Buf[64];
		const std::to_chars_result Res = std::to_chars(Buf, Buf + sizeof(Buf), std::abs(V), std::chars_format::scientific);
		if (Res.ec != std::errc())
		{
			return TEXT("0.0"); // unreachable for finite city coordinates
		}
		const std::string Sci(Buf, Res.ptr);
		// Parse shortest scientific digits: d[.ddd]e±XX (value = digits[0].digits[1:] * 10^Exp).
		FString Digits;
		int32 Exp = 0;
		for (size_t I = 0; I < Sci.size(); ++I)
		{
			const char Ch = Sci[I];
			if (Ch == 'e' || Ch == 'E')
			{
				Exp = std::atoi(Sci.c_str() + I + 1);
				break;
			}
			if (Ch >= '0' && Ch <= '9')
			{
				Digits.AppendChar((TCHAR)Ch);
			}
		}
		while (Digits.Len() > 1 && Digits[Digits.Len() - 1] == TEXT('0'))
		{
			Digits.RemoveAt(Digits.Len() - 1);
		}
		FString Out = bNeg ? TEXT("-") : TEXT("");
		if (Exp >= -4 && Exp < 16)
		{
			if (Exp >= Digits.Len() - 1)
			{
				Out += Digits;
				for (int32 Pad = Digits.Len() - 1; Pad < Exp; ++Pad)
				{
					Out.AppendChar(TEXT('0'));
				}
				Out += TEXT(".0");
			}
			else if (Exp >= 0)
			{
				Out += Digits.Left(Exp + 1);
				Out += TEXT(".");
				Out += Digits.Mid(Exp + 1);
			}
			else
			{
				Out += TEXT("0.");
				for (int32 Pad = 0; Pad < -Exp - 1; ++Pad)
				{
					Out.AppendChar(TEXT('0'));
				}
				Out += Digits;
			}
		}
		else
		{
			Out.AppendChar(Digits[0]);
			if (Digits.Len() > 1)
			{
				Out += TEXT(".");
				Out += Digits.Mid(1);
			}
			Out += TEXT("e");
			Out += Exp >= 0 ? TEXT("+") : TEXT("-");
			const int32 AbsExp = std::abs(Exp);
			if (AbsExp < 10)
			{
				Out += TEXT("0");
			}
			Out += FString::FromInt(AbsExp);
		}
		return Out;
	}

	// ------------------------------------------------------------------ barricades.py tables

	FString LegacyDistrictName(const FString& Value, bool& bHas)
	{
		bHas = false;
		FString Text = Value;
		Text.TrimStartAndEndInline();
		if (Text.IsEmpty())
		{
			return FString();
		}
		// WORLD_TO_LEGACY_DISTRICT (barricades.py)
		struct FDistrictMapEntry { const TCHAR* From; const TCHAR* To; };
		const FDistrictMapEntry Map[] = {
			{ TEXT("downtown"), TEXT("centre") }, { TEXT("old_town"), TEXT("old_town") },
			{ TEXT("residential"), TEXT("northway") }, { TEXT("suburbs"), TEXT("west_district") },
			{ TEXT("industrial"), TEXT("charforge") }, { TEXT("harbour"), TEXT("pear_harbour") },
			{ TEXT("commercial_strip"), TEXT("centre") }, { TEXT("civic"), TEXT("northway") },
			{ TEXT("park"), TEXT("the_star") },
		};
		for (const FDistrictMapEntry& P : Map)
		{
			if (Text == P.From)
			{
				bHas = true;
				return P.To;
			}
		}
		bHas = true;
		return Text;
	}

	bool IsWorldDistrictKey(const FString& Text)
	{
		return Text == TEXT("downtown") || Text == TEXT("old_town") || Text == TEXT("residential")
			|| Text == TEXT("suburbs") || Text == TEXT("industrial") || Text == TEXT("harbour")
			|| Text == TEXT("commercial_strip") || Text == TEXT("civic") || Text == TEXT("park");
	}

	double DistrictDensityOf(const FString& D, double Def)
	{
		if (D == TEXT("centre")) return 1.6;
		if (D == TEXT("the_star")) return 1.4;
		if (D == TEXT("military_outpost")) return 1.2;
		if (D == TEXT("old_town")) return 1.0;
		if (D == TEXT("charforge")) return 1.0;
		if (D == TEXT("pear_harbour")) return 0.9;
		if (D == TEXT("northway")) return 0.9;
		if (D == TEXT("glassfield")) return 0.9;
		if (D == TEXT("privlands")) return 0.45;
		if (D == TEXT("west_district")) return 0.35;
		if (D == TEXT("se_peninsula")) return 0.3;
		if (D == TEXT("farm_belt")) return 0.12;
		return Def;
	}

	double ZoneDensityOf(const FString& Z)
	{
		if (Z == TEXT("core")) return 1.5;
		if (Z == TEXT("mid")) return 1.0;
		return 0.45; // border
	}

	double TierDensityOf(int32 Tier)
	{
		switch (Tier)
		{
		case 1: return 1.4;
		case 2: return 1.2;
		case 3: return 1.0;
		case 4: return 0.55;
		default: return 0.08; // tier 5 (Python COUNTS keys are 1..5)
		}
	}

	// Vehicle models in sorted order (barricades.py VEHICLE_MODELS) with (width, length, height).
	const TArray<FString>& VehicleModels()
	{
		static const TArray<FString> Models = {
			TEXT("ambulance"), TEXT("bus"), TEXT("firetruck"), TEXT("military_truck"), TEXT("pickup"),
			TEXT("police"), TEXT("sedan"), TEXT("suv4x4"), TEXT("taxi"), TEXT("van")
		};
		return Models;
	}

	FVector VehicleSizeOf(const FString& Model)
	{
		if (Model == TEXT("ambulance")) return FVector(2.38, 6.05, 2.69);
		if (Model == TEXT("bus")) return FVector(3.07, 12.03, 3.09);
		if (Model == TEXT("firetruck")) return FVector(2.99, 8.72, 3.24);
		if (Model == TEXT("military_truck")) return FVector(2.75, 7.52, 3.02);
		if (Model == TEXT("pickup")) return FVector(2.52, 5.36, 1.80);
		if (Model == TEXT("police")) return FVector(2.45, 5.57, 1.55);
		if (Model == TEXT("sedan")) return FVector(2.45, 5.45, 1.40);
		if (Model == TEXT("suv4x4")) return FVector(2.26, 4.74, 1.85);
		if (Model == TEXT("taxi")) return FVector(2.45, 5.45, 1.52);
		return FVector(2.43, 5.15, 2.08); // van
	}

	double VehicleWeightOf(const FString& Model)
	{
		if (Model == TEXT("ambulance")) return 3.0;
		if (Model == TEXT("bus")) return 4.0;
		if (Model == TEXT("firetruck")) return 1.0;
		if (Model == TEXT("military_truck")) return 2.0;
		if (Model == TEXT("pickup")) return 14.0;
		if (Model == TEXT("police")) return 4.0;
		if (Model == TEXT("sedan")) return 18.0;
		if (Model == TEXT("suv4x4")) return 12.0;
		if (Model == TEXT("taxi")) return 8.0;
		return 12.0; // van
	}

	double CivicVehicleBoost(const FString& Role, const FString& Model)
	{
		if (Role == TEXT("police") && Model == TEXT("police")) return 8.0;
		if (Role == TEXT("hospital") && Model == TEXT("ambulance")) return 10.0;
		if (Role == TEXT("fire_station") && Model == TEXT("firetruck")) return 12.0;
		if (Role == TEXT("military") && Model == TEXT("military_truck")) return 14.0;
		if (Role == TEXT("school") && (Model == TEXT("bus") || Model == TEXT("van"))) return Model == TEXT("bus") ? 6.0 : 4.0;
		if (Role == TEXT("castle_townhall") && Model == TEXT("sedan")) return 2.0;
		return 1.0;
	}

	const TArray<FString>& VehicleStates()
	{
		static const TArray<FString> States = { TEXT("intact"), TEXT("crashed"), TEXT("burned") };
		return States;
	}

	void VehicleStateWeights(const FString& Profile, double Out[3])
	{
		if (Profile == TEXT("single")) { Out[0] = 35; Out[1] = 45; Out[2] = 20; }
		else if (Profile == TEXT("evacuation")) { Out[0] = 45; Out[1] = 35; Out[2] = 20; }
		else if (Profile == TEXT("crash")) { Out[0] = 15; Out[1] = 65; Out[2] = 20; }
		else if (Profile == TEXT("checkpoint")) { Out[0] = 25; Out[1] = 35; Out[2] = 40; }
		else if (Profile == TEXT("military")) { Out[0] = 30; Out[1] = 30; Out[2] = 40; }
		else { Out[0] = 20; Out[1] = 50; Out[2] = 30; } // civilian_bus
	}

	// FURNITURE_SIZE in sorted-key order (barricades.py rng.choice(sorted(FURNITURE_SIZE))).
	const TArray<FString>& FurnitureModels()
	{
		static const TArray<FString> Models = {
			TEXT("furniture_cabinet"), TEXT("furniture_mattress"), TEXT("furniture_shelf"),
			TEXT("furniture_sofa"), TEXT("furniture_table"), TEXT("furniture_wardrobe")
		};
		return Models;
	}

	FVector FurnitureSizeOf(const FString& Model)
	{
		if (Model == TEXT("furniture_sofa")) return FVector(0.95, 2.2, 0.9);
		if (Model == TEXT("furniture_table")) return FVector(0.9, 1.6, 0.75);
		if (Model == TEXT("furniture_wardrobe")) return FVector(0.6, 1.8, 2.0);
		if (Model == TEXT("furniture_shelf")) return FVector(0.4, 1.4, 1.8);
		if (Model == TEXT("furniture_mattress")) return FVector(1.4, 2.0, 0.25);
		return FVector(0.55, 1.2, 1.4); // furniture_cabinet
	}

	FVector CrateSizeOf(int32 Index)
	{
		if (Index == 1) return FVector(1.2, 1.2, 1.0);
		if (Index == 2) return FVector(0.7, 0.7, 0.7);
		return FVector(0.9, 0.9, 0.9);
	}

	// P031 cover sizes (width, length), default (2.0, 4.5).
	void CoverSizeOf(const FString& Model, double& OutW, double& OutL)
	{
		OutW = 2.0;
		OutL = 4.5;
		if (Model == TEXT("sedan_wreck")) { OutW = 1.94; OutL = 4.8; }
		else if (Model == TEXT("pickup_wreck")) { OutW = 2.174; OutL = 5.62; }
		else if (Model == TEXT("jersey_barrier")) { OutW = 0.61; OutL = 3.07; }
		else if (Model == TEXT("dumpster_closed")) { OutW = 1.98; OutL = 1.25; }
		else if (Model == TEXT("dumpster_open")) { OutW = 1.98; OutL = 1.562; }
		else if (Model == TEXT("shipping_container")) { OutW = 2.64; OutL = 6.26; }
		else if (Model == TEXT("sandbag_wall")) { OutW = 2.994; OutL = 0.689; }
	}

	// ------------------------------------------------------------------ context (barricades.py _Ctx)

	struct FRoadB
	{
		FString Id;
		FString Name;
		int32 Tier = 5;
		F2 A = F2::ZeroVector;
		F2 B = F2::ZeroVector;
		double RoadW = 5.0;
		double CurbW = 1.0;
		FString Kind;
		FString WorldDistrict;
		FString DistrictLabel; // legacy label, empty = None
		FString Uid;
		F2 U = F2(1.0, 0.0);
		F2 Perp = F2(0.0, 1.0);
		double Len = 0.0;
		double CorrHw = 0.0;
		bool bBridge = false;
		bool bFarmTrack = false;
	};

	struct FDoorB
	{
		F2 At = F2::ZeroVector; // (x, z)
		F2 Normal = F2(1.0, 0.0);
		bool bFront = false;
		double W = 1.2;
	};

	struct FBuildingB
	{
		FString Id;
		TArray<F2> Footprint;
		TArray<F2> Lot;
		TArray<FDoorB> Doors;
		FString Road;
		bool bHasProvision = false;
		FString ProvRole;
		FString ProvLabel;
		FString District;
		FString WorldDistrict;
		FString Zone;
		TArray<int32> FireEdges;
		F2 Centre = F2::ZeroVector;
		FBoxB Box;
	};

	struct FPlazaB
	{
		FString Id;
		FString Kind;
		TArray<F2> Polygon;
	};

	struct FTreeB
	{
		FString Species;
		F2 At = F2::ZeroVector; // (x, z)
	};

	struct FSubedgeB
	{
		int32 A = -1;
		int32 B = -1;
		FString Road;
		double T0 = 0.0;
		double T1 = 0.0;
	};

	struct FLegB
	{
		int32 Road = -1;
		double TNode = 0.0;
		int32 Sign = 1;
		double EndDist = 0.0;
	};

	struct FDistrictFeature
	{
		int32 Kind = 0;
		F2 A = F2::ZeroVector;
		F2 B = F2::ZeroVector;
		FString Label;
		FString Raw;
		bool bHasRaw = false;
		FString Ident;
	};

	struct FDistrictCentre
	{
		FString Label;
		FString Raw;
		bool bHasRaw = false;
		F2 Centre = F2::ZeroVector;
	};

	struct FFireSeg
	{
		F2 A = F2::ZeroVector;
		F2 B = F2::ZeroVector;
		FBoxB Box;
	};

	struct FProvisionB
	{
		FString Role;
		F2 Centre = F2::ZeroVector;
		FString Id;
	};

	struct FBarCtx
	{
		TArray<FRoadB> Roads; // sorted (id, a, b, name)
		TMap<FString, int32> RoadByUid;
		TMap<FString, int32> RoadByOrig;
		TArray<FBuildingB> Buildings; // sorted by id
		TArray<FPlazaB> Plazas;
		TArray<TArray<F2>> WaterPolys;
		TArray<TPair<F2, F2>> Walls;
		F2 GatePt = F2(297.5, -370.0);
		TArray<TPair<F2, double>> AvoidCircles; // lamp posts and exterior props barricades must not swallow
		TArray<TPair<FString, TArray<F2>>> FarmRegions;
		TArray<FString> FarmKeysSorted;
		TMap<FString, int32> FarmRegionByKey;
		F2 Spawn = F2::ZeroVector;
		double RoadY = 0.0;
		double PavementY = 0.12;
		int32 Seed = 0;
		bool bRolled = false;
		TArray<FDistrictFeature> DistrictFeatures;
		TArray<FDistrictCentre> DistrictCentres;
		bool bHasZoneCentre = false;
		F2 ZoneCentre = F2::ZeroVector;
		double ZoneRadius = 300.0;
		TArray<F2> MilitaryPad; // empty = none (Python None or [])
		TArray<TPair<TArray<F2>, FBoxB>> DoorZones;
		TArray<FFireSeg> FireSegs;
		TArray<FProvisionB> Provisions;
		TArray<int32> Defended; // indices into Buildings
		TArray<TArray<F2>> ExistingRects;
		TArray<FTreeB> Forest;
		TMap<int64, TArray<int32>> ForestGrid;
		TArray<F2> NodeCoords;
		TArray<FSubedgeB> Subedges;
		TArray<TArray<int32>> Adjacency;
		TArray<int32> JunctionNodes;
		TArray<TArray<int32>> Components;
		TMap<int32, TArray<FLegB>> Legs;
	};

	F2 RoadPointOf(const FRoadB& R, double T, double Lateral)
	{
		return F2(R.A.X + R.U.X * T + R.Perp.X * Lateral, R.A.Y + R.U.Y * T + R.Perp.Y * Lateral);
	}

	double YFor(const FBarCtx& Ctx, const FRoadB& R, double Lateral)
	{
		return std::abs(Lateral) > R.RoadW / 2.0 ? Ctx.PavementY : Ctx.RoadY;
	}

	FString LegacyCoordinateDistrict(const F2& P)
	{
		const double X = P.X;
		const double Z = P.Y;
		if (X < -250.0) return TEXT("west_district");
		if (X > 230.0 && Z > 20.0) return TEXT("se_peninsula");
		if (X > 280.0) return TEXT("privlands");
		if (Z < -260.0) return TEXT("the_star");
		if (X < -130.0) return Z < -150.0 ? TEXT("glassfield") : TEXT("old_town");
		if (X < -30.0) return TEXT("old_town");
		if (X <= 30.0) return TEXT("centre");
		if (Z > -40.0 && X < 180.0) return TEXT("pear_harbour");
		if (Z < -150.0) return TEXT("northway");
		return TEXT("charforge");
	}

	bool RolledDistrictEntry(const FBarCtx& Ctx, const F2& P, int32 RoadIdx, FString& OutLabel, FString& OutRaw, bool& bOutHasRaw)
	{
		bOutHasRaw = false;
		OutRaw.Reset();
		if (RoadIdx >= 0 && Ctx.Roads.IsValidIndex(RoadIdx) && !Ctx.Roads[RoadIdx].DistrictLabel.IsEmpty())
		{
			OutLabel = Ctx.Roads[RoadIdx].DistrictLabel;
			if (!Ctx.Roads[RoadIdx].WorldDistrict.IsEmpty())
			{
				OutRaw = Ctx.Roads[RoadIdx].WorldDistrict;
				bOutHasRaw = true;
			}
			return true;
		}
		bool bFound = false;
		double BestD = 0.0;
		int32 BestKind = 0;
		FString BestIdent;
		FString BestLabel;
		for (const FDistrictFeature& F : Ctx.DistrictFeatures)
		{
			const double D = F.Kind == 0 ? PointSegment2(P, F.A, F.B) : Dist2(P, F.A);
			const double Rd = R4(D);
			bool bLess = false;
			if (!bFound)
			{
				bLess = true;
			}
			else if (Rd != BestD) bLess = Rd < BestD;
			else if (F.Kind != BestKind) bLess = F.Kind < BestKind;
			else if (F.Ident != BestIdent) bLess = F.Ident < BestIdent;
			else bLess = F.Label < BestLabel;
			if (bLess)
			{
				bFound = true;
				BestD = Rd;
				BestKind = F.Kind;
				BestIdent = F.Ident;
				BestLabel = F.Label;
				OutLabel = F.Label;
				OutRaw = F.Raw;
				bOutHasRaw = F.bHasRaw;
			}
		}
		if (bFound)
		{
			return true;
		}
		BestD = 0.0;
		BestKind = 0;
		FString BestKey;
		for (const FDistrictCentre& C : Ctx.DistrictCentres)
		{
			const double D = Dist2(P, C.Centre);
			const double Rd = R4(D);
			const FString Key = FString::Printf(TEXT("%s:%s,%s"), *C.Label, *PyFloatRepr(R4(C.Centre.X)), *PyFloatRepr(R4(C.Centre.Y)));
			bool bLess = false;
			if (!bFound)
			{
				bLess = true;
			}
			else if (Rd != BestD) bLess = Rd < BestD;
			else if (2 != BestKind) bLess = 2 < BestKind;
			else bLess = Key < BestKey;
			if (bLess)
			{
				bFound = true;
				BestD = Rd;
				BestKind = 2;
				BestKey = Key;
				OutLabel = C.Label;
				OutRaw = C.Raw;
				bOutHasRaw = C.bHasRaw;
			}
		}
		return bFound;
	}

	FString DistrictOf(const FBarCtx& Ctx, const F2& P, int32 RoadIdx)
	{
		if (Ctx.MilitaryPad.Num() > 0 && Inside2(P, Ctx.MilitaryPad))
		{
			return TEXT("military_outpost");
		}
		for (const FString& Key : Ctx.FarmKeysSorted)
		{
			const int32* Found = Ctx.FarmRegionByKey.Find(Key);
			if (Found && Inside2(P, Ctx.FarmRegions[*Found].Value))
			{
				return TEXT("farm_belt");
			}
		}
		if (Ctx.bRolled)
		{
			FString Label;
			FString Raw;
			bool bHasRaw = false;
			if (RolledDistrictEntry(Ctx, P, RoadIdx, Label, Raw, bHasRaw) && !Label.IsEmpty())
			{
				return Label;
			}
		}
		return LegacyCoordinateDistrict(P);
	}

	FString ZoneFor(const FBarCtx& Ctx, const F2& P, int32 RoadIdx)
	{
		if (Ctx.bRolled && Ctx.bHasZoneCentre)
		{
			FString Label;
			FString Raw;
			bool bHasRaw = false;
			RolledDistrictEntry(Ctx, P, RoadIdx, Label, Raw, bHasRaw);
			const double Radius = Ctx.ZoneRadius;
			const double D = Dist2(P, Ctx.ZoneCentre);
			if ((bHasRaw && Raw == TEXT("downtown")) || D <= 0.25 * Radius)
			{
				return TEXT("core");
			}
			if (bHasRaw && (Raw == TEXT("civic") || Raw == TEXT("commercial_strip")) && D <= 0.50 * Radius)
			{
				return TEXT("core");
			}
			if ((bHasRaw && (Raw == TEXT("old_town") || Raw == TEXT("residential") || Raw == TEXT("industrial")
					|| Raw == TEXT("harbour") || Raw == TEXT("commercial_strip") || Raw == TEXT("civic") || Raw == TEXT("park")))
				|| D <= 0.72 * Radius)
			{
				return TEXT("mid");
			}
			return TEXT("border");
		}
		const double R = Dist2(P, F2(CoreCentreX, CoreCentreY));
		return R < 110.0 ? TEXT("core") : (R < 230.0 ? TEXT("mid") : TEXT("border"));
	}

	void BuildGraph(FBarCtx& Ctx)
	{
		TArray<F2>& Coords = Ctx.NodeCoords;
		auto AddNode = [&Coords](const F2& P) -> int32
		{
			const double Kx = R2(P.X);
			const double Kz = R2(P.Y);
			for (int32 I = 0; I < Coords.Num(); ++I)
			{
				if (Coords[I].X == Kx && Coords[I].Y == Kz)
				{
					return I;
				}
			}
			Coords.Add(F2(Kx, Kz));
			return Coords.Num() - 1;
		};
		for (const FRoadB& R : Ctx.Roads)
		{
			AddNode(R.A);
			AddNode(R.B);
		}
		for (int32 I = 0; I < Ctx.Roads.Num(); ++I)
		{
			for (int32 J = I + 1; J < Ctx.Roads.Num(); ++J)
			{
				const FRoadB& Ra = Ctx.Roads[I];
				const FRoadB& Rb = Ctx.Roads[J];
				TArray<F2> Pa = { Ra.A, Ra.B };
				TArray<F2> Pb = { Rb.A, Rb.B };
				if (!BBoxMeet(BBoxOf(Pa), BBoxOf(Pb), 0.05))
				{
					continue;
				}
				F2 Hit;
				if (SegIntersectionPoint(Ra.A, Ra.B, Rb.A, Rb.B, Hit))
				{
					AddNode(Hit);
				}
			}
		}
		TArray<FSubedgeB>& Sub = Ctx.Subedges;
		for (const FRoadB& R : Ctx.Roads)
		{
			TArray<TPair<double, int32>> On;
			for (int32 Idx = 0; Idx < Coords.Num(); ++Idx)
			{
				const F2& P = Coords[Idx];
				if (PointSegment2(P, R.A, R.B) < 0.02)
				{
					const double T = Dot2(F2(P.X - R.A.X, P.Y - R.A.Y), R.U);
					if (T >= -0.02 && T <= R.Len + 0.02)
					{
						On.Add(TPair<double, int32>(T, Idx));
					}
				}
			}
			On.Sort([](const TPair<double, int32>& A, const TPair<double, int32>& B)
			{
				if (A.Key != B.Key) return A.Key < B.Key;
				return A.Value < B.Value;
			});
			TArray<TPair<double, int32>> Seen;
			for (const TPair<double, int32>& E : On)
			{
				if (Seen.Num() > 0 && Seen.Last().Value == E.Value)
				{
					continue;
				}
				Seen.Add(E);
			}
			for (int32 K = 0; K + 1 < Seen.Num(); ++K)
			{
				if (Seen[K + 1].Key - Seen[K].Key > 0.4)
				{
					FSubedgeB E;
					E.A = Seen[K].Value;
					E.B = Seen[K + 1].Value;
					E.Road = R.Uid;
					E.T0 = Seen[K].Key;
					E.T1 = Seen[K + 1].Key;
					Sub.Add(E);
				}
			}
		}
		Ctx.Adjacency.SetNum(Coords.Num());
		for (int32 K = 0; K < Sub.Num(); ++K)
		{
			Ctx.Adjacency[Sub[K].A].Add(K);
			Ctx.Adjacency[Sub[K].B].Add(K);
		}
		for (int32 I = 0; I < Coords.Num(); ++I)
		{
			if (Ctx.Adjacency[I].Num() >= 3)
			{
				Ctx.JunctionNodes.Add(I);
			}
		}
		TArray<uint8> Visited;
		Visited.Init(0, Coords.Num());
		for (int32 Start = 0; Start < Coords.Num(); ++Start)
		{
			if (Visited[Start] != 0 || Ctx.Adjacency[Start].Num() == 0)
			{
				continue;
			}
			TArray<int32> Comp;
			TArray<int32> Stack;
			Stack.Add(Start);
			Visited[Start] = 1;
			while (Stack.Num() > 0)
			{
				const int32 N = Stack.Pop();
				Comp.Add(N);
				for (const int32 K : Ctx.Adjacency[N])
				{
					const FSubedgeB& E = Ctx.Subedges[K];
					const int32 M = E.A == N ? E.B : E.A;
					if (Visited[M] == 0)
					{
						Visited[M] = 1;
						Stack.Add(M);
					}
				}
			}
			Comp.Sort();
			Ctx.Components.Add(MoveTemp(Comp));
		}
		for (const int32 Node : Ctx.JunctionNodes)
		{
			const F2& P = Coords[Node];
			TArray<FLegB> Legs;
			for (const int32 K : Ctx.Adjacency[Node])
			{
				const FSubedgeB& E = Ctx.Subedges[K];
				const int32* RoadFound = Ctx.RoadByUid.Find(E.Road);
				if (!RoadFound)
				{
					continue;
				}
				const int32 RoadIdx = *RoadFound;
				const FRoadB& R = Ctx.Roads[RoadIdx];
				const int32 Other = E.A == Node ? E.B : E.A;
				const F2 Away = Unit2(F2(Coords[Other].X - P.X, Coords[Other].Y - P.Y));
				const int32 Sign = Dot2(Away, R.U) >= 0.0 ? 1 : -1;
				const double TNode = Dot2(F2(P.X - R.A.X, P.Y - R.A.Y), R.U);
				const double EndDist = Sign > 0 ? R.Len - TNode : TNode;
				int32 Existing = INDEX_NONE;
				for (int32 Li = 0; Li < Legs.Num(); ++Li)
				{
					if (Legs[Li].Road == RoadIdx && Legs[Li].Sign == Sign)
					{
						Existing = Li;
						break;
					}
				}
				if (Existing == INDEX_NONE)
				{
					FLegB Leg;
					Leg.Road = RoadIdx;
					Leg.TNode = TNode;
					Leg.Sign = Sign;
					Leg.EndDist = EndDist;
					Legs.Add(Leg);
				}
				else if (EndDist > Legs[Existing].EndDist)
				{
					Legs[Existing].TNode = TNode;
					Legs[Existing].EndDist = EndDist;
				}
			}
			Legs.Sort([&Ctx](const FLegB& A, const FLegB& B)
			{
				const FString& UA = Ctx.Roads[A.Road].Uid;
				const FString& UB = Ctx.Roads[B.Road].Uid;
				if (UA != UB) return UA < UB;
				return A.Sign < B.Sign;
			});
			Ctx.Legs.Add(Node, MoveTemp(Legs));
		}
	}

	bool GraphConnected(const FBarCtx& Ctx, const TArray<uint8>& Blocked)
	{
		TArray<uint8> Visited;
		for (const TArray<int32>& Comp : Ctx.Components)
		{
			const int32 Start = Comp[0];
			Visited.Init(0, Ctx.NodeCoords.Num());
			TArray<int32> Stack;
			Stack.Add(Start);
			Visited[Start] = 1;
			int32 Count = 0;
			while (Stack.Num() > 0)
			{
				const int32 N = Stack.Pop();
				++Count;
				for (const int32 K : Ctx.Adjacency[N])
				{
					if (Blocked.IsValidIndex(K) && Blocked[K] != 0)
					{
						continue;
					}
					const FSubedgeB& E = Ctx.Subedges[K];
					const int32 M = E.A == N ? E.B : E.A;
					if (Visited[M] == 0)
					{
						Visited[M] = 1;
						Stack.Add(M);
					}
				}
			}
			if (Count != Comp.Num())
			{
				return false;
			}
		}
		return true;
	}

	void BuildForestGrid(FBarCtx& Ctx)
	{
		for (int32 I = 0; I < Ctx.Forest.Num(); ++I)
		{
			const F2& At = Ctx.Forest[I].At;
			const int64 Key = ((int64)(uint32)(int32)std::floor(At.X / 25.0) << 32) ^ (uint32)(int32)std::floor(At.Y / 25.0);
			Ctx.ForestGrid.FindOrAdd(Key).Add(I);
		}
	}

	bool NearestTree(const FBarCtx& Ctx, const F2& P, double MaxR, double& OutD, int32& OutTreeIdx)
	{
		const double Cell = 25.0;
		const int32 Reach = (int32)std::ceil(MaxR / Cell);
		const int32 Ci = (int32)std::floor(P.X / Cell);
		const int32 Cj = (int32)std::floor(P.Y / Cell);
		bool bFound = false;
		double BestD = 0.0;
		for (int32 I = Ci - Reach; I <= Ci + Reach; ++I)
		{
			for (int32 J = Cj - Reach; J <= Cj + Reach; ++J)
			{
				const int64 Key = ((int64)(uint32)I << 32) ^ (uint32)J;
				const TArray<int32>* CellList = Ctx.ForestGrid.Find(Key);
				if (!CellList)
				{
					continue;
				}
				for (const int32 Ti : *CellList)
				{
					const FTreeB& T = Ctx.Forest[Ti];
					const double D = Dist2(P, T.At);
					if (D <= MaxR)
					{
						bool bLess = false;
						if (!bFound)
						{
							bLess = true;
						}
						else if (D != BestD) bLess = D < BestD;
						else if (T.Species != Ctx.Forest[OutTreeIdx].Species) bLess = T.Species < Ctx.Forest[OutTreeIdx].Species;
						else bLess = T.At.X != Ctx.Forest[OutTreeIdx].At.X ? T.At.X < Ctx.Forest[OutTreeIdx].At.X : T.At.Y < Ctx.Forest[OutTreeIdx].At.Y;
						if (bLess)
						{
							bFound = true;
							BestD = D;
							OutTreeIdx = Ti;
						}
					}
				}
			}
		}
		OutD = BestD;
		return bFound;
	}

	// id -> spec.style.fire_escape_edges from models/library/library.json (FMACityLayout has no spec.style).
	bool LoadFireEdges(const FString& Path, TMap<FString, TArray<int32>>& Out, FString& OutError)
	{
		FString Text;
		if (!FFileHelper::LoadFileToString(Text, *Path))
		{
			OutError = FString::Printf(TEXT("cannot read library %s"), *Path);
			return false;
		}
		TSharedPtr<FJsonObject> Root;
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
		if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
		{
			OutError = FString::Printf(TEXT("cannot parse library %s"), *Path);
			return false;
		}
		const TArray<TSharedPtr<FJsonValue>>* Entries = nullptr;
		if (!Root->TryGetArrayField(TEXT("entries"), Entries) || !Entries)
		{
			OutError = TEXT("library has no entries");
			return false;
		}
		for (const TSharedPtr<FJsonValue>& V : *Entries)
		{
			const TSharedPtr<FJsonObject> E = V.IsValid() ? V->AsObject() : nullptr;
			if (!E.IsValid())
			{
				continue;
			}
			FString Id;
			E->TryGetStringField(TEXT("id"), Id);
			TArray<int32> Edges;
			const TSharedPtr<FJsonObject>* Spec = nullptr;
			if (E->TryGetObjectField(TEXT("spec"), Spec) && Spec && Spec->IsValid())
			{
				const TSharedPtr<FJsonObject>* Style = nullptr;
				if ((*Spec)->TryGetObjectField(TEXT("style"), Style) && Style && Style->IsValid())
				{
					const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
					if ((*Style)->TryGetArrayField(TEXT("fire_escape_edges"), Arr) && Arr)
					{
						for (const TSharedPtr<FJsonValue>& EV : *Arr)
						{
							Edges.Add((int32)EV->AsNumber());
						}
					}
				}
			}
			Out.Add(Id, MoveTemp(Edges));
		}
		return true;
	}

	void AssignRoadUids(TArray<FRoadB>& Roads)
	{
		TMap<FString, int32> Counts;
		for (const FRoadB& R : Roads)
		{
			Counts.FindOrAdd(R.Id)++;
		}
		TMap<FString, int32> Seen;
		for (FRoadB& R : Roads)
		{
			if (Counts[R.Id] == 1)
			{
				R.Uid = R.Id;
			}
			else
			{
				const int32 K = Seen.FindOrAdd(R.Id)++;
				R.Uid = FString::Printf(TEXT("%s#%d"), *R.Id, K);
			}
		}
	}

	// barricades.py _build_context for a finished city dict, sourced from FMACityLayout.
	void BuildContext(const FMACityLayout& Layout, const TMap<FString, TArray<int32>>& FireEdgesByLibId, FBarCtx& Ctx)
	{
		Ctx = FBarCtx();
		Ctx.Seed = Layout.Seed;
		Ctx.Spawn = F2(Layout.Spawn.AtM.X, Layout.Spawn.AtM.Z);
		Ctx.RoadY = Layout.RoadY;
		Ctx.PavementY = Layout.PavementY;
		Ctx.GatePt = Layout.GateAtM;
		Ctx.AvoidCircles.Reset();
		for (const FMACityLamp& Lp : Layout.Lamps)
		{
			Ctx.AvoidCircles.Add(TPair<F2, double>(F2(Lp.AtM.X, Lp.AtM.Z), 1.5));
		}
		for (const FMACityProp& Pr : Layout.Props)
		{
			if (Pr.Subtype == TEXT("alley_wire")) { continue; }
			Ctx.AvoidCircles.Add(TPair<F2, double>(F2(Pr.AtM.X, Pr.AtM.Z), 1.2));
		}

		for (const FMACityPlaza& P : Layout.Plazas)
		{
			FPlazaB Pl;
			Pl.Id = P.Id;
			Pl.Kind = P.Kind;
			Pl.Polygon = P.Polygon;
			Ctx.Plazas.Add(MoveTemp(Pl));
		}
		for (const FMACityPlaza& P : Layout.Plazas)
		{
			if (P.Kind == TEXT("military_pad"))
			{
				Ctx.MilitaryPad = P.Polygon;
			}
		}

		// water polygons: largest, then polygons, then waters[] - deduped like _water_polygons.
		auto AddWater = [&Ctx](const TArray<F2>& Poly)
		{
			if (Poly.Num() < 3)
			{
				return;
			}
			for (const TArray<F2>& Existing : Ctx.WaterPolys)
			{
				if (Existing.Num() != Poly.Num())
				{
					continue;
				}
				bool bSame = true;
				for (int32 I = 0; I < Poly.Num(); ++I)
				{
					if (R4(Existing[I].X) != R4(Poly[I].X) || R4(Existing[I].Y) != R4(Poly[I].Y))
					{
						bSame = false;
						break;
					}
				}
				if (bSame)
				{
					return;
				}
			}
			Ctx.WaterPolys.Add(Poly);
		};
		AddWater(Layout.WaterPolygon);
		for (const TArray<F2>& Poly : Layout.WaterPolygons)
		{
			AddWater(Poly);
		}
		for (const FMACityWaterGroup& W : Layout.Waters)
		{
			for (const TArray<F2>& Poly : W.Polygons)
			{
				AddWater(Poly);
			}
		}

		for (const FMACityWall& W : Layout.MilitaryWalls)
		{
			Ctx.Walls.Add(TPair<F2, F2>(W.A, W.B));
		}
		for (const FMACityFarmRegion& R : Layout.FarmRegions)
		{
			const int32 Idx = Ctx.FarmRegions.Add(TPair<FString, TArray<F2>>(R.Id, R.Polygon));
			Ctx.FarmRegionByKey.Add(R.Id, Idx);
			Ctx.FarmKeysSorted.Add(R.Id);
		}
		Ctx.FarmKeysSorted.Sort();

		// roads: sorted (id, a, b, name), then _uid, then unit/perp/len/corridor.
		Ctx.Roads.Reserve(Layout.Roads.Num());
		for (const FMACityRoad& R : Layout.Roads)
		{
			FRoadB Rd;
			Rd.Id = R.Id;
			Rd.Name = R.Name;
			Rd.Tier = R.Tier;
			Rd.A = R.A;
			Rd.B = R.B;
			Rd.RoadW = R.RoadWidthM;
			Rd.CurbW = R.CurbWidthM;
			Rd.Kind = R.Kind;
			Rd.bBridge = R.bBridge;
			Rd.bFarmTrack = R.bFarmTrack;
			Rd.WorldDistrict = R.WorldDistrict;
			bool bHasLabel = false;
			FString Label = LegacyDistrictName(R.WorldDistrict, bHasLabel);
			// Python fallback is the road's "district" key, which generated roads never carry.
			Rd.DistrictLabel = bHasLabel ? Label : FString();
			Ctx.Roads.Add(MoveTemp(Rd));
		}
		Ctx.Roads.StableSort([](const FRoadB& A, const FRoadB& B)
		{
			if (A.Id != B.Id) return A.Id < B.Id;
			if (A.A.X != B.A.X) return A.A.X < B.A.X;
			if (A.A.Y != B.A.Y) return A.A.Y < B.A.Y;
			if (A.B.X != B.B.X) return A.B.X < B.B.X;
			if (A.B.Y != B.B.Y) return A.B.Y < B.B.Y;
			return A.Name < B.Name;
		});
		AssignRoadUids(Ctx.Roads);
		for (int32 I = 0; I < Ctx.Roads.Num(); ++I)
		{
			FRoadB& R = Ctx.Roads[I];
			R.U = Unit2(F2(R.B.X - R.A.X, R.B.Y - R.A.Y));
			R.Perp = Perp2(R.U);
			R.Len = Dist2(R.A, R.B);
			R.CorrHw = R.RoadW / 2.0 + R.CurbW;
			Ctx.RoadByUid.Add(R.Uid, I);
			if (!Ctx.RoadByOrig.Contains(R.Id))
			{
				Ctx.RoadByOrig.Add(R.Id, I);
			}
		}

		// buildings: sorted by id (Python ctx.buildings sort), centre = footprint mean.
		Ctx.Buildings.Reserve(Layout.Buildings.Num());
		for (const FMACityBuilding& B : Layout.Buildings)
		{
			FBuildingB Bd;
			Bd.Id = B.Id;
			Bd.Footprint = B.Footprint;
			Bd.Lot = B.Lot;
			for (const FMACityDoor& D : B.Doors)
			{
				FDoorB Door;
				Door.At = F2(D.AtM.X, D.AtM.Z);
				Door.Normal = Unit2(D.Normal);
				Door.bFront = D.bFront;
				Door.W = D.WidthM;
				Bd.Doors.Add(Door);
			}
			Bd.Road = B.RoadId;
			Bd.bHasProvision = B.bHasProvision;
			Bd.ProvRole = B.ProvisionRole;
			Bd.ProvLabel = B.ProvisionLabel;
			Bd.District = B.District;
			Bd.WorldDistrict = B.WorldDistrict;
			Bd.Zone = B.Zone;
			if (const TArray<int32>* Edges = FireEdgesByLibId.Find(B.MeshId()))
			{
				Bd.FireEdges = *Edges;
			}
			Ctx.Buildings.Add(MoveTemp(Bd));
		}
		Ctx.Buildings.StableSort([](const FBuildingB& A, const FBuildingB& B) { return A.Id < B.Id; });
		for (FBuildingB& B : Ctx.Buildings)
		{
			if (B.Footprint.Num() > 0)
			{
				const int32 N = B.Footprint.Num();
				B.Centre = F2(PySumOf(N, [&B](int32 I) { return B.Footprint[I].X; }) / (double)N,
					PySumOf(N, [&B](int32 I) { return B.Footprint[I].Y; }) / (double)N);
				B.Box = BBoxOf(B.Footprint);
			}
		}

		// rolled district labels (city_gen meta / generated_by / target_settlement, or any rolled label).
		bool bHasLabels = false;
		for (const FRoadB& R : Ctx.Roads)
		{
			bHasLabels |= !R.DistrictLabel.IsEmpty();
		}
		for (const FBuildingB& B : Ctx.Buildings)
		{
			bHasLabels |= !B.WorldDistrict.IsEmpty();
		}
		const bool bMeta = !Layout.GeneratedBy.IsEmpty() || !Layout.TargetSettlement.IsEmpty() || Layout.Settlements.Num() > 0;
		Ctx.bRolled = bMeta || bHasLabels;
		if (Ctx.bRolled)
		{
			for (const FRoadB& R : Ctx.Roads)
			{
				if (!R.DistrictLabel.IsEmpty())
				{
					FDistrictFeature F;
					F.Kind = 0;
					F.A = R.A;
					F.B = R.B;
					F.Label = R.DistrictLabel;
					F.bHasRaw = IsWorldDistrictKey(R.WorldDistrict);
					F.Raw = F.bHasRaw ? R.WorldDistrict : FString();
					F.Ident = R.Uid;
					Ctx.DistrictFeatures.Add(MoveTemp(F));
				}
			}
			for (const FBuildingB& B : Ctx.Buildings)
			{
				FString Label;
				FString Raw;
				bool bHasRaw = false;
				bool bHasLabel = false;
				if (!B.WorldDistrict.IsEmpty())
				{
					Label = LegacyDistrictName(B.WorldDistrict, bHasLabel);
					bHasRaw = IsWorldDistrictKey(B.WorldDistrict);
					Raw = bHasRaw ? B.WorldDistrict : FString();
				}
				else if (!B.District.IsEmpty())
				{
					Label = LegacyDistrictName(B.District, bHasLabel);
					bHasRaw = IsWorldDistrictKey(B.District);
					Raw = bHasRaw ? B.District : FString();
				}
				else
				{
					continue;
				}
				if (!bHasLabel || Label.IsEmpty())
				{
					continue;
				}
				FDistrictFeature F;
				F.Kind = 1;
				F.A = B.Centre;
				F.B = B.Centre;
				F.Label = Label;
				F.Raw = Raw;
				F.bHasRaw = bHasRaw;
				F.Ident = B.Id;
				Ctx.DistrictFeatures.Add(MoveTemp(F));
			}
			Ctx.DistrictFeatures.StableSort([](const FDistrictFeature& A, const FDistrictFeature& B)
			{
				if (A.Kind != B.Kind) return A.Kind < B.Kind;
				if (A.Ident != B.Ident) return A.Ident < B.Ident;
				return A.Label < B.Label;
			});
		}
		if (Ctx.bRolled && bMeta)
		{
			for (const FMACitySettlementMeta& S : Layout.Settlements)
			{
				for (const FMACityDistrictMeta& D : S.Districts)
				{
					bool bHasLabel = false;
					const FString Label = LegacyDistrictName(!D.LegacyId.IsEmpty() ? D.LegacyId : D.Type, bHasLabel);
					if (!bHasLabel || Label.IsEmpty())
					{
						continue;
					}
					FDistrictCentre C;
					C.Label = Label;
					C.bHasRaw = IsWorldDistrictKey(D.Type);
					C.Raw = C.bHasRaw ? D.Type : FString();
					C.Centre = D.Centre;
					Ctx.DistrictCentres.Add(MoveTemp(C));
				}
			}
			Ctx.DistrictCentres.StableSort([](const FDistrictCentre& A, const FDistrictCentre& B)
			{
				if (A.Label != B.Label) return A.Label < B.Label;
				const double Ax = R4(A.Centre.X);
				const double Bx = R4(B.Centre.X);
				if (Ax != Bx) return Ax < Bx;
				const double Az = R4(A.Centre.Y);
				const double Bz = R4(B.Centre.Y);
				if (Az != Bz) return Az < Bz;
				return (A.bHasRaw ? A.Raw : FString()) < (B.bHasRaw ? B.Raw : FString());
			});
		}
		if (Ctx.bRolled)
		{
			const FMACitySettlementMeta* Target = nullptr;
			for (const FMACitySettlementMeta& S : Layout.Settlements)
			{
				if (!Layout.TargetSettlement.IsEmpty() && S.Id == Layout.TargetSettlement)
				{
					Target = &S;
					break;
				}
			}
			if (!Target)
			{
				for (const FMACitySettlementMeta& S : Layout.Settlements)
				{
					if (S.bIsLargest)
					{
						Target = &S;
						break;
					}
				}
			}
			if (!Target && Layout.Settlements.Num() > 0)
			{
				Target = &Layout.Settlements[0];
			}
			if (Target)
			{
				Ctx.bHasZoneCentre = true;
				Ctx.ZoneCentre = Target->Centre;
				const double Radius = (Target->bHasRadius && Target->RadiusM != 0.0) ? Target->RadiusM : 300.0;
				Ctx.ZoneRadius = std::max(80.0, Radius);
			}
		}

		Ctx.Forest.Reserve(Layout.Forest.Num());
		for (const FMACityTree& T : Layout.Forest)
		{
			FTreeB Tree;
			Tree.Species = T.Species.IsEmpty() ? TEXT("oak_broad") : T.Species;
			Tree.At = F2(T.AtM.X, T.AtM.Z);
			Ctx.Forest.Add(MoveTemp(Tree));
		}
		Ctx.Forest.StableSort([](const FTreeB& A, const FTreeB& B)
		{
			if (A.At.X != B.At.X) return A.At.X < B.At.X;
			if (A.At.Y != B.At.Y) return A.At.Y < B.At.Y;
			return A.Species < B.Species;
		});

		// door aprons: 4.5 m in front of every front door.
		for (const FBuildingB& B : Ctx.Buildings)
		{
			for (const FDoorB& D : B.Doors)
			{
				if (!D.bFront)
				{
					continue;
				}
				const F2 N = D.Normal;
				const F2 T(-N.Y, N.X);
				const double Hw = D.W / 2.0 + 0.9;
				const F2& P = D.At;
				TArray<F2> Zone;
				Zone.Add(F2(P.X - N.X * 0.3 - T.X * Hw, P.Y - N.Y * 0.3 - T.Y * Hw));
				Zone.Add(F2(P.X - N.X * 0.3 + T.X * Hw, P.Y - N.Y * 0.3 + T.Y * Hw));
				Zone.Add(F2(P.X + N.X * 4.5 + T.X * Hw, P.Y + N.Y * 4.5 + T.Y * Hw));
				Zone.Add(F2(P.X + N.X * 4.5 - T.X * Hw, P.Y + N.Y * 4.5 - T.Y * Hw));
				Ctx.DoorZones.Add(TPair<TArray<F2>, FBoxB>(Zone, BBoxOf(Zone)));
			}
		}
		for (const FBuildingB& B : Ctx.Buildings)
		{
			const int32 N = B.Footprint.Num();
			if (N == 0)
			{
				continue;
			}
			for (const int32 Edge : B.FireEdges)
			{
				if (Edge >= 0 && Edge < N)
				{
					FFireSeg Seg;
					Seg.A = B.Footprint[Edge];
					Seg.B = B.Footprint[(Edge + 1) % N];
					TArray<F2> Pair = { Seg.A, Seg.B };
					Seg.Box = BBoxOf(Pair);
					Ctx.FireSegs.Add(Seg);
				}
			}
		}
		for (const FBuildingB& B : Ctx.Buildings)
		{
			if (B.bHasProvision)
			{
				FProvisionB P;
				P.Role = B.ProvRole;
				P.Centre = B.Centre;
				P.Id = B.Id;
				Ctx.Provisions.Add(MoveTemp(P));
			}
		}
		// Python sorts provisions by building id; ctx.Buildings is already in that order.
		for (int32 I = 0; I < Ctx.Buildings.Num(); ++I)
		{
			const FBuildingB& B = Ctx.Buildings[I];
			if (!B.bHasProvision)
			{
				continue;
			}
			const bool bDefendedRole = B.ProvRole == TEXT("police") || B.ProvRole == TEXT("hospital")
				|| B.ProvRole == TEXT("castle_townhall") || B.ProvRole == TEXT("military");
			if (bDefendedRole && !(B.ProvRole == TEXT("military") && B.ProvLabel != TEXT("MILITARY HQ")))
			{
				Ctx.Defended.Add(I);
			}
		}

		for (const FMACityCover& C : Layout.Cover)
		{
			double W = 2.0;
			double L = 4.5;
			CoverSizeOf(C.Model, W, L);
			Ctx.ExistingRects.Add(RectPoly2(F2(C.AtM.X, C.AtM.Z), C.Dir, L, W));
		}

		BuildGraph(Ctx);
		BuildForestGrid(Ctx);
	}

	// ------------------------------------------------------------------ items and placing

	struct FItemB
	{
		FString Kind;
		FString Model;
		FString State;
		FString Species;
		bool bHasState = false;
		bool bHasSpecies = false;
		FVector AtM = FVector::ZeroVector; // rounded (x, y, z)
		F2 Dir = F2(1.0, 0.0); // rounded4 long axis on the ground
		double YawDeg = 0.0;
		FVector SizeM = FVector::ZeroVector; // rounded (width, length, height)
		FString Road;
		FString RoadUid;
		F2 Centre = F2::ZeroVector; // unrounded (x, z)
		TArray<F2> Poly;
		FBoxB Box;
	};

	struct FClusterB
	{
		FString Kind;
		FString Story;
		int32 HeroRoad = -1;
		TArray<FItemB> Items;
		F2 Centre = F2::ZeroVector;
		double Gap = 0.0;
		bool bBlocksWalk = false;
	};

	struct FCand
	{
		int32 Road = -1;
		double T = 0.0;
		F2 At = F2::ZeroVector;
		FString District;
		FString Zone;
		FString CivicRole;
		bool bHasCivic = false;
		double JunctionDist = 0.0;
		double Weight = 0.0;
	};

	struct FTreeCand
	{
		int32 Road = -1;
		double T = 0.0;
		F2 At = F2::ZeroVector;
		FString Species;
		int32 RootSide = 1;
		double Weight = 0.0;
	};

	struct FJuncCand
	{
		int32 Node = -1;
		F2 At = F2::ZeroVector;
		double Weight = 0.0;
	};

	struct FBusCombo
	{
		double Dt = 0.0;
		double Lat = 0.0;
		double Ang = 0.0;
	};

	template <typename T, typename GetW>
	bool PickWeighted(FMAPyRandom& Rng, TArray<T>& Pool, GetW GetWeight, T& Out)
	{
		if (Pool.Num() == 0)
		{
			return false;
		}
		const double Total = PySumOf(Pool.Num(), [&Pool, &GetWeight](int32 I) { return GetWeight(Pool[I]); });
		if (!(Total > 0.0))
		{
			return false;
		}
		const double R = Rng.Random() * Total;
		double Acc = 0.0;
		for (int32 I = 0; I < Pool.Num(); ++I)
		{
			Acc += GetWeight(Pool[I]);
			if (R <= Acc)
			{
				Out = Pool[I];
				Pool.RemoveAt(I);
				return true;
			}
		}
		Out = Pool.Last();
		Pool.RemoveAt(Pool.Num() - 1);
		return true;
	}

	struct FBarBuilder
	{
		const FBarCtx& Ctx;
		TArray<FClusterB> Clusters;
		TArray<FItemB> Placed;
		TArray<uint8> Blocked;
		TArray<F2> Centres;

		explicit FBarBuilder(const FBarCtx& InCtx)
			: Ctx(InCtx)
		{
			Blocked.Init(0, Ctx.Subedges.Num());
		}

		FItemB MakeItem(const FString& Kind, const FString& Model, const F2& Centre, const F2& Direction,
			const FVector& Size, const FString& RoadId, double Y, const FString* State,
			const FString* Species, const FString& Uid) const
		{
			FItemB It;
			It.Kind = Kind;
			It.Model = Model;
			const double W = Size.X;
			const double Ln = Size.Y;
			const double H = Size.Z;
			const F2 D = Unit2(Direction);
			It.AtM = FVector(R2(Centre.X), R2(Y), R2(Centre.Y));
			It.Dir = F2(R4(D.X), R4(D.Y));
			It.YawDeg = AngleDeg(D);
			It.SizeM = FVector(R2(W), R2(Ln), R2(H));
			It.Road = RoadId;
			It.RoadUid = Uid;
			It.Centre = Centre;
			It.Poly = RectPoly2(Centre, D, Ln, W);
			It.Box = BBoxOf(It.Poly);
			if (State)
			{
				It.State = *State;
				It.bHasState = true;
			}
			if (Species)
			{
				It.Species = *Species;
				It.bHasSpecies = true;
			}
			return It;
		}

		FItemB VehicleItem(const FString& ModelBase, const FString& State, int32 RoadIdx, double T, double Lateral,
			const F2& Direction) const
		{
			const FRoadB& Road = Ctx.Roads[RoadIdx];
			const FVector Size = VehicleSizeOf(ModelBase);
			const F2 Centre = RoadPointOf(Road, T, Lateral);
			return MakeItem(TEXT("vehicle"), ModelBase + TEXT("_") + State, Centre, Direction, Size, Road.Id,
				YFor(Ctx, Road, Lateral), &State, nullptr, Road.Uid);
		}

		FItemB PieceItem(const FString& Kind, const FString& Model, int32 RoadIdx, double T, double Lateral,
			const F2& Direction, const FVector& Size) const
		{
			const FRoadB& Road = Ctx.Roads[RoadIdx];
			const F2 Centre = RoadPointOf(Road, T, Lateral);
			return MakeItem(Kind, Model, Centre, Direction, Size, Road.Id, YFor(Ctx, Road, Lateral), nullptr, nullptr, Road.Uid);
		}

		bool ItemValid(const FItemB& Item) const
		{
			const TArray<F2>& Poly = Item.Poly;
			const FBoxB& Bb = Item.Box;
			if (PointPolyDistance2(Ctx.Spawn, Poly) < 25.0)
			{
				return false;
			}
			if (const int32* RoadIdx = Ctx.RoadByUid.Find(Item.RoadUid))
			{
				const FRoadB& Rd = Ctx.Roads[*RoadIdx];
				if (Rd.bBridge || Rd.bFarmTrack)
				{
					return false;
				}
			}
			for (const TPair<F2, double>& Av : Ctx.AvoidCircles)
			{
				if (Av.Key.X < Bb.X0 - Av.Value || Av.Key.X > Bb.X1 + Av.Value || Av.Key.Y < Bb.Z0 - Av.Value || Av.Key.Y > Bb.Z1 + Av.Value)
				{
					continue;
				}
				if (PointPolyDistance2(Av.Key, Poly) < Av.Value)
				{
					return false;
				}
			}
			for (const TArray<F2>& Water : Ctx.WaterPolys)
			{
				if (BBoxMeet(Bb, BBoxOf(Water), 1.0) && PolyDistance2(Poly, Water) < 1.0)
				{
					return false;
				}
			}
			for (const FBuildingB& B : Ctx.Buildings)
			{
				if (B.Footprint.Num() == 0 || !BBoxMeet(Bb, B.Box, 0.6))
				{
					continue;
				}
				if (PolyDistance2(Poly, B.Footprint) < 0.6)
				{
					return false;
				}
			}
			for (const TPair<TArray<F2>, FBoxB>& Zone : Ctx.DoorZones)
			{
				if (BBoxMeet(Bb, Zone.Value, 0.25) && PolyDistance2(Poly, Zone.Key) < 0.25)
				{
					return false;
				}
			}
			const double Keep = 1.8;
			for (const FFireSeg& Seg : Ctx.FireSegs)
			{
				if (!BBoxMeet(Bb, Seg.Box, Keep))
				{
					continue;
				}
				double Best = std::numeric_limits<double>::infinity();
				const int32 N = Poly.Num();
				for (int32 I = 0; I < N; ++I)
				{
					Best = std::min(Best, SegmentDistance2(Seg.A, Seg.B, Poly[I], Poly[(I + 1) % N]));
				}
				if (Best < Keep)
				{
					return false;
				}
			}
			for (const TPair<F2, F2>& Wall : Ctx.Walls)
			{
				TArray<F2> Pair = { Wall.Key, Wall.Value };
				if (BBoxMeet(Bb, BBoxOf(Pair), 0.8))
				{
					double Best = std::numeric_limits<double>::infinity();
					const int32 N = Poly.Num();
					for (int32 I = 0; I < N; ++I)
					{
						Best = std::min(Best, SegmentDistance2(Wall.Key, Wall.Value, Poly[I], Poly[(I + 1) % N]));
					}
					if (Best < 0.8)
					{
						return false;
					}
				}
			}
			for (const FPlazaB& Pl : Ctx.Plazas)
			{
				if (Pl.Kind == TEXT("military_pad"))
				{
					continue;
				}
				if (Pl.Polygon.Num() > 0 && BBoxMeet(Bb, BBoxOf(Pl.Polygon), 0.0) && PolysIntersect2(Poly, Pl.Polygon))
				{
					return false;
				}
			}
			for (const TArray<F2>& Existing : Ctx.ExistingRects)
			{
				if (BBoxMeet(Bb, BBoxOf(Existing), 0.5) && PolyDistance2(Poly, Existing) < 0.5)
				{
					return false;
				}
			}
			return true;
		}

		void CrossSection(const TArray<FItemB>& Items, double& OutGap, TArray<uint8>& OutBlocked, bool& bOutAny) const
		{
			OutBlocked.Init(0, Ctx.Subedges.Num());
			bOutAny = false;
			TArray<int32> GroupRoads;
			for (const FItemB& It : Items)
			{
				int32 RoadIdx = -1;
				for (int32 I = 0; I < Ctx.Roads.Num(); ++I)
				{
					if (Ctx.Roads[I].Uid == It.RoadUid)
					{
						RoadIdx = I;
						break;
					}
				}
				if (RoadIdx >= 0 && !GroupRoads.Contains(RoadIdx))
				{
					GroupRoads.Add(RoadIdx);
				}
			}
			GroupRoads.Sort([this](int32 A, int32 B) { return Ctx.Roads[A].Uid < Ctx.Roads[B].Uid; });
			double GapMin = std::numeric_limits<double>::infinity();
			for (const int32 RoadIdx : GroupRoads)
			{
				const FRoadB& Road = Ctx.Roads[RoadIdx];
				struct FSpan { double T0 = 0.0; double T1 = 0.0; double L0 = 0.0; double L1 = 0.0; double Tc = 0.0; };
				TArray<FSpan> Spans;
				for (const FItemB& It : Items)
				{
					if (It.RoadUid != Road.Uid)
					{
						continue;
					}
					double MinT = std::numeric_limits<double>::infinity();
					double MaxT = -std::numeric_limits<double>::infinity();
					double MinL = std::numeric_limits<double>::infinity();
					double MaxL = -std::numeric_limits<double>::infinity();
					for (const F2& P : It.Poly)
					{
						const F2 Rel(P.X - Road.A.X, P.Y - Road.A.Y);
						MinT = std::min(MinT, Dot2(Rel, Road.U));
						MaxT = std::max(MaxT, Dot2(Rel, Road.U));
						MinL = std::min(MinL, Dot2(Rel, Road.Perp));
						MaxL = std::max(MaxL, Dot2(Rel, Road.Perp));
					}
					FSpan S;
					S.T0 = MinT;
					S.T1 = MaxT;
					S.L0 = MinL;
					S.L1 = MaxL;
					S.Tc = Dot2(F2(It.Centre.X - Road.A.X, It.Centre.Y - Road.A.Y), Road.U);
					Spans.Add(S);
				}
				double LoT = Spans[0].T0;
				double HiT = Spans[0].T1;
				for (const FSpan& S : Spans)
				{
					LoT = std::min(LoT, S.T0);
					HiT = std::max(HiT, S.T1);
				}
				const double Hw = Road.CorrHw;
				TArray<double> Stations;
				for (double T = LoT; T <= HiT; T += 0.5)
				{
					Stations.Add(RoundDec3(T));
				}
				Stations.Add(RoundDec3(HiT));
				for (const FSpan& S : Spans)
				{
					Stations.Add(RoundDec3(S.Tc));
					Stations.Add(RoundDec3((S.T0 + S.T1) / 2.0));
				}
				Stations.Sort();
				TArray<double> Unique;
				for (const double S : Stations)
				{
					if (Unique.Num() == 0 || Unique.Last() != S)
					{
						Unique.Add(S);
					}
				}
				double Gap = 2.0 * Hw;
				for (const double Station : Unique)
				{
					TArray<TPair<double, double>> Intervals;
					for (const FSpan& S : Spans)
					{
						if (S.T0 - 1e-9 <= Station && Station <= S.T1 + 1e-9)
						{
							const double Lo = std::max(S.L0, -Hw);
							const double Hi = std::min(S.L1, Hw);
							if (Hi > Lo)
							{
								Intervals.Add(TPair<double, double>(Lo, Hi));
							}
						}
					}
					Intervals.Sort([](const TPair<double, double>& A, const TPair<double, double>& B)
					{
						if (A.Key != B.Key) return A.Key < B.Key;
						return A.Value < B.Value;
					});
					double Best = 0.0;
					double Prev = -Hw;
					for (const TPair<double, double>& Iv : Intervals)
					{
						if (Iv.Key > Prev)
						{
							if (Prev == -Hw || Iv.Key <= Prev)
							{
								Best = Iv.Key > Prev ? std::max(Best, Iv.Key - Prev) : Best;
							}
							else
							{
								Best = std::max(Best, Iv.Key - Prev);
							}
						}
						Prev = std::max(Prev, Iv.Value);
					}
					Best = std::max(Best, Hw - Prev);
					Gap = std::min(Gap, Best);
				}
				GapMin = std::min(GapMin, Gap);
				if (Gap < 1.3)
				{
					for (int32 K = 0; K < Ctx.Subedges.Num(); ++K)
					{
						const FSubedgeB& E = Ctx.Subedges[K];
						if (E.Road == Road.Uid && E.T1 > LoT + 0.3 && E.T0 < HiT - 0.3)
						{
							OutBlocked[K] = 1;
							bOutAny = true;
						}
					}
				}
			}
			OutGap = GapMin == std::numeric_limits<double>::infinity() ? 0.0 : GapMin;
		}

		static double RoundDec3(double V) { return MACityGenDetail::RoundDec(V, 3); }

		bool Accept(const FString& Kind, const FString& Story, int32 HeroRoad, TArray<FItemB>&& Items)
		{
			if (Items.Num() == 0)
			{
				return false;
			}
			for (const FItemB& It : Items)
			{
				if (!ItemValid(It))
				{
					return false;
				}
			}
			for (int32 I = 0; I < Items.Num(); ++I)
			{
				for (int32 J = I + 1; J < Items.Num(); ++J)
				{
					if (Dist2(Items[I].Centre, Items[J].Centre) < 0.25)
					{
						return false;
					}
				}
			}
			for (const FItemB& It : Items)
			{
				for (const FItemB& Other : Placed)
				{
					if (BBoxMeet(It.Box, Other.Box, 0.0) && PolysIntersect2(It.Poly, Other.Poly))
					{
						return false;
					}
				}
			}
			const int32 N = Items.Num();
			const F2 Centre(PySumOf(N, [&Items](int32 I) { return Items[I].Centre.X; }) / (double)N,
				PySumOf(N, [&Items](int32 I) { return Items[I].Centre.Y; }) / (double)N);
			for (const F2& C : Centres)
			{
				if (Dist2(Centre, C) < 20.0)
				{
					return false;
				}
			}
			double Gap = 0.0;
			TArray<uint8> BlockedNew;
			bool bAnyBlocked = false;
			CrossSection(Items, Gap, BlockedNew, bAnyBlocked);
			TArray<uint8> Merged = Blocked;
			for (int32 I = 0; I < Merged.Num(); ++I)
			{
				if (BlockedNew.IsValidIndex(I) && BlockedNew[I] != 0)
				{
					Merged[I] = 1;
				}
			}
			if (bAnyBlocked && !GraphConnected(Ctx, Merged))
			{
				return false;
			}
			FClusterB Cluster;
			Cluster.Kind = Kind;
			Cluster.Story = Story;
			Cluster.HeroRoad = HeroRoad;
			Cluster.Centre = Centre;
			Cluster.Gap = Gap;
			Cluster.bBlocksWalk = bAnyBlocked;
			for (FItemB& It : Items)
			{
				Placed.Add(It);
			}
			Cluster.Items = MoveTemp(Items);
			Clusters.Add(MoveTemp(Cluster));
			Blocked = MoveTemp(Merged);
			Centres.Add(Centre);
			return true;
		}

		// ------------------------------------------------------------ piece builders

		TPair<FString, FString> PickVehicle(FMAPyRandom& Rng, const FString& Profile, const FString& CivicRole) const
		{
			TArray<double> Weights;
			Weights.Reserve(VehicleModels().Num());
			for (const FString& M : VehicleModels())
			{
				Weights.Add(VehicleWeightOf(M) * (CivicRole.IsEmpty() ? 1.0 : CivicVehicleBoost(CivicRole, M)));
			}
			const int32 ModelIdx = Rng.ChoicesWeighted(VehicleModels().Num(), Weights, 1)[0];
			double StateW[3];
			VehicleStateWeights(Profile, StateW);
			TArray<double> SW = { StateW[0], StateW[1], StateW[2] };
			const int32 StateIdx = Rng.ChoicesWeighted(3, SW, 1)[0];
			return TPair<FString, FString>(VehicleModels()[ModelIdx], VehicleStates()[StateIdx]);
		}

		void LineSpan(FMAPyRandom& Rng, int32 RoadIdx, double& Gap, int32& Side, double& Lo, double& Hi) const
		{
			Gap = Rng.Uniform(1.5, 2.4);
			Side = Rng.ChoiceIndex(2) == 0 ? -1 : 1;
			const double Hw = Ctx.Roads[RoadIdx].CorrHw;
			if (Side > 0)
			{
				Lo = -Hw;
				Hi = Hw - Gap;
			}
			else
			{
				Lo = -Hw + Gap;
				Hi = Hw;
			}
		}

		TArray<FItemB> JerseyRow(FMAPyRandom& Rng, int32 RoadIdx, double T, double Lo, double Hi, double Jitter = 0.3) const
		{
			const FRoadB& Road = Ctx.Roads[RoadIdx];
			const FVector Size(0.61, 3.07, 0.81);
			TArray<FItemB> Items;
			double Cursor = Lo;
			while (Cursor + Size.Y <= Hi + 0.01)
			{
				const double S = Cursor + Size.Y / 2.0;
				const double TItem = T + Rng.Uniform(-Jitter, Jitter);
				const F2 Dir = Rotate2(Road.Perp, Rng.Uniform(-3.0, 3.0));
				Items.Add(PieceItem(TEXT("jersey_block"), TEXT("jersey_barrier"), RoadIdx, TItem, S, Dir, Size));
				Cursor += Size.Y + 0.18;
			}
			return Items;
		}

		TArray<FItemB> SandbagRow(FMAPyRandom& Rng, int32 RoadIdx, double T, double Lo, double Hi) const
		{
			const FRoadB& Road = Ctx.Roads[RoadIdx];
			const FVector Size(0.69, 3.0, 1.1);
			TArray<double> RowCentres;
			if (Hi - Lo >= 6.5)
			{
				RowCentres.Add(Lo + 1.6);
				RowCentres.Add(Hi - 1.6);
			}
			else
			{
				RowCentres.Add((Lo + Hi) / 2.0);
			}
			TArray<FItemB> Items;
			for (const double S : RowCentres)
			{
				const F2 Dir = Rotate2(Road.Perp, Rng.Uniform(-4.0, 4.0));
				Items.Add(PieceItem(TEXT("sandbag_wall"), TEXT("sandbag_wall"), RoadIdx, T - 1.8, S, Dir, Size));
			}
			return Items;
		}

		TArray<FItemB> RazorFront(FMAPyRandom& Rng, int32 RoadIdx, double T, double Lo, double Hi) const
		{
			const FRoadB& Road = Ctx.Roads[RoadIdx];
			const FVector Size(0.9, 2.2, 0.9);
			TArray<FItemB> Items;
			double S = Lo + 1.4;
			while (S < Hi - 0.6)
			{
				const double TItem = T + Rng.Uniform(1.1, 1.7);
				const F2 Dir = Rotate2(Road.Perp, Rng.Uniform(-5.0, 5.0));
				Items.Add(PieceItem(TEXT("razor_wire"), TEXT("razor_wire"), RoadIdx, TItem, S, Dir, Size));
				S += 3.2;
			}
			return Items;
		}

		FItemB MilitaryTruck(FMAPyRandom& Rng, int32 RoadIdx, double T, double Lo, double Hi, int32 GapSide,
			const FString& Profile, const FString& Mode) const
		{
			const FRoadB& Road = Ctx.Roads[RoadIdx];
			double StateW[3];
			VehicleStateWeights(Profile, StateW);
			TArray<double> SW = { StateW[0], StateW[1], StateW[2] };
			const FString State = VehicleStates()[Rng.ChoicesWeighted(3, SW, 1)[0]];
			const FVector Size = VehicleSizeOf(TEXT("military_truck"));
			const double W = Size.X;
			const double Ln = Size.Y;
			double Lat = 0.0;
			F2 Direction;
			if (Mode == TEXT("across"))
			{
				Lat = GapSide > 0 ? Lo + Ln / 2.0 + 0.4 : Hi - Ln / 2.0 - 0.4;
				Direction = Rotate2(Road.Perp, Rng.Uniform(-8.0, 8.0));
			}
			else
			{
				Lat = -(double)GapSide * std::max(0.0, Road.CorrHw - W / 2.0 - 0.15);
				const F2 Base = Rng.Random() < 0.5 ? Road.U : F2(-Road.U.X, -Road.U.Y);
				Direction = Rotate2(Base, Rng.Uniform(-6.0, 6.0));
			}
			return VehicleItem(TEXT("military_truck"), State, RoadIdx, T, Lat, Direction);
		}

		TArray<FItemB> MilitaryLine(FMAPyRandom& Rng, int32 RoadIdx, double T, bool bWithTruck) const
		{
			double Gap = 0.0;
			int32 Side = 1;
			double Lo = 0.0;
			double Hi = 0.0;
			LineSpan(Rng, RoadIdx, Gap, Side, Lo, Hi);
			TArray<FItemB> Items = JerseyRow(Rng, RoadIdx, T, Lo, Hi);
			TArray<FItemB> SB = SandbagRow(Rng, RoadIdx, T, Lo, Hi);
			Items.Append(SB);
			TArray<FItemB> RZ = RazorFront(Rng, RoadIdx, T, Lo, Hi);
			Items.Append(RZ);
			if (bWithTruck && T > 12.0)
			{
				const bool bAcross = 2.0 * Ctx.Roads[RoadIdx].CorrHw >= 9.0;
				Items.Add(MilitaryTruck(Rng, RoadIdx, bAcross ? T - 5.0 : T - 7.5, Lo, Hi, Side,
					TEXT("military"), bAcross ? TEXT("across") : TEXT("along")));
			}
			return Items;
		}

		void Checkpoint(FMAPyRandom& Rng, int32 RoadIdx, double T, TArray<FItemB>& OutItems, FString& OutStory) const
		{
			const FRoadB& Road = Ctx.Roads[RoadIdx];
			double Gap = 0.0;
			int32 GapSide = 1;
			double Lo = 0.0;
			double Hi = 0.0;
			LineSpan(Rng, RoadIdx, Gap, GapSide, Lo, Hi);
			TArray<FItemB> Items = JerseyRow(Rng, RoadIdx, T, Lo, Hi);
			const double GateLen = Hi - Lo;
			const double GateCentre = (Lo + Hi) / 2.0;
			Items.Add(PieceItem(TEXT("checkpoint_gate"), TEXT("checkpoint_gate"), RoadIdx, T + 0.6, GateCentre,
				Road.Perp, FVector(0.35, GateLen, 1.0)));
			const double BoothLat = (double)GapSide * (Road.RoadW / 2.0 + 1.3);
			Items.Add(PieceItem(TEXT("checkpoint_booth"), TEXT("checkpoint_booth"), RoadIdx, T + 4.5, BoothLat,
				Road.U, FVector(2.4, 2.4, 2.6)));
			TArray<FItemB> SB = SandbagRow(Rng, RoadIdx, T, Lo, Hi);
			Items.Append(SB);
			TArray<FItemB> RZ = RazorFront(Rng, RoadIdx, T, Lo, Hi);
			Items.Append(RZ);
			const int32 NTrucks = (int32)Rng.RandInt(1, 2);
			const bool bWide = 2.0 * Road.CorrHw >= 9.0;
			for (int32 K = 0; K < NTrucks; ++K)
			{
				if (bWide)
				{
					Items.Add(MilitaryTruck(Rng, RoadIdx, K == 0 ? T - 5.0 : T + 8.5, Lo, Hi, GapSide,
						TEXT("checkpoint"), TEXT("across")));
				}
				else
				{
					Items.Add(MilitaryTruck(Rng, RoadIdx, K == 0 ? T - 7.5 : T + 8.0, Lo, Hi, GapSide,
						TEXT("checkpoint"), TEXT("along")));
				}
			}
			bool bOverrun = false;
			for (const FItemB& It : Items)
			{
				if (It.bHasState && (It.State == TEXT("crashed") || It.State == TEXT("burned")))
				{
					bOverrun = true;
				}
			}
			OutStory = bOverrun ? TEXT("checkpoint_overrun") : TEXT("checkpoint");
			OutItems = MoveTemp(Items);
		}

		TArray<FItemB> CivilianLine(FMAPyRandom& Rng, int32 RoadIdx, double T) const
		{
			const FRoadB& Road = Ctx.Roads[RoadIdx];
			double Gap = 0.0;
			int32 Side = 1;
			double Lo = 0.0;
			double Hi = 0.0;
			LineSpan(Rng, RoadIdx, Gap, Side, Lo, Hi);
			TArray<FItemB> Items;
			double Cursor = Lo;
			int32 Guard = 0;
			while (Cursor + 1.2 <= Hi && Guard < 14)
			{
				++Guard;
				TArray<double> W = { 55.0, 45.0 };
				const bool bCrate = Rng.ChoicesWeighted(2, W, 1)[0] == 1;
				FString Model;
				FVector Size;
				if (bCrate)
				{
					Model = TEXT("crate");
					Size = CrateSizeOf(Rng.ChoiceIndex(3));
				}
				else
				{
					Model = FurnitureModels()[Rng.ChoiceIndex(FurnitureModels().Num())];
					Size = FurnitureSizeOf(Model);
				}
				const double Ln = Size.Y;
				if (Cursor + Ln > Hi + 0.4)
				{
					break;
				}
				const double S = Cursor + Ln / 2.0;
				const FString Kind = bCrate ? TEXT("crate") : TEXT("furniture");
				const double TItem = T + Rng.Uniform(-0.6, 0.6);
				const F2 Dir = Rotate2(Road.Perp, Rng.Uniform(-20.0, 20.0));
				Items.Add(PieceItem(Kind, Model, RoadIdx, TItem, S, Dir, Size));
				Cursor += Ln + 0.25;
			}
			return Items;
		}

		TArray<FItemB> BusBarricade(FMAPyRandom& Rng, int32 RoadIdx, double T, double Lateral, double AngleDeg) const
		{
			const FRoadB& Road = Ctx.Roads[RoadIdx];
			double StateW[3];
			VehicleStateWeights(TEXT("civilian_bus"), StateW);
			TArray<double> SW = { StateW[0], StateW[1], StateW[2] };
			const FString State = VehicleStates()[Rng.ChoicesWeighted(3, SW, 1)[0]];
			TArray<FItemB> Items;
			Items.Add(VehicleItem(TEXT("bus"), State, RoadIdx, T, Lateral, Rotate2(Road.U, AngleDeg)));
			const double Offsets[2] = { -2.2, 2.6 };
			for (const double LatOff : Offsets)
			{
				const F2 Dir = Rotate2(Road.Perp, Rng.Uniform(-25.0, 25.0));
				Items.Add(PieceItem(TEXT("crate"), TEXT("crate"), RoadIdx, T - 3.4, Lateral + LatOff, Dir, CrateSizeOf(0)));
			}
			return Items;
		}

		TArray<FItemB> FallenTree(FMAPyRandom& Rng, const FTreeCand& Cand) const
		{
			const FRoadB& Road = Ctx.Roads[Cand.Road];
			const double T = Cand.T + Rng.Uniform(-4.0, 4.0);
			if (T < 8.0 || T > Road.Len - 8.0)
			{
				return TArray<FItemB>();
			}
			const int32 RootSide = Cand.RootSide;
			const double GapDesired = Rng.Uniform(1.8, 3.0);
			const double Dev = Rng.Uniform(-16.0, 16.0);
			const F2 Axis = Rotate2(F2((double)-RootSide * Road.Perp.X, (double)-RootSide * Road.Perp.Y), Dev);
			const double Span = 2.0 * Road.CorrHw + 2.0 - GapDesired;
			const double CosDev = std::max(0.5, std::abs(Dot2(Axis, Road.Perp)));
			const double Length = Span / CosDev;
			const double RootLat = (double)RootSide * (Road.CorrHw + 2.0);
			const double TipLat = RootLat - (double)RootSide * Span;
			const double CentreLat = (RootLat + TipLat) / 2.0;
			const F2 Centre = RoadPointOf(Road, T, CentreLat);
			const double Width = std::min(2.6, 1.6 + Length * 0.06);
			TArray<FItemB> Items;
			Items.Add(MakeItem(TEXT("fallen_tree"), TEXT("fallen_tree"), Centre, Axis,
				FVector(Width, Length, 0.8), Road.Id, Ctx.RoadY, nullptr, &Cand.Species, Road.Uid));
			return Items;
		}

		TArray<FItemB> SingleCar(FMAPyRandom& Rng, const FCand& Cand) const
		{
			const FRoadB& Road = Ctx.Roads[Cand.Road];
			const FString CivicRole = Cand.bHasCivic ? Cand.CivicRole : FString();
			const TPair<FString, FString> Pick = PickVehicle(Rng, TEXT("single"), CivicRole);
			const double W = VehicleSizeOf(Pick.Key).X;
			const int32 Side = Rng.ChoiceIndex(2) == 0 ? -1 : 1;
			const double Lat = (double)Side * std::max(0.0, Road.RoadW / 2.0 - W / 2.0 - Rng.Uniform(0.2, 1.0));
			const F2 Base = Rng.Random() < 0.5 ? Road.U : F2(-Road.U.X, -Road.U.Y);
			double Skew = 0.0;
			if (Rng.Random() < 0.82)
			{
				Skew = Rng.Uniform(-8.0, 8.0);
			}
			else
			{
				const double U = Rng.Uniform(18.0, 38.0);
				const int32 Ch = Rng.ChoiceIndex(2) == 0 ? -1 : 1;
				Skew = U * (double)Ch;
			}
			const double T = Cand.T + Rng.Uniform(-3.0, 3.0);
			TArray<FItemB> Items;
			Items.Add(VehicleItem(Pick.Key, Pick.Value, Cand.Road, T, Lat, Rotate2(Base, Skew)));
			return Items;
		}

		TArray<FItemB> CarJam(FMAPyRandom& Rng, const FCand& Cand) const
		{
			const FRoadB& Road = Ctx.Roads[Cand.Road];
			const int32 N = (int32)Rng.RandInt(3, 6);
			TArray<TPair<FString, FString>> Specs;
			for (int32 I = 0; I < N; ++I)
			{
				Specs.Add(PickVehicle(Rng, TEXT("evacuation"), FString()));
			}
			const int32 AlongSign = Rng.Random() < 0.5 ? 1 : -1;
			const int32 Side = Rng.ChoiceIndex(2) == 0 ? -1 : 1;
			TArray<double> Gaps;
			for (int32 I = 0; I < N - 1; ++I)
			{
				Gaps.Add(Rng.Uniform(0.6, 1.8));
			}
			const double Total = PySumOf(N, [&Specs](int32 I) { return VehicleSizeOf(Specs[I].Key).Y; })
				+ PySumOf(Gaps.Num(), [&Gaps](int32 I) { return Gaps[I]; });
			const double TCentre = Cand.T;
			if (TCentre - Total / 2.0 < 8.0 || TCentre + Total / 2.0 > Road.Len - 8.0)
			{
				return TArray<FItemB>();
			}
			TArray<FItemB> Items;
			double Cursor = -Total / 2.0;
			const int32 Skewed = (int32)Rng.RandRange(N);
			for (int32 I = 0; I < N; ++I)
			{
				const FString& Model = Specs[I].Key;
				const FString& State = Specs[I].Value;
				const FVector Size = VehicleSizeOf(Model);
				const double W = Size.X;
				const double Ln = Size.Y;
				const double Along = Cursor + Ln / 2.0;
				const double T = TCentre + (double)AlongSign * Along;
				const double LatIn = Rng.Uniform(0.15, 0.9);
				const double LatJitter = Rng.Uniform(-0.25, 0.25);
				const double Lat = (double)Side * std::max(0.0, Road.RoadW / 2.0 - W / 2.0 - LatIn) + LatJitter;
				const F2 Base((double)AlongSign * Road.U.X, (double)AlongSign * Road.U.Y);
				double Skew = 0.0;
				if (I != Skewed)
				{
					Skew = Rng.Uniform(-10.0, 10.0);
				}
				else
				{
					const double U = Rng.Uniform(14.0, 24.0);
					const int32 Ch = Rng.ChoiceIndex(2) == 0 ? -1 : 1;
					Skew = U * (double)Ch;
				}
				Items.Add(VehicleItem(Model, State, Cand.Road, T, Lat, Rotate2(Base, Skew)));
				Cursor += Ln + (I < Gaps.Num() ? Gaps[I] : 0.0);
			}
			return Items;
		}

		void PileUp(FMAPyRandom& Rng, int32 NodeIdx, TArray<FItemB>& OutItems, int32& OutHeroRoad) const
		{
			OutItems.Reset();
			OutHeroRoad = -1;
			TArray<FLegB> Legs;
			if (const TArray<FLegB>* All = Ctx.Legs.Find(NodeIdx))
			{
				for (const FLegB& Leg : *All)
				{
					if (Leg.EndDist >= 30.0)
					{
						Legs.Add(Leg);
					}
				}
			}
			if (Legs.Num() < 2)
			{
				return;
			}
			const int32 HeroIdx = Rng.ChoiceIndex(Legs.Num());
			const FLegB Hero = Legs[HeroIdx];
			const int32 N = (int32)Rng.RandInt(2, 5);
			TArray<TPair<FString, FString>> Specs;
			for (int32 I = 0; I < N; ++I)
			{
				Specs.Add(PickVehicle(Rng, TEXT("crash"), FString()));
			}
			TArray<FItemB> Items;
			double Away = Rng.Uniform(10.0, 15.0);
			for (int32 I = 0; I < N; ++I)
			{
				const FRoadB& Road = Ctx.Roads[Hero.Road];
				const double T = Hero.TNode + (double)Hero.Sign * Away;
				if (T < 5.0 || T > Road.Len - 5.0)
				{
					return;
				}
				const FString& Model = Specs[I].Key;
				const FString& State = Specs[I].Value;
				const FVector Size = VehicleSizeOf(Model);
				const double W = Size.X;
				const double Ln = Size.Y;
				const int32 LatSide = Rng.ChoiceIndex(2) == 0 ? -1 : 1;
				const double LatIn = Rng.Uniform(0.2, 1.2);
				const double Lat = (double)LatSide * std::max(0.0, Road.RoadW / 2.0 - W / 2.0 - LatIn);
				F2 AwayDir((double)Hero.Sign * Road.U.X, (double)Hero.Sign * Road.U.Y);
				if (Rng.Random() < 0.3)
				{
					AwayDir = F2(-AwayDir.X, -AwayDir.Y);
				}
				double Skew = 0.0;
				if (I == 0)
				{
					const double U = Rng.Uniform(25.0, 55.0);
					const int32 Ch = Rng.ChoiceIndex(2) == 0 ? -1 : 1;
					Skew = U * (double)Ch;
				}
				else
				{
					Skew = Rng.Uniform(-18.0, 18.0);
				}
				Items.Add(VehicleItem(Model, State, Hero.Road, T, Lat, Rotate2(AwayDir, Skew)));
				Away += Ln + Rng.Uniform(0.4, 1.6);
			}
			if (Rng.Random() < 0.45)
			{
				TArray<FLegB> Others;
				for (int32 I = 0; I < Legs.Num(); ++I)
				{
					if (I != HeroIdx)
					{
						Others.Add(Legs[I]);
					}
				}
				if (Others.Num() > 0)
				{
					const FLegB Other = Others[Rng.ChoiceIndex(Others.Num())];
					const TPair<FString, FString> Pick = PickVehicle(Rng, TEXT("crash"), FString());
					const FRoadB& Road = Ctx.Roads[Other.Road];
					const double T = Other.TNode + (double)Other.Sign * Rng.Uniform(9.0, 14.0);
					if (T >= 4.0 && T <= Road.Len - 4.0)
					{
						const FVector Size = VehicleSizeOf(Pick.Key);
						const double W = Size.X;
						const double Lat = (double)(Rng.ChoiceIndex(2) == 0 ? -1 : 1)
							* std::max(0.0, Road.RoadW / 2.0 - W / 2.0 - 0.3);
						const F2 AwayDir((double)Other.Sign * Road.U.X, (double)Other.Sign * Road.U.Y);
						Items.Add(VehicleItem(Pick.Key, Pick.Value, Other.Road, T, Lat,
							Rotate2(AwayDir, Rng.Uniform(-20.0, 20.0))));
					}
				}
			}
			OutItems = MoveTemp(Items);
			OutHeroRoad = Hero.Road;
		}

		template <typename KeepFn>
		TArray<FCand> CandidatePoints(double Step, double MinLen, KeepFn Keep) const
		{
			TArray<FCand> Out;
			TArray<F2> JunctionPts;
			for (const int32 Node : Ctx.JunctionNodes)
			{
				JunctionPts.Add(Ctx.NodeCoords[Node]);
			}
			for (int32 RoadIdx = 0; RoadIdx < Ctx.Roads.Num(); ++RoadIdx)
			{
				const FRoadB& Road = Ctx.Roads[RoadIdx];
				if (Road.Len < MinLen || !Keep(Road))
				{
					continue;
				}
				const double Margin = std::min(14.0, Road.Len * 0.2);
				for (double T = Margin; T <= Road.Len - Margin; T += Step)
				{
					const F2 P = RoadPointOf(Road, T, 0.0);
					if (Dist2(P, Ctx.Spawn) >= 33.0)
					{
						FCand Cand;
						Cand.Road = RoadIdx;
						Cand.T = T;
						Cand.At = P;
						double CivicD = std::numeric_limits<double>::infinity();
						FString CivicRole;
						for (const FProvisionB& Prov : Ctx.Provisions)
						{
							const double D = Dist2(P, Prov.Centre);
							if (D < CivicD)
							{
								CivicD = D;
								CivicRole = Prov.Role;
							}
						}
						if (CivicD > 70.0)
						{
							CivicRole.Reset();
						}
						Cand.bHasCivic = !CivicRole.IsEmpty();
						Cand.CivicRole = CivicRole;
						double JDist = std::numeric_limits<double>::infinity();
						for (const F2& Q : JunctionPts)
						{
							JDist = std::min(JDist, Dist2(P, Q));
						}
						Cand.JunctionDist = JDist;
						Cand.District = DistrictOf(Ctx, P, RoadIdx);
						Cand.Zone = ZoneFor(Ctx, P, RoadIdx);
						double Weight = DistrictDensityOf(Cand.District, 0.5) * ZoneDensityOf(Cand.Zone) * TierDensityOf(Road.Tier);
						if (Cand.bHasCivic)
						{
							Weight *= 1.8;
						}
						Cand.Weight = Weight;
						Out.Add(MoveTemp(Cand));
					}
				}
			}
			return Out;
		}

		bool DoorStation(int32 BuildingIdx, int32& OutRoadIdx, double& OutT) const
		{
			const FBuildingB& B = Ctx.Buildings[BuildingIdx];
			const int32* Found = Ctx.RoadByOrig.Find(B.Road);
			if (!Found)
			{
				OutRoadIdx = -1;
				OutT = 0.0;
				return false;
			}
			OutRoadIdx = *Found;
			F2 P = B.Centre;
			for (const FDoorB& D : B.Doors)
			{
				if (D.bFront)
				{
					P = D.At;
					break;
				}
			}
			const FRoadB& Road = Ctx.Roads[OutRoadIdx];
			OutT = Dot2(F2(P.X - Road.A.X, P.Y - Road.A.Y), Road.U);
			return true;
		}

		FString AnchoredCheckpoint(FMAPyRandom& Rng, int32 RoadIdx, const TArray<double>& Stations)
		{
			for (int32 Round = 0; Round < 2; ++Round)
			{
				for (const double T : Stations)
				{
					TArray<FItemB> Items;
					FString Story;
					Checkpoint(Rng, RoadIdx, T, Items, Story);
					if (Accept(TEXT("military_checkpoint"), Story, RoadIdx, MoveTemp(Items)))
					{
						return TEXT("checkpoint");
					}
				}
			}
			for (const double T : Stations)
			{
				TArray<FItemB> Items = MilitaryLine(Rng, RoadIdx, T, true);
				bool bOverrun = false;
				for (const FItemB& It : Items)
				{
					if (It.bHasState && (It.State == TEXT("crashed") || It.State == TEXT("burned")))
					{
						bOverrun = true;
					}
				}
				if (Accept(TEXT("military_barricade"), bOverrun ? FString(TEXT("checkpoint_overrun")) : FString(TEXT("roadblock")),
					RoadIdx, MoveTemp(Items)))
				{
					return TEXT("fallback");
				}
			}
			return FString();
		}
	};

// ------------------------------------------------------------------ waves (build_barricades body)

	struct FTargets
	{
		int32 FallenTree = 0;
		int32 SingleCar = 0;
		int32 PileUp = 0;
		int32 CarJam = 0;
		int32 MainMilitary = 0;
		int32 OutpostMilitary = 0;
		int32 Civilian = 0;
		int32 Bus = 0;
	};

	FString StoryForLine(const TArray<FItemB>& Items, const FString& Overrun, const FString& Plain)
	{
		for (const FItemB& It : Items)
		{
			if (It.bHasState && (It.State == TEXT("crashed") || It.State == TEXT("burned")))
			{
				return Overrun;
			}
		}
		return Plain;
	}

	void RunWaves(FBarBuilder& Builder, const FBarCtx& Ctx, const FTargets& Targets)
	{
		const int32 Seed = Ctx.Seed;
		auto Stream = [Seed](const TCHAR* Kind) { return FString::Printf(TEXT("barricades:%d:%s"), Seed, Kind); };

		// anchored checkpoints: the outpost gate road, the hospital and the police stations
		{
			FMAPyRandom RngCheckpoint(Stream(TEXT("checkpoint")));
			auto RoadNamed = [&Ctx](const FString& Name) -> int32
			{
				for (int32 I = 0; I < Ctx.Roads.Num(); ++I)
				{
					if (Ctx.Roads[I].Name == Name)
					{
						return I;
					}
				}
				return -1;
			};
			const int32 AccessIdx = RoadNamed(TEXT("Military Access"));
			if (AccessIdx >= 0)
			{
				const double Len = Ctx.Roads[AccessIdx].Len;
				const double RawStations[] = { Len - 12.0, Len - 20.0, Len - 28.0, Len - 36.0, Len - 8.0, 16.0, 22.0 };
				TArray<double> Stations;
				for (const double T : RawStations)
				{
					if (T >= 14.0)
					{
						Stations.Add(T);
					}
				}
				Builder.AnchoredCheckpoint(RngCheckpoint, AccessIdx, Stations);
			}
			for (int32 Bi = 0; Bi < Ctx.Buildings.Num(); ++Bi)
			{
				const FBuildingB& B = Ctx.Buildings[Bi];
				if (!B.bHasProvision || (B.ProvRole != TEXT("hospital") && B.ProvRole != TEXT("police")))
				{
					continue;
				}
				int32 RoadIdx = -1;
				double T0 = 0.0;
				if (!Builder.DoorStation(Bi, RoadIdx, T0))
				{
					continue;
				}
				const double Len = Ctx.Roads[RoadIdx].Len;
				TArray<int32> Dts = { 12, -12, 16, -16, 20, -20, 24, -24, 28, -28, 32, -32, 36, -36, 42, -42, 48, -48 };
				RngCheckpoint.Shuffle(Dts);
				TArray<double> Stations;
				for (const int32 Dt : Dts)
				{
					Stations.Add(std::max(16.0, std::min(Len - 16.0, T0 + (double)Dt)));
				}
				Builder.AnchoredCheckpoint(RngCheckpoint, RoadIdx, Stations);
			}
		}

		// military lines on main roads and around the outpost gate
		{
			FMAPyRandom RngMilitary(Stream(TEXT("military")));
			auto MilitaryWave = [&Builder, &Ctx, &RngMilitary](int32 Target, auto&& Keep, auto&& PointOk, TArray<FString> UsedNames)
			{
				TArray<FCand> Pool = Builder.CandidatePoints(18.0, 45.0, Keep);
				TArray<FCand> Filtered;
				for (FCand& C : Pool)
				{
					if (C.JunctionDist >= 11.0 && PointOk(C))
					{
						Filtered.Add(MoveTemp(C));
					}
				}
				Pool = MoveTemp(Filtered);
				int32 Got = 0;
				int32 Tries = 0;
				while (Got < Target && Pool.Num() > 0 && Tries < Target * 8 + 8)
				{
					++Tries;
					FCand Cand;
					if (!PickWeighted(RngMilitary, Pool, [](const FCand& C) { return C.Weight; }, Cand))
					{
						continue;
					}
					const FString& RoadName = Ctx.Roads[Cand.Road].Name;
					if (UsedNames.Contains(RoadName))
					{
						continue;
					}
					const double T = Cand.T + RngMilitary.Uniform(-4.0, 4.0);
					TArray<FItemB> Items = Builder.MilitaryLine(RngMilitary, Cand.Road, T, true);
					const FString Story = StoryForLine(Items, TEXT("checkpoint_overrun"), TEXT("roadblock"));
					if (Builder.Accept(TEXT("military_barricade"), Story, Cand.Road, MoveTemp(Items)))
					{
						UsedNames.Add(RoadName);
						++Got;
					}
				}
			};
			auto MainKeep = [](const FRoadB& R)
			{
				return (R.Tier == 1 || R.Tier == 2) && R.Kind == TEXT("asphalt") && !R.Name.StartsWith(TEXT("Pier Spur"));
			};
			auto MainPointOk = [](const FCand& C)
			{
				const double D = Dist2(C.At, F2(CoreCentreX, CoreCentreY));
				return D >= 80.0 && D <= 320.0;
			};
			MilitaryWave(Targets.MainMilitary, MainKeep, MainPointOk, TArray<FString>());
			auto OutpostKeep = [](const FRoadB& R)
			{
				return R.Tier <= 3 && R.Name != TEXT("Military Access") && R.Name != TEXT("Military Parade")
					&& !R.Name.StartsWith(TEXT("Pier Spur"));
			};
			auto OutpostPointOk = [&Ctx](const FCand& C)
			{
				const double D = Dist2(C.At, Ctx.GatePt);
				return D >= 30.0 && D <= 140.0;
			};
			if (Ctx.MilitaryPad.Num() >= 3 && !Ctx.GatePt.IsNearlyZero())
			{
				MilitaryWave(Targets.OutpostMilitary, OutpostKeep, OutpostPointOk, TArray<FString>());
			}
		}

		// buses across the street by defended buildings (furniture lines top up)
		{
			FMAPyRandom RngBus(Stream(TEXT("bus")));
			if (Ctx.Defended.Num() > 0)
			{
				const int32 Want = std::min(Ctx.Defended.Num(), Targets.Bus);
				TArray<int32> Eligible;
				for (const int32 Bi : Ctx.Defended)
				{
					int32 Tier = 5;
					if (const int32* Found = Ctx.RoadByOrig.Find(Ctx.Buildings[Bi].Road))
					{
						Tier = Ctx.Roads[*Found].Tier;
					}
					if (Tier <= 2)
					{
						Eligible.Add(Bi);
					}
				}
				RngBus.Shuffle(Eligible);
				int32 Got = 0;
				for (const int32 Bi : Eligible)
				{
					if (Got >= Want)
					{
						break;
					}
					int32 RoadIdx = -1;
					double T0 = 0.0;
					if (!Builder.DoorStation(Bi, RoadIdx, T0))
					{
						continue;
					}
					const double Len = Ctx.Roads[RoadIdx].Len;
					TArray<FBusCombo> Combos;
					const double Dts[] = { 14.0, -14.0, 20.0, -20.0, 26.0, -26.0, 34.0, -34.0, 44.0, -44.0, 54.0, -54.0 };
					const double Lats[] = { 0.8, -0.8, 0.0 };
					const double Angs[] = { 90.0, 75.0, -75.0 };
					for (const double Dt : Dts)
					{
						for (const double Lat : Lats)
						{
							for (const double Ang : Angs)
							{
								FBusCombo Combo;
								Combo.Dt = Dt;
								Combo.Lat = Lat;
								Combo.Ang = Ang;
								Combos.Add(Combo);
							}
						}
					}
					RngBus.Shuffle(Combos);
					for (const FBusCombo& Combo : Combos)
					{
						const double T = std::max(14.0, std::min(Len - 14.0, T0 + Combo.Dt));
						TArray<FItemB> Items = Builder.BusBarricade(RngBus, RoadIdx, T, Combo.Lat, Combo.Ang);
						if (Builder.Accept(TEXT("civilian_barricade"), TEXT("defended_barricade"), RoadIdx, MoveTemp(Items)))
						{
							++Got;
							break;
						}
					}
				}
				if (Got < Want)
				{
					const TArray<int32> Rest = RngBus.SampleRange(Ctx.Defended.Num(), Ctx.Defended.Num());
					for (const int32 Si : Rest)
					{
						if (Got >= Want)
						{
							break;
						}
						const int32 Bi = Ctx.Defended[Si];
						int32 RoadIdx = -1;
						double T0 = 0.0;
						if (!Builder.DoorStation(Bi, RoadIdx, T0))
						{
							continue;
						}
						const double Len = Ctx.Roads[RoadIdx].Len;
						const double Dts[] = { 18.0, -18.0, 26.0, -26.0, 34.0, -34.0 };
						for (const double Dt : Dts)
						{
							const double T = std::max(12.0, std::min(Len - 12.0, T0 + Dt));
							TArray<FItemB> Items = Builder.CivilianLine(RngBus, RoadIdx, T);
							if (Builder.Accept(TEXT("civilian_barricade"), TEXT("defended_barricade"), RoadIdx, MoveTemp(Items)))
							{
								++Got;
								break;
							}
						}
					}
				}
			}
		}

		// junction pile-ups
		{
			FMAPyRandom RngPileup(Stream(TEXT("pileup")));
			TArray<int32> Nodes = Ctx.JunctionNodes;
			Nodes.StableSort([&Ctx](int32 A, int32 B)
			{
				const F2& PA = Ctx.NodeCoords[A];
				const F2& PB = Ctx.NodeCoords[B];
				if (PA.X != PB.X) return PA.X < PB.X;
				return PA.Y < PB.Y;
			});
			TArray<FJuncCand> JP;
			const F2 Core(CoreCentreX, CoreCentreY);
			for (const int32 Node : Nodes)
			{
				int32 LegCount = 0;
				if (const TArray<FLegB>* Legs = Ctx.Legs.Find(Node))
				{
					for (const FLegB& Leg : *Legs)
					{
						if (Leg.EndDist >= 30.0)
						{
							++LegCount;
						}
					}
				}
				if (LegCount < 2)
				{
					continue;
				}
				const F2& P = Ctx.NodeCoords[Node];
				if (Dist2(P, Core) > 300.0 || Dist2(P, Ctx.Spawn) < 40.0)
				{
					continue;
				}
				FJuncCand Cand;
				Cand.Node = Node;
				Cand.At = P;
				Cand.Weight = ZoneDensityOf(ZoneFor(Ctx, P, -1))
					* DistrictDensityOf(DistrictOf(Ctx, P, -1), 0.5) * (double)LegCount;
				JP.Add(Cand);
			}
			int32 Got = 0;
			int32 Tries = 0;
			while (Got < Targets.PileUp && JP.Num() > 0 && Tries < Targets.PileUp * 6 + 6)
			{
				++Tries;
				FJuncCand Cand;
				if (!PickWeighted(RngPileup, JP, [](const FJuncCand& C) { return C.Weight; }, Cand))
				{
					break;
				}
				for (int32 Attempt = 0; Attempt < 2; ++Attempt)
				{
					TArray<FItemB> Items;
					int32 HeroRoad = -1;
					Builder.PileUp(RngPileup, Cand.Node, Items, HeroRoad);
					if (Items.Num() > 0 && Builder.Accept(TEXT("pile_up"), TEXT("crash"), HeroRoad, MoveTemp(Items)))
					{
						++Got;
						break;
					}
				}
			}
		}

		// main-road car jams
		{
			FMAPyRandom RngJam(Stream(TEXT("jam")));
			auto JamKeep = [](const FRoadB& R)
			{
				return (R.Tier == 1 || R.Tier == 2) && R.Kind == TEXT("asphalt");
			};
			TArray<FCand> Pool = Builder.CandidatePoints(20.0, 70.0, JamKeep);
			TArray<FCand> Filtered;
			const F2 Core(CoreCentreX, CoreCentreY);
			for (FCand& C : Pool)
			{
				if (C.JunctionDist >= 11.0 && C.District != TEXT("farm_belt") && Dist2(C.At, Core) < 340.0)
				{
					Filtered.Add(MoveTemp(C));
				}
			}
			Pool = MoveTemp(Filtered);
			TArray<FString> UsedJam;
			int32 Got = 0;
			int32 Tries = 0;
			while (Got < Targets.CarJam && Pool.Num() > 0 && Tries < Targets.CarJam * 8 + 8)
			{
				++Tries;
				FCand Cand;
				if (!PickWeighted(RngJam, Pool, [](const FCand& C) { return C.Weight; }, Cand))
				{
					continue;
				}
				const FString& RoadName = Ctx.Roads[Cand.Road].Name;
				if (UsedJam.Contains(RoadName))
				{
					continue;
				}
				TArray<FItemB> Items = Builder.CarJam(RngJam, Cand);
				if (Builder.Accept(TEXT("car_jam"), TEXT("evacuation_jam"), Cand.Road, MoveTemp(Items)))
				{
					UsedJam.Add(RoadName);
					++Got;
				}
			}
		}

		// fallen trees by the forest and the parks
		{
			FMAPyRandom RngTree(Stream(TEXT("tree")));
			TArray<FTreeCand> Pool;
			for (int32 RoadIdx = 0; RoadIdx < Ctx.Roads.Num(); ++RoadIdx)
			{
				const FRoadB& Road = Ctx.Roads[RoadIdx];
				if (Road.Len < 20.0 || Road.Name == TEXT("Military Parade") || Road.Name.StartsWith(TEXT("Pier Spur")))
				{
					continue;
				}
				for (double T = 12.0; T <= Road.Len - 12.0; T += 16.0)
				{
					const F2 P = RoadPointOf(Road, T, 0.0);
					double NearD = 0.0;
					int32 TreeIdx = -1;
					if (NearestTree(Ctx, P, 55.0, NearD, TreeIdx) && Dist2(P, Ctx.Spawn) >= 33.0)
					{
						const FTreeB& Tree = Ctx.Forest[TreeIdx];
						FTreeCand Cand;
						Cand.Road = RoadIdx;
						Cand.T = T;
						Cand.At = P;
						Cand.Species = Tree.Species;
						Cand.RootSide = Dot2(F2(Tree.At.X - P.X, Tree.At.Y - P.Y), Road.Perp) >= 0.0 ? 1 : -1;
						Cand.Weight = std::max(0.05, 1.2 - NearD / 60.0) * TierDensityOf(Road.Tier)
							* DistrictDensityOf(DistrictOf(Ctx, P, RoadIdx), 0.5);
						Pool.Add(MoveTemp(Cand));
					}
				}
			}
			int32 Got = 0;
			int32 Tries = 0;
			while (Got < Targets.FallenTree && Pool.Num() > 0 && Tries < Targets.FallenTree * 8 + 8)
			{
				++Tries;
				FTreeCand Cand;
				if (!PickWeighted(RngTree, Pool, [](const FTreeCand& C) { return C.Weight; }, Cand))
				{
					continue;
				}
				TArray<FItemB> Items = Builder.FallenTree(RngTree, Cand);
				if (Items.Num() > 0 && Builder.Accept(TEXT("fallen_tree"), TEXT("storm_fall"), Cand.Road, MoveTemp(Items)))
				{
					++Got;
				}
			}
		}

		// civilian barricades
		{
			FMAPyRandom RngCivilian(Stream(TEXT("civilian")));
			auto CivilianKeep = [](const FRoadB& R)
			{
				return (R.Tier == 2 || R.Tier == 3 || R.Tier == 4) && R.Kind == TEXT("asphalt");
			};
			TArray<FCand> Pool = Builder.CandidatePoints(16.0, 35.0, CivilianKeep);
			TArray<FCand> Filtered;
			for (FCand& C : Pool)
			{
				if (C.JunctionDist >= 11.0 && (C.Zone == TEXT("core") || C.Zone == TEXT("mid")) && C.District != TEXT("farm_belt"))
				{
					Filtered.Add(MoveTemp(C));
				}
			}
			Pool = MoveTemp(Filtered);
			for (FCand& C : Pool)
			{
				for (const int32 Bi : Ctx.Defended)
				{
					if (Dist2(C.At, Ctx.Buildings[Bi].Centre) < 45.0)
					{
						C.Weight *= 1.6;
						break;
					}
				}
			}
			int32 Got = 0;
			int32 Tries = 0;
			while (Got < Targets.Civilian && Pool.Num() > 0 && Tries < Targets.Civilian * 8 + 8)
			{
				++Tries;
				FCand Cand;
				if (!PickWeighted(RngCivilian, Pool, [](const FCand& C) { return C.Weight; }, Cand))
				{
					continue;
				}
				const double T = Cand.T + RngCivilian.Uniform(-4.0, 4.0);
				TArray<FItemB> Items = Builder.CivilianLine(RngCivilian, Cand.Road, T);
				if (Builder.Accept(TEXT("civilian_barricade"), TEXT("makeshift_barricade"), Cand.Road, MoveTemp(Items)))
				{
					++Got;
				}
			}
		}

		// single abandoned cars
		{
			FMAPyRandom RngSingle(Stream(TEXT("single")));
			auto SingleKeep = [](const FRoadB& R)
			{
				return R.Name != TEXT("Military Access") && R.Name != TEXT("Military Parade")
					&& !R.Name.StartsWith(TEXT("Pier Spur"));
			};
			TArray<FCand> Pool = Builder.CandidatePoints(12.0, 18.0, SingleKeep);
			TArray<FCand> Filtered;
			for (FCand& C : Pool)
			{
				if (C.JunctionDist >= 11.0)
				{
					Filtered.Add(MoveTemp(C));
				}
			}
			Pool = MoveTemp(Filtered);
			int32 Got = 0;
			int32 Tries = 0;
			while (Got < Targets.SingleCar && Pool.Num() > 0 && Tries < Targets.SingleCar * 6 + 6)
			{
				++Tries;
				FCand Cand;
				if (!PickWeighted(RngSingle, Pool, [](const FCand& C) { return C.Weight; }, Cand))
				{
					break;
				}
				TArray<FItemB> Items = Builder.SingleCar(RngSingle, Cand);
				const bool bCrash = Items.Num() > 0 && Items[0].bHasState && Items[0].State == TEXT("crashed");
				if (Items.Num() > 0 && Builder.Accept(TEXT("abandoned_car"), bCrash ? TEXT("crash") : TEXT("abandoned"),
					Cand.Road, MoveTemp(Items)))
				{
					++Got;
				}
			}
		}
	}

	TArray<TPair<FString, int32>> SortedCounts(TMap<FString, int32>& Counts)
	{
		TArray<FString> Keys;
		Counts.GetKeys(Keys);
		Keys.Sort();
		TArray<TPair<FString, int32>> Out;
		for (const FString& K : Keys)
		{
			Out.Add(TPair<FString, int32>(K, Counts[K]));
		}
		return Out;
	}

	FMABarricadesData MakeOutput(const FBarCtx& Ctx, const FBarBuilder& Builder)
	{
		FMABarricadesData Data;
		Data.Seed = Ctx.Seed;
		Data.Version = 1;
		TMap<FString, int32> ClustersByKind;
		TMap<FString, int32> ItemsByKind;
		TMap<FString, int32> VehiclesByModel;
		TMap<FString, int32> VehiclesByState;
		for (int32 Ci = 0; Ci < Builder.Clusters.Num(); ++Ci)
		{
			const FClusterB& Cluster = Builder.Clusters[Ci];
			const FString Cid = FString::Printf(TEXT("b%04d"), Ci + 1);
			FMABarricadeCluster OutCluster;
			OutCluster.Id = Cid;
			OutCluster.Kind = Cluster.Kind;
			OutCluster.Story = Cluster.Story;
			OutCluster.District = DistrictOf(Ctx, Cluster.Centre, -1);
			OutCluster.Zone = ZoneFor(Ctx, Cluster.Centre, -1);
			OutCluster.Road = Cluster.HeroRoad >= 0 ? Ctx.Roads[Cluster.HeroRoad].Id : FString();
			OutCluster.RoadName = Cluster.HeroRoad >= 0 ? Ctx.Roads[Cluster.HeroRoad].Name : FString();
			OutCluster.AtM = FVector(R2(Cluster.Centre.X), Ctx.RoadY, R2(Cluster.Centre.Y));
			OutCluster.YawDeg = Cluster.HeroRoad >= 0 ? AngleDeg(Ctx.Roads[Cluster.HeroRoad].U) : 0.0;
			OutCluster.GapM = R2(Cluster.Gap);
			OutCluster.bBlocksWalk = Cluster.bBlocksWalk;
			for (int32 Ji = 0; Ji < Cluster.Items.Num(); ++Ji)
			{
				const FItemB& It = Cluster.Items[Ji];
				FMABarricadeItem OutItem;
				OutItem.Id = FString::Printf(TEXT("%s_%02d"), *Cid, Ji);
				OutItem.Cluster = Cid;
				OutItem.Kind = It.Kind;
				OutItem.Model = It.Model;
				OutItem.State = It.State;
				OutItem.Species = It.Species;
				OutItem.bHasState = It.bHasState;
				OutItem.bHasSpecies = It.bHasSpecies;
				OutItem.AtM = It.AtM;
				OutItem.Dir = It.Dir;
				OutItem.YawDeg = It.YawDeg;
				OutItem.SizeM = It.SizeM;
				OutItem.Road = It.Road;
				OutItem.RoadUid = It.RoadUid;
				OutCluster.Items.Add(OutItem);
				Data.Items.Add(OutItem);
				ItemsByKind.FindOrAdd(It.Kind)++;
				if (It.Kind == TEXT("vehicle"))
				{
					VehiclesByModel.FindOrAdd(It.Model)++;
					VehiclesByState.FindOrAdd(It.State)++;
				}
			}
			ClustersByKind.FindOrAdd(Cluster.Kind)++;
			Data.Clusters.Add(MoveTemp(OutCluster));
		}
		Data.ClustersByKind = SortedCounts(ClustersByKind);
		Data.ItemsByKind = SortedCounts(ItemsByKind);
		Data.VehiclesByModel = SortedCounts(VehiclesByModel);
		Data.VehiclesByState = SortedCounts(VehiclesByState);
		return Data;
	}

	FString DefaultLibraryPath()
	{
		const FString Repo = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("../")));
		return FPaths::Combine(Repo, TEXT("models/library/library.json"));
	}
} // namespace

namespace MABarricadeGen
{
	bool Build(FMACityLayout& Layout, const FString& LibraryPath, FMABarricadesData& OutData, FString& OutError)
	{
		const FString LibPath = LibraryPath.IsEmpty() ? DefaultLibraryPath() : LibraryPath;
		TMap<FString, TArray<int32>> FireEdges;
		if (!LoadFireEdges(LibPath, FireEdges, OutError))
		{
			return false;
		}
		FBarCtx Ctx;
		BuildContext(Layout, FireEdges, Ctx);

		FMAPyRandom RngCounts(FString::Printf(TEXT("barricades:%d:counts"), Ctx.Seed));
		FTargets Targets;
		Targets.FallenTree = (int32)RngCounts.RandInt(10, 16);
		Targets.SingleCar = (int32)RngCounts.RandInt(20, 30);
		Targets.PileUp = (int32)RngCounts.RandInt(4, 7);
		Targets.CarJam = (int32)RngCounts.RandInt(3, 5);
		Targets.MainMilitary = (int32)RngCounts.RandInt(1, 3);
		Targets.OutpostMilitary = (int32)RngCounts.RandInt(2, 3);
		Targets.Civilian = (int32)RngCounts.RandInt(5, 8);
		Targets.Bus = (int32)RngCounts.RandInt(2, 3);

		FBarBuilder Builder(Ctx);
		RunWaves(Builder, Ctx, Targets);
		OutData = MakeOutput(Ctx, Builder);
		ApplyToLayout(OutData, Layout);
		return true;
	}

	void ApplyToLayout(const FMABarricadesData& Data, FMACityLayout& Layout)
	{
		Layout.Barricades.Reset();
		Layout.Barricades.Reserve(Data.Items.Num());
		for (const FMABarricadeItem& It : Data.Items)
		{
			FMACityBarricade B;
			B.Id = It.Id;
			B.Cluster = It.Cluster;
			B.Kind = It.Kind;
			B.Model = It.Model;
			B.AtM = It.AtM;
			B.Dir = It.Dir;
			B.YawDeg = It.YawDeg;
			B.SizeM = It.SizeM;
			B.Road = It.Road;
			B.Species = It.bHasSpecies ? It.Species : FString();
			B.State = It.bHasState ? It.State : FString();
			Layout.Barricades.Add(MoveTemp(B));
		}
	}

	FString ToJson(const FMABarricadesData& Data)
	{
		using FVal = TSharedPtr<FJsonValue>;
		using FObj = TSharedPtr<FJsonObject>;
		auto Num = [](double V) { return MakeShared<FJsonValueNumber>(V); };
		auto Str = [](const FString& V) { return MakeShared<FJsonValueString>(V); };
		auto CountsObj = [&Num](const TArray<TPair<FString, int32>>& Counts)
		{
			FObj O = MakeShared<FJsonObject>();
			for (const TPair<FString, int32>& P : Counts)
			{
				O->SetField(P.Key, Num((double)P.Value));
			}
			return O;
		};
		auto Point3 = [&Num](const FVector& P)
		{
			TArray<FVal> A;
			A.Add(Num(P.X));
			A.Add(Num(P.Y));
			A.Add(Num(P.Z));
			return MakeShared<FJsonValueArray>(A);
		};
		auto Point2 = [&Num](const FVector2D& P)
		{
			TArray<FVal> A;
			A.Add(Num(P.X));
			A.Add(Num(P.Y));
			return MakeShared<FJsonValueArray>(A);
		};
		auto ItemObj = [&Num, &Str, &Point3, &Point2](const FMABarricadeItem& It)
		{
			FObj O = MakeShared<FJsonObject>();
			O->SetField(TEXT("id"), Str(It.Id));
			O->SetField(TEXT("cluster"), Str(It.Cluster));
			O->SetField(TEXT("kind"), Str(It.Kind));
			O->SetField(TEXT("model"), Str(It.Model));
			if (It.bHasState)
			{
				O->SetField(TEXT("state"), Str(It.State));
			}
			if (It.bHasSpecies)
			{
				O->SetField(TEXT("species"), Str(It.Species));
			}
			O->SetField(TEXT("at"), Point3(It.AtM));
			O->SetField(TEXT("dir"), Point2(It.Dir));
			O->SetField(TEXT("yaw_deg"), Num(It.YawDeg));
			O->SetField(TEXT("size_m"), Point3(It.SizeM));
			O->SetField(TEXT("road"), Str(It.Road));
			O->SetField(TEXT("road_uid"), Str(It.RoadUid));
			return O;
		};

		FObj Root = MakeShared<FJsonObject>();
		Root->SetField(TEXT("seed"), Num((double)Data.Seed));
		Root->SetField(TEXT("version"), Num((double)Data.Version));
		FObj Counts = MakeShared<FJsonObject>();
		Counts->SetField(TEXT("clusters_by_kind"), MakeShared<FJsonValueObject>(CountsObj(Data.ClustersByKind)));
		Counts->SetField(TEXT("items_by_kind"), MakeShared<FJsonValueObject>(CountsObj(Data.ItemsByKind)));
		Counts->SetField(TEXT("vehicles_by_model"), MakeShared<FJsonValueObject>(CountsObj(Data.VehiclesByModel)));
		Counts->SetField(TEXT("vehicles_by_state"), MakeShared<FJsonValueObject>(CountsObj(Data.VehiclesByState)));
		Root->SetField(TEXT("counts"), MakeShared<FJsonValueObject>(Counts));
		TArray<FVal> Clusters;
		for (const FMABarricadeCluster& C : Data.Clusters)
		{
			FObj O = MakeShared<FJsonObject>();
			O->SetField(TEXT("id"), Str(C.Id));
			O->SetField(TEXT("kind"), Str(C.Kind));
			O->SetField(TEXT("story"), Str(C.Story));
			O->SetField(TEXT("district"), Str(C.District));
			O->SetField(TEXT("zone"), Str(C.Zone));
			O->SetField(TEXT("road"), Str(C.Road));
			O->SetField(TEXT("road_name"), Str(C.RoadName));
			O->SetField(TEXT("at"), Point3(C.AtM));
			O->SetField(TEXT("yaw_deg"), Num(C.YawDeg));
			O->SetField(TEXT("gap_m"), Num(C.GapM));
			O->SetField(TEXT("blocks_walk"), MakeShared<FJsonValueBoolean>(C.bBlocksWalk));
			TArray<FVal> Items;
			for (const FMABarricadeItem& It : C.Items)
			{
				Items.Add(MakeShared<FJsonValueObject>(ItemObj(It)));
			}
			O->SetField(TEXT("items"), MakeShared<FJsonValueArray>(Items));
			Clusters.Add(MakeShared<FJsonValueObject>(O));
		}
		Root->SetField(TEXT("clusters"), MakeShared<FJsonValueArray>(Clusters));
		TArray<FVal> Items;
		for (const FMABarricadeItem& It : Data.Items)
		{
			Items.Add(MakeShared<FJsonValueObject>(ItemObj(It)));
		}
		Root->SetField(TEXT("items"), MakeShared<FJsonValueArray>(Items));

		FString Out;
		const TSharedRef<TJsonWriter<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>> Writer =
			TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Out);
		FJsonSerializer::Serialize(Root.ToSharedRef(), Writer);
		return Out;
	}

	bool WriteJson(const FMABarricadesData& Data, const FString& Path)
	{
		return FFileHelper::SaveStringToFile(ToJson(Data), *Path);
	}
} // namespace MABarricadeGen
