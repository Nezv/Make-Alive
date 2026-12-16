// P058 (ZOM-24 / S052, SPECS 4.9, 6.14): what a zombie sees -- the sight cone, the flashlight in its face, and
// crouch / bush stealth -- turned into gain for the anger of P056 (UMAZombieAngerProcessor).
//
//   Cone        18 m inside a 110 degree forward cone (half-angle 55), 5 m outside it in any direction (peripheral:
//               something moving that close is noticed). Both ranges are multiplied per survivor (below), and a
//               candidate inside its range needs a line-of-sight trace on the ZombieSight channel
//               (MAPhysics::ECC_ZombieSight, DefaultEngine.ini: walls and survivor capsules block it, foliage
//               overlaps it, clutter and zombie capsules ignore it).
//   Flashlight  x2.2 range while that survivor's flashlight is on (about 40 m in the cone). If the beam itself is
//               on the zombie's face -- angle between beam and face under BeamAngleDegrees (8) and within the
//               beam's range -- that is a sudden suspicion spike (BeamSpikeAnger points, once per continuous
//               beam-on-face, scaled by the archetype's AngerGainScale) and the survivor counts as seen even
//               outside the cone/peripheral ranges: light in the face gives it away.
//   Crouch      x0.55 range while crouched.  Bush stealth: x0.30 while inside a bush stealth zone, through the
//               SetBushStealth / ClearBushStealth hook a later bush component calls for a survivor (no bush has
//               registered yet, so the factor is 1 until one does). The factors multiply: crouched with the torch
//               on in a bush sees the zombie at 18 m x 2.2 x 0.55 x 0.30 = 6.5 m in the cone.
//
// Why a Mass processor and not an actor component: a world zombie is a Mass entity first (P051; P052 gives it an
// actor only near the player -- High/Medium -- and most of the up-to-300 zombies have none). A component on
// AMAZombieCharacter would be blind exactly for the Low entities, while this processor queries the same fragments
// as P056 (transform, combat, anger, the shared archetype parameters) and covers every LOD the same way.
//
// How it feeds anger (no change to P056 needed): P056 already exposes UMAZombieAngerProcessor::SetSightResolver,
// called per zombie per anger step with the zombie's feet and forward. This processor installs itself there
// (BindToAngerProcessor, or found by itself -- the search pattern of P054/P056) and the resolver returns the sight
// cached by this processor's own passes. Seen = P056's own sight gain (MA.Zombie.SightGain, 14/s x the archetype's
// AngerGainScale, decay held at zero while seen) plus its target/stimulus memory. The one thing the resolver's
// FMAZombieSight cannot carry is an instant spike (it has no gain field), so the spike is added straight to
// FMAZombieAngerFragment::AngerLevel here; this processor runs before P056 in PostPhysics, which then recomputes
// state and memory from the raised level in the same step. The cleaner long-term shape -- a gain/spike field on
// FMAZombieSight so P056 applies it -- is written up in the P058 report.
//
// Cadence and trace budget: each zombie is re-checked about every 1/CheckHz seconds (5 Hz), staggered by a hashed
// phase per entity, and a check whose candidate needs a trace it cannot afford waits for a later frame on its
// cached sight. Traces are hard-capped at MaxTracesPerFrame per Execute (12: at most 720/s at 60 FPS, and in
// practice far fewer -- distance/cone/beam culls are plain arithmetic and only a survivor actually in range and
// in the cone (or in the beam) spends one; the beam-face confirmation trace counts against the same budget).
// The resolver itself never traces: P056 may call it at 10 Hz for every zombie and it only reads the cache.
//
// Flashlight state today comes from the lighting rig (AMALightingRig::GetFlashlight, key F / MA.Flashlight):
// the rig's beam belongs to the locally controlled survivor, so only that survivor counts as lit -- AI survivors
// are dark until a survivor carries its own torch. ReadFlashlightOn is the one place to change when the survivor
// gets a replicated flashlight flag (the rig's bool is neither replicated nor per-survivor, so on a dedicated
// server no survivor reads as lit yet). Beam range is the rig's FlashlightRadius when the rig is found.
//
// Runs on the game thread, server and standalone. Order (PostPhysics): movement -> representation (P052) ->
// this -> anger (P056). Dev view: MA.Zombie.SightDebug 1 draws the cones (green, red while seeing someone) and
// the peripheral rings.
#pragma once

#include "CoreMinimal.h"
#include "MassEntityQuery.h"
#include "MassEntityTypes.h"
#include "MassProcessor.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Zombies/Crowd/MAZombieAngerProcessor.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "MAZombiePerception.generated.h"

class AActor;
class AMALightingRig;
class ASurvivorCharacter;
class UWorld;

namespace MAZombiePerception
{
	/** (flashlight ? FlashlightScale : 1) x (crouched ? CrouchScale : 1) x BushRangeScale (1 when not in a bush). */
	MAKEALIVE_API float RangeScale(bool bFlashlightOn, bool bCrouched, float BushRangeScale, float FlashlightScale, float CrouchScale);

	/** BaseRangeCm x RangeScale(...). */
	MAKEALIVE_API float EffectiveRangeCm(float BaseRangeCm, bool bFlashlightOn, bool bCrouched, float BushRangeScale, float FlashlightScale, float CrouchScale);

	/** True when ToPoint is within ConeAngleDegrees (full angle) of Forward from FromPoint. Degenerate vectors see nothing. */
	MAKEALIVE_API bool IsInCone(const FVector& Forward, const FVector& FromPoint, const FVector& ToPoint, float ConeAngleDegrees);

	/** True when FacePoint is within BeamRangeCm of BeamOrigin and within BeamAngleDegrees of BeamDir. */
	MAKEALIVE_API bool IsBeamOnFace(const FVector& BeamOrigin, const FVector& BeamDir, const FVector& FacePoint, float BeamRangeCm, float BeamAngleDegrees);
}

/**
 * The zombies' sight (P058), as a Mass processor over every zombie entity. See the file head for the model, the
 * cadence and the trace budget. Installs itself as the sight resolver of UMAZombieAngerProcessor (P056).
 */
UCLASS(meta = (DisplayName = "MA Zombie Perception"))
class MAKEALIVE_API UMAZombiePerceptionProcessor : public UMassProcessor
{
	GENERATED_BODY()

public:
	UMAZombiePerceptionProcessor();

	// ---- Tuning (cm, degrees, Hz, anger points) --------------------------------------------------------------------------

	/** Range in the forward cone, before multipliers (18 m). */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0", Units = "cm"))
	float ConeRangeCm = 1800.f;

	/** Range outside the cone, any direction, before multipliers (5 m peripheral). */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0", Units = "cm"))
	float PeripheralRangeCm = 500.f;

	/** Full angle of the forward cone (110 degrees). */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0", ClampMax = "360", Units = "deg"))
	float ConeAngleDegrees = 110.f;

	/** Range multiplier while this survivor's flashlight is on (2.2: about 40 m in the cone). */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0"))
	float FlashlightRangeScale = 2.2f;

	/** Range multiplier while crouched (0.55). */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0"))
	float CrouchRangeScale = 0.55f;

	/** Range multiplier a bush component registers with SetBushStealth (0.30 in a bush stealth zone). */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0"))
	float BushRangeScale = 0.30f;

	/** Beam-to-face angle that counts as the flashlight in the zombie's eyes (8 degrees). */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0", ClampMax = "180", Units = "deg"))
	float BeamAngleDegrees = 8.f;

	/** Beam range when no lighting rig gives its FlashlightRadius (22 m). */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0", Units = "cm"))
	float BeamRangeCm = 2200.f;

	/** Anger points added once when the beam lands on the zombie's face (x the archetype's AngerGainScale). */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0"))
	float BeamSpikeAnger = 25.f;

	/** How often one zombie is re-checked (5 Hz = every 0.2 s), staggered across zombies by a hashed phase. */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0.5", ClampMax = "30", Units = "Hz"))
	float CheckHz = 5.f;

	/** Hard cap on sight traces per Execute: the beam-face trace counts too. The rest wait, on their cached sight. */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0"))
	int32 MaxTracesPerFrame = 12;

	/** Cones drawn while MA.Zombie.SightDebug is on (a debug cap, not a gameplay cost when the CVar is off). */
	UPROPERTY(EditAnywhere, Category = "Sight", meta = (ClampMin = "0"))
	int32 MaxDebugCones = 24;

	// ---- Wiring to P056 -------------------------------------------------------------------------------------------------------

	/**
	 * Installs this processor as Anger's sight resolver (the resolver reads this processor's cached sight and
	 * never traces). Called by the processor itself when it finds the anger processor; a master or test may call
	 * it directly. Passing null unbinds (only if this processor is the one bound). Returns false for null.
	 */
	bool BindToAngerProcessor(UMAZombieAngerProcessor* Anger);

	/** The sight this zombie was last judged to have (blind until its first check). This is what the resolver returns. */
	FMAZombieSight GetCachedSight(FMassEntityHandle Entity) const;

	/** Traces spent by the last Execute, and checks it ran: the budget, made visible for tests and the log. */
	int32 GetLastFrameTraceCount() const { return LastFrameTraces; }
	int32 GetCheckCount() const { return CheckCount; }

	// ---- Bush stealth hook (for the later bush component) ------------------------------------------------------------------

	/**
	 * A bush component covering this survivor calls this with BushRangeScale (or its own factor, 0..1) while the
	 * survivor is inside its stealth zone, and ClearBushStealth when it leaves. Until then every survivor reads
	 * as uncovered (factor 1) and sight ranges are unaffected.
	 */
	void SetBushStealth(AActor* Survivor, float RangeScale);
	void ClearBushStealth(AActor* Survivor);

	/** The factor registered for this survivor (1 = no cover). */
	float GetBushStealthScale(const AActor* Survivor) const;

	virtual void BeginDestroy() override;

protected:
	virtual void ConfigureQueries(const TSharedRef<FMassEntityManager>& EntityManager) override;
	virtual void InitializeInternal(UObject& Owner, const TSharedRef<FMassEntityManager>& EntityManager) override;
	virtual void Execute(FMassEntityManager& EntityManager, FMassExecutionContext& Context) override;

private:
	/** One survivor as the last gather saw it (refreshed at the check cadence, not per frame). */
	struct FSurvivorInfo
	{
		TWeakObjectPtr<ASurvivorCharacter> Survivor;
		FVector AimPointCm = FVector::ZeroVector;   // the actor's location (capsule centre): what the trace aims at
		FVector BeamOriginCm = FVector::ZeroVector; // the pawn view location: where the rig's beam starts
		FVector BeamDir = FVector::ForwardVector;
		float BeamRangeCm = 0.f;
		bool bCrouched = false;
		bool bFlashlightOn = false;
		float BushScale = 1.f; // 1 = no cover, BushRangeScale while a bush component has registered cover
	};

	/** What one zombie last saw, when it is next due a check, and whether the beam is already in its face. */
	struct FEntityState
	{
		FMAZombieSight Sight;
		double NextCheckTime = 0.0;
		double CheckJitterSeconds = 0.0; // fixed per zombie: keeps the hashed phases from bunching up again
		bool bBeamOnFace = false;
	};

	/** A survivor inside this zombie's ranges (or its beam), before the trace decides. */
	struct FCandidate
	{
		int32 SurvivorIndex = INDEX_NONE;
		float DistCm = 0.f;
		bool bInConeOrPeripheral = false;
		bool bBeamOnFace = false;
	};

	struct FEntry
	{
		FMassEntityHandle Entity;
		FMAZombieAngerFragment* Anger = nullptr;
		const FMAZombieMassParameters* Params = nullptr;
		FVector FeetCm = FVector::ZeroVector;
		FVector EyeCm = FVector::ZeroVector; // feet + eye height (lower for a crawler)
		FVector Forward = FVector::ForwardVector;
	};

	UMAZombieAngerProcessor* FindAngerProcessor(UWorld* World);
	void GatherSurvivors(UWorld* World);
	bool ReadFlashlightOn(ASurvivorCharacter* Survivor) const;
	bool IsSightBlocked(UWorld* World, const FVector& From, const FVector& To, const AActor* IgnoreActor, int32& TracesLeft);
	float StaggerPhase(FMassEntityHandle Entity) const;
	void DrawDebugCones(UWorld* World, const TArray<FEntry>& Entries) const;

	FMassEntityQuery EntityQuery;

	TMap<FMassEntityHandle, FEntityState> States;
	TMap<TWeakObjectPtr<AActor>, float> BushScales;
	TArray<FSurvivorInfo> Survivors;
	TArray<FEntry> Entries;
	TArray<FCandidate> Candidates;

	TWeakObjectPtr<UMAZombieAngerProcessor> BoundAnger;
	bool bBoundByUs = false;
	double NextAngerSearch = 0.0;

	TWeakObjectPtr<AMALightingRig> CachedRig;
	double LastSurvivorGather = -1e9;
	double SimTime = 0.0;
	int32 TraceCursor = 0;
	int32 LastFrameTraces = 0;
	int32 CheckCount = 0;
};

/**
 * The no-PIE check of the perception arithmetic (the pure functions: cone, ranges under the multipliers, beam).
 * Call it from the editor's Python:
 *     print(unreal.MAZombiePerceptionTools.run_perception_self_test())
 * Returns the log (also in the editor's log as LogMAZombiePerception); the first line is PASS or FAIL.
 * The in-world behaviour (traces, crouch and flashlight reads) is checked by playing: see the P058 report.
 */
UCLASS()
class MAKEALIVE_API UMAZombiePerceptionTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Mass")
	static FString RunPerceptionSelfTest();
};
