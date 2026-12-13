#include "MALightingShots.h"

#include "Camera/CameraActor.h"
#include "ContentStreaming.h"
#include "DistanceFieldAtlas.h"
#include "Engine/Engine.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PawnMovementComponent.h"
#include "PipelineStateCache.h"
#include "ShaderCompiler.h"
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

bool MALightingWorldReady(FString* Why)
{
	FString Busy;
	if (GShaderCompilingManager && GShaderCompilingManager->IsCompiling())
	{
		Busy += FString::Printf(TEXT(" shaders(%d)"), GShaderCompilingManager->GetNumRemainingJobs());
	}
	if (PipelineStateCache::NumActivePrecacheRequests() > 0)
	{
		Busy += FString::Printf(TEXT(" pipelines(%u)"), PipelineStateCache::NumActivePrecacheRequests());
	}
	if (GDistanceFieldAsyncQueue && GDistanceFieldAsyncQueue->GetNumOutstandingTasks() > 0)
	{
		Busy += FString::Printf(TEXT(" distance-fields(%d)"), GDistanceFieldAsyncQueue->GetNumOutstandingTasks());
	}
	if (Why)
	{
		*Why = Busy;
	}
	return Busy.IsEmpty();
}

namespace
{
	const int32 First = 120;   // frames before the first picture: sky capture, Lumen's first look
	const int32 Settle = 100;  // frames a view needs: bounced light and the eye
	const int32 Quiet = 12;    // frames in a row with nothing compiling, before a picture
	const int32 GiveUp = 6000; // frames: a picture is taken anyway after this (and the report says so)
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
	TArray<FString> Pending;
	for (const FString& Line : Lines)
	{
		TArray<FString> P;
		Line.ParseIntoArrayWS(P);
		if (P.Num() >= 2 && P[0] == TEXT("cmd"))
		{
			Pending.Add(Line.TrimStart().Mid(3).TrimStart());
			continue;
		}
		if (P.Num() >= 6 && P[0] == TEXT("litwin"))
		{
			FView V;
			V.bLitWindow = true;
			V.Name = P[1];
			V.From = V.To = P[2];
			V.WindowNumber = FCString::Atoi(*P[3]);
			V.Distance = FCString::Atof(*P[4]);
			V.Fov = FCString::Atof(*P[5]);
			V.bInside = P.Num() >= 7 && P[6] == TEXT("in");
			V.Commands = Pending;
			Pending.Reset();
			Views.Add(V);
			continue;
		}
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
		V.Commands = Pending;
		Pending.Reset();
		Views.Add(V);
	}
	if (GEngine)
	{
		GEngine->bEnableOnScreenDebugMessages = false; // no "Preparing shaders" or stat text in a picture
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
	FView& V = Views[Index];
	if (V.bLitWindow && V.Eye.IsZero())
	{
		// The n-th window above the ground floor that is lit at night and looks along the street's across axis, in the
		// near half of the street: the camera stands in the street, at its height, looking straight at it.
		int32 Count = 0;
		for (int32 i = 0; i < Rig->Windows.Num(); ++i)
		{
			const FMAWindow& W = Rig->Windows[i];
			if (Rig->LitRoll(W) < 0.30f && !Rig->RoomFlickers(i) && FMath::Abs(W.Out.X) > 0.95f && W.Centre.Z > 260.f && W.Centre.Z < 900.f
				&& W.Centre.Y < 0.f && W.Centre.Y > -4500.f && W.Out.X > 0.f && W.Centre.X < 0.f && Count++ == V.WindowNumber)
			{
				if (V.bInside)
				{
					// In the room, at the height of a standing eye (the lamp is about 2.5 m above the floor), looking into it.
					const FVector Lamp = Rig->RoomLampAt(i);
					V.Eye = FVector(W.Centre.X, W.Centre.Y, Lamp.Z - 90.f) - W.Out * V.Distance;
					V.Look = V.Eye - W.Out * 400.f - FVector(0, 0, 30.f);
				}
				else
				{
					V.Eye = W.Centre + W.Out * V.Distance - FVector(0, 0, FMath::Min(150.f, W.Centre.Z - 170.f));
					V.Look = W.Centre;
				}
				break;
			}
		}
		UE_LOG(LogMAShots, Display, TEXT("SHOT %s: window %d at %s"), *V.Name, V.WindowNumber, *V.Look.ToString());
		UE_LOG(LogMAShots, Display, TEXT("SHOT %s: room lamp at %s, %d panes share it, glass wall %.0f cm wide"), *V.Name, *Rig->RoomLampAt(Rig->Windows.IndexOfByPredicate([&](const FMAWindow& W) { return W.Centre.Equals(V.Look, 1.f); })).ToString(),
			Rig->RoomPanes(Rig->Windows.IndexOfByPredicate([&](const FMAWindow& W) { return W.Centre.Equals(V.Look, 1.f); })),
			Rig->RoomWidth(Rig->Windows.IndexOfByPredicate([&](const FMAWindow& W) { return W.Centre.Equals(V.Look, 1.f); })));
	}
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Camera)
	{
		Camera = GetWorld()->SpawnActor<ACameraActor>();
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
		if (APawn* Body = Player->GetPawn())
		{
			// The camera stands where the player spawns, and the player's head is in front of the lens (and a
			// hidden body shows again when the walker switches its views): send the whole player far off.
			TArray<AActor*> Worn;
			Body->GetAttachedActors(Worn);
			Body->SetActorEnableCollision(false);
			if (UPawnMovementComponent* Moves = Body->GetMovementComponent())
			{
				Moves->StopMovementImmediately();
				Moves->SetComponentTickEnabled(false);
			}
			Body->TeleportTo(FVector(0.0, 0.0, 900000.0), Body->GetActorRotation());
			Body->SetActorHiddenInGame(true);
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
	for (const FString& Command : V.Commands)
	{
		GEngine->Exec(GetWorld(), *Command);
	}
	Rig->SetTime(Word(V.From), 0.f);
	QuietRun = 0;
	bAsked = false;
}

void AMALightingShots::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Rig || Views.Num() == 0 || !GetWorld()->GetFirstPlayerController())
	{
		return;
	}
	++Frame;
	FString Busy;
	QuietRun = MALightingWorldReady(&Busy) ? QuietRun + 1 : 0;
	if (Index < 0)
	{
		if (Frame >= First && (QuietRun >= Quiet || Frame >= GiveUp))
		{
			UE_LOG(LogMAShots, Display, TEXT("SHOT ready after %d frames%s"), Frame, Frame >= GiveUp ? TEXT(" (gave up waiting)") : TEXT(""));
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
	const bool bGo = Frame >= Settle && (QuietRun >= Quiet || Frame >= GiveUp);
	if (!V.bSwitch)
	{
		if (bGo && !bAsked)
		{
			bAsked = true;
			// B001: the lit windows the camera sees, facing it, within 80 m: what the frame time is measured with.
			int32 InView = 0;
			const FVector Forward = (V.Look - V.Eye).GetSafeNormal();
			for (const FMAWindow& W : Rig->Windows)
			{
				const FVector ToWindow = W.Centre - V.Eye;
				const float Dist = ToWindow.Size();
				if (Rig->IsWindowLit(W) && Dist < 8000.f && Dist > 1.f && FVector::DotProduct(ToWindow / Dist, Forward) > FMath::Cos(FMath::DegreesToRadians(V.Fov * 0.5f))
					&& FVector::DotProduct(W.Out, -ToWindow) > 0.f)
				{
					++InView;
				}
			}
			UE_LOG(LogMAShots, Display, TEXT("SHOT %s: %.1f ms a frame, %.1f ms GPU, %d windows lit, %d in view, indoors %d, frame %d%s"), *V.Name,
				1000.0 * Spent / FMath::Max(Timed, 1), 1000.0 * SpentGpu / FMath::Max(Timed, 1), Rig->CountLitWindows(), InView,
				Rig->IsIndoors(V.Eye) ? 1 : 0, Frame, Frame >= GiveUp ? TEXT(" (still busy: gave up)") : TEXT(""));
			FScreenshotRequest::RequestScreenshot(Folder / (V.Name + TEXT(".png")), false, false);
			AskedAt = Frame;
		}
		else if (bAsked && Frame >= AskedAt + 4)
		{
			bAsked = false;
			Start();
		}
		return;
	}
	if (!bAsked && bGo)
	{
		bAsked = true;
		AskedAt = Frame;
		Rig->SetTime(Word(V.To), SwitchFrames * SwitchEvery * 0.75f * DeltaSeconds);
	}
	if (bAsked && (Frame - AskedAt) % SwitchEvery == 0)
	{
		if (Saved < SwitchFrames)
		{
			FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("%s_%03d.png"), *V.Name, Saved++), false, false);
		}
		else
		{
			UE_LOG(LogMAShots, Display, TEXT("SHOT %s: %d frames"), *V.Name, Saved);
			bAsked = false;
			Start();
		}
	}
}
