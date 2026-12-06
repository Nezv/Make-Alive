#include "GroundWaterActor.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "RHICommandList.h"
#include "RenderingThread.h"
#include "TextureResource.h"

DEFINE_LOG_CATEGORY_STATIC(LogGroundWater, Log, All);

namespace
{
	constexpr float StepEvery = 0.2f;

	template <class T> T* Asset(const TCHAR* Path)
	{
		T* Found = LoadObject<T>(nullptr, Path);
		if (!Found)
		{
			UE_LOG(LogGroundWater, Error, TEXT("Missing %s: run build_assets.py"), Path);
		}
		return Found;
	}

	template <class T> void Upload(UTextureRenderTarget2D* Target, TArray<T>&& Pixels, int32 Width, int32 Height)
	{
		FTextureRenderTargetResource* Resource = Target->GameThread_GetRenderTargetResource();
		if (!Resource)
		{
			return;
		}
		ENQUEUE_RENDER_COMMAND(GroundWaterUpload)([Resource, Data = MoveTemp(Pixels), Width, Height](FRHICommandListImmediate& RHICmdList)
		{
			if (FRHITexture* Texture = Resource->GetRenderTargetTexture())
			{
				const FUpdateTextureRegion2D Region(0, 0, 0, 0, Width, Height);
				RHICmdList.UpdateTexture2D(Texture, 0, Region, Width * sizeof(T), reinterpret_cast<const uint8*>(Data.GetData()));
			}
		});
	}

	void Command(const TArray<FString>& Args, UWorld* World, TFunctionRef<void(AGroundWater*, float)> Do)
	{
		if (AGroundWater* Water = AGroundWater::Find(World))
		{
			Do(Water, Args.Num() ? FCString::Atof(*Args[0]) : 0.f);
		}
	}

	FAutoConsoleCommandWithWorldAndArgs RainCommand(TEXT("gw.Rain"), TEXT("Rain on the ground water, 0..1"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
		{
			Command(A, W, [](AGroundWater* G, float V) { G->SetRain(V); });
		}));
	FAutoConsoleCommandWithWorldAndArgs SkipCommand(TEXT("gw.Skip"), TEXT("Run the ground water forward, seconds"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
		{
			Command(A, W, [](AGroundWater* G, float V) { G->Advance(V); });
		}));
}

AGroundWater::AGroundWater()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Dress.Add(TEXT("M_Road"), TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/GroundWater/MI_WetRoad.MI_WetRoad"))));
	Dress.Add(TEXT("M_Pavement"), TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/GroundWater/MI_WetPavement.MI_WetPavement"))));
	for (FVector4f& Splash : Splashes)
	{
		Splash = FVector4f(0, 0, -100, 0);
	}
}

AGroundWater* AGroundWater::Find(const UObject* Context)
{
	UWorld* World = Context ? Context->GetWorld() : nullptr;
	if (World)
	{
		for (TActorIterator<AGroundWater> It(World); It; ++It)
		{
			return *It;
		}
	}
	return nullptr;
}

void AGroundWater::BeginPlay()
{
	Super::BeginPlay();
	Rebuild();
}

void AGroundWater::EndPlay(const EEndPlayReason::Type Reason)
{
	SetDressed(false);
	if (Collection)
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Enabled"), 0.f);
	}
	Super::EndPlay(Reason);
}

void AGroundWater::Rebuild()
{
	UWorld* World = GetWorld();
	Collection = Asset<UMaterialParameterCollection>(TEXT("/GroundWater/MPC_GroundWater.MPC_GroundWater"));
	WaterTexture = Asset<UTextureRenderTarget2D>(TEXT("/GroundWater/RT_Water.RT_Water"));
	GroundTexture = Asset<UTextureRenderTarget2D>(TEXT("/GroundWater/RT_Ground.RT_Ground"));
	if (!World || !Collection || !WaterTexture || !GroundTexture)
	{
		return;
	}
	const double Start = FPlatformTime::Seconds();
	const FVector2D Size = Area.GetSize();
	const int32 Width = FMath::RoundToInt32(Size.X / CellSize), Height = FMath::RoundToInt32(Size.Y / CellSize);
	Field.Init(Width, Height, CellSize, Area.Min, BaseZ);

	// The survey: down from the sky for the cover, then from head height for the ground under it.
	const FCollisionObjectQueryParams Static(ECC_WorldStatic);
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(GroundWater), true);
	for (int32 I = 0; I < Width * Height; ++I)
	{
		const FVector2D At = Area.Min + FVector2D((I % Width + 0.5) * CellSize, (I / Width + 0.5) * CellSize);
		FHitResult Top, Low;
		const bool bTop = World->LineTraceSingleByObjectType(Top, FVector(At, BaseZ + 6000), FVector(At, BaseZ - 200), Static, Query);
		const float Cover = bTop ? float(Top.ImpactPoint.Z) : BaseZ - 200;
		bool bLow = bTop;
		Low = Top;
		if (bTop && Cover > BaseZ + 60)
		{
			bLow = World->LineTraceSingleByObjectType(Low, FVector(At, BaseZ + 150), FVector(At, BaseZ - 200), Static, Query);
		}
		const float Ground = bLow ? float(Low.ImpactPoint.Z) : BaseZ;
		const bool bGround = bLow && !Low.bStartPenetrating && Ground > BaseZ - 40 && Ground < BaseZ + 60;
		Field.SetSurvey(I, bGround, Ground, FMath::Max(Cover, Ground));
	}
	const double Surveyed = FPlatformTime::Seconds();
	Field.Build(Seed);
	UE_LOG(LogGroundWater, Display, TEXT("GW built %dx%d cells, %d hollows, survey %.2f s, hollows %.2f s"),
		Width, Height, Field.Basins.Num(), Surveyed - Start, FPlatformTime::Seconds() - Surveyed);

	for (UTextureRenderTarget2D* Target : { WaterTexture.Get(), GroundTexture.Get() })
	{
		Target->AddressX = TA_Clamp;
		Target->AddressY = TA_Clamp;
		Target->Filter = TF_Bilinear;
	}
	WaterTexture->InitCustomFormat(Width, Height, PF_B8G8R8A8, true);
	GroundTexture->InitCustomFormat(Width, Height, PF_FloatRGBA, true);
	PublishStatic();
	Publish();

	SetDressed(false);
	Swaps.Reset();
	Held.Reset();
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		TInlineComponentArray<UStaticMeshComponent*> Meshes(*It);
		for (UStaticMeshComponent* Mesh : Meshes)
		{
			for (int32 Slot = 0; Slot < Mesh->GetNumMaterials(); ++Slot)
			{
				UMaterialInterface* Now = Mesh->GetMaterial(Slot);
				const TSoftObjectPtr<UMaterialInterface>* Found = Now ? Dress.Find(Now->GetFName()) : nullptr;
				UMaterialInterface* Wet = Found ? Found->LoadSynchronous() : nullptr;
				if (Wet)
				{
					Swaps.Add({ Mesh, Slot, Now, Wet });
					Held.AddUnique(Now);
					Held.AddUnique(Wet);
				}
			}
		}
	}
	SetDressed(true);
	UE_LOG(LogGroundWater, Display, TEXT("GW dressed %d surfaces"), Swaps.Num());
	PushParameters();
}

void AGroundWater::SetDressed(bool bOn)
{
	for (const FSwap& Swap : Swaps)
	{
		UMaterialInterface* Material = bOn ? Swap.Wet.Get() : Swap.Original.Get();
		if (Swap.Mesh.IsValid() && Material)
		{
			Swap.Mesh->SetMaterial(Swap.Slot, Material);
		}
	}
}

void AGroundWater::PublishStatic()
{
	TArray<FFloat16Color> Pixels;
	Pixels.SetNumUninitialized(Field.Cells.Num());
	for (int32 I = 0; I < Field.Cells.Num(); ++I)
	{
		const FWaterField::FCell& C = Field.Cells[I];
		Pixels[I] = FFloat16Color(FLinearColor(C.Flow.X, C.Flow.Y, C.Cover - BaseZ, FMath::Clamp(C.KerbDist, -1000.f, 1000.f)));
	}
	Upload(GroundTexture.Get(), MoveTemp(Pixels), Field.Width, Field.Height);
}

void AGroundWater::Publish()
{
	if (!WaterTexture || !Field.Cells.Num())
	{
		return;
	}
	TArray<FColor> Pixels;
	Pixels.SetNumUninitialized(Field.Cells.Num());
	for (int32 I = 0; I < Field.Cells.Num(); ++I)
	{
		const FWaterField::FCell& C = Field.Cells[I];
		// R: signed depth, -1..3 cm. G: film. B: open sky. A: gutter water.
		const float Depth = FMath::Clamp((Field.SignedDepth(I) + 1.f) / 4.f, 0.f, 1.f);
		const bool bRun = C.bRoad && C.KerbDist < 40.f && !C.bDrain;
		const float Run = bRun ? Field.Gutter * FMath::Clamp((40.f - C.KerbDist) / 20.f, 0.f, 1.f) : 0.f;
		Pixels[I] = FColor(uint8(Depth * 255.f + 0.5f), uint8(C.Film * 255.f), uint8(C.Open * 255.f), uint8(Run * 255.f));
	}
	Upload(WaterTexture.Get(), MoveTemp(Pixels), Field.Width, Field.Height);
}

void AGroundWater::PushParameters()
{
	if (!Collection || !Field.Cells.Num())
	{
		return;
	}
	const FVector2D Size(Field.Width * Field.Cell, Field.Height * Field.Cell);
	UKismetMaterialLibrary::SetVectorParameterValue(this, Collection, TEXT("MapRect"),
		FLinearColor(Field.Origin.X, Field.Origin.Y, 1.f / Size.X, 1.f / Size.Y));
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Enabled"), 1.f);
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("BaseZ"), BaseZ);
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Rain"), Rain);
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Time"), Clock);
	for (int32 I = 0; I < 8; ++I)
	{
		UKismetMaterialLibrary::SetVectorParameterValue(this, Collection, *FString::Printf(TEXT("Splash%d"), I),
			FLinearColor(Splashes[I].X, Splashes[I].Y, Splashes[I].Z, Splashes[I].W));
	}
}

void AGroundWater::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Field.Cells.Num())
	{
		return;
	}
	Clock += DeltaSeconds;
	Pending += DeltaSeconds * TimeScale;
	StepAge += DeltaSeconds;
	if (StepAge >= StepEvery)
	{
		const double Start = FPlatformTime::Seconds();
		Field.Step(Pending, Rain, Drying);
		Publish();
		LastUpdateMs = float(1000.0 * (FPlatformTime::Seconds() - Start));
		Pending = StepAge = 0.f;
	}
	// Walking through a puddle leaves rings.
	WalkAge += DeltaSeconds;
	const APawn* Pawn = UGameplayStatics::GetPlayerPawn(this, 0);
	if (Pawn && WalkAge > 0.32f && Pawn->GetVelocity().Size2D() > 60.f)
	{
		const FVector Feet = Pawn->GetActorLocation() - FVector(0, 0, Pawn->GetSimpleCollisionHalfHeight());
		if (Feet.Z < BaseZ + 40 && GetWaterDepth(Feet) > 0.15f)
		{
			AddSplash(Feet, 1.f);
			WalkAge = 0.f;
		}
	}
	PushParameters();
}

void AGroundWater::Advance(float Seconds)
{
	for (float Left = Seconds; Left > 0.f; Left -= 2.f)
	{
		Field.Step(FMath::Min(Left, 2.f), Rain, Drying);
	}
	Publish();
	PushParameters();
}

void AGroundWater::MakeDry()
{
	Field.Clear();
	Publish();
}

void AGroundWater::AddSplash(FVector At, float Strength)
{
	Splashes[NextSplash] = FVector4f(At.X, At.Y, Clock, Strength);
	NextSplash = (NextSplash + 1) % 8;
}

float AGroundWater::GetWaterDepth(FVector At) const
{
	const int32 I = Field.Cells.Num() ? Field.IndexAt(FVector2D(At)) : -1;
	return I >= 0 ? Field.Depth(I) : 0.f;
}

float AGroundWater::GetWetness(FVector At) const
{
	const int32 I = Field.Cells.Num() ? Field.IndexAt(FVector2D(At)) : -1;
	return I >= 0 ? Field.Cells[I].Film : 0.f;
}

bool AGroundWater::IsCovered(FVector At) const
{
	const int32 I = Field.Cells.Num() ? Field.IndexAt(FVector2D(At)) : -1;
	return I >= 0 && Field.Cells[I].Cover > At.Z + 20.f;
}
