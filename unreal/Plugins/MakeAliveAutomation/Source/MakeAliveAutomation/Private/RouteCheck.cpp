#include "RouteCheck.h"

#include "EngineUtils.h" // P272: TActorIterator
#include "Components/CapsuleComponent.h"
#include "Dom/JsonObject.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "MakeAlive/Survivor/Character/MASurvivorCharacter.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogMakeAliveRoutes, Log, All);

namespace
{
	FVector Read3(const TSharedPtr<FJsonValue>& Value)
	{
		const TArray<TSharedPtr<FJsonValue>>& At = Value->AsArray();
		return FVector(At[0]->AsNumber(), At[1]->AsNumber(), At[2]->AsNumber());
	}
}

void FRouteCheck::Read(const FString& Path)
{
	FString Text;
	TSharedPtr<FJsonObject> Root;
	if (!FFileHelper::LoadFileToString(Text, *Path)
		|| !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root))
	{
		Say(false, TEXT("cannot read ") + Path);
		return;
	}
	for (const TCHAR* Kind : { TEXT("stairs"), TEXT("climbs") })
	{
		for (const TSharedPtr<FJsonValue>& Value : Root->GetArrayField(Kind))
		{
			const TSharedPtr<FJsonObject> One = Value->AsObject();
			// "check": false is a route that is in the level but not walked (a city repeats its buildings).
			if (One->HasField(TEXT("check")) && !One->GetBoolField(TEXT("check")))
			{
				continue;
			}
			FWay Made;
			Made.Name = One->GetStringField(TEXT("id")) + (Kind[0] == TEXT('s') ? TEXT(" stairs") : TEXT(" fire escape"));
			for (const TSharedPtr<FJsonValue>& At : One->GetArrayField(TEXT("points")))
			{
				Made.Points.Add(Read3(At));
			}
			if (Kind[0] == TEXT('s'))
			{
				Made.Roof = One->GetNumberField(TEXT("roof"));
			}
			else
			{
				Made.Out = Read3(One->TryGetField(TEXT("out")));
			}
			if (One->HasField(TEXT("start")))
			{
				Made.Start = Read3(One->TryGetField(TEXT("start")));
				Made.bHasStart = true;
			}
			Ways.Add(MoveTemp(Made));
		}
	}
}

void FRouteCheck::Say(bool bOk, const FString& What)
{
	(bOk ? Passed : Failed) += 1;
	UE_LOG(LogMakeAliveRoutes, Display, TEXT("CHECK %s: %s"), bOk ? TEXT("PASS") : TEXT("FAIL"), *What);
}

void FRouteCheck::Next()
{
	++Way;
	Point = Stage = 0;
	Age = 0.f;
	bClimbed = false;
}

bool FRouteCheck::Tick(ASurvivorCharacter* Walker, float DeltaSeconds)
{
	if (Way >= Ways.Num())
	{
		return true;
	}
	const FWay& Now = Ways[Way];
	const float Half = Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Feet = Walker->GetActorLocation() - FVector(0, 0, Half);
	AController* Player = Walker->GetController();
	const bool bStair = Now.Out.IsZero();
	Age += DeltaSeconds;
	if (Stage == 0) // to the foot of it
	{
		Walker->GetCharacterMovement()->StopMovementImmediately();
		// A stair starts at its foot; a fire escape starts out on its pavement: where the route says, or else on
		// its side of the one street.
		const FVector From = bStair ? Now.Points[0]
			: Now.bHasStart ? Now.Start
			: FVector(FMath::Sign(Now.Points[0].X) * 600.f, Now.Points[0].Y, Now.Points[0].Z + 20.f);
		Walker->SetActorLocation(From + FVector(0, 0, Half + 5), false, nullptr, ETeleportType::TeleportPhysics);
		Stage = 1;
		Age = 0.f;
		return false;
	}
	if (Stage == 1) // stand a moment
	{
		if (Age > 0.6f)
		{
			Stage = bStair ? 2 : 10;
			Point = 1;
			Age = 0.f;
		}
		return false;
	}
	if (Stage == 10) // a fire escape: from the pavement into the side gap, to under its ladder
	{
		const FVector Way2D(Now.Points[0].X - Feet.X, Now.Points[0].Y - Feet.Y, 0);
		const bool bThere = Way2D.Size() < 50.f;
		if (bThere || Age > 15.f)
		{
			Say(bThere, FString::Printf(TEXT("%s, reached on foot from the pavement (%.0f cm short)"), *Now.Name, Way2D.Size()));
			Stage = 2;
			Age = 0.f;
			if (!bThere)
			{
				Walker->SetActorLocation(Now.Points[0] + FVector(0, 0, Half + 5), false, nullptr, ETeleportType::TeleportPhysics);
			}
			return false;
		}
		Player->SetControlRotation(Way2D.Rotation());
		Walker->Push(FVector2D(0, 0.6f));
		return false;
	}
	if (bStair)
	{
		const FVector To = Now.Points[Point];
		const FVector Way2D(To.X - Feet.X, To.Y - Feet.Y, 0);
		if (Way2D.Size() < 30.f)
		{
			if (++Point >= Now.Points.Num())
			{
				Say(FMath::Abs(Feet.Z - Now.Roof) < 40.f,
					FString::Printf(TEXT("%s, out on the roof (feet %.0f cm, roof %.0f)"), *Now.Name, Feet.Z, Now.Roof));
				Next();
			}
			Age = 0.f;
			return false;
		}
		Player->SetControlRotation(Way2D.Rotation());
		Walker->Push(FVector2D(0, Way2D.Size() > 80.f ? 0.8f : 0.4f));
		if (Age > 12.f)
		{
			// P272: what stands nearest, when stuck (a companion on the stairs, a stray, a zombie?)
			FString Who = TEXT("none");
			double Nearest = 1e9;
			for (TActorIterator<APawn> It(Walker->GetWorld()); It; ++It)
			{
				const double D = FVector::Dist(It->GetActorLocation(), Walker->GetActorLocation());
				if (*It != Walker && D < Nearest)
				{
					Nearest = D;
					Who = It->GetName();
				}
			}
			Say(false, FString::Printf(TEXT("%s, stuck before point %d of %d at (%.0f, %.0f, %.0f); nearest pawn %s at %.0f cm"), *Now.Name, Point,
				Now.Points.Num(), Feet.X, Feet.Y, Feet.Z, *Who, Nearest));
			Next();
		}
		return false;
	}
	// A fire escape: Stage 2 up (walk into the wall and hold), 3 settle on the roof, 4 down (walk out and hold).
	if (Stage == 2 || Stage == 4)
	{
		const bool bUp = Stage == 2;
		const FVector Goal = bUp ? Now.Points.Last() : Now.Points[0];
		if (bClimbed && !Walker->IsClimbing())
		{
			Stage += 1;
			Age = 0.f;
			bClimbed = false;
			return false;
		}
		bClimbed = bClimbed || Walker->IsClimbing();
		Player->SetControlRotation((bUp ? -Now.Out : Now.Out).Rotation());
		Walker->Push(FVector2D(0, 1));
		if (Age > 30.f)
		{
			Say(false, FString::Printf(TEXT("%s, could not climb %s (feet at %.0f, %.0f, %.0f; goal z %.0f)"), *Now.Name,
				bUp ? TEXT("up") : TEXT("down"), Feet.X, Feet.Y, Feet.Z, Goal.Z));
			Next();
		}
		return false;
	}
	if (Age > 1.f)
	{
		const bool bUp = Stage == 3;
		const FVector Goal = bUp ? Now.Points.Last() : Now.Points[0];
		const bool bOk = Walker->GetCharacterMovement()->IsMovingOnGround() && FVector::Dist2D(Feet, Goal) < 80.f
			&& FMath::Abs(Feet.Z - Goal.Z) < 40.f;
		Say(bOk, FString::Printf(TEXT("%s, %s (feet %.0f cm, %.0f cm off the spot)"), *Now.Name,
			bUp ? TEXT("up onto the roof") : TEXT("back down to the ground"), Feet.Z, FVector::Dist2D(Feet, Goal)));
		if (bUp)
		{
			Stage = 4;
			Age = 0.f;
		}
		else
		{
			Next();
		}
	}
	return false;
}
