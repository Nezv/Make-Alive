// The reload as the body does it (P365): where each hand is at each moment, the magazine that leaves and enters with
// the hand, the shell carried to a shotgun's port, the torso from a reload clip, and the sounds of the steps.
// The clock is the reload's own progress (0 to 1), so it follows the gun's reload time and the Shooting skill.
#include "NightGunsComponent.h"

#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/Character.h"
#include "GunRules.h"
#include "NightGunFx.h"
#include "NightGunsMath.h"

using namespace NightGuns;

namespace
{
	/** When the box magazine's steps happen (share of the reload). The hands are keyed to the same numbers. */
	struct FStep { float At; const TCHAR* What; };
	const FStep EmptySteps[] = { { 0.05f, TEXT("mag_release") }, { 0.13f, TEXT("mag_out") }, { 0.5f, TEXT("mag_in") }, { 0.62f, TEXT("mag_slap") }, { 0.86f, TEXT("bolt_rack") } };
	const FStep PartialSteps[] = { { 0.06f, TEXT("mag_release") }, { 0.16f, TEXT("mag_out") }, { 0.6f, TEXT("mag_in") }, { 0.74f, TEXT("mag_slap") } };

	/** Where a hand is in a key. */
	enum class ESpot : uint8 { Support, Mag, MagTap, MagOut, MagLow, Pouch, Rack, Port, PortNear };
	struct FHandKey { float U; ESpot Spot; };

	// Empty: drop the old magazine, a fresh one from the pouch, seat it, slap it, rack.
	const FHandKey EmptyKeys[] = { { 0.f, ESpot::Support }, { 0.05f, ESpot::Mag }, { 0.09f, ESpot::Mag }, { 0.13f, ESpot::MagOut },
		{ 0.27f, ESpot::Pouch }, { 0.32f, ESpot::Pouch }, { 0.44f, ESpot::MagLow }, { 0.5f, ESpot::Mag }, { 0.56f, ESpot::Mag },
		{ 0.595f, ESpot::MagTap }, { 0.62f, ESpot::Mag }, { 0.68f, ESpot::Mag }, { 0.8f, ESpot::Rack }, { 0.97f, ESpot::Rack }, { 1.f, ESpot::Support } };
	// Tactical: the half-used magazine is kept, so it goes to the pouch in the hand; no rack.
	const FHandKey PartialKeys[] = { { 0.f, ESpot::Support }, { 0.06f, ESpot::Mag }, { 0.11f, ESpot::Mag }, { 0.16f, ESpot::MagOut },
		{ 0.3f, ESpot::Pouch }, { 0.42f, ESpot::Pouch }, { 0.53f, ESpot::MagLow }, { 0.6f, ESpot::Mag }, { 0.68f, ESpot::Mag },
		{ 0.71f, ESpot::MagTap }, { 0.74f, ESpot::Mag }, { 0.8f, ESpot::Mag }, { 0.94f, ESpot::Support }, { 1.f, ESpot::Support } };
	// One shell, over and over: from the port to the pouch and back, pushed in as the round counts.
	const FHandKey ShellKeys[] = { { 0.f, ESpot::Port }, { 0.14f, ESpot::PortNear }, { 0.36f, ESpot::Pouch }, { 0.48f, ESpot::Pouch },
		{ 0.8f, ESpot::PortNear }, { 0.93f, ESpot::Port }, { 1.f, ESpot::Port } };

	FGunHand Shape(const FVector& Fingers, const FVector& Palm, float Curl)
	{
		return { FVector::ZeroVector, Fingers.GetSafeNormal(), Palm.GetSafeNormal(), Curl };
	}

	/** Each gun's own points (gun frame, cm: forward, right, up): where the hand takes the magazine (on its near
	 *  face) and where it works the bolt or charging handle; and how the hand is turned there. */
	struct FStyle
	{
		FVector Grab, Rack;
		FGunHand MagHand, RackHand;
		float Rock;       // degrees the magazine tips as it leaves the well
		bool bRightRacks; // a bolt action: the right hand works the bolt
		FVector Bring;    // seen from behind: how the gun comes in while it is loaded (from the shoulder, eye frame cm)
	};

	const FStyle& StyleOf(int32 Id)
	{
		static const FGunHand Side = Shape(FVector(0.8f, 0.25f, 0.3f), FVector(-0.15f, 1.f, 0.1f), 0.75f);   // round a rifle magazine
		static const FGunHand Under = Shape(FVector(0.6f, 0.8f, 0.f), FVector(0.f, -0.2f, 1.f), 0.5f);       // under a pistol's
		static const FGunHand Over = Shape(FVector(0.35f, 0.93f, 0.f), FVector(0.f, 0.15f, -1.f), 0.6f);     // over the top
		static const FGunHand Hook = Shape(FVector(0.15f, 0.85f, 0.5f), FVector(0.f, -0.5f, 0.85f), 0.85f);  // under, to a handle on the right
		static const FGunHand LeftKnob = Shape(FVector(0.9f, 0.1f, 0.3f), FVector(0.f, 1.f, 0.f), 0.85f);
		static const FStyle Styles[NumGuns] = {
			/* p19      */ { FVector(-3.5f, -1.f, -10.f), FVector(-3.f, 0.f, 7.6f), Under, Over, 0.f, false, FVector(-13.f, -1.f, -9.f) },
			/* p90      */ { FVector(-13.f, -1.f, 8.6f), FVector(13.5f, -3.8f, 3.5f), Over, LeftKnob, 0.f, false, FVector(10.f, -6.f, -18.f) },
			/* type95   */ { FVector(-15.3f, -1.4f, -14.f), FVector(-4.f, 0.f, 6.6f), Side, Over, 8.f, false, FVector(15.f, -5.f, -8.f) },
			/* ak47     */ { FVector(9.5f, -1.4f, -13.f), FVector(5.5f, 4.1f, 2.8f), Side, Hook, 22.f, false, FVector(-2.f, -3.f, -9.f) },
			/* asval    */ { FVector(5.f, -1.3f, -10.f), FVector(3.5f, 4.1f, 2.8f), Side, Hook, 16.f, false, FVector(0.f, -3.f, -9.f) },
			/* usas12   */ { FVector(5.f, -2.3f, -16.f), FVector(3.f, 5.f, 3.f), Side, Hook, 14.f, false, FVector(-1.f, -3.f, -8.f) },
			/* spas12   */ { FVector::ZeroVector, FVector::ZeroVector, Under, Over, 0.f, false, FVector(2.f, -3.f, -8.f) },
			/* t5000    */ { FVector(-2.f, -1.6f, -7.5f), FVector(-10.f, 5.8f, 3.f), Side, Side, 0.f, true, FVector(5.f, -3.f, -9.f) },
			/* dragunov */ { FVector(5.6f, -1.5f, -9.f), FVector(5.5f, 4.1f, 3.2f), Side, Hook, 16.f, false, FVector(3.f, -3.f, -9.f) },
		};
		return Styles[Id];
	}

	void Blend(FGunHand& Hand, const FGunHand& To, float W)
	{
		Hand.At = FMath::Lerp(Hand.At, To.At, W);
		Hand.Fingers = FMath::Lerp(Hand.Fingers, To.Fingers, W).GetSafeNormal();
		Hand.Palm = FMath::Lerp(Hand.Palm, To.Palm, W).GetSafeNormal();
		Hand.Curl = FMath::Lerp(Hand.Curl, To.Curl, W);
	}
}

FVector UNightGunsComponent::ReloadBring() const { return StyleOf(Shown).Bring; }

float UNightGunsComponent::ReloadProgress() const { return State ? State->ReloadProgress() : 1.f; }

/** Each part of a reload, a pump or a bolt says so once, as it happens. */
void UNightGunsComponent::HandlingEvents(float Dt, float Cycle)
{
	const FGunDef& Def = State->Def();
	const bool bReloading = State->IsReloading();
	const FTransform At = Pivot->GetComponentTransform();
	auto Say = [&](const TCHAR* What) { Send(ENightGunEvent::Handling, At, What); };
	if (bReloading && !Def.bShells)
	{
		const FStep* Steps = State->bReloadEmpty ? EmptySteps : PartialSteps;
		const int32 Num = State->bReloadEmpty ? UE_ARRAY_COUNT(EmptySteps) : UE_ARRAY_COUNT(PartialSteps);
		const float U = State->ReloadProgress();
		for (int32 i = 0; i < Num; ++i)
		{
			if (U >= Steps[i].At && !(ReloadDone & (1u << i)))
			{
				ReloadDone |= 1u << i;
				Say(Steps[i].What);
				// An empty magazine is let fall; a part-used one stays in the hand and is kept.
				if (i == 1 && State->bReloadEmpty && MagMesh->GetStaticMesh())
				{
					Fx->DropMagazine(GunId(), MagMesh->GetStaticMesh(), MagMesh->GetComponentTransform(),
						At.TransformVectorNoScale(FVector(-30, 20, -120)) + GetOwner()->GetVelocity());
				}
			}
		}
	}
	if (Def.bShells && (bReloading || bWasReloading))
	{
		if (LastRounds >= 0 && State->InGun() > LastRounds) { Say(TEXT("shell_in")); }
		if (bWasReloading && !bReloading && Def.Cycle == ECycle::Pump && State->SinceShot > Def.Interval)
		{
			Say(TEXT("pump_back"));
			PumpForwardIn = 0.15f;
			PumpAge = 0.f;
		}
	}
	if (PumpForwardIn >= 0.f && (PumpForwardIn -= Dt) < 0.f) { Say(TEXT("pump_fwd")); }
	if (bWasReloading && !bReloading && State->SinceShot > 0.05f && Pending < 0 && State->DrawLeft <= 0.f)
	{
		Send(ENightGunEvent::ReloadEnd, At);
	}
	bWasReloading = bReloading;
	LastRounds = State->InGun();
	if (bCycleArmed)
	{
		const float A = 0.18f, B = Def.Interval - 0.12f;
		const bool bBolt = Def.Cycle == ECycle::Bolt;
		const float Times[4] = { bBolt ? A : A + 0.25f * (B - A), bBolt ? A + 0.3f * (B - A) : A + 0.65f * (B - A), A + 0.6f * (B - A), B - 0.05f };
		const TCHAR* Words[4] = { bBolt ? TEXT("bolt_up") : TEXT("pump_back"), bBolt ? TEXT("bolt_back") : TEXT("pump_fwd"), TEXT("bolt_fwd"), TEXT("bolt_down") };
		bool bAll = true;
		for (int32 i = 0; i < (bBolt ? 4 : 2); ++i)
		{
			if (CycleDone & (1u << i)) { continue; }
			if (State->SinceShot >= Times[i]) { CycleDone |= 1u << i; Say(Words[i]); }
			else { bAll = false; }
		}
		if (bAll) { bCycleArmed = false; }
	}
}

/** While loading: the hands' places and turns (in the gun's frame), the magazine and the shell. Left and Right come
 *  in as the holding hands and go out as the loading ones. Cycle is how far the action is drawn. */
void UNightGunsComponent::ReloadHands(float Cycle, const FTransform& Held, FGunHand& Left, FGunHand& Right)
{
	const FGunDef& Def = State->Def();
	const FStyle& Style = StyleOf(Shown);
	const FGunPose& P = NightGuns::Pose(Shown);
	const FGunAnchors& A = GunAnchors[Shown];
	const bool bReloading = State->IsReloading();
	const bool bEmpty = State->bReloadEmpty;
	const float U = State->ReloadProgress();
	FVector MagOffset = FVector::ZeroVector;
	bool bHeldMag = false;
	bMagAway = false;

	if (bReloading)
	{
		// The pouch is on the body (left front of the belt), not on the gun.
		const FVector Belt = (OwnerMesh ? OwnerMesh->GetSocketLocation(TEXT("pelvis")) : GetOwner()->GetActorLocation())
			+ GetOwner()->GetActorForwardVector() * 17.f - GetOwner()->GetActorRightVector() * 17.f + FVector(0.f, 0.f, 8.f);
		const FVector Pouch = Held.InverseTransformPosition(Belt);
		const FVector Racked = Style.Rack + P.ActionTravel * Cycle;
		const FGunHand Support = Left;
		auto At = [&](ESpot Spot)
		{
			FGunHand H = Style.MagHand;
			switch (Spot)
			{
			case ESpot::Support: H = Support; break;
			case ESpot::Mag: H.At = Style.Grab; break;
			case ESpot::MagTap: H.At = Style.Grab + FVector(0.f, 0.f, A.MagAt.Z > 0.f ? 4.f : -4.f); break;
			case ESpot::MagOut: H.At = Style.Grab + P.MagOut * 0.42f; break;
			case ESpot::MagLow: H.At = Style.Grab + P.MagOut * 0.3f; break;
			case ESpot::Pouch: H.At = Pouch; break;
			case ESpot::Rack:
				if (Style.bRightRacks) { H = Support; }
				else { H = Style.RackHand; H.At = Racked; }
				break;
			case ESpot::Port: H.At = A.Port + FVector(0.f, -0.5f, -2.f); break;
			case ESpot::PortNear: H.At = A.Port + FVector(-3.f, -3.f, -9.f); break;
			}
			return H;
		};
		const FHandKey* Keys = Def.bShells ? ShellKeys : bEmpty ? EmptyKeys : PartialKeys;
		const int32 Num = Def.bShells ? UE_ARRAY_COUNT(ShellKeys) : bEmpty ? UE_ARRAY_COUNT(EmptyKeys) : UE_ARRAY_COUNT(PartialKeys);
		int32 Next = 1;
		while (Next < Num - 1 && U > Keys[Next].U) { ++Next; }
		Left = At(Keys[Next - 1].Spot);
		Blend(Left, At(Keys[Next].Spot), Smooth(Keys[Next - 1].U, Keys[Next].U, U));
		if (Style.bRightRacks && bEmpty)
		{
			// The bolt's knob: the right hand leaves the grip for it, open.
			const float On = Smooth(0.76f, 0.84f, U) - Smooth(0.95f, 1.f, U);
			Right.At = FMath::Lerp(Right.At, Racked, On);
			if (On > 0.5f) { Right = OpenHand(Right.At); }
		}

		// The magazine is where the hand has it.
		if (!Def.bShells)
		{
			const float Grabbed = bEmpty ? 0.05f : 0.06f, Seated = bEmpty ? 0.5f : 0.6f;
			if (bEmpty && U >= 0.13f && U < 0.29f)
			{
				bMagAway = true; // the old one has fallen, the new one is not out of the pouch yet
			}
			else if (U >= Grabbed && U < Seated)
			{
				MagOffset = Left.At - Style.Grab;
				bHeldMag = true;
			}
		}
		// The torso follows the reload too; shells have no beginning and end of their own.
		ReloadLeftAt = Left;
		ReloadClipAt = Def.bShells ? 0.35f : U;
	}
	else if (Def.bShells && ReloadWeight > 0.f)
	{
		Blend(Left, ReloadLeftAt, Ease(ReloadWeight)); // after the last shell the hand goes back to the pump
	}

	// The magazine tips as it comes out of the well, about the point the hand holds, so it stays in the hand.
	const float Away = MagOffset.Size();
	const float Tip = bHeldMag ? Style.Rock * FMath::Clamp(Away / 4.f, 0.f, 1.f) * (1.f - FMath::Clamp((Away - 6.f) / 10.f, 0.f, 1.f)) : 0.f;
	const FQuat Rock = FRotator(Tip, 0.f, 0.f).Quaternion();
	MagMesh->SetRelativeLocationAndRotation(MagOffset + Style.Grab - Rock.RotateVector(Style.Grab), Rock * FRotator(0.f, 90.f, 0.f).Quaternion());

	const bool bShell = bReloading && Def.bShells && U > 0.38f && U < 0.97f;
	ShellMesh->SetVisibility(bShell);
	if (bShell)
	{
		ShellMesh->SetRelativeLocation(Left.At + FVector(1.f, 1.f, 1.f));
	}
}

/** How far the palm is from where it takes the magazine, at the grab and at the insert. */
void UNightGunsComponent::MeasureReach(UPoseableMeshComponent* Body)
{
	if (State->Def().bShells || !MagMesh->GetStaticMesh())
	{
		return;
	}
	if (!State->IsReloading())
	{
		if (ReachGrab >= 0.f && ReachInsert >= 0.f)
		{
			UE_LOG(LogNightGuns, Display, TEXT("NG reload %s %s %s: hand to magazine at the grab %.2f cm, at the insert %.2f cm"), GunAnchors[Shown].Id,
				State->bReloadEmpty ? TEXT("empty") : TEXT("tactical"), bViewThird ? TEXT("third person") : TEXT("first person"), ReachGrab, ReachInsert);
		}
		ReachGrab = ReachInsert = -1.f;
		return;
	}
	const float U = State->ReloadProgress();
	const float Grabbed = State->bReloadEmpty ? 0.05f : 0.06f, Seated = State->bReloadEmpty ? 0.5f : 0.6f;
	const bool bGrab = ReachGrab < 0.f && U >= Grabbed && U < Grabbed + 0.04f;
	const bool bInsert = ReachInsert < 0.f && U >= Seated - 0.02f && U < Seated;
	if (bGrab || bInsert)
	{
		const FVector OnMag = MagMesh->GetComponentTransform().TransformPosition(FRotator(0.f, -90.f, 0.f).RotateVector(StyleOf(Shown).Grab));
		(bGrab ? ReachGrab : ReachInsert) = FVector::Dist(PalmAt(Body, false), OnMag);
	}
}

/** The reload clip's torso, neck and head (the change from its first frame) on top of the walk. The legs keep
 *  walking; the arms are solved to the gun afterwards. */
void UNightGunsComponent::TorsoLayer(UPoseableMeshComponent* Body)
{
	const bool bPistol = State->Def().Casing == ECasing::Pistol && GunAnchors[Shown].Muzzle.X < 20.f;
	const UAnimSequence* Clip = bPistol ? ReloadClipPistol : ReloadClipRifle;
	const float Weight = Ease(FMath::Clamp(ReloadWeight, 0.f, 1.f));
	if (!Clip || !Clip->GetSkeleton() || Weight <= 0.f)
	{
		return;
	}
	static const FName Torso[] = { TEXT("spine_01"), TEXT("spine_02"), TEXT("spine_03"), TEXT("spine_04"), TEXT("spine_05"),
		TEXT("neck_01"), TEXT("neck_02"), TEXT("head") };
	const FReferenceSkeleton& Ref = Clip->GetSkeleton()->GetReferenceSkeleton();
	const double Time = FMath::Clamp(ReloadClipAt, 0.f, 1.f) * Clip->GetPlayLength();
	for (const FName Bone : Torso)
	{
		const int32 InClip = Ref.FindBoneIndex(Bone);
		if (InClip == INDEX_NONE || Body->GetBoneIndex(Bone) == INDEX_NONE)
		{
			continue;
		}
		FTransform First, Now;
		Clip->GetBoneTransform(First, FSkeletonPoseBoneIndex(InClip), FAnimExtractContext(0.0), false);
		Clip->GetBoneTransform(Now, FSkeletonPoseBoneIndex(InClip), FAnimExtractContext(Time), false);
		const FQuat Change = FQuat::Slerp(FQuat::Identity, First.GetRotation().Inverse() * Now.GetRotation(), Weight);
		const FTransform Parent = Body->GetBoneTransformByName(Body->GetParentBone(Bone), EBoneSpaces::ComponentSpace);
		FTransform Own = Body->GetBoneTransformByName(Bone, EBoneSpaces::ComponentSpace).GetRelativeTransform(Parent);
		Own.SetRotation(Own.GetRotation() * Change);
		Body->SetBoneTransformByName(Bone, Own * Parent, EBoneSpaces::ComponentSpace);
	}
}
