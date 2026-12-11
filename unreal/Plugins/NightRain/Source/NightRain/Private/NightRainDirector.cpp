#include "NightRainDirector.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/PointLight.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "NightRain.h"
#include "RHI.h"
#include "UnrealClient.h"
#if WITH_EDITOR
#include "ShaderCompiler.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogNightRainRun, Log, All);

void UNightRainSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	if (!World.IsGameWorld())
	{
		return;
	}
	FString Plan;
	const bool bPlan = FParse::Value(FCommandLine::Get(), TEXT("NightRainPlan="), Plan);
	if (!bPlan && !FParse::Param(FCommandLine::Get(), TEXT("NightRain")))
	{
		// In the game (S097 join): the street has its rain actor, placed in the map with its cover area (the city's,
		// build_street.py) or made here. It rains when the game starts (Nez, 12-07: "rain on for now");
		// -MARain=<0..1> or the console's NightRain.Rain <0..1> says otherwise. The checks and the picture runs of
		// the reports (MA_SHOTS) start dry, so their pictures stay comparable.
		if (World.GetName().Contains(TEXT("Street")))
		{
			float Amount = 1.f;
			FString StreetJson;
			if (!FPlatformMisc::GetEnvironmentVariable(TEXT("MA_SHOTS")).IsEmpty()
				|| FParse::Value(FCommandLine::Get(), TEXT("MakeAliveCheck="), StreetJson))
			{
				Amount = 0.f;
			}
			FParse::Value(FCommandLine::Get(), TEXT("MARain="), Amount);
			ANightRain* Existing = ANightRain::Find(&World);
			ANightRain* Made = Existing ? Existing : World.SpawnActor<ANightRain>();
			if (Made)
			{
				Made->SetRain(Amount);
				UE_LOG(LogNightRainRun, Display, TEXT("RAINJOIN street has its rain actor (%s), rain %.2f"),
					Existing ? TEXT("placed") : TEXT("spawned"), Amount);
			}
		}
		return;
	}
	if (!ANightRain::Find(&World))
	{
		World.SpawnActor<ANightRain>();
	}
	if (bPlan)
	{
		World.SpawnActor<ANightRainDirector>();
	}
}

ANightRainDirector::ANightRainDirector()
{
	PrimaryActorTick.bCanEverTick = true;
}

void ANightRainDirector::BeginPlay()
{
	Super::BeginPlay();
	FString Plan, Text;
	FParse::Value(FCommandLine::Get(), TEXT("NightRainPlan="), Plan);
	FParse::Value(FCommandLine::Get(), TEXT("NightRainOut="), Out);
	FFileHelper::LoadFileToString(Text, *Plan);
	TArray<FString> Lines;
	Text.ParseIntoArrayLines(Lines);
	for (const FString& Line : Lines)
	{
		FStep Step;
		Line.ParseIntoArrayWS(Step.Words);
		if (Step.Words.Num() > 0 && !Step.Words[0].StartsWith(TEXT("#")))
		{
			Steps.Add(Step);
		}
	}
	if (Steps.Num() == 0)
	{
		UE_LOG(LogNightRainRun, Error, TEXT("RAINCHECK FAIL empty plan %s"), *Plan);
		FPlatformMisc::RequestExit(false);
		return;
	}
	Camera = GetWorld()->SpawnActor<ACameraActor>();
	Camera->GetCameraComponent()->bConstrainAspectRatio = false;
	Rain = ANightRain::Find(GetWorld());
	Rain->OnLightning.AddDynamic(this, &ANightRainDirector::Heard);
	GAreScreenMessagesEnabled = false;
}

void ANightRainDirector::Heard(FVector Direction, float DistanceMeters, float ThunderDelay)
{
	++Strikes;
	LastDelay = ThunderDelay;
}

void ANightRainDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Rain || Steps.Num() == 0)
	{
		return;
	}
	if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
		if (APawn* Pawn = Player->GetPawn())
		{
			Pawn->SetActorHiddenInGame(true);
			Pawn->SetActorEnableCollision(false);
			Pawn->SetActorTickEnabled(false);
		}
		if (Player->GetViewTarget() != Camera)
		{
			Player->SetViewTarget(Camera);
		}
	}
	// Let the cover be taken and every shader compile before anything is judged.
	if (++Age < 20)
	{
		return;
	}
#if WITH_EDITOR
	if (GShaderCompilingManager && GShaderCompilingManager->IsCompiling())
	{
		GShaderCompilingManager->FinishAllCompilation();
		Age = 10;
		return;
	}
#endif
	if (Index >= Steps.Num())
	{
		if (++Frame == 10)
		{
			UE_LOG(LogNightRainRun, Display, TEXT("RAINCHECK DONE: %d failed of %d"), Failed, Checks);
			FPlatformMisc::RequestExit(false);
		}
		return;
	}
	if (Do(Steps[Index], Frame))
	{
		++Index;
		Frame = 0;
	}
	else
	{
		++Frame;
	}
}

void ANightRainDirector::Report(bool bOk, const FString& What)
{
	++Checks;
	Failed += bOk ? 0 : 1;
	UE_LOG(LogNightRainRun, Display, TEXT("RAINCHECK %s %s"), bOk ? TEXT("PASS") : TEXT("FAIL"), *What);
}

/** eye x y z, target x y z, field of view. */
void ANightRainDirector::Aim(const FStep& Step, int32 First)
{
	const FVector Eye(Step.Number(First), Step.Number(First + 1), Step.Number(First + 2));
	const FVector Look(Step.Number(First + 3), Step.Number(First + 4), Step.Number(First + 5));
	Camera->SetActorLocationAndRotation(Eye, (Look - Eye).Rotation());
	Camera->GetCameraComponent()->SetFieldOfView(Step.Number(First + 6));
}

/** The pictures' own light: a grey rainy day, or a night with a few lamps. The game's lighting is S089's. */
void ANightRainDirector::Light(const FString& Mode)
{
	const bool bNight = Mode == TEXT("night");
	for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
	{
		UDirectionalLightComponent* Sun = Cast<UDirectionalLightComponent>(It->GetLightComponent());
		Sun->SetIntensity(bNight ? 0.04f : 1.6f);
		Sun->SetLightColor(bNight ? FLinearColor(0.35f, 0.45f, 0.8f) : FLinearColor(0.72f, 0.78f, 0.88f));
	}
	for (TActorIterator<ASkyLight> It(GetWorld()); It; ++It)
	{
		It->GetLightComponent()->SetIntensity(bNight ? 1.5f : 2.2f);
	}
	for (AActor* Lamp : NightOnly)
	{
		Lamp->SetActorHiddenInGame(!bNight);
	}
}

void ANightRainDirector::Picture(const FString& Name)
{
	FScreenshotRequest::RequestScreenshot(Out / (Name + TEXT(".png")), false, false);
}

/** The cover map and the drip points as raw numbers, for the plan picture. */
void ANightRainDirector::Dump()
{
	const FBox2D Area = Rain->CoveredArea();
	TArray<float> Data = { float(Rain->HeightsSide()), float(Rain->DripPoints().Num()),
		float(Area.Min.X), float(Area.Min.Y), float(Area.GetSize().X) };
	Data.Append(Rain->Heights());
	for (const FVector4& Drip : Rain->DripPoints())
	{
		Data.Append({ float(Drip.X), float(Drip.Y), float(Drip.Z), float(Drip.W) });
	}
	FFileHelper::SaveArrayToFile(TArrayView<const uint8>(reinterpret_cast<const uint8*>(Data.GetData()), Data.Num() * sizeof(float)),
		*(Out / TEXT("cover.bin")));
}

bool ANightRainDirector::Do(const FStep& Step, int32 F)
{
	const FString Kind = Step.Kind();
	const TArray<FString>& W = Step.Words;
	if (Kind == TEXT("lamp"))   // lamp x y z candelas
	{
		const FVector At(Step.Number(1), Step.Number(2), Step.Number(3));
		APointLight* Lamp = GetWorld()->SpawnActor<APointLight>(At, FRotator::ZeroRotator);
		UPointLightComponent* Bulb = Cast<UPointLightComponent>(Lamp->GetLightComponent());
		Bulb->SetMobility(EComponentMobility::Movable);
		Bulb->IntensityUnits = ELightUnits::Candelas;
		Bulb->SetIntensity(Step.Number(4));
		Bulb->SetLightColor(FLinearColor(1.f, 0.68f, 0.36f));
		Bulb->SetAttenuationRadius(1600.f);
		Bulb->SetSourceRadius(12.f);
		NightOnly.Add(Lamp);
		return true;
	}
	if (Kind == TEXT("height"))   // height name x y expected tolerance
	{
		const float Got = Rain->CoverHeight(FVector2D(Step.Number(2), Step.Number(3)));
		Report(FMath::Abs(Got - Step.Number(4)) <= Step.Number(5),
			FString::Printf(TEXT("height of %s: %.0f cm (expected %.0f)"), *W[1], Got, Step.Number(4)));
		return true;
	}
	if (Kind == TEXT("cover"))   // cover name x y z covered
	{
		const bool bUnder = Rain->IsUnderCover(FVector(Step.Number(2), Step.Number(3), Step.Number(4)));
		Report(bUnder == (Step.Number(5) > 0), FString::Printf(TEXT("%s: %s (top there %.0f cm)"), *W[1],
			bUnder ? TEXT("under cover") : TEXT("in the rain"), Rain->CoverHeight(FVector2D(Step.Number(2), Step.Number(3)))));
		return true;
	}
	if (Kind == TEXT("drips"))   // drips at-least
	{
		Report(Rain->DripPoints().Num() >= Step.Number(1), FString::Printf(TEXT("%d drip points"), Rain->DripPoints().Num()));
		Dump();
		return true;
	}
	if (Kind == TEXT("rain"))
	{
		Rain->SetRain(Step.Number(1));
		return true;
	}
	if (Kind == TEXT("wet"))
	{
		Rain->SetWetness(Step.Number(1));
		return true;
	}
	if (Kind == TEXT("storm"))
	{
		Rain->bStorm = Step.Number(1) > 0;
		return true;
	}
	if (Kind == TEXT("wait"))
	{
		return F + 1 >= Step.Number(1);
	}
	if (Kind == TEXT("wetness"))   // wetness label at-least at-most
	{
		const float Got = Rain->GetWetness();
		Report(Got >= Step.Number(2) && Got <= Step.Number(3), FString::Printf(TEXT("wetness %s: %.3f"), *W[1], Got));
		return true;
	}
	if (Kind == TEXT("strike_check"))   // a strike lights, announces its thunder, and goes out
	{
		if (F == 0)
		{
			Strikes = 0;
			Rain->Strike();
		}
		else if (F == 1)
		{
			Report(Strikes == 1 && Rain->GetFlash() > 0.5f && LastDelay > 0.9f,
				FString::Printf(TEXT("strike: flash %.2f, thunder after %.1f s"), Rain->GetFlash(), LastDelay));
		}
		else if (F == 60)
		{
			Report(Rain->GetFlash() == 0.f, TEXT("strike over after 2 s"));
			return true;
		}
		return false;
	}
	if (Kind == TEXT("shot"))   // shot name mode ex ey ez tx ty tz fov [strike yaw]
	{
		if (F == 0)
		{
			Light(W[2]);
			Aim(Step, 3);
		}
		if (F == 50)
		{
			if (W.Num() > 10)
			{
				Rain->StrikeAt(Step.Number(10));
			}
			Picture(W[1]);
		}
		return F >= 54;
	}
	if (Kind == TEXT("film"))   // film name mode ex ey ez tx ty tz fov frames strike-at strike-yaw
	{
		const int32 Settle = 40, Count = int32(Step.Number(10));
		if (F == 0)
		{
			Light(W[2]);
			Aim(Step, 3);
		}
		const int32 Shot = F - Settle;
		if (Shot >= 0 && Shot < Count)
		{
			if (Shot == int32(Step.Number(11)))
			{
				Rain->StrikeAt(Step.Number(12));
			}
			Picture(FString::Printf(TEXT("%s_%03d"), *W[1], Shot));
		}
		return F >= Settle + Count + 3;
	}
	if (Kind == TEXT("cost"))   // cost label frames: mean GPU time of the frames
	{
		const int32 Count = int32(Step.Number(2));
		if (F == 0)
		{
			GpuTotal = 0.0;
		}
		if (F >= 40)
		{
			GpuTotal += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
		}
		if (F >= 40 + Count - 1)
		{
			FIntPoint Size(0, 0);
			if (GEngine->GameViewport)
			{
				FVector2D V;
				GEngine->GameViewport->GetViewportSize(V);
				Size = FIntPoint(V.X, V.Y);
			}
			UE_LOG(LogNightRainRun, Display, TEXT("RAINCOST %s %.2f ms gpu at %dx%d"), *W[1], GpuTotal / Count, Size.X, Size.Y);
			return true;
		}
		return false;
	}
	UE_LOG(LogNightRainRun, Error, TEXT("RAINCHECK FAIL unknown step %s"), *Kind);
	return true;
}
