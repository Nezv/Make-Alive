#include "Survivor/Condition/MAPlagueReanimationSubsystem.h"

#include "AbilitySystemComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "MassCommonFragments.h"
#include "MassEntityBuilder.h"
#include "MassEntityManager.h"
#include "MassEntityUtils.h"
#include "MassMovementFragments.h"
#include "UObject/UObjectIterator.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Physics/MARagdollComponent.h"
#include "Zombies/AI/MAAcousticSubsystem.h"
#include "Zombies/AI/MAHordeDirectorSubsystem.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Body/MAZombiePoolSubsystem.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "Zombies/Crowd/MAZombieMassTrait.h"
#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAPlague, Log, All);

bool UMAPlagueReanimationSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	// Game worlds only (the street, tests): menu/preview worlds have no survivors to fever or rise.
	return Super::ShouldCreateSubsystem(Outer) && World && World->IsGameWorld();
}

void UMAPlagueReanimationSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	NextScanTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
}

void UMAPlagueReanimationSubsystem::Deinitialize()
{
	OnFeverChanged.Clear();
	OnFeverEnded.Clear();
	OnReanimationScheduled.Clear();
	OnTurnedRisen.Clear();
	OnTurnedDown.Clear();
	if (UMAZombiePoolSubsystem* Pool = BoundPool.Get())
	{
		Pool->OnZombieReleased.Remove(PoolReleasedHandle);
	}
	BoundPool = nullptr;
	Records.Empty();
	PendingRising.Empty();
	Turned.Empty();
	DroppedGear.Empty();
	Super::Deinitialize();
}

TStatId UMAPlagueReanimationSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAPlagueReanimationSubsystem, STATGROUP_Tickables);
}

// ---- small helpers --------------------------------------------------------------------------------------------------

bool UMAPlagueReanimationSubsystem::IsServerWorld() const
{
	const UWorld* World = GetWorld();
	return World && World->GetNetMode() != NM_Client;
}

float UMAPlagueReanimationSubsystem::FeverSecondsRemaining(float ElapsedSeconds, float DurationSeconds)
{
	return DurationSeconds > 0.f ? FMath::Max(DurationSeconds - ElapsedSeconds, 0.f) : 0.f;
}

float UMAPlagueReanimationSubsystem::FeverDrainedMaxHealth(float FeverStartMaxHealth, float ElapsedSeconds, float DurationSeconds, float DrainShare)
{
	if (FeverStartMaxHealth <= 0.f || DurationSeconds <= 0.f)
	{
		return 0.f;
	}
	return FeverStartMaxHealth * FMath::Clamp(DrainShare, 0.f, 1.f) * FMath::Clamp(ElapsedSeconds / DurationSeconds, 0.f, 1.f);
}

UMASurvivorAttributeSet* UMAPlagueReanimationSubsystem::FindAttributes(ASurvivorCharacter* Survivor) const
{
	return Survivor ? Survivor->GetAttributes() : nullptr;
}

UAbilitySystemComponent* UMAPlagueReanimationSubsystem::FindAbilities(ASurvivorCharacter* Survivor) const
{
	return Survivor ? Survivor->GetAbilitySystemComponent() : nullptr;
}

bool UMAPlagueReanimationSubsystem::AddToAttribute(ASurvivorCharacter* Survivor, const FGameplayAttribute& Attribute, float Delta)
{
	if (FMath::IsNearlyZero(Delta, 1e-6f))
	{
		return true;
	}
	UAbilitySystemComponent* Abilities = FindAbilities(Survivor);
	if (!Abilities)
	{
		return false; // no owning ability system: nothing to apply through (GAS fatals on an unowned set)
	}
	Abilities->ApplyModToAttribute(Attribute, EGameplayModOp::Additive, Delta);
	return true;
}

UMAPlagueReanimationSubsystem::FSurvivorRecord* UMAPlagueReanimationSubsystem::FindRecord(ASurvivorCharacter* Survivor)
{
	for (FSurvivorRecord& Record : Records)
	{
		if (Record.Survivor.Get() == Survivor)
		{
			return &Record;
		}
	}
	return nullptr;
}

const UMAPlagueReanimationSubsystem::FSurvivorRecord* UMAPlagueReanimationSubsystem::FindRecord(const ASurvivorCharacter* Survivor) const
{
	for (const FSurvivorRecord& Record : Records)
	{
		if (Record.Survivor.Get() == Survivor)
		{
			return &Record;
		}
	}
	return nullptr;
}

UMAPlagueReanimationSubsystem::FTurnedRecord* UMAPlagueReanimationSubsystem::FindTurned(const AActor* Actor)
{
	const AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(Actor);
	for (FTurnedRecord& Record : Turned)
	{
		if (Record.Zombie.Get() == Zombie && Zombie != nullptr)
		{
			return &Record;
		}
	}
	return nullptr;
}

const UMAPlagueReanimationSubsystem::FTurnedRecord* UMAPlagueReanimationSubsystem::FindTurned(const AActor* Actor) const
{
	const AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(Actor);
	for (const FTurnedRecord& Record : Turned)
	{
		if (Record.Zombie.Get() == Zombie && Zombie != nullptr)
		{
			return &Record;
		}
	}
	return nullptr;
}

// ---- registration ---------------------------------------------------------------------------------------------------

bool UMAPlagueReanimationSubsystem::RegisterSurvivor(ASurvivorCharacter* Survivor)
{
	if (!IsServerWorld() || !Survivor || FindRecord(Survivor))
	{
		return false;
	}
	FSurvivorRecord& Record = Records.AddDefaulted_GetRef();
	Record.Survivor = Survivor;
	if (UMASurvivorAttributeSet* Attributes = FindAttributes(Survivor))
	{
		const TWeakObjectPtr<ASurvivorCharacter> Weak = Survivor;
		Record.InfectionHandle = Attributes->OnInfectionLethal.AddLambda([this, Weak]() { HandleInfectionLethal(Weak); });
		Record.VitalHandle = Attributes->OnVitalChanged.AddLambda(
			[this, Weak](const FGameplayAttribute& Attribute, float OldValue, float NewValue) { HandleVitalChanged(Weak, Attribute, OldValue, NewValue); });
	}
	UE_LOG(LogMAPlague, Verbose, TEXT("PLAGUE %s registered"), *Survivor->GetName());
	return true;
}

void UMAPlagueReanimationSubsystem::UnregisterSurvivor(ASurvivorCharacter* Survivor)
{
	if (!Survivor)
	{
		return;
	}
	int32 Index = INDEX_NONE;
	for (int32 i = 0; i < Records.Num(); ++i)
	{
		if (Records[i].Survivor.Get() == Survivor)
		{
			Index = i;
			break;
		}
	}
	if (Index == INDEX_NONE)
	{
		return;
	}
	if (UMASurvivorAttributeSet* Attributes = FindAttributes(Survivor))
	{
		Attributes->OnInfectionLethal.Remove(Records[Index].InfectionHandle);
		Attributes->OnVitalChanged.Remove(Records[Index].VitalHandle);
	}
	if (Records[Index].bHasFever)
	{
		EndFever(Records[Index], true); // put the drained cap back; the record search below re-finds it after the broadcast
	}
	for (int32 i = 0; i < Records.Num(); ++i)
	{
		if (Records[i].Survivor.Get() == Survivor)
		{
			Records.RemoveAtSwap(i);
			break;
		}
	}
}

// ---- the fever --------------------------------------------------------------------------------------------------------

bool UMAPlagueReanimationSubsystem::StartPlagueFever(ASurvivorCharacter* Survivor)
{
	if (!IsServerWorld() || !Survivor)
	{
		return false;
	}
	FSurvivorRecord* Record = FindRecord(Survivor);
	if (!Record)
	{
		RegisterSurvivor(Survivor);
		Record = FindRecord(Survivor);
	}
	if (!Record || Record->bHasFever || Record->bReanimationScheduled)
	{
		return false;
	}
	UMASurvivorAttributeSet* Attributes = FindAttributes(Survivor);
	if (!Attributes || Attributes->GetInfection() < 100.f || Attributes->GetHealth() <= 0.f)
	{
		return false;
	}
	if (const UMARagdollComponent* Ragdoll = Survivor->GetRagdoll())
	{
		if (Ragdoll->IsRagdolling())
		{
			return false; // already collapsed: the rising's business, not a new fever
		}
	}

	Record->bHasFever = true;
	Record->bDiedOfFever = false;
	Record->FeverElapsedSeconds = 0.f;
	Record->FeverStepAccum = 0.f;
	Record->FeverStartMaxHealth = Attributes->GetMaxHealth();
	Record->FeverDrainedMaxHealth = 0.f;
	Record->NextCoughInSeconds = FMath::Max(CoughIntervalSeconds, FeverStepSeconds);
	Record->LastWholeSecondRemaining = -1;

	const float Remaining = FeverSecondsRemaining(0.f, FeverDurationSeconds);
	UE_LOG(LogMAPlague, Display, TEXT("PLAGUE FEVER %s: Infection 100, %.0f s, MaxHealth %.0f draining %.0f%%"),
		*Survivor->GetName(), Remaining, Record->FeverStartMaxHealth, FeverMaxHealthDrainShare * 100.f);
	OnFeverChanged.Broadcast(Survivor, Remaining);
	return true;
}

bool UMAPlagueReanimationSubsystem::TryUsePlagueCureVial(ASurvivorCharacter* Survivor, FName ItemId)
{
	if (!IsServerWorld() || !Survivor || ItemId != GetPlagueCureItemId())
	{
		return false;
	}
	UMASurvivorAttributeSet* Attributes = FindAttributes(Survivor);
	if (!Attributes)
	{
		return false;
	}
	FSurvivorRecord* Record = FindRecord(Survivor);
	const bool bHadFever = Record && Record->bHasFever;
	if (!bHadFever && Attributes->GetInfection() <= 0.f)
	{
		return false; // nothing to cure: the vial is not spent
	}
	if (bHadFever)
	{
		EndFever(*Record, true); // drain back first, so the Infection drop below cannot end it twice
		Attributes = FindAttributes(Survivor);
		if (!Attributes)
		{
			return true; // the fever is cured; the survivor went away mid-cure
		}
	}
	Attributes->ApplyPlagueCure(100.f);
	UE_LOG(LogMAPlague, Display, TEXT("PLAGUE CURE %s: vial spent, Infection %.1f"), *Survivor->GetName(), Attributes->GetInfection());
	return true;
}

bool UMAPlagueReanimationSubsystem::HasPlagueFever(const ASurvivorCharacter* Survivor) const
{
	const FSurvivorRecord* Record = FindRecord(Survivor);
	return Record && Record->bHasFever;
}

float UMAPlagueReanimationSubsystem::GetPlagueFeverSecondsRemaining(const ASurvivorCharacter* Survivor) const
{
	const FSurvivorRecord* Record = FindRecord(Survivor);
	return Record && Record->bHasFever ? FeverSecondsRemaining(Record->FeverElapsedSeconds, FeverDurationSeconds) : 0.f;
}

void UMAPlagueReanimationSubsystem::EndFever(FSurvivorRecord& Record, bool bCured)
{
	if (!Record.bHasFever)
	{
		return;
	}
	ASurvivorCharacter* Survivor = Record.Survivor.Get();
	const float Drained = Record.FeverDrainedMaxHealth;
	Record.bHasFever = false;
	Record.FeverElapsedSeconds = 0.f;
	Record.FeverStepAccum = 0.f;
	Record.FeverStartMaxHealth = 0.f;
	Record.FeverDrainedMaxHealth = 0.f;
	Record.NextCoughInSeconds = 0.f;
	Record.LastWholeSecondRemaining = -1;
	if (!Survivor)
	{
		return;
	}
	if (bCured && Drained > 0.f)
	{
		AddToAttribute(Survivor, UMASurvivorAttributeSet::GetMaxHealthAttribute(), Drained);
	}
	UE_LOG(LogMAPlague, Display, TEXT("PLAGUE FEVER %s ends: %s (MaxHealth cap restored %.0f)"),
		*Survivor->GetName(), bCured ? TEXT("cured") : TEXT("ran out"), bCured ? Drained : 0.f);
	OnFeverChanged.Broadcast(Survivor, 0.f);
	OnFeverEnded.Broadcast(Survivor, bCured);
}

void UMAPlagueReanimationSubsystem::StepFever(FSurvivorRecord& Record, float StepSeconds)
{
	ASurvivorCharacter* Survivor = Record.Survivor.Get();
	if (!Survivor || !Record.bHasFever || StepSeconds <= 0.f)
	{
		return;
	}
	const float Duration = FMath::Max(FeverDurationSeconds, 0.1f);
	Record.FeverElapsedSeconds += StepSeconds;
	const float Elapsed = Record.FeverElapsedSeconds;
	const float Remaining = FeverSecondsRemaining(Elapsed, Duration);

	// The cap drains through the ability system, so Health follows the ceiling down (as with Trauma).
	const float DrainTarget = FeverDrainedMaxHealth(Record.FeverStartMaxHealth, Elapsed, Duration, FeverMaxHealthDrainShare);
	const float DrainDelta = DrainTarget - Record.FeverDrainedMaxHealth;
	if (DrainDelta > 0.f)
	{
		Record.FeverDrainedMaxHealth = DrainTarget;
		AddToAttribute(Survivor, UMASurvivorAttributeSet::GetMaxHealthAttribute(), -DrainDelta);
	}

	if (Remaining <= 0.f)
	{
		// The fever has run out: Health to 0, and the survivor's own death path ragdolls them next tick.
		Record.bDiedOfFever = true;
		if (UMASurvivorAttributeSet* Attributes = FindAttributes(Survivor))
		{
			AddToAttribute(Survivor, UMASurvivorAttributeSet::GetHealthAttribute(), -Attributes->GetHealth());
		}
		UE_LOG(LogMAPlague, Display, TEXT("PLAGUE FEVER %s: countdown out, Health 0"), *Survivor->GetName());
		EndFever(Record, false); // broadcasts last; nothing here touches Record after it
		return;
	}

	Record.NextCoughInSeconds -= StepSeconds;
	if (Record.NextCoughInSeconds <= 0.f)
	{
		Record.NextCoughInSeconds += FMath::Max(CoughIntervalSeconds, FeverStepSeconds);
		const FVector Origin = Survivor->GetActorLocation();
		bool bIndoorOrigin = false;
		if (UWorld* World = GetWorld())
		{
			if (const UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>())
			{
				bIndoorOrigin = Bus->IsIndoor(Origin);
			}
		}
		UMAAcousticSubsystem::Emit(Survivor, EMAAcousticKind::Custom, Origin, Survivor, bIndoorOrigin, CoughPeakEnergy, CoughRadiusMeters);
		UE_LOG(LogMAPlague, Verbose, TEXT("PLAGUE COUGH %s at %s (%.0f s left)"), *Survivor->GetName(), *Origin.ToString(), Remaining);
	}

	const int32 WholeSecond = FMath::FloorToInt(Remaining);
	if (WholeSecond != Record.LastWholeSecondRemaining)
	{
		Record.LastWholeSecondRemaining = WholeSecond;
		OnFeverChanged.Broadcast(Survivor, Remaining);
	}
}

// ---- death and the rising ---------------------------------------------------------------------------------------------

void UMAPlagueReanimationSubsystem::NotifySurvivorDied(ASurvivorCharacter* Survivor, EMAPlagueDeathCause Cause)
{
	if (!IsServerWorld() || !Survivor || Cause == EMAPlagueDeathCause::Other)
	{
		return;
	}
	FSurvivorRecord* Record = FindRecord(Survivor);
	if (!Record)
	{
		RegisterSurvivor(Survivor);
		Record = FindRecord(Survivor);
	}
	if (Record)
	{
		ScheduleReanimation(*Record, Cause); // broadcasts at its end; nothing here touches Record after
	}
}

EMAPlagueDeathCause UMAPlagueReanimationSubsystem::InferDeathCause(const FSurvivorRecord& Record) const
{
	if (Record.bHasFever || Record.bDiedOfFever)
	{
		return EMAPlagueDeathCause::Fever;
	}
	return Record.bSawBite ? EMAPlagueDeathCause::Bite : EMAPlagueDeathCause::Other;
}

void UMAPlagueReanimationSubsystem::NotifySurvivorDiedInferred(ASurvivorCharacter* Survivor)
{
	if (!IsServerWorld() || !Survivor)
	{
		return;
	}
	FSurvivorRecord* Record = FindRecord(Survivor);
	if (!Record)
	{
		RegisterSurvivor(Survivor);
		Record = FindRecord(Survivor);
	}
	if (!Record)
	{
		return;
	}
	const EMAPlagueDeathCause Cause = InferDeathCause(*Record);
	if (Cause != EMAPlagueDeathCause::Other)
	{
		ScheduleReanimation(*Record, Cause); // broadcasts at its end; nothing here touches Record after
	}
}

bool UMAPlagueReanimationSubsystem::ScheduleReanimation(FSurvivorRecord& Record, EMAPlagueDeathCause Cause)
{
	if (Record.bReanimationScheduled)
	{
		return false;
	}
	ASurvivorCharacter* Survivor = Record.Survivor.Get();
	if (!Survivor)
	{
		return false;
	}
	Record.bReanimationScheduled = true;
	Record.bDeathHandled = true;

	FPendingRising Pending;
	Pending.Info.Profile = Survivor->HasProfile() ? Survivor->GetProfile() : FRolledSurvivor();
	if (const UMAInventoryComponent* Inventory = Survivor->GetInventory())
	{
		Pending.Info.Inventory = Inventory->GetItems();
	}
	Pending.Info.CorpseLocation = Survivor->GetActorLocation();
	Pending.Info.CorpseRotation = Survivor->GetActorRotation();
	Pending.Info.DeathCause = Cause;
	Pending.Info.TurnedZombieIndex = INDEX_NONE;
	const double Delay = FMath::Max(ReanimationDelaySeconds, 0.f);
	Pending.DueTimeSeconds = (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0) + Delay;
	PendingRising.Add(Pending);

	UE_LOG(LogMAPlague, Display, TEXT("PLAGUE RISE scheduled for %s (%s) in %.0f s at %s, %d stacks carried"),
		*Survivor->GetName(), Cause == EMAPlagueDeathCause::Fever ? TEXT("fever") : TEXT("bite"), Delay,
		*Pending.Info.CorpseLocation.ToString(), Pending.Info.Inventory.Num());
	OnReanimationScheduled.Broadcast(Survivor);
	return true;
}

bool UMAPlagueReanimationSubsystem::RisePending(FPendingRising& Pending)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}
	const double Now = World->GetTimeSeconds();
	UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(World);
	if (!Pool || !Pool->IsActorPoolReady())
	{
		if (!Pending.bLoggedPoolMiss)
		{
			Pending.bLoggedPoolMiss = true;
			UE_LOG(LogMAPlague, Warning, TEXT("PLAGUE RISE waiting: zombie pool %s; gear held at corpse %s"),
				Pool ? TEXT("not ready") : TEXT("missing"), *Pending.Info.CorpseLocation.ToString());
		}
		Pending.DueTimeSeconds = Now + 1.0;
		return false;
	}
	BindToPoolIfNeeded(World);

	const int32 ZombieIndex = TurnedZombieIndexBase + NextTurnedZombieIndex;
	const FRotator Facing(0.f, Pending.Info.CorpseRotation.Yaw, 0.f);
	AActor* Acquired = Pool->AcquireZombie(FTransform(Facing, Pending.Info.CorpseLocation), ZombieIndex);
	if (!Acquired)
	{
		// FLASH-04: an exhausted actor pool is transient: keep the rise queued and the gear on the corpse,
		// and do not spend a deterministic index on it.
		if (!Pending.bLoggedPoolEmpty)
		{
			Pending.bLoggedPoolEmpty = true;
			UE_LOG(LogMAPlague, Warning, TEXT("PLAGUE RISE waiting: actor pool is empty (%d misses); gear held at corpse %s"),
				Pool->GetActorPoolMisses(), *Pending.Info.CorpseLocation.ToString());
		}
		Pending.DueTimeSeconds = Now + 1.0;
		return false;
	}
	AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(Acquired);
	FMAPlagueTurnedInfo Info = Pending.Info;
	Info.TurnedZombieIndex = ZombieIndex;
	if (!Zombie)
	{
		Pool->ReleaseZombie(Acquired); // pooled, but not a zombie pawn: put it back unused
		++NextTurnedZombieIndex;
		UE_LOG(LogMAPlague, Error, TEXT("PLAGUE RISE %d: pool actor %s is not an AMAZombieCharacter; gear dropped at corpse instead"),
			ZombieIndex, *Acquired->GetName());
		if (Info.Inventory.Num() > 0)
		{
			FMAPlagueDroppedGear Drop;
			Drop.Items = Info.Inventory;
			Drop.Location = Info.CorpseLocation;
			Drop.TurnedZombieIndex = ZombieIndex;
			DroppedGear.Add(Drop);
		}
		return true;
	}

	// The rise is Mass-backed (FLASH-03): one zombie entity at the corpse, then the representation processor
	// promotes it onto a pooled actor (ActivateFromPool, controller, anger/sight/hearing, movement). The actor
	// acquired above only checks the pool has one and gives the corpse's standing half-height; put it back so
	// PromoteEntity can take an actor of the entity's variant.
	const float HalfHeight = Zombie->StandHalfHeightCm;
	Pool->ReleaseZombie(Zombie);

	FMassEntityManager* Manager = UE::Mass::Utils::GetEntityManager(World);
	UMAZombieRepresentationProcessor* Rep = FindRepresentation();
	if (!Manager || !Rep)
	{
		if (!Pending.bLoggedPoolMiss)
		{
			Pending.bLoggedPoolMiss = true;
			UE_LOG(LogMAPlague, Warning, TEXT("PLAGUE RISE waiting: %s; gear held at corpse %s"),
				!Manager ? TEXT("Mass entity manager missing") : TEXT("zombie representation processor missing"),
				*Pending.Info.CorpseLocation.ToString());
		}
		Pending.DueTimeSeconds = Now + 1.0;
		return false;
	}

	const int32 VariantIndex = Pool->VariantIndexForZombie(ZombieIndex);
	const FMAZombieVariant& Variant = Pool->GetVariant(VariantIndex);
	UMAZombieMassTrait* Trait = NewObject<UMAZombieMassTrait>(this);
	Trait->ZombieClass = TurnedArchetype;
	const FMAZombieMassParameters Params = Trait->MakeParameters();

	FMAZombieCombatFragment CombatInit;
	CombatInit.Health = Params.MaxHealth;
	CombatInit.PoolVariantIdx = static_cast<uint16>(VariantIndex);
	CombatInit.ArchetypeIdx = static_cast<uint8>(TurnedArchetype);
	// The variant mesh closed over this deterministic turned index carries the occupation look.
	CombatInit.Occupation = static_cast<uint8>(Variant.Occupation);
	CombatInit.SeveredLimbsMask = 0;
	CombatInit.ArmorMask = 0;
	CombatInit.bIsCrawler = (TurnedArchetype == EMAZombieClass::Crawler);
	CombatInit.bDead = false;

	const FVector FeetCm = Pending.Info.CorpseLocation - FVector(0.0, 0.0, HalfHeight);
	const FMAZombieAngerFragment AngerInit; // Dormant at Anger 0: hearing and sight wake it like any pooled zombie
	const FMassEntityHandle Entity = Manager->MakeEntityBuilder()
		.Add<FTransformFragment>(FTransform(Facing, FeetCm))
		.Add<FMassVelocityFragment>()
		.Add<FMAZombieMassTag>()
		.Add<FMAZombieCombatFragment>(CombatInit)
		.Add<FMAZombieAngerFragment>(AngerInit)
		.Add<FMAZombieMassParameters>(Params)
		.Commit();
	if (!Manager->IsEntityValid(Entity) || !Rep->PromoteEntity(*Manager, Entity, EMAZombieLod::High))
	{
		if (Manager->IsEntityValid(Entity))
		{
			Manager->DestroyEntity(Entity);
		}
		Pending.DueTimeSeconds = Now + 1.0;
		return false;
	}
	AMAZombieCharacter* Promoted = Rep->GetActorOf(Entity);
	if (!Promoted)
	{
		Manager->DestroyEntity(Entity);
		Pending.DueTimeSeconds = Now + 1.0;
		return false;
	}

	FTurnedRecord& Record = Turned.AddDefaulted_GetRef();
	Record.Zombie = Promoted;
	Record.Entity = Entity;
	Record.Info = Info;
	Record.bGearDropped = false;
	Promoted->OnDied.AddUniqueDynamic(this, &UMAPlagueReanimationSubsystem::HandleTurnedZombieDied);
	++NextTurnedZombieIndex;
	if (UMAHordeDirectorSubsystem* Director = UMAHordeDirectorSubsystem::Get(World))
	{
		Director->RegisterTurnedZombie(Entity);
	}

	UE_LOG(LogMAPlague, Display, TEXT("PLAGUE RISE %d: %s stands at %s carrying %d stacks (%s)"),
		ZombieIndex, *Promoted->GetName(), *Info.CorpseLocation.ToString(), Info.Inventory.Num(),
		Info.DeathCause == EMAPlagueDeathCause::Fever ? TEXT("fever") : TEXT("bite"));
	OnTurnedRisen.Broadcast(Promoted, Info);
	return true;
}

// ---- turned zombies and their gear ------------------------------------------------------------------------------------

bool UMAPlagueReanimationSubsystem::IsTurnedZombie(const AActor* Actor) const
{
	return FindTurned(Actor) != nullptr;
}

bool UMAPlagueReanimationSubsystem::GetTurnedInfo(const AActor* Actor, FMAPlagueTurnedInfo& OutInfo) const
{
	const FTurnedRecord* Record = FindTurned(Actor);
	if (!Record)
	{
		return false;
	}
	OutInfo = Record->Info;
	return true;
}

bool UMAPlagueReanimationSubsystem::IsCarryingGear(const AActor* Actor) const
{
	const FTurnedRecord* Record = FindTurned(Actor);
	return Record && !Record->bGearDropped && Record->Info.Inventory.Num() > 0;
}

bool UMAPlagueReanimationSubsystem::CanRecycleTurnedZombie(const AActor* Actor) const
{
	const FTurnedRecord* Record = FindTurned(Actor);
	return !Record || Record->bGearDropped || Record->Info.Inventory.Num() == 0;
}

bool UMAPlagueReanimationSubsystem::ReleaseTurnedZombie(AMAZombieCharacter* Zombie)
{
	if (!IsServerWorld() || !Zombie || !CanRecycleTurnedZombie(Zombie))
	{
		return false;
	}
	FTurnedRecord* Record = FindTurned(Zombie);
	if (!Record)
	{
		return false;
	}
	const FMassEntityHandle Entity = Record->Entity;
	Zombie->OnDied.RemoveAll(this);
	for (int32 i = 0; i < Turned.Num(); ++i)
	{
		if (Turned[i].Zombie.Get() == Zombie)
		{
			Turned.RemoveAtSwap(i);
			break;
		}
	}
	if (Entity.IsValid())
	{
		if (FMassEntityManager* Manager = UE::Mass::Utils::GetEntityManager(GetWorld()))
		{
			if (Manager->IsEntityValid(Entity))
			{
				Manager->DestroyEntity(Entity);
			}
		}
	}
	if (Zombie->IsActivated())
	{
		Zombie->ReturnToPool();
	}
	if (UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(GetWorld()))
	{
		Pool->ReleaseZombie(Zombie); // false when already parked (a rescued release): the record is cleaned either way
	}
	UE_LOG(LogMAPlague, Display, TEXT("PLAGUE TURNED %s released to the pool (gear already on the ground)"), *Zombie->GetName());
	return true;
}

bool UMAPlagueReanimationSubsystem::ClaimDroppedGear(int32 DropIndex, UMAInventoryComponent* Destination)
{
	if (!IsServerWorld() || !Destination || !DroppedGear.IsValidIndex(DropIndex))
	{
		return false;
	}
	const TArray<FMAInventoryItem> Items = DroppedGear[DropIndex].Items;
	DroppedGear.RemoveAt(DropIndex);
	for (const FMAInventoryItem& Item : Items)
	{
		if (Item.Quantity > 0 && !Item.ItemId.IsNone())
		{
			Destination->AddItem(Item.ItemId, Item.DisplayName, Item.Quantity);
		}
	}
	UE_LOG(LogMAPlague, Display, TEXT("PLAGUE GEAR %d stacks claimed by %s"), Items.Num(),
		Destination->GetOwner() ? *Destination->GetOwner()->GetName() : TEXT("(ownerless)"));
	return true;
}

void UMAPlagueReanimationSubsystem::DropTurnedGear(FTurnedRecord& Record, const FVector& Location)
{
	FMAPlagueTurnedInfo InfoAtDrop = Record.Info;
	AMAZombieCharacter* Zombie = Record.Zombie.Get();
	if (Record.Info.Inventory.Num() > 0)
	{
		FMAPlagueDroppedGear Drop;
		Drop.Items = Record.Info.Inventory;
		Drop.Location = Location;
		Drop.TurnedZombieIndex = Record.Info.TurnedZombieIndex;
		DroppedGear.Add(Drop);
	}
	Record.Info.Inventory.Reset();
	Record.bGearDropped = true;
	UE_LOG(LogMAPlague, Display, TEXT("PLAGUE GEAR dropped at %s: %d stacks from turned zombie %d"),
		*Location.ToString(), InfoAtDrop.Inventory.Num(), InfoAtDrop.TurnedZombieIndex);
	if (Zombie)
	{
		OnTurnedDown.Broadcast(Zombie, InfoAtDrop);
	}
}

FString UMAPlagueReanimationSubsystem::DescribePlague() const
{
	int32 FeverCount = 0;
	for (const FSurvivorRecord& Record : Records)
	{
		if (Record.bHasFever)
		{
			++FeverCount;
		}
	}
	int32 CarryingCount = 0;
	for (const FTurnedRecord& Record : Turned)
	{
		if (!Record.bGearDropped && Record.Info.Inventory.Num() > 0)
		{
			++CarryingCount;
		}
	}
	return FString::Printf(TEXT("fevered %d, pending risings %d, turned zombies %d (%d carrying gear), dropped gear %d"),
		FeverCount, PendingRising.Num(), Turned.Num(), CarryingCount, DroppedGear.Num());
}

// ---- hooks ------------------------------------------------------------------------------------------------------------

void UMAPlagueReanimationSubsystem::HandleInfectionLethal(TWeakObjectPtr<ASurvivorCharacter> Survivor)
{
	ASurvivorCharacter* Pawn = Survivor.Get();
	if (!Pawn)
	{
		return;
	}
	// Remember this was an infection-lethal death even when the fever cannot start (the pawn still kills them
	// itself until its HandleInfectionLethal hookup lands): the rising's cause is Fever. A started fever
	// clears the flag again in StartPlagueFever.
	if (FSurvivorRecord* Record = FindRecord(Pawn))
	{
		Record->bDiedOfFever = true;
	}
	StartPlagueFever(Pawn);
}

void UMAPlagueReanimationSubsystem::HandleVitalChanged(TWeakObjectPtr<ASurvivorCharacter> Survivor, const FGameplayAttribute& Attribute, float OldValue, float NewValue)
{
	ASurvivorCharacter* Pawn = Survivor.Get();
	if (!Pawn || !IsServerWorld())
	{
		return;
	}
	FSurvivorRecord* Record = FindRecord(Pawn);
	if (!Record || Attribute != UMASurvivorAttributeSet::GetInfectionAttribute())
	{
		return;
	}
	if (NewValue - OldValue >= BiteInfectionJumpThreshold)
	{
		Record->bSawBite = true;
	}
	if (Record->bHasFever && NewValue < 100.f)
	{
		// Cured through the attributes without our vial entry point (P106's ApplyPlagueCure): end the fever
		// and put the drain back, exactly as TryUsePlagueCureVial does. Broadcast inside EndFever is last.
		EndFever(*Record, true);
		return;
	}
	if (NewValue >= 100.f && !Record->bHasFever)
	{
		StartPlagueFever(Pawn); // refuses a corpse; nothing here touches Record after the call
	}
}

void UMAPlagueReanimationSubsystem::HandleTurnedZombieDied(AMAZombieCharacter* Zombie)
{
	if (!Zombie || !IsServerWorld())
	{
		return;
	}
	FTurnedRecord* Record = FindTurned(Zombie);
	if (!Record || Record->bGearDropped)
	{
		return;
	}
	DropTurnedGear(*Record, Zombie->GetActorLocation());
}

void UMAPlagueReanimationSubsystem::HandlePoolZombieReleased(AActor* Actor)
{
	// Fires inside ReleaseZombie before the actor is parked, so the gear leaves the record at the live location.
	FTurnedRecord* Record = FindTurned(Actor);
	if (!Record || Record->bGearDropped || !Actor)
	{
		return;
	}
	// A Mass-backed turned zombie's actor is only its representation: when the LOD pass demotes a living one,
	// the entity keeps the zombie and its gear, and a later promotion binds a fresh actor (SyncTurnedActorBindings).
	if (Record->Entity.IsValid())
	{
		if (const FMassEntityManager* Manager = UE::Mass::Utils::GetEntityManager(GetWorld()))
		{
			if (Manager->IsEntityValid(Record->Entity))
			{
				const FMAZombieCombatFragment* Combat = Manager->GetFragmentDataPtr<FMAZombieCombatFragment>(Record->Entity);
				if (Combat && !Combat->bDead)
				{
					if (AMAZombieCharacter* TurnedActor = Cast<AMAZombieCharacter>(Actor))
					{
						TurnedActor->OnDied.RemoveAll(this);
					}
					Record->Zombie = nullptr;
					return;
				}
			}
		}
	}
	UE_LOG(LogMAPlague, Warning, TEXT("PLAGUE GEAR rescued from pool release of %s (still carrying)"), *Actor->GetName());
	DropTurnedGear(*Record, Actor->GetActorLocation());
}

// ---- tick and scan ------------------------------------------------------------------------------------------------------

void UMAPlagueReanimationSubsystem::BindToPoolIfNeeded(UWorld* World)
{
	if (BoundPool.IsValid() || !World)
	{
		return;
	}
	if (UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(World))
	{
		PoolReleasedHandle = Pool->OnZombieReleased.AddUObject(this, &UMAPlagueReanimationSubsystem::HandlePoolZombieReleased);
		BoundPool = Pool;
	}
}

UMAZombieRepresentationProcessor* UMAPlagueReanimationSubsystem::FindRepresentation()
{
	if (UMAZombieRepresentationProcessor* Rep = Representation.Get())
	{
		return Rep;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return nullptr;
	}
	for (TObjectIterator<UMAZombieRepresentationProcessor> It; It; ++It)
	{
		if (!It->HasAnyFlags(RF_ClassDefaultObject) && It->GetWorld() == World)
		{
			Representation = *It;
			return *It;
		}
	}
	return nullptr;
}

void UMAPlagueReanimationSubsystem::SyncTurnedActorBindings()
{
	if (Turned.IsEmpty())
	{
		return;
	}
	UMAZombieRepresentationProcessor* Rep = FindRepresentation();
	if (!Rep)
	{
		return;
	}
	for (int32 i = 0; i < Turned.Num(); ++i)
	{
		FTurnedRecord& Record = Turned[i];
		if (!Record.Entity.IsValid())
		{
			continue;
		}
		AMAZombieCharacter* Actor = Rep->GetActorOf(Record.Entity);
		AMAZombieCharacter* Current = Record.Zombie.Get();
		if (Actor != Current)
		{
			if (Current)
			{
				Current->OnDied.RemoveAll(this);
			}
			Record.Zombie = Actor;
			if (Actor)
			{
				Actor->OnDied.AddUniqueDynamic(this, &UMAPlagueReanimationSubsystem::HandleTurnedZombieDied);
			}
		}
		if (Actor && !Record.bGearDropped && Actor->IsDead())
		{
			DropTurnedGear(Record, Actor->GetActorLocation()); // catches a death whose OnDied fired before the bind
		}
	}
}

void UMAPlagueReanimationSubsystem::ScanSurvivors(UWorld* World)
{
	// Self-register every survivor in the world (the pawn's RegisterSurvivor hookup is a shortcut, not a need).
	for (TActorIterator<ASurvivorCharacter> It(World); It; ++It)
	{
		if (ASurvivorCharacter* Pawn = *It)
		{
			RegisterSurvivor(Pawn);
		}
	}

	// Prune the destroyed, then poll the living by a snapshot (broadcasts below may reallocate Records).
	for (int32 i = Records.Num() - 1; i >= 0; --i)
	{
		if (!Records[i].Survivor.IsValid())
		{
			Records.RemoveAtSwap(i);
		}
	}
	TArray<TWeakObjectPtr<ASurvivorCharacter>> Pawns;
	Pawns.Reserve(Records.Num());
	for (const FSurvivorRecord& Record : Records)
	{
		Pawns.Add(Record.Survivor);
	}

	for (const TWeakObjectPtr<ASurvivorCharacter>& Weak : Pawns)
	{
		ASurvivorCharacter* Pawn = Weak.Get();
		FSurvivorRecord* Record = Pawn ? FindRecord(Pawn) : nullptr;
		if (!Pawn || !Record || Record->bReanimationScheduled || Record->bDeathHandled)
		{
			continue;
		}
		UMASurvivorAttributeSet* Attributes = FindAttributes(Pawn);

		const bool bCollapsed = Pawn->GetRagdoll() && Pawn->GetRagdoll()->IsRagdolling();
		const bool bHealthGone = Attributes && Attributes->GetHealth() <= 0.f;
		if (bCollapsed || bHealthGone)
		{
			const EMAPlagueDeathCause Cause = InferDeathCause(*Record);
			if (Cause != EMAPlagueDeathCause::Other)
			{
				ScheduleReanimation(*Record, Cause); // flag set before its broadcast; Record is not touched after
			}
			else if (FSurvivorRecord* Fresh = FindRecord(Pawn))
			{
				Fresh->bDeathHandled = true;
			}
			continue;
		}

		if (Attributes && Attributes->GetInfection() >= 100.f && !Record->bHasFever)
		{
			StartPlagueFever(Pawn);
		}
	}
}

void UMAPlagueReanimationSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!IsServerWorld() || DeltaTime <= 0.f)
	{
		return;
	}
	UWorld* World = GetWorld();
	BindToPoolIfNeeded(World);
	SyncTurnedActorBindings();

	// Fever steps, over a snapshot of pawn pointers (a broadcast below may reallocate Records; each step re-finds its record).
	TArray<TWeakObjectPtr<ASurvivorCharacter>> FeverPawns;
	for (const FSurvivorRecord& Record : Records)
	{
		if (Record.bHasFever)
		{
			FeverPawns.Add(Record.Survivor);
		}
	}
	const float StepQuantum = FMath::Max(FeverStepSeconds, 0.01f);
	for (const TWeakObjectPtr<ASurvivorCharacter>& Weak : FeverPawns)
	{
		ASurvivorCharacter* Pawn = Weak.Get();
		FSurvivorRecord* Record = Pawn ? FindRecord(Pawn) : nullptr;
		if (!Pawn || !Record || !Record->bHasFever)
		{
			continue;
		}
		Record->FeverStepAccum += DeltaTime;
		while (Record->FeverStepAccum >= StepQuantum)
		{
			Record->FeverStepAccum -= StepQuantum;
			StepFever(*Record, StepQuantum);
			Record = FindRecord(Pawn); // a step may have ended the fever (and broadcast); re-find before deciding again
			if (!Record || !Record->bHasFever)
			{
				break;
			}
		}
	}

	const double Now = World ? World->GetTimeSeconds() : 0.0;
	if (Now >= NextScanTime)
	{
		NextScanTime = Now + FMath::Max(ScanIntervalSeconds, 0.05);
		ScanSurvivors(World);
	}

	for (int32 i = PendingRising.Num() - 1; i >= 0; --i)
	{
		if (Now < PendingRising[i].DueTimeSeconds)
		{
			continue;
		}
		if (RisePending(PendingRising[i]))
		{
			PendingRising.RemoveAtSwap(i); // only the index is used after the call: broadcasts inside may have reallocated the array
		}
	}
}
