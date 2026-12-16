#include "Dev/Commandlets/MACityWorldDumpCommandlet.h"

#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "City/Generate/MAWorldRoll.h"
#include "City/Generate/MACityStreets.h"

namespace
{
	bool ParseSeedsSpec(const FString& Spec, TArray<int32>& OutSeeds)
	{
		OutSeeds.Reset();
		TArray<FString> Parts;
		Spec.ParseIntoArray(Parts, TEXT(","), true);
		for (FString Part : Parts)
		{
			Part.TrimStartAndEndInline();
			if (Part.IsEmpty())
			{
				continue;
			}
			int32 Dash = INDEX_NONE;
			if (Part.FindChar(TEXT('-'), Dash) && Dash > 0)
			{
				const int32 Lo = FCString::Atoi(*Part.Left(Dash));
				const int32 Hi = FCString::Atoi(*Part.Mid(Dash + 1));
				const int32 Step = Hi >= Lo ? 1 : -1;
				for (int32 S = Lo; Hi >= Lo ? S <= Hi : S >= Hi; S += Step)
				{
					if (!OutSeeds.Contains(S))
					{
						OutSeeds.Add(S);
					}
				}
			}
			else
			{
				const int32 S = FCString::Atoi(*Part);
				if (!OutSeeds.Contains(S))
				{
					OutSeeds.Add(S);
				}
			}
		}
		return OutSeeds.Num() > 0;
	}

	FString ResolvePath(const FString& InPath)
	{
		FString Path = InPath.TrimQuotes();
		if (!FPaths::IsRelative(Path))
		{
			FPaths::NormalizeFilename(Path);
			return Path;
		}
		FString Full = FPaths::ConvertRelativePathToFull(Path);
		if (FPaths::FileExists(Full) || FPaths::DirectoryExists(Full))
		{
			return Full;
		}
		// Try relative to the project folder and its parent (repository root).
		FString Alt = FPaths::Combine(FPaths::ProjectDir(), Path);
		FPaths::CollapseRelativeDirectories(Alt);
		if (FPaths::FileExists(Alt) || FPaths::DirectoryExists(Alt))
		{
			return Alt;
		}
		Alt = FPaths::Combine(FPaths::ProjectDir(), TEXT("../"), Path);
		FPaths::CollapseRelativeDirectories(Alt);
		Alt = FPaths::ConvertRelativePathToFull(Alt);
		if (FPaths::FileExists(Alt) || FPaths::DirectoryExists(Alt))
		{
			return Alt;
		}
		return Full;
	}
}

UMACityWorldDumpCommandlet::UMACityWorldDumpCommandlet(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	LogToConsole = true;
	UseCommandletResultAsExitCode = true;
}

int32 UMACityWorldDumpCommandlet::Main(const FString& Params)
{
	FString RulesPath;
	if (!FParse::Value(*Params, TEXT("rules="), RulesPath))
	{
		RulesPath = FPaths::Combine(FPaths::ProjectDir(), TEXT("../tools/P242_City_WaveFour/world/world_rules.json"));
		FPaths::CollapseRelativeDirectories(RulesPath);
		RulesPath = FPaths::ConvertRelativePathToFull(RulesPath);
	}
	else
	{
		RulesPath = ResolvePath(RulesPath);
	}

	FString SeedsSpec;
	FString SeedText;
	TArray<int32> Seeds;
	bool bBatch = false;
	if (FParse::Value(*Params, TEXT("seeds="), SeedsSpec))
	{
		bBatch = true;
		if (!ParseSeedsSpec(SeedsSpec, Seeds))
		{
			UE_LOG(LogTemp, Error, TEXT("CITYWORLD FAIL bad -seeds=%s"), *SeedsSpec);
			return 1;
		}
	}
	else
	{
		int32 Seed = 1;
		if (FParse::Value(*Params, TEXT("seed="), SeedText))
		{
			Seed = FCString::Atoi(*SeedText.TrimQuotes());
		}
		Seeds.Add(Seed);
	}

	FString OutArg;
	const bool bHasOut = FParse::Value(*Params, TEXT("out="), OutArg);
	OutArg = OutArg.TrimQuotes();
	const bool bOutIsDir = bBatch || !bHasOut;
	if (!bHasOut)
	{
		OutArg = FPaths::Combine(FPaths::ProjectDir(), TEXT("../work/gated/runtime_city"));
		FPaths::CollapseRelativeDirectories(OutArg);
		OutArg = FPaths::ConvertRelativePathToFull(OutArg);
	}
	else
	{
		OutArg = ResolvePath(OutArg);
	}

	if (bOutIsDir)
	{
		IFileManager::Get().MakeDirectory(*OutArg, true);
	}

	int32 OkCount = 0;
	for (int32 Seed : Seeds)
	{
		FMAWorldRollResult Result;
		FString Error;
		if (!MAWorldRoll::RollWorld(Seed, RulesPath, Result, Error))
		{
			UE_LOG(LogTemp, Error, TEXT("CITYWORLD FAIL seed=%d %s"), Seed, *Error);
			return 1;
		}
		FString OutPath;
		if (bOutIsDir)
		{
			OutPath = FPaths::Combine(OutArg, FString::Printf(TEXT("world_%d.json"), Seed));
		}
		else
		{
			OutPath = OutArg;
			const FString Dir = FPaths::GetPath(OutPath);
			if (!Dir.IsEmpty())
			{
				IFileManager::Get().MakeDirectory(*Dir, true);
			}
		}
		if (FParse::Param(*Params, TEXT("streets")))
		{
			const double T0 = FPlatformTime::Seconds();
			const MACityStreets::FTown Town = MACityStreets::Grow(Result);
			const FString StreetsPath = FPaths::Combine(FPaths::GetPath(OutPath), FString::Printf(TEXT("streets_%d.json"), Seed));
			FFileHelper::SaveStringToFile(MACityStreets::ToJson(Town), *StreetsPath);
			UE_LOG(LogTemp, Display, TEXT("CITYWORLD streets seed=%d streets=%d slots=%d %.0f ms -> %s"), Seed,
				Town.Streets.Num(), Town.Slots.Num(), (FPlatformTime::Seconds() - T0) * 1000.0, *StreetsPath);
		}
		if (!MAWorldRoll::WriteResultJson(Result, OutPath))
		{
			UE_LOG(LogTemp, Error, TEXT("CITYWORLD FAIL cannot write %s"), *OutPath);
			return 1;
		}
		UE_LOG(LogTemp, Display, TEXT("CITYWORLD seed=%d region=%s cols=%d rows=%d settlements=%d rivers=%d lakes=%d farms=%d pois=%d -> %s"),
			Seed, *Result.RegionName, Result.Cols, Result.Rows, Result.Settlements.Num(), Result.Rivers.Num(),
			Result.Lakes.Num(), Result.Farms.Num(), Result.Pois.Num(), *OutPath);
		++OkCount;
	}
	UE_LOG(LogTemp, Display, TEXT("CITYWORLD OK %d of %d"), OkCount, Seeds.Num());
	return 0;
}
