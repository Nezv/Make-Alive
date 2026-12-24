// P273 (SPECS 6.33 "Loot and drive."): the drivable cars, wave 1 (the method that works; looks come later).
//
// AMADrivableVehicle is a Chaos wheeled vehicle (ChaosVehicles plugin) built from /Game/Authored/Vehicles/<model>/:
// SK_<model> (the body, bones root + wheel_fl/fr/rl/rr [+ wheel_ml/mr]; its physics asset one convex chassis body on
// root, from the P202 UCX hulls) and SM_<model>_wheel_<pos> (each wheel, pivot on its axle), made by
// tools/P202_Vehicles_WaveOne/vehicles/drivable.py and tools/P202_Vehicles_WaveOne/vehicles_unreal/import_drivable.py. The wheels are plain static mesh components the
// actor turns itself each tick from the Chaos wheel state (spin, steer, suspension): no animation blueprint.
//
// Driving keeps the survivor possessed (the TAB switcher, the HUD and the death handoff all stay as they are): E at the
// driver's door (AMASurvivorPlayerController) seats the survivor, hidden and attached, collision and movement off; the
// car reads W/S/A/D/Space/F from that survivor's local player controller and the view goes to the car's chase camera.
// E again puts the survivor beside the driver's door (the other side, then the roof, when blocked). TAB while driving
// leaves the survivor at the wheel: with no player on it the car parks (handbrake), its AI brain suspended until the
// player comes back to it.
//
// Noise on the acoustic bus (UMAAcousticSubsystem, Custom kind): the running engine every 0.5 s, 40 m at idle up to 75 m
// flat out; tyres skidding 30 m; a crash 55 m. A zombie in the car's path is pushed (slow) or knocked down (from
// 12 km/h; hurt from 35 km/h) and its capsule lets the car through for a moment. Fuel: litres that drain with the
// engine's work; empty, the engine stops (no refuelling yet).
//
// Placement: UMADrivableVehicleSubsystem, on the server, with MA.Vehicles.Drivable 1 (default). A /Game/Vehicles/
// <model>_intact static car whose model has a drivable version can become one: the static actor stays, hidden and
// attached, so P267's loot spots on it ride along, and the drivable car wears its paint (P352). Cars a map already holds
// are swapped at world BeginPlay; on the old street a few parked ones are added at the Central Spine's kerbs near the
// spawn. The seeded city offers each car it places (Offer): only the nearest ones are drivable at a time, parked asleep
// (UMAVehicleSettings); a car nobody drove or moved goes back to static when the players leave. Wrecks and burned cars
// stay static.
#pragma once

#include "CoreMinimal.h"
#include "ChaosVehicleWheel.h"
#include "Engine/DeveloperSettings.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "NavModifierComponent.h"
#include "Subsystems/WorldSubsystem.h"
#include "WheeledVehiclePawn.h"
#include "Interaction/MAInteractable.h"
#include "MADrivableVehicle.generated.h"

class APlayerController;
class AStaticMeshActor;
class ASurvivorCharacter;
class UCameraComponent;
class USpotLightComponent;
class USpringArmComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UPhysicalMaterial;
class USkeletalMesh;

/** One drivable model's handling and the numbers its parts come with (MADrivableVehicle.cpp's table). */
struct FMADrivableProfile
{
	FName Model;
	bool bHeavy = false;
	float MassKg = 1450.f;
	float MaxTorqueNm = 190.f;
	float MaxRPM = 5600.f;
	float IdleRPM = 800.f;
	float FinalRatio = 3.6f;
	TArray<float> Gears;
	float MaxSteerDeg = 34.f;
	float BrakeTorqueNm = 1700.f;
	float HandbrakeTorqueNm = 3000.f;
	float SpringRate = 250.f;
	float SpringPreload = 50.f;
	float SuspensionTravelCm = 10.f;
	float DragCoefficient = 0.36f;
	bool bAllWheelDrive = false;
	float TankLitres = 55.f;
	float LitresPer100Km = 11.f;
	float ChaseDistanceCm = 650.f;
	float SeatHeightCm = 95.f;
};

/** Car-sized and truck-sized wheels: the Chaos wheel setup is read from the class default, so per-axle classes. */
UCLASS()
class MAKEALIVE_API UMAWheelCarFront : public UChaosVehicleWheel
{
	GENERATED_BODY()
public:
	UMAWheelCarFront();
};

UCLASS()
class MAKEALIVE_API UMAWheelCarRear : public UChaosVehicleWheel
{
	GENERATED_BODY()
public:
	UMAWheelCarRear();
};

UCLASS()
class MAKEALIVE_API UMAWheelHeavyFront : public UChaosVehicleWheel
{
	GENERATED_BODY()
public:
	UMAWheelHeavyFront();
};

UCLASS()
class MAKEALIVE_API UMAWheelHeavyRear : public UChaosVehicleWheel
{
	GENERATED_BODY()
public:
	UMAWheelHeavyRear();
};

/** P352: the hole a standing car leaves in the walkable ground, as its static twin does. */
UCLASS()
class MAKEALIVE_API UMAVehicleNavBlock : public UNavModifierComponent
{
	GENERATED_BODY()
protected:
	virtual void CalcAndCacheBounds() const override;
};

UCLASS()
class MAKEALIVE_API AMADrivableVehicle : public AWheeledVehiclePawn, public IMAInteractable
{
	GENERATED_BODY()

public:
	AMADrivableVehicle(const FObjectInitializer& ObjectInitializer);

	/** Spawns a drivable Model (sedan, pickup, van, ...) at Transform (the car's origin on the ground, +X forward). Server.
	 *  Null when the model's assets are missing. */
	static AMADrivableVehicle* SpawnDrivable(UWorld* World, FName Model, const FTransform& Transform);

	/** The models with a profile, in the table's order. */
	static TArray<FName> KnownModels();
	static const FMADrivableProfile* FindProfile(FName Model);
	/** /Game/Authored/Vehicles/<Model>/SK_<Model> loads (the drivable version exists). */
	static bool HasAssets(FName Model);

	// ---- seat ------------------------------------------------------------------------------------------------------
	/** Where the driver's door is, world (cm): E within EnterRangeCm of it gets in. */
	FVector GetDriverDoorLocation() const;
	bool CanEnter(const ASurvivorCharacter* Survivor) const;
	/** Seats Survivor (authority). False when taken, dead, too far, or not on the ground. */
	bool Enter(ASurvivorCharacter* Survivor);
	/** Puts the driver out beside the door (authority). False when there is no driver. */
	bool Exit();
	ASurvivorCharacter* GetDriver() const { return Driver.Get(); }
	/** Survivor sits in a drivable car (the car, or null). */
	static AMADrivableVehicle* FindSeatOf(const ASurvivorCharacter* Survivor);
	// P351: E, for every survivor: in at the driver's door, out from the wheel
	virtual void GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Out) const override;
	virtual bool ExecuteInteraction(APawn& User, FName Verb, int32 Index) override;

	static constexpr float EnterRangeCm = 190.f;

	// ---- state (also for the report and MA.Vehicles.Info) ---------------------------------------------------------
	FName GetModel() const { return Model; }
	float GetFuelLitres() const { return FuelLitres; }
	/** P119: a saved game's tank. */
	void SetFuelLitres(float Litres) { FuelLitres = FMath::Clamp(Litres, 0.f, Profile.TankLitres); }
	float GetSpeedKmh() const;
	bool AreHeadlightsOn() const { return bHeadlights; }
	void SetHeadlights(bool bOn);
	/** Somebody has sat at this wheel. */
	bool WasDriven() const { return bWasDriven; }
	/** The paint, dirt and glass of the static car it stands in for, onto the body and the wheels (P352). */
	void WearLook(const UStaticMeshComponent* From);
	/** Scripted driving (MA.Vehicles.TestDrive): these inputs instead of the keys while bScripted. */
	void SetScriptedInputs(bool bOn, float Throttle, float Brake, float Steer, bool bHandbrake);

	virtual void Tick(float DeltaSeconds) override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

protected:
	/** Mesh, wheels, engine, gears and lights for Model; before the components register (deferred spawn). */
	bool ApplyProfile(FName InModel);
	void TickWheels();
	void TickDriverInput(float DeltaSeconds);
	void TickCamera(float DeltaSeconds);
	void TickNoiseAndFuel(float DeltaSeconds);
	void TickRunOver();
	void TickParkedDriver();
	APlayerController* GetDriverPlayer() const;
	void ApplyInputs(float Throttle, float Brake, float Steer, bool bHandbrake);
	FVector FindExitSpot(bool& bOutFound) const;

	UFUNCTION()
	void OnChassisHit(UPrimitiveComponent* HitComp, AActor* Other, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit);

	UPROPERTY(VisibleAnywhere, Category = "Vehicle")
	TObjectPtr<USpringArmComponent> CameraArm;
	UPROPERTY(VisibleAnywhere, Category = "Vehicle")
	TObjectPtr<UCameraComponent> ChaseCamera;
	UPROPERTY(VisibleAnywhere, Category = "Vehicle")
	TObjectPtr<USpotLightComponent> HeadlightLeft;
	UPROPERTY(VisibleAnywhere, Category = "Vehicle")
	TObjectPtr<USpotLightComponent> HeadlightRight;
	UPROPERTY(VisibleAnywhere, Category = "Vehicle")
	TObjectPtr<UMAVehicleNavBlock> NavBlock; // off while somebody is at the wheel
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> WheelMeshes;
	/** The bone (and so the Chaos wheel index) of each of WheelMeshes, and its rest place in the car (cm). */
	TArray<FVector> WheelRest;

	FName Model;
	FMADrivableProfile Profile;
	TWeakObjectPtr<ASurvivorCharacter> Driver;
	/** The AI controller suspended while it holds the parked driver (resumed when it lets go). */
	TWeakObjectPtr<AController> SuspendedBrain;
	/** The actors on the driver that Enter hid; Exit shows them again. */
	TArray<TWeakObjectPtr<AActor>> HiddenWithDriver;
	float FuelLitres = 0.f;
	bool bHeadlights = false;
	bool bWasDriven = false;
	float NoiseClock = 0.f;
	float SkidClock = 0.f;
	float CrashClock = 0.f;
	float LookIdle = 0.f;
	FRotator LastControl = FRotator::ZeroRotator;
	bool bScripted = false;
	float ScriptThrottle = 0.f, ScriptBrake = 0.f, ScriptSteer = 0.f;
	bool bScriptHandbrake = false;
	float CurThrottle = 0.f;
	float CurBrake = 0.f; // from a standstill: reverse
	/** Zombies whose capsule ignores this car for a moment after a hit (restored at the time given). */
	TArray<TPair<TWeakObjectPtr<UPrimitiveComponent>, double>> LetThrough;
};

/** P352: how many of the city's intact cars are drivable at once. DefaultGame.ini
 *  [/Script/MakeAlive.MAVehicleSettings] and Project Settings > Game > Vehicles. */
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Vehicles"))
class MAKEALIVE_API UMAVehicleSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	/** The nearest this many cars to the players are drivable; a driven one stays drivable for good. */
	UPROPERTY(Config, EditAnywhere, Category = "Drivable", meta = (ClampMin = "0"))
	int32 MaxDrivableNear = 4;

	/** Cars farther than this from every player stay static. */
	UPROPERTY(Config, EditAnywhere, Category = "Drivable", meta = (ClampMin = "5"))
	float DrivableRadiusMeters = 50.f;

	virtual FName GetCategoryName() const override { return TEXT("Game"); }
};

/** P119: a city car that was driven or pushed, as a saved game keeps it. */
struct FMAKeptCar
{
	FVector Home = FVector::ZeroVector; // where the city put it: which car it is
	FTransform At;
	float FuelLitres = 0.f;
	bool bHeadlights = false;
};

/** Swaps placed intact cars to drivable ones (server): a map's own at BeginPlay, the city's as players come near. */
UCLASS()
class MAKEALIVE_API UMADrivableVehicleSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;

	/** The swap and the parked cars; returns the number of drivable cars made. */
	static int32 PlaceDrivables(UWorld* World);

	/** A static car just placed (the seeded city): drivable while a player is near, if its mesh is an intact one with a
	 *  drivable version. */
	void Offer(AStaticMeshActor* StaticCar);
	/** P119: the city cars that no longer stand where they were put. */
	TArray<FMAKeptCar> KeptCars() const;
	/** P119: that car drivable where it was left, for good. The drivable car, or null when the city has no such car. */
	AMADrivableVehicle* RestoreCar(const FMAKeptCar& Saved);
	/** P119: where the city put the car this drivable one stands in for. False for any other car. */
	bool HomeOf(const AMADrivableVehicle* Drivable, FVector& OutHome) const;

	/** For MA.Vehicles.Info: the offered cars, and how many of them are drivable now. */
	void CountOffered(int32& OutOffered, int32& OutDrivable) const;

private:
	/** An offered car: the static actor, and the drivable one standing in for it while it is wanted. */
	struct FCityCar
	{
		TWeakObjectPtr<AStaticMeshActor> Static;
		TWeakObjectPtr<AMADrivableVehicle> Drivable;
		FName Model;
		FName CollisionProfile;
		FTransform Home;          // the static car's place
		FVector Parked = FVector::ZeroVector; // where the drivable one came to rest
		double SwappedAt = 0.0;
		bool bSwapped = false;
		bool bRedressed = false;  // the look put on again, after NightGlass dressed the new car's windows
		bool bAsleep = false;
		bool bKept = false;       // driven or pushed: drivable for good
	};

	/** Twice a second: rest the new cars, then make the nearest ones drivable and give the far ones back. */
	void Refresh();
	bool SwapIn(FCityCar& Car, const FTransform* Restored = nullptr);
	void SwapOut(FCityCar& Car);
	/** Nothing but the car itself and people where its drivable body would stand. */
	bool HasRoom(const FCityCar& Car, const FTransform& At) const;

	TArray<FCityCar> Offered;
	FTimerHandle RefreshTimer;
};

/** Editor helpers for tools/P202_Vehicles_WaveOne/vehicles_unreal/import_drivable.py. */
UCLASS()
class MAKEALIVE_API UMADrivableVehicleLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * Mesh's physics asset becomes one chassis body on BodyBone made of convex hulls (Points in the mesh's frame, cm;
	 * HullSizes says how many points each hull takes, in order), no constraints, PhysMaterial on it. Editor only.
	 * Returns a line for the log (bodies, hulls, bone places), or an error line starting with "ERROR".
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vehicles")
	static FString BuildChassisPhysics(USkeletalMesh* Mesh, FName BodyBone, const TArray<FVector>& Points,
		const TArray<int32>& HullSizes, UPhysicalMaterial* PhysMaterial);

	/** The component-space place (cm) of each named bone of Mesh's reference pose (missing: a zero vector, logged). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vehicles")
	static TArray<FVector> BoneLocations(USkeletalMesh* Mesh, const TArray<FName>& Bones);
};
