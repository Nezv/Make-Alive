#include "Physics/MARagdollComponent.h"

#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Physics/MAPhysicalHitReactionComponent.h"
#include "Physics/MAPhysicsTypes.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"

DEFINE_LOG_CATEGORY_STATIC(LogMARagdoll, Log, All);

int32 UMARagdollComponent::NumSimulating = 0;

// ---------------------------------------------------------------------------------------------------------------------
// FMAQuantizedImpulse

FMAQuantizedImpulse FMAQuantizedImpulse::Make(FName InBone, const FVector& Impulse)
{
	FMAQuantizedImpulse Q;
	Q.Bone = InBone;
	const float Size = Impulse.Size();
	if (!FMath::IsFinite(Size) || Size < Step * 0.5f)
	{
		return Q; // below half a step: no push
	}
	Q.Direction = FVector_NetQuantizeNormal(Impulse / Size);
	Q.MagnitudeQ = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Size / Step), 1, 255));
	return Q;
}

// ---------------------------------------------------------------------------------------------------------------------

UMARagdollComponent::UMARagdollComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false; // only while a ragdoll is settling
	// After the animation and the physics have written the bones this frame: the freeze keeps exactly this pose.
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
	SetIsReplicatedByDefault(true);
}

void UMARagdollComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UMARagdollComponent, NetState);
}

void UMARagdollComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (bSimulatedHere)
	{
		bSimulatedHere = false;
		NumSimulating = FMath::Max(0, NumSimulating - 1);
	}
	Super::EndPlay(EndPlayReason);
}

USkeletalMeshComponent* UMARagdollComponent::FindBodyMesh(const AActor* Owner)
{
	if (!Owner)
	{
		return nullptr;
	}
	if (const ACharacter* Character = Cast<const ACharacter>(Owner))
	{
		if (USkeletalMeshComponent* Mesh = Character->GetMesh())
		{
			return Mesh;
		}
	}
	return Owner->FindComponentByClass<USkeletalMeshComponent>();
}

USkeletalMeshComponent* UMARagdollComponent::GetTargetMesh() const
{
	return TargetMesh ? TargetMesh.Get() : FindBodyMesh(GetOwner());
}

FName UMARagdollComponent::ResolveBodyBone(const USkeletalMeshComponent* Mesh, FName Bone)
{
	if (!Mesh || !Mesh->GetPhysicsAsset())
	{
		return NAME_None;
	}
	// A hit can land on a bone without a body (a twist or corrective joint, a face bone): climb to one that has it.
	for (int32 Guard = 0; Guard < 64 && Bone != NAME_None; ++Guard)
	{
		if (Mesh->GetBodyInstance(Bone, /*bGetWelded=*/false))
		{
			return Bone;
		}
		const FName Parent = Mesh->GetParentBone(Bone);
		if (Parent == Bone)
		{
			break;
		}
		Bone = Parent;
	}
	return NAME_None;
}

// ---------------------------------------------------------------------------------------------------------------------
// Gameplay API (server)

void UMARagdollComponent::StartRagdoll(FName HitBone, FVector ImpulseVector)
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority() || NetState.bActive)
	{
		return;
	}
	NetState.bActive = true;
	NetState.Impulse = FMAQuantizedImpulse::Make(HitBone, ImpulseVector);
	Owner->ForceNetUpdate();
	// The server applies the dequantized numbers the clients will receive, so everybody pushes the same way.
	BeginRagdollLocal(NetState.Impulse);
}

void UMARagdollComponent::ResetRagdoll()
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority())
	{
		return;
	}
	NetState = FMARagdollNetState();
	Owner->ForceNetUpdate();
	EndRagdollLocal();
}

void UMARagdollComponent::OnRep_NetState()
{
	if (NetState.bActive)
	{
		BeginRagdollLocal(NetState.Impulse);
	}
	else
	{
		EndRagdollLocal();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The death, on every machine

void UMARagdollComponent::BeginRagdollLocal(const FMAQuantizedImpulse& Hit)
{
	AActor* Owner = GetOwner();
	if (bRagdolling || !Owner)
	{
		return;
	}
	bRagdolling = true;
	bFrozen = false;
	SimSeconds = SettledSeconds = SinceCheck = 0.f;

	// A flinch in progress would fight the ragdoll for the same bodies.
	if (UMAPhysicalHitReactionComponent* Reaction = Owner->FindComponentByClass<UMAPhysicalHitReactionComponent>())
	{
		Reaction->CancelReaction();
	}

	// Read before the movement is cut: the corpse carries the character's momentum.
	const FVector InheritedVelocity = Owner->GetVelocity() * InheritVelocityScale;

	// The capsule stops being an obstacle and the movement component stops driving the actor (every machine, dedicated server too).
	if (ACharacter* Character = Cast<ACharacter>(Owner))
	{
		if (UCapsuleComponent* Capsule = Character->GetCapsuleComponent())
		{
			SavedCapsuleProfile = Capsule->GetCollisionProfileName();
			Capsule->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		if (UCharacterMovementComponent* Move = Character->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			Move->DisableMovement();
		}
	}

	USkeletalMeshComponent* Mesh = GetTargetMesh();
	if (GetNetMode() == NM_DedicatedServer)
	{
		return; // the simulation is cosmetic: the server only needs the capsule gone
	}
	if (!Mesh || !Mesh->GetPhysicsAsset())
	{
		UE_LOG(LogMARagdoll, Warning, TEXT("%s: no skeletal mesh or physics asset to ragdoll (PA_MetaHuman_Human missing?)."), *GetNameSafe(Owner));
		return;
	}

	SavedMeshProfile = Mesh->GetCollisionProfileName();
	SavedMeshRelative = Mesh->GetRelativeTransform();
	SavedParent = Mesh->GetAttachParent();
	SavedSocket = Mesh->GetAttachSocketName();
	bSavedBlendPhysics = Mesh->bBlendPhysics;
	bSavedMeshTick = Mesh->IsComponentTickEnabled();
	bSavedPauseAnims = Mesh->bPauseAnims;

	// The mesh leaves the capsule where it stands, then becomes the hitbox profile and a full simulation.
	Mesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	Mesh->SetCollisionProfileName(MAPhysics::Profile::HitboxMesh);
	if (!Mesh->IsPhysicsStateCreated())
	{
		Mesh->RecreatePhysicsState();
	}
	Mesh->SetEnablePhysicsBlending(true);
	Mesh->SetSimulatePhysics(true);
	Mesh->SetAllBodiesSimulatePhysics(true);
	Mesh->SetAllBodiesPhysicsBlendWeight(1.f);
	Mesh->SetAllPhysicsLinearVelocity(InheritedVelocity, /*bAddToCurrent=*/false);

	const FVector Impulse = Hit.GetImpulse() * ImpulseScale;
	if (!Impulse.IsNearlyZero())
	{
		const FName Body = ResolveBodyBone(Mesh, Hit.Bone);
		Mesh->AddImpulse(Impulse, Body, /*bVelChange=*/false);
	}
	Mesh->WakeAllRigidBodies();

	bSimulatedHere = true;
	++NumSimulating;
	SetComponentTickEnabled(true);
}

void UMARagdollComponent::EndRagdollLocal()
{
	if (!bRagdolling)
	{
		return;
	}
	AActor* Owner = GetOwner();
	SetComponentTickEnabled(false);
	if (bSimulatedHere)
	{
		bSimulatedHere = false;
		NumSimulating = FMath::Max(0, NumSimulating - 1);
	}

	if (USkeletalMeshComponent* Mesh = GetTargetMesh(); Mesh && GetNetMode() != NM_DedicatedServer && Mesh->GetPhysicsAsset())
	{
		Mesh->SetSimulatePhysics(false);
		Mesh->SetAllBodiesSimulatePhysics(false);
		Mesh->SetAllBodiesPhysicsBlendWeight(0.f);
		Mesh->SetEnablePhysicsBlending(bSavedBlendPhysics);
		Mesh->bPauseAnims = bSavedPauseAnims;
		if (USceneComponent* Parent = SavedParent.Get())
		{
			Mesh->AttachToComponent(Parent, FAttachmentTransformRules::KeepRelativeTransform, SavedSocket);
			Mesh->SetRelativeTransform(SavedMeshRelative);
		}
		if (SavedMeshProfile != NAME_None)
		{
			Mesh->SetCollisionProfileName(SavedMeshProfile); // also makes the physics state again if the freeze took it
		}
		Mesh->SetComponentTickEnabled(bSavedMeshTick);
	}

	if (ACharacter* Character = Cast<ACharacter>(Owner))
	{
		if (UCapsuleComponent* Capsule = Character->GetCapsuleComponent(); Capsule && SavedCapsuleProfile != NAME_None)
		{
			Capsule->SetCollisionProfileName(SavedCapsuleProfile);
		}
		if (UCharacterMovementComponent* Move = Character->GetCharacterMovement())
		{
			Move->SetComponentTickEnabled(true);
			Move->SetMovementMode(MOVE_Walking);
		}
		Character->SetActorTickEnabled(true);
	}

	bRagdolling = false;
	bFrozen = false;
	SimSeconds = SettledSeconds = SinceCheck = 0.f;
}

// ---------------------------------------------------------------------------------------------------------------------
// Settling and the freeze

bool UMARagdollComponent::AreBodiesSettled() const
{
	const USkeletalMeshComponent* Mesh = GetTargetMesh();
	if (!Mesh)
	{
		return true;
	}
	const float LinearSq = FMath::Square(SettleLinearSpeed);
	const float AngularSq = FMath::Square(FMath::DegreesToRadians(SettleAngularSpeedDeg));
	for (const FBodyInstance* Body : Mesh->Bodies)
	{
		if (!Body || !Body->IsValidBodyInstance() || !Body->IsInstanceSimulatingPhysics() || !Body->IsInstanceAwake())
		{
			continue; // asleep is as settled as it gets
		}
		if (Body->GetUnrealWorldVelocity().SizeSquared() > LinearSq
			|| Body->GetUnrealWorldAngularVelocityInRadians().SizeSquared() > AngularSq)
		{
			return false;
		}
	}
	return true;
}

void UMARagdollComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!bRagdolling || bFrozen)
	{
		return;
	}
	SimSeconds += DeltaTime;
	SinceCheck += DeltaTime;
	if (SinceCheck < CheckIntervalSeconds)
	{
		return;
	}
	const float Step = SinceCheck;
	SinceCheck = 0.f;

	if (SimSeconds >= MaxSimulationSeconds)
	{
		FreezeNow();
		return;
	}
	if (SimSeconds < MinSimulationSeconds)
	{
		return;
	}
	SettledSeconds = AreBodiesSettled() ? SettledSeconds + Step : 0.f;
	if (SettledSeconds >= FreezeAfterSettledSeconds)
	{
		FreezeNow();
	}
}

void UMARagdollComponent::FreezeNow()
{
	if (!bRagdolling || bFrozen)
	{
		return;
	}
	bFrozen = true;
	SetComponentTickEnabled(false);
	if (bSimulatedHere)
	{
		bSimulatedHere = false;
		NumSimulating = FMath::Max(0, NumSimulating - 1);
	}

	AActor* Owner = GetOwner();
	if (USkeletalMeshComponent* Mesh = GetTargetMesh(); Mesh && GetNetMode() != NM_DedicatedServer)
	{
		// Bones keep the pose Chaos left them in: no physics state means nothing moves them, no tick means nothing re-poses them
		// (the clothes and hair follow this mesh's last pose). NoCollision first so no later change can build the bodies again.
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		if (Mesh->IsPhysicsStateCreated())
		{
			Mesh->DestroyPhysicsState();
		}
		Mesh->bPauseAnims = true;
		Mesh->SetComponentTickEnabled(false);
	}

	if (bStopOwnerTickOnFreeze && Owner)
	{
		if (const ACharacter* Character = Cast<ACharacter>(Owner))
		{
			if (UCharacterMovementComponent* Move = Character->GetCharacterMovement())
			{
				Move->SetComponentTickEnabled(false);
			}
		}
		Owner->SetActorTickEnabled(false);
	}

	UE_LOG(LogMARagdoll, Verbose, TEXT("%s frozen after %.1f s (%d still simulating)."), *GetNameSafe(Owner), SimSeconds, NumSimulating);
	OnFrozen.Broadcast(this);
}
