// S094 · Rain: one actor is the whole weather of a level. See INTEGRATE.md.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NightRain.generated.h"

class UDirectionalLightComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialParameterCollection;
class USceneCaptureComponent2D;
class UStaticMeshComponent;
class UTextureRenderTarget2D;

/** A lightning strike began. ThunderDelay is seconds until its thunder should be heard (distance / 343 m/s). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FNightLightning, FVector, Direction, float, DistanceMeters, float, ThunderDelay);

UCLASS()
class NIGHTRAIN_API ANightRain : public AActor
{
	GENERATED_BODY()

public:
	ANightRain();

	/** The level's rain actor, or null. */
	static ANightRain* Find(const UWorld* World);

	/** How hard it rains, 0 (dry) to 1 (downpour). */
	UFUNCTION(BlueprintCallable, Category = "Rain") void SetRain(float Amount);
	UFUNCTION(BlueprintPure, Category = "Rain") float GetRain() const { return Rain; }
	/** How wet the world in the open is, 0 to 1: rises while it rains, dries slowly after. */
	UFUNCTION(BlueprintPure, Category = "Rain") float GetWetness() const { return Wetness; }
	UFUNCTION(BlueprintCallable, Category = "Rain") void SetWetness(float Amount) { Wetness = FMath::Clamp(Amount, 0.f, 1.f); }
	/** True when something is drawn above this point: no rain reaches it. False outside the covered area. */
	UFUNCTION(BlueprintPure, Category = "Rain") bool IsUnderCover(FVector Point) const;
	/** The highest drawn surface above (or below) a point, in world Z; very low where there is none. */
	float CoverHeight(FVector2D At) const;
	/** Capture the cover map again: call after buildings are spawned, moved or destroyed. */
	UFUNCTION(BlueprintCallable, Category = "Rain") void RebuildCover();
	/** One lightning strike now. */
	UFUNCTION(BlueprintCallable, Category = "Rain") void Strike();
	/** One strike in a chosen compass direction (world yaw, degrees). */
	UFUNCTION(BlueprintCallable, Category = "Rain") void StrikeAt(float Yaw);
	/** The light of the strike in progress, 0 to 1. */
	UFUNCTION(BlueprintPure, Category = "Rain") float GetFlash() const { return Flash; }

	UPROPERTY(BlueprintAssignable, Category = "Rain") FNightLightning OnLightning;

	/** Strikes come by themselves while it rains harder than StormRain. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rain") bool bStorm = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rain") float StormRain = 0.55f;
	/** Seconds between strikes, shortest and longest. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rain") FVector2D StrikeEvery = FVector2D(7.0, 24.0);
	/** The flash's directional light at its brightest. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rain") float FlashIntensity = 9.f;
	/** Wind on the rain, cm/s. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rain") FVector2D Wind = FVector2D(110.0, 45.0);
	/** The area the cover map holds, world XY. Left empty, it is the level's static meshes (huge slabs aside). */
	UPROPERTY(EditAnywhere, Category = "Rain") FBox2D CoverArea = FBox2D(ForceInit);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** For checks and plots: the cover map's heights, row by row from CoverMin, and the drip points. */
	const TArray<float>& Heights() const { return HeightMap; }
	int32 HeightsSide() const { return Side; }
	FBox2D CoveredArea() const { return Area; }
	const TArray<FVector4>& DripPoints() const { return Drips; }   // x, y, top z, bottom z

private:
	void FindArea();
	void FillRain(UInstancedStaticMeshComponent* Component, int32 Count, float Box, float Height);
	void PlaceDrips();
	void TickLightning(float DeltaSeconds);
	void BuildBolt();
	void Publish();

	UPROPERTY() TObjectPtr<USceneCaptureComponent2D> Capture;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Near;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Far;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Splashes;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> DripDrops;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Bolt;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Sky;
	UPROPERTY() TObjectPtr<UDirectionalLightComponent> FlashLight;
	UPROPERTY() TObjectPtr<UTextureRenderTarget2D> CoverTarget;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Collection;

	float Rain = 0.8f;
	float Wetness = 0.f;
	float Flash = 0.f;
	float StrikeAge = -1.f;
	float NextStrike = 4.f;
	float StrikeDistance = 600.f;
	FVector StrikeDirection = FVector(1, 0, 0);
	TArray<FVector3f> Flickers;   // start, length, strength
	FRandomStream Random;

	FBox2D Area = FBox2D(ForceInit);
	int32 Side = 0;
	float CaptureZ = 12000.f;
	TArray<float> HeightMap;
	TArray<FVector4> Drips;
	int32 Frames = 0;
	bool bCovered = false;
};
