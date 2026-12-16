#include "City/Runtime/MACitySubsystem.h"

#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "City/Generate/MACityLayout.h"

DEFINE_LOG_CATEGORY_STATIC(LogMACity, Log, All);

namespace
{
	FVector2D ReadPointM(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field)
	{
		if (!Obj.IsValid())
		{
			return FVector2D::ZeroVector;
		}
		const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
		if (!Obj->TryGetArrayField(Field, Arr) || !Arr || Arr->Num() < 2)
		{
			return FVector2D::ZeroVector;
		}
		return FVector2D((*Arr)[0]->AsNumber(), (*Arr)[1]->AsNumber());
	}

	void ReadString(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FString& Out)
	{
		if (Obj.IsValid())
		{
			Obj->TryGetStringField(Field, Out);
		}
	}

	void ReadNumber(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, double& Out)
	{
		if (Obj.IsValid())
		{
			Obj->TryGetNumberField(Field, Out);
		}
	}
}

bool UMACitySubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	if (!Super::ShouldCreateSubsystem(Outer))
	{
		return false;
	}
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE
		|| World->WorldType == EWorldType::Editor);
}

void UMACitySubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Reload();
}

void UMACitySubsystem::Deinitialize()
{
	Settlements.Reset();
	Pois.Reset();
	bLoaded = false;
	bRuntimeCity = false;
	Super::Deinitialize();
}

FString UMACitySubsystem::FindCityJsonPath() const
{
	FString Explicit;
	if (FParse::Value(FCommandLine::Get(), TEXT("MACityJson="), Explicit) && !Explicit.IsEmpty())
	{
		return FPaths::ConvertRelativePathToFull(Explicit);
	}
	const FString Env = FPlatformMisc::GetEnvironmentVariable(TEXT("MA_STREET"));
	if (!Env.IsEmpty())
	{
		const FString Candidate = FPaths::ConvertRelativePathToFull(Env / TEXT("city.json"));
		if (FPaths::FileExists(Candidate))
		{
			return Candidate;
		}
	}
	const TArray<FString> Candidates = {
		FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../models/city/city.json")),
		FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("models/city/city.json")),
		FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("../../models/city/city.json")),
		FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("../models/city/city.json")),
	};
	for (const FString& Candidate : Candidates)
	{
		if (FPaths::FileExists(Candidate))
		{
			return Candidate;
		}
	}
	return FString();
}

bool UMACitySubsystem::LoadCityJson()
{
	bLoaded = false;
	bGenerated = false;
	CitySeed = 0;
	CityName.Reset();
	SourceRegion.Reset();
	TargetSettlementId.Reset();
	LoadedPath.Reset();
	bRuntimeCity = false;
	SpawnLocation = FVector::ZeroVector;
	Settlements.Reset();
	Pois.Reset();

	const FString Path = FindCityJsonPath();
	if (Path.IsEmpty())
	{
		UE_LOG(LogMACity, Log, TEXT("CITY no city.json metadata found; generated-city queries are empty"));
		return false;
	}
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *Path))
	{
		UE_LOG(LogMACity, Warning, TEXT("CITY could not read %s"), *Path);
		return false;
	}
	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		UE_LOG(LogMACity, Warning, TEXT("CITY could not parse %s"), *Path);
		return false;
	}
	double SeedNum = 0.0;
	ReadNumber(Root, TEXT("seed"), SeedNum);
	CitySeed = FMath::RoundToInt(SeedNum);
	ReadString(Root, TEXT("name"), CityName);
	ReadString(Root, TEXT("source_region"), SourceRegion);
	ReadString(Root, TEXT("target_settlement"), TargetSettlementId);
	LoadedPath = Path;

	FString Generator;
	ReadString(Root, TEXT("generated_by"), Generator);
	bGenerated = !Generator.IsEmpty();

	if (Root->HasField(TEXT("spawn")))
	{
		const TSharedPtr<FJsonObject>* SpawnObj = nullptr;
		if (Root->TryGetObjectField(TEXT("spawn"), SpawnObj) && SpawnObj && SpawnObj->IsValid())
		{
			const TArray<TSharedPtr<FJsonValue>>* At = nullptr;
			if ((*SpawnObj)->TryGetArrayField(TEXT("at"), At) && At && At->Num() >= 3)
			{
				const double X = (*At)[0]->AsNumber() * 100.0;
				const double Y = (*At)[2]->AsNumber() * 100.0;
				const double Z = (*At)[1]->AsNumber() * 100.0;
				SpawnLocation = FVector(X, Y, Z + 100.0);
			}
		}
	}

	const TSharedPtr<FJsonObject>* GenObj = nullptr;
	if (Root->TryGetObjectField(TEXT("city_gen"), GenObj) && GenObj && GenObj->IsValid())
	{
		FString Tmp;
		if (TargetSettlementId.IsEmpty())
		{
			ReadString(*GenObj, TEXT("target_settlement"), TargetSettlementId);
		}
		if (SourceRegion.IsEmpty())
		{
			ReadString(*GenObj, TEXT("region_name"), SourceRegion);
		}
		const TArray<TSharedPtr<FJsonValue>>* SettlementsArr = nullptr;
		if ((*GenObj)->TryGetArrayField(TEXT("settlements"), SettlementsArr) && SettlementsArr)
		{
			for (const TSharedPtr<FJsonValue>& Value : *SettlementsArr)
			{
				const TSharedPtr<FJsonObject> SObj = Value.IsValid() ? Value->AsObject() : TSharedPtr<FJsonObject>();
				if (!SObj.IsValid())
				{
					continue;
				}
				FMACitySettlement S;
				ReadString(SObj, TEXT("id"), S.Id);
				ReadString(SObj, TEXT("name"), S.Name);
				ReadString(SObj, TEXT("type"), S.Type);
				S.CentreM = ReadPointM(SObj, TEXT("centre"));
				double Num = 0.0;
				ReadNumber(SObj, TEXT("area_km2"), Num); S.AreaKm2 = static_cast<float>(Num); Num = 0.0;
				ReadNumber(SObj, TEXT("radius_m"), Num); S.RadiusM = static_cast<float>(Num);
				SObj->TryGetBoolField(TEXT("is_largest"), S.bLargest);
				const TArray<TSharedPtr<FJsonValue>>* DArr = nullptr;
				if (SObj->TryGetArrayField(TEXT("districts"), DArr) && DArr)
				{
					for (const TSharedPtr<FJsonValue>& DVal : *DArr)
					{
						const TSharedPtr<FJsonObject> DObj = DVal.IsValid() ? DVal->AsObject() : TSharedPtr<FJsonObject>();
						if (!DObj.IsValid())
						{
							continue;
						}
						FMACityDistrict D;
						FString TypeStr, LegacyStr;
						ReadString(DObj, TEXT("type"), TypeStr);
						ReadString(DObj, TEXT("legacy_id"), LegacyStr);
						D.Type = FName(*TypeStr);
						D.LegacyId = FName(*LegacyStr);
						D.CentreM = ReadPointM(DObj, TEXT("centre"));
						double CellsNum = 0.0;
						ReadNumber(DObj, TEXT("cells"), CellsNum); D.Cells = FMath::RoundToInt(CellsNum);
						double ShareNum = 0.0;
						ReadNumber(DObj, TEXT("share_pct"), ShareNum); D.SharePct = static_cast<float>(ShareNum);
						S.Districts.Add(MoveTemp(D));
					}
				}
				Settlements.Add(MoveTemp(S));
			}
		}
		const TArray<TSharedPtr<FJsonValue>>* PoisArr = nullptr;
		if ((*GenObj)->TryGetArrayField(TEXT("pois"), PoisArr) && PoisArr)
		{
			for (const TSharedPtr<FJsonValue>& Value : *PoisArr)
			{
				const TSharedPtr<FJsonObject> PObj = Value.IsValid() ? Value->AsObject() : TSharedPtr<FJsonObject>();
				if (!PObj.IsValid())
				{
					continue;
				}
				FMACityPoi P;
				ReadString(PObj, TEXT("id"), P.Id);
				ReadString(PObj, TEXT("type"), P.Type);
				ReadString(PObj, TEXT("label"), P.Label);
				ReadString(PObj, TEXT("name"), P.Name);
				ReadString(PObj, TEXT("settlement_id"), P.SettlementId);
				P.AtM = ReadPointM(PObj, TEXT("at"));
				Pois.Add(MoveTemp(P));
			}
		}
	}
	bLoaded = true;
	UE_LOG(LogMACity, Log, TEXT("CITY loaded %s (seed %d, %s, generated=%d, settlements=%d, pois=%d)"),
		*LoadedPath, CitySeed, *CityName, bGenerated ? 1 : 0, Settlements.Num(), Pois.Num());
	return true;
}

bool UMACitySubsystem::Reload()
{
	return LoadCityJson();
}

bool UMACitySubsystem::SetFromRuntimeLayout(const FMACityLayout& Layout)
{
	CitySeed = Layout.Seed;
	CityName = Layout.Name;
	SourceRegion = !Layout.SourceRegion.IsEmpty() ? Layout.SourceRegion : Layout.RegionName;
	TargetSettlementId = !Layout.TargetSettlement.IsEmpty() ? Layout.TargetSettlement : Layout.TargetName;
	LoadedPath = FString::Printf(TEXT("runtime layout (seed %d)"), Layout.Seed);
	bGenerated = !Layout.GeneratedBy.IsEmpty() || Layout.bLibraryMode;
	// city metres (x east, y up, z south) -> Unreal cm (x, z, y) * 100, 1 m up like LoadCityJson.
	SpawnLocation = FVector(Layout.Spawn.AtM.X * 100.0, Layout.Spawn.AtM.Z * 100.0, Layout.Spawn.AtM.Y * 100.0 + 100.0);

	if (Layout.Settlements.Num() > 0)
	{
		Settlements.Reset();
		for (const FMACitySettlementMeta& M : Layout.Settlements)
		{
			FMACitySettlement S;
			S.Id = M.Id;
			S.Name = M.Name;
			S.Type = M.Type;
			S.CentreM = M.Centre;
			if (M.bHasArea) S.AreaKm2 = static_cast<float>(M.AreaKm2);
			if (M.bHasRadius) S.RadiusM = static_cast<float>(M.RadiusM);
			S.bLargest = M.bIsLargest;
			for (const FMACityDistrictMeta& D : M.Districts)
			{
				FMACityDistrict District;
				District.Type = FName(*D.Type);
				District.LegacyId = FName(*D.LegacyId);
				District.CentreM = D.Centre;
				District.Cells = D.Cells;
				District.SharePct = static_cast<float>(D.SharePct);
				S.Districts.Add(MoveTemp(District));
			}
			Settlements.Add(MoveTemp(S));
		}
	}
	if (Layout.Pois.Num() > 0)
	{
		Pois.Reset();
		for (const FMACityPoiMeta& M : Layout.Pois)
		{
			FMACityPoi P;
			P.Id = M.Id;
			P.Type = M.Type;
			P.Label = M.Label;
			P.Name = M.Name;
			P.AtM = M.AtM;
			if (M.bHasSettlementId) P.SettlementId = M.SettlementId;
			Pois.Add(MoveTemp(P));
		}
	}

	bLoaded = true;
	bRuntimeCity = true;
	UE_LOG(LogMACity, Log, TEXT("CITY runtime layout fed (seed %d, %s, generated=%d, settlements=%d, pois=%d)"),
		CitySeed, *CityName, bGenerated ? 1 : 0, Settlements.Num(), Pois.Num());
	return true;
}

TArray<FMACityDistrict> UMACitySubsystem::GetAllDistricts() const
{
	TArray<FMACityDistrict> Out;
	for (const FMACitySettlement& S : Settlements)
	{
		Out.Append(S.Districts);
	}
	Out.Sort([](const FMACityDistrict& A, const FMACityDistrict& B)
	{
		const FString AS = A.Type.ToString();
		const FString BS = B.Type.ToString();
		if (AS != BS) return AS < BS;
		return A.CentreM.X != B.CentreM.X ? A.CentreM.X < B.CentreM.X : A.CentreM.Y < B.CentreM.Y;
	});
	return Out;
}

FVector2D UMACitySubsystem::WorldToCityMetres(const FVector& WorldLocation) const
{
	return FVector2D(WorldLocation.X / 100.0, WorldLocation.Y / 100.0);
}

FName UMACitySubsystem::GetDistrictIdAtWorld(const FVector& WorldLocation) const
{
	if (!bLoaded || Settlements.Num() == 0)
	{
		return NAME_None;
	}
	const FVector2D P = WorldToCityMetres(WorldLocation);
	const FMACityDistrict* Best = nullptr;
	double BestDistSq = TNumericLimits<double>::Max();
	for (const FMACitySettlement& S : Settlements)
	{
		for (const FMACityDistrict& D : S.Districts)
		{
			const double DX = P.X - D.CentreM.X;
			const double DY = P.Y - D.CentreM.Y;
			const double DSq = DX * DX + DY * DY;
			if (DSq < BestDistSq)
			{
				BestDistSq = DSq;
				Best = &D;
			}
		}
	}
	return Best ? Best->LegacyId : NAME_None;
}

void UMACitySubsystem::LogSummary() const
{
	if (!bLoaded)
	{
		UE_LOG(LogMACity, Log, TEXT("CITY not loaded (%s)"), *LoadedPath);
		return;
	}
	UE_LOG(LogMACity, Log, TEXT("CITY %s seed %d (%s, %s): target %s, spawn %.1f,%.1f m, %d settlements, %d POIs, %d districts"),
		*CityName, CitySeed, *SourceRegion, bGenerated ? TEXT("generated") : TEXT("legacy"), *TargetSettlementId,
		SpawnLocation.X / 100.0, SpawnLocation.Y / 100.0, Settlements.Num(), Pois.Num(), GetAllDistricts().Num());
	for (const FMACitySettlement& S : Settlements)
	{
		UE_LOG(LogMACity, Log, TEXT("CITY settlement %s (%s, %s) centre %.0f,%.0f m districts %d%s"),
			*S.Id, *S.Name, *S.Type, S.CentreM.X, S.CentreM.Y, S.Districts.Num(), S.bLargest ? TEXT(" [largest]") : TEXT(""));
	}
}

namespace
{
	FAutoConsoleCommandWithWorld CommandCityInfo(
		TEXT("MA.City.Info"),
		TEXT("Log the generated city metadata loaded by UMACitySubsystem (seed, settlements, districts, POIs)."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			if (UMACitySubsystem* City = UMACitySubsystem::Get(World))
			{
				City->LogSummary();
			}
		}));

	FAutoConsoleCommandWithWorld CommandCityReload(
		TEXT("MA.City.Reload"),
		TEXT("Reload models/city/city.json metadata into UMACitySubsystem (after regenerating the city)."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			if (UMACitySubsystem* City = UMACitySubsystem::Get(World))
			{
				City->Reload();
				City->LogSummary();
			}
		}));
}
