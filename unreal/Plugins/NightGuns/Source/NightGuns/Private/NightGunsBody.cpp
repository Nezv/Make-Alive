// The player's body in the guns' hands (F007): real arms and hands holding each gun at its grips, seen from the
// eyes (arms only, drawn in the first-person pass with the gun) and from behind (the whole body, gun in hand).
// Unreal's mannequin skeleton; the poses are solved here, so no Animation Blueprint is needed.
#include "NightGunsComponent.h"

#include "Camera/CameraComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "GunRules.h"
#include "NightGunsMath.h"

using namespace NightGuns;

namespace
{
	struct FHandBones { FName Clavicle, Upper, Lower, Hand, Fingers[4][3]; FName Thumb[3]; };

	FHandBones Bones(bool bRight)
	{
		const TCHAR* Side = bRight ? TEXT("r") : TEXT("l");
		FHandBones B;
		B.Clavicle = FName(*FString::Printf(TEXT("clavicle_%s"), Side));
		B.Upper = FName(*FString::Printf(TEXT("upperarm_%s"), Side));
		B.Lower = FName(*FString::Printf(TEXT("lowerarm_%s"), Side));
		B.Hand = FName(*FString::Printf(TEXT("hand_%s"), Side));
		const TCHAR* Names[4] = { TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky") };
		for (int32 f = 0; f < 4; ++f)
		{
			for (int32 j = 0; j < 3; ++j)
			{
				B.Fingers[f][j] = FName(*FString::Printf(TEXT("%s_0%d_%s"), Names[f], j + 1, Side));
			}
		}
		for (int32 j = 0; j < 3; ++j)
		{
			B.Thumb[j] = FName(*FString::Printf(TEXT("thumb_0%d_%s"), j + 1, Side));
		}
		return B;
	}

	constexpr float ArmsScale = 1.12f;                    // the arms seen from the eyes are a little long, so the grips are reached
	const FVector ShoulderInEyes(-17.f, 0.f, -29.f);      // the middle of the shoulders, in the camera's frame
	constexpr float Protract = 9.f;                       // how far a shoulder may come forward to reach, cm (at the arms' own size)
}

/** Where a hand sits on a gun it holds: the way the fingers point and the palm faces, in the gun's frame. */
FGunHand UNightGunsComponent::GripHand(bool bRight)
{
	return bRight ? FGunHand{ FVector::ZeroVector, FVector(0.25f, -0.75f, -0.6f).GetSafeNormal(), FVector(0.85f, -0.3f, 0.2f).GetSafeNormal(), 1.f }
		: FGunHand{ FVector::ZeroVector, FVector(0.85f, 0.45f, 0.15f).GetSafeNormal(), FVector(0.f, 0.25f, 0.95f).GetSafeNormal(), 0.8f };
}

FGunHand UNightGunsComponent::OpenHand(const FVector& At)
{
	FGunHand Hand = GripHand(false);
	Hand.At = At;
	Hand.Curl = 0.2f;
	return Hand;
}

/** Where a solved hand's palm is in the world (the point SolveArm puts on its target). */
FVector UNightGunsComponent::PalmAt(UPoseableMeshComponent* Body, bool bRight) const
{
	const FTransform Hand = Body->GetBoneTransformByName(bRight ? TEXT("hand_r") : TEXT("hand_l"), EBoneSpaces::WorldSpace);
	const int32 Side = bRight ? 1 : 0;
	const float Size = Body->GetComponentScale().X;
	return Hand.GetLocation() + (Hand.GetRotation().RotateVector(HandFingers[Side]) * HandLength[Side]
		+ Hand.GetRotation().RotateVector(HandPalm[Side]) * 1.5f) * Size;
}

void UNightGunsComponent::BuildBody()
{
	const ACharacter* Walker = Cast<ACharacter>(GetOwner());
	OwnerMesh = Walker ? Walker->GetMesh() : nullptr;
	if (!OwnerMesh || !OwnerMesh->GetSkeletalMeshAsset() || OwnerMesh->GetBoneIndex(TEXT("upperarm_r")) == INDEX_NONE)
	{
		UE_LOG(LogNightGuns, Warning, TEXT("no body with arms on %s: boxes stay"), *GetOwner()->GetName());
		return;
	}
	for (const TCHAR* Needed : { TEXT("clavicle_l"), TEXT("clavicle_r"), TEXT("hand_l"), TEXT("hand_r"), TEXT("index_01_r"), TEXT("pinky_01_l"), TEXT("thumb_03_r"), TEXT("middle_01_l") })
	{
		if (OwnerMesh->GetBoneIndex(Needed) == INDEX_NONE) { UE_LOG(LogNightGuns, Warning, TEXT("the body has no bone %s"), Needed); }
	}
	OwnerMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones; // hidden, it still walks
	auto Puppet = [&](const TCHAR* Name, USceneComponent* Parent)
	{
		UPoseableMeshComponent* Made = NewObject<UPoseableMeshComponent>(GetOwner(), Name);
		Made->SetSkinnedAssetAndUpdate(OwnerMesh->GetSkeletalMeshAsset());
		for (int32 i = 0; i < OwnerMesh->GetNumMaterials(); ++i)
		{
			Made->SetMaterial(i, OwnerMesh->GetMaterial(i));
		}
		Made->SetupAttachment(Parent);
		Made->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Made->SetCastShadow(false);
		Made->bReceivesDecals = false;
		Made->SetLightingChannels(true, false, true); // the street's lights and the arms' own fill, not the gun's
		Made->SetVisibility(false);
		Made->RegisterComponent();
		Made->AddTickPrerequisiteComponent(this); // after this frame's pose: no frame of lag between gun and hands
		return Made;
	};
	BodyTP = Puppet(TEXT("BodyThird"), OwnerMesh);
	ArmsFP = Puppet(TEXT("ArmsFirst"), Camera);
	ArmsFP->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
	// The arms' own place under the camera: the middle of their shoulders at ShoulderInEyes. The mannequin faces +Y.
	const FVector Mid = (ArmsFP->GetBoneTransformByName(TEXT("clavicle_l"), EBoneSpaces::ComponentSpace).GetLocation()
		+ ArmsFP->GetBoneTransformByName(TEXT("clavicle_r"), EBoneSpaces::ComponentSpace).GetLocation()) * 0.5f;
	const FQuat Face = FRotator(0.f, -90.f, 0.f).Quaternion();
	ArmsFP->SetRelativeScale3D(FVector(ArmsScale));
	ArmsFP->SetRelativeRotation(Face);
	ArmsFP->SetRelativeLocation(ShoulderInEyes - Face.RotateVector(Mid * ArmsScale));
	// The body's own arms stay off in the first-person view (the ones in the gun's hands are drawn instead).
	OwnerMesh->HideBoneByName(TEXT("upperarm_l"), PBO_None);
	OwnerMesh->HideBoneByName(TEXT("upperarm_r"), PBO_None);

	// The hand's own axes, from the reference pose: where the fingers point and the palm faces in the bone's frame.
	for (int32 Right = 0; Right < 2; ++Right)
	{
		const FHandBones B = Bones(Right == 1);
		auto At = [&](FName Bone) { return ArmsFP->GetBoneTransformByName(Bone, EBoneSpaces::ComponentSpace); };
		const FTransform Hand = At(B.Hand);
		const FVector F = (At(B.Fingers[1][0]).GetLocation() - Hand.GetLocation()).GetSafeNormal();
		const FVector Thumbward = (At(B.Fingers[0][0]).GetLocation() - At(B.Fingers[3][0]).GetLocation()).GetSafeNormal();
		const FVector N = (Right ? FVector::CrossProduct(F, Thumbward) : FVector::CrossProduct(Thumbward, F)).GetSafeNormal();
		HandLength[Right] = (At(B.Fingers[1][0]).GetLocation() - Hand.GetLocation()).Size() * 0.6f; // wrist to the middle of the palm
		UE_LOG(LogNightGuns, Display, TEXT("NG body %s: upper arm %.1f cm, forearm %.1f, wrist to palm %.1f"), Right ? TEXT("right") : TEXT("left"),
			(At(B.Lower).GetLocation() - At(B.Upper).GetLocation()).Size(), (Hand.GetLocation() - At(B.Lower).GetLocation()).Size(), HandLength[Right]);
		HandFingers[Right] = Hand.GetRotation().UnrotateVector(F);
		HandPalm[Right] = Hand.GetRotation().UnrotateVector(N);
	}
}

void UNightGunsComponent::SetView(bool bThird)
{
	bViewThird = bThird;
	if (!ArmsFP || !BodyTP)
	{
		return;
	}
	// The gun hangs on the camera's frame from the eyes, on its own frame at the shoulder from behind.
	Pivot->AttachToComponent(bThird ? GunFrameTP.Get() : Camera.Get(), FAttachmentTransformRules::KeepRelativeTransform);
	const EFirstPersonPrimitiveType Type = bThird ? EFirstPersonPrimitiveType::None : EFirstPersonPrimitiveType::FirstPerson;
	for (UStaticMeshComponent* Mesh : { BodyMesh.Get(), MagMesh.Get(), ActionMesh.Get(), SilenceMesh.Get() })
	{
		Mesh->SetFirstPersonPrimitiveType(Type);
		Mesh->SetCastShadow(bThird);
	}
	for (UStaticMeshComponent* Sheet : FlashPlanes)
	{
		Sheet->SetFirstPersonPrimitiveType(Type);
	}
	OwnerMesh->SetVisibility(!bThird);
	OwnerMesh->SetCastShadow(!bThird);
	BodyTP->SetVisibility(bThird);
	BodyTP->SetCastShadow(bThird);
	ArmsFP->SetVisibility(!bThird);
	FlashRoot->SetVisibility(true, true);
}

/** Two bones and a wrist put on a target: the shoulder comes forward a little when it cannot reach, the elbow falls
 *  toward the pole. The hand turns to the grip, the fingers close round it. */
void UNightGunsComponent::SolveArm(UPoseableMeshComponent* Body, bool bRight, const FVector& PointWorld, const FGripWorld& Grip, const FVector& PoleWorld, float Protraction)
{
	const FHandBones B = Bones(bRight);
	const FTransform ToWorld = Body->GetComponentTransform();
	const FTransform ToBody = ToWorld.Inverse();
	auto At = [&](FName Bone) { return Body->GetBoneTransformByName(Bone, EBoneSpaces::ComponentSpace); };
	auto Put = [&](FName Bone, const FTransform& T) { Body->SetBoneTransformByName(Bone, T, EBoneSpaces::ComponentSpace); };

	// The target is where the palm goes; the wrist sits back from it along the fingers, and off the surface.
	const int32 Own = bRight ? 1 : 0;
	const float Size = ToWorld.GetScale3D().X;
	const FVector Wrist = PointWorld - (Grip.Fingers * HandLength[Own] + Grip.Palm * 1.5f) * Size;
	const FVector Target = ToBody.TransformPosition(Wrist);
	FTransform Upper = At(B.Upper), Lower = At(B.Lower), Hand = At(B.Hand);
	const FVector S0 = Upper.GetLocation(), E0 = Lower.GetLocation(), W0 = Hand.GetLocation();
	const float A = (E0 - S0).Size(), L = (W0 - E0).Size();

	// The shoulder comes forward toward a target that is too far.
	FVector Shoulder = S0;
	FVector Way = Target - S0;
	float Dist = Way.Size();
	const float Reach = (A + L) * 0.985f;
	if (Dist > Reach)
	{
		Shoulder = S0 + Way / Dist * FMath::Min(Dist - Reach, Protraction);
		Way = Target - Shoulder;
		Dist = Way.Size();
	}
	Dist = FMath::Clamp(Dist, FMath::Abs(A - L) + 0.5f, A + L - 0.05f);
	const FVector Dir = Way.GetSafeNormal();
	const float Along = (A * A - L * L + Dist * Dist) / (2.f * Dist);
	const float Out = FMath::Sqrt(FMath::Max(0.f, A * A - Along * Along));
	FVector Pole = ToBody.TransformVectorNoScale(PoleWorld);
	Pole = (Pole - Dir * FVector::DotProduct(Pole, Dir)).GetSafeNormal();
	const FVector Elbow = Shoulder + Dir * Along + Pole * Out;

	// The upper arm to the elbow; the arm below it moves with it, so it is read again.
	Upper.SetRotation(FQuat::FindBetweenNormals((E0 - S0).GetSafeNormal(), (Elbow - Shoulder).GetSafeNormal()) * Upper.GetRotation());
	Upper.SetLocation(Shoulder);
	Put(B.Upper, Upper);
	Lower = At(B.Lower);
	Hand = At(B.Hand);
	Lower.SetRotation(FQuat::FindBetweenNormals((Hand.GetLocation() - Lower.GetLocation()).GetSafeNormal(), (Target - Lower.GetLocation()).GetSafeNormal()) * Lower.GetRotation());
	Put(B.Lower, Lower);

	// The hand: its fingers and its palm to the gun's.
	Hand = At(B.Hand);
	const int32 Side = bRight ? 1 : 0;
	const FVector F = ToBody.TransformVectorNoScale(Grip.Fingers);
	const FVector N = ToBody.TransformVectorNoScale(Grip.Palm);
	const FQuat Wanted = FRotationMatrix::MakeFromXZ(F, N).ToQuat();
	const FQuat InBone = FRotationMatrix::MakeFromXZ(HandFingers[Side], HandPalm[Side]).ToQuat();
	Hand.SetRotation(Wanted * InBone.Inverse());
	Put(B.Hand, Hand);

	// The fingers close toward the palm, each joint a little more.
	const FQuat HandNow = Hand.GetRotation();
	const FVector FingerDir = HandNow.RotateVector(HandFingers[Side]), PalmDir = HandNow.RotateVector(HandPalm[Side]);
	const FVector Axis = FVector::CrossProduct(FingerDir, PalmDir).GetSafeNormal();
	static const float Bend[3] = { 50.f, 62.f, 40.f };
	for (int32 f = 0; f < 4; ++f)
	{
		for (int32 j = 0; j < 3; ++j)
		{
			FTransform Joint = At(B.Fingers[f][j]);
			Joint.SetRotation(FQuat(Axis, FMath::DegreesToRadians(Bend[j] * Grip.Curl)) * Joint.GetRotation());
			Put(B.Fingers[f][j], Joint);
		}
	}
	for (int32 j = 0; j < 3; ++j)
	{
		FTransform Joint = At(B.Thumb[j]);
		Joint.SetRotation(FQuat(Axis, FMath::DegreesToRadians(18.f * Grip.Curl)) * Joint.GetRotation());
		Put(B.Thumb[j], Joint);
	}
}

/** Each tick, after the gun is placed: the body takes the walker's pose, the reload and the kick move its torso, and
 *  its arms go to the gun. */
void UNightGunsComponent::PoseBody(const FGunHand& Right, const FGunHand& Left, const FTransform& Frame, float Hands)
{
	if (!ArmsFP || !BodyTP)
	{
		return;
	}
	UPoseableMeshComponent* Body = bViewThird ? BodyTP.Get() : ArmsFP.Get();
	Body->CopyPoseFromSkeletalComponent(OwnerMesh);
	if (Hands < 0.05f)
	{
		return; // the gun is put away: the arms are the walk's own
	}
	if (bViewThird) // from the eyes the arms hang on the camera: the torso does not move them
	{
		TorsoLayer(Body);
		RecoilBody(Body, Frame);
	}
	// On their way to or from the gun, between where the walk has them and the grips.
	auto Reaching = [&](bool bRight, const FVector& Grips)
	{
		const FVector Own = Body->GetBoneLocationByName(bRight ? TEXT("hand_r") : TEXT("hand_l"), EBoneSpaces::WorldSpace);
		return FMath::Lerp(Own, Grips, Hands);
	};
	auto Grip = [&](const FGunHand& H) { return FGripWorld{ Frame.TransformVectorNoScale(H.Fingers).GetSafeNormal(), Frame.TransformVectorNoScale(H.Palm).GetSafeNormal(), H.Curl }; };
	const FVector Down = FVector(0.f, 0.f, -1.f);
	const FVector Back = Frame.TransformVectorNoScale(FVector(-0.4f, 0.f, 0.f));
	const FVector Side = Frame.TransformVectorNoScale(FVector(0.f, 1.f, 0.f));
	// From the eyes the torso is not drawn, so a shoulder may come a long way forward to reach the gun's front grip.
	const float Reach = bViewThird ? Protract : 30.f;
	SolveArm(Body, true, Reaching(true, Frame.TransformPosition(Right.At)), Grip(Right), (Down * 0.8f + Back * 0.4f + Side * 0.7f).GetSafeNormal(), Reach);
	SolveArm(Body, false, Reaching(false, Frame.TransformPosition(Left.At)), Grip(Left), (Down * 0.8f + Back * 0.4f - Side * 0.7f).GetSafeNormal(), Reach);
	MeasureReach(Body);
}
