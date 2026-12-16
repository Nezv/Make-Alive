#include "Survivor/Character/Survivor.h"

#include "Animation/AnimationAsset.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/CharacterMovementComponent.h"

namespace
{
	// A strolling pace. The mannequin's walk is made for PaceOfWalk cm/s at its own size; played at Pace over that,
	// the feet stay where they land.
	constexpr float Pace = 160.f, PaceOfWalk = 230.f;
}

AWalkingSurvivor::AWalkingSurvivor()
{
	PrimaryActorTick.bCanEverTick = true;
	Head = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Head"));
	Head->SetupAttachment(GetMesh());
	AutoPossessAI = EAutoPossessAI::Disabled;
	bUseControllerRotationYaw = false;
	UCharacterMovementComponent* Movement = GetCharacterMovement();
	Movement->bRunPhysicsWithNoController = true; // nobody drives it but this class
	Movement->bOrientRotationToMovement = true;
	Movement->RotationRate = FRotator(0, 200, 0);
	Movement->MaxWalkSpeed = Pace;
	Movement->MaxStepHeight = 45.f;
}

void DressSurvivor(ACharacter* Who, USkeletalMeshComponent* Head, bool bFemale)
{
	const TCHAR* Sex = bFemale ? TEXT("female") : TEXT("male");
	auto Load = [Sex](const TCHAR* Part)
	{
		const FString Name = FString::Printf(TEXT("SK_%s_%s"), Sex, Part);
		return LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("/Game/Survivors/%s.%s"), *Name, *Name));
	};
	USkeletalMeshComponent* Body = Who->GetMesh();
	Body->SetSkeletalMesh(Load(TEXT("body")));
	// The mannequin's family faces +Y, the character +X; the soles at the capsule's bottom.
	const FVector Soles(0, 0, -Who->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight());
	Body->SetRelativeLocationAndRotation(Soles, FRotator(0, -90, 0));
	Head->SetSkeletalMesh(Load(TEXT("head")));
	Head->SetLeaderPoseComponent(Body);
}

void AWalkingSurvivor::Walk(bool bFemale, const FVector& End)
{
	DressSurvivor(this, Head, bFemale);
	USkeletalMeshComponent* Body = GetMesh();
	if (UAnimationAsset* Walking = LoadObject<UAnimationAsset>(nullptr,
		TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Walk/MF_Unarmed_Walk_Fwd.MF_Unarmed_Walk_Fwd")))
	{
		Body->PlayAnimation(Walking, true);
		Body->SetPlayRate(Pace / PaceOfWalk);
	}
	From = GetActorLocation();
	To = End;
}

void AWalkingSurvivor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	FVector Way = To - GetActorLocation();
	Way.Z = 0;
	if (Way.Size() < 60.f)
	{
		Swap(From, To);
		return;
	}
	AddMovementInput(Way.GetSafeNormal());
}

bool AWalkingSurvivor::Wearing() const
{
	return GetMesh()->GetSkeletalMeshAsset() && Head->GetSkeletalMeshAsset() && GetMesh()->GetSingleNodeInstance();
}

float AWalkingSurvivor::HeadHeight() const
{
	return GetMesh()->GetSocketLocation(TEXT("head")).Z
		- (GetActorLocation().Z - GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
}

FVector AWalkingSurvivor::FootPlace() const
{
	return GetMesh()->GetSocketTransform(TEXT("foot_l"), RTS_Component).GetLocation();
}
