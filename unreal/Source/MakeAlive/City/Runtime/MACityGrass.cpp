#include "City/Runtime/MACityGrass.h"

#include "City/Runtime/MACityRuntimeParts.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
	TAutoConsoleVariable<int32> CVarGrass(TEXT("MA.City.Grass"), 2,
		TEXT("P320: grass clumps round the camera: 0 none, 1 low (to 28 m), 2 high (to 45 m)."), ECVF_Default);

	/** Side of a cell, and the lattice the patches stand on, metres. */
	const double CellM = 12.0;
	const double SpacingM = 0.92;

	/** How far full clumps and thin ones reach, per level of MA.City.Grass (metres). */
	const double NearM[3] = { 0.0, 13.0, 20.0 };
	const double FarM[3] = { 0.0, 28.0, 45.0 };
	/** The share of the lattice the thin ring keeps. */
	const float FarShare = 0.5f;
	/** P347: per-component render cull (cm): near cells live to 23 m + cell radius, far ring to 45 m + radius. */
	const int32 GrassNearCullCm = 3400;
	const int32 GrassFarCullCm = 6000;

	/** The turf that closes the ground, green and dry (P320), and the tufts that stand in it (P141). */
	enum EKit { Turf, TurfDry, Verge, Dune };
	const TCHAR* const Kits[] = { TEXT("turf"), TEXT("turf_dry"), TEXT("tall_verge_grass"), TEXT("coastal_dune_grass") };
}

AMACityGrass::AMACityGrass()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork; // after the camera has moved
	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Movable);
	RootComponent = Root;
}

void AMACityGrass::Init(const FMACityGroundMap* InMap)
{
	Map = InMap;
	Meshes.Reset();
	for (int32 Detail = 0; Detail < 2; ++Detail)
	{
		for (int32 Kind = 0; Kind < Kinds; ++Kind)
		{
			const FString Name = FString(Kits[Kind]) + (Detail == 0 ? TEXT("") : TEXT("_lod1"));
			Meshes.Add(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/CityKit/Grass/%s/%s.%s"), *Name, *Name, *Name),
				nullptr, LOAD_Quiet | LOAD_NoWarn));
		}
	}
	if (!Meshes[0])
	{
		UE_LOG(LogTemp, Warning, TEXT("CITYGRASS no clumps: run tools\\city.ps1 -Only kit"));
		SetActorTickEnabled(false);
	}
}

void AMACityGrass::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const APlayerController* Controller = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const APlayerCameraManager* Camera = Controller ? Controller->PlayerCameraManager.Get() : nullptr;
	if (!Map || !Camera)
	{
		return;
	}
	const FVector2D Eye = FVector2D(Camera->GetCameraLocation()) / 100.0;
	const int32 Now = FMath::Clamp(CVarGrass.GetValueOnGameThread(), 0, 2);

	if (Now != Level || FVector2D::Distance(Eye, SeenFrom) > 2.0)
	{
		const bool bAll = Now != Level;
		const bool bJump = FVector2D::Distance(Eye, SeenFrom) > CellM * 2.0;
		Level = Now;
		SeenFrom = Eye;
		const double Far = FarM[Level], Near = NearM[Level];
		auto Away = [&Eye](const FIntPoint& C) { return FVector2D::Distance(Eye, FVector2D((C.X + 0.5) * CellM, (C.Y + 0.5) * CellM)); };

		// cells that dropped out, or that have to be done again
		for (auto It = Cells.CreateIterator(); It; ++It)
		{
			if (bAll || Away(It.Key()) > Far + CellM)
			{
				Release(It.Value());
				It.RemoveCurrent();
			}
		}
		Pending.Reset();
		if (Level > 0)
		{
			const int32 Reach = FMath::CeilToInt32(Far / CellM) + 1;
			const FIntPoint Here(FMath::FloorToInt32(Eye.X / CellM), FMath::FloorToInt32(Eye.Y / CellM));
			for (int32 X = -Reach; X <= Reach; ++X)
			{
				for (int32 Y = -Reach; Y <= Reach; ++Y)
				{
					const FIntPoint C = Here + FIntPoint(X, Y);
					const double D = Away(C);
					if (D > Far)
					{
						continue;
					}
					const FCell* Cell = Cells.Find(C);
					// a little give at the ring's edge, so a step back and forth does not redo the cell
					if (!Cell || (Cell->bNear ? D > Near + 3.0 : D < Near))
					{
						Pending.Add(C);
					}
				}
			}
			Pending.Sort([&Away](const FIntPoint& A, const FIntPoint& B) { return Away(A) > Away(B); }); // Pop takes the nearest
		}
		if (bJump)
		{
			bSaid = false;
		}
	}

	// all at once after a jump, a few a frame on the walk
	for (int32 Budget = bSaid ? 3 : 200; Budget > 0 && Pending.Num() > 0; --Budget)
	{
		const FIntPoint C = Pending.Pop();
		FCell& Cell = Cells.FindOrAdd(C);
		Release(Cell);
		Cell.bNear = FVector2D::Distance(Eye, FVector2D((C.X + 0.5) * CellM, (C.Y + 0.5) * CellM)) <= NearM[Level];
		Fill(C, Cell);
	}
	if (!bSaid && Pending.Num() == 0)
	{
		bSaid = true;
		int32 Clumps = 0;
		for (const TPair<FIntPoint, FCell>& Pair : Cells)
		{
			Clumps += Pair.Value.Count;
		}
		UE_LOG(LogTemp, Display, TEXT("CITYGRASS level=%d cells=%d clumps=%d at (%.0f, %.0f)"), Level, Cells.Num(), Clumps, Eye.X, Eye.Y);
	}
}

void AMACityGrass::Fill(const FIntPoint& At, FCell& Cell)
{
	TArray<FTransform> Stand[Kinds];
	const int32 Side = FMath::RoundToInt32(CellM / SpacingM);
	const double Step = CellM / Side;
	FRandomStream Dice(static_cast<int32>(HashCombine(GetTypeHash(At.X), GetTypeHash(At.Y * 7919))));
	for (int32 X = 0; X < Side; ++X)
	{
		for (int32 Y = 0; Y < Side; ++Y)
		{
			// the same draws whatever the ring, so a clump does not move as the camera comes near
			const FVector2D P(At.X * CellM + (X + Dice.FRand()) * Step, At.Y * CellM + (Y + Dice.FRand()) * Step);
			const float Keep = Dice.FRand(), Pick = Dice.FRand(), Size = Dice.FRand(), Turn = Dice.FRand(), Ring = Dice.FRand();
			if (!Cell.bNear && Ring > FarShare)
			{
				continue;
			}
			double Height = 0.0;
			const EMACityCover Cover = Map->At(P, Height);
			if (Cover == EMACityCover::None)
			{
				continue;
			}
			// patches: thick here, bare there; green here, straw there
			const float Thick = FMath::PerlinNoise2D(P / 7.0) + 0.5f * FMath::PerlinNoise2D(P / 2.3 + FVector2D(17.0, 5.0));
			const bool bDry = FMath::PerlinNoise2D(P / 19.0 + FVector2D(3.0, 41.0)) + (Pick - 0.5f) * 0.4f > 0.2f;
			int32 Kind = bDry ? TurfDry : Turf;
			float Share = 1.f, Wide = 1.f, Low = 0.8f, High = 1.25f, Tuft = 0.f;
			switch (Cover)
			{
			case EMACityCover::Meadow:
				Share = FMath::Clamp(0.95f + Thick, 0.25f, 1.f);
				Tuft = 0.07f;
				break;
			case EMACityCover::Lawn:
			case EMACityCover::Green:
				Share = FMath::Clamp(0.95f + Thick * 0.5f, 0.35f, 1.f);
				Low = 0.35f, High = 0.52f;
				break;
			case EMACityCover::Pasture:
				Share = FMath::Clamp(0.95f + Thick * 0.5f, 0.35f, 1.f);
				Low = 0.55f, High = 0.8f;
				break;
			case EMACityCover::Forest:
				Share = FMath::Clamp(0.3f + Thick * 0.5f, 0.f, 0.65f);
				Wide = 0.75f, Low = 0.5f, High = 0.9f, Tuft = 0.12f;
				break;
			case EMACityCover::Shore:
				Share = FMath::Clamp(0.25f + Thick * 0.5f, 0.f, 0.55f);
				Kind = Dune;
				Low = 0.55f, High = 1.f;
				break;
			default:
				break;
			}
			if (Keep > Share)
			{
				continue;
			}
			const float Scale = FMath::Lerp(Low, High, Size);
			// the thin ring's patches are wider, to cover for the ones left out
			const float Across = Wide * (Cell.bNear ? FMath::Lerp(0.85f, 1.15f, Ring) : 1.25f) * (Kind == Dune ? Scale : 1.f);
			const FVector Foot(P.X * 100.0, P.Y * 100.0, Height * 100.0 - 2.0);
			Stand[Kind].Emplace(FQuat(FVector::UpVector, Turn * UE_TWO_PI), Foot, FVector(Across, Across, Scale));
			// P347: tall tufts are dense masked cards; the thin far ring keeps half as many
			if (Pick < (Cell.bNear ? Tuft : Tuft * 0.5f))
			{
				const float Tall = FMath::Lerp(0.7f, 1.1f, Size);
				Stand[Verge].Emplace(FQuat(FVector::UpVector, Turn * 17.f), Foot, FVector(Tall, Tall, Tall));
			}
		}
	}
	Cell.Count = 0;
	for (int32 Kind = 0; Kind < Kinds; ++Kind)
	{
		if (Stand[Kind].Num() == 0)
		{
			continue;
		}
		if (UInstancedStaticMeshComponent* Comp = Component(Cell, Kind, Cell.bNear))
		{
			Comp->AddInstances(Stand[Kind], false, true);
			Cell.Count += Stand[Kind].Num();
		}
	}
}

UInstancedStaticMeshComponent* AMACityGrass::Component(FCell& Cell, int32 Kind, bool bNear)
{
	const int32 Slot = (bNear ? 0 : Kinds) + Kind;
	if (Cell.Comps[Slot])
	{
		return Cell.Comps[Slot];
	}
	if (Spare[Slot].Num() > 0)
	{
		return Cell.Comps[Slot] = Spare[Slot].Pop();
	}
	UStaticMesh* Mesh = Meshes.IsValidIndex(Slot) ? Meshes[Slot].Get() : nullptr;
	if (!Mesh)
	{
		return nullptr;
	}
	UInstancedStaticMeshComponent* Comp = NewObject<UInstancedStaticMeshComponent>(this);
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetStaticMesh(Mesh);
	for (int32 MatSlot = 0; MatSlot < Mesh->GetStaticMaterials().Num(); ++MatSlot)
	{
		if (UMaterialInterface* Base = Mesh->GetMaterial(MatSlot))
		{
			Comp->SetMaterial(MatSlot, Mute(Base));
		}
	}
	Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Comp->SetCanEverAffectNavigation(false);
	Comp->SetCastShadow(false);
	Comp->bReceivesDecals = false;
	Comp->bAffectDistanceFieldLighting = false;
	Comp->SetCullDistances(0, bNear ? GrassNearCullCm : GrassFarCullCm);
	Comp->SetupAttachment(GetRootComponent());
	Comp->RegisterComponent();
	Made.Add(Comp);
	return Cell.Comps[Slot] = Comp;
}

void AMACityGrass::Release(FCell& Cell)
{
	for (int32 Slot = 0; Slot < Kinds * 2; ++Slot)
	{
		if (Cell.Comps[Slot])
		{
			Cell.Comps[Slot]->ClearInstances();
			Spare[Slot].Add(Cell.Comps[Slot]);
			Cell.Comps[Slot] = nullptr;
		}
	}
	Cell.Count = 0;
}

UMaterialInterface* AMACityGrass::Mute(UMaterialInterface* Base)
{
	if (const TObjectPtr<UMaterialInstanceDynamic>* Found = Muted.Find(Base))
	{
		return *Found;
	}
	UMaterialInterface* Mid = MACityParts::MutedBlade(Base, this);
	if (UMaterialInstanceDynamic* Dynamic = Cast<UMaterialInstanceDynamic>(Mid))
	{
		Muted.Add(Base, Dynamic);
	}
	return Mid;
}
