// P107 (MECH-11, SPECS 2.1): fatal plague fever, and dead survivors rising as zombies carrying their gear.
//
// UMAPlagueReanimationSubsystem is a server-only tickable world subsystem. It owns two things and nothing else:
//   1. The fever clock. When a survivor's Infection reaches 100 (P104's attribute set) the survivor contracts
//      Blood Plague Fever: a FeverDurationSeconds countdown (180 s, read by the HUD through
//      GetPlagueFeverSecondsRemaining), a cough on the acoustic bus every CoughIntervalSeconds (25 s, so the
//      anger/hearing systems notice), and the MaxHealth cap drained linearly over the countdown (down to
//      FeverFloorShare of the fever-start cap, through the owner's ability system, so Health follows the
//      ceiling down exactly as Trauma does). At 0 the fever drives Health to 0 and the survivor's own death
//      path (DieFromVitals) ragdolls them. The ONLY cure is the PlagueCureVial item: TryUsePlagueCureVial
//      checks the item id, puts the drained MaxHealth back, and calls the attribute set's ApplyPlagueCure(100).
//      A cure that reaches the attributes by any other path (ApplyPlagueCure from P106) is spotted in
//      OnVitalChanged and ends the fever the same way, so the drain can never be stranded.
//   2. The rising. A survivor who dies of the fever, or of a zombie bite, rises ReanimationDelaySeconds
//      (12 s) after the collapse as a unique Mass-backed zombie at the corpse: a FMAZombieMassTag entity
//      built with the zombie fragments and promoted through the representation processor (pool actor,
//      State Tree controller, anger/sight/hearing), counted by the horde director, with a deterministic
//      zombie index (base + a counter, in death order; no random stream anywhere in this file), carrying a
//      snapshot of the dead survivor's whole inventory and their whole rolled profile. The turned zombie is NOT
//      recycled while it carries gear: CanRecycleTurnedZombie says so, ReleaseTurnedZombie refuses, and if
//      anything releases it anyway the gear is rescued into the dropped-gear list at the OnZombieReleased
//      broadcast (which fires before the pool parks the actor), so gear can never be lost to the pool.
//      When the turned zombie is put down (its OnDied), its gear moves to that same dropped list at its
//      location: ClaimDroppedGear hands it to a survivor's inventory. OnTurnedRisen / OnTurnedDown carry the
//      full FMAPlagueTurnedInfo (profile outfit/hair ids and inventory) for the appearance and loot hookups.
//
// Server-only and self-registering: survivors are picked up by a periodic scan (and by one-line
// RegisterSurvivor calls from the pawn, see the P107 report), so the fever clock works even before the pawn
// hookups land; the one hookup that cannot be bypassed is ASurvivorCharacter::HandleInfectionLethal, which
// today kills the survivor the instant Infection reaches 100 - it must start the fever instead (one line,
// in the report). Death cause: an explicit NotifySurvivorDied (the pawn's DieFromVitals) is authoritative;
// without it the subsystem infers the cause from what it observed - fever expiry, or a bite-sized Infection
// jump (>= BiteInfectionJumpThreshold in one OnVitalChanged, the P104 bite dose) before a ragdoll death.
#pragma once

#include "CoreMinimal.h"
#include "Mass/EntityHandle.h"
#include "Subsystems/WorldSubsystem.h"
#include "Survivor/Creation/Dice.h"
#include "Data/MAZombieData.h"
#include "Items/MAInventoryComponent.h"
#include "MAPlagueReanimationSubsystem.generated.h"

struct FGameplayAttribute;
class AMAZombieCharacter;
class ASurvivorCharacter;
class UAbilitySystemComponent;
class UMASurvivorAttributeSet;
class UMAZombieRepresentationProcessor;

/** What killed the survivor, for the rising: only Fever and Bite rise (the plan, P107). */
UENUM(BlueprintType)
enum class EMAPlagueDeathCause : uint8
{
	Fever,
	Bite,
	Other,
};

/**
 * Everything the risen zombie inherits from the dead survivor, verbatim: the whole rolled profile (sex, skin,
 * hair, hair colour, beard, top/bottom/boots and their colours, the Mutable wardrobe look, dirt) and the whole
 * inventory at the moment of death. The zombie appearance hookup dresses the turned zombie from Profile when
 * OnTurnedRisen fires; the loot hookup reads Inventory / the dropped list.
 */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAPlagueTurnedInfo
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Plague")
	FRolledSurvivor Profile;

	/** The dead survivor's whole inventory (stacks as they stood at death). Moved to the dropped list when the turned zombie goes down. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Plague")
	TArray<FMAInventoryItem> Inventory;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Plague")
	FVector CorpseLocation = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Plague")
	FRotator CorpseRotation = FRotator::ZeroRotator;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Plague")
	EMAPlagueDeathCause DeathCause = EMAPlagueDeathCause::Other;

	/** The deterministic pool index this zombie was acquired with (TurnedZombieIndexBase + rise order). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Plague")
	int32 TurnedZombieIndex = INDEX_NONE;
};

/** Gear on the ground: a put-down turned zombie's inventory (or gear rescued from a pool release), claimable by index. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAPlagueDroppedGear
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Plague")
	TArray<FMAInventoryItem> Items;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Plague")
	FVector Location = FVector::ZeroVector;

	/** The turned zombie this gear came from (its deterministic pool index), for map markers and logs. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Plague")
	int32 TurnedZombieIndex = INDEX_NONE;
};

/** Server: the fever countdown moved (start, each whole second, cure and expiry). SecondsRemaining is 0 when it ends. The HUD badge polls GetPlagueFeverSecondsRemaining; this is for the toast/sound at the edges. */
DECLARE_MULTICAST_DELEGATE_TwoParams(FMAPlagueFeverChanged, ASurvivorCharacter*, float /*SecondsRemaining*/);
/** Server: the fever ended: true when cured (a vial, or a cure reaching the attributes), false when it ran out and the survivor died of it. */
DECLARE_MULTICAST_DELEGATE_TwoParams(FMAPlagueFeverEnded, ASurvivorCharacter*, bool /*bCured*/);
/** Server: a dead survivor is scheduled to rise in ReanimationDelaySeconds (map marker / sting hook). */
DECLARE_MULTICAST_DELEGATE_OneParam(FMAPlagueReanimationScheduled, ASurvivorCharacter*);
/** Server: the turned zombie stands at the corpse, gear in hand. Dress it from Info.Profile here (outfit/hair ids). */
DECLARE_MULTICAST_DELEGATE_TwoParams(FMAPlagueTurnedRisen, AMAZombieCharacter*, const FMAPlagueTurnedInfo& /*Info*/);
/** Server: the turned zombie was put down (or its gear rescued from a pool release): Info.Inventory now lies in the dropped list at the zombie's location. */
DECLARE_MULTICAST_DELEGATE_TwoParams(FMAPlagueTurnedDown, AMAZombieCharacter*, const FMAPlagueTurnedInfo& /*InfoAtDeath*/);

UCLASS()
class MAKEALIVE_API UMAPlagueReanimationSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMAPlagueReanimationSubsystem* Get(const UWorld* World) { return World ? World->GetSubsystem<UMAPlagueReanimationSubsystem>() : nullptr; }

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** The one cure's item id: the consumable (P106) calls TryUsePlagueCureVial with the used item's id; anything else is refused. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	static FName GetPlagueCureItemId() { return FName(TEXT("PlagueCureVial")); }

	/** Fever seconds left for an elapsed time (pure, clamps). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	static float FeverSecondsRemaining(float ElapsedSeconds, float DurationSeconds);

	/** MaxHealth drained by the fever at an elapsed time: linear from 0 to DrainShare of the fever-start cap (pure). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	static float FeverDrainedMaxHealth(float FeverStartMaxHealth, float ElapsedSeconds, float DurationSeconds, float DrainShare);

	// ---- Registration (authority; the periodic scan registers everyone anyway, these exist for the pawn hookups) --

	/** Authority: starts watching a survivor (binds its Infection-lethal and vital-changed hooks). Idempotent. True when newly registered. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Plague")
	bool RegisterSurvivor(ASurvivorCharacter* Survivor);

	/** Authority: stops watching a survivor (a cured/despawned pawn; the fever, if any, is ended and its drain put back). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Plague")
	void UnregisterSurvivor(ASurvivorCharacter* Survivor);

	// ---- The fever (authority) ------------------------------------------------------------------------------------

	/**
	 * Authority: Infection reached 100: the fever starts (180 s). No-op when already fevered or dead-scheduled.
	 * ASurvivorCharacter::HandleInfectionLethal calls this instead of dying (see the P107 report's hookup 1).
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Plague")
	bool StartPlagueFever(ASurvivorCharacter* Survivor);

	/**
	 * Authority, called by the item use (P106): only ItemId == PlagueCureVial cures. Puts the fever's drained
	 * MaxHealth back, clears Infection through the attribute set's ApplyPlagueCure(100) and ends the fever.
	 * Returns true when the vial worked (the caller then consumes the item); false on a client, a wrong id,
	 * or a survivor with nothing to cure.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Plague")
	bool TryUsePlagueCureVial(ASurvivorCharacter* Survivor, FName ItemId);

	/** True while the survivor is in the fever (server bookkeeping; the HUD on the listen host reads the same getters). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	bool HasPlagueFever(const ASurvivorCharacter* Survivor) const;

	/** Seconds of fever left for the HUD badge (0 when not fevered). Server-side state: no replication (see the header). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	float GetPlagueFeverSecondsRemaining(const ASurvivorCharacter* Survivor) const;

	// ---- Death and rising (authority) -----------------------------------------------------------------------------

	/**
	 * Authority, from the pawn's death path (DieFromVitals): the authoritative death cause. Fever and Bite
	 * schedule the rising (12 s, gear and profile snapshotted now); Other does nothing. Idempotent per survivor.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Plague")
	void NotifySurvivorDied(ASurvivorCharacter* Survivor, EMAPlagueDeathCause Cause);

	/**
	 * Authority, from the pawn's DieFromVitals (one line, see the P107 report): schedules the rising from the
	 * cause this subsystem observed (fever expiry, an infection-lethal death, or a bite-sized Infection jump)
	 * when the pawn does not name one itself. The periodic poll does the same job without the hookup.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Plague")
	void NotifySurvivorDiedInferred(ASurvivorCharacter* Survivor);

	/** Fired on the server at each fever edge (see the delegate comments). */
	FMAPlagueFeverChanged OnFeverChanged;
	FMAPlagueFeverEnded OnFeverEnded;
	FMAPlagueReanimationScheduled OnReanimationScheduled;
	FMAPlagueTurnedRisen OnTurnedRisen;
	FMAPlagueTurnedDown OnTurnedDown;

	// ---- Turned zombies and their gear (authority) ------------------------------------------------------------------

	/** True while Actor is a risen survivor carrying (or having carried) its gear under this subsystem. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	bool IsTurnedZombie(const AActor* Actor) const;

	/** The turned zombie's inherited profile + gear snapshot. False when Actor is not one of ours. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	bool GetTurnedInfo(const AActor* Actor, UPARAM(ref) FMAPlagueTurnedInfo& OutInfo) const;

	/** True while the turned zombie still carries its dead survivor's gear (not yet put down / rescued). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	bool IsCarryingGear(const AActor* Actor) const;

	/**
	 * The pool rule: a turned zombie may be recycled only once its gear is on the ground (put down, or
	 * rescued). False for a gear-carrying turned zombie; true for everything else. The pool/representation
	 * hookup checks this before ReleaseZombie (see the P107 report).
	 */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	bool CanRecycleTurnedZombie(const AActor* Actor) const;

	/**
	 * Authority: ReturnToPool + ReleaseZombie for a turned zombie whose gear is already dropped. Refuses
	 * (false) while it still carries gear, and for actors that are not ours.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Plague")
	bool ReleaseTurnedZombie(AMAZombieCharacter* Zombie);

	/** Gear lying on the ground right now (put-down turned zombies, rescued gear), oldest first. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	void GetDroppedGear(UPARAM(ref) TArray<FMAPlagueDroppedGear>& OutDrops) const { OutDrops = DroppedGear; }

	/**
	 * Authority: hands drop Index's stacks to Destination (the looter's inventory, through its own AddItem,
	 * which itself requires the destination's authority) and removes the drop. The loot interaction's hookup
	 * calls this when a survivor searches a put-down turned zombie. False when the index or destination is bad.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Plague")
	bool ClaimDroppedGear(int32 DropIndex, class UMAInventoryComponent* Destination);

	/** One line with every fever, pending rising, turned zombie and drop, for logs. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Plague")
	FString DescribePlague() const;

	// ---- Tuning (the plan's numbers; one place) ---------------------------------------------------------------------

	/** Fever length at Infection 100 (s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Fever", meta = (ClampMin = "1", Units = "s"))
	float FeverDurationSeconds = 180.f;

	/** Fever steps: the drain and the cough clock advance this often (the survivor's vitals step, 0.25 s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Fever", meta = (ClampMin = "0.05", Units = "s"))
	float FeverStepSeconds = 0.25f;

	/** Share of the fever-start MaxHealth the cap drains to 0 over the countdown (0.9: the cap floors at 10% of where the fever found it). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Fever", meta = (ClampMin = "0", ClampMax = "1"))
	float FeverMaxHealthDrainShare = 0.9f;

	/** Between coughs (s): a Custom acoustic event at the survivor, every time. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Fever", meta = (ClampMin = "0.1", Units = "s"))
	float CoughIntervalSeconds = 25.f;

	/** How far a cough carries (m): a room and a bit of street, between a walk (6 m) and a melee hit (16 m). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Fever", meta = (ClampMin = "0.1", Units = "m"))
	float CoughRadiusMeters = 12.f;

	/** A cough's loudness at its origin on the acoustic bus (0..1+). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Fever", meta = (ClampMin = "0"))
	float CoughPeakEnergy = 0.7f;

	/** Seconds between the collapse and the rising. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Rising", meta = (ClampMin = "0", Units = "s"))
	float ReanimationDelaySeconds = 12.f;

	/** How often the scan looks for new survivors and polled deaths (s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Rising", meta = (ClampMin = "0.05", Units = "s"))
	float ScanIntervalSeconds = 0.5f;

	/** A one-change Infection jump at or over this counts as a bite (the P104 bite dose is 25; bile is 10, the slow rise is ~0.01 a step). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Rising", meta = (ClampMin = "0"))
	float BiteInfectionJumpThreshold = 15.f;

	/** First deterministic turned-zombie pool index; each rising takes the next: death order on the server decides the variant. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Rising")
	int32 TurnedZombieIndexBase = 100000;

	/** The archetype every turned zombie rises as (a Shambler: who they were matters, what they are now is plain). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Plague|Rising")
	EMAZombieClass TurnedArchetype = EMAZombieClass::Shambler;

private:
	struct FSurvivorRecord
	{
		TWeakObjectPtr<ASurvivorCharacter> Survivor;
		FDelegateHandle InfectionHandle;
		FDelegateHandle VitalHandle;
		bool bHasFever = false;
		float FeverElapsedSeconds = 0.f;
		float FeverStepAccum = 0.f;
		float FeverStartMaxHealth = 0.f;
		float FeverDrainedMaxHealth = 0.f;
		float NextCoughInSeconds = 0.f;
		int32 LastWholeSecondRemaining = -1;
		bool bSawBite = false;
		bool bDiedOfFever = false;
		bool bDeathHandled = false;
		bool bReanimationScheduled = false;
	};

	struct FPendingRising
	{
		FMAPlagueTurnedInfo Info;
		double DueTimeSeconds = 0.0;
		bool bLoggedPoolMiss = false;
		bool bLoggedPoolEmpty = false;
	};

	struct FTurnedRecord
	{
		TWeakObjectPtr<AMAZombieCharacter> Zombie;
		FMassEntityHandle Entity;
		FMAPlagueTurnedInfo Info;
		bool bGearDropped = false;
	};

	bool IsServerWorld() const;
	FSurvivorRecord* FindRecord(ASurvivorCharacter* Survivor);
	const FSurvivorRecord* FindRecord(const ASurvivorCharacter* Survivor) const;
	FTurnedRecord* FindTurned(const AActor* Actor);
	const FTurnedRecord* FindTurned(const AActor* Actor) const;

	UMASurvivorAttributeSet* FindAttributes(ASurvivorCharacter* Survivor) const;
	UAbilitySystemComponent* FindAbilities(ASurvivorCharacter* Survivor) const;
	bool AddToAttribute(ASurvivorCharacter* Survivor, const FGameplayAttribute& Attribute, float Delta);

	/** Authority: ends a fever (drain back when bCured), broadcasts OnFeverChanged(0) + OnFeverEnded. */
	void EndFever(FSurvivorRecord& Record, bool bCured);
	/** Authority: one 0.25 s fever step (drain, cough, expiry). */
	void StepFever(FSurvivorRecord& Record, float StepSeconds);
	/** Authority: snapshots profile + inventory + corpse transform and queues the rising. Idempotent via the record flag. */
	bool ScheduleReanimation(FSurvivorRecord& Record, EMAPlagueDeathCause Cause);
	/** The cause this subsystem observed for a death (fever, infection-lethal, or a bite-sized Infection jump). */
	EMAPlagueDeathCause InferDeathCause(const FSurvivorRecord& Record) const;
	/** Authority: the 12 s are up: acquire + activate the turned zombie, or keep the gear safe (retry, or a ground drop when the actor is unusable). */
	/** True when the pending entry is consumed (risen, or gear dropped at the corpse); false while waiting on the pool (retry in 1 s). */
	bool RisePending(FPendingRising& Pending);
	/** Authority: moves a turned record's gear into the dropped list at Location (put-down and pool rescue share this). */
	void DropTurnedGear(FTurnedRecord& Record, const FVector& Location);

	void HandleInfectionLethal(TWeakObjectPtr<ASurvivorCharacter> Survivor);
	void HandleVitalChanged(TWeakObjectPtr<ASurvivorCharacter> Survivor, const FGameplayAttribute& Attribute, float OldValue, float NewValue);

	UFUNCTION()
	void HandleTurnedZombieDied(AMAZombieCharacter* Zombie);
	void HandlePoolZombieReleased(AActor* Actor);

	void BindToPoolIfNeeded(UWorld* World);
	void ScanSurvivors(UWorld* World);
	UMAZombieRepresentationProcessor* FindRepresentation();
	/** Re-binds each turned record to the actor the representation processor currently gives its entity (or clears it after a demotion). */
	void SyncTurnedActorBindings();

	TArray<FSurvivorRecord> Records;
	TArray<FPendingRising> PendingRising;
	TArray<FTurnedRecord> Turned;
	TArray<FMAPlagueDroppedGear> DroppedGear;

	TWeakObjectPtr<class UMAZombiePoolSubsystem> BoundPool;
	TWeakObjectPtr<UMAZombieRepresentationProcessor> Representation;
	FDelegateHandle PoolReleasedHandle;
	double NextScanTime = 0.0;
	int32 NextTurnedZombieIndex = 0;
};
