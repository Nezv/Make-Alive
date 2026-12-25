#include "City/Interactables/ClimbRoute.h"

#include "Components/BoxComponent.h"
#include "GameFramework/Pawn.h"

namespace
{
	const FName VerbClimb(TEXT("Climb"));
	/** A survivor's feet may be this far (flat) from an end's spot, past the box, to get on. */
	constexpr float EndReachCm = 70.f;
	const FVector EndExtent(30.f, 30.f, 90.f);
}

AClimbRoute::AClimbRoute()
{
	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);
	for (int32 End = 0; End < 2; ++End)
	{
		Ends[End] = CreateDefaultSubobject<UBoxComponent>(End ? TEXT("Top") : TEXT("Ground"));
		Ends[End]->SetupAttachment(Root);
		Ends[End]->SetBoxExtent(EndExtent);
		Ends[End]->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Ends[End]->SetCollisionObjectType(ECC_PhysicsBody); // not a wall or a ledge to whoever sweeps the world
		Ends[End]->SetCollisionResponseToAllChannels(ECR_Ignore);
		Ends[End]->SetCanEverAffectNavigation(false);
	}
}

void AClimbRoute::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	if (Points.Num() < 2)
	{
		return;
	}
	Ends[0]->SetWorldLocation(Points[0] + FVector(0.f, 0.f, EndExtent.Z));
	Ends[1]->SetWorldLocation(Points.Last() + FVector(0.f, 0.f, EndExtent.Z));
	if (GetWorld() && GetWorld()->IsGameWorld())
	{
		const FString Name = FString::Printf(TEXT("MAClimb_%d_%d_%d"), FMath::RoundToInt32(Points[0].X),
			FMath::RoundToInt32(Points[0].Y), FMath::RoundToInt32(Points[0].Z));
		if (!StaticFindObjectFast(nullptr, GetOuter(), *Name))
		{
			Rename(*Name, nullptr, REN_DontCreateRedirectors | REN_NonTransactional);
		}
	}
}

float AClimbRoute::Length() const
{
	float Total = 0.f;
	for (int32 i = 1; i < Points.Num(); ++i)
	{
		Total += FVector::Dist(Points[i - 1], Points[i]);
	}
	return Total;
}

FVector AClimbRoute::At(float Along) const
{
	for (int32 i = 1; i < Points.Num(); ++i)
	{
		const float Step = FVector::Dist(Points[i - 1], Points[i]);
		if (Along <= Step && Step > 0.f)
		{
			return FMath::Lerp(Points[i - 1], Points[i], FMath::Max(Along, 0.f) / Step);
		}
		Along -= Step;
	}
	return Points.Num() ? Points.Last() : FVector::ZeroVector;
}

void AClimbRoute::GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Options) const
{
	const IMATraverser* Body = Cast<IMATraverser>(&User);
	if (Points.Num() < 2 || !Body || Body->IsTraversing())
	{
		return;
	}
	for (int32 End = 0; End < 2; ++End)
	{
		FMAInteractionOption& Option = Options.AddDefaulted_GetRef();
		Option.Verb = VerbClimb;
		Option.Index = End;
		Option.Prompt = End ? NSLOCTEXT("MAInteract", "ClimbDown", "Climb down") : NSLOCTEXT("MAInteract", "ClimbUp", "Climb up");
		Option.Bounds = Ends[End]->Bounds.GetBox();
		Option.ReachCm = EndReachCm;
		Option.bNeedsSight = false; // the roof's edge hides its own ladder
	}
}

bool AClimbRoute::ExecuteInteraction(APawn& User, FName Verb, int32 Index)
{
	IMATraverser* Body = Cast<IMATraverser>(&User);
	return Verb == VerbClimb && Body && Body->ClimbOn(*this, Index == 1);
}
