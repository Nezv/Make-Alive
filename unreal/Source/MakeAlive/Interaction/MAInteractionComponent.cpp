#include "Interaction/MAInteractionComponent.h"

#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/Controller.h"
#include "GameFramework/Pawn.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAInteraction, Log, All);

namespace
{
	constexpr float LookEverySeconds = 0.1f;
	constexpr float LookRadiusCm = 320.f;     // wide enough to touch anything with a part within reach
	constexpr float HeightCm = 140.f;         // up or down from the survivor's middle: from the floor to above the head
	constexpr float FacingDot = 0.42f;        // about 65 degrees either side
	constexpr float AimedDegrees = 10.f;
	constexpr float DegreesPerCm = 0.15f;     // how much being nearer counts against being looked at
	constexpr float ServerSlackCm = 120.f;    // what the server grants for lag

	float FlatDistance(const FVector& From, const FBox& Box)
	{
		return FVector2D(Box.GetClosestPointTo(From) - From).Size();
	}

	bool WithinReach(const FVector& From, const FMAInteractionOption& Option, float SlackCm)
	{
		return Option.Bounds.IsValid && FlatDistance(From, Option.Bounds) <= Option.ReachCm + SlackCm
			&& Option.Bounds.Max.Z >= From.Z - HeightCm - SlackCm && Option.Bounds.Min.Z <= From.Z + HeightCm + SlackCm;
	}

	/** How far the line of sight passes from the box, in degrees; 0 through it. */
	float AimDegrees(const FMAInteractionView& View, const FBox& Box)
	{
		if (FMath::LineBoxIntersection(Box.ExpandBy(3.f), View.Eye, View.Eye + View.Dir * 1500.f, View.Dir * 1500.f))
		{
			return 0.f;
		}
		const float Depth = FMath::Max(0.f, static_cast<float>(FVector::DotProduct(Box.GetCenter() - View.Eye, View.Dir)));
		const FVector To = (Box.GetClosestPointTo(View.Eye + View.Dir * Depth) - View.Eye).GetSafeNormal();
		return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(static_cast<float>(FVector::DotProduct(To, View.Dir)), -1.f, 1.f)));
	}

	bool Facing(const FMAInteractionView& View, const FBox& Box)
	{
		const FVector2D To(Box.GetCenter() - View.From);
		return FlatDistance(View.From, Box) < 1.f // standing in it
			|| FVector2D::DotProduct(To.GetSafeNormal(), FVector2D(View.Dir).GetSafeNormal()) >= FacingDot;
	}

	bool InSight(const APawn& User, const FVector& From, const AActor* Target, const FVector& At)
	{
		FCollisionQueryParams Params(SCENE_QUERY_STAT(MAInteractSight), false, &User);
		Params.AddIgnoredActor(Target);
		FHitResult Hit;
		while (User.GetWorld()->LineTraceSingleByChannel(Hit, From, At, ECC_Visibility, Params))
		{
			// furniture in between (the chair at a desk) hides nothing; a wall does
			const AActor* Between = Hit.GetActor();
			if (!Between || !Between->ActorHasTag(TEXT("MARooms")))
			{
				return false;
			}
			Params.AddIgnoredActor(Between);
		}
		return true;
	}

	/** What the survivor sits in: while seated nothing else can be used. */
	AActor* SeatOf(const APawn& User)
	{
		AActor* Parent = User.GetAttachParentActor();
		return Cast<IMAInteractable>(Parent) ? Parent : nullptr;
	}
}

UMAInteractionComponent::UMAInteractionComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickInterval = LookEverySeconds;
	SetIsReplicatedByDefault(true); // for the server call
}

void UMAInteractionComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	SetFocus(nullptr, FMAInteractionOption());
	Super::EndPlay(Reason);
}

void UMAInteractionComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	RefreshFocus();
}

AActor* UMAInteractionComponent::FindBest(const APawn& User, const FMAInteractionView& View, FMAInteractionOption& Out)
{
	const UWorld* World = User.GetWorld();
	if (!World)
	{
		return nullptr;
	}
	TSet<AActor*> Around;
	AActor* Seat = SeatOf(User);
	if (Seat)
	{
		Around.Add(Seat);
	}
	else
	{
		TArray<FOverlapResult> Overlaps;
		World->OverlapMultiByObjectType(Overlaps, View.From, FQuat::Identity, FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllObjects),
			FCollisionShape::MakeSphere(LookRadiusCm), FCollisionQueryParams(SCENE_QUERY_STAT(MAInteract), false, &User));
		for (const FOverlapResult& Overlap : Overlaps)
		{
			Around.Add(Overlap.GetActor());
		}
	}

	struct FCandidate
	{
		AActor* Actor;
		FMAInteractionOption Option;
		float Score;
	};
	TArray<FCandidate> Candidates;
	TArray<FMAInteractionOption> Options;
	for (AActor* Actor : Around)
	{
		const IMAInteractable* Interactable = Cast<IMAInteractable>(Actor);
		if (!Interactable)
		{
			continue;
		}
		Options.Reset();
		Interactable->GetInteractions(User, Options);
		for (const FMAInteractionOption& Option : Options)
		{
			if (!WithinReach(View.From, Option, 0.f))
			{
				continue;
			}
			const float Aim = AimDegrees(View, Option.Bounds);
			if (Option.bAimed ? Aim > AimedDegrees : !Facing(View, Option.Bounds))
			{
				continue;
			}
			Candidates.Add({ Actor, Option, Aim + FlatDistance(View.From, Option.Bounds) * DegreesPerCm });
		}
	}
	// the sight traces only until the first that is seen
	Candidates.Sort([](const FCandidate& A, const FCandidate& B) { return A.Score < B.Score; });
	for (const FCandidate& Candidate : Candidates)
	{
		if (!Candidate.Option.bNeedsSight || InSight(User, View.From, Candidate.Actor, Candidate.Option.Bounds.GetCenter()))
		{
			Out = Candidate.Option;
			return Candidate.Actor;
		}
	}
	return nullptr;
}

void UMAInteractionComponent::RefreshFocus()
{
	const APawn* User = GetOwner<APawn>();
	FMAInteractionOption Option;
	AActor* Best = nullptr;
	if (User && User->IsLocallyControlled() && User->IsPlayerControlled())
	{
		FMAInteractionView View;
		FRotator Looking;
		User->GetController()->GetPlayerViewPoint(View.Eye, Looking);
		View.Dir = Looking.Vector();
		View.From = User->GetActorLocation();
		Best = FindBest(*User, View, Option);
	}
	SetFocus(Best, Option);
}

void UMAInteractionComponent::SetFocus(AActor* Actor, const FMAInteractionOption& Option)
{
	AActor* Was = Focus.Get();
	if (Was != Actor || FocusOption.Verb != Option.Verb || FocusOption.Index != Option.Index)
	{
		if (IMAInteractable* Old = Cast<IMAInteractable>(Was); Old && Was != Actor)
		{
			Old->SetInteractionFocus(NAME_None, INDEX_NONE);
		}
		if (IMAInteractable* New = Cast<IMAInteractable>(Actor))
		{
			New->SetInteractionFocus(Option.Verb, Option.Index);
		}
	}
	Focus = Actor;
	FocusOption = Option;
}

bool UMAInteractionComponent::InteractFocused()
{
	RefreshFocus(); // as it is at the press, not up to a tenth of a second ago
	AActor* Target = Focus.Get();
	if (!Target)
	{
		return false;
	}
	Server_Interact(Target, FocusOption.Verb, FocusOption.Index);
	RefreshFocus(); // on the host it is done already: the prompt follows at once
	return true;
}

void UMAInteractionComponent::Server_Interact_Implementation(AActor* Target, FName Verb, int32 Index)
{
	Interact(Target, Verb, Index);
}

bool UMAInteractionComponent::Interact(AActor* Target, FName Verb, int32 Index)
{
	APawn* User = GetOwner<APawn>();
	IMAInteractable* Interactable = Cast<IMAInteractable>(Target);
	if (!User || !User->HasAuthority() || !Interactable)
	{
		return false;
	}
	const AActor* Seat = SeatOf(*User);
	TArray<FMAInteractionOption> Options;
	if (!Seat || Seat == Target)
	{
		Interactable->GetInteractions(*User, Options);
	}
	const FMAInteractionOption* Asked = Options.FindByPredicate([Verb, Index](const FMAInteractionOption& Option)
	{
		return Option.Verb == Verb && Option.Index == Index;
	});
	const bool bDone = Asked && WithinReach(User->GetActorLocation(), *Asked, ServerSlackCm)
		&& Interactable->ExecuteInteraction(*User, Verb, Index);
	UE_LOG(LogMAInteraction, Display, TEXT("INTERACT %s %s %s %d: %s"), *User->GetName(), *Verb.ToString(), *Target->GetName(), Index,
		bDone ? TEXT("done") : TEXT("refused"));
	return bDone;
}
