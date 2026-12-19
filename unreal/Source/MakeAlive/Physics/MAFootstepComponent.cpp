#include "Physics/MAFootstepComponent.h"

#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GroundWaterActor.h"
#include "Kismet/GameplayStatics.h"
#include "StreetAcousticsSubsystem.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"
#include "Zombies/AI/MAAcousticSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAFootstep, Log, All);

FMAAnyFootstepNoise UMAFootstepComponent::OnAnyFootstepNoise;

namespace
{
	const FName BrokenGlassTag(TEXT("MA_BrokenGlass"));
	const FName FireEscapeTag(TEXT("MA_FireEscape"));
	constexpr const TCHAR* SurfaceTagPrefix = TEXT("MA_Surface_");
	constexpr float GlassZoneHalfHeightCm = 120.f; // a zone is a patch of floor: another storey's glass is not under this foot
	constexpr int32 MaxGlassZones = 256;
	constexpr int32 MaxBankVariants = 8;
	constexpr double WaterSearchIntervalSeconds = 2.0;

	/** The sound file key of a set, and the one tried when the first has no assets (assets/sounds/CREDITS.md: steps/step_<key>_<n>). */
	void BankKeys(EMAFootstepSet Set, const TCHAR*& Primary, const TCHAR*& Fallback)
	{
		Fallback = nullptr;
		switch (Set)
		{
		case EMAFootstepSet::Asphalt:  Primary = TEXT("asphalt"); break;
		case EMAFootstepSet::Concrete: Primary = TEXT("concrete"); break;
		case EMAFootstepSet::Wood:     Primary = TEXT("wood"); break;
		case EMAFootstepSet::Metal:    Primary = TEXT("metal"); break;
		case EMAFootstepSet::Dirt:     Primary = TEXT("grass"); Fallback = TEXT("gravel"); break;
		case EMAFootstepSet::Glass:    Primary = TEXT("glass"); Fallback = TEXT("gravel"); break; // the crunch
		case EMAFootstepSet::Puddle:   Primary = TEXT("puddle"); Fallback = TEXT("slap"); break;
		default:                       Primary = TEXT("concrete"); break;
		}
	}

	/** The nearest other sets to borrow sounds from when a set's own bank is empty (P242): the hard street
	 *  surfaces borrow from each other, a puddle from concrete (the default hard surface), glass from dirt. */
	void BankFallbackSets(EMAFootstepSet Set, const EMAFootstepSet*& Out, int32& Num)
	{
		static const EMAFootstepSet Asphalt[] = { EMAFootstepSet::Concrete, EMAFootstepSet::Dirt };
		static const EMAFootstepSet Concrete[] = { EMAFootstepSet::Asphalt, EMAFootstepSet::Dirt };
		static const EMAFootstepSet Wood[] = { EMAFootstepSet::Concrete, EMAFootstepSet::Asphalt };
		static const EMAFootstepSet Metal[] = { EMAFootstepSet::Concrete, EMAFootstepSet::Asphalt };
		static const EMAFootstepSet Dirt[] = { EMAFootstepSet::Asphalt, EMAFootstepSet::Concrete };
		static const EMAFootstepSet Glass[] = { EMAFootstepSet::Dirt, EMAFootstepSet::Concrete };
		static const EMAFootstepSet Puddle[] = { EMAFootstepSet::Concrete, EMAFootstepSet::Asphalt, EMAFootstepSet::Dirt };
		switch (Set)
		{
		case EMAFootstepSet::Asphalt:  Out = Asphalt; Num = UE_ARRAY_COUNT(Asphalt); break;
		case EMAFootstepSet::Wood:     Out = Wood; Num = UE_ARRAY_COUNT(Wood); break;
		case EMAFootstepSet::Metal:    Out = Metal; Num = UE_ARRAY_COUNT(Metal); break;
		case EMAFootstepSet::Dirt:     Out = Dirt; Num = UE_ARRAY_COUNT(Dirt); break;
		case EMAFootstepSet::Glass:    Out = Glass; Num = UE_ARRAY_COUNT(Glass); break;
		case EMAFootstepSet::Puddle:   Out = Puddle; Num = UE_ARRAY_COUNT(Puddle); break;
		default:                       Out = Concrete; Num = UE_ARRAY_COUNT(Concrete); break;
		}
	}

	bool HasTag(const AActor* Actor, const UPrimitiveComponent* Component, const FName& Tag)
	{
		return (Component && Component->ComponentHasTag(Tag)) || (Actor && Actor->ActorHasTag(Tag));
	}
}

// =====================================================================================================================
// UMAFootstepSubsystem

const FString& UMAFootstepSubsystem::SoundFolder()
{
	static const FString Folder(TEXT("/Game/Audio/Steps"));
	return Folder;
}

void UMAFootstepSubsystem::Deinitialize()
{
	Banks.Empty();
	GlassZones.Empty();
	Water.Reset();
	SurfaceData = nullptr;
	Super::Deinitialize();
}

void UMAFootstepSubsystem::SetBank(EMAFootstepSet Set, const TArray<USoundBase*>& Sounds)
{
	FMAFootstepBank& Bank = Banks.FindOrAdd(Set);
	Bank.Sounds.Reset();
	for (USoundBase* Sound : Sounds)
	{
		if (Sound)
		{
			Bank.Sounds.Add(Sound);
		}
	}
	Bank.Last = -1;
	Bank.bResolved = true;
}

void UMAFootstepSubsystem::ResolveBank(EMAFootstepSet Set, FMAFootstepBank& Bank)
{
	(void)Bank; // every set is resolved below; the caller's reference may not survive the map growing

	// The first unresolved bank a step asks for resolves the lot (P242): every set's own bank is loaded, a set
	// with no sounds of its own borrows the nearest existing bank (BankFallbackSets), and the missing sets are
	// named in one log line -- not one warning per set as its first step lands. A bank given with SetBank
	// (already resolved) keeps its sounds untouched; a set nothing could be borrowed for stays silent, its
	// noise radius still goes out.
	const EMAFootstepSet AllSets[] = { EMAFootstepSet::Asphalt, EMAFootstepSet::Concrete, EMAFootstepSet::Wood,
		EMAFootstepSet::Metal, EMAFootstepSet::Dirt, EMAFootstepSet::Glass, EMAFootstepSet::Puddle };

	for (const EMAFootstepSet S : AllSets)
	{
		FMAFootstepBank& B = Banks.FindOrAdd(S);
		if (B.bResolved)
		{
			continue;
		}
		B.bResolved = true;
		const TCHAR* Primary = nullptr;
		const TCHAR* Fallback = nullptr;
		BankKeys(S, Primary, Fallback);
		for (const TCHAR* Key : { Primary, Fallback })
		{
			if (!Key || B.Sounds.Num() > 0)
			{
				continue;
			}
			for (int32 N = 1; N <= MaxBankVariants; ++N)
			{
				const FString Asset = FString::Printf(TEXT("SW_step_%s_%d"), Key, N);
				const FString Path = FString::Printf(TEXT("%s/%s.%s"), *SoundFolder(), *Asset, *Asset);
				USoundBase* Sound = LoadObject<USoundBase>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
				if (!Sound)
				{
					break;
				}
				B.Sounds.Add(Sound);
			}
		}
	}

	FString Missing;
	for (const EMAFootstepSet S : AllSets)
	{
		FMAFootstepBank& B = Banks.FindOrAdd(S); // every set exists now: this inserts nothing, no rehash under the references
		if (!B.Sounds.IsEmpty())
		{
			continue;
		}
		FString BorrowedFrom;
		const EMAFootstepSet* Fallbacks = nullptr;
		int32 NumFallbacks = 0;
		BankFallbackSets(S, Fallbacks, NumFallbacks);
		for (int32 i = 0; i < NumFallbacks && B.Sounds.IsEmpty(); ++i)
		{
			const FMAFootstepBank& Donor = Banks.FindOrAdd(Fallbacks[i]);
			if (!Donor.Sounds.IsEmpty())
			{
				B.Sounds = Donor.Sounds; // a copy of the pointers: each set keeps its own never-the-same-twice roll
				BorrowedFrom = UEnum::GetValueAsString(Fallbacks[i]);
			}
		}
		const TCHAR* Primary = nullptr;
		const TCHAR* Fallback = nullptr;
		BankKeys(S, Primary, Fallback);
		if (!Missing.IsEmpty())
		{
			Missing += TEXT("; ");
		}
		Missing += FString::Printf(TEXT("%s (%s/SW_step_%s_1, %s)"), *UEnum::GetValueAsString(S), *SoundFolder(), Primary,
			BorrowedFrom.IsEmpty() ? TEXT("silent") : *FString::Printf(TEXT("using %s"), *BorrowedFrom));
	}
	if (!Missing.IsEmpty())
	{
		UE_LOG(LogMAFootstep, Warning, TEXT("Footstep sound banks missing: %s (a missing set borrows from the nearest existing set; silent sets still send their noise radius)"), *Missing);
	}
}

USoundBase* UMAFootstepSubsystem::PickSound(EMAFootstepSet Set)
{
	if (!Banks.FindOrAdd(Set).bResolved)
	{
		ResolveBank(Set, Banks.FindOrAdd(Set)); // resolves every set; no reference is held across it
	}
	FMAFootstepBank& Bank = Banks.FindOrAdd(Set);
	const int32 Count = Bank.Sounds.Num();
	if (Count == 0)
	{
		return nullptr;
	}
	int32 Index = FMath::RandRange(0, Count - 1);
	if (Count > 1 && Index == Bank.Last)
	{
		Index = (Index + 1) % Count; // never the same recording twice running
	}
	Bank.Last = Index;
	return Bank.Sounds[Index];
}

void UMAFootstepSubsystem::AddBrokenGlassZone(FVector Center, float RadiusCm, AActor* Owner, float LifetimeSeconds)
{
	if (RadiusCm <= 0.f)
	{
		return;
	}
	const UWorld* World = GetWorld();
	const float Now = World ? static_cast<float>(World->GetTimeSeconds()) : 0.f;
	GlassZones.RemoveAll([Now](const FGlassZone& Zone) { return (Zone.ExpireAt > 0.f && Now >= Zone.ExpireAt) || (Zone.bHasOwner && !Zone.Owner.IsValid()); });
	if (GlassZones.Num() >= MaxGlassZones)
	{
		GlassZones.RemoveAt(0); // the oldest
	}
	FGlassZone Zone;
	Zone.Center = Center;
	Zone.RadiusCm = RadiusCm;
	Zone.ExpireAt = (LifetimeSeconds > 0.f && World) ? Now + LifetimeSeconds : 0.f;
	Zone.Owner = Owner;
	Zone.bHasOwner = Owner != nullptr;
	GlassZones.Add(Zone);
}

void UMAFootstepSubsystem::RemoveBrokenGlassZones(AActor* Owner)
{
	GlassZones.RemoveAll([Owner](const FGlassZone& Zone) { return Zone.bHasOwner && Zone.Owner.Get() == Owner; });
}

bool UMAFootstepSubsystem::IsOnBrokenGlass(FVector At) const
{
	if (GlassZones.IsEmpty())
	{
		return false;
	}
	const UWorld* World = GetWorld();
	const float Now = World ? static_cast<float>(World->GetTimeSeconds()) : 0.f;
	for (const FGlassZone& Zone : GlassZones)
	{
		if ((Zone.ExpireAt > 0.f && Now >= Zone.ExpireAt) || (Zone.bHasOwner && !Zone.Owner.IsValid()))
		{
			continue; // stale: skipped here, swept when the next zone is added
		}
		if (FMath::Abs(At.Z - Zone.Center.Z) <= GlassZoneHalfHeightCm && FVector::DistSquared2D(At, Zone.Center) <= FMath::Square(Zone.RadiusCm))
		{
			return true;
		}
	}
	return false;
}

const UMASurfaceImpactData* UMAFootstepSubsystem::GetSurfaceData()
{
	if (!SurfaceData && !bSurfaceDataTried)
	{
		bSurfaceDataTried = true;
		const TSoftObjectPtr<UMASurfaceImpactData> Soft{ FSoftObjectPath(TEXT("/Game/Authored/Physics/DA_SurfaceImpacts.DA_SurfaceImpacts")) };
		SurfaceData = Soft.LoadSynchronous();
		if (!SurfaceData)
		{
			UE_LOG(LogMAFootstep, Log, TEXT("DA_SurfaceImpacts is not there: footsteps use the default surface and tags only"));
		}
	}
	return SurfaceData;
}

AGroundWater* UMAFootstepSubsystem::GetWater()
{
	if (!Water.IsValid())
	{
		const UWorld* World = GetWorld();
		const double Now = World ? World->GetTimeSeconds() : 0.0;
		if (World && Now >= NextWaterSearch)
		{
			NextWaterSearch = Now + WaterSearchIntervalSeconds;
			Water = AGroundWater::Find(World);
		}
	}
	return Water.Get();
}

// =====================================================================================================================
// UMAFootstepComponent

UMAFootstepComponent::UMAFootstepComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = true;
	SetIsReplicatedByDefault(false); // every machine steps by itself; only the noise is authority's
}

void UMAFootstepComponent::BeginPlay()
{
	Super::BeginPlay();

	Character = Cast<ACharacter>(GetOwner());
	if (ACharacter* Char = Character.Get())
	{
		Char->LandedDelegate.AddDynamic(this, &UMAFootstepComponent::HandleLanded);
	}
	SetComponentTickEnabled(bFootstepsEnabled);
}

void UMAFootstepComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (ACharacter* Char = Character.Get())
	{
		Char->LandedDelegate.RemoveDynamic(this, &UMAFootstepComponent::HandleLanded);
	}
	Super::EndPlay(EndPlayReason);
}

void UMAFootstepComponent::SetFootstepsEnabled(bool bEnabled)
{
	bFootstepsEnabled = bEnabled;
	AccumulatedCm = 0.f;
	PeakFallSpeed = 0.f;
	bWasMoving = false;
	if (HasBegunPlay())
	{
		SetComponentTickEnabled(bEnabled);
	}
}

void UMAFootstepComponent::SetGaitOverride(EMAFootstepGait Gait)
{
	GaitOverride = Gait;
	bUseGaitOverride = true;
}

bool UMAFootstepComponent::IsGrounded() const
{
	const ACharacter* Char = Character.Get();
	const UCharacterMovementComponent* Movement = Char ? Char->GetCharacterMovement() : nullptr;
	return !Movement || Movement->IsMovingOnGround();
}

float UMAFootstepComponent::GroundSpeed() const
{
	const AActor* Owner = GetOwner();
	return Owner ? static_cast<float>(Owner->GetVelocity().Size2D()) : 0.f;
}

EMAFootstepGait UMAFootstepComponent::GetCurrentGait() const
{
	if (bUseGaitOverride)
	{
		return GaitOverride;
	}
	if (const ACharacter* Char = Character.Get(); Char && Char->GetCharacterMovement() && Char->GetCharacterMovement()->IsCrouching())
	{
		return EMAFootstepGait::Crouch;
	}
	return GroundSpeed() >= SprintSpeedThresholdCmS ? EMAFootstepGait::Sprint : EMAFootstepGait::Walk;
}

float UMAFootstepComponent::GetEmissionRadiusCm(EMAFootstepGait Gait, bool bLoudSurface) const
{
	float Radius = WalkRadiusCm;
	switch (Gait)
	{
	case EMAFootstepGait::Crouch: Radius = CrouchRadiusCm; break;
	case EMAFootstepGait::Sprint: Radius = SprintRadiusCm; break;
	default: break;
	}
	return bLoudSurface ? Radius * LoudSurfaceMultiplier : Radius;
}

float UMAFootstepComponent::GetCurrentEmissionRadiusCm() const
{
	if (!bFootstepsEnabled || GroundSpeed() < MinMoveSpeedCmS)
	{
		return 0.f;
	}
	const bool bLoud = bHasLastStep && (LastStep.bBrokenGlass || LastStep.bMetalEscape);
	return GetEmissionRadiusCm(GetCurrentGait(), bLoud);
}

float UMAFootstepComponent::StepDistanceCm(EMAFootstepGait Gait) const
{
	switch (Gait)
	{
	case EMAFootstepGait::Crouch: return StepDistanceCrouchCm;
	case EMAFootstepGait::Sprint: return StepDistanceSprintCm;
	default: return StepDistanceWalkCm;
	}
}

float UMAFootstepComponent::FeetZ() const
{
	const AActor* Owner = GetOwner();
	if (!Owner)
	{
		return 0.f;
	}
	if (const ACharacter* Char = Character.Get(); Char && Char->GetCapsuleComponent())
	{
		return static_cast<float>(Char->GetActorLocation().Z) - Char->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	}
	FVector Origin, Extent;
	Owner->GetActorBounds(true, Origin, Extent);
	return static_cast<float>(Origin.Z - Extent.Z);
}

FVector UMAFootstepComponent::FootLocation(bool bRightFoot) const
{
	const AActor* Owner = GetOwner();
	FVector At = Owner ? Owner->GetActorLocation() : FVector::ZeroVector;
	if (const ACharacter* Char = Character.Get())
	{
		const USkeletalMeshComponent* Mesh = Char->GetMesh();
		const FName Bone = bRightFoot ? RightFootBone : LeftFootBone;
		if (Mesh && !Bone.IsNone() && Mesh->GetBoneIndex(Bone) != INDEX_NONE)
		{
			const FVector BoneAt = Mesh->GetBoneLocation(Bone, EBoneSpaces::WorldSpace);
			At.X = BoneAt.X; // under the foot sideways; the height is the capsule's floor
			At.Y = BoneAt.Y;
		}
	}
	At.Z = FeetZ();
	return At;
}

EMAFootstepSet UMAFootstepComponent::SetOfSurface(EMASurfaceType Surface) const
{
	switch (Surface)
	{
	case EMASurfaceType::Wood:      return EMAFootstepSet::Wood;
	case EMASurfaceType::Metal:     return EMAFootstepSet::Metal;
	case EMASurfaceType::Concrete:  return EMAFootstepSet::Concrete;
	case EMASurfaceType::Asphalt:   return EMAFootstepSet::Asphalt;
	case EMASurfaceType::Glass:     return EMAFootstepSet::Glass;
	case EMASurfaceType::DirtGrass: return EMAFootstepSet::Dirt;
	case EMASurfaceType::Water:     return EMAFootstepSet::Puddle;
	default:
		// Default, Flesh, HeadBone: what the owner is set to stand on
		return DefaultSurface == EMASurfaceType::Default || DefaultSurface == EMASurfaceType::Flesh || DefaultSurface == EMASurfaceType::HeadBone
			? EMAFootstepSet::Concrete
			: SetOfSurface(DefaultSurface);
	}
}

void UMAFootstepComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	if (!bFootstepsEnabled)
	{
		return;
	}

	// Falling: only the peak speed is noted (a landing step reads it). No trace.
	if (!IsGrounded())
	{
		if (const AActor* Owner = GetOwner())
		{
			PeakFallSpeed = FMath::Max(PeakFallSpeed, static_cast<float>(-Owner->GetVelocity().Z));
		}
		bWasMoving = false;
		return;
	}

	const float Speed = GroundSpeed();
	if (Speed < MinMoveSpeedCmS)
	{
		AccumulatedCm = 0.f; // standing: nothing else is done this frame
		bWasMoving = false;
		return;
	}

	const UWorld* World = GetWorld();
	if (!bDistanceFallback || !World || World->GetTimeSeconds() - LastNotifyTime < NotifyGraceSeconds)
	{
		return; // an animation that notifies is in charge
	}

	const EMAFootstepGait Gait = GetCurrentGait();
	const float Stride = StepDistanceCm(Gait);
	if (!bWasMoving)
	{
		bWasMoving = true;
		AccumulatedCm = Stride * 0.5f; // the first foot falls half a stride after the start
	}
	AccumulatedCm += Speed * DeltaTime;
	if (AccumulatedCm >= Stride)
	{
		AccumulatedCm = FMath::Fmod(AccumulatedCm, Stride);
		bNextFootRight = !bNextFootRight;
		FireStep(bNextFootRight, Gait, false);
	}
}

void UMAFootstepComponent::NotifyFootstep(bool bRightFoot)
{
	if (!bFootstepsEnabled)
	{
		return;
	}
	if (const UWorld* World = GetWorld())
	{
		LastNotifyTime = static_cast<float>(World->GetTimeSeconds());
	}
	AccumulatedCm = 0.f;
	if (!IsGrounded() || GroundSpeed() < MinMoveSpeedCmS)
	{
		return; // an idle or a fall animation's stray notify
	}
	bNextFootRight = bRightFoot;
	FireStep(bRightFoot, GetCurrentGait(), false);
}

void UMAFootstepComponent::HandleLanded(const FHitResult& Hit)
{
	const float Fall = PeakFallSpeed;
	PeakFallSpeed = 0.f;
	if (!bFootstepsEnabled || Fall < LandMinSpeedCmS)
	{
		return;
	}
	FireStep(bNextFootRight, Fall >= LandHardSpeedCmS ? EMAFootstepGait::Sprint : EMAFootstepGait::Walk, true);
}

bool UMAFootstepComponent::FireStep(bool bRightFoot, EMAFootstepGait Gait, bool bLanding)
{
	UWorld* World = GetWorld();
	AActor* Owner = GetOwner();
	if (!World || !Owner)
	{
		return false;
	}
	const float Now = static_cast<float>(World->GetTimeSeconds());
	if (!bLanding && Now - LastStepTime < MinStepIntervalSeconds)
	{
		return false;
	}

	const bool bAuthority = Owner->HasAuthority();
	const bool bDedicated = World->GetNetMode() == NM_DedicatedServer;

	// Audible here at all? A machine that is not the authority has no other use for the step.
	bool bAudible = false;
	if (!bDedicated)
	{
		if (const APlayerController* Player = World->GetFirstPlayerController())
		{
			FVector Ear, Front, Right;
			Player->GetAudioListenerPosition(Ear, Front, Right);
			bAudible = FVector::DistSquared(Ear, Owner->GetActorLocation()) <= FMath::Square(MaxAudibleDistanceCm);
		}
	}
	if (!bAuthority && !bAudible)
	{
		return false; // a far client: no trace, no sound, no noise
	}
	LastStepTime = Now;

	UMAFootstepSubsystem* Shared = World->GetSubsystem<UMAFootstepSubsystem>();
	if (!Shared)
	{
		return false;
	}
	const UMASurfaceImpactData* Data = Shared->GetSurfaceData();

	// The one trace: down from just above the foot, returning the physical material.
	const FVector Foot = FootLocation(bRightFoot);
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MAFootstep), false, Owner);
	Query.bReturnPhysicalMaterial = true;
	FHitResult Hit;
	const bool bHit = World->LineTraceSingleByChannel(Hit, Foot + FVector(0.f, 0.f, TraceUpCm), Foot - FVector(0.f, 0.f, TraceDownCm), TraceChannel, Query);
	const FVector Ground = bHit ? FVector(Hit.ImpactPoint) : Foot;
	const UPrimitiveComponent* HitComponent = bHit ? Hit.GetComponent() : nullptr;
	const AActor* HitActor = bHit ? Hit.GetActor() : nullptr;

	// Surface: the physical material, else an "MA_Surface_<name>" tag, else the owner's default.
	EMASurfaceType Surface = EMASurfaceType::Default;
	if (bHit)
	{
		if (Data)
		{
			if (const UPhysicalMaterial* PhysMaterial = Hit.PhysMaterial.Get())
			{
				Surface = Data->GetSurfaceOfPhysicalMaterial(PhysMaterial);
			}
		}
		if (Surface == EMASurfaceType::Default && HitComponent)
		{
			const UEnum* Enum = StaticEnum<EMASurfaceType>();
			for (const FName& Tag : HitComponent->ComponentTags)
			{
				const FString Name = Tag.ToString();
				if (Name.StartsWith(SurfaceTagPrefix))
				{
					const int64 Value = Enum->GetValueByNameString(Name.RightChop(FCString::Strlen(SurfaceTagPrefix)));
					if (Value != INDEX_NONE)
					{
						Surface = static_cast<EMASurfaceType>(Value);
						break;
					}
				}
			}
		}
	}

	FMAFootstepEvent Step;
	Step.Location = Ground;
	Step.Surface = Surface;
	Step.Gait = Gait;
	Step.bRightFoot = bRightFoot;
	Step.bLanding = bLanding;
	Step.Set = SetOfSurface(Surface);

	// Standing water over the ground surfaces.
	const bool bGroundLike = Surface == EMASurfaceType::Default || Surface == EMASurfaceType::Concrete
		|| Surface == EMASurfaceType::Asphalt || Surface == EMASurfaceType::DirtGrass;
	AGroundWater* Water = nullptr;
	if (Surface == EMASurfaceType::Water)
	{
		Step.bPuddle = true;
	}
	else if (bGroundLike)
	{
		Water = Shared->GetWater();
		if (Water && Ground.Z <= Water->BaseZ + WaterMaxFootHeightCm && Water->GetWaterDepth(Ground) >= PuddleDepthCm)
		{
			Step.bPuddle = true;
			Step.Surface = EMASurfaceType::Water;
		}
	}
	if (Step.bPuddle)
	{
		Step.Set = EMAFootstepSet::Puddle;
		if (!Water)
		{
			Water = Shared->GetWater();
		}
	}

	// Broken glass underfoot, and a metal fire escape: both carry 60 % further.
	Step.bBrokenGlass = !Step.bPuddle && (Surface == EMASurfaceType::Glass || HasTag(HitActor, HitComponent, BrokenGlassTag) || Shared->IsOnBrokenGlass(Ground));
	if (Step.bBrokenGlass)
	{
		Step.Set = EMAFootstepSet::Glass;
	}
	Step.bMetalEscape = !Step.bPuddle && !Step.bBrokenGlass && Surface == EMASurfaceType::Metal
		&& (HasTag(HitActor, HitComponent, FireEscapeTag) || Ground.Z >= FireEscapeMinZCm);
	if (!Step.bMetalEscape && !Step.bBrokenGlass && HasTag(HitActor, HitComponent, FireEscapeTag))
	{
		Step.bMetalEscape = true; // a tagged escape of any material
	}
	Step.RadiusCm = GetEmissionRadiusCm(Gait, Step.bBrokenGlass || Step.bMetalEscape);
	if (Data)
	{
		Step.FootstepTag = Data->GetEntryOrDefault(Step.Surface).FootstepSoundTag;
	}

	LastStep = Step;
	bHasLastStep = true;

	// Rings on the water (a visual: every machine that can see it).
	if (Step.bPuddle && Water && !bDedicated)
	{
		const float Strength = Gait == EMAFootstepGait::Sprint ? 1.4f : (Gait == EMAFootstepGait::Walk ? 0.8f : 0.4f);
		Water->AddSplash(Ground, Strength);
	}

	// The sound.
	if (bAudible)
	{
		if (USoundBase* Sound = Shared->PickSound(Step.Set))
		{
			float Volume = Gait == EMAFootstepGait::Sprint ? VolumeSprint : (Gait == EMAFootstepGait::Walk ? VolumeWalk : VolumeCrouch);
			if (Step.bBrokenGlass || Step.bMetalEscape)
			{
				Volume *= LoudSurfaceVolumeScale;
			}
			if (bLanding)
			{
				Volume *= 1.2f;
			}
			const float Pitch = 1.f + FMath::FRandRange(-PitchJitter, PitchJitter);
			if (UStreetAcousticsSubsystem* Acoustics = GetWorld() ? GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>() : nullptr)
			{
				if (UAudioComponent* Comp = UGameplayStatics::SpawnSoundAtLocation(this, Sound, Ground, FRotator::ZeroRotator, Volume, Pitch, 0.f, Attenuation, Concurrency, true))
				{
					Comp->bAllowSpatialization = true;
					Comp->bIsUISound = false;
					Acoustics->Adopt(Comp);
				}
			}
			else
			{
				UGameplayStatics::PlaySoundAtLocation(this, Sound, Ground, Volume, Pitch, 0.f, Attenuation, Concurrency);
			}
		}
	}

	OnFootstep.Broadcast(Step);

	// The noise: only where the zombies are decided.
	if (bAuthority)
	{
		OnFootstepNoise.Broadcast(Ground, Step.RadiusCm, Gait);
		OnAnyFootstepNoise.Broadcast(Owner, Step);

		// P062: onto the acoustic bus (P055), once, with this component's own radius (the gait's, x1.6 on a loud
		// surface) instead of the kind's calibrated one, so crouch/walk/sprint tuning here stays the one knob.
		// Kind: crouch 2.5 m, walk 6 m, sprint 14 m, sprint on glass/metal or a hard landing 22 m (FootstepSprintHard).
		EMAAcousticKind Kind = EMAAcousticKind::FootstepWalk;
		float PeakEnergy = 0.65f;
		switch (Gait)
		{
		case EMAFootstepGait::Crouch: Kind = EMAAcousticKind::FootstepCrouch; PeakEnergy = 0.3f; break;
		case EMAFootstepGait::Sprint: Kind = EMAAcousticKind::FootstepSprint; PeakEnergy = 1.f; break;
		default: break;
		}
		if (Gait == EMAFootstepGait::Sprint && (Step.bBrokenGlass || Step.bMetalEscape))
		{
			Kind = EMAAcousticKind::FootstepSprintHard;
			PeakEnergy = 1.25f;
		}
		if (bLanding)
		{
			PeakEnergy *= 1.2f; // a landing thud (HandleLanded already forces Walk/Sprint by fall speed)
			if (Gait == EMAFootstepGait::Sprint)
			{
				Kind = EMAAcousticKind::FootstepSprintHard; // a hard landing (fall >= LandHardSpeedCmS)
			}
		}
		const UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>();
		UMAAcousticSubsystem::Emit(this, Kind, Ground, Owner, Bus && Bus->IsIndoor(Ground), PeakEnergy, Step.RadiusCm * 0.01f);
	}
	return true;
}
