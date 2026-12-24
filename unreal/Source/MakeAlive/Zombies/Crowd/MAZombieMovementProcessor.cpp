#include "Zombies/Crowd/MAZombieMovementProcessor.h"

#include "AI/Navigation/NavigationTypes.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "MassCommandBuffer.h"
#include "MassCommonFragments.h"
#include "MassEntityBuilder.h"
#include "MassEntityManager.h"
#include "MassExecutionContext.h"
#include "MassExecutor.h"
#include "MassProcessingContext.h"
#include "NavigationSystem.h"
#include "NavMesh/RecastNavMesh.h"
#include "UObject/UObjectGlobals.h"
#include "Zombies/Body/MAZombieCharacter.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(MAZombieMovementProcessor)

DEFINE_LOG_CATEGORY_STATIC(LogMAZombieSteer, Log, All);

namespace
{
	constexpr double TwoPi = 6.283185307179586;

	double Flat(const FVector& A, const FVector& B)
	{
		return FMath::Sqrt(FMath::Square(A.X - B.X) + FMath::Square(A.Y - B.Y));
	}

	/** Shortest angle between two angles, 0..PI. */
	double AngleBetween(double A, double B)
	{
		double D = FMath::Fmod(A - B, TwoPi);
		if (D < 0.0)
		{
			D += TwoPi;
		}
		return D > UE_DOUBLE_PI ? TwoPi - D : D;
	}

	FVector ToVector(const FVector3f& V) { return FVector(V.X, V.Y, V.Z); }
	FVector3f ToVector3f(const FVector& V) { return FVector3f(static_cast<float>(V.X), static_cast<float>(V.Y), static_cast<float>(V.Z)); }
}

UMAZombieMovementProcessor::UMAZombieMovementProcessor()
	: EntityQuery(*this)
	, PendingQuery(*this)
{
	ExecutionFlags = static_cast<int32>(EProcessorExecutionFlags::Standalone | EProcessorExecutionFlags::Server);
	ProcessingPhase = EMassProcessingPhase::PostPhysics;
	bRequiresGameThreadExecution = true; // the navigation system, and the actors' movement components
	// Before P052 integrates the Low and Medium entities' velocities (and before P056, which comes after P052).
	ExecutionOrder.ExecuteBefore.Add(UMAZombieRepresentationProcessor::StaticClass()->GetFName());
}

void UMAZombieMovementProcessor::ConfigureQueries(const TSharedRef<FMassEntityManager>& EntityManager)
{
	EntityQuery.AddTagRequirement<FMAZombieMassTag>(EMassFragmentPresence::All);
	EntityQuery.AddRequirement<FTransformFragment>(EMassFragmentAccess::ReadWrite);
	EntityQuery.AddRequirement<FMassVelocityFragment>(EMassFragmentAccess::ReadWrite);
	EntityQuery.AddRequirement<FMAZombieSteerFragment>(EMassFragmentAccess::ReadWrite);
	EntityQuery.AddRequirement<FMAZombieAngerFragment>(EMassFragmentAccess::ReadOnly);
	EntityQuery.AddRequirement<FMAZombieCombatFragment>(EMassFragmentAccess::ReadOnly);
	EntityQuery.AddConstSharedRequirement<FMAZombieMassParameters>(EMassFragmentPresence::All);

	// Entities that have not got a steer fragment yet: it is added here (deferred), so the trait needs no change.
	PendingQuery.AddTagRequirement<FMAZombieMassTag>(EMassFragmentPresence::All);
	PendingQuery.AddRequirement<FTransformFragment>(EMassFragmentAccess::ReadOnly);
	PendingQuery.AddRequirement<FMAZombieSteerFragment>(EMassFragmentAccess::None, EMassFragmentPresence::None);
}

UMAZombieRepresentationProcessor* UMAZombieMovementProcessor::FindRepresentation(UWorld* World)
{
	UMAZombieRepresentationProcessor* Rep = Representation.Get();
	if (!Rep && !bRepresentationSearched && SimTime >= NextRepresentationSearch)
	{
		NextRepresentationSearch = SimTime + 2.0;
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
	return Rep;
}

int32 UMAZombieMovementProcessor::GetCrowdSizeAt(const FVector& Anchor) const
{
	for (const FCluster& Cluster : Clusters)
	{
		if (Flat(Cluster.Anchor, Anchor) <= ClusterRadiusCm)
		{
			return Cluster.Members.Num();
		}
	}
	return -1;
}

// ---------------------------------------------------------------------------------------------------------------------
// Crowds and slots

void UMAZombieMovementProcessor::BuildCrowds(bool bSolve)
{
	Clusters.Reset();
	for (int32 I = 0; I < Entries.Num(); ++I)
	{
		FEntry& Entry = Entries[I];
		FMAZombieSteerFragment& Steer = *Entry.Steer;
		bool bIn = false;
		if (Entry.bHunting)
		{
			bIn = Flat(Entry.Pos, Entry.Target) < (Steer.bEngaged ? DisengageRadiusCm : EngageRadiusCm);
		}
		Steer.bEngaged = bIn;
		if (!bIn)
		{
			Steer.bHasSlot = false;
			Steer.RingIndex = -1;
			continue;
		}
		int32 Found = INDEX_NONE;
		for (int32 C = 0; C < Clusters.Num(); ++C)
		{
			if (Flat(Clusters[C].Anchor, Entry.Target) <= ClusterRadiusCm)
			{
				Found = C;
				break;
			}
		}
		if (Found == INDEX_NONE)
		{
			Found = Clusters.AddDefaulted();
			Clusters[Found].Anchor = Entry.Target;
		}
		Clusters[Found].Members.Add(I);
		Entry.Cluster = Found;
	}

	// Carry what the crowds kept from the last solve (matched by anchor).
	TArray<FCrowdState> NewStates;
	NewStates.SetNum(Clusters.Num());
	for (int32 C = 0; C < Clusters.Num(); ++C)
	{
		NewStates[C].Anchor = Clusters[C].Anchor;
		for (const FCrowdState& Old : CrowdStates)
		{
			if (Flat(Old.Anchor, Clusters[C].Anchor) <= ClusterRadiusCm)
			{
				NewStates[C].RingOffset = Old.RingOffset;
				NewStates[C].RingCount = Old.RingCount;
				break;
			}
		}
	}
	CrowdStates = MoveTemp(NewStates);

	if (bSolve)
	{
		LastValid = LastDropped = LastUnslotted = 0;
	}
	for (int32 C = 0; C < Clusters.Num(); ++C)
	{
		FCluster& Cluster = Clusters[C];
		bool bDue = bSolve;
		for (const int32 Index : Cluster.Members)
		{
			bDue |= !Entries[Index].Steer->bHasSlot;
		}
		if (bDue)
		{
			SolveCrowd(Cluster, CrowdStates[C]);
		}
		else
		{
			FNavLocation Loc;
			Cluster.bCenterValid = PassNavSys && PassNavSys->ProjectPointToNavigation(Cluster.Anchor, Loc, FVector(60.0, 60.0, 250.0));
			Cluster.Center = Cluster.bCenterValid ? FVector(Loc.Location) : Cluster.Anchor;
		}
	}
}

void UMAZombieMovementProcessor::SolveCrowd(FCluster& Cluster, FCrowdState& State)
{
	FNavLocation CenterLoc;
	Cluster.bCenterValid = PassNavSys && PassNavSys->ProjectPointToNavigation(Cluster.Anchor, CenterLoc, FVector(60.0, 60.0, 250.0));
	Cluster.Center = Cluster.bCenterValid ? FVector(CenterLoc.Location) : Cluster.Anchor;
	if (!Cluster.bCenterValid)
	{
		for (const int32 Index : Cluster.Members)
		{
			Entries[Index].Steer->bHasSlot = false; // the prey is off the navmesh: no ring, they walk at it
			Entries[Index].Steer->RingIndex = -1;
		}
		return;
	}
	const FVector Center = Cluster.Center;

	// Rank: those already on an inner ring keep it, then the nearest first.
	TArray<int32>& Members = Cluster.Members;
	Members.Sort([this, &Center](int32 A, int32 B)
	{
		const int32 RingA = Entries[A].Steer->RingIndex >= 0 ? Entries[A].Steer->RingIndex : 99;
		const int32 RingB = Entries[B].Steer->RingIndex >= 0 ? Entries[B].Steer->RingIndex : 99;
		if (RingA != RingB)
		{
			return RingA < RingB;
		}
		return Flat(Entries[A].Pos, Center) < Flat(Entries[B].Pos, Center);
	});
	for (const int32 Index : Members)
	{
		Entries[Index].Steer->bHasSlot = false;
		// Keep RingIndex and SlotAngle until the rings below are solved: the matching gives a bonus to a member
		// whose old slot on the same ring is still there, so a settled crowd does not reshuffle every solve.
	}

	const int32 NumMembers = Members.Num();
	const float RingStep = FMath::Max((RingOuterCm - RingInnerCm) * 0.5f, 30.f);
	const float MinPairCm = FMath::Max(SeparationCm + 4.f, 74.f); // a capsule is 72 cm wide
	bool bInnerChanged = false; // a ring inside moved its slots: this one must stagger against them again
	int32 Cursor = 0;
	TArray<FVector> PreviousRing;
	if (State.RingOffset.Num() < MaxRings)
	{
		State.RingOffset.SetNumZeroed(MaxRings);
		State.RingCount.SetNumZeroed(MaxRings);
	}

	struct FSlot
	{
		double Angle = 0.0;
		FVector Pos = FVector::ZeroVector;
	};

	for (int32 Ring = 0; Ring < MaxRings && Cursor < NumMembers; ++Ring)
	{
		const double Radius = RingInnerCm + Ring * RingStep;
		// Inside RingOuterCm every ring holds no more than the innermost does: rings of equal count, each staggered half a step against
		// the one inside, keep every slot a capsule's width from all others (rings 62 cm apart cannot hold a denser ring clear).
		// A crowd too big for them goes on to rings further out, which are filled to the brim.
		const int32 FullCapacity = FMath::Max(1, FMath::FloorToInt(static_cast<float>(TwoPi * Radius / SlotSpacingCm)));
		const int32 InnerCapacity = FMath::Max(1, FMath::FloorToInt(static_cast<float>(TwoPi * RingInnerCm / SlotSpacingCm)));
		const int32 Capacity = Radius <= RingOuterCm + 1.0 ? FMath::Min(FullCapacity, InnerCapacity) : FullCapacity;
		const int32 Count = FMath::Min(Capacity, NumMembers - Cursor);

		auto SlotPos = [&](double Offset, int32 J)
		{
			// The ring is a lattice of Capacity points; a part-filled ring uses an even spread of them (the same lattice as its full self, so the stagger holds).
			const double Angle = Offset + TwoPi * ((J * Capacity) / Count) / Capacity;
			return FSlot{ Angle, FVector(Center.X + Radius * FMath::Cos(Angle), Center.Y + Radius * FMath::Sin(Angle), Center.Z) };
		};

		// Angles of the members that would take this ring (before slots are dropped): the offset is chosen against them.
		TArray<double> MemberAngle;
		MemberAngle.Reserve(Count);
		for (int32 K = 0; K < Count; ++K)
		{
			const FVector& P = Entries[Members[Cursor + K]].Pos;
			MemberAngle.Add(FMath::Atan2(P.Y - Center.Y, P.X - Center.X));
		}
		MemberAngle.Sort();

		auto MatchCost = [&](double Offset, int32& OutShift, double Bonus)
		{
			double Best = TNumericLimits<double>::Max();
			TArray<double> SlotAngles;
			for (int32 J = 0; J < Count; ++J)
			{
				double A = FMath::Fmod(Offset + TwoPi * ((J * Capacity) / Count) / Capacity, TwoPi);
				SlotAngles.Add(A < 0.0 ? A + TwoPi : A);
			}
			SlotAngles.Sort();
			for (int32 Shift = 0; Shift < Count; ++Shift)
			{
				double Cost = 0.0;
				for (int32 K = 0; K < Count; ++K)
				{
					Cost += AngleBetween(MemberAngle[K], SlotAngles[(K + Shift) % Count]);
				}
				if (Cost < Best)
				{
					Best = Cost;
					OutShift = Shift;
				}
			}
			return Best + Bonus;
		};

		double Offset = State.RingOffset[Ring];
		if (State.RingCount[Ring] != Count || bInnerChanged)
		{
			// A new count on this ring: the offset that costs the members least, and keeps clear of the ring inside.
			double BestCost = TNumericLimits<double>::Max();
			TArray<double> Candidates = MemberAngle;
			for (int32 K = 0; K < 16 && Ring > 0; ++K)
			{
				Candidates.Add(TwoPi / Capacity * K / 16.0); // staggered starts too: a slot should not sit beside a slot of the ring inside
			}
			for (const double Candidate : Candidates)
			{
				int32 Shift = 0;
				double Cost = MatchCost(Candidate, Shift, 0.0);
				double Shortfall = 0.0;
				for (int32 J = 0; J < Count && !PreviousRing.IsEmpty(); ++J)
				{
					const FSlot Slot = SlotPos(Candidate, J);
					double Nearest = 1e9;
					for (const FVector& Other : PreviousRing)
					{
						Nearest = FMath::Min(Nearest, Flat(Slot.Pos, Other));
					}
					Shortfall += FMath::Max(0.0, MinPairCm - Nearest);
				}
				Cost += 0.15 * Shortfall;
				if (Cost < BestCost)
				{
					BestCost = Cost;
					Offset = Candidate;
				}
			}
			State.RingOffset[Ring] = static_cast<float>(Offset);
			State.RingCount[Ring] = Count;
			bInnerChanged = true;
		}

		// The slots: on the navmesh, near the wanted point, and in a straight navmesh line from the prey.
		TArray<FSlot> Valid;
		for (int32 J = 0; J < Count; ++J)
		{
			FSlot Slot = SlotPos(Offset, J);
			FNavLocation Loc;
			if (!PassNavSys->ProjectPointToNavigation(Slot.Pos, Loc, FVector(30.0, 30.0, 120.0)))
			{
				continue;
			}
			const FVector Projected(Loc.Location);
			if (Flat(Projected, Slot.Pos) > 40.0 || FMath::Abs(Projected.Z - Center.Z) > 120.0)
			{
				continue;
			}
			FVector HitLocation;
			if (PassNavData && PassNavData->Raycast(Center, Projected, HitLocation, PassNavData->GetDefaultQueryFilter()))
			{
				continue; // a wall (or a drop) between the prey and the slot
			}
			Slot.Pos = Projected;
			Valid.Add(Slot);
		}
		LastValid += Valid.Num();
		LastDropped += Count - Valid.Num();
		if (Valid.IsEmpty())
		{
			continue;
		}
		Valid.Sort([](const FSlot& A, const FSlot& B) { return FMath::Fmod(A.Angle + TwoPi * 4.0, TwoPi) < FMath::Fmod(B.Angle + TwoPi * 4.0, TwoPi); });

		const int32 Taking = Valid.Num();
		TArray<int32> Group;
		for (int32 K = 0; K < Taking; ++K)
		{
			Group.Add(Members[Cursor + K]);
		}
		Cursor += Taking;
		Group.Sort([this, &Center](int32 A, int32 B)
		{
			return FMath::Atan2(Entries[A].Pos.Y - Center.Y, Entries[A].Pos.X - Center.X) < FMath::Atan2(Entries[B].Pos.Y - Center.Y, Entries[B].Pos.X - Center.X);
		});

		// Cyclic matching of members to slots (both in angle order) with the least angle walked, and a bonus for a slot kept.
		double BestCost = TNumericLimits<double>::Max();
		int32 BestShift = 0;
		for (int32 Shift = 0; Shift < Taking; ++Shift)
		{
			double Cost = 0.0;
			for (int32 K = 0; K < Taking; ++K)
			{
				const FEntry& Entry = Entries[Group[K]];
				const FSlot& Slot = Valid[(K + Shift) % Taking];
				const double MemberAngle2 = FMath::Atan2(Entry.Pos.Y - Center.Y, Entry.Pos.X - Center.X);
				Cost += AngleBetween(MemberAngle2, Slot.Angle);
				if (Entry.Steer->RingIndex == Ring && Entry.Steer->bHasSlot == false && AngleBetween(Entry.Steer->SlotAngle, Slot.Angle) < 0.05)
				{
					Cost -= 0.3;
				}
			}
			if (Cost < BestCost)
			{
				BestCost = Cost;
				BestShift = Shift;
			}
		}
		PreviousRing.Reset();
		for (int32 K = 0; K < Taking; ++K)
		{
			FEntry& Entry = Entries[Group[K]];
			const FSlot& Slot = Valid[(K + BestShift) % Taking];
			Entry.Steer->SlotCm = ToVector3f(Slot.Pos);
			Entry.Steer->SlotAngle = static_cast<float>(Slot.Angle);
			Entry.Steer->RingIndex = static_cast<int8>(Ring);
			Entry.Steer->bHasSlot = true;
			PreviousRing.Add(Slot.Pos);
		}
	}
	LastUnslotted += NumMembers - Cursor;
	for (const int32 Index : Members)
	{
		if (!Entries[Index].Steer->bHasSlot)
		{
			Entries[Index].Steer->RingIndex = -1;
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Corridors

bool UMAZombieMovementProcessor::PlanCorridor(FEntry& Entry)
{
	FMAZombieSteerFragment& Steer = *Entry.Steer;
	const FVector Goal = Entry.Goal;
	const double Distance = FVector::Dist(Entry.Pos, Goal);

	if (Distance < DirectLineRangeCm && PassNavData)
	{
		FVector HitLocation;
		if (!PassNavData->Raycast(Entry.Pos, Goal, HitLocation, PassNavData->GetDefaultQueryFilter()))
		{
			Steer.Waypoints[0] = ToVector3f(Goal);
			Steer.NumWaypoints = 1;
			Steer.NextWaypoint = 0;
			Steer.bPartial = false;
			Steer.GoalCm = ToVector3f(Goal);
			++DirectLines;
			return true;
		}
	}
	// One search out at a time; an answer that never came (the navmesh was torn down) is given up after 3 s overdue.
	if (PathsLeft <= 0 || !PassNavSys || !PassNavData || (Steer.bPathPending && Steer.RepathIn > -3.f))
	{
		return false; // out of budget this pass: the next pass tries again
	}
	--PathsLeft;
	++PathSearches;

	FPathFindingQuery Query(nullptr, *PassNavData, Entry.Pos, Goal, PassNavData->GetDefaultQueryFilter());
	Query.SetAllowPartialPaths(true);
	Steer.GoalCm = ToVector3f(Goal);
	if (bAsyncPaths)
	{
		// P360: searched on a worker thread. A search that fails looks at every node the mesh allows: 10 to 36 ms.
		Steer.bPathPending = true;
		PassNavSys->FindPathAsync(PassNavData->GetConfig(), Query,
			FNavPathQueryDelegate::CreateUObject(this, &UMAZombieMovementProcessor::PathFound, Entry.Entity, Steer.GoalCm));
		return true;
	}
	const FPathFindingResult Result = PassNavSys->FindPathSync(Query, EPathFindingMode::Regular);
	FillCorridor(Steer, Result.IsSuccessful(), Result.Path);
	return true;
}

void UMAZombieMovementProcessor::PathFound(uint32 QueryId, ENavigationQueryResult::Type Result, FNavPathSharedPtr Path, FMassEntityHandle Entity, FVector3f Goal)
{
	const TSharedPtr<FMassEntityManager> Entities = Manager.Pin();
	if (!Entities.IsValid() || !Entities->IsEntityValid(Entity))
	{
		return;
	}
	FMAZombieSteerFragment* Steer = Entities->GetFragmentDataPtr<FMAZombieSteerFragment>(Entity);
	if (!Steer || !Steer->bPathPending || Steer->GoalCm != Goal)
	{
		return;
	}
	Steer->bPathPending = false;
	FillCorridor(*Steer, Result == ENavigationQueryResult::Success, Path);
	if (Steer->NumWaypoints == 0)
	{
		Steer->RepathIn = FMath::Min(Steer->RepathIn, 1.f); // no way: look again soon
	}
}

void UMAZombieMovementProcessor::FillCorridor(FMAZombieSteerFragment& Steer, bool bFound, const FNavPathSharedPtr& Path)
{
	Steer.NumWaypoints = 0;
	Steer.NextWaypoint = 0;
	Steer.bPartial = true;
	if (!bFound || !Path.IsValid())
	{
		return; // no way: stand, and look again after the repath interval
	}
	const TArray<FNavPathPoint>& Points = Path->GetPathPoints();
	int32 Num = 0;
	for (int32 I = 1; I < Points.Num() && Num < FMAZombieSteerFragment::MaxWaypoints; ++I)
	{
		Steer.Waypoints[Num++] = ToVector3f(FVector(Points[I].Location));
	}
	Steer.NumWaypoints = static_cast<uint8>(Num);
	Steer.bPartial = Path->IsPartial() || (Points.Num() - 1 > Num);
}

// ---------------------------------------------------------------------------------------------------------------------
// Separation

FVector UMAZombieMovementProcessor::Separation(const FEntry& Entry, int32 Index) const
{
	const float Cell = FMath::Max(SeparationCm, 10.f);
	const int32 CX = FMath::FloorToInt(static_cast<float>(Entry.Pos.X / Cell));
	const int32 CY = FMath::FloorToInt(static_cast<float>(Entry.Pos.Y / Cell));
	FVector Push = FVector::ZeroVector;
	for (int32 DX = -1; DX <= 1; ++DX)
	{
		for (int32 DY = -1; DY <= 1; ++DY)
		{
			const TArray<int32>* Bucket = Grid.Find(FIntPoint(CX + DX, CY + DY));
			if (!Bucket)
			{
				continue;
			}
			for (const int32 Other : *Bucket)
			{
				if (Other == Index)
				{
					continue;
				}
				const FEntry& N = Entries[Other];
				if (FMath::Abs(N.Pos.Z - Entry.Pos.Z) > 150.0)
				{
					continue; // another floor
				}
				const double Dx = Entry.Pos.X - N.Pos.X;
				const double Dy = Entry.Pos.Y - N.Pos.Y;
				const double D = FMath::Sqrt(Dx * Dx + Dy * Dy);
				if (D >= SeparationCm)
				{
					continue;
				}
				FVector Away;
				if (D < 1.0)
				{
					const double Angle = 0.61803398875 * TwoPi * ((Index * 7 + Other * 13) % 97);
					Away = FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.0) * (Index < Other ? 1.0 : -1.0);
				}
				else
				{
					Away = FVector(Dx / D, Dy / D, 0.0);
				}
				Push += Away * ((SeparationCm - D) / SeparationCm);
			}
		}
	}
	FVector Velocity = Push * SeparationSpeedCmPerSec;
	const double Size = Velocity.Size();
	if (Size < SeparationDeadZoneCmPerSec)
	{
		return FVector::ZeroVector;
	}
	return Size > SeparationSpeedCmPerSec ? Velocity * (SeparationSpeedCmPerSec / Size) : Velocity;
}

// ---------------------------------------------------------------------------------------------------------------------
// One zombie's step

void UMAZombieMovementProcessor::Steer(FEntry& Entry, int32 Index, float DeltaSeconds)
{
	FMAZombieSteerFragment& Steer = *Entry.Steer;
	const FMAZombieMassParameters& Params = *Entry.Params;
	const EMAZombieAngerState State = Entry.Anger->State;
	const FVector Pos = Entry.Pos;

	Steer.RepathIn -= DeltaSeconds;
	Steer.PauseLeft = FMath::Max(0.f, Steer.PauseLeft - DeltaSeconds);

	// ---- What it wants: a goal, a pace, a place to stop.
	float ArriveRadius = ArriveRadiusCm;
	float Speed = 0.f;
	bool bWanting = false;
	EMAZombieSteerMode Mode = EMAZombieSteerMode::Idle;
	Entry.bFaceTarget = false;

	if (Entry.bHunting)
	{
		Speed = Params.ChaseSpeed * (State == EMAZombieAngerState::Frenzied ? FrenziedSpeedScale : 1.f);
		bWanting = true;
		Entry.bFaceTarget = true;
		if (Steer.bEngaged && Steer.bHasSlot)
		{
			Entry.Goal = ToVector(Steer.SlotCm);
			Mode = EMAZombieSteerMode::Ring;
		}
		else
		{
			Entry.Goal = Entry.Target;
			Mode = EMAZombieSteerMode::Seek;
			// Not yet in the crowd: a lone hunter comes to arm's reach; one that is in the crowd but has no slot (the rings are full, or
			// walls took the slots) waits outside the rings instead of squeezing in among the others.
			ArriveRadius = Steer.bEngaged ? RingOuterCm + (RingOuterCm - RingInnerCm) * 0.5f : RingInnerCm;
		}
	}
	else if (State == EMAZombieAngerState::Hunting || State == EMAZombieAngerState::Frenzied)
	{
		// Angry but no prey and no last stimulus to walk to: hold this spot until sight or hearing gives a
		// goal (or the anger cools), instead of drifting off on a calm wander as if it were Dormant.
		Mode = EMAZombieSteerMode::Idle;
	}
	else if (State == EMAZombieAngerState::Suspicious && Entry.bHasTarget)
	{
		Speed = Params.WalkSpeed;
		bWanting = true;
		Entry.Goal = Entry.Target;
		Mode = EMAZombieSteerMode::Seek;
		ArriveRadius = StopRadiusCm;
	}
	else if (Steer.PauseLeft > 0.f)
	{
		Mode = EMAZombieSteerMode::Idle;
	}
	else
	{
		// Dormant (or Suspicious with nowhere to look): wander.
		Speed = Params.WalkSpeed * WanderSpeedScale;
		Mode = EMAZombieSteerMode::Wander;
		if (Steer.bHasWander && Flat(Pos, ToVector(Steer.WanderCm)) < ArriveRadiusCm + 30.f)
		{
			Steer.bHasWander = false;
			Steer.PauseLeft = Dice.FRandRange(WanderPauseMinSeconds, FMath::Max(WanderPauseMinSeconds, WanderPauseMaxSeconds));
			Steer.NumWaypoints = 0;
			Mode = EMAZombieSteerMode::Idle;
		}
		else
		{
			if (!Steer.bHasWander && PathsLeft > 0 && PassNavSys)
			{
				FNavLocation Loc;
				--PathsLeft;
				if (PassNavSys->GetRandomReachablePointInRadius(Pos, WanderRadiusCm, Loc))
				{
					Steer.WanderCm = ToVector3f(FVector(Loc.Location));
					Steer.bHasWander = true;
					Steer.RepathIn = 0.f;
					Steer.NumWaypoints = 0;
				}
			}
			if (Steer.bHasWander)
			{
				Entry.Goal = ToVector(Steer.WanderCm);
				bWanting = true;
			}
			else
			{
				Mode = EMAZombieSteerMode::Idle;
			}
		}
	}
	if (Entry.Combat->bIsCrawler && Entry.Combat->ArchetypeIdx != static_cast<uint8>(EMAZombieClass::Crawler))
	{
		Speed *= Params.CrawlSpeedScale;
	}
	Steer.Mode = Mode;
	Entry.Speed = Speed;
	Entry.bHasGoal = bWanting;

	// ---- Where it walks: arrived, or along the corridor.
	FVector Desired = FVector::ZeroVector;
	Steer.bArrived = false;
	if (bWanting)
	{
		const double Flat2D = Flat(Pos, Entry.Goal);
		const bool bSameLevel = FMath::Abs(Pos.Z - Entry.Goal.Z) < 150.0;
		if (Flat2D < ArriveRadius && bSameLevel)
		{
			Steer.bArrived = true;
		}
		else
		{
			const bool bGoalMoved = FVector::Dist(Entry.Goal, ToVector(Steer.GoalCm)) > (Mode == EMAZombieSteerMode::Ring ? RepathGoalMoveCm * 0.5f : RepathGoalMoveCm);
			const bool bEmpty = Steer.NumWaypoints == 0 || Steer.NextWaypoint >= Steer.NumWaypoints;
			bool bPlan = bGoalMoved;
			if (bEmpty)
			{
				bPlan |= Steer.RepathIn <= 0.f && (Steer.NumWaypoints == 0 || Steer.bPartial);
			}
			else
			{
				bPlan |= Steer.RepathIn <= 0.f;
			}
			if (bPlan)
			{
				if (PlanCorridor(Entry))
				{
					Steer.RepathIn = RepathIntervalSeconds * Dice.FRandRange(0.75f, 1.25f);
					if (Steer.NumWaypoints == 0 && !Steer.bPathPending)
					{
						Steer.RepathIn = FMath::Min(Steer.RepathIn, 1.f); // no way: look again soon
					}
				}
			}

			while (Steer.NextWaypoint < Steer.NumWaypoints)
			{
				const FVector Waypoint = ToVector(Steer.Waypoints[Steer.NextWaypoint]);
				const bool bLast = Steer.NextWaypoint + 1 == Steer.NumWaypoints;
				if (Flat(Pos, Waypoint) < (bLast && !Steer.bPartial ? ArriveRadius : WaypointReachCm) && FMath::Abs(Pos.Z - Waypoint.Z) < 150.0)
				{
					++Steer.NextWaypoint;
				}
				else
				{
					break;
				}
			}
			if (Steer.NextWaypoint < Steer.NumWaypoints)
			{
				const FVector Waypoint = ToVector(Steer.Waypoints[Steer.NextWaypoint]);
				double Pace = Speed;
				if (Mode == EMAZombieSteerMode::Ring || Mode == EMAZombieSteerMode::Seek)
				{
					const double ToGoal = Flat(Pos, Entry.Goal);
					if (ToGoal < SlowDownRadiusCm)
					{
						Pace *= FMath::Max(MinArriveSpeedFraction, static_cast<float>(ToGoal / SlowDownRadiusCm));
					}
				}
				if (DeltaSeconds > UE_SMALL_NUMBER)
				{
					Pace = FMath::Min(Pace, FVector::Dist(Pos, Waypoint) / DeltaSeconds); // a step lands on a corner, never past it (no corner cut off the navmesh)
				}
				Desired = (Waypoint - Pos).GetSafeNormal() * Pace;
			}
			else if (Steer.NumWaypoints > 0 && !Steer.bPartial)
			{
				Steer.bArrived = true; // consumed the corridor to its goal
			}
		}
	}

	// ---- Stuck: asked to walk, hardly moved in a second.
	Steer.StuckTimer += DeltaSeconds;
	if (Steer.StuckTimer >= 1.f)
	{
		if (!Desired.IsNearlyZero() && FVector::Dist(Pos, ToVector(Steer.StuckRefCm)) < 0.12 * Speed * Steer.StuckTimer)
		{
			Steer.RepathIn = 0.f;
			Steer.NumWaypoints = 0;
			if (Mode == EMAZombieSteerMode::Wander)
			{
				Steer.bHasWander = false;
			}
		}
		Steer.StuckRefCm = ToVector3f(Pos);
		Steer.StuckTimer = 0.f;
	}

	// ---- Not into each other, and not into a wall.
	FVector Push = Separation(Entry, Index);
	if (!Push.IsNearlyZero() && bKeepSeparationOnNavmesh && PassNavData)
	{
		FVector HitLocation;
		if (PassNavData->Raycast(Pos, Pos + Push.GetSafeNormal() * 30.0, HitLocation, PassNavData->GetDefaultQueryFilter()))
		{
			Push = FVector::ZeroVector;
		}
	}
	FVector Velocity = Desired + Push;
	const float MaxSpeed = FMath::Max(Speed, SeparationSpeedCmPerSec);
	if (Velocity.SizeSquared() > FMath::Square(MaxSpeed))
	{
		Velocity = Velocity.GetSafeNormal() * MaxSpeed;
	}
	Entry.Desired = Velocity;
	Apply(Entry, Velocity, DeltaSeconds);
}

void UMAZombieMovementProcessor::Apply(FEntry& Entry, const FVector& Velocity, float DeltaSeconds) const
{
	const bool bStanding = Velocity.SizeSquared2D() < 4.0;
	FRotator Facing(0.0, 0.0, 0.0);
	bool bTurn = false;
	if (bStanding && Entry.bFaceTarget && Entry.bHasTarget && Flat(Entry.Pos, Entry.Target) > 1.0)
	{
		const FRotator Now(0.0, Entry.Transform->GetTransform().Rotator().Yaw, 0.0);
		const FRotator Wanted(0.0, (Entry.Target - Entry.Pos).Rotation().Yaw, 0.0);
		Facing = FMath::RInterpConstantTo(Now, Wanted, DeltaSeconds, FaceTargetDegPerSec);
		bTurn = true;
	}

	if (AMAZombieCharacter* Actor = Entry.Actor)
	{
		// High: the actor's own movement component does the walking (its MaxWalkSpeed is the archetype's pace).
		if (UCharacterMovementComponent* Movement = Actor->GetCharacterMovement())
		{
			const float Max = FMath::Max(Movement->GetMaxSpeed(), 1.f);
			const float Scale = FMath::Clamp(static_cast<float>(Velocity.Size2D()) / Max, 0.f, 1.f);
			if (Scale > 0.01f)
			{
				Actor->AddMovementInput(Velocity.GetSafeNormal2D(), Scale);
			}
		}
		if (bTurn)
		{
			Actor->SetActorRotation(Facing);
		}
		return;
	}

	Entry.Velocity->Value = Velocity;
	if (bTurn)
	{
		Entry.Transform->GetMutableTransform().SetRotation(FQuat(Facing));
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The frame

void UMAZombieMovementProcessor::Execute(FMassEntityManager& EntityManager, FMassExecutionContext& Context)
{
	UWorld* World = Context.GetWorld();
	if (!World)
	{
		World = GetWorld();
	}
	const float DeltaSeconds = Context.GetDeltaTimeSeconds();
	SimTime += DeltaSeconds;
	++PassCount;

	PendingQuery.ForEachEntityChunk(Context, [](FMassExecutionContext& ChunkContext)
	{
		for (FMassExecutionContext::FEntityIterator It = ChunkContext.CreateEntityIterator(); It; ++It)
		{
			ChunkContext.Defer().AddFragment<FMAZombieSteerFragment>(ChunkContext.GetEntity(It));
		}
	});

	Manager = EntityManager.AsShared();
	PassNavSys = World ? FNavigationSystem::GetCurrent<UNavigationSystemV1>(World) : nullptr;
	PassNavData = PassNavSys ? PassNavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate) : nullptr;
	UMAZombieRepresentationProcessor* Rep = World ? FindRepresentation(World) : nullptr;

	Entries.Reset();
	EntityQuery.ForEachEntityChunk(Context, [this, Rep](FMassExecutionContext& ChunkContext)
	{
		const TArrayView<FTransformFragment> Transforms = ChunkContext.GetMutableFragmentView<FTransformFragment>();
		const TArrayView<FMassVelocityFragment> Velocities = ChunkContext.GetMutableFragmentView<FMassVelocityFragment>();
		const TArrayView<FMAZombieSteerFragment> Steers = ChunkContext.GetMutableFragmentView<FMAZombieSteerFragment>();
		const TConstArrayView<FMAZombieAngerFragment> Angers = ChunkContext.GetFragmentView<FMAZombieAngerFragment>();
		const TConstArrayView<FMAZombieCombatFragment> Combats = ChunkContext.GetFragmentView<FMAZombieCombatFragment>();
		const FMAZombieMassParameters& Params = ChunkContext.GetConstSharedFragment<FMAZombieMassParameters>();

		for (FMassExecutionContext::FEntityIterator It = ChunkContext.CreateEntityIterator(); It; ++It)
		{
			if (Combats[It].bDead)
			{
				continue;
			}
			if (Rep)
			{
				const AMAZombieCharacter* Actor = Rep->GetActorOf(ChunkContext.GetEntity(It));
				if (Actor && (Actor->IsGettingUp() || Actor->IsKnockedDown()))
				{
					Velocities[It].Value = FVector::ZeroVector;
					continue;
				}
			}
			FEntry& Entry = Entries.AddDefaulted_GetRef();
			Entry.Entity = ChunkContext.GetEntity(It);
			Entry.Transform = &Transforms[It];
			Entry.Velocity = &Velocities[It];
			Entry.Steer = &Steers[It];
			Entry.Anger = &Angers[It];
			Entry.Combat = &Combats[It];
			Entry.Params = &Params;
			Entry.Pos = Transforms[It].GetTransform().GetLocation();

			if (Rep && Rep->GetLodOf(Entry.Entity) == EMAZombieLod::High)
			{
				Entry.Actor = Rep->GetActorOf(Entry.Entity);
			}

			// What it hunts: the prey's feet, else the last place it heard something.
			const FMAZombieAngerFragment& Anger = Angers[It];
			if (Anger.State >= EMAZombieAngerState::Hunting)
			{
				if (const AActor* Prey = Anger.TargetActorWeak.Get())
				{
					FVector Feet = Prey->GetActorLocation();
					if (const ACharacter* Character = Cast<ACharacter>(Prey))
					{
						if (const UCapsuleComponent* Capsule = Character->GetCapsuleComponent())
						{
							Feet.Z -= Capsule->GetScaledCapsuleHalfHeight();
						}
					}
					Entry.Target = Feet;
					Entry.bHasTarget = true;
				}
			}
			if (!Entry.bHasTarget && Anger.State >= EMAZombieAngerState::Suspicious && Anger.bHasStimulus)
			{
				Entry.Target = Anger.LastStimulusLocation;
				Entry.bHasTarget = true;
			}
			Entry.bHunting = Entry.bHasTarget && Anger.State >= EMAZombieAngerState::Hunting;
		}
	});
	if (Entries.IsEmpty())
	{
		return;
	}
	if (!PassNavSys || !PassNavData)
	{
		UE_LOG(LogMAZombieSteer, VeryVerbose, TEXT("No navigation data in this world: the zombies stand"));
		for (FEntry& Entry : Entries)
		{
			Entry.Velocity->Value = FVector::ZeroVector;
			if (Entry.Actor)
			{
				if (UCharacterMovementComponent* Movement = Entry.Actor->GetCharacterMovement())
				{
					Movement->StopMovementImmediately();
				}
			}
		}
		return;
	}

	// The grid of neighbours.
	Grid.Reset();
	const float Cell = FMath::Max(SeparationCm, 10.f);
	for (int32 I = 0; I < Entries.Num(); ++I)
	{
		const FVector& P = Entries[I].Pos;
		Grid.FindOrAdd(FIntPoint(FMath::FloorToInt(static_cast<float>(P.X / Cell)), FMath::FloorToInt(static_cast<float>(P.Y / Cell)))).Add(I);
	}

	SlotAccumulator += DeltaSeconds;
	const bool bSolve = SlotAccumulator >= 1.f / FMath::Max(SlotSolveHz, 0.5f);
	if (bSolve)
	{
		SlotAccumulator = 0.f;
	}
	BuildCrowds(bSolve);

	// Path searches are shared out: the start of the round moves on every pass, so no zombie waits behind the same others.
	PathsLeft = MaxPathsPerPass;
	const int32 Num = Entries.Num();
	PathCursor = (PathCursor + 7) % Num;
	for (int32 K = 0; K < Num; ++K)
	{
		const int32 Index = (PathCursor + K) % Num;
		Steer(Entries[Index], Index, DeltaSeconds);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The no-PIE check

FString UMAZombieMovementTools::RunSteeringSelfTest(UWorld* World, int32 Count, FVector TargetCm, int32 Seed, float SpawnMinCm, float SpawnMaxCm, float MaxSeconds)
{
	FString Log;
	bool bPass = true;
	auto Line = [&Log](const FString& Text)
	{
		Log += Text + TEXT("\n");
		UE_LOG(LogMAZombieSteer, Display, TEXT("%s"), *Text);
	};
	auto Check = [&](bool bCondition, const FString& What)
	{
		bPass &= bCondition;
		Line(FString::Printf(TEXT("  [%s] %s"), bCondition ? TEXT("ok") : TEXT("FAIL"), *What));
	};

	if (!World)
	{
		return TEXT("FAIL: no world");
	}
	UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
	ANavigationData* NavData = NavSys ? NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate) : nullptr;
	if (!NavSys || !NavData)
	{
		return TEXT("FAIL: the world has no navigation data (bake it with tools/P035_ZombieLook_WaveOne/zombies/setup_navmesh.py)");
	}
	const FSharedConstNavQueryFilter Filter = NavData->GetDefaultQueryFilter();

	FNavLocation TargetNav;
	if (!NavSys->ProjectPointToNavigation(TargetCm, TargetNav, FVector(200.0, 200.0, 250.0)))
	{
		return TEXT("FAIL: the target is not on the navmesh");
	}
	const FVector Target(TargetNav.Location);
	Line(FString::Printf(TEXT("target (%.0f, %.0f, %.0f), %d zombies from %.0f to %.0f cm, seed %d"), Target.X, Target.Y, Target.Z, Count, SpawnMinCm, SpawnMaxCm, Seed));

	TSharedRef<FMassEntityManager> Manager = MakeShared<FMassEntityManager>(World);
	Manager->Initialize(FMassEntityManagerStorageInitParams(TInPlaceType<FMassEntityManager_InitParams_Concurrent>()));
	UMAZombieMovementProcessor* Movement = NewObject<UMAZombieMovementProcessor>(World);
	Movement->SetRepresentationProcessor(nullptr);
	Movement->SetAsyncPaths(false);
	Movement->SetRandomSeed(Seed);
	Movement->CallInitialize(World, Manager);
	UMAZombieRepresentationProcessor* Representation = NewObject<UMAZombieRepresentationProcessor>(World); // integrates the velocities of entities that have no actor
	Representation->CallInitialize(World, Manager);

	// ---- the zombies: reachable navmesh points in the ring SpawnMin..SpawnMax round the target, not on top of each other
	FRandomStream Dice(Seed);
	TArray<FVector> Starts;
	for (int32 Try = 0; Try < Count * 80 && Starts.Num() < Count; ++Try)
	{
		// A seeded point of the annulus, onto the navmesh (the engine's own random reachable point is not seedable).
		const double Angle = Dice.FRandRange(0.f, static_cast<float>(TwoPi));
		const double Reach = Dice.FRandRange(SpawnMinCm, SpawnMaxCm);
		FNavLocation Loc;
		if (!NavSys->ProjectPointToNavigation(Target + FVector(Reach * FMath::Cos(Angle), Reach * FMath::Sin(Angle), 0.0), Loc, FVector(80.0, 80.0, 150.0)))
		{
			continue;
		}
		const FVector P(Loc.Location);
		const double D = Flat(P, Target);
		if (D < SpawnMinCm || D > SpawnMaxCm || FMath::Abs(P.Z - Target.Z) > 150.0)
		{
			continue;
		}
		bool bTooClose = false;
		for (const FVector& Other : Starts)
		{
			bTooClose |= Flat(P, Other) < 90.0;
		}
		if (bTooClose)
		{
			continue;
		}
		FPathFindingQuery Query(nullptr, *NavData, P, Target, Filter);
		const FPathFindingResult Path = NavSys->FindPathSync(Query, EPathFindingMode::Regular);
		if (!Path.IsSuccessful() || Path.IsPartial())
		{
			continue;
		}
		Starts.Add(P);
	}
	Line(FString::Printf(TEXT("placed %d of %d zombies on the navmesh"), Starts.Num(), Count));
	Check(Starts.Num() == Count, TEXT("all zombies placed"));

	TArray<FMassEntityHandle> Entities;
	for (int32 I = 0; I < Starts.Num(); ++I)
	{
		FMAZombieMassParameters Params;
		Params.ZombieClass = EMAZombieClass::Shambler;
		Params.ChaseSpeed = 150.f + 35.f * (I % 3); // 150, 185, 220: the crowd arrives staggered
		Params.WalkSpeed = 90.f;
		FMAZombieCombatFragment CombatInit;
		FMAZombieAngerFragment AngerInit;
		AngerInit.AngerLevel = 60.f;
		AngerInit.State = EMAZombieAngerState::Hunting;
		AngerInit.LastStimulusLocation = Target;
		AngerInit.bHasStimulus = true;
		Entities.Add(Manager->MakeEntityBuilder()
			.Add<FTransformFragment>(FTransform(FRotator(0.0, Dice.FRandRange(0.f, 360.f), 0.0), Starts[I]))
			.Add<FMassVelocityFragment>()
			.Add<FMAZombieMassTag>()
			.Add<FMAZombieCombatFragment>(CombatInit)
			.Add<FMAZombieAngerFragment>(AngerInit)
			.Add<FMAZombieMassParameters>(Params)
			.Commit());
	}

	auto Position = [&](int32 I) { return Manager->GetFragmentDataChecked<FTransformFragment>(Entities[I]).GetTransform().GetLocation(); };
	// How far a point is from the navmesh, in steps: 0 on it (within 6 cm), else the smallest of 12, 20, 34, 60 cm that finds it, else 999.
	// A zombie that clips a wall is > 34 cm off (the navmesh keeps the agent radius from the walls); a few cm at a corner is only a graze.
	auto OffDistance = [&](const FVector& P)
	{
		FNavLocation Loc;
		for (const double Extent : { 6.0, 12.0, 20.0, 34.0, 60.0 })
		{
			if (NavSys->ProjectPointToNavigation(P, Loc, FVector(Extent, Extent, 60.0)))
			{
				return Extent == 6.0 ? 0.0 : Extent;
			}
		}
		return 999.0;
	};
	double WorstOff = 0.0;
	TArray<FVector4> OffSpots;

	// ---- the run: 30 Hz; Movement first, then P052 integrates
	const float Dt = 1.f / 30.f;
	const int32 MaxFrames = FMath::CeilToInt(MaxSeconds / Dt);
	const int32 CalmFramesToStop = 90;
	TArray<FVector> Previous;
	TArray<TArray<FVector2D>> Trails;
	Trails.SetNum(Entities.Num());
	for (int32 I = 0; I < Entities.Num(); ++I)
	{
		Previous.Add(Position(I));
		Trails[I].Add(FVector2D(Previous[I].X, Previous[I].Y));
	}
	int32 Calm = 0;
	int32 SettledFrame = -1;
	int32 Frames = 0;
	double RunMinSeparation = 1e9;
	double RunMinSeparationAfterEngage = 1e9;
	int32 OffNavSamples = 0;
	int32 WallHits = 0;
	double PostSettleMaxSpeed = 0.0;
	double PostSettleDrift = 0.0;
	TArray<FVector> SettlePosition;
	for (int32 Frame = 0; Frame < MaxFrames; ++Frame)
	{
		UE::Mass::FProcessingContext Context(Manager, Dt);
		UE::Mass::Executor::Run(*Movement, Context);
		UE::Mass::FProcessingContext Context2(Manager, Dt);
		UE::Mass::Executor::Run(*Representation, Context2);
		Frames = Frame + 1;

		double MaxSpeed = 0.0;
		for (int32 I = 0; I < Entities.Num(); ++I)
		{
			const FVector P = Position(I);
			MaxSpeed = FMath::Max(MaxSpeed, FVector::Dist(P, Previous[I]) / Dt);
			if (Frame % 3 == 0 && FVector::DistSquared(P, Previous[I]) > 1.0)
			{
				FVector HitLocation;
				WallHits += NavData->Raycast(Previous[I], P, HitLocation, Filter) ? 1 : 0; // touches of a navmesh border: corner grazes too
			}
			if (Frame % 2 == 0)
			{
				const double Off = OffDistance(P);
				WorstOff = FMath::Max(WorstOff, Off);
				if (Off > 20.0)
				{
					++OffNavSamples;
					OffSpots.Add(FVector4(P.X, P.Y, Frame, I));
				}
			}
			if (Frame % 10 == 0)
			{
				Trails[I].Add(FVector2D(P.X, P.Y));
			}
			Previous[I] = P;
		}
		double MinSeparation = 1e9;
		for (int32 I = 0; I < Entities.Num(); ++I)
		{
			for (int32 J = I + 1; J < Entities.Num(); ++J)
			{
				MinSeparation = FMath::Min(MinSeparation, Flat(Previous[I], Previous[J]));
			}
		}
		RunMinSeparation = FMath::Min(RunMinSeparation, MinSeparation);
		if (SettledFrame >= 0)
		{
			RunMinSeparationAfterEngage = FMath::Min(RunMinSeparationAfterEngage, MinSeparation);
			PostSettleMaxSpeed = FMath::Max(PostSettleMaxSpeed, MaxSpeed);
		}

		Calm = MaxSpeed < 4.0 ? Calm + 1 : 0;
		if (SettledFrame < 0 && Calm >= 45)
		{
			SettledFrame = Frame - 44;
			SettlePosition = Previous;
		}
		if (SettledFrame >= 0 && Calm >= CalmFramesToStop)
		{
			break;
		}
	}
	if (!SettlePosition.IsEmpty())
	{
		for (int32 I = 0; I < Entities.Num(); ++I)
		{
			PostSettleDrift = FMath::Max(PostSettleDrift, FVector::Dist(SettlePosition[I], Previous[I]));
		}
	}

	// ---- the numbers
	TArray<double> Radii;
	TArray<double> Angles;
	double MinPair = 1e9;
	int32 Off = 0;
	for (int32 I = 0; I < Entities.Num(); ++I)
	{
		Radii.Add(Flat(Previous[I], Target));
		Angles.Add(FMath::Atan2(Previous[I].Y - Target.Y, Previous[I].X - Target.X));
		Off += OffDistance(Previous[I]) > 20.0 ? 1 : 0;
		for (int32 J = I + 1; J < Entities.Num(); ++J)
		{
			MinPair = FMath::Min(MinPair, Flat(Previous[I], Previous[J]));
		}
	}
	Radii.Sort();
	Angles.Sort();
	double MaxGap = 0.0;
	for (int32 I = 0; I < Angles.Num(); ++I)
	{
		const double Next = I + 1 < Angles.Num() ? Angles[I + 1] : Angles[0] + TwoPi;
		MaxGap = FMath::Max(MaxGap, Next - Angles[I]);
	}

	// The rings by radius: a gap of more than 25 cm starts the next one.
	TArray<TArray<double>> Rings;
	for (const double R : Radii)
	{
		if (Rings.IsEmpty() || R - Rings.Last().Last() > 25.0)
		{
			Rings.AddDefaulted();
		}
		Rings.Last().Add(R);
	}
	Line(FString::Printf(TEXT("frames run %d (%.1f s), settled (all under 4 cm/s for 1.5 s) at frame %d (%.1f s)"), Frames, Frames * Dt, SettledFrame, SettledFrame < 0 ? -1.f : SettledFrame * Dt));
	Line(FString::Printf(TEXT("radius from the target: min %.0f, max %.0f cm; %d ring(s)"), Radii.IsEmpty() ? 0.0 : Radii[0], Radii.IsEmpty() ? 0.0 : Radii.Last(), Rings.Num()));
	for (int32 R = 0; R < Rings.Num(); ++R)
	{
		const TArray<double>& Ring = Rings[R];
		double Sum = 0.0;
		for (const double V : Ring) { Sum += V; }
		// the ring's angular spacing, from the zombies that stand within it
		TArray<double> RingAngles;
		for (int32 I = 0; I < Entities.Num(); ++I)
		{
			if (FMath::Abs(Flat(Previous[I], Target) - Sum / Ring.Num()) < 13.0)
			{
				RingAngles.Add(FMath::Atan2(Previous[I].Y - Target.Y, Previous[I].X - Target.X));
			}
		}
		RingAngles.Sort();
		double MinStep = 1e9, MaxStep = 0.0;
		for (int32 I = 0; I < RingAngles.Num() && RingAngles.Num() > 1; ++I)
		{
			const double Next = I + 1 < RingAngles.Num() ? RingAngles[I + 1] : RingAngles[0] + TwoPi;
			MinStep = FMath::Min(MinStep, Next - RingAngles[I]);
			MaxStep = FMath::Max(MaxStep, Next - RingAngles[I]);
		}
		Line(FString::Printf(TEXT("  ring %d: %d zombies at r = %.0f cm (%.0f..%.0f); angular step %.0f..%.0f deg"), R, Ring.Num(), Sum / Ring.Num(), Ring[0], Ring.Last(), FMath::RadiansToDegrees(MinStep), FMath::RadiansToDegrees(MaxStep)));
	}
	Line(FString::Printf(TEXT("largest angular gap between neighbours round the target: %.0f deg (even spread of %d = %.0f)"), FMath::RadiansToDegrees(MaxGap), Entities.Num(), 360.0 / FMath::Max(1, Entities.Num())));
	Line(FString::Printf(TEXT("min separation: final %.0f cm, whole run %.0f cm, after settling %.0f cm (one capsule is 72 cm wide)"), MinPair, RunMinSeparation, SettledFrame < 0 ? -1.0 : RunMinSeparationAfterEngage));
	Line(FString::Printf(TEXT("off the navmesh (more than 20 cm from it; a wall is 34+ cm beyond its edge): %d at the end, %d of %d samples during the run; farthest ever %s; %d segments touched a navmesh border (corner grazes)"), Off, OffNavSamples, (Frames / 2 + 1) * Entities.Num(), WorstOff >= 999.0 ? TEXT("> 60 cm") : *FString::Printf(TEXT("%.0f cm"), WorstOff), WallHits));
	Line(FString::Printf(TEXT("after settling: top speed %.1f cm/s, drift %.1f cm (jitter)"), PostSettleMaxSpeed, PostSettleDrift));
	{
		int32 Valid = 0, Dropped = 0, Unslotted = 0;
		Movement->GetLastSolveCounts(Valid, Dropped, Unslotted);
		Line(FString::Printf(TEXT("last slot solve: %d slots valid, %d dropped (off the navmesh or behind a border), %d zombies without a slot"), Valid, Dropped, Unslotted));
	}
	Line(FString::Printf(TEXT("searches: %d path searches, %d straight-line corridors, %d passes"), Movement->GetPathSearchCount(), Movement->GetDirectLineCount(), Movement->GetPassCount()));

	int32 SolveValid = 0, SolveDropped = 0, SolveUnslotted = 0;
	Movement->GetLastSolveCounts(SolveValid, SolveDropped, SolveUnslotted);
	const bool bOpenGround = SolveDropped == 0 && SolveUnslotted == 0; // no wall took a slot: the ring geometry must be exact
	Check(Starts.Num() == Count && SettledFrame >= 0, TEXT("every zombie stopped (settled)"));
	Check(Off == 0 && OffNavSamples == 0, TEXT("no zombie ever off the navmesh"));
	Check(WorstOff <= 34.0, TEXT("never more than 34 cm from the navmesh (no wall clipping)"));
	Check(SettledFrame < 0 || (PostSettleMaxSpeed < 4.0 && PostSettleDrift < 10.0), TEXT("no jitter once settled"));
	Check(MaxGap <= FMath::DegreesToRadians(bOpenGround ? 75.0 : 200.0), TEXT("zombies all round the target (open ground: no angular gap over 75 deg)"));
	if (bOpenGround)
	{
		Check(MinPair >= Movement->SeparationCm - 6.0, TEXT("no two zombies stacked (final min separation within 6 cm of the separation distance)"));
		Check(Radii.IsEmpty() || (Radii[0] >= Movement->RingInnerCm - 30.0 && (Count > 21 || Radii.Last() <= Movement->RingOuterCm + 30.0)), TEXT("the radii lie within the 95..220 cm rings"));
	}
	else
	{
		Line(TEXT("  [--] ring geometry checks skipped: walls took slots here (this is not open ground)"));
		Check(MinPair >= 30.0, TEXT("no two zombies on top of each other (final min separation 30 cm, crowded room)"));
	}

	// ---- the picture's data
	FString Json = FString::Printf(TEXT("{\"target\":[%.1f,%.1f],\"ring_inner\":%.1f,\"ring_outer\":%.1f,\"starts\":["), Target.X, Target.Y, Movement->RingInnerCm, Movement->RingOuterCm);
	for (int32 I = 0; I < Starts.Num(); ++I)
	{
		Json += FString::Printf(TEXT("%s[%.1f,%.1f]"), I ? TEXT(",") : TEXT(""), Starts[I].X, Starts[I].Y);
	}
	Json += TEXT("],\"final\":[");
	for (int32 I = 0; I < Entities.Num(); ++I)
	{
		Json += FString::Printf(TEXT("%s[%.1f,%.1f]"), I ? TEXT(",") : TEXT(""), Previous[I].X, Previous[I].Y);
	}
	Json += TEXT("],\"trails\":[");
	for (int32 I = 0; I < Trails.Num(); ++I)
	{
		Json += I ? TEXT(",[") : TEXT("[");
		for (int32 K = 0; K < Trails[I].Num(); ++K)
		{
			Json += FString::Printf(TEXT("%s[%.0f,%.0f]"), K ? TEXT(",") : TEXT(""), Trails[I][K].X, Trails[I][K].Y);
		}
		Json += TEXT("]");
	}
	Json += TEXT("],\"off\":[");
	for (int32 I = 0; I < OffSpots.Num(); ++I)
	{
		Json += FString::Printf(TEXT("%s[%.0f,%.0f,%.0f,%.0f]"), I ? TEXT(",") : TEXT(""), OffSpots[I].X, OffSpots[I].Y, OffSpots[I].Z, OffSpots[I].W);
	}
	Json += TEXT("]}");
	Log += TEXT("JSON ") + Json + TEXT("\n");

	Representation->ConditionalBeginDestroy();
	Movement->ConditionalBeginDestroy();
	Manager->Deinitialize();

	Log = FString::Printf(TEXT("%s: P054 crowd steering self-test\n"), bPass ? TEXT("PASS") : TEXT("FAIL")) + Log;
	UE_LOG(LogMAZombieSteer, Display, TEXT("P054 crowd steering self-test: %s"), bPass ? TEXT("PASS") : TEXT("FAIL"));
	return Log;
}
