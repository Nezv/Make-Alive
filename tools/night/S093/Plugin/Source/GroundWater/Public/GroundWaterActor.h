#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "WaterField.h"
#include "GroundWaterActor.generated.h"

class UMaterialInterface;
class UMaterialParameterCollection;
class UStaticMeshComponent;
class UTextureRenderTarget2D;

/**
 * The water on the street's ground. Put one in a map (or spawn it): at BeginPlay it surveys the ground under its
 * area with traces, finds kerbs, drains, hollows and cover, dresses the ground in the wet materials and from then
 * on fills and dries the water, writing it into the two render targets the material function MF_GroundWater reads.
 */
UCLASS()
class GROUNDWATER_API AGroundWater : public AActor
{
	GENERATED_BODY()

public:
	AGroundWater();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

	/** The one in this world, or null. */
	UFUNCTION(BlueprintCallable, Category = "Ground Water", meta = (WorldContext = "Context"))
	static AGroundWater* Find(const UObject* Context);

	/** How hard it rains, 0..1. The rain effect drives this. */
	UFUNCTION(BlueprintCallable, Category = "Ground Water")
	void SetRain(float Amount) { Rain = FMath::Clamp(Amount, 0.f, 1.f); }

	/** How fast things dry: 0.25 a damp night, 1 an ordinary day, 2 strong sun. */
	UFUNCTION(BlueprintCallable, Category = "Ground Water")
	void SetDrying(float Amount) { Drying = FMath::Max(0.f, Amount); }

	/** Runs the water forward at once (a map that starts after a storm). */
	UFUNCTION(BlueprintCallable, Category = "Ground Water")
	void Advance(float Seconds);

	UFUNCTION(BlueprintCallable, Category = "Ground Water")
	void MakeDry();

	/** Rings on the water at a spot: a footstep, a bullet, a casing. */
	UFUNCTION(BlueprintCallable, Category = "Ground Water")
	void AddSplash(FVector At, float Strength = 1.f);

	/** Standing water at a spot, cm. */
	UFUNCTION(BlueprintCallable, Category = "Ground Water")
	float GetWaterDepth(FVector At) const;

	/** How wet the ground is at a spot, 0..1. */
	UFUNCTION(BlueprintCallable, Category = "Ground Water")
	float GetWetness(FVector At) const;

	UFUNCTION(BlueprintCallable, Category = "Ground Water")
	bool IsCovered(FVector At) const;

	/** Surveys the ground and builds the hollows. BeginPlay does it; call again if the world changed. */
	UFUNCTION(BlueprintCallable, Category = "Ground Water")
	void Rebuild();

	/** The original materials back (false) or the wet ones (true): to compare, or to measure the cost. */
	UFUNCTION(BlueprintCallable, Category = "Ground Water")
	void SetDressed(bool bOn);

	/** The covered area, world cm. The default is the game's street. */
	UPROPERTY(EditAnywhere, Category = "Ground Water")
	FBox2D Area = FBox2D(FVector2D(-1200, -8800), FVector2D(1200, 800));

	UPROPERTY(EditAnywhere, Category = "Ground Water")
	float BaseZ = 0.f;

	UPROPERTY(EditAnywhere, Category = "Ground Water")
	float CellSize = 10.f;

	UPROPERTY(EditAnywhere, Category = "Ground Water")
	int32 Seed = 2611;

	UPROPERTY(EditAnywhere, Category = "Ground Water", meta = (ClampMin = 0, ClampMax = 1))
	float Rain = 0.f;

	UPROPERTY(EditAnywhere, Category = "Ground Water")
	float Drying = 1.f;

	/** Game seconds of weather per real second. */
	UPROPERTY(EditAnywhere, Category = "Ground Water")
	float TimeScale = 1.f;

	/** Materials named like a key are swapped for the value on every static mesh. */
	UPROPERTY(EditAnywhere, Category = "Ground Water")
	TMap<FName, TSoftObjectPtr<UMaterialInterface>> Dress;

	const FWaterField& GetField() const { return Field; }

	/** How many surfaces wear the wet materials. */
	int32 DressedCount() const { return Swaps.Num(); }

	/** Milliseconds the last water step and texture write took. */
	float LastUpdateMs = 0.f;

private:
	void Publish();
	void PublishStatic();
	void PushParameters();

	UPROPERTY(Transient) TObjectPtr<UTextureRenderTarget2D> WaterTexture;
	UPROPERTY(Transient) TObjectPtr<UTextureRenderTarget2D> GroundTexture;
	UPROPERTY(Transient) TObjectPtr<UMaterialParameterCollection> Collection;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInterface>> Held; // keeps both materials of every swap alive

	struct FSwap
	{
		TWeakObjectPtr<UStaticMeshComponent> Mesh;
		int32 Slot;
		TWeakObjectPtr<UMaterialInterface> Original;
		TWeakObjectPtr<UMaterialInterface> Wet;
	};
	TArray<FSwap> Swaps;

	FWaterField Field;
	FVector4f Splashes[8];
	int32 NextSplash = 0;
	float Clock = 0.f;      // real seconds, for the ripples
	float Pending = 0.f;
	float StepAge = 0.f;
	float WalkAge = 0.f;
};
