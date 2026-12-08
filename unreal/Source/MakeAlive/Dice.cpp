#include "Dice.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/LODSyncComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "GroomComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Speed.h"

DEFINE_LOG_CATEGORY_STATIC(LogDice, Log, All);

namespace
{
	const TCHAR* const HeroClass = TEXT("/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/BP_MHC_HeroFemale.BP_MHC_HeroFemale_C");
	constexpr float Apart = 105.f, Away = 628.f;

	// The order of tools/unreal/characters/dice/setup.py. The first is the one she was built with.
	const TCHAR* const HairStyles[Dice::Hairs] = {
		TEXT("Hair_M_SideSweptFringe"), TEXT("Hair_L_Straight"), TEXT("Hair_L_StraightBangs"), TEXT("Hair_M_BobStraight"),
		TEXT("Hair_M_Layered"), TEXT("Hair_M_BobCurly"), TEXT("Hair_S_Pixie"), TEXT("Hair_S_LowPonytail"),
		TEXT("Hair_S_UpdoBuns"), TEXT("Hair_S_Cornrows") };
	// Tops, then bottoms, then the boots.
	const TCHAR* const Garments[] = { TEXT("tee"), TEXT("shirt"), TEXT("hoodie"), TEXT("jacket_work"), TEXT("jacket_leather"),
		TEXT("jeans"), TEXT("skirt"), TEXT("boots") };

	/** Multiplies the skin's own colour: fair to deep. 1 is as built. */
	const FLinearColor SkinTones[Dice::Skins] = {
		{ 1.12f, 1.10f, 1.09f }, { 1.f, 1.f, 1.f }, { 0.84f, 0.74f, 0.66f },
		{ 0.64f, 0.50f, 0.41f }, { 0.45f, 0.33f, 0.26f }, { 0.30f, 0.21f, 0.17f } };

	struct FHairTone { float Melanin, Redness, White; };
	const FHairTone HairTones[Dice::HairColours] = {
		{ 1.00f, 0.00f, 0.f }, { 0.75f, 0.25f, 0.f }, { 0.52f, 0.35f, 0.f }, { 0.55f, 0.90f, 0.f },
		{ 0.40f, 1.00f, 0.f }, { 0.28f, 0.25f, 0.f }, { 0.16f, 0.18f, 0.f }, { 0.55f, 0.05f, 0.85f } };

	// Worn, muted cloth: charcoal, olive, denim, rust, sand, off-white, burgundy, grey, teal, black.
	const FLinearColor ClothTones[Dice::ClothColours] = {
		{ 0.035f, 0.035f, 0.042f }, { 0.070f, 0.088f, 0.034f }, { 0.030f, 0.065f, 0.150f }, { 0.200f, 0.055f, 0.024f },
		{ 0.310f, 0.240f, 0.140f }, { 0.520f, 0.500f, 0.460f }, { 0.095f, 0.012f, 0.022f }, { 0.150f, 0.150f, 0.160f },
		{ 0.015f, 0.085f, 0.095f }, { 0.008f, 0.008f, 0.009f } };
	const int32 BottomTones[] = { 2, 0, 4, 7, 1, 9 }; // trousers and skirts keep to the quieter ones
	const FLinearColor BootTones[Dice::BootColours] = { { 0.060f, 0.028f, 0.012f }, { 0.007f, 0.007f, 0.008f }, { 0.190f, 0.115f, 0.050f } };

	/** Mostly 1 or 2 stars, a 5 is rare. */
	int32 Stars(FRandomStream& Random)
	{
		static const int32 Of20[] = { 0, 0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 4, 4, 5 };
		return Of20[Random.RandRange(0, 19)];
	}

	UMaterialInstanceDynamic* Own(UMeshComponent* Mesh, int32 Slot)
	{
		return Mesh->CreateAndSetMaterialInstanceDynamic(Slot);
	}
}

TArray<FRolledSurvivor> Dice::RollGroup(int32 Seed)
{
	FRandomStream Random(Seed);
	TArray<FRolledSurvivor> Group;
	for (int32 I = 0; I < 3; ++I)
	{
		FRolledSurvivor One;
		One.Height = Random.FRandRange(Shortest, Tallest);
		One.Skin = Random.RandRange(0, Skins - 1);
		One.Dirt = FMath::Max(0.f, Random.FRandRange(-0.3f, 0.9f));
		One.Eyes = Random.RandRange(0, EyeColours - 1);
		One.Hair = Random.RandRange(0, Hairs - 1);
		static const int32 HairOf14[] = { 0, 0, 0, 1, 1, 1, 2, 2, 3, 4, 5, 5, 6, 7 }; // dark is common, white rare
		One.HairColour = HairOf14[Random.RandRange(0, UE_ARRAY_COUNT(HairOf14) - 1)];
		One.Top = Random.RandRange(0, Tops - 1);
		One.TopColour = Random.RandRange(0, ClothColours - 1);
		One.Bottom = Random.RandRange(0, 9) < 8 ? 0 : 1; // mostly trousers
		One.BottomColour = Random.RandRange(0, UE_ARRAY_COUNT(BottomTones) - 1);
		One.BootColour = Random.RandRange(0, BootColours - 1);
		One.Age = Random.RandRange(18, 45); // the one face there is stays young
		One.Cardio = Stars(Random);
		One.Wits = Stars(Random);
		One.Fighting = Stars(Random);
		One.Shooting = Stars(Random);
		Group.Add(One);
	}
	return Group;
}

bool UDiceWardrobe::Load()
{
	Her = LoadClass<AActor>(nullptr, HeroClass);
	Shape = LoadObject<USkeletalMesh>(nullptr,
		TEXT("/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Body/SKM_MHC_HeroFemale_BodyMesh.SKM_MHC_HeroFemale_BodyMesh"));
	DirtLayer = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Dice/M_Dirt.M_Dirt"));
	if (!Her || !Shape || !DirtLayer)
	{
		UE_LOG(LogDice, Warning, TEXT("DICE no models: she (%d) or /Game/Dice (%d) is not in this build"), Her != nullptr, DirtLayer != nullptr);
		return false;
	}
	for (const TCHAR* Style : HairStyles)
	{
		const FString Groom = FString::Printf(TEXT("/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/%s/%s.%s"), Style, Style, Style);
		const FString Binding = FString::Printf(TEXT("/Game/Dice/Hair/%s_Binding.%s_Binding"), Style, Style);
		Grooms.Add(LoadObject<UGroomAsset>(nullptr, *Groom));
		Bindings.Add(LoadObject<UGroomBindingAsset>(nullptr, *Binding));
	}
	for (const TCHAR* Name : Garments)
	{
		Clothes.Add(LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("/Game/Dice/Clothes/SK_%s.SK_%s"), Name, Name)));
	}
	HairLook = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Grooms/MI_WI_Hair_M_SideSweptFringe_Hair.MI_WI_Hair_M_SideSweptFringe_Hair"));
	// The eye colours other than her own, as dress.py makes them: left's, then right's.
	for (const TCHAR* Side : { TEXT("L"), TEXT("R") })
	{
		for (int32 Colour = 1; Colour < Dice::EyeColours; ++Colour)
		{
			IrisLooks.Add(LoadObject<UTexture>(nullptr, *FString::Printf(TEXT("/Game/Dice/Eyes/T_Iris%s_%d.T_Iris%s_%d"), Side, Colour, Side, Colour)));
		}
	}
	return true;
}

AActor* UDiceWardrobe::Spawn(UWorld& World, const FTransform& At) const
{
	FActorSpawnParameters How;
	How.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return World.SpawnActor<AActor>(Her, At, How);
}

ADiceStage::ADiceStage()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

AActor* ADiceStage::Camera() const
{
	return View;
}

void ADiceStage::Light(const FRotator& From, float Lux, const FLinearColor& Colour, bool bShadows, int32 Priority)
{
	ADirectionalLight* One = GetWorld()->SpawnActor<ADirectionalLight>(FVector(0, 0, 400), From);
	if (UDirectionalLightComponent* Of = One ? Cast<UDirectionalLightComponent>(One->GetLightComponent()) : nullptr)
	{
		Of->SetMobility(EComponentMobility::Movable);
		Of->SetIntensity(Lux);
		Of->SetLightColor(Colour);
		Of->SetCastShadows(bShadows);
		Of->SetForwardShadingPriority(Priority); // one main light, the key: it is the one that lights the dirt layer
	}
}

bool ADiceStage::Build()
{
	Wardrobe = NewObject<UDiceWardrobe>(this);
	Idle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle.MM_Idle"));
	if (!Wardrobe->Load())
	{
		return false;
	}

	View = GetWorld()->SpawnActor<ACameraActor>();
	View->GetCameraComponent()->bConstrainAspectRatio = false;
	Look(-1);
	// A studio on black: a warm key from the front left, a cool fill from the right, an edge from behind,
	// and a soft one from the camera with no shadows, so that faces read under a fringe.
	Light(FRotator(-32, 145, 0), 4.2f, FLinearColor(1.f, 0.94f, 0.86f), true, 1);
	Light(FRotator(-8, 222, 0), 1.1f, FLinearColor(0.78f, 0.85f, 1.f));
	Light(FRotator(-28, 20, 0), 5.0f, FLinearColor(0.85f, 0.9f, 1.f));
	Light(FRotator(-6, 180, 0), 2.2f, FLinearColor(1.f, 0.96f, 0.92f), false);
	// As off a pale floor, or the shadows under chins and chests are holes.
	Light(FRotator(35, 180, 0), 1.3f, FLinearColor(1.f, 0.93f, 0.86f), false);

	for (int32 Slot = 0; Slot < 3; ++Slot)
	{
		// The camera looks down -X, so +Y is its left. She faces +Y as built: turned to face the camera.
		AActor* Person = Wardrobe->Spawn(*GetWorld(), FTransform(FRotator(0, -90, 0), FVector(0, (1 - Slot) * Apart, 0)));
		if (!Person)
		{
			return false;
		}
		if (ULODSyncComponent* Levels = Person->FindComponentByClass<ULODSyncComponent>())
		{
			Levels->ForcedLOD = 0; // the screen is theirs: full detail
		}
		if (USkeletalMeshComponent* Body = UDiceWardrobe::Part(Person, TEXT("Body")); Body && Idle)
		{
			Body->PlayAnimation(Idle, true);
			Body->SetPosition(1.3f * Slot, false); // not breathing in step
		}
		People.Add(Person);
	}
	return true;
}

void ADiceStage::Look(int32 Who)
{
	if (!View)
	{
		return;
	}
	if (Who < 0)
	{
		// Feet at three quarters of the way down the screen: the stats go under them.
		View->SetActorLocationAndRotation(FVector(Away, 0, 112), FRotator(-4.3f, 180, 0));
		View->GetCameraComponent()->SetFieldOfView(40.f);
	}
	else
	{
		View->SetActorLocationAndRotation(FVector(190, (1 - Who) * Apart, 155), FRotator(0, 180, 0));
		View->GetCameraComponent()->SetFieldOfView(20.f);
	}
}

USkeletalMeshComponent* UDiceWardrobe::Part(AActor* Person, const TCHAR* Name)
{
	TInlineComponentArray<USkeletalMeshComponent*> Meshes(Person);
	for (USkeletalMeshComponent* Mesh : Meshes)
	{
		if (Mesh->GetName() == Name)
		{
			return Mesh;
		}
	}
	return nullptr;
}

void UDiceWardrobe::Wear(AActor* Person, const TCHAR* Slot, USkeletalMesh* Mesh, const FLinearColor& Colour) const
{
	USkeletalMeshComponent* Body = Part(Person, TEXT("Body"));
	USkeletalMeshComponent* Cloth = Part(Person, Slot);
	if (!Body)
	{
		return;
	}
	if (!Cloth)
	{
		Cloth = NewObject<USkeletalMeshComponent>(Person, Slot);
		Cloth->SetupAttachment(Body);
		Cloth->RegisterComponent();
		Cloth->bUseAttachParentBound = true;
	}
	if (Cloth->GetSkeletalMeshAsset() != Mesh)
	{
		Cloth->EmptyOverrideMaterials();
		Cloth->SetSkeletalMesh(Mesh);
		Cloth->SetLeaderPoseComponent(Body, true);
	}
	for (int32 I = 0; Mesh && I < Cloth->GetNumMaterials(); ++I)
	{
		if (UMaterialInstanceDynamic* Own_ = Own(Cloth, I))
		{
			Own_->SetVectorParameterValue(TEXT("Colour"), Colour);
		}
	}
}

void ADiceStage::Show(const TArray<FRolledSurvivor>& Group)
{
	for (int32 Slot = 0; Slot < People.Num() && Slot < Group.Num(); ++Slot)
	{
		People[Slot]->SetActorScale3D(FVector(Group[Slot].Height / UDiceWardrobe::BuiltHeight));
		Wardrobe->Dress(People[Slot], Group[Slot], true);
	}
}

FLinearColor UDiceWardrobe::TopColour(const FRolledSurvivor& Who)
{
	return ClothTones[Who.TopColour];
}

FString UDiceWardrobe::Describe(const FRolledSurvivor& Who)
{
	static const TCHAR* const Hair[Dice::HairColours] = { TEXT("Black"), TEXT("Dark brown"), TEXT("Brown"), TEXT("Auburn"),
		TEXT("Ginger"), TEXT("Dark blonde"), TEXT("Blonde"), TEXT("Grey") };
	static const TCHAR* const Colour[Dice::ClothColours] = { TEXT("charcoal"), TEXT("olive"), TEXT("blue"), TEXT("rust"), TEXT("sand"),
		TEXT("white"), TEXT("burgundy"), TEXT("grey"), TEXT("teal"), TEXT("black") };
	static const TCHAR* const Top[Dice::Tops] = { TEXT("tee"), TEXT("shirt"), TEXT("long top"), TEXT("long jacket"), TEXT("short jacket") };
	return FString::Printf(TEXT("%s hair, %s %s"), Hair[Who.HairColour], Colour[Who.TopColour], Top[Who.Top]);
}

void UDiceWardrobe::Dress(AActor* Person, const FRolledSurvivor& Who, bool bCloseUp) const
{
	// Skin: the face's and the body's own materials, tinted alike, with the dirt over both.
	for (const TCHAR* Name : { TEXT("Body"), TEXT("Face") })
	{
		USkeletalMeshComponent* Mesh = Part(Person, Name);
		if (!Mesh)
		{
			continue;
		}
		for (int32 I = 0; I < Mesh->GetNumMaterials(); ++I)
		{
			const UMaterialInterface* Now = Mesh->GetMaterial(I);
			const FString Base = Now && Now->GetMaterial() ? Now->GetMaterial()->GetName() : FString();
			if (Base == TEXT("M_skin_unified_baked"))
			{
				Own(Mesh, I)->SetVectorParameterValue(TEXT("Basecolor Global Multiply Post-Bake"), SkinTones[Who.Skin]);
			}
			else if (Base == TEXT("M_eye_eyeball_unified"))
			{
				// Her eyes are built with the colour baked into a picture, so another colour is another picture.
				UMaterialInstanceDynamic* Eye = Own(Mesh, I);
				const int32 Side = Eye->Parent->GetName().Contains(TEXT("EyeL")) ? 0 : 1;
				UTexture* Iris = nullptr;
				if (Who.Eyes > 0)
				{
					Iris = IrisLooks[Side * (Dice::EyeColours - 1) + Who.Eyes - 1];
				}
				else
				{
					Eye->Parent->GetTextureParameterValue(FName(TEXT("Iris Basecolor Baked")), Iris);
				}
				if (Iris)
				{
					Eye->SetTextureParameterValue(TEXT("Iris Basecolor Baked"), Iris);
				}
			}
		}
		// The dirt lies on the skin alone: not on eyes, teeth or lashes.
		UMaterialInstanceDynamic* Grime = Who.Dirt > 0.01f ? UMaterialInstanceDynamic::Create(DirtLayer, Mesh) : nullptr;
		if (Grime)
		{
			Grime->SetScalarParameterValue(TEXT("Dirt"), Who.Dirt);
		}
		for (int32 I = 0; I < Mesh->GetNumMaterials(); ++I)
		{
			const UMaterialInterface* Now = Mesh->GetMaterial(I);
			if (Now && Now->GetMaterial() && Now->GetMaterial()->GetName() == TEXT("M_skin_unified_baked"))
			{
				Mesh->SetOverlayMaterial(Grime, true, I);
			}
		}
	}

	// Hair: the style, then its colour, and the brows with it.
	const FHairTone& Tone = HairTones[Who.HairColour];
	TInlineComponentArray<UGroomComponent*> Hairs(Person);
	for (UGroomComponent* Hair : Hairs)
	{
		if (!bCloseUp)
		{
			Speed::StreetHair(*Hair); // lashes too: they have no flat version and are not drawn from there
		}
		const bool bHead = Hair->GetName() == TEXT("Hair");
		if (!bHead && Hair->GetName() != TEXT("Eyebrows"))
		{
			continue;
		}
		if (bHead && Grooms[Who.Hair] && Bindings[Who.Hair] && Hair->GroomAsset != Grooms[Who.Hair])
		{
			Hair->EmptyOverrideMaterials();
			Hair->SetGroomAsset(Grooms[Who.Hair], Bindings[Who.Hair]);
			Hair->SetForcedLOD(bCloseUp ? 0 : -1); // in the street her hair thins with distance
		}
		const TArray<FName> Slots = Hair->GetMaterialSlotNames();
		for (int32 I = 0; I < Hair->GetNumMaterials(); ++I)
		{
			// Her strand material goes on strands only: the flat strips and the far-off shell have their own.
			const FString Slot = Slots.IsValidIndex(I) ? Slots[I].ToString() : FString();
			const bool bStrands = !Slot.Contains(TEXT("Cards")) && !Slot.Contains(TEXT("Helmet"));
			if (bHead && bStrands && HairLook && !Cast<UMaterialInstanceDynamic>(Hair->GetMaterial(I)))
			{
				Hair->SetMaterial(I, HairLook);
			}
			if (UMaterialInstanceDynamic* Strands = Own(Hair, I))
			{
				Strands->SetScalarParameterValue(TEXT("hairMelanin"), Tone.Melanin);
				Strands->SetScalarParameterValue(TEXT("hairRedness"), Tone.Redness);
				Strands->SetScalarParameterValue(TEXT("WhiteAmount"), Tone.White);
			}
		}
	}

	Wear(Person, TEXT("Top"), Clothes[Who.Top], ClothTones[Who.TopColour]);
	Wear(Person, TEXT("Bottom"), Clothes[Dice::Tops + Who.Bottom], ClothTones[BottomTones[Who.BottomColour]]);
	Wear(Person, TEXT("Boots"), Clothes[Dice::Tops + Dice::Bottoms], BootTones[Who.BootColour]);
}
