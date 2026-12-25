#include "City/Runtime/MACityCrops.h"

#include "City/Runtime/MACityCropTable.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "ProceduralMeshComponent.h"

using namespace MACrops;

namespace
{
	TAutoConsoleVariable<int32> CVarCrops(TEXT("MA.City.Crops"), 1,
		TEXT("P369: 0 hides the crops' plants (the soil stays), for comparing what they hide."), ECVF_Default);

	/** Per tier: a cell's side, how far cells are kept (from the camera to the cell's middle), the instance cull. */
	const double CellM[2] = { 8.0, 24.0 };
	const double ReachM[2] = { 36.0, 114.0 };
	const int32 CullCm[2] = { 3800, 9600 };

	/** A trampled or gappy patch: this share of tiles is left out, this share is the broken variant. */
	const float GapShare = 0.02f;
	const float BrokenShare = 0.12f;

	/** Headland, metres: along an edge the rows run beside, and along one they end at. */
	const double MarginBeside = 1.0;
	const double MarginEnds = 3.8;

	double ToSegment(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		return FVector2D::Distance(P, FMath::ClosestPointOnSegment2D(P, A, B));
	}

	bool InPolygon(const TArray<FVector2D>& Poly, const FVector2D& P)
	{
		bool bIn = false;
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			if ((Poly[I].Y > P.Y) != (Poly[J].Y > P.Y)
				&& P.X < (Poly[J].X - Poly[I].X) * (P.Y - Poly[I].Y) / (Poly[J].Y - Poly[I].Y) + Poly[I].X)
			{
				bIn = !bIn;
			}
		}
		return bIn;
	}

	/** How wide the headland is along the edge A-B: narrow beside the rows, wide where they end. */
	double HeadlandM(const FVector2D& A, const FVector2D& B, const FVector2D& Perp)
	{
		return FMath::Lerp(MarginBeside, MarginEnds, FMath::Abs(FVector2D::DotProduct((B - A).GetSafeNormal(), Perp)));
	}

	double Area(const TArray<FVector2D>& Poly)
	{
		double Twice = 0.0;
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			Twice += Poly[J].X * Poly[I].Y - Poly[I].X * Poly[J].Y;
		}
		return FMath::Abs(Twice) * 0.5;
	}
}

double FMACityField::EdgeDistance(const FVector2D& P, double* Margin) const
{
	double Nearest = TNumericLimits<double>::Max();
	for (int32 I = 0, J = Polygon.Num() - 1; I < Polygon.Num(); J = I++)
	{
		const double Away = ToSegment(P, Polygon[J], Polygon[I]);
		if (Away < Nearest)
		{
			Nearest = Away;
			if (Margin)
			{
				*Margin = HeadlandM(Polygon[J], Polygon[I], Perp);
			}
		}
	}
	return InPolygon(Polygon, P) ? Nearest : -Nearest;
}

bool FMACityField::ByHouse(const FVector2D& P, double ClearM) const
{
	for (const TArray<FVector2D>& House : Houses)
	{
		if (InPolygon(House, P))
		{
			return true;
		}
		for (int32 I = 0, J = House.Num() - 1; I < House.Num(); J = I++)
		{
			if (ToSegment(P, House[J], House[I]) < ClearM)
			{
				return true;
			}
		}
	}
	return false;
}

bool FMACityField::Planted(const FVector2D& P) const
{
	if (!Box.IsInside(P) || !InPolygon(Polygon, P) || ByHouse(P, 2.0))
	{
		return false;
	}
	for (int32 I = 0, J = Polygon.Num() - 1; I < Polygon.Num(); J = I++)
	{
		if (ToSegment(P, Polygon[J], Polygon[I]) < HeadlandM(Polygon[J], Polygon[I], Perp))
		{
			return false;
		}
	}
	return true;
}

AMACityCrops::AMACityCrops()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork; // after the camera has moved
	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Static); // P360: the bales on it are static, and the actor never moves
	RootComponent = Root;
}

AMACityCrops* AMACityCrops::Spawn(UWorld* World, const FMACityLayout& Layout)
{
	if (!World || Layout.Farms.Num() == 0)
	{
		return nullptr;
	}
	AMACityCrops* Crops = World->SpawnActor<AMACityCrops>();
	if (!Crops)
	{
		return nullptr;
	}
	Crops->Tags.Add(TEXT("MACityRuntime"));
	if (!Crops->Load())
	{
		UE_LOG(LogTemp, Error, TEXT("CITYCROPS the farm meshes are missing: run tools\\city.ps1 -Only kit"));
		Crops->Destroy();
		return nullptr;
	}
	Crops->Plan(Layout);
	Crops->BuildGround();
	Crops->BuildCanopies();
	Crops->BuildStanding();
	World->GetSubsystem<UMACityCropsSubsystem>()->Crops = Crops;
	return Crops;
}

bool AMACityCrops::Load()
{
	TArray<FString> Names;
	for (int32 Crop = 0; Crop < PlantedCrops; ++Crop)
	{
		for (int32 Variant = 0; Variant < Variants; ++Variant)
		{
			Names.Add(FString::Printf(TEXT("crop_%s_%d"), Specs[Crop].Name, Variant));
		}
	}
	Names.Append({ TEXT("weed_0"), TEXT("weed_1"), TEXT("soil_ridge") });
	for (int32 Crop = 0; Crop < PlantedCrops; ++Crop)
	{
		Names.Add(FString::Printf(TEXT("cards_%s"), Specs[Crop].Name));
	}
	Names.Append({ TEXT("bale_round"), TEXT("bale_square"), TEXT("fruit_tree_0"), TEXT("fruit_tree_1") });
	check(Names.Num() == MeshCount);
	Meshes.Reset();
	for (const FString& Name : Names)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s/%s/%s.%s"), *KitFolder, *Name, *Name, *Name),
			nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (!Mesh)
		{
			return false;
		}
		Meshes.Add(Mesh);
	}
	return true;
}

void AMACityCrops::Plan(const FMACityLayout& Layout)
{
	TArray<const FMACityFarm*> Farms;
	for (const FMACityFarm& Farm : Layout.Farms)
	{
		if (Farm.Polygon.Num() >= 3)
		{
			Farms.Add(&Farm);
		}
	}
	Farms.Sort([](const FMACityFarm& A, const FMACityFarm& B) { return A.Id < B.Id; });

	// the crops are dealt from a shuffled deck, so a city with enough fields has all of them
	const EMACrop Full[] = { EMACrop::Corn, EMACrop::Wheat, EMACrop::Sunflower, EMACrop::Sorghum, EMACrop::Soy,
		EMACrop::Cabbage, EMACrop::Pumpkin, EMACrop::Stubble, EMACrop::Ploughed, EMACrop::Corn, EMACrop::Wheat };
	FRandomStream Deal(static_cast<int32>(HashCombine(GetTypeHash(Layout.Seed), GetTypeHash(369))));
	TArray<EMACrop> Deck;

	for (const FMACityFarm* Farm : Farms)
	{
		FMACityField Field;
		Field.Id = Farm->Id;
		Field.Polygon = Farm->Polygon;
		for (const FVector2D& P : Field.Polygon)
		{
			Field.Box += P;
		}
		for (const FMACityBuilding& Building : Layout.Buildings)
		{
			FBox2D Around(ForceInit);
			for (const FVector2D& P : Building.Footprint)
			{
				Around += P;
			}
			if (Building.Footprint.Num() >= 3 && Around.Intersect(Field.Box))
			{
				Field.Houses.Add(Building.Footprint);
			}
		}
		const double Rad = FMath::DegreesToRadians(Farm->RowAngleDeg);
		Field.Along = FVector2D(FMath::Cos(Rad), FMath::Sin(Rad));
		Field.Perp = FVector2D(-Field.Along.Y, Field.Along.X);
		Field.YM = Farm->YM;
		Field.YawDeg = Farm->RowAngleDeg;
		Field.Seed = static_cast<int32>(HashCombine(GetTypeHash(Layout.Seed), GetTypeHash(Farm->Id)));
		FRandomStream Dice(Field.Seed);

		if (Farm->Kind == TEXT("orchard"))
		{
			Field.Crop = EMACrop::Orchard;
		}
		else if (Farm->Kind != TEXT("crop"))
		{
			Field.Crop = EMACrop::Pasture;
		}
		else
		{
			TSet<EMACrop> Beside;
			const FBox2D Near = Field.Box.ExpandBy(10.0);
			for (const FMACityField& Other : Fields)
			{
				if (Near.Intersect(Other.Box))
				{
					Beside.Add(Other.Crop);
				}
			}
			int32 Pick = INDEX_NONE;
			for (int32 Try = 0; Try < 2 && Pick == INDEX_NONE; ++Try)
			{
				Pick = Deck.IndexOfByPredicate([&Beside](EMACrop C) { return !Beside.Contains(C); });
				if (Pick == INDEX_NONE)
				{
					TArray<EMACrop> Fresh(Full, UE_ARRAY_COUNT(Full));
					for (int32 I = Fresh.Num() - 1; I > 0; --I)
					{
						Fresh.Swap(I, Deal.RandRange(0, I));
					}
					Deck.Append(Fresh);
				}
			}
			Pick = FMath::Max(Pick, 0);
			Field.Crop = Deck[Pick];
			Deck.RemoveAt(Pick);
			if (Dice.FRand() < 0.6f)
			{
				const double V = FVector2D::DotProduct(Field.Box.GetCenter(), Field.Perp) + Dice.FRandRange(-12.f, 12.f);
				const double Slope = Dice.FRandRange(-0.25f, 0.25f);
				Field.Lanes.Add(FVector2D(V - Slope * FVector2D::DotProduct(Field.Box.GetCenter(), Field.Along), Slope));
			}
		}
		const FVector2D Middle = Field.Box.GetCenter();
		UE_LOG(LogTemp, Display, TEXT("CITYCROPS field id=%s crop=%s at=(%.1f, %.1f) rows=%.1f area=%.0f"), *Field.Id,
			CropName(Field.Crop), Middle.X, Middle.Y, Field.YawDeg, Area(Field.Polygon));
		Fields.Add(MoveTemp(Field));
	}
}

AMACityCrops* AMACityCrops::Of(const UWorld* World)
{
	const UMACityCropsSubsystem* Subsystem = World ? World->GetSubsystem<UMACityCropsSubsystem>() : nullptr;
	return Subsystem ? Subsystem->Crops.Get() : nullptr;
}

float AMACityCrops::StealthScale(const UWorld* World, const FVector& Location, bool bCrouched)
{
	const AMACityCrops* Crops = Of(World);
	if (!Crops || !Crops->bShown)
	{
		return 1.f;
	}
	const FVector2D P(Location.X / 100.0, Location.Y / 100.0);
	const FMACityField* Field = Crops->Fields.FindByPredicate([&P](const FMACityField& F) { return F.Planted(P); });
	if (!Field)
	{
		return 1.f;
	}
	switch (Field->Crop)
	{
	case EMACrop::Corn:
	case EMACrop::Sunflower:
	case EMACrop::Sorghum:
		return 0.15f;
	case EMACrop::Wheat:
		return bCrouched ? 0.15f : 0.7f;
	case EMACrop::Soy:
	case EMACrop::Cabbage:
	case EMACrop::Pumpkin:
		return bCrouched ? 0.45f : 1.f;
	default:
		return 1.f;
	}
}

void AMACityCrops::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const APlayerController* Controller = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const APlayerCameraManager* Camera = Controller ? Controller->PlayerCameraManager.Get() : nullptr;
	if (!Camera)
	{
		return;
	}
	const bool bShow = CVarCrops.GetValueOnGameThread() != 0;
	if (bShow != bShown)
	{
		bShown = bShow;
		for (UInstancedStaticMeshComponent* Comp : Made)
		{
			Comp->SetVisibility(bShow);
		}
		for (UProceduralMeshComponent* Comp : Canopies)
		{
			Comp->SetVisibility(bShow);
		}
	}
	const FVector2D Eye = FVector2D(Camera->GetCameraLocation()) / 100.0;
	for (int32 Tier = 0; Tier < Tiers; ++Tier)
	{
		Stream(Tier, Eye);
	}
}

void AMACityCrops::Stream(int32 Tier, const FVector2D& Eye)
{
	const double Side = CellM[Tier];
	auto Away = [&Eye, Side](const FIntPoint& C) { return FVector2D::Distance(Eye, FVector2D((C.X + 0.5) * Side, (C.Y + 0.5) * Side)); };

	const double Moved = FVector2D::Distance(Eye, SeenFrom[Tier]);
	if (Moved > Side * 0.25)
	{
		if (Moved > Side * 3.0)
		{
			bSaid[Tier] = false;   // a jump: fill all at once, and say what stands there
		}
		SeenFrom[Tier] = Eye;
		for (auto It = Cells[Tier].CreateIterator(); It; ++It)
		{
			if (Away(It.Key()) > ReachM[Tier] + Side)
			{
				Release(Tier, It.Value());
				It.RemoveCurrent();
			}
		}
		Pending[Tier].Reset();
		const int32 Reach = FMath::CeilToInt32(ReachM[Tier] / Side) + 1;
		const FIntPoint Here(FMath::FloorToInt32(Eye.X / Side), FMath::FloorToInt32(Eye.Y / Side));
		for (int32 X = -Reach; X <= Reach; ++X)
		{
			for (int32 Y = -Reach; Y <= Reach; ++Y)
			{
				const FIntPoint C = Here + FIntPoint(X, Y);
				if (Away(C) > ReachM[Tier] || Cells[Tier].Contains(C))
				{
					continue;
				}
				const FBox2D Cell(FVector2D(C.X * Side, C.Y * Side), FVector2D((C.X + 1) * Side, (C.Y + 1) * Side));
				if (Fields.ContainsByPredicate([&Cell](const FMACityField& F) { return F.Crop != EMACrop::Pasture
					&& F.Crop != EMACrop::Orchard && F.Box.Intersect(Cell); }))
				{
					Pending[Tier].Add(C);
				}
			}
		}
		Pending[Tier].Sort([&Away](const FIntPoint& A, const FIntPoint& B) { return Away(A) > Away(B); }); // Pop takes the nearest
	}

	for (int32 Budget = bSaid[Tier] ? (Tier == Near ? 4 : 2) : 1000; Budget > 0 && Pending[Tier].Num() > 0; --Budget)
	{
		const FIntPoint C = Pending[Tier].Pop();
		Fill(Tier, C, Cells[Tier].FindOrAdd(C));
	}
	if (!bSaid[Tier] && Pending[Tier].Num() == 0)
	{
		bSaid[Tier] = true;
		int32 Count = 0;
		for (const TPair<FIntPoint, FCell>& Pair : Cells[Tier])
		{
			Count += Pair.Value.Count;
		}
		UE_LOG(LogTemp, Display, TEXT("CITYCROPS %s cells=%d instances=%d at (%.0f, %.0f)"), Tier == Near ? TEXT("near") : TEXT("mid"),
			Cells[Tier].Num(), Count, Eye.X, Eye.Y);
	}
}

void AMACityCrops::Fill(int32 Tier, const FIntPoint& At, FCell& Cell)
{
	const double Side = CellM[Tier];
	const FBox2D Box(FVector2D(At.X * Side, At.Y * Side), FVector2D((At.X + 1) * Side, (At.Y + 1) * Side));
	auto Mine = [&Box](const FVector2D& P) { return P.X >= Box.Min.X && P.X < Box.Max.X && P.Y >= Box.Min.Y && P.Y < Box.Max.Y; };
	TMap<int32, TArray<FTransform>> Stand;

	for (const FMACityField& Field : Fields)
	{
		if (Field.Crop == EMACrop::Pasture || Field.Crop == EMACrop::Orchard || !Field.Box.Intersect(Box))
		{
			continue;
		}
		const FSpec& Spec = Specs[static_cast<int32>(Field.Crop)];
		double UMin = TNumericLimits<double>::Max(), UMax = -UMin, VMin = UMin, VMax = -UMin;
		for (const FVector2D& Corner : { Box.Min, Box.Max, FVector2D(Box.Min.X, Box.Max.Y), FVector2D(Box.Max.X, Box.Min.Y) })
		{
			const double U = FVector2D::DotProduct(Corner, Field.Along), V = FVector2D::DotProduct(Corner, Field.Perp);
			UMin = FMath::Min(UMin, U), UMax = FMath::Max(UMax, U), VMin = FMath::Min(VMin, V), VMax = FMath::Max(VMax, V);
		}
		// rows of 2 m tiles stand on the lines v = k * Row; square patches fill the squares between
		const double Shift = Spec.bPatch ? 0.5 : 0.0;
		for (int32 K = FMath::FloorToInt32(VMin / Spec.Row) - 1; K <= FMath::CeilToInt32(VMax / Spec.Row); ++K)
		{
			for (int32 J = FMath::FloorToInt32(UMin / Spec.Tile) - 1; J <= FMath::CeilToInt32(UMax / Spec.Tile); ++J)
			{
				const double U = (J + 0.5) * Spec.Tile, V = (K + Shift) * Spec.Row;
				const FVector2D P = Field.Along * U + Field.Perp * V;
				if (!Mine(P))
				{
					continue;
				}
				const FVector2D Half = Field.Along * (Spec.Tile * 0.5);
				const FVector2D Deep = Field.Perp * (Spec.bPatch ? Spec.Row * 0.5 : 0.0);
				if (!Field.Planted(P - Half - Deep) || !Field.Planted(P + Half - Deep) || !Field.Planted(P - Half + Deep)
					|| !Field.Planted(P + Half + Deep))
				{
					continue;
				}
				if (Tier == Near && Spec.Ridge > 0.0)
				{
					Stand.FindOrAdd(RidgeMesh).Emplace(FRotator(0.0, Field.YawDeg, 0.0), FVector(P.X, P.Y, Field.YM) * 100.0,
						FVector(Spec.Tile / 2.0, Spec.Row, Spec.Ridge));
				}
				if (Field.Crop >= EMACrop::Ploughed)
				{
					continue;
				}
				FRandomStream Dice(static_cast<int32>(HashCombine(GetTypeHash(Field.Seed), HashCombine(GetTypeHash(K), GetTypeHash(J)))));
				const float Gap = Dice.FRand(), Kind = Dice.FRand(), Size = Dice.FRandRange(0.9f, 1.08f), Turn = Dice.FRand();
				int32 Variant = Kind < BrokenShare ? 2 : (Kind < 0.56f ? 0 : 1);
				// wheat stands a tenth over its picture: at 1.15 m a crouched head showed above it
				float Tall = Field.Crop == EMACrop::Wheat ? Size * 1.1f : Size;
				const bool bTrampled = Field.Lanes.ContainsByPredicate([U, V](const FVector2D& L) { return FMath::Abs(V - L.X - L.Y * U) < 0.7; });
				if (bTrampled)
				{
					Variant = 2;
					Tall *= 0.35f;
				}
				else if (Gap < GapShare)
				{
					// a gap in a row close by; a sown square only stands thinner, and so does everything further off:
					// a bare square reads as a hole
					if (Tier == Near && !Spec.bPatch)
					{
						continue;
					}
					Tall *= Spec.bPatch ? 0.55f : 0.7f;
				}
				// sunflowers all look the same way; the others may be turned end for end
				const double Yaw = Field.YawDeg + (Field.Crop != EMACrop::Sunflower && Turn < 0.5f ? 180.0 : 0.0);
				const int32 Crop = static_cast<int32>(Field.Crop);
				const int32 Mesh = Tier == Near ? Crop * Variants + Variant : CardsMesh + Crop;
				Stand.FindOrAdd(Mesh).Emplace(FRotator(0.0, Yaw, 0.0), FVector(P.X, P.Y, Field.YM + Spec.Ridge * 0.6) * 100.0,
					FVector(1.0, 1.0, Tall));
			}
		}

		// sparse weeds on the headland, a few between the rows
		if (Tier == Near)
		{
			FRandomStream Dice(static_cast<int32>(HashCombine(GetTypeHash(Field.Seed), HashCombine(GetTypeHash(At.X), GetTypeHash(At.Y * 7919)))));
			for (int32 I = 0; I < 14; ++I)
			{
				const FVector2D P(Dice.FRandRange(Box.Min.X, Box.Max.X), Dice.FRandRange(Box.Min.Y, Box.Max.Y));
				const float Keep = Dice.FRand(), Size = Dice.FRandRange(0.35f, 1.1f), Turn = Dice.FRandRange(0.f, 360.f);
				const int32 Which = Dice.FRand() < 0.6f ? WeedMesh : WeedMesh + 1;
				if (Field.EdgeDistance(P) < 0.15 || (Field.Planted(P) && Keep > 0.08f) || Keep > 0.75f)
				{
					continue;
				}
				Stand.FindOrAdd(Which).Emplace(FRotator(0.0, Turn, 0.0), FVector(P.X, P.Y, Field.YM) * 100.0, FVector(Size));
			}
		}
	}

	Cell.Count = 0;
	for (const TPair<int32, TArray<FTransform>>& Pair : Stand)
	{
		if (UInstancedStaticMeshComponent* Comp = Component(Tier, Pair.Key))
		{
			Comp->AddInstances(Pair.Value, false, true);
			Cell.Comps.Emplace(Pair.Key, Comp);
			Cell.Count += Pair.Value.Num();
		}
	}
}

UInstancedStaticMeshComponent* AMACityCrops::Component(int32 Tier, int32 Mesh)
{
	if (TArray<UInstancedStaticMeshComponent*>* Free = Spare[Tier].Find(Mesh))
	{
		if (Free->Num() > 0)
		{
			return Free->Pop();
		}
	}
	UInstancedStaticMeshComponent* Comp = NewObject<UInstancedStaticMeshComponent>(this);
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetStaticMesh(Meshes[Mesh]);
	Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Comp->SetCanEverAffectNavigation(false);
	Comp->SetCastShadow(Tier == Near && Mesh < WeedMesh);
	Comp->bReceivesDecals = false;
	Comp->bAffectDistanceFieldLighting = false;
	if (Mesh != RidgeMesh || Tier == Near)
	{
		Comp->SetCullDistances(0, CullCm[Tier]);
	}
	Comp->SetupAttachment(GetRootComponent());
	Comp->SetVisibility(bShown || Mesh == RidgeMesh);
	Comp->RegisterComponent();
	if (Mesh != RidgeMesh)
	{
		Made.Add(Comp);      // what MA.City.Crops hides: the plants, not the earth
	}
	else
	{
		AddInstanceComponent(Comp);
	}
	return Comp;
}

void AMACityCrops::Release(int32 Tier, FCell& Cell)
{
	for (const TPair<int32, UInstancedStaticMeshComponent*>& Pair : Cell.Comps)
	{
		Pair.Value->ClearInstances();
		Spare[Tier].FindOrAdd(Pair.Key).Add(Pair.Value);
	}
	Cell.Comps.Reset();
	Cell.Count = 0;
}
