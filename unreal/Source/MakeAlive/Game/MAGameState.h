#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameStateBase.h"
#include "Items/MAInventoryComponent.h" // FMAInventoryItem, in FMADeathBackpack below
#include "MAGameState.generated.h"

class ASurvivorCharacter;
class AMAZombieCharacter;
class UMAPlagueReanimationSubsystem;
class UDiceWardrobe;

/** P110: why a survivor died, for the memorial (the wipe summary) and the TAB card. SPECS 2.1: the dead stay dead. */
UENUM(BlueprintType)
enum class EMASurvivorDeathCause : uint8
{
	Unknown,
	Fall,
	BledOut,
	Infection,
	Fever,
	Bite,
	Killed,
};

/** P110: one permanently fallen survivor: who, of what, when and where. Replicated so every machine (the TAB wheel,
 *  the wipe summary) agrees; the survivor stays in Community (indices there are load-bearing elsewhere), and the
 *  living roster is Community minus these records. CauseText is a short line ("bled out"), never a personal name
 *  (SPECS 2.10). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAFallenSurvivor
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Permadeath")
	TObjectPtr<ASurvivorCharacter> Survivor;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Permadeath")
	EMASurvivorDeathCause Cause = EMASurvivorDeathCause::Unknown;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Permadeath")
	FString CauseText;

	/** World time (s) when the death was marked on the server. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Permadeath")
	float DeathTimeSeconds = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Permadeath")
	FVector Location = FVector::ZeroVector;

	/** True when the plague subsystem (P107) took this body to rise: its gear went with it, so no backpack drops. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Permadeath")
	bool bReanimated = false;
};

/** P110: a fallen survivor's pack on the ground (only when P107 did not take the body). The record is the loot
 *  truth; the cube marker spawned with it is only a visible place-holder until P112's pickup actor adopts it. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMADeathBackpack
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Permadeath")
	TObjectPtr<ASurvivorCharacter> Owner;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Permadeath")
	TArray<FMAInventoryItem> Items;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Permadeath")
	FVector Location = FVector::ZeroVector;
};

/** P110: a survivor was marked dead for good. Fired on the server when marked and on clients as the record
 *  replicates. This is the low-sting / save-on-death hook: bind here when a sting asset (and P119's save) lands. */
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnSurvivorFallen, ASurvivorCharacter*, EMASurvivorDeathCause);

/** P110: the last living survivor fell: the community is wiped (SPECS 2.2). */
DECLARE_MULTICAST_DELEGATE(FOnCommunityWiped);

/**
 * Replicated match state for the street (S125): holds the shared survivor community
 * and caches a single transient UDiceWardrobe per machine.
 *
 * P110 additions: permadeath bookkeeping. The server scans the community (the pawn's own
 * death paths stay untouched: Health 0 or the death ragdoll is the signal, seen-alive first)
 * and permanently marks the fallen in the replicated Fallen list, with an inferred cause, a
 * backpack drop unless the plague subsystem schedules the rising, the run counters (zombies
 * killed, containers searched, time survived) and the community-wiped flag. Clients only
 * observe: the TAB wheel crosses the fallen out, the controller hands possession on, and the
 * HUD shows the wipe summary.
 */
UCLASS()
class MAKEALIVE_API AMAGameState : public AGameStateBase
{
	GENERATED_BODY()

public:
	AMAGameState();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

	/** Registers a spawned survivor in the replicated community (authority). */
	void RegisterSurvivor(ASurvivorCharacter* Survivor);

	const TArray<TObjectPtr<ASurvivorCharacter>>& GetCommunity() const { return Community; }

	DECLARE_MULTICAST_DELEGATE(FOnCommunityUpdated);
	FOnCommunityUpdated OnCommunityUpdated;

	/** P110: fired when a survivor is marked fallen (both machines, see the delegate comment). */
	FOnSurvivorFallen OnSurvivorFallen;
	/** P110: fired once, when the last living survivor falls. */
	FOnCommunityWiped OnCommunityWiped;

	/** Returns the shared wardrobe, loading it once per game state if available. */
	UDiceWardrobe* GetOrLoadWardrobe();

	// ---- P110: permadeath -------------------------------------------------------------------------------------------

	/**
	 * Authority: permanently marks a survivor dead (idempotent): the fallen record, the backpack
	 * drop unless P107 scheduled the rising, and the wipe check. The pawn death paths call this
	 * with the exact cause when their hookup lands (see the P110 report); until then the server
	 * scan below calls it with the inferred cause.
	 */
	void NotifySurvivorDied(ASurvivorCharacter* Survivor, EMASurvivorDeathCause Cause, const FString& CauseText);

	bool IsSurvivorDead(const ASurvivorCharacter* Survivor) const;
	/** In the community and not fallen. */
	bool IsLiving(const ASurvivorCharacter* Survivor) const;
	int32 LivingCount() const;

	/** The next survivor after From (community order, wrapping) who lives and no player holds; null when none. */
	ASurvivorCharacter* FindNextLiving(const ASurvivorCharacter* From) const;

	const FMAFallenSurvivor* FindFallen(const ASurvivorCharacter* Survivor) const;
	const TArray<FMAFallenSurvivor>& GetFallen() const { return Fallen; }
	const TArray<FMADeathBackpack>& GetDeathBackpacks() const { return DeathBackpacks; }

	bool IsCommunityWiped() const { return bCommunityWiped; }
	int32 GetZombiesKilled() const { return ZombiesKilled; }
	int32 GetContainersSearched() const { return ContainersSearched; }

	/** Seconds from the first survivor's registration to now, or to the wipe once it happened. */
	float GetTimeSurvivedSeconds() const;

	/** P119 names the slot in play here; until the save subsystem lands this is the slot the wipe clears. */
	void SetActiveSaveSlot(FName Slot) { ActiveSaveSlot = Slot; }
	/** Deletes the active save slot file (Saved/SaveGames/<slot>.sav, P119's naming) if there is one. True when deleted. */
	bool ClearActiveSaveSlot();

private:
	/** Authority scan (every ScanIntervalSeconds): deaths, zombie-death bindings, container count. */
	void ScanWorld();
	/** The cause the pawn's own state gives away (fever, infection at 100, bleeding, a P107 rising): see NotifySurvivorDied. */
	EMASurvivorDeathCause InferDeathCause(const ASurvivorCharacter* Survivor, FString& OutCauseText) const;
	void CheckCommunityWipe();
	void SpawnBackpackMarker(const FVector& Location);
	/** Binds the plague subsystem's rising notice (which bodies it took), once it exists. */
	void BindPlagueIfNeeded();
	void HandleReanimationScheduled(ASurvivorCharacter* Survivor);

	UFUNCTION()
	void HandleZombieDied(AMAZombieCharacter* Zombie);

	UPROPERTY(ReplicatedUsing = OnRep_Community)
	TArray<TObjectPtr<ASurvivorCharacter>> Community;

	UFUNCTION()
	void OnRep_Community();

	/** P110: every survivor marked dead for good, in the order they fell. */
	UPROPERTY(ReplicatedUsing = OnRep_Fallen)
	TArray<FMAFallenSurvivor> Fallen;

	UFUNCTION()
	void OnRep_Fallen();

	/** P110: the packs that dropped with the fallen (never for a body P107 took). */
	UPROPERTY(ReplicatedUsing = OnRep_Backpacks)
	TArray<FMADeathBackpack> DeathBackpacks;

	UFUNCTION()
	void OnRep_Backpacks();

	/** P110: every registered survivor has fallen (SPECS 2.2: game lost). */
	UPROPERTY(ReplicatedUsing = OnRep_Wiped)
	bool bCommunityWiped = false;

	UFUNCTION()
	void OnRep_Wiped();

	/** P110 counters (replicated plain; the HUD polls them like the vitals). */
	UPROPERTY(Replicated)
	int32 ZombiesKilled = 0;

	UPROPERTY(Replicated)
	int32 ContainersSearched = 0;

	/** World time (s) of the first registration; -1 until then. */
	UPROPERTY(Replicated)
	float RunStartTimeSeconds = -1.f;

	/** The server's elapsed run time frozen at the wipe. */
	UPROPERTY(Replicated)
	float WipeTimeSurvivedSeconds = 0.f;

	UPROPERTY(Transient)
	TObjectPtr<UDiceWardrobe> SharedWardrobe;

	bool bWardrobeAttempted = false;
	bool bWardrobeLoaded = false;

	/** Seconds of server scan cadence: the vitals step's pace (0.25 s). */
	float UntilScan = 0.f;
	/** Survivors seen alive by the scan: a death counts only after this, so a spawn's unseeded Health never kills. */
	TSet<TWeakObjectPtr<ASurvivorCharacter>> SeenAlive;
	/** Bodies the plague subsystem scheduled to rise (its gear went with them: no backpack drop). */
	TSet<TWeakObjectPtr<ASurvivorCharacter>> ReanimationTaken;
	TWeakObjectPtr<UMAPlagueReanimationSubsystem> BoundPlague;
	/** Fallen records already announced through OnRep on this machine. */
	int32 SeenFallenOnRep = 0;
	/** The save slot a wipe clears (P119 will own the naming; Saved/SaveGames/<slot>.sav). */
	FName ActiveSaveSlot = FName(TEXT("MakeAlive_Slot_1"));
};
