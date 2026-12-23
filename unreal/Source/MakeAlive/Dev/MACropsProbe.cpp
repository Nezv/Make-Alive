// P369: what the crop pictures need (tools/P369_Fields_WaveOne/views.py puts these in a view's "cmd"):
//   MA.Crops.Zombie <x> <z> <yaw>   one zombie stood still at (x, z) city metres, facing yaw
//   MA.Crops.Crouch <0|1>           the survivor crouches or stands. The game has no crouch pose yet (only the capsule
//                                   shrinks), so the figure is also let down to the crouched capsule's height
//   MA.Crops.Fps <seconds>          logs the frame rate and the memory over that long

#include "City/Runtime/MACityCrops.h"
#include "Containers/Ticker.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMemory.h"
#include "Kismet/GameplayStatics.h"
#include "RHI.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Components/CapsuleComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogCropsProbe, Log, All);

#if !UE_BUILD_SHIPPING
namespace
{
	TWeakObjectPtr<AMAZombieCharacter> GStander;

	void Hold(UWorld* World, FVector2D At, float Yaw)
	{
		// a fresh one every time: one left standing far off goes back to the pool and is then moved by others
		if (AMAZombieCharacter* Old = GStander.Get())
		{
			Old->SetActorLocation(Old->GetActorLocation() - FVector(0, 0, 3000), false, nullptr, ETeleportType::TeleportPhysics);
			GStander.Reset();
		}
		TSet<AMAZombieCharacter*> Before;
		for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
		{
			if (It->IsActivated())
			{
				Before.Add(*It);
			}
		}
		GEngine->Exec(World, TEXT("MA.SpawnZombies 1 shambler"));
		for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
		{
			if (It->IsActivated() && !Before.Contains(*It))
			{
				GStander = *It;
				break;
			}
		}
		if (!GStander.IsValid())
		{
			UE_LOG(LogCropsProbe, Error, TEXT("CROPSPROBE no zombie to stand"));
			return;
		}
		// for two seconds it is put back every frame and let animate, then time stops for it where it stands
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda(
			[Zombie = GStander, At, Yaw, Left = 2.f](float Delta) mutable
		{
			AMAZombieCharacter* Z = Zombie.Get();
			if (!Z)
			{
				return false;
			}
			Left -= Delta;
			FHitResult Hit;
			FCollisionQueryParams Query(SCENE_QUERY_STAT(MACropsProbe), false, Z);
			const FVector Above(At.X * 100.0, At.Y * 100.0, 400.0);
			const bool bHit = Z->GetWorld()->LineTraceSingleByChannel(Hit, Above, Above - FVector(0, 0, 1000), ECC_Visibility, Query);
			const float Half = Z->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
			Z->CustomTimeDilation = Left > 0.f ? 0.3f : 0.f;
			Z->SetActorLocationAndRotation(FVector(Above.X, Above.Y, (bHit ? Hit.Location.Z : 0.0) + Half + 2.0), FRotator(0.0, Yaw, 0.0),
				false, nullptr, ETeleportType::TeleportPhysics);
			Z->GetCharacterMovement()->StopMovementImmediately();
			if (Left > -1.f)
			{
				return true;
			}
			UE_LOG(LogCropsProbe, Display, TEXT("CROPSPROBE zombie at (%.1f, %.1f, %.2f) half height %.0f cm"), Z->GetActorLocation().X / 100.0,
				Z->GetActorLocation().Y / 100.0, Z->GetActorLocation().Z / 100.0, Half);
			return false;
		}));
	}

	FAutoConsoleCommandWithWorldAndArgs ZombieCommand(TEXT("MA.Crops.Zombie"), TEXT("MA.Crops.Zombie <x> <z> <yaw>: one zombie stood still there"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (World && Args.Num() >= 2)
		{
			Hold(World, FVector2D(FCString::Atod(*Args[0]), FCString::Atod(*Args[1])), Args.Num() > 2 ? FCString::Atof(*Args[2]) : 0.f);
		}
	}));

	FAutoConsoleCommandWithWorldAndArgs CrouchCommand(TEXT("MA.Crops.Crouch"), TEXT("MA.Crops.Crouch <0|1>"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		ASurvivorCharacter* Survivor = World ? Cast<ASurvivorCharacter>(UGameplayStatics::GetPlayerPawn(World, 0)) : nullptr;
		if (!Survivor)
		{
			return;
		}
		const bool bDown = Args.Num() == 0 || FCString::Atoi(*Args[0]) != 0;
		if (bDown)
		{
			Survivor->Crouch();
		}
		else
		{
			Survivor->UnCrouch();
		}
		// after the movement component has resized the capsule
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda(
			[Weak = TWeakObjectPtr<ASurvivorCharacter>(Survivor), bDown](float)
		{
			if (ASurvivorCharacter* Who = Weak.Get())
			{
				const ASurvivorCharacter* Default = Who->GetClass()->GetDefaultObject<ASurvivorCharacter>();
				const float Stands = Default->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
				const float Now = Who->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
				FVector At = Who->GetMesh()->GetRelativeLocation();
				// feet on the ground is -Now; crouched, the standing figure goes down by the height the capsule lost
				At.Z = -Now - (bDown ? 2.f * (Stands - Who->GetCharacterMovement()->GetCrouchedHalfHeight()) : 0.f);
				Who->GetMesh()->SetRelativeLocation(At);
				UE_LOG(LogCropsProbe, Display, TEXT("CROPSPROBE survivor crouched=%d figure top %.0f cm"), Who->IsCrouched() ? 1 : 0,
					2.f * (bDown ? Who->GetCharacterMovement()->GetCrouchedHalfHeight() : Stands));
			}
			return false;
		}), 0.6f);
		UE_LOG(LogCropsProbe, Display, TEXT("CROPSPROBE crouch %s, sight scale here %.2f standing, %.2f crouched"),
			Args.Num() ? *Args[0] : TEXT("1"), AMACityCrops::StealthScale(World, Survivor->GetActorLocation(), false),
			AMACityCrops::StealthScale(World, Survivor->GetActorLocation(), true));
	}));

	FAutoConsoleCommandWithWorldAndArgs FpsCommand(TEXT("MA.Crops.Fps"), TEXT("MA.Crops.Fps <seconds>: the frame rate and memory"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		const float Seconds = Args.Num() ? FCString::Atof(*Args[0]) : 3.f;
		// a second is let go by first: a teleport streams and compiles
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda(
			[Wait = 1.5f, Took = 0.f, Frames = 0, Seconds](float Delta) mutable
		{
			if (Wait > 0.f)
			{
				Wait -= Delta;
				return true;
			}
			Took += Delta;
			++Frames;
			if (Took < Seconds)
			{
				return true;
			}
			const FPlatformMemoryStats Memory = FPlatformMemory::GetStats();
			FTextureMemoryStats Video;
			RHIGetTextureMemoryStats(Video);
			UE_LOG(LogCropsProbe, Display,
				TEXT("CROPSPROBE fps=%.1f frames=%d ram=%llu MB peak=%llu MB video_card=%lld MB textures=%lld MB"), Frames / Took, Frames,
				Memory.UsedPhysical >> 20, Memory.PeakUsedPhysical >> 20, Video.DedicatedVideoMemory >> 20,
				static_cast<int64>(Video.StreamingMemorySize + Video.NonStreamingMemorySize) >> 20);
			return false;
		}));
	}));
}
#endif
