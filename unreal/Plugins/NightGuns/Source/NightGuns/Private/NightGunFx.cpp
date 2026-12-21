#include "NightGunFx.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/DecalComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "NightGunsEvents.h"

namespace
{
	template <typename T> T* Asset(const TCHAR* Path)
	{
		T* Found = LoadObject<T>(nullptr, Path);
		if (!Found)
		{
			UE_LOG(LogNightGuns, Warning, TEXT("missing %s (build it: tools/P253_Weapons_WaveTwo/S095/build_content.py)"), Path);
		}
		return Found;
	}

	const TCHAR* CasingNames[4] = { TEXT("pistol"), TEXT("rifle"), TEXT("shell"), TEXT("sniper") };
}

ANightGunFx::ANightGunFx()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork; // after the camera, so smoke faces it this frame
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
}

void ANightGunFx::BeginPlay()
{
	Super::BeginPlay();
	Plane = Asset<UStaticMesh>(TEXT("/Engine/BasicShapes/Plane.Plane"));
	Cube = Asset<UStaticMesh>(TEXT("/Engine/BasicShapes/Cube.Cube"));
	Cylinder = Asset<UStaticMesh>(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	SoftMaterial = Asset<UMaterialInterface>(TEXT("/NightGuns/Materials/M_NG_Soft.M_NG_Soft"));
	GlowMaterial = Asset<UMaterialInterface>(TEXT("/NightGuns/Materials/M_NG_Glow.M_NG_Glow"));
	HoleMaterial = Asset<UMaterialInterface>(TEXT("/NightGuns/Materials/M_NG_Hole.M_NG_Hole"));
	Brass = Asset<UMaterialInterface>(TEXT("/NightGuns/Materials/MI_Brass.MI_Brass"));
	RedShell = Asset<UMaterialInterface>(TEXT("/NightGuns/Materials/MI_Shell.MI_Shell"));
	for (int32 i = 0; i < 160; ++i)
	{
		SoftParts.Add(NewPart(Plane, SoftMaterial));
		FreeSoft.Add(i);
	}
	for (int32 i = 0; i < 160; ++i)
	{
		GlowParts.Add(NewPart(Cube, GlowMaterial));
		FreeGlow.Add(i);
	}
}

UStaticMeshComponent* ANightGunFx::NewPart(UStaticMesh* Mesh, UMaterialInterface* Material)
{
	UStaticMeshComponent* Made = NewObject<UStaticMeshComponent>(this);
	Made->SetStaticMesh(Mesh);
	Made->SetMaterial(0, Material);
	Made->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Made->SetCastShadow(false);
	Made->bReceivesDecals = false;
	Made->SetVisibility(false);
	Made->SetupAttachment(GetRootComponent());
	Made->SetUsingAbsoluteLocation(true);
	Made->SetUsingAbsoluteRotation(true);
	Made->SetUsingAbsoluteScale(true);
	Made->RegisterComponent();
	return Made;
}

void ANightGunFx::Add(const FParticle& Particle)
{
	TArray<int32>& Free = Particle.bSpark ? FreeGlow : FreeSoft;
	if (Free.IsEmpty())
	{
		return;
	}
	FParticle& Made = Particles.Add_GetRef(Particle);
	Made.Slot = Free.Pop(EAllowShrinking::No);
}

void ANightGunFx::Tracer(const FVector& From, const FVector& To)
{
	const FVector Way = To - From;
	const float Far = Way.Size();
	if (Far < 300.f)
	{
		return;
	}
	FParticle P;
	P.bSpark = true;
	P.Velocity = Way / Far * 40000.f; // 400 m/s
	P.At = From + Way / Far * 150.f;
	P.Life = FMath::Max(0.02f, (Far - 150.f) / 40000.f);
	P.Size0 = P.Size1 = 1.2f;
	P.Colour = FLinearColor(9.f, 5.f, 2.f);
	Add(P);
}

void ANightGunFx::Impact(const FHitResult& Hit, const FVector& Direction, float Push)
{
	++ImpactsMade;
	const FVector At = Hit.ImpactPoint, Normal = Hit.ImpactNormal;
	if (HoleMaterial)
	{
		// A decal projects along its X: into the surface. Each one turned a different way.
		FRotator Facing = (-Normal).Rotation();
		Facing.Roll = FMath::FRandRange(0.f, 360.f);
		const float Size = FMath::FRandRange(3.2f, 4.4f);
		UDecalComponent* Hole = UGameplayStatics::SpawnDecalAtLocation(this, HoleMaterial, FVector(8.f, Size, Size), At, Facing);
		if (Hole)
		{
			Hole->SetFadeScreenSize(0.0008f);
			Holes.Add(Hole);
			if (Holes.Num() > MaxHoles)
			{
				if (Holes[0]) { Holes[0]->DestroyComponent(); }
				Holes.RemoveAt(0);
			}
		}
	}
	for (int32 i = 0; i < 6; ++i) // sparks and chips off the surface
	{
		FParticle P;
		P.bSpark = true;
		P.At = At + Normal * 2.f;
		P.Velocity = (Normal * 1.2f + FMath::VRand()).GetSafeNormal() * FMath::FRandRange(150.f, 520.f);
		P.Life = FMath::FRandRange(0.08f, 0.28f);
		P.Size0 = 0.5f;
		P.Size1 = 0.15f;
		P.Gravity = 980.f;
		P.Colour = FLinearColor(7.f, 3.4f, 0.9f);
		Add(P);
	}
	for (int32 i = 0; i < 4; ++i) // dust
	{
		FParticle P;
		P.At = At + Normal * 3.f;
		P.Velocity = Normal * FMath::FRandRange(30.f, 110.f) + FMath::VRand() * 25.f;
		P.Life = FMath::FRandRange(0.5f, 1.1f);
		P.Size0 = 6.f;
		P.Size1 = FMath::FRandRange(22.f, 40.f);
		P.Drag = 3.f;
		P.Gravity = 25.f;
		P.Opacity = 0.45f;
		P.Colour = FLinearColor(0.32f, 0.3f, 0.27f);
		Add(P);
	}
	if (UPrimitiveComponent* Other = Hit.GetComponent())
	{
		if (Other->IsSimulatingPhysics())
		{
			Other->AddImpulseAtLocation(Direction * Push * 100.f * 2.f, At);
		}
	}
}

void ANightGunFx::Smoke(const FVector& At, const FVector& Drift, int32 Puffs, float Size)
{
	for (int32 i = 0; i < Puffs; ++i)
	{
		FParticle P;
		P.At = At + FMath::VRand() * 1.5f;
		P.Velocity = Drift * FMath::FRandRange(0.4f, 1.f) + FMath::VRand() * 8.f + FVector(0, 0, 14.f);
		P.Life = FMath::FRandRange(0.5f, 0.9f);
		P.Size0 = Size;
		P.Size1 = Size * 4.f;
		P.Drag = 2.5f;
		P.Gravity = -12.f;
		P.Opacity = 0.16f;
		P.Colour = FLinearColor(0.45f, 0.45f, 0.46f);
		Add(P);
	}
}

void ANightGunFx::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	FVector Eye = FVector::ZeroVector;
	if (const UWorld* World = GetWorld())
	{
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (const APlayerController* Player = It->Get(); Player && Player->IsLocalController() && Player->PlayerCameraManager)
			{
				Eye = Player->PlayerCameraManager->GetCameraLocation();
				break;
			}
		}
	}
	for (int32 i = Particles.Num() - 1; i >= 0; --i)
	{
		FParticle& P = Particles[i];
		UStaticMeshComponent* Mesh = P.bSpark ? GlowParts[P.Slot] : SoftParts[P.Slot];
		if (P.Age >= P.Life)
		{
			Mesh->SetVisibility(false);
			(P.bSpark ? FreeGlow : FreeSoft).Add(P.Slot);
			Particles.RemoveAtSwap(i);
			continue;
		}
		const float T = P.Age / P.Life;
		const float Size = FMath::Lerp(P.Size0, P.Size1, FMath::Sqrt(T));
		if (P.bSpark)
		{
			// A streak along where it flies. The cube is 100 cm a side.
			const float Length = FMath::Clamp<float>(P.Velocity.Size() * 0.012f, 1.f, 220.f);
			Mesh->SetWorldTransform(FTransform(P.Velocity.Rotation(), P.At, FVector(Length, Size * 0.6f, Size * 0.6f) / 100.f));
		}
		else
		{
			const FRotator Facing = FRotationMatrix::MakeFromZ(Eye - P.At).Rotator();
			Mesh->SetWorldTransform(FTransform(Facing, P.At, FVector(Size / 100.f)));
		}
		const float Fade = P.bSpark ? 1.f : FMath::Min(1.f, T * 8.f) * (1.f - T);
		Mesh->SetCustomPrimitiveDataVector4(0, FVector4(P.Colour.R, P.Colour.G, P.Colour.B, P.Opacity * Fade));
		Mesh->SetVisibility(true);
		P.Age += DeltaSeconds;
		P.Velocity *= FMath::Exp(-P.Drag * DeltaSeconds);
		P.Velocity.Z -= P.Gravity * DeltaSeconds;
		P.At += P.Velocity * DeltaSeconds;
	}
}

/** A small rigid body: a box that Unreal's physics moves, with the picture hung on it. */
AActor* ANightGunFx::NewBody(const FTransform& At, const FVector& Extent, float MassKg, const FName& Tag)
{
	AActor* Made = GetWorld()->SpawnActor<AActor>();
	UBoxComponent* Box = NewObject<UBoxComponent>(Made, TEXT("Body"));
	Box->SetBoxExtent(Extent);
	Box->SetCollisionObjectType(ECC_PhysicsBody);
	Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Box->SetCollisionResponseToAllChannels(ECR_Block);
	Box->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore); // never trips the player
	Box->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	Box->SetCollisionResponseToChannel(NightGuns::BulletChannel, ECR_Ignore);
	Box->SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Ignore);
	Made->SetRootComponent(Box);
	Box->SetWorldTransform(At);
	Box->RegisterComponent();
	Box->BodyInstance.bUseCCD = true;
	Box->SetSimulatePhysics(true);
	Box->SetMassOverrideInKg(NAME_None, MassKg);
	Box->SetLinearDamping(0.1f);
	Box->SetAngularDamping(0.8f);
	Box->SetNotifyRigidBodyCollision(true);
	Box->OnComponentHit.AddDynamic(this, &ANightGunFx::BodyHit);
	Made->Tags.Add(Tag);
	return Made;
}

void ANightGunFx::Casing(const FName& GunId, int32 Kind, const FTransform& At, const FVector& Velocity, FRandomStream& Random)
{
	static const FVector2D Sizes[4] = { { 1.0, 1.9 }, { 1.15, 4.2 }, { 2.2, 6.8 }, { 1.5, 7.0 } }; // across, long (cm)
	const FVector2D S = Sizes[FMath::Clamp(Kind, 0, 3)];
	++CasingsThrown;
	// The box lies along X; the cylinder's own axis is Z, so it is tipped over.
	AActor* Case = NewBody(At, FVector(S.Y / 2, S.X / 2, S.X / 2), Kind == 2 ? 0.01f : 0.006f, FName(CasingNames[Kind]));
	Case->Tags.Add(GunId);
	Case->Tags.Add(TEXT("casing"));
	auto Hang = [this, Case](UMaterialInterface* Material, float Across, float Long, float Along)
	{
		UStaticMeshComponent* Mesh = NewObject<UStaticMeshComponent>(Case);
		Mesh->SetStaticMesh(Cylinder);
		Mesh->SetMaterial(0, Material);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->bReceivesDecals = false;
		Mesh->SetupAttachment(Case->GetRootComponent());
		Mesh->SetRelativeTransform(FTransform(FRotator(90.f, 0.f, 0.f), FVector(Along, 0, 0), FVector(Across, Across, Long) / 100.f));
		Mesh->RegisterComponent();
	};
	if (Kind == 2) // a shotgun shell: red hull on a brass head
	{
		Hang(RedShell, S.X, S.Y * 0.72f, S.Y * 0.14f);
		Hang(Brass, S.X * 1.06f, S.Y * 0.28f, -S.Y * 0.36f);
	}
	else
	{
		Hang(Brass, S.X, S.Y, 0.f);
	}
	UBoxComponent* Box = CastChecked<UBoxComponent>(Case->GetRootComponent());
	Box->SetPhysicsLinearVelocity(Velocity);
	Box->SetPhysicsAngularVelocityInDegrees(FVector(Random.FRandRange(-900, 900), Random.FRandRange(-900, 900), Random.FRandRange(-900, 900)));
	Case->SetLifeSpan(25.f);
	Casings.Add(Case);
	if (Casings.Num() > MaxCasings)
	{
		if (IsValid(Casings[0])) { Casings[0]->Destroy(); }
		Casings.RemoveAt(0);
	}
}

void ANightGunFx::DropMagazine(const FName& GunId, UStaticMesh* Mesh, const FTransform& At, const FVector& Velocity)
{
	if (!Mesh)
	{
		return;
	}
	++MagsDropped;
	const FBoxSphereBounds Bounds = Mesh->GetBounds();
	// The mesh keeps the gun's origin, so the body is put round the mesh's middle and the mesh hung back from it.
	const FTransform Middle(At.GetRotation(), At.TransformPosition(Bounds.Origin));
	AActor* Mag = NewBody(Middle, Bounds.BoxExtent.ComponentMax(FVector(0.6f)), 0.12f, TEXT("magazine"));
	Mag->Tags.Add(GunId);
	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(Mag);
	Part->SetStaticMesh(Mesh);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->SetupAttachment(Mag->GetRootComponent());
	Part->SetRelativeLocation(-Bounds.Origin);
	Part->RegisterComponent();
	CastChecked<UBoxComponent>(Mag->GetRootComponent())->SetPhysicsLinearVelocity(Velocity);
	Mag->SetLifeSpan(20.f);
	Magazines.Add(Mag);
	if (Magazines.Num() > MaxMags)
	{
		if (IsValid(Magazines[0])) { Magazines[0]->Destroy(); }
		Magazines.RemoveAt(0);
	}
}

void ANightGunFx::BodyHit(UPrimitiveComponent* Mine, AActor* Other, UPrimitiveComponent* OtherPart, FVector Impulse, const FHitResult& Hit)
{
	AActor* Body = Mine ? Mine->GetOwner() : nullptr;
	if (!Body || Body->Tags.Num() < 2)
	{
		return;
	}
	Mine->SetNotifyRigidBodyCollision(false); // the first touch only
	if (UNightGunEvents* Events = GetWorld()->GetSubsystem<UNightGunEvents>())
	{
		FNightGunEvent Event;
		Event.Type = Body->Tags[0] == TEXT("magazine") ? ENightGunEvent::MagLand : ENightGunEvent::CasingLand;
		Event.GunId = Body->Tags[1];
		Event.Detail = Body->Tags[0];
		Event.Transform = Mine->GetComponentTransform();
		Event.HitActor = Other;
		Events->Send(Event);
	}
}
