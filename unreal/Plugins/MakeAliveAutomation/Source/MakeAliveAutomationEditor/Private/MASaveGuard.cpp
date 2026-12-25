// P377: what a chat may save and delete in the editor (tools/mcp/README.md, "Saving").
//
// Much of unreal/Content is not in git. A job that comes through the chats' door (tools/mcp/door.py) runs with
//   MA_SAVE_PATHS   the content paths it may save, ';' between them ("" = none)
//   MA_SAVE_WHO     who asks, for the record
//   MA_UNDO_DIR     where the old file goes before it is overwritten
//   MA_ALLOW_DELETE 1 = it may delete assets too, inside the same paths
// in its environment, and every way to save ends here: Epic's tools, Python, the editor's own dialogs. Without MA_SAVE_PATHS
// (city.ps1, a script run by hand) nothing is refused and nothing is copied. Each guarded save is one line in MA_UNDO_DIR/saves.jsonl.

#include "Editor.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "Misc/CoreDelegates.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "UObject/Package.h"
#include "UObject/UObjectGlobals.h"

DEFINE_LOG_CATEGORY_STATIC(LogMASave, Log, All);

namespace
{
	/** The environment of the job that runs now; live_editor.py puts it back after the job. */
	bool Guarded(FString& Paths)
	{
		// An empty value cannot be told from none on Windows, so the door says "none" in that word.
		Paths = FPlatformMisc::GetEnvironmentVariable(TEXT("MA_SAVE_PATHS"));
		return !Paths.IsEmpty();
	}

	bool Inside(const FString& Package, const FString& Paths)
	{
		TArray<FString> Each;
		Paths.ParseIntoArray(Each, TEXT(";"));
		for (FString Path : Each)
		{
			Path.TrimStartAndEndInline();
			Path.RemoveFromEnd(TEXT("/"));
			if (!Path.IsEmpty() && (Package.Equals(Path, ESearchCase::IgnoreCase) || Package.StartsWith(Path + TEXT("/"), ESearchCase::IgnoreCase)))
			{
				return true;
			}
		}
		return false;
	}

	/** The old file into the undo store, and the line in the record. False if the old file could not be kept. */
	bool Keep(const FString& Package, const FString& Filename, const TCHAR* What)
	{
		const FString Store = FPlatformMisc::GetEnvironmentVariable(TEXT("MA_UNDO_DIR"));
		if (Store.IsEmpty())
		{
			return false;
		}
		const FString File = FPaths::ConvertRelativePathToFull(Filename);
		const FString Who = FPlatformMisc::GetEnvironmentVariable(TEXT("MA_SAVE_WHO")).Replace(TEXT("\\"), TEXT("/")).Replace(TEXT("\""), TEXT("'"));   // as it can stand in JSON
		const FString Id = FDateTime::Now().ToString(TEXT("%m%d_%H%M%S_%s_")) + FPaths::GetBaseFilename(File);
		FString Old;
		if (IFileManager::Get().FileExists(*File))
		{
			Old = Store / Id + FPaths::GetExtension(File, true);
			if (IFileManager::Get().Copy(*Old, *File) != COPY_OK)
			{
				return false;
			}
		}
		const FString Line = FString::Printf(TEXT("{\"id\": \"%s\", \"what\": \"%s\", \"package\": \"%s\", \"file\": \"%s\", \"old\": \"%s\", \"who\": \"%s\"}\n"),
			*Id, What, *Package, *File, *Old, *Who);
		return FFileHelper::SaveStringToFile(Line, *(Store / TEXT("saves.jsonl")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), FILEWRITE_Append);
	}
}

class FMakeAliveAutomationEditorModule final : public IModuleInterface
{
public:
	virtual void StartupModule() override
	{
		if (!IsRunningCommandlet())
		{
			// after the editor engine has bound its own check, which goes on being asked
			FCoreDelegates::GetOnPostEngineInit().AddRaw(this, &FMakeAliveAutomationEditorModule::Bind);
		}
	}

	virtual void ShutdownModule() override
	{
		FCoreDelegates::GetOnPostEngineInit().RemoveAll(this);
		FEditorDelegates::OnAssetsCanDelete.RemoveAll(this);
		if (bBound)
		{
			FCoreUObjectDelegates::IsPackageOKToSaveDelegate = Engines;
		}
	}

private:
	void Bind()
	{
		if (!GIsEditor)
		{
			return;
		}
		Engines = FCoreUObjectDelegates::IsPackageOKToSaveDelegate;
		FCoreUObjectDelegates::IsPackageOKToSaveDelegate.BindRaw(this, &FMakeAliveAutomationEditorModule::MaySave);
		FEditorDelegates::OnAssetsCanDelete.AddRaw(this, &FMakeAliveAutomationEditorModule::MayDelete);
		bBound = true;
		UE_LOG(LogMASave, Display, TEXT("MASAVE guard on"));
	}

	bool MaySave(UPackage* Package, const FString& Filename, FOutputDevice* Error)
	{
		FString Paths;
		const FString Name = Package->GetName();
		// Autosaves and other files under Saved are no content of the game.
		const bool bContent = !FPaths::IsUnderDirectory(Filename, FPaths::ProjectSavedDir());
		if (bContent && Guarded(Paths))
		{
			if (!Inside(Name, Paths))
			{
				UE_LOG(LogMASave, Warning, TEXT("MASAVE refused %s: this chat may save in %s (the door's tool save_to)"), *Name, *Paths);
				return false;
			}
			if (!Keep(Name, Filename, TEXT("save")))
			{
				UE_LOG(LogMASave, Error, TEXT("MASAVE refused %s: its old file could not be kept"), *Name);
				return false;
			}
		}
		if (Engines.IsBound() && !Engines.Execute(Package, Filename, Error))
		{
			return false;
		}
		if (bContent)
		{
			UE_LOG(LogMASave, Display, TEXT("MASAVE saved %s"), *Name);
		}
		return true;
	}

	void MayDelete(const TArray<UObject*>& Objects, FCanDeleteAssetResult& Result)
	{
		FString Paths;
		if (!Guarded(Paths))
		{
			return;
		}
		const bool bAllowed = FPlatformMisc::GetEnvironmentVariable(TEXT("MA_ALLOW_DELETE")) == TEXT("1");
		for (const UObject* Object : Objects)
		{
			const FString Name = Object ? Object->GetOutermost()->GetName() : FString();
			FString File;
			const bool bOnDisk = FPackageName::DoesPackageExist(Name, &File);
			if (!bAllowed || !Inside(Name, Paths) || (bOnDisk && !Keep(Name, File, TEXT("delete"))))
			{
				UE_LOG(LogMASave, Warning, TEXT("MASAVE refused to delete %s"), *Name);
				Result.Set(false);
				return;
			}
			UE_LOG(LogMASave, Display, TEXT("MASAVE deletes %s"), *Name);
		}
	}

	FCoreUObjectDelegates::FIsPackageOKToSaveDelegate Engines;
	bool bBound = false;
};

IMPLEMENT_MODULE(FMakeAliveAutomationEditorModule, MakeAliveAutomationEditor);
