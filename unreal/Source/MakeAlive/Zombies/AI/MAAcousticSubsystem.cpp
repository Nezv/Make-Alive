#include "Zombies/AI/MAAcousticSubsystem.h"

#include "DrawDebugHelpers.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "MALightingRig.h"
#include "Math/UnrealMathUtility.h"

namespace
{
	int32 GAcousticDebug = 0;
	FAutoConsoleVariableRef CVarAcousticDebug(TEXT("MA.Acoustic.Debug"), GAcousticDebug,
		TEXT("1 = draw the acoustic bus's recent events (rings of their audible radius) for 3 seconds."), ECVF_Default);

	constexpr float DebugSeconds = 3.f;
}

float UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind Kind)
{
	switch (Kind)
	{
	case EMAAcousticKind::GunSniper:
	case EMAAcousticKind::GunShotgun:        return 145.f;
	case EMAAcousticKind::GunAssaultRifle:   return 125.f;
	case EMAAcousticKind::GunPistol:         return 90.f;
	case EMAAcousticKind::GunSuppressed:     return 20.f;
	case EMAAcousticKind::Explosion:         return 180.f;
	case EMAAcousticKind::BreakingGlass:     return 55.f;
	case EMAAcousticKind::ThrownBottle:      return 42.f;
	case EMAAcousticKind::DoorBarge:         return 35.f;
	case EMAAcousticKind::MeleeHit:          return 16.f;
	case EMAAcousticKind::FootstepSprint:    return 14.f;
	case EMAAcousticKind::FootstepSprintHard:return 22.f;
	case EMAAcousticKind::FootstepWalk:      return 6.f;
	case EMAAcousticKind::FootstepCrouch:    return 2.5f;
	default:                                 return 0.f;
	}
}

bool UMAAcousticSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	// Game worlds only (the street, tests); the editor's preview worlds and the menu's empty map have no zombies to hear.
	return Super::ShouldCreateSubsystem(Outer) && World && World->IsGameWorld();
}

TStatId UMAAcousticSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAAcousticSubsystem, STATGROUP_Tickables);
}

void UMAAcousticSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	History.SetNum(HistoryCapacity);
	Pending.Reserve(64);
}

void UMAAcousticSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	// FLASH-01: install the gameplay indoor model so every emitter's IsIndoor() and the anger processor's
	// listener side see the building shells. The lighting rig carries the placed building footprints.
	SetIndoorResolver([this](const FVector& Location) { return ResolveIndoor(Location); });
}

void UMAAcousticSubsystem::Deinitialize()
{
	Pending.Empty();
	History.Empty();
	Openings.Empty();
	HistoryHead = HistoryCount = 0;
	OnBatch.Clear();
	IndoorResolver = nullptr;
	IndoorRig = nullptr;
	NextIndoorRigSearch = 0.0;
	Super::Deinitialize();
}

bool UMAAcousticSubsystem::ResolveIndoor(const FVector& Location) const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}
	AMALightingRig* Rig = IndoorRig.Get();
	if ((!Rig || Rig->Buildings.IsEmpty()) && World->GetTimeSeconds() >= NextIndoorRigSearch)
	{
		NextIndoorRigSearch = World->GetTimeSeconds() + 1.0;
		for (TActorIterator<AMALightingRig> It(World); It; ++It)
		{
			if (!It->Buildings.IsEmpty())
			{
				IndoorRig = *It;
				Rig = *It;
				break;
			}
		}
	}
	if (Rig && !Rig->Buildings.IsEmpty())
	{
		return Rig->IsIndoors(Location);
	}
	// No footprints (a stripped map or test world): anything under a static roof is indoors.
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MAAcousticIndoor), false);
	FHitResult Hit;
	return World->LineTraceSingleByObjectType(Hit, Location + FVector(0.0, 0.0, 2.0), Location + FVector(0.0, 0.0, 1000.0),
		FCollisionObjectQueryParams(ECC_WorldStatic), Params);
}

void UMAAcousticSubsystem::Emit(const UObject* WorldContext, EMAAcousticKind Kind, const FVector& Origin, AActor* Instigator,
	bool bIndoorOrigin, float PeakEnergy, float RadiusOverrideMeters)
{
	const UWorld* World = WorldContext ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	UMAAcousticSubsystem* Bus = World ? World->GetSubsystem<UMAAcousticSubsystem>() : nullptr;
	if (!Bus)
	{
		return;
	}
	FMAAcousticEvent Event;
	Event.Origin = Origin;
	Event.Kind = Kind;
	Event.MaxRadiusMeters = RadiusOverrideMeters >= 0.f ? RadiusOverrideMeters : GetCalibratedRadiusMeters(Kind);
	Event.PeakEnergy = PeakEnergy;
	Event.InstigatorActor = Instigator;
	Event.bIndoorOrigin = bIndoorOrigin;
	Bus->EmitEvent(Event);
}

void UMAAcousticSubsystem::EmitEvent(const FMAAcousticEvent& InEvent)
{
	if (InEvent.MaxRadiusMeters <= 0.f || InEvent.PeakEnergy <= 0.f)
	{
		return;
	}
	FMAAcousticEvent Event = InEvent;
	Event.TimeSeconds = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	Event.FrameNumber = GFrameCounter;
	if (Pending.Num() >= MaxPendingPerFrame)
	{
		// A burst (an automatic weapon, a pile of footsteps): keep the loudest by radius x energy.
		int32 Weakest = 0;
		float WeakestScore = TNumericLimits<float>::Max();
		for (int32 i = 0; i < Pending.Num(); ++i)
		{
			const float Score = Pending[i].MaxRadiusMeters * Pending[i].PeakEnergy;
			if (Score < WeakestScore) { WeakestScore = Score; Weakest = i; }
		}
		if (Event.MaxRadiusMeters * Event.PeakEnergy <= WeakestScore)
		{
			return;
		}
		Pending[Weakest] = Event;
		return;
	}
	Pending.Add(Event);
}

int32 UMAAcousticSubsystem::RegisterOpening(const FVector& Location, float RadiusCm)
{
	const int32 Handle = NextOpeningHandle++;
	Openings.Add({FVector4(Location.X, Location.Y, Location.Z, FMath::Max(RadiusCm, 1.f)), Handle});
	return Handle;
}

void UMAAcousticSubsystem::UnregisterOpening(int32 Handle)
{
	Openings.RemoveAll([Handle](const FOpening& O) { return O.Handle == Handle; });
}

bool UMAAcousticSubsystem::AnyOpeningOnSegment(const FVector& A, const FVector& B) const
{
	for (const FOpening& O : Openings)
	{
		const FVector Center(O.LocationRadius.X, O.LocationRadius.Y, O.LocationRadius.Z);
		const float R = static_cast<float>(O.LocationRadius.W);
		if (FMath::PointDistToSegmentSquared(Center, A, B) <= R * R)
		{
			return true;
		}
	}
	return false;
}

FMAAcousticHeard UMAAcousticSubsystem::Hear(const FMAAcousticEvent& Event, const FVector& ListenerLocation, bool bListenerIndoor) const
{
	FMAAcousticHeard Heard;
	float RadiusCm = Event.MaxRadiusMeters * 100.f;
	const double DistSq = FVector::DistSquared(Event.Origin, ListenerLocation);
	if (DistSq >= static_cast<double>(RadiusCm) * RadiusCm)
	{
		return Heard; // beyond the full radius: nothing, whatever the walls do
	}
	if (Event.bIndoorOrigin != bListenerIndoor && !AnyOpeningOnSegment(Event.Origin, ListenerLocation))
	{
		RadiusCm *= WallDampening;
		Heard.bDamped = true;
	}
	if (DistSq >= static_cast<double>(RadiusCm) * RadiusCm)
	{
		return Heard;
	}
	const float Dist = static_cast<float>(FMath::Sqrt(DistSq));
	const float Falloff = 1.f - Dist / RadiusCm;
	Heard.Energy = Event.PeakEnergy * Falloff * Falloff;
	Heard.DistanceMeters = Dist * 0.01f;
	return Heard;
}

const FMAAcousticEvent& UMAAcousticSubsystem::HistoryAt(int32 LogicalIndex) const
{
	const int32 Oldest = (HistoryHead - HistoryCount + HistoryCapacity) % HistoryCapacity;
	return History[(Oldest + LogicalIndex) % HistoryCapacity];
}

bool UMAAcousticSubsystem::GetHistoryEvent(int32 Index, FMAAcousticEvent& Out) const
{
	if (Index < 0 || Index >= HistoryCount)
	{
		return false;
	}
	Out = HistoryAt(Index);
	return true;
}

void UMAAcousticSubsystem::ForEachEventInRadius(const FVector& ListenerLocation, bool bListenerIndoor, float MaxAgeSeconds,
	TFunctionRef<void(const FMAAcousticEvent&, const FMAAcousticHeard&)> Func) const
{
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	for (int32 i = 0; i < HistoryCount; ++i)
	{
		const FMAAcousticEvent& Event = HistoryAt(i);
		if (MaxAgeSeconds >= 0.f && Now - Event.TimeSeconds > MaxAgeSeconds)
		{
			continue;
		}
		FMAAcousticHeard Heard = Hear(Event, ListenerLocation, bListenerIndoor);
		if (Heard.Energy > 0.f)
		{
			Heard.EventIndex = i;
			Func(Event, Heard);
		}
	}
}

void UMAAcousticSubsystem::ComputeAudibility(TConstArrayView<FVector> Positions, TConstArrayView<uint8> Indoor, float MaxAgeSeconds,
	TArray<FMAAcousticHeard>& OutLoudest, bool bUseResolver) const
{
	OutLoudest.SetNum(Positions.Num());
	for (FMAAcousticHeard& H : OutLoudest) { H = FMAAcousticHeard(); }
	if (HistoryCount == 0 || Positions.Num() == 0)
	{
		return;
	}
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	const bool bHaveFlags = Indoor.Num() == Positions.Num();
	// Events outer, listeners inner: the event's fields stay in registers across the flat position loop.
	for (int32 e = 0; e < HistoryCount; ++e)
	{
		const FMAAcousticEvent& Event = HistoryAt(e);
		if (MaxAgeSeconds >= 0.f && Now - Event.TimeSeconds > MaxAgeSeconds)
		{
			continue;
		}
		const double RadiusCm = Event.MaxRadiusMeters * 100.0;
		const double RadiusSq = RadiusCm * RadiusCm;
		for (int32 l = 0; l < Positions.Num(); ++l)
		{
			if (FVector::DistSquared(Event.Origin, Positions[l]) >= RadiusSq)
			{
				continue; // the cheap cull: almost every pair ends here
			}
			const bool bIn = bHaveFlags ? Indoor[l] != 0 : (bUseResolver ? IsIndoor(Positions[l]) : false);
			FMAAcousticHeard Heard = Hear(Event, Positions[l], bIn);
			if (Heard.Energy > OutLoudest[l].Energy)
			{
				Heard.EventIndex = e;
				OutLoudest[l] = Heard;
			}
		}
	}
}

void UMAAcousticSubsystem::Flush()
{
	if (Pending.Num() == 0)
	{
		return;
	}
	for (const FMAAcousticEvent& Event : Pending)
	{
		History[HistoryHead] = Event;
		HistoryHead = (HistoryHead + 1) % HistoryCapacity;
		HistoryCount = FMath::Min(HistoryCount + 1, HistoryCapacity);
	}
	OnBatch.Broadcast(Pending.GetData(), Pending.Num());
	Pending.Reset(); // keeps the allocation: no per-frame malloc
}

void UMAAcousticSubsystem::DrawDebug() const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	for (int32 i = 0; i < HistoryCount; ++i)
	{
		const FMAAcousticEvent& Event = HistoryAt(i);
		const double Age = Now - Event.TimeSeconds;
		if (Age > DebugSeconds)
		{
			continue;
		}
		const uint8 Fade = static_cast<uint8>(255.0 * (1.0 - Age / DebugSeconds));
		const FColor Color = Event.bIndoorOrigin ? FColor(Fade, Fade, 0) : FColor(0, Fade, Fade);
		DrawDebugCircle(World, Event.Origin, Event.MaxRadiusMeters * 100.f, 48, Color, false, 0.f, 0, 8.f,
			FVector(1, 0, 0), FVector(0, 1, 0), false);
		DrawDebugPoint(World, Event.Origin, 14.f, Color, false, 0.f);
	}
	for (const FOpening& O : Openings)
	{
		DrawDebugSphere(World, FVector(O.LocationRadius.X, O.LocationRadius.Y, O.LocationRadius.Z), static_cast<float>(O.LocationRadius.W), 8, FColor::Green, false, 0.f);
	}
}

void UMAAcousticSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	Flush();
	if (GAcousticDebug != 0)
	{
		DrawDebug();
	}
}
