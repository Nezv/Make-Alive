#include "Dev/Commandlets/MACityBarricadeDumpCommandlet.h"

#include "HAL/FileManager.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "City/Generate/MABarricadeGen.h"
#include "City/Generate/MACityGen.h"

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

UMACityBarricadeDumpCommandlet::UMACityBarricadeDumpCommandlet(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	LogToConsole = true;
	UseCommandletResultAsExitCode = true;
}

int32 UMACityBarricadeDumpCommandlet::Main(const FString& Params)
{
	const FString Repo = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("../")));
	FString RulesPath;
	if (!FParse::Value(*Params, TEXT("rules="), RulesPath))
	{
		RulesPath = FPaths::Combine(Repo, TEXT("tools/P242_City_WaveFour/world/world_rules.json"));
	}
	else
	{
		RulesPath = ResolvePath(RulesPath);
	}
	FString LibraryPath;
	if (!FParse::Value(*Params, TEXT("library="), LibraryPath))
	{
		LibraryPath = FPaths::Combine(Repo, TEXT("models/library/library.json"));
	}
	else
	{
		LibraryPath = ResolvePath(LibraryPath);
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
			UE_LOG(LogTemp, Error, TEXT("CITYBARRICADE FAIL bad -seeds=%s"), *SeedsSpec);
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
		OutArg = FPaths::Combine(Repo, TEXT("work/gated/runtime_city"));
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
		const double T0 = FPlatformTime::Seconds();
		FMACityLayout Layout;
		FString Error;
		if (!MACityGen::Generate(Seed, RulesPath, LibraryPath, Layout, Error))
		{
			UE_LOG(LogTemp, Error, TEXT("CITYBARRICADE FAIL seed=%d city: %s"), Seed, *Error);
			return 1;
		}
		const double CityMs = (FPlatformTime::Seconds() - T0) * 1000.0;
		FMABarricadesData Data;
		if (!MABarricadeGen::Build(Layout, LibraryPath, Data, Error))
		{
			UE_LOG(LogTemp, Error, TEXT("CITYBARRICADE FAIL seed=%d barricades: %s"), Seed, *Error);
			return 1;
		}
		const double BarMs = (FPlatformTime::Seconds() - T0) * 1000.0 - CityMs;
		FString OutPath;
		if (bOutIsDir)
		{
			OutPath = FPaths::Combine(OutArg, FString::Printf(TEXT("barricades_%d.json"), Seed));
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
		if (!MABarricadeGen::WriteJson(Data, OutPath))
		{
			UE_LOG(LogTemp, Error, TEXT("CITYBARRICADE FAIL cannot write %s"), *OutPath);
			return 1;
		}
		UE_LOG(LogTemp, Display, TEXT("CITYBARRICADE seed=%d clusters=%d items=%d city_ms=%.1f bar_ms=%.1f -> %s"),
			Seed, Data.Clusters.Num(), Data.Items.Num(), CityMs, BarMs, *OutPath);
		++OkCount;
	}
	UE_LOG(LogTemp, Display, TEXT("CITYBARRICADE OK %d of %d"), OkCount, Seeds.Num());
	return 0;
}
