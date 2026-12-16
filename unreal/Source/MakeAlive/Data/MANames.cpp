#include "Data/MANames.h" // same folder (the module root is not an include path: Data files do not prefix)

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Math/RandomStream.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogMANames, Log, All);

namespace
{
	/** P270: one culture of names.json, kept in name order (the file's object order must not change a seed's roll). */
	struct FNamesCulture
	{
		FString Id;
		int32 Weight = 1;
		bool bFamilyFirst = false; // the culture's "order": "family given" (Japanese, Chinese)
		TArray<FString> Female;
		TArray<FString> Male;
		TArray<FString> Family;
	};

	struct FNamesStore
	{
		bool bLoadAttempted = false;
		TArray<FNamesCulture> Cultures;
	};

	FNamesStore& NamesStore()
	{
		static FNamesStore Instance;
		return Instance;
	}

	void NamesReadArray(const TSharedPtr<FJsonObject>& Culture, const TCHAR* Field, TArray<FString>& Out)
	{
		TArray<FString> Names;
		if (!Culture.IsValid() || !Culture->TryGetStringArrayField(Field, Names))
		{
			return;
		}
		for (FString& Name : Names)
		{
			Name.TrimStartAndEndInline();
			if (!Name.IsEmpty())
			{
				Out.Add(Name);
			}
		}
	}

	/** The built-in stand-in (the same four cultures, a handful each): the roll keeps naming when names.json is not staged. */
	void NamesFallback(TArray<FNamesCulture>& Cultures)
	{
		Cultures.Reset();
		auto Add = [&Cultures](const TCHAR* Id, bool bFamilyFirst, const TArray<const TCHAR*>& Female, const TArray<const TCHAR*>& Male, const TArray<const TCHAR*>& Family)
		{
			FNamesCulture Culture;
			Culture.Id = Id;
			Culture.bFamilyFirst = bFamilyFirst;
			for (const TCHAR* Name : Female)
			{
				Culture.Female.Add(Name);
			}
			for (const TCHAR* Name : Male)
			{
				Culture.Male.Add(Name);
			}
			for (const TCHAR* Name : Family)
			{
				Culture.Family.Add(Name);
			}
			Cultures.Add(MoveTemp(Culture));
		};
		// Alphabetical, as the loader sorts the file's cultures: a seed rolls the same culture either way.
		Add(TEXT("chinese"), true, { TEXT("Mei"), TEXT("Lin"), TEXT("Ying") }, { TEXT("Wei"), TEXT("Jun"), TEXT("Hao") }, { TEXT("Wang"), TEXT("Li"), TEXT("Zhang") });
		Add(TEXT("english"), false, { TEXT("Alice"), TEXT("Emily"), TEXT("Grace"), TEXT("Mary") }, { TEXT("James"), TEXT("John"), TEXT("William"), TEXT("Thomas") }, { TEXT("Smith"), TEXT("Jones"), TEXT("Taylor"), TEXT("Brown") });
		Add(TEXT("french"), false, { TEXT("Marie"), TEXT("Claire"), TEXT("Sophie"), TEXT("Camille") }, { TEXT("Pierre"), TEXT("Louis"), TEXT("Jean"), TEXT("Hugo") }, { TEXT("Martin"), TEXT("Durand"), TEXT("Dubois"), TEXT("Moreau") });
		Add(TEXT("japanese"), true, { TEXT("Aiko"), TEXT("Sakura"), TEXT("Yuki"), TEXT("Hina") }, { TEXT("Kenji"), TEXT("Hiroshi"), TEXT("Kaito"), TEXT("Ryo") }, { TEXT("Sato"), TEXT("Suzuki"), TEXT("Tanaka"), TEXT("Ito") });
	}

	/** names.json's "cultures" into Out (sorted by culture id); false when the file is not the dictionary (P270). */
	bool NamesParse(const FString& Content, TArray<FNamesCulture>& Out)
	{
		TSharedPtr<FJsonObject> Root;
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Content);
		if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
		{
			return false;
		}
		const TSharedPtr<FJsonObject>* CulturesObject = nullptr; // UE 5.8: the out is a pointer to the stored object
		if (!Root->TryGetObjectField(TEXT("cultures"), CulturesObject) || !CulturesObject || !CulturesObject->IsValid())
		{
			return false;
		}
		for (const TPair<UE::FSharedString, TSharedPtr<FJsonValue>>& Pair : (*CulturesObject)->Values)
		{
			const FString Key(*Pair.Key); // the keys are shared strings in 5.8: *Key is the TCHAR*
			const TSharedPtr<FJsonObject> Object = Pair.Value.IsValid() ? Pair.Value->AsObject() : TSharedPtr<FJsonObject>();
			if (!Object.IsValid())
			{
				continue;
			}
			FNamesCulture Culture;
			Culture.Id = Key;
			double Weight = 1.0;
			if (Object->TryGetNumberField(TEXT("weight"), Weight))
			{
				Culture.Weight = FMath::Max(1, FMath::RoundToInt(Weight));
			}
			FString Order;
			if (Object->TryGetStringField(TEXT("order"), Order))
			{
				Culture.bFamilyFirst = Order.Equals(TEXT("family given"), ESearchCase::IgnoreCase);
			}
			NamesReadArray(Object, TEXT("female"), Culture.Female);
			NamesReadArray(Object, TEXT("male"), Culture.Male);
			NamesReadArray(Object, TEXT("family"), Culture.Family);
			if (!Culture.Family.IsEmpty() && (!Culture.Female.IsEmpty() || !Culture.Male.IsEmpty()))
			{
				Out.Add(MoveTemp(Culture));
			}
		}
		// The file's object order must not change a seed's roll: by culture id, whatever the map gave.
		Out.Sort([](const FNamesCulture& A, const FNamesCulture& B) { return A.Id < B.Id; });
		return !Out.IsEmpty();
	}
}

void MANames::EnsureLoaded()
{
	FNamesStore& Store = NamesStore();
	if (Store.bLoadAttempted)
	{
		return;
	}
	Store.bLoadAttempted = true;

	const FString Path = FPaths::ProjectContentDir() / TEXT("Authored/Data/Names/names.json");
	FString Content;
	TArray<FNamesCulture> Loaded;
	if (FFileHelper::LoadFileToString(Content, *Path) && NamesParse(Content, Loaded))
	{
		Store.Cultures = MoveTemp(Loaded);
		UE_LOG(LogMANames, Display, TEXT("NAMES loaded %d cultures from %s"), Store.Cultures.Num(), *Path);
		return;
	}
	UE_LOG(LogMANames, Warning, TEXT("NAMES names.json missing or unreadable at %s: using the built-in short name list"), *Path);
	NamesFallback(Store.Cultures);
}

MANames::FRolled MANames::Roll(FRandomStream& Stream, bool bFemale)
{
	EnsureLoaded();
	FRolled Out;
	const TArray<FNamesCulture>& Cultures = NamesStore().Cultures;
	if (Cultures.IsEmpty())
	{
		return Out;
	}
	int32 TotalWeight = 0;
	for (const FNamesCulture& Culture : Cultures)
	{
		TotalWeight += FMath::Max(1, Culture.Weight);
	}
	int32 Pick = Stream.RandRange(0, TotalWeight - 1);
	const FNamesCulture* Chosen = &Cultures[0];
	for (const FNamesCulture& Culture : Cultures)
	{
		const int32 Weight = FMath::Max(1, Culture.Weight);
		if (Pick < Weight)
		{
			Chosen = &Culture;
			break;
		}
		Pick -= Weight;
	}
	Out.Culture = FName(*Chosen->Id);
	const TArray<FString>* Given = bFemale ? &Chosen->Female : &Chosen->Male;
	if (Given->IsEmpty()) // a culture with one sex's list missing: the other list stands in
	{
		Given = bFemale ? &Chosen->Male : &Chosen->Female;
	}
	if (!Given->IsEmpty())
	{
		Out.GivenName = (*Given)[Stream.RandRange(0, Given->Num() - 1)];
	}
	if (!Chosen->Family.IsEmpty())
	{
		Out.FamilyName = Chosen->Family[Stream.RandRange(0, Chosen->Family.Num() - 1)];
	}
	return Out;
}

FString MANames::Compose(FName Culture, const FString& GivenName, const FString& FamilyName)
{
	if (GivenName.IsEmpty())
	{
		return FamilyName;
	}
	if (FamilyName.IsEmpty())
	{
		return GivenName;
	}
	EnsureLoaded();
	bool bFamilyFirst = Culture == FName(TEXT("japanese")) || Culture == FName(TEXT("chinese"));
	for (const FNamesCulture& Known : NamesStore().Cultures)
	{
		if (Known.Id.Equals(Culture.ToString(), ESearchCase::IgnoreCase))
		{
			bFamilyFirst = Known.bFamilyFirst;
			break;
		}
	}
	return bFamilyFirst ? FamilyName + TEXT(" ") + GivenName : GivenName + TEXT(" ") + FamilyName;
}

FString MANames::FRolled::FullName() const
{
	return Compose(Culture, GivenName, FamilyName);
}
