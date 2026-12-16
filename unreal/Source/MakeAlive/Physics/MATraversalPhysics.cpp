#include "Physics/MATraversalPhysics.h"

#include "Components/CapsuleComponent.h"
#include "CollisionQueryParams.h"
#include "DrawDebugHelpers.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"

float MATraversalPhysics::FallSeverity(float ImpactSpeedCmS, float SafeSpeed, float LethalSpeed)
{
	if (LethalSpeed <= SafeSpeed)
	{
		return ImpactSpeedCmS > SafeSpeed ? 1.f : 0.f;
	}
	return FMath::Clamp((ImpactSpeedCmS - SafeSpeed) / (LethalSpeed - SafeSpeed), 0.f, 1.f);
}

float MATraversalPhysics::FallDamage(float ImpactSpeedCmS, float MaxHealth, float SafeSpeed, float LethalSpeed)
{
	if (ImpactSpeedCmS < SafeSpeed)
	{
		return 0.f;
	}
	const float T = FallSeverity(ImpactSpeedCmS, SafeSpeed, LethalSpeed);
	return FMath::Max(0.f, MaxHealth) * T * T;
}

namespace
{
	/** One probe's worth of world access, so the steps below read as a list of questions. */
	struct FProbe
	{
		const UWorld* World;
		FCollisionObjectQueryParams Objects;
		FCollisionQueryParams Query;
		const FMATraversalParams& Params;

		FProbe(const UWorld* InWorld, const AActor* Self, const FMATraversalParams& InParams)
			: World(InWorld), Objects(InParams.ObjectTypeMask), Query(SCENE_QUERY_STAT(MATraversal), false, Self), Params(InParams)
		{
		}

		bool Sweep(const FVector& From, const FVector& To, float Radius, FHitResult& Hit) const
		{
			return World->SweepSingleByObjectType(Hit, From, To, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Query);
		}

		bool Down(const FVector& From, float Depth, FHitResult& Hit) const
		{
			return World->LineTraceSingleByObjectType(Hit, From, From - FVector(0.f, 0.f, Depth), Objects, Query);
		}

		/** True when a capsule of this size at Centre touches anything. */
		bool Blocked(const FVector& Centre, float Radius, float HalfHeight) const
		{
			return World->OverlapAnyTestByObjectType(Centre, FQuat::Identity, Objects, FCollisionShape::MakeCapsule(Radius, HalfHeight), Query);
		}
	};

	bool Walkable(const FHitResult& Hit, const FMATraversalParams& Params)
	{
		return Hit.bBlockingHit && !Hit.bStartPenetrating && Hit.ImpactNormal.Z >= Params.WalkableNormalZ;
	}
}

bool FMATraversalProbe::FindVaultOrMantleLedge(const ACharacter* Character, const FVector& Direction, const FMATraversalParams& Params, FMATraversalResult& Out)
{
	Out = FMATraversalResult();
	const UWorld* World = Character ? Character->GetWorld() : nullptr;
	const UCapsuleComponent* Capsule = Character ? Character->GetCapsuleComponent() : nullptr;
	if (!World || !Capsule)
	{
		return false;
	}

	FVector Forward = Direction;
	Forward.Z = 0.f;
	if (!Forward.Normalize())
	{
		Forward = Character->GetActorForwardVector().GetSafeNormal2D();
	}
	if (Forward.IsNearlyZero())
	{
		return false;
	}

	const float Radius = Capsule->GetScaledCapsuleRadius();
	const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
	const FVector Centre = Character->GetActorLocation();
	const float FeetZ = Centre.Z - HalfHeight;
	const FProbe Probe(World, Character, Params);
	const float R = Params.ProbeRadius;

	// 1. The obstacle's face: sweeps at the foot, the waist and the chest (an apron under a table top, or legs, must
	//    not hide it); the nearest steep hit wins.
	const float Heights[3] = { Params.MinHeight - R, 0.5f * (Params.MinHeight + Params.MaxHeight), Params.MaxHeight - R };
	FHitResult Front;
	bool bFront = false;
	for (const float H : Heights)
	{
		const FVector From(Centre.X, Centre.Y, FeetZ + H);
		FHitResult Hit;
		if (Probe.Sweep(From, From + Forward * (Radius + Params.ReachDistance), R, Hit) && !Hit.bStartPenetrating && Hit.ImpactNormal.Z < 0.5f
			&& (!bFront || Hit.Distance < Front.Distance))
		{
			Front = Hit;
			bFront = true;
		}
	}
	if (!bFront)
	{
		return false;
	}

	FVector Normal = Front.ImpactNormal.GetSafeNormal2D();
	if (Normal.IsNearlyZero())
	{
		Normal = -Forward;
	}
	const FVector Inward = -Normal;

	// 2. Too tall? Something at head-over-the-top height as near as the face means a wall, not a ledge.
	{
		const FVector From(Centre.X, Centre.Y, FeetZ + Params.MaxHeight + 25.f);
		FHitResult Hit;
		if (Probe.Sweep(From, From + Forward * (Radius + Params.ReachDistance), R, Hit) && (Hit.bStartPenetrating || Hit.Distance <= Front.Distance + 25.f))
		{
			return false;
		}
	}

	// 3. The top: straight down just past the face.
	const FVector Past = FVector(Front.ImpactPoint.X, Front.ImpactPoint.Y, 0.f) + Inward * 4.f;
	FHitResult TopHit;
	if (!Probe.Down(FVector(Past.X, Past.Y, FeetZ + Params.MaxHeight + 25.f), Params.MaxHeight + 25.f - (Params.MinHeight - 20.f), TopHit) || !Walkable(TopHit, Params))
	{
		return false;
	}
	const float TopZ = TopHit.ImpactPoint.Z;
	const float Height = TopZ - FeetZ;
	if (Height < Params.MinHeight || Height > Params.MaxHeight)
	{
		return false;
	}
	const FVector Top(Past.X, Past.Y, TopZ);

	// 4. Room above the top for the body to pass.
	{
		FHitResult Hit;
		if (Probe.Sweep(Top + FVector(0.f, 0.f, R + 2.f), Top + FVector(0.f, 0.f, Params.ClearanceAbove), R, Hit))
		{
			return false;
		}
	}

	// 5. How thick: follow the top inward until it ends (an edge) or a wall stands on it.
	float WallDistance = Params.MaxScanDepth;
	{
		FHitResult Hit;
		const FVector From = Top + FVector(0.f, 0.f, R + 8.f);
		if (Probe.Sweep(From, From + Inward * Params.MaxScanDepth, R, Hit) && !Hit.bStartPenetrating)
		{
			WallDistance = Hit.Distance;
		}
	}
	float Thickness = WallDistance;
	bool bEdge = false;
	for (float D = Params.ScanStep; D <= WallDistance; D += Params.ScanStep)
	{
		const FVector Q = Top + Inward * D;
		FHitResult Hit;
		const bool bStillTop = Probe.Down(Q + FVector(0.f, 0.f, 30.f), 55.f, Hit) && Walkable(Hit, Params) && FMath::Abs(Hit.ImpactPoint.Z - TopZ) <= 15.f;
		if (!bStillTop)
		{
			Thickness = D - 0.5f * Params.ScanStep; // the edge is somewhere in the last step
			bEdge = true;
			break;
		}
	}

	const FVector WarpStart(Front.ImpactPoint.X - Inward.X * (Radius + 2.f), Front.ImpactPoint.Y - Inward.Y * (Radius + 2.f), Centre.Z);
	const FRotator Facing = Inward.Rotation();

	auto Finish = [&](EMATraversalKind Kind, const FVector& Apex, const FVector& Landing)
	{
		Out.Kind = Kind;
		Out.ObstacleHeight = Height;
		Out.ObstacleThickness = Thickness;
		Out.FrontPoint = Front.ImpactPoint;
		Out.FrontNormal = Normal;
		Out.LedgeTop = Top;
		Out.WarpStart = WarpStart;
		Out.WarpApex = Apex;
		Out.WarpLanding = Landing;
		Out.WarpRotation = Facing;
		if (Params.bDebugDraw)
		{
#if ENABLE_DRAW_DEBUG
			const FColor Colour = Kind == EMATraversalKind::Vault ? FColor::Cyan : FColor::Yellow;
			DrawDebugSphere(World, Top, 6.f, 8, Colour, false, 2.f);
			DrawDebugLine(World, WarpStart, Apex, Colour, false, 2.f);
			DrawDebugLine(World, Apex, Landing, Colour, false, 2.f);
			DrawDebugCapsule(World, Landing, HalfHeight, Radius, FQuat::Identity, Colour, false, 2.f);
#endif
		}
		return true;
	};

	// 6a. Vault: a thin barrier with a floor beyond it to land on.
	if (bEdge && Thickness <= Params.ThinMaxThickness)
	{
		const FVector Beyond = Top + Inward * (Thickness + Params.LandingForward);
		FHitResult Floor;
		if (Probe.Down(FVector(Beyond.X, Beyond.Y, TopZ + 30.f), TopZ + 30.f - (FeetZ - Params.MaxDropBeyond), Floor) && Walkable(Floor, Params)
			&& Floor.ImpactPoint.Z <= FeetZ + Params.MaxRiseBeyond)
		{
			const FVector Landing(Beyond.X, Beyond.Y, Floor.ImpactPoint.Z + HalfHeight + 2.f);
			if (!Probe.Blocked(Landing, Radius * 0.9f, HalfHeight))
			{
				const FVector Apex = Top + Inward * (0.5f * Thickness) + FVector(0.f, 0.f, Params.VaultPoseHalfHeight + 15.f);
				return Finish(EMATraversalKind::Vault, Apex, Landing);
			}
		}
	}

	// 6b. Mantle: room on top for the whole body to stand.
	if (Thickness >= 2.f * Radius + 10.f)
	{
		const FVector Stand = Top + Inward * (Radius + 5.f) + FVector(0.f, 0.f, HalfHeight + 2.f);
		if (!Probe.Blocked(Stand, Radius * 0.9f, HalfHeight))
		{
			const FVector Apex = Top + FVector(0.f, 0.f, HalfHeight + 20.f) - Inward * (Radius * 0.5f);
			return Finish(EMATraversalKind::Mantle, Apex, Stand);
		}
	}

	return false;
}
