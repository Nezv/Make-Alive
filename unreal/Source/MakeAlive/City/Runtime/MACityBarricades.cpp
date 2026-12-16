#include "City/Runtime/MACityBarricades.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInterface.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UObject/UnrealType.h"

#include "City/Generate/MABarricadeGen.h"
#include "City/Generate/MACityGen.h"

#include <cmath>

namespace
{
	const TCHAR* VehiclePkg = TEXT("/Game/Vehicles");
	const TCHAR* CoverPkg = TEXT("/Game/CityKit/Cover");
	const TCHAR* MaterialsPkg = TEXT("/Game/CityKit/Materials");

	UStaticMesh* LoadMeshQuiet(const FString& PackagePath)
	{
		if (PackagePath.IsEmpty())
		{
			return nullptr;
		}
		FString Full = PackagePath;
		if (!Full.Contains(TEXT(".")))
		{
			Full = PackagePath + TEXT(".") + FPaths::GetBaseFilename(PackagePath);
		}
		return LoadObject<UStaticMesh>(nullptr, *Full, nullptr, LOAD_Quiet | LOAD_NoWarn);
	}

	UStaticMesh* LoadBasicShape(const TCHAR* Name)
	{
		return LoadMeshQuiet(FString::Printf(TEXT("/Engine/BasicShapes/%s"), Name));
	}

	UMaterialInterface* LoadBarricadeMaterial(const FString& Kind)
	{
		// place_barricades.py creates these grey materials in the editor; at runtime reuse them if present.
		const FString Path = FString::Printf(TEXT("%s/M_Barricade_%s"), MaterialsPkg, *Kind);
		FString Full = Path + TEXT(".") + FPaths::GetBaseFilename(Path);
		return LoadObject<UMaterialInterface>(nullptr, *Full, nullptr, LOAD_Quiet | LOAD_NoWarn);
	}

	bool MeshLongAxisIsX(const UStaticMesh* Mesh)
	{
		if (!Mesh)
		{
			return true;
		}
		const FBoxSphereBounds Bounds = Mesh->GetBounds();
		return Bounds.BoxExtent.X >= Bounds.BoxExtent.Y;
	}

	int32 VehicleFrontSign(UStaticMesh* AmbulanceMesh)
	{
		// tools/unreal/place_barricades.py front_sign(): the /Game/Vehicles fronts look along +Y/-Y
		// (centre of the ambulance bounds below/above 0); +1 when the mesh is missing.
		if (!AmbulanceMesh)
		{
			return 1;
		}
		return AmbulanceMesh->GetBounds().Origin.Y < 0.0 ? 1 : -1;
	}

	double YawOfDeg(double Dx, double Dz)
	{
		return std::atan2(Dz, Dx) * (180.0 / PI);
	}

	FVector PlaceCm(double X, double YUp, double Z)
	{
		return FVector(X * 100.0, Z * 100.0, YUp * 100.0);
	}

	struct FBarGroup
	{
		FString Key;
		UStaticMesh* Mesh = nullptr;
		FString MaterialKind; // blockout groups only
		TArray<FTransform> Transforms;
	};

	FString ResolveCityJsonPath(const FString& In)
	{
		const FString Clean = In.TrimQuotes();
		if (FPaths::FileExists(Clean))
		{
			return FPaths::ConvertRelativePathToFull(Clean);
		}
		if (!FPaths::IsRelative(Clean))
		{
			return FPaths::ConvertRelativePathToFull(Clean);
		}
		const TArray<FString> Bases = {
			FPaths::ProjectDir(),
			FPaths::Combine(FPaths::ProjectDir(), TEXT("../")),
			FPaths::ProjectContentDir()
		};
		for (const FString& Base : Bases)
		{
			const FString Candidate = FPaths::ConvertRelativePathToFull(FPaths::Combine(Base, Clean));
			if (FPaths::FileExists(Candidate))
			{
				return Candidate;
			}
		}
		return FPaths::ConvertRelativePathToFull(Clean);
	}
}

namespace MACityBarricades
{
	AActor* Spawn(UWorld* World, const TArray<FMACityBarricade>& Items, int32& OutPlaced, int32& OutRealMeshItems,
		int32& OutBlockoutItems)
	{
		OutPlaced = 0;
		OutRealMeshItems = 0;
		OutBlockoutItems = 0;
		if (!World || Items.Num() == 0)
		{
			return nullptr;
		}
		const double T0 = FPlatformTime::Seconds();

		TArray<FBarGroup> Groups;
		TMap<FString, int32> Lookup;
		auto GroupIndex = [&Groups, &Lookup](const FString& Key, UStaticMesh* Mesh, const FString& MaterialKind) -> int32
		{
			int32* Found = Lookup.Find(Key);
			if (Found)
			{
				return *Found;
			}
			const int32 Index = Groups.AddDefaulted();
			Groups[Index].Key = Key;
			Groups[Index].Mesh = Mesh;
			Groups[Index].MaterialKind = MaterialKind;
			Lookup.Add(Key, Index);
			return Index;
		};

		UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
		UStaticMesh* Cylinder = LoadBasicShape(TEXT("Cylinder"));
		UStaticMesh* Ambulance = nullptr;
		bool bAmbulanceTried = false;

		for (const FMACityBarricade& B : Items)
		{
			const double X = B.AtM.X;
			const double Y = B.AtM.Y;
			const double Z = B.AtM.Z;
			const double Dx = B.Dir.X;
			const double Dz = B.Dir.Y;
			const double Yaw = YawOfDeg(Dx, Dz);
			const double W = B.SizeM.X > 0.0 ? B.SizeM.X : 0.5;
			const double L = B.SizeM.Y > 0.0 ? B.SizeM.Y : 0.5;
			const double H = B.SizeM.Z > 0.0 ? B.SizeM.Z : 0.5;

			auto AddCube = [&](double CentreY)
			{
				const int32 Gi = GroupIndex(FString::Printf(TEXT("cube:%s"), *B.Kind), Cube, B.Kind);
				Groups[Gi].Transforms.Add(FTransform(FRotator(0.0, Yaw, 0.0),
					PlaceCm(X, CentreY, Z), FVector(L, W, H)));
				++OutBlockoutItems;
			};
			auto AddCylinder = [&](double Diameter)
			{
				const int32 Gi = GroupIndex(FString::Printf(TEXT("cyl:%s"), *B.Kind), Cylinder, B.Kind);
				Groups[Gi].Transforms.Add(FTransform(FRotator(90.0, Yaw, 0.0),
					PlaceCm(X, Y + Diameter * 0.5, Z), FVector(Diameter, Diameter, L)));
				++OutBlockoutItems;
			};

			bool bPlaced = false;
			if (B.Kind == TEXT("vehicle"))
			{
				const FString Path = FString::Printf(TEXT("%s/%s"), VehiclePkg, *B.Model);
				if (UStaticMesh* Mesh = LoadMeshQuiet(Path))
				{
					double VehicleYaw = Yaw;
					if (!MeshLongAxisIsX(Mesh))
					{
						if (!bAmbulanceTried)
						{
							bAmbulanceTried = true;
							Ambulance = LoadMeshQuiet(FString::Printf(TEXT("%s/ambulance_intact"), VehiclePkg));
						}
						const int32 Front = VehicleFrontSign(Ambulance);
						VehicleYaw = Yaw - (Front > 0 ? 90.0 : -90.0);
					}
					const int32 Gi = GroupIndex(FString::Printf(TEXT("mesh:%s"), *Path), Mesh, FString());
					Groups[Gi].Transforms.Add(FTransform(FRotator(0.0, VehicleYaw, 0.0),
						PlaceCm(X, Y, Z), FVector::OneVector));
					++OutRealMeshItems;
					bPlaced = true;
				}
			}
			else if (B.Kind == TEXT("jersey_block") || B.Kind == TEXT("sandbag_wall"))
			{
				const FString Stem = B.Kind == TEXT("jersey_block") ? TEXT("jersey_barrier") : TEXT("sandbag_wall");
				const FString Path = FString::Printf(TEXT("%s/%s/%s"), CoverPkg, *Stem, *Stem);
				if (UStaticMesh* Mesh = LoadMeshQuiet(Path))
				{
					const double AxisYaw = MeshLongAxisIsX(Mesh) ? Yaw : Yaw - 90.0;
					const int32 Gi = GroupIndex(FString::Printf(TEXT("mesh:%s"), *Path), Mesh, FString());
					Groups[Gi].Transforms.Add(FTransform(FRotator(0.0, AxisYaw, 0.0),
						PlaceCm(X, Y, Z), FVector::OneVector));
					++OutRealMeshItems;
					bPlaced = true;
				}
			}
			if (!bPlaced)
			{
				if (B.Kind == TEXT("fallen_tree"))
				{
					AddCylinder(0.55);
				}
				else if (B.Kind == TEXT("razor_wire"))
				{
					AddCylinder(W);
				}
				else if (B.Kind == TEXT("checkpoint_gate"))
				{
					AddCube(Y + 1.05);
				}
				else
				{
					AddCube(Y + H * 0.5);
				}
			}
			++OutPlaced;
		}

		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* Actor = World->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Params);
		if (!Actor)
		{
			UE_LOG(LogTemp, Warning, TEXT("CITYBARRICADES spawn failed (no actor)"));
			return nullptr;
		}
		USceneComponent* Root = NewObject<USceneComponent>(Actor, TEXT("Root"));
		Root->SetMobility(EComponentMobility::Movable);
		Actor->SetRootComponent(Root);
		Root->RegisterComponent();
		Actor->Tags.Add(TEXT("MABarricade"));
		Actor->Tags.Add(TEXT("MACityRuntime"));

		for (const FBarGroup& G : Groups)
		{
			if (!G.Mesh || G.Transforms.Num() == 0)
			{
				continue;
			}
			const FName ComponentName = MakeUniqueObjectName(Actor, UHierarchicalInstancedStaticMeshComponent::StaticClass(),
				FName(*FString::Printf(TEXT("Barricade_%s"), *G.Key.Replace(TEXT("/"), TEXT("_")))));
			UHierarchicalInstancedStaticMeshComponent* Comp =
				NewObject<UHierarchicalInstancedStaticMeshComponent>(Actor, ComponentName);
			Actor->AddInstanceComponent(Comp);
			Comp->SetMobility(EComponentMobility::Movable);
			Comp->SetStaticMesh(G.Mesh);
			Comp->SetCollisionProfileName(TEXT("MA_SimpleWorld"));
			Comp->SetVisibility(true, false);
			Comp->SetCastShadow(true);
			Comp->SetupAttachment(Actor->GetRootComponent());
			Comp->RegisterComponent();
			if (!G.MaterialKind.IsEmpty())
			{
				if (UMaterialInterface* Mat = LoadBarricadeMaterial(G.MaterialKind))
				{
					Comp->SetMaterial(0, Mat);
				}
			}
			Comp->AddInstances(G.Transforms, false, false, true);
		}

		const double Ms = (FPlatformTime::Seconds() - T0) * 1000.0;
		UE_LOG(LogTemp, Display, TEXT("CITYBARRICADES stage Barricades: items=%d real=%d blockout=%d groups=%d %.1f ms"),
			OutPlaced, OutRealMeshItems, OutBlockoutItems, Groups.Num(), Ms);
		return Actor;
	}
}

UMACityBarricadeSpawnCheckCommandlet::UMACityBarricadeSpawnCheckCommandlet(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	LogToConsole = true;
	UseCommandletResultAsExitCode = true;
}

int32 UMACityBarricadeSpawnCheckCommandlet::Main(const FString& Params)
{
	FMACityLayout Layout;
	FString SeedText;
	if (FParse::Value(*Params, TEXT("seed="), SeedText))
	{
		const int32 Seed = FCString::Atoi(*SeedText.TrimQuotes());
		const FString Repo = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("../")));
		FString RulesPath;
		if (!FParse::Value(*Params, TEXT("rules="), RulesPath))
		{
			RulesPath = FPaths::Combine(Repo, TEXT("tools/P242_City_WaveFour/world/world_rules.json"));
		}
		else
		{
			RulesPath = ResolveCityJsonPath(RulesPath);
		}
		FString LibraryPath;
		if (!FParse::Value(*Params, TEXT("library="), LibraryPath))
		{
			LibraryPath = FPaths::Combine(Repo, TEXT("models/library/library.json"));
		}
		else
		{
			LibraryPath = ResolveCityJsonPath(LibraryPath);
		}
		FString Error;
		if (!MACityGen::Generate(Seed, RulesPath, LibraryPath, Layout, Error))
		{
			UE_LOG(LogTemp, Error, TEXT("CITYBARSPAWN FAIL city seed=%d %s"), Seed, *Error);
			return 1;
		}
		FMABarricadesData Data;
		if (!MABarricadeGen::Build(Layout, LibraryPath, Data, Error))
		{
			UE_LOG(LogTemp, Error, TEXT("CITYBARSPAWN FAIL barricades seed=%d %s"), Seed, *Error);
			return 1;
		}
	}
	else
	{
		FString InPath;
		if (!FParse::Value(*Params, TEXT("in="), InPath))
		{
			InPath = TEXT("models/city/city.json");
		}
		InPath = ResolveCityJsonPath(InPath);
		if (!Layout.LoadFromJson(InPath))
		{
			UE_LOG(LogTemp, Error, TEXT("CITYBARSPAWN FAIL cannot load %s"), *InPath);
			return 1;
		}
	}

	if (!GEngine)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYBARSPAWN FAIL no engine"));
		return 1;
	}
	FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MACityBarricadeSpawnCheckWorld"));
	if (!World)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYBARSPAWN FAIL could not create a transient world"));
		return 1;
	}
	WorldContext.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();

	int32 Placed = 0;
	int32 RealMesh = 0;
	int32 Blockout = 0;
	AActor* Actor = MACityBarricades::Spawn(World, Layout.Barricades, Placed, RealMesh, Blockout);
	const bool bOk = Placed == Layout.Barricades.Num() && (Layout.Barricades.Num() == 0 || Actor != nullptr);
	UE_LOG(LogTemp, Display, TEXT("CITYBARSPAWN OK placed=%d real=%d blockout=%d items=%d"),
		Placed, RealMesh, Blockout, Layout.Barricades.Num());

	World->DestroyWorld(false);
	GEngine->DestroyWorldContext(World);
	return bOk ? 0 : 1;
}
