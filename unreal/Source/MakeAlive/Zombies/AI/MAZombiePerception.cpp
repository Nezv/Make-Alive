#include "Zombies/AI/MAZombiePerception.h"
#include "City/Runtime/MACityCrops.h"

#include "DrawDebugHelpers.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "MassCommonFragments.h"
#include "MassExecutionContext.h"
#include "UObject/UObjectIterator.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Physics/MAPhysicsTypes.h"
#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"
#include "MALightingRig.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(MAZombiePerception)

DEFINE_LOG_CATEGORY_STATIC(LogMAZombiePerception, Log, All);

namespace
{
	int32 GSightDebug = 0;
	FAutoConsoleVariableRef CVarSightDebug(TEXT("MA.Zombie.SightDebug"), GSightDebug,
		TEXT("1 = draw each zombie's sight cone (green; red while it sees a survivor) and peripheral ring."), ECVF_Cheat);

	constexpr float EyeHeightCm = 160.f;          // the zombie's eyes above its feet (the same as P056's sight)
	constexpr float SurvivorGatherSeconds = 0.2f; // the survivor snapshot refreshes at the check cadence, not per frame
}

// ---------------------------------------------------------------------------------------------------------------------
// The pure arithmetic (shared by the processor and testable on its own)

namespace MAZombiePerception
{
	float RangeScale(bool bFlashlightOn, bool bCrouched, float BushRangeScale, float FlashlightScale, float CrouchScale)
	{
		const float Flash = bFlashlightOn ? FlashlightScale : 1.f;
		const float Crouch = bCrouched ? CrouchScale : 1.f;
		return Flash * Crouch * FMath::Max(BushRangeScale, 0.f);
	}

	float EffectiveRangeCm(float BaseRangeCm, bool bFlashlightOn, bool bCrouched, float BushRangeScale, float FlashlightScale, float CrouchScale)
	{
		return BaseRangeCm * RangeScale(bFlashlightOn, bCrouched, BushRangeScale, FlashlightScale, CrouchScale);
	}

	bool IsInCone(const FVector& Forward, const FVector& FromPoint, const FVector& ToPoint, float ConeAngleDegrees)
	{
		if (Forward.IsNearlyZero() || ConeAngleDegrees <= 0.f)
		{
			return false;
		}
		const FVector ToTarget = ToPoint - FromPoint;
		if (ToTarget.IsNearlyZero())
		{
			return false;
		}
		const float CosHalfCone = FMath::Cos(FMath::DegreesToRadians(ConeAngleDegrees * 0.5f));
		return FVector::DotProduct(Forward.GetSafeNormal(), ToTarget.GetSafeNormal()) >= CosHalfCone;
	}

	bool IsBeamOnFace(const FVector& BeamOrigin, const FVector& BeamDir, const FVector& FacePoint, float BeamRangeCm, float BeamAngleDegrees)
	{
		if (BeamDir.IsNearlyZero() || BeamRangeCm <= 0.f)
		{
			return false;
		}
		const FVector ToFace = FacePoint - BeamOrigin;
		if (ToFace.IsNearlyZero() || ToFace.Size() > BeamRangeCm)
		{
			return false;
		}
		const float CosBeam = FMath::Cos(FMath::DegreesToRadians(BeamAngleDegrees));
		return FVector::DotProduct(BeamDir.GetSafeNormal(), ToFace.GetSafeNormal()) >= CosBeam;
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The processor

UMAZombiePerceptionProcessor::UMAZombiePerceptionProcessor()
	: EntityQuery(*this)
{
	ExecutionFlags = static_cast<int32>(EProcessorExecutionFlags::Standalone | EProcessorExecutionFlags::Server);
	ProcessingPhase = EMassProcessingPhase::PostPhysics;
	bRequiresGameThreadExecution = true; // traces, survivor actors, the lighting rig
	// W003: explicit, the same auto-registration as P052/P054/P056 (also the UMassProcessor default in 5.8):
	// UMassEntitySettings puts every auto-register processor of this phase into the global list the game
	// world's MassSimulationSubsystem ticks, so perception runs in game worlds with no level setup file.
	bAutoRegisterWithProcessingPhases = true;
	// After P052 has synced the entities from their actors, before P056 reads the sight (and the spike).
	ExecutionOrder.ExecuteAfter.Add(UMAZombieRepresentationProcessor::StaticClass()->GetFName());
	ExecutionOrder.ExecuteBefore.Add(UMAZombieAngerProcessor::StaticClass()->GetFName());
}

void UMAZombiePerceptionProcessor::ConfigureQueries(const TSharedRef<FMassEntityManager>& EntityManager)
{
	EntityQuery.AddTagRequirement<FMAZombieMassTag>(EMassFragmentPresence::All);
	EntityQuery.AddRequirement<FTransformFragment>(EMassFragmentAccess::ReadOnly);
	EntityQuery.AddRequirement<FMAZombieCombatFragment>(EMassFragmentAccess::ReadOnly);
	EntityQuery.AddRequirement<FMAZombieAngerFragment>(EMassFragmentAccess::ReadWrite); // the beam spike lands here
	EntityQuery.AddConstSharedRequirement<FMAZombieMassParameters>(EMassFragmentPresence::All);
}

void UMAZombiePerceptionProcessor::InitializeInternal(UObject& Owner, const TSharedRef<FMassEntityManager>& EntityManager)
{
	Super::InitializeInternal(Owner, EntityManager);
	// The anger processor is bound lazily in Execute: creation order in the Mass subsystem is not ours to assume.
}

void UMAZombiePerceptionProcessor::BeginDestroy()
{
	if (bBoundByUs)
	{
		if (UMAZombieAngerProcessor* Anger = BoundAnger.Get())
		{
			Anger->SetSightResolver(UMAZombieAngerProcessor::FSightResolver()); // take our resolver back off
		}
	}
	Super::BeginDestroy();
}

bool UMAZombiePerceptionProcessor::BindToAngerProcessor(UMAZombieAngerProcessor* Anger)
{
	if (!Anger)
	{
		return false;
	}
	BoundAnger = Anger;
	bBoundByUs = true;
	// The resolver only reads the cache (never traces, so P056 calling it at 10 Hz for every zombie is free),
	// and captures a weak this: if this processor dies first, the resolver answers blind instead of dangling.
	TWeakObjectPtr<UMAZombiePerceptionProcessor> WeakThis = this;
	Anger->SetSightResolver([WeakThis](FMassEntityHandle Entity, const FVector&, const FVector&)
	{
		UMAZombiePerceptionProcessor* Self = WeakThis.Get();
		return Self ? Self->GetCachedSight(Entity) : FMAZombieSight();
	});
	return true;
}

FMAZombieSight UMAZombiePerceptionProcessor::GetCachedSight(FMassEntityHandle Entity) const
{
	const FEntityState* State = States.Find(Entity);
	return State ? State->Sight : FMAZombieSight();
}

void UMAZombiePerceptionProcessor::SetBushStealth(AActor* Survivor, float RangeScale)
{
	if (!Survivor)
	{
		return;
	}
	TWeakObjectPtr<AActor> Key = Survivor;
	BushScales.Add(Key, FMath::Max(RangeScale, 0.f));
}

void UMAZombiePerceptionProcessor::ClearBushStealth(AActor* Survivor)
{
	if (!Survivor)
	{
		return;
	}
	TWeakObjectPtr<AActor> Key = Survivor;
	BushScales.Remove(Key);
}

float UMAZombiePerceptionProcessor::GetBushStealthScale(const AActor* Survivor) const
{
	if (!Survivor)
	{
		return 1.f;
	}
	TWeakObjectPtr<AActor> Key = const_cast<AActor*>(Survivor);
	const float* Scale = BushScales.Find(Key);
	return Scale ? *Scale : 1.f;
}

UMAZombieAngerProcessor* UMAZombiePerceptionProcessor::FindAngerProcessor(UWorld* World)
{
	if (UMAZombieAngerProcessor* Anger = BoundAnger.Get())
	{
		return Anger;
	}
	if (!World || SimTime < NextAngerSearch)
	{
		return nullptr;
	}
	NextAngerSearch = SimTime + 2.0;
	for (TObjectIterator<UMAZombieAngerProcessor> It; It; ++It)
	{
		if (!It->HasAnyFlags(RF_ClassDefaultObject) && It->GetWorld() == World)
		{
			BindToAngerProcessor(*It);
			return *It;
		}
	}
	return nullptr;
}

bool UMAZombiePerceptionProcessor::ReadFlashlightOn(ASurvivorCharacter* Survivor) const
{
	const AMALightingRig* Rig = CachedRig.Get();
	if (!Rig || !Rig->GetFlashlight() || !Survivor)
	{
		return false;
	}
	// The rig's beam is the local player's (its Tick takes the first local controller's view): only the survivor
	// that player possesses is lit. An AI survivor's torch, when survivors get one, is read here instead.
	const APlayerController* Player = Cast<APlayerController>(Survivor->GetController());
	return Player && Player->IsLocalPlayerController();
}

void UMAZombiePerceptionProcessor::GatherSurvivors(UWorld* World)
{
	Survivors.Reset();

	TArray<TWeakObjectPtr<AActor>> DeadCover;
	for (const TPair<TWeakObjectPtr<AActor>, float>& Cover : BushScales)
	{
		if (!Cover.Key.IsValid())
		{
			DeadCover.Add(Cover.Key);
		}
	}
	for (const TWeakObjectPtr<AActor>& Key : DeadCover)
	{
		BushScales.Remove(Key);
	}

	if (!CachedRig.IsValid())
	{
		for (TActorIterator<AMALightingRig> Rig(World); Rig; ++Rig)
		{
			CachedRig = *Rig;
			break;
		}
	}
	const AMALightingRig* Rig = CachedRig.Get();

	for (TActorIterator<ASurvivorCharacter> It(World); It; ++It)
	{
		ASurvivorCharacter* Survivor = *It;
		if (!Survivor || Survivor->IsActorBeingDestroyed())
		{
			continue;
		}
		if (const UMASurvivorAttributeSet* Attributes = Survivor->GetAttributes())
		{
			if (Attributes->GetHealth() <= 0.f)
			{
				continue; // a corpse is not a target: zombies do not keep staring at or chasing the dead
			}
		}
		FSurvivorInfo& Info = Survivors.AddDefaulted_GetRef();
		Info.Survivor = Survivor;
		Info.AimPointCm = Survivor->GetActorLocation();
		Info.BeamOriginCm = Survivor->GetPawnViewLocation();
		Info.BeamDir = Survivor->GetBaseAimRotation().Vector().GetSafeNormal();
		if (Info.BeamDir.IsNearlyZero())
		{
			Info.BeamDir = Survivor->GetActorForwardVector();
		}
		Info.BeamRangeCm = Rig ? Rig->FlashlightRadius : BeamRangeCm;
		Info.bCrouched = Survivor->IsCrouched();
		Info.bFlashlightOn = ReadFlashlightOn(Survivor);
		// P369: standing crops are cover too: the tall ones always, the low ones for somebody crouched
		Info.BushScale = FMath::Min(GetBushStealthScale(Survivor),
			AMACityCrops::StealthScale(World, Survivor->GetActorLocation(), Info.bCrouched));
	}
	LastSurvivorGather = SimTime;
}

bool UMAZombiePerceptionProcessor::IsSightBlocked(UWorld* World, const FVector& From, const FVector& To, const AActor* IgnoreActor, int32& TracesLeft)
{
	// The caller has checked the budget; a trace always spends one. Walls block ZombieSight, foliage only
	// overlaps it, and the target survivor itself is ignored so a clear view reads clear.
	--TracesLeft;
	++LastFrameTraces;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MAZombieSight), false, IgnoreActor);
	FHitResult Hit;
	return World->LineTraceSingleByChannel(Hit, From, To, MAPhysics::ECC_ZombieSight, Query);
}

float UMAZombiePerceptionProcessor::StaggerPhase(FMassEntityHandle Entity) const
{
	const uint32 Hash = (static_cast<uint32>(Entity.Index) * 2654435761u) >> 8;
	return static_cast<float>(Hash & 0xFFFFu) / 65535.f;
}

void UMAZombiePerceptionProcessor::Execute(FMassEntityManager& EntityManager, FMassExecutionContext& Context)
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
	SimTime += Context.GetDeltaTimeSeconds();

	if (!BoundAnger.IsValid())
	{
		FindAngerProcessor(World);
	}
	if (SimTime - LastSurvivorGather >= SurvivorGatherSeconds)
	{
		GatherSurvivors(World);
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
				continue; // a corpse sees nothing (P056 skips it too, so its cache is never read)
			}
			FEntry& Entry = Entries.AddDefaulted_GetRef();
			Entry.Entity = ChunkContext.GetEntity(It);
			Entry.Anger = &Angers[It];
			Entry.Params = &Params;
			Entry.FeetCm = Transforms[It].GetTransform().GetLocation();
			// A crawler's capsule is 38 cm half-height (P045): its eyes are near the floor, not 160 cm up.
			Entry.EyeCm = Entry.FeetCm + FVector(0.0, 0.0, Combats[It].bIsCrawler ? 60.f : EyeHeightCm);
			Entry.Forward = Transforms[It].GetTransform().GetRotation().GetForwardVector();
		}
	});

	LastFrameTraces = 0;
	int32 TracesLeft = FMath::Max(MaxTracesPerFrame, 0);
	const float IntervalSeconds = 1.f / FMath::Max(CheckHz, 0.1f);
	const int32 Num = Entries.Num();
	if (Num > 0)
	{
		const int32 Start = TraceCursor % Num;
		for (int32 K = 0; K < Num; ++K)
		{
			FEntry& Entry = Entries[(Start + K) % Num];
			FEntityState* Found = States.Find(Entry.Entity);
			FEntityState& State = Found ? *Found : States.FindOrAdd(Entry.Entity);
			if (!Found)
			{
				// First sight of this zombie: spread its first check over the interval so the pack does not
				// bunch onto one frame, and keep a fixed per-zombie offset on every reschedule.
				const float Phase = StaggerPhase(Entry.Entity);
				State.NextCheckTime = SimTime + Phase * IntervalSeconds;
				State.CheckJitterSeconds = Phase * 0.1f * IntervalSeconds;
			}
			if (SimTime < State.NextCheckTime)
			{
				continue;
			}
			++CheckCount;

			const FVector Eye = Entry.EyeCm;
			Candidates.Reset();
			for (int32 S = 0; S < Survivors.Num(); ++S)
			{
				const FSurvivorInfo& Info = Survivors[S];
				if (!Info.Survivor.IsValid())
				{
					continue;
				}
				const float Scale = MAZombiePerception::RangeScale(Info.bFlashlightOn, Info.bCrouched, Info.BushScale, FlashlightRangeScale, CrouchRangeScale);
				const float DistCm = static_cast<float>(FVector::Dist(Eye, Info.AimPointCm));
				const bool bBeam = Info.bFlashlightOn && MAZombiePerception::IsBeamOnFace(Info.BeamOriginCm, Info.BeamDir, Eye, Info.BeamRangeCm, BeamAngleDegrees);
				const bool bCone = DistCm <= ConeRangeCm * Scale && MAZombiePerception::IsInCone(Entry.Forward, Eye, Info.AimPointCm, ConeAngleDegrees);
				const bool bPeripheral = DistCm <= PeripheralRangeCm * Scale;
				if (!bBeam && !bCone && !bPeripheral)
				{
					continue; // the cheap culls: no trace is spent on anyone out here
				}
				Candidates.Add(FCandidate{S, DistCm, bCone || bPeripheral, bBeam});
			}
			if (Candidates.IsEmpty())
			{
				State.Sight = FMAZombieSight();
				State.bBeamOnFace = false;
				State.NextCheckTime = SimTime + IntervalSeconds + State.CheckJitterSeconds;
				continue;
			}
			Candidates.Sort([](const FCandidate& A, const FCandidate& B) { return A.DistCm < B.DistCm; });

			bool bFound = false;
			bool bDeferred = false;
			FMAZombieSight BestSight;
			for (const FCandidate& Candidate : Candidates)
			{
				const FSurvivorInfo& Info = Survivors[Candidate.SurvivorIndex];
				bool bVisible = false;
				bool bBeamHit = false;
				bool bBeamCheckSkipped = false;
				if (Candidate.bInConeOrPeripheral)
				{
					if (TracesLeft <= 0)
					{
						bDeferred = true; // out of traces this frame: judged on its cached sight until a later frame
						break;
					}
					bVisible = !IsSightBlocked(World, Eye, Info.AimPointCm, Info.Survivor.Get(), TracesLeft);
				}
				if (Candidate.bBeamOnFace)
				{
					if (TracesLeft <= 0)
					{
						if (!bVisible)
						{
							bDeferred = true; // the beam trace is the only way to see this one: retry later
							break;
						}
						// It is already seen by the cone/peripheral range. The spike's own trace waits for the next
						// check; keep the old edge state so a beam that stays on the face does not fire twice.
						bBeamCheckSkipped = true;
					}
					else
					{
						// Test the beam's own line to the face whether or not the cone trace saw the survivor: the
						// beam is the visibility test when the cone was blocked (light in the face gives it away).
						bBeamHit = !IsSightBlocked(World, Info.BeamOriginCm, Eye, Info.Survivor.Get(), TracesLeft);
						bVisible = bVisible || bBeamHit;
					}
				}
				if (!bVisible)
				{
					continue; // blocked: try the next survivor out
				}
				bFound = true;
				BestSight.bVisible = true;
				BestSight.TargetLocationCm = Info.AimPointCm;
				BestSight.Target = static_cast<AActor*>(Info.Survivor.Get());
				if (bBeamHit && !State.bBeamOnFace && Entry.Anger)
				{
					// The sudden spike, edge-triggered once per beam-on-face. FMAZombieSight has no gain field
					// for P056 to apply it (see the report's requested change); P056 runs next and turns the
					// raised level into state and memory in the same step.
					const float Spike = BeamSpikeAnger * (Entry.Params ? Entry.Params->AngerGainScale : 1.f);
					Entry.Anger->AngerLevel = FMath::Clamp(Entry.Anger->AngerLevel + Spike, 0.f, 100.f);
				}
				State.bBeamOnFace = bBeamCheckSkipped ? State.bBeamOnFace : bBeamHit;
				break;
			}
			if (bFound)
			{
				State.Sight = BestSight;
				State.NextCheckTime = SimTime + IntervalSeconds + State.CheckJitterSeconds;
			}
			else if (!bDeferred)
			{
				State.Sight = FMAZombieSight(); // every candidate traced and blocked (or only the beam missed)
				State.bBeamOnFace = false;
				State.NextCheckTime = SimTime + IntervalSeconds + State.CheckJitterSeconds;
			}
			// Deferred: NextCheckTime stays in the past, so the next frame retries it ahead of fresh checks.
		}
		TraceCursor = (Start + 1) % Num;
	}

	TArray<FMassEntityHandle> DeadStates;
	for (const TPair<FMassEntityHandle, FEntityState>& Pair : States)
	{
		if (!EntityManager.IsEntityValid(Pair.Key))
		{
			DeadStates.Add(Pair.Key);
		}
	}
	for (const FMassEntityHandle& Dead : DeadStates)
	{
		States.Remove(Dead);
	}

	if (GSightDebug != 0)
	{
		DrawDebugCones(World, Entries);
	}
}

void UMAZombiePerceptionProcessor::DrawDebugCones(UWorld* World, const TArray<FEntry>& EntriesToDraw) const
{
	const int32 Num = EntriesToDraw.Num();
	const int32 ToDraw = FMath::Min(FMath::Max(MaxDebugCones, 0), Num);
	if (ToDraw <= 0)
	{
		return;
	}
	FVector ForwardFlat = FVector::ForwardVector;
	constexpr int32 ArcSegments = 10;
	int32 Drawn = 0;
	// Seeing zombies first (red), in entity order, up to the cap: a stable window, not a rotating one.
	for (int32 Pass = 0; Pass < 2; ++Pass)
	for (int32 K = 0; K < Num; ++K)
	{
		const FEntry& Entry = EntriesToDraw[K];
		const FEntityState* State = States.Find(Entry.Entity);
		if (!State || State->Sight.bVisible != (Pass == 0))
		{
			continue;
		}
		if (Drawn >= ToDraw)
		{
			return;
		}
		++Drawn;
		const FVector Eye = Entry.EyeCm;
		const FColor Color = State->Sight.bVisible ? FColor::Red : FColor::Green;
		ForwardFlat = Entry.Forward;
		ForwardFlat.Z = 0.f;
		ForwardFlat = ForwardFlat.GetSafeNormal();
		if (ForwardFlat.IsNearlyZero())
		{
			ForwardFlat = FVector::ForwardVector;
		}
		const float HalfCone = ConeAngleDegrees * 0.5f;
		FVector Previous = FVector::ZeroVector;
		for (int32 Seg = 0; Seg <= ArcSegments; ++Seg)
		{
			const float Angle = -HalfCone + (2.f * HalfCone) * static_cast<float>(Seg) / static_cast<float>(ArcSegments);
			const FVector Point = Eye + ForwardFlat.RotateAngleAxis(Angle, FVector::UpVector) * ConeRangeCm;
			if (Seg == 0 || Seg == ArcSegments)
			{
				DrawDebugLine(World, Eye, Point, Color, false, 0.f, 0, 1.5f);
			}
			if (Seg > 0)
			{
				DrawDebugLine(World, Previous, Point, Color, false, 0.f, 0, 1.5f);
			}
			Previous = Point;
		}
		DrawDebugCircle(World, Eye, PeripheralRangeCm, 24, Color, false, 0.f, 0, 1.5f, FVector(1, 0, 0), FVector(0, 1, 0), false);
		if (State->Sight.bVisible)
		{
			DrawDebugLine(World, Eye, State->Sight.TargetLocationCm, Color, false, 0.f, 0, 2.f);
			DrawDebugSphere(World, State->Sight.TargetLocationCm, 14.f, 8, Color, false, 0.f);
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The no-PIE check of the arithmetic

FString UMAZombiePerceptionTools::RunPerceptionSelfTest()
{
	FString Log;
	bool bPass = true;
	auto Line = [&Log](const FString& Text)
	{
		Log += Text + TEXT("\n");
		UE_LOG(LogMAZombiePerception, Display, TEXT("%s"), *Text);
	};
	auto Check = [&](bool bCondition, const FString& What)
	{
		bPass &= bCondition;
		Line(FString::Printf(TEXT("  [%s] %s"), bCondition ? TEXT("ok") : TEXT("FAIL"), *What));
	};
	Line(TEXT("ranges (cone 18 m, peripheral 5 m; flashlight 2.2, crouch 0.55, bush 0.30)"));
	Check(FMath::IsNearlyEqual(MAZombiePerception::EffectiveRangeCm(1800.f, false, false, 1.f, 2.2f, 0.55f), 1800.f, 0.01f), TEXT("plain: 18 m in the cone"));
	Check(FMath::IsNearlyEqual(MAZombiePerception::EffectiveRangeCm(1800.f, true, false, 1.f, 2.2f, 0.55f), 3960.f, 0.01f), TEXT("flashlight on: 18 m x 2.2 = about 40 m"));
	Check(FMath::IsNearlyEqual(MAZombiePerception::EffectiveRangeCm(1800.f, false, true, 1.f, 2.2f, 0.55f), 990.f, 0.01f), TEXT("crouched: 18 m x 0.55"));
	Check(FMath::IsNearlyEqual(MAZombiePerception::EffectiveRangeCm(1800.f, false, false, 0.30f, 2.2f, 0.55f), 540.f, 0.01f), TEXT("in a bush: 18 m x 0.30"));
	Check(FMath::IsNearlyEqual(MAZombiePerception::EffectiveRangeCm(1800.f, true, true, 0.30f, 2.2f, 0.55f), 653.4f, 0.01f), TEXT("all three multiply: 18 m x 2.2 x 0.55 x 0.30"));
	Check(FMath::IsNearlyEqual(MAZombiePerception::EffectiveRangeCm(500.f, true, false, 1.f, 2.2f, 0.55f), 1100.f, 0.01f), TEXT("peripheral with torch: 5 m x 2.2 = 11 m"));

	Line(TEXT("cone (110 degrees, forward +X, from the origin)"));
	const FVector Origin = FVector::ZeroVector;
	const FVector Forward = FVector(1, 0, 0);
	auto AtAngle = [](float Degrees, float DistanceCm)
	{
		const float Rad = FMath::DegreesToRadians(Degrees);
		return FVector(FMath::Cos(Rad) * DistanceCm, FMath::Sin(Rad) * DistanceCm, 0.0);
	};
	Check(MAZombiePerception::IsInCone(Forward, Origin, AtAngle(0.f, 1000.f), 110.f), TEXT("dead ahead is in"));
	Check(MAZombiePerception::IsInCone(Forward, Origin, AtAngle(50.f, 1000.f), 110.f), TEXT("50 degrees off is in (half-cone 55)"));
	Check(!MAZombiePerception::IsInCone(Forward, Origin, AtAngle(60.f, 1000.f), 110.f), TEXT("60 degrees off is out (peripheral range only)"));
	Check(!MAZombiePerception::IsInCone(Forward, Origin, AtAngle(180.f, 1000.f), 110.f), TEXT("directly behind is out"));
	Check(!MAZombiePerception::IsInCone(FVector::ZeroVector, Origin, AtAngle(0.f, 1000.f), 110.f), TEXT("no forward sees nothing"));

	Line(TEXT("beam in the face (beam +X from the origin, 22 m, 8 degrees)"));
	Check(MAZombiePerception::IsBeamOnFace(Origin, Forward, AtAngle(0.f, 1000.f), 2200.f, 8.f), TEXT("face on the beam axis is hit"));
	Check(MAZombiePerception::IsBeamOnFace(Origin, Forward, AtAngle(5.f, 2000.f), 2200.f, 8.f), TEXT("5 degrees off at 20 m is hit"));
	Check(!MAZombiePerception::IsBeamOnFace(Origin, Forward, AtAngle(20.f, 1000.f), 2200.f, 8.f), TEXT("20 degrees off is missed"));
	Check(!MAZombiePerception::IsBeamOnFace(Origin, Forward, AtAngle(0.f, 3000.f), 2200.f, 8.f), TEXT("30 m is beyond the beam"));
	Check(!MAZombiePerception::IsBeamOnFace(Origin, Forward, AtAngle(180.f, 1000.f), 2200.f, 8.f), TEXT("a face behind the beam is missed"));

	Log = FString::Printf(TEXT("%s: P058 perception self-test\n"), bPass ? TEXT("PASS") : TEXT("FAIL")) + Log;
	UE_LOG(LogMAZombiePerception, Display, TEXT("P058 perception self-test: %s"), bPass ? TEXT("PASS") : TEXT("FAIL"));
	return Log;
}
