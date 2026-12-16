#include "MAPyRandomCheckCommandlet.h"

#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "City/Generate/MAPyRandom.h"

namespace
{
	bool ParseInt64Decimal(const FString& Text, int64& Out)
	{
		if (Text.IsEmpty())
		{
			return false;
		}
		int32 Index = 0;
		bool bNegative = false;
		if (Text[0] == TEXT('-'))
		{
			bNegative = true;
			Index = 1;
		}
		if (Index >= Text.Len())
		{
			return false;
		}
		uint64 Value = 0;
		for (; Index < Text.Len(); ++Index)
		{
			const TCHAR C = Text[Index];
			if (C < TEXT('0') || C > TEXT('9'))
			{
				return false;
			}
			Value = Value * 10 + (uint64)(C - TEXT('0'));
		}
		if (bNegative)
		{
			if (Value > (uint64)INT64_MAX + 1ULL)
			{
				return false;
			}
			Out = Value == (uint64)INT64_MAX + 1ULL ? INT64_MIN : -(int64)Value;
		}
		else
		{
			if (Value > (uint64)INT64_MAX)
			{
				return false;
			}
			Out = (int64)Value;
		}
		return true;
	}

	bool ParseUint64Decimal(const FString& Text, uint64& Out)
	{
		if (Text.IsEmpty())
		{
			return false;
		}
		uint64 Value = 0;
		for (int32 Index = 0; Index < Text.Len(); ++Index)
		{
			const TCHAR C = Text[Index];
			if (C < TEXT('0') || C > TEXT('9'))
			{
				return false;
			}
			Value = Value * 10 + (uint64)(C - TEXT('0'));
		}
		Out = Value;
		return true;
	}

	int32 ReadInt(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field)
	{
		double Value = 0.0;
		if (Obj.IsValid())
		{
			Obj->TryGetNumberField(Field, Value);
		}
		return (int32)Value;
	}

	double ReadDouble(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field)
	{
		double Value = 0.0;
		if (Obj.IsValid())
		{
			Obj->TryGetNumberField(Field, Value);
		}
		return Value;
	}

	FString ReadString(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field)
	{
		FString Value;
		if (Obj.IsValid())
		{
			Obj->TryGetStringField(Field, Value);
		}
		return Value;
	}

	bool ReadIntArray(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, TArray<int32>& Out)
	{
		Out.Reset();
		const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
		if (!Obj.IsValid() || !Obj->TryGetArrayField(Field, Arr) || !Arr)
		{
			return false;
		}
		for (const TSharedPtr<FJsonValue>& Value : *Arr)
		{
			Out.Add((int32)Value->AsNumber());
		}
		return true;
	}

	bool ReadDoubleArray(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, TArray<double>& Out)
	{
		Out.Reset();
		const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
		if (!Obj.IsValid() || !Obj->TryGetArrayField(Field, Arr) || !Arr)
		{
			return false;
		}
		for (const TSharedPtr<FJsonValue>& Value : *Arr)
		{
			Out.Add(Value->AsNumber());
		}
		return true;
	}

	FString IntArrayToString(const TArray<int32>& Values)
	{
		FString Out = TEXT("[");
		for (int32 I = 0; I < Values.Num(); ++I)
		{
			if (I > 0)
			{
				Out += TEXT(",");
			}
			Out += FString::FromInt(Values[I]);
		}
		Out += TEXT("]");
		return Out;
	}

	FString Uint64ToText(uint64 Value)
	{
		FString Out;
		do
		{
			Out.InsertAt(0, (TCHAR)(TEXT('0') + (int32)(Value % 10)));
			Value /= 10;
		} while (Value != 0);
		return Out;
	}

	FString Int64ToText(int64 Value)
	{
		if (Value < 0)
		{
			return TEXT("-") + Uint64ToText((uint64)(-(Value + 1)) + 1ULL);
		}
		return Uint64ToText((uint64)Value);
	}

	bool SameInts(const TArray<int32>& Actual, const TArray<int32>& Expected)
	{
		if (Actual.Num() != Expected.Num())
		{
			return false;
		}
		for (int32 I = 0; I < Actual.Num(); ++I)
		{
			if (Actual[I] != Expected[I])
			{
				return false;
			}
		}
		return true;
	}
}

UMAPyRandomCheckCommandlet::UMAPyRandomCheckCommandlet(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	LogToConsole = true;
	UseCommandletResultAsExitCode = true;
}

int32 UMAPyRandomCheckCommandlet::Main(const FString& Params)
{
	FString InPath;
	if (!FParse::Value(*Params, TEXT("in="), InPath))
	{
		InPath = FPaths::Combine(FPaths::ProjectDir(), TEXT("../library/gated/runtime_city/pyrandom_vectors.json"));
		FPaths::CollapseRelativeDirectories(InPath);
		InPath = FPaths::ConvertRelativePathToFull(InPath);
	}
	InPath = InPath.TrimQuotes();
	FString JsonText;
	if (!FFileHelper::LoadFileToString(JsonText, *InPath))
	{
		UE_LOG(LogTemp, Error, TEXT("PYRANDOM FAIL cannot read %s"), *InPath);
		return 1;
	}
	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonText);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		UE_LOG(LogTemp, Error, TEXT("PYRANDOM FAIL bad json %s"), *InPath);
		return 1;
	}
	const TArray<TSharedPtr<FJsonValue>>* Cases = nullptr;
	if (!Root->TryGetArrayField(TEXT("cases"), Cases) || !Cases)
	{
		UE_LOG(LogTemp, Error, TEXT("PYRANDOM FAIL no cases in %s"), *InPath);
		return 1;
	}

	int32 Passed = 0;
	int32 Total = 0;
	for (const TSharedPtr<FJsonValue>& CaseValue : *Cases)
	{
		const TSharedPtr<FJsonObject> CaseObj = CaseValue->AsObject();
		if (!CaseObj.IsValid())
		{
			UE_LOG(LogTemp, Error, TEXT("PYRANDOM FAIL case is not an object"));
			return 1;
		}
		const FString SeedKind = ReadString(CaseObj, TEXT("seed_kind"));
		const FString SeedText = ReadString(CaseObj, TEXT("seed"));
		FMAPyRandom Rng;
		if (SeedKind == TEXT("int"))
		{
			int64 SeedValue = 0;
			if (!ParseInt64Decimal(SeedText, SeedValue))
			{
				UE_LOG(LogTemp, Error, TEXT("PYRANDOM FAIL bad int seed %s"), *SeedText);
				return 1;
			}
			Rng.SeedInt(SeedValue);
		}
		else if (SeedKind == TEXT("str"))
		{
			Rng.SeedString(SeedText);
		}
		else
		{
			UE_LOG(LogTemp, Error, TEXT("PYRANDOM FAIL bad seed_kind %s"), *SeedKind);
			return 1;
		}

		const TArray<TSharedPtr<FJsonValue>>* Draws = nullptr;
		if (!CaseObj->TryGetArrayField(TEXT("draws"), Draws) || !Draws)
		{
			UE_LOG(LogTemp, Error, TEXT("PYRANDOM FAIL no draws for seed %s"), *SeedText);
			return 1;
		}
		int32 DrawIndex = 0;
		for (const TSharedPtr<FJsonValue>& DrawValue : *Draws)
		{
			const TSharedPtr<FJsonObject> Draw = DrawValue->AsObject();
			const FString Op = ReadString(Draw, TEXT("op"));
			bool bMatch = false;
			FString ExpectedText;
			FString ActualText;

			if (Op == TEXT("random"))
			{
				const double Expected = ReadDouble(Draw, TEXT("result"));
				const double Actual = Rng.Random();
				bMatch = FMath::Abs(Actual - Expected) <= 1e-6;
				ExpectedText = FString::Printf(TEXT("%.17g"), Expected);
				ActualText = FString::Printf(TEXT("%.17g"), Actual);
			}
			else if (Op == TEXT("getrandbits"))
			{
				ExpectedText = ReadString(Draw, TEXT("result"));
				uint64 Expected = 0;
				ParseUint64Decimal(ExpectedText, Expected);
				const uint64 Actual = Rng.GetRandBits(ReadInt(Draw, TEXT("k")));
				bMatch = Actual == Expected;
				ActualText = Uint64ToText(Actual);
			}
			else if (Op == TEXT("randrange1"))
			{
				ExpectedText = ReadString(Draw, TEXT("result"));
				int64 Expected = 0;
				ParseInt64Decimal(ExpectedText, Expected);
				const int64 Actual = Rng.RandRange((int64)ReadInt(Draw, TEXT("stop")));
				bMatch = Actual == Expected;
				ActualText = Int64ToText(Actual);
			}
			else if (Op == TEXT("randrange"))
			{
				ExpectedText = ReadString(Draw, TEXT("result"));
				int64 Expected = 0;
				ParseInt64Decimal(ExpectedText, Expected);
				const int64 Actual = Rng.RandRange(
					(int64)ReadInt(Draw, TEXT("start")),
					(int64)ReadInt(Draw, TEXT("stop")),
					(int64)ReadInt(Draw, TEXT("step")));
				bMatch = Actual == Expected;
				ActualText = Int64ToText(Actual);
			}
			else if (Op == TEXT("randint"))
			{
				ExpectedText = ReadString(Draw, TEXT("result"));
				int64 Expected = 0;
				ParseInt64Decimal(ExpectedText, Expected);
				const int64 Actual = Rng.RandInt(
					(int64)ReadInt(Draw, TEXT("a")),
					(int64)ReadInt(Draw, TEXT("b")));
				bMatch = Actual == Expected;
				ActualText = Int64ToText(Actual);
			}
			else if (Op == TEXT("choice"))
			{
				ExpectedText = ReadString(Draw, TEXT("result"));
				int64 Expected = 0;
				ParseInt64Decimal(ExpectedText, Expected);
				const int64 Actual = Rng.ChoiceIndex(ReadInt(Draw, TEXT("n")));
				bMatch = Actual == Expected;
				ActualText = Int64ToText(Actual);
			}
			else if (Op == TEXT("shuffle"))
			{
				TArray<int32> Items;
				TArray<int32> Expected;
				ReadIntArray(Draw, TEXT("items"), Items);
				ReadIntArray(Draw, TEXT("result"), Expected);
				Rng.Shuffle(Items);
				bMatch = SameInts(Items, Expected);
				ExpectedText = IntArrayToString(Expected);
				ActualText = IntArrayToString(Items);
			}
			else if (Op == TEXT("uniform"))
			{
				const double A = ReadDouble(Draw, TEXT("a"));
				const double B = ReadDouble(Draw, TEXT("b"));
				const double Expected = ReadDouble(Draw, TEXT("result"));
				const double Actual = Rng.Uniform(A, B);
				bMatch = FMath::Abs(Actual - Expected) <= 1e-6;
				ExpectedText = FString::Printf(TEXT("%.17g"), Expected);
				ActualText = FString::Printf(TEXT("%.17g"), Actual);
			}
			else if (Op == TEXT("gauss"))
			{
				const double Mu = ReadDouble(Draw, TEXT("mu"));
				const double Sigma = ReadDouble(Draw, TEXT("sigma"));
				const double Expected = ReadDouble(Draw, TEXT("result"));
				const double Actual = Rng.Gauss(Mu, Sigma);
				bMatch = FMath::Abs(Actual - Expected) <= 1e-6;
				ExpectedText = FString::Printf(TEXT("%.17g"), Expected);
				ActualText = FString::Printf(TEXT("%.17g"), Actual);
			}
			else if (Op == TEXT("choices"))
			{
				const FString Mode = ReadString(Draw, TEXT("mode"));
				const int32 N = ReadInt(Draw, TEXT("n"));
				const int32 K = ReadInt(Draw, TEXT("k"));
				TArray<int32> Expected;
				ReadIntArray(Draw, TEXT("result"), Expected);
				TArray<int32> Actual;
				if (Mode == TEXT("weights"))
				{
					TArray<double> Weights;
					ReadDoubleArray(Draw, TEXT("weights"), Weights);
					Actual = Rng.ChoicesWeighted(N, Weights, K);
				}
				else if (Mode == TEXT("cum"))
				{
					TArray<double> Cum;
					ReadDoubleArray(Draw, TEXT("cum_weights"), Cum);
					Actual = Rng.ChoicesCumulative(N, Cum, K);
				}
				else
				{
					Actual = Rng.ChoicesEqual(N, K);
				}
				bMatch = SameInts(Actual, Expected);
				ExpectedText = IntArrayToString(Expected);
				ActualText = IntArrayToString(Actual);
			}
			else if (Op == TEXT("sample"))
			{
				const int32 N = ReadInt(Draw, TEXT("n"));
				const int32 K = ReadInt(Draw, TEXT("k"));
				TArray<int32> Expected;
				ReadIntArray(Draw, TEXT("result"), Expected);
				const TArray<int32> Actual = Rng.SampleRange(N, K);
				bMatch = SameInts(Actual, Expected);
				ExpectedText = IntArrayToString(Expected);
				ActualText = IntArrayToString(Actual);
			}
			else
			{
				UE_LOG(LogTemp, Error, TEXT("PYRANDOM FAIL unknown op %s"), *Op);
				return 1;
			}

			if (!bMatch)
			{
				UE_LOG(LogTemp, Error, TEXT("PYRANDOM MISMATCH seed=%s (%s) draw=%d op=%s expected=%s actual=%s"),
					*SeedText, *SeedKind, DrawIndex, *Op, *ExpectedText, *ActualText);
				return 1;
			}
			++Passed;
			++Total;
			++DrawIndex;
		}
	}
	UE_LOG(LogTemp, Display, TEXT("PYRANDOM OK %d of %d"), Passed, Total);
	return 0;
}
