#include "ScopeDemo.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/PointLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "EnhancedPlayerInput.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RenderTimer.h"
#include "RHI.h"
#include "ScopeComponent.h"
#include "ScopeLookModifier.h"
#include "UnrealClient.h"

namespace
{
	// The street's data is metres, Y up, running to -Z; here (x, z, y) * 100. Spawn is at (0, 320).
	const FVector ManFar(120, -4300, 130);    // a figure 46 m off
	const FVector ManNear(-170, -2700, 130);  // and one 30 m off
	const FVector BoardAt(0, 320 - 2000, 165); // the measuring board, 20 m dead ahead of the eye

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

bool UScopeDemo::ShouldCreateSubsystem(UObject* Outer) const
{
	FString Ignored;
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && (FParse::Value(FCommandLine::Get(), TEXT("ScopeShots="), Ignored)
		|| FParse::Param(FCommandLine::Get(), TEXT("ScopeBench")));
}

void UScopeDemo::Step(int32 Frames, TFunction<void()> Begin, TFunction<void(int32)> Each)
{
	Steps.Add({ MoveTemp(Begin), MoveTemp(Each), Frames });
}

void UScopeDemo::Quality(int32 Value)
{
	Set(TEXT("ma.Scope.Quality"), Value);
}

void UScopeDemo::Take(FName Gun)
{
	for (USceneComponent* Part : GunParts)
	{
		Part->DestroyComponent();
	}
	GunParts.Reset();
	if (!Gun.IsNone())
	{
		TArray<FAssetData> Found;
		FAssetRegistryModule& Registry = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry"));
		const FString Folder = FString::Printf(TEXT("/Game/Night/S091/Guns/%s"), *Gun.ToString());
		Registry.Get().ScanPathsSynchronous({ Folder });
		Registry.Get().GetAssetsByPath(FName(*Folder), Found, true);
		for (const FAssetData& Data : Found)
		{
			UStaticMesh* Mesh = Cast<UStaticMesh>(Data.GetAsset());
			if (!Mesh)
			{
				continue;
			}
			UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(GunRoot->GetOwner());
			Part->SetMobility(EComponentMobility::Movable);
			Part->SetStaticMesh(Mesh);
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->CastShadow = false;
			Part->SetupAttachment(GunRoot);
			Part->RegisterComponent();
			GunParts.Add(Part);
		}
		UE_LOG(LogTemp, Display, TEXT("SCOPE demo takes %s: %d parts"), *Gun.ToString(), GunParts.Num());
	}
	Scope->SetGun(Gun, GunRoot);
	Pose(0.f);
}

void UScopeDemo::Pose(float NewAlpha)
{
	Alpha = NewAlpha;
	Scope->SetAimAlpha(Alpha);
	// A stand-in viewmodel: from the hip (the Godot game's place) to the eyepiece 7 cm from the eye.
	const FName Gun = Scope->GetZoom() > 5.f ? TEXT("t5000") : TEXT("dragunov");
	const FScopeSpec* Spec = FScopeSpec::Find(Gun);
	const FRotator Turn(0, 90, 0); // the imported gun's muzzle is -Y
	const FVector Aimed = FVector(7, 0, 0) - Turn.RotateVector(Spec->Lens);
	const FVector Hip(55, 19, -20);
	const float Eased = FMath::SmoothStep(0.f, 1.f, Alpha);
	GunRoot->SetRelativeLocationAndRotation(FMath::Lerp(Hip, Aimed, Eased), Turn);
}

void UScopeDemo::Look(const FVector& At)
{
	if (Player.IsValid() && Player->GetPawn())
	{
		const FVector Eye = Camera->GetComponentLocation();
		Player->SetControlRotation((At - Eye).Rotation());
	}
}

void UScopeDemo::Board(bool bShow)
{
	Target->SetActorHiddenInGame(!bShow);
}

void UScopeDemo::Night()
{
	UWorld* World = GetWorld();
	for (TActorIterator<ADirectionalLight> Sun(World); Sun; ++Sun)
	{
		auto* Light = CastChecked<UDirectionalLightComponent>(Sun->GetLightComponent());
		Light->SetIntensity(0.02f); // a moon
		Light->SetLightColor(FLinearColor(0.4f, 0.55f, 1.f));
	}
	// Stand-in street lamps (the real ones are S089's).
	for (int32 i = 0; i < 6; ++i)
	{
		const FVector At(i % 2 ? 520 : -520, -300 - i * 900, 420);
		APointLight* Lamp = World->SpawnActor<APointLight>(At, FRotator::ZeroRotator);
		UPointLightComponent* Light = CastChecked<UPointLightComponent>(Lamp->GetLightComponent());
		Light->SetMobility(EComponentMobility::Movable);
		Light->SetIntensityUnits(ELightUnits::Candelas);
		Light->SetIntensity(90.f);
		Light->SetLightColor(FLinearColor(1.f, 0.72f, 0.4f));
		Light->SetAttenuationRadius(1600.f);
	}
}

bool UScopeDemo::Prepare()
{
	APlayerController* Found = GetWorld()->GetFirstPlayerController();
	APawn* Pawn = Found ? Found->GetPawn() : nullptr;
	UCameraComponent* Eyes = Pawn ? Pawn->FindComponentByClass<UCameraComponent>() : nullptr;
	if (!Eyes || ++Waited < 120)
	{
		return false;
	}
	Player = Found;
	Camera = Eyes;
	Scope = NewObject<UScopeComponent>(Pawn);
	Scope->RegisterComponent();
	GunRoot = NewObject<USceneComponent>(Pawn);
	GunRoot->SetupAttachment(Eyes);
	GunRoot->RegisterComponent();

	Figure(GetWorld(), ManFar);
	Figure(GetWorld(), ManNear);
	AStaticMeshActor* Measure = Shape(GetWorld(), TEXT("/Engine/BasicShapes/Cube"), BoardAt, FVector(0.02, 1.0, 1.0), FLinearColor::White);
	Measure->SetActorRotation(FRotator(0, 90, 0)); // the thin side faces the eye
	Measure->GetStaticMeshComponent()->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Night/S091/M_Target.M_Target")));
	Measure->GetStaticMeshComponent()->SetCastShadow(false);
	Target = Measure;
	Board(false);
	Set(TEXT("t.MaxFPS"), 0);
	Set(TEXT("r.VSync"), 0);

	FString Folder;
	if (FParse::Value(FCommandLine::Get(), TEXT("ScopeShots="), Folder))
	{
		BuildShots(Folder);
	}
	else
	{
		BuildBench();
	}
	return true;
}

void UScopeDemo::Still(const FString& Folder, const FString& Name, TFunction<void()> Setup, int32 Settle)
{
	Step(Settle, MoveTemp(Setup));
	const FString File = Folder / (Name + TEXT(".png"));
	Step(4, [this, File, Name]()
	{
		FScreenshotRequest::RequestScreenshot(File, false, false);
		UE_LOG(LogTemp, Display, TEXT("SCOPE shot %s: look x%.4f, second camera %.2f deg at %d px"), *Name,
			Scope->GetLookScale(), Scope->GetCaptureFov(), Scope->GetCaptureSize());
	});
}

void UScopeDemo::BuildShots(const FString& Folder)
{
	// The eyepiece's shader compiles on first use (until then Unreal draws its placeholder): aim once, long, first.
	Step(900, [this]() { Quality(ScopeQuality::Medium); Take(TEXT("t5000")); Look(ManFar); Pose(1.f); });
	Step(60, [this]() { Take(TEXT("dragunov")); Look(ManNear); Pose(1.f); });
	Step(30, [this]() { Take(NAME_None); }); // the mesh and light shaders settle
	for (const FName Gun : { FName(TEXT("t5000")), FName(TEXT("dragunov")) })
	{
		const FString Id = Gun.ToString();
		const FVector At = Gun == TEXT("t5000") ? ManFar : ManNear;
		Still(Folder, Id + TEXT("_hip"), [this, Gun, At]() { Take(Gun); Look(At); });
		Still(Folder, Id + TEXT("_raising"), [this]() { Pose(0.88f); }, 40);
		Still(Folder, Id + TEXT("_aimed"), [this]() { Pose(1.f); }, 120);
	}
	// What the slow mouse does: the input modifier itself, given 100 counts.
	Step(2, [this]()
	{
		UScopeLookModifier* Slow = NewObject<UScopeLookModifier>(this);
		const UEnhancedPlayerInput* Input = Cast<UEnhancedPlayerInput>(Player->PlayerInput);
		const FInputActionValue Out = static_cast<UInputModifier*>(Slow)->ModifyRaw(Input,
			FInputActionValue(FVector2D(100, 0)), 0.016f);
		UE_LOG(LogTemp, Display, TEXT("SCOPE mouse: 100 counts become %.2f through the dragunov"), Out.Get<FVector2D>().X);
	});

	// Every quality, the same view.
	static const TCHAR* const Names[] = { TEXT("zoom"), TEXT("low"), TEXT("medium"), TEXT("high") };
	Step(1, [this]() { Take(TEXT("t5000")); Look(ManFar); Pose(1.f); });
	for (int32 Level = 0; Level < 4; ++Level)
	{
		Still(Folder, FString(TEXT("quality_")) + Names[Level], [this, Level]() { Quality(Level); Pose(1.f); }, 150);
	}

	// The measuring board: to the naked eye, then through each scope.
	Still(Folder, TEXT("board_naked"), [this]() { Quality(ScopeQuality::Medium); Take(NAME_None); Board(true); Look(BoardAt); });
	for (const FName Gun : { FName(TEXT("t5000")), FName(TEXT("dragunov")) })
	{
		Still(Folder, TEXT("board_") + Gun.ToString(), [this, Gun]() { Take(Gun); Look(BoardAt); Pose(1.f); }, 120);
	}
	Still(Folder, TEXT("board_zoom_quality"), [this]() { Quality(ScopeQuality::Zoom); Take(TEXT("t5000")); Look(BoardAt); Pose(1.f); });

	// The raise, a shot, a slow track and the lowering, for the moving picture (every second frame kept).
	Step(90, [this]() { Quality(ScopeQuality::Medium); Board(false); Take(TEXT("t5000")); Look(ManNear); });
	Step(150, nullptr, [this, Folder](int32 F)
	{
		const float Up = F < 12 ? 0.f : F < 34 ? (F - 12) / 22.f : F < 128 ? 1.f : FMath::Max(0.f, 1.f - (F - 128) / 12.f);
		Pose(Up);
		const float Along = FMath::SmoothStep(0.f, 1.f, FMath::Clamp((F - 60) / 55.f, 0.f, 1.f));
		Look(FMath::Lerp(ManNear, ManFar, Along));
		if (F == 48)
		{
			Scope->NotifyShot();
		}
		if (F % 2 == 0)
		{
			FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("gif_%03d.png"), F / 2), false, false);
		}
	});

	// Night, with the reticle lit.
	Step(240, [this]() { Pose(0.f); Night(); Take(TEXT("t5000")); Look(ManNear); });
	Still(Folder, TEXT("night_naked"), [this]() { Take(NAME_None); Look(ManNear); }, 60);
	Still(Folder, TEXT("night_t5000"), [this]() { Take(TEXT("t5000")); Scope->SetReticleLight(1.f); Look(ManNear); Pose(1.f); }, 180);
	Still(Folder, TEXT("night_dragunov"), [this]() { Take(TEXT("dragunov")); Look(ManNear); Pose(1.f); }, 180);
	Step(10);
}

void UScopeDemo::BuildBench()
{
	struct FMode
	{
		const TCHAR* Name;
		const TCHAR* Gun;
		float Alpha;
		int32 Quality;
		float MainView;
	};
	static const FMode Modes[] = {
		{ TEXT("hip"), TEXT("t5000"), 0.f, ScopeQuality::Medium, 0.f },
		{ TEXT("t5000_zoom"), TEXT("t5000"), 1.f, ScopeQuality::Zoom, 0.f },
		{ TEXT("t5000_low"), TEXT("t5000"), 1.f, ScopeQuality::Low, 0.f },
		{ TEXT("t5000_medium"), TEXT("t5000"), 1.f, ScopeQuality::Medium, 0.f },
		{ TEXT("t5000_high"), TEXT("t5000"), 1.f, ScopeQuality::High, 0.f },
		{ TEXT("t5000_medium_main50"), TEXT("t5000"), 1.f, ScopeQuality::Medium, 50.f },
		{ TEXT("dragunov_medium"), TEXT("dragunov"), 1.f, ScopeQuality::Medium, 0.f },
	};
	Step(900, [this]() { Quality(ScopeQuality::Medium); Take(TEXT("t5000")); Look(ManFar); Pose(1.f); }); // shader compile
	// Three rounds, interleaved: other work on this PC then falls on every mode alike.
	for (int32 Round = 0; Round < 3; ++Round)
	{
		for (const FMode& Mode : Modes)
		{
			Step(100, [this, &Mode]()
			{
				Quality(Mode.Quality);
				Set(TEXT("ma.Scope.MainViewPercent"), Mode.MainView);
				Take(Mode.Gun);
				Look(ManFar);
				Pose(Mode.Alpha);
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
					UE_LOG(LogTemp, Display, TEXT("SCOPE bench %s round %d gpu %.2f frame %.2f game %.2f render %.2f size %d"),
						Mode.Name, Round, Middle(Gpu), Middle(Whole), Middle(Game), Middle(Render),
						Scope->GetCaptureFov() > 0.f ? Scope->GetCaptureSize() : 0);
				}
			});
		}
	}
}

void UScopeDemo::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!bReady)
	{
		bReady = Prepare();
		return;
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
			UE_LOG(LogTemp, Display, TEXT("SCOPE done"));
			FPlatformMisc::RequestExit(false);
		}
	}
}
