// Where the city's water is: a fine grid of corners over the ground, each holding how far into the water it is (metres,
// positive wet). The sea and the lakes come from their 50 m cells, rounded off between cell centres; the rivers from
// their curves. The runtime cuts the ground along the zero line, so banks run in any direction.
#pragma once

#include "CoreMinimal.h"
#include "City/Generate/MACityLayout.h"

class MAKEALIVE_API FMACityWater
{
public:
	void Init(const FMACityLayout& Layout, double InStepM = 10.0);

	bool HasWater() const { return bWater; }
	/** Cells of the grid; the corners are one more each way. */
	int32 NumX() const { return CountX; }
	int32 NumZ() const { return CountZ; }
	double Step() const { return StepM; }
	FVector2D Corner(int32 I, int32 K) const;
	float At(int32 I, int32 K) const { return Value[K * (CountX + 1) + I]; }
	float Sample(const FVector2D& P) const;
	bool IsWet(const FVector2D& P) const { return bWater && Sample(P) > 0.f; }
	/** The same as At, from the sea and the lakes alone (no rivers): what the terrain levels to the sea's surface. */
	float SeaAt(int32 I, int32 K) const { return SeaValue.Num() > 0 ? SeaValue[K * (CountX + 1) + I] : -1000.f; }
	bool HasSea() const { return bSea; }

private:
	FVector2D Min = FVector2D::ZeroVector;
	FVector2D Max = FVector2D::ZeroVector;
	double StepM = 10.0;
	int32 CountX = 0;
	int32 CountZ = 0;
	bool bWater = false;
	bool bSea = false;
	TArray<float> Value;
	TArray<float> SeaValue;
};
