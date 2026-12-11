#include "MALightingRig.h"

#include "CollisionQueryParams.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureCube.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MALightingShots.h"
#include "Math/RotationMatrix.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"
#include "ProceduralMeshComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "UnrealClient.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogMALighting, Log, All);

namespace
{
	bool ParseTime(const FString& Word, EMATime& Out)
	{
		if (Word.Equals(TEXT("noon"), ESearchCase::IgnoreCase) || Word.Equals(TEXT("day"), ESearchCase::IgnoreCase))
		{
			Out = EMATime::Noon;
		}
		else if (Word.Equals(TEXT("sunrise"), ESearchCase::IgnoreCase))
		{
			Out = EMATime::Sunrise;
		}
		else if (Word.Equals(TEXT("night"), ESearchCase::IgnoreCase))
		{
			Out = EMATime::Night;
		}
		else
		{
			return false;
		}
		return true;
	}

	FAutoConsoleCommandWithWorldAndArgs TimeCommand(
		TEXT("MA.Time"), TEXT("MA.Time noon|sunrise|night [seconds]"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			EMATime Time;
			if (!World || Args.Num() < 1 || !ParseTime(Args[0], Time))
			{
				return;
			}
			for (TActorIterator<AMALightingRig> It(World); It; ++It)
			{
				It->SetTime(Time, Args.Num() > 1 ? FCString::Atof(*Args[1]) : 2.5f);
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs FlashlightCommand(
		TEXT("MA.Flashlight"), TEXT("MA.Flashlight 0|1: the player's flashlight"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			for (TActorIterator<AMALightingRig> It(World); World && It; ++It)
			{
				It->SetFlashlight(Args.Num() == 0 ? !It->GetFlashlight() : FCString::Atoi(*Args[0]) != 0);
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs KeyTestCommand(
		TEXT("MA.FlashlightKeyTest"), TEXT("Presses F through the viewport and logs whether the flashlight changed"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			for (TActorIterator<AMALightingRig> It(World); World && It; ++It)
			{
				It->StartKeyTest();
			}
		}));

	/** MA.Fixture <name> <ceiling|wall|spot> x y z dx dy dz candelas r g b <none|failing|candle|buzz>, in the street's metres (y up). */
	FAutoConsoleCommandWithWorldAndArgs FixtureCommand(
		TEXT("MA.Fixture"), TEXT("MA.Fixture <name> <ceiling|wall|spot> x y z dx dy dz candelas r g b <none|failing|candle|buzz>"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (!World || Args.Num() < 13)
			{
				return;
			}
			auto N = [&Args](int32 i) { return FCString::Atof(*Args[i]); };
			const FVector At = FVector(N(2), N(4), N(3)) * 100.f;          // the street's x, y up, z -> cm, Z up
			const FVector Dir = FVector(N(5), N(7), N(6)).GetSafeNormal();
			for (TActorIterator<AMALightingRig> It(World); It; ++It)
			{
				It->AddFixture(Args[0], Args[1], At, Dir, N(8), FLinearColor(N(9), N(10), N(11)), Args[12]);
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs FixtureClearCommand(
		TEXT("MA.FixtureClear"), TEXT("Removes every lamp placed by MA.Fixture"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			for (TActorIterator<AMALightingRig> It(World); World && It; ++It)
			{
				It->ClearFixtures();
			}
		}));

	/** Tuning without a compile: MA.Set <Property> <number>, any float property of the rig (FlashlightCandelas, DarkLevel, ...). */
	FAutoConsoleCommandWithWorldAndArgs SetCommand(
		TEXT("MA.Set"), TEXT("MA.Set <Property> <number>"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (!World || Args.Num() < 2)
			{
				return;
			}
			const FFloatProperty* Property = FindFProperty<FFloatProperty>(AMALightingRig::StaticClass(), *Args[0]);
			for (TActorIterator<AMALightingRig> It(World); Property && It; ++It)
			{
				Property->SetPropertyValue_InContainer(*It, FCString::Atof(*Args[1]));
			}
			UE_LOG(LogTemp, Display, TEXT("MA.Set %s %s %s"), *Args[0], *Args[1], Property ? TEXT("ok") : TEXT("no such float property"));
		}));

	/** Toward the sun, from the street data's elevation and azimuth (its axes are x, z, y here). */
	FVector TowardSky(float Elevation, float Azimuth)
	{
		const float El = FMath::DegreesToRadians(Elevation), Az = FMath::DegreesToRadians(Azimuth);
		return FVector(FMath::Sin(Az) * FMath::Cos(El), -FMath::Cos(Az) * FMath::Cos(El), FMath::Sin(El));
	}

	float Hash01(int32 Seed, int32 Salt)
	{
		return (HashCombine(GetTypeHash(Seed), GetTypeHash(Salt * 7919 + 17)) % 10007) / 10007.f;
	}
}

AMALightingRig::AMALightingRig()
{
	PrimaryActorTick.bCanEverTick = true;
	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Movable);
	SetRootComponent(Root);

	auto Directional = [this, Root](const TCHAR* Name, int32 Index)
	{
		UDirectionalLightComponent* Light = CreateDefaultSubobject<UDirectionalLightComponent>(Name);
		Light->SetupAttachment(Root);
		Light->SetMobility(EComponentMobility::Movable);
		Light->bAtmosphereSunLight = true;
		Light->AtmosphereSunLightIndex = Index;
		Light->LightSourceAngle = 0.54f;
		Light->DynamicShadowDistanceMovableLight = 12000.f;
		return Light;
	};
	Sun = Directional(TEXT("Sun"), 0);
	Moon = Directional(TEXT("Moon"), 1);
	Moon->LightColor = FColor(150, 175, 230);
	Moon->ForwardShadingPriority = 0;
	Sun->ForwardShadingPriority = 1;

	Atmosphere = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Atmosphere"));
	Atmosphere->SetupAttachment(Root);

	SkyLight = CreateDefaultSubobject<USkyLightComponent>(TEXT("SkyLight"));
	SkyLight->SetupAttachment(Root);
	SkyLight->SetMobility(EComponentMobility::Movable);
	SkyLight->bRealTimeCapture = true;
	SkyLight->bLowerHemisphereIsBlack = false;

	Fog = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("Fog"));
	Fog->SetupAttachment(Root);
	Fog->bEnableVolumetricFog = true;
	Fog->FogHeightFalloff = 0.05f;
	Fog->VolumetricFogDistance = 6000.f;

	// Clouds: the engine's own simple volumetric clouds, lit by the sun, the moon and the sky, so the sky is no flat gradient.
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> CloudMaterial(TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst"));
	Clouds = CreateDefaultSubobject<UVolumetricCloudComponent>(TEXT("Clouds"));
	Clouds->SetupAttachment(Root);
	Clouds->SetMaterial(CloudMaterial.Object);
	Clouds->SetLayerBottomAltitude(2.f);
	Clouds->SetLayerHeight(5.f);
	Clouds->SetTracingMaxDistance(60.f);
	Clouds->SetViewSampleCountScale(0.7f);

	Post = CreateDefaultSubobject<UPostProcessComponent>(TEXT("Post"));
	Post->SetupAttachment(Root);
	Post->bUnbound = true;
	Post->Priority = 1.f;

	static ConstructorHelpers::FObjectFinder<UTextureCube> CubeMap(TEXT("/Engine/EngineResources/GrayLightTextureCube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderMesh(TEXT("/Engine/BasicShapes/Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeMesh(TEXT("/Engine/BasicShapes/Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereMesh(TEXT("/Engine/BasicShapes/Sphere"));
	AmbientCube = CubeMap.Object;
	Cylinder = CylinderMesh.Object;
	Cube = CubeMesh.Object;
	Sphere = SphereMesh.Object;

	Now = From = Preset(EMATime::Noon);
}

FMASky AMALightingRig::Preset(EMATime T)
{
	switch (T)
	{
	case EMATime::Sunrise:
		return { 9.f, 82.f, 3.2f, FLinearColor(1.f, 0.62f, 0.38f), 0.f, 1.5f, FLinearColor(0.10f, 0.08f, 0.09f),
			0.022f, FLinearColor(0.09f, 0.055f, 0.05f), 0.45f, 2.2f, 0.05f, 0.35f, 0.10f, 0.9f };
	case EMATime::Night:
		return { -25.f, 285.f, 0.f, FLinearColor(1.f, 0.6f, 0.35f), 0.07f, 1.0f, FLinearColor(0.012f, 0.012f, 0.016f),
			0.018f, FLinearColor(0.0035f, 0.0045f, 0.008f), 0.085f, 0.8f, 0.015f, 1.f, 0.30f, 0.55f };
	default:
		return { 46.f, 215.f, 6.f, FLinearColor(1.f, 0.945f, 0.86f), 0.f, 1.1f, FLinearColor(0.18f, 0.17f, 0.16f),
			0.006f, FLinearColor(0.02f, 0.03f, 0.045f), 1.0f, 3.2f, 0.10f, 0.f, 0.f, 0.f };
	}
}

FMASky AMALightingRig::Blend(const FMASky& A, const FMASky& B, float T)
{
	auto L = [T](float X, float Y) { return FMath::Lerp(X, Y, T); };
	auto C = [T](const FLinearColor& X, const FLinearColor& Y) { return FMath::Lerp(X, Y, T); };
	// Exposure is a ratio: blend it in stops.
	return { L(A.SunElevation, B.SunElevation), L(A.SunAzimuth, B.SunAzimuth), L(A.SunLux, B.SunLux), C(A.SunColor, B.SunColor),
		L(A.MoonLux, B.MoonLux), L(A.SkyIntensity, B.SkyIntensity), C(A.LowerHemisphere, B.LowerHemisphere),
		L(A.FogDensity, B.FogDensity), C(A.FogColor, B.FogColor), FMath::Pow(2.f, L(FMath::Log2(A.Exposure), FMath::Log2(B.Exposure))),
		L(A.IndoorStops, B.IndoorStops), L(A.IndoorAmbient, B.IndoorAmbient), L(A.Lamps, B.Lamps),
		L(A.WindowsLit, B.WindowsLit), L(A.WindowGlow, B.WindowGlow) };
}

void AMALightingRig::RemoveLevelSky()
{
	// The grey street comes with its own sun, sky and exposure: this rig replaces them.
	TArray<AActor*> Old;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		AActor* A = *It;
		if (A != this && (A->IsA<ADirectionalLight>() || A->IsA<ASkyLight>() || A->IsA<APostProcessVolume>()
			|| A->FindComponentByClass<USkyAtmosphereComponent>()))
		{
			Old.Add(A);
		}
	}
	for (AActor* A : Old)
	{
		A->Destroy();
	}
	if (Old.Num())
	{
		Atmosphere->MarkRenderStateDirty();
		SkyLight->MarkRenderStateDirty();
		Sun->MarkRenderStateDirty();
	}
}

/** The chosen settings (unreal/Config/DefaultGame.ini, [MALighting.Chosen]): any float of the rig, by name. */
void AMALightingRig::LoadChosen()
{
	TArray<FString> Lines;
	GConfig->GetSection(TEXT("MALighting.Chosen"), Lines, GGameIni);
	for (const FString& Line : Lines)
	{
		FString Name, Value;
		const FFloatProperty* Property = Line.Split(TEXT("="), &Name, &Value)
			? FindFProperty<FFloatProperty>(StaticClass(), *Name.TrimStartAndEnd()) : nullptr;
		if (Property)
		{
			Property->SetPropertyValue_InContainer(this, FCString::Atof(*Value));
		}
		UE_LOG(LogMALighting, Display, TEXT("MALIGHT chosen %s%s"), *Line, Property ? TEXT("") : TEXT(": no such float property"));
	}
}

void AMALightingRig::BeginPlay()
{
	Super::BeginPlay();
	RemoveLevelSky();
	const IConsoleVariable* Extended = IConsoleManager::Get().FindConsoleVariable(TEXT("r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange"));
	bLuminanceIsEV = Extended && Extended->GetInt() != 0;
	LoadChosen();
	BuildLamps();
	BuildWindows();

	EMATime Start = Time;
	FString Word;
	if (FParse::Value(FCommandLine::Get(), TEXT("MATime="), Word))
	{
		ParseTime(Word, Start);
	}
	SetTime(Start, 0.f);
	UE_LOG(LogMALighting, Display, TEXT("MALIGHT %d lamps, %d windows (%d lit at this time), %d buildings, exposure in %s"),
		LampSpots.Num(), Windows.Num(), CountLitWindows(), Buildings.Num(), bLuminanceIsEV ? TEXT("EV") : TEXT("luminance"));

	const FString Shots = FPlatformMisc::GetEnvironmentVariable(TEXT("MA_SHOTS")); // reports only
	if (!Shots.IsEmpty())
	{
		AMALightingShots* Runner = GetWorld()->SpawnActor<AMALightingShots>();
		Runner->Rig = this;
		Runner->Folder = Shots;
	}
}

void AMALightingRig::BuildLamps()
{
	if (LampGlowMaterial)
	{
		LampMid = UMaterialInstanceDynamic::Create(LampGlowMaterial, this);
		FlickerMid = UMaterialInstanceDynamic::Create(LampGlowMaterial, this);
	}
	auto Part = [this](const FTransform& Post_, UStaticMesh* Mesh, const FVector& At, const FVector& Size,
		const FRotator& Turn, UMaterialInterface* Material, bool bSolid)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetStaticMesh(Mesh);
		C->SetMobility(EComponentMobility::Movable);
		C->SetupAttachment(GetRootComponent());
		C->SetWorldTransform(FTransform(Turn, At, Size / 100.f) * Post_); // the basic shapes are 100 cm
		C->SetCollisionProfileName(bSolid ? TEXT("BlockAll") : TEXT("NoCollision"));
		if (Material)
		{
			C->SetMaterial(0, Material);
		}
		C->RegisterComponent();
		return C;
	};
	int32 Number = 0;
	for (const FTransform& P : LampPosts)
	{
		Part(P, Cylinder, FVector(0, 0, 20), FVector(26, 26, 40), FRotator::ZeroRotator, PoleMaterial, true);
		Part(P, Cylinder, FVector(0, 0, 200), FVector(11, 11, 400), FRotator::ZeroRotator, PoleMaterial, true);
		Part(P, Cube, FVector(42, 0, 397), FVector(90, 6, 7), FRotator::ZeroRotator, PoleMaterial, false);
		Part(P, Cube, FVector(88, 0, 396), FVector(46, 30, 14), FRotator::ZeroRotator, PoleMaterial, false);
		UMaterialInstanceDynamic* Mid = Number == FlickerLamp ? FlickerMid : LampMid;
		// The glowing glass under the hood casts no shadow: the light is inside it.
		Part(P, Cube, FVector(88, 0, 386), FVector(36, 22, 7), FRotator::ZeroRotator, Mid, false)->SetCastShadow(false);

		const FVector Bulb = P.TransformPosition(FVector(88, 0, 378));
		USpotLightComponent* Spot = NewObject<USpotLightComponent>(this);
		Spot->SetMobility(EComponentMobility::Movable);
		Spot->SetupAttachment(GetRootComponent());
		Spot->SetWorldLocationAndRotation(Bulb, FRotator(-90.f, P.Rotator().Yaw, 0.f));
		Spot->IntensityUnits = ELightUnits::Candelas;
		Spot->AttenuationRadius = 1500.f;
		Spot->InnerConeAngle = 35.f;
		Spot->OuterConeAngle = 78.f;
		Spot->SourceRadius = 9.f;
		Spot->LightColor = FColor(255, 196, 128);
		Spot->VolumetricScatteringIntensity = 1.6f;
		Spot->MaxDrawDistance = 6000.f;
		Spot->MaxDistanceFadeRange = 1000.f;
		Spot->RegisterComponent();
		LampSpots.Add(Spot);

		// What the hood's glass throws sideways: walls and the post itself catch a little.
		UPointLightComponent* Halo = NewObject<UPointLightComponent>(this);
		Halo->SetMobility(EComponentMobility::Movable);
		Halo->SetupAttachment(GetRootComponent());
		Halo->SetWorldLocation(Bulb - FVector(0, 0, 12));
		Halo->IntensityUnits = ELightUnits::Candelas;
		Halo->AttenuationRadius = 900.f;
		Halo->LightColor = FColor(255, 196, 128);
		Halo->CastShadows = false;
		Halo->VolumetricScatteringIntensity = 0.5f;
		Halo->MaxDrawDistance = 4000.f;
		Halo->MaxDistanceFadeRange = 1000.f;
		Halo->RegisterComponent();
		LampHalos.Add(Halo);
		++Number;
	}
}

float AMALightingRig::WindowRoll(const FMAWindow& W) const
{
	return Hash01(W.Seed, 1);
}

void AMALightingRig::BuildWindows()
{
	if (!WindowMaterial || Windows.Num() == 0)
	{
		return;
	}
	WindowGlowMid = UMaterialInstanceDynamic::Create(WindowMaterial, this);
	WindowMesh = NewObject<UProceduralMeshComponent>(this);
	WindowMesh->SetMobility(EComponentMobility::Movable);
	WindowMesh->SetupAttachment(GetRootComponent());
	WindowMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WindowMesh->SetCastShadow(false);
	WindowMesh->bAffectDistanceFieldLighting = false;
	WindowMesh->RegisterComponent();
	WindowMesh->SetWorldTransform(FTransform::Identity);

	const FLinearColor Colours[] = {
		FLinearColor(1.00f, 0.60f, 0.26f), FLinearColor(1.00f, 0.72f, 0.42f), FLinearColor(1.00f, 0.52f, 0.20f),
		FLinearColor(0.96f, 0.82f, 0.60f), FLinearColor(0.45f, 0.62f, 1.00f) /* a screen */ };

	TArray<FVector> Verts, Normals;
	TArray<int32> Tris;
	TArray<FVector2D> UV0, UV1, UV2, UV3;
	TArray<FLinearColor> Tints;
	for (const FMAWindow& W : Windows)
	{
		const FVector Across = FVector::CrossProduct(FVector::UpVector, W.Out).GetSafeNormal();
		float MinU = 1e9f, MaxU = -1e9f, MinV = 1e9f, MaxV = -1e9f;
		for (const FVector& P : W.Tris)
		{
			const float U = FVector::DotProduct(P - W.Centre, Across), V = P.Z - W.Centre.Z;
			MinU = FMath::Min(MinU, U); MaxU = FMath::Max(MaxU, U);
			MinV = FMath::Min(MinV, V); MaxV = FMath::Max(MaxV, V);
		}
		const float Pick = Hash01(W.Seed, 2);
		const FLinearColor Tint = Colours[Pick < 0.34f ? 0 : Pick < 0.60f ? 1 : Pick < 0.78f ? 2 : Pick < 0.94f ? 3 : 4];
		const float Roll = WindowRoll(W), Strength = 0.45f + 0.75f * Hash01(W.Seed, 3), Curtain = Hash01(W.Seed, 4);
		const FVector2D Size(FMath::Max(MaxU - MinU, 1.f), FMath::Max(MaxV - MinV, 1.f)); // cm: the room behind is drawn to it
		const FVector2D Rooms2(Hash01(W.Seed, 5), Hash01(W.Seed, 6));
		for (int32 i = 0; i + 2 < W.Tris.Num(); i += 3)
		{
			FVector A = W.Tris[i], B = W.Tris[i + 1], C = W.Tris[i + 2];
			// Unreal's front face: (C - A) x (B - A) points out.
			if (FVector::DotProduct(FVector::CrossProduct(C - A, B - A), W.Out) < 0)
			{
				Swap(B, C);
			}
			for (const FVector& P : { A, B, C })
			{
				Tris.Add(Verts.Num());
				Verts.Add(P + W.Out * 0.4f);
				Normals.Add(W.Out);
				const float U = FVector::DotProduct(P - W.Centre, Across), V = P.Z - W.Centre.Z;
				UV0.Add(FVector2D((U - MinU) / FMath::Max(MaxU - MinU, 1.f), (V - MinV) / FMath::Max(MaxV - MinV, 1.f)));
				UV1.Add(FVector2D(Roll, Curtain));
				UV2.Add(Size);
				UV3.Add(Rooms2);
				Tints.Add(FLinearColor(Tint.R, Tint.G, Tint.B, Strength / 1.2f));
			}
		}
	}
	WindowMesh->CreateMeshSection_LinearColor(0, Verts, Tris, Normals, UV0, UV1, UV2, UV3, Tints,
		TArray<FProcMeshTangent>(), false, false);
	WindowMesh->SetMaterial(0, WindowGlowMid);

	for (int32 i = 0; i < RoomLightCount; ++i)
	{
		UPointLightComponent* Room = NewObject<UPointLightComponent>(this);
		Room->SetMobility(EComponentMobility::Movable);
		Room->SetupAttachment(GetRootComponent());
		Room->IntensityUnits = ELightUnits::Candelas;
		Room->AttenuationRadius = 650.f;
		Room->SourceRadius = 20.f;
		Room->VolumetricScatteringIntensity = 0.f;
		Room->RegisterComponent();
		Room->SetVisibility(false);
		Rooms.Add(Room);
	}

	for (int32 i = 0; i < 2; ++i)
	{
		USpotLightComponent* Shaft = NewObject<USpotLightComponent>(this);
		Shaft->SetMobility(EComponentMobility::Movable);
		Shaft->SetupAttachment(GetRootComponent());
		Shaft->IntensityUnits = ELightUnits::Candelas;
		Shaft->AttenuationRadius = 1800.f;
		Shaft->InnerConeAngle = 12.f;
		Shaft->OuterConeAngle = 24.f;
		Shaft->SourceRadius = 60.f;
		Shaft->LightColor = FColor(150, 175, 255);
		Shaft->VolumetricScatteringIntensity = 3.f;
		Shaft->SetCastShadows(true);   // the wall frames it: only the window lets it in
		Shaft->RegisterComponent();
		Shaft->SetVisibility(false);
		Shafts.Add(Shaft);
	}

	Flash = NewObject<USpotLightComponent>(this);
	Flash->SetMobility(EComponentMobility::Movable);
	Flash->SetupAttachment(GetRootComponent());
	Flash->IntensityUnits = ELightUnits::Candelas;
	Flash->SourceRadius = 2.5f;
	Flash->SetCastShadows(true);
	Flash->RegisterComponent();
	Flash->SetVisibility(false);
}

int32 AMALightingRig::CountLitWindows() const
{
	int32 N = 0;
	for (const FMAWindow& W : Windows)
	{
		N += WindowRoll(W) < Now.WindowsLit ? 1 : 0;
	}
	return N;
}

/** The rooms behind the lit windows nearest the eye get a real light, so they are lit from inside. */
void AMALightingRig::TickRooms(const FVector& Eye)
{
	if (Rooms.Num() == 0)
	{
		return;
	}
	TArray<TPair<float, int32>> Near;
	if (Now.WindowGlow > 0.01f)
	{
		for (int32 i = 0; i < Windows.Num(); ++i)
		{
			const float D = FVector::DistSquared(Windows[i].Centre, Eye);
			if (WindowRoll(Windows[i]) < Now.WindowsLit && D < FMath::Square(3000.f))
			{
				Near.Emplace(D, i);
			}
		}
		Near.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
	}
	for (int32 i = 0; i < Rooms.Num(); ++i)
	{
		const bool bOn = i < Near.Num();
		Rooms[i]->SetVisibility(bOn);
		if (bOn)
		{
			const FMAWindow& W = Windows[Near[i].Value];
			const float Pick = Hash01(W.Seed, 2);
			Rooms[i]->SetWorldLocation(W.Centre - W.Out * 140.f + FVector(0, 0, 40));
			// Most are lamps; a few are a screen's blue.
			Rooms[i]->SetLightColor(Pick < 0.94f ? FLinearColor::White : FLinearColor(0.45f, 0.62f, 1.f));
			Rooms[i]->SetUseTemperature(Pick < 0.94f);
			Rooms[i]->SetTemperature(InsideKelvin);
			Rooms[i]->SetIntensity(RoomCandelas * WindowsOn * Now.WindowGlow * (0.6f + 0.8f * Hash01(W.Seed, 3)) * (1.f - FMath::Clamp(DarkLevel, 0.f, 1.f) * Indoors));
		}
	}
}

/** In a dark room, cold light falls in through the windows nearest the eye, as moonlight and the street's glow do: a ray, framed by the window. */
void AMALightingRig::TickShafts(const FVector& Eye)
{
	const float Dark = FMath::Clamp(DarkLevel, 0.f, 1.f) * Indoors;
	const float Ramp = FMath::Clamp((Dark - DarkShaftFrom) / FMath::Max(1.f - DarkShaftFrom, 0.01f), 0.f, 1.f);
	TArray<TPair<float, int32>> Near;
	if (Ramp > 0.01f)
	{
		for (int32 i = 0; i < Windows.Num(); ++i)
		{
			const float D = FVector::DistSquared(Windows[i].Centre, Eye);
			if (D < FMath::Square(1700.f) && Windows[i].Centre.Z > Eye.Z - 150.f && Windows[i].Centre.Z < Eye.Z + 250.f)
			{
				Near.Emplace(D, i);
			}
		}
		Near.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
	}
	for (int32 s = 0; s < Shafts.Num(); ++s)
	{
		const bool bOn = s < Near.Num();
		Shafts[s]->SetVisibility(bOn);
		if (bOn)
		{
			const FMAWindow& W = Windows[Near[s].Value];
			// From outside the window, a little above it, slanting down into the room.
			Shafts[s]->SetWorldLocationAndRotation(W.Centre + W.Out * 300.f + FVector(0, 0, 150.f), (-W.Out + FVector(0, 0, -0.5f)).Rotation());
			Shafts[s]->SetOuterConeAngle(DarkShaftCone);
			Shafts[s]->SetInnerConeAngle(DarkShaftCone * 0.5f);
			Shafts[s]->SetSourceRadius(DarkShaftSource);
			Shafts[s]->SetIntensity(DarkShaftCandelas * Ramp * (FixtureHold >= 0.f ? FixtureHold : 1.f));
			Shafts[s]->SetLightColor(FMath::Lerp(FLinearColor(0.31f, 0.43f, 1.f), FLinearColor(1.f, 0.62f, 0.30f), FMath::Clamp(DarkShaftWarm, 0.f, 1.f)));
		}
	}
}

/** How a fixture's light moves: 0 steady; 1 failing (mostly on, a buzz of dips, as the street lamp); 2 candle; 3 buzz. */
static float FixtureFlicker(int32 Profile, float T, int32 Seed)
{
	switch (Profile)
	{
	case 1:
		if (Hash01(FMath::FloorToInt(T * 0.6f) + Seed, 11) < 0.22f)
		{
			return Hash01(FMath::FloorToInt(T * 11.f) + Seed, 12) < 0.5f ? 0.12f : 0.85f;
		}
		return 1.f;
	case 2:
		return FMath::Clamp(0.85f + 0.22f * FMath::PerlinNoise1D(T * 2.1f + Seed * 3.7f) + 0.10f * FMath::PerlinNoise1D(T * 7.3f + Seed * 1.3f), 0.35f, 1.2f);
	case 3:
		return 0.86f + 0.14f * Hash01(FMath::FloorToInt(T * 30.f) + Seed, 13);
	default:
		return 1.f;
	}
}

void AMALightingRig::ClearFixtures()
{
	for (FFixture& F : Fixtures)
	{
		if (F.Light) { F.Light->DestroyComponent(); }
		if (F.Shade) { F.Shade->DestroyComponent(); }
	}
	Fixtures.Reset();
}

void AMALightingRig::AddFixture(const FString& Name, const FString& Kind, const FVector& At, const FVector& Dir, float Candelas,
	const FLinearColor& Colour, const FString& Flicker)
{
	FFixture F;
	F.Name = Name;
	F.Base = Candelas;
	F.Seed = GetTypeHash(Name) % 1000;
	F.Profile = Flicker == TEXT("failing") ? 1 : Flicker == TEXT("candle") ? 2 : Flicker == TEXT("buzz") ? 3 : 0;
	const bool bPoint = Kind == TEXT("ceiling");
	FVector ShadeSize(0.3f, 0.3f, 0.1f); // the lamp's body, from the basic sphere (1 m across)
	UStaticMesh* ShadeMesh = Sphere;
	if (bPoint)
	{
		UPointLightComponent* Bulb = NewObject<UPointLightComponent>(this);
		Bulb->SetMobility(EComponentMobility::Movable);
		Bulb->SetupAttachment(GetRootComponent());
		Bulb->IntensityUnits = ELightUnits::Candelas;
		Bulb->AttenuationRadius = 900.f;
		Bulb->SourceRadius = 14.f;
		Bulb->SetCastShadows(true);
		Bulb->VolumetricScatteringIntensity = 1.2f;
		Bulb->SetLightColor(Colour);
		Bulb->RegisterComponent();
		Bulb->SetWorldLocation(At);
		F.Light = Bulb;
	}
	else
	{
		USpotLightComponent* Spot = NewObject<USpotLightComponent>(this);
		Spot->SetMobility(EComponentMobility::Movable);
		Spot->SetupAttachment(GetRootComponent());
		Spot->IntensityUnits = ELightUnits::Candelas;
		Spot->AttenuationRadius = 800.f;
		Spot->SourceRadius = 6.f;
		const bool bDoor = Kind == TEXT("door");   // light spilling out of an open door: a wide cone from the doorway
		Spot->InnerConeAngle = bDoor ? 25.f : Kind == TEXT("wall") ? 30.f : 15.f;
		Spot->OuterConeAngle = bDoor ? 65.f : Kind == TEXT("wall") ? 85.f : 40.f;
		Spot->SetCastShadows(true);
		Spot->VolumetricScatteringIntensity = 1.2f;
		Spot->SetLightColor(Colour);
		Spot->RegisterComponent();
		Spot->SetWorldLocationAndRotation(bDoor ? At + Dir * 6.f : At, Dir.Rotation());   // a door's light starts at the wall's face
		F.Light = Spot;
		ShadeSize = bDoor ? FVector(0.03f, 0.9f, 2.1f) : FVector(0.12f, 0.08f, 0.16f);   // a door: the lit room seen through it, a glowing panel
		ShadeMesh = Cube;
	}
	const bool bByKelvin = Colour.R + Colour.G + Colour.B <= 0.f;
	if (bByKelvin && F.Light)
	{
		F.Light->SetLightColor(FLinearColor::White);
		F.Light->SetUseTemperature(true);
		F.Light->SetTemperature(InsideKelvin);
	}
	if (ShadeMesh)
	{
		UStaticMeshComponent* Shade = NewObject<UStaticMeshComponent>(this);
		Shade->SetStaticMesh(ShadeMesh);
		Shade->SetMobility(EComponentMobility::Movable);
		Shade->SetupAttachment(GetRootComponent());
		Shade->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Shade->SetCastShadow(false);
		if (LampGlowMaterial)
		{
			F.Glow = UMaterialInstanceDynamic::Create(LampGlowMaterial, this);
			Shade->SetMaterial(0, F.Glow);
			F.Glow->SetVectorParameterValue(TEXT("Colour"), bByKelvin ? FLinearColor::MakeFromColorTemperature(InsideKelvin) : Colour);
		}
		Shade->RegisterComponent();
		const FVector Back = (bPoint || Kind == TEXT("door")) ? FVector::ZeroVector : -Dir * 5.f;   // a sconce's body sits just behind its light
		// A door's panel stands upright (only turned to face along the floor), not leaning with the spill's slope.
		const FRotator ShadeTurn = bPoint ? FRotator::ZeroRotator : Kind == TEXT("door") ? FRotator(0.f, Dir.Rotation().Yaw, 0.f) : Dir.Rotation();
		Shade->SetWorldLocationAndRotation(At + Back, ShadeTurn);
		Shade->SetWorldScale3D(ShadeSize);
		F.Shade = Shade;
	}
	Fixtures.Add(F);
}

void AMALightingRig::TickFixtures()
{
	const float T = GetWorld()->GetTimeSeconds();
	for (FFixture& F : Fixtures)
	{
		const float Share = FixtureHold >= 0.f ? FixtureHold : FixtureFlicker(F.Profile, T, F.Seed);
		if (F.Light)
		{
			F.Light->SetIntensity(F.Base * Share);
			F.Light->SetVisibility(Share > 0.001f);
		}
		if (F.Glow)
		{
			F.Glow->SetScalarParameterValue(TEXT("Glow"), Share);
		}
	}
}

void AMALightingRig::TickLamps()
{
	const float T = GetWorld()->GetTimeSeconds();
	// One lamp on failing power: mostly on, with a buzz of dips now and then.
	float Flicker = 1.f;
	if (Hash01(FMath::FloorToInt(T * 0.6f), 11) < 0.22f)
	{
		Flicker = Hash01(FMath::FloorToInt(T * 11.f), 12) < 0.5f ? 0.12f : 0.85f;
	}
	// A lamp this far from the camera is past its MaxDrawDistance, so it keeps what it last had until the camera comes near.
	constexpr float LampReach = 6500.f;
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	FVector View = FVector::ZeroVector;
	FRotator Look = FRotator::ZeroRotator;
	if (Player)
	{
		Player->GetPlayerViewPoint(View, Look);
	}
	for (int32 i = 0; i < LampSpots.Num(); ++i)
	{
		// What a lamp holds is what it was last given. bUseTemperature is off until its first update, which every lamp gets.
		if (Player && LampSpots[i]->bUseTemperature
			&& FVector::DistSquared(LampSpots[i]->GetComponentLocation(), View) > FMath::Square(LampReach))
		{
			continue;
		}
		const float K = Now.Lamps * (i == FlickerLamp ? Flicker : 1.f);
		const bool bOn = K > 0.001f;
		const TPair<ULocalLightComponent*, float> Parts[] = { { LampSpots[i], LampCandelas * K }, { LampHalos[i], LampCandelas * 0.12f * K } };
		for (const TPair<ULocalLightComponent*, float>& Part : Parts)
		{
			ULocalLightComponent* Light = Part.Key;
			if (Light->Intensity != Part.Value)
			{
				Light->SetIntensity(Part.Value);
			}
			if (Light->GetVisibleFlag() != bOn)
			{
				Light->SetVisibility(bOn);
			}
			if (!Light->bUseTemperature || Light->Temperature != OutsideKelvin)
			{
				Light->SetLightColor(FLinearColor::White);
				Light->SetUseTemperature(true);
				Light->SetTemperature(OutsideKelvin);
			}
		}
	}
	if (LampMid)
	{
		const float Lit = LampCandelas > 0.f ? Now.Lamps : 0.f;
		LampMid->SetScalarParameterValue(TEXT("Glow"), Lit);
		FlickerMid->SetScalarParameterValue(TEXT("Glow"), Lit * Flicker);
		const FLinearColor Colour = FLinearColor::MakeFromColorTemperature(OutsideKelvin);
		LampMid->SetVectorParameterValue(TEXT("Colour"), Colour);
		FlickerMid->SetVectorParameterValue(TEXT("Colour"), Colour);
	}
}

void AMALightingRig::Apply(const FMASky& S)
{
	const FVector ToSun = TowardSky(S.SunElevation, S.SunAzimuth);
	Sun->SetWorldRotation((-ToSun).Rotation());
	const float Closed = 1.f - 0.65f * RainAmount; // under a rain cloud the sun is a glow, not a light
	const float Dim = 1.f - (1.f - DarkSkyLeak) * FMath::Clamp(DarkLevel, 0.f, 1.f) * Indoors; // a dark room lets little of the outside in
	Sun->SetIntensity(S.SunLux * Closed * Dim);
	Sun->SetLightColor(S.SunColor);
	Sun->SetVisibility(S.SunLux > 0.005f);
	Moon->SetWorldRotation((-TowardSky(38.f, 135.f)).Rotation());
	Moon->SetIntensity(S.MoonLux * (1.f - 0.5f * RainAmount) * Dim);
	Moon->SetVisibility(S.MoonLux > 0.001f);

	SkyLight->SetIntensity(S.SkyIntensity * (1.f - 0.3f * RainAmount) * Dim);
	SkyLight->SetLowerHemisphereColor(S.LowerHemisphere);
	Fog->SetFogDensity(S.FogDensity * (1.f + 2.5f * RainAmount) * (1.f - 0.85f * Indoors) // no blue haze inside a room,
		+ DarkDust * FMath::Clamp(DarkLevel, 0.f, 1.f) * Indoors);                        // but dust in a dark one, for the rays
	Fog->SetFogInscatteringColor(S.FogColor);

	FPostProcessSettings& P = Post->Settings;
	const float Open = FMath::Pow(2.f, -S.IndoorStops * Indoors);
	auto Units = [this](float Luminance) { return bLuminanceIsEV ? FMath::Log2(Luminance / 1.2f) : Luminance; };
	P.bOverride_AutoExposureMethod = true;
	P.AutoExposureMethod = AEM_Histogram;
	P.bOverride_AutoExposureMinBrightness = true;
	P.bOverride_AutoExposureMaxBrightness = true;
	// Outdoors the eye holds still; indoors it may open up, as far as the room is dark.
	P.AutoExposureMinBrightness = Units(S.Exposure * Open);
	P.AutoExposureMaxBrightness = Units(S.Exposure * FMath::Pow(2.f, -0.35f * S.IndoorStops * Indoors));
	P.bOverride_AutoExposureSpeedUp = true;
	P.bOverride_AutoExposureSpeedDown = true;
	P.AutoExposureSpeedUp = 2.5f;
	P.AutoExposureSpeedDown = 1.2f;
	P.bOverride_AutoExposureBias = true;
	P.AutoExposureBias = FMath::Lerp(OutdoorBrightness, IndoorBrightness, Indoors);
	P.bOverride_AmbientCubemapIntensity = true;
	P.bOverride_AmbientCubemapTint = true;
	P.AmbientCubemapIntensity = S.IndoorAmbient * Indoors * (1.f - FMath::Clamp(DarkLevel, 0.f, 1.f));
	P.AmbientCubemapTint = FLinearColor(1.f, 0.84f, 0.66f); // rooms: the colour of a lamp's bounce, not a blue box
	P.AmbientCubemap = AmbientCube;
	P.bOverride_BloomIntensity = true;
	P.BloomIntensity = 0.5f;
	P.bOverride_BloomThreshold = true;
	P.BloomThreshold = 0.5f;
	P.bOverride_VignetteIntensity = true;
	P.VignetteIntensity = 0.3f;
	P.bOverride_LumenSceneLightingQuality = true;
	P.LumenSceneLightingQuality = 1.f;
	P.bOverride_LumenFinalGatherLightingUpdateSpeed = true;
	P.LumenFinalGatherLightingUpdateSpeed = 2.f;

	if (WindowGlowMid)
	{
		WindowGlowMid->SetScalarParameterValue(TEXT("LitShare"), S.WindowsLit * WindowsOn);
		WindowGlowMid->SetScalarParameterValue(TEXT("Glow"), S.WindowGlow);
		WindowMesh->SetVisibility(S.WindowGlow > 0.01f);
	}
}

float AMALightingRig::GetNightAmount() const
{
	return Now.Lamps;
}

void AMALightingRig::SetTime(EMATime NewTime, float Seconds)
{
	Time = NewTime;
	From = Now;
	BlendSeconds = Seconds;
	Alpha = Seconds > 0.f ? 0.f : 1.f;
	if (Alpha >= 1.f)
	{
		Now = Preset(Time);
		Apply(Now);
		TickLamps();
		RoomClock = 0.f;
	}
	OnTimeChanged.Broadcast(Time, Preset(Time).Lamps);
}

void AMALightingRig::ToggleNight()
{
	SetTime(Time == EMATime::Night ? EMATime::Noon : EMATime::Night);
}

bool AMALightingRig::IsIndoors(const FVector& At) const
{
	for (const FMABuilding& B : Buildings)
	{
		if (At.Z < B.Bottom || At.Z > B.Top)
		{
			continue;
		}
		bool bIn = false;
		for (int32 i = 0, j = B.Footprint.Num() - 1; i < B.Footprint.Num(); j = i++)
		{
			const FVector2D& A = B.Footprint[i];
			const FVector2D& C = B.Footprint[j];
			if ((A.Y > At.Y) != (C.Y > At.Y) && At.X < (C.X - A.X) * (At.Y - A.Y) / (C.Y - A.Y) + A.X)
			{
				bIn = !bIn;
			}
		}
		if (bIn)
		{
			return true;
		}
	}
	return false;
}

void AMALightingRig::StartKeyTest()
{
	bKeyBefore = bFlashlight;
	KeyTestTicks = 0;
	UGameViewportClient* Client = GetWorld()->GetGameViewport();
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	const FInputKeyEventArgs Args(Client ? Client->Viewport : nullptr, FInputDeviceId::CreateFromInternalId(0), EKeys::F,
		IE_Pressed, FPlatformTime::Cycles64());
	if (Client)
	{
		Client->InputKey(Args);
	}
	else if (Player)
	{
		Player->InputKey(Args);
	}
}

void AMALightingRig::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (KeyTestTicks >= 0)
	{
		++KeyTestTicks;
		UGameViewportClient* Client = GetWorld()->GetGameViewport();
		if (KeyTestTicks == 2) // the key goes up two frames after it went down
		{
			const FInputKeyEventArgs Up(Client ? Client->Viewport : nullptr, FInputDeviceId::CreateFromInternalId(0), EKeys::F,
				IE_Released, FPlatformTime::Cycles64());
			if (Client)
			{
				Client->InputKey(Up);
			}
		}
		else if (KeyTestTicks >= 5)
		{
			UE_LOG(LogMALighting, Display, TEXT("FLASHLIGHT KEY %s: F pressed, the flashlight went from %d to %d"),
				bFlashlight != bKeyBefore ? TEXT("PASS") : TEXT("FAIL"), bKeyBefore, bFlashlight);
			KeyTestTicks = -1;
		}
	}
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (Player && Player->WasInputKeyJustPressed(EKeys::N))
	{
		ToggleNight();
	}
	if (Player && Player->WasInputKeyJustPressed(EKeys::F))
	{
		bFlashlight = !bFlashlight;
	}
	if (Alpha < 1.f)
	{
		Alpha = FMath::Min(1.f, Alpha + DeltaSeconds / BlendSeconds);
		Now = Blend(From, Preset(Time), FMath::SmoothStep(0.f, 1.f, Alpha));
		RoomClock = 0.f;
	}
	FVector Eye = FVector::ZeroVector;
	FRotator Look = FRotator::ZeroRotator;
	if (Player)
	{
		Player->GetPlayerViewPoint(Eye, Look);
		// Seen from behind, what is lit and "indoors" go by the character's eyes, not the camera's.
		const APawn* Pawn = Player->GetPawn();
		if (Pawn && Player->GetViewTarget() == Pawn && FVector::Dist(Eye, Pawn->GetPawnViewLocation()) > 60.f)
		{
			Eye = Pawn->GetPawnViewLocation();
		}
	}
	Indoors = FMath::FInterpConstantTo(Indoors, IsIndoors(Eye) ? 1.f : 0.f, DeltaSeconds, 1.6f);
	Apply(Now);
	TickLamps();
	TickFixtures();
	if (Flash)
	{
		// From the hand, a little right of and below the eye, along the view.
		Flash->SetVisibility(bFlashlight);
		if (bFlashlight)
		{
			const FVector Forward = Look.Vector();
			const FVector Right = FRotationMatrix(Look).GetScaledAxis(EAxis::Y);
			Flash->SetWorldLocationAndRotation(Eye + Right * 14.f - FVector(0, 0, 12.f) + Forward * 12.f, Look);
			Flash->SetIntensity(FlashlightCandelas);
			Flash->SetInnerConeAngle(FlashlightInnerCone);
			Flash->SetOuterConeAngle(FlashlightOuterCone);
			Flash->SetAttenuationRadius(FlashlightRadius);
			Flash->SetVolumetricScatteringIntensity(FlashlightVolumetric);
			// A plain blend (not through the hues: warm to cold that way passes green).
			Flash->SetLightColor(FMath::Lerp(FLinearColor(1.f, 0.84f, 0.62f), FLinearColor(0.86f, 0.92f, 1.f), FlashlightCold));
		}
	}
	RoomClock -= DeltaSeconds;
	if (RoomClock <= 0.f)
	{
		RoomClock = 0.25f;
		TickRooms(Eye);
		TickShafts(Eye);
	}
}
