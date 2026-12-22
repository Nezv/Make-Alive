#include "Zombies/Body/MADismemberFxSubsystem.h"

#include "Audio/MASoundSettings.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/BodySetup.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "ReferenceSkeleton.h"

DEFINE_LOG_CATEGORY_STATIC(LogMADismemberFx, Log, All);

namespace
{
	const TCHAR* const DropPath = TEXT("/Game/Authored/Characters/SlowWalker/Gore/SM_GoreDrop.SM_GoreDrop");
	const TCHAR* const ChunkPaths[3] = {
		TEXT("/Game/Authored/Characters/SlowWalker/Gore/SM_GoreChunk_0.SM_GoreChunk_0"),
		TEXT("/Game/Authored/Characters/SlowWalker/Gore/SM_GoreChunk_1.SM_GoreChunk_1"),
		TEXT("/Game/Authored/Characters/SlowWalker/Gore/SM_GoreChunk_2.SM_GoreChunk_2"),
	};
	constexpr float Gravity = 980.f;

	UInstancedStaticMeshComponent* MakeInstances(AActor* Host, const TCHAR* Path, FName Name)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Path);
		if (!Mesh)
		{
			UE_LOG(LogMADismemberFx, Warning, TEXT("gore mesh missing: %s (run tools/P047_Dismember_WaveTwo/gore_ue.py)"), Path);
			return nullptr;
		}
		UInstancedStaticMeshComponent* Instances = NewObject<UInstancedStaticMeshComponent>(Host, Name);
		Instances->SetStaticMesh(Mesh);
		Instances->SetMobility(EComponentMobility::Movable);
		Instances->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Instances->SetGenerateOverlapEvents(false);
		Instances->SetCastShadow(false);
		Instances->SetCanEverAffectNavigation(false);
		Instances->bAffectDistanceFieldLighting = false;
		Instances->SetCullDistances(0, 4000);
		Instances->SetupAttachment(Host->GetRootComponent());
		Instances->RegisterComponent();
		Host->AddInstanceComponent(Instances);
		return Instances;
	}

	/** The bone and every bone under it. */
	void CollectSubtree(const FReferenceSkeleton& Ref, int32 Root, TSet<FName>& Out)
	{
		Out.Add(Ref.GetBoneName(Root));
		for (int32 I = Root + 1; I < Ref.GetNum(); ++I)
		{
			const int32 Parent = Ref.GetParentIndex(I);
			if (Parent != INDEX_NONE && Out.Contains(Ref.GetBoneName(Parent)))
			{
				Out.Add(Ref.GetBoneName(I));
			}
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The piece actor

AMADismemberPieceActor::AMADismemberPieceActor()
{
	PrimaryActorTick.bCanEverTick = false;
	SetReplicates(false);
	Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
	RootComponent = Mesh;
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCollisionObjectType(ECC_PhysicsBody);
	Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	Mesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	Mesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	Mesh->SetGenerateOverlapEvents(false);
	Mesh->SetCanEverAffectNavigation(false);
	Mesh->bBlendPhysics = true;
	Mesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
	Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Mesh->SetHiddenInGame(true);
}

// ---------------------------------------------------------------------------------------------------------------------
// Subsystem

UMADismemberFxSubsystem* UMADismemberFxSubsystem::Get(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	return World ? World->GetSubsystem<UMADismemberFxSubsystem>() : nullptr;
}

bool UMADismemberFxSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && World->GetNetMode() != NM_DedicatedServer;
}

void UMADismemberFxSubsystem::Deinitialize()
{
	Drops.Reset();
	Chunks.Reset();
	Pieces.Reset();
	Host = nullptr;
	Super::Deinitialize();
}

TStatId UMADismemberFxSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMADismemberFxSubsystem, STATGROUP_Tickables);
}

bool UMADismemberFxSubsystem::EnsureHost()
{
	if (Host)
	{
		return true;
	}
	if (bHostTried)
	{
		return false;
	}
	bHostTried = true;
	UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	Host = World->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Params);
	if (!Host)
	{
		return false;
	}
	USceneComponent* Root = NewObject<USceneComponent>(Host, TEXT("Root"));
	Root->SetMobility(EComponentMobility::Movable);
	Host->SetRootComponent(Root);
	Root->RegisterComponent();
	DropInstances = MakeInstances(Host, DropPath, TEXT("GoreDrops"));
	for (int32 I = 0; I < 3; ++I)
	{
		ChunkInstances.Add(MakeInstances(Host, ChunkPaths[I], FName(*FString::Printf(TEXT("GoreChunks%d"), I))));
	}
	return true;
}

float UMADismemberFxSubsystem::GroundUnder(const FVector& Origin) const
{
	const UWorld* World = GetWorld();
	if (!World)
	{
		return Origin.Z - 200.f;
	}
	FHitResult Hit;
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MADismemberGround), false);
	if (World->LineTraceSingleByObjectType(Hit, Origin + FVector(0.f, 0.f, 20.f), Origin - FVector(0.f, 0.f, 600.f), Objects, Query))
	{
		return Hit.ImpactPoint.Z;
	}
	return Origin.Z - 600.f;
}

void UMADismemberFxSubsystem::SprayBlood(const FVector& Origin, const FVector& Direction, int32 Count, float Speed, float ConeDegrees)
{
	if (Count <= 0 || !EnsureHost() || !DropInstances)
	{
		return;
	}
	const float GroundZ = GroundUnder(Origin);
	const FVector Axis = Direction.IsNearlyZero() ? FVector::UpVector : Direction.GetSafeNormal();
	const float Cone = FMath::DegreesToRadians(ConeDegrees);
	for (int32 I = 0; I < Count; ++I)
	{
		if (Drops.Num() >= MaxDrops)
		{
			Drops.RemoveAt(0, 1, EAllowShrinking::No); // the oldest goes
		}
		FParticle& D = Drops.AddDefaulted_GetRef();
		D.P = Origin + Random.VRand() * 1.5f;
		D.V = Random.VRandCone(Axis, Cone) * Speed * Random.FRandRange(0.45f, 1.15f);
		const float Size = Random.FRandRange(0.45f, 1.25f);
		D.Scale = FVector(Size, Size, Size * Random.FRandRange(1.f, 1.8f));
		D.Life = Random.FRandRange(0.8f, 1.6f);
		D.GroundZ = GroundZ;
	}
	bInstancesDirty = true;
}

void UMADismemberFxSubsystem::BurstChunks(const FVector& Origin, const FVector& Direction, int32 Count, float Speed)
{
	if (Count <= 0)
	{
		return;
	}
	MASound::Play(this, TEXT("ZombieHeadPop"), Origin); // chunks are a popped head's
	if (!EnsureHost() || ChunkInstances.IsEmpty())
	{
		return;
	}
	const float GroundZ = GroundUnder(Origin);
	const FVector Axis = (Direction.GetSafeNormal() + FVector(0.f, 0.f, 0.6f)).GetSafeNormal();
	for (int32 I = 0; I < Count; ++I)
	{
		if (Chunks.Num() >= MaxChunks)
		{
			Chunks.RemoveAt(0, 1, EAllowShrinking::No);
		}
		FParticle& C = Chunks.AddDefaulted_GetRef();
		C.P = Origin + Random.VRand() * 4.f;
		C.V = Random.VRandCone(Axis, FMath::DegreesToRadians(70.f)) * Speed * Random.FRandRange(0.35f, 1.1f);
		C.R = FQuat(Random.VRand(), Random.FRandRange(0.f, UE_TWO_PI));
		C.Spin = Random.VRand() * Random.FRandRange(4.f, 14.f);
		const float Size = Random.FRandRange(0.6f, 1.35f);
		C.Scale = FVector(Size);
		C.Life = Random.FRandRange(7.f, 10.f);
		C.GroundZ = GroundZ;
		C.Variant = static_cast<uint8>(Random.RandRange(0, 2));
	}
	bInstancesDirty = true;
}

void UMADismemberFxSubsystem::StepParticles(TArray<FParticle>& Particles, float DeltaTime, bool bChunks)
{
	for (int32 I = Particles.Num() - 1; I >= 0; --I)
	{
		FParticle& Q = Particles[I];
		Q.Age += DeltaTime;
		if (Q.Age >= Q.Life)
		{
			Particles.RemoveAtSwap(I, 1, EAllowShrinking::No);
			continue;
		}
		if (Q.bResting)
		{
			continue;
		}
		Q.V.Z -= Gravity * DeltaTime;
		Q.V *= 1.f - FMath::Min(0.9f, 0.35f * DeltaTime); // a little air drag
		Q.P += Q.V * DeltaTime;
		const float Floor = Q.GroundZ + (bChunks ? 1.5f * Q.Scale.Z : 0.3f);
		if (Q.P.Z <= Floor)
		{
			Q.P.Z = Floor;
			if (!bChunks)
			{
				// A droplet that lands is a dot on the ground for a moment, then gone.
				Q.bResting = true;
				Q.Scale = FVector(Q.Scale.X * 1.8f, Q.Scale.Y * 1.8f, 0.15f);
				Q.R = FQuat::Identity;
				Q.Life = FMath::Min(Q.Life, Q.Age + 0.6f);
				continue;
			}
			Q.V.Z = -Q.V.Z * 0.22f;
			Q.V.X *= 0.55f;
			Q.V.Y *= 0.55f;
			Q.Spin *= 0.5f;
			if (Q.V.SizeSquared() < 40.f * 40.f)
			{
				Q.bResting = true;
			}
		}
		if (bChunks)
		{
			const float Angle = Q.Spin.Size() * DeltaTime;
			if (Angle > KINDA_SMALL_NUMBER)
			{
				Q.R = FQuat(Q.Spin.GetSafeNormal(), Angle) * Q.R;
			}
		}
		else
		{
			Q.R = FRotationMatrix::MakeFromZ(Q.V.GetSafeNormal()).ToQuat(); // stretched along its flight
		}
	}
}

void UMADismemberFxSubsystem::PushInstances()
{
	auto Push = [](UInstancedStaticMeshComponent* Instances, const TArray<FTransform>& Transforms, int32& Pushed)
	{
		if (!Instances)
		{
			return;
		}
		if (Transforms.Num() != Pushed)
		{
			Instances->ClearInstances();
			if (!Transforms.IsEmpty())
			{
				Instances->AddInstances(Transforms, /*bShouldReturnIndices=*/false, /*bWorldSpace=*/true, /*bUpdateNavigation=*/false);
			}
			Pushed = Transforms.Num();
		}
		else if (!Transforms.IsEmpty())
		{
			Instances->BatchUpdateInstancesTransforms(0, Transforms, /*bWorldSpace=*/true, /*bMarkRenderStateDirty=*/true, /*bTeleport=*/true);
		}
	};
	auto Fade = [](const FParticle& Q, float Tail)
	{
		const float Left = Q.Life - Q.Age;
		return Left < Tail ? FMath::Max(0.05f, Left / Tail) : 1.f;
	};

	TArray<FTransform> Transforms;
	Transforms.Reserve(Drops.Num());
	for (const FParticle& Q : Drops)
	{
		Transforms.Emplace(Q.R, Q.P, Q.Scale * Fade(Q, 0.3f));
	}
	Push(DropInstances, Transforms, PushedDrops);

	for (int32 V = 0; V < ChunkInstances.Num(); ++V)
	{
		Transforms.Reset();
		for (const FParticle& Q : Chunks)
		{
			if (Q.Variant == V)
			{
				Transforms.Emplace(Q.R, Q.P, Q.Scale * Fade(Q, 0.6f));
			}
		}
		Push(ChunkInstances[V], Transforms, PushedChunks[V]);
	}
}

void UMADismemberFxSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const float Dt = FMath::Min(DeltaTime, 1.f / 20.f);
	if (!Drops.IsEmpty() || !Chunks.IsEmpty() || bInstancesDirty)
	{
		StepParticles(Drops, Dt, false);
		StepParticles(Chunks, Dt, true);
		PushInstances();
		bInstancesDirty = false;
	}

	const UWorld* World = GetWorld();
	const double Now = World ? World->GetTimeSeconds() : 0.0;
	for (AMADismemberPieceActor* Piece : Pieces)
	{
		if (!Piece || !Piece->bActive)
		{
			continue;
		}
		const double Age = Now - Piece->SpawnTime;
		if (Age > PieceLifeSeconds)
		{
			ParkPiece(Piece);
		}
		else if (!Piece->bSlept && Age > PieceSleepSeconds)
		{
			Piece->Mesh->PutAllRigidBodiesToSleep(); // lying still costs nothing
			Piece->bSlept = true;
		}
	}
}

int32 UMADismemberFxSubsystem::GetActivePieceCount() const
{
	int32 Count = 0;
	for (const AMADismemberPieceActor* Piece : Pieces)
	{
		Count += (Piece && Piece->bActive) ? 1 : 0;
	}
	return Count;
}

void UMADismemberFxSubsystem::ParkPiece(AMADismemberPieceActor* Piece)
{
	if (!Piece)
	{
		return;
	}
	USkeletalMeshComponent* Mesh = Piece->Mesh;
	Mesh->SetAllBodiesSimulatePhysics(false);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision); // terms the bodies: the next throw starts from fresh ones
	Mesh->SetHiddenInGame(true);
	Piece->bActive = false;
}

AMADismemberPieceActor* UMADismemberFxSubsystem::ThrowPiece(USkeletalMeshComponent* Body, USkeletalMesh* PieceMesh, FName CutBone, const FVector& Velocity, const FVector& Spin)
{
	UWorld* World = GetWorld();
	UPhysicsAsset* Physics = Body ? Body->GetPhysicsAsset() : nullptr;
	if (!World || !Body || !PieceMesh || !Physics)
	{
		return nullptr;
	}
	const FReferenceSkeleton& Ref = PieceMesh->GetRefSkeleton();
	const int32 CutIndex = Ref.FindBoneIndex(CutBone);
	if (CutIndex == INDEX_NONE)
	{
		return nullptr;
	}

	// A free piece, else a new one up to the cap, else the oldest.
	AMADismemberPieceActor* Piece = nullptr;
	for (AMADismemberPieceActor* Candidate : Pieces)
	{
		if (Candidate && !Candidate->bActive)
		{
			Piece = Candidate;
			break;
		}
	}
	if (!Piece && Pieces.Num() < MaxPieces)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Params.ObjectFlags |= RF_Transient;
		Piece = World->SpawnActor<AMADismemberPieceActor>(AMADismemberPieceActor::StaticClass(), Body->GetComponentTransform(), Params);
		if (Piece)
		{
			Pieces.Add(Piece);
		}
	}
	if (!Piece)
	{
		double Oldest = TNumericLimits<double>::Max();
		for (AMADismemberPieceActor* Candidate : Pieces)
		{
			if (Candidate && Candidate->SpawnTime < Oldest)
			{
				Oldest = Candidate->SpawnTime;
				Piece = Candidate;
			}
		}
		ParkPiece(Piece);
	}
	if (!Piece)
	{
		return nullptr;
	}

	USkeletalMeshComponent* Mesh = Piece->Mesh;
	Piece->SetActorTransform(Body->GetComponentTransform(), false, nullptr, ETeleportType::TeleportPhysics);
	if (Mesh->GetSkeletalMeshAsset() != PieceMesh)
	{
		Mesh->SetSkeletalMesh(PieceMesh, /*bReinitPose=*/true);
	}
	Mesh->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly); // the world stops it; shots and pawns go through
	Mesh->SetPhysicsAsset(Physics, /*bForceReInit=*/true);       // fresh bodies and joints, kinematic, in the bind pose

	TSet<FName> Chain;
	CollectSubtree(Ref, CutIndex, Chain);

	// The body's pose of the moment: the chain's bodies go where the body's bones are. The rest has no vertices: no collision.
	for (FBodyInstance* Instance : Mesh->Bodies)
	{
		if (!Instance || !Instance->IsValidBodyInstance() || !Instance->BodySetup.IsValid())
		{
			continue;
		}
		const FName Bone = Instance->BodySetup->BoneName;
		if (!Chain.Contains(Bone))
		{
			// Not SetCollisionEnabled: a body that loses its physics collision recreates the whole mesh's physics state
			// (UPrimitiveComponent::RecreateInstanceBody), under this loop.
			Instance->SetResponseToAllChannels(ECR_Ignore);
			continue;
		}
		const int32 BodyBone = Body->GetBoneIndex(Bone);
		if (BodyBone != INDEX_NONE)
		{
			Instance->SetBodyTransform(Body->GetBoneTransform(BodyBone), ETeleportType::TeleportPhysics);
		}
	}

	// Off at the cut: the cut bone's joint goes, and everything below it simulates.
	const FVector CutLocation = Body->GetBoneLocation(CutBone, EBoneSpaces::WorldSpace);
	Mesh->BreakConstraint(FVector::ZeroVector, CutLocation, CutBone);
	Mesh->SetAllBodiesBelowSimulatePhysics(CutBone, true, /*bIncludeSelf=*/true);
	for (FBodyInstance* Instance : Mesh->Bodies)
	{
		if (Instance && Instance->IsValidBodyInstance() && Instance->BodySetup.IsValid() && Chain.Contains(Instance->BodySetup->BoneName))
		{
			Instance->SetLinearVelocity(Velocity, false);
			Instance->SetAngularVelocityInRadians(Spin, false);
		}
	}
	Mesh->SetHiddenInGame(false);
	MASound::Play(this, TEXT("ZombieSever"), CutLocation);
	Piece->SpawnTime = World->GetTimeSeconds();
	Piece->bActive = true;
	Piece->bSlept = false;
	return Piece;
}
