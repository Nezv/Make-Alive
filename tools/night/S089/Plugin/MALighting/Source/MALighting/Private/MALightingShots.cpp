#include "MALightingShots.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "MALightingRig.h"
#include "Misc/FileHelper.h"
#include "RHI.h"
#include "RHIStats.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAShots, Log, All);

namespace
{
	const int32 First = 180;   // frames before the first picture: shaders, sky capture, distance fields
	const int32 Settle = 100;  // frames a view needs: bounced light and the eye
	const int32 SwitchEvery = 4, SwitchFrames = 24;

	EMATime Word(const FString& W)
	{
		return W == TEXT("night") ? EMATime::Night : W == TEXT("sunrise") ? EMATime::Sunrise : EMATime::Noon;
	}

	FVector Place(const TArray<FString>& P, int32 At) // the street's x, y up, z -> cm, Z up
	{
		return FVector(FCString::Atof(*P[At]), FCString::Atof(*P[At + 2]), FCString::Atof(*P[At + 1])) * 100.f;
	}
}

AMALightingShots::AMALightingShots()
{
	PrimaryActorTick.bCanEverTick = true;
}

void AMALightingShots::BeginPlay()
{
	Super::BeginPlay();
	TArray<FString> Lines;
	FFileHelper::LoadFileToStringArray(Lines, *FPlatformMisc::GetEnvironmentVariable(TEXT("MA_VIEWS")));
	for (const FString& Line : Lines)
	{
		TArray<FString> P;
		Line.ParseIntoArrayWS(P);
		const bool bSwitch = P.Num() >= 11 && P[0] == TEXT("switch");
		if (!bSwitch && !(P.Num() >= 10 && P[0] == TEXT("shot")))
		{
			continue;
		}
		FView V;
		V.bSwitch = bSwitch;
		V.Name = P[1];
		V.From = P[2];
		const int32 At = bSwitch ? 4 : 3;
		V.To = bSwitch ? P[3] : P[2];
		V.Eye = Place(P, At);
		V.Look = Place(P, At + 3);
		V.Fov = FCString::Atof(*P[At + 6]);
		Views.Add(V);
	}
	UE_LOG(LogMAShots, Display, TEXT("SHOT %d views"), Views.Num());
}

void AMALightingShots::Start()
{
	++Index;
	Frame = Saved = Timed = 0;
	Spent = SpentGpu = 0.0;
	if (Index >= Views.Num())
	{
		UE_LOG(LogMAShots, Display, TEXT("SHOT DONE"));
		FPlatformMisc::RequestExit(false);
		return;
	}
	const FView& V = Views[Index];
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Camera)
	{
		Camera = GetWorld()->SpawnActor<ACameraActor>();
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
		if (APawn* Body = Player->GetPawn()) // the walker would stand in front of the lens
		{
			Body->SetActorHiddenInGame(true);
			TArray<AActor*> Worn;
			Body->GetAttachedActors(Worn);
			for (AActor* Thing : Worn)
			{
				Thing->SetActorHiddenInGame(true);
			}
		}
	}
	Camera->SetActorLocationAndRotation(V.Eye, (V.Look - V.Eye).Rotation());
	Camera->GetCameraComponent()->SetFieldOfView(V.Fov);
	Player->SetViewTarget(Camera);
	Player->PlayerCameraManager->SetGameCameraCutThisFrame();
	Rig->SetTime(Word(V.From), 0.f);
}

void AMALightingShots::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Rig || Views.Num() == 0 || !GetWorld()->GetFirstPlayerController())
	{
		return;
	}
	++Frame;
	if (Index < 0)
	{
		if (Frame >= First)
		{
			Start();
		}
		return;
	}
	if (Index >= Views.Num())
	{
		return;
	}
	const FView V = Views[Index];
	const double NowSeconds = FPlatformTime::Seconds();
	if (Frame > Settle - 40 && Frame <= Settle)
	{
		Spent += NowSeconds - Clock;
		SpentGpu += FPlatformTime::ToSeconds(RHIGetGPUFrameCycles());
		++Timed;
	}
	Clock = NowSeconds;
	if (!V.bSwitch)
	{
		if (Frame == Settle)
		{
			UE_LOG(LogMAShots, Display, TEXT("SHOT %s: %.1f ms a frame, %.1f ms GPU, %d windows lit, indoors %d"), *V.Name,
				1000.0 * Spent / Timed, 1000.0 * SpentGpu / Timed, Rig->CountLitWindows(), Rig->IsIndoors(V.Eye) ? 1 : 0);
			FScreenshotRequest::RequestScreenshot(Folder / (V.Name + TEXT(".png")), false, false);
		}
		else if (Frame >= Settle + 4)
		{
			Start();
		}
		return;
	}
	if (Frame == Settle)
	{
		Rig->SetTime(Word(V.To), SwitchFrames * SwitchEvery * 0.75f * DeltaSeconds);
	}
	if (Frame >= Settle - SwitchEvery && (Frame - Settle + SwitchEvery) % SwitchEvery == 0)
	{
		if (Saved < SwitchFrames)
		{
			FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("%s_%03d.png"), *V.Name, Saved++), false, false);
		}
		else
		{
			UE_LOG(LogMAShots, Display, TEXT("SHOT %s: %d frames"), *V.Name, Saved);
			Start();
		}
	}
}
