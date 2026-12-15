// P055 (ZOM-21 / S052, SPECS 4.9): the world's acoustic event bus, what zombies hear.
//
// Anything loud calls UMAAcousticSubsystem::Emit(...) (one line, game thread). Events queue during the frame and are batched
// on the subsystem's tick: appended to a fixed ring buffer (the history, also drawn by MA.Acoustic.Debug 1) and handed
// to the listeners as one batch. A Mass processor (P050, later) or the zombie AI reads it back with the query API:
//   - ForEachEventInRadius: one listener position, walks the ring.
//   - ComputeAudibility: flat arrays of listeners in, the loudest audible event per listener out: an O(Events x Listeners)
//     loop over flat arrays with squared-distance culling, no UObject access, so it is safe in a processor.
// No Mass dependency. Not replicated: the server's bus feeds the server's zombies.
//
// Relation to AcousticsJoin (P009, MA.Acoustics): that one is audio PLAYBACK (reverb and muffling of what the player hears,
// via StreetAcoustics). This bus is gameplay HEARING (who notices). They share no state; both are read-only to each other.
//
// Indoor / outdoor: a sound whose origin and listener are on opposite sides of a building shell has its audible radius cut
// to WallDampening (0.45) unless an opening lies on the line between them. Openings (a broken window, an open or broken
// door) are registered by their owners: RegisterOpening / UnregisterOpening. Whether a listener is indoors comes from the
// caller (the flat array) or from SetIndoorResolver.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MAAcousticSubsystem.generated.h"

class AActor;
class AMALightingRig;

/** What made the sound. Radii: GetCalibratedRadiusMeters. */
UENUM(BlueprintType)
enum class EMAAcousticKind : uint8
{
	GunSniper,          // unsuppressed sniper rifle or shotgun, 145 m
	GunShotgun,
	GunAssaultRifle,    // 125 m
	GunPistol,          // 90 m
	GunSuppressed,      // 20 m
	Explosion,          // 180 m
	BreakingGlass,      // 55 m
	ThrownBottle,       // 42 m
	DoorBarge,          // 35 m
	MeleeHit,           // 16 m (hit or clang)
	FootstepSprint,     // 14 m
	FootstepSprintHard, // 22 m: sprinting on glass or metal
	FootstepWalk,       // 6 m
	FootstepCrouch,     // 2.5 m
	Custom,             // radius comes from the Emit call
};

/** One sound in the world. Plain struct: lives in flat arrays. */
struct MAKEALIVE_API FMAAcousticEvent
{
	FVector Origin = FVector::ZeroVector; // cm, world
	float MaxRadiusMeters = 0.f;
	float PeakEnergy = 1.f;               // 0..1+, the loudness at the origin
	EMAAcousticKind Kind = EMAAcousticKind::Custom;
	TWeakObjectPtr<AActor> InstigatorActor;
	bool bIndoorOrigin = false;
	double TimeSeconds = 0.0;             // world time when queued
	uint64 FrameNumber = 0;               // GFrameCounter when queued
};

/** What one listener hears of one event. */
struct MAKEALIVE_API FMAAcousticHeard
{
	int32 EventIndex = INDEX_NONE; // index into the ring buffer's logical order (0 = oldest kept); valid until the next tick
	float Energy = 0.f;            // PeakEnergy x falloff, 0 = not heard
	float DistanceMeters = 0.f;
	bool bDamped = false;          // the wall cut applied
};

DECLARE_MULTICAST_DELEGATE_TwoParams(FMAAcousticBatchDelegate, const FMAAcousticEvent* /*Events*/, int32 /*Num*/);

UCLASS()
class MAKEALIVE_API UMAAcousticSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	/** The radius (m) a kind carries unless the caller overrides it. */
	static float GetCalibratedRadiusMeters(EMAAcousticKind Kind);

	/** Queue a sound. Game thread. RadiusOverrideMeters < 0 uses the calibrated radius of Kind (Custom needs an override).
	 *  Does nothing when the world has no bus (the menu) or the radius is not positive. */
	static void Emit(const UObject* WorldContext, EMAAcousticKind Kind, const FVector& Origin, AActor* Instigator = nullptr,
		bool bIndoorOrigin = false, float PeakEnergy = 1.f, float RadiusOverrideMeters = -1.f);

	/** Same, for an already-built event (its radius is used as is). */
	void EmitEvent(const FMAAcousticEvent& Event);

	/** A way for sound through a shell: a broken window, an open or broken door. Returns a handle for Unregister. */
	int32 RegisterOpening(const FVector& Location, float RadiusCm = 120.f);
	void UnregisterOpening(int32 Handle);

	/** Optional: says whether a point is inside a closed shell, for listeners given without a flag. Default: outdoors. */
	void SetIndoorResolver(TFunction<bool(const FVector&)> Resolver) { IndoorResolver = MoveTemp(Resolver); }
	bool IsIndoor(const FVector& Location) const { return IndoorResolver ? IndoorResolver(Location) : false; }

	/** Called each tick with the whole batch of events that arrived since the last tick (not called when empty). */
	FMAAcousticBatchDelegate OnBatch;

	/** What a listener hears of one event: radius, wall cut, openings. Pure function of the event and the listener. */
	FMAAcousticHeard Hear(const FMAAcousticEvent& Event, const FVector& ListenerLocation, bool bListenerIndoor) const;

	/** Walks the kept history (oldest first), calling Func(Event, Heard) for every event the listener hears.
	 *  MaxAgeSeconds < 0: everything kept. */
	void ForEachEventInRadius(const FVector& ListenerLocation, bool bListenerIndoor, float MaxAgeSeconds,
		TFunctionRef<void(const FMAAcousticEvent&, const FMAAcousticHeard&)> Func) const;

	/** Flat-array form for a processor: for each listener the loudest event within MaxAgeSeconds. OutLoudest is resized to
	 *  Positions.Num(); EventIndex = INDEX_NONE when nothing was heard. Indoor.Num() may be 0 (then all outdoors, or the
	 *  resolver is used when bUseResolver). O(Events x Listeners), squared-distance culled. */
	void ComputeAudibility(TConstArrayView<FVector> Positions, TConstArrayView<uint8> Indoor, float MaxAgeSeconds,
		TArray<FMAAcousticHeard>& OutLoudest, bool bUseResolver = false) const;

	/** Copy of event i of the history (0 = oldest kept). */
	bool GetHistoryEvent(int32 Index, FMAAcousticEvent& Out) const;
	int32 NumHistory() const { return HistoryCount; }
	int32 NumPending() const { return Pending.Num(); }

	static constexpr int32 HistoryCapacity = 256;
	static constexpr int32 MaxPendingPerFrame = 512; // beyond this the quietest are dropped
	static constexpr float WallDampening = 0.45f;

	// UTickableWorldSubsystem
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

private:
	struct FOpening { FVector4 LocationRadius; int32 Handle; };

	bool AnyOpeningOnSegment(const FVector& A, const FVector& B) const;
	/** Gameplay indoor model: the lighting rig's building footprints, or a roof trace when a map has none. */
	bool ResolveIndoor(const FVector& Location) const;
	void Flush();
	void DrawDebug() const;
	const FMAAcousticEvent& HistoryAt(int32 LogicalIndex) const;

	TArray<FMAAcousticEvent> Pending;
	TArray<FMAAcousticEvent> History; // ring, HistoryCapacity long
	int32 HistoryHead = 0;            // next write slot
	int32 HistoryCount = 0;
	TArray<FOpening> Openings;
	int32 NextOpeningHandle = 1;
	TFunction<bool(const FVector&)> IndoorResolver;
	mutable TWeakObjectPtr<AMALightingRig> IndoorRig;
	mutable double NextIndoorRigSearch = 0.0;
};
