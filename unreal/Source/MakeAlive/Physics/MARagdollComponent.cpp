#include "Physics/MARagdollComponent.h"

#include "Animation/AnimInstance.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "NavigationSystem.h"
#include "Physics/MAPhysicalHitReactionComponent.h"
#include "Physics/MAPhysicsTypes.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"

DEFINE_LOG_CATEGORY_STATIC(LogMARagdoll, Log, All);

static TAutoConsoleVariable<int32> CVarMaxSimulatingRagdolls(
	TEXT("MA.Ragdoll.MaxSimulating"),
	8,
	TEXT("Hard cap on simultaneous live Chaos ragdolls. When full, the farthest (or oldest) corpse is frozen immediately."),
	ECVF_Default);

int32 UMARagdollComponent::NumSimulating = 0;
TArray<TWeakObjectPtr<UMARagdollComponent>> UMARagdollComponent::ActiveSimulating;

int32 UMARagdollComponent::GetMaxSimulatingRagdolls()
{
	return FMath::Max(1, CVarMaxSimulatingRagdolls.GetValueOnGameThread());
}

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
	UnregisterSimulating();
	Super::EndPlay(EndPlayReason);
}

void UMARagdollComponent::RegisterSimulating()
{
	if (!bSimulatedHere)
	{
		bSimulatedHere = true;
		++NumSimulating;
		ActiveSimulating.AddUnique(this);
	}
}

void UMARagdollComponent::UnregisterSimulating()
{
	ActiveSimulating.RemoveAll([this](const TWeakObjectPtr<UMARagdollComponent>& Entry)
	{
		return !Entry.IsValid() || Entry.Get() == this;
	});
	if (bSimulatedHere)
	{
		bSimulatedHere = false;
		NumSimulating = FMath::Max(0, NumSimulating - 1);
	}
}

void UMARagdollComponent::EnforceSimulatingCap(const UWorld* World)
{
	ActiveSimulating.RemoveAll([](const TWeakObjectPtr<UMARagdollComponent>& Entry)
	{
		return !Entry.IsValid() || !Entry->bSimulatedHere || Entry->bFrozen;
	});

	const int32 Cap = GetMaxSimulatingRagdolls();
	if (ActiveSimulating.Num() < Cap)
	{
		return;
	}

	bool bHasViewer = false;
	FVector ViewLoc = FVector::ZeroVector;
	if (World)
	{
		if (const APlayerController* PC = World->GetFirstPlayerController())
		{
			FRotator ViewRot;
			PC->GetPlayerViewPoint(ViewLoc, ViewRot);
			bHasViewer = true;
		}
	}

	while (ActiveSimulating.Num() >= Cap)
	{
		int32 VictimIdx = 0;
		if (bHasViewer)
		{
			float FarthestDistSq = -1.f;
			for (int32 i = 0; i < ActiveSimulating.Num(); ++i)
			{
				if (const UMARagdollComponent* R = ActiveSimulating[i].Get())
				{
					const float DistSq = FVector::DistSquared(R->GetPelvisLocation(), ViewLoc);
					if (DistSq > FarthestDistSq)
					{
						FarthestDistSq = DistSq;
						VictimIdx = i;
					}
				}
			}
		}

		UMARagdollComponent* Victim = ActiveSimulating[VictimIdx].Get();
		ActiveSimulating.RemoveAt(VictimIdx);
		if (Victim && !Victim->bFrozen)
		{
			UE_LOG(LogMARagdoll, Verbose, TEXT("Ragdoll cap (%d) reached: freezing %s early."), Cap, *GetNameSafe(Victim->GetOwner()));
			Victim->FreezeNow();
		}
	}
}

void UMARagdollComponent::SetBodiesCCD(bool bEnable) const
{
	if (USkeletalMeshComponent* Mesh = GetTargetMesh())
	{
		for (FBodyInstance* Body : Mesh->Bodies)
		{
			if (Body && Body->IsValidBodyInstance())
			{
				Body->SetUseCCD(bEnable);
			}
		}
	}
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
	Owner->SetNetDormancy(DORM_Awake);
	Owner->FlushNetDormancy();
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

	EnforceSimulatingCap(GetWorld());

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
	// P321 HR (Zombie.md, "Hit Reactions & Crawler"): a mesh whose bones were skipped this frame (an off-screen or crowd-tier
	// animation tick) would hand the simulation a stale or reference pose: the bodies snap to a T-pose and jitter apart.
	// Evaluate the pose now and put every body on it before the simulation starts.
	if (!Mesh->bPauseAnims)
	{
		Mesh->RefreshBoneTransforms(nullptr);
	}
	if (Mesh->IsPhysicsStateCreated() && Mesh->GetComponentSpaceTransforms().Num() > 0)
	{
		Mesh->UpdateKinematicBonesToAnim(Mesh->GetComponentSpaceTransforms(), ETeleportType::TeleportPhysics, /*bNeedsSkinning=*/false);
	}
	Mesh->SetEnablePhysicsBlending(true);
	Mesh->SetSimulatePhysics(true);
	Mesh->SetAllBodiesSimulatePhysics(true);
	Mesh->SetAllBodiesPhysicsBlendWeight(1.f);
	Mesh->SetAllPhysicsLinearVelocity(InheritedVelocity, /*bAddToCurrent=*/false);

	FVector Impulse = Hit.GetImpulse() * ImpulseScale;
	if (MaxImpulseMagnitude > 0.f)
	{
		Impulse = Impulse.GetClampedToMaxSize(MaxImpulseMagnitude);
	}
	const float ImpulseSize = Impulse.Size();
	if (CCDImpulseThreshold > 0.f && ImpulseSize >= CCDImpulseThreshold)
	{
		SetBodiesCCD(true);
		bCCDActive = true;
	}
	if (!Impulse.IsNearlyZero())
	{
		const FName Body = ResolveBodyBone(Mesh, Hit.Bone);
		Mesh->AddImpulse(Impulse, Body, /*bVelChange=*/false);
	}
	Mesh->WakeAllRigidBodies();

	RegisterSimulating();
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
	UnregisterSimulating();
	if (bCCDActive)
	{
		SetBodiesCCD(false);
		bCCDActive = false;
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
	UnregisterSimulating();
	if (bCCDActive)
	{
		SetBodiesCCD(false);
		bCCDActive = false;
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
		if (Owner->HasAuthority())
		{
			Owner->FlushNetDormancy();
			Owner->SetNetDormancy(DORM_DormantAll);
		}
	}

	UE_LOG(LogMARagdoll, Verbose, TEXT("%s frozen after %.1f s (%d still simulating)."), *GetNameSafe(Owner), SimSeconds, NumSimulating);
	OnFrozen.Broadcast(this);
}

// ---------------------------------------------------------------------------------------------------------------------
// Knockdown recovery

FVector UMARagdollComponent::GetPelvisLocation() const
{
	if (const USkeletalMeshComponent* Mesh = GetTargetMesh())
	{
		if (Mesh->GetBoneIndex(PelvisBoneName) != INDEX_NONE)
		{
			return Mesh->GetBoneLocation(PelvisBoneName);
		}
		return Mesh->GetComponentLocation();
	}
	const AActor* Owner = GetOwner();
	return Owner ? Owner->GetActorLocation() : FVector::ZeroVector;
}

bool UMARagdollComponent::IsFacingUp() const
{
	const USkeletalMeshComponent* Mesh = GetTargetMesh();
	if (!Mesh || Mesh->GetBoneIndex(PelvisBoneName) == INDEX_NONE)
	{
		return true;
	}
	// On MetaHuman / UE Mannequin skeletons, pelvis local +X or -Z aligns with the front/back depending on rig;
	// forward vector of the bone transform points outward along local X, right vector along local Y.
	// Checking the bone's forward (X) vs world up determines supine vs prone on the ground.
	const FTransform PelvisTM = Mesh->GetBoneTransform(PelvisBoneName);
	return FVector::DotProduct(PelvisTM.GetUnitAxis(EAxis::Y), FVector::UpVector) >= 0.f;
}

bool UMARagdollComponent::PrepareKnockdownRecovery(FName SnapshotName, bool& bOutFaceUp, FVector& OutCapsuleLocation)
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority() || !bRagdolling)
	{
		return false;
	}

	bOutFaceUp = IsFacingUp();
	FVector PelvisLoc = GetPelvisLocation();

	if (USkeletalMeshComponent* Mesh = GetTargetMesh())
	{
		if (UAnimInstance* Anim = Mesh->GetAnimInstance(); Anim && SnapshotName != NAME_None)
		{
			Anim->SavePoseSnapshot(SnapshotName);
		}
	}

	FVector TargetGround = PelvisLoc;
	if (UWorld* World = GetWorld())
	{
		if (UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
		{
			FNavLocation Projected;
			if (NavSys->ProjectPointToNavigation(PelvisLoc, Projected, FVector(120.f, 120.f, 200.f)))
			{
				TargetGround = Projected.Location;
			}
		}
	}

	float CapsuleHalfHeight = 0.f;
	if (const ACharacter* Character = Cast<ACharacter>(Owner))
	{
		if (const UCapsuleComponent* Capsule = Character->GetCapsuleComponent())
		{
			CapsuleHalfHeight = Capsule->GetScaledCapsuleHalfHeight();
		}
	}

	OutCapsuleLocation = TargetGround + FVector(0.f, 0.f, CapsuleHalfHeight);
	Owner->SetActorLocation(OutCapsuleLocation, /*bSweep=*/false, nullptr, ETeleportType::TeleportPhysics);

	ResetRagdoll();
	return true;
}
