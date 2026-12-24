#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemInterface.h"
#include "City/Interactables/ClimbRoute.h" // P355: IMATraverser
#include "Interaction/MAInteractable.h"
#include "Survivor/Creation/Dice.h"
#include "GameFramework/Character.h"
#include "NightGunsEvents.h" // W004: HandleGunEvent's FNightGunEvent parameter
#include "Combat/MASurvivorGrappleComponent.h" // W007: HandleGrappleEndedForStress's EMAGrappleBreakReason parameter
#include "Survivor/Character/MASurvivorGait.h"
#include "Survivor/Condition/MASurvivorStressComponent.h" // W007 (P217): the stress component this pawn carries
#include "MASurvivorCharacter.generated.h"

class ALootContainer;
class AMALightingRig; // W007: the street lighting rig, cached for the darkness feed
class UAbilitySystemComponent;
class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class UMAFootstepComponent;
class UMAInteractionComponent;
class UMAInventoryComponent;
class UMAMeleeCombatComponent;
class UMARagdollComponent;
class UMASurvivorCameraComponent;
class UMASurvivorAttributeSet;
class UMASurvivorSkillsComponent;
class UMAWeaponData;
class UMeshComponent;
class UPoseableMeshComponent;
class USkeletalMeshComponent;
struct FInputActionValue;
struct FMATraversalResult;

/** P028: a hard landing (>= 8.5 m/s), on the server and every client. Damage is what the server took off Health. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAHardLandingSignature, float, ImpactSpeedCmS, float, Damage, bool, bLethal);

/** P105: Stamina reached 0 (true) or the Exhausted spell ended (false), on every machine. The HUD's vignette pulse and the panting sound bind here. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAExhaustedChangedSignature, bool, bExhausted);

/**
 * Unified, replicated survivor pawn (S125): replaces AWalker + ACompanion + UGroupPlay look-swapping.
 * Carries GAS attributes, replicated inventory, MetaHuman appearance (with standard-mesh fallback),
 * third-person SOD2 shoulder camera, fire-escape climbing, and server-validated container looting.
 */
UCLASS()
class MAKEALIVE_API ASurvivorCharacter : public ACharacter, public IAbilitySystemInterface, public IMATraverser, public IMAInteractable
{
	GENERATED_BODY()

public:
	ASurvivorCharacter();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void PawnClientRestart() override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void UnPossessed() override;
	virtual void OnRep_Controller() override;
	virtual void OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	virtual void OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	/** P028: server-authoritative fall damage, landing stagger and the lethal fall (see ApplyFallDamage). */
	virtual void Landed(const FHitResult& Hit) override;

	virtual UAbilitySystemComponent* GetAbilitySystemComponent() const override { return AbilitySystem; }

	/** Assigns the rolled profile on authority, seeds GAS attributes, and applies MetaHuman/fallback appearance. */
	void SetSurvivorProfile(const FRolledSurvivor& InProfile);

	/** MA.Clothes changed: the look is made again from the profile (P006). */
	void ReapplyAppearance() { if (bHasProfile && HasActorBegunPlay()) ApplyAppearance(); }
	const FRolledSurvivor& GetProfile() const { return Profile; }
	bool HasProfile() const { return bHasProfile; }
	/**
	 * W006 (P216): this survivor's rolled persona, stored on the replicated profile at roll time (the skill
	 * stars already carry its nudges, clamped with the traits'). For P217's stress and the voices (P218).
	 */
	const FMAPersonaRoll& GetPersona() const { return Profile.Persona; }
	/** W006 (P216): the base persona id ("f1" .. "m10"), NAME_None when nobody rolled one for this survivor. */
	FName GetPersonaId() const { return Profile.Persona.BasePersonaId; }
	UMAInventoryComponent* GetInventory() const { return Inventory; }
	UMAInteractionComponent* GetInteraction() const { return Interaction; }
	UMASurvivorAttributeSet* GetAttributes() const { return Attributes; }
	UMAMeleeCombatComponent* GetMelee() const { return Melee; }
	UMASurvivorGrappleComponent* GetGrapple() const { return Grapple; }
	/** W004 (P108): the four core skills (Cardio/Wits/Fighting/Shooting, replicated stars and XP). */
	UMASurvivorSkillsComponent* GetSkills() const { return Skills; }
	/**
	 * W007 (P217): this survivor's persona-driven stress (replicated stress, peak reactions, mantra hook).
	 * Created in the constructor beside Skills and initialised from the profile in SetSurvivorProfile;
	 * the HUD polls it and TickGunSkillMultipliers/TickStamina read its multipliers.
	 */
	UMASurvivorStressComponent* GetStressComponent() const { return Stress; }
	/**
	 * W004 (P109): the summed modifiers of this survivor's 2 rolled traits, cached from the profile at spawn
	 * (and on replication). The systems compose these once with the P108 skill getters at their own sites:
	 * stamina costs, melee power, recoil, reload, sway, crouch noise, search speed. Defaults are all 1
	 * (no change) until a profile arrives.
	 */
	const FMASurvivorTraitModifiers& GetTraitModifiers() const { return TraitModifiers; }
	/**
	 * W001: puts a melee weapon in hand through the combat component (the mesh may be null: the procedural arc
	 * swings). The component applies it on the authority only, so inventory calls this on the server.
	 */
	void EquipMeleeWeapon(const UMAWeaponData* Weapon, UMeshComponent* WeaponMesh = nullptr);
	AActor* GetLookActor() const { return Look; }
	/** P364: the local camera; AddKick on it for recoil. */
	UMASurvivorCameraComponent* GetSurvivorCamera() const { return CameraRig; }

	// ---- P362: gaits ----------------------------------------------------------------------------------------------

	/**
	 * How this survivor moves, or would if it moved now: crouched is Sneak, else by the speed it may go (so aiming and a
	 * stagger read as Walk, and a sprint with no breath left as Run). GetVelocity() says whether it moves at all.
	 */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gait")
	EMASurvivorGait GetGait() const;
	/** The ground speed of a gait, cm/s: what MaxWalkSpeed (Sneak: MaxWalkSpeedCrouched) is set to for it. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gait")
	static float SpeedOf(EMASurvivorGait Gait);
	/** Walk instead of run while neither crouched nor sprinting (Caps Lock turns it for the player). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Gait")
	void SetWalking(bool bWalk);
	const UMASurvivorGaitSet* GetGaitSet() const { return GaitSet; }

	// ---- P372: weapons drawn and put away ---------------------------------------------------------------------------

	/** A weapon in the hands: a melee weapon, or the gun out of its place on the body. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Weapon")
	bool IsWeaponDrawn() const;
	/** Draws what was in the hands last (at first the gun), or puts away whatever is there. The player's H, and the companions' brain. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Weapon")
	void SetWeaponDrawn(bool bDraw);

	/** What the hand-over (TAB) takes from one survivor to the next: how the player was moving. */
	struct FMAGaitKeys { bool bSneak = false, bWalk = false, bSprint = false; };
	FMAGaitKeys GetGaitKeys() const { return { IsCrouched(), bWalking, bSprinting }; }
	void TakeGaitKeys(const FMAGaitKeys& Keys);

	/** T: first person and third person (UMASurvivorCameraComponent). */
	void ToggleView();
	/** The movement keys, X right and Y forward: walking, or climbing when on a fire escape. */
	void Push(const FVector2D& Wish);
	/** On a route, or going over a sill: something else moves the body. */
	bool IsClimbing() const { return Route != nullptr || bRemoteClimbing || VaultTime >= 0.f; }
	// P355: the city's ways through (IMATraverser)
	virtual bool IsTraversing() const override { return IsClimbing(); }
	virtual bool ClimbOn(AClimbRoute& OnRoute, bool bFromTop) override;
	// P355: "Talk", offered by a survivor no player holds (IMAInteractable)
	virtual void GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Out) const override;
	virtual bool ExecuteInteraction(APawn& User, FName Verb, int32 Index) override;
	virtual bool GoThrough(AMABreakableWindowActor& Window, const FVector& Apex, const FVector& Landing) override;
	/** For the check and picture runs: how far the camera is from the eyes (cm), and whether the body is on. */
	float CameraDistance() const;
	bool Wearing() const;
	bool Dressed() const;
	FVector FootPlace() const;
	/** The camera is in the head, so it is not drawn for you. */
	bool InOwnHead() const;
	/** After a switch of survivor: the camera is where the new one's eyes are, with no gliding there. */
	void SettleView();

	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Head;

	// ---- P028: falls and ledges -----------------------------------------------------------------------------------

	/** Fired on every machine when a landing was hard enough to hurt (>= SafeLandingSpeed): hook the thud sound and the camera shake here. */
	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Fall")
	FMAHardLandingSignature OnHardLanding;

	/** W002: the injury that stays after the Health is gone: the attribute set's Trauma (P104), the one source. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Fall")
	float GetTrauma() const;
	/** Slowed by the last hard landing (replicated). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Fall")
	bool IsStaggered() const { return bStaggered; }
	UMARagdollComponent* GetRagdoll() const { return Ragdoll; }

	/** Below this landing speed (cm/s) nothing happens: stairs, steps and normal jumps (JumpZ 700 lands at about 7 m/s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0", Units = "cm/s"))
	float SafeLandingSpeed = 850.f;
	/** Landing faster than this (cm/s) is a lethal fall: Health to 0 and the ragdoll. Damage between the two is quadratic: MaxHealth * t^2. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "1", Units = "cm/s"))
	float LethalLandingSpeed = 1650.f;
	/** The thud's hearing range (cm): 18 m. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0", Units = "cm"))
	float LandingNoiseRange = 1800.f;
	/** Stagger lasts this long (s) at the safe limit and StaggerMaxSeconds at the lethal one. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0", Units = "s"))
	float StaggerMinSeconds = 0.8f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0", Units = "s"))
	float StaggerMaxSeconds = 2.5f;
	/** Ground speed while staggered, as a share of the usual. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Fall", meta = (ClampMin = "0.05", ClampMax = "1"))
	float StaggerSpeedScale = 0.4f;

	/** The pure numbers of a landing: 0 below SafeLandingSpeed, then MaxHealth * t^2 with t from 0 (safe) to 1 (lethal speed). Deterministic, no side effects. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Fall")
	float FallDamageForSpeed(float ImpactSpeedCmS, float MaxHealth) const;

	/**
	 * Looks ahead (Direction, or the way the body faces when zero) for a 60 to 125 cm obstacle: a thin barrier to
	 * vault, a solid ledge to mantle. Result is ready for Phase 3 MotionWarping. Pure query, safe on any machine.
	 */
	bool ProbeTraversal(FMATraversalResult& Out, const FVector& Direction = FVector::ZeroVector) const;

	// ---- W002: P104 vitals in the survivor -----------------------------------------------------------------------------------

	/** Seconds between the server's AdvanceVitals ticks (bleeding, infection, fatigue): about every 0.25 s. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Vitals", meta = (ClampMin = "0.05", Units = "s"))
	float VitalsTickSeconds = 0.25f;

	/**
	 * W006 (P107 hookup 4): use a PlagueCureVial from this survivor's pack (there is no item-use function yet;
	 * this is the entry the consumable work, P106/P111, calls). Authority only, and the vial must be in the
	 * inventory. True when the plague subsystem cured (fever ended, cap restored, Infection 0): the caller
	 * spends the item only then. Spending needs an inventory remove API, which does not exist until P111.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	bool TryUsePlagueCureVial(FName ItemId);

	// ---- P105: stamina exertion and the Exhausted state ------------------------------------------------------------

	/** Fired on every machine when Exhausted begins (true) and ends (false): panting sound and vignette pulse hook here. */
	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Stamina")
	FMAExhaustedChangedSignature OnExhaustedChanged;

	/**
	 * The Exhausted flag (replicated, State.Exhausted): true for ExhaustedSeconds after Stamina reaches 0. Sprint is
	 * blocked and melee swings run at ExhaustedSwingSpeedScale while it holds. The zombie grapple (P060) reads this.
	 */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stamina")
	bool IsExhausted() const { return bExhausted; }

	/**
	 * Authority: spends a burst of Stamina (a swing, a shove, a vault when traversal lands). All or nothing: returns
	 * false and spends nothing when less than Amount is left. Any spend pauses the regen for StaminaRegenPauseSeconds,
	 * and reaching exactly 0 starts Exhausted.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Stamina")
	bool SpendStamina(float Amount);

	/**
	 * Authority: drains up to Amount of Stamina for a continuous effort (sprinting, climbing, holding breath, swimming),
	 * taking only what is left. Returns what was actually drained. Pauses the regen like SpendStamina.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Stamina")
	float DrainStamina(float Amount);

	/**
	 * Hook for the scope layer (MakeAliveScope / the guns): call with true while the survivor holds a steady scoped
	 * breath. Drains SteadyScopeBreathStaminaPerSecond on the authority. There is no breath input yet, so nothing calls
	 * this in game today.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Stamina")
	void SetSteadyScopeBreathing(bool bBreathing);

	/**
	 * Hook for P134 deep water: call with true while swimming deep. Drains DeepSwimmingStaminaPerSecond; P134's
	 * tread / swim / fast tiers can call DrainStamina directly instead when it lands.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Stamina")
	void SetDeepSwimming(bool bInDeepSwimming);

	/** Stamina per second while actually moving at sprint speed. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stamina", meta = (ClampMin = "0"))
	float SprintStaminaPerSecond = 11.f;
	/** Stamina per second while moving along a climb route (the fast ladder climb; there is no slower climb speed). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stamina", meta = (ClampMin = "0"))
	float LadderClimbStaminaPerSecond = 8.f;
	/** Stamina per second while holding a steady scoped breath (SetSteadyScopeBreathing). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stamina", meta = (ClampMin = "0"))
	float SteadyScopeBreathStaminaPerSecond = 10.f;
	/** Stamina per second while deep swimming (SetDeepSwimming): P134's swimming tier. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stamina", meta = (ClampMin = "0"))
	float DeepSwimmingStaminaPerSecond = 7.5f;
	/** Stamina one vault costs (GoThrough). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stamina", meta = (ClampMin = "0"))
	float VaultStaminaCost = 10.f;
	/** Seconds the regen holds off after any spend. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stamina", meta = (ClampMin = "0", Units = "s"))
	float StaminaRegenPauseSeconds = 1.1f;
	/** Stamina the regen returns per second once the pause is over, up to the current (Fatigue) cap. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stamina", meta = (ClampMin = "0"))
	float StaminaRegenPerSecond = 22.f;
	/** How long Exhausted lasts when Stamina reaches 0 (a fresh reach to 0 restarts the clock). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stamina", meta = (ClampMin = "0", Units = "s"))
	float ExhaustedSeconds = 2.8f;
	/** Melee swing speed (and montage play rate) while Exhausted, as a share of the usual. Read by the melee component. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stamina", meta = (ClampMin = "0.05", ClampMax = "1"))
	float ExhaustedSwingSpeedScale = 0.6f;

private:
	friend class UMALootProbeSubsystem; // P325: presses E in the loot check
	friend class UMASurvivorCameraComponent; // P364: hides what the camera is inside
	void StartFocus();
	void StopFocus();
	void ApplyAppearance();
	void ApplyStandardFallback();
	void ApplyMoves();
	void DressHands();
	void HideOwnHead(bool bHide);
	void SyncNightGunsAppearance();
	void HandlePossessionLost();

	void TickClimb(float DeltaSeconds);
	/** Still, without collision: something else moves the body now. */
	void HoldForMove();
	void StartClimb(AClimbRoute* OnRoute, bool bFromTop);
	/** The move over a sill, on the machine that moves this body (TickClimb runs it). */
	void StartVault(const FVector& Apex, const FVector& Landing);
	/** Server: cut on the shards left in a frame. */
	UFUNCTION()
	void HandleVaultCut(AMABreakableWindowActor* Window, AActor* Vaulter, float Severity);
	void LetGo(const FVector& Feet);

	void Move(const FInputActionValue& Value);
	void LookInput(const FInputActionValue& Value);
	void StartSprint();
	void StopSprint();
	void ToggleWalk();
	void StartCrouch();
	void StopCrouch();
	void OpenOptions();
	/** E: what UMAInteractionComponent has in focus, or a struggle tap while grappled. */
	void Use();
	// W003 (P060): Space taps the struggle while grappled, and jumps otherwise (Use's E does the same tap).
	void JumpOrStruggle();
	// W001: melee input. Light only swings with a weapon in hand (so the guns keep the left mouse otherwise),
	// the shove needs none, and V cycles the melee weapons (bare hands again after the last).
	void LightAttack();
	void Shove();
	void CycleMeleeWeapon();
	void ToggleWeapon() { SetWeaponDrawn(!IsWeaponDrawn()); }
	/** P372: the player's sights slow the walk, and keys held through a hand-over are let go when the hand lets go. */
	void TickPlayerGait(const class APlayerController& Player);
	/** W002 (local pawn): one held weapon. A melee weapon out holsters the gun; a just-drawn gun (slot/wheel) puts the melee weapon away. */
	void TickHeldWeapon();
	/** Authority: equips MeleeWeaponIds[Index] (Index below 0: bare hands). A missing weapon asset equips bare hands. */
	void EquipMeleeByIndex(int32 Index);
	void ApplyGroundSpeed();

	/** Server: the whole landing rule for one impact speed (cm/s, downward positive). */
	void ApplyFallDamage(float ImpactSpeedCmS);
	void EndStagger();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_HardLanding(float ImpactSpeedCmS, float Damage, bool bLethal);

	UFUNCTION()
	void OnRep_Staggered();

	// ---- P105 internals (authority spends; the replicated flags drive the clients) ----------------------------------

	/** Authority per tick: the continuous drains (sprint, climb, breath, swim) and the delayed regen. */
	void TickStamina(float DeltaSeconds);

	// ---- W004 internals (P108 skills + P109 traits) ------------------------------------------------------------------

	/** Re-reads the summed trait modifiers from Profile (spawn on the authority, OnRep_Profile on clients). */
	void RefreshTraitModifiers();
	/** Authority, at spawn between the attributes seed and the skills init: traits' MaxHealth/MaxStamina points on the GAS caps (and current values). */
	void ApplyTraitCaps();
	/** Local pawn per tick: pushes the composed Shooting multipliers (skills x traits) into the NightGuns component. */
	void TickGunSkillMultipliers();
	/** Per tick: scales this pawn's footstep component's crouch radius by Wits x traits, when it has one. */
	void TickCrouchNoise();
	/** W004: a NightGuns Impact by this survivor: Shooting XP, a headshot when the bone is the zombie's Head zone. */
	UFUNCTION()
	void HandleGunEvent(const FNightGunEvent& Event);

	// ---- W007 internals (P217 stress hookups) ---------------------------------------------------------------------

	/** Authority, on the TickVitals cadence: darkness (the lighting rig's night amount) and the nearest living zombie feed AdvanceStress, with the near-miss event under 1 m. */
	void TickStress(float DeltaSeconds);
	/** W007: 0 in daylight to 1 at night (AMALightingRig::GetNightAmount, cached on first read); 0 without a rig. */
	float Darkness01();
	/** W007 (P217 hookup 2): the survivor grapple ended: a landed neck bite (ApplyBite already applied zombie-side) feeds NotifyBite on the authority. */
	UFUNCTION()
	void HandleGrappleEndedForStress(AActor* Grappler, EMAGrappleBreakReason Reason, bool bBiteLanded);
	/** W007: the stress component's peak voice hook (mantra first, then the defence's bark): logged until the P218 voice banks land. */
	void HandleStressVoiceLine(FName VoiceBankId, FName LineId, EMAPersonaDefence Defence, FText Mantra);

	// ---- W002 internals (P104 into the survivor) ----------------------------------------------------------------------------

	/** Authority: AdvanceVitals about every VitalsTickSeconds, with the exertion of what the body is doing. */
	void TickVitals(float DeltaSeconds);
	/** 0 at rest to about 1 sprinting or fighting flat out, fed to AdvanceVitals. */
	float VitalExertion() const;
	/** P104's drip: the blood-trail hook (none on the survivor yet) and bleeding out. */
	void HandleBleedDrip(float HealthLost);
	/** P104/W006: Infection reached 100: starts the plague fever (P107); the death path only if no fever starts. */
	void HandleInfectionLethal();
	/** Authority death by fall, bleeding or infection. Cause is logged when given (the fall logs its speed itself). */
	void DieFromVitals(const TCHAR* Cause);
	/** Any spend ends here: the regen pause restarts, and 0 Stamina starts (or restarts) Exhausted. */
	void NoteStaminaSpent();
	void EnterExhausted();
	void EndExhausted();
	/** The State.Exhausted actor tag, and the loose gameplay tag of the same name. */
	void RefreshExhaustedTag();

	UFUNCTION() void OnRep_Exhausted();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_ExhaustedChanged(bool bNowExhausted);

	UFUNCTION(Server, Reliable)
	void Server_SetSteadyScopeBreathing(bool bBreathing);

	UFUNCTION(Server, Reliable)
	void Server_SetDeepSwimming(bool bInDeepSwimming);

	/** P325: a container this survivor scavenged opened (the Wits XP of the search). */
	void HandleScavengeDone(ALootContainer* Container, AActor* Interactor);
	FDelegateHandle ScavengeDoneHandle;

	/** W001: a client's melee cycle, decided here (the index is the client's own pawn's, clamped in EquipMeleeByIndex). */
	UFUNCTION(Server, Reliable)
	void Server_EquipMeleeByIndex(int32 Index);

	/** A remote player's climb, ordered by the server: their machine moves them. */
	UFUNCTION(Client, Reliable)
	void Client_StartClimb(AClimbRoute* OnRoute, bool bFromTop);
	UFUNCTION(Client, Reliable)
	void Client_StartVault(const FVector_NetQuantize10& Apex, const FVector_NetQuantize10& Landing);

	UFUNCTION(Server, Unreliable)
	void Server_UpdateClimb(const FVector& NewLocation);

	UFUNCTION(Server, Reliable)
	void Server_StopClimb(const FVector& Feet);

	UFUNCTION()
	void OnRep_Profile();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Abilities", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UAbilitySystemComponent> AbilitySystem;

	UPROPERTY()
	TObjectPtr<UMASurvivorAttributeSet> Attributes;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Inventory", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMAInventoryComponent> Inventory;

	/** P351: finds and uses doors, containers, items, vehicles: everything that is an IMAInteractable. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Interaction", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMAInteractionComponent> Interaction;

	/** W001: melee combat (P099): the light attack combo and the crowd shove, server validated. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Melee", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMAMeleeCombatComponent> Melee;

	/** W003 (P060): the survivor's side of a zombie bite grapple (struggle taps, immunity, ankle slow, camera punch). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Grapple", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMASurvivorGrappleComponent> Grapple;

	/** W004 (P108): the four core skills. Created here, initialised from the profile in SetSurvivorProfile after the attributes seed. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Skills", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMASurvivorSkillsComponent> Skills;

	/** W007 (P217): persona-driven stress and peak reactions. Created here, initialised from the profile in SetSurvivorProfile after the attributes seed (its tick fallback also self-inits). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Stress", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMASurvivorStressComponent> Stress;

	/** W007: the street lighting rig, found and cached on the first Darkness01 read (null in a level without one). */
	UPROPERTY()
	TObjectPtr<AMALightingRig> LightingRig;

	/** W004 (P109): summed trait modifiers cached from Profile (see GetTraitModifiers); not replicated itself: it derives from the replicated profile. */
	FMASurvivorTraitModifiers TraitModifiers;
	/** W004: the world's gun events, bound in BeginPlay for Shooting XP (HandleGunEvent). */
	TWeakObjectPtr<UNightGunEvents> GunEvents;
	/** W004: this pawn's footstep component when one is on it (by a Blueprint), its crouch radius scaled in TickCrouchNoise. */
	TWeakObjectPtr<UMAFootstepComponent> Footsteps;
	float FootstepCrouchBaseCm = -1.f;

	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<UMASurvivorCameraComponent> CameraRig;

	UPROPERTY(ReplicatedUsing = OnRep_Profile)
	FRolledSurvivor Profile;

	UPROPERTY(ReplicatedUsing = OnRep_Profile)
	bool bHasProfile = false;

	/** P028: the death of a lethal fall (permadeath is the death's own rule: nothing resets it). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Fall", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMARagdollComponent> Ragdoll;

	UPROPERTY(ReplicatedUsing = OnRep_Staggered) bool bStaggered = false;
	FTimerHandle StaggerTimer;
	float FallPeakSpeed = 0.f;
	bool bSprinting = false;
	bool bWalking = false; // P362
	UPROPERTY(Transient) TObjectPtr<UMASurvivorGaitSet> GaitSet;
	/** W001: where V's cycle stands: -1 bare hands, else the MeleeWeaponIds index in the .cpp. */
	int32 MeleeCycleIndex = -1;

	/** P105: replicated Exhausted (see IsExhausted). */
	UPROPERTY(ReplicatedUsing = OnRep_Exhausted) bool bExhausted = false;
	/** P105 hooks, set through the setters (Server_ RPC from a client): what TickStamina is draining for. */
	UPROPERTY(Replicated) bool bSteadyScopeBreathing = false;
	UPROPERTY(Replicated) bool bDeepSwimming = false;
	FTimerHandle ExhaustedTimer;
	/** World time when the regen pause after the last spend ends (authority only). */
	double StaminaRegenReadyTime = 0.0;
	/** Last tick's position while climbing, so the authority can tell a climbing pawn is actually moving. */
	FVector LastClimbLocation = FVector::ZeroVector;
	bool bHasLastClimbLocation = false;

	/** W002: seconds accumulated toward the next server AdvanceVitals tick (authority only). */
	float VitalsAccum = 0.f;
	/** W002 (local): V is heading for a melee weapon, so the gun stays holstered once it replicates in. */
	bool bMeleeHeld = false;
	/** W002 (local): the gun was holstered last tick, so "just drawn" is an edge to act on, not equipping melee. */
	bool bGunWasHolstered = false;
	/** W002 (local): melee is on its way out (cleared, or V to bare hands): do not re-holster the just-drawn gun until the clear replicates. */
	bool bSuppressHolster = false;
	/** P372: the melee weapon that was in the hands when they were emptied, and its place in V's cycle. */
	UPROPERTY(Transient) TObjectPtr<const UMAWeaponData> PutAwayMelee;
	int32 PutAwayMeleeIndex = -1;
	bool bAimsGun = false;                       // P372: the sights are up: no faster than a walk
	bool bSneakTaken = false, bSprintTaken = false; // P372: keys held since before this survivor was taken over

	UPROPERTY(Transient) TObjectPtr<AActor> Look;
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Sleeve;
	TWeakObjectPtr<UPoseableMeshComponent> FromBehind;
	TWeakObjectPtr<UPoseableMeshComponent> Arms;

	UPROPERTY() TObjectPtr<AClimbRoute> Route;
	bool bRemoteClimbing = false;
	bool bPendingAppearance = false;
	bool bFallbackApplied = false;
	bool bHeld = false;

	FVector Pushing = FVector::ZeroVector;
	float PushForward = 0.f;
	float Along = 0.f, Sense = 1.f;
	/** Seconds into the move over a sill; below 0: none. The capsule's middle goes From, past Apex, To. */
	float VaultTime = -1.f;
	FVector VaultFrom = FVector::ZeroVector, VaultApex = FVector::ZeroVector, VaultTo = FVector::ZeroVector;

	UPROPERTY() TObjectPtr<UInputMappingContext> Mapping;
	UPROPERTY() TObjectPtr<UInputAction> MoveAction;
	UPROPERTY() TObjectPtr<UInputAction> LookAction;
	UPROPERTY() TObjectPtr<UInputAction> JumpAction;
	UPROPERTY() TObjectPtr<UInputAction> SprintAction;
	UPROPERTY() TObjectPtr<UInputAction> CrouchAction;
	UPROPERTY() TObjectPtr<UInputAction> MenuAction;
	UPROPERTY() TObjectPtr<UInputAction> UseAction;
	UPROPERTY() TObjectPtr<UInputAction> LightAttackAction;
	UPROPERTY() TObjectPtr<UInputAction> ShoveAction;
	UPROPERTY() TObjectPtr<UInputAction> EquipMeleeAction;
	UPROPERTY() TObjectPtr<UInputAction> ViewAction;
	UPROPERTY() TObjectPtr<UInputAction> FocusAction;
	UPROPERTY() TObjectPtr<UInputAction> WalkAction;
	UPROPERTY() TObjectPtr<UInputAction> WeaponAction;
};
