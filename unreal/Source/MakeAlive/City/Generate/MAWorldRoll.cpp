#include "City/Generate/MAWorldRoll.h"

#include "City/Generate/MAPyRandom.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <queue>
#include <vector>

namespace
{
	const double Pi = 3.141592653589793238462643383279502884;
	const int32 InfDist = 1000000000;
	const int32 Neigh4[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
	const int32 Neigh8[8][2] = {{1, 0}, {1, 1}, {0, 1}, {-1, 1}, {-1, 0}, {-1, -1}, {0, -1}, {1, -1}};

	const TCHAR* const NameStarts[] = {
		TEXT("Al"), TEXT("Bel"), TEXT("Bran"), TEXT("Cal"), TEXT("Cor"), TEXT("Dal"), TEXT("El"), TEXT("Fen"),
		TEXT("Gar"), TEXT("Hal"), TEXT("Kel"), TEXT("Lan"), TEXT("Mar"), TEXT("Nor"), TEXT("Pel"), TEXT("Ral"),
		TEXT("Sel"), TEXT("Tor"), TEXT("Val"), TEXT("Wen"), TEXT("Ash"), TEXT("Bren")};
	const TCHAR* const NameMids[] = {
		TEXT("a"), TEXT("e"), TEXT("i"), TEXT("o"), TEXT("an"), TEXT("en"), TEXT("or"), TEXT("il"),
		TEXT("ur"), TEXT("al"), TEXT("er"), TEXT("ia")};
	const TCHAR* const NameEnds[] = {
		TEXT("wick"), TEXT("ford"), TEXT("ton"), TEXT("ham"), TEXT("ley"), TEXT("shaw"), TEXT("brook"), TEXT("field"),
		TEXT("crest"), TEXT("haven"), TEXT("mouth"), TEXT("stead"), TEXT("by"), TEXT("thorpe"), TEXT("gate"), TEXT("mere"), TEXT("holme")};

	// ------------------------------------------------------------------ small Python helpers

	double ClampD(double V, double Lo, double Hi)
	{
		return V < Lo ? Lo : (V > Hi ? Hi : V);
	}

	int32 ClampI(int32 V, int32 Lo, int32 Hi)
	{
		return V < Lo ? Lo : (V > Hi ? Hi : V);
	}

	struct FU128
	{
		uint64 Hi = 0;
		uint64 Lo = 0;
	};

	/** Multiply a 53-bit mantissa by 5^Digits (Digits <= 6). */
	FU128 MulMantPow5(uint64 Mant, int32 Digits)
	{
		uint32 P = 1;
		for (int32 I = 0; I < Digits; ++I) P *= 5u;
		const uint64 ALo = Mant & 0xFFFFFFFFULL;
		const uint64 AHi = Mant >> 32;
		const uint64 P0 = ALo * (uint64)P;
		const uint64 P1 = AHi * (uint64)P;
		const uint64 Lo = P0 + (P1 << 32);
		const uint64 Hi = (P1 >> 32) + (Lo < P0 ? 1ULL : 0ULL);
		return {Hi, Lo};
	}

	bool BitAt(const FU128& V, int32 Idx)
	{
		if (Idx < 0) return false;
		if (Idx < 64) return ((V.Lo >> Idx) & 1ULL) != 0;
		if (Idx < 128) return ((V.Hi >> (Idx - 64)) & 1ULL) != 0;
		return false;
	}

	bool AnyBitsBelow(const FU128& V, int32 Idx)
	{
		if (Idx <= 0) return false;
		if (Idx >= 128) return V.Hi != 0 || V.Lo != 0;
		if (Idx >= 64)
		{
			if (V.Lo != 0) return true;
			const int32 Hb = Idx - 64;
			const uint64 Mask = Hb <= 0 ? 0ULL : (Hb >= 64 ? ~0ULL : ((1ULL << Hb) - 1ULL));
			return (V.Hi & Mask) != 0;
		}
		return (V.Lo & ((1ULL << Idx) - 1ULL)) != 0;
	}

	uint64 ShiftRightU64(const FU128& V, int32 Sh)
	{
		if (Sh <= 0) return V.Lo;
		if (Sh >= 128) return 0;
		if (Sh >= 64)
		{
			const int32 S = Sh - 64;
			return S >= 64 ? 0ULL : (V.Hi >> S);
		}
		uint64 Out = V.Lo >> Sh;
		Out |= V.Hi << (64 - Sh);
		return Out;
	}

	/** Python round(float, Digits) - exact decimal rounding of the binary double, ties to even. */
	double RoundDec(double V, int32 Digits)
	{
		if (!std::isfinite(V) || V == 0.0)
		{
			return V;
		}
		const bool bNeg = V < 0.0;
		const double AbsV = bNeg ? -V : V;
		uint64 Bits = 0;
		std::memcpy(&Bits, &AbsV, sizeof(Bits));
		const int32 ExpBits = (int32)((Bits >> 52) & 0x7FFULL);
		if (ExpBits == 0x7FF)
		{
			return V;
		}
		const uint64 Frac = Bits & ((1ULL << 52) - 1ULL);
		int32 E = 0;
		uint64 M = 0;
		if (ExpBits == 0)
		{
			M = Frac;
			E = 1 - 1023 - 52;
		}
		else
		{
			M = (1ULL << 52) | Frac;
			E = ExpBits - 1023 - 52;
		}
		if (M == 0)
		{
			return V;
		}
		const FU128 K = MulMantPow5(M, Digits);
		const int32 S = E + Digits;
		double Scale = 1.0;
		for (int32 I = 0; I < Digits; ++I) Scale *= 10.0;
		double Result = 0.0;
		if (S < 0)
		{
			const int32 Sh = -S;
			uint64 Q = ShiftRightU64(K, Sh);
			if (BitAt(K, Sh - 1))
			{
				if (AnyBitsBelow(K, Sh - 1) || (Q & 1ULL))
				{
					++Q;
				}
			}
			Result = (double)Q / Scale;
		}
		else
		{
			const double HiPart = (double)K.Hi * std::ldexp(1.0, 64 + S);
			const double LoPart = (double)K.Lo * std::ldexp(1.0, S);
			Result = (HiPart + LoPart) / Scale;
		}
		return bNeg ? -Result : Result;
	}

	double R2(double V)
	{
		const double R = RoundDec(V, 2);
		return R + 0.0;
	}

	double Round1(double V)
	{
		return RoundDec(V, 1);
	}

	double Round6(double V)
	{
		return RoundDec(V, 6);
	}

	/** Python round(float) -> int (banker's rounding). */
	int32 RoundInt(double V)
	{
		return (int32)std::nearbyint(V);
	}

	/** Python int(float): truncation toward zero. */
	int32 TruncInt(double V)
	{
		return (int32)V;
	}

	double Radians(double V)
	{
		return V * (Pi / 180.0);
	}

	double Degrees(double V)
	{
		return V * (180.0 / Pi);
	}

	int32 RPosMod(int32 A, int32 B)
	{
		const int32 R = A % B;
		return R < 0 ? R + B : R;
	}

	// ------------------------------------------------------------------ ordered JSON (rules keep key order)

	struct FOrderedJsonValue;
	struct FOrderedJsonValue
	{
		enum class EType : uint8 { Null, Bool, Int, Double, String, Array, Object };
		EType Type = EType::Null;
		bool BoolVal = false;
		int64 IntVal = 0;
		double DoubleVal = 0.0;
		FString StrVal;
		TArray<TUniquePtr<FOrderedJsonValue>> Arr;
		TArray<TPair<FString, TUniquePtr<FOrderedJsonValue>>> Obj;

		const FOrderedJsonValue* Find(const FString& Key) const
		{
			if (Type != EType::Object)
			{
				return nullptr;
			}
			for (const TPair<FString, TUniquePtr<FOrderedJsonValue>>& Pair : Obj)
			{
				if (Pair.Key == Key)
				{
					return Pair.Value.Get();
				}
			}
			return nullptr;
		}

		bool Has(const FString& Key) const
		{
			return Find(Key) != nullptr;
		}
	};

	class FOrderedJsonParser
	{
	public:
		explicit FOrderedJsonParser(const FString& InText) : Text(InText) {}

		bool Parse(FOrderedJsonValue& Out, FString& OutError)
		{
			SkipWs();
			if (!ParseValue(Out, OutError))
			{
				return false;
			}
			SkipWs();
			if (Pos != Text.Len())
			{
				OutError = FString::Printf(TEXT("trailing characters at %d"), Pos);
				return false;
			}
			return true;
		}

	private:
		const FString& Text;
		int32 Pos = 0;

		void SkipWs()
		{
			while (Pos < Text.Len())
			{
				const TCHAR C = Text[Pos];
				if (C == TEXT(' ') || C == TEXT('\t') || C == TEXT('\r') || C == TEXT('\n'))
				{
					++Pos;
				}
				else
				{
					break;
				}
			}
		}

		bool ParseValue(FOrderedJsonValue& Out, FString& OutError)
		{
			SkipWs();
			if (Pos >= Text.Len())
			{
				OutError = TEXT("unexpected end of json");
				return false;
			}
			const TCHAR C = Text[Pos];
			if (C == TEXT('{'))
			{
				return ParseObject(Out, OutError);
			}
			if (C == TEXT('['))
			{
				return ParseArray(Out, OutError);
			}
			if (C == TEXT('"'))
			{
				Out.Type = FOrderedJsonValue::EType::String;
				return ParseString(Out.StrVal, OutError);
			}
			if (C == TEXT('t') && Text.Mid(Pos, 4) == TEXT("true"))
			{
				Pos += 4;
				Out.Type = FOrderedJsonValue::EType::Bool;
				Out.BoolVal = true;
				return true;
			}
			if (C == TEXT('f') && Text.Mid(Pos, 5) == TEXT("false"))
			{
				Pos += 5;
				Out.Type = FOrderedJsonValue::EType::Bool;
				Out.BoolVal = false;
				return true;
			}
			if (C == TEXT('n') && Text.Mid(Pos, 4) == TEXT("null"))
			{
				Pos += 4;
				Out.Type = FOrderedJsonValue::EType::Null;
				return true;
			}
			if (C == TEXT('-') || (C >= TEXT('0') && C <= TEXT('9')))
			{
				return ParseNumber(Out, OutError);
			}
			OutError = FString::Printf(TEXT("unexpected char '%c' at %d"), C, Pos);
			return false;
		}

		bool ParseObject(FOrderedJsonValue& Out, FString& OutError)
		{
			Out.Type = FOrderedJsonValue::EType::Object;
			++Pos;
			SkipWs();
			if (Pos < Text.Len() && Text[Pos] == TEXT('}'))
			{
				++Pos;
				return true;
			}
			while (true)
			{
				SkipWs();
				if (Pos >= Text.Len() || Text[Pos] != TEXT('"'))
				{
					OutError = FString::Printf(TEXT("expected object key at %d"), Pos);
					return false;
				}
				FString Key;
				if (!ParseString(Key, OutError))
				{
					return false;
				}
				SkipWs();
				if (Pos >= Text.Len() || Text[Pos] != TEXT(':'))
				{
					OutError = FString::Printf(TEXT("expected ':' at %d"), Pos);
					return false;
				}
				++Pos;
				TUniquePtr<FOrderedJsonValue> Val = MakeUnique<FOrderedJsonValue>();
				if (!ParseValue(*Val, OutError))
				{
					return false;
				}
				Out.Obj.Emplace(Key, MoveTemp(Val));
				SkipWs();
				if (Pos < Text.Len() && Text[Pos] == TEXT(','))
				{
					++Pos;
					continue;
				}
				if (Pos < Text.Len() && Text[Pos] == TEXT('}'))
				{
					++Pos;
					return true;
				}
				OutError = FString::Printf(TEXT("expected ',' or '}' at %d"), Pos);
				return false;
			}
		}

		bool ParseArray(FOrderedJsonValue& Out, FString& OutError)
		{
			Out.Type = FOrderedJsonValue::EType::Array;
			++Pos;
			SkipWs();
			if (Pos < Text.Len() && Text[Pos] == TEXT(']'))
			{
				++Pos;
				return true;
			}
			while (true)
			{
				TUniquePtr<FOrderedJsonValue> Val = MakeUnique<FOrderedJsonValue>();
				if (!ParseValue(*Val, OutError))
				{
					return false;
				}
				Out.Arr.Add(MoveTemp(Val));
				SkipWs();
				if (Pos < Text.Len() && Text[Pos] == TEXT(','))
				{
					++Pos;
					continue;
				}
				if (Pos < Text.Len() && Text[Pos] == TEXT(']'))
				{
					++Pos;
					return true;
				}
				OutError = FString::Printf(TEXT("expected ',' or ']' at %d"), Pos);
				return false;
			}
		}

		bool ParseString(FString& Out, FString& OutError)
		{
			if (Pos >= Text.Len() || Text[Pos] != TEXT('"'))
			{
				OutError = FString::Printf(TEXT("expected string at %d"), Pos);
				return false;
			}
			++Pos;
			Out.Reset();
			while (Pos < Text.Len())
			{
				const TCHAR C = Text[Pos++];
				if (C == TEXT('"'))
				{
					return true;
				}
				if (C == TEXT('\\'))
				{
					if (Pos >= Text.Len())
					{
						OutError = TEXT("bad escape");
						return false;
					}
					const TCHAR E = Text[Pos++];
					switch (E)
					{
					case TEXT('"'): Out.AppendChar(TEXT('"')); break;
					case TEXT('\\'): Out.AppendChar(TEXT('\\')); break;
					case TEXT('/'): Out.AppendChar(TEXT('/')); break;
					case TEXT('b'): Out.AppendChar(TEXT('\b')); break;
					case TEXT('f'): Out.AppendChar(TEXT('\f')); break;
					case TEXT('n'): Out.AppendChar(TEXT('\n')); break;
					case TEXT('r'): Out.AppendChar(TEXT('\r')); break;
					case TEXT('t'): Out.AppendChar(TEXT('\t')); break;
					case TEXT('u'):
					{
						if (Pos + 4 > Text.Len())
						{
							OutError = TEXT("bad unicode escape");
							return false;
						}
						int32 Code = 0;
						for (int32 I = 0; I < 4; ++I)
						{
							const TCHAR H = Text[Pos++];
							int32 V = 0;
							if (H >= TEXT('0') && H <= TEXT('9')) V = H - TEXT('0');
							else if (H >= TEXT('a') && H <= TEXT('f')) V = 10 + H - TEXT('a');
							else if (H >= TEXT('A') && H <= TEXT('F')) V = 10 + H - TEXT('A');
							else
							{
								OutError = TEXT("bad hex escape");
								return false;
							}
							Code = Code * 16 + V;
						}
						Out.AppendChar((TCHAR)Code);
						break;
					}
					default:
						OutError = FString::Printf(TEXT("bad escape \\%c"), E);
						return false;
					}
				}
				else
				{
					Out.AppendChar(C);
				}
			}
			OutError = TEXT("unterminated string");
			return false;
		}

		bool ParseNumber(FOrderedJsonValue& Out, FString& OutError)
		{
			const int32 Start = Pos;
			if (Pos < Text.Len() && Text[Pos] == TEXT('-'))
			{
				++Pos;
			}
			while (Pos < Text.Len() && Text[Pos] >= TEXT('0') && Text[Pos] <= TEXT('9'))
			{
				++Pos;
			}
			bool bIsDouble = false;
			if (Pos < Text.Len() && Text[Pos] == TEXT('.'))
			{
				bIsDouble = true;
				++Pos;
				while (Pos < Text.Len() && Text[Pos] >= TEXT('0') && Text[Pos] <= TEXT('9'))
				{
					++Pos;
				}
			}
			if (Pos < Text.Len() && (Text[Pos] == TEXT('e') || Text[Pos] == TEXT('E')))
			{
				bIsDouble = true;
				++Pos;
				if (Pos < Text.Len() && (Text[Pos] == TEXT('+') || Text[Pos] == TEXT('-')))
				{
					++Pos;
				}
				while (Pos < Text.Len() && Text[Pos] >= TEXT('0') && Text[Pos] <= TEXT('9'))
				{
					++Pos;
				}
			}
			const FString Token = Text.Mid(Start, Pos - Start);
			if (!bIsDouble)
			{
				int64 Val = 0;
				bool bNeg = false;
				int32 I = 0;
				if (Token[0] == TEXT('-'))
				{
					bNeg = true;
					I = 1;
				}
				for (; I < Token.Len(); ++I)
				{
					Val = Val * 10 + (Token[I] - TEXT('0'));
				}
				if (bNeg)
				{
					Val = -Val;
				}
				Out.Type = FOrderedJsonValue::EType::Int;
				Out.IntVal = Val;
			}
			else
			{
				Out.Type = FOrderedJsonValue::EType::Double;
				Out.DoubleVal = FCString::Atod(*Token);
			}
			return true;
		}
	};

	// ------------------------------------------------------------------ json accessors

	bool IsNum(const FOrderedJsonValue* V)
	{
		return V && (V->Type == FOrderedJsonValue::EType::Int || V->Type == FOrderedJsonValue::EType::Double);
	}

	double AsD(const FOrderedJsonValue* V, double Def = 0.0)
	{
		if (!V)
		{
			return Def;
		}
		if (V->Type == FOrderedJsonValue::EType::Int)
		{
			return (double)V->IntVal;
		}
		if (V->Type == FOrderedJsonValue::EType::Double)
		{
			return V->DoubleVal;
		}
		return Def;
	}

	int32 AsI(const FOrderedJsonValue* V, int32 Def = 0)
	{
		if (!V)
		{
			return Def;
		}
		if (V->Type == FOrderedJsonValue::EType::Int)
		{
			return (int32)V->IntVal;
		}
		if (V->Type == FOrderedJsonValue::EType::Double)
		{
			return (int32)V->DoubleVal;
		}
		return Def;
	}

	FString AsS(const FOrderedJsonValue* V, const FString& Def = FString())
	{
		if (V && V->Type == FOrderedJsonValue::EType::String)
		{
			return V->StrVal;
		}
		return Def;
	}

	bool AsB(const FOrderedJsonValue* V, bool Def = false)
	{
		if (V && V->Type == FOrderedJsonValue::EType::Bool)
		{
			return V->BoolVal;
		}
		return Def;
	}

	const FOrderedJsonValue* JGet(const FOrderedJsonValue* Obj, const TCHAR* Key)
	{
		return Obj ? Obj->Find(FString(Key)) : nullptr;
	}

	const FOrderedJsonValue* JGet(const FOrderedJsonValue& Obj, const TCHAR* Key)
	{
		return Obj.Find(FString(Key));
	}

	double JGetD(const FOrderedJsonValue* Obj, const TCHAR* Key, double Def)
	{
		const FOrderedJsonValue* V = JGet(Obj, Key);
		return IsNum(V) ? AsD(V, Def) : Def;
	}

	int32 JGetI(const FOrderedJsonValue* Obj, const TCHAR* Key, int32 Def)
	{
		const FOrderedJsonValue* V = JGet(Obj, Key);
		return IsNum(V) ? AsI(V, Def) : Def;
	}

	bool JGetB(const FOrderedJsonValue* Obj, const TCHAR* Key, bool Def)
	{
		const FOrderedJsonValue* V = JGet(Obj, Key);
		return (V && V->Type == FOrderedJsonValue::EType::Bool) ? V->BoolVal : Def;
	}

	FString JGetS(const FOrderedJsonValue* Obj, const TCHAR* Key, const FString& Def = FString())
	{
		const FOrderedJsonValue* V = JGet(Obj, Key);
		return AsS(V, Def);
	}

	bool JHas(const FOrderedJsonValue* Obj, const TCHAR* Key)
	{
		return JGet(Obj, Key) != nullptr;
	}

	const TArray<TUniquePtr<FOrderedJsonValue>>& JArr(const FOrderedJsonValue* V)
	{
		static const TArray<TUniquePtr<FOrderedJsonValue>> Empty;
		if (V && V->Type == FOrderedJsonValue::EType::Array)
		{
			return V->Arr;
		}
		return Empty;
	}

	bool ContainsString(const FOrderedJsonValue* Arr, const FString& Needle)
	{
		for (const TUniquePtr<FOrderedJsonValue>& V : JArr(Arr))
		{
			if (V->Type == FOrderedJsonValue::EType::String && V->StrVal == Needle)
			{
				return true;
			}
		}
		return false;
	}

	// ------------------------------------------------------------------ grid helpers

	int32 IdxOf(int32 Col, int32 Row, int32 Cols)
	{
		return Row * Cols + Col;
	}

	void ColRow(int32 Idx, int32 Cols, int32& OutCol, int32& OutRow)
	{
		OutCol = Idx % Cols;
		OutRow = Idx / Cols;
	}

	FVector2D CellCentre(int32 Idx, int32 Cols, int32 CellM)
	{
		int32 C = 0, R = 0;
		ColRow(Idx, Cols, C, R);
		return FVector2D((double)TruncInt((C + 0.5) * CellM), (double)TruncInt((R + 0.5) * CellM));
	}

	double DistCells(int32 A, int32 B, int32 Cols)
	{
		int32 AC = 0, AR = 0, BC = 0, BR = 0;
		ColRow(A, Cols, AC, AR);
		ColRow(B, Cols, BC, BR);
		return std::hypot((double)(AC - BC), (double)(AR - BR));
	}

	template <typename T>
	void Neighbours4(int32 Idx, int32 Cols, int32 Rows, TArray<T>& Out)
	{
		Out.Reset();
		int32 C = 0, R = 0;
		ColRow(Idx, Cols, C, R);
		for (int32 K = 0; K < 4; ++K)
		{
			const int32 NC = C + Neigh4[K][0];
			const int32 NR = R + Neigh4[K][1];
			if (NC >= 0 && NC < Cols && NR >= 0 && NR < Rows)
			{
				Out.Add(IdxOf(NC, NR, Cols));
			}
		}
	}

	template <typename T>
	void Neighbours8(int32 Idx, int32 Cols, int32 Rows, TArray<T>& Out)
	{
		Out.Reset();
		int32 C = 0, R = 0;
		ColRow(Idx, Cols, C, R);
		for (int32 K = 0; K < 8; ++K)
		{
			const int32 NC = C + Neigh8[K][0];
			const int32 NR = R + Neigh8[K][1];
			if (NC >= 0 && NC < Cols && NR >= 0 && NR < Rows)
			{
				Out.Add(IdxOf(NC, NR, Cols));
			}
		}
	}

	/** 4-neighbour BFS distance from any source; deterministic order. */
	void BfsDist(const TArray<int32>& Sources, int32 Cols, int32 Rows, TArray<int32>& OutDist)
	{
		const int32 N = Cols * Rows;
		OutDist.Init(InfDist, N);
		TArray<int32> Queue;
		Queue.Reserve(N);
		TArray<int32> Sorted = Sources;
		Sorted.Sort();
		for (int32 S : Sorted)
		{
			if (S >= 0 && S < N && OutDist[S] > 0)
			{
				OutDist[S] = 0;
				Queue.Add(S);
			}
		}
		int32 Head = 0;
		TArray<int32> Nbs;
		Nbs.Reserve(4);
		while (Head < Queue.Num())
		{
			const int32 Cur = Queue[Head++];
			Neighbours4(Cur, Cols, Rows, Nbs);
			for (int32 Nb : Nbs)
			{
				if (OutDist[Nb] == InfDist)
				{
					OutDist[Nb] = OutDist[Cur] + 1;
					Queue.Add(Nb);
				}
			}
		}
	}

	void BfsDistMask(const TArray<uint8>& SourceMask, int32 Cols, int32 Rows, TArray<int32>& OutDist)
	{
		TArray<int32> Sources;
		for (int32 I = 0; I < SourceMask.Num(); ++I)
		{
			if (SourceMask[I])
			{
				Sources.Add(I);
			}
		}
		BfsDist(Sources, Cols, Rows, OutDist);
	}

	void PrefixSums(const TArray<uint8>& Flags, int32 Cols, int32 Rows, TArray<int32>& OutPs)
	{
		const int32 W = Cols + 1;
		OutPs.Init(0, (Rows + 1) * W);
		for (int32 R = 0; R < Rows; ++R)
		{
			int32 Run = 0;
			const int32 Base = R * Cols;
			for (int32 C = 0; C < Cols; ++C)
			{
				if (Flags[Base + C])
				{
					++Run;
				}
				OutPs[(R + 1) * W + (C + 1)] = OutPs[R * W + (C + 1)] + Run;
			}
		}
	}

	int32 RectSum(const TArray<int32>& Ps, int32 Cols, int32 C0, int32 R0, int32 C1, int32 R1)
	{
		const int32 W = Cols + 1;
		return Ps[(R1 + 1) * W + (C1 + 1)] - Ps[R0 * W + (C1 + 1)] - Ps[(R1 + 1) * W + C0] + Ps[R0 * W + C0];
	}

	double Percentile(const TArray<double>& SortedVals, double Q)
	{
		if (SortedVals.Num() == 0)
		{
			return 0.0;
		}
		const int32 I = FMath::Min(SortedVals.Num() - 1, FMath::Max(0, TruncInt(Q * SortedVals.Num())));
		return SortedVals[I];
	}

	// ------------------------------------------------------------------ boundary tracing / components

	struct FGridPoint
	{
		int32 X = 0;
		int32 Y = 0;
		bool operator==(const FGridPoint& O) const { return X == O.X && Y == O.Y; }
	};

	struct FEdge
	{
		int32 X2 = 0;
		int32 Y2 = 0;
		int32 Cell = 0;
	};

	struct FTraceResult
	{
		TArray<FGridPoint> Pts;
		TArray<int32> Cells;
	};

	/** Boundary loops of a boolean cell mask; starts walked in sorted (x, y) vertex order. */
	void TraceBoundaryLoops(const TArray<uint8>& Mask, int32 Cols, int32 Rows, bool bWantCells,
		TArray<FTraceResult>& OutLoops)
	{
		OutLoops.Reset();
		const int32 VW = Cols + 1;
		const int32 VH = Rows + 1;
		TArray<TArray<FEdge>> EdgeLists;
		EdgeLists.SetNum(VH * VW);
		TArray<int32> KeyList;

		auto IsM = [&](int32 CC, int32 RR) -> bool
		{
			return CC >= 0 && CC < Cols && RR >= 0 && RR < Rows && Mask[RR * Cols + CC] != 0;
		};
		auto AddEdge = [&](int32 X1, int32 Y1, int32 X2, int32 Y2, int32 Cell)
		{
			const int32 Key = Y1 * VW + X1;
			if (EdgeLists[Key].Num() == 0)
			{
				KeyList.Add(Key);
			}
			FEdge E;
			E.X2 = X2;
			E.Y2 = Y2;
			E.Cell = Cell;
			EdgeLists[Key].Add(E);
		};

		for (int32 R = 0; R < Rows; ++R)
		{
			for (int32 C = 0; C < Cols; ++C)
			{
				if (!IsM(C, R))
				{
					continue;
				}
				const int32 Cell = IdxOf(C, R, Cols);
				if (!IsM(C, R - 1)) AddEdge(C, R, C + 1, R, Cell);
				if (!IsM(C + 1, R)) AddEdge(C + 1, R, C + 1, R + 1, Cell);
				if (!IsM(C, R + 1)) AddEdge(C + 1, R + 1, C, R + 1, Cell);
				if (!IsM(C - 1, R)) AddEdge(C, R + 1, C, R, Cell);
			}
		}

		KeyList.Sort([&](int32 A, int32 B)
		{
			const int32 AX = A % VW, AY = A / VW;
			const int32 BX = B % VW, BY = B / VW;
			if (AX != BX) return AX < BX;
			return AY < BY;
		});

		auto Choose = [&](TArray<FEdge>& List, int32 DX, int32 DY, int32 CurX, int32 CurY) -> FEdge
		{
			const int32 Prefs[4][2] = {{-DY, DX}, {DY, -DX}, {DX, DY}, {-DX, -DY}};
			for (int32 P = 0; P < 4; ++P)
			{
				for (int32 I = 0; I < List.Num(); ++I)
				{
					if (List[I].X2 - CurX == Prefs[P][0] && List[I].Y2 - CurY == Prefs[P][1])
					{
						const FEdge Out = List[I];
						List.RemoveAt(I);
						return Out;
					}
				}
			}
			const FEdge Out = List[0];
			List.RemoveAt(0);
			return Out;
		};

		for (int32 StartKey : KeyList)
		{
			const int32 SX = StartKey % VW;
			const int32 SY = StartKey / VW;
			while (EdgeLists[StartKey].Num() > 0)
			{
				const FEdge First = EdgeLists[StartKey][0];
				EdgeLists[StartKey].RemoveAt(0);
				TArray<FGridPoint> Pts;
				TArray<int32> Cells;
				Pts.Add({SX, SY});
				Cells.Add(First.Cell);
				int32 CurX = First.X2;
				int32 CurY = First.Y2;
				int32 Guard = 0;
				while (Guard < 400000)
				{
					++Guard;
					Pts.Add({CurX, CurY});
					if (CurX == SX && CurY == SY)
					{
						break;
					}
					const int32 CurKey = CurY * VW + CurX;
					TArray<FEdge>& Lst = EdgeLists[CurKey];
					if (Lst.Num() == 0)
					{
						break;
					}
					const FGridPoint& Prev = Pts[Pts.Num() - 2];
					const FEdge Nxt = Choose(Lst, CurX - Prev.X, CurY - Prev.Y, CurX, CurY);
					Cells.Add(Nxt.Cell);
					CurX = Nxt.X2;
					CurY = Nxt.Y2;
				}
				if (Pts.Num() > 4 && Pts.Last().X == SX && Pts.Last().Y == SY)
				{
					Pts.Pop();
					FTraceResult Loop;
					Loop.Pts = MoveTemp(Pts);
					if (bWantCells)
					{
						Loop.Cells = MoveTemp(Cells);
					}
					OutLoops.Add(MoveTemp(Loop));
				}
			}
		}
	}

	/** Connected components of a cell mask, walked in sorted cell order. */
	void LabelledComponents(const TArray<uint8>& InSet, int32 Cols, int32 Rows, bool bUse8,
		TArray<TArray<int32>>& OutComps)
	{
		OutComps.Reset();
		const int32 N = Cols * Rows;
		TArray<uint8> Seen;
		Seen.Init(0, N);
		TArray<int32> Nbs;
		Nbs.Reserve(8);
		TArray<int32> Stack;
		for (int32 Start = 0; Start < N; ++Start)
		{
			if (!InSet[Start] || Seen[Start])
			{
				continue;
			}
			TArray<int32> Comp;
			Stack.Reset();
			Stack.Add(Start);
			Seen[Start] = 1;
			while (Stack.Num() > 0)
			{
				const int32 Cur = Stack.Pop();
				Comp.Add(Cur);
				if (bUse8) Neighbours8(Cur, Cols, Rows, Nbs);
				else Neighbours4(Cur, Cols, Rows, Nbs);
				for (int32 Nb : Nbs)
				{
					if (InSet[Nb] && !Seen[Nb])
					{
						Seen[Nb] = 1;
						Stack.Add(Nb);
					}
				}
			}
			Comp.Sort();
			OutComps.Add(MoveTemp(Comp));
		}
	}

	int32 LargestRectangleCells(const TArray<uint8>& Mask, int32 Cols, int32 Rows)
	{
		TArray<int32> Heights;
		Heights.Init(0, Cols);
		int32 Best = 0;
		for (int32 R = 0; R < Rows; ++R)
		{
			const int32 Base = R * Cols;
			for (int32 C = 0; C < Cols; ++C)
			{
				Heights[C] = Mask[Base + C] ? Heights[C] + 1 : 0;
			}
			TArray<TPair<int32, int32>> Stack;
			for (int32 I = 0; I <= Cols; ++I)
			{
				const int32 H = I < Cols ? Heights[I] : 0;
				while (Stack.Num() > 0 && Stack.Last().Value > H)
				{
					const TPair<int32, int32> Top = Stack.Pop();
					const int32 Area = Top.Value * (I - Top.Key);
					if (Area > Best)
					{
						Best = Area;
					}
				}
				Stack.Emplace(I, H);
			}
		}
		return Best;
	}

	// priority queue entries matching Python heapq tuple orders
	struct FHeapDblInt
	{
		double A = 0.0;
		int32 B = 0;
	};
	struct FHeapDblIntGreater
	{
		bool operator()(const FHeapDblInt& X, const FHeapDblInt& Y) const
		{
			if (X.A != Y.A)
			{
				return X.A > Y.A;
			}
			return X.B > Y.B;
		}
	};

	// ------------------------------------------------------------------ shared internal records

	struct FInternalLake
	{
		int32 CentreCell = 0;
		TArray<int32> Cells;
	};

	struct FInternalRiver
	{
		TArray<int32> Path;
		TArray<int32> Cells;
		double WidthM = 0.0;
		double WidthDownstreamM = 0.0;
		FString Mouth;
		int32 SourceCell = 0;
		/** The curve the water runs along, world metres. */
		TArray<FVector2D> Line;
	};

	struct FInternalDistrict
	{
		FString Type;
		TArray<int32> Cells;
		bool bHasSeedCell = false;
		int32 SeedCell = -1;
		FVector2D Centre = FVector2D::ZeroVector;
		double AreaKm2 = 0.0;
		double SharePct = 0.0;
		double TargetSharePct = 0.0;
	};

	struct FInternalSettlement
	{
		FString Id;
		FString Name;
		FString Type;
		int32 CentreCell = -1;
		TArray<int32> Cells;
		double AreaTarget = 0.0;
		double AreaActual = 0.0;
		double RadiusM = 0.0;
		int32 PSeq = 0;
		FVector2D Centre = FVector2D::ZeroVector;
		TArray<FInternalDistrict> Districts;
		bool bIsLargest = false;
		int32 Rank = -1;
		int32 DistrictFallbackCells = 0;
	};

	struct FInternalFarm
	{
		TArray<int32> RectCells;
		TArray<int32> Cells;
		bool bHasCluster = false;
		int32 Cluster = -1;
		FString Kind;
		TArray<FVector2D> Polygon;
		double RowAngleDeg = 0.0;
		bool bHasFarmstead = false;
		int32 FarmsteadCell = -1;
	};

	struct FInternalRoad
	{
		FString Id;
		FString Class;
		FString Label;
		TArray<FVector2D> Polyline;
		TArray<int32> Cells;
		double WidthM = 0.0;
		TArray<FVector2D> Bridges;
	};

	struct FInternalBridge
	{
		int32 AtCell = 0;
		TArray<int32> CrossesCells;
		FString RoadId;
	};

	struct FInternalPoi
	{
		FString Id;
		FString Type;
		FString Label;
		FString Name;
		FVector2D At = FVector2D::ZeroVector;
		int32 Cell = 0;
		bool bHasSettlement = false;
		FString Settlement;
		bool bHasSettlementId = false;
		FString SettlementId;
		bool bHasCrossesCell = false;
		int32 CrossesCell = -1;
		bool bHasCrossesCells = false;
		TArray<int32> CrossesCells;
		bool bHasRoadId = false;
		FString RoadId;
		bool bHasRoadClass = false;
		FString RoadClass;
		bool bHasOnRiverCell = false;
		int32 OnRiverCell = -1;
	};

	struct FValueNoise
	{
		int32 GX = 1;
		int32 GY = 1;
		TArray<double> Grid;

		FValueNoise(FMAPyRandom& Rng, int32 InGx, int32 InGy)
			: GX(InGx), GY(InGy)
		{
			Grid.SetNum(GX * GY);
			for (int32 Y = 0; Y < GY; ++Y)
			{
				for (int32 X = 0; X < GX; ++X)
				{
					Grid[Y * GX + X] = Rng.Random();
				}
			}
		}

		double Sample(double U, double V) const
		{
			const double X = ClampD(U, 0.0, 1.0) * (GX - 1);
			const double Y = ClampD(V, 0.0, 1.0) * (GY - 1);
			const int32 X0 = (int32)std::floor(X);
			const int32 Y0 = (int32)std::floor(Y);
			const int32 X1 = FMath::Min(X0 + 1, GX - 1);
			const int32 Y1 = FMath::Min(Y0 + 1, GY - 1);
			const double FX = X - X0;
			const double FY = Y - Y0;
			const double SX = FX * FX * (3.0 - 2.0 * FX);
			const double SY = FY * FY * (3.0 - 2.0 * FY);
			const double A = Grid[Y0 * GX + X0] * (1 - SX) + Grid[Y0 * GX + X1] * SX;
			const double B = Grid[Y1 * GX + X0] * (1 - SX) + Grid[Y1 * GX + X1] * SX;
			return A * (1 - SY) + B * SY;
		}
	};

	// ------------------------------------------------------------------ coast statistics helpers

	struct FCoastStats
	{
		double RangeCells = 0.0;
		double StdCells = 0.0;
		double MeanCells = 0.0;
		int32 MaxCells = 0;
		int32 Count = 0;
	};

	void SeaDepthProfiles(const TArray<uint8>& Sea, int32 Cols, int32 Rows, const TArray<FString>& Edges,
		TArray<TPair<FString, TArray<int32>>>& OutProfiles)
	{
		OutProfiles.Reset();
		auto InEdges = [&](const TCHAR* Name) -> bool
		{
			for (const FString& E : Edges)
			{
				if (E == Name) return true;
			}
			return false;
		};
		if (InEdges(TEXT("north")))
		{
			TArray<int32> Prof;
			Prof.SetNum(Cols);
			for (int32 C = 0; C < Cols; ++C)
			{
				int32 V = Rows;
				for (int32 R = 0; R < Rows; ++R)
				{
					if (!Sea[IdxOf(C, R, Cols)])
					{
						V = R;
						break;
					}
				}
				Prof[C] = V;
			}
			OutProfiles.Emplace(TEXT("north"), MoveTemp(Prof));
		}
		if (InEdges(TEXT("south")))
		{
			TArray<int32> Prof;
			Prof.SetNum(Cols);
			for (int32 C = 0; C < Cols; ++C)
			{
				int32 V = Rows;
				for (int32 K = 0; K < Rows; ++K)
				{
					if (!Sea[IdxOf(C, Rows - 1 - K, Cols)])
					{
						V = K;
						break;
					}
				}
				Prof[C] = V;
			}
			OutProfiles.Emplace(TEXT("south"), MoveTemp(Prof));
		}
		if (InEdges(TEXT("west")))
		{
			TArray<int32> Prof;
			Prof.SetNum(Rows);
			for (int32 R = 0; R < Rows; ++R)
			{
				int32 V = Cols;
				for (int32 C = 0; C < Cols; ++C)
				{
					if (!Sea[IdxOf(C, R, Cols)])
					{
						V = C;
						break;
					}
				}
				Prof[R] = V;
			}
			OutProfiles.Emplace(TEXT("west"), MoveTemp(Prof));
		}
		if (InEdges(TEXT("east")))
		{
			TArray<int32> Prof;
			Prof.SetNum(Rows);
			for (int32 R = 0; R < Rows; ++R)
			{
				int32 V = Cols;
				for (int32 K = 0; K < Cols; ++K)
				{
					if (!Sea[IdxOf(Cols - 1 - K, R, Cols)])
					{
						V = K;
						break;
					}
				}
				Prof[R] = V;
			}
			OutProfiles.Emplace(TEXT("east"), MoveTemp(Prof));
		}
	}

	FCoastStats CoastDepthStats(const TArray<uint8>& Sea, int32 Cols, int32 Rows, const TArray<FString>& Edges, int32 CellM = 50)
	{
		TArray<TPair<FString, TArray<int32>>> Profiles;
		SeaDepthProfiles(Sea, Cols, Rows, Edges, Profiles);
		const int32 EdgeCount = Edges.Num();
		const int32 Exclude = EdgeCount == 2 ? RoundInt(2400.0 / CellM) : 0;
		auto Has = [&](const TCHAR* Name) -> bool
		{
			for (const FString& E : Edges)
			{
				if (E == Name) return true;
			}
			return false;
		};
		TArray<int32> Depths;
		for (const TPair<FString, TArray<int32>>& Pair : Profiles)
		{
			const TArray<int32>& Prof = Pair.Value;
			int32 Start = 0;
			int32 End = Prof.Num();
			if (Exclude && EdgeCount == 2)
			{
				if (Pair.Key == TEXT("north") || Pair.Key == TEXT("south"))
				{
					if (Has(TEXT("west"))) Start = Exclude;
					else End = Prof.Num() - Exclude;
				}
				else
				{
					if (Has(TEXT("north"))) Start = Exclude;
					else End = Prof.Num() - Exclude;
				}
			}
			for (int32 I = Start; I < End; ++I)
			{
				Depths.Add(Prof[I]);
			}
		}
		int32 MaxCells = Depths.Num() > 0 ? Depths[0] : 0;
		for (int32 D : Depths)
		{
			MaxCells = FMath::Max(MaxCells, D);
		}
		if (EdgeCount == 2)
		{
			const bool bN = Has(TEXT("north"));
			const bool bS = Has(TEXT("south"));
			const bool bW = Has(TEXT("west"));
			const bool bE = Has(TEXT("east"));
			auto CornerDiag = [&](int32 CX, int32 CY, int32 DX, int32 DY)
			{
				int32 T = 0;
				while (CX + DX * T >= 0 && CX + DX * T < Cols && CY + DY * T >= 0 && CY + DY * T < Rows
					&& Sea[IdxOf(CX + DX * T, CY + DY * T, Cols)])
				{
					++T;
				}
				MaxCells = FMath::Max(MaxCells, T);
			};
			if (bN && bW) CornerDiag(0, 0, 1, 1);
			if (bN && bE) CornerDiag(Cols - 1, 0, -1, 1);
			if (bS && bW) CornerDiag(0, Rows - 1, 1, -1);
			if (bS && bE) CornerDiag(Cols - 1, Rows - 1, -1, -1);
		}
		FCoastStats Stats;
		Stats.MaxCells = MaxCells;
		Stats.Count = Depths.Num();
		if (Depths.Num() == 0)
		{
			Stats.RangeCells = 0.0;
			Stats.StdCells = 0.0;
			Stats.MeanCells = 0.0;
			return Stats;
		}
		double Sum = 0.0;
		int32 MinD = Depths[0];
		for (int32 D : Depths)
		{
			Sum += (double)D;
			MinD = FMath::Min(MinD, D);
		}
		const double Mean = Sum / Depths.Num();
		double Var = 0.0;
		for (int32 D : Depths)
		{
			const double Diff = (double)D - Mean;
			Var += Diff * Diff;
		}
		Var /= Depths.Num();
		Stats.RangeCells = (double)(MaxCells - MinD);
		// Range is max(depths) - min(depths), not max_cells (which includes the corner diagonal).
		int32 MaxD = Depths[0];
		for (int32 D : Depths)
		{
			MaxD = FMath::Max(MaxD, D);
		}
		Stats.RangeCells = (double)(MaxD - MinD);
		Stats.StdCells = std::sqrt(Var);
		Stats.MeanCells = Mean;
		return Stats;
	}

	double CornerTurnMax(const TArray<uint8>& Mask, int32 Cols, int32 Rows, const TArray<FString>& Edges,
		int32 Window = 12, int32 BoxCells = 80)
	{
		auto Has = [&](const TCHAR* Name) -> bool
		{
			for (const FString& E : Edges)
			{
				if (E == Name) return true;
			}
			return false;
		};
		TArray<FGridPoint> Corners;
		const bool bN = Has(TEXT("north"));
		const bool bS = Has(TEXT("south"));
		const bool bW = Has(TEXT("west"));
		const bool bE = Has(TEXT("east"));
		if (bN && bW) Corners.Add({0, 0});
		if (bN && bE) Corners.Add({Cols, 0});
		if (bS && bW) Corners.Add({0, Rows});
		if (bS && bE) Corners.Add({Cols, Rows});
		if (Corners.Num() == 0)
		{
			return 0.0;
		}
		double Best = 0.0;
		TArray<FTraceResult> Loops;
		TraceBoundaryLoops(Mask, Cols, Rows, false, Loops);
		for (const FTraceResult& Loop : Loops)
		{
			const TArray<FGridPoint>& Lp = Loop.Pts;
			const int32 Nn = Lp.Num();
			if (Nn < 2 * Window + 1)
			{
				continue;
			}
			for (int32 I = 0; I < Nn; ++I)
			{
				const FGridPoint& P = Lp[I];
				if (!(0 < P.X && P.X < Cols && 0 < P.Y && P.Y < Rows))
				{
					continue;
				}
				bool bInCorner = false;
				for (const FGridPoint& C : Corners)
				{
					if (std::hypot((double)(P.X - C.X), (double)(P.Y - C.Y)) <= (double)BoxCells)
					{
						bInCorner = true;
						break;
					}
				}
				if (!bInCorner)
				{
					continue;
				}
				const FGridPoint& A = Lp[(I - Window + Nn * 8) % Nn];
				const FGridPoint& C = Lp[(I + Window) % Nn];
				if (!(0 < A.X && A.X < Cols && 0 < A.Y && A.Y < Rows && 0 < C.X && C.X < Cols && 0 < C.Y && C.Y < Rows))
				{
					continue;
				}
				const double V1X = (double)(P.X - A.X), V1Y = (double)(P.Y - A.Y);
				const double V2X = (double)(C.X - P.X), V2Y = (double)(C.Y - P.Y);
				const double N1 = std::hypot(V1X, V1Y);
				const double N2 = std::hypot(V2X, V2Y);
				if (N1 == 0.0 || N2 == 0.0)
				{
					continue;
				}
				const double CosV = ClampD((V1X * V2X + V1Y * V2Y) / (N1 * N2), -1.0, 1.0);
				const double Ang = Degrees(std::acos(CosV));
				if (Ang > Best)
				{
					Best = Ang;
				}
			}
		}
		return Best;
	}

	int32 MaxStraightRunCells(const TArray<uint8>& Mask, int32 Cols, int32 Rows)
	{
		int32 Best = 0;
		TArray<FTraceResult> Loops;
		TraceBoundaryLoops(Mask, Cols, Rows, false, Loops);
		for (const FTraceResult& Loop0 : Loops)
		{
			const TArray<FGridPoint>& Lp0 = Loop0.Pts;
			const int32 Nn0 = Lp0.Num();
			TArray<FGridPoint> Lp = Lp0;
			for (int32 I0 = 0; I0 < Nn0; ++I0)
			{
				const FGridPoint& A = Lp0[(I0 - 1 + Nn0) % Nn0];
				const FGridPoint& B = Lp0[I0];
				const FGridPoint& D = Lp0[(I0 + 1) % Nn0];
				if ((B.X - A.X) != (D.X - B.X) || (B.Y - A.Y) != (D.Y - B.Y))
				{
					Lp.Reset();
					for (int32 K = 0; K < Nn0; ++K)
					{
						Lp.Add(Lp0[(I0 + K) % Nn0]);
					}
					break;
				}
			}
			const int32 Nn = Lp.Num();
			int32 Run = 0;
			bool bHasDir = false;
			int32 DirX = 0, DirY = 0;
			for (int32 I = 0; I < Nn; ++I)
			{
				const FGridPoint& A = Lp[I];
				const FGridPoint& B = Lp[(I + 1) % Nn];
				if ((A.X == B.X && (A.X == 0 || A.X == Cols)) || (A.Y == B.Y && (A.Y == 0 || A.Y == Rows)))
				{
					Run = 0;
					bHasDir = false;
					continue;
				}
				const int32 Dx = B.X - A.X, Dy = B.Y - A.Y;
				if (bHasDir && Dx == DirX && Dy == DirY)
				{
					++Run;
				}
				else
				{
					bHasDir = true;
					DirX = Dx;
					DirY = Dy;
					Run = 1;
				}
				if (Run > Best)
				{
					Best = Run;
				}
			}
		}
		return Best;
	}

	FString MakeName(FMAPyRandom& Rng, TArray<FString>& Taken)
	{
		for (int32 I = 0; I < 40; ++I)
		{
			const FString A = NameStarts[Rng.ChoiceIndex(UE_ARRAY_COUNT(NameStarts))];
			const FString B = NameMids[Rng.ChoiceIndex(UE_ARRAY_COUNT(NameMids))];
			const FString C = NameEnds[Rng.ChoiceIndex(UE_ARRAY_COUNT(NameEnds))];
			const FString Name = A + B + C;
			if (!Taken.Contains(Name))
			{
				Taken.Add(Name);
				return Name;
			}
		}
		const FString A = NameStarts[Rng.ChoiceIndex(UE_ARRAY_COUNT(NameStarts))];
		const FString B = NameEnds[Rng.ChoiceIndex(UE_ARRAY_COUNT(NameEnds))];
		const FString Name = A + B + FString::FromInt((int32)Rng.RandInt(2, 9));
		Taken.Add(Name);
		return Name;
	}

	bool NeedsHasBiggerTown(const FOrderedJsonValue* Cfg)
	{
		return ContainsString(JGet(Cfg, TEXT("needs")), TEXT("bigger_town"));
	}

	class FWorldRoller
	{
	public:
		FWorldRoller(int32 InSeed, const FOrderedJsonValue& InRules) : Seed(InSeed), Rules(&InRules) {}

		bool Roll(FMAWorldRollResult& OutResult, FString& OutError);

	private:
		int32 Seed = 0;
		const FOrderedJsonValue* Rules = nullptr;
		int32 CellM = 50;
		int32 Cols = 0;
		int32 Rows = 0;
		int32 N = 0;
		TArray<FString> Clamped;

		FMAPyRandom Stream(int32 Salt) const
		{
			const int64 V = (((int64)(Seed + 1) * 1000003LL + (int64)Salt * 2654435761LL) & 0xFFFFFFFFLL);
			return FMAPyRandom(V);
		}
		const FOrderedJsonValue* R(const TCHAR* Key) const { return JGet(Rules, Key); }

		void BuildHeights(FMAPyRandom& Rng, TArray<double>& OutHeights, FMAWorldMountain& OutMountains);
		void BuildSea(FMAPyRandom& Rng, TArray<uint8>& Sea, TArray<uint8>& Coast, TArray<uint8>& Beach, TArray<FString>& Edges);
		void BuildLakes(FMAPyRandom& Rng, const TArray<uint8>& Sea, TArray<uint8>& Lake, TArray<FInternalLake>& Lakes);
		void PriorityFlood(const TArray<int32>& Heights, const TArray<uint8>& Sea, const TArray<uint8>& Lake,
			TArray<double>& Filled, TArray<int32>& Parent);
		bool WalkRiver(int32 Source, const TArray<double>& Filled, const TArray<int32>& Parent,
			const TArray<uint8>& Sea, const TArray<uint8>& Lake, FMAPyRandom& Rng, double Meander,
			const TArray<uint8>& Blocked, TArray<int32>& OutPath);
		void BuildRivers(FMAPyRandom& Rng, const TArray<int32>& Heights, const TArray<double>& Filled,
			const TArray<int32>& Parent, const TArray<uint8>& Sea, TArray<uint8>& Lake, TArray<FInternalLake>& Lakes,
			TArray<TCHAR>& WaterKind, TArray<FInternalRiver>& Rivers, TArray<uint8>& RiverMask);
		void ShapeRiver(int32 RiverIdx, const TArray<int32>& Course, double WidthM, double WidthDownM, const TArray<uint8>& Sea,
			const TArray<uint8>& Lake, const TArray<FInternalRiver>& Others, TArray<TCHAR>& WaterKind, TArray<uint8>& RiverMask,
			FInternalRiver& Out, FString& Mouth);
		void BuildForest(FMAPyRandom& Rng, const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind,
			TArray<uint8>& Forest, TArray<double>& Scores);
		void CleanupForest(TArray<uint8>& Forest, const TArray<TCHAR>& WaterKind,
			const TArray<uint8>* Protected, const TArray<double>* Scores);
		void PlaceSettlements(FMAPyRandom& Rng, const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind,
			const TArray<int32>& DistSea, const TArray<int32>& DistRiver, const TArray<int32>& Allowed,
			const TArray<int32>& Slopes, const TArray<uint8>& Forest, const TArray<FString>& Edges,
			TArray<FInternalSettlement>& Placed);
		void AssignDistricts(const TArray<int32>& /*unused*/, TArray<FInternalSettlement>& Placed,
			const TArray<int32>& DistSea, const TArray<uint8>& Forest, const TArray<uint8>& RiverMask);
		void BuildRoads(const TArray<FInternalSettlement>& Placed, const TArray<int32>& Heights,
			const TArray<TCHAR>& WaterKind, const TArray<uint8>& RiverMask,
			TArray<FInternalRoad>& Roads, TArray<FInternalBridge>& Bridges);
		void BuildFarms(FMAPyRandom& Rng, const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind,
			const TArray<uint8>& Forest, const TArray<int32>& Slopes, const TArray<int32>& DistSettlement,
			const TArray<int32>& DistRoadMain, const TArray<uint8>& SettlementMask, const FMAWorldMountain& Mountains,
			const TArray<FInternalSettlement>& Placed,
			const TArray<FInternalRoad>& Roads, TArray<FInternalFarm>& Fields, TArray<int32>& ClaimedField,
			int32& ClaimedCount, TArray<int32>& Eligible, double& ActualPct);
		void BuildPois(FMAPyRandom& Rng, const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind,
			const TArray<uint8>& Forest, const TArray<int32>& Slopes, const TArray<FInternalSettlement>& Placed,
			const TArray<FInternalRoad>& Roads, const TArray<FInternalBridge>& Bridges,
			const TArray<int32>& ClaimedField, const TArray<int32>& DistSettlement, const TArray<int32>& DistRoadMain,
			const TArray<int32>& DistSea, const TArray<uint8>& RiverMask, const TArray<FInternalRiver>& Rivers,
			const TArray<int32>& LakeCells, TArray<FInternalPoi>& Pois);
		FMAWorldSummary BuildSummary(const TArray<FInternalSettlement>& Placed, const TArray<FInternalPoi>& Pois,
			const TArray<FInternalFarm>& Fields, const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind,
			const TArray<uint8>& Forest, const TArray<FString>& Edges, const FMAWorldMountain& Mountains,
			const TArray<FInternalLake>& Lakes, const TArray<FInternalRiver>& Rivers,
			double FarmPctFlatOpen, int32 FarmEligibleCount);
		void ExportWorld(const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind, const TArray<uint8>& Forest,
			const TArray<uint8>& Sea, const TArray<uint8>& Coast, const TArray<uint8>& Beach,
			const TArray<FString>& Edges, const FMAWorldMountain& Mountains, const TArray<FInternalLake>& Lakes,
			const TArray<FInternalRiver>& Rivers, const TArray<FInternalSettlement>& Placed,
			const TArray<FInternalFarm>& Fields, const TArray<FInternalPoi>& Pois, const TArray<FInternalRoad>& Roads,
			const TArray<FInternalBridge>& Bridges, double FarmPctFlatOpen, int32 FarmEligibleCount,
			FMAWorldRollResult& Out);
	};

	const FOrderedJsonValue* JArrElem(const FOrderedJsonValue* Obj, const TCHAR* Key, int32 Index)
	{
		const FOrderedJsonValue* Arr = JGet(Obj, Key);
		if (Arr && Arr->Type == FOrderedJsonValue::EType::Array && Index >= 0 && Index < Arr->Arr.Num())
		{
			return Arr->Arr[Index].Get();
		}
		return nullptr;
	}

	double JArrD(const FOrderedJsonValue* Obj, const TCHAR* Key, int32 Index, double Def = 0.0)
	{
		const FOrderedJsonValue* V = JArrElem(Obj, Key, Index);
		return IsNum(V) ? AsD(V, Def) : Def;
	}

	int32 JArrI(const FOrderedJsonValue* Obj, const TCHAR* Key, int32 Index, int32 Def = 0)
	{
		const FOrderedJsonValue* V = JArrElem(Obj, Key, Index);
		return IsNum(V) ? AsI(V, Def) : Def;
	}

	TArray<FString> JArrStrings(const FOrderedJsonValue* Arr)
	{
		TArray<FString> Out;
		for (const TUniquePtr<FOrderedJsonValue>& V : JArr(Arr))
		{
			if (V->Type == FOrderedJsonValue::EType::String)
			{
				Out.Add(V->StrVal);
			}
		}
		return Out;
	}

	// ------------------------------------------------------------------ FWorldRoller: terrain, sea, lakes

	void FWorldRoller::BuildHeights(FMAPyRandom& Rng, TArray<double>& OutHeights, FMAWorldMountain& OutMountains)
	{
		const FOrderedJsonValue* Terr = R(TEXT("terrain"));
		struct FNoiseOct
		{
			FValueNoise Noise;
			double Amp = 0.0;
			FNoiseOct(FMAPyRandom& InRng, int32 Cells, double InAmp) : Noise(InRng, Cells, Cells), Amp(InAmp) {}
		};
		TArray<FNoiseOct> Octaves;
		double TotalAmp = 0.0;
		const TArray<TUniquePtr<FOrderedJsonValue>>& RawOctaves = JArr(JGet(Terr, TEXT("octaves")));
		int32 OctIdx = 0;
		for (const TUniquePtr<FOrderedJsonValue>& Oc : RawOctaves)
		{
			if (Oc->Type != FOrderedJsonValue::EType::Object)
			{
				continue;
			}
			FMAPyRandom OctRng = Stream(100 + OctIdx);
			const int32 Cells = JGetI(Oc.Get(), TEXT("cells"), 9);
			const double Amp = JGetD(Oc.Get(), TEXT("amp"), 0.0);
			Octaves.Emplace(OctRng, Cells, Amp);
			TotalAmp += (Amp != 0.0 ? Amp : 1.0);
			++OctIdx;
		}
		FMAPyRandom RidgeRng = Stream(140);
		FValueNoise Ridge(RidgeRng, 25, 25);
		FMAPyRandom HillsRng = Stream(141);
		FValueNoise HillsNoise(HillsRng, 13, 13);

		const double BaseLo = JArrD(Terr, TEXT("base_height_m"), 0, 5.0);
		const double BaseHi = JArrD(Terr, TEXT("base_height_m"), 1, 60.0);
		const double HillMax = Rng.Uniform(JArrD(Terr, TEXT("hill_height_m"), 0, 40.0), JArrD(Terr, TEXT("hill_height_m"), 1, 160.0));
		OutMountains = FMAWorldMountain();
		FString Side;
		double Extent = 0.0;
		double MHeight = 0.0;
		if (Rng.Random() < JGetD(Terr, TEXT("mountain_chance"), 0.6))
		{
			OutMountains.bPresent = true;
			const TArray<FString> Sides = JArrStrings(JGet(Terr, TEXT("mountain_side")));
			Side = Sides.Num() > 0 ? Sides[Rng.ChoiceIndex(Sides.Num())] : FString();
			const double Ext0 = JArrD(Terr, TEXT("mountain_extent"), 0, 0.3);
			const double Ext1 = JArrD(Terr, TEXT("mountain_extent"), 1, 0.55);
			Extent = Rng.Uniform(Ext0, Ext1);
			const double Mh0 = JArrD(Terr, TEXT("mountain_height_m"), 0, 250.0);
			const double Mh1 = JArrD(Terr, TEXT("mountain_height_m"), 1, 700.0);
			MHeight = Rng.Uniform(Mh0, Mh1);
			OutMountains.bHasSide = true;
			OutMountains.Side = Side;
			OutMountains.Extent = R2(Extent);
			OutMountains.HeightM = R2(MHeight);
		}

		auto Ramp = [&](double U, double V) -> double
		{
			if (!OutMountains.bPresent)
			{
				return 0.0;
			}
			double P = 0.0;
			if (Side == TEXT("E")) P = U;
			else if (Side == TEXT("W")) P = 1 - U;
			else if (Side == TEXT("S")) P = V;
			else if (Side == TEXT("N")) P = 1 - V;
			else if (Side == TEXT("NE")) P = (U + (1 - V)) / 2;
			else if (Side == TEXT("NW")) P = ((1 - U) + (1 - V)) / 2;
			else if (Side == TEXT("SE")) P = (U + V) / 2;
			else if (Side == TEXT("SW")) P = ((1 - U) + V) / 2;
			const double T = ClampD((P - (1 - Extent)) / FMath::Max(Extent, 1e-6), 0.0, 1.0);
			const double Smooth = T * T * (3 - 2 * T);
			return MHeight * Smooth * (0.65 + 0.5 * Ridge.Sample(U, V));
		};

		OutHeights.Reset();
		OutHeights.Reserve(N);
		for (int32 RRow = 0; RRow < Rows; ++RRow)
		{
			const double V = (double)RRow / (double)FMath::Max(Rows - 1, 1);
			for (int32 C = 0; C < Cols; ++C)
			{
				const double U = (double)C / (double)FMath::Max(Cols - 1, 1);
				double Noise = 0.0;
				for (const FNoiseOct& Oct : Octaves)
				{
					Noise += Oct.Noise.Sample(U, V) * Oct.Amp;
				}
				Noise /= TotalAmp;
				double H = BaseLo + Noise * (BaseHi - BaseLo);
				const double HS = HillsNoise.Sample(U, V);
				H += (HS * HS) * HillMax;
				H += Ramp(U, V);
				OutHeights.Add(H);
			}
		}
	}

	void FWorldRoller::BuildSea(FMAPyRandom& Rng, TArray<uint8>& Sea, TArray<uint8>& Coast, TArray<uint8>& Beach,
		TArray<FString>& Edges)
	{
		const FOrderedJsonValue* Water = R(TEXT("water"));
		Sea.Init(0, N);
		Coast.Init(0, N);
		Beach.Init(0, N);
		Edges.Reset();
		if (Rng.Random() >= JGetD(Water, TEXT("sea_chance"), 0.55))
		{
			return;
		}
		const FString Canon[4] = {TEXT("north"), TEXT("south"), TEXT("west"), TEXT("east")};
		int32 K = Rng.RandInt(JArrI(Water, TEXT("sea_edge_count"), 0, 1), JArrI(Water, TEXT("sea_edge_count"), 1, 2));
		K = ClampI(K, 0, 2);
		bool bChosen[4] = {false, false, false, false};
		if (K == 2)
		{
			const int32 Pairs[4][2] = {{0, 2}, {0, 3}, {1, 2}, {1, 3}};
			const int32 Pick = Rng.ChoiceIndex(4);
			bChosen[Pairs[Pick][0]] = true;
			bChosen[Pairs[Pick][1]] = true;
		}
		else if (K == 1)
		{
			const int32 Pick = Rng.ChoiceIndex(4);
			bChosen[Pick] = true;
		}
		for (int32 I = 0; I < 4; ++I)
		{
			if (bChosen[I])
			{
				Edges.Add(Canon[I]);
			}
		}
		if (Edges.Num() == 0)
		{
			return;
		}
		auto HasEdge = [&](const FString& Name) -> bool { return Edges.Contains(Name); };

		const double SeaPctRoll = Rng.Uniform(JArrD(Water, TEXT("sea_fraction_pct"), 0, 10.0), JArrD(Water, TEXT("sea_fraction_pct"), 1, 45.0));
		const int32 TargetCells = FMath::Max(1, RoundInt(SeaPctRoll / 100.0 * (double)N));

		const double TwoPi = 2.0 * Pi;
		struct FSeaField
		{
			FString Edge;
			int32 Dim = 1;
			double Ph1 = 0.0;
			double Ph2 = 0.0;
			double Sample(int32 S) const
			{
				const double U = (S + 0.5) / Dim;
				double Sum = 0.0;
				Sum += 0.65 * std::sin(((TwoPi * 1) * U) + Ph1);
				Sum += 0.35 * std::sin(((TwoPi * 2) * U) + Ph2);
				return Sum;
			}
		};
		TArray<FSeaField> Fields;
		for (const FString& E : Edges)
		{
			const int32 Dim = (E == TEXT("north") || E == TEXT("south")) ? Cols : Rows;
			FSeaField F;
			F.Edge = E;
			F.Dim = Dim;
			F.Ph1 = Rng.Uniform(0.0, TwoPi);
			F.Ph2 = Rng.Uniform(0.0, TwoPi);
			Fields.Add(F);
		}
		auto FieldOf = [&](const FString& E) -> const FSeaField*
		{
			for (const FSeaField& F : Fields)
			{
				if (F.Edge == E) return &F;
			}
			return nullptr;
		};

		const FString BayEdge = Edges[0];
		const int32 BayDim = (BayEdge == TEXT("north") || BayEdge == TEXT("south")) ? Cols : Rows;
		const double BayW = 22.0;
		int32 BayS = BayDim / 2;

		const bool bHasCorner = Edges.Num() == 2;
		FString HEdge, VEdge;
		int32 HCornerS = 0, VCornerS = 0;
		if (bHasCorner)
		{
			const bool bWestSide = HasEdge(TEXT("west"));
			const bool bNorthSide = HasEdge(TEXT("north"));
			HEdge = bNorthSide ? TEXT("north") : TEXT("south");
			VEdge = bWestSide ? TEXT("west") : TEXT("east");
			HCornerS = bWestSide ? 0 : Cols - 1;
			VCornerS = bNorthSide ? 0 : Rows - 1;
		}
		auto CornerSOf = [&](const FString& E, int32& Out) -> bool
		{
			if (!bHasCorner) return false;
			if (E == HEdge) { Out = HCornerS; return true; }
			if (E == VEdge) { Out = VCornerS; return true; }
			return false;
		};
		int32 BayLo = BayDim / 4;
		int32 BayHi = BayDim - BayDim / 4;
		if (bHasCorner && (BayEdge == HEdge || BayEdge == VEdge))
		{
			int32 CornerS = 0;
			CornerSOf(BayEdge, CornerS);
			if (CornerS == 0)
			{
				BayLo = FMath::Max(BayLo, 95);
			}
			else
			{
				BayHi = FMath::Min(BayHi, BayDim - 1 - 95);
			}
		}
		if (BayLo > BayHi)
		{
			BayLo = BayDim / 4;
			BayHi = BayDim - BayDim / 4;
		}
		BayS = (int32)Rng.RandInt(BayLo, BayHi);

		auto CleanSea = [&](TArray<uint8>& Mask)
		{
			TArray<uint8> SeaSet;
			SeaSet.Init(0, N);
			for (int32 I = 0; I < N; ++I)
			{
				SeaSet[I] = Mask[I] ? 1 : 0;
			}
			TArray<TArray<int32>> Comps;
			LabelledComponents(SeaSet, Cols, Rows, false, Comps);
			for (const TArray<int32>& Comp : Comps)
			{
				bool bTouches = false;
				for (int32 Cell : Comp)
				{
					int32 C = 0, Rr = 0;
					ColRow(Cell, Cols, C, Rr);
					if ((HasEdge(TEXT("north")) && Rr == 0) || (HasEdge(TEXT("south")) && Rr == Rows - 1)
						|| (HasEdge(TEXT("west")) && C == 0) || (HasEdge(TEXT("east")) && C == Cols - 1))
					{
						bTouches = true;
						break;
					}
				}
				if (!bTouches)
				{
					for (int32 Cell : Comp)
					{
						Mask[Cell] = 0;
					}
				}
			}
			const int32 MaxIsland = RoundInt(JGetD(Water, TEXT("sea_max_island_km2"), 0.2) * 1e6 / ((double)CellM * (double)CellM));
			TArray<uint8> LandSet;
			LandSet.Init(0, N);
			for (int32 I = 0; I < N; ++I)
			{
				LandSet[I] = Mask[I] ? 0 : 1;
			}
			LabelledComponents(LandSet, Cols, Rows, false, Comps);
			for (const TArray<int32>& Comp : Comps)
			{
				if (Comp.Num() >= MaxIsland)
				{
					continue;
				}
				bool bTouches = false;
				for (int32 Cell : Comp)
				{
					int32 C = 0, Rr = 0;
					ColRow(Cell, Cols, C, Rr);
					if (C == 0 || C == Cols - 1 || Rr == 0 || Rr == Rows - 1)
					{
						bTouches = true;
						break;
					}
				}
				if (!bTouches)
				{
					for (int32 Cell : Comp)
					{
						Mask[Cell] = 1;
					}
				}
			}
		};

		int32 EdgeLenTotal = 0;
		for (const FString& E : Edges)
		{
			EdgeLenTotal += (E == TEXT("north") || E == TEXT("south")) ? Cols : Rows;
		}
		const double Mean0 = (double)TargetCells / (double)FMath::Max(EdgeLenTotal, 1);
		const double Amp0 = 0.42 * Mean0 + 8.0;
		const double MinBayM = JGetD(Water, TEXT("sea_deepest_bay_min_m"), 2000.0);
		const double MinRangeM = JGetD(Water, TEXT("coast_min_depth_range_m"), 900.0);
		const double MinStdM = JGetD(Water, TEXT("coast_min_depth_std_m"), 250.0);
		const double DesiredRangeM = FMath::Max(MinRangeM, JGetD(Water, TEXT("sea_shore_range_to_mean"), 0.75) * Mean0 * CellM);
		const double SoftK = 0.07;
		TArray<uint8> Best;
		bool bHasBest = false;

		for (int32 Attempt = 0; Attempt < 10; ++Attempt)
		{
			const double Amp = Amp0 * std::pow(1.2, (double)Attempt);
			const double BayPeak = Attempt * 9.0;
			const double CornerW = ClampD(1.2 * Amp, 28.0, 44.0);
			const double CornerPeak = 1.15 * CornerW;

			auto DepthE = [&](const FString& E, int32 S) -> double
			{
				const FSeaField* F = FieldOf(E);
				double V = Amp * (F ? F->Sample(S) : 0.0);
				int32 CS = 0;
				if (CornerSOf(E, CS))
				{
					const double T = ((double)S - CS) / CornerW;
					V += CornerPeak * std::exp(-(T * T));
				}
				if (E == BayEdge && BayPeak != 0.0)
				{
					const double T = ((double)S - BayS) / BayW;
					V += BayPeak * std::exp(-(T * T));
				}
				return V;
			};

			TArray<double> Scores;
			Scores.Init(0.0, N);
			for (int32 Rr = 0; Rr < Rows; ++Rr)
			{
				for (int32 C = 0; C < Cols; ++C)
				{
					double Vals[4];
					int32 VCount = 0;
					for (const FString& E : Edges)
					{
						double V = 0.0;
						if (E == TEXT("north")) V = DepthE(E, C) - Rr;
						else if (E == TEXT("south")) V = DepthE(E, C) - (Rows - 1 - Rr);
						else if (E == TEXT("west")) V = DepthE(E, Rr) - C;
						else V = DepthE(E, Rr) - (Cols - 1 - C);
						Vals[VCount++] = V;
					}
					double Combined = 0.0;
					if (bHasCorner)
					{
						double Mx = Vals[0];
						for (int32 I = 1; I < VCount; ++I) Mx = FMath::Max(Mx, Vals[I]);
						double Sum = 0.0;
						for (int32 I = 0; I < VCount; ++I) Sum += std::exp(0.035 * (Vals[I] - Mx));
						Combined = Mx + std::log(Sum) / 0.035;
					}
					else if (VCount > 1)
					{
						double Mx = Vals[0];
						for (int32 I = 1; I < VCount; ++I) Mx = FMath::Max(Mx, Vals[I]);
						double Sum = 0.0;
						for (int32 I = 0; I < VCount; ++I) Sum += std::exp(SoftK * (Vals[I] - Mx));
						Combined = Mx + std::log(Sum) / SoftK;
					}
					else
					{
						Combined = Vals[0];
					}
					Scores[IdxOf(C, Rr, Cols)] = Combined;
				}
			}
			TArray<int32> Order;
			Order.SetNum(N);
			for (int32 I = 0; I < N; ++I) Order[I] = I;
			std::stable_sort(Order.GetData(), Order.GetData() + N, [&](int32 A, int32 B)
			{
				if (Scores[A] != Scores[B]) return Scores[A] > Scores[B];
				return A < B;
			});
			TArray<uint8> Cand;
			Cand.Init(0, N);
			for (int32 K2 = 0; K2 < TargetCells && K2 < N; ++K2)
			{
				Cand[Order[K2]] = 1;
			}
			CleanSea(Cand);
			Best = Cand;
			bHasBest = true;
			const FCoastStats Stats = CoastDepthStats(Cand, Cols, Rows, Edges, CellM);
			const bool bWandered = (Stats.MaxCells * (double)CellM >= MinBayM
				&& Stats.RangeCells * CellM >= DesiredRangeM
				&& Stats.StdCells * CellM >= MinStdM);
			const bool bAbsurd = ((double)Stats.MaxCells > 0.62 * (double)FMath::Min(Cols, Rows)
				&& Stats.RangeCells * CellM >= MinRangeM
				&& Stats.MaxCells * (double)CellM >= MinBayM);
			if (bWandered || bAbsurd)
			{
				break;
			}
		}
		if (bHasBest)
		{
			Sea = Best;
		}

		if (bHasCorner)
		{
			const bool bWestSide = VEdge == TEXT("west");
			const bool bNorthSide = HEdge == TEXT("north");
			const double Sigma = FMath::Max(1.0, JGetD(Water, TEXT("sea_corner_smooth_sigma_m"), 400.0) / (double)CellM);
			const int32 Box = RoundInt(JGetD(Water, TEXT("sea_corner_box_m"), 4000.0) / (double)CellM);
			const int32 CLo = bWestSide ? 0 : Cols - 1 - Box;
			const int32 CHi = bWestSide ? Box : Cols - 1;
			const int32 RLo = bNorthSide ? 0 : Rows - 1 - Box;
			const int32 RHi = bNorthSide ? Box : Rows - 1;
			const int32 Rad = (int32)std::ceil(3.0 * Sigma);
			TArray<double> Kern;
			Kern.Reserve(2 * Rad + 1);
			for (int32 Kk = -Rad; Kk <= Rad; ++Kk)
			{
				const double Kd = (double)Kk;
				Kern.Add(std::exp(-(Kd * Kd) / ((2.0 * Sigma) * Sigma)));
			}
			double KSum = 0.0;
			for (double W : Kern) KSum += W;
			TArray<double> Tmp;
			Tmp.Init(0.0, N);
			const int32 R0 = FMath::Max(0, RLo - Rad);
			const int32 R1 = FMath::Min(Rows - 1, RHi + Rad);
			const int32 C0 = FMath::Max(0, CLo - Rad);
			const int32 C1 = FMath::Min(Cols - 1, CHi + Rad);
			for (int32 Rr = R0; Rr <= R1; ++Rr)
			{
				for (int32 C = C0; C <= C1; ++C)
				{
					double S = 0.0;
					for (int32 Ki = 0; Ki < Kern.Num(); ++Ki)
					{
						const int32 Cc = ClampI(C + Ki - Rad, 0, Cols - 1);
						S += Kern[Ki] * (Sea[IdxOf(Cc, Rr, Cols)] ? 1.0 : 0.0);
					}
					Tmp[IdxOf(C, Rr, Cols)] = S / KSum;
				}
			}
			TArray<uint8> Smoothed = Sea;
			for (int32 Rr = RLo; Rr <= RHi; ++Rr)
			{
				for (int32 C = CLo; C <= CHi; ++C)
				{
					if ((bWestSide && C == 0) || (!bWestSide && C == Cols - 1)) continue;
					if ((bNorthSide && Rr == 0) || (!bNorthSide && Rr == Rows - 1)) continue;
					double S = 0.0;
					for (int32 Ki = 0; Ki < Kern.Num(); ++Ki)
					{
						const int32 Rr2 = ClampI(Rr + Ki - Rad, 0, Rows - 1);
						S += Kern[Ki] * Tmp[IdxOf(C, Rr2, Cols)];
					}
					Smoothed[IdxOf(C, Rr, Cols)] = (S / KSum) >= 0.5 ? 1 : 0;
				}
			}
			Sea = Smoothed;
		}

		const int32 SegCells = FMath::Max(4, RoundInt(JGetD(Water, TEXT("beach_stretch_m"), 1200.0) / (double)CellM));
		TArray<TPair<FString, TArray<uint8>>> BeachSegs;
		for (const FString& E : Edges)
		{
			const int32 Dim = (E == TEXT("north") || E == TEXT("south")) ? Cols : Rows;
			const int32 NSeg = FMath::Max(1, (int32)std::ceil((double)Dim / (double)SegCells));
			TArray<uint8> Segs;
			Segs.Reserve(NSeg);
			for (int32 I = 0; I < NSeg; ++I)
			{
				Segs.Add(Rng.Random() < JGetD(Water, TEXT("beach_chance"), 0.35) ? 1 : 0);
			}
			BeachSegs.Emplace(E, MoveTemp(Segs));
		}
		TArray<int32> Nbs;
		Nbs.Reserve(4);
		for (int32 I = 0; I < N; ++I)
		{
			if (Sea[I])
			{
				continue;
			}
			bool bCoast = false;
			Neighbours4(I, Cols, Rows, Nbs);
			for (int32 Nb : Nbs)
			{
				if (Sea[Nb]) { bCoast = true; break; }
			}
			if (!bCoast)
			{
				continue;
			}
			Coast[I] = 1;
			int32 C = 0, Rr = 0;
			ColRow(I, Cols, C, Rr);
			int32 BestEdge = -1;
			int32 BestD = 0;
			int32 BestAlong = 0;
			for (int32 Ei = 0; Ei < Edges.Num(); ++Ei)
			{
				const FString& E = Edges[Ei];
				int32 D = 0, Along = 0;
				if (E == TEXT("north")) { D = Rr; Along = C; }
				else if (E == TEXT("south")) { D = Rows - 1 - Rr; Along = C; }
				else if (E == TEXT("west")) { D = C; Along = Rr; }
				else { D = Cols - 1 - C; Along = Rr; }
				if (BestEdge < 0 || D < BestD)
				{
					BestD = D;
					BestEdge = Ei;
					BestAlong = Along;
				}
			}
			if (BestEdge >= 0)
			{
				const TArray<uint8>& Segs = BeachSegs[BestEdge].Value;
				const int32 Seg = FMath::Min(TruncInt((double)BestAlong / (double)SegCells), Segs.Num() - 1);
				if (Segs[Seg])
				{
					Beach[I] = 1;
				}
			}
		}
		(void)HasEdge;
	}

	void FWorldRoller::BuildLakes(FMAPyRandom& Rng, const TArray<uint8>& Sea, TArray<uint8>& Lake,
		TArray<FInternalLake>& Lakes)
	{
		const FOrderedJsonValue* Water = R(TEXT("water"));
		Lake.Init(0, N);
		Lakes.Reset();
		const int32 Want = (int32)Rng.RandInt(JArrI(Water, TEXT("lake_count"), 0, 0), JArrI(Water, TEXT("lake_count"), 1, 3));
		TArray<int32> LandSorted;
		for (int32 I = 0; I < N; ++I)
		{
			if (!Sea[I]) LandSorted.Add(I);
		}
		for (int32 L = 0; L < Want; ++L)
		{
			const double Area = Rng.Uniform(JArrD(Water, TEXT("lake_area_km2"), 0, 0.08), JArrD(Water, TEXT("lake_area_km2"), 1, 0.9));
			const double Aspect = Rng.Uniform(0.6, 1.4);
			const double Rx = ClampD(std::sqrt(((Area * 1e6) / Pi) / Aspect) / (double)CellM, 1.5, 9.0);
			const double Ry = ClampD(Rx * Aspect, 1.5, 9.0);
			double Sector[12];
			for (int32 S = 0; S < 12; ++S)
			{
				Sector[S] = Rng.Uniform(0.72, 1.28);
			}
			TArray<int32> Order = LandSorted;
			Rng.Shuffle(Order);
			bool bPlaced = false;
			int32 CentreCell = 0;
			TArray<int32> Cells;
			const int32 Limit = FMath::Min(1200, Order.Num());
			for (int32 Oi = 0; Oi < Limit; ++Oi)
			{
				const int32 Cc = Order[Oi];
				int32 CC = 0, CR = 0;
				ColRow(Cc, Cols, CC, CR);
				if (!(3 <= CC && CC < Cols - 3 && 3 <= CR && CR < Rows - 3))
				{
					continue;
				}
				TArray<int32> CandCells;
				bool bOk = true;
				const int32 ReachC = (int32)std::ceil(Rx * 1.3) + 1;
				const int32 ReachR = (int32)std::ceil(Ry * 1.3) + 1;
				for (int32 Rr = CR - ReachR; Rr <= CR + ReachR; ++Rr)
				{
					for (int32 C = CC - ReachC; C <= CC + ReachC; ++C)
					{
						const double Ang = (std::atan2((double)(Rr - CR), (double)(C - CC)) + Pi) / (2 * Pi);
						const int32 Sect = TruncInt(Ang * 12.0) % 12;
						const double Xx = (double)(C - CC) / Rx;
						const double Yy = (double)(Rr - CR) / Ry;
						if (std::sqrt(Xx * Xx + Yy * Yy) <= Sector[Sect])
						{
							if (!(C >= 0 && C < Cols && Rr >= 0 && Rr < Rows))
							{
								bOk = false;
								break;
							}
							const int32 J = IdxOf(C, Rr, Cols);
							if (Sea[J] || Lake[J])
							{
								bOk = false;
								break;
							}
							CandCells.Add(J);
						}
					}
					if (!bOk) break;
				}
				if (bOk && CandCells.Num() >= 3)
				{
					bPlaced = true;
					CentreCell = Cc;
					Cells = MoveTemp(CandCells);
					break;
				}
			}
			if (!bPlaced)
			{
				continue;
			}
			for (int32 J : Cells)
			{
				Lake[J] = 1;
			}
			Cells.Sort();
			FInternalLake LakeRec;
			LakeRec.CentreCell = CentreCell;
			LakeRec.Cells = MoveTemp(Cells);
			Lakes.Add(MoveTemp(LakeRec));
		}
		if (Lakes.Num() < Want)
		{
			Clamped.Add(FString::Printf(TEXT("lake: placed %d of %d rolled"), Lakes.Num(), Want));
		}
	}

	void FWorldRoller::PriorityFlood(const TArray<int32>& Heights, const TArray<uint8>& Sea, const TArray<uint8>& Lake,
		TArray<double>& Filled, TArray<int32>& Parent)
	{
		Filled.Init(std::numeric_limits<double>::infinity(), N);
		Parent.Init(-1, N);
		std::priority_queue<FHeapDblInt, std::vector<FHeapDblInt>, FHeapDblIntGreater> Heap;
		bool bAnySea = false;
		for (int32 I = 0; I < N; ++I)
		{
			if (Sea[I]) { bAnySea = true; break; }
		}
		for (int32 I = 0; I < N; ++I)
		{
			int32 C = 0, Rr = 0;
			ColRow(I, Cols, C, Rr);
			const bool bOnEdge = C == 0 || C == Cols - 1 || Rr == 0 || Rr == Rows - 1;
			const bool bSink = Sea[I] || Lake[I] || (bOnEdge && !bAnySea);
			if (bSink)
			{
				Filled[I] = (double)Heights[I];
				Heap.push({Filled[I], I});
			}
		}
		TArray<uint8> Seen;
		Seen.SetNum(N);
		for (int32 I = 0; I < N; ++I) Seen[I] = Filled[I] < std::numeric_limits<double>::infinity() ? 1 : 0;
		TArray<int32> Nbs;
		Nbs.Reserve(4);
		while (!Heap.empty())
		{
			const FHeapDblInt Top = Heap.top();
			Heap.pop();
			const double F = Top.A;
			const int32 Cur = Top.B;
			if (F != Filled[Cur])
			{
				continue;
			}
			Neighbours4(Cur, Cols, Rows, Nbs);
			for (int32 Nb : Nbs)
			{
				if (!Seen[Nb])
				{
					Seen[Nb] = 1;
					const double Hn = (double)Heights[Nb];
					const double Fp = F + 0.05;
					Filled[Nb] = Hn > Fp ? Hn : Fp;
					Parent[Nb] = Cur;
					Heap.push({Filled[Nb], Nb});
				}
			}
		}
	}

	bool FWorldRoller::WalkRiver(int32 Source, const TArray<double>& Filled, const TArray<int32>& Parent,
		const TArray<uint8>& Sea, const TArray<uint8>& Lake, FMAPyRandom& Rng, double Meander,
		const TArray<uint8>& Blocked, TArray<int32>& OutPath)
	{
		bool bAnySea = false;
		for (int32 I = 0; I < N; ++I)
		{
			if (Sea[I]) { bAnySea = true; break; }
		}
		auto IsSink = [&](int32 I) -> bool
		{
			if (Sea[I] || Lake[I]) return true;
			if (!bAnySea)
			{
				int32 C = 0, Rr = 0;
				ColRow(I, Cols, C, Rr);
				if (C == 0 || C == Cols - 1 || Rr == 0 || Rr == Rows - 1) return true;
			}
			return false;
		};
		TArray<int32> Path;
		Path.Add(Source);
		TArray<uint8> Visited;
		Visited.Init(0, N);
		Visited[Source] = 1;
		int32 Cur = Source;
		bool bOk = false;
		TArray<int32> Nbs;
		Nbs.Reserve(8);
		struct FCand
		{
			double Noisy = 0.0;
			double Filled = 0.0;
			int32 Nb = 0;
		};
		TArray<FCand> Cands;
		Cands.Reserve(8);
		for (int32 Step = 0; Step < 1500; ++Step)
		{
			if (IsSink(Cur))
			{
				bOk = true;
				break;
			}
			Cands.Reset();
			Neighbours8(Cur, Cols, Rows, Nbs);
			for (int32 Nb : Nbs)
			{
				if (Visited[Nb] || Blocked[Nb])
				{
					continue;
				}
				FCand C;
				C.Noisy = Filled[Nb] + Rng.Uniform(0.0, Meander);
				C.Filled = Filled[Nb];
				C.Nb = Nb;
				Cands.Add(C);
			}
			int32 Nxt = -1;
			if (Cands.Num() > 0)
			{
				std::stable_sort(Cands.GetData(), Cands.GetData() + Cands.Num(), [](const FCand& A, const FCand& B)
				{
					if (A.Noisy != B.Noisy) return A.Noisy < B.Noisy;
					if (A.Filled != B.Filled) return A.Filled < B.Filled;
					return A.Nb < B.Nb;
				});
				if (Cands[0].Filled < Filled[Cur] - 1e-9)
				{
					Nxt = Cands[0].Nb;
				}
			}
			if (Nxt < 0)
			{
				const int32 P = Parent[Cur];
				if (P < 0 || Visited[P] || Blocked[P])
				{
					break;
				}
				Nxt = P;
			}
			Path.Add(Nxt);
			Visited[Nxt] = 1;
			Cur = Nxt;
		}
		if (!bOk || Path.Num() < 10)
		{
			Path.Reset();
			Path.Add(Source);
			Cur = Source;
			bOk = false;
			for (int32 Step = 0; Step < 3000; ++Step)
			{
				if (IsSink(Cur))
				{
					bOk = true;
					break;
				}
				const int32 P = Parent[Cur];
				if (P < 0 || Blocked[P] || Path.Contains(P))
				{
					break;
				}
				Path.Add(P);
				Cur = P;
			}
			if (!bOk || Path.Num() < 10)
			{
				return false;
			}
		}
		OutPath = MoveTemp(Path);
		return true;
	}

	void FWorldRoller::BuildRivers(FMAPyRandom& Rng, const TArray<int32>& Heights, const TArray<double>& Filled,
		const TArray<int32>& Parent, const TArray<uint8>& Sea, TArray<uint8>& Lake, TArray<FInternalLake>& Lakes,
		TArray<TCHAR>& WaterKind, TArray<FInternalRiver>& Rivers, TArray<uint8>& RiverMask)
	{
		const FOrderedJsonValue* Water = R(TEXT("water"));
		Rivers.Reset();
		RiverMask.Init(0, N);
		const int32 Want = (int32)Rng.RandInt(JArrI(Water, TEXT("river_count"), 0, 1), JArrI(Water, TEXT("river_count"), 1, 4));
		TArray<int32> Dry;
		for (int32 I = 0; I < N; ++I)
		{
			if (WaterKind[I] == TEXT('.')) Dry.Add(I);
		}
		if (Dry.Num() == 0)
		{
			if (Want)
			{
				Clamped.Add(TEXT("river: no dry land for sources"));
			}
			return;
		}
		TArray<double> DryHeights;
		DryHeights.Reserve(Dry.Num());
		for (int32 I : Dry) DryHeights.Add((double)Heights[I]);
		DryHeights.Sort();
		const double Thresh = Percentile(DryHeights, 0.65);
		TArray<int32> Sources;
		for (int32 I : Dry)
		{
			if ((double)Heights[I] >= Thresh) Sources.Add(I);
		}
		Rng.Shuffle(Sources);
		TArray<int32> UsedSources;
		bool bAnySea = false;
		for (int32 I = 0; I < N; ++I)
		{
			if (Sea[I]) { bAnySea = true; break; }
		}
		// Rivers run the whole way: from the map edge (tried first) to the sea, a lake, another river or the far edge.
		// Only without a usable edge source does one rise inside the map, and then out of a pond of its own.
		TArray<int32> EdgeSources;
		if (bAnySea)
		{
			const double EdgeThresh = Percentile(DryHeights, 0.35);
			for (int32 I : Dry)
			{
				int32 EC = 0, ER = 0;
				ColRow(I, Cols, EC, ER);
				if ((EC == 0 || EC == Cols - 1 || ER == 0 || ER == Rows - 1) && (double)Heights[I] >= EdgeThresh)
				{
					EdgeSources.Add(I);
				}
			}
			Rng.Shuffle(EdgeSources);
		}
		const int32 NumEdgeSources = EdgeSources.Num();
		TArray<int32> AllSources = EdgeSources;
		AllSources.Append(Sources);
		TArray<int32> Nbs;
		Nbs.Reserve(8);

		auto EnsureMouth = [&](const TArray<int32>& InPath, TArray<int32>& OutPath, FString& OutMouth) -> bool
		{
			if (InPath.Num() == 0)
			{
				return false;
			}
			TArray<int32> Path = InPath;
			TArray<uint8> Seen;
			Seen.Init(0, N);
			for (int32 C : Path) Seen[C] = 1;
			int32 Cur = Path.Last();
			for (int32 Step = 0; Step < 3000; ++Step)
			{
				FString Kind;
				if (Sea[Cur]) Kind = TEXT("sea");
				else if (Lake[Cur]) Kind = TEXT("lake");
				else
				{
					// leaving the map is a proper end too, so no river stops mid-map
					int32 C = 0, Rr = 0;
					ColRow(Cur, Cols, C, Rr);
					if (C == 0 || C == Cols - 1 || Rr == 0 || Rr == Rows - 1) Kind = TEXT("edge");
				}
				if (!Kind.IsEmpty())
				{
					OutPath = MoveTemp(Path);
					OutMouth = Kind;
					return true;
				}
				Neighbours8(Cur, Cols, Rows, Nbs);
				TArray<int32> AdjSinks;
				for (int32 Nb : Nbs)
				{
					if (Sea[Nb] || Lake[Nb]) AdjSinks.Add(Nb);
				}
				if (AdjSinks.Num() > 0)
				{
					std::stable_sort(AdjSinks.GetData(), AdjSinks.GetData() + AdjSinks.Num(), [&](int32 A, int32 B)
					{
						if (Filled[A] != Filled[B]) return Filled[A] < Filled[B];
						return A < B;
					});
					const int32 Nxt = AdjSinks[0];
					Path.Add(Nxt);
					OutPath = MoveTemp(Path);
					OutMouth = Sea[Nxt] ? TEXT("sea") : TEXT("lake");
					return true;
				}
				TArray<int32> AdjRivers;
				for (int32 Nb : Nbs)
				{
					if (RiverMask[Nb]) AdjRivers.Add(Nb);
				}
				if (AdjRivers.Num() > 0)
				{
					AdjRivers.Sort();
					Path.Add(AdjRivers[0]);
					OutPath = MoveTemp(Path);
					OutMouth = TEXT("river");
					return true;
				}
				const int32 P = Parent[Cur];
				int32 Nxt = -1;
				if (P < 0 || Seen[P])
				{
					struct FC
					{
						double F = 0.0;
						int32 Nb = 0;
					};
					TArray<FC> Cands;
					for (int32 Nb : Nbs)
					{
						if (!Seen[Nb]) Cands.Add({Filled[Nb], Nb});
					}
					if (Cands.Num() == 0)
					{
						return false;
					}
					std::stable_sort(Cands.GetData(), Cands.GetData() + Cands.Num(), [](const FC& A, const FC& B)
					{
						if (A.F != B.F) return A.F < B.F;
						return A.Nb < B.Nb;
					});
					Nxt = Cands[0].Nb;
				}
				else
				{
					Nxt = P;
				}
				Path.Add(Nxt);
				Seen[Nxt] = 1;
				if (RiverMask[Nxt])
				{
					OutPath = MoveTemp(Path);
					OutMouth = TEXT("river");
					return true;
				}
				Cur = Nxt;
			}
			return false;
		};

		for (int32 RIdx = 0; RIdx < Want; ++RIdx)
		{
			bool bPlaced = false;
			int32 PlacedSource = -1;
			bool bPlacedFromEdge = false;
			TArray<int32> PlacedPath;
			FString PlacedMouth;
			for (int32 SrcIdx = 0; SrcIdx < AllSources.Num(); ++SrcIdx)
			{
				const int32 Source = AllSources[SrcIdx];
				bool bTooNear = false;
				for (int32 S : UsedSources)
				{
					if (DistCells(Source, S, Cols) < 6.0)
					{
						bTooNear = true;
						break;
					}
				}
				if (bTooNear) continue;
				if (RiverMask[Source]) continue;
				const double Meander = Rng.Uniform(JArrD(Water, TEXT("river_meander_m"), 0, 3.0), JArrD(Water, TEXT("river_meander_m"), 1, 12.0));
				TArray<int32> Path;
				if (!WalkRiver(Source, Filled, Parent, Sea, Lake, Rng, Meander, RiverMask, Path))
				{
					continue;
				}
				TArray<int32> Finished;
				FString Mouth;
				if (!EnsureMouth(Path, Finished, Mouth))
				{
					continue;
				}
				bPlaced = true;
				bPlacedFromEdge = SrcIdx < NumEdgeSources;
				PlacedSource = Source;
				PlacedPath = MoveTemp(Finished);
				PlacedMouth = Mouth;
				break;
			}
			if (!bPlaced)
			{
				break;
			}
			UsedSources.Add(PlacedSource);
			const double W0 = Rng.Uniform(JArrD(Water, TEXT("river_width_m"), 0, 15.0), JArrD(Water, TEXT("river_width_m"), 1, 45.0));
			const double WDown = W0 * Rng.Uniform(1.1, 1.5);
			FInternalRiver Riv;
			ShapeRiver(RIdx, PlacedPath, W0, WDown, Sea, Lake, Rivers, WaterKind, RiverMask, Riv, PlacedMouth);
			Riv.WidthM = W0;
			Riv.WidthDownstreamM = WDown;
			Riv.Mouth = PlacedMouth;
			Riv.SourceCell = PlacedSource;
			if (!bPlacedFromEdge)
			{
				// a river that rises inside the map comes out of a small pond, never out of nothing. The pond is carved after
				// the river is shaped so the river's own head is not mistaken for the lake it ends in.
				TSet<int32> OwnCells;
				OwnCells.Append(Riv.Cells);
				const int32 PondWant = (int32)Rng.RandInt(5, 10);
				TArray<int32> PondCells;
				PondCells.Add(PlacedSource);
				for (int32 Guard = 0; Guard < 240 && PondCells.Num() < PondWant; ++Guard)
				{
					const int32 Base = PondCells[(int32)Rng.RandInt(0, PondCells.Num() - 1)];
					Neighbours4(Base, Cols, Rows, Nbs);
					if (Nbs.Num() == 0)
					{
						continue;
					}
					const int32 Pick = Nbs[(int32)Rng.RandInt(0, Nbs.Num() - 1)];
					int32 PickC = 0, PickR = 0;
					ColRow(Pick, Cols, PickC, PickR);
					const bool bBorder = PickC == 0 || PickC == Cols - 1 || PickR == 0 || PickR == Rows - 1;
					const bool bFree = WaterKind[Pick] == TEXT('.') || OwnCells.Contains(Pick);
					if (!bBorder && bFree && !Sea[Pick] && !Lake[Pick] && !PondCells.Contains(Pick))
					{
						PondCells.Add(Pick);
					}
				}
				if (WaterKind[PlacedSource] == TEXT('.') || OwnCells.Contains(PlacedSource))
				{
					for (int32 Pc : PondCells)
					{
						WaterKind[Pc] = TEXT('L');
						Lake[Pc] = 1;
						RiverMask[Pc] = 0;
					}
					Riv.Cells.RemoveAll([&PondCells](int32 Cell) { return PondCells.Contains(Cell); });
					PondCells.Sort();
					FInternalLake Pond;
					Pond.CentreCell = PlacedSource;
					Pond.Cells = MoveTemp(PondCells);
					Lakes.Add(MoveTemp(Pond));
				}
			}
			Rivers.Add(MoveTemp(Riv));
		}
		if (Rivers.Num() < Want)
		{
			Clamped.Add(FString::Printf(TEXT("river: placed %d of %d rolled"), Rivers.Num(), Want));
		}
	}

	/**
	 * The walk gives a river's course cell by cell, and over flat land that runs straight along the grid for hundreds of
	 * metres, with square corners. The water itself curves: a spline through every few cells of the course, those points
	 * pushed off it, and a short wiggle on top. The river's cells are then whatever that curve's width covers.
	 */
	void FWorldRoller::ShapeRiver(int32 RiverIdx, const TArray<int32>& Course, double WidthM, double WidthDownM,
		const TArray<uint8>& Sea, const TArray<uint8>& Lake, const TArray<FInternalRiver>& Others, TArray<TCHAR>& WaterKind,
		TArray<uint8>& RiverMask, FInternalRiver& Out, FString& Mouth)
	{
		const FOrderedJsonValue* Water = R(TEXT("water"));
		const int32 Every = FMath::Max(2, JGetI(Water, TEXT("river_bend_every_cells"), 8));
		const double Swing = JGetD(Water, TEXT("river_swing_m"), 160.0);
		const double Wiggle = JGetD(Water, TEXT("river_wiggle_m"), 20.0);
		const double WiggleLen = FMath::Max(50.0, JGetD(Water, TEXT("river_wiggle_length_m"), 260.0));
		FMAPyRandom Shape = Stream(2400 + RiverIdx);
		const double MaxX = (double)(Cols * CellM) - 1.0;
		const double MaxY = (double)(Rows * CellM) - 1.0;

		TArray<FVector2D> Bends;
		for (int32 I = 0; I + 1 < Course.Num(); I += Every) Bends.Add(CellCentre(Course[I], Cols, CellM));
		Bends.Add(CellCentre(Course.Last(), Cols, CellM));
		// a river that enters or leaves over the map's edge runs right up to the edge, not to the centre of the border cell
		auto PushToBorder = [&](FVector2D& Pt, int32 Cell)
		{
			int32 BC = 0, BR = 0;
			ColRow(Cell, Cols, BC, BR);
			if (BC == 0) Pt.X = 0.0;
			else if (BC == Cols - 1) Pt.X = MaxX;
			if (BR == 0) Pt.Y = 0.0;
			else if (BR == Rows - 1) Pt.Y = MaxY;
		};
		if (Bends.Num() > 1)
		{
			PushToBorder(Bends[0], Course[0]);
			if (Mouth == TEXT("edge"))
			{
				PushToBorder(Bends.Last(), Course.Last());
			}
		}
		for (int32 I = 1; I + 1 < Bends.Num(); ++I)
		{
			const FVector2D Along = (Bends[I + 1] - Bends[I - 1]).GetSafeNormal();
			Bends[I] += FVector2D(-Along.Y, Along.X) * Shape.Uniform(-Swing, Swing);
		}
		const double Phase = Shape.Uniform(0.0, 2.0 * PI);

		// Catmull-Rom through the bends, a point about every 10 m
		TArray<FVector2D> Spline;
		for (int32 I = 0; I + 1 < Bends.Num(); ++I)
		{
			const FVector2D P0 = Bends[FMath::Max(I - 1, 0)], P1 = Bends[I], P2 = Bends[I + 1];
			const FVector2D P3 = Bends[FMath::Min(I + 2, Bends.Num() - 1)];
			const int32 Steps = FMath::Max(1, (int32)std::ceil((P2 - P1).Size() / 10.0));
			for (int32 K = 0; K < Steps; ++K)
			{
				const double T = (double)K / Steps, T2 = T * T, T3 = T2 * T;
				Spline.Add((P1 * 2.0 + (P2 - P0) * T + (P0 * 2.0 - P1 * 5.0 + P2 * 4.0 - P3) * T2
					+ (P1 * 3.0 - P0 - P2 * 3.0 + P3) * T3) * 0.5);
			}
		}
		Spline.Add(Bends.Last());

		TArray<uint8> Mine;
		Mine.Init(0, N);
		Out.Line.Reset();
		Out.Path.Reset();
		Out.Cells.Reset();
		double Travelled = 0.0;
		for (int32 K = 0; K < Spline.Num(); ++K)
		{
			FVector2D P = Spline[K];
			if (K > 0)
			{
				Travelled += (Spline[K] - Spline[K - 1]).Size();
			}
			if (K > 0 && K + 1 < Spline.Num())
			{
				const FVector2D Along = (Spline[K + 1] - Spline[K - 1]).GetSafeNormal();
				P += FVector2D(-Along.Y, Along.X) * (Wiggle * FMath::Sin(Travelled * 2.0 * PI / WiggleLen + Phase));
			}
			P.X = FMath::Clamp(P.X, 0.0, MaxX);
			P.Y = FMath::Clamp(P.Y, 0.0, MaxY);
			const int32 Cell = (int32)(P.Y / CellM) * Cols + (int32)(P.X / CellM);
			Out.Line.Add(P);
			const bool bInSea = Sea[Cell] != 0, bInLake = Lake[Cell] != 0;
			const bool bJoins = RiverMask[Cell] != 0 && !Mine[Cell];
			if (Out.Path.Num() == 0 || Out.Path.Last() != Cell)
			{
				Out.Path.Add(Cell);
			}
			if (bInSea || bInLake || bJoins)
			{
				Mouth = bInSea ? TEXT("sea") : (bInLake ? TEXT("lake") : TEXT("river"));
				// run on to the middle of the water it joins, so no strip of land is left between them
				if (bInSea || bInLake)
				{
					Out.Line.Add(CellCentre(Cell, Cols, CellM));
				}
				else
				{
					FVector2D Nearest = P;
					double Best = TNumericLimits<double>::Max();
					for (const FInternalRiver& Other : Others)
					{
						for (const FVector2D& Q : Other.Line)
						{
							if (FVector2D::DistSquared(P, Q) < Best)
							{
								Best = FVector2D::DistSquared(P, Q);
								Nearest = Q;
							}
						}
					}
					Out.Line.Add(Nearest);
				}
				break;
			}
			// every cell the water reaches is river, so nothing is built in the water
			const double Half = FMath::Lerp(WidthM, WidthDownM, (double)K / FMath::Max(Spline.Num() - 1, 1)) / 2.0;
			for (int32 Row = FMath::Max(0, (int32)((P.Y - Half) / CellM)); Row <= FMath::Min(Rows - 1, (int32)((P.Y + Half) / CellM)); ++Row)
			{
				for (int32 Col = FMath::Max(0, (int32)((P.X - Half) / CellM)); Col <= FMath::Min(Cols - 1, (int32)((P.X + Half) / CellM)); ++Col)
				{
					const double Dx = P.X - FMath::Clamp(P.X, (double)(Col * CellM), (double)((Col + 1) * CellM));
					const double Dy = P.Y - FMath::Clamp(P.Y, (double)(Row * CellM), (double)((Row + 1) * CellM));
					const int32 At = Row * Cols + Col;
					if (Dx * Dx + Dy * Dy <= Half * Half && WaterKind[At] == TEXT('.'))
					{
						WaterKind[At] = TEXT('R');
						RiverMask[At] = 1;
						Mine[At] = 1;
						Out.Cells.Add(At);
					}
				}
			}
		}
	}

	void FWorldRoller::BuildForest(FMAPyRandom& Rng, const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind,
		TArray<uint8>& Forest, TArray<double>& Scores)
	{
		const FOrderedJsonValue* Fcfg = JGet(JGet(Rules, TEXT("terrain")), TEXT("forest"));
		TArray<const FOrderedJsonValue*> Bands;
		for (const TUniquePtr<FOrderedJsonValue>& V : JArr(JGet(Fcfg, TEXT("by_height"))))
		{
			if (V->Type == FOrderedJsonValue::EType::Object)
			{
				Bands.Add(V.Get());
			}
		}
		std::stable_sort(Bands.GetData(), Bands.GetData() + Bands.Num(), [](const FOrderedJsonValue* A, const FOrderedJsonValue* B)
		{
			return JGetD(A, TEXT("max_m"), 0.0) < JGetD(B, TEXT("max_m"), 0.0);
		});
		FMAPyRandom LowRng = Stream(220);
		const int32 LowGrid = JGetI(Fcfg, TEXT("field_grid"), 9);
		FValueNoise Low(LowRng, LowGrid, LowGrid);
		const int32 MidGrid = JGetI(Fcfg, TEXT("mid_field_grid"), 25);
		FMAPyRandom MidRng = Stream(221);
		FValueNoise Mid(MidRng, MidGrid, MidGrid);
		const int32 WobGrid = JGetI(Fcfg, TEXT("wobble_field_grid"), 41);
		FMAPyRandom WobRng = Stream(222);
		FValueNoise Wobble(WobRng, WobGrid, WobGrid);
		double MidW = ClampD(JGetD(Fcfg, TEXT("mid_field_weight"), 0.3), 0.0, 0.85);
		double WobW = ClampD(JGetD(Fcfg, TEXT("wobble_field_weight"), 0.15), 0.0, 0.5);
		if (MidW + WobW > 0.9)
		{
			MidW = 0.9 - WobW;
		}
		const double Trans = JGetD(Fcfg, TEXT("height_transition_m"), 100.0);

		auto ChanceAt = [&](double H) -> double
		{
			for (int32 Bi = 0; Bi < Bands.Num(); ++Bi)
			{
				const FOrderedJsonValue* Band = Bands[Bi];
				if (H <= JGetD(Band, TEXT("max_m"), 0.0))
				{
					if (Bi == 0)
					{
						return JGetD(Band, TEXT("chance"), 0.0);
					}
					const FOrderedJsonValue* Prev = Bands[Bi - 1];
					const double Lo = JGetD(Prev, TEXT("max_m"), 0.0) - Trans / 2.0;
					if (H <= Lo)
					{
						return JGetD(Prev, TEXT("chance"), 0.0);
					}
					double T = ClampD((H - Lo) / FMath::Max(Trans, 1e-6), 0.0, 1.0);
					T = T * T * (3.0 - 2.0 * T);
					const double PrevC = JGetD(Prev, TEXT("chance"), 0.0);
					const double BandC = JGetD(Band, TEXT("chance"), 0.0);
					return PrevC + (BandC - PrevC) * T;
				}
			}
			return JGetD(Bands.Last(), TEXT("chance"), 0.0);
		};

		TArray<int32> Dry;
		Forest.Init(0, N);
		Scores.Init(0.0, N);
		for (int32 I = 0; I < N; ++I)
		{
			if (WaterKind[I] == TEXT('.')) Dry.Add(I);
		}
		if (Dry.Num() == 0)
		{
			return;
		}
		TArray<double> Raw;
		Raw.Init(0.0, N);
		for (int32 I : Dry)
		{
			int32 C = 0, Rr = 0;
			ColRow(I, Cols, C, Rr);
			const double U = (double)C / (double)FMath::Max(Cols - 1, 1);
			const double V = (double)Rr / (double)FMath::Max(Rows - 1, 1);
			Raw[I] = (1.0 - MidW - WobW) * Low.Sample(U, V) + MidW * Mid.Sample(U, V) + WobW * Wobble.Sample(U, V);
		}
		TArray<double> Rank;
		Rank.Init(0.0, N);
		TArray<int32> SortedDry = Dry;
		std::stable_sort(SortedDry.GetData(), SortedDry.GetData() + SortedDry.Num(), [&](int32 A, int32 B)
		{
			if (Raw[A] != Raw[B]) return Raw[A] < Raw[B];
			return A < B;
		});
		const int32 Denom = FMath::Max(Dry.Num() - 1, 1);
		for (int32 Pos = 0; Pos < SortedDry.Num(); ++Pos)
		{
			Rank[SortedDry[Pos]] = (double)Pos / (double)Denom;
		}
		TArray<double> Chances;
		Chances.Init(0.0, N);
		double SumCh = 0.0;
		for (int32 I : Dry)
		{
			const double Ch = ChanceAt((double)Heights[I]);
			Chances[I] = Ch;
			SumCh += Ch;
		}
		const int32 TargetTotal = RoundInt(SumCh);
		const double AvgChance = (double)TargetTotal / (double)FMath::Max(Dry.Num(), 1);
		const double BonusW = JGetD(Fcfg, TEXT("height_bonus_weight"), 0.5);
		for (int32 I : Dry)
		{
			Scores[I] = Rank[I] + BonusW * (Chances[I] - AvgChance);
		}
		TArray<int32> Scored = Dry;
		std::stable_sort(Scored.GetData(), Scored.GetData() + Scored.Num(), [&](int32 A, int32 B)
		{
			if (Scores[A] != Scores[B]) return Scores[A] > Scores[B];
			return A < B;
		});
		for (int32 K = 0; K < TargetTotal && K < Scored.Num(); ++K)
		{
			Forest[Scored[K]] = 1;
		}
		CleanupForest(Forest, WaterKind, nullptr, &Scores);
	}

	void FWorldRoller::CleanupForest(TArray<uint8>& Forest, const TArray<TCHAR>& WaterKind,
		const TArray<uint8>* Protected, const TArray<double>* Scores)
	{
		const FOrderedJsonValue* Fcfg = JGet(JGet(Rules, TEXT("terrain")), TEXT("forest"));
		const double CellKm2 = ((double)CellM * (double)CellM) / 1e6;
		const int32 MinPatch = FMath::Max(1, RoundInt(JGetD(Fcfg, TEXT("min_patch_km2"), 0.1) / CellKm2));
		const int32 MinHole = FMath::Max(1, RoundInt(JGetD(Fcfg, TEXT("fill_hole_under_km2"), 0.05) / CellKm2));
		TArray<uint8> Prot;
		Prot.Init(0, N);
		if (Protected)
		{
			Prot = *Protected;
		}
		TArray<int32> Nbs;
		Nbs.Reserve(4);
		TArray<TArray<int32>> Comps;

		auto PatchPass = [&]() -> bool
		{
			bool bChanged = false;
			TArray<uint8> ForestSet;
			ForestSet.Init(0, N);
			for (int32 I = 0; I < N; ++I) ForestSet[I] = Forest[I] ? 1 : 0;
			LabelledComponents(ForestSet, Cols, Rows, true, Comps);
			for (const TArray<int32>& Comp : Comps)
			{
				if (Comp.Num() < MinPatch)
				{
					for (int32 C : Comp) Forest[C] = 0;
					bChanged = true;
				}
			}
			TArray<uint8> Background;
			Background.Init(0, N);
			for (int32 I = 0; I < N; ++I)
			{
				if (WaterKind[I] == TEXT('.') && !Forest[I] && !Prot[I])
				{
					Background[I] = 1;
				}
			}
			LabelledComponents(Background, Cols, Rows, false, Comps);
			for (const TArray<int32>& Comp : Comps)
			{
				if (Comp.Num() >= MinHole)
				{
					continue;
				}
				bool bTouches = false;
				for (int32 C : Comp)
				{
					int32 Cc = 0, Rr = 0;
					ColRow(C, Cols, Cc, Rr);
					if (Cc == 0 || Cc == Cols - 1 || Rr == 0 || Rr == Rows - 1)
					{
						bTouches = true;
						break;
					}
					Neighbours4(C, Cols, Rows, Nbs);
					for (int32 Nb : Nbs)
					{
						if (WaterKind[Nb] != TEXT('.') || Prot[Nb])
						{
							bTouches = true;
							break;
						}
					}
					if (bTouches) break;
				}
				if (bTouches)
				{
					continue;
				}
				for (int32 C : Comp) Forest[C] = 1;
				bChanged = true;
			}
			return bChanged;
		};

		for (int32 I = 0; I < 2; ++I)
		{
			if (!PatchPass()) break;
		}
		const int32 MaxWoodCells = TruncInt(JGetD(Fcfg, TEXT("max_single_wood_pct_of_map"), 20.0) / 100.0 * (double)Cols * (double)Rows);
		if (MaxWoodCells > 0)
		{
			TArray<uint8> ForestSet;
			ForestSet.Init(0, N);
			for (int32 I = 0; I < N; ++I) ForestSet[I] = Forest[I] ? 1 : 0;
			LabelledComponents(ForestSet, Cols, Rows, true, Comps);
			for (const TArray<int32>& Comp : Comps)
			{
				if (Comp.Num() <= MaxWoodCells)
				{
					continue;
				}
				TArray<int32> Ordered = Comp;
				if (Scores)
				{
					std::stable_sort(Ordered.GetData(), Ordered.GetData() + Ordered.Num(), [&](int32 A, int32 B)
					{
						if ((*Scores)[A] != (*Scores)[B]) return (*Scores)[A] < (*Scores)[B];
						return A < B;
					});
				}
				else
				{
					double SumC = 0.0, SumR = 0.0;
					for (int32 J : Comp)
					{
						int32 Cc = 0, Rr = 0;
						ColRow(J, Cols, Cc, Rr);
						SumC += (double)Cc;
						SumR += (double)Rr;
					}
					const double Mc = SumC / (double)Comp.Num();
					const double Mr = SumR / (double)Comp.Num();
					const int32 CentreIdx = IdxOf(RoundInt(Mc), RoundInt(Mr), Cols);
					std::stable_sort(Ordered.GetData(), Ordered.GetData() + Ordered.Num(), [&](int32 A, int32 B)
					{
						const double Da = DistCells(A, CentreIdx, Cols);
						const double Db = DistCells(B, CentreIdx, Cols);
						if (Da != Db) return Da > Db;
						return A < B;
					});
				}
				const int32 Trim = Comp.Num() - MaxWoodCells;
				for (int32 K = 0; K < Trim; ++K)
				{
					Forest[Ordered[K]] = 0;
				}
			}
		}

		const int32 MaxRun = FMath::Max(3, RoundInt(JGetD(Fcfg, TEXT("max_straight_run_m"), 700.0) / (double)CellM));
		auto Inward = [](int32 Dx, int32 Dy, int32& OutDc, int32& OutDr)
		{
			if (Dx == 1 && Dy == 0) { OutDc = 0; OutDr = 1; }
			else if (Dx == 0 && Dy == 1) { OutDc = -1; OutDr = 0; }
			else if (Dx == -1 && Dy == 0) { OutDc = 0; OutDr = -1; }
			else if (Dx == 0 && Dy == -1) { OutDc = 1; OutDr = 0; }
			else { OutDc = 0; OutDr = 0; }
		};
		for (int32 NotchIter = 0; NotchIter < 60; ++NotchIter)
		{
			int32 BestLen = -1;
			int32 BestDx = 0, BestDy = 0;
			TArray<int32> BestCells;
			TArray<FTraceResult> Loops;
			TraceBoundaryLoops(Forest, Cols, Rows, true, Loops);
			for (const FTraceResult& Loop : Loops)
			{
				const TArray<FGridPoint>& Pts0 = Loop.Pts;
				const TArray<int32>& Cells0 = Loop.Cells;
				const int32 Nn0 = Pts0.Num();
				int32 Rot = 0;
				for (int32 I0 = 0; I0 < Nn0; ++I0)
				{
					const FGridPoint& A = Pts0[(I0 - 1 + Nn0) % Nn0];
					const FGridPoint& B = Pts0[I0];
					const FGridPoint& D = Pts0[(I0 + 1) % Nn0];
					if ((B.X - A.X) != (D.X - B.X) || (B.Y - A.Y) != (D.Y - B.Y))
					{
						Rot = I0;
						break;
					}
				}
				const int32 Nn = Nn0;
				auto PtAt = [&](int32 K) -> const FGridPoint&
				{
					const int32 Idx = RPosMod(K, Nn);
					return Pts0[(Rot + Idx) % Nn0];
				};
				auto CellAt = [&](int32 K) -> int32
				{
					const int32 Idx = RPosMod(K, Nn);
					return Cells0[(Rot + Idx) % Nn0];
				};
				bool bHasDir = false;
				int32 DirX = 0, DirY = 0;
				int32 RunStart = 0;
				for (int32 K = 0; K <= Nn; ++K)
				{
					const FGridPoint& A = PtAt(K);
					const FGridPoint& B = PtAt(K + 1);
					const int32 Dx = B.X - A.X, Dy = B.Y - A.Y;
					const bool bBorder = (A.X == B.X && (A.X == 0 || A.X == Cols)) || (A.Y == B.Y && (A.Y == 0 || A.Y == Rows));
					const bool bDiff = !bHasDir || Dx != DirX || Dy != DirY;
					if (bBorder || bDiff || K == Nn)
					{
						if (bHasDir && K - RunStart > MaxRun)
						{
							const int32 Len = K - RunStart;
							if (Len > BestLen)
							{
								BestLen = Len;
								BestDx = DirX;
								BestDy = DirY;
								BestCells.Reset();
								for (int32 T = 0; T < Len; ++T)
								{
									BestCells.Add(CellAt(RunStart + T));
								}
							}
						}
						if (bBorder)
						{
							bHasDir = false;
						}
						else
						{
							bHasDir = true;
							DirX = Dx;
							DirY = Dy;
						}
						RunStart = K;
						if (bBorder)
						{
							continue;
						}
					}
				}
			}
			if (BestLen < 0)
			{
				break;
			}
			int32 Dc = 0, Dr = 0;
			Inward(BestDx, BestDy, Dc, Dr);
			const double Centre = ((double)BestLen - 1.0) / 2.0;
			const int32 Span = FMath::Max(BestLen / 3, 1);
			for (int32 T = 0; T < BestCells.Num(); ++T)
			{
				const double Off = std::abs((double)T - Centre);
				if (Off > (double)Span)
				{
					continue;
				}
				const int32 Depth = FMath::Max(1, 3 - TruncInt(Off / FMath::Max((double)Span / 3.0, 1.0)));
				int32 Cc = 0, Rr = 0;
				ColRow(BestCells[T], Cols, Cc, Rr);
				for (int32 S = 0; S < Depth; ++S)
				{
					const int32 Nc = Cc + Dc * S;
					const int32 Nr = Rr + Dr * S;
					if (Nc >= 0 && Nc < Cols && Nr >= 0 && Nr < Rows)
					{
						Forest[IdxOf(Nc, Nr, Cols)] = 0;
					}
				}
			}
		}
		for (int32 I = 0; I < 2; ++I)
		{
			if (!PatchPass()) break;
		}
	}

	void Footprint(int32 Centre, double RadiusCells, const TArray<double>& SectorFactors, int32 Cols, int32 Rows,
		const TArray<uint8>& Dry, TArray<int32>& OutCells, int32& OutGeom)
	{
		int32 CC = 0, CR = 0;
		ColRow(Centre, Cols, CC, CR);
		const int32 Reach = (int32)std::ceil(RadiusCells * 1.3) + 1;
		OutCells.Reset();
		OutGeom = 0;
		for (int32 Rr = CR - Reach; Rr <= CR + Reach; ++Rr)
		{
			for (int32 C = CC - Reach; C <= CC + Reach; ++C)
			{
				const int32 Dx = C - CC, Dy = Rr - CR;
				const double D = std::hypot((double)Dx, (double)Dy);
				const double Ang = (std::atan2((double)Dy, (double)Dx) + Pi) / (2 * Pi);
				const int32 Sector = TruncInt(Ang * (double)SectorFactors.Num()) % SectorFactors.Num();
				if (D <= RadiusCells * SectorFactors[Sector])
				{
					++OutGeom;
					if (C >= 0 && C < Cols && Rr >= 0 && Rr < Rows)
					{
						const int32 J = IdxOf(C, Rr, Cols);
						if (Dry[J])
						{
							OutCells.Add(J);
						}
					}
				}
			}
		}
		OutCells.Sort();
	}

	void FWorldRoller::PlaceSettlements(FMAPyRandom& Rng, const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind,
		const TArray<int32>& DistSea, const TArray<int32>& DistRiver, const TArray<int32>& Allowed,
		const TArray<int32>& Slopes, const TArray<uint8>& Forest, const TArray<FString>& Edges,
		TArray<FInternalSettlement>& Placed)
	{
		(void)Edges;
		const FOrderedJsonValue* Scfg = R(TEXT("settlements"));
		struct FTypeInfo
		{
			FString Name;
			const FOrderedJsonValue* Cfg = nullptr;
		};
		TArray<FTypeInfo> Types;
		const FOrderedJsonValue* TypesObj = JGet(Scfg, TEXT("types"));
		if (TypesObj && TypesObj->Type == FOrderedJsonValue::EType::Object)
		{
			for (const TPair<FString, TUniquePtr<FOrderedJsonValue>>& Pair : TypesObj->Obj)
			{
				if (Pair.Key.StartsWith(TEXT("_"))) continue;
				if (Pair.Value->Type != FOrderedJsonValue::EType::Object) continue;
				Types.Add({Pair.Key, Pair.Value.Get()});
			}
		}
		auto TypeIndex = [&](const FString& Name) -> int32
		{
			for (int32 I = 0; I < Types.Num(); ++I)
			{
				if (Types[I].Name == Name) return I;
			}
			return -1;
		};
		auto CfgOf = [&](const FString& Name) -> const FOrderedJsonValue*
		{
			const int32 I = TypeIndex(Name);
			return I >= 0 ? Types[I].Cfg : nullptr;
		};
		auto FallbackClass = [](const FString& Name) -> FString
		{
			if (Name == TEXT("port_city")) return TEXT("city");
			if (Name == TEXT("river_town") || Name == TEXT("industrial_town") || Name == TEXT("market_town")) return TEXT("town");
			if (Name == TEXT("mountain_village") || Name == TEXT("suburb") || Name == TEXT("coastal_village")) return TEXT("village");
			return TEXT("town");
		};
		auto SizeClassOf = [&](const FString& Name) -> FString
		{
			const FOrderedJsonValue* Cfg = CfgOf(Name);
			if (Cfg)
			{
				const FOrderedJsonValue* Sc = JGet(Cfg, TEXT("size_class"));
				if (Sc && Sc->Type == FOrderedJsonValue::EType::String)
				{
					return Sc->StrVal;
				}
			}
			return FallbackClass(Name);
		};
		struct FTypeOrderEnt { FString Name; int32 Order = 0; };
		TArray<FTypeOrderEnt> TypeOrderList;
		for (int32 I = 0; I < Types.Num(); ++I)
		{
			TypeOrderList.Add({Types[I].Name, I});
		}
		auto TypeOrderOf = [&](const FString& Name) -> int32
		{
			for (const FTypeOrderEnt& E : TypeOrderList)
			{
				if (E.Name == Name) return E.Order;
			}
			return 0;
		};

		const double RiverBuffer = JGetD(Scfg, TEXT("river_buffer_m"), 200.0);
		double MaxLandH = 1.0;
		double MinLandH = 0.0;
		if (Allowed.Num() > 0)
		{
			MaxLandH = (double)Heights[Allowed[0]];
			MinLandH = (double)Heights[Allowed[0]];
			for (int32 I : Allowed)
			{
				MaxLandH = FMath::Max(MaxLandH, (double)Heights[I]);
				MinLandH = FMath::Min(MinLandH, (double)Heights[I]);
			}
		}
		const double SpanH = FMath::Max(MaxLandH - MinLandH, 1.0);
		TArray<int32> EdgeDist;
		EdgeDist.SetNum(N);
		for (int32 I = 0; I < N; ++I)
		{
			int32 C = 0, Rr = 0;
			ColRow(I, Cols, C, Rr);
			EdgeDist[I] = FMath::Min(FMath::Min(C, Rr), FMath::Min(Cols - 1 - C, Rows - 1 - Rr)) * CellM;
		}
		const double CentreC = (double)Cols / 2.0;
		const double CentreR = (double)Rows / 2.0;
		const double EdgeMargin = JGetD(Rules, TEXT("playable_margin_m"), JGetD(Scfg, TEXT("edge_margin_m"), 800.0));
		const double MapWM = (double)(Cols * CellM);
		const double MapHM = (double)(Rows * CellM);

		auto SideDist = [&](int32 Cell, double& W, double& E, double& N2, double& S) -> void
		{
			int32 C = 0, Rr = 0;
			ColRow(Cell, Cols, C, Rr);
			W = ((double)C + 0.5) * CellM;
			E = MapWM - ((double)C + 0.5) * CellM;
			N2 = ((double)Rr + 0.5) * CellM;
			S = MapHM - ((double)Rr + 0.5) * CellM;
		};

		auto NeedsOk = [&](const FString& Name, int32 Cell, bool bRelaxed) -> bool
		{
			const FOrderedJsonValue* Cfg = CfgOf(Name);
			const FOrderedJsonValue* Needs = JGet(Cfg, TEXT("needs"));
			for (const TUniquePtr<FOrderedJsonValue>& NV : JArr(Needs))
			{
				if (NV->Type != FOrderedJsonValue::EType::String) continue;
				const FString& Need = NV->StrVal;
				if (Need == TEXT("coast"))
				{
					const double Limit = 250.0 * (bRelaxed ? 1.6 : 1.0);
					if ((double)DistSea[Cell] * CellM > Limit) return false;
				}
				else if (Need == TEXT("river"))
				{
					const double Limit = RiverBuffer * (bRelaxed ? 1.6 : 1.0);
					if ((double)DistRiver[Cell] * CellM > Limit) return false;
				}
				else if (Need == TEXT("high_ground"))
				{
					const double Mh = JGetD(Cfg, TEXT("min_height_m"), 180.0) * (bRelaxed ? 0.75 : 1.0);
					if ((double)Heights[Cell] < Mh) return false;
				}
			}
			return true;
		};

		auto Eligible = [&](const FString& Name) -> bool
		{
			const FOrderedJsonValue* Cfg = CfgOf(Name);
			const FOrderedJsonValue* Needs = JGet(Cfg, TEXT("needs"));
			for (const TUniquePtr<FOrderedJsonValue>& NV : JArr(Needs))
			{
				if (NV->Type != FOrderedJsonValue::EType::String) continue;
				const FString& Need = NV->StrVal;
				if (Need == TEXT("bigger_town")) continue;
				bool bFound = false;
				for (int32 I : Allowed)
				{
					if (WaterKind[I] != TEXT('.')) continue;
					if (Need == TEXT("coast") && (double)DistSea[I] * CellM <= 250.0) { bFound = true; break; }
					if (Need == TEXT("river") && (double)DistRiver[I] * CellM <= RiverBuffer) { bFound = true; break; }
					if (Need == TEXT("high_ground") && (double)Heights[I] >= JGetD(Cfg, TEXT("min_height_m"), 180.0)) { bFound = true; break; }
				}
				if (!bFound) return false;
			}
			return true;
		};

		TArray<uint8> Elig;
		Elig.SetNum(Types.Num());
		for (int32 Ti = 0; Ti < Types.Num(); ++Ti)
		{
			Elig[Ti] = Eligible(Types[Ti].Name) ? 1 : 0;
		}
		auto EligOf = [&](const FString& Name) -> bool
		{
			const int32 I = TypeIndex(Name);
			return I >= 0 && Elig[I];
		};
		TArray<int32> Counts;
		Counts.Init(0, Types.Num());
		auto CountOf = [&](const FString& Name) -> int32
		{
			const int32 I = TypeIndex(Name);
			return I >= 0 ? Counts[I] : 0;
		};
		auto IncCount = [&](const FString& Name)
		{
			const int32 I = TypeIndex(Name);
			if (I >= 0) ++Counts[I];
		};

		struct FPlanned { FString Name; double Area = 0.0; int32 Seq = 0; };
		TArray<FPlanned> Planned;
		const int32 TotalWant = (int32)Rng.RandInt(JArrI(Scfg, TEXT("total_count"), 0, 4), JArrI(Scfg, TEXT("total_count"), 1, 7));
		int32 Seq = 0;
		if (Rng.Random() < JGetD(Scfg, TEXT("large_city_chance"), 0.5))
		{
			const FOrderedJsonValue* PortCfg = CfgOf(TEXT("port_city"));
			if (PortCfg && EligOf(TEXT("port_city")) && CountOf(TEXT("port_city")) < JArrI(PortCfg, TEXT("count"), 1, 1))
			{
				const double Area = Rng.Uniform(JArrD(PortCfg, TEXT("area_km2"), 0, 2.8), JArrD(PortCfg, TEXT("area_km2"), 1, 4.2));
				Planned.Add({TEXT("port_city"), Area, Seq});
				++Seq;
				IncCount(TEXT("port_city"));
			}
			else
			{
				Clamped.Add(TEXT("port_city: large-city roll clamped (no coast, or cap reached)"));
			}
		}
		int32 Guard = 0;
		while (Planned.Num() < TotalWant && Guard < 200)
		{
			++Guard;
			TArray<FString> Pool;
			for (int32 Ti = 0; Ti < Types.Num(); ++Ti)
			{
				const FTypeInfo& TI = Types[Ti];
				const int32 MaxCount = JArrI(TI.Cfg, TEXT("count"), 1, 0);
				if (Counts[Ti] >= MaxCount) continue;
				if (TI.Name == TEXT("port_city") && Counts[Ti] >= JGetI(Scfg, TEXT("max_large_cities"), 1)) continue;
				if (NeedsHasBiggerTown(TI.Cfg) && TotalWant < 3) continue;
				if (!Elig[Ti]) continue;
				Pool.Add(TI.Name);
			}
			if (Pool.Num() == 0) break;
			TArray<double> Weights;
			Weights.Reserve(Pool.Num());
			for (const FString& Nm : Pool)
			{
				Weights.Add(JGetD(CfgOf(Nm), TEXT("weight"), 1.0));
			}
			const TArray<int32> PickIdx = Rng.ChoicesWeighted(Pool.Num(), Weights, 1);
			const FString Pick = Pool[PickIdx[0]];
			const FOrderedJsonValue* PickCfg = CfgOf(Pick);
			const double Area = Rng.Uniform(JArrD(PickCfg, TEXT("area_km2"), 0, 0.3), JArrD(PickCfg, TEXT("area_km2"), 1, 1.0));
			Planned.Add({Pick, Area, Seq});
			++Seq;
			IncCount(Pick);
		}
		if (Planned.Num() < JArrI(Scfg, TEXT("total_count"), 0, 4))
		{
			Clamped.Add(FString::Printf(TEXT("settlements.total: planned %d below minimum %d (eligible pool exhausted)"),
				Planned.Num(), JArrI(Scfg, TEXT("total_count"), 0, 4)));
		}

		const double SizeFactor = JGetD(Scfg, TEXT("largest_vs_town_factor"), 2.0);
		const double PlannedSafety = JGetD(Scfg, TEXT("largest_planned_safety"), 1.15);
		if (Planned.Num() > 0)
		{
			int32 Li = 0;
			for (int32 I = 1; I < Planned.Num(); ++I)
			{
				const double A = Planned[I].Area, B = Planned[Li].Area;
				if (A > B || (A == B && Planned[I].Seq < Planned[Li].Seq))
				{
					Li = I;
				}
			}
			TArray<int32> TownIdx;
			for (int32 I = 0; I < Planned.Num(); ++I)
			{
				if (SizeClassOf(Planned[I].Name) == TEXT("town")) TownIdx.Add(I);
			}
			TArray<int32> OtherTowns;
			for (int32 I : TownIdx) if (I != Li) OtherTowns.Add(I);
			bool bAdjusted = false;
			if (OtherTowns.Num() > 0)
			{
				double MaxOther = Planned[OtherTowns[0]].Area;
				for (int32 I : OtherTowns) MaxOther = FMath::Max(MaxOther, Planned[I].Area);
				double WantLargest = FMath::Max(Planned[Li].Area, (SizeFactor * PlannedSafety) * MaxOther);
				const double CapLargest = JGetD(Scfg, TEXT("largest_boost_cap_km2"), 5.0);
				if (WantLargest > CapLargest)
				{
					WantLargest = CapLargest;
					for (int32 I : OtherTowns)
					{
						const double Capped = CapLargest / (SizeFactor * PlannedSafety);
						if (Planned[I].Area > Capped)
						{
							Planned[I].Area = Capped;
							bAdjusted = true;
						}
					}
				}
				if (std::abs(WantLargest - Planned[Li].Area) > 1e-9)
				{
					Planned[Li].Area = WantLargest;
					bAdjusted = true;
				}
			}
			const double TownCap = Planned[Li].Area / (SizeFactor * PlannedSafety);
			for (int32 I : TownIdx)
			{
				if (I != Li && Planned[I].Area > TownCap)
				{
					Planned[I].Area = TownCap;
					bAdjusted = true;
				}
			}
			TArray<double> TownAreas;
			for (int32 I : TownIdx) TownAreas.Add(Planned[I].Area);
			double VillageCap = JGetD(Scfg, TEXT("village_max_km2"), 0.3);
			if (TownAreas.Num() > 0)
			{
				double MinTown = TownAreas[0];
				for (double A : TownAreas) MinTown = FMath::Min(MinTown, A);
				VillageCap = FMath::Min(VillageCap, 0.9 * MinTown);
			}
			VillageCap = FMath::Max(VillageCap, 0.05);
			for (int32 I = 0; I < Planned.Num(); ++I)
			{
				if (I != Li && SizeClassOf(Planned[I].Name) == TEXT("village") && Planned[I].Area > VillageCap)
				{
					Planned[I].Area = VillageCap;
					bAdjusted = true;
				}
			}
			if (bAdjusted)
			{
				Clamped.Add(FString::Printf(TEXT("settlements.size_order: planned areas boosted/capped so the largest settlement can reach %.1fx any town and villages stay smallest"), SizeFactor));
			}
		}

		struct FPlanSort { int32 IsSub = 0; int32 Scarce = 0; double Area = 0.0; int32 TypeOrder = 0; int32 Seq = 0; };
		TArray<FPlanSort> PlanSort;
		PlanSort.Reserve(Planned.Num());
		for (const FPlanned& P : Planned)
		{
			const bool bIsSub = NeedsHasBiggerTown(CfgOf(P.Name));
			const FOrderedJsonValue* Needs = JGet(CfgOf(P.Name), TEXT("needs"));
			const bool bHasNeeds = JArr(Needs).Num() > 0;
			PlanSort.Add({bIsSub ? 1 : 0, (bHasNeeds && !bIsSub) ? 0 : 1, P.Area, TypeOrderOf(P.Name), P.Seq});
		}
		// Keep Planned and PlanSort aligned by sorting indices through Planned directly.
		TArray<int32> PlanOrder;
		PlanOrder.SetNum(Planned.Num());
		for (int32 I = 0; I < Planned.Num(); ++I) PlanOrder[I] = I;
		std::stable_sort(PlanOrder.GetData(), PlanOrder.GetData() + PlanOrder.Num(), [&](int32 A, int32 B)
		{
			const FPlanSort& X = PlanSort[A];
			const FPlanSort& Y = PlanSort[B];
			if (X.IsSub != Y.IsSub) return X.IsSub < Y.IsSub;
			if (X.Scarce != Y.Scarce) return X.Scarce < Y.Scarce;
			if (X.Area != Y.Area) return X.Area > Y.Area;
			if (X.TypeOrder != Y.TypeOrder) return X.TypeOrder < Y.TypeOrder;
			return X.Seq < Y.Seq;
		});
		TArray<FPlanned> PlannedSorted;
		for (int32 I : PlanOrder) PlannedSorted.Add(Planned[I]);
		Planned = MoveTemp(PlannedSorted);

		FMAPyRandom NameRng = Stream(330);
		TArray<FString> TakenNames;

		struct FSuburbCtx { bool bValid = false; int32 BigIndex = -1; double GapCentre = 0.0; double Span = 0.0; };
		TArray<uint8> DryMask;
		DryMask.SetNum(N);
		for (int32 I = 0; I < N; ++I) DryMask[I] = WaterKind[I] == TEXT('.') ? 1 : 0;
		TArray<int32> Nbs4;
		Nbs4.Reserve(4);

		auto ScoreCell = [&](const FString& Name, int32 Cell, double NewRadiusM, const FSuburbCtx* SuburbCtx) -> double
		{
			const FOrderedJsonValue* Cfg = CfgOf(Name);
			int32 C = 0, Rr = 0;
			ColRow(Cell, Cols, C, Rr);
			const double Hnorm = ((double)Heights[Cell] - MinLandH) / SpanH;
			bool bCoastNb = false;
			Neighbours4(Cell, Cols, Rows, Nbs4);
			for (int32 Nb : Nbs4)
			{
				if (WaterKind[Nb] == TEXT('S')) { bCoastNb = true; break; }
			}
			const double VCoast = bCoastNb ? 1.0 : 0.0;
			const double VNearSea = 1.0 - FMath::Min((double)DistSea[Cell] * CellM / 3000.0, 1.0);
			const double VNearRiver = 1.0 - FMath::Min((double)DistRiver[Cell] * CellM / 2000.0, 1.0);
			const double VFlat = 1.0 - FMath::Min((double)Slopes[Cell] / 40.0, 1.0);
			const double VHigh = Hnorm;
			const double VLow = 1.0 - Hnorm;
			const double VNearEdge = 1.0 - FMath::Min((double)EdgeDist[Cell] / 2000.0, 1.0);
			const double Num = std::hypot((double)C - CentreC, (double)Rr - CentreR) * (double)CellM;
			const double Den = (0.5 * std::hypot((double)Cols, (double)Rows)) * (double)CellM;
			const double VCentral = 1.0 - FMath::Min(Num / Den, 1.0);
			const double VLowForest = Forest[Cell] ? 0.0 : 1.0;
			double S = 0.0;
			const FOrderedJsonValue* Pref = JGet(Cfg, TEXT("prefer"));
			if (Pref && Pref->Type == FOrderedJsonValue::EType::Object)
			{
				for (const TPair<FString, TUniquePtr<FOrderedJsonValue>>& Pair : Pref->Obj)
				{
					double V = 0.0;
					bool bKnown = true;
					if (Pair.Key == TEXT("coast")) V = VCoast;
					else if (Pair.Key == TEXT("near_sea")) V = VNearSea;
					else if (Pair.Key == TEXT("near_river")) V = VNearRiver;
					else if (Pair.Key == TEXT("flat")) V = VFlat;
					else if (Pair.Key == TEXT("high_ground")) V = VHigh;
					else if (Pair.Key == TEXT("low_height")) V = VLow;
					else if (Pair.Key == TEXT("near_edge")) V = VNearEdge;
					else if (Pair.Key == TEXT("central")) V = VCentral;
					else if (Pair.Key == TEXT("low_forest")) V = VLowForest;
					else bKnown = false;
					if (bKnown)
					{
						S += AsD(Pair.Value.Get(), 0.0) * V;
					}
				}
			}
			if (SuburbCtx && SuburbCtx->bValid)
			{
				const double BigRadius = Placed[SuburbCtx->BigIndex].RadiusM;
				const double Span = FMath::Max(SuburbCtx->Span, 1.0);
				S += 1.5 * (1.0 - ClampD((SuburbCtx->GapCentre - (BigRadius + NewRadiusM)) / Span, 0.0, 1.0));
			}
			return S;
		};

		auto EdgeOk = [&](int32 Cell, double RadiusM, double MaxSector) -> bool
		{
			const double Need = RadiusM * MaxSector + EdgeMargin;
			double W = 0, E2 = 0, N2 = 0, S = 0;
			SideDist(Cell, W, E2, N2, S);
			return !(W < Need || E2 < Need || N2 < Need || S < Need);
		};

		struct FConfig { bool bRelaxed = false; double GapScale = 1.0; double Ratio = 0.72; };
		Placed.Reset();
		// FLASH-10: footprints must stay pairwise disjoint.
		TArray<uint8> PlacedCellMask;
		PlacedCellMask.Init(0, N);
		for (const FPlanned& Plan : Planned)
		{
			const FString& Name = Plan.Name;
			const FOrderedJsonValue* Cfg = CfgOf(Name);
			const double AreaTarget = Plan.Area;
			const double RadiusM = std::sqrt((AreaTarget * 1e6) / Pi);
			const double RadiusCells = RadiusM / (double)CellM;
			const bool bIsSuburb = NeedsHasBiggerTown(Cfg);
			double SectorFactors[12];
			for (int32 S = 0; S < 12; ++S)
			{
				SectorFactors[S] = Rng.Uniform(0.78, 1.22);
			}
			TArray<double> SectorArr;
			SectorArr.Reserve(12);
			double MaxSector = SectorFactors[0];
			for (int32 S = 0; S < 12; ++S)
			{
				SectorArr.Add(SectorFactors[S]);
				MaxSector = FMath::Max(MaxSector, SectorFactors[S]);
			}
			const double Expected = (Pi * RadiusCells) * RadiusCells;
			const bool bCoastalType = ContainsString(JGet(Cfg, TEXT("needs")), TEXT("coast"));
			const double BaseRatio = bCoastalType ? 0.55 : 0.72;
			TArray<FConfig> Configs;
			if (bIsSuburb)
			{
				Configs.Add({false, 1.0, BaseRatio});
				Configs.Add({false, 1.8, BaseRatio});
				Configs.Add({true, 1.8, BaseRatio - 0.15});
			}
			else
			{
				Configs.Add({false, 1.0, BaseRatio});
				Configs.Add({true, 1.0, BaseRatio - 0.1});
				Configs.Add({true, 1.0, 0.35});
				if (Name == TEXT("port_city"))
				{
					Configs.Add({true, 1.0, 0.25});
				}
			}
			bool bChosen = false;
			int32 ChosenCand = -1;
			TArray<int32> ChosenCells;
			int32 ChosenCi = -1;
			for (int32 Ci = 0; Ci < Configs.Num() && !bChosen; ++Ci)
			{
				const FConfig& CfgC = Configs[Ci];
				struct FScored { double Neg = 0.0; int32 Cell = 0; };
				TArray<FScored> Scored;
				for (int32 Cell : Allowed)
				{
					if (WaterKind[Cell] != TEXT('.')) continue;
					if (!NeedsOk(Name, Cell, CfgC.bRelaxed)) continue;
					if (!EdgeOk(Cell, RadiusM, MaxSector)) continue;
					FSuburbCtx SubCtx;
					bool bOk = true;
					if (bIsSuburb)
					{
						FSuburbCtx BestCtx;
						const double GapMin = JGetD(Scfg, TEXT("suburb_min_gap_m"), 100.0);
						const double GapMax = JGetD(Scfg, TEXT("suburb_max_gap_m"), 1200.0) * CfgC.GapScale;
						for (int32 Bi = 0; Bi < Placed.Num(); ++Bi)
						{
							if (Placed[Bi].AreaTarget <= AreaTarget * 1.4) continue;
							const double D = DistCells(Cell, Placed[Bi].CentreCell, Cols) * (double)CellM;
							const double Lo = Placed[Bi].RadiusM + RadiusM + GapMin;
							const double Hi = Placed[Bi].RadiusM + RadiusM + GapMax;
							if (Lo <= D && D <= Hi)
							{
								BestCtx.bValid = true;
								BestCtx.BigIndex = Bi;
								BestCtx.GapCentre = D;
								BestCtx.Span = GapMax - GapMin;
							}
						}
						if (!BestCtx.bValid) continue;
						SubCtx = BestCtx;
					}
					else
					{
						for (const FInternalSettlement& Other : Placed)
						{
							const double D = DistCells(Cell, Other.CentreCell, Cols) * (double)CellM;
							const double Need = (Other.RadiusM + RadiusM) * JGetD(Scfg, TEXT("min_separation_factor"), 1.15)
								+ JGetD(Scfg, TEXT("min_centre_gap_m"), 400.0);
							if (D < Need)
							{
								bOk = false;
								break;
							}
						}
						if (!bOk) continue;
					}
					for (int32 Oi = 0; Oi < Placed.Num(); ++Oi)
					{
						if (bIsSuburb && SubCtx.bValid && Oi == SubCtx.BigIndex) continue;
						if (DistCells(Cell, Placed[Oi].CentreCell, Cols) * (double)CellM < (Placed[Oi].RadiusM + RadiusM) * 0.9)
						{
							bOk = false;
							break;
						}
					}
					if (!bOk) continue;
					const double Sc = ScoreCell(Name, Cell, RadiusM, SubCtx.bValid ? &SubCtx : nullptr);
					const double Jitter = Rng.Uniform(0.0, 0.05);
					Scored.Add({-(Sc + Jitter), Cell});
				}
				std::stable_sort(Scored.GetData(), Scored.GetData() + Scored.Num(), [](const FScored& A, const FScored& B)
				{
					if (A.Neg != B.Neg) return A.Neg < B.Neg;
					return A.Cell < B.Cell;
				});
				const int32 Limit = bCoastalType ? 900 : 400;
				const int32 MinCells = FMath::Max(5, TruncInt(Expected * 0.25));
				for (int32 K = 0; K < Scored.Num() && K < Limit; ++K)
				{
					const int32 Cand = Scored[K].Cell;
					TArray<int32> Cells;
					int32 Geom = 0;
					Footprint(Cand, RadiusCells, SectorArr, Cols, Rows, DryMask, Cells, Geom);
					if (Geom <= 0) continue;
					bool bInside = true;
					for (int32 J : Cells)
					{
						double W = 0, E2 = 0, N2 = 0, S = 0;
						SideDist(J, W, E2, N2, S);
						if (W < EdgeMargin || E2 < EdgeMargin || N2 < EdgeMargin || S < EdgeMargin)
						{
							bInside = false;
							break;
						}
					}
					if (!bInside) continue;
					// FLASH-10: nominal-radius spacing misses irregular sector
					// arms (up to 1.22x) and the suburb-parent skip, so reject
					// any footprint sharing a cell with a placed settlement.
					bool bOverlapsPlaced = false;
					for (int32 J : Cells)
					{
						if (PlacedCellMask[J])
						{
							bOverlapsPlaced = true;
							break;
						}
					}
					if (bOverlapsPlaced) continue;
					const double LandRatio = (double)Cells.Num() / (double)Geom;
					if (LandRatio >= CfgC.Ratio && Cells.Num() >= MinCells)
					{
						bChosen = true;
						ChosenCand = Cand;
						ChosenCells = MoveTemp(Cells);
						ChosenCi = Ci;
						break;
					}
				}
			}
			if (!bChosen)
			{
				Clamped.Add(FString::Printf(TEXT("%s: no site passed site rules (planned area %.2f km2)"), *Name, AreaTarget));
				continue;
			}
			if (ChosenCi > 0)
			{
				Clamped.Add(FString::Printf(TEXT("%s: site rules relaxed to place %s"), *Name,
					bIsSuburb ? TEXT("suburb annulus") : TEXT("needs/footprint")));
			}
			const FString Sname = MakeName(NameRng, TakenNames);
			const double ActualArea = ((double)ChosenCells.Num() * (double)CellM * (double)CellM) / 1e6;
			FInternalSettlement Rec;
			Rec.Id = FString::Printf(TEXT("s%02d"), Placed.Num() + 1);
			Rec.Name = Sname;
			Rec.Type = Name;
			Rec.CentreCell = ChosenCand;
			Rec.Cells = MoveTemp(ChosenCells);
			Rec.AreaTarget = AreaTarget;
			Rec.AreaActual = ActualArea;
			Rec.RadiusM = RadiusM;
			Rec.PSeq = Plan.Seq;
			Rec.Centre = CellCentre(ChosenCand, Cols, CellM);
			Placed.Add(MoveTemp(Rec));
			for (int32 J : Placed.Last().Cells) PlacedCellMask[J] = 1;
		}

		if (Placed.Num() > 0)
		{
			auto ApplyTrim = [&](FInternalSettlement& Rec, int32 CapCells) -> bool
			{
				if (CapCells < 5 || Rec.Cells.Num() <= CapCells)
				{
					return false;
				}
				const int32 Centre = Rec.CentreCell;
				TArray<int32> Keep = Rec.Cells;
				std::stable_sort(Keep.GetData(), Keep.GetData() + Keep.Num(), [&](int32 A, int32 B)
				{
					const double Da = DistCells(A, Centre, Cols);
					const double Db = DistCells(B, Centre, Cols);
					if (Da != Db) return Da < Db;
					return A < B;
				});
				Keep.SetNum(FMath::Min(CapCells, Keep.Num()));
				if (!Keep.Contains(Centre))
				{
					Keep.Add(Centre);
				}
				Keep.Sort();
				Rec.Cells = MoveTemp(Keep);
				Rec.AreaActual = ((double)Rec.Cells.Num() * (double)CellM * (double)CellM) / 1e6;
				Rec.RadiusM = std::sqrt(((double)FMath::Max(Rec.Cells.Num(), 1) * (double)CellM * (double)CellM) / Pi);
				return true;
			};
			int32 LargestIdx = 0;
			for (int32 I = 1; I < Placed.Num(); ++I)
			{
				const int32 A = Placed[I].Cells.Num(), B = Placed[LargestIdx].Cells.Num();
				if (A > B || (A == B && Placed[I].CentreCell < Placed[LargestIdx].CentreCell))
				{
					LargestIdx = I;
				}
			}
			const int32 LargestCells = Placed[LargestIdx].Cells.Num();
			bool bTrimmed = false;
			for (int32 I = 0; I < Placed.Num(); ++I)
			{
				if (I == LargestIdx) continue;
				const int32 Cap = TruncInt((double)LargestCells / SizeFactor);
				const bool bT = ApplyTrim(Placed[I], Cap);
				bTrimmed = bT || bTrimmed;
			}
			TArray<int32> TownCells;
			for (const FInternalSettlement& Rec : Placed)
			{
				if (SizeClassOf(Rec.Type) == TEXT("town")) TownCells.Add(Rec.Cells.Num());
			}
			if (TownCells.Num() > 0)
			{
				int32 MinTown = TownCells[0];
				for (int32 Ncells : TownCells) MinTown = FMath::Min(MinTown, Ncells);
				int32 VillageCapCells = TruncInt(JGetD(Scfg, TEXT("village_max_km2"), 0.3) * 1e6 / ((double)CellM * (double)CellM));
				VillageCapCells = FMath::Min(VillageCapCells, TruncInt(0.95 * (double)MinTown));
				for (int32 I = 0; I < Placed.Num(); ++I)
				{
					if (I != LargestIdx && SizeClassOf(Placed[I].Type) == TEXT("village"))
					{
						const bool bT = ApplyTrim(Placed[I], VillageCapCells);
						bTrimmed = bT || bTrimmed;
					}
				}
			}
			if (bTrimmed)
			{
				Clamped.Add(FString::Printf(TEXT("settlements.size_order: placed footprints trimmed so the largest is at least %.1fx any other settlement and villages are smallest"), SizeFactor));
			}

			TArray<int32> SortedIdx;
			SortedIdx.SetNum(Placed.Num());
			for (int32 I = 0; I < Placed.Num(); ++I) SortedIdx[I] = I;
			std::stable_sort(SortedIdx.GetData(), SortedIdx.GetData() + SortedIdx.Num(), [&](int32 A, int32 B)
			{
				const double AA = Placed[A].AreaActual, BA = Placed[B].AreaActual;
				if (AA != BA) return AA > BA;
				return Placed[A].CentreCell < Placed[B].CentreCell;
			});
			for (int32 I = 0; I < Placed.Num(); ++I)
			{
				int32 Rank = 0;
				for (int32 K = 0; K < SortedIdx.Num(); ++K)
				{
					if (SortedIdx[K] == I) { Rank = K; break; }
				}
				Placed[I].Rank = Rank;
				Placed[I].bIsLargest = (Rank == 0);
			}
		}
	}

	void FWorldRoller::AssignDistricts(const TArray<int32>& Unused, TArray<FInternalSettlement>& Placed,
		const TArray<int32>& DistSea, const TArray<uint8>& Forest, const TArray<uint8>& RiverMask)
	{
		(void)Unused;
		const FOrderedJsonValue* Mixes = JGet(R(TEXT("settlements")), TEXT("districts"));
		struct FDistrictMix { FString Name; double Lo = 0.0; double Hi = 0.0; };
		for (int32 Si = 0; Si < Placed.Num(); ++Si)
		{
			FInternalSettlement& S = Placed[Si];
			FMAPyRandom Rng = Stream(400 + Si);
			const FOrderedJsonValue* Mix = JGet(Mixes, *S.Type);
			TArray<FDistrictMix> Items;
			if (Mix && Mix->Type == FOrderedJsonValue::EType::Object)
			{
				for (const TPair<FString, TUniquePtr<FOrderedJsonValue>>& Pair : Mix->Obj)
				{
					if (Pair.Key.StartsWith(TEXT("_"))) continue;
					const FOrderedJsonValue* V = Pair.Value.Get();
					if (!V || V->Type != FOrderedJsonValue::EType::Array || V->Arr.Num() < 2) continue;
					Items.Add({Pair.Key, AsD(V->Arr[0].Get(), 0.0), AsD(V->Arr[1].Get(), 0.0)});
				}
			}
			TArray<int32> Cells = S.Cells;
			TArray<uint8> CellSet;
			CellSet.Init(0, N);
			for (int32 C : Cells) CellSet[C] = 1;
			bool bCoastalHere = false;
			for (int32 C : Cells)
			{
				if ((double)DistSea[C] * CellM <= 2.0 * (double)CellM)
				{
					bCoastalHere = true;
					break;
				}
			}
			TArray<FDistrictMix> Kept;
			for (const FDistrictMix& It : Items)
			{
				if (It.Name == TEXT("harbour") && !bCoastalHere)
				{
					Clamped.Add(FString::Printf(TEXT("%s.districts: harbour dropped in %s (not coastal)"), *S.Type, *S.Name));
					continue;
				}
				Kept.Add(It);
			}
			if (Kept.Num() == 0)
			{
				Kept.Add({TEXT("residential"), 100.0, 100.0});
			}

			auto SampleShares = [&](const TArray<FDistrictMix>& MixItems) -> TArray<double>
			{
				TArray<double> Vals;
				Vals.Reserve(MixItems.Num());
				for (const FDistrictMix& It : MixItems)
				{
					Vals.Add(Rng.Uniform(It.Lo, It.Hi));
				}
				double Total = 0.0;
				for (double V : Vals) Total += V;
				if (Total == 0.0) Total = 1.0;
				for (int32 I = 0; I < Vals.Num(); ++I)
				{
					Vals[I] = Vals[I] / Total * 100.0;
				}
				for (int32 Iter = 0; Iter < 40; ++Iter)
				{
					for (int32 I = 0; I < Vals.Num(); ++I)
					{
						Vals[I] = ClampD(Vals[I], MixItems[I].Lo, MixItems[I].Hi);
					}
					double Sum = 0.0;
					for (double V : Vals) Sum += V;
					double Diff = 100.0 - Sum;
					if (std::abs(Diff) < 1e-9) break;
					TArray<int32> Order;
					Order.SetNum(Vals.Num());
					for (int32 I = 0; I < Vals.Num(); ++I) Order[I] = I;
					Rng.Shuffle(Order);
					for (int32 I : Order)
					{
						if (std::abs(Diff) < 1e-9) break;
						const double Lo = MixItems[I].Lo;
						const double Hi = MixItems[I].Hi;
						if (Diff > 0)
						{
							const double Take = FMath::Min(Hi - Vals[I], Diff);
							Vals[I] += Take;
							Diff -= Take;
						}
						else
						{
							const double Take = FMath::Min(Vals[I] - Lo, -Diff);
							Vals[I] -= Take;
							Diff += Take;
						}
					}
				}
				return Vals;
			};

			TArray<double> Shares = SampleShares(Kept);
			const int32 N2 = Cells.Num();
			if (N2 < Kept.Num())
			{
				TArray<int32> Order;
				Order.SetNum(Kept.Num());
				for (int32 I = 0; I < Kept.Num(); ++I) Order[I] = I;
				std::stable_sort(Order.GetData(), Order.GetData() + Order.Num(), [&](int32 A, int32 B)
				{
					if (Shares[A] != Shares[B]) return Shares[A] > Shares[B];
					return A < B;
				});
				const int32 KeepN = FMath::Max(1, N2);
				TArray<int32> KeepIdx;
				KeepIdx.SetNum(FMath::Min(KeepN, Order.Num()));
				for (int32 I = 0; I < KeepIdx.Num(); ++I) KeepIdx[I] = Order[I];
				KeepIdx.Sort();
				TArray<FDistrictMix> Kept2;
				TArray<double> Shares2;
				for (int32 I : KeepIdx)
				{
					Kept2.Add(Kept[I]);
					Shares2.Add(Shares[I]);
				}
				Kept = MoveTemp(Kept2);
				double Tot = 0.0;
				for (double V : Shares2) Tot += V;
				if (Tot == 0.0) Tot = 1.0;
				for (int32 I = 0; I < Shares2.Num(); ++I)
				{
					Shares2[I] = Shares2[I] / Tot * 100.0;
				}
				Shares = MoveTemp(Shares2);
			}

			TArray<double> Raw;
			TArray<int32> Targets;
			Raw.Reserve(Shares.Num());
			Targets.Reserve(Shares.Num());
			for (double Sh : Shares)
			{
				const double Rv = Sh / 100.0 * (double)N2;
				Raw.Add(Rv);
				Targets.Add(FMath::Max(1, TruncInt(std::floor(Rv))));
			}
			auto SumTargets = [&]() -> int32
			{
				int32 Sum = 0;
				for (int32 V : Targets) Sum += V;
				return Sum;
			};
			while (SumTargets() > N2)
			{
				int32 BestI = 0;
				for (int32 J = 1; J < Targets.Num(); ++J)
				{
					if (Targets[J] > Targets[BestI]) BestI = J;
				}
				if (Targets[BestI] <= 1) break;
				--Targets[BestI];
			}
			TArray<int32> Fracs;
			Fracs.SetNum(Raw.Num());
			for (int32 I = 0; I < Raw.Num(); ++I) Fracs[I] = I;
			std::stable_sort(Fracs.GetData(), Fracs.GetData() + Fracs.Num(), [&](int32 A, int32 B)
			{
				const double FA = Raw[A] - std::floor(Raw[A]);
				const double FB = Raw[B] - std::floor(Raw[B]);
				if (FA != FB) return FA > FB;
				return A < B;
			});
			int32 FracK = 0;
			while (SumTargets() < N2 && Fracs.Num() > 0)
			{
				Targets[Fracs[FracK % Fracs.Num()]] += 1;
				++FracK;
			}

			const int32 Centre = S.CentreCell;
			int32 CC = 0, CR = 0;
			ColRow(Centre, Cols, CC, CR);
			const double RadiusCells = FMath::Max(1.0, std::sqrt((double)Cells.Num() / Pi));

			const TCHAR* AngleKeys[5] = {TEXT("old_town"), TEXT("civic"), TEXT("commercial_strip"), TEXT("residential"), TEXT("suburbs")};
			double Angles[5];
			for (int32 I = 0; I < 5; ++I)
			{
				Angles[I] = Rng.Uniform(0.0, 2.0 * Pi);
			}
			auto AngleOf = [&](const FString& Kind, double& Out) -> bool
			{
				for (int32 I = 0; I < 5; ++I)
				{
					if (Kind == AngleKeys[I]) { Out = Angles[I]; return true; }
				}
				return false;
			};
			auto DistCentre = [&](int32 Cell) -> double
			{
				int32 C = 0, Rr = 0;
				ColRow(Cell, Cols, C, Rr);
				return std::hypot((double)C - (double)CC, (double)Rr - (double)CR);
			};
			auto TargetPoint = [&](double RadiusFrac, double Ang, double& Tx, double& Ty)
			{
				Tx = (double)CC + (((std::cos(Ang) * RadiusFrac) * RadiusCells) * 1.6);
				Ty = (double)CR + (((std::sin(Ang) * RadiusFrac) * RadiusCells) * 1.6);
			};
			auto ScoreSimple = [&](int32 Cell, const FString& Kind) -> double
			{
				int32 C = 0, Rr = 0;
				ColRow(Cell, Cols, C, Rr);
				const double Dc = DistCentre(Cell);
				if (Kind == TEXT("harbour"))
				{
					return -(double)DistSea[Cell] * 100.0 + Dc * 0.3;
				}
				if (Kind == TEXT("industrial"))
				{
					return Dc * 2.0 - (double)FMath::Min(FMath::Min(C, Rr), FMath::Min(Cols - 1 - C, Rows - 1 - Rr)) * 0.25;
				}
				if (Kind == TEXT("suburbs"))
				{
					return Dc * 1.5;
				}
				if (Kind == TEXT("park"))
				{
					const double NearRiver = RiverMask[Cell] ? 0.0 : 1.0;
					double Score = Dc * 0.4 - NearRiver * 3.0;
					if (Forest[Cell]) Score += 2.0;
					TArray<int32> Pnbs;
					Neighbours4(Cell, Cols, Rows, Pnbs);
					for (int32 Nb : Pnbs)
					{
						if (RiverMask[Nb]) { Score += 3.0; break; }
					}
					return Score;
				}
				double Ang = 0.0;
				if (AngleOf(Kind, Ang))
				{
					double Frac = 0.0;
					if (Kind == TEXT("old_town")) Frac = 0.35;
					else if (Kind == TEXT("civic")) Frac = 0.28;
					else if (Kind == TEXT("commercial_strip")) Frac = 0.55;
					else if (Kind == TEXT("residential")) Frac = 0.65;
					else if (Kind == TEXT("suburbs")) Frac = 0.95;
					double Tx = 0.0, Ty = 0.0;
					TargetPoint(Frac, Ang, Tx, Ty);
					return -std::hypot((double)C - Tx, (double)Rr - Ty);
				}
				return Dc * 0.5;
			};

			TArray<int32> SortedCells = Cells;
			SortedCells.Sort();
			TArray<uint8> Used;
			Used.Init(0, N);
			auto PickSeed = [&](auto&& ScoreFn) -> int32
			{
				int32 Best = -1;
				bool bHasBest = false;
				double BestScore = 0.0;
				for (int32 Cell : SortedCells)
				{
					if (Used[Cell]) continue;
					double Sc = ScoreFn(Cell);
					const double Jitter = Rng.Uniform(0.0, 1e-6);
					Sc += Jitter;
					if (!bHasBest || Sc > BestScore)
					{
						bHasBest = true;
						BestScore = Sc;
						Best = Cell;
					}
				}
				return Best;
			};

			TArray<int32> Seeds;
			Seeds.Init(-1, Kept.Num());
			for (int32 Ki = 0; Ki < Kept.Num(); ++Ki)
			{
				const FString& Name = Kept[Ki].Name;
				if (Name == TEXT("downtown"))
				{
					if (CellSet[Centre])
					{
						Seeds[Ki] = Centre;
					}
					else
					{
						Seeds[Ki] = PickSeed([&](int32 C) -> double { return -DistCentre(C); });
					}
				}
				else
				{
					bool bHasInd = false;
					int32 IndPos = -1;
					for (int32 I = 0; I < Kept.Num(); ++I)
					{
						if (Kept[I].Name == TEXT("industrial"))
						{
							if (Seeds[I] >= 0) bHasInd = true;
							if (IndPos < 0) IndPos = I;
						}
					}
					if (Name == TEXT("suburbs") && bHasInd)
					{
						int32 Ic = 0, Ir = 0;
						ColRow(Seeds[IndPos], Cols, Ic, Ir);
						double Ivx = (double)(Ic - CC);
						double Ivy = (double)(Ir - CR);
						double Ilen = std::hypot(Ivx, Ivy);
						if (Ilen == 0.0) Ilen = 1.0;
						Ivx = Ivx / Ilen;
						Ivy = Ivy / Ilen;
						const double Fivx = Ivx, Fivy = Ivy;
						Seeds[Ki] = PickSeed([&](int32 Cell) -> double
						{
							int32 C = 0, Rr = 0;
							ColRow(Cell, Cols, C, Rr);
							const double Vx = (double)(C - CC);
							const double Vy = (double)(Rr - CR);
							double Vl = std::hypot(Vx, Vy);
							if (Vl == 0.0) Vl = 1.0;
							return DistCentre(Cell) * 1.5 - (((Vx / Vl) * Fivx + (Vy / Vl) * Fivy)) * 3.0;
						});
					}
					else
					{
						const FString Kind = Name;
						Seeds[Ki] = PickSeed([&](int32 C) -> double { return ScoreSimple(C, Kind); });
					}
				}
				if (Seeds[Ki] >= 0)
				{
					Used[Seeds[Ki]] = 1;
				}
			}

			TArray<int32> AssignedOwner;
			AssignedOwner.Init(-1, N);
			TArray<int32> Counts;
			Counts.Init(0, Kept.Num());
			std::vector<std::priority_queue<FHeapDblInt, std::vector<FHeapDblInt>, FHeapDblIntGreater>> Heaps(Kept.Num());
			int32 AssignedCount = 0;
			TArray<int32> Nbs;
			Nbs.Reserve(4);
			for (int32 I = 0; I < Seeds.Num(); ++I)
			{
				const int32 Sd = Seeds[I];
				if (Sd < 0) continue;
				AssignedOwner[Sd] = I;
				++AssignedCount;
				++Counts[I];
				int32 Sc = 0, Sr = 0;
				ColRow(Sd, Cols, Sc, Sr);
				Neighbours4(Sd, Cols, Rows, Nbs);
				for (int32 Nb : Nbs)
				{
					if (CellSet[Nb])
					{
						int32 Nc = 0, Nr = 0;
						ColRow(Nb, Cols, Nc, Nr);
						Heaps[I].push({std::hypot((double)(Nc - Sc), (double)(Nr - Sr)), Nb});
					}
				}
			}
			int32 Fallback = 0;
			int32 Guard = 0;
			while (AssignedCount < N2 && Guard < N2 * 4 + 100)
			{
				++Guard;
				int32 BestI = -1;
				double BestRatio = 0.0;
				for (int32 I = 0; I < Kept.Num(); ++I)
				{
					if (Heaps[I].empty() || Counts[I] >= Targets[I]) continue;
					const double Ratio = (double)(Targets[I] - Counts[I]) / (double)FMath::Max(Targets[I], 1);
					if (BestI < 0 || Ratio > BestRatio)
					{
						BestRatio = Ratio;
						BestI = I;
					}
				}
				if (BestI < 0) break;
				int32 PlacedCell = -1;
				while (!Heaps[BestI].empty())
				{
					const FHeapDblInt Top = Heaps[BestI].top();
					Heaps[BestI].pop();
					if (AssignedOwner[Top.B] < 0)
					{
						PlacedCell = Top.B;
						break;
					}
				}
				if (PlacedCell < 0) continue;
				AssignedOwner[PlacedCell] = BestI;
				++AssignedCount;
				++Counts[BestI];
				int32 Sc = 0, Sr = 0;
				ColRow(Seeds[BestI], Cols, Sc, Sr);
				Neighbours4(PlacedCell, Cols, Rows, Nbs);
				for (int32 Nb : Nbs)
				{
					if (CellSet[Nb] && AssignedOwner[Nb] < 0)
					{
						int32 Nc = 0, Nr = 0;
						ColRow(Nb, Cols, Nc, Nr);
						Heaps[BestI].push({std::hypot((double)(Nc - Sc), (double)(Nr - Sr)), Nb});
					}
				}
			}
			if (AssignedCount < N2)
			{
				for (int32 Cell : SortedCells)
				{
					if (AssignedOwner[Cell] >= 0) continue;
					++Fallback;
					TArray<int32> Pool;
					for (int32 I = 0; I < Kept.Num(); ++I)
					{
						if (Counts[I] < Targets[I]) Pool.Add(I);
					}
					if (Pool.Num() == 0)
					{
						for (int32 I = 0; I < Kept.Num(); ++I) Pool.Add(I);
					}
					int32 BestI = Pool[0];
					double BestDist = Seeds[BestI] >= 0 ? DistCells(Cell, Seeds[BestI], Cols) : (double)InfDist;
					for (int32 PIdx = 1; PIdx < Pool.Num(); ++PIdx)
					{
						const int32 I = Pool[PIdx];
						const double D = Seeds[I] >= 0 ? DistCells(Cell, Seeds[I], Cols) : (double)InfDist;
						if (D < BestDist)
						{
							BestDist = D;
							BestI = I;
						}
					}
					AssignedOwner[Cell] = BestI;
					++AssignedCount;
					++Counts[BestI];
				}
			}
			TArray<FInternalDistrict> Districts;
			for (int32 I = 0; I < Kept.Num(); ++I)
			{
				FInternalDistrict D;
				D.Type = Kept[I].Name;
				for (int32 Cell : SortedCells)
				{
					if (AssignedOwner[Cell] == I) D.Cells.Add(Cell);
				}
				const int32 SeedCell = Seeds[I];
				D.bHasSeedCell = SeedCell >= 0;
				D.SeedCell = SeedCell;
				D.Centre = SeedCell >= 0 ? CellCentre(SeedCell, Cols, CellM) : S.Centre;
				D.AreaKm2 = R2(((double)D.Cells.Num() * (double)CellM * (double)CellM) / 1e6);
				D.SharePct = R2((double)D.Cells.Num() / (double)FMath::Max(N2, 1) * 100.0);
				D.TargetSharePct = R2(Shares[I]);
				Districts.Add(MoveTemp(D));
			}
			S.Districts = MoveTemp(Districts);
			S.DistrictFallbackCells = Fallback;
		}
	}

	TArray<FVector2D> SimplifyPolyline(const TArray<FVector2D>& Points)
	{
		if (Points.Num() <= 2)
		{
			return Points;
		}
		TArray<FVector2D> Out;
		Out.Reserve(Points.Num());
		Out.Add(Points[0]);
		for (int32 I = 1; I < Points.Num() - 1; ++I)
		{
			const FVector2D& A = Points[I - 1];
			const FVector2D& B = Points[I];
			const FVector2D& C = Points[I + 1];
			if ((B.X - A.X) * (C.Y - B.Y) != (B.Y - A.Y) * (C.X - B.X))
			{
				Out.Add(Points[I]);
			}
		}
		Out.Add(Points.Last());
		return Out;
	}

	void FWorldRoller::BuildRoads(const TArray<FInternalSettlement>& Placed, const TArray<int32>& Heights,
		const TArray<TCHAR>& WaterKind, const TArray<uint8>& RiverMask,
		TArray<FInternalRoad>& Roads, TArray<FInternalBridge>& Bridges)
	{
		Roads.Reset();
		Bridges.Reset();
		if (Placed.Num() == 0)
		{
			return;
		}
		TArray<int32> ByRank;
		ByRank.SetNum(Placed.Num());
		for (int32 I = 0; I < Placed.Num(); ++I) ByRank[I] = I;
		std::stable_sort(ByRank.GetData(), ByRank.GetData() + ByRank.Num(), [&](int32 A, int32 B)
		{
			const int32 Ra = Placed[A].Rank >= 0 ? Placed[A].Rank : 99;
			const int32 Rb = Placed[B].Rank >= 0 ? Placed[B].Rank : 99;
			return Ra < Rb;
		});
		const int32 Largest = ByRank[0];
		const FOrderedJsonValue* RoadRules = R(TEXT("roads"));
		const double SlopeCost = JGetD(RoadRules, TEXT("slope_cost_per_m"), 0.35);
		const double RiverCost = JGetD(RoadRules, TEXT("river_cross_cost"), 25.0) * (double)CellM;
		const double PlayableMargin = JGetD(Rules, TEXT("playable_margin_m"), 800.0);
		TArray<uint8> MarginOk;
		MarginOk.SetNum(N);
		for (int32 I = 0; I < N; ++I)
		{
			int32 C = 0, Rr = 0;
			ColRow(I, Cols, C, Rr);
			const double D1 = ((double)C + 0.5) * CellM;
			const double D2 = ((double)Cols - (double)C - 0.5) * CellM;
			const double D3 = ((double)Rr + 0.5) * CellM;
			const double D4 = ((double)Rows - (double)Rr - 0.5) * CellM;
			MarginOk[I] = (FMath::Min(FMath::Min(D1, D2), FMath::Min(D3, D4)) >= PlayableMargin) ? 1 : 0;
		}

		// Each road leaves the network built so far (at first the capital alone) wherever that reaches its town cheapest,
		// so two roads are never laid side by side. The way already travelled from the capital counts for a little, or a
		// town would be tied to the far end of another road and reached the long way round. Keep that weight well under 1:
		// two roads can then run side by side for no more than a cell or two. A bridge's own cells are no place to branch.
		const double DetourWeight = JGetD(RoadRules, TEXT("detour_weight"), 0.25);
		TArray<double> Travelled;
		Travelled.Init(0.0, N);
		const int32 Source = Placed[Largest].CentreCell;
		TArray<uint8> Network;
		Network.Init(0, N);
		Network[Source] = 1;
		// the new road's cells, from where it leaves the network to Target; none if Target is on it or out of reach
		auto RoadPath = [&](int32 Target) -> TArray<int32>
		{
			TArray<int32> Path;
			if (Network[Target]) return Path;
			TArray<double> Dist;
			Dist.Init((double)InfDist, N);
			TArray<int32> Parent;
			Parent.Init(-1, N);
			std::priority_queue<FHeapDblInt, std::vector<FHeapDblInt>, FHeapDblIntGreater> Heap;
			for (int32 I = 0; I < N; ++I)
			{
				if (Network[I] && (I == Source || !RiverMask[I]))
				{
					Dist[I] = DetourWeight * Travelled[I];
					Heap.push({Dist[I], I});
				}
			}
			while (!Heap.empty())
			{
				const FHeapDblInt Top = Heap.top();
				Heap.pop();
				const double D = Top.A;
				const int32 Cur = Top.B;
				if (D != Dist[Cur]) continue;
				if (Cur == Target) break;
				int32 CC = 0, CR = 0;
				ColRow(Cur, Cols, CC, CR);
				for (int32 K = 0; K < 8; ++K)
				{
					const int32 Dc = Neigh8[K][0], Dr = Neigh8[K][1];
					const int32 Nc = CC + Dc, Nr = CR + Dr;
					if (!(Nc >= 0 && Nc < Cols && Nr >= 0 && Nr < Rows)) continue;
					const int32 Nb = IdxOf(Nc, Nr, Cols);
					if (WaterKind[Nb] == TEXT('S') || WaterKind[Nb] == TEXT('L')) continue;
					if (!MarginOk[Nb]) continue;
					double Diag = 1.0;
					if (Dc && Dr)
					{
						Diag = std::sqrt(2.0);
						const TCHAR SideA = WaterKind[IdxOf(CC + Dc, CR, Cols)];
						const TCHAR SideB = WaterKind[IdxOf(CC, CR + Dr, Cols)];
						const bool bSideAWet = SideA == TEXT('S') || SideA == TEXT('L');
						const bool bSideBWet = SideB == TEXT('S') || SideB == TEXT('L');
						if (bSideAWet && bSideBWet) continue;
						if (WaterKind[Nb] != TEXT('R') && (SideA == TEXT('R') || SideB == TEXT('R'))) continue;
					}
					double Step = (double)CellM * Diag * (1.0 + SlopeCost * std::abs((double)(Heights[Nb] - Heights[Cur])));
					if (WaterKind[Nb] == TEXT('R'))
					{
						Step += RiverCost;
					}
					const double Nd = D + Step;
					if (Nd < Dist[Nb] - 1e-12)
					{
						Dist[Nb] = Nd;
						Parent[Nb] = Cur;
						Heap.push({Nd, Nb});
					}
				}
			}
			if (Dist[Target] >= (double)InfDist) return Path;
			for (int32 Cur = Target; Cur != -1; Cur = Parent[Cur])
			{
				Path.Add(Cur);
			}
			std::reverse(Path.GetData(), Path.GetData() + Path.Num());
			for (int32 Cell : Path)
			{
				if (!Network[Cell]) Travelled[Cell] = Travelled[Path[0]] + Dist[Cell] - Dist[Path[0]];
				Network[Cell] = 1;
			}
			return Path;
		};

		const double Widths[3] = {JGetD(RoadRules, TEXT("highway_width_m"), 24.0),
			JGetD(RoadRules, TEXT("main_width_m"), 14.0), JGetD(RoadRules, TEXT("local_width_m"), 7.0)};
		auto ClassIndex = [](const FString& Cls) -> int32
		{
			if (Cls == TEXT("highway")) return 0;
			if (Cls == TEXT("main")) return 1;
			return 2;
		};
		auto AddRoad = [&](const FString& Cls, const TArray<int32>& Cells, const FString& Label)
		{
			FInternalRoad Rd;
			Rd.Id = FString::Printf(TEXT("r%02d"), Roads.Num() + 1);
			Rd.Class = Cls;
			Rd.Label = Label;
			TArray<FVector2D> Pts;
			Pts.Reserve(Cells.Num());
			for (int32 Cell : Cells) Pts.Add(CellCentre(Cell, Cols, CellM));
			Rd.Polyline = SimplifyPolyline(Pts);
			Rd.Cells = Cells;
			Rd.WidthM = Widths[ClassIndex(Cls)];
			Roads.Add(MoveTemp(Rd));
		};

		const int32 Second = ByRank.Num() > 1 ? ByRank[1] : -1;
		if (Second >= 0)
		{
			const TArray<int32> Cells = RoadPath(Placed[Second].CentreCell);
			if (Cells.Num() > 1)
			{
				AddRoad(TEXT("highway"), Cells, FString::Printf(TEXT("%s - %s highway"), *Placed[Largest].Name, *Placed[Second].Name));
			}
		}
		for (int32 K = 1; K < ByRank.Num(); ++K)
		{
			const int32 SIdx = ByRank[K];
			if (Second >= 0 && SIdx == Second) continue;
			const TArray<int32> Cells = RoadPath(Placed[SIdx].CentreCell);
			if (Cells.Num() < 2) continue;
			AddRoad(TEXT("main"), Cells,
				FString::Printf(TEXT("%s - %s main road"), *Placed[Largest].Name, *Placed[SIdx].Name));
		}
		TArray<uint8> CellSetMask;
		CellSetMask.Init(0, N);
		for (const FInternalSettlement& S : Placed)
		{
			for (int32 C : S.Cells) CellSetMask[C] = 1;
			int32 CC = 0, CR = 0;
			ColRow(S.CentreCell, Cols, CC, CR);
			for (int32 Axis = 0; Axis < 2; ++Axis)
			{
				const int32 Dc = Axis == 0 ? 1 : 0;
				const int32 Dr = Axis == 0 ? 0 : 1;
				TArray<int32> Cells;
				Cells.Add(S.CentreCell);
				for (int32 Step = 0; Step < 2; ++Step)
				{
					const int32 Dir = Step == 0 ? 1 : -1;
					int32 C = CC, Rr = CR;
					while (true)
					{
						C += Dc * Dir;
						Rr += Dr * Dir;
						const int32 J = (C >= 0 && C < Cols && Rr >= 0 && Rr < Rows) ? IdxOf(C, Rr, Cols) : -1;
						if (J < 0 || !CellSetMask[J]) break;
						Cells.Add(J);
					}
				}
				// dedupe then sort along the axis (dc == 1 => by column, else by row)
				TArray<int32> Unique;
				Unique.Reserve(Cells.Num());
				for (int32 Cell : Cells)
				{
					if (!Unique.Contains(Cell)) Unique.Add(Cell);
				}
				Cells = MoveTemp(Unique);
				std::stable_sort(Cells.GetData(), Cells.GetData() + Cells.Num(), [&](int32 A, int32 B)
				{
					int32 AC = 0, AR = 0, BC = 0, BR = 0;
					ColRow(A, Cols, AC, AR);
					ColRow(B, Cols, BC, BR);
					return Dc ? (AC < BC) : (AR < BR);
				});
				if (Cells.Num() >= 3)
				{
					AddRoad(TEXT("local"), Cells, FString::Printf(TEXT("%s local streets (hint)"), *S.Name));
				}
			}
			for (int32 C : S.Cells) CellSetMask[C] = 0;
		}

		TArray<TArray<int32>> SeenGroups;
		for (int32 Ri = 0; Ri < Roads.Num(); ++Ri)
		{
			FInternalRoad& Road = Roads[Ri];
			if (Road.Class == TEXT("local")) continue;
			TArray<int32> Group;
			int32 PrevCell = -1;
			auto Flush = [&](const TArray<int32>& GroupCells, int32 BeforeCell)
			{
				if (GroupCells.Num() == 0) return;
				TArray<int32> Key = GroupCells;
				Key.Sort();
				for (const TArray<int32>& Existing : SeenGroups)
				{
					if (Existing == Key) return;
				}
				SeenGroups.Add(Key);
				const int32 At = BeforeCell >= 0 ? BeforeCell : GroupCells[0];
				FInternalBridge Br;
				Br.AtCell = At;
				Br.CrossesCells = GroupCells;
				Br.RoadId = Road.Id;
				Bridges.Add(Br);
				Road.Bridges.Add(CellCentre(GroupCells[GroupCells.Num() / 2], Cols, CellM));
			};
			for (int32 Cell : Road.Cells)
			{
				if (RiverMask[Cell])
				{
					Group.Add(Cell);
				}
				else
				{
					Flush(Group, PrevCell);
					Group.Reset();
				}
				PrevCell = Cell;
			}
			Flush(Group, PrevCell);
		}
	}

	double FarmPolyArea(const TArray<FVector2D>& Pts)
	{
		double Sum = 0.0;
		const int32 N2 = Pts.Num();
		for (int32 I = 0; I < N2; ++I)
		{
			const FVector2D& A = Pts[I];
			const FVector2D& B = Pts[(I + 1) % N2];
			Sum += A.X * B.Y - B.X * A.Y;
		}
		return Sum / 2.0;
	}

	void FarmPolyBBox(const TArray<FVector2D>& Poly, double& X0, double& Y0, double& X1, double& Y1)
	{
		X0 = Poly[0].X; X1 = Poly[0].X;
		Y0 = Poly[0].Y; Y1 = Poly[0].Y;
		for (int32 I = 1; I < Poly.Num(); ++I)
		{
			X0 = FMath::Min(X0, Poly[I].X);
			X1 = FMath::Max(X1, Poly[I].X);
			Y0 = FMath::Min(Y0, Poly[I].Y);
			Y1 = FMath::Max(Y1, Poly[I].Y);
		}
	}

	bool FarmPointInPoly(double Px, double Py, const TArray<FVector2D>& Poly)
	{
		bool bHit = false;
		const int32 N2 = Poly.Num();
		for (int32 I = 0; I < N2; ++I)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[(I + 1) % N2];
			if ((A.Y > Py) != (B.Y > Py) && Px < A.X + (Py - A.Y) * (B.X - A.X) / (B.Y - A.Y))
			{
				bHit = !bHit;
			}
		}
		return bHit;
	}

	double FarmPointSegDist(double Px, double Py, double Ax, double Ay, double Bx, double By)
	{
		const double Dx = Bx - Ax, Dy = By - Ay;
		double Den = Dx * Dx + Dy * Dy;
		if (Den == 0.0) Den = 1.0;
		const double Num = (Px - Ax) * Dx + (Py - Ay) * Dy;
		const double T = ClampD(Num / Den, 0.0, 1.0);
		return std::hypot(Px - Ax - T * Dx, Py - Ay - T * Dy);
	}

	bool FarmSegmentsCross(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FVector2D& D)
	{
		auto Side = [](const FVector2D& P, const FVector2D& Q, const FVector2D& R) -> int32
		{
			const double V = (Q.X - P.X) * (R.Y - P.Y) - (Q.Y - P.Y) * (R.X - P.X);
			if (std::abs(V) < 1e-9) return 0;
			return V > 0 ? 1 : -1;
		};
		auto Within = [](const FVector2D& P, const FVector2D& Q, const FVector2D& R) -> bool
		{
			return FMath::Min(P.X, Q.X) - 1e-9 <= R.X && R.X <= FMath::Max(P.X, Q.X) + 1e-9
				&& FMath::Min(P.Y, Q.Y) - 1e-9 <= R.Y && R.Y <= FMath::Max(P.Y, Q.Y) + 1e-9;
		};
		const int32 S1 = Side(A, B, C);
		const int32 S2 = Side(A, B, D);
		const int32 S3 = Side(C, D, A);
		const int32 S4 = Side(C, D, B);
		if (S1 * S2 < 0 && S3 * S4 < 0) return true;
		return (S1 == 0 && Within(A, B, C)) || (S2 == 0 && Within(A, B, D))
			|| (S3 == 0 && Within(C, D, A)) || (S4 == 0 && Within(C, D, B));
	}

	double FarmSegDist(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FVector2D& D)
	{
		if (FarmSegmentsCross(A, B, C, D)) return 0.0;
		const double D1 = FarmPointSegDist(A.X, A.Y, C.X, C.Y, D.X, D.Y);
		const double D2 = FarmPointSegDist(B.X, B.Y, C.X, C.Y, D.X, D.Y);
		const double D3 = FarmPointSegDist(C.X, C.Y, A.X, A.Y, B.X, B.Y);
		const double D4 = FarmPointSegDist(D.X, D.Y, A.X, A.Y, B.X, B.Y);
		return FMath::Min(FMath::Min(D1, D2), FMath::Min(D3, D4));
	}

	double FarmPolySegDist(const TArray<FVector2D>& Poly, const FVector2D& A, const FVector2D& B)
	{
		if (FarmPointInPoly(A.X, A.Y, Poly) || FarmPointInPoly(B.X, B.Y, Poly)) return 0.0;
		double Best = std::numeric_limits<double>::infinity();
		bool bHas = false;
		const int32 N2 = Poly.Num();
		for (int32 I = 0; I < N2; ++I)
		{
			const double D = FarmSegDist(Poly[I], Poly[(I + 1) % N2], A, B);
			if (!bHas || D < Best) { Best = D; bHas = true; }
		}
		return Best;
	}

	double FarmPolyPolyDist(const TArray<FVector2D>& Pa, const TArray<FVector2D>& Pb)
	{
		if (FarmPointInPoly(Pa[0].X, Pa[0].Y, Pb) || FarmPointInPoly(Pb[0].X, Pb[0].Y, Pa)) return 0.0;
		double Best = std::numeric_limits<double>::infinity();
		bool bHas = false;
		const int32 Na = Pa.Num(), Nb = Pb.Num();
		for (int32 I = 0; I < Na; ++I)
		{
			for (int32 J = 0; J < Nb; ++J)
			{
				const double D = FarmSegDist(Pa[I], Pa[(I + 1) % Na], Pb[J], Pb[(J + 1) % Nb]);
				if (!bHas || D < Best) { Best = D; bHas = true; }
			}
		}
		return Best;
	}

	bool FarmPolyRectOverlap(const TArray<FVector2D>& Poly, double X0, double Y0, double X1, double Y1)
	{
		for (const FVector2D& P : Poly)
		{
			if (X0 + 1e-9 < P.X && P.X < X1 - 1e-9 && Y0 + 1e-9 < P.Y && P.Y < Y1 - 1e-9)
			{
				return true;
			}
		}
		const FVector2D Corners[4] = {FVector2D(X0, Y0), FVector2D(X1, Y0), FVector2D(X1, Y1), FVector2D(X0, Y1)};
		for (int32 I = 0; I < 4; ++I)
		{
			if (FarmPointInPoly(Corners[I].X, Corners[I].Y, Poly)) return true;
		}
		const int32 N2 = Poly.Num();
		for (int32 I = 0; I < N2; ++I)
		{
			for (int32 J = 0; J < 4; ++J)
			{
				if (FarmSegmentsCross(Poly[I], Poly[(I + 1) % N2], Corners[J], Corners[(J + 1) % 4]))
				{
					return true;
				}
			}
		}
		return false;
	}

	TArray<FVector2D> FarmConvexHull(const TArray<FVector2D>& Points)
	{
		TArray<FVector2D> Pts;
		Pts.Reserve(Points.Num());
		for (const FVector2D& P : Points)
		{
			Pts.Add(FVector2D(Round6(P.X), Round6(P.Y)));
		}
		Pts.Sort([](const FVector2D& A, const FVector2D& B)
		{
			if (A.X != B.X) return A.X < B.X;
			return A.Y < B.Y;
		});
		TArray<FVector2D> Unique;
		for (const FVector2D& P : Pts)
		{
			if (Unique.Num() == 0 || Unique.Last().X != P.X || Unique.Last().Y != P.Y)
			{
				Unique.Add(P);
			}
		}
		if (Unique.Num() <= 1)
		{
			return Unique;
		}
		auto Cross = [](const FVector2D& O, const FVector2D& A, const FVector2D& B) -> double
		{
			return (A.X - O.X) * (B.Y - O.Y) - (A.Y - O.Y) * (B.X - O.X);
		};
		TArray<FVector2D> Lower;
		for (const FVector2D& P : Unique)
		{
			while (Lower.Num() >= 2 && Cross(Lower[Lower.Num() - 2], Lower.Last(), P) <= 1e-9)
			{
				Lower.Pop();
			}
			Lower.Add(P);
		}
		TArray<FVector2D> Upper;
		for (int32 I = Unique.Num() - 1; I >= 0; --I)
		{
			const FVector2D& P = Unique[I];
			while (Upper.Num() >= 2 && Cross(Upper[Upper.Num() - 2], Upper.Last(), P) <= 1e-9)
			{
				Upper.Pop();
			}
			Upper.Add(P);
		}
		TArray<FVector2D> Out;
		for (int32 I = 0; I < Lower.Num() - 1; ++I) Out.Add(Lower[I]);
		for (int32 I = 0; I < Upper.Num() - 1; ++I) Out.Add(Upper[I]);
		return Out;
	}

	double FarmNormAngle(double Deg)
	{
		double A = Deg;
		while (A <= -90.0) A += 180.0;
		while (A > 90.0) A -= 180.0;
		return A;
	}

	TArray<FVector2D> FarmFieldShape(double W, double H, double AngleDeg, FMAPyRandom& Rng)
	{
		const double Hw = W / 2.0, Hh = H / 2.0;
		const double Jx = Hw * Rng.Uniform(0.05, 0.13);
		const double Jy = Hh * Rng.Uniform(0.05, 0.13);
		TArray<FVector2D> Corners;
		Corners.Reserve(4);
		// Python corners order: (0): -hw,-hh; (1): +hw,-hh; (2): +hw,+hh; (3): -hw,+hh.
		const double Bx[4] = {-Hw, Hw, Hw, -Hw};
		const double By[4] = {-Hh, -Hh, Hh, Hh};
		for (int32 I = 0; I < 4; ++I)
		{
			const double X = Bx[I] + Rng.Uniform(-Jx, Jx);
			const double Y = By[I] + Rng.Uniform(-Jy, Jy);
			Corners.Add(FVector2D(X, Y));
		}
		TArray<FVector2D> Pts = Corners;
		TArray<int32> Sides;
		Sides.Add(0); Sides.Add(1); Sides.Add(2); Sides.Add(3);
		const double MinWh = FMath::Min(W, H);
		for (int32 Iter = 0; Iter < 2; ++Iter)
		{
			const int32 PopIdx = Rng.ChoiceIndex(Sides.Num());
			const int32 SideIdx = Sides[PopIdx];
			Sides.RemoveAt(PopIdx);
			const FVector2D& A = Corners[SideIdx];
			const FVector2D& B = Corners[(SideIdx + 1) % 4];
			const double T = Rng.Uniform(0.28, 0.72);
			const double Mx = A.X + (B.X - A.X) * T;
			const double My = A.Y + (B.Y - A.Y) * T;
			const double Dx = B.X - A.X, Dy = B.Y - A.Y;
			double Length = std::hypot(Dx, Dy);
			if (Length == 0.0) Length = 1.0;
			const double OutMag = Rng.Uniform(0.05, 0.12) * MinWh;
			Pts.Add(FVector2D(Mx + (Dy / Length) * OutMag, My - (Dx / Length) * OutMag));
		}
		TArray<FVector2D> Hull = FarmConvexHull(Pts);
		if (Hull.Num() < 5)
		{
			double SumX = 0.0, SumY = 0.0;
			for (const FVector2D& P : Hull) { SumX += P.X; SumY += P.Y; }
			const double Cx0 = SumX / (double)FMath::Max(Hull.Num(), 1);
			const double Cy0 = SumY / (double)FMath::Max(Hull.Num(), 1);
			const FVector2D& A = Hull[0];
			const FVector2D& B = Hull[1];
			const double Mx = (A.X + B.X) / 2.0;
			const double My = (A.Y + B.Y) / 2.0;
			const double Vx = Mx - Cx0, Vy = My - Cy0;
			double Length = std::hypot(Vx, Vy);
			if (Length == 0.0) Length = 1.0;
			Hull.Add(FVector2D(Mx + ((Vx / Length) * MinWh) * 0.15, My + ((Vy / Length) * MinWh) * 0.15));
			Hull = FarmConvexHull(Hull);
		}
		const double Area = std::abs(FarmPolyArea(Hull));
		const double Scale = std::sqrt(FMath::Max(W * H, 1.0) / FMath::Max(Area, 1e-9));
		double SumX2 = 0.0, SumY2 = 0.0;
		for (const FVector2D& P : Hull) { SumX2 += P.X; SumY2 += P.Y; }
		const double Gx = SumX2 / (double)Hull.Num();
		const double Gy = SumY2 / (double)Hull.Num();
		const double Ca = std::cos(Radians(AngleDeg));
		const double Sa = std::sin(Radians(AngleDeg));
		TArray<FVector2D> Out;
		Out.Reserve(Hull.Num());
		for (const FVector2D& P : Hull)
		{
			const double Dx = P.X - Gx, Dy = P.Y - Gy;
			const double Ox = ((Dx * Scale) * Ca) - ((Dy * Scale) * Sa);
			const double Oy = ((Dx * Scale) * Sa) + ((Dy * Scale) * Ca);
			Out.Add(FVector2D(Ox, Oy));
		}
		return Out;
	}

	// P322: a field is a block of farmland, and the countryside around a town is a patchwork of parcels cut from it
	// (the Barkhead map). Each cut runs across the long side of the piece, a few degrees off square, a hedgerow's width
	// wide, so the parcels come out as trapezoids with rows of their own. Pieces are convex, so a parcel stays inside
	// the field it came from and everything that cleared the field clears the parcel.
	struct FFarmParcel
	{
		TArray<FVector2D> Poly;
		double RowAngleDeg = 0.0;
	};

	// the part of a convex polygon with Normal . P <= C (bBelow) or >= C
	TArray<FVector2D> FarmClipHalfPlane(const TArray<FVector2D>& Poly, const FVector2D& Normal, double C, bool bBelow)
	{
		TArray<FVector2D> Out;
		const int32 N = Poly.Num();
		const double Sign = bBelow ? 1.0 : -1.0;
		for (int32 I = 0; I < N; ++I)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[(I + 1) % N];
			const double Da = (FVector2D::DotProduct(Normal, A) - C) * Sign;
			const double Db = (FVector2D::DotProduct(Normal, B) - C) * Sign;
			if (Da <= 0.0) Out.Add(A);
			if ((Da < 0.0 && Db > 0.0) || (Da > 0.0 && Db < 0.0))
			{
				Out.Add(A + (B - A) * (Da / (Da - Db)));
			}
		}
		return Out;
	}

	// Inset a convex polygon inward by InsetM metres; returns empty if it collapses or shrinks too far.
	TArray<FVector2D> FarmInsetConvexPoly(const TArray<FVector2D>& Poly, double InsetM)
	{
		if (Poly.Num() < 3 || InsetM <= 0.0) return Poly;
		const double SignedArea = FarmPolyArea(Poly);
		const double OrigArea = std::abs(SignedArea);
		if (OrigArea < 1e-6) return TArray<FVector2D>();
		const double Winding = SignedArea >= 0.0 ? 1.0 : -1.0;
		TArray<FVector2D> Out = Poly;
		const int32 N = Poly.Num();
		for (int32 I = 0; I < N; ++I)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[(I + 1) % N];
			const FVector2D Edge = B - A;
			const double Len = Edge.Size();
			if (Len < 1e-6) continue;
			const FVector2D Dir = Edge / Len;
			const FVector2D Inward = Winding > 0.0 ? FVector2D(-Dir.Y, Dir.X) : FVector2D(Dir.Y, -Dir.X);
			const double C = FVector2D::DotProduct(Inward, A) + InsetM;
			Out = FarmClipHalfPlane(Out, Inward, C, false);
			if (Out.Num() < 3) return TArray<FVector2D>();
		}
		const double NewArea = std::abs(FarmPolyArea(Out));
		if (NewArea < FMath::Max(600.0, OrigArea * 0.55))
		{
			return TArray<FVector2D>();
		}
		return Out;
	}

	// the smallest rectangle on one of the polygon's edges: its long axis and its sides
	void FarmBestBox(const TArray<FVector2D>& Poly, FVector2D& OutLong, double& OutLu, double& OutLv)
	{
		double BestArea = 1e300;
		OutLong = FVector2D(1.0, 0.0);
		OutLu = OutLv = 0.0;
		const int32 N = Poly.Num();
		for (int32 I = 0; I < N; ++I)
		{
			const FVector2D Edge = Poly[(I + 1) % N] - Poly[I];
			const double Len = Edge.Size();
			if (Len < 1e-6) continue;
			const FVector2D Dir = Edge / Len;
			const FVector2D Perp(-Dir.Y, Dir.X);
			double MinU = 1e300, MaxU = -1e300, MinV = 1e300, MaxV = -1e300;
			for (const FVector2D& P : Poly)
			{
				const double U = FVector2D::DotProduct(P, Dir);
				const double V = FVector2D::DotProduct(P, Perp);
				MinU = FMath::Min(MinU, U); MaxU = FMath::Max(MaxU, U);
				MinV = FMath::Min(MinV, V); MaxV = FMath::Max(MaxV, V);
			}
			const double Eu = MaxU - MinU, Ev = MaxV - MinV;
			if (Eu * Ev < BestArea)
			{
				BestArea = Eu * Ev;
				if (Eu >= Ev) { OutLong = Dir; OutLu = Eu; OutLv = Ev; }
				else { OutLong = Perp; OutLu = Ev; OutLv = Eu; }
			}
		}
	}

	void FarmSplitField(const TArray<FVector2D>& Poly, double LeafAreaM2, FMAPyRandom& Rng, int32 Depth, TArray<FFarmParcel>& Out)
	{
		if (Poly.Num() < 3) return;
		const double Area = std::abs(FarmPolyArea(Poly));
		if (Area < 900.0) return; // a sliver between two cuts
		FVector2D Long;
		double Lu = 0.0, Lv = 0.0;
		FarmBestBox(Poly, Long, Lu, Lv);
		if (Depth >= 8 || Area <= LeafAreaM2 * 1.35 || Lu < 82.0)
		{
			// one parcel: rows strictly aligned along its long (or perpendicular) edge, subtle organic tilt
			const double Along = Degrees(std::atan2(Long.Y, Long.X)) + (Rng.Random() < 0.35 ? 90.0 : 0.0);
			FFarmParcel Parcel;
			TArray<FVector2D> Inset = FarmInsetConvexPoly(Poly, 1.8);
			Parcel.Poly = Inset.Num() >= 3 ? MoveTemp(Inset) : Poly;
			Parcel.RowAngleDeg = FarmNormAngle(Along + Rng.Uniform(-4.0, 4.0));
			Out.Add(MoveTemp(Parcel));
			return;
		}
		// Subdivide parallel or perpendicular to the polygon's dominant edge with subtle +/-4-8 deg variance.
		const bool bCutAlongLong = (Lv > Lu * 0.72 && Rng.Random() < 0.35);
		const FVector2D BaseAxis = bCutAlongLong ? FVector2D(-Long.Y, Long.X) : Long;
		const double Tilt = Radians(Rng.Uniform(-7.0, 7.0));
		const FVector2D Normal(BaseAxis.X * std::cos(Tilt) - BaseAxis.Y * std::sin(Tilt),
			BaseAxis.X * std::sin(Tilt) + BaseAxis.Y * std::cos(Tilt));
		double Lo = 1e300, Hi = -1e300;
		for (const FVector2D& P : Poly)
		{
			const double D = FVector2D::DotProduct(Normal, P);
			Lo = FMath::Min(Lo, D);
			Hi = FMath::Max(Hi, D);
		}
		const double At = Lo + (Hi - Lo) * Rng.Uniform(0.38, 0.62);
		// Leaf parcels inset by ~1.8 m each, creating crisp ~3.6 m fence lanes between neighbours.
		FarmSplitField(FarmClipHalfPlane(Poly, Normal, At, true), LeafAreaM2, Rng, Depth + 1, Out);
		FarmSplitField(FarmClipHalfPlane(Poly, Normal, At, false), LeafAreaM2, Rng, Depth + 1, Out);
	}

	// P326 v4: cut a field along every World road that crosses it, leaving a verge on both sides of the road. Roads
	// run right across the farmland; each parcel is born beside a street. Returns true if any road sliced the field.
	bool FarmSlicePolyByRoads(const TArray<FVector2D>& FieldPoly, const TArray<FInternalRoad>& Roads, TArray<TArray<FVector2D>>& OutPieces)
	{
		bool bAnySlice = false;
		TArray<TArray<FVector2D>> Pieces;
		if (FieldPoly.Num() >= 3) Pieces.Add(FieldPoly);
		for (const FInternalRoad& Rd : Roads)
		{
			const int32 NPts = Rd.Polyline.Num();
			if (NPts < 2) continue;
			const double HalfClear = Rd.WidthM * 0.5 + 2.5;
			TArray<TArray<FVector2D>> NextPieces;
			for (const TArray<FVector2D>& Piece : Pieces)
			{
				double Px0 = 0.0, Py0 = 0.0, Px1 = 0.0, Py1 = 0.0;
				FarmPolyBBox(Piece, Px0, Py0, Px1, Py1);
				TArray<int32> Crossing;
				int32 ClosestK = -1;
				double ClosestD = 1e300;
				for (int32 K = 0; K + 1 < NPts; ++K)
				{
					const FVector2D& Sa = Rd.Polyline[K];
					const FVector2D& Sb = Rd.Polyline[K + 1];
					if (FMath::Max(Sa.X, Sb.X) + HalfClear < Px0 || FMath::Min(Sa.X, Sb.X) - HalfClear > Px1
						|| FMath::Max(Sa.Y, Sb.Y) + HalfClear < Py0 || FMath::Min(Sa.Y, Sb.Y) - HalfClear > Py1)
					{
						continue;
					}
					const double D = FarmPolySegDist(Piece, Sa, Sb);
					if (D < HalfClear)
					{
						Crossing.Add(K);
						if (D < ClosestD) { ClosestD = D; ClosestK = K; }
					}
				}
				if (Crossing.Num() == 0)
				{
					NextPieces.Add(Piece);
					continue;
				}
				bAnySlice = true;
				// the chord of the road through this piece: one cut, then each crossing segment trims its own side
				FVector2D Dir = Rd.Polyline[Crossing.Last() + 1] - Rd.Polyline[Crossing[0]];
				if (Dir.SizeSquared() <= 1e-12) Dir = Rd.Polyline[ClosestK + 1] - Rd.Polyline[ClosestK];
				if (Dir.SizeSquared() > 1e-12) Dir *= 1.0 / std::sqrt(Dir.SizeSquared());
				else Dir = FVector2D(1.0, 0.0);
				const FVector2D Norm(-Dir.Y, Dir.X);
				FVector2D Ref = FVector2D::ZeroVector;
				for (int32 K : Crossing) Ref += (Rd.Polyline[K] + Rd.Polyline[K + 1]) * 0.5;
				Ref *= 1.0 / (double)Crossing.Num();
				const double RefN = FVector2D::DotProduct(Norm, Ref);
				TArray<FVector2D> Left = FarmClipHalfPlane(Piece, Norm, RefN + HalfClear, false);
				TArray<FVector2D> Right = FarmClipHalfPlane(Piece, Norm, RefN - HalfClear, true);
				for (int32 K : Crossing)
				{
					const FVector2D& Sa = Rd.Polyline[K];
					FVector2D DirS = Rd.Polyline[K + 1] - Sa;
					if (DirS.SizeSquared() <= 1e-12) continue;
					DirS *= 1.0 / std::sqrt(DirS.SizeSquared());
					FVector2D Ns(-DirS.Y, DirS.X);
					if (FVector2D::DotProduct(Ns, Norm) < 0.0) Ns = -Ns;
					const double SaN = FVector2D::DotProduct(Ns, Sa);
					if (Left.Num() >= 3) Left = FarmClipHalfPlane(Left, Ns, SaN + HalfClear, false);
					if (Right.Num() >= 3) Right = FarmClipHalfPlane(Right, Ns, SaN - HalfClear, true);
				}
				// only a side that collapsed or shrank to a sliver is dropped
				if (Left.Num() >= 3 && std::abs(FarmPolyArea(Left)) >= 600.0) NextPieces.Add(MoveTemp(Left));
				if (Right.Num() >= 3 && std::abs(FarmPolyArea(Right)) >= 600.0) NextPieces.Add(MoveTemp(Right));
			}
			Pieces = MoveTemp(NextPieces);
		}
		OutPieces = MoveTemp(Pieces);
		return bAnySlice;
	}

	void FWorldRoller::BuildFarms(FMAPyRandom& Rng, const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind,
		const TArray<uint8>& Forest, const TArray<int32>& Slopes, const TArray<int32>& DistSettlement,
		const TArray<int32>& DistRoadMain, const TArray<uint8>& SettlementMask, const FMAWorldMountain& Mountains,
		const TArray<FInternalSettlement>& Placed,
		const TArray<FInternalRoad>& Roads, TArray<FInternalFarm>& Fields, TArray<int32>& ClaimedField,
		int32& ClaimedCount, TArray<int32>& Eligible, double& ActualPct)
	{
		const FOrderedJsonValue* Fcfg = R(TEXT("farms"));
		Fields.Reset();
		ClaimedField.Init(-1, N);
		ClaimedCount = 0;
		Eligible.Reset();
		TArray<uint8> EligibleMask;
		EligibleMask.Init(0, N);
		TArray<int32> ForestPs;
		PrefixSums(Forest, Cols, Rows, ForestPs);
		const double PlayableMargin = JGetD(Rules, TEXT("playable_margin_m"), 800.0);
		for (int32 I = 0; I < N; ++I)
		{
			if (WaterKind[I] != TEXT('.') || Forest[I] || SettlementMask[I]) continue;
			int32 Ci = 0, Ri = 0;
			ColRow(I, Cols, Ci, Ri);
			const double D1 = ((double)Ci + 0.5) * CellM;
			const double D2 = ((double)Cols - (double)Ci - 0.5) * CellM;
			const double D3 = ((double)Ri + 0.5) * CellM;
			const double D4 = ((double)Rows - (double)Ri - 0.5) * CellM;
			if (FMath::Min(FMath::Min(D1, D2), FMath::Min(D3, D4)) < PlayableMargin) continue;
			if ((double)Heights[I] > JGetD(Fcfg, TEXT("max_height_m"), 140.0)
				|| (double)Slopes[I] > JGetD(Fcfg, TEXT("max_slope_m_per_cell"), 22.0)) continue;
			if ((double)DistSettlement[I] * CellM > JGetD(Fcfg, TEXT("max_dist_to_settlement_m"), 4500.0)) continue;
			if ((double)DistRoadMain[I] * CellM > JGetD(Fcfg, TEXT("max_dist_to_road_m"), 2200.0)) continue;
			int32 C = 0, Rr = 0;
			ColRow(I, Cols, C, Rr);
			const int32 C0 = FMath::Max(0, C - 2), R0 = FMath::Max(0, Rr - 2);
			const int32 C1 = FMath::Min(Cols - 1, C + 2), R1 = FMath::Min(Rows - 1, Rr + 2);
			const double LocalForest = (double)RectSum(ForestPs, Cols, C0, R0, C1, R1)
				/ (double)FMath::Max((C1 - C0 + 1) * (R1 - R0 + 1), 1);
			if (LocalForest > JGetD(Fcfg, TEXT("max_local_forest_frac"), 0.55)) continue;
			Eligible.Add(I);
			EligibleMask[I] = 1;
		}
		// How flat the world is is judged on all eligible land, before the farm region is narrowed.
		const int32 EligibleAllCount = Eligible.Num();

		// P326 v4 rule 1: ONE agricultural sector (a ~136 deg wedge) per settlement, on its flat, road-served side.
		if (Placed.Num() > 0 && Eligible.Num() > 0)
		{
			auto AngDiffDeg = [](double A, double B) -> double
			{
				double D = std::fmod(std::abs(A - B), 360.0);
				if (D > 180.0) D = 360.0 - D;
				return D;
			};
			const double SectorHalfDeg = 68.0;
			TArray<double> SectorAngle;
			SectorAngle.Init(0.0, Placed.Num());
			for (int32 Si = 0; Si < Placed.Num(); ++Si)
			{
				const FInternalSettlement& Sett = Placed[Si];
				double DirScore[12];
				for (int32 K = 0; K < 12; ++K) DirScore[K] = 0.0;
				for (int32 I : Eligible)
				{
					int32 Ci = 0, Ri = 0;
					ColRow(I, Cols, Ci, Ri);
					const double Dx = ((double)Ci + 0.5) * CellM - Sett.Centre.X;
					const double Dy = ((double)Ri + 0.5) * CellM - Sett.Centre.Y;
					const double Dist = std::hypot(Dx, Dy);
					if (Dist < Sett.RadiusM + 80.0 || Dist > Sett.RadiusM + 1800.0) continue;
					const double Bearing = Degrees(std::atan2(Dy, Dx));
					double CellScore = 1.0 - (double)Slopes[I] * 0.05;
					if (DistRoadMain[I] <= 4) CellScore += 2.5;
					for (int32 K = 0; K < 12; ++K)
					{
						if (AngDiffDeg(Bearing, (double)K * 30.0) <= SectorHalfDeg) DirScore[K] += CellScore;
					}
				}
				int32 BestK = 0;
				for (int32 K = 1; K < 12; ++K)
				{
					if (DirScore[K] > DirScore[BestK]) BestK = K;
				}
				SectorAngle[Si] = (double)BestK * 30.0 + Rng.Uniform(-8.0, 8.0);
			}
			// every eligible cell belongs to its nearest settlement and survives only inside that settlement's wedge
			TArray<int32> NearestS;
			NearestS.Init(0, Eligible.Num());
			TArray<double> CellBearing;
			CellBearing.Init(0.0, Eligible.Num());
			TArray<int32> KeptPerS;
			KeptPerS.Init(0, Placed.Num());
			TArray<uint8> Keep;
			Keep.Init(0, Eligible.Num());
			for (int32 Ei = 0; Ei < Eligible.Num(); ++Ei)
			{
				const int32 I = Eligible[Ei];
				int32 Ci = 0, Ri = 0;
				ColRow(I, Cols, Ci, Ri);
				const double Cx = ((double)Ci + 0.5) * CellM;
				const double Cy = ((double)Ri + 0.5) * CellM;
				int32 BestS = 0;
				double BestD = 1e300;
				for (int32 Si = 0; Si < Placed.Num(); ++Si)
				{
					const double D = std::hypot(Cx - Placed[Si].Centre.X, Cy - Placed[Si].Centre.Y) - Placed[Si].RadiusM;
					if (D < BestD) { BestD = D; BestS = Si; }
				}
				NearestS[Ei] = BestS;
				CellBearing[Ei] = Degrees(std::atan2(Cy - Placed[BestS].Centre.Y, Cx - Placed[BestS].Centre.X));
				if (AngDiffDeg(CellBearing[Ei], SectorAngle[BestS]) <= SectorHalfDeg
					&& (double)DistRoadMain[I] * CellM <= 1200.0)
				{
					Keep[Ei] = 1;
					++KeptPerS[BestS];
				}
			}
			// a settlement with a poor wedge may reach further along roads, but never round the whole town
			for (int32 Si = 0; Si < Placed.Num(); ++Si)
			{
				if (KeptPerS[Si] >= 40) continue;
				for (int32 Ei = 0; Ei < Eligible.Num(); ++Ei)
				{
					if (Keep[Ei] || NearestS[Ei] != Si) continue;
					if (AngDiffDeg(CellBearing[Ei], SectorAngle[Si]) <= SectorHalfDeg
						&& (double)DistRoadMain[Eligible[Ei]] * CellM <= 2200.0)
					{
						Keep[Ei] = 1;
					}
				}
			}
			TArray<int32> Narrowed;
			EligibleMask.Init(0, N);
			for (int32 Ei = 0; Ei < Eligible.Num(); ++Ei)
			{
				if (!Keep[Ei]) continue;
				Narrowed.Add(Eligible[Ei]);
				EligibleMask[Eligible[Ei]] = 1;
			}
			Eligible = MoveTemp(Narrowed);
		}

		int32 LandCells = 0;
		for (int32 I = 0; I < N; ++I)
		{
			if (WaterKind[I] == TEXT('.') || WaterKind[I] == TEXT('R')) ++LandCells;
		}
		const double EligLandFrac = (double)EligibleAllCount / (double)FMath::Max(LandCells, 1);
		const double FullAt = JGetD(Fcfg, TEXT("flatness_full_at_eligible_land_pct"), 45.0) / 100.0;
		const double FlatPower = JGetD(Fcfg, TEXT("flatness_power"), 2.0);
		const double FlatFactor = std::pow(ClampD(EligLandFrac / FMath::Max(FullAt, 1e-6), 0.0, 1.0), FlatPower);
		const double CoverageRoll = Rng.Uniform(JArrD(Fcfg, TEXT("coverage_of_map_pct"), 0, 10.0), JArrD(Fcfg, TEXT("coverage_of_map_pct"), 1, 25.0));
		double DesiredMapPct = CoverageRoll * FlatFactor;
		const double CapCells = (double)Eligible.Num() * JGetD(Fcfg, TEXT("coverage_of_eligible_cap_pct"), 65.0) / 100.0;
		int32 Target = TruncInt(FMath::Min(DesiredMapPct / 100.0 * (double)N, CapCells));
		if (Mountains.bPresent)
		{
			Target = FMath::Min(Target, TruncInt(JGetD(Fcfg, TEXT("mountain_map_cap_pct"), 5.0) / 100.0 * (double)N));
		}
		DesiredMapPct = (double)Target / (double)FMath::Max(N, 1) * 100.0;

		struct FRoadSeg
		{
			double Ax = 0.0, Ay = 0.0, Bx = 0.0, By = 0.0;
			double AngleDeg = 0.0;
			double Clearance = 0.0;
			double MinX = 0.0, MinY = 0.0, MaxX = 0.0, MaxY = 0.0;
			bool bMajor = false;
		};
		TArray<FRoadSeg> RoadSegs;
		for (const FInternalRoad& Rd : Roads)
		{
			const TArray<FVector2D>& Pts = Rd.Polyline;
			const double Width = Rd.WidthM;
			const double Clearance = FMath::Max(Width / 2.0 + 3.0, 5.0);
			for (int32 I = 0; I + 1 < Pts.Num(); ++I)
			{
				const FVector2D& A = Pts[I];
				const FVector2D& B = Pts[I + 1];
				const double Dx = B.X - A.X, Dy = B.Y - A.Y;
				if (std::hypot(Dx, Dy) < 1e-6) continue;
				FRoadSeg Seg;
				Seg.Ax = A.X; Seg.Ay = A.Y; Seg.Bx = B.X; Seg.By = B.Y;
				Seg.AngleDeg = Degrees(std::atan2(Dy, Dx));
				Seg.Clearance = Clearance;
				Seg.MinX = FMath::Min(A.X, B.X);
				Seg.MinY = FMath::Min(A.Y, B.Y);
				Seg.MaxX = FMath::Max(A.X, B.X);
				Seg.MaxY = FMath::Max(A.Y, B.Y);
				Seg.bMajor = Rd.Class != TEXT("local");
				RoadSegs.Add(Seg);
			}
		}
		TArray<const FRoadSeg*> HeadingSegs;
		TArray<const FRoadSeg*> AllRoadSegPtrs;
		AllRoadSegPtrs.Reserve(RoadSegs.Num());
		for (const FRoadSeg& Seg : RoadSegs)
		{
			AllRoadSegPtrs.Add(&Seg);
			if (Seg.bMajor) HeadingSegs.Add(&Seg);
		}
		if (HeadingSegs.Num() == 0)
		{
			HeadingSegs = AllRoadSegPtrs;
		}
		TArray<uint8> HardCell;
		HardCell.Init(0, N);
		TArray<uint8> SquareBad;
		SquareBad.Init(0, N);
		for (int32 I = 0; I < N; ++I)
		{
			const bool bWater = WaterKind[I] != TEXT('.');
			HardCell[I] = (bWater || SettlementMask[I]) ? 1 : 0; // P326 v4: roads run RIGHT ACROSS farms
			SquareBad[I] = (bWater || SettlementMask[I]) ? 1 : 0;
		}

		struct FNearSeg { bool bFound = false; double Dist = 0.0; const FRoadSeg* Seg = nullptr; };
		auto NearestRoadSeg = [&](double Px, double Py, const TArray<const FRoadSeg*>& Segs) -> FNearSeg
		{
			FNearSeg Best;
			for (const FRoadSeg* Seg : Segs)
			{
				const double D = FarmPointSegDist(Px, Py, Seg->Ax, Seg->Ay, Seg->Bx, Seg->By);
				if (!Best.bFound || D < Best.Dist - 1e-12)
				{
					Best.bFound = true;
					Best.Dist = D;
					Best.Seg = Seg;
				}
			}
			return Best;
		};
		TArray<double> AnchorJitter;
		AnchorJitter.Init(0.0, N);
		for (int32 I : Eligible)
		{
			AnchorJitter[I] = Rng.Uniform(0.0, 2.5);
		}
		// Prefer road-corridor cells exiting towns (Barkhead-style fan of fields along exit roads).
		auto AnchorScore = [&](int32 I) -> double
		{
			const double Dr = (double)DistRoadMain[I];
			const double Ds = (double)DistSettlement[I];
			double Score = Dr * 1.4 + AnchorJitter[I];
			if (Dr <= 3.0) Score -= 4.0;
			if (Ds >= 1.0 && Ds <= 12.0) Score += Ds * 0.35 - 6.0; // P326 v5: closest to the town rim first
			else if (Ds > 12.0) Score += (Ds - 12.0) * 0.25;
			return Score;
		};
		TArray<int32> AnchorOrder = Eligible;
		std::stable_sort(AnchorOrder.GetData(), AnchorOrder.GetData() + AnchorOrder.Num(), [&](int32 A, int32 B)
		{
			const double SA = AnchorScore(A);
			const double SB = AnchorScore(B);
			if (SA != SB) return SA < SB;
			if (DistRoadMain[A] != DistRoadMain[B]) return DistRoadMain[A] < DistRoadMain[B];
			if (DistSettlement[A] != DistSettlement[B]) return DistSettlement[A] < DistSettlement[B];
			return A < B;
		});
		// P326 v4: tight packing inside the one agricultural region, so the fields fuse into a single farmland belt.
		const double SpacingCells = FMath::Min(JGetD(Fcfg, TEXT("farmstead_anchor_spacing_m"), 400.0), 260.0) / (double)CellM;
		const double MaxAnchorRoad = FMath::Min(JGetD(Fcfg, TEXT("farmstead_max_dist_to_road_m"), 300.0), 350.0) / (double)CellM;
		const double FallbackAnchorRoad = JGetD(Fcfg, TEXT("farmstead_max_dist_to_road_m"), 800.0) / (double)CellM;
		TArray<int32> Anchors;
		auto CollectAnchors = [&](double MaxRoadCells)
		{
			for (int32 Cand : AnchorOrder)
			{
				if ((double)DistRoadMain[Cand] > MaxRoadCells) continue;
				bool bNear = false;
				for (int32 A : Anchors)
				{
					if (DistCells(Cand, A, Cols) < SpacingCells)
					{
						bNear = true;
						break;
					}
				}
				if (bNear) continue;
				Anchors.Add(Cand);
			}
		};
		CollectAnchors(MaxAnchorRoad);
		if (Anchors.Num() < 6 && FallbackAnchorRoad > MaxAnchorRoad)
		{
			CollectAnchors(FallbackAnchorRoad);
		}
		const FOrderedJsonValue* ClusterCfg = JGet(Fcfg, TEXT("fields_per_farmstead"));
		int32 ClusterFields = 0;
		if (ClusterCfg && ClusterCfg->Type == FOrderedJsonValue::EType::Array)
		{
			ClusterFields = (int32)Rng.RandInt(AsI(JArrElem(Fcfg, TEXT("fields_per_farmstead"), 0), 3), AsI(JArrElem(Fcfg, TEXT("fields_per_farmstead"), 1), 6));
		}
		else
		{
			ClusterFields = FMath::Max(1, AsI(ClusterCfg, 3));
		}
		ClusterFields = FMath::Max(ClusterFields, 6);
		const double FieldLo = FMath::Max(JArrD(Fcfg, TEXT("field_size_m"), 0, 300.0), 360.0);
		const double FieldHi = FMath::Max(JArrD(Fcfg, TEXT("field_size_m"), 1, 600.0), 660.0);
		const double AvgFieldCells = FMath::Max(std::pow(((FieldLo + FieldHi) / 2.0) / (double)CellM, 2.0), 1.0);
		const int32 AnchorsNeeded = Target != 0
			? TruncInt((double)Target / FMath::Max(AvgFieldCells * (double)ClusterFields, 1.0)) + 12
			: 0;
		if (AnchorsNeeded == 0) Anchors.Reset();
		else if (Anchors.Num() > AnchorsNeeded) Anchors.SetNum(AnchorsNeeded);

		const double CropChance = JGetD(Fcfg, TEXT("crop_chance"), 0.65);
		const double JitterDeg = FMath::Min(JGetD(Fcfg, TEXT("row_jitter_deg"), 3.5), 4.0);
		const double GapM = FMath::Min(JGetD(Fcfg, TEXT("field_gap_m"), 50.0), 3.5);

		auto TryFields = [&](const TArray<int32>& StartList, double SizeLo, double SizeHi, double StopFraction,
			bool bAnchorCorner, double MinEligibleFrac, bool bHasMaxFields, int32 MaxFields, bool bHasCluster,
			int32 ClusterId, bool bHasMaxForestFrac, double MaxForestFrac)
		{
			int32 PlacedHere = 0;
			for (int32 Start : StartList)
			{
				if ((double)ClaimedCount >= (double)Target * StopFraction) break;
				if (bHasMaxFields && PlacedHere >= MaxFields) break;
				if (ClaimedField[Start] >= 0) continue;
				const double Wm = Rng.Uniform(SizeLo, SizeHi);
				const double HmRaw = Rng.Uniform(SizeLo, SizeHi);
				const double Hm = ClampD(HmRaw, Wm * 0.6, Wm * 1.4);
				int32 Sc = 0, Sr = 0;
				ColRow(Start, Cols, Sc, Sr);
				const double StartX = ((double)Sc + 0.5) * CellM;
				const double StartY = ((double)Sr + 0.5) * CellM;
				const FNearSeg Near = NearestRoadSeg(StartX, StartY, HeadingSegs);
				double BaseX = StartX, BaseY = StartY;
				if (bAnchorCorner)
				{
					const int32 Wc = ClampI(RoundInt(Wm / (double)CellM), 2, 12);
					const int32 Hc = ClampI(RoundInt(Hm / (double)CellM), 2, 12);
					BaseX = StartX + ((double)Wc / 2.0 - 0.5) * CellM;
					BaseY = StartY + ((double)Hc / 2.0 - 0.5) * CellM;
				}
				TArray<FVector2D> Centers;
				Centers.Add(FVector2D(BaseX, BaseY));
				if (Near.bFound)
				{
					const FRoadSeg& Seg = *Near.Seg;
					const double Ax = Seg.Ax, Ay = Seg.Ay, Bx = Seg.Bx, By = Seg.By;
					double Length = std::hypot(Bx - Ax, By - Ay);
					if (Length == 0.0) Length = 1.0;
					const double Nx = -(By - Ay) / Length;
					const double Ny = (Bx - Ax) / Length;
					const double T = ClampD((((StartX - Ax) * (Bx - Ax) + (StartY - Ay) * (By - Ay))) / (Length * Length), 0.0, 1.0);
					const double Qx = Ax + (Bx - Ax) * T;
					const double Qy = Ay + (By - Ay) * T;
					const double SideVal = (StartX - Qx) * Nx + (StartY - Qy) * Ny;
					double Sides[2];
					int32 SideCount = 0;
					if (std::abs(SideVal) > 1e-6)
					{
						Sides[SideCount++] = SideVal >= 0.0 ? 1.0 : -1.0;
					}
					else
					{
						Sides[SideCount++] = 1.0;
						Sides[SideCount++] = -1.0;
					}
					const double SegRad = Radians(Seg.AngleDeg);
					const double Ux = std::cos(SegRad), Uy = std::sin(SegRad);
					const double Vx = -Uy, Vy = Ux;
					const double Ext = (0.5 * (std::abs(Nx * Ux + Ny * Uy) * Wm + std::abs(Nx * Vx + Ny * Vy) * Hm)) * 1.12;
					// P326 v4: the field may sit ON the road (it is sliced along it later), so try the road point itself
					// and centres that straddle it, instead of pushing the field off the road.
					if (std::hypot(Qx - BaseX, Qy - BaseY) > 0.5) Centers.Add(FVector2D(Qx, Qy));
					for (int32 Si = 0; Si < SideCount; ++Si)
					{
						const double Side = Sides[Si];
						const double DistC = Seg.Clearance + Ext * 0.45;
						for (int32 ExtraI = 0; ExtraI < 2; ++ExtraI)
						{
							const double Extra = ExtraI == 0 ? 0.0 : 0.35 * FMath::Min(Wm, Hm);
							const double Cx = Qx + Nx * Side * (DistC + Extra);
							const double Cy = Qy + Ny * Side * (DistC + Extra);
							bool bAll = true;
							for (const FVector2D& P : Centers)
							{
								if (std::hypot(Cx - P.X, Cy - P.Y) <= 0.5)
								{
									bAll = false;
									break;
								}
							}
							if (bAll) Centers.Add(FVector2D(Cx, Cy));
						}
					}
				}
				// P326 v5: a cluster grows outward, shoulder to shoulder. Centres just across the outer edges of the fields it
				// already has come first, in their row direction, so the fields join into one patchwork, not lone squares.
				int32 GrownCount = 0;
				TArray<double> GrownAngles;
				if (bHasCluster && PlacedHere > 0)
				{
					struct FGrownTry
					{
						FVector2D Pos = FVector2D::ZeroVector;
						double Angle = 0.0;
						double Rank = 0.0;
					};
					TArray<FGrownTry> GrownTries;
					FVector2D GrFirst = FVector2D::ZeroVector;
					bool bGrFirst = true;
					for (const FInternalFarm& GrOther : Fields)
					{
						const int32 GrNum = GrOther.Polygon.Num();
						if (!GrOther.bHasCluster || GrOther.Cluster != ClusterId || GrNum < 3) continue;
						FVector2D GrCen = FVector2D::ZeroVector;
						for (const FVector2D& GrP : GrOther.Polygon) GrCen += GrP;
						GrCen /= (double)GrNum;
						if (bGrFirst)
						{
							GrFirst = GrCen;
							bGrFirst = false;
						}
						for (int32 Ge = 0; Ge < GrNum; ++Ge)
						{
							const FVector2D GrEdge = GrOther.Polygon[(Ge + 1) % GrNum] - GrOther.Polygon[Ge];
							if (GrEdge.SizeSquared() < 3600.0) continue;
							const FVector2D GrMid = (GrOther.Polygon[(Ge + 1) % GrNum] + GrOther.Polygon[Ge]) * 0.5;
							FVector2D GrN = FVector2D(GrEdge.Y, -GrEdge.X) / GrEdge.Size();
							if (FVector2D::DotProduct(GrN, GrMid - GrCen) < 0.0) GrN = -GrN;
							const double GrAngle = FarmNormAngle(GrOther.RowAngleDeg + Rng.Uniform(-8.0, 8.0));
							const double GrRad = Radians(GrAngle);
							const FVector2D GrU(std::cos(GrRad), std::sin(GrRad));
							const FVector2D GrV(-GrU.Y, GrU.X);
							const double GrNewHalf = 0.5 * (std::abs(FVector2D::DotProduct(GrN, GrU)) * Wm
								+ std::abs(FVector2D::DotProduct(GrN, GrV)) * Hm);
							for (int32 GrPass = 0; GrPass < 2; ++GrPass)
							{
								FGrownTry GrTry;
								GrTry.Pos = GrMid + GrN * (GrNewHalf + GapM + (GrPass == 0 ? 5.0 : 14.0));
								GrTry.Angle = GrAngle;
								GrownTries.Add(GrTry);
							}
						}
					}
					for (FGrownTry& GrTry : GrownTries)
					{
						GrTry.Rank = FVector2D::Distance(GrTry.Pos, GrFirst);
					}
					std::stable_sort(GrownTries.GetData(), GrownTries.GetData() + GrownTries.Num(), [](const FGrownTry& GA, const FGrownTry& GB)
					{
						return GA.Rank < GB.Rank;
					});
					TArray<FVector2D> GrownCentres;
					for (const FGrownTry& GrTry : GrownTries)
					{
						GrownCentres.Add(GrTry.Pos);
						GrownAngles.Add(GrTry.Angle);
					}
					GrownCount = GrownCentres.Num();
					Centers.Insert(GrownCentres, 0);
				}
				bool bPlaced = false;
				for (int32 CenterIdx = 0; CenterIdx < Centers.Num(); ++CenterIdx)
				{
					const double Cxc = Centers[CenterIdx].X, Cyc = Centers[CenterIdx].Y;
					const FNearSeg NearMajor = NearestRoadSeg(Cxc, Cyc, HeadingSegs);
					const FNearSeg NearAny = NearestRoadSeg(Cxc, Cyc, AllRoadSegPtrs);
					const FNearSeg& NearC = (NearAny.bFound && (!NearMajor.bFound || NearAny.Dist < NearMajor.Dist * 0.6))
						? NearAny : NearMajor;
					double AngleDeg = 0.0;
					if (CenterIdx < GrownCount)
					{
						AngleDeg = GrownAngles[CenterIdx];
					}
					else if (NearC.bFound)
					{
						const double J = Rng.Uniform(-JitterDeg, JitterDeg);
						AngleDeg = FarmNormAngle(NearC.Seg->AngleDeg + J);
					}
					else
					{
						AngleDeg = FarmNormAngle(Rng.Uniform(-90.0, 90.0));
					}
					const TArray<FVector2D> Shape = FarmFieldShape(Wm, Hm, AngleDeg, Rng);
					TArray<FVector2D> Poly;
					Poly.Reserve(Shape.Num());
					for (const FVector2D& P : Shape)
					{
						Poly.Add(FVector2D(Cxc + P.X, Cyc + P.Y));
					}
					double MinX = 0, MinY = 0, MaxX = 0, MaxY = 0;
					FarmPolyBBox(Poly, MinX, MinY, MaxX, MaxY);
					if (MinX < PlayableMargin - 1e-9 || MaxX > (double)(Cols * CellM) - PlayableMargin + 1e-9
						|| MinY < PlayableMargin - 1e-9 || MaxY > (double)(Rows * CellM) - PlayableMargin + 1e-9)
					{
						continue;
					}
					const int32 Pc0 = FMath::Max(0, TruncInt(std::floor(MinX / (double)CellM)));
					const int32 Pc1 = FMath::Min(Cols - 1, TruncInt(std::floor(MaxX / (double)CellM)));
					const int32 Pr0 = FMath::Max(0, TruncInt(std::floor(MinY / (double)CellM)));
					const int32 Pr1 = FMath::Min(Rows - 1, TruncInt(std::floor(MaxY / (double)CellM)));
					bool bBad = false;
					for (int32 R0 = Pr0; R0 <= Pr1 && !bBad; ++R0)
					{
						for (int32 C0 = Pc0; C0 <= Pc1; ++C0)
						{
							const int32 J0 = IdxOf(C0, R0, Cols);
							if (SquareBad[J0])
							{
								const double Pad = SettlementMask[J0] ? 10.0 : 0.25;
								if (FarmPolyRectOverlap(Poly, (double)C0 * CellM - Pad, (double)R0 * CellM - Pad,
									(double)(C0 + 1) * CellM + Pad, (double)(R0 + 1) * CellM + Pad))
								{
									bBad = true;
									break;
								}
							}
						}
					}
					if (bBad) continue;
					TArray<int32> Cells;
					int32 NEligible = 0, NForest = 0;
					for (int32 R0 = Pr0; R0 <= Pr1 && !bBad; ++R0)
					{
						for (int32 C0 = Pc0; C0 <= Pc1; ++C0)
						{
							const int32 J0 = IdxOf(C0, R0, Cols);
							if (!FarmPointInPoly(((double)C0 + 0.5) * CellM, ((double)R0 + 0.5) * CellM, Poly)) continue;
							if (ClaimedField[J0] >= 0 || HardCell[J0])
							{
								bBad = true;
								break;
							}
							const double D1 = ((double)C0 + 0.5) * CellM;
							const double D2 = ((double)Cols - (double)C0 - 0.5) * CellM;
							const double D3 = ((double)R0 + 0.5) * CellM;
							const double D4 = ((double)Rows - (double)R0 - 0.5) * CellM;
							if (FMath::Min(FMath::Min(D1, D2), FMath::Min(D3, D4)) < PlayableMargin)
							{
								bBad = true;
								break;
							}
							Cells.Add(J0);
							if (EligibleMask[J0]) ++NEligible;
							if (Forest[J0]) ++NForest;
						}
					}
					if (bBad || Cells.Num() < 4) continue;
					if ((double)NEligible / (double)FMath::Max(Cells.Num(), 1) < MinEligibleFrac) continue;
					const double ForestCap = bHasMaxForestFrac ? MaxForestFrac : JGetD(Fcfg, TEXT("max_field_forest_frac"), 0.35);
					if ((double)NForest / (double)FMath::Max(Cells.Num(), 1) > ForestCap) continue;
					bool bGapOk = true;
					if (Fields.Num() > 0 && GapM > 0.0)
					{
						for (const FInternalFarm& Other : Fields)
						{
							double Ox0 = 0, Oy0 = 0, Ox1 = 0, Oy1 = 0;
							FarmPolyBBox(Other.Polygon, Ox0, Oy0, Ox1, Oy1);
							if (MaxX + GapM < Ox0 || MinX - GapM > Ox1 || MaxY + GapM < Oy0 || MinY - GapM > Oy1)
							{
								continue;
							}
							if (FarmPolyPolyDist(Poly, Other.Polygon) < GapM - 1e-9)
							{
								bGapOk = false;
								break;
							}
						}
					}
					if (!bGapOk) continue;
					if (ClaimedCount + Cells.Num() > Target && (double)ClaimedCount >= (double)Target * 0.85)
					{
						continue;
					}
					int32 MinC = 0, MinR = 0, MaxC = 0, MaxR = 0;
					bool bHasRect = false;
					for (int32 J0 : Cells)
					{
						int32 Cc = 0, Rr = 0;
						ColRow(J0, Cols, Cc, Rr);
						if (!bHasRect) { MinC = MaxC = Cc; MinR = MaxR = Rr; bHasRect = true; }
						else
						{
							MinC = FMath::Min(MinC, Cc);
							MaxC = FMath::Max(MaxC, Cc);
							MinR = FMath::Min(MinR, Rr);
							MaxR = FMath::Max(MaxR, Rr);
						}
					}
					const int32 Fi = Fields.Num();
					for (int32 J0 : Cells)
					{
						ClaimedField[J0] = Fi;
						++ClaimedCount;
					}
					FInternalFarm Field;
					Field.RectCells = {MinC, MinR, MaxC, MaxR};
					Field.Cells = MoveTemp(Cells);
					Field.bHasCluster = bHasCluster;
					Field.Cluster = ClusterId;
					Field.Kind = Rng.Random() < CropChance ? TEXT("crop") : TEXT("pasture");
					Field.Polygon = Poly;
					Field.RowAngleDeg = FarmNormAngle(AngleDeg);
					Fields.Add(MoveTemp(Field));
					++PlacedHere;
					bPlaced = true;
					break;
				}
				(void)bPlaced;
			}
		};

		const double ClusterRadius = FMath::Max(SpacingCells, 650.0 / (double)CellM);
		for (int32 Ci = 0; Ci < Anchors.Num(); ++Ci)
		{
			const int32 Anch = Anchors[Ci];
			if ((double)ClaimedCount >= (double)Target * 0.98) break;
			TArray<int32> LocalStarts;
			for (int32 I : Eligible)
			{
				if (DistCells(I, Anch, Cols) <= ClusterRadius) LocalStarts.Add(I);
			}
			std::stable_sort(LocalStarts.GetData(), LocalStarts.GetData() + LocalStarts.Num(), [&](int32 A, int32 B)
			{
				const double Da = DistCells(A, Anch, Cols);
				const double Db = DistCells(B, Anch, Cols);
				if (Da != Db) return Da < Db;
				if (DistRoadMain[A] != DistRoadMain[B]) return DistRoadMain[A] < DistRoadMain[B];
				return A < B;
			});
			TryFields(LocalStarts, FieldLo, FieldHi, 1.0, false, 1.0, true, ClusterFields, true, Ci, false, 0.0);
		}
		if (Eligible.Num() > 0 && Target != 0 && (double)ClaimedCount < (double)Target * 0.98)
		{
			TArray<int32> Rest;
			for (int32 I : Eligible) if (ClaimedField[I] < 0) Rest.Add(I);
			std::stable_sort(Rest.GetData(), Rest.GetData() + Rest.Num(), [&](int32 A, int32 B)
			{
				if (DistRoadMain[A] != DistRoadMain[B]) return DistRoadMain[A] < DistRoadMain[B];
				if (DistSettlement[A] != DistSettlement[B]) return DistSettlement[A] < DistSettlement[B];
				return A < B;
			});
			TryFields(Rest, FieldLo, FieldHi, 1.0, true, 0.7, false, 0, false, -1, true, 0.5);
			if ((double)ClaimedCount < (double)Target * 0.98)
			{
				Rest.Reset();
				for (int32 I : Eligible) if (ClaimedField[I] < 0) Rest.Add(I);
				std::stable_sort(Rest.GetData(), Rest.GetData() + Rest.Num(), [&](int32 A, int32 B)
				{
					if (DistRoadMain[A] != DistRoadMain[B]) return DistRoadMain[A] < DistRoadMain[B];
					if (DistSettlement[A] != DistSettlement[B]) return DistSettlement[A] < DistSettlement[B];
					return A < B;
				});
				TryFields(Rest, FieldLo, FieldHi, 1.0, false, 0.55, false, 0, false, -1, true, 0.65);
			}
		}

		TArray<int32> FarmsteadFields;
		TArray<uint8> SeenClusters;
		int32 FallbackN = 0;
		for (int32 Fi = 0; Fi < Fields.Num(); ++Fi)
		{
			const FInternalFarm& F = Fields[Fi];
			if (F.bHasCluster)
			{
				const int32 Cid = F.Cluster;
				if (Cid >= SeenClusters.Num()) SeenClusters.SetNumZeroed(Cid + 1);
				if (!SeenClusters[Cid])
				{
					SeenClusters[Cid] = 1;
					FarmsteadFields.Add(Fi);
				}
			}
			else
			{
				if (FallbackN % FMath::Max(ClusterFields, 1) == 0)
				{
					FarmsteadFields.Add(Fi);
				}
				++FallbackN;
			}
		}
		if (Fields.Num() > 0 && FarmsteadFields.Num() == 0)
		{
			FarmsteadFields.Add(Fields.Num() / 2);
		}
		for (int32 Fi : FarmsteadFields)
		{
			FInternalFarm& F = Fields[Fi];
			const TArray<FVector2D>& Poly = F.Polygon;
			double SumX = 0.0, SumY = 0.0;
			for (const FVector2D& P : Poly) { SumX += P.X; SumY += P.Y; }
			const double Cx = SumX / (double)Poly.Num();
			const double Cy = SumY / (double)Poly.Num();
			int32 BestJ = -1;
			double BestD = 0.0;
			bool bHas = false;
			for (int32 J0 : F.Cells)
			{
				int32 Cc = 0, Rr = 0;
				ColRow(J0, Cols, Cc, Rr);
				const double D = std::hypot(((double)Cc + 0.5) * CellM - Cx, ((double)Rr + 0.5) * CellM - Cy);
				if (!bHas || D < BestD - 1e-12 || (std::abs(D - BestD) <= 1e-12 && J0 < BestJ))
				{
					BestD = D;
					BestJ = J0;
					bHas = true;
				}
			}
			F.bHasFarmstead = true;
			F.FarmsteadCell = BestJ;
		}
		ActualPct = Eligible.Num() > 0 ? (double)ClaimedCount / (double)Eligible.Num() * 100.0 : 0.0;
		const double ActualMapPct = (double)ClaimedCount / (double)FMath::Max(N, 1) * 100.0;
		if (DesiredMapPct > 0.0 && ActualMapPct < DesiredMapPct * 0.9)
		{
			Clamped.Add(FString::Printf(TEXT("farms.coverage: placed %.1f%% of the map (target %.1f%% after flatness scaling of rolled %.1f%%; eligible %.1f%% of land)"),
				ActualMapPct, DesiredMapPct, CoverageRoll, EligLandFrac * 100.0));
		}
	}

	FString PyTitle(const FString& In)
	{
		FString S = In.Replace(TEXT("_"), TEXT(" "));
		FString Out;
		bool bPrevAlpha = false;
		for (int32 I = 0; I < S.Len(); ++I)
		{
			TCHAR C = S[I];
			const bool bAlpha = (C >= TEXT('a') && C <= TEXT('z')) || (C >= TEXT('A') && C <= TEXT('Z'));
			if (bAlpha)
			{
				if (!bPrevAlpha)
				{
					if (C >= TEXT('a') && C <= TEXT('z')) C = (TCHAR)(C - TEXT('a') + TEXT('A'));
				}
				else
				{
					if (C >= TEXT('A') && C <= TEXT('Z')) C = (TCHAR)(C - TEXT('A') + TEXT('a'));
				}
			}
			Out.AppendChar(C);
			bPrevAlpha = bAlpha;
		}
		return Out;
	}

	void FWorldRoller::BuildPois(FMAPyRandom& Rng, const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind,
		const TArray<uint8>& Forest, const TArray<int32>& Slopes, const TArray<FInternalSettlement>& Placed,
		const TArray<FInternalRoad>& Roads, const TArray<FInternalBridge>& Bridges,
		const TArray<int32>& ClaimedField, const TArray<int32>& DistSettlement, const TArray<int32>& DistRoadMain,
		const TArray<int32>& DistSea, const TArray<uint8>& RiverMask, const TArray<FInternalRiver>& Rivers,
		const TArray<int32>& LakeCells, TArray<FInternalPoi>& Pois)
	{
		Pois.Reset();
		const FOrderedJsonValue* PoiCfgAll = R(TEXT("pois"));
		TArray<uint8> Used;
		Used.Init(0, N);
		int32 LargestIdx = -1;
		if (Placed.Num() > 0)
		{
			LargestIdx = 0;
			for (int32 I = 1; I < Placed.Num(); ++I)
			{
				const double A = Placed[I].AreaActual, B = Placed[LargestIdx].AreaActual;
				if (A > B || (A == B && Placed[I].CentreCell < Placed[LargestIdx].CentreCell))
				{
					LargestIdx = I;
				}
			}
		}
		TArray<uint8> SettlementCellSet;
		SettlementCellSet.Init(0, N);
		for (const FInternalSettlement& S : Placed)
		{
			for (int32 C : S.Cells) SettlementCellSet[C] = 1;
		}
		TArray<double> SortedLand;
		for (int32 I = 0; I < N; ++I)
		{
			if (WaterKind[I] == TEXT('.')) SortedLand.Add((double)Heights[I]);
		}
		SortedLand.Sort();
		const double P85 = Percentile(SortedLand, 0.85);
		const double P70 = Percentile(SortedLand, 0.70);
		const double P90 = Percentile(SortedLand, 0.90);
		bool bAnyCoast = false;
		for (int32 I = 0; I < N; ++I)
		{
			if (WaterKind[I] == TEXT('.') && DistSea[I] <= 1) { bAnyCoast = true; break; }
		}
		TArray<uint8> LakeMask;
		LakeMask.Init(0, N);
		for (int32 C : LakeCells) if (C >= 0 && C < N) LakeMask[C] = 1;
		bool bDamPrereq = false;
		TArray<int32> Nbs4;
		Nbs4.Reserve(4);
		for (const FInternalRiver& Riv : Rivers)
		{
			bool bTouches = false;
			for (int32 Cell : Riv.Path)
			{
				if (LakeMask[Cell]) { bTouches = true; break; }
				Neighbours8(Cell, Cols, Rows, Nbs4);
				for (int32 Nb : Nbs4)
				{
					if (LakeMask[Nb]) { bTouches = true; break; }
				}
				if (bTouches) break;
			}
			if (bTouches) { bDamPrereq = true; break; }
		}
		TArray<int32> ForestPs;
		PrefixSums(Forest, Cols, Rows, ForestPs);
		TArray<uint8> OpenFlags;
		OpenFlags.Init(0, N);
		for (int32 I = 0; I < N; ++I)
		{
			OpenFlags[I] = (WaterKind[I] == TEXT('.') && !Forest[I] && !SettlementCellSet[I] && Slopes[I] <= 20) ? 1 : 0;
		}
		TArray<int32> OpenPs;
		PrefixSums(OpenFlags, Cols, Rows, OpenPs);
		const double PlayableMargin = JGetD(Rules, TEXT("playable_margin_m"), 800.0);

		auto InPlayableMargin = [&](int32 Cell) -> bool
		{
			int32 C = 0, Rr = 0;
			ColRow(Cell, Cols, C, Rr);
			const double D1 = ((double)C + 0.5) * CellM;
			const double D2 = ((double)Cols - (double)C - 0.5) * CellM;
			const double D3 = ((double)Rr + 0.5) * CellM;
			const double D4 = ((double)Rows - (double)Rr - 0.5) * CellM;
			return FMath::Min(FMath::Min(D1, D2), FMath::Min(D3, D4)) >= PlayableMargin;
		};
		auto CanPlace = [&](int32 Cell, double MinSep = 2.0) -> bool
		{
			if (WaterKind[Cell] != TEXT('.') || Used[Cell] || ClaimedField[Cell] >= 0) return false;
			if (!InPlayableMargin(Cell)) return false;
			for (const FInternalPoi& P : Pois)
			{
				if (DistCells(Cell, P.Cell, Cols) < MinSep) return false;
			}
			return true;
		};
		auto NearestSettlement = [&](int32 Cell) -> int32
		{
			int32 Best = -1;
			double BestD = 0.0;
			for (int32 I = 0; I < Placed.Num(); ++I)
			{
				const double D = DistCells(Cell, Placed[I].CentreCell, Cols);
				if (Best < 0 || D < BestD)
				{
					BestD = D;
					Best = I;
				}
			}
			return Best;
		};
		auto LabelFor = [&](const FString& PType, int32 Cell, int32 SettlementIdx) -> FString
		{
			const FOrderedJsonValue* Cfg = JGet(PoiCfgAll, *PType);
			FString Label = JGetS(Cfg, TEXT("label"), PyTitle(PType));
			const int32 Base = SettlementIdx >= 0 ? SettlementIdx : NearestSettlement(Cell);
			FString Name;
			if (Base >= 0)
			{
				Name = FString::Printf(TEXT("%s %s"), *Placed[Base].Name, *Label);
			}
			else
			{
				Name = Label;
			}
			// FLASH-11: suffix until unused. Counting only the exact base name
			// made the 3rd POI reuse "Name II".
			FString Candidate = Name;
			int32 SuffixNum = 2;
			auto NameUsed = [&](const FString& Test) -> bool
			{
				for (const FInternalPoi& P : Pois)
				{
					if (P.Name == Test) return true;
				}
				return false;
			};
			while (NameUsed(Candidate))
			{
				const TCHAR* Suffix = nullptr;
				switch (SuffixNum)
				{
				case 2: Suffix = TEXT("II"); break;
				case 3: Suffix = TEXT("III"); break;
				case 4: Suffix = TEXT("IV"); break;
				case 5: Suffix = TEXT("V"); break;
				case 6: Suffix = TEXT("VI"); break;
				case 7: Suffix = TEXT("VII"); break;
				case 8: Suffix = TEXT("VIII"); break;
				case 9: Suffix = TEXT("IX"); break;
				case 10: Suffix = TEXT("X"); break;
				default: break;
				}
				const FString SuffixStr = Suffix ? FString(Suffix) : FString::FromInt(SuffixNum);
				Candidate = FString::Printf(TEXT("%s %s"), *Name, *SuffixStr);
				++SuffixNum;
			}
			return Candidate;
		};
		struct FExtraPoi
		{
			bool bCrossesCell = false;
			int32 CrossesCell = -1;
			bool bCrossesCells = false;
			TArray<int32> CrossesCells;
			bool bHasRoadId = false;
			FString RoadId;
			bool bHasRoadClass = false;
			FString RoadClass;
			bool bOnRiverCell = false;
			int32 OnRiverCell = -1;
		};
		auto AddPoi = [&](const FString& PType, int32 Cell, int32 SettlementIdx, const FExtraPoi& Extra)
		{
			const FOrderedJsonValue* Cfg = JGet(PoiCfgAll, *PType);
			FInternalPoi Rec;
			Rec.Id = FString::Printf(TEXT("poi%02d"), Pois.Num() + 1);
			Rec.Type = PType;
			Rec.Label = JGetS(Cfg, TEXT("label"), PyTitle(PType));
			Rec.Name = LabelFor(PType, Cell, SettlementIdx);
			Rec.At = CellCentre(Cell, Cols, CellM);
			Rec.Cell = Cell;
			if (SettlementIdx >= 0)
			{
				Rec.bHasSettlement = true;
				Rec.Settlement = Placed[SettlementIdx].Name;
				Rec.bHasSettlementId = true;
				Rec.SettlementId = Placed[SettlementIdx].Id;
			}
			if (Extra.bCrossesCell) { Rec.bHasCrossesCell = true; Rec.CrossesCell = Extra.CrossesCell; }
			if (Extra.bCrossesCells) { Rec.bHasCrossesCells = true; Rec.CrossesCells = Extra.CrossesCells; }
			if (Extra.bHasRoadId) { Rec.bHasRoadId = true; Rec.RoadId = Extra.RoadId; }
			if (Extra.bHasRoadClass) { Rec.bHasRoadClass = true; Rec.RoadClass = Extra.RoadClass; }
			if (Extra.bOnRiverCell) { Rec.bHasOnRiverCell = true; Rec.OnRiverCell = Extra.OnRiverCell; }
			Pois.Add(MoveTemp(Rec));
			Used[Cell] = 1;
		};
		FExtraPoi EmptyExtra;

		// FLASH-09: a bridge landing must not sit on a farm field (normal
		// POIs already go through CanPlace, which rejects claimed fields).
		auto BridgeOk = [&](int32 C) -> bool
		{
			return WaterKind[C] == TEXT('.') && !Used[C] && ClaimedField[C] < 0 && InPlayableMargin(C);
		};
		for (const FInternalBridge& B : Bridges)
		{
			int32 Cell = B.AtCell;
			if (WaterKind[Cell] != TEXT('.'))
			{
				const int32 First = B.CrossesCells.Num() > 0 ? B.CrossesCells[0] : Cell;
				Neighbours4(First, Cols, Rows, Nbs4);
				int32 DryNb = -1;
				for (int32 Nb : Nbs4)
				{
					if (WaterKind[Nb] == TEXT('.')) { DryNb = Nb; break; }
				}
				Cell = DryNb >= 0 ? DryNb : First;
			}
			if (!BridgeOk(Cell))
			{
				// Landing in a farm / used / outside the margin: nearest dry
				// non-farm cell to the middle crossing cell, ties by cell id.
				const int32 Anchor = B.CrossesCells.Num() > 0 ? B.CrossesCells[B.CrossesCells.Num() / 2] : Cell;
				int32 AC = 0, AR = 0;
				ColRow(Anchor, Cols, AC, AR);
				struct FCand { double Dist = 0.0; int32 Cell = -1; };
				TArray<FCand> Cands;
				for (int32 Rr = FMath::Max(0, AR - 3); Rr < FMath::Min(Rows, AR + 4); ++Rr)
				{
					for (int32 Cc = FMath::Max(0, AC - 3); Cc < FMath::Min(Cols, AC + 4); ++Cc)
					{
						const int32 Cand = IdxOf(Cc, Rr, Cols);
						if (BridgeOk(Cand)) Cands.Add({DistCells(Cand, Anchor, Cols), Cand});
					}
				}
				if (Cands.Num() == 0) continue;
				std::stable_sort(Cands.GetData(), Cands.GetData() + Cands.Num(), [](const FCand& A, const FCand& B2)
				{
					if (A.Dist != B2.Dist) return A.Dist < B2.Dist;
					return A.Cell < B2.Cell;
				});
				Cell = Cands[0].Cell;
			}
			if (Used[Cell] || !InPlayableMargin(Cell)) continue;
			const TArray<int32>& Crossings = B.CrossesCells;
			int32 RoadIdx = -1;
			for (int32 I = 0; I < Roads.Num(); ++I)
			{
				if (Roads[I].Id == B.RoadId) { RoadIdx = I; break; }
			}
			FExtraPoi Ex;
			Ex.bCrossesCell = true;
			Ex.CrossesCell = Crossings[Crossings.Num() / 2];
			Ex.bCrossesCells = true;
			Ex.CrossesCells = Crossings;
			Ex.bHasRoadId = true;
			Ex.RoadId = B.RoadId;
			if (RoadIdx >= 0)
			{
				Ex.bHasRoadClass = true;
				Ex.RoadClass = Roads[RoadIdx].Class;
			}
			AddPoi(TEXT("bridge"), Cell, -1, Ex);
		}

		auto RollCount = [&](const FOrderedJsonValue* Cfg) -> int32
		{
			const int32 Lo = JArrI(Cfg, TEXT("count"), 0, 0);
			const int32 Hi = JArrI(Cfg, TEXT("count"), 1, 0);
			if (JHas(Cfg, TEXT("chance")))
			{
				if (Rng.Random() >= JGetD(Cfg, TEXT("chance"), 0.0)) return 0;
				const FOrderedJsonValue* Cip = JGet(Cfg, TEXT("count_if_present"));
				if (Cip && Cip->Type == FOrderedJsonValue::EType::Array && Cip->Arr.Num() >= 2)
				{
					return (int32)Rng.RandInt(AsI(Cip->Arr[0].Get(), FMath::Max(Lo, 1)), AsI(Cip->Arr[1].Get(), Hi));
				}
				return (int32)Rng.RandInt(FMath::Max(Lo, 1), Hi);
			}
			return (int32)Rng.RandInt(Lo, Hi);
		};

		auto ChooseRandomTop = [&](const TArray<int32>& Cands, auto&& ScoreFn, int32 TopK = 24) -> int32
		{
			struct FSc { double Neg = 0.0; int32 Cell = 0; };
			TArray<FSc> Scored;
			for (int32 Cell : Cands)
			{
				if (CanPlace(Cell))
				{
					const double Sc = ScoreFn(Cell);
					Scored.Add({-Sc, Cell});
				}
			}
			if (Scored.Num() == 0) return -1;
			std::stable_sort(Scored.GetData(), Scored.GetData() + Scored.Num(), [](const FSc& A, const FSc& B)
			{
				if (A.Neg != B.Neg) return A.Neg < B.Neg;
				return A.Cell < B.Cell;
			});
			const int32 Num = FMath::Min(TopK, Scored.Num());
			TArray<int32> Top;
			Top.Reserve(Num);
			for (int32 I = 0; I < Num; ++I) Top.Add(Scored[I].Cell);
			return Top[Rng.ChoiceIndex(Top.Num())];
		};

		auto PlaceInside = [&](const FString& PType, const FOrderedJsonValue* Cfg, int32 Want) -> int32
		{
			int32 PlacedN = 0;
			TArray<int32> RankOf;
			RankOf.Init(99, Placed.Num());
			if (Placed.Num() > 0)
			{
				TArray<int32> SortedIdx;
				SortedIdx.SetNum(Placed.Num());
				for (int32 I = 0; I < Placed.Num(); ++I) SortedIdx[I] = I;
				std::stable_sort(SortedIdx.GetData(), SortedIdx.GetData() + SortedIdx.Num(), [&](int32 A, int32 B)
				{
					if (Placed[A].AreaActual != Placed[B].AreaActual) return Placed[A].AreaActual > Placed[B].AreaActual;
					return Placed[A].CentreCell < Placed[B].CentreCell;
				});
				for (int32 R = 0; R < SortedIdx.Num(); ++R) RankOf[SortedIdx[R]] = R;
			}
			int32 RankQual = 99;
			if (PType == TEXT("hospital")) RankQual = 0;
			else if (PType == TEXT("fire_station") || PType == TEXT("police_station")) RankQual = 1;
			else if (PType == TEXT("school") || PType == TEXT("water_tower")) RankQual = 2;
			TArray<int32> EligSets;
			for (int32 I = 0; I < Placed.Num(); ++I)
			{
				if (JGetD(Cfg, TEXT("min_area_km2"), 0.0) > Placed[I].AreaActual
					&& !(RankQual < 99 && RankOf[I] <= RankQual))
				{
					continue;
				}
				if (JGetB(Cfg, TEXT("largest_only"), false) && I != LargestIdx) continue;
				const FOrderedJsonValue* ST = JGet(Cfg, TEXT("settlement_types"));
				if (ST && ST->Type == FOrderedJsonValue::EType::Array && ST->Arr.Num() > 0)
				{
					if (!ContainsString(ST, Placed[I].Type)) continue;
				}
				EligSets.Add(I);
			}
			TArray<int32> Order = EligSets;
			Rng.Shuffle(Order);
			for (int32 SIdx : Order)
			{
				if (PlacedN >= Want) break;
				const TArray<FString> Pref = JArrStrings(JGet(Cfg, TEXT("districts")));
				TArray<int32> DCells;
				for (const FInternalDistrict& D : Placed[SIdx].Districts)
				{
					if (Pref.Contains(D.Type))
					{
						DCells.Append(D.Cells);
					}
				}
				TArray<int32> CandCells;
				if (DCells.Num() > 0)
				{
					DCells.Sort();
					for (int32 C : DCells)
					{
						if (CandCells.Num() == 0 || CandCells.Last() != C) CandCells.Add(C);
					}
				}
				else
				{
					CandCells = Placed[SIdx].Cells;
				}
				const bool bRim = JGetB(Cfg, TEXT("rim"), false);
				const int32 SCentre = Placed[SIdx].CentreCell;
				const int32 Cell = ChooseRandomTop(CandCells, [&](int32 C) -> double
				{
					const double Dc = DistCells(C, SCentre, Cols);
					return bRim ? Dc * 10.0 : -Dc;
				});
				if (Cell >= 0)
				{
					AddPoi(PType, Cell, SIdx, EmptyExtra);
					++PlacedN;
				}
			}
			return PlacedN;
		};

		TArray<double> ScoreMap;
		ScoreMap.Init(0.0, N);
		auto PlaceOutside = [&](const FString& PType, int32 Want, auto&& CandidateFn) -> int32
		{
			int32 PlacedN = 0;
			for (int32 I = 0; I < Want; ++I)
			{
				TArray<TPair<int32, double>> CandsScores = CandidateFn();
				TArray<int32> Cells;
				Cells.Reserve(CandsScores.Num());
				for (const TPair<int32, double>& P : CandsScores)
				{
					Cells.Add(P.Key);
					ScoreMap[P.Key] = P.Value;
				}
				const int32 Cell = ChooseRandomTop(Cells, [&](int32 C) -> double { return ScoreMap[C]; });
				if (Cell < 0) break;
				AddPoi(PType, Cell, -1, EmptyExtra);
				++PlacedN;
			}
			return PlacedN;
		};

		auto FlatOpenCandidate = [&](auto&& ExtraOk, auto&& ScoreFn) -> TArray<TPair<int32, double>>
		{
			TArray<TPair<int32, double>> Out;
			for (int32 I = 0; I < N; ++I)
			{
				if (WaterKind[I] != TEXT('.') || Forest[I] || Slopes[I] > 35) continue;
				if (!ExtraOk(I)) continue;
				Out.Emplace(I, ScoreFn(I));
			}
			return Out;
		};

		if (PoiCfgAll && PoiCfgAll->Type == FOrderedJsonValue::EType::Object)
		{
			for (const TPair<FString, TUniquePtr<FOrderedJsonValue>>& Pair : PoiCfgAll->Obj)
			{
				const FOrderedJsonValue* Cfg = Pair.Value.Get();
				if (!Cfg || Cfg->Type != FOrderedJsonValue::EType::Object) continue;
				const FString& PType = Pair.Key;
				if (PType == TEXT("bridge")) continue;
				int32 Want = RollCount(Cfg);
				const FOrderedJsonValue* Req = JGet(Cfg, TEXT("requires"));
				if (Req && Req->Type == FOrderedJsonValue::EType::String)
				{
					if (Req->StrVal == TEXT("coast") && !bAnyCoast) Want = 0;
					if (Req->StrVal == TEXT("lake_river") && !bDamPrereq) Want = 0;
				}
				int32 PlacedN = 0;
				const bool bInside = PType == TEXT("hospital") || PType == TEXT("police_station")
					|| PType == TEXT("fire_station") || PType == TEXT("school") || PType == TEXT("pharmacy")
					|| PType == TEXT("supermarket") || PType == TEXT("mall") || PType == TEXT("church")
					|| PType == TEXT("water_tower");
				if (bInside)
				{
					PlacedN = PlaceInside(PType, Cfg, Want);
				}
				else if (PType == TEXT("harbour_port"))
				{
					TArray<int32> Targets;
					TArray<int32> Ports;
					for (int32 I = 0; I < Placed.Num(); ++I)
					{
						if (Placed[I].Type == TEXT("port_city")) Ports.Add(I);
					}
					std::stable_sort(Ports.GetData(), Ports.GetData() + Ports.Num(), [&](int32 A, int32 B)
					{
						if (Placed[A].AreaActual != Placed[B].AreaActual) return Placed[A].AreaActual > Placed[B].AreaActual;
						return Placed[A].CentreCell < Placed[B].CentreCell;
					});
					for (int32 I = 0; I < Ports.Num() && I < 1; ++I) Targets.Add(Ports[I]);
					for (int32 I = 0; I < Placed.Num(); ++I)
					{
						if (Placed[I].Type == TEXT("coastal_village") && Rng.Random() < 0.35)
						{
							Targets.Add(I);
						}
					}
					const int32 MaxTargets = JArrI(Cfg, TEXT("count"), 1, 2);
					if (Targets.Num() > MaxTargets) Targets.SetNum(FMath::Max(MaxTargets, 0));
					for (int32 SIdx : Targets)
					{
						struct FShore { int32 Cell = 0; double Dist = 0.0; };
						TArray<FShore> Cands;
						for (int32 Cell = 0; Cell < N; ++Cell)
						{
							if (WaterKind[Cell] != TEXT('.') || !CanPlace(Cell)) continue;
							const bool bNearSea = DistSea[Cell] <= 1;
							const double Dist = DistCells(Cell, Placed[SIdx].CentreCell, Cols);
							const bool bWithin = Dist * CellM <= Placed[SIdx].RadiusM + 400.0;
							if (bNearSea && bWithin)
							{
								Cands.Add({Cell, Dist});
							}
						}
						std::stable_sort(Cands.GetData(), Cands.GetData() + Cands.Num(), [](const FShore& A, const FShore& B)
						{
							if (A.Dist != B.Dist) return A.Dist < B.Dist;
							return A.Cell < B.Cell;
						});
						int32 Cell = Cands.Num() > 0 ? Cands[0].Cell : -1;
						if (Cell < 0)
						{
							TArray<FShore> Shore;
							for (int32 I = 0; I < N; ++I)
							{
								if (WaterKind[I] == TEXT('.') && DistSea[I] <= 1 && CanPlace(I))
								{
									Shore.Add({I, DistCells(I, Placed[SIdx].CentreCell, Cols)});
								}
							}
							std::stable_sort(Shore.GetData(), Shore.GetData() + Shore.Num(), [](const FShore& A, const FShore& B)
							{
								if (A.Dist != B.Dist) return A.Dist < B.Dist;
								return A.Cell < B.Cell;
							});
							Cell = (Shore.Num() > 0 && Shore[0].Dist * CellM <= 2500.0) ? Shore[0].Cell : -1;
						}
						if (Cell >= 0)
						{
							AddPoi(PType, Cell, SIdx, EmptyExtra);
							++PlacedN;
						}
					}
					Want = FMath::Max(PlacedN, 0);
				}
				else if (PType == TEXT("dam"))
				{
					if (Want)
					{
						int32 BestRiver = -1;
						for (int32 Ri = 0; Ri < Rivers.Num(); ++Ri)
						{
							bool bTouches = false;
							for (int32 Cell : Rivers[Ri].Path)
							{
								if (LakeMask[Cell]) { bTouches = true; break; }
								Neighbours8(Cell, Cols, Rows, Nbs4);
								for (int32 Nb : Nbs4)
								{
									if (LakeMask[Nb]) { bTouches = true; break; }
								}
								if (bTouches) break;
							}
							if (bTouches) { BestRiver = Ri; break; }
						}
						if (BestRiver >= 0)
						{
							const TArray<int32>& Path = Rivers[BestRiver].Path;
							int32 Chosen = -1;
							for (int32 Back = 2; Back < FMath::Min(8, Path.Num()); ++Back)
							{
								const int32 Rc = Path[Path.Num() - 1 - Back];
								Neighbours4(Rc, Cols, Rows, Nbs4);
								TArray<int32> Banks;
								for (int32 Nb : Nbs4)
								{
									if (CanPlace(Nb)) Banks.Add(Nb);
								}
								if (Banks.Num() > 0)
								{
									Banks.Sort();
									Chosen = Banks[0];
									break;
								}
							}
							if (Chosen >= 0)
							{
								FExtraPoi Ex;
								Ex.bOnRiverCell = true;
								Ex.OnRiverCell = Path.Num() >= 3 ? Path[Path.Num() - 3] : Path.Last();
								AddPoi(PType, Chosen, -1, Ex);
								PlacedN = 1;
							}
						}
					}
				}
				else if (PType == TEXT("gas_station"))
				{
					const double MaxRoad = JGetD(Cfg, TEXT("max_dist_to_road_m"), 100.0) / (double)CellM;
					auto GasOk = [&](int32 I) -> bool
					{
						return (double)DistRoadMain[I] <= MaxRoad + 1.0 && DistSettlement[I] >= 1;
					};
					auto GasScore = [&](int32 I) -> double
					{
						const double Outside = DistSettlement[I] >= 1 ? 5.0 : 0.0;
						return Outside - Slopes[I] * 0.1 - (Forest[I] ? 0.0 : 1.0);
					};
					PlacedN = PlaceOutside(PType, Want, [&]() { return FlatOpenCandidate(GasOk, GasScore); });
				}
				else if (PType == TEXT("lighthouse"))
				{
					auto LightOk = [&](int32 I) -> bool
					{
						int32 SeaNb = 0;
						Neighbours4(I, Cols, Rows, Nbs4);
						for (int32 Nb : Nbs4) if (WaterKind[Nb] == TEXT('S')) ++SeaNb;
						return DistSea[I] <= 1 && (SeaNb >= 2 || (double)Heights[I] >= P70);
					};
					auto LightScore = [&](int32 I) -> double
					{
						int32 SeaNb = 0;
						Neighbours4(I, Cols, Rows, Nbs4);
						for (int32 Nb : Nbs4) if (WaterKind[Nb] == TEXT('S')) ++SeaNb;
						return SeaNb * 10.0 + Heights[I] * 0.05;
					};
					PlacedN = PlaceOutside(PType, Want, [&]() { return FlatOpenCandidate(LightOk, LightScore); });
				}
				else if (PType == TEXT("power_plant"))
				{
					TArray<uint8> IndMask;
					IndMask.Init(0, N);
					bool bAnyInd = false;
					for (const FInternalSettlement& S : Placed)
					{
						if (S.Type == TEXT("industrial_town"))
						{
							for (int32 C : S.Cells) { IndMask[C] = 1; bAnyInd = true; }
						}
					}
					TArray<int32> DistInd;
					if (bAnyInd) BfsDistMask(IndMask, Cols, Rows, DistInd);
					else DistInd.Init(InfDist, N);
					bool bAnyRiver = false;
					for (int32 I = 0; I < N; ++I) if (RiverMask[I]) { bAnyRiver = true; break; }
					TArray<int32> DistRiv;
					if (bAnyRiver) BfsDistMask(RiverMask, Cols, Rows, DistRiv);
					else DistRiv.Init(InfDist, N);
					auto PowerOk = [&](int32 I) -> bool
					{
						return ((double)DistInd[I] * CellM <= 1500.0 || (double)DistRiv[I] * CellM <= 1000.0)
							&& DistSettlement[I] >= 2;
					};
					auto PowerScore = [&](int32 I) -> double
					{
						return (Forest[I] ? 0.0 : 3.0) - Slopes[I] * 0.1;
					};
					PlacedN = PlaceOutside(PType, Want, [&]() { return FlatOpenCandidate(PowerOk, PowerScore); });
				}
				else if (PType == TEXT("prison") || PType == TEXT("military_outpost"))
				{
					const double MinSettle = JGetD(Cfg, TEXT("min_dist_to_settlement_m"), 1200.0);
					const double MaxRoad = JGetD(Cfg, TEXT("max_dist_to_road_m"), 800.0);
					auto OutOk = [&](int32 I) -> bool
					{
						return (double)DistSettlement[I] * CellM >= MinSettle && (double)DistRoadMain[I] * CellM <= MaxRoad;
					};
					auto OutScore = [&](int32 I) -> double
					{
						return FMath::Min((double)DistSettlement[I] * CellM, 3000.0) * 0.001 - Slopes[I] * 0.05;
					};
					PlacedN = PlaceOutside(PType, Want, [&]() { return FlatOpenCandidate(OutOk, OutScore); });
				}
				else if (PType == TEXT("airfield"))
				{
					auto AirCandidates = [&]() -> TArray<TPair<int32, double>>
					{
						TArray<TPair<int32, double>> Out;
						for (int32 I = 0; I < N; ++I)
						{
							if (WaterKind[I] != TEXT('.') || Slopes[I] > 12) continue;
							int32 C = 0, Rr = 0;
							ColRow(I, Cols, C, Rr);
							if (!(4 <= C && C < Cols - 4 && 4 <= Rr && Rr < Rows - 4)) continue;
							const int32 Total = RectSum(OpenPs, Cols, C - 4, Rr - 4, C + 4, Rr + 4);
							if (Total >= 75)
							{
								Out.Emplace(I, (double)Total * 0.1 - (double)DistSettlement[I] * 0.01);
							}
						}
						return Out;
					};
					PlacedN = PlaceOutside(PType, Want, AirCandidates);
				}
				else if (PType == TEXT("radio_tower"))
				{
					auto RadioCands = [&]() -> TArray<TPair<int32, double>>
					{
						TArray<TPair<int32, double>> Out;
						for (int32 I = 0; I < N; ++I)
						{
							if (WaterKind[I] == TEXT('.') && (double)Heights[I] >= P85 && CanPlace(I))
							{
								Out.Emplace(I, (double)Heights[I]);
							}
						}
						return Out;
					};
					PlacedN = PlaceOutside(PType, Want, RadioCands);
				}
				else if (PType == TEXT("campground") || PType == TEXT("cabins") || PType == TEXT("ranger_station"))
				{
					const FString Kind = PType;
					auto ForestCands = [&]() -> TArray<TPair<int32, double>>
					{
						TArray<TPair<int32, double>> Out;
						for (int32 I = 0; I < N; ++I)
						{
							if (WaterKind[I] != TEXT('.') || !Forest[I]) continue;
							int32 C = 0, Rr = 0;
							ColRow(I, Cols, C, Rr);
							const int32 C0 = FMath::Max(0, C - 2), R0 = FMath::Max(0, Rr - 2);
							const int32 C1 = FMath::Min(Cols - 1, C + 2), R1 = FMath::Min(Rows - 1, Rr + 2);
							const int32 Trees = RectSum(ForestPs, Cols, C0, R0, C1, R1);
							const double Dset = (double)DistSettlement[I] * CellM;
							if (Kind == TEXT("campground") && !(150.0 <= Dset && Dset <= 3000.0 && (double)DistRoadMain[I] * CellM <= 2000.0))
							{
								continue;
							}
							if (Kind == TEXT("cabins") && !(250.0 <= Dset && Dset <= 2500.0)) continue;
							if (Kind == TEXT("ranger_station"))
							{
								Neighbours4(I, Cols, Rows, Nbs4);
								bool bEdge = false;
								for (int32 Nb : Nbs4) if (!Forest[Nb]) { bEdge = true; break; }
								if (!bEdge || (double)DistRoadMain[I] * CellM > 1500.0) continue;
							}
							Out.Emplace(I, (double)Trees * 0.5 - std::abs(Dset - 800.0) * 0.0005);
						}
						return Out;
					};
					PlacedN = PlaceOutside(PType, Want, ForestCands);
				}
				else if (PType == TEXT("cemetery"))
				{
					auto CemOk = [&](int32 I) -> bool
					{
						return DistSettlement[I] >= 2 && DistSettlement[I] <= 16 && Slopes[I] <= 25;
					};
					auto CemScore = [&](int32 I) -> double
					{
						return (Forest[I] ? 0.0 : 2.0) - std::abs((double)DistSettlement[I] - 6.0);
					};
					PlacedN = PlaceOutside(PType, Want, [&]() { return FlatOpenCandidate(CemOk, CemScore); });
				}
				else if (PType == TEXT("junkyard"))
				{
					const double MaxRoad = JGetD(Cfg, TEXT("max_dist_to_road_m"), 400.0);
					auto JunkOk = [&](int32 I) -> bool
					{
						return DistSettlement[I] >= 2 && (double)DistRoadMain[I] * CellM <= MaxRoad;
					};
					auto JunkScore = [&](int32 I) -> double
					{
						return (Forest[I] ? 0.0 : 2.0) - Slopes[I] * 0.1;
					};
					PlacedN = PlaceOutside(PType, Want, [&]() { return FlatOpenCandidate(JunkOk, JunkScore); });
				}
				else if (PType == TEXT("quarry"))
				{
					auto QuarryCands = [&]() -> TArray<TPair<int32, double>>
					{
						TArray<TPair<int32, double>> Out;
						for (int32 I = 0; I < N; ++I)
						{
							if (WaterKind[I] != TEXT('.') || !((double)Heights[I] >= P70 && (double)Heights[I] <= P90 + 50.0))
							{
								continue;
							}
							Out.Emplace(I, -std::abs((double)Heights[I] - (P70 + P90) / 2.0) * 0.05);
						}
						return Out;
					};
					PlacedN = PlaceOutside(PType, Want, QuarryCands);
				}
				else
				{
					PlacedN = 0;
				}
				if (Want && PlacedN < Want && PType != TEXT("harbour_port") && PType != TEXT("dam"))
				{
					Clamped.Add(FString::Printf(TEXT("%s: placed %d of %d rolled (no eligible site)"), *PType, PlacedN, Want));
				}
			}
		}
	}

	TArray<int32> LargestComponent(const TArray<uint8>& Passable, int32 Cols, int32 Rows)
	{
		const int32 N = Cols * Rows;
		TArray<uint8> Seen;
		Seen.Init(0, N);
		TArray<int32> Best;
		TArray<int32> Nbs;
		Nbs.Reserve(4);
		for (int32 Start = 0; Start < N; ++Start)
		{
			if (Seen[Start] || !Passable[Start]) continue;
			TArray<int32> Comp;
			TArray<int32> Q;
			Q.Add(Start);
			Seen[Start] = 1;
			int32 Head = 0;
			while (Head < Q.Num())
			{
				const int32 Cur = Q[Head++];
				Comp.Add(Cur);
				Neighbours4(Cur, Cols, Rows, Nbs);
				for (int32 Nb : Nbs)
				{
					if (Passable[Nb] && !Seen[Nb])
					{
						Seen[Nb] = 1;
						Q.Add(Nb);
					}
				}
			}
			Comp.Sort();
			if (Comp.Num() > Best.Num())
			{
				Best = MoveTemp(Comp);
			}
		}
		return Best;
	}

	FMAWorldSummary FWorldRoller::BuildSummary(const TArray<FInternalSettlement>& Placed,
		const TArray<FInternalPoi>& Pois, const TArray<FInternalFarm>& Fields, const TArray<int32>& Heights,
		const TArray<TCHAR>& WaterKind, const TArray<uint8>& Forest, const TArray<FString>& Edges,
		const FMAWorldMountain& Mountains, const TArray<FInternalLake>& Lakes, const TArray<FInternalRiver>& Rivers,
		double FarmPctFlatOpen, int32 FarmEligibleCount)
	{
		FMAWorldSummary Sm;
		const FOrderedJsonValue* Settlements = R(TEXT("settlements"));
		const FOrderedJsonValue* Types = JGet(Settlements, TEXT("types"));
		if (Types && Types->Type == FOrderedJsonValue::EType::Object)
		{
			for (const TPair<FString, TUniquePtr<FOrderedJsonValue>>& Pair : Types->Obj)
			{
				if (Pair.Value->Type != FOrderedJsonValue::EType::Object) continue;
				int32 Count = 0;
				for (const FInternalSettlement& S : Placed)
				{
					if (S.Type == Pair.Key) ++Count;
				}
				Sm.SettlementsByType.Emplace(Pair.Key, Count);
			}
		}
		TArray<TPair<FString, int32>> DistrictCells;
		TArray<TPair<FString, double>> DistrictMap;
		int32 TotalSettled = 0;
		for (const FInternalSettlement& S : Placed)
		{
			TotalSettled += S.Cells.Num();
			for (const FInternalDistrict& D : S.Districts)
			{
				bool bFound = false;
				for (TPair<FString, int32>& P : DistrictCells)
				{
					if (P.Key == D.Type) { P.Value += D.Cells.Num(); bFound = true; break; }
				}
				if (!bFound) DistrictCells.Emplace(D.Type, D.Cells.Num());
				bool bFound2 = false;
				for (TPair<FString, double>& P : DistrictMap)
				{
					if (P.Key == D.Type) { P.Value += (double)D.Cells.Num() * CellM * CellM / 1e6; bFound2 = true; break; }
				}
				if (!bFound2) DistrictMap.Emplace(D.Type, (double)D.Cells.Num() * CellM * CellM / 1e6);
			}
		}
		DistrictCells.Sort([](const TPair<FString, int32>& A, const TPair<FString, int32>& B) { return A.Key < B.Key; });
		DistrictMap.Sort([](const TPair<FString, double>& A, const TPair<FString, double>& B) { return A.Key < B.Key; });
		for (const TPair<FString, int32>& P : DistrictCells)
		{
			Sm.DistrictsPctOfSettled.Emplace(P.Key, R2((double)P.Value / (double)FMath::Max(TotalSettled, 1) * 100.0));
		}
		const double TotalMapKm2 = (double)((int64)Cols * Rows * CellM * CellM) / 1e6;
		for (const TPair<FString, double>& P : DistrictMap)
		{
			Sm.DistrictsPctOfMap.Emplace(P.Key, R2(P.Value / TotalMapKm2 * 100.0));
		}
		const FOrderedJsonValue* PoiCfg = R(TEXT("pois"));
		if (PoiCfg && PoiCfg->Type == FOrderedJsonValue::EType::Object)
		{
			for (const TPair<FString, TUniquePtr<FOrderedJsonValue>>& Pair : PoiCfg->Obj)
			{
				if (Pair.Value->Type != FOrderedJsonValue::EType::Object) continue;
				int32 Count = 0;
				for (const FInternalPoi& P : Pois) if (P.Type == Pair.Key) ++Count;
				Sm.PoiCounts.Emplace(Pair.Key, Count);
			}
		}
		int32 SeaN = 0, LakeN = 0, RiverN = 0, ForestN = 0;
		TArray<uint8> SeaMask;
		SeaMask.Init(0, N);
		for (int32 I = 0; I < N; ++I)
		{
			if (WaterKind[I] == TEXT('S')) { ++SeaN; SeaMask[I] = 1; }
			else if (WaterKind[I] == TEXT('L')) ++LakeN;
			else if (WaterKind[I] == TEXT('R')) ++RiverN;
			if (Forest[I]) ++ForestN;
		}
		int32 FarmCells = 0;
		TArray<uint8> FarmMask;
		FarmMask.Init(0, N);
		for (const FInternalFarm& F : Fields)
		{
			FarmCells += F.Cells.Num();
			for (int32 C : F.Cells) FarmMask[C] = 1;
		}
		const FCoastStats CStats = CoastDepthStats(SeaMask, Cols, Rows, Edges, CellM);
		TArray<uint8> ForestSet;
		ForestSet.Init(0, N);
		for (int32 I = 0; I < N; ++I) ForestSet[I] = Forest[I] ? 1 : 0;
		TArray<TArray<int32>> Comps;
		LabelledComponents(ForestSet, Cols, Rows, true, Comps);
		int32 MaxWood = 0;
		for (const TArray<int32>& Comp : Comps) MaxWood = FMath::Max(MaxWood, Comp.Num());
		const double CellKm2 = ((double)CellM * (double)CellM) / 1e6;
		Sm.SettlementTotal = Placed.Num();
		Sm.FarmSteadCount = 0;
		for (const FInternalFarm& F : Fields) if (F.bHasFarmstead) ++Sm.FarmSteadCount;
		Sm.FarmFieldCount = Fields.Num();
		Sm.FarmsOfMapPct = R2((double)FarmCells / (double)N * 100.0);
		Sm.FarmEligiblePctOfMap = R2((double)FarmEligibleCount / (double)N * 100.0);
		Sm.FarmEligiblePctOfLand = R2((double)FarmEligibleCount / (double)FMath::Max(N - SeaN - LakeN, 1) * 100.0);
		Sm.LandUse.Water = R2((double)(SeaN + LakeN) / (double)N * 100.0);
		Sm.LandUse.Sea = R2((double)SeaN / (double)N * 100.0);
		Sm.LandUse.Lakes = R2((double)LakeN / (double)N * 100.0);
		Sm.LandUse.Rivers = R2((double)RiverN / (double)N * 100.0);
		Sm.LandUse.Forest = R2((double)ForestN / (double)N * 100.0);
		Sm.LandUse.Farms = R2((double)FarmCells / (double)N * 100.0);
		Sm.LandUse.FarmsOfFlatOpen = R2(FarmPctFlatOpen);
		Sm.LandUse.Settlements = R2((double)TotalSettled / (double)N * 100.0);
		Sm.Rivers = Rivers.Num();
		Sm.Lakes = Lakes.Num();
		Sm.CoastEdges = Edges;
		Sm.CoastDepthRangeM = RoundInt(CStats.RangeCells * CellM);
		Sm.CoastDepthStdM = RoundInt(CStats.StdCells * CellM);
		Sm.CoastDeepestBayM = RoundInt(CStats.MaxCells * CellM);
		Sm.LargestWoodPctOfMap = R2((double)MaxWood / (double)FMath::Max(N, 1) * 100.0);
		Sm.LargestForestRectKm2 = R2((double)LargestRectangleCells(Forest, Cols, Rows) * CellKm2);
		Sm.LargestFarmRectKm2 = R2((double)LargestRectangleCells(FarmMask, Cols, Rows) * CellKm2);
		Sm.Mountains = Mountains;
		if (Placed.Num() > 0)
		{
			int32 Best = 0;
			for (int32 I = 1; I < Placed.Num(); ++I)
			{
				if (Placed[I].AreaActual > Placed[Best].AreaActual) Best = I;
			}
			Sm.bHasLargestSettlement = true;
			Sm.LargestSettlementName = Placed[Best].Name;
			Sm.LargestSettlementType = Placed[Best].Type;
		}
		int32 MaxH = 0;
		if (Heights.Num() > 0)
		{
			MaxH = Heights[0];
			for (int32 H : Heights) MaxH = FMath::Max(MaxH, H);
		}
		Sm.MaxHeightM = MaxH;
		return Sm;
	}

	void FWorldRoller::ExportWorld(const TArray<int32>& Heights, const TArray<TCHAR>& WaterKind,
		const TArray<uint8>& Forest, const TArray<uint8>& Sea, const TArray<uint8>& Coast,
		const TArray<uint8>& Beach, const TArray<FString>& Edges, const FMAWorldMountain& Mountains,
		const TArray<FInternalLake>& Lakes, const TArray<FInternalRiver>& Rivers,
		const TArray<FInternalSettlement>& Placed, const TArray<FInternalFarm>& Fields,
		const TArray<FInternalPoi>& Pois, const TArray<FInternalRoad>& Roads,
		const TArray<FInternalBridge>& Bridges, double FarmPctFlatOpen, int32 FarmEligibleCount,
		FMAWorldRollResult& Out)
	{
		Out = FMAWorldRollResult();
		Out.Seed = Seed;
		FMAPyRandom NameRng = Stream(999);
		TArray<FString> Taken;
		Out.RegionName = MakeName(NameRng, Taken);
		Out.WidthKm = JArrD(Rules, TEXT("map_km"), 0, 8.0);
		Out.HeightKm = JArrD(Rules, TEXT("map_km"), 1, 8.0);
		Out.CropMinKm = JGetD(Rules, TEXT("crop_min_km"), 0.0);
		Out.CellM = CellM;
		Out.Cols = Cols;
		Out.Rows = Rows;
		for (int32 Rr = 0; Rr < Rows; ++Rr)
		{
			FString WRow, FRow;
			TArray<int32> HRow;
			HRow.Reserve(Cols);
			for (int32 C = 0; C < Cols; ++C)
			{
				const int32 I = IdxOf(C, Rr, Cols);
				WRow.AppendChar(WaterKind[I]);
				HRow.Add(RoundInt((double)Heights[I]));
				FRow.AppendChar(Forest[I] ? TEXT('1') : TEXT('0'));
			}
			Out.WaterRows.Add(WRow);
			Out.HeightRows.Add(MoveTemp(HRow));
			Out.ForestRows.Add(FRow);
		}
		Out.CoastEdges = Edges;
		for (int32 I = 0; I < N; ++I)
		{
			if (WaterKind[I] == TEXT('S')) Out.SeaCells.Add(I);
			if (Coast[I] && WaterKind[I] == TEXT('.')) Out.CoastCells.Add(I);
			if (Beach[I] && WaterKind[I] == TEXT('.')) Out.BeachCells.Add(I);
		}
		Out.Mountains = Mountains;
		for (int32 Li = 0; Li < Lakes.Num(); ++Li)
		{
			const FInternalLake& Lk = Lakes[Li];
			FMAWorldLakeOut Lo;
			Lo.Id = FString::Printf(TEXT("lake%d"), Li + 1);
			Lo.Centre = CellCentre(Lk.CentreCell, Cols, CellM);
			Lo.CentreCell = Lk.CentreCell;
			Lo.Cells = Lk.Cells;
			int32 MinC = 0, MinR = 0, MaxC = 0, MaxR = 0;
			for (int32 I = 0; I < Lk.Cells.Num(); ++I)
			{
				int32 C = 0, Rr = 0;
				ColRow(Lk.Cells[I], Cols, C, Rr);
				if (I == 0) { MinC = MaxC = C; MinR = MaxR = Rr; }
				else { MinC = FMath::Min(MinC, C); MaxC = FMath::Max(MaxC, C); MinR = FMath::Min(MinR, Rr); MaxR = FMath::Max(MaxR, Rr); }
			}
			Lo.BboxCells = {MinC, MinR, MaxC, MaxR};
			Lo.AreaKm2 = R2((double)Lk.Cells.Num() * CellM * CellM / 1e6);
			Out.Lakes.Add(MoveTemp(Lo));
		}
		const FOrderedJsonValue* Water = R(TEXT("water"));
		for (int32 Ri = 0; Ri < Rivers.Num(); ++Ri)
		{
			const FInternalRiver& Rv = Rivers[Ri];
			TArray<FVector2D> Pts;
			Pts.Reserve(Rv.Line.Num());
			for (const FVector2D& P : Rv.Line) Pts.Add(FVector2D(Round1(P.X), Round1(P.Y)));
			double LengthM = 0.0;
			for (int32 I = 0; I + 1 < Pts.Num(); ++I)
			{
				LengthM += std::hypot(Pts[I + 1].X - Pts[I].X, Pts[I + 1].Y - Pts[I].Y);
			}
			FMAWorldRiverOut Ro;
			Ro.Id = FString::Printf(TEXT("river%d"), Ri + 1);
			Ro.Polyline = Pts;
			Ro.Cells = Rv.Cells;
			Ro.SourceCell = Rv.SourceCell;
			Ro.WidthM = R2(Rv.WidthM);
			Ro.WidthDownstreamM = R2(Rv.WidthDownstreamM);
			Ro.Mouth = Rv.Mouth;
			Ro.LengthKm = R2(LengthM / 1000.0);
			Out.Rivers.Add(MoveTemp(Ro));
		}
		for (const FInternalSettlement& S : Placed)
		{
			FMAWorldSettlementOut So;
			for (const FInternalDistrict& D : S.Districts)
			{
				FMAWorldDistrictOut Do;
				Do.Type = D.Type;
				Do.Cells = D.Cells;
				Do.bHasSeedCell = D.bHasSeedCell;
				Do.SeedCell = D.SeedCell;
				Do.Centre = D.Centre;
				Do.AreaKm2 = D.AreaKm2;
				Do.SharePct = D.SharePct;
				Do.TargetSharePct = D.TargetSharePct;
				So.Districts.Add(MoveTemp(Do));
			}
			So.Id = S.Id;
			So.Name = S.Name;
			So.Type = S.Type;
			So.Centre = S.Centre;
			So.CentreCell = S.CentreCell;
			So.Cells = S.Cells;
			So.AreaKm2 = R2(S.AreaActual);
			So.TargetAreaKm2 = R2(S.AreaTarget);
			So.RadiusM = R2(S.RadiusM);
			So.bIsLargest = S.bIsLargest;
			Out.Settlements.Add(MoveTemp(So));
		}
		for (int32 Fi = 0; Fi < Fields.Num(); ++Fi)
		{
			const FInternalFarm& F = Fields[Fi];
			FMAWorldFarmOut Fo;
			Fo.Id = FString::Printf(TEXT("farm%02d"), Fi + 1);
			Fo.Kind = F.Kind;
			Fo.RectCells = F.RectCells;
			Fo.Cells = F.Cells;
			Fo.Cells.Sort();
			for (const FVector2D& P : F.Polygon) Fo.Polygon.Add(FVector2D(R2(P.X), R2(P.Y)));
			Fo.RowAngleDeg = R2(F.RowAngleDeg);
			Fo.AreaKm2 = R2((double)F.Cells.Num() * CellM * CellM / 1e6);
			Fo.bHasFarmstead = F.bHasFarmstead;
			if (F.bHasFarmstead)
			{
				Fo.FarmsteadAt = CellCentre(F.FarmsteadCell, Cols, CellM);
				Fo.FarmsteadCell = F.FarmsteadCell;
			}
			// P322: the field as a patchwork of parcels. Its own random stream (from where the field lies), so the rest of the roll is
			// the one it always was.
			{
				double Cx = 0.0, Cy = 0.0;
				for (const FVector2D& P : F.Polygon) { Cx += P.X; Cy += P.Y; }
				Cx /= (double)FMath::Max(F.Polygon.Num(), 1);
				Cy /= (double)FMath::Max(F.Polygon.Num(), 1);
				FMAPyRandom ParcelRng(((int64)std::llround(Cx * 10.0) * 1000003LL) ^ ((int64)std::llround(Cy * 10.0) * 7919LL) ^ 0x5eedfa12LL);
				TArray<FFarmParcel> Parcels;
				// P326 v4: the field is first sliced along every road that crosses it, then each side is split into parcels.
				TArray<TArray<FVector2D>> RoadPieces;
				const bool bRoadSliced = FarmSlicePolyByRoads(F.Polygon, Roads, RoadPieces);
				for (const TArray<FVector2D>& RoadPiece : RoadPieces)
				{
					FarmSplitField(RoadPiece, ParcelRng.Uniform(9000.0, 18500.0), ParcelRng, 0, Parcels);
				}
				if (Parcels.Num() == 0 && !bRoadSliced)
				{
					FFarmParcel Whole;
					Whole.Poly = F.Polygon;
					Whole.RowAngleDeg = F.RowAngleDeg;
					Parcels.Add(MoveTemp(Whole));
				}
				int32 FarmsteadParcel = -1;
				double FarmsteadD = 1e300;
				for (int32 Pj = 0; F.bHasFarmstead && Pj < Parcels.Num(); ++Pj)
				{
					const FVector2D& Pt = Fo.FarmsteadAt;
					double D = 1e300;
					if (FarmPointInPoly(Pt.X, Pt.Y, Parcels[Pj].Poly)) D = 0.0;
					else
					{
						for (int32 K = 0; K < Parcels[Pj].Poly.Num(); ++K)
						{
							const FVector2D& A = Parcels[Pj].Poly[K];
							const FVector2D& B = Parcels[Pj].Poly[(K + 1) % Parcels[Pj].Poly.Num()];
							D = FMath::Min(D, FarmPointSegDist(Pt.X, Pt.Y, A.X, A.Y, B.X, B.Y));
						}
					}
					if (D < FarmsteadD) { FarmsteadD = D; FarmsteadParcel = Pj; }
				}
				for (int32 Pj = 0; Pj < Parcels.Num(); ++Pj)
				{
					FMAWorldFarmOut Po;
					Po.Id = Fo.Id;
					// neighbours mostly share the field's use, with the odd other one among them
					Po.Kind = ParcelRng.Random() < 0.72 ? F.Kind : (F.Kind == TEXT("crop") ? FString(TEXT("pasture")) : FString(TEXT("crop")));
					for (const FVector2D& P : Parcels[Pj].Poly) Po.Polygon.Add(FVector2D(R2(P.X), R2(P.Y)));
					Po.RowAngleDeg = R2(Parcels[Pj].RowAngleDeg);
					Po.AreaKm2 = std::abs(FarmPolyArea(Parcels[Pj].Poly)) / 1e6;
					if (Pj == FarmsteadParcel)
					{
						Po.bHasFarmstead = true;
						Po.FarmsteadAt = Fo.FarmsteadAt;
						Po.FarmsteadCell = Fo.FarmsteadCell;
					}
					Out.FarmParcels.Add(MoveTemp(Po));
				}
			}
			Out.Farms.Add(MoveTemp(Fo));
		}
		for (const FInternalRoad& Rd : Roads)
		{
			FMAWorldRoadOut Ro;
			Ro.Id = Rd.Id;
			Ro.Class = Rd.Class;
			Ro.Label = Rd.Label;
			Ro.Polyline = Rd.Polyline;
			Ro.Cells = Rd.Cells;
			Ro.WidthM = Rd.WidthM;
			Ro.Bridges = Rd.Bridges;
			Out.Roads.Add(MoveTemp(Ro));
		}
		for (const FInternalPoi& P : Pois)
		{
			FMAWorldPoiOut Po;
			Po.Id = P.Id;
			Po.Type = P.Type;
			Po.Label = P.Label;
			Po.Name = P.Name;
			Po.At = P.At;
			Po.Cell = P.Cell;
			Po.bHasSettlement = P.bHasSettlement;
			Po.Settlement = P.Settlement;
			Po.bHasSettlementId = P.bHasSettlementId;
			Po.SettlementId = P.SettlementId;
			Po.bHasCrossesCell = P.bHasCrossesCell;
			Po.CrossesCell = P.CrossesCell;
			Po.bHasCrossesCells = P.bHasCrossesCells;
			Po.CrossesCells = P.CrossesCells;
			Po.bHasRoadId = P.bHasRoadId;
			Po.RoadId = P.RoadId;
			Po.bHasRoadClass = P.bHasRoadClass;
			Po.RoadClass = P.RoadClass;
			Po.bHasOnRiverCell = P.bHasOnRiverCell;
			Po.OnRiverCell = P.OnRiverCell;
			Out.Pois.Add(MoveTemp(Po));
		}
		for (const FInternalPoi& P : Pois)
		{
			if (P.Type == TEXT("bridge"))
			{
				FMAWorldBridgeOut Bo;
				Bo.PoiId = P.Id;
				Bo.At = P.At;
				Bo.Cell = P.Cell;
				Bo.CrossesCells = P.CrossesCells;
				Bo.bHasRoadId = P.bHasRoadId;
				Bo.RoadId = P.RoadId;
				Out.Bridges.Add(MoveTemp(Bo));
			}
		}
		Out.Summary = BuildSummary(Placed, Pois, Fields, Heights, WaterKind, Forest, Edges, Mountains, Lakes, Rivers,
			FarmPctFlatOpen, FarmEligibleCount);
		Out.MaxHeightM = Out.Summary.MaxHeightM;
		Out.ClampedRules = Clamped;
	}

	bool FWorldRoller::Roll(FMAWorldRollResult& OutResult, FString& OutError)
	{
		(void)OutError;
		CellM = JGetI(Rules, TEXT("cell_m"), 50);
		Cols = RoundInt(JArrD(Rules, TEXT("map_km"), 0, 8.0) * 1000.0 / (double)CellM);
		Rows = RoundInt(JArrD(Rules, TEXT("map_km"), 1, 8.0) * 1000.0 / (double)CellM);
		N = Cols * Rows;
		Clamped.Reset();

		TArray<double> HeightsF;
		FMAWorldMountain Mountains;
		FMAPyRandom Rng10 = Stream(10);
		BuildHeights(Rng10, HeightsF, Mountains);
		TArray<uint8> Sea, Coast, Beach;
		TArray<FString> Edges;
		FMAPyRandom Rng20 = Stream(20);
		BuildSea(Rng20, Sea, Coast, Beach, Edges);
		TArray<int32> Heights;
		Heights.SetNum(N);
		for (int32 I = 0; I < N; ++I)
		{
			Heights[I] = RoundInt(HeightsF[I]);
			if (Sea[I]) Heights[I] = -30;
		}
		TArray<int32> SeaDist0;
		{
			TArray<uint8> NotSea;
			NotSea.SetNum(N);
			for (int32 I = 0; I < N; ++I) NotSea[I] = Sea[I] ? 0 : 1;
			BfsDistMask(NotSea, Cols, Rows, SeaDist0);
		}
		for (int32 I = 0; I < N; ++I)
		{
			if (Sea[I])
			{
				Heights[I] = TruncInt(-(3.0 + (double)FMath::Min(SeaDist0[I], 25) * 1.5));
			}
		}
		TArray<uint8> Lake;
		TArray<FInternalLake> Lakes;
		FMAPyRandom Rng30 = Stream(30);
		BuildLakes(Rng30, Sea, Lake, Lakes);
		for (const FInternalLake& Lk : Lakes)
		{
			for (int32 J : Lk.Cells) Heights[J] = -2;
		}
		TArray<TCHAR> WaterKind;
		WaterKind.Init(TEXT('.'), N);
		for (int32 I = 0; I < N; ++I)
		{
			if (Sea[I]) WaterKind[I] = TEXT('S');
			else if (Lake[I]) WaterKind[I] = TEXT('L');
		}
		TArray<double> Filled;
		TArray<int32> Parent;
		PriorityFlood(Heights, Sea, Lake, Filled, Parent);
		TArray<FInternalRiver> Rivers;
		TArray<uint8> RiverMask;
		FMAPyRandom Rng40 = Stream(40);
		BuildRivers(Rng40, Heights, Filled, Parent, Sea, Lake, Lakes, WaterKind, Rivers, RiverMask);
		TArray<uint8> Forest;
		TArray<double> ForestScores;
		FMAPyRandom Rng50 = Stream(50);
		BuildForest(Rng50, Heights, WaterKind, Forest, ForestScores);
		TArray<int32> LakeCells;
		for (int32 I = 0; I < N; ++I) if (Lake[I]) LakeCells.Add(I);
		TArray<int32> CoastCells, BeachCells;
		for (int32 I = 0; I < N; ++I)
		{
			if (Coast[I] && WaterKind[I] == TEXT('.')) CoastCells.Add(I);
			if (Beach[I] && WaterKind[I] == TEXT('.')) BeachCells.Add(I);
		}
		TArray<uint8> Passable;
		Passable.SetNum(N);
		for (int32 I = 0; I < N; ++I) Passable[I] = (WaterKind[I] == TEXT('.') || WaterKind[I] == TEXT('R')) ? 1 : 0;
		const TArray<int32> Allowed = LargestComponent(Passable, Cols, Rows);
		TArray<int32> Slopes;
		Slopes.Init(0, N);
		TArray<int32> Nbs4;
		Nbs4.Reserve(4);
		for (int32 I = 0; I < N; ++I)
		{
			int32 Mx = 0;
			Neighbours4(I, Cols, Rows, Nbs4);
			for (int32 Nb : Nbs4)
			{
				if (WaterKind[Nb] == TEXT('S') || WaterKind[Nb] == TEXT('L')) continue;
				Mx = FMath::Max(Mx, std::abs(Heights[Nb] - Heights[I]));
			}
			Slopes[I] = Mx;
		}
		TArray<int32> DistSea, DistRiver;
		BfsDistMask(Sea, Cols, Rows, DistSea);
		BfsDistMask(RiverMask, Cols, Rows, DistRiver);
		TArray<FInternalSettlement> Placed;
		FMAPyRandom Rng60 = Stream(60);
		PlaceSettlements(Rng60, Heights, WaterKind, DistSea, DistRiver, Allowed, Slopes, Forest, Edges, Placed);
		TArray<int32> Dummy;
		AssignDistricts(Dummy, Placed, DistSea, Forest, RiverMask);
		TArray<uint8> SettlementMask;
		SettlementMask.Init(0, N);
		for (const FInternalSettlement& S : Placed)
		{
			for (int32 C : S.Cells) SettlementMask[C] = 1;
		}
		TArray<int32> DistSettlement;
		BfsDistMask(SettlementMask, Cols, Rows, DistSettlement);
		const FOrderedJsonValue* ForestCfg = JGet(JGet(Rules, TEXT("terrain")), TEXT("forest"));
		const int32 ClearCells = TruncInt(std::floor(JGetD(ForestCfg, TEXT("clear_near_settlement_m"), 300.0) / (double)CellM));
		for (int32 I = 0; I < N; ++I)
		{
			if (DistSettlement[I] <= ClearCells) Forest[I] = 0;
		}
		TArray<FInternalRoad> Roads;
		TArray<FInternalBridge> Bridges;
		BuildRoads(Placed, Heights, WaterKind, RiverMask, Roads, Bridges);
		TArray<uint8> RoadMainMask;
		RoadMainMask.Init(0, N);
		for (const FInternalRoad& Rd : Roads)
		{
			if (Rd.Class == TEXT("highway") || Rd.Class == TEXT("main"))
			{
				for (int32 C : Rd.Cells) RoadMainMask[C] = 1;
			}
		}
		TArray<int32> DistRoadMain;
		BfsDistMask(RoadMainMask, Cols, Rows, DistRoadMain);
		TArray<FInternalFarm> Fields;
		TArray<int32> ClaimedField;
		int32 ClaimedCount = 0;
		TArray<int32> Eligible;
		double FarmPct = 0.0;
		FMAPyRandom Rng70 = Stream(70);
		BuildFarms(Rng70, Heights, WaterKind, Forest, Slopes, DistSettlement, DistRoadMain, SettlementMask, Mountains,
			Placed, Roads, Fields, ClaimedField, ClaimedCount, Eligible, FarmPct);
		for (int32 I = 0; I < N; ++I)
		{
			if (ClaimedField[I] >= 0) Forest[I] = 0;
		}
		TArray<uint8> Protected;
		Protected.Init(0, N);
		for (int32 I = 0; I < N; ++I)
		{
			Protected[I] = (SettlementMask[I] || ClaimedField[I] >= 0) ? 1 : 0;
		}
		CleanupForest(Forest, WaterKind, &Protected, &ForestScores);
		TArray<FInternalPoi> Pois;
		FMAPyRandom Rng80 = Stream(80);
		BuildPois(Rng80, Heights, WaterKind, Forest, Slopes, Placed, Roads, Bridges, ClaimedField, DistSettlement,
			DistRoadMain, DistSea, RiverMask, Rivers, LakeCells, Pois);
		ExportWorld(Heights, WaterKind, Forest, Sea, Coast, Beach, Edges, Mountains, Lakes, Rivers, Placed, Fields,
			Pois, Roads, Bridges, FarmPct, Eligible.Num(), OutResult);
		return true;
	}

	// ------------------------------------------------------------------ JSON output (same shape as world_roll.py)

	void AppendJsonString(FString& Out, const FString& S)
	{
		Out.AppendChar(TEXT('"'));
		for (int32 I = 0; I < S.Len(); ++I)
		{
			const TCHAR C = S[I];
			switch (C)
			{
			case TEXT('"'): Out += TEXT("\\\""); break;
			case TEXT('\\'): Out += TEXT("\\\\"); break;
			case TEXT('\b'): Out += TEXT("\\b"); break;
			case TEXT('\f'): Out += TEXT("\\f"); break;
			case TEXT('\n'): Out += TEXT("\\n"); break;
			case TEXT('\r'): Out += TEXT("\\r"); break;
			case TEXT('\t'): Out += TEXT("\\t"); break;
			default:
				if (C < 32)
				{
					Out += FString::Printf(TEXT("\\u%04x"), (int32)C);
				}
				else
				{
					Out.AppendChar(C);
				}
				break;
			}
		}
		Out.AppendChar(TEXT('"'));
	}

	void AppendJsonDouble(FString& Out, double V)
	{
		if (V == 0.0) V = 0.0;
		Out += FString::Printf(TEXT("%.17g"), V);
	}

	void AppendJsonBool(FString& Out, bool bV)
	{
		Out += bV ? TEXT("true") : TEXT("false");
	}

	void AppendPoint(FString& Out, const FVector2D& P)
	{
		Out.AppendChar(TEXT('['));
		AppendJsonDouble(Out, P.X);
		Out.AppendChar(TEXT(','));
		AppendJsonDouble(Out, P.Y);
		Out.AppendChar(TEXT(']'));
	}

	void AppendIntArray(FString& Out, const TArray<int32>& A)
	{
		Out.AppendChar(TEXT('['));
		for (int32 I = 0; I < A.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			Out += FString::FromInt(A[I]);
		}
		Out.AppendChar(TEXT(']'));
	}

	void AppendStringArray(FString& Out, const TArray<FString>& A)
	{
		Out.AppendChar(TEXT('['));
		for (int32 I = 0; I < A.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			AppendJsonString(Out, A[I]);
		}
		Out.AppendChar(TEXT(']'));
	}

	void AppendPointArray(FString& Out, const TArray<FVector2D>& A)
	{
		Out.AppendChar(TEXT('['));
		for (int32 I = 0; I < A.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			AppendPoint(Out, A[I]);
		}
		Out.AppendChar(TEXT(']'));
	}

	void AppendMountain(FString& Out, const FMAWorldMountain& M)
	{
		Out += TEXT("{\"present\":");
		AppendJsonBool(Out, M.bPresent);
		Out += TEXT(",\"side\":");
		if (M.bHasSide) AppendJsonString(Out, M.Side);
		else Out += TEXT("null");
		Out += TEXT(",\"extent\":");
		AppendJsonDouble(Out, M.Extent);
		Out += TEXT(",\"height_m\":");
		AppendJsonDouble(Out, M.HeightM);
		Out.AppendChar(TEXT('}'));
	}

	void AppendSummary(FString& Out, const FMAWorldSummary& S)
	{
		Out += TEXT("{\"settlement_total\":");
		Out += FString::FromInt(S.SettlementTotal);
		Out += TEXT(",\"settlements_by_type\":{");
		for (int32 I = 0; I < S.SettlementsByType.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			AppendJsonString(Out, S.SettlementsByType[I].Key);
			Out.AppendChar(TEXT(':'));
			Out += FString::FromInt(S.SettlementsByType[I].Value);
		}
		Out += TEXT("},\"districts_pct_of_settled\":{");
		for (int32 I = 0; I < S.DistrictsPctOfSettled.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			AppendJsonString(Out, S.DistrictsPctOfSettled[I].Key);
			Out.AppendChar(TEXT(':'));
			AppendJsonDouble(Out, S.DistrictsPctOfSettled[I].Value);
		}
		Out += TEXT("},\"districts_pct_of_map\":{");
		for (int32 I = 0; I < S.DistrictsPctOfMap.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			AppendJsonString(Out, S.DistrictsPctOfMap[I].Key);
			Out.AppendChar(TEXT(':'));
			AppendJsonDouble(Out, S.DistrictsPctOfMap[I].Value);
		}
		Out += TEXT("},\"poi_counts\":{");
		for (int32 I = 0; I < S.PoiCounts.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			AppendJsonString(Out, S.PoiCounts[I].Key);
			Out.AppendChar(TEXT(':'));
			Out += FString::FromInt(S.PoiCounts[I].Value);
		}
		Out += TEXT("},\"farm_stead_count\":");
		Out += FString::FromInt(S.FarmSteadCount);
		Out += TEXT(",\"farm_field_count\":");
		Out += FString::FromInt(S.FarmFieldCount);
		Out += TEXT(",\"farms_of_map_pct\":");
		AppendJsonDouble(Out, S.FarmsOfMapPct);
		Out += TEXT(",\"farm_eligible_pct_of_map\":");
		AppendJsonDouble(Out, S.FarmEligiblePctOfMap);
		Out += TEXT(",\"farm_eligible_pct_of_land\":");
		AppendJsonDouble(Out, S.FarmEligiblePctOfLand);
		Out += TEXT(",\"land_use_pct\":{\"water\":");
		AppendJsonDouble(Out, S.LandUse.Water);
		Out += TEXT(",\"sea\":");
		AppendJsonDouble(Out, S.LandUse.Sea);
		Out += TEXT(",\"lakes\":");
		AppendJsonDouble(Out, S.LandUse.Lakes);
		Out += TEXT(",\"rivers\":");
		AppendJsonDouble(Out, S.LandUse.Rivers);
		Out += TEXT(",\"forest\":");
		AppendJsonDouble(Out, S.LandUse.Forest);
		Out += TEXT(",\"farms\":");
		AppendJsonDouble(Out, S.LandUse.Farms);
		Out += TEXT(",\"farms_of_flat_open\":");
		AppendJsonDouble(Out, S.LandUse.FarmsOfFlatOpen);
		Out += TEXT(",\"settlements\":");
		AppendJsonDouble(Out, S.LandUse.Settlements);
		Out += TEXT("},\"rivers\":");
		Out += FString::FromInt(S.Rivers);
		Out += TEXT(",\"lakes\":");
		Out += FString::FromInt(S.Lakes);
		Out += TEXT(",\"coast_edges\":");
		AppendStringArray(Out, S.CoastEdges);
		Out += TEXT(",\"coast_depth_range_m\":");
		Out += FString::FromInt(S.CoastDepthRangeM);
		Out += TEXT(",\"coast_depth_std_m\":");
		Out += FString::FromInt(S.CoastDepthStdM);
		Out += TEXT(",\"coast_deepest_bay_m\":");
		Out += FString::FromInt(S.CoastDeepestBayM);
		Out += TEXT(",\"largest_wood_pct_of_map\":");
		AppendJsonDouble(Out, S.LargestWoodPctOfMap);
		Out += TEXT(",\"largest_forest_rect_km2\":");
		AppendJsonDouble(Out, S.LargestForestRectKm2);
		Out += TEXT(",\"largest_farm_rect_km2\":");
		AppendJsonDouble(Out, S.LargestFarmRectKm2);
		Out += TEXT(",\"mountains\":");
		AppendMountain(Out, S.Mountains);
		Out += TEXT(",\"largest_settlement\":");
		if (S.bHasLargestSettlement)
		{
			Out += TEXT("{\"name\":");
			AppendJsonString(Out, S.LargestSettlementName);
			Out += TEXT(",\"type\":");
			AppendJsonString(Out, S.LargestSettlementType);
			Out.AppendChar(TEXT('}'));
		}
		else
		{
			Out += TEXT("null");
		}
		Out += TEXT(",\"max_height_m\":");
		Out += FString::FromInt(S.MaxHeightM);
		Out.AppendChar(TEXT('}'));
	}

	void SerializeWorld(FString& Out, const FMAWorldRollResult& R)
	{
		Out.Reset();
		Out.Reserve(1 << 19);
		Out += TEXT("{\"seed\":");
		Out += FString::FromInt(R.Seed);
		Out += TEXT(",\"region_name\":");
		AppendJsonString(Out, R.RegionName);
		Out += TEXT(",\"map\":{\"width_km\":");
		AppendJsonDouble(Out, R.WidthKm);
		Out += TEXT(",\"height_km\":");
		AppendJsonDouble(Out, R.HeightKm);
		Out += TEXT(",\"cell_m\":");
		Out += FString::FromInt(R.CellM);
		Out += TEXT(",\"cols\":");
		Out += FString::FromInt(R.Cols);
		Out += TEXT(",\"rows\":");
		Out += FString::FromInt(R.Rows);
		Out += TEXT(",\"axes\":");
		AppendJsonString(Out, TEXT("x east metres from west edge, y south metres from north edge; north up"));
		Out += TEXT("},\"grid\":{\"water\":");
		AppendStringArray(Out, R.WaterRows);
		Out += TEXT(",\"height_m\":[");
		for (int32 Rr = 0; Rr < R.HeightRows.Num(); ++Rr)
		{
			if (Rr > 0) Out.AppendChar(TEXT(','));
			AppendIntArray(Out, R.HeightRows[Rr]);
		}
		Out += TEXT("],\"forest\":");
		AppendStringArray(Out, R.ForestRows);
		Out += TEXT("},\"coast\":{\"edges\":");
		AppendStringArray(Out, R.CoastEdges);
		Out += TEXT(",\"sea_cells\":");
		AppendIntArray(Out, R.SeaCells);
		Out += TEXT(",\"coast_cells\":");
		AppendIntArray(Out, R.CoastCells);
		Out += TEXT(",\"beach_cells\":");
		AppendIntArray(Out, R.BeachCells);
		Out += TEXT("},\"terrain\":{\"mountains\":");
		AppendMountain(Out, R.Mountains);
		Out += TEXT(",\"max_height_m\":");
		Out += FString::FromInt(R.MaxHeightM);
		Out += TEXT("},\"lakes\":[");
		for (int32 I = 0; I < R.Lakes.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			const FMAWorldLakeOut& L = R.Lakes[I];
			Out += TEXT("{\"id\":");
			AppendJsonString(Out, L.Id);
			Out += TEXT(",\"centre\":");
			AppendPoint(Out, L.Centre);
			Out += TEXT(",\"centre_cell\":");
			Out += FString::FromInt(L.CentreCell);
			Out += TEXT(",\"cells\":");
			AppendIntArray(Out, L.Cells);
			Out += TEXT(",\"bbox_cells\":");
			AppendIntArray(Out, L.BboxCells);
			Out += TEXT(",\"area_km2\":");
			AppendJsonDouble(Out, L.AreaKm2);
			Out.AppendChar(TEXT('}'));
		}
		Out += TEXT("],\"rivers\":[");
		for (int32 I = 0; I < R.Rivers.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			const FMAWorldRiverOut& V = R.Rivers[I];
			Out += TEXT("{\"id\":");
			AppendJsonString(Out, V.Id);
			Out += TEXT(",\"polyline\":");
			AppendPointArray(Out, V.Polyline);
			Out += TEXT(",\"cells\":");
			AppendIntArray(Out, V.Cells);
			Out += TEXT(",\"source_cell\":");
			Out += FString::FromInt(V.SourceCell);
			Out += TEXT(",\"width_m\":");
			AppendJsonDouble(Out, V.WidthM);
			Out += TEXT(",\"width_downstream_m\":");
			AppendJsonDouble(Out, V.WidthDownstreamM);
			Out += TEXT(",\"mouth\":");
			AppendJsonString(Out, V.Mouth);
			Out += TEXT(",\"length_km\":");
			AppendJsonDouble(Out, V.LengthKm);
			Out.AppendChar(TEXT('}'));
		}
		Out += TEXT("],\"settlements\":[");
		for (int32 I = 0; I < R.Settlements.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			const FMAWorldSettlementOut& S = R.Settlements[I];
			Out += TEXT("{\"id\":");
			AppendJsonString(Out, S.Id);
			Out += TEXT(",\"name\":");
			AppendJsonString(Out, S.Name);
			Out += TEXT(",\"type\":");
			AppendJsonString(Out, S.Type);
			Out += TEXT(",\"centre\":");
			AppendPoint(Out, S.Centre);
			Out += TEXT(",\"centre_cell\":");
			Out += FString::FromInt(S.CentreCell);
			Out += TEXT(",\"cells\":");
			AppendIntArray(Out, S.Cells);
			Out += TEXT(",\"area_km2\":");
			AppendJsonDouble(Out, S.AreaKm2);
			Out += TEXT(",\"target_area_km2\":");
			AppendJsonDouble(Out, S.TargetAreaKm2);
			Out += TEXT(",\"radius_m\":");
			AppendJsonDouble(Out, S.RadiusM);
			Out += TEXT(",\"is_largest\":");
			AppendJsonBool(Out, S.bIsLargest);
			Out += TEXT(",\"districts\":[");
			for (int32 J = 0; J < S.Districts.Num(); ++J)
			{
				if (J > 0) Out.AppendChar(TEXT(','));
				const FMAWorldDistrictOut& D = S.Districts[J];
				Out += TEXT("{\"type\":");
				AppendJsonString(Out, D.Type);
				Out += TEXT(",\"cells\":");
				AppendIntArray(Out, D.Cells);
				Out += TEXT(",\"seed_cell\":");
				if (D.bHasSeedCell) Out += FString::FromInt(D.SeedCell);
				else Out += TEXT("null");
				Out += TEXT(",\"centre\":");
				AppendPoint(Out, D.Centre);
				Out += TEXT(",\"area_km2\":");
				AppendJsonDouble(Out, D.AreaKm2);
				Out += TEXT(",\"share_pct\":");
				AppendJsonDouble(Out, D.SharePct);
				Out += TEXT(",\"target_share_pct\":");
				AppendJsonDouble(Out, D.TargetSharePct);
				Out.AppendChar(TEXT('}'));
			}
			Out += TEXT("]}");
		}
		Out += TEXT("],\"farms\":[");
		for (int32 I = 0; I < R.Farms.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			const FMAWorldFarmOut& F = R.Farms[I];
			Out += TEXT("{\"id\":");
			AppendJsonString(Out, F.Id);
			Out += TEXT(",\"kind\":");
			AppendJsonString(Out, F.Kind);
			Out += TEXT(",\"rect_cells\":");
			AppendIntArray(Out, F.RectCells);
			Out += TEXT(",\"cells\":");
			AppendIntArray(Out, F.Cells);
			Out += TEXT(",\"polygon\":");
			AppendPointArray(Out, F.Polygon);
			Out += TEXT(",\"row_angle_deg\":");
			AppendJsonDouble(Out, F.RowAngleDeg);
			Out += TEXT(",\"area_km2\":");
			AppendJsonDouble(Out, F.AreaKm2);
			Out += TEXT(",\"farmstead\":");
			if (F.bHasFarmstead)
			{
				Out += TEXT("{\"at\":");
				AppendPoint(Out, F.FarmsteadAt);
				Out += TEXT(",\"cell\":");
				Out += FString::FromInt(F.FarmsteadCell);
				Out.AppendChar(TEXT('}'));
			}
			else
			{
				Out += TEXT("null");
			}
			Out.AppendChar(TEXT('}'));
		}
		Out += TEXT("],\"pois\":[");
		for (int32 I = 0; I < R.Pois.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			const FMAWorldPoiOut& P = R.Pois[I];
			Out += TEXT("{\"id\":");
			AppendJsonString(Out, P.Id);
			Out += TEXT(",\"type\":");
			AppendJsonString(Out, P.Type);
			Out += TEXT(",\"label\":");
			AppendJsonString(Out, P.Label);
			Out += TEXT(",\"name\":");
			AppendJsonString(Out, P.Name);
			Out += TEXT(",\"at\":");
			AppendPoint(Out, P.At);
			Out += TEXT(",\"cell\":");
			Out += FString::FromInt(P.Cell);
			Out += TEXT(",\"settlement\":");
			if (P.bHasSettlement) AppendJsonString(Out, P.Settlement);
			else Out += TEXT("null");
			Out += TEXT(",\"settlement_id\":");
			if (P.bHasSettlementId) AppendJsonString(Out, P.SettlementId);
			else Out += TEXT("null");
			if (P.bHasCrossesCell)
			{
				Out += TEXT(",\"crosses_cell\":");
				Out += FString::FromInt(P.CrossesCell);
			}
			if (P.bHasCrossesCells)
			{
				Out += TEXT(",\"crosses_cells\":");
				AppendIntArray(Out, P.CrossesCells);
			}
			if (P.bHasRoadId)
			{
				Out += TEXT(",\"road_id\":");
				AppendJsonString(Out, P.RoadId);
				Out += TEXT(",\"road_class\":");
				if (P.bHasRoadClass) AppendJsonString(Out, P.RoadClass);
				else Out += TEXT("null");
			}
			if (P.bHasOnRiverCell)
			{
				Out += TEXT(",\"on_river_cell\":");
				Out += FString::FromInt(P.OnRiverCell);
			}
			Out.AppendChar(TEXT('}'));
		}
		Out += TEXT("],\"roads\":[");
		for (int32 I = 0; I < R.Roads.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			const FMAWorldRoadOut& D = R.Roads[I];
			Out += TEXT("{\"id\":");
			AppendJsonString(Out, D.Id);
			Out += TEXT(",\"class\":");
			AppendJsonString(Out, D.Class);
			Out += TEXT(",\"label\":");
			AppendJsonString(Out, D.Label);
			Out += TEXT(",\"polyline\":");
			AppendPointArray(Out, D.Polyline);
			Out += TEXT(",\"cells\":");
			AppendIntArray(Out, D.Cells);
			Out += TEXT(",\"width_m\":");
			AppendJsonDouble(Out, D.WidthM);
			Out += TEXT(",\"bridges\":");
			AppendPointArray(Out, D.Bridges);
			Out.AppendChar(TEXT('}'));
		}
		Out += TEXT("],\"bridges\":[");
		for (int32 I = 0; I < R.Bridges.Num(); ++I)
		{
			if (I > 0) Out.AppendChar(TEXT(','));
			const FMAWorldBridgeOut& B = R.Bridges[I];
			Out += TEXT("{\"poi_id\":");
			AppendJsonString(Out, B.PoiId);
			Out += TEXT(",\"at\":");
			AppendPoint(Out, B.At);
			Out += TEXT(",\"cell\":");
			Out += FString::FromInt(B.Cell);
			Out += TEXT(",\"crosses_cells\":");
			AppendIntArray(Out, B.CrossesCells);
			Out += TEXT(",\"road_id\":");
			if (B.bHasRoadId) AppendJsonString(Out, B.RoadId);
			else Out += TEXT("null");
			Out.AppendChar(TEXT('}'));
		}
		Out += TEXT("],\"summary\":");
		AppendSummary(Out, R.Summary);
		Out += TEXT(",\"clamped_rules\":");
		AppendStringArray(Out, R.ClampedRules);
		Out.AppendChar(TEXT('}'));
	}

	//__NEXT__
}

namespace MAWorldRoll
{
	bool RollWorld(int32 Seed, const FString& RulesPath, FMAWorldRollResult& OutResult, FString& OutError)
	{
		FString Text;
		if (!FFileHelper::LoadFileToString(Text, *RulesPath))
		{
			OutError = FString::Printf(TEXT("cannot read rules %s"), *RulesPath);
			return false;
		}
		FOrderedJsonValue Root;
		FOrderedJsonParser Parser(Text);
		if (!Parser.Parse(Root, OutError))
		{
			return false;
		}
		if (Root.Type != FOrderedJsonValue::EType::Object)
		{
			OutError = TEXT("rules root is not an object");
			return false;
		}
		FWorldRoller Roller(Seed, Root);
		return Roller.Roll(OutResult, OutError);
	}

	FString ResultToJson(const FMAWorldRollResult& Result)
	{
		FString Out;
		SerializeWorld(Out, Result);
		return Out;
	}

	bool WriteResultJson(const FMAWorldRollResult& Result, const FString& Path)
	{
		return FFileHelper::SaveStringToFile(ResultToJson(Result), *Path, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	}
}
