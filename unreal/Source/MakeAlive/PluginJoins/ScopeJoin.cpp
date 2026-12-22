#include "PluginJoins/ScopeJoin.h"

#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Game/MAWorldKind.h"
#include "EnhancedPlayerInput.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MALightingRig.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "NightGunsComponent.h"
#include "RHI.h"
#include "RenderTimer.h"
#include "ScopeComponent.h"
#include "ScopeLookModifier.h"
#include "Survivor/Camera/MASurvivorCameraComponent.h"
#include "UnrealClient.h"
#include "EngineUtils.h"

DEFINE_LOG_CATEGORY_STATIC(LogScopeJoin, Log, All);

namespace
{
	constexpr int32 T5000 = 7, Dragunov = 8; // places in the guns' order (assets/guns/guns.json)

	// Street data is metres, Y up, running to -Z; here (x, z, y) * 100. The player starts at (0, 320).
	const FVector Spawn(0, 320, 100);
	const FVector ManFar(120, -4300, 130);     // a figure 46 m off
	const FVector ManNear(-170, -2700, 130);   // and one 30 m off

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

	void Set(const TCHAR* Name, float Value)
	{
		if (IConsoleVariable* Variable = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			Variable->Set(Value, ECVF_SetByConsole);
		}
	}

	AStaticMeshActor* Shape(UWorld* World, const TCHAR* Mesh, const FVector& At, const FVector& Scale, const FLinearColor& Colour)
	{
		AStaticMeshActor* Actor = World->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator);
		UStaticMeshComponent* Part = Actor->GetStaticMeshComponent();
		Part->SetMobility(EComponentMobility::Movable);
		Part->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Mesh));
		Actor->SetActorScale3D(Scale);
		if (UMaterialInstanceDynamic* Paint = Part->CreateAndSetMaterialInstanceDynamic(0))
		{
			Paint->SetVectorParameterValue(TEXT("Color"), Colour);
		}
		return Actor;
	}

	void Figure(UWorld* World, const FVector& At)
	{
		const FLinearColor Coat(0.35f, 0.09f, 0.04f), Skin(0.45f, 0.3f, 0.2f), Dark(0.03f, 0.04f, 0.06f);
		Shape(World, TEXT("/Engine/BasicShapes/Cylinder"), FVector(At.X, At.Y, 45), FVector(0.3, 0.3, 0.9), Dark);
		Shape(World, TEXT("/Engine/BasicShapes/Cylinder"), FVector(At.X, At.Y, 122), FVector(0.45, 0.3, 0.66), Coat);
		Shape(World, TEXT("/Engine/BasicShapes/Sphere"), FVector(At.X, At.Y, 169), FVector(0.25), Skin);
	}
}

bool UScopeJoin::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return MAWorld::IsPlayable(World);
}

void UScopeJoin::Join(APawn* Pawn, UNightGunsComponent* NewGuns)
{
	if (Scope && Scope->GetOwner() != Pawn)
	{
		Scope->BeforeTick = nullptr;
		Scope->SetAimAlpha(0.f);
		Scope->SetGun(NAME_None, nullptr);
		Scope->SetComponentTickEnabled(false);
	}
	Guns = NewGuns;
	Scope = Pawn->FindComponentByClass<UScopeComponent>();
	if (!Scope)
	{
		Scope = NewObject<UScopeComponent>(Pawn, TEXT("Scope"));
		Scope->RegisterComponent();
	}
	Scope->SetComponentTickEnabled(true);
	Guns->bFlatScope = false; // the real picture replaces the flat stand-in
	GunNow = NAME_None;
	Scope->BeforeTick = [this](UScopeComponent& Each) { Feed(Each); };
	if (!bBound)
	{
		if (UNightGunEvents* Events = GetWorld()->GetSubsystem<UNightGunEvents>())
		{
			Events->OnGunEvent.AddDynamic(this, &UScopeJoin::Heard);
			bBound = true;
		}
	}
	for (TActorIterator<AMALightingRig> Each(GetWorld()); Each; ++Each)
	{
		Rig = *Each;
	}
	UE_LOG(LogScopeJoin, Display, TEXT("SCOPE joined: scope on %s, the guns' flat scope off"), *Pawn->GetName());
}

/** Before the scope reads anything, every frame: the gun, the glass's place, the raise. */
void UScopeJoin::Feed(UScopeComponent& Each)
{
	const APawn* OwnerPawn = Cast<APawn>(Each.GetOwner());
	if (!Guns || !OwnerPawn || !OwnerPawn->IsLocallyControlled())
	{
		Each.SetAimAlpha(0.f);
		return;
	}
	const FName Id = Guns->GunId();
	if (Id != GunNow)
	{
		GunNow = Id;
		Each.SetGun(Id, nullptr);
	}
	// Seen from behind (P364: the camera tags its survivor; a wall may hold it close) there is no scope.
	const UCameraComponent* Eyes = Each.GetOwner()->FindComponentByClass<UCameraComponent>();
	const USceneComponent* Parent = Eyes ? Eyes->GetAttachParent() : nullptr;
	bBehind = OwnerPawn->ActorHasTag(TEXT("SeenFromBehind"))
		|| (Parent && FVector::Dist(Eyes->GetComponentLocation(), Parent->GetComponentLocation()) > 60.f);
	Each.NakedFov = bBehind ? 0.f : GetDefault<UMACameraSettings>()->FirstPersonFov; // the view around the eyepiece stays at it
	FTransform Lens;
	if (Guns->ScopeLens(Lens))
	{
		Each.SetLensWorld(Lens.GetLocation());
	}
	// The scope does the T-5000's bolt break itself: it is given the plain raise. A reload takes the sights down.
	Each.SetAimAlpha(bBehind || Guns->IsReloading() ? 0.f : Guns->AimAlpha());
	Each.SetReticleLight(Rig ? Rig->GetNightAmount() : 0.f);
}

void UScopeJoin::Heard(const FNightGunEvent& Event)
{
	if (Scope && Event.Type == ENightGunEvent::Shot && (Event.GunId == TEXT("t5000") || Event.GunId == TEXT("dragunov")))
	{
		Scope->NotifyShot();
	}
}

void UScopeJoin::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	APlayerController* Player = FindLocalPlayerController(GetWorld());
	APawn* Pawn = Player ? Player->GetPawn() : nullptr;
	if (!Pawn)
	{
		if (Scope)
		{
			Scope->BeforeTick = nullptr;
			Scope->SetAimAlpha(0.f);
			Scope->SetGun(NAME_None, nullptr);
			Scope->SetComponentTickEnabled(false);
			Scope = nullptr;
		}
		Guns = nullptr;
		return;
	}
	UNightGunsComponent* Found = Pawn->FindComponentByClass<UNightGunsComponent>();
	if (!Found)
	{
		return; // the guns' subsystem gives the pawn its guns on its own tick
	}
	if (!Guns || Guns != Found || !Scope || Scope->GetOwner() != Pawn)
	{
		Join(Pawn, Found);
	}

	// The test runs.
	FString Folder;
	const bool bShots = FParse::Value(FCommandLine::Get(), TEXT("ScopeShots="), Folder);
	const bool bBench = FParse::Param(FCommandLine::Get(), TEXT("ScopeBench"));
	if (!bShots && !bBench)
	{
		return;
	}
	if (!bPlanned)
	{
		if (++Waited < 120)
		{
			return;
		}
		bPlanned = true;
		Plan(Folder, bBench);
	}
	if (Index >= Steps.Num())
	{
		return;
	}
	FStep& Now = Steps[Index];
	if (Frame == 0 && Now.Begin)
	{
		Now.Begin();
	}
	if (Now.Each)
	{
		Now.Each(Frame);
	}
	if (++Frame >= Now.Frames)
	{
		Frame = 0;
		if (++Index >= Steps.Num())
		{
			UE_LOG(LogScopeJoin, Display, TEXT("SCOPE done"));
			FPlatformMisc::RequestExit(false);
		}
	}
}

void UScopeJoin::Stand()
{
	APlayerController* Player = FindLocalPlayerController(GetWorld());
	if (ACharacter* Walker = Player ? Cast<ACharacter>(Player->GetPawn()) : nullptr)
	{
		Walker->SetActorLocation(Spawn, false, nullptr, ETeleportType::TeleportPhysics);
		Walker->GetCharacterMovement()->StopMovementImmediately();
	}
}

void UScopeJoin::Look(const FVector& At)
{
	APlayerController* Player = FindLocalPlayerController(GetWorld());
	if (Player && Player->GetPawn())
	{
		const UCameraComponent* Eyes = Player->GetPawn()->FindComponentByClass<UCameraComponent>();
		Player->SetControlRotation((At - Eyes->GetComponentLocation()).Rotation());
	}
}

void UScopeJoin::Take(int32 GunIndex, float Aimed)
{
	Guns->Refill();
	if (GunIndex >= 0)
	{
		Guns->SelectGun(GunIndex);
	}
	Guns->SetAim(Aimed > 0.5f);
}

void UScopeJoin::Time(bool bNight)
{
	if (Rig)
	{
		Rig->SetTime(bNight ? EMATime::Night : EMATime::Noon, 0.f);
	}
}

void UScopeJoin::Still(const FString& Folder, const FString& Name, TFunction<void()> Setup, int32 Settle)
{
	Step(Settle, MoveTemp(Setup));
	const FString File = Folder / (Name + TEXT(".png"));
	Step(4, [this, File, Name]()
	{
		FScreenshotRequest::RequestScreenshot(File, false, false);
		UE_LOG(LogScopeJoin, Display, TEXT("SCOPE shot %s: look x%.4f, second camera %.2f deg at %d px, shown %.2f"), *Name,
			Scope->GetLookScale(), Scope->GetCaptureFov(), Scope->GetCaptureSize(), Scope->GetShown());
	});
}

void UScopeJoin::Plan(const FString& Folder, bool bBench)
{
	UWorld* World = GetWorld();
	Figure(World, ManFar);
	Figure(World, ManNear);
	Set(TEXT("t.MaxFPS"), 0);
	Set(TEXT("r.VSync"), 0);
	auto Quality = [](int32 Value) { Set(TEXT("ma.Scope.Quality"), Value); };

	// The eyepiece's shader compiles on first use (until then Unreal draws its placeholder): aim once, long, first.
	Step(900, [this, Quality]() { Quality(ScopeQuality::Medium); Stand(); Time(false); Take(T5000, 1.f); Look(ManFar); });

	if (bBench)
	{
		struct FMode { const TCHAR* Name; int32 Gun; float Aimed; int32 Quality; float MainView; };
		static const FMode Modes[] = {
			{ TEXT("hip"), T5000, 0.f, ScopeQuality::Medium, 0.f },
			{ TEXT("t5000_zoom"), T5000, 1.f, ScopeQuality::Zoom, 0.f },
			{ TEXT("t5000_low"), T5000, 1.f, ScopeQuality::Low, 0.f },
			{ TEXT("t5000_medium"), T5000, 1.f, ScopeQuality::Medium, 0.f },
			{ TEXT("t5000_high"), T5000, 1.f, ScopeQuality::High, 0.f },
			{ TEXT("t5000_medium_main50"), T5000, 1.f, ScopeQuality::Medium, 50.f },
			{ TEXT("dragunov_medium"), Dragunov, 1.f, ScopeQuality::Medium, 0.f },
		};
		// Three rounds, interleaved: other work on this PC then falls on every mode alike.
		for (int32 Round = 0; Round < 3; ++Round)
		{
			for (const FMode& Mode : Modes)
			{
				Step(100, [this, &Mode, Quality]()
				{
					Quality(Mode.Quality);
					Set(TEXT("ma.Scope.MainViewPercent"), Mode.MainView);
					Take(Mode.Gun, Mode.Aimed);
					Look(ManFar);
				});
				Step(200, [this]() { Gpu.Reset(); Whole.Reset(); Game.Reset(); Render.Reset(); Last = FPlatformTime::Seconds(); },
					[this, &Mode, Round](int32 F)
				{
					const double Now = FPlatformTime::Seconds();
					if (F > 0)
					{
						Whole.Add(float((Now - Last) * 1000.0));
						Gpu.Add(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
						Game.Add(FPlatformTime::ToMilliseconds(GGameThreadTime));
						Render.Add(FPlatformTime::ToMilliseconds(GRenderThreadTime));
					}
					Last = Now;
					if (F == 199)
					{
						auto Middle = [](TArray<float>& All) { All.Sort(); return All[All.Num() / 2]; };
						UE_LOG(LogScopeJoin, Display, TEXT("SCOPE bench %s round %d gpu %.2f frame %.2f game %.2f render %.2f size %d"),
							Mode.Name, Round, Middle(Gpu), Middle(Whole), Middle(Game), Middle(Render),
							Scope->GetCaptureFov() > 0.f ? Scope->GetCaptureSize() : 0);
					}
				});
			}
		}
		return;
	}

	Step(60, [this]() { Take(Dragunov, 1.f); Look(ManNear); });
	Step(60, [this]() { Take(T5000, 0.f); });
	// By day, then by night: each rifle at the hip, in the raise and aimed.
	for (const bool bNight : { false, true })
	{
		const FString When = bNight ? TEXT("night_") : TEXT("day_");
		Step(150, [this, bNight]() { Time(bNight); });
		for (const int32 Gun : { T5000, Dragunov })
		{
			const FString Id = Gun == T5000 ? TEXT("t5000") : TEXT("dragunov");
			const FVector At = Gun == T5000 ? ManFar : ManNear;
			Still(Folder, When + Id + TEXT("_hip"), [this, Gun, At]() { Take(Gun, 0.f); Look(At); }, 90);
			Still(Folder, When + Id + TEXT("_aimed"), [this, Gun, At]() { Take(Gun, 1.f); Look(At); }, 150);
			Step(60, [this, Gun]() { Take(Gun, 0.f); });
		}
	}

	// What the slow mouse does: the walker's own input modifier, given 100 counts, for each rifle and at the hip.
	for (const int32 Gun : { T5000, Dragunov, 3 })
	{
		Step(90, [this, Gun]() { Take(Gun, Gun == 3 ? 0.f : 1.f); });
		Step(1, [this, Gun]()
		{
			UScopeLookModifier* Slow = NewObject<UScopeLookModifier>(this);
			if (const APlayerController* Player = FindLocalPlayerController(GetWorld()))
			{
				const UEnhancedPlayerInput* Input = Cast<UEnhancedPlayerInput>(Player->PlayerInput);
				const FInputActionValue Out = static_cast<UInputModifier*>(Slow)->ModifyRaw(Input, FInputActionValue(FVector2D(100, 0)), 0.016f);
				UE_LOG(LogScopeJoin, Display, TEXT("SCOPE mouse: 100 counts become %.2f with %s up"), Out.Get<FVector2D>().X, *Guns->GunId().ToString());
			}
		});
	}

	// Every quality, the same view.
	static const TCHAR* const QualityNames[] = { TEXT("zoom"), TEXT("low"), TEXT("medium"), TEXT("high") };
	Step(1, [this]() { Time(false); Take(T5000, 1.f); Look(ManFar); });
	for (int32 Level = 0; Level < 4; ++Level)
	{
		Still(Folder, FString(TEXT("quality_")) + QualityNames[Level], [Quality, Level]() { Quality(Level); }, 150);
	}

	// The raise, a shot, a slow track and the lowering, for the moving picture (every second frame kept).
	Step(90, [this, Quality]() { Quality(ScopeQuality::Medium); Take(T5000, 0.f); Look(ManNear); });
	Step(190, nullptr, [this, Folder](int32 F)
	{
		if (F == 10) { Guns->SetAim(true); }
		if (F == 70) { Guns->SetTrigger(true); }
		if (F == 72) { Guns->SetTrigger(false); }
		if (F >= 100 && F < 160) { Look(FMath::Lerp(ManNear, ManFar, FMath::SmoothStep(0.f, 1.f, (F - 100) / 60.f))); }
		if (F == 165) { Guns->SetAim(false); }
		if (F % 2 == 0)
		{
			FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("gif_%03d.png"), F / 2), false, false);
		}
	});
	Step(10);
}
