// -GWShots=<folder> on the Street map: pictures of the water filling, standing, drying and at night, frames for the
// GIFs, numbers for check.py, then quit. -GWLook stops after the first few pictures.
#pragma once

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicRHI.h"
#include "Engine/DirectionalLight.h"
#include "Engine/PointLight.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GroundWaterActor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Modules/ModuleManager.h"
#include "Subsystems/WorldSubsystem.h"
#include "UnrealClient.h"
#if WITH_EDITOR
#include "ShaderCompiler.h"
#endif
#include "GroundWaterShotsRun.generated.h"

DEFINE_LOG_CATEGORY_STATIC(LogGWShots, Log, All);

UCLASS()
class UGroundWaterShots : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override
	{
		FString Wanted;
		const UWorld* World = Cast<UWorld>(Outer);
		return World && World->IsGameWorld() && World->GetName() == TEXT("Street")
			&& FParse::Value(FCommandLine::Get(), TEXT("GWShots="), Wanted);
	}

	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UGroundWaterShots, STATGROUP_Tickables); }

	virtual void Tick(float DeltaSeconds) override
	{
		Super::Tick(DeltaSeconds);
		if (!bPlanned)
		{
			if (++Warm < 5 || !GetWorld()->GetFirstPlayerController())
			{
				return;
			}
			bPlanned = true;
			Plan();
			return;
		}
		if (Timing > 0)
		{
			GpuSum += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
			++GpuFrames;
			--Timing;
		}
		if (Next >= Steps.Num())
		{
			return;
		}
		if (Waited++ < Steps[Next].Wait)
		{
			return;
		}
		Waited = 0;
		Steps[Next++].Do();
	}

private:
	struct FStep { int32 Wait; TFunction<void()> Do; };
	TArray<FStep> Steps;
	int32 Next = 0, Waited = 0, Warm = 0, Timing = 0, GpuFrames = 0;
	double GpuSum = 0;
	bool bPlanned = false;
	FString Folder;

	UPROPERTY() TObjectPtr<AGroundWater> Water;
	UPROPERTY() TObjectPtr<ACameraActor> Camera;
	UPROPERTY() TArray<TObjectPtr<APointLight>> Lamps;
	UPROPERTY() TArray<TObjectPtr<AStaticMeshActor>> Bulbs;

	void Then(int32 Wait, TFunction<void()> Do) { Steps.Add({ Wait, MoveTemp(Do) }); }

	void Look(int32 Wait, FVector Eye, FVector At, float Fov = 80.f)
	{
		Then(Wait, [this, Eye, At, Fov]()
		{
			Camera->SetActorLocationAndRotation(Eye, (At - Eye).Rotation());
			Camera->GetCameraComponent()->SetFieldOfView(Fov);
		});
	}

	void Shot(const FString& Name, int32 Settle = 45)
	{
		Then(Settle, [this, Name]()
		{
			FScreenshotRequest::RequestScreenshot(Folder / (Name + TEXT(".png")), false, false);
			UE_LOG(LogGWShots, Display, TEXT("SHOT %s"), *Name);
		});
		Then(2, []() {});
	}

	AStaticMeshActor* Block(const TCHAR* Mesh, FVector At, FVector Scale, bool bSolid)
	{
		AStaticMeshActor* Actor = GetWorld()->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator);
		UStaticMeshComponent* Part = Actor->GetStaticMeshComponent();
		Part->SetMobility(EComponentMobility::Movable);
		Part->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Mesh));
		Actor->SetActorScale3D(Scale);
		if (!bSolid)
		{
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		return Actor;
	}

	void Sky(float Sun, float SkyLight)
	{
		for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
		{
			It->GetLightComponent()->SetIntensity(Sun);
		}
		for (TActorIterator<ASkyLight> It(GetWorld()); It; ++It)
		{
			It->GetLightComponent()->SetIntensity(SkyLight);
		}
	}

	void Night(bool bOn)
	{
		Sky(bOn ? 0.02f : 6.f, bOn ? 0.6f : 4.f);
		for (APointLight* Lamp : Lamps)
		{
			Lamp->GetLightComponent()->SetVisibility(bOn);
		}
		for (AStaticMeshActor* Bulb : Bulbs)
		{
			Bulb->SetActorHiddenInGame(!bOn);
		}
	}

	void Numbers(const TCHAR* When)
	{
		const FWaterField& F = Water->GetField();
		int32 Road = 0, RoadWater = 0, Pave = 0, PaveWater = 0, Under = 0, UnderWet = 0, UnderWater = 0, OpenWet = 0, Open = 0;
		float Deepest = 0;
		for (int32 I = 0; I < F.Cells.Num(); ++I)
		{
			const FWaterField::FCell& C = F.Cells[I];
			const FVector2D At = F.Origin + FVector2D((I % F.Width + 0.5) * F.Cell, (I / F.Width + 0.5) * F.Cell);
			if (!C.bGround || FMath::Abs(At.X) > 700 || At.Y < -8600 || At.Y > 600)
			{
				continue;
			}
			const float Depth = F.Depth(I);
			const bool bWater = Depth > 0.05f;
			Deepest = FMath::Max(Deepest, Depth);
			if (C.bRoad) { ++Road; RoadWater += bWater; }
			else { ++Pave; PaveWater += bWater; }
			// The middle of the test canopy.
			if (At.X > -650 && At.X < -390 && At.Y > -1300 && At.Y < -940) { ++Under; UnderWet += C.Film > 0.3f; UnderWater += bWater; }
			if (C.Open > 0.99f) { ++Open; OpenWet += C.Film > 0.5f; }
		}
		UE_LOG(LogGWShots, Display, TEXT("NUM %s road_water=%.4f pave_water=%.4f under_wet=%.4f under_water=%.4f open_wet=%.4f deepest=%.3f gutter=%.3f hollows=%d"),
			When, Road ? float(RoadWater) / Road : 0.f, Pave ? float(PaveWater) / Pave : 0.f,
			Under ? float(UnderWet) / Under : -1.f, Under ? float(UnderWater) / Under : -1.f,
			Open ? float(OpenWet) / Open : 0.f, Deepest, F.Gutter, F.Basins.Num());
	}

	/** The centre of the biggest puddle in a window of the road. */
	FVector Puddle(float FromY, float ToY) const
	{
		const FWaterField& F = Water->GetField();
		FVector Best(0, (FromY + ToY) / 2, 0);
		float Score = 0;
		for (float Y = FromY; Y > ToY; Y -= 30)
		{
			for (float X = -330; X <= 330; X += 30)
			{
				float Sum = 0;
				for (float DY = -90; DY <= 90; DY += 30)
				{
					for (float DX = -60; DX <= 60; DX += 30)
					{
						const int32 I = F.IndexAt(FVector2D(X + DX, Y + DY));
						Sum += I >= 0 && F.Depth(I) > 0.1f ? 1.f : 0.f;
					}
				}
				if (Sum > Score)
				{
					Score = Sum;
					Best = FVector(X, Y, 0);
				}
			}
		}
		return Best;
	}

	void Cost(const TCHAR* Name, bool bDressed)
	{
		Then(1, [this, bDressed]() { Water->SetDressed(bDressed); });
		Then(60, [this]() { GpuSum = 0; GpuFrames = 0; Timing = 120; });
		Then(124, [this, Name]()
		{
			UE_LOG(LogGWShots, Display, TEXT("COST %s gpu_ms=%.2f"), Name, GpuFrames ? GpuSum / GpuFrames : 0.0);
			Water->SetDressed(true);
		});
	}

	void Plan()
	{
		FParse::Value(FCommandLine::Get(), TEXT("GWShots="), Folder);
		const bool bLookOnly = FParse::Param(FCommandLine::Get(), TEXT("GWLook"));
		UWorld* World = GetWorld();

		// A canopy over the left pavement and a bit of road, to show the dry patch.
		Block(TEXT("/Engine/BasicShapes/Cube.Cube"), FVector(-540, -1120, 295), FVector(3.6, 4.4, 0.12), true);
		Block(TEXT("/Engine/BasicShapes/Cube.Cube"), FVector(-370, -910, 150), FVector(0.1, 0.1, 2.8), false);
		Block(TEXT("/Engine/BasicShapes/Cube.Cube"), FVector(-370, -1330, 150), FVector(0.1, 0.1, 2.8), false);
		// Lamps for the night, with a glowing head each so the puddles have something to mirror.
		UMaterialInterface* Glow = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineMaterials/EmissiveMeshMaterial.EmissiveMeshMaterial"));
		for (int32 K = 0; K < 5; ++K)
		{
			const FVector At(K % 2 ? 430 : -430, -300 - K * 700, 380);
			APointLight* Lamp = World->SpawnActor<APointLight>(At - FVector(0, 0, 20), FRotator::ZeroRotator);
			UPointLightComponent* Light = Cast<UPointLightComponent>(Lamp->GetLightComponent());
			Light->SetMobility(EComponentMobility::Movable);
			Light->SetIntensityUnits(ELightUnits::Candelas);
			Light->SetIntensity(45.f);
			Light->SetAttenuationRadius(1800.f);
			Light->SetLightColor(FLinearColor(1.f, 0.62f, 0.3f));
			Light->SetSourceRadius(8.f);
			Lamps.Add(Lamp);
			AStaticMeshActor* Bulb = Block(TEXT("/Engine/BasicShapes/Sphere.Sphere"), At, FVector(0.22), false);
			Bulb->GetStaticMeshComponent()->SetCastShadow(false);
			if (Glow)
			{
				UMaterialInstanceDynamic* Lit = UMaterialInstanceDynamic::Create(Glow, Bulb);
				Lit->SetVectorParameterValue(TEXT("Color"), FLinearColor(14.f, 8.f, 3.f));
				Bulb->GetStaticMeshComponent()->SetMaterial(0, Lit);
			}
			Bulbs.Add(Bulb);
		}

		Water = World->SpawnActor<AGroundWater>();
		Camera = World->SpawnActor<ACameraActor>();
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
		APlayerController* Player = World->GetFirstPlayerController();
		Player->SetViewTarget(Camera);
		if (APawn* Pawn = Player->GetPawn())
		{
			Pawn->SetActorHiddenInGame(true);
		}
		Night(false);
#if WITH_EDITOR
		if (GShaderCompilingManager)
		{
			GShaderCompilingManager->FinishAllCompilation();
		}
#endif

		const FVector StreetEye(60, 250, 175), StreetAt(-40, -900, 20);
		const FVector CoverEye(130, -420, 190), CoverAt(-470, -1150, 20);
		const FVector GutterEye(-190, -330, 100), GutterAt(-395, -640, 0);

		Look(1, StreetEye, StreetAt);
		Shot(TEXT("1_dry"), 120);
		Then(1, [this]() { Numbers(TEXT("dry")); Sky(2.2f, 3.2f); Water->SetRain(1.f); Water->Advance(40); Numbers(TEXT("rain40")); });
		Shot(TEXT("2_rain_40s"));
		Then(1, [this]() { Water->Advance(200); Numbers(TEXT("rain240")); });
		Shot(TEXT("3_rain_4min"));
		Look(1, CoverEye, CoverAt);
		Shot(TEXT("4_cover"));
		Look(1, GutterEye, GutterAt, 70);
		Shot(TEXT("5_gutter"));
		Then(1, [this]()
		{
			const FVector At = Puddle(0, -2600);
			Camera->SetActorLocationAndRotation(At + FVector(40, 260, 95), (At - FVector(40, 260, 95) + FVector(0, 60, 0)).Rotation());
			Water->SetRain(0.f);
			Water->Advance(15);
		});
		Shot(TEXT("6_puddle_calm"), 70);
		Look(1, StreetEye, StreetAt);
		Shot(TEXT("7_just_after"));
		Then(1, [this]() { Night(true); });
		Shot(TEXT("8_night"), 90);
		if (!bLookOnly)
		{
			// Rain on the water, close: 30 frames at 15 a second, with two splashes.
			Then(1, [this]()
			{
				Water->SetRain(0.8f);
				const FVector At = Puddle(0, -2600);
				Camera->SetActorLocationAndRotation(At + FVector(10, 150, 80), (FVector(-10, -150, -80)).Rotation());
				Camera->GetCameraComponent()->SetFieldOfView(65);
			});
			Then(60, []() {});
			for (int32 F = 0; F < 30; ++F)
			{
				Then(0, [this, F]()
				{
					const FVector At = Puddle(0, -2600);
					if (F == 2) { Water->AddSplash(At + FVector(20, 20, 0), 1.2f); }
					if (F == 14) { Water->AddSplash(At + FVector(-30, -50, 0), 1.2f); }
					FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("ripple_%02d.png"), F), false, false);
				});
				Then(1, []() {});
			}
			Then(1, [this]() { Night(false); Water->SetRain(0.f); Numbers(TEXT("after")); });
			Then(1, [this]() { Water->Advance(240); Numbers(TEXT("dry4min")); });
			Look(1, StreetEye, StreetAt);
			Shot(TEXT("9_drying_4min"), 90);
			Then(1, [this]() { Water->Advance(420); Numbers(TEXT("dry11min")); });
			Shot(TEXT("10_drying_11min"));
			Then(1, [this]() { Water->Advance(1500); Numbers(TEXT("dry36min")); });
			Shot(TEXT("11_dried"));
			// The whole cycle from above, for the timelapse: 14 frames of rain, 22 of drying.
			Look(1, FVector(0, 80, 620), FVector(-60, -900, 0), 75);
			Then(1, [this]() { Water->MakeDry(); Sky(3.f, 3.5f); });
			Then(60, []() {});
			for (int32 F = 0; F < 36; ++F)
			{
				const bool bRain = F < 14;
				Then(1, [this, F, bRain]()
				{
					Water->SetRain(bRain ? 1.f : 0.f);
					if (F > 0) { Water->Advance(bRain ? 18.f : 55.f); }
				});
				Then(12, [this, F]() { FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("cycle_%02d.png"), F), false, false); });
				Then(1, []() {});
			}
			// What it costs: the same view with the grey materials and with the water, rain falling on it.
			Look(1, StreetEye, StreetAt);
			Then(1, [this]() { Sky(6.f, 4.f); Water->SetRain(1.f); Water->Advance(240); });
			Then(1, []() { if (GEngine) { GEngine->Exec(nullptr, TEXT("r.ScreenPercentage 200")); } });
			Cost(TEXT("grey_1080p"), false);
			Cost(TEXT("water_1080p"), true);
			Cost(TEXT("grey_again"), false);
			Cost(TEXT("water_again"), true);
			Then(1, [this]()
			{
				const double Start = FPlatformTime::Seconds();
				for (int32 K = 0; K < 20; ++K)
				{
					Water->Advance(0.2f);
				}
				UE_LOG(LogGWShots, Display, TEXT("COST update cpu_ms=%.2f"), (FPlatformTime::Seconds() - Start) * 1000.0 / 20.0);
			});
		}
		Then(20, []()
		{
			UE_LOG(LogGWShots, Display, TEXT("SHOTS DONE"));
			FPlatformMisc::RequestExit(false);
		});
	}
};
