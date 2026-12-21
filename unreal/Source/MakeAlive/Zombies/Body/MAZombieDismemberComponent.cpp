#include "Zombies/Body/MAZombieDismemberComponent.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/BodySetup.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "ReferenceSkeleton.h"
#include "Zombies/Body/MADismemberFxSubsystem.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Physics/MARagdollComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogMADismember, Log, All);

namespace
{
	constexpr int32 KCuts = 5; // indexed by EMAZombieLimb
	const TCHAR* const GoreDir = TEXT("/Game/Authored/Characters/SlowWalker/Gore/");

	FString GoreAsset(const TCHAR* Name)
	{
		return FString::Printf(TEXT("%s%s.%s"), GoreDir, Name, Name);
	}

	FMACutSpec MakeCut(const TCHAR* Cut, const TCHAR* Joint, const TCHAR* End, const TCHAR* Tip, const TCHAR* TipParent, float TipExtra,
		const FVector& Radii, const TCHAR* Name)
	{
		FMACutSpec Spec;
		Spec.CutBone = Cut;
		Spec.JointBone = Joint;
		Spec.EndBone = End ? FName(End) : NAME_None;
		Spec.TipBone = Tip ? FName(Tip) : NAME_None;
		Spec.TipParentBone = TipParent ? FName(TipParent) : NAME_None;
		Spec.TipExtraCm = TipExtra;
		Spec.RadiiCm = Radii;
		Spec.Piece = TSoftObjectPtr<USkeletalMesh>(FSoftObjectPath(GoreAsset(*(FString(TEXT("SK_GorePiece_")) + Name))));
		Spec.Stump = TSoftObjectPtr<USkeletalMesh>(FSoftObjectPath(GoreAsset(*(FString(TEXT("SK_GoreStump_")) + Name))));
		return Spec;
	}

	/** The bone's bind-pose transform in component space. */
	FTransform RefComponentSpace(const FReferenceSkeleton& Ref, int32 Index)
	{
		const TArray<FTransform>& Pose = Ref.GetRefBonePose();
		FTransform T = Pose[Index];
		for (int32 Parent = Ref.GetParentIndex(Index); Parent != INDEX_NONE; Parent = Ref.GetParentIndex(Parent))
		{
			T = T * Pose[Parent];
		}
		return T;
	}

	const FName& CutParam(int32 Cut, int32 Slot)
	{
		static FName Names[KCuts][4];
		static bool bMade = false;
		if (!bMade)
		{
			for (int32 C = 0; C < KCuts; ++C)
			{
				for (int32 S = 0; S < 4; ++S)
				{
					Names[C][S] = FName(*FString::Printf(TEXT("Cut%d%c"), C, TEXT('A') + S));
				}
			}
			bMade = true;
		}
		return Names[Cut][Slot];
	}

	uint8 Bit(int32 Limb)
	{
		return static_cast<uint8>(1u << static_cast<uint32>(Limb));
	}
}

UMAZombieDismemberComponent::UMAZombieDismemberComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetIsReplicatedByDefault(true);

	// Radii: tools/P047_Dismember_WaveTwo/bake_gore.py on SK_SlowWalker (work/gated/dismember/bake/cuts.json, 12-20).
	Cuts.SetNum(KCuts);
	Cuts[static_cast<int32>(EMAZombieLimb::Head)] = MakeCut(TEXT("neck_01"), TEXT("head"), nullptr, nullptr, nullptr, 0.f, FVector(18.0f, 17.6f, 15.7f), TEXT("Neck"));
	Cuts[static_cast<int32>(EMAZombieLimb::LeftArm)] = MakeCut(TEXT("upperarm_l"), TEXT("lowerarm_l"), TEXT("hand_l"), TEXT("middle_03_l"), TEXT("middle_02_l"), 3.f, FVector(8.6f, 6.9f, 12.0f), TEXT("ArmL"));
	Cuts[static_cast<int32>(EMAZombieLimb::RightArm)] = MakeCut(TEXT("upperarm_r"), TEXT("lowerarm_r"), TEXT("hand_r"), TEXT("middle_03_r"), TEXT("middle_02_r"), 3.f, FVector(12.4f, 10.3f, 12.8f), TEXT("ArmR"));
	Cuts[static_cast<int32>(EMAZombieLimb::LeftLeg)] = MakeCut(TEXT("thigh_l"), TEXT("calf_l"), TEXT("foot_l"), TEXT("ball_l"), TEXT("foot_l"), 9.f, FVector(12.0f, 12.2f, 10.7f), TEXT("LegL"));
	Cuts[static_cast<int32>(EMAZombieLimb::RightLeg)] = MakeCut(TEXT("thigh_r"), TEXT("calf_r"), TEXT("foot_r"), TEXT("ball_r"), TEXT("foot_r"), 9.f, FVector(12.4f, 12.2f, 9.7f), TEXT("LegR"));

	const TCHAR* const Walker = TEXT("/Game/Authored/Characters/SlowWalker/");
	FMACutMaterialPair Top;
	Top.Source = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(FString(Walker) + TEXT("M_Walker.M_Walker")));
	Top.Cut = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(GoreAsset(TEXT("M_WalkerCut"))));
	FMACutMaterialPair Pants;
	Pants.Source = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(FString(Walker) + TEXT("M_Boots.M_Boots")));
	Pants.Cut = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(GoreAsset(TEXT("M_BootsCut"))));
	CutMaterials = {Top, Pants};
}

UMAZombieDismemberComponent* UMAZombieDismemberComponent::Get(const AActor* Zombie)
{
	return Zombie ? Zombie->FindComponentByClass<UMAZombieDismemberComponent>() : nullptr;
}

void UMAZombieDismemberComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UMAZombieDismemberComponent, HeadLoss);
}

void UMAZombieDismemberComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	for (USkeletalMeshComponent* Stump : Stumps)
	{
		if (Stump)
		{
			Stump->DestroyComponent();
		}
	}
	Stumps.Reset();
	Super::EndPlay(EndPlayReason);
}

void UMAZombieDismemberComponent::OnRep_HeadLoss()
{
	// Nothing to draw here: the head's look is chosen when the severed mask arrives (ApplySevered). The server sets both in
	// the same frame, so they normally come together.
}

void UMAZombieDismemberComponent::SetHeadLoss(EMAHeadLoss Loss)
{
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		HeadLoss = Loss;
	}
}

AMAZombieCharacter* UMAZombieDismemberComponent::GetZombie() const
{
	return Cast<AMAZombieCharacter>(GetOwner());
}

USkeletalMeshComponent* UMAZombieDismemberComponent::GetBody() const
{
	const AMAZombieCharacter* Zombie = GetZombie();
	return Zombie ? Zombie->GetMesh() : nullptr;
}

// ---------------------------------------------------------------------------------------------------------------------
// The body

bool UMAZombieDismemberComponent::GetChain(const USkeletalMeshComponent* Body, int32 LimbIndex, FVector& A, FVector& B, FVector& C, FVector& D) const
{
	const USkeletalMesh* Asset = Body ? Body->GetSkeletalMeshAsset() : nullptr;
	if (!Asset || !Cuts.IsValidIndex(LimbIndex))
	{
		return false;
	}
	const FMACutSpec& Spec = Cuts[LimbIndex];
	const FReferenceSkeleton& Ref = Asset->GetRefSkeleton();
	const int32 CutIndex = Ref.FindBoneIndex(Spec.CutBone);
	const int32 JointIndex = Ref.FindBoneIndex(Spec.JointBone);
	if (CutIndex == INDEX_NONE || JointIndex == INDEX_NONE)
	{
		return false;
	}
	const FVector Cut = RefComponentSpace(Ref, CutIndex).GetLocation();
	B = RefComponentSpace(Ref, JointIndex).GetLocation();
	A = (Cut + B) * 0.5;
	const FVector Along = (B - Cut).GetSafeNormal();
	const int32 EndIndex = Spec.EndBone.IsNone() ? INDEX_NONE : Ref.FindBoneIndex(Spec.EndBone);
	const int32 TipIndex = Spec.TipBone.IsNone() ? INDEX_NONE : Ref.FindBoneIndex(Spec.TipBone);
	const int32 TipParentIndex = Spec.TipParentBone.IsNone() ? INDEX_NONE : Ref.FindBoneIndex(Spec.TipParentBone);
	if (EndIndex == INDEX_NONE || TipIndex == INDEX_NONE || TipParentIndex == INDEX_NONE)
	{
		// The neck: the head's chain runs on along the neck (bake_gore.py's chain()).
		C = B + Along * 12.f;
		D = B + Along * 26.f;
		return true;
	}
	C = RefComponentSpace(Ref, EndIndex).GetLocation();
	const FVector Tip = RefComponentSpace(Ref, TipIndex).GetLocation();
	D = Tip + (Tip - RefComponentSpace(Ref, TipParentIndex).GetLocation()).GetSafeNormal() * Spec.TipExtraCm;
	return true;
}

bool UMAZombieDismemberComponent::EnsureCutMaterials(USkeletalMeshComponent* Body)
{
	if (bMaterialsSwapped)
	{
		return true;
	}
	const int32 Num = Body->GetNumMaterials();
	if (Num <= 0)
	{
		return false;
	}
	TArray<UMaterialInterface*> CutFor;
	CutFor.SetNumZeroed(Num);
	for (int32 I = 0; I < Num; ++I)
	{
		UMaterialInterface* Current = Body->GetMaterial(I);
		const UMaterialInterface* Base = Current ? Current->GetBaseMaterial() : nullptr;
		for (const FMACutMaterialPair& Pair : CutMaterials)
		{
			const UMaterialInterface* Source = Pair.Source.LoadSynchronous();
			if (Source && (Source == Current || Source == Base))
			{
				CutFor[I] = Pair.Cut.LoadSynchronous();
				break;
			}
		}
		if (!CutFor[I])
		{
			return false; // a mesh this component cannot cut: the character's whole-limb hide draws it
		}
	}
	OriginalMaterials.Reset();
	CutMids.Reset();
	for (int32 I = 0; I < Num; ++I)
	{
		OriginalMaterials.Add(Body->OverrideMaterials.IsValidIndex(I) ? Body->OverrideMaterials[I].Get() : nullptr);
		UMaterialInterface* Current = Body->GetMaterial(I);
		UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(CutFor[I], this);
		if (UMaterialInstance* Instance = Cast<UMaterialInstance>(Current))
		{
			Mid->CopyParameterOverrides(Instance); // tints and wound spheres stay
		}
		Body->SetMaterial(I, Mid);
		CutMids.Add(Mid);
	}
	bMaterialsSwapped = true;
	return true;
}

void UMAZombieDismemberComponent::RestoreMaterials(USkeletalMeshComponent* Body)
{
	if (!bMaterialsSwapped)
	{
		return;
	}
	for (int32 I = 0; I < OriginalMaterials.Num(); ++I)
	{
		if (I < Body->GetNumMaterials())
		{
			Body->SetMaterial(I, OriginalMaterials[I]);
		}
	}
	OriginalMaterials.Reset();
	CutMids.Reset();
	bMaterialsSwapped = false;
}

void UMAZombieDismemberComponent::UpdateCutParameters(USkeletalMeshComponent* Body, uint8 Mask)
{
	for (int32 I = 0; I < KCuts; ++I)
	{
		FVector A, B, C, D;
		const bool bChain = GetChain(Body, I, A, B, C, D);
		const bool bOn = bChain && (Mask & Bit(I)) != 0;
		const FVector R = Cuts[I].RadiiCm;
		for (UMaterialInstanceDynamic* Mid : CutMids)
		{
			if (!Mid)
			{
				continue;
			}
			Mid->SetVectorParameterValue(CutParam(I, 0), FLinearColor(A.X, A.Y, A.Z, R.X));
			Mid->SetVectorParameterValue(CutParam(I, 1), FLinearColor(B.X, B.Y, B.Z, R.Y));
			Mid->SetVectorParameterValue(CutParam(I, 2), FLinearColor(C.X, C.Y, C.Z, R.Z));
			Mid->SetVectorParameterValue(CutParam(I, 3), FLinearColor(D.X, D.Y, D.Z, bOn ? 1.f : 0.f));
		}
	}
	static const FName Jag(TEXT("CutJag"));
	for (UMaterialInstanceDynamic* Mid : CutMids)
	{
		if (Mid)
		{
			Mid->SetScalarParameterValue(Jag, CutJaggednessCm);
		}
	}
}

void UMAZombieDismemberComponent::SetChildHidden(USkeletalMeshComponent* Body, int32 LimbIndex, bool bHidden)
{
	const FName Joint = Cuts[LimbIndex].JointBone;
	if (Body->GetBoneIndex(Joint) == INDEX_NONE)
	{
		return;
	}
	// The part below the cut: drawn by nothing (its vertices collapse; the cut material removes the rest of the limb).
	const bool bIsHidden = Body->IsBoneHiddenByName(Joint);
	if (bHidden && !bIsHidden)
	{
		Body->HideBoneByName(Joint, PBO_None);
	}
	else if (!bHidden && bIsHidden)
	{
		Body->UnHideBoneByName(Joint);
	}

}

void UMAZombieDismemberComponent::DimBodies(USkeletalMeshComponent* Body, uint8 Mask)
{
	// The hidden parts' bodies stay (the ragdoll and the hit reaction's controls keep their chain) but take no shots and touch
	// nothing (every channel ignored) and weigh 2 %. Not SetCollisionEnabled: a body that loses its physics collision
	// recreates the whole mesh's physics state (UPrimitiveComponent::RecreateInstanceBody). A ragdoll's profile change
	// resets the responses: HandleRagdollChange puts them back.
	if ((Mask | DimmedMask) == 0)
	{
		return;
	}
	const USkeletalMesh* Asset = Body->GetSkeletalMeshAsset();
	if (!Asset)
	{
		return;
	}
	const FReferenceSkeleton& Ref = Asset->GetRefSkeleton();
	int32 Joints[KCuts];
	for (int32 I = 0; I < KCuts; ++I)
	{
		Joints[I] = Ref.FindBoneIndex(Cuts[I].JointBone);
	}
	for (FBodyInstance* Instance : Body->Bodies)
	{
		if (!Instance || !Instance->IsValidBodyInstance() || !Instance->BodySetup.IsValid())
		{
			continue;
		}
		int32 Limb = INDEX_NONE;
		for (int32 Index = Ref.FindBoneIndex(Instance->BodySetup->BoneName); Index != INDEX_NONE && Limb == INDEX_NONE; Index = Ref.GetParentIndex(Index))
		{
			for (int32 I = 0; I < KCuts; ++I)
			{
				if (Joints[I] == Index)
				{
					Limb = I;
					break;
				}
			}
		}
		if (Limb == INDEX_NONE)
		{
			continue;
		}
		if ((Mask & Bit(Limb)) != 0)
		{
			Instance->SetResponseToAllChannels(ECR_Ignore);
			Instance->SetMassScale(0.02f);
		}
		else if ((DimmedMask & Bit(Limb)) != 0)
		{
			Instance->SetResponseToChannels(Body->BodyInstance.GetResponseToChannels());
			Instance->SetMassScale(1.f);
		}
	}
	DimmedMask = Mask;
}

void UMAZombieDismemberComponent::BeginPlay()
{
	Super::BeginPlay();
	if (AMAZombieCharacter* Zombie = GetZombie())
	{
		Zombie->OnDied.AddUniqueDynamic(this, &UMAZombieDismemberComponent::HandleZombieDied);
		if (UMARagdollComponent* Ragdoll = Zombie->FindComponentByClass<UMARagdollComponent>())
		{
			Ragdoll->OnFrozen.AddUniqueDynamic(this, &UMAZombieDismemberComponent::HandleRagdollFrozen);
		}
	}
}

void UMAZombieDismemberComponent::HandleZombieDied(AMAZombieCharacter* Zombie)
{
	HandleRagdollChange();
}

void UMAZombieDismemberComponent::HandleRagdollFrozen(UMARagdollComponent* Ragdoll)
{
	HandleRagdollChange();
}

void UMAZombieDismemberComponent::HandleRagdollChange()
{
	if (USkeletalMeshComponent* Body = GetBody(); Body && DrawnMask != 0)
	{
		DimmedMask = DrawnMask; // the profile change reset them all: apply again
		DimBodies(Body, DrawnMask);
	}
}

void UMAZombieDismemberComponent::SetStump(USkeletalMeshComponent* Body, int32 LimbIndex, bool bOn)
{
	if (Stumps.Num() < KCuts)
	{
		Stumps.SetNum(KCuts);
	}
	USkeletalMeshComponent* Stump = Stumps[LimbIndex];
	if (!bOn)
	{
		if (Stump)
		{
			Stump->SetHiddenInGame(true);
		}
		return;
	}
	if (!Stump)
	{
		USkeletalMesh* Mesh = Cuts[LimbIndex].Stump.LoadSynchronous();
		if (!Mesh)
		{
			UE_LOG(LogMADismember, Warning, TEXT("stump mesh missing: %s"), *Cuts[LimbIndex].Stump.ToString());
			return;
		}
		Stump = NewObject<USkeletalMeshComponent>(GetOwner(), MakeUniqueObjectName(GetOwner(), USkeletalMeshComponent::StaticClass(), TEXT("GoreStump")));
		Stump->SetSkeletalMesh(Mesh);
		Stump->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Stump->SetGenerateOverlapEvents(false);
		Stump->SetCanEverAffectNavigation(false);
		Stump->bUseBoundsFromLeaderPoseComponent = true;
		Stump->SetupAttachment(Body);
		Stump->RegisterComponent();
		Stump->SetLeaderPoseComponent(Body); // follows the walk, the crawl and the ragdoll for free
		Stumps[LimbIndex] = Stump;
	}
	if (Stump->GetAttachParent() != Body)
	{
		Stump->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		Stump->SetLeaderPoseComponent(Body);
	}
	Stump->SetHiddenInGame(false);
}

void UMAZombieDismemberComponent::ResetAll(USkeletalMeshComponent* Body)
{
	for (int32 I = 0; I < KCuts; ++I)
	{
		SetChildHidden(Body, I, false);
		SetStump(Body, I, false);
	}
	DimBodies(Body, 0);
	RestoreMaterials(Body);
	DrawnMask = 0;
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		HeadLoss = EMAHeadLoss::None;
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// What flies

void UMAZombieDismemberComponent::ThrowPiece(USkeletalMeshComponent* Body, int32 LimbIndex, const FVector& Impulse)
{
	UMADismemberFxSubsystem* Fx = UMADismemberFxSubsystem::Get(this);
	USkeletalMesh* Mesh = Cuts[LimbIndex].Piece.LoadSynchronous();
	if (!Fx || !Mesh)
	{
		UE_LOG(LogMADismember, Warning, TEXT("no piece for cut %d (%s)"), LimbIndex, *Cuts[LimbIndex].Piece.ToString());
		return;
	}
	const AActor* Owner = GetOwner();
	const FVector Cut = Body->GetBoneLocation(Cuts[LimbIndex].CutBone, EBoneSpaces::WorldSpace);
	FVector Dir = Impulse.GetSafeNormal();
	if (Dir.IsNearlyZero())
	{
		const FVector Away = Cut - Owner->GetActorLocation();
		Dir = FVector(Away.X, Away.Y, 0.f).GetSafeNormal();
	}
	const float Speed = FMath::Clamp(static_cast<float>(Impulse.Size()) / 6.f, 180.f, 700.f);
	const FVector Velocity = Owner->GetVelocity() + Dir * Speed + FVector(0.f, 0.f, LimbIndex == static_cast<int32>(EMAZombieLimb::Head) ? 220.f : 120.f);
	const FVector Spin = FMath::VRand() * FMath::FRandRange(3.f, 9.f);
	Fx->ThrowPiece(Body, Mesh, Cuts[LimbIndex].CutBone, Velocity, Spin);
}

void UMAZombieDismemberComponent::SprayCut(USkeletalMeshComponent* Body, int32 LimbIndex, const FVector& Impulse)
{
	UMADismemberFxSubsystem* Fx = UMADismemberFxSubsystem::Get(this);
	if (!Fx)
	{
		return;
	}
	const FVector Top = Body->GetBoneLocation(Cuts[LimbIndex].CutBone, EBoneSpaces::WorldSpace);
	const FVector Joint = Body->GetBoneLocation(Cuts[LimbIndex].JointBone, EBoneSpaces::WorldSpace);
	const FVector Cut = (Top + Joint) * 0.5;
	const FVector Out = (Joint - Top).GetSafeNormal();
	Fx->SprayBlood(Cut, Out, SeverDroplets, 260.f, 32.f);                                       // out of the stump
	Fx->SprayBlood(Cut, (Impulse.GetSafeNormal() + Out).GetSafeNormal(), SeverDroplets / 2, 200.f, 55.f); // after the piece
}

void UMAZombieDismemberComponent::BurstHead(USkeletalMeshComponent* Body, const FVector& Impulse)
{
	UMADismemberFxSubsystem* Fx = UMADismemberFxSubsystem::Get(this);
	if (!Fx)
	{
		return;
	}
	const FMACutSpec& Neck = Cuts[static_cast<int32>(EMAZombieLimb::Head)];
	const FVector NeckBase = Body->GetBoneLocation(Neck.CutBone, EBoneSpaces::WorldSpace);
	const FVector HeadBase = Body->GetBoneLocation(Neck.JointBone, EBoneSpaces::WorldSpace);
	const FVector Up = (HeadBase - NeckBase).GetSafeNormal();
	const FVector Centre = HeadBase + Up * 10.f;
	const FVector Dir = Impulse.IsNearlyZero() ? Up : Impulse.GetSafeNormal();
	Fx->BurstChunks(Centre, Dir, HeadPopChunks, 430.f);
	Fx->SprayBlood(Centre, (Dir + Up * 0.5f).GetSafeNormal(), HeadPopDroplets, 380.f, 80.f);
	Fx->SprayBlood((NeckBase + HeadBase) * 0.5, Up, SeverDroplets, 300.f, 18.f); // the neck's spurt
}

// ---------------------------------------------------------------------------------------------------------------------
// The entry point (AMAZombieCharacter::ApplySeveredLimbs)

bool UMAZombieDismemberComponent::ApplySevered(uint8 Mask, uint8 Added, bool bQuiet, const FVector& Impulse)
{
	USkeletalMeshComponent* Body = GetBody();
	USkeletalMesh* Asset = Body ? Body->GetSkeletalMeshAsset() : nullptr;
	if (!bEnabled || !Asset)
	{
		return false;
	}
	if (DrawnOnMesh.Get() != Asset)
	{
		// Another mesh: its materials are its own again (SetSkeletalMesh keeps the overrides; drop the cut copies first).
		if (bMaterialsSwapped)
		{
			RestoreMaterials(Body);
		}
		DrawnOnMesh = Asset;
		DrawnMask = 0;
	}
	if (Mask == 0)
	{
		ResetAll(Body);
		return false; // a clean body: the character's own path (whole mesh, no hidden bone) agrees
	}
	const bool bVisual = GetNetMode() != NM_DedicatedServer;
	if (bVisual && !EnsureCutMaterials(Body))
	{
		return false;
	}

	for (int32 I = 0; I < KCuts; ++I)
	{
		const bool bCut = (Mask & Bit(I)) != 0;
		SetChildHidden(Body, I, bCut);
		if (bVisual)
		{
			SetStump(Body, I, bCut);
		}
	}
	DimBodies(Body, Mask);
	if (bVisual)
	{
		UpdateCutParameters(Body, Mask);
	}
	DrawnMask = Mask;

	if (bQuiet)
	{
		return true;
	}
	for (int32 I = 0; I < KCuts; ++I)
	{
		if ((Added & Bit(I)) == 0)
		{
			continue;
		}
		const EMAZombieLimb Limb = static_cast<EMAZombieLimb>(I);
		if (Limb == EMAZombieLimb::Head && HeadLoss == EMAHeadLoss::Exploded)
		{
			if (bVisual)
			{
				BurstHead(Body, Impulse);
			}
			OnHeadDestroyed.Broadcast(Impulse);
			continue;
		}
		if (bVisual)
		{
			ThrowPiece(Body, I, Impulse);
			SprayCut(Body, I, Impulse);
		}
		OnLimbSevered.Broadcast(Limb, Cuts[I].CutBone, Impulse);
	}
	return true;
}
