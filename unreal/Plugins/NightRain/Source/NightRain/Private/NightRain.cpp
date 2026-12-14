#include "NightRain.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureRenderTarget2D.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/App.h"
#include "Modules/ModuleManager.h"
#include "RenderingThread.h"
#include "TextureResource.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, NightRain);

DEFINE_LOG_CATEGORY_STATIC(LogNightRain, Log, All);

namespace
{
	// How many instances each part draws, and the boxes around the camera they wrap in (cm).
	constexpr int32 NearDrops = 9000;
	constexpr float NearBox = 1800.f, NearHeight = 1100.f;
	constexpr int32 FarDrops = 7000;
	constexpr float FarBox = 6000.f, FarHeight = 2400.f;
	constexpr int32 SplashCount = 4500;
	constexpr float SplashBox = 2200.f;
	constexpr int32 MostDrips = 5000;
	constexpr float DripFall = 110.f;      // an edge drips when the surface beside it is this much lower
	constexpr float DripSpacing = 34.f;
	constexpr float NoSurface = -1.0e6f;
	constexpr int32 BoltSegments = 90;

	template <class T>
	T* Asset(const TCHAR* Name)
	{
		T* Found = LoadObject<T>(nullptr, *FString::Printf(TEXT("/NightRain/%s.%s"), Name, Name));
		if (!Found)
		{
			UE_LOG(LogNightRain, Error, TEXT("RAIN missing asset /NightRain/%s: run assets.py (INTEGRATE.md)"), Name);
		}
		return Found;
	}

	void Quiet(UPrimitiveComponent* Component)
	{
		Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Component->SetCastShadow(false);
		Component->bAffectDistanceFieldLighting = false;
		Component->bAffectDynamicIndirectLighting = false;
		Component->bReceivesDecals = false;
	}

	FAutoConsoleCommandWithWorldAndArgs RainCommand(TEXT("NightRain.Rain"), TEXT("NightRain.Rain <0..1>: how hard it rains"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (ANightRain* Actor = ANightRain::Find(World); Actor && Args.Num() > 0)
			{
				Actor->SetRain(FCString::Atof(*Args[0]));
			}
		}));

	FAutoConsoleCommandWithWorld StrikeCommand(TEXT("NightRain.Strike"), TEXT("One lightning strike now"),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			if (ANightRain* Actor = ANightRain::Find(World))
			{
				Actor->Strike();
			}
		}));
}

ANightRain::ANightRain()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;   // after the camera has moved
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	auto Instances = [this](const TCHAR* Name)
	{
		UInstancedStaticMeshComponent* Component = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
		Component->SetupAttachment(RootComponent);
		Component->SetUsingAbsoluteLocation(true);
		Component->SetUsingAbsoluteRotation(true);
		Component->SetMobility(EComponentMobility::Movable);
		Quiet(Component);
		return Component;
	};
	Near = Instances(TEXT("Near"));
	Far = Instances(TEXT("Far"));
	Splashes = Instances(TEXT("Splashes"));
	DripDrops = Instances(TEXT("Drips"));
	Bolt = Instances(TEXT("Bolt"));

	Sky = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FlashSky"));
	Sky->SetupAttachment(RootComponent);
	Sky->SetUsingAbsoluteLocation(true);
	Sky->SetUsingAbsoluteScale(true);
	Sky->SetMobility(EComponentMobility::Movable);
	Quiet(Sky);

	FlashLight = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("FlashLight"));
	FlashLight->SetupAttachment(RootComponent);
	FlashLight->SetMobility(EComponentMobility::Movable);
	FlashLight->bAtmosphereSunLight = false;
	FlashLight->ForwardShadingPriority = -1;   // the sun or moon stays the main one
	FlashLight->LightColor = FColor(190, 205, 255);
	FlashLight->Intensity = 0.f;
	FlashLight->SetVisibility(false);

	Capture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Cover"));
	Capture->SetupAttachment(RootComponent);
	Capture->SetUsingAbsoluteLocation(true);
	Capture->SetUsingAbsoluteRotation(true);
	Capture->bCaptureEveryFrame = false;
	Capture->bCaptureOnMovement = false;
	Capture->ProjectionType = ECameraProjectionMode::Orthographic;
	Capture->CaptureSource = SCS_SceneDepth;
}

ANightRain* ANightRain::Find(const UWorld* World)
{
	if (!World)
	{
		return nullptr;
	}
	TActorIterator<ANightRain> It(World);
	return It ? *It : nullptr;
}

void ANightRain::SetRain(float Amount)
{
	Rain = FMath::Clamp(Amount, 0.f, 1.f);
}

void ANightRain::BeginPlay()
{
	Super::BeginPlay();
	Random.Initialize(2611);

	Collection = Asset<UMaterialParameterCollection>(TEXT("MPC_Weather"));
	CoverTarget = Asset<UTextureRenderTarget2D>(TEXT("RT_RainCover"));
	UStaticMesh* Quad = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	UStaticMesh* Rod = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));

	auto Dress = [](UInstancedStaticMeshComponent* Component, UStaticMesh* Mesh, UMaterialInterface* Material, int32 Floats)
	{
		Component->SetStaticMesh(Mesh);
		Component->SetMaterial(0, Material);
		Component->SetNumCustomDataFloats(Floats);
		Component->SetBoundsScale(4.f);   // the shader moves the drops, so the bounds are only a guess
	};
	UMaterialInterface* Streak = Asset<UMaterialInterface>(TEXT("M_RainStreak"));
	Dress(Near, Quad, Streak, 4);
	Dress(Far, Quad, Asset<UMaterialInterface>(TEXT("MI_RainStreakFar")), 4);
	Dress(Splashes, Quad, Asset<UMaterialInterface>(TEXT("M_RainSplash")), 4);
	Dress(DripDrops, Quad, Asset<UMaterialInterface>(TEXT("M_RainDrip")), 5);
	Dress(Bolt, Rod, Asset<UMaterialInterface>(TEXT("M_Bolt")), 0);
	Bolt->SetVisibility(false);

	Sky->SetStaticMesh(Ball);
	Sky->SetMaterial(0, Asset<UMaterialInterface>(TEXT("M_FlashSky")));
	Sky->SetWorldScale3D(FVector(1400.0));   // 700 m out: behind everything near
	Sky->SetVisibility(false);

	FillRain(Near, NearDrops, NearBox, NearHeight);
	FillRain(Far, FarDrops, FarBox, FarHeight);
	FillRain(Splashes, SplashCount, SplashBox, 400.f);
}

void ANightRain::FillRain(UInstancedStaticMeshComponent* Component, int32 Count, float Box, float Height)
{
	TArray<FTransform> Places;
	Places.Reserve(Count);
	for (int32 i = 0; i < Count; ++i)
	{
		Places.Emplace(FVector(Random.FRandRange(-0.5f, 0.5f) * Box, Random.FRandRange(-0.5f, 0.5f) * Box,
			Random.FRandRange(-0.5f, 0.5f) * Height));
	}
	Component->ClearInstances();
	Component->AddInstances(Places, false);
	for (int32 i = 0; i < Count; ++i)
	{
		const float Data[4] = { Random.FRand(), Random.FRand(), Random.FRand(), Random.FRand() };
		Component->SetCustomData(i, MakeArrayView(Data, 4), false);
	}
	Component->MarkRenderStateDirty();
}

void ANightRain::FindArea()
{
	if (CoverArea.bIsValid && CoverArea.GetArea() > 0)
	{
		Area = CoverArea;
		return;
	}
	FBox2D Found(ForceInit);
	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
	{
		const FBox Box = It->GetComponentsBoundingBox(true);
		if (Box.IsValid && Box.GetSize().X < 20000 && Box.GetSize().Y < 20000)   // not the ground to the horizon
		{
			Found += FVector2D(Box.Min.X, Box.Min.Y);
			Found += FVector2D(Box.Max.X, Box.Max.Y);
		}
	}
	if (!Found.bIsValid)
	{
		Found = FBox2D(FVector2D(-6400, -6400), FVector2D(6400, 6400));
	}
	Area = Found.ExpandBy(200.0);
}

/** A top-down depth picture of everything drawn: the highest surface at each spot. */
void ANightRain::RebuildCover()
{
	// No renderer (-nullrhi, commandlets): there is nothing to capture or read back -- skip silently (P242).
	if (!FApp::CanEverRender())
	{
		return;
	}
	if (!CoverTarget)
	{
		return;
	}
	FindArea();
	const double Size = FMath::Max(Area.GetSize().X, Area.GetSize().Y);
	const FVector2D Middle = Area.GetCenter();
	Area = FBox2D(Middle - FVector2D(Size / 2), Middle + FVector2D(Size / 2));
	Side = FMath::Clamp(FMath::CeilToInt(Size / 10.0), 256, 2048);

	CoverTarget->ResizeTarget(Side, Side);
	Capture->TextureTarget = CoverTarget;
	Capture->OrthoWidth = Size;
	// Looking straight down: image right is +X, image down is +Y.
	Capture->SetWorldLocationAndRotation(FVector(Middle.X, Middle.Y, CaptureZ), FRotator(-90.0, -90.0, 0.0));
	Capture->HiddenActors.Reset();
	Capture->HiddenActors.Add(this);
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		Capture->HiddenActors.Add(*It);
	}
	TArray<AActor*> Tagged;
	UGameplayStatics::GetAllActorsWithTag(this, TEXT("NoRainCover"), Tagged);
	Capture->HiddenActors.Append(Tagged);
	Capture->ShowFlags.SetTranslucency(false);
	Capture->ShowFlags.SetFog(false);
	Capture->ShowFlags.SetDynamicShadows(false);
	Capture->CaptureScene();
	FlushRenderingCommands();   // the picture must be finished before it is read back

	TArray<FLinearColor> Pixels;
	FTextureRenderTargetResource* Resource = CoverTarget->GameThread_GetRenderTargetResource();
	FReadSurfaceDataFlags Flags(RCM_MinMax);
	const bool bRead = Resource && Resource->ReadLinearColorPixels(Pixels, Flags);
	if (!bRead || Pixels.Num() != Side * Side)
	{
		// Tick tries again every second or so: until the cover map is read there is no falling rain.
		// Log the failure once, not on every retry (P242).
		static bool bCoverFailureLogged = false;
		if (!bCoverFailureLogged)
		{
			bCoverFailureLogged = true;
			UE_LOG(LogNightRain, Error, TEXT("RAIN cover map could not be read (resource %d, read %d, %d pixels of %d), frame %d"),
				Resource != nullptr, bRead, Pixels.Num(), Side * Side, Frames);
		}
		return;
	}
	HeightMap.SetNumUninitialized(Side * Side);
	for (int32 i = 0; i < Pixels.Num(); ++i)
	{
		const float Depth = Pixels[i].R;
		HeightMap[i] = (Depth > 0.f && Depth < 60000.f) ? CaptureZ - Depth : NoSurface;
	}
	bCovered = true;
	PlaceDrips();
	UE_LOG(LogNightRain, Display, TEXT("RAIN cover %dx%d over %.0f x %.0f m, %d drip points"),
		Side, Side, Size / 100.0, Size / 100.0, Drips.Num());
}

float ANightRain::CoverHeight(FVector2D At) const
{
	if (Side == 0 || HeightMap.Num() == 0 || !Area.IsInside(At))
	{
		return NoSurface;
	}
	const FVector2D Uv = (At - Area.Min) / Area.GetSize();
	const int32 X = FMath::Clamp(int32(Uv.X * Side), 0, Side - 1);
	const int32 Y = FMath::Clamp(int32(Uv.Y * Side), 0, Side - 1);
	return HeightMap[Y * Side + X];
}

bool ANightRain::IsUnderCover(FVector Point) const
{
	return CoverHeight(FVector2D(Point)) > Point.Z + 15.0;
}

/** Roof edges, sills and awnings: where the cover map steps down, water runs off. */
void ANightRain::PlaceDrips()
{
	Drips.Reset();
	const double Cell = Area.GetSize().X / Side;
	const int32 Step = FMath::Max(1, FMath::RoundToInt(DripSpacing / Cell));
	const FIntPoint Ways[4] = { {1, 0}, {-1, 0}, {0, 1}, {0, -1} };
	TSet<FIntVector> Taken;
	FRandomStream Pick(94);
	for (int32 Y = 3; Y < Side - 3; ++Y)
	{
		for (int32 X = 3; X < Side - 3; ++X)
		{
			const float Top = HeightMap[Y * Side + X];
			if (Top < -1000.f)
			{
				continue;
			}
			for (const FIntPoint& Way : Ways)
			{
				const float Next = HeightMap[(Y + Way.Y) * Side + X + Way.X];
				if (Next < -1000.f || Top - Next < DripFall)
				{
					continue;
				}
				// Where it lands: two cells out, past any lip.
				const float Bottom = HeightMap[(Y + 2 * Way.Y) * Side + X + 2 * Way.X];
				if (Bottom < -1000.f || Top - Bottom < DripFall)
				{
					continue;
				}
				// One drip to a stretch of edge (per height), not one to a cell.
				const FIntVector Stretch(X / Step, Y / Step, FMath::RoundToInt(Top / 50.f));
				if (Taken.Contains(Stretch))
				{
					continue;
				}
				Taken.Add(Stretch);
				const double Out = Cell * 0.5 + 2.5;   // just past the edge
				const FVector2D At = Area.Min + FVector2D((X + 0.5) * Cell, (Y + 0.5) * Cell)
					+ FVector2D(Way.X, Way.Y) * Out
					+ FVector2D(FMath::Abs(Way.Y), FMath::Abs(Way.X)) * Pick.FRandRange(-0.4f, 0.4f) * DripSpacing;
				Drips.Add(FVector4(At.X, At.Y, Top - 3.0, Bottom));
			}
		}
	}
	while (Drips.Num() > MostDrips)
	{
		Drips.RemoveAtSwap(Pick.RandRange(0, Drips.Num() - 1));
	}

	TArray<FTransform> Places;
	for (const FVector4& Drip : Drips)
	{
		Places.Emplace(FVector(Drip.X, Drip.Y, (Drip.Z + Drip.W) * 0.5));
	}
	DripDrops->ClearInstances();
	DripDrops->SetWorldLocation(FVector::ZeroVector);
	DripDrops->AddInstances(Places, false, true);
	DripDrops->SetBoundsScale(1.5f);
	for (int32 i = 0; i < Drips.Num(); ++i)
	{
		const float Data[5] = { float(Drips[i].X), float(Drips[i].Y), float(Drips[i].Z), float(Drips[i].W), Pick.FRand() };
		DripDrops->SetCustomData(i, MakeArrayView(Data, 5), false);
	}
	DripDrops->MarkRenderStateDirty();
}

void ANightRain::Strike()
{
	// Close to where the player looks, more often than not, so strikes are seen.
	float Look = Random.FRandRange(0.f, 360.f);
	if (const APlayerController* Player = GetWorld()->GetFirstPlayerController(); Player && Random.FRand() < 0.6f)
	{
		Look = Player->PlayerCameraManager->GetCameraRotation().Yaw + Random.FRandRange(-35.f, 35.f);
	}
	StrikeAt(Look);
}

void ANightRain::StrikeAt(float Yaw)
{
	StrikeAge = 0.f;
	StrikeDirection = FRotator(Random.FRandRange(18.f, 30.f), Yaw, 0.f).Vector();
	StrikeDistance = Random.FRandRange(350.f, 2500.f);
	// Two to four flickers: a leader, a gap, the return strokes.
	Flickers.Reset();
	float At = 0.f;
	const int32 Count = Random.RandRange(2, 4);
	for (int32 i = 0; i < Count; ++i)
	{
		const float Length = Random.FRandRange(0.07f, 0.2f);
		Flickers.Add(FVector3f(At, Length, i == 0 ? 1.f : Random.FRandRange(0.35f, 0.9f)));
		At += Length + Random.FRandRange(0.02f, 0.14f);
	}
	// The light comes from the strike's side, from higher up, so it reaches into the street.
	FlashLight->SetWorldRotation(FRotator(-Random.FRandRange(48.f, 66.f), StrikeDirection.Rotation().Yaw + 180.f, 0.f));
	BuildBolt();
	OnLightning.Broadcast(StrikeDirection, StrikeDistance, StrikeDistance / 343.f);
}

/** A jagged bolt with two forks, drawn 450 m out (nearer than it sounds, so it reads). */
void ANightRain::BuildBolt()
{
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	const FVector Eye = Player ? Player->PlayerCameraManager->GetCameraLocation() : FVector::ZeroVector;
	const FVector Flat = FVector(StrikeDirection.X, StrikeDirection.Y, 0).GetSafeNormal();
	const FVector Across(-Flat.Y, Flat.X, 0);
	const FVector Top = Eye + Flat * 45000.0 + FVector(0, 0, 30000.0);

	TArray<FTransform> Pieces;
	auto Run = [&](FVector From, int32 Count, double Drop, double Sway, double Width)
	{
		for (int32 i = 0; i < Count && Pieces.Num() < BoltSegments; ++i)
		{
			const FVector To = From + Across * Random.FRandRange(-Sway, Sway) + Flat * Random.FRandRange(-Sway, Sway) * 0.4
				- FVector(0, 0, Drop * Random.FRandRange(0.5f, 1.5f));
			const FVector Along = To - From;
			const double Thick = Width * (1.0 - 0.6 * double(i) / Count);
			Pieces.Emplace(FRotationMatrix::MakeFromZ(Along).ToQuat(), (From + To) * 0.5,
				FVector(Thick / 100.0, Thick / 100.0, Along.Size() / 100.0 * 1.06));
			From = To;
			if (Width > 80.0 && (i == 8 || i == 17))
			{
				// fork
				FVector Side = From;
				for (int32 k = 0; k < 8 && Pieces.Num() < BoltSegments; ++k)
				{
					const FVector Next = Side + Across * ((i == 8 ? 1 : -1) * Random.FRandRange(200.f, 1100.f))
						- FVector(0, 0, Random.FRandRange(300.f, 1100.f));
					const FVector Leg = Next - Side;
					Pieces.Emplace(FRotationMatrix::MakeFromZ(Leg).ToQuat(), (Side + Next) * 0.5,
						FVector(Width * 0.3 / 100.0, Width * 0.3 / 100.0, Leg.Size() / 100.0 * 1.06));
					Side = Next;
				}
			}
		}
	};
	Run(Top, 34, 1000.0, 900.0, 130.0);
	Bolt->ClearInstances();
	Bolt->SetWorldLocation(FVector::ZeroVector);
	Bolt->AddInstances(Pieces, false, true);
}

void ANightRain::TickLightning(float DeltaSeconds)
{
	if (bStorm && Rain >= StormRain && StrikeAge < 0.f)
	{
		NextStrike -= DeltaSeconds;
		if (NextStrike <= 0.f)
		{
			NextStrike = Random.FRandRange(StrikeEvery.X, StrikeEvery.Y);
			Strike();
		}
	}
	Flash = 0.f;
	if (StrikeAge >= 0.f)
	{
		for (const FVector3f& Flicker : Flickers)
		{
			const float In = StrikeAge - Flicker.X;
			if (In >= 0.f && In < Flicker.Y)
			{
				Flash = FMath::Max(Flash, Flicker.Z * FMath::Square(1.f - In / Flicker.Y * 0.8f));
			}
		}
		StrikeAge += DeltaSeconds;
		if (Flickers.Num() == 0 || StrikeAge > Flickers.Last().X + Flickers.Last().Y)
		{
			StrikeAge = -1.f;
		}
	}
	const bool bLit = Flash > 0.01f;
	FlashLight->SetVisibility(bLit);
	FlashLight->SetIntensity(FlashIntensity * Flash);
	Sky->SetVisibility(bLit);
	Bolt->SetVisibility(Flash > 0.2f);
}

void ANightRain::Publish()
{
	if (!Collection)
	{
		return;
	}
	auto Scalar = [this](const TCHAR* Name, float Value)
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, Name, Value);
	};
	auto Vector = [this](const TCHAR* Name, FLinearColor Value)
	{
		UKismetMaterialLibrary::SetVectorParameterValue(this, Collection, Name, Value);
	};
	Scalar(TEXT("Rain"), bCovered ? Rain : 0.f);
	Scalar(TEXT("Wetness"), Wetness);
	Scalar(TEXT("Flash"), Flash);
	Scalar(TEXT("Drip"), bCovered ? FMath::Max(Rain, Wetness > 0.35f ? (Wetness - 0.35f) : 0.f) : 0.f);
	Scalar(TEXT("CoverTop"), CaptureZ);
	Vector(TEXT("Wind"), FLinearColor(Wind.X, Wind.Y, 0, 0));
	if (Area.bIsValid && Area.GetSize().X > 0)
	{
		Vector(TEXT("CoverRect"), FLinearColor(Area.Min.X, Area.Min.Y, 1.0 / Area.GetSize().X, 1.0 / Area.GetSize().Y));
	}
	Vector(TEXT("StrikeDirection"), FLinearColor(StrikeDirection.X, StrikeDirection.Y, StrikeDirection.Z, 0));
}

void ANightRain::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// The level's meshes need a frame or two to reach the renderer before the cover picture.
	++Frames;
	if (!bCovered && (Frames == 5 || (Frames > 5 && Frames % 60 == 0 && Frames <= 1800)))
	{
		RebuildCover();
	}

	// Wet in about 20 s of rain (a drizzle takes longer and never soaks it all), dry in about 5 min.
	const float Soak = FMath::Min(1.f, Rain * 3.f);
	if (Rain > 0.02f && Wetness < Soak)
	{
		Wetness = FMath::Min(Soak, Wetness + DeltaSeconds * 0.05f * FMath::Max(0.3f, Rain));
	}
	else if (Wetness > Soak)
	{
		Wetness = FMath::Max(Soak, Wetness - DeltaSeconds / 300.f);
	}

	TickLightning(DeltaSeconds);

	if (const APlayerController* Player = GetWorld()->GetFirstPlayerController(); Player && Player->PlayerCameraManager)
	{
		const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
		Near->SetWorldLocation(Eye);
		Far->SetWorldLocation(Eye);
		Splashes->SetWorldLocation(FVector(Eye.X, Eye.Y, Eye.Z - 150.0));
		Sky->SetWorldLocation(Eye);
	}
	const bool bFalling = bCovered && Rain > 0.01f;
	Near->SetVisibility(bFalling);
	Far->SetVisibility(bFalling);
	Splashes->SetVisibility(bFalling);
	DripDrops->SetVisibility(bCovered && (Rain > 0.01f || Wetness > 0.36f));
	Publish();
}
