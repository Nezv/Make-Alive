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
#include "Engine/Texture.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureLightProfile.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MALightingShots.h"
#include "Math/RotationMatrix.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/PackageName.h"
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

	// B001: MAWindow.ush's hash, float for float, so the card (on the GPU) and the room's lamp (here) flicker together.
	float WHash(float X, float Y)
	{
		float Q[3] = { FMath::Frac(X * 0.1031f), FMath::Frac(Y * 0.1031f), FMath::Frac(X * 0.1031f) };
		const float D = Q[0] * (Q[1] + 33.33f) + Q[1] * (Q[2] + 33.33f) + Q[2] * (Q[0] + 33.33f);
		for (float& C : Q)
		{
			C += D;
		}
		return FMath::Frac((Q[0] + Q[1]) * Q[2]);
	}

	/** The failing profile (6.17) of one room: not every room (a quarter), mostly on, a buzz of dips. Same in MAWindow.ush. */
	float RoomFlicker(float T, float Hash6)
	{
		if (FMath::Frac(Hash6 * 37.1f) >= 0.25f)
		{
			return 1.f;
		}
		if (WHash(FMath::FloorToFloat(T * 0.6f), Hash6 * 91.7f) < 0.22f)
		{
			return WHash(FMath::FloorToFloat(T * 11.f), Hash6 * 53.3f) < 0.5f ? 0.12f : 0.85f;
		}
		return 1.f;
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
	// Never capture continuously: recapture only on time-of-day transitions (huge CPU/GPU win on RTX 3050).
	SkyLight->bRealTimeCapture = false;
	SkyLight->bLowerHemisphereIsBlack = false;
	// Mesh Distance Field AO (DFAO) paired with cached 2-cascade CSM moon shadows for grounded alley contact darkness.
	SkyLight->CastShadows = true;
	SkyLight->OcclusionMaxDistance = SkyLightOcclusionMaxDistance;
	SkyLight->Contrast = SkyLightOcclusionContrast;
	SkyLight->MinOcclusion = SkyLightMinOcclusion;

	Fog = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("Fog"));
	Fog->SetupAttachment(Root);
	Fog->bEnableVolumetricFog = true;
	Fog->FogHeightFalloff = 0.05f;
	Fog->VolumetricFogDistance = VolumetricFogDistance;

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
	if (!StreetLampIES && FPackageName::DoesPackageExist(TEXT("/Game/Authored/Lighting/IES_StreetLamp")))
	{
		StreetLampIES = LoadObject<UTextureLightProfile>(nullptr, TEXT("/Game/Authored/Lighting/IES_StreetLamp.IES_StreetLamp"));
	}
	if (!RoomFixtureIES && FPackageName::DoesPackageExist(TEXT("/Game/Authored/Lighting/IES_RoomFixture")))
	{
		RoomFixtureIES = LoadObject<UTextureLightProfile>(nullptr, TEXT("/Game/Authored/Lighting/IES_RoomFixture.IES_RoomFixture"));
	}
	if (!FlashlightIES && FPackageName::DoesPackageExist(TEXT("/Game/Authored/Lighting/IES_Flashlight")))
	{
		FlashlightIES = LoadObject<UTextureLightProfile>(nullptr, TEXT("/Game/Authored/Lighting/IES_Flashlight.IES_Flashlight"));
	}
	if (!ColorGradingLUT && FPackageName::DoesPackageExist(TEXT("/Game/Authored/Lighting/LUT_NightHorror")))
	{
		ColorGradingLUT = LoadObject<UTexture>(nullptr, TEXT("/Game/Authored/Lighting/LUT_NightHorror.LUT_NightHorror"));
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
		// Volumetric fog scattering is enabled dynamically only on the closest MaxVolumetricStreetLamps in TickLamps().
		Spot->VolumetricScatteringIntensity = 0.f;
		if (StreetLampIES)
		{
			Spot->SetIESTexture(StreetLampIES);
		}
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
		// Fill halos never scatter volumetric fog.
		Halo->VolumetricScatteringIntensity = 0.f;
		Halo->MaxDrawDistance = 4000.f;
		Halo->MaxDistanceFadeRange = 1000.f;
		Halo->RegisterComponent();
		LampHalos.Add(Halo);
		++Number;
	}
}

/** B001b: the panes of a glass wall (storefront, office curtain wall: many panes that touch, in one plane, on one floor, in one big room) get one
 *  lamp for the room instead of one each. Panes are joined when they touch (within 60 cm across, 30 cm up) in the same plane (40 cm); a run
 *  longer than 1400 cm is cut into runs of at most that, so each lamp still reaches the room's far side. A run narrower than RoomWallWidth
 *  stays what it was: one lamp per window. The lamp stands in the middle of the run, 220 cm behind the glass, 245 cm above the floor. */
void AMALightingRig::BuildRoomClusters()
{
	const int32 N = Windows.Num();
	RoomClusters.Reset();
	if (N == 0 || RoomInfo.Num() != N)
	{
		return;
	}
	TArray<int32> Parent;
	Parent.SetNumUninitialized(N);
	for (int32 i = 0; i < N; ++i)
	{
		Parent[i] = i;
	}
	auto Find = [&Parent](int32 A)
	{
		while (Parent[A] != A)
		{
			Parent[A] = Parent[Parent[A]];
			A = Parent[A];
		}
		return A;
	};
	TMap<FIntPoint, TArray<int32>> Grid;
	const float Cell = 1500.f;
	auto CellOf = [Cell](const FVector& P) { return FIntPoint(FMath::FloorToInt(P.X / Cell), FMath::FloorToInt(P.Y / Cell)); };
	for (int32 i = 0; i < N; ++i)
	{
		Grid.FindOrAdd(CellOf(Windows[i].Centre)).Add(i);
	}
	for (int32 i = 0; i < N; ++i)
	{
		const FMAWindow& A = Windows[i];
		const FRoomInfo& IA = RoomInfo[i];
		const FIntPoint C = CellOf(A.Centre);
		for (int32 dx = -1; dx <= 1; ++dx)
		{
			for (int32 dy = -1; dy <= 1; ++dy)
			{
				const TArray<int32>* List = Grid.Find(FIntPoint(C.X + dx, C.Y + dy));
				if (!List)
				{
					continue;
				}
				for (const int32 j : *List)
				{
					if (j <= i)
					{
						continue;
					}
					const FMAWindow& B = Windows[j];
					const FRoomInfo& IB = RoomInfo[j];
					const FVector D = B.Centre - A.Centre;
					if (A.Floor != B.Floor || FVector::DotProduct(A.Out, B.Out) < 0.98f || FMath::Abs(FVector::DotProduct(D, A.Out)) > 40.f)
					{
						continue;
					}
					const float Du = FVector::DotProduct(D, IA.Across);
					const float UGap = FMath::Max(IA.MinU, Du + IB.MinU) - FMath::Min(IA.MaxU, Du + IB.MaxU);
					const float VGap = FMath::Max(A.Centre.Z + IA.MinV, B.Centre.Z + IB.MinV) - FMath::Min(A.Centre.Z + IA.MaxV, B.Centre.Z + IB.MaxV);
					if (UGap <= 60.f && VGap <= 30.f)
					{
						Parent[Find(j)] = Find(i);
					}
				}
			}
		}
	}
	TMap<int32, TArray<int32>> Groups;
	for (int32 i = 0; i < N; ++i)
	{
		Groups.FindOrAdd(Find(i)).Add(i);
	}
	const float MaxRun = 1400.f;
	int32 PaneCount = 0;
	for (TPair<int32, TArray<int32>>& G : Groups)
	{
		TArray<int32>& M = G.Value;
		if (M.Num() < 2)
		{
			continue;
		}
		const FVector Axis = RoomInfo[M[0]].Across;
		const FVector Origin = Windows[M[0]].Centre;
		auto Key = [&](int32 w) { return FVector::DotProduct(Windows[w].Centre - Origin, Axis); };
		M.Sort([&](int32 A, int32 B) { return Key(A) < Key(B); });
		for (int32 RunFrom = 0; RunFrom < M.Num();)
		{
			int32 RunTo = RunFrom;
			const float Start = Key(M[RunFrom]) + RoomInfo[M[RunFrom]].MinU;
			while (RunTo + 1 < M.Num() && Key(M[RunTo + 1]) + RoomInfo[M[RunTo + 1]].MaxU - Start <= MaxRun)
			{
				++RunTo;
			}
			float U0 = 1e9f, U1 = -1e9f, Z0 = 1e9f, Z1 = -1e9f;
			for (int32 k = RunFrom; k <= RunTo; ++k)
			{
				const int32 w = M[k];
				U0 = FMath::Min(U0, Key(w) + RoomInfo[w].MinU); U1 = FMath::Max(U1, Key(w) + RoomInfo[w].MaxU);
				Z0 = FMath::Min(Z0, Windows[w].Centre.Z + RoomInfo[w].MinV); Z1 = FMath::Max(Z1, Windows[w].Centre.Z + RoomInfo[w].MaxV);
			}
			const float Width = U1 - U0;
			if (RunTo > RunFrom && Width >= RoomWallWidth)
			{
				FRoomCluster Cl;
				Cl.Width = Width;
				Cl.Radius = FMath::Clamp(0.5f * Width + 650.f, 750.f, 1500.f);
				FVector Out = FVector::ZeroVector;
				FLinearColor Tint(0, 0, 0, 0);
				float Weight = 0.f;
				for (int32 k = RunFrom; k <= RunTo; ++k)
				{
					const int32 w = M[k];
					Cl.Members.Add(w);
					Out += Windows[w].Out;
					if (!RoomInfo[w].bScreen)
					{
						Tint += RoomInfo[w].Tint * RoomInfo[w].Strength;
						Weight += RoomInfo[w].Strength;
					}
				}
				Out = Out.GetSafeNormal();
				const FLinearColor Mix = Weight > 0.f ? FLinearColor(Tint.R / Weight, Tint.G / Weight, Tint.B / Weight, 1.f) : RoomInfo[Cl.Members[0]].Tint;
				// The middle of the run, on the first pane's plane; the floor is the glass's foot (a storefront) or a sill below it.
				const FVector OnGlass = Origin + Axis * (0.5f * (U0 + U1));
				const float Floor = Z0 - (Z1 - Z0 > 230.f ? 4.f : 90.f);
				const FVector Lamp(OnGlass.X - Out.X * 220.f, OnGlass.Y - Out.Y * 220.f, Floor + 245.f);
				const int32 Id = RoomClusters.Num();
				for (const int32 w : Cl.Members)
				{
					RoomInfo[w].Cluster = Id;
					RoomInfo[w].Lamp = Lamp;
					RoomInfo[w].Tint = Mix;
					RoomInfo[w].bScreen = false;
				}
				PaneCount += Cl.Members.Num();
				RoomClusters.Add(MoveTemp(Cl));
			}
			RunFrom = RunTo + 1;
		}
	}
	UE_LOG(LogTemp, Display, TEXT("MALIGHT glass walls: %d, with %d panes of %d windows"), RoomClusters.Num(), PaneCount, N);
}

/** The reach of this window's room lamp (cm), with shadows or, as a cheaper fill that would shine through walls, without. */
float AMALightingRig::RoomRadius(int32 WindowIndex, bool bShadow) const
{
	if (!RoomInfo.IsValidIndex(WindowIndex))
	{
		return 700.f;
	}
	const FRoomInfo& Info = RoomInfo[WindowIndex];
	if (Info.Cluster >= 0)
	{
		return RoomClusters[Info.Cluster].Radius * (bShadow ? 1.f : 0.65f);
	}
	return Info.bScreen ? 380.f : bShadow ? 700.f : 450.f;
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
	RoomInfo.Reset();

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

		// B001: where MAWindow.ush puts the room's lamp (its box, in the window's own frame: x across, y up from the window's
		// middle, z into the room), so the real lamp stands where the card's lamp does, and with the same colour and strength.
		{
			const float Hx = Rooms2.X, Hy = Rooms2.Y, Wd = Size.X, Ht = Size.Y;
			const float Depth = 300.f + 260.f * Hx;
			const float RoomW = FMath::Max(Wd + 140.f, 330.f + 280.f * Hy);
			const float Shift = (Hx * 2.f - 1.f) * (RoomW - Wd) * 0.42f;
			const float XL = -(RoomW * 0.5f + Shift), XR = RoomW * 0.5f - Shift;
			const float Sill = Ht > 230.f ? 4.f : 75.f + 30.f * Hy;
			const float Floor = -(Ht * 0.5f + Sill);
			const float Ceil = Floor + FMath::Max(275.f, Ht + 40.f);
			FRoomInfo Info;
			Info.Tint = Tint;
			Info.Strength = Strength / 1.2f;
			Info.bScreen = Tint.B > Tint.R;
			Info.Hash6 = Hy;
			Info.Across = Across;
			Info.MinU = MinU; Info.MaxU = MaxU; Info.MinV = MinV; Info.MaxV = MaxV;
			// The card's room is a box of its own; the real one is not. The lamp stays near the window and under an ordinary ceiling,
			// so it is in the room that window opens into, not behind a wall or above the slab.
			float LampX = (XL + XR) * 0.5f + 40.f * (Hy - 0.5f), LampY = FMath::Min(Ceil - 22.f, Floor + 245.f), LampZ = FMath::Min(Depth * 0.45f, 190.f);
			LampX = FMath::Clamp(LampX, -Wd * 0.5f - 60.f, Wd * 0.5f + 60.f);
			if (Info.bScreen)
			{
				const float K2 = FMath::Frac(Hy * 17.3f + Hx * 5.1f);
				const float BW = 90.f + 110.f * FMath::Frac(K2 * 9.1f), BD = 45.f + 60.f * FMath::Frac(K2 * 3.7f);
				const float BH = K2 < 0.33f ? 55.f : K2 < 0.66f ? 75.f : 190.f;
				LampX = FMath::Lerp(XL + BW * 0.5f + 10.f, XR - BW * 0.5f - 10.f, FMath::Frac(K2 * 6.3f));
				LampY = Floor + BH * 0.6f;
				LampZ = Depth - BD - 30.f;
			}
			Info.Lamp = W.Centre + Across * LampX + FVector::UpVector * LampY - W.Out * LampZ;
			RoomInfo.Add(Info);
		}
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
	BuildRoomClusters();
	WindowMesh->CreateMeshSection_LinearColor(0, Verts, Tris, Normals, UV0, UV1, UV2, UV3, Tints,
		TArray<FProcMeshTangent>(), false, false);
	WindowMesh->SetMaterial(0, WindowGlowMid);

	for (int32 i = 0; i < RoomLightCount; ++i)
	{
		UPointLightComponent* Room = NewObject<UPointLightComponent>(this);
		Room->SetMobility(EComponentMobility::Movable);
		Room->SetupAttachment(GetRootComponent());
		Room->IntensityUnits = ELightUnits::Candelas;
		Room->AttenuationRadius = 700.f;
		Room->SourceRadius = 30.f;
		// The card's light is a bounded glow (MAWindow.ush: an ambient and a soft falloff), not an inverse square that blows up near a wall:
		// a room lamp of the same kind lights a room evenly whatever its size.
		Room->bUseInverseSquaredFalloff = false;
		Room->IntensityUnits = ELightUnits::Unitless;
		Room->SetLightFalloffExponent(RoomFalloff);
		Room->VolumetricScatteringIntensity = 0.f;
		Room->SetUseTemperature(false); // the card's own colour (MAWindow.ush), not a kelvin
		Room->RegisterComponent();
		Room->SetVisibility(false);
		Rooms.Add(Room);
	}
	RoomWindow.Init(-1, Rooms.Num());
	RoomFade.Init(0.f, Rooms.Num());
	RoomTarget.Init(0.f, Rooms.Num());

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
	if (FlashlightIES)
	{
		Flash->SetIESTexture(FlashlightIES);
	}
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

/** A room lamp is either B001's (bounded falloff, unitless) or the old one's (inverse square, candelas). */
static void SetRoomLampKind(UPointLightComponent* L, bool bLegacyKind)
{
	if (L->bUseInverseSquaredFalloff != bLegacyKind)
	{
		L->bUseInverseSquaredFalloff = bLegacyKind;
		L->IntensityUnits = bLegacyKind ? ELightUnits::Candelas : ELightUnits::Unitless;
		L->MarkRenderStateDirty();
	}
}

/** How bright the lamp of this window's room is now, 0..1.2 of RoomCandelas: the card's own number (strength, WindowGlow, flicker) and
 *  nothing else, so the room is lit as much as the glow outside says. A dark window is 0. */
float AMALightingRig::RoomLevel(int32 WindowIndex) const
{
	if (!Windows.IsValidIndex(WindowIndex) || !RoomInfo.IsValidIndex(WindowIndex))
	{
		return 0.f;
	}
	const float T = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	auto One = [&](int32 w)
	{
		if (!IsWindowLit(Windows[w]))
		{
			return 0.f;
		}
		const FRoomInfo& Info = RoomInfo[w];
		return Info.Strength * Now.WindowGlow * (Info.bScreen ? 0.45f : 1.f) * RoomFlicker(T, Info.Hash6);
	};
	const int32 Cluster = RoomInfo[WindowIndex].Cluster;
	if (Cluster < 0)
	{
		return One(WindowIndex);
	}
	// A glass wall (B001b): the room is as lit as its panes are on average; a dark pane counts 0.
	float Sum = 0.f;
	const FRoomCluster& Cl = RoomClusters[Cluster];
	for (const int32 w : Cl.Members)
	{
		Sum += One(w);
	}
	return RoomWallGain * Sum / FMath::Max(Cl.Members.Num(), 1);
}

/** The lit windows nearest the eye get a real lamp in their room, standing where the card's lamp stands: what the window shows
 *  from the street is what the room is from inside. A lamp fades in and out (no pop) as the eye comes and goes. */
void AMALightingRig::TickRooms(const FVector& Eye)
{
	if (Rooms.Num() == 0)
	{
		return;
	}
	const bool bLegacy = RoomsLegacy > 0.5f;
	if (bLegacy != bRoomsWereLegacy) // a switch of the before/after pictures: every lamp is placed again
	{
		bRoomsWereLegacy = bLegacy;
		RoomWindow.Init(-1, Rooms.Num());
		RoomFade.Init(0.f, Rooms.Num());
		RoomTarget.Init(0.f, Rooms.Num());
	}
	TArray<TPair<float, int32>> Near;
	if (Now.WindowGlow > 0.01f)
	{
		for (int32 i = 0; i < Windows.Num(); ++i)
		{
			const float D = FVector::DistSquared(Windows[i].Centre, Eye);
			if ((bLegacy ? WindowRoll(Windows[i]) < Now.WindowsLit : IsWindowLit(Windows[i])) && D < FMath::Square(bLegacy ? 3000.f : RoomLightRange))
			{
				// B001b: a glass wall is one room, one lamp: asked for by its first pane, at the distance of its nearest lit pane.
				const int32 Cluster = bLegacy ? -1 : RoomInfo[i].Cluster;
				if (Cluster < 0)
				{
					Near.Emplace(D, i);
				}
				else
				{
					const int32 Rep = RoomClusters[Cluster].Members[0];
					TPair<float, int32>* Found = Near.FindByPredicate([Rep](const TPair<float, int32>& P) { return P.Value == Rep; });
					if (Found)
					{
						Found->Key = FMath::Min(Found->Key, D);
					}
					else
					{
						Near.Emplace(D, Rep);
					}
				}
			}
		}
		Near.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
		const int32 Active = bLegacy ? Rooms.Num() : FMath::Clamp(FMath::RoundToInt(RoomLightLimit), 0, Rooms.Num());
		if (Near.Num() > Active)
		{
			Near.SetNum(Active);
		}
	}
	// Lamps already on a wanted window stay; the others fade out.
	TArray<bool> Placed;
	Placed.Init(false, Near.Num());
	for (int32 s = 0; s < Rooms.Num(); ++s)
	{
		RoomTarget[s] = 0.f;
		for (int32 n = 0; n < Near.Num(); ++n)
		{
			if (RoomWindow[s] == Near[n].Value)
			{
				Placed[n] = true;
				// Full inside the first 60% of the range, then out to nothing at the range's edge.
				const float Reach = FMath::Sqrt(Near[n].Key) / RoomLightRange;
				RoomTarget[s] = bLegacy ? 1.f : 1.f - FMath::SmoothStep(0.6f, 1.f, Reach);
			}
		}
	}
	// The nearest few cast shadows.
	for (int32 s = 0; s < Rooms.Num(); ++s)
	{
		int32 Rank = Near.Num();
		for (int32 n = 0; n < Near.Num(); ++n)
		{
			Rank = RoomWindow[s] == Near[n].Value ? n : Rank;
		}
		const bool bShadow = Rank < FMath::RoundToInt(RoomShadowCount);
		if (RoomWindow[s] >= 0 && Rooms[s]->CastShadows != bShadow)
		{
			Rooms[s]->SetCastShadows(bShadow);
		}
		if (RoomWindow[s] >= 0 && RoomsLegacy < 0.5f && !RoomInfo[RoomWindow[s]].bScreen)
		{
			// A lamp without shadows would shine through walls: it reaches less far.
			Rooms[s]->SetAttenuationRadius(RoomRadius(RoomWindow[s], bShadow));
		}
	}
	// A wanted window with no lamp takes one that has faded out.
	for (int32 n = 0; n < Near.Num(); ++n)
	{
		if (Placed[n])
		{
			continue;
		}
		for (int32 s = 0; s < Rooms.Num(); ++s)
		{
			if (RoomWindow[s] < 0 || (RoomFade[s] <= 0.001f && RoomTarget[s] <= 0.f))
			{
				const FRoomInfo& Info = RoomInfo[Near[n].Value];
				RoomWindow[s] = Near[n].Value;
				RoomFade[s] = 0.f;
				RoomTarget[s] = bLegacy ? 1.f : 1.f - FMath::SmoothStep(0.6f, 1.f, FMath::Sqrt(Near[n].Key) / RoomLightRange);
				if (bLegacy)
				{
					const FMAWindow& W = Windows[Near[n].Value];
					const float Pick = Hash01(W.Seed, 2);
					SetRoomLampKind(Rooms[s], true);
					Rooms[s]->SetWorldLocation(W.Centre - W.Out * 140.f + FVector(0, 0, 40));
					Rooms[s]->SetLightColor(Pick < 0.94f ? FLinearColor::White : FLinearColor(0.45f, 0.62f, 1.f));
					Rooms[s]->SetUseTemperature(Pick < 0.94f);
					Rooms[s]->SetTemperature(InsideKelvin);
					Rooms[s]->SetAttenuationRadius(650.f);
					Rooms[s]->SetSourceRadius(20.f);
				}
				else
				{
					SetRoomLampKind(Rooms[s], false);
					Rooms[s]->SetLightFalloffExponent(RoomFalloff);
					Rooms[s]->SetUseTemperature(false);
					Rooms[s]->SetWorldLocation(Info.Lamp);
					Rooms[s]->SetLightColor(Info.Tint);
					Rooms[s]->SetAttenuationRadius(RoomRadius(Near[n].Value, true));
					Rooms[s]->SetSourceRadius(Info.bScreen ? 14.f : 30.f);
				}
				break;
			}
		}
	}
}

/** Every frame: each lamp's brightness follows its window's card (flicker, the time of day) and its own fade. */
void AMALightingRig::TickRoomFade(float DeltaSeconds)
{
	for (int32 s = 0; s < Rooms.Num(); ++s)
	{
		RoomFade[s] = FMath::FInterpConstantTo(RoomFade[s], RoomTarget[s], DeltaSeconds, 1.6f); // about 0.6 s from dark to full
		const bool bOn = RoomWindow[s] >= 0 && (RoomFade[s] > 0.001f || RoomTarget[s] > 0.f);
		Rooms[s]->SetVisibility(bOn);
		if (bOn)
		{
			if (RoomsLegacy > 0.5f)
			{
				Rooms[s]->SetIntensity(3.f * WindowsOn * Now.WindowGlow * (0.6f + 0.8f * Hash01(Windows[RoomWindow[s]].Seed, 3))
					* (1.f - FMath::Clamp(DarkLevel, 0.f, 1.f) * Indoors));
			}
			else
			{
				Rooms[s]->SetIntensity(RoomCandelas * RoomLevel(RoomWindow[s]) * RoomFade[s]);
			}
		}
		else
		{
			RoomWindow[s] = -1;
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
		// Keep volumetric scattering off on room/fill fixtures.
		Bulb->VolumetricScatteringIntensity = 0.f;
		if (RoomFixtureIES)
		{
			Bulb->SetIESTexture(RoomFixtureIES);
		}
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
		Spot->VolumetricScatteringIntensity = 0.f;
		if (RoomFixtureIES)
		{
			Spot->SetIESTexture(RoomFixtureIES);
		}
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
	// Pick only the closest MaxVolumetricStreetLamps (2-4) to scatter volumetric fog; distant lamps use 0.
	TArray<int32> VolumetricLampIndices;
	if (Player && MaxVolumetricStreetLamps > 0 && Now.Lamps > 0.001f)
	{
		TArray<TPair<float, int32>> Candidates;
		Candidates.Reserve(LampSpots.Num());
		for (int32 i = 0; i < LampSpots.Num(); ++i)
		{
			const float DistSq = FVector::DistSquared(LampSpots[i]->GetComponentLocation(), View);
			if (DistSq <= FMath::Square(VolumetricFogDistance))
			{
				Candidates.Emplace(DistSq, i);
			}
		}
		Candidates.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
		const int32 KeepCount = FMath::Min(MaxVolumetricStreetLamps, Candidates.Num());
		VolumetricLampIndices.Reserve(KeepCount);
		for (int32 k = 0; k < KeepCount; ++k)
		{
			VolumetricLampIndices.Add(Candidates[k].Value);
		}
	}
	for (int32 i = 0; i < LampSpots.Num(); ++i)
	{
		// What a lamp holds is what it was last given. bUseTemperature is off until its first update, which every lamp gets.
		const bool bScatterFog = VolumetricLampIndices.Contains(i);
		const float TargetVolumetric = bScatterFog ? StreetLampVolumetricIntensity : 0.f;
		if (!FMath::IsNearlyEqual(LampSpots[i]->VolumetricScatteringIntensity, TargetVolumetric))
		{
			LampSpots[i]->SetVolumetricScatteringIntensity(TargetVolumetric);
		}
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
	// P338: the daytime look (night untouched): 1 at noon, 0 at night. Weight of every daylight override below.
	const float Day = FMath::Clamp(OvercastAmount, 0.f, 1.f) * FMath::Square(1.f - FMath::Clamp(S.Lamps, 0.f, 1.f));
	const float Dim = 1.f - (1.f - DarkSkyLeak) * FMath::Clamp(DarkLevel, 0.f, 1.f) * Indoors; // a dark room lets little of the outside in

	// P346: daytime CSM cost. The sun's cascades render at 1024 px by day (4x less shadow fill) and return to the
	// engine's own value at night, so the moon shadows keep the resolution Speed.cpp warns about (1024 leaks there).
	static int32 ShadowResAtNight = 0;
	if (ShadowResAtNight == 0)
	{
		const IConsoleVariable* Found = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Shadow.MaxCSMResolution"));
		ShadowResAtNight = Found ? Found->GetInt() : 2048;
	}
	// P346: volumetric fog depth slices halved (64 -> 32): Speed.cpp's 16 px grid stays, the froxel buffer is half.
	if (IConsoleVariable* FogZ = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricFog.GridSizeZ")))
	{
		const int32 WantZ = 32;
		if (FogZ->GetInt() != WantZ)
		{
			FogZ->Set(WantZ, ECVF_SetByCode);
		}
	}

	// Key light: a stronger, warm, small-disc sun with full-strength crisp shadows and a longer casting reach.
	const FLinearColor DaySunColor(OvercastSunTintR, OvercastSunTintG, OvercastSunTintB);
	Sun->SetIntensity(S.SunLux * FMath::Lerp(1.f, OvercastSunShare, Day) * Closed * Dim);
	Sun->SetLightColor(FMath::Lerp(S.SunColor, DaySunColor, Day));
	Sun->SetLightSourceAngle(FMath::Lerp(0.54f, FMath::Clamp(OvercastSunAngle, 0.54f, 5.f), Day));
	Sun->SetShadowAmount(FMath::Lerp(1.f, FMath::Clamp(OvercastShadowAmount, 0.f, 1.f), Day));
	Sun->SetVolumetricScatteringIntensity(FMath::Lerp(1.f, FMath::Max(OvercastSunVolumetric, 0.f), Day));
	Sun->SetDynamicShadowDistanceMovableLight(FMath::Lerp(12000.f, FMath::Max(OvercastShadowDistance, 2000.f), Day));
	if (IConsoleVariable* ShadowRes = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Shadow.MaxCSMResolution")))
	{
		const int32 WantRes = Day > 0.5f ? 1024 : ShadowResAtNight;
		if (ShadowRes->GetInt() != WantRes)
		{
			ShadowRes->Set(WantRes, ECVF_SetByCode);
		}
	}
	Sun->SetVisibility(S.SunLux > 0.005f);
	const float FlashBoost = LightningFlash * LightningDistanceFactor;
	Moon->SetWorldRotation((-TowardSky(38.f, 135.f)).Rotation());
	Moon->SetIntensity(S.MoonLux * (1.f - 0.5f * RainAmount) * Dim + FlashBoost * 4.5f * Dim);
	Moon->SetLightColor(FMath::Lerp(FLinearColor(FColor(150, 175, 230)), FLinearColor(0.76f, 0.86f, 1.f), FMath::Clamp(FlashBoost, 0.f, 1.f)));
	Moon->SetVisibility(S.MoonLux > 0.001f || FlashBoost > 0.01f);

	// Fill: cooler, lower sky light so shadows read blue-teal against the warm sun, with a warm ground bounce and deeper contact AO.
	SkyLight->OcclusionMaxDistance = SkyLightOcclusionMaxDistance;
	SkyLight->Contrast = SkyLightOcclusionContrast;
	SkyLight->MinOcclusion = FMath::Lerp(SkyLightMinOcclusion, FMath::Max(SkyLightMinOcclusion, 0.24f), Day);
	SkyLight->SetIntensity(S.SkyIntensity * FMath::Lerp(1.f, OvercastSkyBoost, Day) * (1.f - 0.3f * RainAmount) * Dim + FlashBoost * 1.6f * Dim);
	SkyLight->SetLowerHemisphereColor(FMath::Lerp(S.LowerHemisphere, FLinearColor(0.17f, 0.135f, 0.10f), Day));

	// Layered haze with depth: cool blue distance fog that hugs the ground (height falloff), a warm directional glow toward the sun,
	// and stronger volumetric scattering on the same 16 px / 64 slice grid (no new passes).
	Fog->SetVolumetricFogDistance(FMath::Clamp(VolumetricFogDistance, 3500.f, 6000.f));
	Fog->SetFogDensity((S.FogDensity + OvercastFogDensity * Day) * (1.f + 2.5f * RainAmount) * (1.f - 0.85f * Indoors) // no blue haze inside a room,
		+ DarkDust * FMath::Clamp(DarkLevel, 0.f, 1.f) * Indoors                        // but dust in a dark one, for the rays
		+ FlashBoost * 0.012f * (1.f - 0.85f * Indoors));                               // brief fog spike on lightning
	Fog->SetFogHeightFalloff(FMath::Lerp(0.05f, FMath::Clamp(OvercastFogFalloff, 0.01f, 2.f), Day));
	const FLinearColor DayFogColor(OvercastFogColorR, OvercastFogColorG, OvercastFogColorB);
	Fog->SetFogInscatteringColor(FMath::Lerp(FMath::Lerp(S.FogColor, DayFogColor, Day), FLinearColor(0.18f, 0.24f, 0.40f), FMath::Clamp(FlashBoost * 0.7f, 0.f, 1.f)));
	Fog->SetDirectionalInscatteringColor(FLinearColor(1.0f, 0.62f, 0.34f) * (FMath::Max(OvercastFogSunGlow, 0.f) * Day));
	Fog->SetDirectionalInscatteringExponent(FMath::Lerp(4.f, FMath::Max(OvercastFogSunExponent, 1.f), Day));
	Fog->SetDirectionalInscatteringStartDistance(FMath::Lerp(10000.f, FMath::Max(OvercastFogSunStart, 0.f), Day));
	Fog->SetStartDistance(OvercastFogStart * Day);
	Fog->SetFogMaxOpacity(1.f);
	Fog->SetVolumetricFogScatteringDistribution(FMath::Lerp(FMath::Lerp(0.2f, FMath::Clamp(OvercastVolumetricDistribution, -0.9f, 0.9f), Day), 0.65f, FMath::Clamp(FlashBoost, 0.f, 1.f)));
	Fog->SetVolumetricFogExtinctionScale(FMath::Lerp(1.f, FMath::Max(OvercastVolumetricExtinction, 0.1f), Day));
	Fog->SetVolumetricFogAlbedo(FColor(FMath::RoundToInt(FMath::Lerp(255.f, 235.f, Day)), FMath::RoundToInt(FMath::Lerp(255.f, 240.f, Day)),
		FMath::RoundToInt(FMath::Lerp(255.f, 250.f, Day)), 255));

	// Sky: deeper Rayleigh blue zenith, thin forward-scattering Mie horizon haze, stronger aerial perspective for depth, warm-white sky tint.
	Atmosphere->SetRayleighScatteringScale(FMath::Lerp(0.0331f, FMath::Max(OvercastRayleigh, 0.f), Day));
	Atmosphere->SetMieScatteringScale(FMath::Lerp(0.003996f, FMath::Max(OvercastMie, 0.f), Day));
	Atmosphere->SetMieAnisotropy(FMath::Lerp(0.8f, FMath::Clamp(OvercastMieAnisotropy, 0.f, 0.999f), Day));
	Atmosphere->SetSkyLuminanceFactor(FMath::Lerp(FLinearColor::White, FLinearColor(1.06f, 1.01f, 0.96f), Day));
	Atmosphere->SetAerialPespectiveViewDistanceScale(FMath::Lerp(1.f, FMath::Max(OvercastAerialScale, 0.f), Day));

	// Broken cloud cover with blue gaps instead of a flat overcast deck (daytime / High preset only; same cloud pass).
	if (Clouds)
	{
		if (!CloudMid && Clouds->GetMaterial())
		{
			CloudMid = UMaterialInstanceDynamic::Create(Clouds->GetMaterial(), this);
			Clouds->SetMaterial(CloudMid);
		}
		if (CloudMid)
		{
			// Parameter names of the engine's m_SimpleVolumetricCloud; unknown ones are ignored.
			CloudMid->SetScalarParameterValue(TEXT("Cloud_GlobalCoverage"), FMath::Lerp(0.5f, FMath::Clamp(OvercastCloudCoverage, 0.f, 1.f), Day));
			CloudMid->SetVectorParameterValue(TEXT("Cloud_AlbedoColor"), FMath::Lerp(FLinearColor(0.96f, 0.97f, 0.98f), FLinearColor(1.f, 0.97f, 0.93f), Day));
		}
		Clouds->SetLayerBottomAltitude(FMath::Lerp(2.f, 2.1f, Day));
		Clouds->SetLayerHeight(FMath::Lerp(5.f, 4.4f, Day));
		const bool bShowVolumetricClouds = bVolumetricCloudsAtNight || Now.Lamps < 0.5f;
		Clouds->SetVisibility(bShowVolumetricClouds);
	}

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
	P.AutoExposureBias = FMath::Lerp(OutdoorBrightness, IndoorBrightness, Indoors) + OvercastExposureBias * Day;
	// Local exposure: lift dark interiors while compressing bright lamp highlights.
	P.bOverride_LocalExposureMethod = true;
	P.LocalExposureMethod = ELocalExposureMethod::Bilateral;
	P.bOverride_LocalExposureShadowContrastScale = true;
	P.LocalExposureShadowContrastScale = FMath::Lerp(FMath::Lerp(1.f, LocalExposureShadowContrast, 0.5f), LocalExposureShadowContrast, Indoors);
	P.bOverride_LocalExposureHighlightContrastScale = true;
	P.LocalExposureHighlightContrastScale = LocalExposureHighlightContrast;
	P.bOverride_LocalExposureBlurredLuminanceBlend = true;
	P.LocalExposureBlurredLuminanceBlend = LocalExposureBlurredLuminanceBlend;
	P.bOverride_LocalExposureMiddleGreyBias = true;
	P.LocalExposureMiddleGreyBias = LocalExposureMiddleGreyBias * Indoors;
	// Optional moody 3D color grading LUT.
	P.bOverride_ColorGradingLUT = ColorGradingLUT != nullptr;
	P.bOverride_ColorGradingIntensity = ColorGradingLUT != nullptr;
	if (ColorGradingLUT)
	{
		P.ColorGradingLUT = ColorGradingLUT;
		P.ColorGradingIntensity = ColorGradingIntensity;
	}
	P.bOverride_AmbientCubemapIntensity = true;
	P.bOverride_AmbientCubemapTint = true;
	P.AmbientCubemapIntensity = S.IndoorAmbient * Indoors * (1.f - FMath::Clamp(DarkLevel, 0.f, 1.f));
	P.AmbientCubemapTint = FLinearColor(1.f, 0.84f, 0.66f); // rooms: the colour of a lamp's bounce, not a blue box
	P.AmbientCubemap = AmbientCube;
	P.bOverride_BloomIntensity = true;
	P.BloomIntensity = FMath::Lerp(0.5f, 0.42f, Day);       // gentle glow on the bright sky's edges, less wash
	P.bOverride_BloomThreshold = true;
	P.BloomThreshold = FMath::Lerp(0.5f, 0.85f, Day);
	// P338 cinematic day grade (night stays neutral): richer colour, more contrast, cool teal shadows and warm highlights.
	const float Sat = FMath::Lerp(1.f, OvercastSaturation, Day);
	P.bOverride_ColorSaturation = true;
	P.ColorSaturation = FVector4(Sat, Sat, Sat, 1.0);
	const float Contrast = FMath::Lerp(1.f, OvercastContrast, Day);
	P.bOverride_ColorContrast = true;
	P.ColorContrast = FVector4(Contrast, Contrast, Contrast, 1.0);
	P.bOverride_ColorGainShadows = true;
	P.ColorGainShadows = FVector4(FMath::Lerp(1.f, OvercastShadowTintR, Day), FMath::Lerp(1.f, OvercastShadowTintG, Day),
		FMath::Lerp(1.f, OvercastShadowTintB, Day), 1.0);
	P.bOverride_ColorGainHighlights = true;
	P.ColorGainHighlights = FVector4(FMath::Lerp(1.f, OvercastHighlightTintR, Day), FMath::Lerp(1.f, OvercastHighlightTintG, Day),
		FMath::Lerp(1.f, OvercastHighlightTintB, Day), 1.0);
	P.bOverride_ColorOffsetShadows = true;
	P.ColorOffsetShadows = FVector4(OvercastShadowLift * 0.85f * Day, OvercastShadowLift * Day, OvercastShadowLift * 1.2f * Day, 0.0);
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
		if (SkyLight)
		{
			SkyLight->RecaptureSky();
		}
		bSkyCapturePending = false;
	}
	else
	{
		bSkyCapturePending = true;
	}
	OnTimeChanged.Broadcast(Time, Preset(Time).Lamps);
}

void AMALightingRig::TriggerLightning(float DistanceMeters, float ThunderDelay)
{
	(void)ThunderDelay;
	LightningTimer = 0.f;
	LightningDuration = 0.14f;
	// Closer strikes feel brighter; keep distant ones subtle.
	LightningDistanceFactor = FMath::Clamp(1.f - (DistanceMeters - 350.f) / 3000.f, 0.35f, 1.f);
}

void AMALightingRig::TickLightning(float DeltaSeconds)
{
	if (LightningTimer < 0.f)
	{
		LightningFlash = 0.f;
		return;
	}
	LightningTimer += DeltaSeconds;
	if (LightningTimer >= LightningDuration)
	{
		LightningTimer = -1.f;
		LightningFlash = 0.f;
		return;
	}
	// Double-pulse within 0.1-0.14 s: sharp leader peak, brief dip, stronger return stroke decay.
	const float U = LightningTimer / FMath::Max(LightningDuration, 0.01f);
	if (U < 0.28f)
	{
		LightningFlash = FMath::Sin(U / 0.28f * PI) * 0.75f;
	}
	else if (U < 0.42f)
	{
		LightningFlash = 0.08f;
	}
	else
	{
		const float V = (U - 0.42f) / 0.58f;
		LightningFlash = FMath::Pow(1.f - V, 1.8f);
	}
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
		if (Alpha >= 1.f && bSkyCapturePending)
		{
			bSkyCapturePending = false;
			if (SkyLight)
			{
				SkyLight->RecaptureSky();
			}
		}
	}
	TickLightning(DeltaSeconds);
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
	TickRoomFade(DeltaSeconds);
	RoomClock -= DeltaSeconds;
	if (RoomClock <= 0.f)
	{
		RoomClock = 0.25f;
		TickRooms(Eye);
		TickShafts(Eye);
	}
}
