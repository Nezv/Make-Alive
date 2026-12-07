// The test pictures, drawn by the game itself with no window (-RenderOffScreen -NightGlassShots=<shots.json>).
// Does nothing without that switch.
#include "NightGlassShots.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/DirectionalLight.h"
#include "Engine/PointLight.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NightGlassSubsystem.h"
#include "RenderTimer.h"
#include "RHI.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Subsystems/WorldSubsystem.h"
#include "UnrealClient.h"
#include "TimerManager.h"
#if WITH_EDITOR
#include "ShaderCompiler.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogNGShots, Log, All);

namespace
{
	FVector Vec(const TSharedPtr<FJsonObject>& Object, const TCHAR* Key, const FVector& Else = FVector::ZeroVector)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		return Object->TryGetArrayField(Key, A) && A->Num() == 3
			? FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), (*A)[2]->AsNumber()) : Else;
	}
	double Num(const TSharedPtr<FJsonObject>& Object, const TCHAR* Key, double Else)
	{
		double Value = Else;
		Object->TryGetNumberField(Key, Value);
		return Value;
	}
}

bool UNightGlassShots::ShouldCreateSubsystem(UObject* Outer) const
{
	FString Ignored;
	return FParse::Value(FCommandLine::Get(), TEXT("NightGlassShots="), Ignored) && Super::ShouldCreateSubsystem(Outer);
}

bool UNightGlassShots::DoesSupportWorldType(const EWorldType::Type Type) const { return Type == EWorldType::Game; }

TStatId UNightGlassShots::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UNightGlassShots, STATGROUP_Tickables); }

void UNightGlassShots::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	FString File, Text;
	FParse::Value(FCommandLine::Get(), TEXT("NightGlassShots="), File);
	TSharedPtr<FJsonObject> Root;
	if (!FFileHelper::LoadFileToString(Text, *File) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root))
	{
		UE_LOG(LogNGShots, Error, TEXT("SHOT cannot read %s"), *File);
		FPlatformMisc::RequestExit(false);
		return;
	}
	Out = Root->GetStringField(TEXT("out"));
	Shots = Root->GetArrayField(TEXT("shots"));
	Camera = World.SpawnActor<ACameraActor>();
	Camera->GetCameraComponent()->bConstrainAspectRatio = false;
	for (TActorIterator<ADirectionalLight> It(&World); It; ++It) { Sun = *It; }
	for (TActorIterator<ASkyLight> It(&World); It; ++It) { Sky = *It; }
	Exposure = World.SpawnActor<APostProcessVolume>();
	Exposure->bUnbound = true;
	Exposure->Priority = 10.f;
	if (Sun) { SunWas = Sun->GetLightComponent()->Intensity; SunColorWas = Sun->GetLightComponent()->GetLightColor(); }
	if (Sky) { SkyWas = Sky->GetLightComponent()->Intensity; }
}

void UNightGlassShots::Tick(float DeltaTime)
{
	if (!Camera)
	{
		return;
	}
#if WITH_EDITOR
	if (GShaderCompilingManager && GShaderCompilingManager->IsCompiling())
	{
		Frame = FMath::Min(Frame, 1);
		return;
	}
#endif
	if (Index < 0)
	{
		Next();
		return;
	}
	if (Index >= Shots.Num())
	{
		return;
	}
	const TSharedPtr<FJsonObject> Shot = Shots[Index]->AsObject();
	const int32 Settle = int32(Num(Shot, TEXT("settle"), 90));
	++Frame;
	if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
		if (Player->GetViewTarget() != Camera) { Player->SetViewTarget(Camera); }
		if (APawn* Pawn = Player->GetPawn()) { Pawn->SetActorHiddenInGame(true); }
	}
	const int32 Seq = int32(Num(Shot, TEXT("frames"), 1));
	if (Frame <= Settle)
	{
		if (Frame > Settle / 2)
		{
			Gpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
			++Timed;
		}
		return;
	}
	// One picture, then a few frames for it to be written before the camera moves on.
	const int32 Wait = Frame - Settle - 1;
	const int32 Every = 6;
	if (Wait % Every == 0)
	{
		const int32 Step = Wait / Every;
		if (Step < Seq)
		{
			FString Name = Shot->GetStringField(TEXT("name"));
			if (Seq > 1) { Name += FString::Printf(TEXT("_%03d"), Step); }
			FScreenshotRequest::RequestScreenshot(Out / Name + TEXT(".png"), false, false);
		}
		else
		{
			UE_LOG(LogNGShots, Display, TEXT("SHOT %s gpu %.1f ms"), *Shot->GetStringField(TEXT("name")), Timed ? Gpu / Timed : 0.0);
			Next();
		}
	}
	else if (Wait % Every == 3 && Seq > 1 && Wait / Every + 1 < Seq)
	{
		Place(Shot, double(Wait / Every + 1) / (Seq - 1));
	}
}

void UNightGlassShots::Place(const TSharedPtr<FJsonObject>& Shot, double T)
{
	const FVector Eye = FMath::Lerp(Vec(Shot, TEXT("eye")), Vec(Shot, TEXT("eye2"), Vec(Shot, TEXT("eye"))), T);
	const FVector Look = FMath::Lerp(Vec(Shot, TEXT("look")), Vec(Shot, TEXT("look2"), Vec(Shot, TEXT("look"))), T);
	Camera->SetActorLocationAndRotation(Eye, (Look - Eye).Rotation());
	Camera->GetCameraComponent()->SetFieldOfView(Num(Shot, TEXT("fov"), 80));
	// A thing that turns in front of the camera (the "spin" prop).
	if (Spin && Shot->HasField(TEXT("spin")))
	{
		FRotator R = SpinFrom;
		R.Yaw += Num(Shot, TEXT("spin"), 0) * T;
		Spin->SetActorRotation(R);
	}
}

void UNightGlassShots::Next()
{
	++Index;
	Frame = 0;
	Gpu = 0;
	Timed = 0;
	for (AActor* Actor : Props) { if (Actor) { Actor->Destroy(); } }
	Props.Reset();
	Spin = nullptr;
	if (Index >= Shots.Num())
	{
		UE_LOG(LogNGShots, Display, TEXT("SHOT done"));
		FPlatformMisc::RequestExit(false);
		return;
	}
	const TSharedPtr<FJsonObject> Shot = Shots[Index]->AsObject();
	UWorld* World = GetWorld();
	const bool bNight = Shot->HasField(TEXT("night")) && Shot->GetBoolField(TEXT("night"));
	if (Sun)
	{
		Sun->GetLightComponent()->SetIntensity(bNight ? 0.03f : SunWas);
		Sun->GetLightComponent()->SetLightColor(bNight ? FLinearColor(0.45f, 0.6f, 1.f) : SunColorWas);
	}
	if (Sky) { Sky->GetLightComponent()->SetIntensity(bNight ? 1.f : SkyWas); }
	const float Brightness = float(Num(Shot, TEXT("exposure"), bNight ? 0.25 : 1.0));
	FPostProcessSettings& Settings = Exposure->Settings;
	Settings.bOverride_AutoExposureMinBrightness = Settings.bOverride_AutoExposureMaxBrightness = true;
	Settings.AutoExposureMinBrightness = Settings.AutoExposureMaxBrightness = Brightness;

	UNightGlassSubsystem* Glass = World->GetSubsystem<UNightGlassSubsystem>();
	const bool bPlain = Shot->HasField(TEXT("plain")) && Shot->GetBoolField(TEXT("plain"));
	Glass->Undress();
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	if (Shot->TryGetArrayField(TEXT("props"), List))
	{
		for (const TSharedPtr<FJsonValue>& Value : *List)
		{
			const TSharedPtr<FJsonObject> Prop = Value->AsObject();
			const FString Path = Prop->GetStringField(TEXT("mesh"));
			UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path);
			if (!Mesh) { UE_LOG(LogNGShots, Error, TEXT("SHOT no mesh %s"), *Path); continue; }
			const FVector R = Vec(Prop, TEXT("rot")); // pitch, yaw, roll
			AStaticMeshActor* Actor = World->SpawnActor<AStaticMeshActor>(Vec(Prop, TEXT("at")), FRotator(R.X, R.Y, R.Z));
			Actor->SetMobility(EComponentMobility::Movable);
			Actor->GetStaticMeshComponent()->SetStaticMesh(Mesh);
			Actor->SetActorScale3D(Vec(Prop, TEXT("scale"), FVector::OneVector));
			FString Mat;
			if (Prop->TryGetStringField(TEXT("material"), Mat))
			{
				UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, *Mat);
				for (int32 i = 0; i < Actor->GetStaticMeshComponent()->GetNumMaterials(); ++i) { Actor->GetStaticMeshComponent()->SetMaterial(i, M); }
			}
			Props.Add(Actor);
			if (Prop->HasField(TEXT("spin"))) { Spin = Actor; SpinFrom = Actor->GetActorRotation(); }
		}
	}
	if (Shot->TryGetArrayField(TEXT("lamps"), List))
	{
		for (const TSharedPtr<FJsonValue>& Value : *List)
		{
			const TSharedPtr<FJsonObject> Lamp = Value->AsObject();
			APointLight* Light = World->SpawnActor<APointLight>(Vec(Lamp, TEXT("at")), FRotator::ZeroRotator);
			UPointLightComponent* C = Cast<UPointLightComponent>(Light->GetLightComponent());
			C->SetMobility(EComponentMobility::Movable);
			C->SetIntensityUnits(ELightUnits::Candelas);
			C->SetIntensity(float(Num(Lamp, TEXT("candela"), 60)));
			const FVector Colour = Vec(Lamp, TEXT("color"), FVector(1.0, 0.62, 0.3));
			C->SetLightColor(FLinearColor(Colour.X, Colour.Y, Colour.Z));
			C->SetAttenuationRadius(float(Num(Lamp, TEXT("radius"), 1500)));
			C->SetSourceRadius(float(Num(Lamp, TEXT("size"), 8)));
			Props.Add(Light);
		}
	}
	if (bPlain) { Glass->Undress(); } else { Glass->DressAll(); }
	// DressAll runs before the spawn handler's next-frame pass: the plain pictures undo that pass too.
	bUndressNext = bPlain;
	if (bPlain)
	{
		World->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this, World]()
		{
			World->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [World]()
			{
				World->GetSubsystem<UNightGlassSubsystem>()->Undress();
			}));
		}));
	}
	Place(Shot, 0);
}
