#include "NightGunsSubsystem.h"

#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Components/LightComponent.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UnrealClient.h"
#include "GunRules.h"
#include "NightGunFx.h"
#include "NightGunsComponent.h"
#include "NightGunsEvents.h"

using namespace NightGuns;

void UNightGunsSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	APawn* Pawn = Player ? Player->GetPawn() : nullptr;
	if (!Pawn || !Pawn->FindComponentByClass<UCameraComponent>())
	{
		return;
	}
	if (!Guns || Guns->GetOwner() != Pawn)
	{
		Guns = Pawn->FindComponentByClass<UNightGunsComponent>();
		if (!Guns)
		{
			Guns = NewObject<UNightGunsComponent>(Pawn, TEXT("NightGuns"));
			Guns->RegisterComponent();
		}
	}
	if (!bPlanned)
	{
		bPlanned = true;
		FString Folder;
		if (FParse::Value(FCommandLine::Get(), TEXT("NightGunsShots="), Folder))
		{
			PlanShots(Folder);
		}
		else if (FParse::Param(FCommandLine::Get(), TEXT("NightGunsCheck")))
		{
			PlanCheck();
		}
	}
	if (Step < Steps.Num())
	{
		Age += DeltaTime;
		if (Steps[Step](Age))
		{
			++Step;
			Age = 0.f;
		}
	}
}

void UNightGunsSubsystem::Check(bool bOk, const FString& What)
{
	(bOk ? Passed : Failed)++;
	UE_LOG(LogNightGuns, Display, TEXT("CHECK %s: %s"), bOk ? TEXT("PASS") : TEXT("FAIL"), *What);
}

void UNightGunsSubsystem::Stand(const FVector& At, float Yaw, float Pitch)
{
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	ACharacter* Walker = Cast<ACharacter>(Player->GetPawn());
	Walker->SetActorLocation(At, false, nullptr, ETeleportType::TeleportPhysics);
	Walker->GetCharacterMovement()->StopMovementImmediately();
	Player->SetControlRotation(FRotator(Pitch, Yaw, 0.f));
}

void UNightGunsSubsystem::PlanCheck()
{
	UNightGunEvents* Events = GetWorld()->GetSubsystem<UNightGunEvents>();
	// Facing the left-hand buildings from the middle of the road.
	const FVector Spot(0.f, -1500.f, 100.f);
	Wait(2.f);
	for (int32 Id = 0; Id < NumGuns; ++Id)
	{
		const FGunDef& Def = Defs[Id];
		const FString Name = GunAnchors[Id].Id;
		struct FSeen { int32 Rounds, Casings, Impacts, Shots; float Pitch, Action = 0, Light = 0, Climb = 0, Mag = 0; };
		TSharedRef<FSeen> Seen = MakeShared<FSeen>();

		Do([this, Id, Spot]() { Stand(Spot, 180.f, 0.f); Guns->Seed(100 + Id); Guns->Refill(); Guns->SelectGun(Id); });
		Wait(1.f);
		Do([this, Id, Name, &Def]()
		{
			Check(Guns->GunIndex() == Id && Guns->GunId() == FName(*Name), Name + TEXT(" in hand"));
			Check(Guns->BodyMesh->GetStaticMesh() && Guns->ActionMesh->GetStaticMesh() && (!GunAnchors[Id].bHasMag || Guns->MagMesh->GetStaticMesh()), Name + TEXT(" models loaded"));
			Check(Guns->RoundsInGun() == Def.Mag, FString::Printf(TEXT("%s holds %d"), *Name, Def.Mag));
		});
		// Every position of the selector: half a second and a bit on the trigger.
		for (int32 At = 0; At < Def.ModeCount; ++At)
		{
			constexpr float Hold = 0.6f;
			Do([this, Seen, Spot, At]()
			{
				Stand(Spot, 180.f, 0.f);
				Guns->Refill();
				Guns->SetModeIndex(At);
				Seen->Casings = Guns->Fx->CasingsThrown;
				Seen->Impacts = Guns->Fx->ImpactsMade;
				Seen->Rounds = Guns->RoundsInGun();
				Seen->Pitch = 0.f;
				Seen->Action = Seen->Light = Seen->Climb = 0.f;
				Guns->SetTrigger(true);
			});
			Then([this, Seen](float T)
			{
				const APlayerController* Player = GetWorld()->GetFirstPlayerController();
				Seen->Action = FMath::Max(Seen->Action, Guns->ActionMesh->GetRelativeLocation().Size());
				Seen->Light = FMath::Max(Seen->Light, Guns->FlashLight->Intensity);
				Seen->Climb = FMath::Max(Seen->Climb, (float)FRotator::NormalizeAxis(Player->GetControlRotation().Pitch));
				if (T >= Hold) { Guns->SetTrigger(false); return true; }
				return false;
			});
			Then([this, Seen](float T)
			{
				Seen->Action = FMath::Max(Seen->Action, Guns->ActionMesh->GetRelativeLocation().Size());
				return T >= 1.4f; // a pump or a bolt is worked, a burst finishes
			});
			Do([this, Seen, Name, &Def, At]()
			{
				const int32 Shots = Seen->Rounds - Guns->RoundsInGun();
				const EMode Mode = Def.Modes[At];
				const TCHAR* Word = Mode == EMode::Auto ? TEXT("auto") : Mode == EMode::Semi ? TEXT("semi") : TEXT("burst");
				const int32 Want = Mode == EMode::Semi ? 1 : Mode == EMode::Burst ? 3 : FMath::Min(Def.Mag, FMath::FloorToInt(0.6f / Def.Interval) + 1);
				Check(Mode == EMode::Auto ? FMath::Abs(Shots - Want) <= 1 : Shots == Want,
					FString::Printf(TEXT("%s %s: %d shots in 0.6 s (want %d)"), *Name, Word, Shots, Want));
				Check(Guns->Fx->CasingsThrown - Seen->Casings == Shots, FString::Printf(TEXT("%s %s: %d cases for %d shots"), *Name, Word, Guns->Fx->CasingsThrown - Seen->Casings, Shots));
				const int32 Hits = Guns->Fx->ImpactsMade - Seen->Impacts;
				Check(Hits >= Shots * Def.Pellets * 8 / 10 && Hits <= Shots * Def.Pellets, FString::Printf(TEXT("%s %s: %d impacts of %d pellets"), *Name, Word, Hits, Shots * Def.Pellets));
				Check(Seen->Climb > 0.2f, FString::Printf(TEXT("%s %s: the view climbed %.2f degrees"), *Name, Word, Seen->Climb));
				Check(Seen->Action > 2.f, FString::Printf(TEXT("%s %s: the action moved %.1f cm"), *Name, Word, Seen->Action));
				if (At == 0)
				{
					Check(Def.Flash == EFlash::None ? Seen->Light == 0.f : Seen->Light > 2.f, FString::Printf(TEXT("%s: muzzle light %.0f cd"), *Name, Seen->Light));
				}
			});
		}
		// Aiming: the sight (or the eyepiece) comes onto the middle of the view.
		Do([this, Spot]() { Stand(Spot, 180.f, 0.f); Guns->SetModeIndex(0); Guns->SetAim(true); });
		Wait(1.2f);
		Do([this, Name]()
		{
			const FVector At = Guns->SightInCamera();
			Check(Guns->AimAlpha() > 0.99f && FMath::Abs(At.Y) < 0.6f && FMath::Abs(At.Z) < 0.8f && At.X > 3.f,
				FString::Printf(TEXT("%s aimed: sight at ahead %.1f, right %.2f, up %.2f cm"), *Name, At.X, At.Y, At.Z));
			Guns->SetAim(false);
		});
		Wait(0.4f);
		// Reloading, from a partly used magazine.
		Do([this, Seen]() { Guns->SetTrigger(true); });
		Wait(0.05f);
		Do([this]() { Guns->SetTrigger(false); });
		Wait(1.4f);
		Do([this, Seen]()
		{
			Seen->Rounds = Guns->RoundsInGun();
			Seen->Casings = Guns->RoundsInReserve();
			Seen->Shots = Guns->Fx->MagsDropped;
			Seen->Mag = 0.f;
			Guns->Reload();
		});
		Then([this, Seen](float T)
		{
			Seen->Mag = FMath::Max(Seen->Mag, Guns->MagMesh->GetRelativeLocation().Size());
			return T > 0.2f && (!Guns->IsReloading() || T > 8.f);
		});
		Do([this, Seen, Name, &Def, Id]()
		{
			const int32 Loaded = Def.Mag - Seen->Rounds;
			Check(Guns->RoundsInGun() == Def.Mag && Seen->Casings - Guns->RoundsInReserve() == Loaded,
				FString::Printf(TEXT("%s reload: %d in the gun, %d taken from the reserve"), *Name, Guns->RoundsInGun(), Seen->Casings - Guns->RoundsInReserve()));
			if (GunAnchors[Id].bHasMag)
			{
				Check(Seen->Mag > 10.f && Guns->Fx->MagsDropped == Seen->Shots + 1, FString::Printf(TEXT("%s reload: magazine moved %.0f cm and the old one dropped"), *Name, Seen->Mag));
			}
		});
		// Empty: a click, no shot.
		TSharedRef<int32> Clicks = MakeShared<int32>(0);
		Do([this, Events, Clicks]() { Guns->Drain(); *Clicks = Events->Count(ENightGunEvent::DryClick); Guns->SetTrigger(true); });
		Wait(0.2f);
		Do([this, Events, Clicks, Name]()
		{
			Guns->SetTrigger(false);
			Check(Events->Count(ENightGunEvent::DryClick) == *Clicks + 1 && Guns->RoundsInGun() == 0, Name + TEXT(" empty: one dry click"));
		});
		Wait(0.2f);
	}
	Wait(3.f);
	Do([this, Events]()
	{
		int32 Lying = 0, Resting = 0, Under = 0;
		for (const AActor* Case : Guns->Fx->Casings)
		{
			if (!IsValid(Case)) { continue; }
			++Lying;
			const UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(Case->GetRootComponent());
			Under += Case->GetActorLocation().Z < -3.f ? 1 : 0;
			Resting += Body && Body->GetPhysicsLinearVelocity().Size() < 30.f ? 1 : 0;
		}
		Check(Lying >= 3 && Under == 0 && Resting >= Lying * 9 / 10, FString::Printf(TEXT("cases on the ground: %d, %d resting, %d fell through"), Lying, Resting, Under));
		Check(Events->Count(ENightGunEvent::CasingLand) > 20, FString::Printf(TEXT("%d cases landed, %d magazines"), Events->Count(ENightGunEvent::CasingLand), Events->Count(ENightGunEvent::MagLand)));
		Check(Events->Count(ENightGunEvent::Shot) > 45 && Events->Count(ENightGunEvent::Impact) > 90 && Events->Count(ENightGunEvent::ReloadStart) == NumGuns && Events->Count(ENightGunEvent::ReloadEnd) == NumGuns,
			FString::Printf(TEXT("events: %d shots, %d impacts, %d reloads started, %d ended, %d handling"), Events->Count(ENightGunEvent::Shot), Events->Count(ENightGunEvent::Impact),
				Events->Count(ENightGunEvent::ReloadStart), Events->Count(ENightGunEvent::ReloadEnd), Events->Count(ENightGunEvent::Handling)));
		UE_LOG(LogNightGuns, Display, TEXT("CHECK DONE: %d failed of %d"), Failed, Failed + Passed);
		FPlatformMisc::RequestExitWithStatus(false, Failed ? 1 : 0);
	});
}

/** The pictures' own night: the sun nearly out, so the muzzle flash shows what it lights. */
void UNightGunsSubsystem::Night()
{
	for (TActorIterator<ADirectionalLight> Sun(GetWorld()); Sun; ++Sun)
	{
		Sun->GetLightComponent()->SetIntensity(0.4f);
		Sun->GetLightComponent()->SetLightColor(FLinearColor(0.45f, 0.6f, 1.f));
	}
	for (TActorIterator<ASkyLight> Sky(GetWorld()); Sky; ++Sky)
	{
		Sky->GetLightComponent()->SetIntensity(0.5f);
		Sky->GetLightComponent()->RecaptureSky();
	}
}

void UNightGunsSubsystem::PlanShots(const FString& Folder)
{
	auto Shoot = [this, Folder](const FString& Name)
	{
		Do([Folder, Name]() { FScreenshotRequest::RequestScreenshot(Folder / Name + TEXT(".png"), true, false); });
		Wait(0.01f);
	};
	// A run of frames for a GIF: every second frame of a fixed 30 a second, with things done along the way.
	auto Film = [this, Folder](const FString& Name, float Seconds, TFunction<void(int32)> Along)
	{
		TSharedRef<int32> N = MakeShared<int32>(0);
		Then([this, Folder, Name, Seconds, Along, N](float)
		{
			Along(*N);
			if (*N % 2 == 0)
			{
				FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("%s_%04d.png"), *Name, *N / 2), true, false);
			}
			return ++*N >= FMath::RoundToInt(Seconds * 30.f);
		});
		Wait(0.2f);
	};
	const FVector Street(100.f, -600.f, 100.f), ByWall(-330.f, -1500.f, 100.f);

	Wait(25.f); // shaders and the sky settle
	Do([this]() { Guns->Seed(7); });
	for (int32 Id = 0; Id < NumGuns; ++Id)
	{
		const FString Name = GunAnchors[Id].Id;
		Do([this, Id, Street]() { Stand(Street, -98.f, -1.f); Guns->SelectGun(Id); });
		Wait(1.2f);
		Shoot(TEXT("hip_") + Name);
		Do([this]() { Guns->SetAim(true); });
		Wait(1.f);
		Shoot(TEXT("aim_") + Name);
		Do([this]() { Guns->SetAim(false); });
		Wait(0.3f);
	}
	// By day: the AK from the hip, a burst, then a reload.
	Do([this]() { Guns->Refill(); Guns->SelectGun(3); });
	Wait(1.2f);
	Do([this]() { Stand(FVector(-150.f, -1450.f, 100.f), 205.f, -7.f); });
	Wait(1.f);
	Film(TEXT("day"), 5.f, [this](int32 N)
	{
		if (N == 8) { Guns->SetTrigger(true); }
		if (N == 36) { Guns->SetTrigger(false); }
		if (N == 58) { Guns->Reload(); }
	});
	Do([this]() { Guns->Refill(); Guns->SelectGun(6); });
	Wait(1.2f);
	Film(TEXT("pump"), 4.f, [this](int32 N)
	{
		if (N == 8 || N == 40) { Guns->SetTrigger(true); }
		if (N == 10 || N == 42) { Guns->SetTrigger(false); }
		if (N == 72) { Guns->Reload(); }
	});
	// By night, close to a wall: the same view dark and in the frame of the shot.
	Do([this, ByWall]() { Night(); Stand(ByWall, 215.f, -4.f); });
	Wait(4.f);
	for (const int32 Id : { 3, 6, 8, 4 })
	{
		const FString Name = GunAnchors[Id].Id;
		Do([this, Id, ByWall]() { Stand(ByWall, 215.f, -4.f); Guns->Refill(); Guns->SelectGun(Id); });
		Wait(2.5f);
		Shoot(TEXT("night_dark_") + Name);
		Wait(0.5f);
		Do([this]() { Guns->SetTrigger(true); });
		Shoot(TEXT("night_flash_") + Name);
		Do([this]() { Guns->SetTrigger(false); });
		Wait(1.2f);
	}
	Do([this, ByWall]() { Stand(ByWall, 215.f, -4.f); Guns->Refill(); Guns->SelectGun(3); });
	Wait(2.5f);
	Film(TEXT("night"), 3.f, [this](int32 N)
	{
		if (N == 6 || N == 30 || N == 40 || N == 50) { Guns->SetTrigger(true); }
		if (N == 20 || N == 32 || N == 42 || N == 52) { Guns->SetTrigger(false); }
	});
	// What it costs: 90 frames of automatic fire, timed.
	Do([this, Street]() { Stand(Street, -98.f, -1.f); Guns->Refill(); Guns->SelectGun(1); });
	Wait(2.f);
	for (const bool bFiring : { false, true })
	{
		TSharedRef<double> Start = MakeShared<double>(0.0);
		TSharedRef<int32> N = MakeShared<int32>(0);
		Then([this, Start, N, bFiring](float)
		{
			if (*N == 0) { *Start = FPlatformTime::Seconds(); Guns->SetTrigger(bFiring); }
			if (++*N < 90) { return false; }
			Guns->SetTrigger(false);
			UE_LOG(LogNightGuns, Display, TEXT("SHOT cost, %s: %.1f ms a frame"), bFiring ? TEXT("P90 firing") : TEXT("holding still"), 1000.0 * (FPlatformTime::Seconds() - *Start) / 89);
			return true;
		});
		Wait(1.f);
	}
	Do([]()
	{
		UE_LOG(LogNightGuns, Display, TEXT("SHOT DONE"));
		FPlatformMisc::RequestExit(false);
	});
}
