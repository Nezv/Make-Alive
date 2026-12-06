#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NightGunFx.generated.h"

class UBoxComponent;
class UDecalComponent;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;

/** Everything a shot leaves in the world: tracers, sparks, dust, smoke, bullet holes, cases and dropped
 *  magazines. Cases and magazines are Unreal rigid bodies. One per world. */
UCLASS()
class ANightGunFx : public AActor
{
	GENERATED_BODY()

public:
	ANightGunFx();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	void Tracer(const FVector& From, const FVector& To);
	void Impact(const FHitResult& Hit, const FVector& Direction, float Push);
	void Smoke(const FVector& At, const FVector& Drift, int32 Puffs, float Size);
	/** Kind: 0 pistol, 1 rifle, 2 shell, 3 sniper. */
	void Casing(const FName& GunId, int32 Kind, const FTransform& At, const FVector& Velocity, FRandomStream& Random);
	void DropMagazine(const FName& GunId, UStaticMesh* Mesh, const FTransform& At, const FVector& Velocity);

	static constexpr int32 MaxCasings = 120, MaxHoles = 200, MaxMags = 12;
	UPROPERTY() TArray<TObjectPtr<AActor>> Casings;
	UPROPERTY() TArray<TObjectPtr<AActor>> Magazines;
	UPROPERTY() TArray<TObjectPtr<UDecalComponent>> Holes;
	int32 CasingsThrown = 0, ImpactsMade = 0, MagsDropped = 0;

private:
	struct FParticle
	{
		int32 Slot = 0;
		FVector At, Velocity;
		float Age = 0, Life = 1, Size0 = 1, Size1 = 1, Gravity = 0, Opacity = 1, Drag = 0;
		FLinearColor Colour;
		bool bSpark = false;
	};
	void Add(const FParticle& Particle);
	UStaticMeshComponent* NewPart(UStaticMesh* Mesh, UMaterialInterface* Material);
	AActor* NewBody(const FTransform& At, const FVector& Extent, float MassKg, const FName& Tag);
	UFUNCTION() void BodyHit(UPrimitiveComponent* Mine, AActor* Other, UPrimitiveComponent* OtherPart, FVector Impulse, const FHitResult& Hit);

	TArray<FParticle> Particles;
	TArray<int32> FreeSoft, FreeGlow;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> SoftParts;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> GlowParts;
	UPROPERTY() TObjectPtr<UStaticMesh> Plane;
	UPROPERTY() TObjectPtr<UStaticMesh> Cube;
	UPROPERTY() TObjectPtr<UStaticMesh> Cylinder;
	UPROPERTY() TObjectPtr<UMaterialInterface> SoftMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> GlowMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> HoleMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> Brass;
	UPROPERTY() TObjectPtr<UMaterialInterface> RedShell;
};
