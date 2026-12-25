// P369: what of the farm plots stands still: the soil of every field, the far canopies of the crops, the orchards'
// rows of fruit trees and the bales. The plants round the camera are MACityCrops.cpp.
#include "City/Runtime/MACityCrops.h"

#include "City/Runtime/MACityCropTable.h"
#include "City/Runtime/MACityRuntimeParts.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

using namespace MACrops;

namespace
{
	/** The soil lies this far over the field's level (cm), above the unseen slab that carries the weight. */
	const double SoilLiftCm = 0.6;
	/** Orchard: metres between rows and between trees, and half the bare strip under a row. */
	const double OrchardRow = 6.0;
	const double OrchardTree = 4.5;
	const double OrchardBare = 0.9;
	const double CanopyStep = 3.0;
	/** The soil is the plot cut into squares of this side (m): distance to a straight edge is exact across one. */
	const double SoilCell = 4.0;

	struct FSheet
	{
		TArray<FVector> Points;
		TArray<int32> Triangles;
		TArray<FVector> Normals;
		TArray<FVector2D> Uv0, Uv1;
		TArray<FColor> Colors;

		/** Corners in order round the quad. */
		void Quad(const FVector (&P)[4], const FVector2D (&A)[4], const FVector2D (&B)[4], const FColor (&C)[4], const FVector& Normal)
		{
			const int32 First = Points.Num();
			for (int32 I = 0; I < 4; ++I)
			{
				Points.Add(P[I]);
				Uv0.Add(A[I]);
				Uv1.Add(B[I]);
				Colors.Add(C[I]);
				Normals.Add(Normal);
			}
			Triangles.Append({ First, First + 2, First + 1, First, First + 3, First + 2 });
		}

		/** A convex piece of flat ground, corners in order round it. */
		void Fan(const TArray<FVector>& P, const TArray<FColor>& C)
		{
			const int32 First = Points.Num();
			for (int32 I = 0; I < P.Num(); ++I)
			{
				Points.Add(P[I]);
				Uv0.Add(FVector2D::ZeroVector);
				Uv1.Add(FVector2D::ZeroVector);
				Colors.Add(C[I]);
				Normals.Add(FVector::UpVector);
			}
			for (int32 I = 1; I + 1 < P.Num(); ++I)
			{
				Triangles.Append({ First, First + I + 1, First + I });
			}
		}

		bool Into(UProceduralMeshComponent* Mesh, int32 Section, const FString& Folder, const FString& Material) const
		{
			if (Points.Num() == 0)
			{
				return false;
			}
			Mesh->CreateMeshSection(Section, Points, Triangles, Normals, Uv0, Uv1, TArray<FVector2D>(), TArray<FVector2D>(),
				Colors, TArray<FProcMeshTangent>(), false);
			UMaterialInterface* Look = LoadObject<UMaterialInterface>(nullptr,
				*FString::Printf(TEXT("%s/%s.%s"), *Folder, *Material, *Material), nullptr, LOAD_Quiet | LOAD_NoWarn);
			if (!Look)
			{
				UE_LOG(LogTemp, Error, TEXT("CITYCROPS no material %s: run tools\\city.ps1 -Only kit"), *Material);
			}
			Mesh->SetMaterial(Section, Look);
			return true;
		}
	};

	UProceduralMeshComponent* NewSheet(AActor* Actor, bool bShadow)
	{
		UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(Actor);
		Mesh->SetMobility(EComponentMobility::Movable);
		Mesh->SetupAttachment(Actor->GetRootComponent());
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCanEverAffectNavigation(false);
		Mesh->SetCastShadow(bShadow);
		Mesh->bAffectDistanceFieldLighting = false;
		Mesh->RegisterComponent();
		Actor->AddInstanceComponent(Mesh);
		return Mesh;
	}

	void Extent(const FMACityField& Field, double& UMin, double& UMax, double& VMin, double& VMax)
	{
		UMin = VMin = TNumericLimits<double>::Max();
		UMax = VMax = -UMin;
		for (const FVector2D& P : Field.Polygon)
		{
			const double U = FVector2D::DotProduct(P, Field.Along), V = FVector2D::DotProduct(P, Field.Perp);
			UMin = FMath::Min(UMin, U), UMax = FMath::Max(UMax, U), VMin = FMath::Min(VMin, V), VMax = FMath::Max(VMax, V);
		}
	}

	/** The part of a polygon where Sign * (P[Axis] - At) >= 0. */
	void Clip(TArray<FVector2D>& Poly, int32 Axis, double Sign, double At)
	{
		TArray<FVector2D> Out;
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			const double A = Sign * (Poly[J][Axis] - At), B = Sign * (Poly[I][Axis] - At);
			if ((A >= 0.0) != (B >= 0.0))
			{
				Out.Add(FMath::Lerp(Poly[J], Poly[I], A / (A - B)));
			}
			if (B >= 0.0)
			{
				Out.Add(Poly[I]);
			}
		}
		Poly = MoveTemp(Out);
	}

	/** Where the line v = V (along the rows) is inside the polygon: pairs of u. */
	void Crossings(const FMACityField& Field, double V, TArray<double>& Cross)
	{
		Cross.Reset();
		for (int32 I = 0, J = Field.Polygon.Num() - 1; I < Field.Polygon.Num(); J = I++)
		{
			const double Vj = FVector2D::DotProduct(Field.Polygon[J], Field.Perp), Vi = FVector2D::DotProduct(Field.Polygon[I], Field.Perp);
			if ((Vj <= V && Vi > V) || (Vi <= V && Vj > V))
			{
				const double Uj = FVector2D::DotProduct(Field.Polygon[J], Field.Along), Ui = FVector2D::DotProduct(Field.Polygon[I], Field.Along);
				Cross.Add(Uj + (Ui - Uj) * ((V - Vj) / (Vi - Vj)));
			}
		}
		Cross.Sort();
	}
}

void AMACityCrops::BuildGround()
{
	for (const FMACityField& Field : Fields)
	{
		if (Field.Crop == EMACrop::Pasture)
		{
			continue;
		}
		// in the rows' own frame (u along, v across)
		TArray<FVector2D> Plot;
		for (const FVector2D& P : Field.Polygon)
		{
			Plot.Emplace(FVector2D::DotProduct(P, Field.Along), FVector2D::DotProduct(P, Field.Perp));
		}
		const FBox2D Extent2(Plot);
		// an orchard is bare only in a strip under each row of trees; the rest is cut into squares
		const bool bOrchard = Field.Crop == EMACrop::Orchard;
		const double Pitch = bOrchard ? OrchardRow : SoilCell;
		const double Wide = bOrchard ? OrchardBare * 2.0 : SoilCell;
		const double Lead = bOrchard ? -OrchardBare : 0.0;
		FSheet Sheet;
		TArray<FVector> Points;
		TArray<FColor> Colors;
		for (double V = FMath::FloorToDouble(Extent2.Min.Y / Pitch) * Pitch + Lead; V < Extent2.Max.Y; V += Pitch)
		{
			TArray<FVector2D> Band = Plot;
			Clip(Band, 1, 1.0, V);
			Clip(Band, 1, -1.0, V + Wide);
			if (Band.Num() < 3)
			{
				continue;
			}
			const FBox2D Span(Band);
			for (double U = FMath::FloorToDouble(Span.Min.X / SoilCell) * SoilCell; U < Span.Max.X; U += SoilCell)
			{
				TArray<FVector2D> Piece = Band;
				Clip(Piece, 0, 1.0, U);
				Clip(Piece, 0, -1.0, U + SoilCell);
				if (Piece.Num() < 3)
				{
					continue;
				}
				Points.Reset();
				Colors.Reset();
				for (const FVector2D& Q : Piece)
				{
					const FVector2D At = Field.Along * Q.X + Field.Perp * Q.Y;
					double Margin = 1.0;
					const double Edge = FMath::Max(0.0, Field.EdgeDistance(At, &Margin));
					Points.Emplace(At.X * 100.0, At.Y * 100.0, Field.YM * 100.0 + SoilLiftCm);
					// R: metres to the edge / 10, G: the headland's width there / 5
					Colors.Emplace(static_cast<uint8>(FMath::Min(Edge / 10.0, 1.0) * 255.0),
						static_cast<uint8>(FMath::Min(Margin / 5.0, 1.0) * 255.0), 0, 255);
				}
				Sheet.Fan(Points, Colors);
			}
		}
		if (Sheet.Points.Num() > 0)
		{
			UProceduralMeshComponent* Mesh = NewSheet(this, false);
			Sheet.Into(Mesh, 0, KitFolder, FString::Printf(TEXT("MI_Soil_%s"), CropName(Field.Crop)));
			// the rows' direction: worked out from the world position in the material, where a long way from the
			// middle of the city still has its centimetres (a proc mesh's UVs are half floats)
			if (UMaterialInstanceDynamic* Look = Mesh->CreateDynamicMaterialInstance(0))
			{
				Look->SetVectorParameterValue(TEXT("Frame"), FLinearColor(Field.Perp.X, Field.Perp.Y, 0.f, 0.f));
			}
		}
	}
}

void AMACityCrops::BuildCanopies()
{
	for (const FMACityField& Field : Fields)
	{
		// a ploughed plot and stubble are flat enough to be their soil alone from far off
		if (Field.Crop >= EMACrop::Stubble)
		{
			continue;
		}
		const FSpec& Spec = Specs[static_cast<int32>(Field.Crop)];
		const double Length = Spec.bPatch ? Spec.Row * 2.0 : 4.0;
		const double Deep = Spec.bPatch ? Spec.Row : Spec.Row * 2.0;
		double UMin, UMax, VMin, VMax;
		Extent(Field, UMin, UMax, VMin, VMax);
		const int32 I0 = FMath::FloorToInt32(UMin / CanopyStep), I1 = FMath::CeilToInt32(UMax / CanopyStep);
		const int32 K0 = FMath::FloorToInt32(VMin / CanopyStep), K1 = FMath::CeilToInt32(VMax / CanopyStep);
		auto Stands = [&Field](int32 I, int32 K)
		{
			return Field.Planted(Field.Along * ((I + 0.5) * CanopyStep) + Field.Perp * ((K + 0.5) * CanopyStep));
		};
		// a corner of the grid at the crop's height, a little uneven
		auto Corner = [&Field, &Spec](int32 I, int32 K)
		{
			const FVector2D At = Field.Along * (I * CanopyStep) + Field.Perp * (K * CanopyStep);
			const double High = Spec.Picture * (0.76 + 0.16 * FMath::PerlinNoise2D(At / 3.3));
			return FVector(At.X * 100.0, At.Y * 100.0, (Field.YM + High) * 100.0);
		};
		const double Ground = Field.YM * 100.0;
		const double AlongOff = FMath::FloorToDouble(UMin / Length);
		const double AcrossOff = FMath::FloorToDouble(VMin / Length);
		const double DeepOff = FMath::FloorToDouble(VMin / Deep);
		const FColor White(255, 255, 255, 255);
		FSheet Top, Side;
		for (int32 I = I0; I < I1; ++I)
		{
			for (int32 K = K0; K < K1; ++K)
			{
				if (!Stands(I, K))
				{
					continue;
				}
				const int32 Is[4] = { I, I + 1, I + 1, I }, Ks[4] = { K, K, K + 1, K + 1 };
				FVector P[4];
				FVector2D A[4], B[4];
				const FColor C[4] = { White, White, White, White };
				for (int32 J = 0; J < 4; ++J)
				{
					P[J] = Corner(Is[J], Ks[J]);
					A[J] = FVector2D(Is[J] * CanopyStep / Length - AlongOff, Ks[J] * CanopyStep / Deep - DeepOff + 0.25);
					B[J] = FVector2D(0.8, 0.95);
				}
				Top.Quad(P, A, B, C, FVector::UpVector);

				const FIntPoint Beside[4] = { FIntPoint(0, -1), FIntPoint(1, 0), FIntPoint(0, 1), FIntPoint(-1, 0) };
				for (int32 Edge = 0; Edge < 4; ++Edge)
				{
					if (Stands(I + Beside[Edge].X, K + Beside[Edge].Y))
					{
						continue;
					}
					const int32 N = (Edge + 1) % 4;
					const FVector High0 = P[Edge], High1 = P[N];
					const FVector Wall[4] = { FVector(High0.X, High0.Y, Ground), FVector(High1.X, High1.Y, Ground), High1, High0 };
					const double Off = Edge % 2 == 0 ? AlongOff : AcrossOff;
					const double From = (Edge % 2 == 0 ? Is[Edge] : Ks[Edge]) * CanopyStep / Length - Off;
					const double To = (Edge % 2 == 0 ? Is[N] : Ks[N]) * CanopyStep / Length - Off;
					const double Picture = Spec.Picture * 100.0;
					const FVector2D Face[4] = { FVector2D(From, 1.0), FVector2D(To, 1.0),
						FVector2D(To, 1.0 - (High1.Z - Ground) / Picture), FVector2D(From, 1.0 - (High0.Z - Ground) / Picture) };
					const FVector2D Lit[4] = { FVector2D(0.0, 0.5), FVector2D(0.0, 0.5), FVector2D(0.8, 1.0), FVector2D(0.8, 1.0) };
					const FVector2D Out = Field.Along * Beside[Edge].X + Field.Perp * Beside[Edge].Y;
					Side.Quad(Wall, Face, Lit, C, FVector(Out.X, Out.Y, 0.0));
				}
			}
		}
		if (Top.Points.Num() > 0)
		{
			UProceduralMeshComponent* Mesh = NewSheet(this, false);
			Top.Into(Mesh, 0, KitFolder, FString::Printf(TEXT("MI_Canopy_%s_top"), Spec.Name));
			Side.Into(Mesh, 1, KitFolder, FString::Printf(TEXT("MI_Canopy_%s_side"), Spec.Name));
			Canopies.Add(Mesh);
		}
	}
}

UHierarchicalInstancedStaticMeshComponent* AMACityCrops::Standing(const TCHAR* Name, UStaticMesh* Mesh, bool bCollides, bool bShadow)
{
	// unseen: the simple shape that stops bodies and bullets; seen: the model, which has no collision of its own
	return MACityParts::MakeHism(this, Name, Mesh, bCollides ? TEXT("BlockAll") : TEXT("NoCollision"), !bCollides, bShadow);
}

void AMACityCrops::BuildStanding()
{
	TArray<FTransform> Trees[2], Trunks, Round, Square, RoundBody, SquareBody;
	for (const FMACityField& Field : Fields)
	{
		double UMin, UMax, VMin, VMax;
		Extent(Field, UMin, UMax, VMin, VMax);
		FRandomStream Dice(Field.Seed ^ 0x51D);
		const double Ground = Field.YM * 100.0;
		if (Field.Crop == EMACrop::Orchard)
		{
			for (double V = FMath::CeilToDouble(VMin / OrchardRow) * OrchardRow; V < VMax; V += OrchardRow)
			{
				for (double U = FMath::CeilToDouble(UMin / OrchardTree) * OrchardTree; U < UMax; U += OrchardTree)
				{
					const FVector2D At = Field.Along * U + Field.Perp * V;
					// P373: a fruit tree's crown reaches some 5 m: none that close to the farmstead in the orchard
					if (Field.EdgeDistance(At) < 3.0 || Dice.FRand() < 0.05f || Field.ByHouse(At, 5.0))
					{
						continue;
					}
					const FVector Foot(At.X * 100.0, At.Y * 100.0, Ground);
					const float Size = Dice.FRandRange(0.85f, 1.12f);
					Trees[Dice.RandRange(0, 1)].Emplace(FRotator(0.0, Dice.FRandRange(0.f, 360.f), 0.0), Foot, FVector(Size));
					Trunks.Emplace(FRotator::ZeroRotator, Foot + FVector(0.0, 0.0, 80.0), FVector(0.3 * Size, 0.3 * Size, 1.6));
				}
			}
		}
		else if (Field.Crop == EMACrop::Pasture || Field.Crop == EMACrop::Stubble)
		{
			const bool bRound = Field.Crop == EMACrop::Pasture || Dice.FRand() < 0.5f;
			const int32 Count = FMath::Clamp(static_cast<int32>((UMax - UMin) * (VMax - VMin) / (bRound ? 700.0 : 350.0)), 1, 14);
			for (int32 I = 0, Tries = 0; I < Count && Tries < Count * 8; ++Tries)
			{
				const FVector2D At(Dice.FRandRange(Field.Box.Min.X, Field.Box.Max.X), Dice.FRandRange(Field.Box.Min.Y, Field.Box.Max.Y));
				if (Field.EdgeDistance(At) < 3.0 || Field.ByHouse(At, 2.0))
				{
					continue;
				}
				++I;
				const FVector Foot(At.X * 100.0, At.Y * 100.0, Ground);
				const FRotator Turn(0.0, Field.YawDeg + Dice.FRandRange(-25.f, 25.f), 0.0);
				if (bRound)
				{
					Round.Emplace(Turn, Foot, FVector(1.0));
					RoundBody.Emplace(Turn, Foot + FVector(0.0, 0.0, 68.0), FVector(1.25, 1.2, 1.35));
				}
				else
				{
					Square.Emplace(Turn, Foot, FVector(1.0));
					SquareBody.Emplace(Turn, Foot + FVector(0.0, 0.0, 21.0), FVector(1.1, 0.54, 0.42));
				}
			}
		}
	}
	UStaticMesh* Cube = MACityParts::LoadBasicShape(TEXT("Cube"));
	UStaticMesh* Cylinder = MACityParts::LoadBasicShape(TEXT("Cylinder"));
	auto Stand = [this](const TCHAR* Name, UStaticMesh* Mesh, const TArray<FTransform>& At, bool bCollides)
	{
		if (At.Num() == 0 || !Mesh)
		{
			return;
		}
		if (UHierarchicalInstancedStaticMeshComponent* Comp = Standing(Name, Mesh, bCollides, !bCollides))
		{
			Comp->AddInstances(At, false, false, true);
		}
	};
	Stand(TEXT("FruitTreesRed"), Meshes[TreeMesh], Trees[0], false);
	Stand(TEXT("FruitTreesGreen"), Meshes[TreeMesh + 1], Trees[1], false);
	Stand(TEXT("Trunks"), Cylinder, Trunks, true);
	Stand(TEXT("BalesRound"), Meshes[BaleMesh], Round, false);
	Stand(TEXT("BalesSquare"), Meshes[BaleMesh + 1], Square, false);
	Stand(TEXT("BaleBodies"), Cube, RoundBody, true);
	Stand(TEXT("BaleBodiesSquare"), Cube, SquareBody, true);
	UE_LOG(LogTemp, Display, TEXT("CITYCROPS fields=%d fruit trees=%d bales=%d"), Fields.Num(), Trunks.Num(), Round.Num() + Square.Num());
}
