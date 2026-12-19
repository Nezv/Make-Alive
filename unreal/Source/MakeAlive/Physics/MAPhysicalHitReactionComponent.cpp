#include "Physics/MAPhysicalHitReactionComponent.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Physics/MARagdollComponent.h"
#include "PhysicsControlComponent.h"
#include "PhysicsControlData.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/BodySetup.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAHitReaction, Log, All);

namespace
{
	FName ChainSetNameFor(FName RootBone)
	{
		return FName(*FString::Printf(TEXT("MAHitChain_%s"), *RootBone.ToString()));
	}
}

UMAPhysicalHitReactionComponent::UMAPhysicalHitReactionComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false; // only while at least one chain is active
	SetIsReplicatedByDefault(true);

	TorsoRootBone = FName(TEXT("spine_02"));
	ArmRootBones.Add(FName(TEXT("clavicle_l")));
	ArmRootBones.Add(FName(TEXT("clavicle_r")));

	// Local-space orientation motors only: each chain stays glued to the animated pose and the impulse swings it off and back.
	MotorSpring.bIsLocalSimulation = true;
	MotorSpring.OrientationStrength = 3000.f;
	MotorSpring.AngularVelocityStrength = 140.f;
	MotorSpring.PositionStrength = 0.f;
	MotorSpring.VelocityStrength = 0.f;
	MotorSpring.MaxLinearForce = 0.f;
	MotorSpring.MaxAngularForce = 0.f; // 0 = unlimited
}

void UMAPhysicalHitReactionComponent::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer)
	{
		SetComponentTickEnabled(false); // the flinch is cosmetic: a dedicated server plays none
	}
}

void UMAPhysicalHitReactionComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (!ActiveChains.IsEmpty() && EndPlayReason == EEndPlayReason::Destroyed)
	{
		ActiveChains.Empty(); // the mesh goes with the actor: nothing to hand back
	}
	Super::EndPlay(EndPlayReason);
}

USkeletalMeshComponent* UMAPhysicalHitReactionComponent::GetTargetMesh() const
{
	return TargetMesh ? TargetMesh.Get() : UMARagdollComponent::FindBodyMesh(GetOwner());
}

// ---------------------------------------------------------------------------------------------------------------------
// Server entry

void UMAPhysicalHitReactionComponent::ReactToHit(FName HitBone, FVector ImpulseVector)
{
	AActor* Owner = GetOwner();
	const UWorld* World = GetWorld();
	if (!Owner || !World || !Owner->HasAuthority())
	{
		return;
	}
	if (const UMARagdollComponent* Ragdoll = Owner->FindComponentByClass<UMARagdollComponent>(); Ragdoll && Ragdoll->IsRagdolling())
	{
		return; // dead bodies do not flinch
	}
	const USkeletalMeshComponent* Mesh = GetTargetMesh();
	const FName BodyBone = Mesh ? UMARagdollComponent::ResolveBodyBone(Mesh, HitBone) : HitBone;
	const FName ChainRoot = (Mesh && BodyBone != NAME_None) ? PickRootBone(Mesh, BodyBone) : TorsoRootBone;

	const double Now = World->GetTimeSeconds();
	if (const double* Last = LastChainHitTime.Find(ChainRoot); Last && (Now - *Last) < MinRetriggerSeconds)
	{
		return;
	}
	LastChainHitTime.Add(ChainRoot, Now);

	// Quantize once here; the server's own PlayHit (the multicast runs on it too) and every client use the same numbers.
	Multicast_PlayHit(FMAQuantizedImpulse::Make(HitBone, ImpulseVector));
}

void UMAPhysicalHitReactionComponent::Multicast_PlayHit_Implementation(const FMAQuantizedImpulse& Hit)
{
	PlayHit(Hit);
}

// ---------------------------------------------------------------------------------------------------------------------
// The flinch (every machine that draws)

FName UMAPhysicalHitReactionComponent::PickRootBone(const USkeletalMeshComponent* Mesh, FName BodyBone) const
{
	for (const FName& Arm : ArmRootBones)
	{
		if (Arm != NAME_None && (BodyBone == Arm || Mesh->BoneIsChildOf(BodyBone, Arm)))
		{
			// A shoulder or arm hit: that arm alone. PA_MetaHuman_Human has no clavicle body (the upper arm hangs from spine_04),
			// so the chain starts at the highest bone with a body between the hit and the clavicle; the clavicle itself if it has one.
			FName Top = BodyBone;
			for (FName Bone = BodyBone; Bone != NAME_None && Bone != Arm; Bone = Mesh->GetParentBone(Bone))
			{
				if (Mesh->GetBodyInstance(Bone, /*bGetWelded=*/false))
				{
					Top = Bone;
				}
			}
			return Mesh->GetBodyInstance(Arm, /*bGetWelded=*/false) ? Arm : Top;
		}
	}
	// Torso, head, and the legs and pelvis too (the upper body flinches from a shot in the thigh): everything below the spine.
	return TorsoRootBone;
}

void UMAPhysicalHitReactionComponent::CollectSimulatedBonesBelow(const USkeletalMeshComponent* Mesh, FName Root, TArray<FName>& OutBones) const
{
	OutBones.Reset();
	const UPhysicsAsset* PhysicsAsset = Mesh ? Mesh->GetPhysicsAsset() : nullptr;
	if (!PhysicsAsset)
	{
		return;
	}
	for (const USkeletalBodySetup* Setup : PhysicsAsset->SkeletalBodySetups)
	{
		if (!Setup)
		{
			continue;
		}
		const FName BoneName = Setup->BoneName;
		if (BoneName == Root || Mesh->BoneIsChildOf(BoneName, Root))
		{
			if (Mesh->GetBodyInstance(BoneName, /*bGetWelded=*/false))
			{
				OutBones.Add(BoneName);
			}
		}
	}
}

void UMAPhysicalHitReactionComponent::EnsureControlComponent(USkeletalMeshComponent* Mesh)
{
	AActor* Owner = GetOwner();
	if (!Owner || !Mesh || PhysicsControl)
	{
		return;
	}
	PhysicsControl = NewObject<UPhysicsControlComponent>(Owner, TEXT("MAHitReactionPC"));
	PhysicsControl->RegisterComponent();
	PhysicsControl->SetComponentTickEnabled(true);
}

void UMAPhysicalHitReactionComponent::ActivateChain(USkeletalMeshComponent* Mesh, FName Root)
{
	const bool bWasIdle = ActiveChains.IsEmpty();
	if (bWasIdle)
	{
		bSavedBlendPhysics = Mesh->bBlendPhysics;
		Mesh->SetEnablePhysicsBlending(true);
	}

	EnsureControlComponent(Mesh);

	FActiveChain Chain;
	Chain.RootBone = Root;
	Chain.SetName = ChainSetNameFor(Root);
	Chain.Age = 0.f;
	Chain.Weight = PeakBlendWeight;
	CollectSimulatedBonesBelow(Mesh, Root, Chain.Bones);

	if (PhysicsControl)
	{
		PhysicsControl->SetComponentTickEnabled(true);

		FPhysicsControlData ControlData;
		ControlData.bEnabled = true;
		ControlData.LinearStrength = FMath::Max(0.f, MotorSpring.PositionStrength * 0.01f);
		ControlData.LinearDampingRatio = 1.f;
		ControlData.MaxForce = MotorSpring.MaxLinearForce;
		// Map the legacy OrientationStrength (~3000) into PhysicsControl's angular strength (~10-30 rad/s^2 feel).
		ControlData.AngularStrength = FMath::Clamp(MotorSpring.OrientationStrength * 0.01f, 1.f, 100.f);
		ControlData.AngularDampingRatio = 1.f;
		ControlData.AngularExtraDamping = MotorSpring.AngularVelocityStrength * 0.01f;
		ControlData.MaxTorque = MotorSpring.MaxAngularForce;
		ControlData.bUseSkeletalAnimation = true;
		ControlData.bUseAccelerationDriveMode = true;

		Chain.ControlNames = PhysicsControl->CreateControlsFromSkeletalMeshBelow(
			Mesh, Root, /*bIncludeSelf=*/true, EPhysicsControlType::ParentSpace, ControlData, Chain.SetName);

		FPhysicsControlModifierData ModifierData(
			EPhysicsMovementType::Simulated,
			ECollisionEnabled::QueryAndPhysics,
			/*InGravityMultiplier=*/1.f,
			/*InPhysicsBlendWeight=*/PeakBlendWeight,
			EPhysicsControlKinematicTargetSpace::OffsetInBoneSpace,
			/*InUpdateKinematicFromSimulation=*/true,
			/*InEnableCCD=*/false);

		Chain.ModifierNames = PhysicsControl->CreateBodyModifiersFromSkeletalMeshBelow(
			Mesh, Root, /*bIncludeSelf=*/true, Chain.SetName, ModifierData);

		PhysicsControl->SetBodyModifiersInSetMovementType(Chain.SetName, EPhysicsMovementType::Simulated);
	}
	else
	{
		Mesh->SetAllBodiesBelowSimulatePhysics(Root, true, /*bIncludeSelf=*/true);
	}

	ActiveChains.Add(Root, MoveTemp(Chain));
	bReleasePending = false;
	SetComponentTickEnabled(true);
}

void UMAPhysicalHitReactionComponent::PlayHit(const FMAQuantizedImpulse& Hit)
{
	AActor* Owner = GetOwner();
	USkeletalMeshComponent* Mesh = GetTargetMesh();
	if (!Owner || !Mesh || GetNetMode() == NM_DedicatedServer || !Mesh->GetPhysicsAsset() || !Mesh->IsPhysicsStateCreated())
	{
		return;
	}
	if (const UMARagdollComponent* Ragdoll = Owner->FindComponentByClass<UMARagdollComponent>(); Ragdoll && Ragdoll->IsRagdolling())
	{
		return;
	}

	const FName BodyBone = UMARagdollComponent::ResolveBodyBone(Mesh, Hit.Bone);
	const FName Root = BodyBone == NAME_None ? TorsoRootBone : PickRootBone(Mesh, BodyBone);
	if (!Mesh->GetBodyInstance(Root, /*bGetWelded=*/false))
	{
		UE_LOG(LogMAHitReaction, Verbose, TEXT("%s: no physics body on root bone %s, no flinch."), *GetNameSafe(Owner), *Root.ToString());
		return;
	}

	if (FActiveChain* Existing = ActiveChains.Find(Root))
	{
		// Same chain hit again: restart its blend-out without touching any other active chain.
		Existing->Age = 0.f;
		Existing->Weight = PeakBlendWeight;
		if (PhysicsControl)
		{
			PhysicsControl->SetBodyModifiersInSetPhysicsBlendWeight(Existing->SetName, PeakBlendWeight);
		}
	}
	else
	{
		ActivateChain(Mesh, Root);
	}

	RecomputeBlends(Mesh);

	const FVector Impulse = Hit.GetImpulse() * ImpulseScale;
	if (!Impulse.IsNearlyZero())
	{
		Mesh->AddImpulse(Impulse, BodyBone, /*bVelChange=*/false);
	}
}

void UMAPhysicalHitReactionComponent::RecomputeBlends(USkeletalMeshComponent* Mesh)
{
	if (!Mesh || ActiveChains.IsEmpty())
	{
		return;
	}

	// Overlapping chains (e.g. an arm hit inside the torso subtree) take the maximum active weight per bone so neither snaps.
	TMap<FName, float> BoneWeights;
	for (const TPair<FName, FActiveChain>& Pair : ActiveChains)
	{
		const FActiveChain& Chain = Pair.Value;
		for (const FName& Bone : Chain.Bones)
		{
			float& Best = BoneWeights.FindOrAdd(Bone, 0.f);
			Best = FMath::Max(Best, Chain.Weight);
		}
	}

	for (const TPair<FName, float>& Entry : BoneWeights)
	{
		if (FBodyInstance* Body = Mesh->GetBodyInstance(Entry.Key, /*bGetWelded=*/false))
		{
			Body->PhysicsBlendWeight = Entry.Value;
		}
	}
}

void UMAPhysicalHitReactionComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (ActiveChains.IsEmpty())
	{
		if (bReleasePending)
		{
			bReleasePending = false;
			if (PhysicsControl)
			{
				PhysicsControl->SetComponentTickEnabled(false); // drives released; idle until the next hit
			}
		}
		SetComponentTickEnabled(false);
		return;
	}

	USkeletalMeshComponent* Mesh = GetTargetMesh();
	const float Duration = FMath::Max(BlendOutSeconds, UE_KINDA_SMALL_NUMBER);
	TArray<FName> Finished;

	for (TPair<FName, FActiveChain>& Pair : ActiveChains)
	{
		FActiveChain& Chain = Pair.Value;
		Chain.Age += DeltaTime;
		const float Alpha = Chain.Age / Duration;
		if (Alpha >= 1.f)
		{
			Finished.Add(Pair.Key);
		}
		else
		{
			// Smooth fall from the peak to exactly 0.0 at Alpha 1.
			Chain.Weight = PeakBlendWeight * (1.f - FMath::SmoothStep(0.f, 1.f, FMath::Clamp(Alpha, 0.f, 1.f)));
			if (PhysicsControl)
			{
				PhysicsControl->SetBodyModifiersInSetPhysicsBlendWeight(Chain.SetName, Chain.Weight);
			}
		}
	}

	for (const FName& Root : Finished)
	{
		EndChain(Root);
	}

	if (!ActiveChains.IsEmpty())
	{
		RecomputeBlends(Mesh);
	}
}

void UMAPhysicalHitReactionComponent::EndChain(FName Root)
{
	FActiveChain Removed;
	if (!ActiveChains.RemoveAndCopyValue(Root, Removed))
	{
		return;
	}

	USkeletalMeshComponent* Mesh = GetTargetMesh();

	// Collect bones still owned by any remaining active chain so we don't turn off simulation on them.
	TSet<FName> StillOwned;
	for (const TPair<FName, FActiveChain>& Pair : ActiveChains)
	{
		for (const FName& Bone : Pair.Value.Bones)
		{
			StillOwned.Add(Bone);
		}
	}

	if (PhysicsControl)
	{
		for (const FName& ControlName : Removed.ControlNames)
		{
			PhysicsControl->DestroyControl(ControlName);
		}
		for (const FName& ModifierName : Removed.ModifierNames)
		{
			PhysicsControl->DestroyBodyModifier(ModifierName);
		}
	}

	if (Mesh)
	{
		for (const FName& Bone : Removed.Bones)
		{
			if (StillOwned.Contains(Bone))
			{
				continue;
			}
			if (FBodyInstance* Body = Mesh->GetBodyInstance(Bone, /*bGetWelded=*/false))
			{
				Body->PhysicsBlendWeight = 0.f;
				Body->SetInstanceSimulatePhysics(false);
			}
		}
		if (ActiveChains.IsEmpty())
		{
			Mesh->SetEnablePhysicsBlending(bSavedBlendPhysics);
		}
	}

	if (ActiveChains.IsEmpty())
	{
		bReleasePending = true;
		// Our tick stays on for one more frame so TickComponent switches PhysicsControl off, then itself.
	}
}

void UMAPhysicalHitReactionComponent::CancelReaction()
{
	if (!ActiveChains.IsEmpty())
	{
		EndAllReactions();
	}
}

void UMAPhysicalHitReactionComponent::EndAllReactions()
{
	TArray<FName> Roots;
	ActiveChains.GetKeys(Roots);
	for (const FName& Root : Roots)
	{
		EndChain(Root);
	}
}
