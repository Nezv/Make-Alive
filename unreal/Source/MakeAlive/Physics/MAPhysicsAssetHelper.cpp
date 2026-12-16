#include "Physics/MAPhysicsAssetHelper.h"

#include "Engine/SkeletalMesh.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "PhysicsEngine/BodySetup.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "ReferenceSkeleton.h"
#include "UObject/Package.h"
#include "UObject/UObjectGlobals.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#endif

namespace
{
	/** The character's own axes in component space, read off the bind pose: left, forward, up (all unit, square to each other). */
	struct FCharFrame
	{
		FVector L = FVector::ForwardVector, F = FVector::RightVector, U = FVector::UpVector;
		FVector ToComp(const FVector& V) const { return L * V.X + F * V.Y + U * V.Z; }
	};

	void CompPose(const USkeletalMesh* Mesh, TArray<FTransform>& Out)
	{
		const FReferenceSkeleton& RS = Mesh->GetRefSkeleton();
		const TArray<FTransform>& Local = RS.GetRefBonePose();
		Out.SetNum(Local.Num());
		for (int32 I = 0; I < Local.Num(); ++I)
		{
			const int32 P = RS.GetParentIndex(I);
			Out[I] = (P == INDEX_NONE) ? Local[I] : Local[I] * Out[P];
		}
	}

	FString MakeFrame(const USkeletalMesh* Mesh, const TArray<FTransform>& C, FCharFrame& Out)
	{
		const FReferenceSkeleton& RS = Mesh->GetRefSkeleton();
		auto Pos = [&](const TCHAR* Bone, FVector& P) {
			const int32 I = RS.FindBoneIndex(Bone);
			if (I == INDEX_NONE) return false;
			P = C[I].GetLocation();
			return true;
		};
		FVector Pelvis, Head, ThighL, ThighR, FootL, BallL;
		if (!Pos(TEXT("pelvis"), Pelvis) || !Pos(TEXT("head"), Head) || !Pos(TEXT("thigh_l"), ThighL) || !Pos(TEXT("thigh_r"), ThighR) || !Pos(TEXT("foot_l"), FootL) || !Pos(TEXT("ball_l"), BallL))
		{
			return TEXT("the mesh lacks pelvis/head/thigh_l/thigh_r/foot_l/ball_l, so the character's axes cannot be read");
		}
		FVector U = (Head - Pelvis).GetSafeNormal();
		if (U.Z > 0.9f) U = FVector::UpVector; // a standing body: exactly up, not the spine's slight lean
		FVector L = ThighL - ThighR;
		L = (L - U * FVector::DotProduct(L, U)).GetSafeNormal();
		FVector F = BallL - FootL;
		F -= U * FVector::DotProduct(F, U);
		F -= L * FVector::DotProduct(F, L);
		F = F.GetSafeNormal();
		if (L.IsNearlyZero() || F.IsNearlyZero()) return TEXT("the bind pose gives no usable left/forward axis");
		Out.L = L; Out.F = F; Out.U = U;
		return FString();
	}

	FVector FlexTargetDir(EMAFlexTarget T, const FCharFrame& Fr)
	{
		switch (T)
		{
		case EMAFlexTarget::Forward: return Fr.F;
		case EMAFlexTarget::Back: return -Fr.F;
		case EMAFlexTarget::Up: return Fr.U;
		default: return -Fr.U;
		}
	}

	/** The long axis of a body or joint: bone to bone, or a direction given in the character frame. */
	bool LongAxis(const FReferenceSkeleton& RS, const TArray<FTransform>& C, const FCharFrame& Fr, FName Bone, FName ToBone, const FVector& Dir, FVector& Axis, float& AutoLen)
	{
		AutoLen = 0.f;
		if (ToBone != NAME_None)
		{
			const int32 A = RS.FindBoneIndex(Bone), B = RS.FindBoneIndex(ToBone);
			if (A == INDEX_NONE || B == INDEX_NONE) return false;
			const FVector D = C[B].GetLocation() - C[A].GetLocation();
			AutoLen = D.Size();
			Axis = D.GetSafeNormal();
		}
		else
		{
			Axis = Fr.ToComp(Dir).GetSafeNormal();
		}
		return !Axis.IsNearlyZero();
	}

	/** The signed rotation about Axis (UE's FQuat sense) that carries From onto To, both taken square to Axis; degrees. */
	float RotationAbout(const FVector& Axis, const FVector& From, const FVector& To)
	{
		const FVector A = (From - Axis * FVector::DotProduct(From, Axis)).GetSafeNormal();
		const FVector B = (To - Axis * FVector::DotProduct(To, Axis)).GetSafeNormal();
		float Phi = FMath::Atan2(FVector::DotProduct(Axis, FVector::CrossProduct(A, B)), FVector::DotProduct(A, B));
		// do not trust the cross-product handedness: keep the sign for which the quaternion really lands on B
		if (FVector::DistSquared(FQuat(Axis, Phi).RotateVector(A), B) > FVector::DistSquared(FQuat(Axis, -Phi).RotateVector(A), B)) Phi = -Phi;
		return FMath::RadiansToDegrees(Phi);
	}

	/** Which way a positive flexion angle turns the axis: +1 if the quaternion about Y turns it toward Target, else -1. */
	float FlexSign(const FVector& A, const FVector& Y, const FVector& Target)
	{
		return FVector::DotProduct(FQuat(Y, 0.2f).RotateVector(A) - A, Target) >= 0.f ? 1.f : -1.f;
	}
}

#if WITH_EDITOR

UPhysicsAsset* UMAPhysicsAssetHelper::CreateOrResetPhysicsAsset(USkeletalMesh* Mesh, const FString& PackagePath, const FString& AssetName)
{
	if (!Mesh) return nullptr;
	const FString PackageName = PackagePath / AssetName;
	UPackage* Package = CreatePackage(*PackageName);
	if (!Package) return nullptr;
	Package->FullyLoad();
	UPhysicsAsset* PA = FindObject<UPhysicsAsset>(Package, *AssetName);
	if (!PA) PA = LoadObject<UPhysicsAsset>(nullptr, *(PackageName + TEXT(".") + AssetName), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (PA)
	{
		PA->Modify();
		PA->SkeletalBodySetups.Empty();
		PA->ConstraintSetup.Empty();
		PA->CollisionDisableTable.Empty();
	}
	else
	{
		PA = NewObject<UPhysicsAsset>(Package, *AssetName, RF_Public | RF_Standalone | RF_Transactional);
		FAssetRegistryModule::AssetCreated(PA);
	}
	PA->SetPreviewMesh(Mesh, false);
	PA->UpdateBodySetupIndexMap();
	PA->MarkPackageDirty();
	return PA;
}

FString UMAPhysicsAssetHelper::AddBody(UPhysicsAsset* PA, USkeletalMesh* Mesh, const FMAPhysBodySpec& S)
{
	if (!PA || !Mesh) return TEXT("no physics asset or mesh");
	const FReferenceSkeleton& RS = Mesh->GetRefSkeleton();
	const int32 BoneIdx = RS.FindBoneIndex(S.Bone);
	if (BoneIdx == INDEX_NONE) return FString::Printf(TEXT("%s: not a bone of the mesh"), *S.Bone.ToString());
	if (PA->FindBodyIndex(S.Bone) != INDEX_NONE) return FString::Printf(TEXT("%s: has a body already"), *S.Bone.ToString());

	TArray<FTransform> C;
	CompPose(Mesh, C);
	FCharFrame Fr;
	const FString FrameError = MakeFrame(Mesh, C, Fr);
	if (!FrameError.IsEmpty()) return FrameError;
	FVector Axis;
	float AutoLen;
	if (!LongAxis(RS, C, Fr, S.Bone, S.AxisToBone, S.AxisDir, Axis, AutoLen)) return FString::Printf(TEXT("%s: no long axis (check AxisToBone)"), *S.Bone.ToString());

	const float Total = FMath::Max((S.Length >= 0.f ? S.Length : AutoLen) + S.LengthExtra, 1.f);
	const FVector Centre = C[BoneIdx].GetLocation() + Axis * (S.AlongStart + Total * 0.5f) + Fr.ToComp(S.Offset);
	// the shape's own frame: z along the axis, x as close to "forward" as it can be (to "up" when the axis runs forward)
	FVector XRef = Fr.F;
	if (FMath::Abs(FVector::DotProduct(XRef, Axis)) > 0.85f) XRef = Fr.U;
	const FQuat ShapeQuat = FRotationMatrix::MakeFromZX(Axis, XRef).ToQuat();
	const FTransform Local = FTransform(ShapeQuat, Centre).GetRelativeTransform(C[BoneIdx]);

	USkeletalBodySetup* Body = NewObject<USkeletalBodySetup>(PA, NAME_None, RF_Transactional);
	Body->BoneName = S.Bone;
	Body->PhysicsType = PhysType_Default;
	Body->bConsiderForBounds = true;
	Body->PhysMaterial = S.PhysMaterial;
	const FName ShapeName(*FString::Printf(TEXT("%s_shape"), *S.Bone.ToString()));
	if (S.Shape == EMAPhysShape::Sphyl)
	{
		FKSphylElem E;
		E.Center = Local.GetLocation();
		E.Rotation = Local.Rotator();
		E.Radius = S.Radius;
		E.Length = FMath::Max(Total - 2.f * S.Radius, 0.1f);
		E.SetName(ShapeName);
		Body->AggGeom.SphylElems.Add(E);
	}
	else
	{
		FKBoxElem E;
		E.Center = Local.GetLocation();
		E.Rotation = Local.Rotator();
		E.X = S.BoxSize.X;
		E.Y = S.BoxSize.Y;
		E.Z = Total;
		E.SetName(ShapeName);
		Body->AggGeom.BoxElems.Add(E);
	}
	Body->DefaultInstance.SetMassOverride(S.MassKg, true);
	Body->DefaultInstance.LinearDamping = S.LinearDamping;
	Body->DefaultInstance.AngularDamping = S.AngularDamping;
	PA->SkeletalBodySetups.Add(Body);
	PA->UpdateBodySetupIndexMap();
	return FString();
}

bool UMAPhysicsAssetHelper::DisableCollisionBetween(UPhysicsAsset* PA, FName BoneA, FName BoneB)
{
	if (!PA) return false;
	const int32 A = PA->FindBodyIndex(BoneA), B = PA->FindBodyIndex(BoneB);
	if (A == INDEX_NONE || B == INDEX_NONE || A == B) return false;
	PA->DisableCollision(A, B);
	return true;
}

FString UMAPhysicsAssetHelper::AddJoint(UPhysicsAsset* PA, USkeletalMesh* Mesh, const FMAPhysJointSpec& S)
{
	if (!PA || !Mesh) return TEXT("no physics asset or mesh");
	const FReferenceSkeleton& RS = Mesh->GetRefSkeleton();
	const int32 ChildIdx = RS.FindBoneIndex(S.Child), ParentIdx = RS.FindBoneIndex(S.Parent);
	if (ChildIdx == INDEX_NONE || ParentIdx == INDEX_NONE) return FString::Printf(TEXT("%s -> %s: not bones of the mesh"), *S.Child.ToString(), *S.Parent.ToString());
	if (PA->FindBodyIndex(S.Child) == INDEX_NONE || PA->FindBodyIndex(S.Parent) == INDEX_NONE) return FString::Printf(TEXT("%s -> %s: both need a body first"), *S.Child.ToString(), *S.Parent.ToString());
	if (PA->FindConstraintIndex(S.Child, S.Parent) != INDEX_NONE) return FString::Printf(TEXT("%s -> %s: joint exists"), *S.Child.ToString(), *S.Parent.ToString());

	TArray<FTransform> C;
	CompPose(Mesh, C);
	FCharFrame Fr;
	const FString FrameError = MakeFrame(Mesh, C, Fr);
	if (!FrameError.IsEmpty()) return FrameError;
	FVector A;
	float AutoLen;
	if (!LongAxis(RS, C, Fr, S.Child, S.AxisToBone, S.AxisDir, A, AutoLen)) return FString::Printf(TEXT("%s: no twist axis (check AxisToBone)"), *S.Child.ToString());

	const FVector Joint = C[ChildIdx].GetLocation();
	// Y: the left-right axis square to the twist axis (the flexion axis = Swing2); Z = X x Y is the sideways swing axis = Swing1
	const FVector Y = (Fr.L - A * FVector::DotProduct(Fr.L, A)).GetSafeNormal();
	if (Y.IsNearlyZero()) return FString::Printf(TEXT("%s: twist axis runs along the left-right axis"), *S.Child.ToString());
	const float Sign = FlexSign(A, Y, FlexTargetDir(S.FlexTarget, Fr));

	float Min = S.FlexMinDeg, Max = S.FlexMaxDeg;
	FString Note;
	if (S.bFlexAbsolute)
	{
		// measured from the straight limb: the bind pose may already bend it by BindFlex
		const FVector ParentAxis = (Joint - C[ParentIdx].GetLocation()).GetSafeNormal();
		const float BindFlex = Sign * RotationAbout(Y, ParentAxis, A);
		Min -= BindFlex;
		Max -= BindFlex;
		if (Min > 0.f || Max < 0.f) Note = FString::Printf(TEXT("the bind pose (%.1f deg flexed) lies outside the %.0f..%.0f range; widened to include it"), BindFlex, S.FlexMinDeg, S.FlexMaxDeg);
		Min = FMath::Min(Min, 0.f);
		Max = FMath::Max(Max, 0.f);
	}
	const float Half = FMath::Max((Max - Min) * 0.5f, 1.f);
	// the limit is a symmetric cone, so an asymmetric range is the same cone turned: the parent's frame is rotated to the range's middle
	const float Centre = Sign * (Min + Max) * 0.5f;
	const FVector A2 = FQuat(Y, FMath::DegreesToRadians(Centre)).RotateVector(A);
	const FTransform Frame1World(FRotationMatrix::MakeFromXY(A, Y).ToQuat(), Joint);
	const FTransform Frame2World(FRotationMatrix::MakeFromXY(A2, Y).ToQuat(), Joint);

	UPhysicsConstraintTemplate* Template = NewObject<UPhysicsConstraintTemplate>(PA, NAME_None, RF_Transactional);
	FConstraintInstance& CI = Template->DefaultInstance;
	CI.JointName = S.Child;
	CI.ConstraintBone1 = S.Child;
	CI.ConstraintBone2 = S.Parent;
	CI.SetRefFrame(EConstraintFrame::Frame1, Frame1World.GetRelativeTransform(C[ChildIdx]));
	CI.SetRefFrame(EConstraintFrame::Frame2, Frame2World.GetRelativeTransform(C[ParentIdx]));
	FConstraintProfileProperties& P = CI.ProfileInstance;
	P.LinearLimit.XMotion = LCM_Locked;
	P.LinearLimit.YMotion = LCM_Locked;
	P.LinearLimit.ZMotion = LCM_Locked;
	P.ConeLimit.Swing1Motion = ACM_Limited;
	P.ConeLimit.Swing1LimitDegrees = FMath::Max(S.Swing1Deg, 1.f);
	P.ConeLimit.Swing2Motion = ACM_Limited;
	P.ConeLimit.Swing2LimitDegrees = Half;
	P.ConeLimit.bSoftConstraint = false;
	P.TwistLimit.TwistMotion = ACM_Limited;
	P.TwistLimit.TwistLimitDegrees = FMath::Max(S.TwistDeg, 1.f);
	P.TwistLimit.bSoftConstraint = false;
	P.bDisableCollision = true;
	P.bEnableProjection = true;
	// The engine default teleports a joint back only when it is more than 5 cm apart: a hard landing opened the male's pelvis-spine joint by 3 cm
	// (30 % of that bone), a stretched torso. Joints are locked in position, so any separation is an error: fix it from 0.3 cm.
	P.ProjectionLinearTolerance = 0.3f;
	P.ProjectionAngularTolerance = 2.0f;
	P.ProjectionLinearAlpha = 1.0f;
	P.ProjectionAngularAlpha = 0.0f; // joint limits are not fought on top of the solver: it made nothing steadier
	Template->SetDefaultProfile(CI);
	PA->ConstraintSetup.Add(Template);
	PA->DisableCollision(PA->FindBodyIndex(S.Child), PA->FindBodyIndex(S.Parent));
	return Note;
}

void UMAPhysicsAssetHelper::FinishPhysicsAsset(UPhysicsAsset* PA, USkeletalMesh* Mesh)
{
	if (!PA) return;
	PA->UpdateBodySetupIndexMap();
	PA->UpdateBoundsBodiesArray();
	for (USkeletalBodySetup* Body : PA->SkeletalBodySetups)
	{
		if (Body) Body->InvalidatePhysicsData();
	}
	PA->RefreshPhysicsAssetChange();
	PA->MarkPackageDirty();
}

#else // the shipped game builds none of this

UPhysicsAsset* UMAPhysicsAssetHelper::CreateOrResetPhysicsAsset(USkeletalMesh*, const FString&, const FString&) { return nullptr; }
FString UMAPhysicsAssetHelper::AddBody(UPhysicsAsset*, USkeletalMesh*, const FMAPhysBodySpec&) { return TEXT("editor only"); }
FString UMAPhysicsAssetHelper::AddJoint(UPhysicsAsset*, USkeletalMesh*, const FMAPhysJointSpec&) { return TEXT("editor only"); }
bool UMAPhysicsAssetHelper::DisableCollisionBetween(UPhysicsAsset*, FName, FName) { return false; }
void UMAPhysicsAssetHelper::FinishPhysicsAsset(UPhysicsAsset*, USkeletalMesh*) {}

#endif

FString UMAPhysicsAssetHelper::VerifyHumanPhysicsAsset(const UPhysicsAsset* PA, const USkeletalMesh* Mesh, float ExpectedMassKg)
{
	TArray<FString> Report;
	bool bOk = true;
	auto Fail = [&](const FString& Text) { Report.Add(TEXT("ERROR ") + Text); bOk = false; };
	if (!PA || !Mesh)
	{
		return TEXT("RESULT: FAIL no physics asset or mesh");
	}
	const FReferenceSkeleton& RS = Mesh->GetRefSkeleton();
	TArray<FTransform> C;
	CompPose(Mesh, C);

	// bodies: a real bone each, head = PM_HeadBone, the rest PM_Flesh, mass, damping, a shape
	float TotalMass = 0.f;
	for (const USkeletalBodySetup* Body : PA->SkeletalBodySetups)
	{
		if (!Body) { Fail(TEXT("a null body")); continue; }
		const FString Bone = Body->BoneName.ToString();
		if (RS.FindBoneIndex(Body->BoneName) == INDEX_NONE) Fail(Bone + TEXT(": not a bone of ") + Mesh->GetName());
		const FName WantMat = Body->BoneName == TEXT("head") ? FName(TEXT("PM_HeadBone")) : FName(TEXT("PM_Flesh"));
		if (!Body->PhysMaterial || Body->PhysMaterial->GetFName() != WantMat) Fail(FString::Printf(TEXT("%s: surface material should be %s, is %s"), *Bone, *WantMat.ToString(), Body->PhysMaterial ? *Body->PhysMaterial->GetName() : TEXT("none")));
		if (!Body->DefaultInstance.bOverrideMass) Fail(Bone + TEXT(": mass is not set"));
		if (Body->DefaultInstance.AngularDamping < 1.f) Fail(FString::Printf(TEXT("%s: angular damping %.2f is not high"), *Bone, Body->DefaultInstance.AngularDamping));
		if (Body->AggGeom.SphylElems.Num() + Body->AggGeom.BoxElems.Num() != 1 || Body->AggGeom.GetElementCount() != 1) Fail(Bone + TEXT(": should have exactly one capsule or box"));
		TotalMass += Body->DefaultInstance.GetMassOverride();
		Report.Add(FString::Printf(TEXT("body %-10s %-5s %6.3f kg  damp lin %.2f ang %.2f  %s"), *Bone, Body->AggGeom.SphylElems.Num() ? TEXT("sphyl") : TEXT("box"), Body->DefaultInstance.GetMassOverride(), Body->DefaultInstance.LinearDamping, Body->DefaultInstance.AngularDamping, Body->PhysMaterial ? *Body->PhysMaterial->GetName() : TEXT("-")));
	}
	if (!FMath::IsNearlyEqual(TotalMass, ExpectedMassKg, 0.05f)) Fail(FString::Printf(TEXT("total mass %.3f kg, wanted %.3f"), TotalMass, ExpectedMassKg));
	else Report.Add(FString::Printf(TEXT("total mass %.3f kg over %d bodies"), TotalMass, PA->SkeletalBodySetups.Num()));

	// joints: both ends are bodies, every angular axis limited, the bind pose inside the limits, the two bodies not colliding
	for (const UPhysicsConstraintTemplate* T : PA->ConstraintSetup)
	{
		if (!T) { Fail(TEXT("a null joint")); continue; }
		const FConstraintInstance& CI = T->DefaultInstance;
		const FConstraintProfileProperties& P = CI.ProfileInstance;
		const FString Name = CI.ConstraintBone1.ToString() + TEXT(" -> ") + CI.ConstraintBone2.ToString();
		const int32 BI = PA->FindBodyIndex(CI.ConstraintBone1), BP = PA->FindBodyIndex(CI.ConstraintBone2);
		if (BI == INDEX_NONE || BP == INDEX_NONE) { Fail(Name + TEXT(": an end has no body")); continue; }
		if (P.ConeLimit.Swing1Motion != ACM_Limited || P.ConeLimit.Swing2Motion != ACM_Limited || P.TwistLimit.TwistMotion != ACM_Limited) Fail(Name + TEXT(": an angular axis is not limited"));
		if (P.LinearLimit.XMotion != LCM_Locked || P.LinearLimit.YMotion != LCM_Locked || P.LinearLimit.ZMotion != LCM_Locked) Fail(Name + TEXT(": the joint can slide"));
		if (PA->IsCollisionEnabled(BI, BP)) Fail(Name + TEXT(": the two joined bodies still collide"));
		const float S1 = P.ConeLimit.Swing1LimitDegrees, S2 = P.ConeLimit.Swing2LimitDegrees, Tw = P.TwistLimit.TwistLimitDegrees;
		if (S1 > 100.f || S2 > 100.f || Tw > 100.f) Fail(FString::Printf(TEXT("%s: a limit above 100 degrees (swing1 %.0f, swing2 %.0f, twist %.0f) is not anatomical"), *Name, S1, S2, Tw));

		const int32 CI_Idx = RS.FindBoneIndex(CI.ConstraintBone1), PI_Idx = RS.FindBoneIndex(CI.ConstraintBone2);
		if (CI_Idx == INDEX_NONE || PI_Idx == INDEX_NONE) continue;
		const FTransform W1 = CI.GetRefFrame(EConstraintFrame::Frame1) * C[CI_Idx];
		const FTransform W2 = CI.GetRefFrame(EConstraintFrame::Frame2) * C[PI_Idx];
		const FVector X1 = W1.GetUnitAxis(EAxis::X), Y1 = W1.GetUnitAxis(EAxis::Y);
		const FVector X2 = W2.GetUnitAxis(EAxis::X), Y2 = W2.GetUnitAxis(EAxis::Y), Z2 = W2.GetUnitAxis(EAxis::Z);
		const float Sw1 = FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(X1, Y2), FVector::DotProduct(X1, X2)));
		const float Sw2 = FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(X1, Z2), FVector::DotProduct(X1, X2)));
		const float Twist = FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(Y1, Z2), FVector::DotProduct(Y1, Y2)));
		const float Cone = FMath::Square(Sw1 / FMath::Max(S1, 0.01f)) + FMath::Square(Sw2 / FMath::Max(S2, 0.01f));
		if (Cone > 1.02f || FMath::Abs(Twist) > Tw + 0.5f) Fail(FString::Printf(TEXT("%s: the bind pose (swing1 %.1f, swing2 %.1f, twist %.1f) lies outside the limits"), *Name, Sw1, Sw2, Twist));
		Report.Add(FString::Printf(TEXT("joint %-22s twist +-%5.1f  swing1 +-%5.1f  swing2 +-%5.1f (flexion about the left-right axis)  bind at %.0f%% of the cone"), *Name, Tw, S1, S2, FMath::Sqrt(Cone) * 100.f));
	}
	const FString Head = FString::Printf(TEXT("RESULT: %s  %d bodies, %d joints"), bOk ? TEXT("PASS") : TEXT("FAIL"), PA->SkeletalBodySetups.Num(), PA->ConstraintSetup.Num());
	return Head + TEXT("\n") + FString::Join(Report, TEXT("\n"));
}
