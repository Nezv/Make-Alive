#include "Walk.h"

#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "MakeAlive/Survivor/Character/MASurvivorCharacter.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "RHI.h"
#include "RHIStats.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAWalk, Log, All);

namespace
{
	const float Turn = 150.f;   // degrees a second
	const float Pitch = -8.f;

	float Setting(const TCHAR* Name)
	{
		const IConsoleVariable* Found = IConsoleManager::Get().FindConsoleVariable(Name);
		return Found ? Found->GetFloat() : -1.f;
	}

	float Number(const TArray<FString>& Words, int32 At)
	{
		return Words.IsValidIndex(At) ? FCString::Atof(*Words[At]) : 0.f;
	}
}

FString FWalkRun::Folder()
{
	FString Out;
	FParse::Value(FCommandLine::Get(), TEXT("MAWalk="), Out);
	return Out;
}

void FWalkRun::Read()
{
	FString File;
	FParse::Value(FCommandLine::Get(), TEXT("MAWalkRoute="), File);
	TArray<FString> All;
	FFileHelper::LoadFileToStringArray(All, *File);
	for (const FString& Line : All)
	{
		TArray<FString> Words;
		Line.ParseIntoArrayWS(Words);
		static const TCHAR* Known[] = { TEXT("jump"), TEXT("walk"), TEXT("look"), TEXT("wait"), TEXT("part"), TEXT("shot"), TEXT("film"), TEXT("cmd"), TEXT("click"), TEXT("key") };
		for (const TCHAR* Word : Known)
		{
			if (Words.Num() >= 2 && Words[0] == Word)
			{
				Steps.Add(Words);
				Lines.Add(Line.TrimStartAndEnd());
				break;
			}
		}
	}
	UE_LOG(LogMAWalk, Display, TEXT("WALK %d steps from %s"), Steps.Num(), *File);
}

/** This frame's wall-clock and GPU time, into the part being walked. */
void FWalkRun::Count()
{
	const double Now = FPlatformTime::Seconds();
	const double Spent = Now - Last;
	Last = Now;
	if (Skip > 0)
	{
		--Skip;
	}
	else if (Parts.Num() > 0 && Film.IsEmpty())
	{
		Parts.Last().Ms.Add(1000.0 * Spent);
		Parts.Last().Gpu.Add(1000.0 * FPlatformTime::ToSeconds(RHIGetGPUFrameCycles()));
	}
}

void FWalkRun::Report() const
{
	FPart All;
	All.Name = TEXT("all");
	TArray<FPart> Each = Parts;
	for (const FPart& Part : Parts)
	{
		All.Ms.Append(Part.Ms);
		All.Gpu.Append(Part.Gpu);
	}
	Each.Add(All);
	for (FPart& Part : Each)
	{
		if (Part.Ms.Num() == 0)
		{
			continue;
		}
		double Total = 0.0;
		for (double Ms : Part.Ms)
		{
			Total += Ms;
		}
		Part.Ms.Sort();
		Part.Gpu.Sort();
		const int32 Count = Part.Ms.Num();
		const double Slow = Part.Ms[FMath::Min(Count - 1, Count * 99 / 100)]; // one frame in a hundred is slower
		UE_LOG(LogMAWalk, Display, TEXT("WALK FPS %s: %.1f average, %.1f slowest 1%%, %.1f ms a frame, %.1f ms GPU, %d frames in %.1f s"),
			*Part.Name, 1000.0 * Count / Total, 1000.0 / Slow, Part.Ms[Count / 2], Part.Gpu[Count / 2], Count, Total / 1000.0);
	}
}

bool FWalkRun::Tick(ASurvivorCharacter* Walker, APlayerController* Player, float DeltaSeconds)
{
	Age += DeltaSeconds;
	if (Step < 0)
	{
		if (Age < 6.f) // the street's textures and light arrive
		{
			Player->SetControlRotation(FRotator(Pitch, -90, 0));
			return false;
		}
		Read();
		FVector2D View(0, 0);
		if (GEngine && GEngine->GameViewport)
		{
			GEngine->GameViewport->GetViewportSize(View);
		}
		UE_LOG(LogMAWalk, Display, TEXT("WALK drawn %.0f x %.0f, Shader Model %d, r.AntiAliasingMethod %.0f, r.ScreenPercentage %.0f"),
			View.X, View.Y, GMaxRHIFeatureLevel >= ERHIFeatureLevel::SM6 ? 6 : 5, Setting(TEXT("r.AntiAliasingMethod")), Setting(TEXT("r.ScreenPercentage")));
		Step = 0;
		Age = 0.f;
		Player->SetIgnoreLookInput(true); // a mouse over the window does not turn the walk
		Last = FPlatformTime::Seconds();
		Nearest = TNumericLimits<float>::Max();
		return false;
	}
	Count();
	if (Step >= Steps.Num())
	{
		Report();
		UE_LOG(LogMAWalk, Display, TEXT("WALK DONE: stuck %d times"), Stuck);
		return true;
	}

	const TArray<FString>& Words = Steps[Step];
	const FString& Do = Words[0];
	bool bDone = true;
	if (Do == TEXT("jump"))
	{
		if (Age <= DeltaSeconds) // the first frame of this step
		{
			const FVector To = FVector(Number(Words, 1), Number(Words, 3), Number(Words, 2)) * 100.f;
			Walker->SetActorLocation(To, false, nullptr, ETeleportType::TeleportPhysics);
			Player->SetControlRotation(FRotator(Pitch, Number(Words, 4), 0));
			Walker->SettleView();
		}
		Skip = 2;
		bDone = Age > 3.f;
	}
	else if (Do == TEXT("walk"))
	{
		const FVector At = Walker->GetActorLocation();
		const FVector To(Number(Words, 1) * 100.f, Number(Words, 2) * 100.f, At.Z);
		const float Away = FVector::Dist2D(At, To);
		const FRotator Facing(Pitch, (To - At).Rotation().Yaw, 0);
		Player->SetControlRotation(FMath::RInterpConstantTo(Player->GetControlRotation(), Facing, DeltaSeconds, Turn));
		if (FMath::Abs(FMath::FindDeltaAngleDegrees(Player->GetControlRotation().Yaw, Facing.Yaw)) < 50.0)
		{
			Walker->Push(FVector2D(0, 1));
		}
		if (Away < Nearest - 10.f)
		{
			Nearest = Away;
			SinceNearer = 0.f;
		}
		SinceNearer += DeltaSeconds;
		bDone = Away < 35.f;
		if (!bDone && SinceNearer > 2.5f)
		{
			++Stuck;
			UE_LOG(LogMAWalk, Display, TEXT("WALK stuck %.0f cm short of '%s', at x %.2f z %.2f"), Away, *Lines[Step], At.X / 100.f, At.Y / 100.f);
			bDone = true;
		}
		if (!Film.IsEmpty())
		{
			FScreenshotRequest::RequestScreenshot(Folder() / FString::Printf(TEXT("%s_%03d.png"), *Film, Filmed++), true, false);
			if (bDone)
			{
				Film.Reset();
				Skip = 10;
			}
		}
	}
	else if (Do == TEXT("look"))
	{
		const FRotator Facing(Pitch, Number(Words, 1), 0);
		Player->SetControlRotation(FMath::RInterpConstantTo(Player->GetControlRotation(), Facing, DeltaSeconds, Turn));
		bDone = FMath::Abs(FMath::FindDeltaAngleDegrees(Player->GetControlRotation().Yaw, Facing.Yaw)) < 1.0;
	}
	else if (Do == TEXT("wait"))
	{
		bDone = Age > Number(Words, 1);
	}
	else if (Do == TEXT("part"))
	{
		Parts.Add({ Words[1] });
	}
	else if (Do == TEXT("shot"))
	{
		if (Age <= DeltaSeconds)
		{
			FScreenshotRequest::RequestScreenshot(Folder() / (Words[1] + TEXT(".png")), true, false); // with the FPS counter
		}
		Skip = 10;
		bDone = Age > 0.2f;
	}
	else if (Do == TEXT("film"))
	{
		if (FParse::Param(FCommandLine::Get(), TEXT("MAWalkFilm")))
		{
			Film = Words[1];
			Filmed = 0;
		}
	}
	else if (Do == TEXT("cmd"))
	{
		GEngine->Exec(Walker->GetWorld(), *Lines[Step].Mid(3).TrimStart());
	}
	else if (Do == TEXT("click"))
	{
		FSlateApplication& Slate = FSlateApplication::Get();
		const FVector2D At(Number(Words, 1), Number(Words, 2));
		Slate.SetCursorPos(At);
		Slate.ProcessMouseMoveEvent(FPointerEvent(0, At, At, TSet<FKey>(), EKeys::Invalid, 0.f, FModifierKeysState()));
		Slate.ProcessMouseButtonDownEvent(nullptr, FPointerEvent(0, At, At, TSet<FKey>({ EKeys::LeftMouseButton }), EKeys::LeftMouseButton, 0.f, FModifierKeysState()));
		Slate.ProcessMouseButtonUpEvent(FPointerEvent(0, At, At, TSet<FKey>(), EKeys::LeftMouseButton, 0.f, FModifierKeysState()));
	}
	else if (Do == TEXT("key"))
	{
		FSlateApplication& Slate = FSlateApplication::Get();
		const FKeyEvent Pressed(FKey(*Words[1]), FModifierKeysState(), 0, false, 0, 0);
		Slate.ProcessKeyDownEvent(Pressed);
		Slate.ProcessKeyUpEvent(Pressed);
	}

	if (bDone)
	{
		++Step;
		Age = 0.f;
		SinceNearer = 0.f;
		Nearest = TNumericLimits<float>::Max();
	}
	return false;
}
