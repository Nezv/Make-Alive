#include "Dev/MACombatProbe.h"
#include "Camera/CameraComponent.h"
#include "City/Runtime/MACityLoader.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GunSoundSubsystem.h"
#include "Misc/CommandLine.h"
#include "NightGunsComponent.h"
#include "RenderTimer.h"
#include "RHI.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAZombieCharacter.h"

bool UMACombatProbe::ShouldCreateSubsystem(UObject* Outer) const
{
#if UE_BUILD_SHIPPING
	return false;
#else
	const UWorld* World = Cast<UWorld>(Outer);
	FString Dir;
	return World && World->IsGameWorld() && World->GetName().EndsWith(TEXT("RuntimeCity"))
		&& FParse::Param(FCommandLine::Get(), TEXT("MACombatProbe"))
		&& FParse::Value(FCommandLine::Get(), TEXT("MAVerify="), Dir) && Super::ShouldCreateSubsystem(Outer);
#endif
}

TStatId UMACombatProbe::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMACombatProbe, STATGROUP_Tickables);
}

void UMACombatProbe::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* World = GetWorld();
	const auto* Loader = UMACityLoaderSubsystem::Get(World);
	if (!Loader || !Loader->IsDone()) return;

	const double Now = FPlatformTime::Seconds();
	if (PreviousTime > 0.0)
	{
		UE_LOG(LogTemp, Log, TEXT("MAFRAME wall=%.2f game=%.2f render=%.2f gpu=%.2f"),
			(Now - PreviousTime) * 1000, FPlatformTime::ToMilliseconds(GGameThreadTime),
			FPlatformTime::ToMilliseconds(GRenderThreadTime), FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
	}
	PreviousTime = Now;
	if (bFinished) return;
	APlayerController* PC = World->GetFirstPlayerController();
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	auto* Gun = Pawn ? Pawn->FindComponentByClass<UNightGunsComponent>() : nullptr;
	auto* Eye = Pawn ? Pawn->FindComponentByClass<UCameraComponent>() : nullptr;
	if (!Gun || !Gun->IsLocallyActive() || !Eye || Pawn->CustomTimeDilation <= 0.f) return;

	// Match NightGuns' clamped draw clock and wait for the equip animation.
	if (Frames == 1 && (DrawSeconds += FMath::Min(DeltaTime, 0.05f)) < 1.5f) return;
	if (++Frames == 1)
	{
		Gun->SelectGun(7); // T5000, lethal torso hit without relying on pellet count
		Gun->SetAim(true);
		if (auto* Audio = World->GetSubsystem<UGunSoundSubsystem>())
		{
			Audio->OnGunSound.AddWeakLambda(this, [this](UAudioComponent* C, FName Wave, const FVector&)
			{
				if (C && C->IsPlaying() && Wave.ToString().Contains(TEXT("t5000_shot")))
				{
					bShotPlaying = true;
					UE_LOG(LogTemp, Display, TEXT("MACOMBAT playing %s"), *Wave.ToString());
				}
			});
		}
	}
	if (Frames == 2)
	{
		auto* Mesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Authored/Characters/SlowWalker/SK_SlowWalker.SK_SlowWalker"));
		const FVector Dir = Eye->GetForwardVector();
		const FTransform At((-Dir).Rotation(), Eye->GetComponentLocation() + Dir * 500 - FVector(0, 0, 35));
		auto* Z = Mesh ? World->SpawnActorDeferred<AMAZombieCharacter>(AMAZombieCharacter::StaticClass(), At,
			nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn) : nullptr;
		if (!Z) { bFinished = true; return; }
		Z->AutoPossessAI = EAutoPossessAI::Disabled;
		Z->GetMesh()->SetSkeletalMesh(Mesh);
		Z->FinishSpawning(At);
		FMAZombieSpawnSpec Spec;
		Spec.Archetype = EMAZombieClass::Shambler;
		Z->ActivateFromPool(Spec);
		Target = Z;
		Ammo = Gun->RoundsInGun();
		UE_LOG(LogTemp, Display, TEXT("MACOMBAT start gun=%s rounds=%d health=%.1f"), *Gun->GunId().ToString(), Ammo, Z->GetAttributes()->GetHealth());
	}
	if (Frames == 8 && Target.IsValid())
	{
		auto* Z = Target.Get();
		const FVector Aim = Eye->GetComponentLocation() + Eye->GetForwardVector() * 500;
		Z->SetActorLocation(Z->GetActorLocation() + Aim - Z->GetMesh()->GetBoneLocation(TEXT("spine_03")), false, nullptr, ETeleportType::TeleportPhysics);
		Gun->SetTrigger(true);
	}
	if (Frames == 9) Gun->SetTrigger(false);
	if (Frames >= 13)
	{
		Gun->SetAim(false);
		const bool bDead = Target.IsValid() && Target->IsDead();
		const int32 Spent = Ammo - Gun->RoundsInGun();
		UE_LOG(LogTemp, Display, TEXT("MACOMBAT %s spent=%d dead=%d shot_playing=%d"),
			bDead && Spent == 1 && bShotPlaying ? TEXT("PASS") : TEXT("FAIL"), Spent, bDead, bShotPlaying);
		if (Target.IsValid()) Target->Destroy();
		bFinished = true;
	}
}
