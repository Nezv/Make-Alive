// P056 (ZOM-22 / S052, SPECS 4.1, 4.2): the zombies' anger, as one equation.
//
//   A_i(t+dt) = clamp( A_i * exp(-lambda_i * dt)  +  sum_e  Gain * E_e * S_i / (1 + (d_ie / R0_e)^2)  +  G_sight * dt , 0, 100 )
//
//   A_i       anger of zombie i, 0..100 (FMAZombieAngerFragment::AngerLevel).
//   e         every acoustic event heard since the last step (UMAAcousticSubsystem, P055). "Heard" is the bus's own test: the
//             event's radius, cut to WallDampening when a shell lies between source and listener and no opening does.
//   E_e       the event's PeakEnergy (a gunshot 1, a footstep less).
//   S_i       the zombie's hearing: HearingSensitivity x AngerGainScale of its archetype.
//   d_ie      distance (m) from the event to the zombie; R0_e = SoundCoreFraction x the event's EFFECTIVE radius (the wall-cut
//             one when damped), so a sound is at full strength inside its core and falls as 1/d^2 beyond it.
//   G_sight   gain per second while the zombie sees a survivor (range, field of view and a visibility trace).
//   lambda_i  ln2 / T_half when the zombie has no target in view; ZERO while line of sight holds (anger does not cool then).
//             T_half = MA.Zombie.HalfLife x (the archetype's AngerHalfLifeSeconds / 12): the archetype scales the CVar.
//
// The exponential is integrated exactly (A * 2^(-dt/T_half)), so the step length does not matter; the processor still runs the
// update every MA.Zombie.AngerStep (0.1 s): it accumulates frame time and runs once per step (one pass over all entities).
//
// Thresholds (CVars, with MA.Zombie.AngerHysteresis points of hysteresis going down so a zombie does not flicker):
//   A <  15  Dormant     shamble / wander.   Once A < MA.Zombie.AngerForget (10), with no target in view and MA.Zombie.ForgetDelay (5 s) of quiet, the memory is wiped:
//                        target, last stimulus location and A itself go to zero.
//   15..45   Suspicious  walks to LastStimulusLocation and looks around (GetSearchLookAroundSeconds: 8-12 s) while A decays.
//   45..80   Hunting     brisk chase / runner sprint, bashes doors.
//   >= 80    Frenzied    top speed, and every MA.Zombie.GroanInterval seconds it groans: neighbours within 18 m gain anger
//                        (rally), capped at MA.Zombie.GroanCap (60: Hunting, never Frenzied) so a pack cannot hold itself up.
//
// What it writes: AngerLevel, State, TimeSinceStimulus, LastStimulusLocation (ZeroVector = "no memory"), TargetActorWeak
// of FMAZombieAngerFragment, and for zombies that have an actor (P052's High / Medium LOD) the actor's Anger attribute and
// SetChasing. It runs AFTER UMAZombieRepresentationProcessor in PostPhysics, so the anger it reads for an actor zombie is the
// actor's own and the value it writes is what the actor and the next sync see.
//
// Runs on the game thread, server and standalone. Subscribes to UMAAcousticSubsystem::OnBatch itself.
//
// P052's Medium pass rewrites State with the stateless FMAZombieMassParameters thresholds before this processor runs (its
// decay lines are gone). The defaults now match this header's 15/45/80, and LastStates remembers the state this processor
// wrote last step so hysteresis is preserved even when that Medium pass overwrote the fragment's State in between.
#pragma once

#include "CoreMinimal.h"
#include "MassEntityQuery.h"
#include "MassEntityTypes.h"
#include "MassProcessor.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Zombies/AI/MAAcousticSubsystem.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "MAZombieAngerProcessor.generated.h"

class AActor;
class UMAZombieRepresentationProcessor;
class UWorld;

/** Every number of the model, read from the MA.Zombie.* CVars by FromCVars(); the pure functions below take one, so a test can build its own. */
struct MAKEALIVE_API FMAZombieAngerTuning
{
	float HalfLifeSeconds = 18.f;       // MA.Zombie.HalfLife: T_half with no target in view, for an archetype half-life of ReferenceArchetypeHalfLife
	float SoundGain = 20.f;             // MA.Zombie.SoundGain: anger points a full-energy sound gives a zombie that hears it at its core
	float SoundCoreFraction = 0.25f;    // MA.Zombie.SoundCore: R0 as a share of the sound's effective radius
	float SightGainPerSecond = 14.f;    // MA.Zombie.SightGain
	float SightRangeCm = 3000.f;        // MA.Zombie.SightRange (W003: retired in game, fallback default sight only; P058's processor properties govern)
	float SightFovDegrees = 140.f;      // MA.Zombie.SightFov (full angle; W003: retired in game, fallback default sight only)
	float SuspiciousAnger = 15.f;       // MA.Zombie.AngerSuspicious
	float HuntingAnger = 45.f;          // MA.Zombie.AngerHunting
	float FrenziedAnger = 80.f;         // MA.Zombie.AngerFrenzied
	float ForgetAnger = 10.f;           // MA.Zombie.AngerForget
	float ForgetDelaySeconds = 5.f;     // MA.Zombie.ForgetDelay: quiet time before anger below ForgetAnger is wiped (faint sounds a few seconds apart still add up)
	float HysteresisAnger = 2.f;        // MA.Zombie.AngerHysteresis
	float StepSeconds = 0.1f;           // MA.Zombie.AngerStep
	float GroanIntervalSeconds = 4.f;   // MA.Zombie.GroanInterval
	float GroanRadiusMeters = 18.f;     // MA.Zombie.GroanRadius
	float GroanEnergy = 0.8f;           // MA.Zombie.GroanEnergy: E of a groan (a gunshot is 1)
	float GroanCapAnger = 60.f;         // MA.Zombie.GroanCap: a groan never lifts anyone above this
	int32 MaxTracesPerStep = 24;        // MA.Zombie.SightTraces: the visibility traces one step may spend

	/** The half-life of an archetype is relative to this (UMAZombieArchetypeData::AngerHalfLifeSeconds default). */
	static constexpr float ReferenceArchetypeHalfLife = 12.f;

	static FMAZombieAngerTuning FromCVars();
};

namespace MAZombieAnger
{
	/** lambda = ln2 / T_half, 1/s. HalfLife <= 0 gives 0 (no decay). */
	MAKEALIVE_API float DecayRate(float HalfLifeSeconds);

	/** T_half of one zombie: the CVar scaled by its archetype's AngerHalfLifeSeconds. */
	MAKEALIVE_API float HalfLifeFor(const FMAZombieAngerTuning& Tuning, float ArchetypeHalfLife);

	/** lambda_i for a zombie: 0 while it sees a target. */
	MAKEALIVE_API float LambdaFor(const FMAZombieAngerTuning& Tuning, float ArchetypeHalfLife, bool bTargetVisible);

	/**
	 * The gain term of ONE sound: Gain * E * S / (1 + (d / R0)^2). DistanceMeters and the effective radius come from
	 * UMAAcousticSubsystem::Hear (EffectiveRadiusMeters is the wall-cut radius when bDamped). 0 when the sound is not heard.
	 */
	MAKEALIVE_API float SoundGain(const FMAZombieAngerTuning& Tuning, float PeakEnergy, float DistanceMeters, float EffectiveRadiusMeters, float Sensitivity);

	/** Anger after dt: A * exp(-lambda dt) + sound gain + sight gain * dt, clamped to 0..100. */
	MAKEALIVE_API float Integrate(float Anger, float Lambda, float DeltaSeconds, float SoundGainSum, float SightGainPerSecond);

	/** The state of an anger level, with hysteresis from the state it had (going down needs HysteresisAnger below the threshold). */
	MAKEALIVE_API EMAZombieAngerState StateFor(const FMAZombieAngerTuning& Tuning, float Anger, EMAZombieAngerState Previous);

	/** How long a Suspicious zombie looks around at the end of its walk: 8 to 12 s, fixed per zombie (Seed = e.g. the entity index). */
	MAKEALIVE_API float GetSearchLookAroundSeconds(uint32 Seed);

	/** Seconds for an anger to fall from From to To with no target in view (From, To > 0): the cool-down time the thresholds imply. */
	MAKEALIVE_API float SecondsToCool(const FMAZombieAngerTuning& Tuning, float ArchetypeHalfLife, float From, float To);
}

/** What the sight of a zombie found: set by the default resolver or by whoever replaces it (SetSightResolver). */
struct MAKEALIVE_API FMAZombieSight
{
	bool bVisible = false;
	FVector TargetLocationCm = FVector::ZeroVector;
	TWeakObjectPtr<AActor> Target;
};

UCLASS(meta = (DisplayName = "MA Zombie Anger"))
class MAKEALIVE_API UMAZombieAngerProcessor : public UMassProcessor
{
	GENERATED_BODY()

public:
	UMAZombieAngerProcessor();

	/** Replaces the default sight (players' pawns: range, field of view, a Visibility trace). Called for each zombie that passes the cheap checks. FeetCm, Forward: the zombie's. */
	using FSightResolver = TFunction<FMAZombieSight(FMassEntityHandle Entity, const FVector& FeetCm, const FVector& Forward)>;
	void SetSightResolver(FSightResolver Resolver) { SightResolver = MoveTemp(Resolver); }

	/** The processor that owns the actors (P052). Found by itself when not set; the self-test sets it to none. */
	void SetRepresentationProcessor(UMAZombieRepresentationProcessor* Processor) { Representation = Processor; bRepresentationSearched = true; }

	/** Replaces the CVars with this tuning (for the self-test); ClearTuningOverride goes back. */
	void SetTuningOverride(const FMAZombieAngerTuning& Tuning) { TuningOverride = Tuning; bHasTuningOverride = true; }
	void ClearTuningOverride() { bHasTuningOverride = false; }

	/** Sounds heard since the last step, for tests that do not run the bus' tick. Same as an OnBatch. */
	void QueueSounds(const FMAAcousticEvent* Events, int32 Num);

	/** The number of anger updates run (steps of AngerStep), and the entities each touched last time. */
	int32 GetStepCount() const { return StepCount; }
	int32 GetLastStepEntityCount() const { return LastStepEntities; }

	virtual void BeginDestroy() override;

protected:
	virtual void ConfigureQueries(const TSharedRef<FMassEntityManager>& EntityManager) override;
	virtual void InitializeInternal(UObject& Owner, const TSharedRef<FMassEntityManager>& EntityManager) override;
	virtual void Execute(FMassEntityManager& EntityManager, FMassExecutionContext& Context) override;

private:
	/** One entity of a step, gathered so the groans can look at the others. Pointers are valid inside one Execute. */
	struct FEntry
	{
		FMassEntityHandle Entity;
		FMAZombieAngerFragment* Anger = nullptr;
		const FMAZombieMassParameters* Params = nullptr;
		FVector FeetCm = FVector::ZeroVector;
		FVector Forward = FVector::ForwardVector;
		float Sound = 0.f;       // sum of sound gains this step
		float Rally = 0.f;       // gain of groans of others
		bool bSees = false;
		bool bGroans = false;
		EMAZombieAngerState Before = EMAZombieAngerState::Dormant;
		uint32 Index = 0;
	};

	void OnAcousticBatch(const FMAAcousticEvent* Events, int32 Num);
	FMAZombieSight DefaultSight(UWorld* World, const FMAZombieAngerTuning& Tuning, const FVector& FeetCm, const FVector& Forward);
	void RunStep(UWorld* World, const FMAZombieAngerTuning& Tuning, float DeltaSeconds, double SimTime);
	void PushToActors(const FMAZombieAngerTuning& Tuning);
	const FMAZombieAngerTuning& GetTuning();

	FMassEntityQuery EntityQuery;
	FSightResolver SightResolver;
	TWeakObjectPtr<UMAZombieRepresentationProcessor> Representation;
	bool bRepresentationSearched = false;
	double NextRepresentationSearch = 0.0;
	FMAZombieAngerTuning TuningOverride;
	FMAZombieAngerTuning TuningScratch;
	bool bHasTuningOverride = false;
	TWeakObjectPtr<UWorld> CachedWorld;
	FDelegateHandle BatchHandle;
	TWeakObjectPtr<UMAAcousticSubsystem> BoundBus;

	TArray<FMAAcousticEvent> PendingSounds;
	TArray<FVector> GroanEchoes;   // origins of our own groans on the bus: heard back, they must not count twice
	TArray<double> GroanEchoTimes;
	TArray<FEntry> Entries;
	/** Last state this processor wrote for each entity. P052's Medium pass rewrites State with the stateless thresholds
	 *  before this processor runs, so hysteresis has to remember the previous state here, not only in the fragment. */
	TMap<FMassEntityHandle, EMAZombieAngerState> LastStates;
	float Accumulator = 0.f;
	double LastStepTime = 0.0; // the processor's own clock: the sum of its steps
	int32 StepCount = 0;
	int32 LastStepEntities = 0;
	int32 TraceCursor = 0;
	int32 TraceBudgetLeft = 0;
};

/**
 * The no-PIE check of the model (the master's gate for P056). Builds a transient game world with the acoustic bus, one
 * UMAZombieAngerProcessor and three Shambler entities (NEAR 20 m, FAR 100 m, BEHIND a wall: 20 m from the shots but inside a
 * building the indoor resolver puts at x > 1500), fires a scripted burst of rifle shots from the origin, then stays quiet, and
 * prints anger over time. Checks the thresholds, the wall cut, the cool-down back through Search to Dormant and the forgetting.
 * Call it from the editor's Python:
 *     print(unreal.MAZombieAngerTools.run_anger_self_test())
 * Returns the log (also in the editor's log as LogMAZombieAnger); the first line is PASS or FAIL.
 */
UCLASS()
class MAKEALIVE_API UMAZombieAngerTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Mass")
	static FString RunAngerSelfTest();
};
