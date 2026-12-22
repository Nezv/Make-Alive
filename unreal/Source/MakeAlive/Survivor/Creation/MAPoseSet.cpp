#include "Survivor/Creation/MAPoseSet.h"

#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Survivor/Creation/Dice.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAPose, Log, All);

namespace
{
	/** What each archetype tends to, first the strongest. */
	TArray<FName> MoodsOf(EMAPersonaArchetype Archetype)
	{
		switch (Archetype)
		{
		case EMAPersonaArchetype::Hero:      return { TEXT("leading"), TEXT("guarding"), TEXT("threatening") };
		case EMAPersonaArchetype::Ruler:     return { TEXT("leading"), TEXT("guarding"), TEXT("calm") };
		case EMAPersonaArchetype::Caregiver: return { TEXT("guarding"), TEXT("calm"), TEXT("tired") };
		case EMAPersonaArchetype::Sage:      return { TEXT("calm"), TEXT("watchful"), TEXT("leading") };
		case EMAPersonaArchetype::Creator:   return { TEXT("calm"), TEXT("tired"), TEXT("watchful") };
		case EMAPersonaArchetype::Jester:    return { TEXT("calm"), TEXT("threatening"), TEXT("tired") };
		case EMAPersonaArchetype::Magician:  return { TEXT("watchful"), TEXT("calm"), TEXT("threatening") };
		case EMAPersonaArchetype::Trickster: return { TEXT("threatening"), TEXT("watchful"), TEXT("calm") };
		case EMAPersonaArchetype::Lover:     return { TEXT("calm"), TEXT("guarding"), TEXT("wounded") };
		case EMAPersonaArchetype::Outlaw:    return { TEXT("threatening"), TEXT("guarding"), TEXT("watchful") };
		case EMAPersonaArchetype::Innocent:  return { TEXT("watchful"), TEXT("tired"), TEXT("wounded") };
		default:                             return { TEXT("watchful"), TEXT("tired"), TEXT("calm") };
		}
	}

	/** The group does not carry its seed: what the roll made stands for it, so that the same roll stands alike on every machine. */
	int32 SeedOf(const TArray<FRolledSurvivor>& Group)
	{
		uint32 Hash = 0x9E3779B9u;
		for (const FRolledSurvivor& Who : Group)
		{
			for (const int32 Part : { Who.bMale ? 1 : 0, Who.Beard, Who.Skin, Who.Eyes, Who.Hair, Who.HairColour, Who.Top, Who.TopColour, Who.Bottom, Who.BottomColour,
				Who.Age, FMath::RoundToInt(Who.Height * 10.f) })
			{
				Hash = HashCombineFast(Hash, GetTypeHash(Part));
			}
		}
		return static_cast<int32>(Hash);
	}

	float Suits(const FMAPose& Pose, const FRolledSurvivor& Who)
	{
		float Weight = 0.15f; // nobody is only their archetype
		const TArray<FName> Moods = MoodsOf(Who.Persona.Archetype);
		for (int32 I = 0; I < Moods.Num(); ++I)
		{
			Weight += Pose.Moods.Contains(Moods[I]) ? 1.f / (1 + I) : 0.f;
		}
		const float Nerves = FMath::Clamp(Who.Persona.Neuroticism, 0.f, 1.f);
		if (Pose.Moods.Contains(TEXT("wounded")) || Pose.Moods.Contains(TEXT("tired")))
		{
			Weight *= 0.4f + 1.2f * Nerves;
		}
		if (Pose.Moods.Contains(TEXT("leading")))
		{
			Weight *= 1.4f - Nerves;
		}
		if (!Pose.Weapon.IsNone() && Who.Fighting != Who.Shooting)
		{
			Weight *= Pose.bGun == (Who.Shooting > Who.Fighting) ? 1.5f : 0.6f;
		}
		return Weight;
	}
}

const UMAPoseSet* UMAPoseSet::Get()
{
	const TSoftObjectPtr<UMAPoseSet>& Path = GetDefault<UMAPoseSettings>()->Set;
	const UMAPoseSet* Set = Path.LoadSynchronous();
	if (!Set)
	{
		static bool bSaid = false;
		UE_CLOG(!bSaid, LogMAPose, Error, TEXT("POSE no pose set at '%s' (DefaultGame.ini [/Script/MakeAlive.MAPoseSettings] Set)"), *Path.ToString());
		bSaid = true;
	}
	return Set;
}

TArray<int32> UMAPoseSet::Deal(const TArray<FRolledSurvivor>& Group, const TArray<FName>& Carried) const
{
	FRandomStream Stream(SeedOf(Group));
	TArray<int32> Out;
	for (int32 Slot = 0; Slot < Group.Num(); ++Slot)
	{
		const FName Weapon = Carried.IsValidIndex(Slot) ? Carried[Slot] : NAME_None;
		const bool bHasPose = !Weapon.IsNone() && Poses.ContainsByPredicate([Weapon](const FMAPose& Pose) { return Pose.Weapon == Weapon; });
		TArray<float> Weights;
		float Sum = 0.f;
		for (int32 I = 0; I < Poses.Num(); ++I)
		{
			const FMAPose& Pose = Poses[I];
			float Weight = Out.Contains(I) || (bHasPose && Pose.Weapon != Weapon) ? 0.f : Suits(Pose, Group[Slot]);
			for (const int32 Other : Out)
			{
				if (Poses.IsValidIndex(Other))
				{
					Weight *= Poses[Other].Weapon == Pose.Weapon ? 0.1f : 1.f;
					Weight *= Pose.Stance != TEXT("standing") && Poses[Other].Stance == Pose.Stance ? 0.1f : 1.f;
				}
			}
			Weights.Add(Weight);
			Sum += Weight;
		}
		float At = Stream.FRand() * Sum;
		int32 Pick = INDEX_NONE;
		for (int32 I = 0; I < Weights.Num(); ++I)
		{
			if (Weights[I] > 0.f)
			{
				Pick = I;
				At -= Weights[I];
				if (At <= 0.f)
				{
					break;
				}
			}
		}
		Out.Add(Pick);
	}
	return Out;
}

TArray<UStaticMeshComponent*> UMAPoseSet::Stand(USkeletalMeshComponent* Body, int32 Which, bool bMale, float StartAt) const
{
	TArray<UStaticMeshComponent*> Things;
	if (!Body || !Body->GetOwner() || !Poses.IsValidIndex(Which))
	{
		return Things;
	}
	const FMAPoseOn& On = bMale ? Poses[Which].His : Poses[Which].Her;
	UAnimSequence* Clip = On.Clip.LoadSynchronous();
	if (!Clip)
	{
		UE_LOG(LogMAPose, Error, TEXT("POSE %s: no clip '%s'"), *Poses[Which].Name.ToString(), *On.Clip.ToString());
		return Things;
	}
	Body->PlayAnimation(Clip, true);
	Body->SetPosition(FMath::Fmod(StartAt, Clip->GetPlayLength()), false);
	Body->TickAnimation(0.f, false);
	Body->RefreshBoneTransforms();
	for (const FMAPoseItem& Item : On.Items)
	{
		if (!Item.Bone.IsNone() && Body->GetBoneIndex(Item.Bone) == INDEX_NONE)
		{
			UE_LOG(LogMAPose, Error, TEXT("POSE %s: %s has no bone %s"), *Poses[Which].Name.ToString(), *GetNameSafe(Body->GetSkeletalMeshAsset()), *Item.Bone.ToString());
			continue;
		}
		for (const TSoftObjectPtr<UStaticMesh>& Path : Item.Meshes)
		{
			UStaticMesh* Mesh = Path.LoadSynchronous();
			if (!Mesh)
			{
				UE_LOG(LogMAPose, Error, TEXT("POSE %s: no mesh '%s'"), *Poses[Which].Name.ToString(), *Path.ToString());
				continue;
			}
			UStaticMeshComponent* Thing = NewObject<UStaticMeshComponent>(Body->GetOwner(), NAME_None, RF_Transient);
			Thing->SetMobility(EComponentMobility::Movable);
			Thing->SetStaticMesh(Mesh);
			Thing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			for (int32 Slot = 0; Slot < Thing->GetNumMaterials(); ++Slot)
			{
				if (const TSoftObjectPtr<UMaterialInterface>* Skin = Skins.Find(Thing->GetMaterial(Slot)))
				{
					Thing->SetMaterial(Slot, Skin->LoadSynchronous());
				}
			}
			Thing->RegisterComponent();
			Thing->AttachToComponent(Body, FAttachmentTransformRules::KeepRelativeTransform, Item.Bone);
			Thing->SetRelativeTransform(Item.At);
			Things.Add(Thing);
		}
	}
	return Things;
}
