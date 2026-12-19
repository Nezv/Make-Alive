#include "Vehicles/MAVehicleWeathering.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Math/RandomStream.h"
#include "Misc/Crc.h"

namespace
{
	// tools/P202_Vehicles_WaveOne/vehicles_unreal/vehicle_materials.py: M_VehiclePaint parameters Colour (vector),
	// Dirt, Mud, Rust, Fade, Burn (scalars); the instances MI_VehiclePaint_<colour>, MI_VehicleGlass_Dirty / _Broken.
	const TCHAR* InstancesDir = TEXT("/Game/Authored/Environment/Vehicles/Instances");

	/** Poses of a weathered vehicle. */
	enum class EPose : uint8
	{
		AsPlaced,
		Diagonal,
		Rolled,
	};

	void SplitModel(const FString& Model, FString& OutFamily, FString& OutState)
	{
		int32 Cut = INDEX_NONE;
		if (Model.FindLastChar(TEXT('_'), Cut))
		{
			OutFamily = Model.Left(Cut);
			OutState = Model.Mid(Cut + 1);
		}
		else
		{
			OutFamily = Model;
			OutState = TEXT("intact");
		}
	}

	/** Cars that may be swung across the road or turned over (the bus, fire engine, ambulance and army truck stay as placed). */
	bool IsLight(const FString& Family)
	{
		return Family == TEXT("sedan") || Family == TEXT("taxi") || Family == TEXT("police") || Family == TEXT("pickup")
			|| Family == TEXT("suv4x4") || Family == TEXT("van");
	}

	/** Cars whose paint colour the weathering picks (a taxi stays yellow, a cruiser black and white, the rest keep theirs). */
	bool IsCivilian(const FString& Family)
	{
		return Family == TEXT("sedan") || Family == TEXT("pickup") || Family == TEXT("suv4x4") || Family == TEXT("van");
	}

	UMaterialInterface* LoadInstance(const TCHAR* Name)
	{
		const FString Path = FString::Printf(TEXT("%s/%s.%s"), InstancesDir, Name, Name);
		return LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
	}

	UStaticMesh* LoadVehicleMesh(const FString& Model)
	{
		const FString Path = FString::Printf(TEXT("/Game/Vehicles/%s.%s"), *Model, *Model);
		return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
	}

	/** The apocalypse's colours: dusty slate and teal, blue-greys, charcoal and black, olive, faded brown, grey, dirty white. sRGB bytes.
	 *  Pass 2: the cool slate/teal/blue-grey/olive/charcoal entries are a touch deeper and more saturated so they stay rich,
	 *  not washed to grey, under the brighter overcast sky. */
	struct FPaintChoice
	{
		uint8 R, G, B;
		float Weight;
	};
	const FPaintChoice Palette[] = {
		{58, 92, 100, 15.f},   // dusty slate teal
		{74, 92, 116, 13.f},   // blue-grey
		{104, 122, 132, 6.f},  // pale dusty blue-grey
		{40, 44, 50, 13.f},    // charcoal
		{22, 22, 24, 9.f},     // black
		{86, 94, 54, 10.f},    // dull olive
		{112, 78, 52, 9.f},    // faded brown
		{122, 124, 124, 14.f}, // grey
		{200, 198, 188, 8.f},  // dirty off-white
		{96, 52, 48, 4.f},     // sun-faded maroon
	};

	FLinearColor PickPaint(float Die)
	{
		float Total = 0.f;
		for (const FPaintChoice& C : Palette)
		{
			Total += C.Weight;
		}
		float At = Die * Total;
		for (const FPaintChoice& C : Palette)
		{
			if (At < C.Weight)
			{
				return FLinearColor::FromSRGBColor(FColor(C.R, C.G, C.B));
			}
			At -= C.Weight;
		}
		return FLinearColor::FromSRGBColor(FColor(122, 124, 124));
	}

	FVector LocalOnVehicle(bool bLengthIsY, double Across, double Along, double Z)
	{
		return bLengthIsY ? FVector(Across, Along, Z) : FVector(Along, Across, Z);
	}
}

namespace MAVehicleWeathering
{
	FString PickModel(const FString& Model, const FString& Key)
	{
		FString Family, State;
		SplitModel(Model, Family, State);
		if (Family != TEXT("sedan"))
		{
			return Model;
		}
		FRandomStream Rng((int32)FCrc::StrCrc32(*Key) ^ 0x2F6B3D);
		// sedans are 27 % of the mix and cruisers 6 %: 30 % of the sedans turned cruiser makes about 15 % police cars
		return Rng.FRand() < 0.30f ? FString::Printf(TEXT("police_%s"), *State) : Model;
	}

	void Apply(AStaticMeshActor* Vehicle, const FString& Model, const FString& Key)
	{
		UStaticMeshComponent* Comp = Vehicle ? Vehicle->GetStaticMeshComponent() : nullptr;
		if (!Comp || !Comp->GetStaticMesh())
		{
			return;
		}
		FString Family, State;
		SplitModel(Model, Family, State);

		// every draw up front, so one decision never moves another's
		FRandomStream Rng((int32)FCrc::StrCrc32(*Key) ^ 0x51ED27);
		const float PoseDie = Rng.FRand();
		const float RollKindDie = Rng.FRand();
		const float AmountDie = Rng.FRand();
		const float SignDie = Rng.FRand();
		const float ColourDie = Rng.FRand();
		const float DirtDie = Rng.FRand();
		const float MudDie = Rng.FRand();
		const float RustDie = Rng.FRand();
		const float FadeDie = Rng.FRand();

		EPose Pose = EPose::AsPlaced;
		if (IsLight(Family))
		{
			Pose = PoseDie < 0.13f ? EPose::Rolled : PoseDie < 0.33f ? EPose::Diagonal : EPose::AsPlaced;
		}

		if (Pose != EPose::AsPlaced)
		{
			const FTransform Old = Vehicle->GetActorTransform();
			const FBoxSphereBounds OldBounds = Comp->GetStaticMesh()->GetBounds();
			const FVector OldCentre = Old.TransformPosition(OldBounds.Origin);
			const double SignedTurn = SignDie < 0.5f ? 1.0 : -1.0;
			FQuat NewRot = Old.GetRotation();
			double NewZ = Old.GetLocation().Z;
			FBoxSphereBounds NewBounds = OldBounds;

			if (Pose == EPose::Diagonal)
			{
				// across the road: 18 to 38 degrees more than the generator's own skew
				const double Extra = SignedTurn * (18.0 + 20.0 * AmountDie);
				NewRot = FQuat(FVector::UpVector, FMath::DegreesToRadians(Extra)) * Old.GetRotation();
				Vehicle->Tags.AddUnique(TEXT("MACrashedAngle"));
			}
			else
			{
				// a wreck that rolled: the crashed mesh, if the car was still whole, turned about its long axis
				if (State == TEXT("intact"))
				{
					if (UStaticMesh* Crashed = LoadVehicleMesh(Family + TEXT("_crashed")))
					{
						Comp->SetStaticMesh(Crashed);
						State = TEXT("crashed");
						NewBounds = Crashed->GetBounds();
					}
				}
				const bool bLengthIsY = NewBounds.BoxExtent.Y >= NewBounds.BoxExtent.X;
				const FVector LongAxis = bLengthIsY ? FVector::YAxisVector : FVector::XAxisVector;
				const double RollDeg = RollKindDie < 0.7f
					? SignedTurn * (82.0 + 12.0 * AmountDie)  // on its side, leaning a little
					: 180.0 + (AmountDie - 0.5) * 10.0;       // on its roof
				NewRot = Old.GetRotation() * FQuat(LongAxis, FMath::DegreesToRadians(RollDeg));

				// ground it: where the wheels stood is where the lowest corner of the turned bounds goes (2 cm into the road)
				const double GroundMinZ = Old.GetLocation().Z + OldBounds.Origin.Z - OldBounds.BoxExtent.Z;
				double MinRelZ = TNumericLimits<double>::Max();
				for (int32 Corner = 0; Corner < 8; ++Corner)
				{
					const FVector Offset((Corner & 1) ? NewBounds.BoxExtent.X : -NewBounds.BoxExtent.X,
						(Corner & 2) ? NewBounds.BoxExtent.Y : -NewBounds.BoxExtent.Y,
						(Corner & 4) ? NewBounds.BoxExtent.Z : -NewBounds.BoxExtent.Z);
					MinRelZ = FMath::Min(MinRelZ, NewRot.RotateVector(NewBounds.Origin + Offset).Z);
				}
				NewZ = GroundMinZ - MinRelZ - 2.0;
				Vehicle->Tags.AddUnique(TEXT("MAOverturned"));
			}

			// turn about the bounds centre, so the car stays where the generator put its middle
			const FVector Pivot = NewRot.RotateVector(NewBounds.Origin);
			Vehicle->SetActorLocationAndRotation(FVector(OldCentre.X - Pivot.X, OldCentre.Y - Pivot.Y, NewZ), NewRot, false,
				nullptr, ETeleportType::TeleportPhysics);
		}

		// paint and glass, after any mesh swap (a new mesh brings its own materials back)
		const bool bBurned = State == TEXT("burned");
		const UStaticMesh* Mesh = Comp->GetStaticMesh();
		const TArray<FStaticMaterial>& Slots = Mesh->GetStaticMaterials();
		UMaterialInterface* GlassNew = nullptr;
		if (!bBurned)
		{
			GlassNew = LoadInstance(Pose == EPose::Rolled || State == TEXT("crashed") ? TEXT("MI_VehicleGlass_Broken") : TEXT("MI_VehicleGlass_Dirty"));
		}
		TMap<UMaterialInterface*, UMaterialInstanceDynamic*> Painted; // paint and trim share one instance: one MID for both
		const int32 Count = FMath::Min(Comp->GetNumMaterials(), Slots.Num());
		for (int32 Index = 0; Index < Count; ++Index)
		{
			const FString Slot = Slots[Index].MaterialSlotName.ToString().ToLower();
			if (Slot.StartsWith(TEXT("glass_far")))
			{
				continue;
			}
			if (Slot.StartsWith(TEXT("glass")))
			{
				if (GlassNew)
				{
					Comp->SetMaterial(Index, GlassNew);
				}
				continue;
			}
			UMaterialInterface* Current = Comp->GetMaterial(Index);
			if (bBurned || !Current || !(Slot.StartsWith(TEXT("paint")) || Slot.StartsWith(TEXT("trim"))))
			{
				continue;
			}
			UMaterialInstanceDynamic** Found = Painted.Find(Current);
			UMaterialInstanceDynamic* Mid = Found ? *Found : nullptr;
			if (!Mid)
			{
				Mid = UMaterialInstanceDynamic::Create(Current, Vehicle);
				if (!Mid)
				{
					continue;
				}
				if (IsCivilian(Family))
				{
					Mid->SetVectorParameterValue(TEXT("Colour"), PickPaint(ColourDie));
					Mid->SetScalarParameterValue(TEXT("Fade"), 0.30f + 0.20f * FadeDie);
				}
				else
				{
					Mid->SetScalarParameterValue(TEXT("Fade"), 0.30f + 0.15f * FadeDie);
				}
				// abandoned: dust on every flat, road mud low on the body, rust at the arches; matte, never a clean coat
				Mid->SetScalarParameterValue(TEXT("Dirt"), 0.45f + 0.30f * DirtDie);
				Mid->SetScalarParameterValue(TEXT("Mud"), 0.50f + 0.35f * MudDie);
				Mid->SetScalarParameterValue(TEXT("Rust"), 0.45f + 0.35f * RustDie);
				Painted.Add(Current, Mid);
			}
			Comp->SetMaterial(Index, Mid);
		}
	}

	AActor* AddPoliceLightbar(AStaticMeshActor* Vehicle)
	{
		UStaticMeshComponent* Comp = Vehicle ? Vehicle->GetStaticMeshComponent() : nullptr;
		UWorld* World = Vehicle ? Vehicle->GetWorld() : nullptr;
		if (!Comp || !Comp->GetStaticMesh() || !World)
		{
			return nullptr;
		}
		const FString MeshName = Comp->GetStaticMesh()->GetName();
		if (!MeshName.StartsWith(TEXT("police")) || MeshName.EndsWith(TEXT("burned")))
		{
			return nullptr;
		}
		UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"), nullptr, LOAD_Quiet | LOAD_NoWarn);
		UMaterialInterface* Plain = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"),
			nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (!Cube || !Plain)
		{
			return nullptr;
		}

		// The mesh's own frame, cm: the roof is the top of the bounds, the bar sits on its middle. The built-in textured bar
		// is 15 cm tall up there; this one wraps its top: a dark mount plate, then a red and a blue lens.
		const FBoxSphereBounds Bounds = Comp->GetStaticMesh()->GetBounds();
		const bool bLengthIsY = Bounds.BoxExtent.Y >= Bounds.BoxExtent.X;
		const double Top = Bounds.Origin.Z + Bounds.BoxExtent.Z;
		const FVector Middle(Bounds.Origin.X, Bounds.Origin.Y, Top);

		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* Bar = World->SpawnActor<AActor>(AActor::StaticClass(), Vehicle->GetActorTransform(), Params);
		if (!Bar)
		{
			return nullptr;
		}
		USceneComponent* Root = NewObject<USceneComponent>(Bar, TEXT("Root"));
		Root->SetMobility(EComponentMobility::Movable);
		Bar->SetRootComponent(Root);
		Root->RegisterComponent();
		Bar->Tags.Add(TEXT("MACityGameplay"));
		Bar->Tags.Add(TEXT("MAPoliceLightbar"));

		struct FPiece
		{
			const TCHAR* Name;
			double Across, Z;       // centre, cm from the roof middle
			double SizeAcross, SizeAlong, SizeZ;
			FLinearColor Colour;
		};
		// Sleek low-profile plates flush on the built-in bar's top (Top = its top face): a 2.5 cm dark mount sunk 1 cm into
		// the housing, and two 3.5 cm lens plates resting on it, narrower than the housing so nothing overhangs or doubles it.
		const FPiece Pieces[] = {
			{TEXT("Mount"), 0.0, 0.25, 120.0, 22.0, 2.5, FLinearColor(0.012f, 0.012f, 0.014f)},
			{TEXT("Red"), 28.0, 2.25, 52.0, 17.0, 3.5, FLinearColor(0.42f, 0.015f, 0.012f)},
			{TEXT("Blue"), -28.0, 2.25, 52.0, 17.0, 3.5, FLinearColor(0.015f, 0.05f, 0.45f)},
		};
		for (const FPiece& Piece : Pieces)
		{
			UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(Bar, FName(*FString::Printf(TEXT("Lightbar_%s"), Piece.Name)));
			Part->SetMobility(EComponentMobility::Movable);
			Part->SetStaticMesh(Cube);
			if (UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Plain, Bar))
			{
				Mid->SetVectorParameterValue(TEXT("Color"), Piece.Colour);
				Part->SetMaterial(0, Mid);
			}
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetCastShadow(false);
			Part->SetupAttachment(Root);
			Part->RegisterComponent();
			Bar->AddInstanceComponent(Part);
			// the bar is in the vehicle's frame: place each piece with the vehicle's transform, no scale on the vehicle
			const FVector Local = Middle + LocalOnVehicle(bLengthIsY, Piece.Across, 0.0, Piece.Z);
			const FVector Size = bLengthIsY ? FVector(Piece.SizeAcross, Piece.SizeAlong, Piece.SizeZ) : FVector(Piece.SizeAlong, Piece.SizeAcross, Piece.SizeZ);
			Part->SetWorldTransform(FTransform(FQuat::Identity, Local, Size / 100.0) * Vehicle->GetActorTransform());
		}
		Bar->AttachToActor(Vehicle, FAttachmentTransformRules::KeepWorldTransform);
		return Bar;
	}
}
