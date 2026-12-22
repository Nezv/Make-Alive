// P365's run without a player: -NightGunsReload=<folder>. Every gun's reload, empty and tactical, seen from behind
// by a camera close to the hands (pictures of the empty one, the hand-to-magazine distances in the log), then a
// ten-round burst. tools/P365_ReloadRecoil_WaveOne/run.py starts it and makes the strips.
#include "NightGunsSubsystem.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "GunRules.h"
#include "UnrealClient.h"
#include "UObject/UObjectIterator.h"

using namespace NightGuns;

namespace
{
	constexpr int32 T5000 = 7; // place in the guns' order
}

void UNightGunsSubsystem::PlanReload(const FString& Folder)
{
	TSharedRef<TWeakObjectPtr<ACameraActor>> Watcher = MakeShared<TWeakObjectPtr<ACameraActor>>();
	// A camera of its own, placed from the survivor: cm ahead, right and above, looking at the hands.
	auto View = [this, Watcher](float Ahead, float Right, float Up)
	{
		Do([this, Watcher, Ahead, Right, Up]()
		{
			APlayerController* Player = GetWorld()->GetFirstPlayerController();
			const APawn* Pawn = Player ? Player->GetPawn() : nullptr;
			if (!Pawn) { return; }
			if (!Watcher->IsValid())
			{
				*Watcher = GetWorld()->SpawnActor<ACameraActor>();
				(*Watcher)->GetCameraComponent()->SetConstraintAspectRatio(false);
				(*Watcher)->GetCameraComponent()->SetFieldOfView(48.f);
			}
			const FRotator Yaw(0.f, Pawn->GetActorRotation().Yaw, 0.f);
			const FVector At = Pawn->GetActorLocation();
			const FVector From = At + Yaw.RotateVector(FVector(Ahead, Right, Up));
			const FVector To = At + Yaw.RotateVector(FVector(22.f, 0.f, 22.f));
			(*Watcher)->SetActorLocationAndRotation(From, (To - From).Rotation());
			Player->SetViewTarget(Watcher->Get());
		});
		Wait(0.15f);
	};
	auto Shoot = [this, Folder](const FString& Name)
	{
		Do([Folder, Name]() { FScreenshotRequest::RequestScreenshot(Folder / Name + TEXT(".png"), false, false); });
	};

	// Nobody else in the picture (the arena's zombies would take the survivor away).
	auto Alone = [this]()
	{
		Do([this]()
		{
			const APlayerController* Player = GetWorld()->GetFirstPlayerController();
			for (TActorIterator<APawn> It(GetWorld()); It; ++It)
			{
				if (*It != (Player ? Player->GetPawn() : nullptr)) { It->Destroy(); }
			}
		});
	};
	// Which way the survivor faces so that the sun is behind a camera that far ahead and to the right.
	auto SunYaw = [this](float Ahead, float Right)
	{
		float Strongest = 0.f, Yaw = 0.f;
		for (TObjectIterator<UDirectionalLightComponent> Sun; Sun; ++Sun)
		{
			if (Sun->GetWorld() == GetWorld() && Sun->Intensity > Strongest)
			{
				Strongest = Sun->Intensity;
				Yaw = (-Sun->GetDirection()).Rotation().Yaw - FMath::RadiansToDegrees(FMath::Atan2(Right, Ahead)) + 25.f;
			}
		}
		return Yaw;
	};

	TSharedRef<FVector> Home = MakeShared<FVector>();
	Settle();
	Do([this, Home]()
	{
		Guns->Seed(7);
		if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
		{
			Player->ConsoleCommand(TEXT("MA.Time noon 0"));
			if (const APawn* Pawn = Player->GetPawn()) { *Home = Pawn->GetActorLocation(); }
		}
	});
	Wait(4.f);

	static const float Frames[8] = { 0.03f, 0.09f, 0.22f, 0.4f, 0.49f, 0.6f, 0.86f, 0.95f };
	static const float ShellFrames[8] = { 0.02f, 0.14f, 0.28f, 0.42f, 0.55f, 0.68f, 0.8f, 0.93f };
	for (int32 Id = 0; Id < NumGuns; ++Id)
	{
		for (const bool bEmpty : { true, false })
		{
			const FString Name = GunAnchors[Id].Id;
			if (Defs[Id].bShells && !bEmpty) { continue; }
			const float Up = Name == TEXT("p90") ? 85.f : 50.f; // the P90's magazine lies on top
			Alone();
			Do([this, Id, Home, SunYaw]() { Stand(*Home, SunYaw(105.f, -130.f), -4.f); Guns->Refill(); Guns->SelectGun(Id); });
			Wait(1.2f);
			if (bEmpty) { Do([this]() { Guns->Drain(); }); }
			else
			{
				Do([this]() { Guns->SetTrigger(true); });
				Wait(0.05f);
				Do([this]() { Guns->SetTrigger(false); });
				Wait(1.2f);
			}
			View(105.f, -130.f, Up);
			Do([this]() { Guns->Reload(); });
			for (int32 i = 0; i < 8; ++i)
			{
				const float At = Defs[Id].bShells ? ShellFrames[i] : Frames[i];
				Then([this, At](float Time) { return (Guns->IsReloading() && Guns->ReloadProgress() >= At) || Time > 8.f; });
				// A bolt action is worked with the right hand: look from that side.
				if (bEmpty && Id == T5000 && i == 6) { View(105.f, 130.f, 50.f); }
				if (bEmpty) { Shoot(FString::Printf(TEXT("reload_%s_%d"), *Name, i)); }
			}
			Then([this](float Time) { return !Guns->IsReloading() || Time > 12.f; });
			Wait(0.4f);
		}
	}

	// A ten-round burst from the AK, from the firing side; then where the view goes when it stops.
	Alone();
	Do([this, Home, SunYaw]() { Stand(*Home, SunYaw(30.f, 190.f), -2.f); Guns->Refill(); Guns->SelectGun(3); Guns->SetModeIndex(0); });
	Wait(1.2f);
	Do([this]() { Guns->SetAim(true); });
	Wait(0.8f);
	View(30.f, 190.f, 45.f);
	Shoot(TEXT("burst_00"));
	Wait(0.1f);
	TSharedRef<int32> Full = MakeShared<int32>(0);
	TSharedRef<int32> Taken = MakeShared<int32>(0);
	Do([this, Full]() { *Full = Guns->RoundsInGun(); Guns->SetTrigger(true); });
	TSharedRef<int32> Due = MakeShared<int32>(0);
	Then([this, Folder, Full, Taken, Due](float Time)
	{
		const int32 Fired = *Full - Guns->RoundsInGun();
		if (Fired > *Taken)
		{
			*Taken = Fired;
			*Due = 2; // the picture a frame on, when the kick is near its furthest
		}
		if (*Due > 0 && --*Due == 0)
		{
			FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("burst_%02d.png"), *Taken), false, false);
			const APlayerController* Player = GetWorld()->GetFirstPlayerController();
			UE_LOG(LogNightGuns, Display, TEXT("NG burst round %d: view pitch %.2f, yaw %.2f"), *Taken,
				FRotator::NormalizeAxis(Player->GetControlRotation().Pitch), Player->GetControlRotation().Yaw);
		}
		return (*Taken >= 10 && *Due == 0) || Time > 4.f;
	});
	Do([this]() { Guns->SetTrigger(false); });
	Wait(1.5f);
	Do([this]()
	{
		const APlayerController* Player = GetWorld()->GetFirstPlayerController();
		UE_LOG(LogNightGuns, Display, TEXT("NG burst recovered: view pitch %.2f, yaw %.2f"),
			FRotator::NormalizeAxis(Player->GetControlRotation().Pitch), Player->GetControlRotation().Yaw);
		Guns->SetAim(false);
	});
	Shoot(TEXT("burst_11"));
	Wait(0.5f);
	// Walking while it is loaded: the legs keep the walk, the arms and shoulders reload.
	Alone();
	Do([this, Home, SunYaw]() { Stand(*Home, SunYaw(105.f, -130.f), -4.f); Guns->Refill(); Guns->SelectGun(3); });
	Wait(1.2f);
	Do([this]() { Guns->Drain(); });
	View(160.f, -200.f, 20.f);
	Do([this, Watcher]()
	{
		(*Watcher)->AttachToActor(GetWorld()->GetFirstPlayerController()->GetPawn(), FAttachmentTransformRules::KeepWorldTransform);
		Guns->Reload();
	});
	TSharedRef<int32> Walked = MakeShared<int32>(0);
	Then([this, Folder, Walked](float Time)
	{
		APawn* Pawn = GetWorld()->GetFirstPlayerController()->GetPawn();
		Pawn->AddMovementInput(Pawn->GetActorForwardVector(), 1.f);
		if (*Walked < 4 && Guns->ReloadProgress() >= 0.2f + 0.18f * *Walked)
		{
			FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("walk_%d.png"), *Walked), false, false);
			UE_LOG(LogNightGuns, Display, TEXT("NG walking reload %d: %.0f cm/s"), *Walked, Pawn->GetVelocity().Size2D());
			++*Walked;
		}
		return *Walked >= 4 || Time > 8.f;
	});
	Wait(2.f);
	Do([Watcher]() { (*Watcher)->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform); });
	// What the others cost.
	for (const int32 Id : { 1, 0, 5 })
	{
		Alone();
		Do([this, Id, Home]() { Stand(*Home, 0.f, -2.f); Guns->Refill(); Guns->SelectGun(Id); });
		Wait(1.2f);
		Do([this]() { Guns->SetTrigger(true); });
		Wait(0.8f);
		Do([this]() { Guns->SetTrigger(false); });
		Wait(1.f);
	}
	Do([]()
	{
		UE_LOG(LogNightGuns, Display, TEXT("SHOT DONE"));
		FPlatformMisc::RequestExit(false);
	});
}
