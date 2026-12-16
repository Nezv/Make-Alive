#include "Physics/MAPhysicalHitReactionComponent.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Physics/MARagdollComponent.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAHitReaction, Log, All);

UMAPhysicalHitReactionComponent::UMAPhysicalHitReactionComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false; // only for the 0.28 s of a flinch
	SetIsReplicatedByDefault(true);

	TorsoRootBone = FName(TEXT("spine_02"));
	ArmRootBones.Add(FName(TEXT("clavicle_l")));
	ArmRootBones.Add(FName(TEXT("clavicle_r")));

	// Local-space orientation motors only: the chain stays glued to the animated pose and the impulse swings it off and back.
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
	if (bReacting && EndPlayReason == EEndPlayReason::Destroyed)
	{
		bReacting = false; // the mesh goes with the actor: nothing to hand back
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
	const double Now = World->GetTimeSeconds();
	if (Now - LastHitTime < MinRetriggerSeconds)
	{
		return;
	}
	LastHitTime = Now;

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
	FName Root = BodyBone == NAME_None ? TorsoRootBone : PickRootBone(Mesh, BodyBone);
	if (!Mesh->GetBodyInstance(Root, /*bGetWelded=*/false))
	{
		UE_LOG(LogMAHitReaction, Verbose, TEXT("%s: no physics body on root bone %s, no flinch."), *GetNameSafe(Owner), *Root.ToString());
		return;
	}

	if (bReacting && Root != ActiveRoot)
	{
		EndReaction(); // the other limb takes over: hand the old one back first
	}
	if (!bReacting)
	{
		if (!PhysicalAnimation)
		{
			PhysicalAnimation = NewObject<UPhysicalAnimationComponent>(Owner, TEXT("MAHitReactionPA"));
			PhysicalAnimation->RegisterComponent();
		}
		PhysicalAnimation->SetSkeletalMeshComponent(Mesh);
		PhysicalAnimation->SetComponentTickEnabled(true); // it applies the motors on its next tick
		PhysicalAnimation->ApplyPhysicalAnimationSettingsBelow(Root, MotorSpring, /*bIncludeSelf=*/true);

		bSavedBlendPhysics = Mesh->bBlendPhysics;
		Mesh->SetEnablePhysicsBlending(true);
		Mesh->SetAllBodiesBelowSimulatePhysics(Root, true, /*bIncludeSelf=*/true);
		ActiveRoot = Root;
		bReacting = true;
		SetComponentTickEnabled(true);
	}
	ReactionAge = 0.f; // a second hit during a flinch restarts the 0.28 s
	ApplyBlend(0.f);

	const FVector Impulse = Hit.GetImpulse() * ImpulseScale;
	if (!Impulse.IsNearlyZero())
	{
		Mesh->AddImpulse(Impulse, BodyBone, /*bVelChange=*/false);
	}
}

void UMAPhysicalHitReactionComponent::ApplyBlend(float Alpha) const
{
	USkeletalMeshComponent* Mesh = GetTargetMesh();
	if (!Mesh || ActiveRoot == NAME_None)
	{
		return;
	}
	// Smooth fall from the peak to exactly 0.0 at Alpha 1.
	const float Weight = PeakBlendWeight * (1.f - FMath::SmoothStep(0.f, 1.f, FMath::Clamp(Alpha, 0.f, 1.f)));
	Mesh->SetAllBodiesBelowPhysicsBlendWeight(ActiveRoot, Weight, /*bSkipCustomPhysicsType=*/false, /*bIncludeSelf=*/true);
}

void UMAPhysicalHitReactionComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!bReacting)
	{
		if (bReleasePending)
		{
			bReleasePending = false;
			if (PhysicalAnimation)
			{
				PhysicalAnimation->SetComponentTickEnabled(false); // drives released; idle until the next hit
			}
		}
		SetComponentTickEnabled(false);
		return;
	}
	ReactionAge += DeltaTime;
	const float Alpha = ReactionAge / FMath::Max(BlendOutSeconds, UE_KINDA_SMALL_NUMBER);
	if (Alpha >= 1.f)
	{
		EndReaction();
		return;
	}
	ApplyBlend(Alpha);
}

void UMAPhysicalHitReactionComponent::CancelReaction()
{
	if (bReacting)
	{
		EndReaction();
	}
}

void UMAPhysicalHitReactionComponent::EndReaction()
{
	USkeletalMeshComponent* Mesh = GetTargetMesh();
	if (Mesh && ActiveRoot != NAME_None)
	{
		Mesh->SetAllBodiesBelowPhysicsBlendWeight(ActiveRoot, 0.f, /*bSkipCustomPhysicsType=*/false, /*bIncludeSelf=*/true);
		Mesh->SetAllBodiesBelowSimulatePhysics(ActiveRoot, false, /*bIncludeSelf=*/true);
		Mesh->SetEnablePhysicsBlending(bSavedBlendPhysics);
		if (PhysicalAnimation)
		{
			// Zero strengths: the motors are off until the next hit (the bodies are kinematic again anyway).
			PhysicalAnimation->ApplyPhysicalAnimationSettingsBelow(ActiveRoot, FPhysicalAnimationData(), /*bIncludeSelf=*/true);
		}
	}
	bReacting = false;
	bReleasePending = true;
	ActiveRoot = NAME_None;
	ReactionAge = 0.f;
	// Our tick stays on for one more frame (TickComponent switches the motor component off, then itself).
}
