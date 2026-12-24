#include "Dev/MAPlayBot.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/PlatformMisc.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "NightGunsComponent.h"
#include "ProfilingDebugging/CsvProfiler.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Character/MASurvivorPlayerController.h"
#include "UI/Loading/MALoadingScreenSubsystem.h"
#include "UnrealClient.h"
#include "Zombies/Body/MAZombieCharacter.h"

DEFINE_LOG_CATEGORY_STATIC(LogPlayBot, Log, All);

bool UMAPlayBot::ShouldCreateSubsystem(UObject* Outer) const
{
#if UE_BUILD_SHIPPING
	return false;
#else
	const UWorld* World = Cast<UWorld>(Outer);
	FString Dir;
	return World && World->IsGameWorld() && !World->GetMapName().Contains(TEXT("Menu")) && FParse::Param(FCommandLine::Get(), TEXT("MAPlayBot"))
		&& FParse::Value(FCommandLine::Get(), TEXT("MAVerify="), Dir) && Super::ShouldCreateSubsystem(Outer);
#endif
}

TStatId UMAPlayBot::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAPlayBot, STATGROUP_Tickables);
}

void UMAPlayBot::Command(const TCHAR* Text) const
{
	GEngine->Exec(GetWorld(), Text);
}

void UMAPlayBot::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* World = GetWorld();
	AMASurvivorPlayerController* PC = Cast<AMASurvivorPlayerController>(World->GetFirstPlayerController());
	ASurvivorCharacter* Me = PC ? Cast<ASurvivorCharacter>(PC->GetPawn()) : nullptr;
	const UMALoadingScreenSubsystem* Loading = UMALoadingScreenSubsystem::Get(World);
	if (!Me || (Loading && Loading->IsShowing()) || Stage == 3)
	{
		return;
	}
	if (Played == 0.f)
	{
		const TCHAR* Line = FCommandLine::Get();
		FParse::Value(Line, TEXT("MAPlayWarm="), Warm);
		FParse::Value(Line, TEXT("MAPlaySeconds="), Seconds);
		FParse::Value(Line, TEXT("MAPlaySwitch="), SwitchEvery);
		FParse::Value(Line, TEXT("MAPlayNear="), Want);
		ToSwitch = SwitchEvery;
		Command(TEXT("MA.Dev.GodMode 1"));
		UE_LOG(LogPlayBot, Display, TEXT("PLAYBOT start: %.0f s to warm up, %.0f s measured"), Warm, Seconds);
	}
	Played += DeltaTime;
	if (Me != LastPawn.Get())
	{
		if (LastPawn.IsValid())
		{
			++Switches;
			CSV_EVENT_GLOBAL(TEXT("PLAYBOT switched"));
		}
		LastPawn = Me;
		LastRounds = -1;
		bWasReloading = false;
	}

	if ((ToCount -= DeltaTime) <= 0.f)
	{
		ToCount = 0.25f;
		Count(*Me);
	}
	if ((ToSpawn -= DeltaTime) <= 0.f)
	{
		ToSpawn = 3.f;
		if (Near < Want)
		{
			Command(*FString::Printf(TEXT("MA.SpawnZombies %d mix hunt"), Want - Near));
		}
	}
	if ((ToSwitch -= DeltaTime) <= 0.f)
	{
		// The wheel as TAB opens it, one step on; with TAB not held the controller closes it and switches on its next tick.
		ToSwitch = SwitchEvery;
		if (UNightGunsComponent* Gun = Me->FindComponentByClass<UNightGunsComponent>())
		{
			Gun->SetTrigger(false);
			Gun->SetAim(false);
		}
		PC->OpenSwitchMenu();
		PC->StepSwitchChoice(1);
	}
	else
	{
		Fight(*PC, *Me, DeltaTime);
	}

	if (Stage == 0 && Played >= Warm)
	{
		Stage = 1;
		Kills = Switches = Shots = Reloads = 0;
		Command(TEXT("CsvProfile Start"));
		UE_LOG(LogPlayBot, Display, TEXT("PLAYBOT measuring"));
	}
	else if (Stage == 1 && Played >= Warm + Seconds)
	{
		Stage = 2;
		Command(TEXT("CsvProfile Stop"));
		UE_LOG(LogPlayBot, Display, TEXT("PLAYBOT measured: %d zombies killed, %d switches, %d shots, %d reloads, %d zombies near at the end"),
			Kills, Switches, Shots, Reloads, Near);
	}
	else if (Stage == 2)
	{
		// The fight goes on for the pictures, which cost half a second each.
		if (Pictures < 3 && Played >= Warm + Seconds + 3.f + 3.f * Pictures)
		{
			FString Dir;
			FParse::Value(FCommandLine::Get(), TEXT("MAVerify="), Dir);
			FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(Dir.TrimQuotes()) / FString::Printf(TEXT("shot%d.png"), ++Pictures), true, false);
		}
		if (Played >= Warm + Seconds + 14.f)
		{
			Stage = 3;
			UE_LOG(LogPlayBot, Display, TEXT("PLAYBOT end"));
			FPlatformMisc::RequestExit(false);
		}
	}
}

void UMAPlayBot::Count(const APawn& Pawn)
{
	Near = 0;
	for (TActorIterator<AMAZombieCharacter> It(GetWorld()); It; ++It)
	{
		if (!It->IsActivated())
		{
			Alive.Remove(*It);
		}
		else if (It->IsDead())
		{
			Kills += Alive.Remove(*It);
		}
		else
		{
			Alive.Add(*It);
			Near += FVector::Dist(It->GetActorLocation(), Pawn.GetActorLocation()) < 5000.0 ? 1 : 0;
		}
	}
}

void UMAPlayBot::Fight(APlayerController& PC, ASurvivorCharacter& Me, float DeltaTime)
{
	UNightGunsComponent* Gun = Me.FindComponentByClass<UNightGunsComponent>();
	if (!Gun || !Gun->IsLocallyActive() || !PC.PlayerCameraManager)
	{
		return;
	}
	if (!Gun->IsDrawn())
	{
		Gun->SetHolstered(false);
		Gun->SetDrawn(true);
	}
	const FVector Eye = PC.PlayerCameraManager->GetCameraLocation();
	const FVector Here = Me.GetActorLocation();

	// The nearest live zombie in sight; the one aimed at is kept while it lives and can be seen.
	auto Chest = [](const AMAZombieCharacter& Z) { return Z.GetMesh()->GetBoneLocation(TEXT("spine_03")); };
	auto Seen = [&](const AMAZombieCharacter& Z)
	{
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(MAPlayBot), false, &Me);
		return !GetWorld()->LineTraceSingleByChannel(Hit, Eye, Chest(Z), ECC_Visibility, Params) || Hit.GetActor() == &Z;
	};
	AMAZombieCharacter* Z = Target.Get();
	if (!Z || Z->IsDead() || !Z->IsActivated() || !Seen(*Z))
	{
		Z = nullptr;
		double Best = FMath::Square(6000.0);
		for (const TWeakObjectPtr<AMAZombieCharacter>& Each : Alive)
		{
			AMAZombieCharacter* Other = Each.Get();
			const double Far = Other ? FVector::DistSquared(Other->GetActorLocation(), Here) : Best;
			if (Far < Best && !Other->IsDead() && Other->IsActivated() && Seen(*Other))
			{
				Best = Far;
				Z = Other;
			}
		}
		Target = Z;
	}

	const FRotator Now = PC.GetControlRotation();
	Side += DeltaTime;
	const float Way = FMath::Fmod(Side, 6.f) < 3.f ? 1.f : -1.f;
	bool bOn = false;
	if (Z)
	{
		// The camera sits behind the shoulder: its own line is what must meet the chest.
		const FRotator Aim = (Chest(*Z) - Eye).Rotation();
		const FRotator Off = (Aim - PC.PlayerCameraManager->GetCameraRotation()).GetNormalized();
		const float Share = FMath::Min(1.f, DeltaTime * 10.f);
		PC.SetControlRotation(FRotator(Now.Pitch + Off.Pitch * Share, Now.Yaw + Off.Yaw * Share, 0.f));
		bOn = FMath::Abs(Off.Yaw) < 2.f && FMath::Abs(Off.Pitch) < 2.f;
		const FVector Away = (Here - Z->GetActorLocation()).GetSafeNormal2D();
		const bool bClose = FVector::Dist2D(Here, Z->GetActorLocation()) < 500.0;
		Me.AddMovementInput(bClose ? Away : FVector(-Away.Y, Away.X, 0.0) * Way, 1.f);
	}
	else
	{
		PC.SetControlRotation(FRotator(FMath::FInterpTo(FRotator::NormalizeAxis(Now.Pitch), 0.f, DeltaTime, 4.f), Now.Yaw + 90.f * DeltaTime, 0.f));
		Me.AddMovementInput(FRotationMatrix(FRotator(0.f, Now.Yaw, 0.f)).GetUnitAxis(EAxis::X), 1.f);
	}

	const int32 Rounds = Gun->RoundsInGun();
	Shots += LastRounds > Rounds ? LastRounds - Rounds : 0;
	LastRounds = Rounds;
	Reloads += Gun->IsReloading() && !bWasReloading ? 1 : 0;
	bWasReloading = Gun->IsReloading();
	Gun->SetAim(Z != nullptr);
	if (Rounds == 0 && !Gun->IsReloading())
	{
		Gun->SetTrigger(false);
		if (Gun->RoundsInReserve() == 0)
		{
			Gun->Refill();
		}
		else
		{
			Gun->Reload();
		}
		return;
	}
	// Bursts: 0.35 s down, 0.25 s up; a gun that fires one round a pull gets a new pull each time.
	Burst = FMath::Fmod(Burst + DeltaTime, 0.6f);
	Gun->SetTrigger(bOn && !Gun->IsReloading() && Burst < 0.35f);
}
