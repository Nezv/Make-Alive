#include "Zombies/Crowd/MAZombieAngerProcessor.h"

#include "AbilitySystemComponent.h"
#include "Async/TaskGraphInterfaces.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "MassCommandBuffer.h"
#include "MassCommonFragments.h"
#include "MassEntityBuilder.h"
#include "MassEntityManager.h"
#include "MassExecutionContext.h"
#include "MassExecutor.h"
#include "MassProcessingContext.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/UObjectIterator.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(MAZombieAngerProcessor)

DEFINE_LOG_CATEGORY_STATIC(LogMAZombieAnger, Log, All);

// ---------------------------------------------------------------------------------------------------------------------
// CVars: every number of the model (SPECS 4.2: "we might define these behaviours with mathematical expressions")

namespace
{
	float GHalfLife = 18.f;
	float GSoundGain = 20.f;
	float GSoundCore = 0.25f;
	float GSightGain = 14.f;
	float GSightRange = 3000.f;
	float GSightFov = 140.f;
	float GAngerSuspicious = 15.f;
	float GAngerHunting = 45.f;
	float GAngerFrenzied = 80.f;
	float GAngerForget = 10.f;
	float GForgetDelay = 5.f;
	float GAngerHysteresis = 2.f;
	float GAngerStep = 0.1f;
	float GGroanInterval = 4.f;
	float GGroanRadius = 18.f;
	float GGroanEnergy = 0.8f;
	float GGroanCap = 60.f;
	int32 GSightTraces = 24;
	int32 GAngerDebug = 0;

	FAutoConsoleVariableRef CVarHalfLife(TEXT("MA.Zombie.HalfLife"), GHalfLife,
		TEXT("Seconds for a zombie's anger to halve while no target is in view (an archetype half-life of 12 s). Lambda = ln2 / this; 0 while it sees a target."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarSoundGain(TEXT("MA.Zombie.SoundGain"), GSoundGain,
		TEXT("Anger points a full-energy sound gives a zombie at its core: Gain * E * S / (1 + (d / R0)^2)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarSoundCore(TEXT("MA.Zombie.SoundCore"), GSoundCore,
		TEXT("R0 of a sound as a share of its effective radius (the wall-cut one when a shell is between)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarSightGain(TEXT("MA.Zombie.SightGain"), GSightGain,
		TEXT("Anger points per second while a zombie sees a survivor."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarSightRange(TEXT("MA.Zombie.SightRange"), GSightRange,
		TEXT("RETIRED in game (W003): fallback default sight only, used when no perception resolver is bound (self-tests). In game UMAZombiePerceptionProcessor (P058) governs sight: its ConeRangeCm (1800) and PeripheralRangeCm (500) properties."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarSightFov(TEXT("MA.Zombie.SightFov"), GSightFov,
		TEXT("RETIRED in game (W003): fallback default sight only, used when no perception resolver is bound (self-tests). In game UMAZombiePerceptionProcessor (P058) governs sight: its ConeAngleDegrees property (110)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarAngerSuspicious(TEXT("MA.Zombie.AngerSuspicious"), GAngerSuspicious,
		TEXT("Anger at which a zombie turns Suspicious (investigates and searches)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarAngerHunting(TEXT("MA.Zombie.AngerHunting"), GAngerHunting,
		TEXT("Anger at which a zombie turns Hunting (active chase)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarAngerFrenzied(TEXT("MA.Zombie.AngerFrenzied"), GAngerFrenzied,
		TEXT("Anger at which a zombie turns Frenzied (top speed, groans, rallies neighbours)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarAngerForget(TEXT("MA.Zombie.AngerForget"), GAngerForget,
		TEXT("Below this anger, with no target in view, a zombie forgets everything: target, last stimulus and the anger."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarForgetDelay(TEXT("MA.Zombie.ForgetDelay"), GForgetDelay,
		TEXT("Seconds of quiet (no sound, no sight) before anger below the forgetting line is wiped."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarAngerHysteresis(TEXT("MA.Zombie.AngerHysteresis"), GAngerHysteresis,
		TEXT("Anger points a state is kept below its threshold going down."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarAngerStep(TEXT("MA.Zombie.AngerStep"), GAngerStep,
		TEXT("Seconds between anger updates (0.1 = 10 Hz)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarGroanInterval(TEXT("MA.Zombie.GroanInterval"), GGroanInterval,
		TEXT("Seconds between the groans of a Frenzied zombie."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarGroanRadius(TEXT("MA.Zombie.GroanRadius"), GGroanRadius,
		TEXT("Metres a Frenzied zombie's groan carries (the rally radius)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarGroanEnergy(TEXT("MA.Zombie.GroanEnergy"), GGroanEnergy,
		TEXT("Energy E of a groan in the anger equation (a gunshot is 1)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarGroanCap(TEXT("MA.Zombie.GroanCap"), GGroanCap,
		TEXT("A groan never lifts a neighbour's anger above this: a pack cannot hold itself Frenzied."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarSightTraces(TEXT("MA.Zombie.SightTraces"), GSightTraces,
		TEXT("Visibility traces one anger step may spend on zombie sight (the rest wait for the next step)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarAngerDebug(TEXT("MA.Zombie.AngerDebug"), GAngerDebug,
		TEXT("1 = log the zombie anger counts per second."), ECVF_Cheat);

	constexpr float EyeHeightCm = 160.f;
	constexpr int32 MaxSoundsPerStep = 128;
	constexpr int32 MaxGroansPerStep = 8;
}

FMAZombieAngerTuning FMAZombieAngerTuning::FromCVars()
{
	FMAZombieAngerTuning T;
	T.HalfLifeSeconds = FMath::Max(GHalfLife, 0.f);
	T.SoundGain = FMath::Max(GSoundGain, 0.f);
	T.SoundCoreFraction = FMath::Max(GSoundCore, 0.001f);
	T.SightGainPerSecond = FMath::Max(GSightGain, 0.f);
	T.SightRangeCm = FMath::Max(GSightRange, 0.f);
	T.SightFovDegrees = FMath::Clamp(GSightFov, 0.f, 360.f);
	T.SuspiciousAnger = FMath::Clamp(GAngerSuspicious, 0.f, 100.f);
	// Thresholds must rise, or a state is skipped.
	T.HuntingAnger = FMath::Clamp(FMath::Max(GAngerHunting, T.SuspiciousAnger), 0.f, 100.f);
	T.FrenziedAnger = FMath::Clamp(FMath::Max(GAngerFrenzied, T.HuntingAnger), 0.f, 100.f);
	T.ForgetAnger = FMath::Clamp(FMath::Min(GAngerForget, T.SuspiciousAnger), 0.f, 100.f);
	T.ForgetDelaySeconds = FMath::Max(GForgetDelay, 0.f);
	T.HysteresisAnger = FMath::Max(GAngerHysteresis, 0.f);
	T.StepSeconds = FMath::Clamp(GAngerStep, 0.02f, 1.f);
	T.GroanIntervalSeconds = FMath::Max(GGroanInterval, 0.5f);
	T.GroanRadiusMeters = FMath::Max(GGroanRadius, 0.f);
	T.GroanEnergy = FMath::Max(GGroanEnergy, 0.f);
	T.GroanCapAnger = FMath::Clamp(GGroanCap, 0.f, 100.f);
	T.MaxTracesPerStep = FMath::Max(GSightTraces, 0);
	return T;
}

// ---------------------------------------------------------------------------------------------------------------------
// The pure model

namespace MAZombieAnger
{
	float DecayRate(float HalfLifeSeconds)
	{
		return HalfLifeSeconds > 0.f ? 0.69314718f / HalfLifeSeconds : 0.f;
	}

	float HalfLifeFor(const FMAZombieAngerTuning& Tuning, float ArchetypeHalfLife)
	{
		const float Scale = ArchetypeHalfLife > 0.f ? ArchetypeHalfLife / FMAZombieAngerTuning::ReferenceArchetypeHalfLife : 1.f;
		return Tuning.HalfLifeSeconds * Scale;
	}

	float LambdaFor(const FMAZombieAngerTuning& Tuning, float ArchetypeHalfLife, bool bTargetVisible)
	{
		return bTargetVisible ? 0.f : DecayRate(HalfLifeFor(Tuning, ArchetypeHalfLife));
	}

	float SoundGain(const FMAZombieAngerTuning& Tuning, float PeakEnergy, float DistanceMeters, float EffectiveRadiusMeters, float Sensitivity)
	{
		if (PeakEnergy <= 0.f || Sensitivity <= 0.f || EffectiveRadiusMeters <= 0.f)
		{
			return 0.f;
		}
		const float R0 = FMath::Max(Tuning.SoundCoreFraction * EffectiveRadiusMeters, 0.01f);
		const float Ratio = DistanceMeters / R0;
		return Tuning.SoundGain * PeakEnergy * Sensitivity / (1.f + Ratio * Ratio);
	}

	float Integrate(float Anger, float Lambda, float DeltaSeconds, float SoundGainSum, float SightGainPerSecond)
	{
		const float Decayed = Anger * FMath::Exp(-Lambda * DeltaSeconds);
		return FMath::Clamp(Decayed + SoundGainSum + SightGainPerSecond * DeltaSeconds, 0.f, 100.f);
	}

	EMAZombieAngerState StateFor(const FMAZombieAngerTuning& Tuning, float Anger, EMAZombieAngerState Previous)
	{
		const float Hyst = Tuning.HysteresisAnger;
		auto Reaches = [&](float Threshold, EMAZombieAngerState Level)
		{
			// Up at the threshold; a zombie already at or above this level stays until Hyst below it.
			return Anger >= Threshold || (static_cast<uint8>(Previous) >= static_cast<uint8>(Level) && Anger >= Threshold - Hyst);
		};
		if (Reaches(Tuning.FrenziedAnger, EMAZombieAngerState::Frenzied)) return EMAZombieAngerState::Frenzied;
		if (Reaches(Tuning.HuntingAnger, EMAZombieAngerState::Hunting)) return EMAZombieAngerState::Hunting;
		if (Reaches(Tuning.SuspiciousAnger, EMAZombieAngerState::Suspicious)) return EMAZombieAngerState::Suspicious;
		return EMAZombieAngerState::Dormant;
	}

	float GetSearchLookAroundSeconds(uint32 Seed)
	{
		const uint32 Hash = (Seed * 2654435761u) >> 8;
		return 8.f + 4.f * static_cast<float>(Hash & 0xFFFFu) / 65535.f;
	}

	float SecondsToCool(const FMAZombieAngerTuning& Tuning, float ArchetypeHalfLife, float From, float To)
	{
		const float Lambda = LambdaFor(Tuning, ArchetypeHalfLife, false);
		if (From <= To || To <= 0.f || Lambda <= 0.f)
		{
			return 0.f;
		}
		return FMath::Loge(From / To) / Lambda;
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The processor

UMAZombieAngerProcessor::UMAZombieAngerProcessor()
	: EntityQuery(*this)
{
	ExecutionFlags = static_cast<int32>(EProcessorExecutionFlags::Standalone | EProcessorExecutionFlags::Server);
	ProcessingPhase = EMassProcessingPhase::PostPhysics;
	bRequiresGameThreadExecution = true; // acoustic bus, traces, actors' attributes
	// After P052 has copied the actors into the entities: what it reads for an actor zombie is the actor's own anger.
	ExecutionOrder.ExecuteAfter.Add(UMAZombieRepresentationProcessor::StaticClass()->GetFName());
}

void UMAZombieAngerProcessor::ConfigureQueries(const TSharedRef<FMassEntityManager>& EntityManager)
{
	EntityQuery.AddTagRequirement<FMAZombieMassTag>(EMassFragmentPresence::All);
	EntityQuery.AddRequirement<FTransformFragment>(EMassFragmentAccess::ReadOnly);
	EntityQuery.AddRequirement<FMAZombieCombatFragment>(EMassFragmentAccess::ReadOnly);
	EntityQuery.AddRequirement<FMAZombieAngerFragment>(EMassFragmentAccess::ReadWrite);
	EntityQuery.AddConstSharedRequirement<FMAZombieMassParameters>(EMassFragmentPresence::All);
}

void UMAZombieAngerProcessor::InitializeInternal(UObject& Owner, const TSharedRef<FMassEntityManager>& EntityManager)
{
	Super::InitializeInternal(Owner, EntityManager);
	UWorld* World = Owner.GetWorld();
	CachedWorld = World;
	if (World)
	{
		if (UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>())
		{
			BatchHandle = Bus->OnBatch.AddUObject(this, &UMAZombieAngerProcessor::OnAcousticBatch);
			BoundBus = Bus;
		}
	}
}

void UMAZombieAngerProcessor::BeginDestroy()
{
	if (UMAAcousticSubsystem* Bus = BoundBus.Get())
	{
		Bus->OnBatch.Remove(BatchHandle);
	}
	BatchHandle.Reset();
	Super::BeginDestroy();
}

const FMAZombieAngerTuning& UMAZombieAngerProcessor::GetTuning()
{
	if (bHasTuningOverride)
	{
		return TuningOverride;
	}
	TuningScratch = FMAZombieAngerTuning::FromCVars();
	return TuningScratch;
}

void UMAZombieAngerProcessor::OnAcousticBatch(const FMAAcousticEvent* Events, int32 Num)
{
	QueueSounds(Events, Num);
}

void UMAZombieAngerProcessor::QueueSounds(const FMAAcousticEvent* Events, int32 Num)
{
	for (int32 i = 0; i < Num; ++i)
	{
		const FMAAcousticEvent& Event = Events[i];
		// Our own groans come back over the bus: they were applied to the neighbours already, once, by RunStep.
		bool bEcho = false;
		if (Event.Kind == EMAAcousticKind::Custom)
		{
			for (int32 g = 0; g < GroanEchoes.Num(); ++g)
			{
				if (FVector::DistSquared(GroanEchoes[g], Event.Origin) < 1.0)
				{
					bEcho = true;
					break;
				}
			}
		}
		if (!bEcho)
		{
			PendingSounds.Add(Event);
		}
	}
	if (PendingSounds.Num() > MaxSoundsPerStep)
	{
		PendingSounds.RemoveAt(0, PendingSounds.Num() - MaxSoundsPerStep, EAllowShrinking::No); // the newest are kept
	}
}

FMAZombieSight UMAZombieAngerProcessor::DefaultSight(UWorld* World, const FMAZombieAngerTuning& Tuning, const FVector& FeetCm, const FVector& Forward)
{
	FMAZombieSight Result;
	if (TraceBudgetLeft <= 0)
	{
		return Result; // out of traces this step: judged blind until the cursor reaches it again
	}
	const FVector Eye = FeetCm + FVector(0.0, 0.0, EyeHeightCm);
	const float RangeSq = FMath::Square(Tuning.SightRangeCm);
	const float CosHalfFov = FMath::Cos(FMath::DegreesToRadians(Tuning.SightFovDegrees * 0.5f));
	float BestDistSq = RangeSq;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		const APawn* Pawn = It->IsValid() ? It->Get()->GetPawn() : nullptr;
		if (!Pawn)
		{
			continue;
		}
		const FVector Chest = Pawn->GetActorLocation();
		const FVector ToTarget = Chest - Eye;
		const float DistSq = static_cast<float>(ToTarget.SizeSquared());
		if (DistSq >= BestDistSq || DistSq < 1.f)
		{
			continue;
		}
		if (FVector::DotProduct(Forward, ToTarget.GetSafeNormal()) < CosHalfFov)
		{
			continue;
		}
		if (TraceBudgetLeft <= 0)
		{
			break; // out of traces this step: the zombie is judged blind until the cursor reaches it again
		}
		--TraceBudgetLeft;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(MAZombieSight), false, Pawn);
		FHitResult Hit;
		if (!World->LineTraceSingleByChannel(Hit, Eye, Chest, ECC_Visibility, Query))
		{
			BestDistSq = DistSq;
			Result.bVisible = true;
			Result.TargetLocationCm = Chest;
			Result.Target = const_cast<APawn*>(Pawn);
		}
	}
	return Result;
}

void UMAZombieAngerProcessor::Execute(FMassEntityManager& EntityManager, FMassExecutionContext& Context)
{
	UWorld* World = Context.GetWorld();
	if (!World)
	{
		World = GetWorld();
	}
	if (!World)
	{
		return;
	}
	CachedWorld = World;

	const FMAZombieAngerTuning& Tuning = GetTuning();
	Accumulator += Context.GetDeltaTimeSeconds();
	if (Accumulator < Tuning.StepSeconds - 1e-4f)
	{
		return; // between two 10 Hz steps: nothing to do
	}
	const float DeltaSeconds = FMath::Min(Accumulator, 1.f); // a long hitch is one long step, the exponential is exact anyway
	Accumulator = 0.f;
	LastStepTime += DeltaSeconds;

	// Drop the remembered states of entities that are gone (destroyed corpses, a rebuilt world).
	for (auto It = LastStates.CreateIterator(); It; ++It)
	{
		if (!EntityManager.IsEntityValid(It.Key()))
		{
			It.RemoveCurrent();
		}
	}

	Entries.Reset();
	EntityQuery.ForEachEntityChunk(Context, [this](FMassExecutionContext& ChunkContext)
	{
		const TConstArrayView<FTransformFragment> Transforms = ChunkContext.GetFragmentView<FTransformFragment>();
		const TConstArrayView<FMAZombieCombatFragment> Combats = ChunkContext.GetFragmentView<FMAZombieCombatFragment>();
		const TArrayView<FMAZombieAngerFragment> Angers = ChunkContext.GetMutableFragmentView<FMAZombieAngerFragment>();
		const FMAZombieMassParameters& Params = ChunkContext.GetConstSharedFragment<FMAZombieMassParameters>();

		for (FMassExecutionContext::FEntityIterator It = ChunkContext.CreateEntityIterator(); It; ++It)
		{
			if (Combats[It].bDead)
			{
				continue; // a corpse neither hears nor groans
			}
			const FMassEntityHandle Entity = ChunkContext.GetEntity(It);
			FEntry& Entry = Entries.AddDefaulted_GetRef();
			Entry.Entity = Entity;
			Entry.Anger = &Angers[It];
			Entry.Params = &Params;
			Entry.FeetCm = Transforms[It].GetTransform().GetLocation();
			Entry.Forward = Transforms[It].GetTransform().GetRotation().GetForwardVector();
			const EMAZombieAngerState* LastState = LastStates.Find(Entity);
			Entry.Before = LastState ? *LastState : Angers[It].State;
			Entry.Index = static_cast<uint32>(Entry.Entity.Index);
		}
	});

	RunStep(World, Tuning, DeltaSeconds, LastStepTime);
	PushToActors(Tuning);
	for (const FEntry& Entry : Entries)
	{
		if (Entry.Anger)
		{
			LastStates.Add(Entry.Entity, Entry.Anger->State);
		}
	}

	if (GAngerDebug != 0)
	{
		int32 Counts[4] = { 0, 0, 0, 0 };
		for (const FEntry& Entry : Entries)
		{
			++Counts[static_cast<int32>(Entry.Anger->State)];
		}
		UE_LOG(LogMAZombieAnger, Display, TEXT("anger step %d: %d zombies, dormant %d suspicious %d hunting %d frenzied %d"),
			StepCount, Entries.Num(), Counts[0], Counts[1], Counts[2], Counts[3]);
	}
}

void UMAZombieAngerProcessor::RunStep(UWorld* World, const FMAZombieAngerTuning& Tuning, float DeltaSeconds, double SimTime)
{
	++StepCount;
	LastStepEntities = Entries.Num();
	const UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>();

	// Echoes of our groans only matter until the bus has delivered them (a frame or two).
	for (int32 g = GroanEchoes.Num() - 1; g >= 0; --g)
	{
		if (SimTime - GroanEchoTimes[g] > 1.0)
		{
			GroanEchoes.RemoveAtSwap(g, EAllowShrinking::No);
			GroanEchoTimes.RemoveAtSwap(g, EAllowShrinking::No);
		}
	}

	TraceBudgetLeft = Tuning.MaxTracesPerStep;

	TArray<FVector> StimulusLocation;
	TArray<float> StimulusGain;
	StimulusLocation.Init(FVector::ZeroVector, Entries.Num());
	StimulusGain.Init(0.f, Entries.Num());
	TArray<FMAZombieSight> Sights;
	Sights.SetNum(Entries.Num());

	// 1. Sounds: sum_e Gain * E * S / (1 + (d / R0)^2). Hear() decides who hears an event and cuts the radius through a wall.
	for (int32 i = 0; i < Entries.Num(); ++i)
	{
		FEntry& Entry = Entries[i];
		const float Sensitivity = Entry.Params->HearingSensitivity * Entry.Params->AngerGainScale;
		const bool bIndoor = Bus ? Bus->IsIndoor(Entry.FeetCm) : false;
		for (const FMAAcousticEvent& Event : PendingSounds)
		{
			const FMAAcousticHeard Heard = Bus ? Bus->Hear(Event, Entry.FeetCm, bIndoor) : FMAAcousticHeard();
			if (Heard.Energy <= 0.f)
			{
				continue;
			}
			const float EffectiveRadius = Event.MaxRadiusMeters * (Heard.bDamped ? UMAAcousticSubsystem::WallDampening : 1.f);
			const float Gain = MAZombieAnger::SoundGain(Tuning, Event.PeakEnergy, Heard.DistanceMeters, EffectiveRadius, Sensitivity);
			Entry.Sound += Gain;
			if (Gain > StimulusGain[i])
			{
				StimulusGain[i] = Gain;
				StimulusLocation[i] = Event.Origin;
			}
		}
	}
	PendingSounds.Reset();

	// 2. Sight. A bound resolver (P058) answers from its own cache for every zombie: no traces here.
	//    The fallback sight spends at most MaxTracesPerStep traces and the start of the scan moves on by the
	//    number of zombies actually visited, so a crowd larger than the budget is covered in turn.
	const int32 SightNum = Entries.Num();
	if (SightResolver)
	{
		for (int32 i = 0; i < SightNum; ++i)
		{
			FEntry& Entry = Entries[i];
			Sights[i] = SightResolver(Entry.Entity, Entry.FeetCm, Entry.Forward);
			Entry.bSees = Sights[i].bVisible;
		}
	}
	else if (Tuning.MaxTracesPerStep > 0)
	{
		int32 Visited = 0;
		for (int32 k = 0; k < SightNum; ++k)
		{
			if (TraceBudgetLeft <= 0)
			{
				break; // out of traces: the rest of the crowd is blind until the starting point comes round
			}
			const int32 i = (TraceCursor + k) % SightNum;
			FEntry& Entry = Entries[i];
			Sights[i] = DefaultSight(World, Tuning, Entry.FeetCm, Entry.Forward);
			Entry.bSees = Sights[i].bVisible;
			++Visited;
		}
		if (SightNum > 0)
		{
			TraceCursor = (TraceCursor + FMath::Max(Visited, 1)) % SightNum;
		}
	}

	// 3. Groans of the zombies that were Frenzied: their neighbours' gain (computed before anyone's state changes this step).
	TArray<FVector> Groaned;
	for (FEntry& Entry : Entries)
	{
		if (Entry.Before != EMAZombieAngerState::Frenzied)
		{
			continue;
		}
		// Stateless schedule: a groan falls in this step when the per-zombie clock crosses a multiple of the interval.
		const double Phase = Tuning.GroanIntervalSeconds * (static_cast<double>(((Entry.Index * 2654435761u) >> 8) & 0xFFFFu) / 65535.0);
		const double Now = SimTime + Phase;
		if (FMath::FloorToDouble(Now / Tuning.GroanIntervalSeconds) == FMath::FloorToDouble((Now - DeltaSeconds) / Tuning.GroanIntervalSeconds))
		{
			continue;
		}
		Entry.bGroans = true;
		Groaned.Add(Entry.FeetCm);
	}
	const float GroanRadiusCm = Tuning.GroanRadiusMeters * 100.f;
	for (const FEntry& Groaner : Entries)
	{
		if (!Groaner.bGroans)
		{
			continue;
		}
		for (int32 i = 0; i < Entries.Num(); ++i)
		{
			FEntry& Hearer = Entries[i];
			if (Hearer.Entity == Groaner.Entity)
			{
				continue; // never its own groan
			}
			const double DistSq = FVector::DistSquared(Groaner.FeetCm, Hearer.FeetCm);
			if (DistSq >= static_cast<double>(GroanRadiusCm) * GroanRadiusCm)
			{
				continue;
			}
			const float DistM = static_cast<float>(FMath::Sqrt(DistSq)) * 0.01f;
			const float Gain = MAZombieAnger::SoundGain(Tuning, Tuning.GroanEnergy, DistM, Tuning.GroanRadiusMeters,
				Hearer.Params->HearingSensitivity * Hearer.Params->AngerGainScale);
			Hearer.Rally += Gain;
			if (Gain > StimulusGain[i])
			{
				StimulusGain[i] = Gain;
				StimulusLocation[i] = Groaner.FeetCm;
			}
		}
	}

	// 4. The equation, then state, memory and the forgetting.
	for (int32 i = 0; i < Entries.Num(); ++i)
	{
		FEntry& Entry = Entries[i];
		FMAZombieAngerFragment& Anger = *Entry.Anger;
		const float Lambda = MAZombieAnger::LambdaFor(Tuning, Entry.Params->AngerHalfLifeSeconds, Entry.bSees);
		const float SightGain = Entry.bSees ? Tuning.SightGainPerSecond * Entry.Params->AngerGainScale : 0.f;
		float NewAnger = MAZombieAnger::Integrate(Anger.AngerLevel, Lambda, DeltaSeconds, Entry.Sound, SightGain);
		if (Entry.Rally > 0.f && NewAnger < Tuning.GroanCapAnger)
		{
			NewAnger = FMath::Min(NewAnger + Entry.Rally, Tuning.GroanCapAnger); // rally lifts to Hunting at most
		}
		if (NewAnger < 0.01f)
		{
			NewAnger = 0.f;
		}
		Anger.AngerLevel = NewAnger;

		const bool bStimulated = Entry.bSees || StimulusGain[i] > 0.05f;
		Anger.TimeSinceStimulus = bStimulated ? 0.f : Anger.TimeSinceStimulus + DeltaSeconds;
		if (Entry.bSees)
		{
			Anger.LastStimulusLocation = Sights[i].TargetLocationCm;
			Anger.bHasStimulus = true;
			Anger.TargetActorWeak = Sights[i].Target;
		}
		else
		{
			// FLASH-02: sight lost. Drop the live actor so pursuit/attack fall back to the last seen/heard place
			// instead of following the survivor through walls.
			Anger.TargetActorWeak.Reset();
			if (StimulusGain[i] > 0.05f)
			{
				Anger.LastStimulusLocation = StimulusLocation[i];
				Anger.bHasStimulus = true;
			}
		}

		if (!bStimulated && Anger.AngerLevel < Tuning.ForgetAnger && Anger.TimeSinceStimulus >= Tuning.ForgetDelaySeconds)
		{
			// Cooled below the forgetting line (only while nothing is feeding it: a faint sound heard for the first time builds up from zero): no target, no place to go back to, no anger. It wanders again.
			Anger.AngerLevel = 0.f;
			Anger.TargetActorWeak.Reset();
			Anger.LastStimulusLocation = FVector::ZeroVector;
			Anger.bHasStimulus = false;
			Anger.TimeSinceStimulus = 0.f;
		}
		Anger.State = MAZombieAnger::StateFor(Tuning, Anger.AngerLevel, Entry.Before);
	}

	// 5. The groans of this step, on the bus too (audio, other listeners). The ones we already applied are marked as echoes.
	int32 Groans = 0;
	for (const FEntry& Entry : Entries)
	{
		if (Entry.bGroans && Groans < MaxGroansPerStep)
		{
			++Groans;
			GroanEchoes.Add(Entry.FeetCm);
			GroanEchoTimes.Add(SimTime);
			UMAAcousticSubsystem::Emit(World, EMAAcousticKind::Custom, Entry.FeetCm, nullptr, false, Tuning.GroanEnergy, Tuning.GroanRadiusMeters);
		}
	}
}

void UMAZombieAngerProcessor::PushToActors(const FMAZombieAngerTuning& Tuning)
{
	UWorld* World = CachedWorld.Get();
	if (!World)
	{
		return;
	}
	UMAZombieRepresentationProcessor* Rep = Representation.Get();
	if (!Rep && !bRepresentationSearched && World->GetTimeSeconds() >= NextRepresentationSearch)
	{
		NextRepresentationSearch = World->GetTimeSeconds() + 2.0;
		for (TObjectIterator<UMAZombieRepresentationProcessor> It; It; ++It)
		{
			if (!It->HasAnyFlags(RF_ClassDefaultObject) && It->GetWorld() == World)
			{
				Representation = *It;
				Rep = *It;
				break;
			}
		}
	}
	if (!Rep)
	{
		return;
	}
	for (const FEntry& Entry : Entries)
	{
		AMAZombieCharacter* Zombie = Rep->GetActorOf(Entry.Entity);
		if (!Zombie)
		{
			continue;
		}
		if (UAbilitySystemComponent* Abilities = Zombie->GetAbilitySystemComponent())
		{
			Abilities->SetNumericAttributeBase(UMAZombieAttributeSet::GetAngerAttribute(), Entry.Anger->AngerLevel);
		}
		const bool bWasChasing = Entry.Before == EMAZombieAngerState::Hunting || Entry.Before == EMAZombieAngerState::Frenzied;
		const bool bChasing = Entry.Anger->State == EMAZombieAngerState::Hunting || Entry.Anger->State == EMAZombieAngerState::Frenzied;
		if (bWasChasing != bChasing)
		{
			Zombie->SetChasing(bChasing);
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The no-PIE self-test

FString UMAZombieAngerTools::RunAngerSelfTest()
{
	FString Log;
	bool bPass = true;
	auto Line = [&Log](const FString& Text)
	{
		Log += Text + TEXT("\n");
		UE_LOG(LogMAZombieAnger, Display, TEXT("%s"), *Text);
	};
	auto Check = [&](bool bCondition, const FString& What)
	{
		bPass &= bCondition;
		Line(FString::Printf(TEXT("  [%s] %s"), bCondition ? TEXT("ok") : TEXT("FAIL"), *What));
	};

	if (!GEngine)
	{
		return TEXT("FAIL: no engine");
	}

	FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MAZombieAngerTestWorld"));
	if (!World)
	{
		GEngine->DestroyWorldContext(World);
		return TEXT("FAIL: could not create a test world");
	}
	WorldContext.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();

	UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>();
	if (!Bus)
	{
		Line(TEXT("FAIL: the test world has no UMAAcousticSubsystem"));
		bPass = false;
	}
	else
	{
		// The building: everything east of x = 1500 cm is indoors (the shots are outdoors, at the origin).
		Bus->SetIndoorResolver([](const FVector& Location) { return Location.X > 1500.0; });

		TSharedRef<FMassEntityManager> Manager = MakeShared<FMassEntityManager>(World);
		Manager->Initialize(FMassEntityManagerStorageInitParams(TInPlaceType<FMassEntityManager_InitParams_Concurrent>()));
		UMAZombieAngerProcessor* Processor = NewObject<UMAZombieAngerProcessor>(World);
		Processor->CallInitialize(World, Manager);
		Processor->SetRepresentationProcessor(nullptr);
		Processor->SetSightResolver([](FMassEntityHandle, const FVector&, const FVector&) { return FMAZombieSight(); }); // nobody sees anyone in this test

		const FMAZombieAngerTuning Tuning = FMAZombieAngerTuning::FromCVars();
		FMAZombieMassParameters Params; // the Shambler defaults: sensitivity 1, gain scale 1, half-life 12 (the CVar's 18 s then applies as is)
		Params.AngerHalfLifeSeconds = FMAZombieAngerTuning::ReferenceArchetypeHalfLife;
		Params.ZombieClass = EMAZombieClass::Shambler;

		struct FProbe { const TCHAR* Name; FVector Feet; FMassEntityHandle Entity; };
		TArray<FProbe> Probes = {
			{ TEXT("NEAR  ~24 m open "), FVector(0.0, 2000.0, 0.0), FMassEntityHandle() },
			{ TEXT("WALL  ~35 m indoor"), FVector(3000.0, 0.0, 0.0), FMassEntityHandle() },
			{ TEXT("FAR   ~97 m open "), FVector(0.0, -10000.0, 0.0), FMassEntityHandle() },
		};
		for (FProbe& Probe : Probes)
		{
			FMAZombieCombatFragment CombatInit;
			const FMassEntityHandle Entity = Manager->MakeEntityBuilder()
				.Add<FTransformFragment>(FTransform(Probe.Feet))
				.Add<FMassVelocityFragment>()
				.Add<FMAZombieMassTag>()
				.Add<FMAZombieCombatFragment>(CombatInit)
				.Add<FMAZombieAngerFragment>()
				.Add<FMAZombieMassParameters>(Params)
				.Commit();
			Probe.Entity = Entity;
			Check(Manager->IsEntityValid(Entity), FString::Printf(TEXT("entity %s built"), Probe.Name));
		}

		Line(FString::Printf(TEXT("model: half-life %.1f s, sound gain %.1f, core %.2f x radius, thresholds %.0f/%.0f/%.0f, forget < %.0f, step %.2f s"),
			Tuning.HalfLifeSeconds, Tuning.SoundGain, Tuning.SoundCoreFraction, Tuning.SuspiciousAnger, Tuning.HuntingAnger, Tuning.FrenziedAnger, Tuning.ForgetAnger, Tuning.StepSeconds));
		Line(FString::Printf(TEXT("implied cool-down: 100 -> 45 in %.1f s, 45 -> 15 in %.1f s, 15 -> 10 in %.1f s (no target in view)"),
			MAZombieAnger::SecondsToCool(Tuning, 12.f, 100.f, Tuning.HuntingAnger), MAZombieAnger::SecondsToCool(Tuning, 12.f, Tuning.HuntingAnger, Tuning.SuspiciousAnger),
			MAZombieAnger::SecondsToCool(Tuning, 12.f, Tuning.SuspiciousAnger, Tuning.ForgetAnger)));

		auto StateName = [](EMAZombieAngerState State)
		{
			switch (State)
			{
			case EMAZombieAngerState::Dormant: return TEXT("Dormant");
			case EMAZombieAngerState::Suspicious: return TEXT("Suspicious");
			case EMAZombieAngerState::Hunting: return TEXT("Hunting");
			default: return TEXT("Frenzied");
			}
		};
		auto Read = [&](int32 Probe) -> const FMAZombieAngerFragment&
		{
			return Manager->GetFragmentDataChecked<FMAZombieAngerFragment>(Probes[Probe].Entity);
		};

		// A scripted run: 0..3 s a burst of rifle shots from the origin, 4 per second; then silence until 120 s. 0.1 s steps.
		const float Dt = 0.1f;
		const float BurstEnd = 3.f;
		const float RunEnd = 120.f;
		float Peak[3] = { 0.f, 0.f, 0.f };
		float TimeAtState[3][4]; // first time each probe was at each state on the way down after the burst (-1 = never)
		for (auto& Row : TimeAtState) { for (float& V : Row) { V = -1.f; } }
		bool bMemoryAtSuspicious[3] = { false, false, false };
		bool bForgotten[3] = { false, false, false };
		float ForgetTime[3] = { -1.f, -1.f, -1.f };
		float TimeBelowHunting[3] = { -1.f, -1.f, -1.f };

		Line(TEXT("--- time series: anger of the three zombies (shots every 0.25 s from t=0 to t=3, then silence)"));
		Line(TEXT("   t(s) | NEAR 20 m open       | WALL 30 m indoor     | FAR 100 m open"));

		int32 Shots = 0;
		const FVector ShotOrigin(-500.0, -300.0, 0.0); // not the world origin: a stimulus location of exactly zero means "no memory"
		const int32 TotalSteps = FMath::RoundToInt(RunEnd / Dt);
		for (int32 Step = 0; Step < TotalSteps; ++Step)
		{
			const float T = Step * Dt;
			// Two steps of 0.1 s are 0.2 s: shots at multiples of 0.25 s fall into the step that contains them.
			while (T <= BurstEnd && Shots * 0.25f < T + Dt - 1e-4f && Shots * 0.25f <= BurstEnd)
			{
				UMAAcousticSubsystem::Emit(World, EMAAcousticKind::GunAssaultRifle, ShotOrigin, nullptr, false, 1.f);
				++Shots;
			}
			World->Tick(LEVELTICK_All, Dt); // the bus flushes its pending events on its tick, the processor gets them through OnBatch
			UE::Mass::FProcessingContext Context(Manager, Dt);
			UE::Mass::Executor::Run(*Processor, Context);

			for (int32 p = 0; p < 3; ++p)
			{
				const FMAZombieAngerFragment& A = Read(p);
				Peak[p] = FMath::Max(Peak[p], A.AngerLevel);
				if (T >= BurstEnd)
				{
					const int32 S = static_cast<int32>(A.State);
					if (TimeAtState[p][S] < 0.f)
					{
						TimeAtState[p][S] = T;
					}
					if (A.State == EMAZombieAngerState::Suspicious && A.bHasStimulus)
					{
						bMemoryAtSuspicious[p] = true;
					}
					if (TimeBelowHunting[p] < 0.f && A.AngerLevel < Tuning.HuntingAnger && Peak[p] >= Tuning.HuntingAnger)
					{
						TimeBelowHunting[p] = T;
					}
					if (!bForgotten[p] && Peak[p] >= Tuning.SuspiciousAnger && A.AngerLevel == 0.f && !A.bHasStimulus && !A.TargetActorWeak.IsValid())
					{
						bForgotten[p] = true;
						ForgetTime[p] = T;
					}
				}
			}
			// A printed row every 0.5 s for the first 8 s, then every 5 s.
			if ((Step % 5) == 4 && Step < 80 || (Step % 50) == 49 || Step == TotalSteps - 1)
			{
				Line(FString::Printf(TEXT("  %5.1f | %5.1f %-10s %s | %5.1f %-10s %s | %5.1f %-10s %s"), T + Dt,
					Read(0).AngerLevel, StateName(Read(0).State), !Read(0).bHasStimulus ? TEXT("-") : TEXT("m"),
					Read(1).AngerLevel, StateName(Read(1).State), !Read(1).bHasStimulus ? TEXT("-") : TEXT("m"),
					Read(2).AngerLevel, StateName(Read(2).State), !Read(2).bHasStimulus ? TEXT("-") : TEXT("m")));
			}
		}

		Line(FString::Printf(TEXT("shots fired: %d; processor steps run: %d (entities per step %d)"), Shots, Processor->GetStepCount(), Processor->GetLastStepEntityCount()));
		for (int32 p = 0; p < 3; ++p)
		{
			Line(FString::Printf(TEXT("%s: peak anger %.1f | after silence: Hunting<%.0f at %.1f s, Suspicious first seen %.1f s, Dormant first seen %.1f s, forgotten (anger 0, memory wiped) at %.1f s"),
				Probes[p].Name, Peak[p], Tuning.HuntingAnger, TimeBelowHunting[p], TimeAtState[p][1], TimeAtState[p][0], ForgetTime[p]));
		}

		// SPECS 4.1: the more we shoot the angrier. 4.1/4.2: near > through-wall > far; cool down back through Search to Dormant and cleared.
		Check(Peak[0] >= Tuning.FrenziedAnger, TEXT("NEAR reaches Frenzied under sustained fire (the more we shoot, the angrier)"));
		Check(Peak[0] > Peak[1] && Peak[1] > Peak[2], TEXT("anger ordered NEAR > behind-the-wall > FAR from the same shots"));
		Check(Peak[1] < Peak[0] * 0.5f, TEXT("the wall cuts the through-wall zombie's anger to under half of the open zombie at the same distance class"));
		Check(Peak[2] > 0.f, TEXT("even FAR (100 m, inside the rifle's 125 m) hears it"));
		Check(TimeBelowHunting[0] > 0.f && TimeAtState[0][1] > 0.f, TEXT("NEAR cools: Frenzied -> Hunting -> Suspicious (search) after the shooting stops"));
		Check(bMemoryAtSuspicious[0], TEXT("NEAR keeps LastStimulusLocation while Suspicious (it walks there and searches)"));
		Check(TimeAtState[0][0] > TimeAtState[0][1], TEXT("NEAR reaches Dormant only after Suspicious"));
		Check(bForgotten[0] && bForgotten[1] && bForgotten[2], TEXT("all three are cleared (anger 0, no memory) once cooled below the forgetting line"));
		Check(Read(0).State == EMAZombieAngerState::Dormant && Read(1).State == EMAZombieAngerState::Dormant && Read(2).State == EMAZombieAngerState::Dormant, TEXT("all Dormant at the end of the quiet"));
		Check(Processor->GetStepCount() >= TotalSteps - 1, TEXT("the update ran at 10 Hz (one step per 0.1 s)"));

		// The pure model: lambda is zero in sight, the equation integrates exactly, the search time is 8-12 s.
		Check(MAZombieAnger::LambdaFor(Tuning, 12.f, true) == 0.f && MAZombieAnger::LambdaFor(Tuning, 12.f, false) > 0.f, TEXT("lambda = 0 while the target is in sight, ln2 / T_half otherwise"));
		const float Half = MAZombieAnger::Integrate(80.f, MAZombieAnger::LambdaFor(Tuning, 12.f, false), Tuning.HalfLifeSeconds, 0.f, 0.f);
		Check(FMath::IsNearlyEqual(Half, 40.f, 0.01f), FString::Printf(TEXT("80 halves to %.2f after T_half = %.0f s"), Half, Tuning.HalfLifeSeconds));
		bool bSearchRange = true;
		for (uint32 Seed = 0; Seed < 200; ++Seed)
		{
			const float Look = MAZombieAnger::GetSearchLookAroundSeconds(Seed);
			bSearchRange &= (Look >= 8.f && Look <= 12.f);
		}
		Check(bSearchRange, TEXT("look-around time 8-12 s for every zombie"));

		// Sight: a zombie that sees the target does not cool, and gains; then loses sight and cools. Rally: a Frenzied one groans.
		Line(TEXT("--- sight (lambda = 0) and rally (groan within 18 m)"));
		bool bSees = true;
		Processor->SetSightResolver([&](FMassEntityHandle Entity, const FVector&, const FVector&)
		{
			FMAZombieSight Sight;
			Sight.bVisible = bSees && Entity == Probes[0].Entity;
			Sight.TargetLocationCm = FVector(500.0, 500.0, 0.0);
			return Sight;
		});
		Manager->GetFragmentDataChecked<FMAZombieAngerFragment>(Probes[0].Entity).AngerLevel = 30.f;
		Manager->GetFragmentDataChecked<FMAZombieAngerFragment>(Probes[0].Entity).State = EMAZombieAngerState::Suspicious;
		Manager->GetFragmentDataChecked<FTransformFragment>(Probes[1].Entity).GetMutableTransform().SetLocation(FVector(0.0, 2400.0, 0.0)); // 4 m from probe 0... into the groan radius
		Manager->GetFragmentDataChecked<FMAZombieAngerFragment>(Probes[1].Entity) = FMAZombieAngerFragment();
		for (int32 Step = 0; Step < 100; ++Step) // 10 s in sight
		{
			World->Tick(LEVELTICK_All, Dt);
			UE::Mass::FProcessingContext Context(Manager, Dt);
			UE::Mass::Executor::Run(*Processor, Context);
		}
		const float InSight = Read(0).AngerLevel;
		Line(FString::Printf(TEXT("after 10 s in sight: NEAR anger %.1f (%s), target memory %s"), InSight, StateName(Read(0).State), !Read(0).bHasStimulus ? TEXT("none") : TEXT("kept")));
		Check(InSight >= 99.f, TEXT("anger climbs while the target is in sight (gain only, no decay)"));
		Check(Read(1).AngerLevel > 5.f, FString::Printf(TEXT("the Frenzied zombie's groans rallied the neighbour 4 m away (anger %.1f)"), Read(1).AngerLevel));
		Check(Read(1).AngerLevel <= Tuning.GroanCapAnger + 0.01f, TEXT("rally never lifts a neighbour above the groan cap"));
		bSees = false;
		for (int32 Step = 0; Step < 100; ++Step) // 10 s out of sight
		{
			World->Tick(LEVELTICK_All, Dt);
			UE::Mass::FProcessingContext Context(Manager, Dt);
			UE::Mass::Executor::Run(*Processor, Context);
		}
		const float AfterLoss = Read(0).AngerLevel;
		Line(FString::Printf(TEXT("10 s after losing sight: NEAR anger %.1f (%s)"), AfterLoss, StateName(Read(0).State)));
		const float Expected = InSight * FMath::Pow(0.5f, 10.f / Tuning.HalfLifeSeconds);
		Check(FMath::IsNearlyEqual(AfterLoss, Expected, 1.5f), FString::Printf(TEXT("out of sight it cools by the half-life: %.1f expected, %.1f measured"), Expected, AfterLoss));

		Processor->ConditionalBeginDestroy();
		Manager->Deinitialize();
	}

	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);

	Log = FString::Printf(TEXT("%s: P056 anger self-test\n"), bPass ? TEXT("PASS") : TEXT("FAIL")) + Log;
	UE_LOG(LogMAZombieAnger, Display, TEXT("P056 anger self-test: %s"), bPass ? TEXT("PASS") : TEXT("FAIL"));
	return Log;
}
