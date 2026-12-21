#include "Dev/MADebugMode.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Camera/CameraActor.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/Scene.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "MALightingRig.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ProceduralMeshComponent.h"
#include "Survivor/Creation/Dice.h"

AMADebugMode::AMADebugMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = nullptr;
	HUDClass = nullptr;
}

void AMADebugMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	Super::InitGame(MapName, Options, ErrorMessage);
	Seed = 7;
	const FString FromUrl = UGameplayStatics::ParseOption(Options, TEXT("MASeed"));
	int32 CmdSeed = 0;
	if (!FromUrl.IsEmpty())
	{
		Seed = FCString::Atoi(*FromUrl);
	}
	else if (FParse::Value(FCommandLine::Get(), TEXT("MASeed="), CmdSeed))
	{
		Seed = CmdSeed;
	}
}

void AMADebugMode::BeginPlay()
{
	Super::BeginPlay();
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	// Nothing of the base map's visuals: drop the lighting rig, sky, fog and any post volume.
	TArray<AActor*> Doomed;
	for (TActorIterator<AMALightingRig> It(World); It; ++It) { Doomed.Add(*It); }
	for (TActorIterator<ADirectionalLight> It(World); It; ++It) { Doomed.Add(*It); }
	for (TActorIterator<ASkyLight> It(World); It; ++It) { Doomed.Add(*It); }
	for (TActorIterator<ASkyAtmosphere> It(World); It; ++It) { Doomed.Add(*It); }
	for (TActorIterator<AExponentialHeightFog> It(World); It; ++It) { Doomed.Add(*It); }
	for (TActorIterator<APostProcessVolume> It(World); It; ++It) { Doomed.Add(*It); }
	for (AActor* Actor : Doomed)
	{
		if (IsValid(Actor))
		{
			Actor->Destroy();
		}
	}

	// P349: a small irregular island (procedural mesh, flat top plateau clearing the three slots) in endless water.
	// The most basic shader there is for both: the engine's basic-shape material, tinted grey for land, flat blue for sea.
	UMaterialInterface* Basic = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	// Same terrain levels as the game (FMACityTerrain): the level plane is z = 0 (Layout.Ground.YM / spawn),
	// the water surface sits 1.6 m below it (Layout.Waters[0].YM or its default -1.6), the bed 1.2 m under the water.
	const float WaterZ = -160.f;
	if (Basic)
	{
		const int32 Seg = 72;
		TArray<FVector> V;
		TArray<int32> T;
		TArray<FVector> N;
		TArray<FVector2D> UV;
		V.Add(FVector(0.f, 0.f, 0.f));
		N.Add(FVector(0.f, 0.f, 1.f));
		UV.Add(FVector2D(0.5f, 0.5f));
		auto Ridge = [](float Theta) { return 230.f * (1.f + 0.08f * FMath::Sin(2.f * Theta + 0.3f) + 0.05f * FMath::Sin(5.f * Theta + 1.7f)); };
		auto Outer = [&Ridge](float Theta) { return Ridge(Theta) * (1.45f + 0.24f * FMath::Sin(3.f * Theta + 0.7f) + 0.10f * FMath::Sin(7.f * Theta + 1.9f)); };
		const float Frac[4] = {0.f, 0.34f, 0.68f, 1.f};
		const float Z[4] = {0.f, -40.f, -190.f, -280.f};
		for (int32 Ring = 0; Ring < 4; ++Ring)
		{
			for (int32 I = 0; I < Seg; ++I)
			{
				const float Th = (float)I / Seg * 2.f * PI;
				const float Rp = Ridge(Th), Ro = Outer(Th);
				const float R = Rp + (Ro - Rp) * Frac[Ring];
				const float Slope = (Z[3] - Z[0]) / FMath::Max(1.f, Ro - Rp);
				FVector Nrm(0.f, 0.f, 1.f);
				if (Ring > 0)
				{
					const float K = -Slope;
					Nrm = FVector(K * FMath::Cos(Th), K * FMath::Sin(Th), 1.f).GetSafeNormal();
				}
				V.Add(FVector(R * FMath::Cos(Th), R * FMath::Sin(Th), Z[Ring]));
				N.Add(Nrm);
				UV.Add(FVector2D(0.5f + 0.5f * R * FMath::Cos(Th) / 500.f, 0.5f + 0.5f * R * FMath::Sin(Th) / 500.f));
			}
		}
		auto AddTri = [&T](int32 A, int32 B, int32 C)
		{
			// Both windings: the island is visible from either side without depending on face order.
			T.Add(A); T.Add(B); T.Add(C);
			T.Add(A); T.Add(C); T.Add(B);
		};
		for (int32 I = 0; I < Seg; ++I)
		{
			AddTri(0, 1 + I, 1 + (I + 1) % Seg);
		}
		for (int32 Ring = 0; Ring < 3; ++Ring)
		{
			const int32 A = 1 + Ring * Seg, B = 1 + (Ring + 1) * Seg;
			for (int32 I = 0; I < Seg; ++I)
			{
				const int32 J = (I + 1) % Seg;
				AddTri(A + I, B + I, A + J);
				AddTri(A + J, B + I, B + J);
			}
		}
		if (AActor* Isle = World->SpawnActor<AActor>())
		{
			UProceduralMeshComponent* Land = NewObject<UProceduralMeshComponent>(Isle, TEXT("Island"), RF_Transient);
			Land->SetMobility(EComponentMobility::Movable);
			Isle->SetRootComponent(Land);
			Land->RegisterComponent();
			TArray<FLinearColor> Colours;
			Colours.Init(FLinearColor::White, V.Num());
			TArray<FProcMeshTangent> Tangents;
			Land->CreateMeshSection_LinearColor(0, V, T, N, UV, Colours, Tangents, false);
			Land->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Land->SetCastShadow(true);
			if (UMaterialInstanceDynamic* LandMat = UMaterialInstanceDynamic::Create(Basic, Land))
			{
				LandMat->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.20f, 0.20f, 0.20f));
				Land->SetMaterial(0, LandMat);
			}
		}
		// Water: one huge flat plane under the basic material, tinted a plain blue, no shadows, no reflections.
		if (UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")))
		{
			if (AStaticMeshActor* Sea = World->SpawnActor<AStaticMeshActor>(FVector(0.f, 0.f, WaterZ), FRotator::ZeroRotator))
			{
				UStaticMeshComponent* SeaMesh = Sea->GetStaticMeshComponent();
				SeaMesh->SetMobility(EComponentMobility::Movable);
				SeaMesh->SetStaticMesh(Plane);
				SeaMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				SeaMesh->SetCastShadow(false);
				Sea->SetActorScale3D(FVector(400000.f, 400000.f, 1.f)); // engine Plane is 100 cm: 400 km each way
				if (UMaterialInstanceDynamic* Water = UMaterialInstanceDynamic::Create(Basic, Sea))
				{
					Water->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.035f, 0.10f, 0.16f));
					SeaMesh->SetMaterial(0, Water);
				}
			}
		}
	}

	// Minecraft-without-shaders lighting: a neutral white sun with one shadow, plus flat neutral sky/ambient
	// fill from above and the front so unlit sides are grey, not black and not warm-yellow.
	auto AddLight = [World](const FRotator& Rot, float Lux, bool bShadows, float ShadowCm)
	{
		if (ADirectionalLight* One = World->SpawnActor<ADirectionalLight>(FVector(0.f, 0.f, 300.f), Rot))
		{
			if (UDirectionalLightComponent* L = Cast<UDirectionalLightComponent>(One->GetLightComponent()))
			{
				L->SetMobility(EComponentMobility::Movable);
				L->SetIntensity(Lux);
				L->SetLightColor(FLinearColor::White);
				L->SetCastShadows(bShadows);
				if (bShadows)
				{
					L->SetDynamicShadowDistanceMovableLight(ShadowCm);
				}
			}
		}
	};
	AddLight(FRotator(-42.f, -150.f, 0.f), 2.6f, true, 3000.f);  // sun
	AddLight(FRotator(-90.f, 0.f, 0.f), 1.3f, false, 0.f);       // sky fill, straight down
	AddLight(FRotator(-10.f, 180.f, 0.f), 0.8f, false, 0.f);     // camera-side fill for faces

	// The three rolled survivors, standing on the disc as on the New Game screen (idle, facing the camera).
	UDiceWardrobe* Wardrobe = NewObject<UDiceWardrobe>(this);
	UAnimSequence* Idle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle.MM_Idle"));
	if (Wardrobe && Wardrobe->Load())
	{
		const TArray<FRolledSurvivor> Group = Dice::RollGroup(Seed);
		for (int32 Slot = 0; Slot < 3 && Slot < Group.Num(); ++Slot)
		{
			const FRolledSurvivor& Who = Group[Slot];
			AActor* Person = Wardrobe->Spawn(*World, FTransform(FRotator(0.f, -90.f, 0.f), FVector(0.f, (1 - Slot) * 144.f, 0.f)), Who.bMale);
			if (!Person)
			{
				continue;
			}
			Person->SetActorScale3D(FVector(Who.Height / UDiceWardrobe::BuiltHeightOf(Who)));
			Wardrobe->Dress(Person, Who, true);
			USkeletalMeshComponent* Body = UDiceWardrobe::Part(Person, TEXT("Body"));
			if (USkeletalMeshComponent* Driver = UDiceWardrobe::Part(Person, TEXT("MenuDriver")))
			{
				Body = Driver;
			}
			if (USkeletalMeshComponent* Face = UDiceWardrobe::Part(Person, TEXT("Face")))
			{
				Face->SetLeaderPoseComponent(Body, true);
			}
			if (Body && Idle)
			{
				Body->PlayAnimation(Idle, true);
				Body->SetPosition(1.3f * Slot, false);
			}
		}
	}

	// Camera as the New Game screen frames the three, with every extra turned off: manual exposure,
	// no reflections, no GI, no AO, bloom, vignette, grain, motion blur or flares.
	ACameraActor* Cam = World->SpawnActor<ACameraActor>(FVector(862.f, 0.f, 112.f), FRotator(-4.3f, 180.f, 0.f));
	if (Cam)
	{
		View = Cam;
		UCameraComponent* Lens = Cam->GetCameraComponent();
		Lens->SetFieldOfView(40.f);
		Lens->PostProcessBlendWeight = 1.f;
		FPostProcessSettings& PP = Lens->PostProcessSettings;
		PP.bOverride_ReflectionMethod = true;
		PP.ReflectionMethod = EReflectionMethod::None;
		PP.bOverride_DynamicGlobalIlluminationMethod = true;
		PP.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::None;
		PP.bOverride_AmbientOcclusionIntensity = true;
		PP.AmbientOcclusionIntensity = 0.f;
		PP.bOverride_BloomIntensity = true;
		PP.BloomIntensity = 0.f;
		PP.bOverride_VignetteIntensity = true;
		PP.VignetteIntensity = 0.f;
		PP.bOverride_FilmGrainIntensity = true;
		PP.FilmGrainIntensity = 0.f;
		PP.bOverride_MotionBlurAmount = true;
		PP.MotionBlurAmount = 0.f;
		PP.bOverride_LensFlareIntensity = true;
		PP.LensFlareIntensity = 0.f;
	}
}

void AMADebugMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bCameraSet || !View.IsValid())
	{
		return;
	}
	if (APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
	{
		PC->SetViewTarget(View.Get());
		bCameraSet = true;
	}
}
