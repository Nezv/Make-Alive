#include "NightGunsSubsystem.h"

#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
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
#include "AssetCompilingManager.h"
#include "Engine/GameViewportClient.h"
#include "InputKeyEventArgs.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"
#include "GunRules.h"
#include "NightGunFx.h"
#include "NightGunsComponent.h"
#include "NightGunsEvents.h"

using namespace NightGuns;

namespace
{
	APlayerController* FindLocalPlayerController(const UWorld* World)
	{
		if (!World)
		{
			return nullptr;
		}
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (APlayerController* PC = It->Get(); PC && PC->IsLocalController())
			{
				return PC;
			}
		}
		return nullptr;
	}
}

void UNightGunsSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	APlayerController* Player = FindLocalPlayerController(GetWorld());
	APawn* Pawn = Player ? Player->GetPawn() : nullptr;
	if (!Pawn || !Pawn->FindComponentByClass<UCameraComponent>())
	{
		if (Guns)
		{
			Guns->SetLocallyActive(false);
			Guns = nullptr;
		}
		return;
	}
	if (const ACharacter* Char = Cast<ACharacter>(Pawn); Char && (!Char->GetMesh() || !Char->GetMesh()->GetSkeletalMeshAsset()))
	{
		if (Guns && Guns->GetOwner() != Pawn)
		{
			Guns->SetLocallyActive(false);
			Guns = nullptr;
		}
		return;
	}
	if (!Guns || Guns->GetOwner() != Pawn)
	{
		if (Guns && Guns->GetOwner() != Pawn)
		{
			Guns->SetLocallyActive(false);
		}
		Guns = Pawn->FindComponentByClass<UNightGunsComponent>();
		if (!Guns)
		{
			Guns = NewObject<UNightGunsComponent>(Pawn, TEXT("NightGuns"));
			Guns->RegisterComponent();
		}
		Guns->SetLocallyActive(true);
	}
	if (!bPlanned)
	{
		bPlanned = true;
		FString Folder;
		if (FParse::Value(FCommandLine::Get(), TEXT("NightGunsShots="), Folder))
		{
			PlanShots(Folder);
		}
		else if (FParse::Value(FCommandLine::Get(), TEXT("NightGunsPictures="), Folder))
		{
			PlanPictures(Folder);
		}
		else if (FParse::Value(FCommandLine::Get(), TEXT("NightGunsBody="), Folder))
		{
			PlanBody(Folder);
		}
		else if (FParse::Value(FCommandLine::Get(), TEXT("NightGunsReload="), Folder))
		{
			PlanReload(Folder);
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

/** A key or a mouse button, sent the way the window sends it: into the game's viewport, through the input mapping. */
void UNightGunsSubsystem::Key(const FKey& Which, bool bDown)
{
	UGameViewportClient* Client = GetWorld()->GetGameViewport();
	APlayerController* Player = FindLocalPlayerController(GetWorld());
	const FInputKeyEventArgs Args(Client ? Client->Viewport : nullptr, FInputDeviceId::CreateFromInternalId(0), Which,
		bDown ? IE_Pressed : IE_Released, FPlatformTime::Cycles64());
	if (Client) { Client->InputKey(Args); }
	else if (Player) { Player->InputKey(Args); }
}

/** The mouse moving, in counts, as the window sends it. */
void UNightGunsSubsystem::Mouse(float X, float Y)
{
	UGameViewportClient* Client = GetWorld()->GetGameViewport();
	if (!Client) { return; }
	const float Dt = FMath::Max(GetWorld()->GetDeltaSeconds(), 0.001f);
	for (const TPair<FKey, float>& Axis : { TPair<FKey, float>(EKeys::MouseX, X), TPair<FKey, float>(EKeys::MouseY, Y) })
	{
		Client->InputAxis(FInputKeyEventArgs(Client->Viewport, FInputDeviceId::CreateFromInternalId(0), Axis.Key, Axis.Value, Dt, 1, FPlatformTime::Cycles64()));
	}
}

void UNightGunsSubsystem::Stand(const FVector& At, float Yaw, float Pitch)
{
	APlayerController* Player = FindLocalPlayerController(GetWorld());
	ACharacter* Walker = Player ? Cast<ACharacter>(Player->GetPawn()) : nullptr;
	if (!Walker) { return; }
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
				const APlayerController* Player = FindLocalPlayerController(GetWorld());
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
	});
	// Then the real keys and the camera (they take guns and cases from the numbers above, so they come last).
	PlanKeys();
	PlanCamera();
	Do([this]()
	{
		UE_LOG(LogNightGuns, Display, TEXT("CHECK DONE: %d failed of %d"), Failed, Failed + Passed);
		FPlatformMisc::RequestExitWithStatus(false, Failed ? 1 : 0);
	});
}

/** The view from behind (V) at several places against the walls, looking every way: the camera is either back at the
 *  eyes or well out, never in between (inside the head or the body), and never in a wall or behind one. */
void UNightGunsSubsystem::PlanCamera()
{
	static const FVector Spots[3] = { FVector(-330.f, -1500.f, 100.f), FVector(330.f, -1500.f, 100.f), FVector(-330.f, -600.f, 100.f) };
	Do([this]() { Key(EKeys::V, true); Key(EKeys::V, false); });
	Wait(1.5f);
	for (int32 At = 0; At < 3; ++At)
	{
		for (int32 Turn = 0; Turn < 8; ++Turn)
		{
			const float Yaw = Turn * 45.f;
			Do([this, At, Yaw]() { Stand(Spots[At], Yaw, -5.f); });
			Wait(1.4f);
			Do([this, At, Yaw]()
			{
				APawn* Pawn = FindLocalPlayerController(GetWorld())->GetPawn();
				const UCameraComponent* Camera = Pawn->FindComponentByClass<UCameraComponent>();
				const USceneComponent* Arm = Camera->GetAttachParent();
				const FVector Eyes = Arm->GetComponentLocation(), Where = Camera->GetComponentLocation();
				const float Out = FVector::Dist(Eyes, Where);
				FHitResult Hit;
				FCollisionQueryParams Query(SCENE_QUERY_STAT(CameraCheck), false, Pawn);
				const bool bBehindWall = GetWorld()->LineTraceSingleByChannel(Hit, Eyes, Where, ECC_Visibility, Query);
				const bool bInWall = GetWorld()->OverlapBlockingTestByChannel(Where, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(8.f), Query);
				Check(!bBehindWall && !bInWall && (Out < 8.f || Out > 120.f),
					FString::Printf(TEXT("camera at place %d, facing %.0f: %.0f cm from the eyes, %s"), At, Yaw, Out,
						bBehindWall || bInWall ? TEXT("IN A WALL") : Out < 8.f ? TEXT("back at the eyes") : TEXT("out behind, clear")));
			});
		}
	}
	Do([this]() { Key(EKeys::V, true); Key(EKeys::V, false); });
	Wait(1.f);
}

/** Left mouse, right mouse, R, B, the wheel, 1 to 9, W and the mouse: each pressed as the keyboard and mouse send them,
 *  then what the player has in hand, what the gun did and where the body went. The functions behind the keys are
 *  proved above; this proves the keys reach them. */
void UNightGunsSubsystem::PlanKeys()
{
	UNightGunEvents* Events = GetWorld()->GetSubsystem<UNightGunEvents>();
	const FVector Spot(0.f, -1500.f, 100.f);
	static const FKey Digits[9] = { EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine };
	auto Tap = [this](const FKey& Which) { Key(Which, true); Key(Which, false); };
	Do([this, Spot]() { Stand(Spot, 180.f, 0.f); Guns->Refill(); });
	Wait(0.5f);
	for (int32 Id = 0; Id < NumGuns; ++Id)
	{
		const int32 Other = (Id + 4) % NumGuns; // never the one already in hand
		Do([this, Tap, Other]() { Tap(Digits[Other]); });
		Wait(0.9f);
		Do([this, Tap, Id]() { Tap(Digits[Id]); });
		Wait(0.9f);
		Do([this, Id]() { Check(Guns->GunIndex() == Id, FString::Printf(TEXT("key %d: %s in hand"), Id + 1, *Guns->GunName())); });
	}
	// The wheel, one notch each way.
	Do([this, Tap]() { Tap(EKeys::MouseScrollUp); });
	Wait(0.9f);
	Do([this, Tap]() { Check(Guns->GunIndex() == NumGuns - 2, TEXT("wheel up: the one before the last")); Tap(EKeys::MouseScrollDown); });
	Wait(0.9f);
	Do([this]() { Check(Guns->GunIndex() == NumGuns - 1, TEXT("wheel down: back to the last")); });
	// The AK: B, right mouse, left mouse, R.
	TSharedRef<int32> Shots = MakeShared<int32>(0);
	TSharedRef<int32> Rounds = MakeShared<int32>(0);
	TSharedRef<FString> Mode = MakeShared<FString>();
	Do([this, Tap]() { Tap(Digits[3]); });
	Wait(0.9f);
	Do([this, Tap, Mode]() { *Mode = Guns->ModeName(); Tap(EKeys::B); });
	Wait(0.3f);
	Do([this, Tap, Mode]() { Check(Guns->ModeName() != *Mode, FString::Printf(TEXT("key B: %s became %s"), **Mode, *Guns->ModeName())); Tap(EKeys::B); });
	Wait(0.3f);
	Do([this, Events, Shots, Rounds]() { *Shots = Events->Count(ENightGunEvent::Shot); *Rounds = Guns->RoundsInGun(); Key(EKeys::LeftMouseButton, true); });
	Wait(0.12f);
	Do([this, Events, Shots, Rounds]()
	{
		Key(EKeys::LeftMouseButton, false);
		Check(Events->Count(ENightGunEvent::Shot) > *Shots && Guns->RoundsInGun() < *Rounds, FString::Printf(TEXT("left mouse: a shot (%d rounds left of %d)"), Guns->RoundsInGun(), *Rounds));
	});
	Wait(0.5f);
	Do([this]() { Key(EKeys::RightMouseButton, true); });
	Wait(0.9f);
	Do([this]() { Check(Guns->AimAlpha() > 0.95f, FString::Printf(TEXT("right mouse: sights up (%.2f)"), Guns->AimAlpha())); Key(EKeys::RightMouseButton, false); });
	Wait(0.7f);
	Do([this]() { Check(Guns->AimAlpha() < 0.05f, FString::Printf(TEXT("right mouse let go: sights down (%.2f)"), Guns->AimAlpha())); });
	Do([this, Tap]() { Tap(EKeys::R); });
	Wait(0.2f);
	Do([this]() { Check(Guns->IsReloading(), TEXT("key R: reloading")); });
	Wait(3.5f);
	Do([this]() { Check(!Guns->IsReloading() && Guns->RoundsInGun() == Defs[3].Mag, FString::Printf(TEXT("key R: loaded again (%d)"), Guns->RoundsInGun())); });
	// Pick-ups: walk onto a box of ammo and onto a silencer; then X fits it and the shot is the quiet one.
	TSharedRef<int32> Count = MakeShared<int32>(0);
	TSharedRef<int32> Reserve = MakeShared<int32>(0);
	Do([this, Count, Reserve]()
	{
		*Count = Guns->LootCount();
		Check(*Count >= 15, FString::Printf(TEXT("%d pieces lie on the street (8 silencers and 8 boxes, the AS Val takes none)"), *Count));
		*Reserve = Guns->RoundsInReserve();
		for (int32 i = 0; i < Guns->LootCount(); ++i)
		{
			FVector At; bool bSilencer; int32 Index;
			if (Guns->LootInfo(i, At, bSilencer, Index) && !bSilencer && Index == Defs[3].Ammo)
			{
				Stand(At + FVector(0, 0, 100.f), 180.f, 0.f);
				break;
			}
		}
	});
	Wait(0.4f);
	Do([this, Count, Reserve]()
	{
		Check(Guns->LootCount() == *Count - 1 && Guns->RoundsInReserve() > *Reserve, FString::Printf(TEXT("a box of 7.62: reserve %d to %d, %d pieces left"), *Reserve, Guns->RoundsInReserve(), Guns->LootCount()));
		for (int32 i = 0; i < Guns->LootCount(); ++i)
		{
			FVector At; bool bSilencer; int32 Index;
			if (Guns->LootInfo(i, At, bSilencer, Index) && bSilencer && Index == 3)
			{
				Stand(At + FVector(0, 0, 100.f), 180.f, 0.f);
				break;
			}
		}
	});
	Wait(0.4f);
	TSharedRef<int32> Quiet = MakeShared<int32>(0);
	Do([this, Tap, Quiet]()
	{
		Check(Guns->HasSilencer(3) && !Guns->IsSilenced(), TEXT("the AK's silencer is picked up, not yet fitted"));
		Stand(FVector(0.f, -1500.f, 100.f), 180.f, 0.f);
		Tap(EKeys::X);
	});
	Wait(0.3f);
	Do([this, Events, Quiet]()
	{
		Check(Guns->IsSilenced(), TEXT("key X: the silencer is on"));
		*Quiet = Events->Count(ENightGunEvent::Shot);
		Key(EKeys::LeftMouseButton, true);
	});
	Wait(0.12f);
	Do([this, Events, Quiet]()
	{
		Key(EKeys::LeftMouseButton, false);
		Check(Events->Count(ENightGunEvent::Shot) > *Quiet && Guns->FlashLight->Intensity == 0.f && Guns->FlashLeft <= 0.f,
			FString::Printf(TEXT("a silenced shot: no flash (%.1f cd)"), Guns->FlashLight->Intensity));
	});
	Wait(0.3f);
	Do([this, Tap]() { Tap(EKeys::X); });
	Wait(0.3f);
	Do([this]() { Check(!Guns->IsSilenced(), TEXT("key X again: the silencer is off")); });
	// W moves the body and the mouse turns it, through the walker's own mapping.
	TSharedRef<FVector> Start = MakeShared<FVector>();
	TSharedRef<float> Yaw = MakeShared<float>(0.f);
	TSharedRef<float> Free = MakeShared<float>(0.f);
	Do([this, Spot, Start, Yaw]()
	{
		Stand(Spot, 180.f, 0.f);
		APlayerController* Player = FindLocalPlayerController(GetWorld());
		*Start = Player->GetPawn()->GetActorLocation();
		*Yaw = Player->GetControlRotation().Yaw;
		Key(EKeys::W, true);
		Mouse(60.f, 0.f);
	});
	Wait(0.6f);
	Do([this, Start, Yaw, Free]()
	{
		Key(EKeys::W, false);
		APlayerController* Player = FindLocalPlayerController(GetWorld());
		const float Walked = FVector::Dist2D(*Start, Player->GetPawn()->GetActorLocation());
		const float Turned = FMath::Abs(FRotator::NormalizeAxis(Player->GetControlRotation().Yaw - *Yaw));
		Check(Walked > 100.f, FString::Printf(TEXT("key W: walked %.0f cm in 0.6 s"), Walked));
		Check(Turned > 3.f, FString::Printf(TEXT("mouse: turned %.1f degrees for 60 counts"), Turned));
		*Free = Turned;
	});
	Wait(0.3f);
	// Through the T-5000's scope (6 times) the same mouse turns about a sixth as far.
	Do([this, Tap, Spot]() { Stand(Spot, 180.f, 0.f); Tap(Digits[7]); });
	Wait(0.9f);
	Do([this, Yaw]()
	{
		Key(EKeys::RightMouseButton, true);
		*Yaw = FindLocalPlayerController(GetWorld())->GetControlRotation().Yaw;
	});
	Wait(1.2f);
	Do([this, Yaw]() { *Yaw = FindLocalPlayerController(GetWorld())->GetControlRotation().Yaw; Mouse(60.f, 0.f); });
	Wait(0.3f);
	Do([this, Yaw, Free]()
	{
		const float Scoped = FMath::Abs(FRotator::NormalizeAxis(FindLocalPlayerController(GetWorld())->GetControlRotation().Yaw - *Yaw));
		Key(EKeys::RightMouseButton, false);
		Check(Scoped > 0.1f && Scoped < *Free * 0.3f, FString::Printf(TEXT("mouse through the scope: %.2f degrees for 60 counts (%.1f without)"), Scoped, *Free));
	});
	Wait(0.5f);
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

/** F007's pictures: every gun at the hip and aimed, day and night, the flash before and after, the body from behind,
 *  the scope with a silencer, the pick-ups on the street. Named so a sheet can be made of any group. */
void UNightGunsSubsystem::PlanPictures(const FString& Folder)
{
	auto Shoot = [this, Folder](const FString& Name)
	{
		Do([Folder, Name]() { FScreenshotRequest::RequestScreenshot(Folder / Name + TEXT(".png"), true, false); });
		Wait(0.2f);
	};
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
	auto Console = [this](const TCHAR* Command) { Do([this, Command]() { if (APlayerController* PC = FindLocalPlayerController(GetWorld())) { PC->ConsoleCommand(Command); } }); };
	const FVector Street(100.f, -600.f, 100.f), ByWall(-330.f, -1500.f, 100.f);
	Settle();
	Do([this]() { Guns->Seed(7); });
	// The guns, at the hip and aimed, by night and by day.
	for (const bool bDay : { false, true })
	{
		if (bDay) { Console(TEXT("MA.Time noon 0")); Settle(); Wait(2.f); }
		const FString When = bDay ? TEXT("_day") : TEXT("_night");
		for (int32 Id = 0; Id < NumGuns; ++Id)
		{
			const FString Name = GunAnchors[Id].Id;
			Do([this, Id, Street]() { Stand(Street, -98.f, -8.f); Guns->Refill(); Guns->SelectGun(Id); });
			Wait(1.3f);
			Shoot(TEXT("hip_") + Name + When);
			Do([this]() { Guns->SetAim(true); });
			Wait(1.1f);
			Shoot(TEXT("aim_") + Name + When);
			Do([this]() { Guns->SetAim(false); });
			Wait(0.3f);
		}
	}
	Console(TEXT("MA.Time night 0"));
	Wait(4.f);
	// The flash, last night's and now: the same shots, close to a wall.
	for (const bool bOld : { true, false })
	{
		Console(bOld ? TEXT("ng.FlashOld 1") : TEXT("ng.FlashOld 0"));
		Do([this, ByWall]() { Stand(ByWall, 215.f, -4.f); Guns->Seed(11); Guns->Refill(); Guns->SelectGun(3); });
		Wait(2.f);
		Film(bOld ? TEXT("flash_before") : TEXT("flash_after"), 2.5f, [this](int32 N)
		{
			if (N == 6 || N == 30 || N == 50) { Guns->SetTrigger(true); }
			if (N == 18 || N == 33 || N == 53) { Guns->SetTrigger(false); }
		});
		Do([this, ByWall]() { Guns->SelectGun(6); Stand(ByWall, 215.f, -4.f); });
		Wait(2.f);
		Do([this]() { Guns->SetTrigger(true); });
		Shoot(bOld ? TEXT("flash_before_spas12") : TEXT("flash_after_spas12"));
		Do([this]() { Guns->SetTrigger(false); });
		Wait(1.f);
	}
	// From behind: the body with the gun, each gun at the hip, and firing.
	Do([this, Street]() { Key(EKeys::V, true); Key(EKeys::V, false); Stand(Street, -98.f, -4.f); Guns->Refill(); });
	Wait(1.5f);
	for (const int32 Id : { 0, 1, 3, 5, 6, 7 })
	{
		const FString Name = GunAnchors[Id].Id;
		Do([this, Id, Street]() { Stand(Street, -98.f, -4.f); Guns->SelectGun(Id); });
		Wait(1.3f);
		Shoot(TEXT("behind_") + Name);
	}
	Do([this, Street]() { Stand(Street, -75.f, -4.f); Guns->SelectGun(3); });
	Wait(1.3f);
	Shoot(TEXT("behind_ak47_corner"));
	Do([this]() { Guns->SetTrigger(true); });
	Shoot(TEXT("behind_ak47_firing"));
	Do([this]() { Guns->SetTrigger(false); Guns->SetAim(true); });
	Wait(1.f);
	Shoot(TEXT("behind_ak47_aimed"));
	Do([this]() { Guns->SetAim(false); });
	Do([this, Street]() { Key(EKeys::V, true); Key(EKeys::V, false); Stand(Street, -98.f, -8.f); });
	Wait(1.5f);
	// The scopes, and silencers.
	Do([this]() { Guns->GiveSilencer(7); Guns->GiveSilencer(8); Guns->GiveSilencer(3); Guns->GiveSilencer(0); Guns->SelectGun(7); });
	Wait(1.3f);
	Do([this]() { Guns->SetAim(true); });
	Wait(1.5f);
	Shoot(TEXT("scoped_t5000"));
	Do([this]() { Guns->SetAim(false); Key(EKeys::X, true); Key(EKeys::X, false); });
	Wait(1.f);
	Shoot(TEXT("silencer_t5000_hip"));
	Do([this]() { Guns->SetAim(true); });
	Wait(1.5f);
	Shoot(TEXT("scoped_t5000_silencer"));
	Do([this]() { Guns->SetAim(false); Guns->SelectGun(8); });
	Wait(1.3f);
	Do([this]() { Guns->SetAim(true); });
	Wait(1.5f);
	Shoot(TEXT("scoped_dragunov"));
	Do([this]() { Guns->SetAim(false); Guns->SelectGun(3); });
	Wait(1.3f);
	Do([this]() { Key(EKeys::X, true); Key(EKeys::X, false); });
	Wait(0.8f);
	Shoot(TEXT("silencer_ak47_hip"));
	Do([this]() { Guns->SetTrigger(true); });
	Shoot(TEXT("silencer_ak47_firing"));
	Do([this]() { Guns->SetTrigger(false); Guns->SelectGun(0); });
	Wait(1.3f);
	Do([this]() { Key(EKeys::X, true); Key(EKeys::X, false); });
	Wait(0.8f);
	Shoot(TEXT("silencer_p19_hip"));
	// The pieces on the street.
	Do([this]() { Stand(FVector(0.f, 320.f, 100.f), -90.f, -22.f); Guns->SelectGun(3); });
	Wait(1.3f);
	Shoot(TEXT("loot_on_the_street"));
	Do([]()
	{
		UE_LOG(LogNightGuns, Display, TEXT("SHOT DONE"));
		FPlatformMisc::RequestExit(false);
	});
}

/** The body in the guns' hands, from the eyes and from behind, day and night: pictures to look at. */
void UNightGunsSubsystem::PlanBody(const FString& Folder)
{
	auto Shoot = [this, Folder](const FString& Name)
	{
		Do([Folder, Name]() { FScreenshotRequest::RequestScreenshot(Folder / Name + TEXT(".png"), true, false); });
		Wait(0.2f);
	};
	const FVector Street(100.f, -600.f, 100.f);
	Settle();
	Do([this]() { Guns->Seed(7); if (APlayerController* PC = FindLocalPlayerController(GetWorld())) { PC->ConsoleCommand(TEXT("MA.Time noon 0")); } });
	Wait(4.f);
	for (const int32 Id : { 0, 3, 6, 7 })
	{
		const FString Name = GunAnchors[Id].Id;
		Do([this, Id, Street]() { Stand(Street, -98.f, -12.f); Guns->Refill(); Guns->SelectGun(Id); });
		Wait(1.2f);
		Shoot(TEXT("fp_hip_") + Name);
		Do([this]() { Guns->SetAim(true); });
		Wait(1.f);
		Shoot(TEXT("fp_aim_") + Name);
		Do([this]() { Guns->SetAim(false); });
		Wait(0.3f);
	}
	// The ak's reload, from the eyes: three frames.
	Do([this, Street]() { Stand(Street, -98.f, -12.f); Guns->SelectGun(3); });
	Wait(1.2f);
	Do([this]() { Guns->Reload(); });
	Wait(0.7f);
	Shoot(TEXT("fp_reload_a"));
	Wait(0.5f);
	Shoot(TEXT("fp_reload_b"));
	Wait(0.6f);
	Shoot(TEXT("fp_reload_c"));
	Wait(1.5f);
	// From behind (V): the body and the gun, each gun, a few views.
	Do([this]() { Key(EKeys::V, true); Key(EKeys::V, false); });
	Wait(1.2f);
	for (const int32 Id : { 0, 3, 6, 7 })
	{
		const FString Name = GunAnchors[Id].Id;
		Do([this, Id, Street]() { Stand(Street, -98.f, -4.f); Guns->Refill(); Guns->SelectGun(Id); });
		Wait(1.2f);
		Shoot(TEXT("tp_hip_") + Name);
		Do([this]() { Guns->SetAim(true); });
		Wait(1.f);
		Shoot(TEXT("tp_aim_") + Name);
		Do([this]() { Guns->SetAim(false); });
		Wait(0.3f);
	}
	Do([this, Street]() { Stand(Street, -60.f, -4.f); Guns->SelectGun(3); });
	Wait(1.2f);
	Shoot(TEXT("tp_side_ak47"));
	Do([this, Street]() { Stand(Street, -98.f, -45.f); });
	Wait(0.8f);
	Shoot(TEXT("tp_down_ak47"));
	Do([]()
	{
		UE_LOG(LogNightGuns, Display, TEXT("SHOT DONE"));
		FPlatformMisc::RequestExit(false);
	});
}

/** Waits until no shader, texture, mesh or animation is still being prepared (the "Preparing..." text of the engine
 *  is gone), and then a little longer for the sky and the exposure. */
void UNightGunsSubsystem::Settle()
{
	TSharedRef<float> Quiet = MakeShared<float>(0.f);
	Then([this, Quiet](float T)
	{
		const bool bBusy = (GShaderCompilingManager && GShaderCompilingManager->IsCompiling())
			|| FAssetCompilingManager::Get().GetNumRemainingAssets() > 0;
		*Quiet = bBusy ? 0.f : *Quiet + GetWorld()->GetDeltaSeconds();
		if (T > 300.f)
		{
			UE_LOG(LogNightGuns, Warning, TEXT("SHOT the shaders did not settle in 300 s: going on"));
			return true;
		}
		return *Quiet > 6.f && T > 12.f;
	});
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

	Settle(); // shaders and the sky settle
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
