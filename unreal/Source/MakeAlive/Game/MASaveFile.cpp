#include "Game/MASaveFile.h"

#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformProcess.h"
#include "Misc/CommandLine.h"
#include "Misc/Crc.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

#include "Windows/AllowWindowsPlatformTypes.h"
#include "Windows/WindowsHWrapper.h"
#include "Windows/HideWindowsPlatformTypes.h"

DEFINE_LOG_CATEGORY_STATIC(LogMASaveFile, Log, All);

namespace
{
	const TCHAR* Magic = TEXT("MAKEALIVE-SAVE");

	FString PathOf(FName Slot, const TCHAR* Extension)
	{
		return MASaveFile::Folder() / (Slot.ToString() + Extension);
	}

	/** One step on disk: To is the old file or the new one. */
	bool Swap(const FString& From, const FString& To)
	{
		return MoveFileExW(*FPaths::ConvertRelativePathToFull(From), *FPaths::ConvertRelativePathToFull(To),
			MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != 0;
	}

	MASaveFile::FRead ReadFile(const FString& Path)
	{
		MASaveFile::FRead Out;
		TArray<uint8> Bytes;
		if (!IFileManager::Get().FileExists(*Path))
		{
			return Out;
		}
		Out.State = MASaveFile::EState::Damaged;
		if (!FFileHelper::LoadFileToArray(Bytes, *Path, FILEREAD_Silent))
		{
			return Out;
		}
		const int32 End = Bytes.Find(static_cast<uint8>('\n'));
		if (End <= 0 || End > 200)
		{
			return Out;
		}
		const FString Header(End, reinterpret_cast<const ANSICHAR*>(Bytes.GetData()));
		TArray<FString> Parts;
		Header.ParseIntoArrayWS(Parts);
		if (Parts.Num() != 4 || Parts[0] != Magic)
		{
			return Out;
		}
		const int32 Version = FCString::Atoi(*Parts[1]);
		if (Version != MASaveFile::Version)
		{
			Out.State = Version < MASaveFile::Version ? MASaveFile::EState::Older : MASaveFile::EState::Newer;
			return Out;
		}
		const uint8* Payload = Bytes.GetData() + End + 1;
		const int32 Length = Bytes.Num() - End - 1;
		if (Length != FCString::Atoi(*Parts[3]) || FCrc::MemCrc32(Payload, Length) != static_cast<uint32>(FCString::Strtoui64(*Parts[2], nullptr, 10)))
		{
			return Out;
		}
		const FUTF8ToTCHAR Text(reinterpret_cast<const ANSICHAR*>(Payload), Length);
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(FString(Text.Length(), Text.Get()));
		if (FJsonSerializer::Deserialize(Reader, Out.Data) && Out.Data.IsValid())
		{
			Out.State = MASaveFile::EState::Good;
		}
		return Out;
	}
}

FString MASaveFile::Folder()
{
	FString Own;
	if (WITH_EDITOR || FParse::Value(FCommandLine::Get(), TEXT("UserDir="), Own))
	{
		return FPaths::ProjectSavedDir() / TEXT("SaveGames");
	}
	return FPaths::Combine(FPlatformProcess::UserSettingsDir(), TEXT("MakeAlive"), TEXT("SaveGames"));
}

bool MASaveFile::Write(FName Slot, const FString& Json)
{
	const FTCHARToUTF8 Payload(*Json);
	const FString Header = FString::Printf(TEXT("%s %d %u %d\n"), Magic, Version, FCrc::MemCrc32(Payload.Get(), Payload.Length()), Payload.Length());
	const FTCHARToUTF8 Head(*Header);
	TArray<uint8> Bytes;
	Bytes.Append(reinterpret_cast<const uint8*>(Head.Get()), Head.Length());
	Bytes.Append(reinterpret_cast<const uint8*>(Payload.Get()), Payload.Length());

	const FString Temp = PathOf(Slot, TEXT(".tmp")), Live = PathOf(Slot, TEXT(".sav")), Back = PathOf(Slot, TEXT(".bak"));
	if (!FFileHelper::SaveArrayToFile(Bytes, *Temp))
	{
		UE_LOG(LogMASaveFile, Error, TEXT("SAVE could not write %s"), *Temp);
		return false;
	}
	// only a good save becomes the backup: a damaged one must not take the good one's place
	if (ReadFile(Live).State == EState::Good && !Swap(Live, Back))
	{
		UE_LOG(LogMASaveFile, Warning, TEXT("SAVE could not keep %s as the backup"), *Live);
	}
	if (!Swap(Temp, Live))
	{
		UE_LOG(LogMASaveFile, Error, TEXT("SAVE could not put %s in place (the save before it stands)"), *Live);
		return false;
	}
	return true;
}

MASaveFile::FRead MASaveFile::Read(FName Slot, bool* bOutBackup)
{
	FRead Live = ReadFile(PathOf(Slot, TEXT(".sav")));
	bool bBackup = false;
	if (Live.State == EState::Damaged || Live.State == EState::Missing)
	{
		if (FRead Back = ReadFile(PathOf(Slot, TEXT(".bak"))); Back.State == EState::Good)
		{
			Live = Back;
			bBackup = true;
		}
	}
	if (bOutBackup)
	{
		*bOutBackup = bBackup;
	}
	return Live;
}

TArray<MASaveFile::FListed> MASaveFile::List()
{
	TArray<FString> Files;
	IFileManager::Get().FindFiles(Files, *(Folder() / TEXT("*.sav")), true, false);
	TArray<FString> Backups;
	IFileManager::Get().FindFiles(Backups, *(Folder() / TEXT("*.bak")), true, false);
	TSet<FString> Slots;
	for (const TArray<FString>* Found : { &Files, &Backups })
	{
		for (const FString& File : *Found)
		{
			Slots.Add(FPaths::GetBaseFilename(File));
		}
	}

	TArray<FListed> Out;
	for (const FString& Name : Slots)
	{
		FListed& One = Out.AddDefaulted_GetRef();
		One.Slot = FName(*Name);
		const FRead Read = MASaveFile::Read(One.Slot, &One.bFromBackup);
		One.State = Read.State;
		One.Saved = IFileManager::Get().GetTimeStamp(*PathOf(One.Slot, One.bFromBackup ? TEXT(".bak") : TEXT(".sav")));
		const TSharedPtr<FJsonObject>* Meta = nullptr;
		if (Read.State == EState::Good && Read.Data->TryGetObjectField(TEXT("meta"), Meta))
		{
			(*Meta)->TryGetStringField(TEXT("city"), One.City);
			(*Meta)->TryGetStringField(TEXT("names"), One.Names);
			(*Meta)->TryGetNumberField(TEXT("played"), One.PlayedSeconds);
			FString Stamp;
			if ((*Meta)->TryGetStringField(TEXT("saved"), Stamp))
			{
				FDateTime::ParseIso8601(*Stamp, One.Saved);
			}
		}
	}
	Out.Sort([](const FListed& A, const FListed& B) { return A.Saved > B.Saved; });
	return Out;
}

bool MASaveFile::Delete(FName Slot)
{
	bool bAny = false;
	for (const TCHAR* Extension : { TEXT(".sav"), TEXT(".bak"), TEXT(".tmp") })
	{
		const FString Path = PathOf(Slot, Extension);
		if (IFileManager::Get().FileExists(*Path))
		{
			bAny |= IFileManager::Get().Delete(*Path, false, true, true);
		}
	}
	return bAny;
}
