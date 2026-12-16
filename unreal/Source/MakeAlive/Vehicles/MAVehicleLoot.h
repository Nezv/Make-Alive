#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Items/Loot.h"
#include "MAVehicleLoot.generated.h"

class UBoxComponent;

/** P241: which loot table a placed vehicle's model rolls from (SPECS 6.33: vehicle_civilian / vehicle_work /
 *  vehicle_emergency / vehicle_military, seeded as DA_Loot_Vehicle* assets; see the P241 report). */
UENUM(BlueprintType)
enum class EMAVehicleLootKind : uint8
{
	Civilian,
	Work,
	Emergency,
	Military,
};

/** P241: one searchable place in a vehicle. Every vehicle gets a Glovebox; a car keeps its Trunk (boot), a van or
 *  truck keeps its Cargo instead (a pickup's bed, a bus's rear side door) -- never both at the same rear face. */
UENUM(BlueprintType)
enum class EMAVehicleLootSpot : uint8
{
	Glovebox,
	Trunk,
	Cargo,
};

/**
 * P241: one loot spot of a placed vehicle (glovebox, trunk/boot or cargo area), searched through the ordinary
 * ALootContainer flow (ASurvivorCharacter rolls its table once, on the first search, and adds it to the
 * survivor's inventory). A spot has no mesh of its own to show open: its reach box is the SpotBox below, set at
 * the vehicle's surface, so the searcher stands beside the car and reaches in. Searching it makes noise on the
 * acoustic bus (UMAAcousticSubsystem), like a door barge for the trunk/cargo and quieter for the glovebox.
 * Spots are attached to their vehicle by UMAVehicleLootSubsystem at BeginPlay.
 */
UCLASS()
class MAKEALIVE_API AMAVehicleLootContainer : public ALootContainer
{
	GENERATED_BODY()

public:
	AMAVehicleLootContainer();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual FBox GetReachBox() const override;

	/** Sets the spot up: its loot table by vehicle kind, no mesh to swap, reachable through the hull, and the
	 *  size of its reach box (half extents, cm, in this actor's frame -- the vehicle's own frame). */
	void Configure(EMAVehicleLootSpot InSpot, EMAVehicleLootKind InKind, const FVector& BoxHalfExtentsCm);

	/** The search noise a spot of this kind makes by default, metres: the glovebox 8 m (a door creak), the
	 *  trunk and cargo 35 m (the bus's DoorBarge calibration). */
	static float DefaultNoiseRangeMeters(EMAVehicleLootSpot Spot);
	static const TCHAR* SpotName(EMAVehicleLootSpot Spot);

	UPROPERTY(EditAnywhere, ReplicatedUsing = OnRep_VehicleLoot, Category = "Vehicle Loot")
	EMAVehicleLootSpot Spot = EMAVehicleLootSpot::Glovebox;
	UPROPERTY(EditAnywhere, ReplicatedUsing = OnRep_VehicleLoot, Category = "Vehicle Loot")
	EMAVehicleLootKind VehicleKind = EMAVehicleLootKind::Civilian;
	/** How far the search is heard, metres; 0 uses the spot's default above. */
	UPROPERTY(EditAnywhere, ReplicatedUsing = OnRep_VehicleLoot, Category = "Vehicle Loot", meta = (ClampMin = "0"))
	float SearchNoiseRangeMeters = 0.f;

	EMAVehicleLootSpot GetSpot() const { return Spot; }
	EMAVehicleLootKind GetVehicleKind() const { return VehicleKind; }

private:
	UFUNCTION()
	void OnRep_VehicleLoot();
	void OnSearched(ALootContainer* Container, AActor* Interactor);
	void EmitSearchNoise(AActor* Interactor) const;

	/** The spot's reach box: query-only, never drawn and never blocking, so it is felt only by Reached. */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UBoxComponent> SpotBox;

	UPROPERTY(ReplicatedUsing = OnRep_VehicleLoot)
	FVector SpotBoxHalfExtents = FVector(35.f, 35.f, 25.f);
};

/**
 * P241: gives every placed vehicle its loot spots. On the world BeginPlay (server and standalone only; a remote
 * client receives the replicated spots) it finds the world's vehicle actors -- a StaticMeshActor whose mesh
 * name is a known vehicle model (/Game/Vehicles P202 meshes and the P031 cover wrecks), or any actor tagged
 * MAVehicle -- and attaches one AMAVehicleLootContainer per spot to each, in a fixed order sorted by mesh and
 * place, so the loot a search rolls is the same every run. A vehicle tagged MAVehicleLootAttached is left
 * alone, so attaching twice (BeginPlay and MA.VehicleLoot) never doubles the spots. Nothing is saved into
 * the map: the spots are runtime actors, found again on every load. No driving here (a separate item).
 */
UCLASS()
class MAKEALIVE_API UMAVehicleLootSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;

	/** Attaches spots to every vehicle in World that has none yet. Returns how many vehicles got spots. */
	static int32 AttachLootToAllVehicles(UWorld* World);
	/** Attaches this vehicle's spots (below its own tag guard). True if it got spots now. */
	static bool AttachLootToVehicle(AActor* Vehicle);

	/** The vehicle kind a /Game/Vehicles or cover mesh name belongs to (Civilian for an unknown name). */
	static EMAVehicleLootKind KindForMeshName(const FString& MeshName);
	/** The loot table id a vehicle kind rolls from (vehicle_civilian, vehicle_work, vehicle_emergency,
	 *  vehicle_military); ResolveLootTable falls back to Default while those assets are unseeded. */
	static FName TableIdForKind(EMAVehicleLootKind Kind);
};
