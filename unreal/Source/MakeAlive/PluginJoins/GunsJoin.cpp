#include "PluginJoins/GunsJoin.h"

#include "Animation/AnimSequence.h"
#include "Engine/World.h"
#include "Game/MAWorldKind.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "NightGunsComponent.h"
#include "Survivor/Camera/MASurvivorCameraComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogGunsJoin, Log, All);

bool UGunsJoin::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return Super::ShouldCreateSubsystem(Outer) && MAWorld::IsPlayable(World);
}

void UGunsJoin::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	APawn* Pawn = Player && Player->IsLocalController() ? Player->GetPawn() : nullptr;
	UNightGunsComponent* Guns = Pawn ? Pawn->FindComponentByClass<UNightGunsComponent>() : nullptr;
	if (!Guns || Joined.Get() == Guns)
	{
		return;
	}
	Joined = Guns;

	const UMAGunsSettings* Settings = GetDefault<UMAGunsSettings>();
	Guns->ReloadClipRifle = Settings->ReloadClipRifle.LoadSynchronous();
	Guns->ReloadClipPistol = Settings->ReloadClipPistol.LoadSynchronous();
	if (!Guns->ReloadClipRifle || !Guns->ReloadClipPistol)
	{
		UE_LOG(LogGunsJoin, Error, TEXT("Reload clips missing (rifle '%s', pistol '%s'): the shoulders stay still while reloading"),
			*Settings->ReloadClipRifle.ToString(), *Settings->ReloadClipPistol.ToString());
	}

	if (UMASurvivorCameraComponent* View = Pawn->FindComponentByClass<UMASurvivorCameraComponent>())
	{
		Guns->CameraKick = [Weak = TWeakObjectPtr<UMASurvivorCameraComponent>(View)](FVector2D Degrees, float Strength)
		{
			if (UMASurvivorCameraComponent* Camera = Weak.Get())
			{
				Camera->AddKick(Degrees, Strength);
			}
		};
	}
	else
	{
		UE_LOG(LogGunsJoin, Error, TEXT("%s has no survivor camera: shots do not kick the view"), *Pawn->GetName());
	}
}
