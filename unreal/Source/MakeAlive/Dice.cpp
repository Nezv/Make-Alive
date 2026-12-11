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
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "GroomComponent.h"
#include "Data/MADataRegistry.h"
#include "Data/MAFabricData.h"
#include "Data/MASurvivorData.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/PackageName.h"
#include "Speed.h"

DEFINE_LOG_CATEGORY_STATIC(LogDice, Log, All);

namespace
{
	constexpr float Apart = 105.f, Away = 628.f;

	// Tops, then bottoms, then the boots: the names of /Game/Dice/Clothes/SK_<name>, the sewn garments. What a survivor can be (the
	// models, hair, skin and hair tones, stats and the first clothes' colours) is in the survivor preset assets (S123).
	const TCHAR* const Garments[] = { TEXT("tee"), TEXT("shirt"), TEXT("hoodie"), TEXT("jacket_work"), TEXT("jacket_leather"),
		TEXT("jeans"), TEXT("skirt"), TEXT("boots") };

	FLinearColor SkinToneOf(const UMASurvivorPresetData* Preset, int32 Idx)
	{
		return Preset && Preset->SkinTones.IsValidIndex(Idx) ? Preset->SkinTones[Idx] : FLinearColor::White;
	}

	FLinearColor ClothToneOf(const UMASurvivorPresetData* Preset, int32 Idx)
	{
		return Preset && Preset->Wave1ClothTones.IsValidIndex(Idx) ? Preset->Wave1ClothTones[Idx] : FLinearColor::Gray;
	}

	/** Bottoms and skirts keep to the quieter of the cloth tones: BottomColour picks among those. */
	FLinearColor BottomToneOf(const UMASurvivorPresetData* Preset, int32 Idx)
	{
		return Preset && Preset->Wave1BottomToneIndices.IsValidIndex(Idx) ? ClothToneOf(Preset, Preset->Wave1BottomToneIndices[Idx]) : FLinearColor::Gray;
	}

	FLinearColor BootToneOf(const UMASurvivorPresetData* Preset, int32 Idx)
	{
		return Preset && Preset->Wave1BootTones.IsValidIndex(Idx) ? Preset->Wave1BootTones[Idx] : FLinearColor::Gray;
	}

	UMaterialInstanceDynamic* Own(UMeshComponent* Mesh, int32 Slot)
	{
		return Mesh->CreateAndSetMaterialInstanceDynamic(Slot);
	}
}

bool Dice::HasMen()
{
	// Cached only once true: before the data assets are loaded a false must not stick.
	static bool bThere = false;
	if (bThere)
	{
		return true;
	}
	bool bFound;
	if (const UMASurvivorPresetData* Male = MAData::FindSurvivorPreset(true))
	{
		bFound = !Male->CharacterClass.IsNull()
			&& FPackageName::DoesPackageExist(Male->CharacterClass.ToSoftObjectPath().GetLongPackageName())
			&& FPackageName::DoesPackageExist(TEXT("/Game/Dice/Male/Clothes/SK_tee"));
	}
	else
	{
		bFound = FPackageName::DoesPackageExist(TEXT("/Game/Characters/Hero/MetaHumans/MHC_HeroMale/BP_MHC_HeroMale"))
			&& FPackageName::DoesPackageExist(TEXT("/Game/Dice/Male/Clothes/SK_tee"));
	}
	bThere = bFound;
	return bFound;
}

float UDiceWardrobe::BuiltHeightOf(const FRolledSurvivor& Who)
{
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(Who.bMale);
	return Preset ? Preset->BuiltHeightCm : (Who.bMale ? BuiltHeightMan : BuiltHeight);
}

TArray<FRolledSurvivor> Dice::RollGroup(int32 Seed)
{
	FRandomStream Random(Seed);
	FRandomStream Dyes(Seed * 7919 + 17); // wave 2's own, so that a seed rolls the same people and wave 1 clothes as before
	const UMASurvivorPresetData* FemalePreset = MAData::FindSurvivorPreset(false);
	const UMASurvivorPresetData* MalePreset = MAData::FindSurvivorPreset(true);
	TArray<FRolledSurvivor> Group;
	for (int32 I = 0; I < 3; ++I)
	{
		FRolledSurvivor One;
		One.bMale = Random.RandRange(0, 1) == 1 && HasMen(); // women and men alike (S117)
		const UMASurvivorPresetData* Preset = One.bMale && MalePreset ? MalePreset : FemalePreset;
		One.Height = Preset ? Random.FRandRange(Preset->MinHeightCm, Preset->MaxHeightCm)
			: (One.bMale ? Random.FRandRange(ShortestMan, TallestMan) : Random.FRandRange(Shortest, Tallest));
		const int32 BeardCount = Preset ? Preset->BeardGrooms.Num() : 0; // Beard 0 is clean-shaven, 1 to BeardCount the grooms
		One.Beard = One.bMale && BeardCount > 0 && Random.FRand() < Preset->BeardChance ? Random.RandRange(1, BeardCount) : 0;
		const int32 SkinCount = Preset && Preset->SkinTones.Num() > 0 ? Preset->SkinTones.Num() : Skins;
		One.Skin = Random.RandRange(0, SkinCount - 1);
		One.Dirt = FMath::Max(0.f, Random.FRandRange(-0.3f, 0.9f));
		One.Eyes = Random.RandRange(0, EyeColours - 1);
		const int32 HairCount = Preset && Preset->HairGrooms.Num() > 0 ? Preset->HairGrooms.Num() : Hairs;
		One.Hair = Random.RandRange(0, HairCount - 1);
		One.HairColour = Preset ? Preset->RollHairToneIndex(Random) : 0; // dark is common, white rare: the weights are the preset's
		One.Top = Random.RandRange(0, Tops - 1);
		const int32 ClothCount = Preset && Preset->Wave1ClothTones.Num() > 0 ? Preset->Wave1ClothTones.Num() : ClothColours;
		One.TopColour = Random.RandRange(0, ClothCount - 1);
		One.Bottom = (Preset ? Random.FRand() < Preset->SkirtChance : (!One.bMale && Random.RandRange(0, 9) >= 8)) ? 1 : 0; // mostly trousers; a skirt is hers
		const int32 BottomToneCount = Preset && Preset->Wave1BottomToneIndices.Num() > 0 ? Preset->Wave1BottomToneIndices.Num() : 1;
		One.BottomColour = Random.RandRange(0, BottomToneCount - 1);
		const int32 BootCount = Preset && Preset->Wave1BootTones.Num() > 0 ? Preset->Wave1BootTones.Num() : BootColours;
		One.BootColour = Random.RandRange(0, BootCount - 1);
		One.ClothTop2 = Fabric::Roll(One.Top <= Fabric::Shirt ? Fabric::Polo : One.Top, Dyes); // wave 2: no jacket, a polo (SPECS 5.25)
		One.ClothBottom2 = Fabric::Roll(Fabric::Jeans + One.Bottom, Dyes);
		One.ClothBoots2 = Fabric::Roll(Fabric::Boots, Dyes);
		One.Age = Preset ? Random.RandRange(Preset->MinAge, FMath::Max(Preset->MinAge, Preset->MaxAge)) : Random.RandRange(18, 45); // the one face there is stays young
		One.Cardio = Preset ? Preset->RollSkillStars(Random, Preset->MinCardio, Preset->MaxCardio) : 1;
		One.Wits = Preset ? Preset->RollSkillStars(Random, Preset->MinWits, Preset->MaxWits) : 1;
		One.Fighting = Preset ? Preset->RollSkillStars(Random, Preset->MinFighting, Preset->MaxFighting) : 1;
		One.Shooting = Preset ? Preset->RollSkillStars(Random, Preset->MinShooting, Preset->MaxShooting) : 1;
		static const int32 UnderOf[] = { Fabric::Tee, Fabric::Henley, Fabric::Shirt };
		One.Under = Dyes.RandRange(0, UE_ARRAY_COUNT(UnderOf) - 1); // from the dyes' stream: the rest of a seed's roll stays as it was
		One.UnderLook = Fabric::Roll(UnderOf[One.Under], Dyes);
		Group.Add(One);
	}
	return Group;
}

bool UDiceWardrobe::LoadKit(bool bMale)
{
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(bMale);
	if (!Preset)
	{
		UE_LOG(LogDice, Warning, TEXT("DICE no survivor preset for %s"), bMale ? TEXT("men") : TEXT("women"));
		return false;
	}
	FDiceKit Kit;
	const FString Folder = bMale ? TEXT("/Game/Dice/Male") : TEXT("/Game/Dice");
	Kit.Who = Preset->CharacterClass.LoadSynchronous();
	Kit.Shape = Preset->BodyMesh.LoadSynchronous();
	if (!Kit.Who || !Kit.Shape)
	{
		return false;
	}
	// The order of the preset's HairGrooms is the order of Hair; the first is the one the person was built with.
	for (int32 I = 0; I < Preset->HairGrooms.Num(); ++I)
	{
		Kit.Grooms.Add(Preset->HairGrooms[I].LoadSynchronous());
		Kit.Bindings.Add(Preset->HairBindings.IsValidIndex(I) ? Preset->HairBindings[I].LoadSynchronous() : nullptr);
	}
	if (bMale)
	{
		Kit.BeardGrooms.Add(nullptr); // 0: none
		Kit.BeardBindings.Add(nullptr);
		for (int32 I = 0; I < Preset->BeardGrooms.Num(); ++I)
		{
			Kit.BeardGrooms.Add(Preset->BeardGrooms[I].LoadSynchronous());
			Kit.BeardBindings.Add(Preset->BeardBindings.IsValidIndex(I) ? Preset->BeardBindings[I].LoadSynchronous() : nullptr);
		}
	}
	for (const TCHAR* Name : Garments)
	{
		Kit.Clothes.Add(LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Clothes/SK_%s.SK_%s"), *Folder, Name, Name)));
	}
	Kit.Jeans2 = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Clothes/SK_jeans2.SK_jeans2"), *Folder)); // may be missing: wave 1 never asks
	for (const TCHAR* Name : { TEXT("tee2"), TEXT("henley2"), TEXT("flannel2"), TEXT("polo2") })
	{
		Kit.Tops2.Add(LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Clothes/SK_%s.SK_%s"), *Folder, Name, Name)));
	}
	for (const TCHAR* Name : { TEXT("hoodie_j2"), TEXT("jacket_work_j2"), TEXT("jacket_leather_j2") }) // tops 2 to 4
	{
		Kit.OverJeans2.Add(LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Clothes/SK_%s.SK_%s"), *Folder, Name, Name)));
	}
	for (const TCHAR* Name : { TEXT("tee2_u"), TEXT("henley2_u"), TEXT("flannel2_u") })
	{
		Kit.Under2.Add(LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Clothes/SK_%s.SK_%s"), *Folder, Name, Name)));
	}
	Kit.HairLook = Preset->HairMaterial.LoadSynchronous();
	Kits.Add(Kit);
	return true;
}

bool UDiceWardrobe::Load()
{
	DirtLayer = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Dice/M_Dirt.M_Dirt"));
	if (!DirtLayer || !LoadKit(false))
	{
		UE_LOG(LogDice, Warning, TEXT("DICE no models: she or /Game/Dice (%d) is not in this build"), DirtLayer != nullptr);
		return false;
	}
	if (Dice::HasMen() && !LoadKit(true))
	{
		UE_LOG(LogDice, Warning, TEXT("DICE his model did not load: the women only"));
	}
	// S118's fabrics, shared by both: without them (no -Dice since) wave 2 falls back to wave 1.
	for (int32 F = 0; F < Fabric::Count; ++F)
	{
		const UMAFabricData* FData = Fabric::DataForFabric(F);
		UMaterialInterface* Material = FData && !FData->BaseMaterial.IsNull() ? FData->BaseMaterial.LoadSynchronous() : nullptr;
		if (!Material)
		{
			UE_LOG(LogDice, Warning, TEXT("DICE fabric %s has no data asset or base material: /Game/Dice/Fabric stands in"), Fabric::Name(F));
			Material = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Dice/Fabric/MI_G_%s.MI_G_%s"), Fabric::Name(F), Fabric::Name(F)));
		}
		Fabrics.Add(Material);
	}
	// The eye colours other than her own, as dress.py makes them: left's, then right's. His are the same pattern and colour.
	for (const TCHAR* Side : { TEXT("L"), TEXT("R") })
	{
		for (int32 Colour = 1; Colour < Dice::EyeColours; ++Colour)
		{
			IrisLooks.Add(LoadObject<UTexture>(nullptr, *FString::Printf(TEXT("/Game/Dice/Eyes/T_Iris%s_%d.T_Iris%s_%d"), Side, Colour, Side, Colour)));
		}
	}
	return true;
}

AActor* UDiceWardrobe::Spawn(UWorld& World, const FTransform& At, bool bMale) const
{
	FActorSpawnParameters How;
	How.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return World.SpawnActor<AActor>(Kit(bMale).Who, At, How);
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
		People.Add(nullptr);
		Men.Add(false);
		if (!Place(Slot, false))
		{
			return false;
		}
	}
	return true;
}

AActor* ADiceStage::Place(int32 Slot, bool bMale)
{
	if (People[Slot])
	{
		People[Slot]->Destroy();
	}
	// The camera looks down -X, so +Y is its left. They face +Y as built: turned to face the camera.
	AActor* Person = Wardrobe->Spawn(*GetWorld(), FTransform(FRotator(0, -90, 0), FVector(0, (1 - Slot) * Apart, 0)), bMale);
	People[Slot] = Person;
	Men[Slot] = bMale;
	if (!Person)
	{
		return nullptr;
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
	return Person;
}

void ADiceStage::Swatch(int32 Which)
{
	for (AActor* One : People)
	{
		if (One)
		{
			One->SetActorHiddenInGame(Which >= 0);
		}
	}
	if (Patch)
	{
		Patch->SetActorHiddenInGame(Which < 0);
	}
	if (Which < 0 || !Wardrobe || !View)
	{
		return;
	}
	if (!Patch)
	{
		// A metre of plane, whose UV runs 0 to 1 over it: a metre, as the garments' flat pattern is (M_Garment).
		AStaticMeshActor* Sheet = GetWorld()->SpawnActor<AStaticMeshActor>(FVector(0, 0, 112), FRotator(-90, 0, 0));
		Sheet->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
		Sheet->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
		Sheet->GetStaticMeshComponent()->SetCastShadow(false);
		Patch = Sheet;
	}
	if (UMaterialInstanceDynamic* Look = Wardrobe->Swatched(this, Fabric::Swatch(Which, 0)))
	{
		Cast<AStaticMeshActor>(Patch)->GetStaticMeshComponent()->SetMaterial(0, Look);
	}
	View->SetActorLocationAndRotation(FVector(60, 0, 112), FRotator(0, 180, 0));
	View->GetCameraComponent()->SetFieldOfView(40.f);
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
		const float Tall = Shown.IsValidIndex(Who) ? Shown[Who].Height : 170.f; // the eyes are higher on a tall man
		View->SetActorLocationAndRotation(FVector(190, (1 - Who) * Apart, 155 + (Tall - 170.f) * 0.92f), FRotator(0, 180, 0));
		View->GetCameraComponent()->SetFieldOfView(20.f);
	}
}

void ADiceStage::JeansView(int32 Which)
{
	for (int32 Slot = 0; Slot < People.Num(); ++Slot)
	{
		if (People[Slot])
		{
			People[Slot]->SetActorHiddenInGame(Slot != 1);
		}
	}
	AActor* One = People.IsValidIndex(1) ? People[1] : nullptr;
	if (!One || !View || Which < 0 || Which > 9)
	{
		return;
	}
	const float K = (Shown.IsValidIndex(1) ? Shown[1].Height : 170.f) / 170.f;
	// The person turns (the lights stay where they are); the camera stays on the +X side looking down -X.
	struct FView { float Yaw, Lateral, Up, Away, Fov; };
	static const FView Views[10] = {
		{ -90.f, 0.f, 63.f, 360.f, 38.f },   // front
		{ 180.f, 0.f, 63.f, 360.f, 38.f },   // side
		{ 90.f, 0.f, 63.f, 360.f, 38.f },    // back
		{ -135.f, 0.f, 63.f, 360.f, 38.f },  // three quarters
		{ -90.f, -12.f, 101.f, 85.f, 32.f }, // the front pocket and the waistband
		{ -90.f, 0.f, 95.f, 85.f, 32.f },    // the fly
		{ 90.f, 9.f, 88.f, 85.f, 32.f },     // a back pocket
		{ -90.f, -9.f, 15.f, 80.f, 34.f },   // the hem
		{ 90.f, 0.f, 47.f, 95.f, 34.f },     // behind the knees
		{ 180.f, 0.f, 47.f, 95.f, 34.f } };  // the knee from the side
	const FView& V = Views[Which];
	for (const TCHAR* Slot : { TEXT("Top"), TEXT("Under") }) // the jeans alone: a top would hide the waistband and the pockets
	{
		if (USkeletalMeshComponent* Top = UDiceWardrobe::Part(One, Slot))
		{
			Top->SetHiddenInGame(true);
		}
	}
	One->SetActorRotation(FRotator(0, V.Yaw, 0));
	const float Lift = Shown.IsValidIndex(1) && Shown[1].bMale && Which >= 4 && Which <= 6 ? -8.f : 0.f; // his waistband sits 8 cm lower than hers (jeans2.json)
	View->SetActorLocationAndRotation(FVector(V.Away, V.Lateral * K, (V.Up + Lift) * K), FRotator(0, 180, 0));
	View->GetCameraComponent()->SetFieldOfView(V.Fov);
}

void ADiceStage::TopsView(int32 Which)
{
	for (int32 Slot = 0; Slot < People.Num(); ++Slot)
	{
		if (People[Slot])
		{
			People[Slot]->SetActorHiddenInGame(Slot != 1);
		}
	}
	AActor* One = People.IsValidIndex(1) ? People[1] : nullptr;
	if (!One || !View || Which < 0 || Which > 7)
	{
		return;
	}
	const float K = (Shown.IsValidIndex(1) ? Shown[1].Height : 170.f) / 170.f;
	struct FView { float Yaw, Lateral, Up, Away, Fov; };
	static const FView Views[8] = {
		{ -90.f, 0.f, 118.f, 230.f, 34.f },  // front
		{ -135.f, 0.f, 118.f, 230.f, 34.f }, // three quarters
		{ 90.f, 0.f, 118.f, 230.f, 34.f },   // back
		{ -120.f, 0.f, 138.f, 62.f, 30.f },  // the collar, from a little to the side (tops v3: 146 up framed the bare neck)
		{ -90.f, 0.f, 118.f, 90.f, 36.f },   // the placket and the chest
		{ -90.f, -22.f, 82.f, 80.f, 32.f },  // the cuff
		{ -90.f, 0.f, 98.f, 90.f, 36.f },    // the hem
		{ 90.f, 0.f, 138.f, 85.f, 34.f } }; // the back of the shoulders
	const FView& V = Views[Which];
	One->SetActorRotation(FRotator(0, V.Yaw, 0));
	View->SetActorLocationAndRotation(FVector(V.Away, V.Lateral * K, V.Up * K), FRotator(0, 180, 0));
	View->GetCameraComponent()->SetFieldOfView(V.Fov);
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

void UDiceWardrobe::Wear(AActor* Person, const TCHAR* Slot, USkeletalMesh* Mesh, const FLinearColor& Colour, const Fabric::FRolled& Look, bool bBoots) const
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
	Cloth->EmptyOverrideMaterials(); // from the mesh's own material, whichever wave this survivor wore before
	if (Cloth->GetSkeletalMeshAsset() != Mesh)
	{
		Cloth->SetSkeletalMesh(Mesh);
		Cloth->SetLeaderPoseComponent(Body, true);
	}
	const bool bFabric = Fabric::Wave() == 2 && Fabrics.IsValidIndex(Look.Fabric) && Fabrics[Look.Fabric];
	const UMAFabricData* FData = !Look.AssetId.IsNone() ? MAData::FindFabric(Look.AssetId) : Fabric::DataForFabric(Look.Fabric);
	const float TileScale = FData ? FData->TilesPerMScale : (bBoots ? 0.3f : 1.f);
	for (int32 I = 0; Mesh && I < Cloth->GetNumMaterials(); ++I)
	{
		if (bFabric)
		{
			// S118: the fabric's instance, in this garment's dyes, with the folds the garment already has (wave 1's own Normal).
			UTexture* Folds = nullptr;
			UTexture* Stitches = nullptr; // wave 2's own meshes: their seams, stitches and pockets (the detail map)
			if (const UMaterialInterface* Now = Cloth->GetMaterial(I))
			{
				if (Now->GetName() == TEXT("M_Hardware")) // rivets and buttons: plain steel, no dye
				{
					continue;
				}
				if (!Now->GetTextureParameterValue(FName(TEXT("FoldNormal")), Folds) || !Folds)
				{
					Now->GetTextureParameterValue(FName(TEXT("Normal")), Folds);
				}
				Now->GetTextureParameterValue(FName(TEXT("DetailMap")), Stitches);
			}
			UMaterialInstanceDynamic* Made = UMaterialInstanceDynamic::Create(Fabrics[Look.Fabric], Cloth);
			Cloth->SetMaterial(I, Made);
			Made->SetVectorParameterValue(TEXT("Colour"), Look.A);
			Made->SetVectorParameterValue(TEXT("Colour2"), Look.B);
			Made->SetVectorParameterValue(TEXT("Colour3"), Look.C);
			// Only jeans and boots are stitched in tan, the material's own thread: a shirt is sewn in its cloth's colour (the fabric asset's bMatchThreadToCloth).
			if (FData && FData->bMatchThreadToCloth)
			{
				Made->SetVectorParameterValue(TEXT("Thread"), Look.A * 0.72f);
			}
			if (Folds)
			{
				Made->SetTextureParameterValue(TEXT("FoldNormal"), Folds);
			}
			if (Stitches)
			{
				Made->SetTextureParameterValue(TEXT("DetailMap"), Stitches);
			}
			if (!FMath::IsNearlyEqual(TileScale, 1.f)) // the boots' flat pattern is the whole boot, not metres: a tile a hand across
			{
				float Per = 10.f;
				Fabrics[Look.Fabric]->GetScalarParameterValue(FName(TEXT("TilesPerM")), Per);
				Made->SetScalarParameterValue(TEXT("TilesPerM"), Per * TileScale);
			}
		}
		else if (UMaterialInstanceDynamic* Own_ = Own(Cloth, I))
		{
			Own_->SetVectorParameterValue(TEXT("Colour"), Colour);
		}
	}
}

UMaterialInstanceDynamic* UDiceWardrobe::Swatched(UObject* Outer, const Fabric::FRolled& Look) const
{
	if (!Fabrics.IsValidIndex(Look.Fabric) || !Fabrics[Look.Fabric])
	{
		return nullptr;
	}
	UMaterialInstanceDynamic* Made = UMaterialInstanceDynamic::Create(Fabrics[Look.Fabric], Outer);
	Made->SetVectorParameterValue(TEXT("Colour"), Look.A);
	Made->SetVectorParameterValue(TEXT("Colour2"), Look.B);
	Made->SetVectorParameterValue(TEXT("Colour3"), Look.C);
	return Made;
}

void ADiceStage::Show(const TArray<FRolledSurvivor>& Group)
{
	Shown = Group;
	for (int32 Slot = 0; Slot < People.Num() && Slot < Group.Num(); ++Slot)
	{
		if (Men[Slot] != Group[Slot].bMale && !Place(Slot, Group[Slot].bMale))
		{
			continue;
		}
		People[Slot]->SetActorScale3D(FVector(Group[Slot].Height / UDiceWardrobe::BuiltHeightOf(Group[Slot])));
		Wardrobe->Dress(People[Slot], Group[Slot], true);
	}
}

FLinearColor UDiceWardrobe::TopColour(const FRolledSurvivor& Who)
{
	return ClothToneOf(MAData::FindSurvivorPreset(Who.bMale), Who.TopColour);
}

FString UDiceWardrobe::Describe(const FRolledSurvivor& Who)
{
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(Who.bMale);
	const FString Hair = Preset && Preset->HairTones.IsValidIndex(Who.HairColour) ? Preset->HairTones[Who.HairColour].Name.ToString() : FString(TEXT("Dark"));
	static const TCHAR* const Colour[Dice::ClothColours] = { TEXT("charcoal"), TEXT("olive"), TEXT("blue"), TEXT("rust"), TEXT("sand"),
		TEXT("white"), TEXT("burgundy"), TEXT("grey"), TEXT("teal"), TEXT("black") };
	static const TCHAR* const Top[Dice::Tops] = { TEXT("tee"), TEXT("shirt"), TEXT("long top"), TEXT("long jacket"), TEXT("short jacket") };
	if (Fabric::Wave() == 2 && Who.ClothTop2.Fabric >= 0)
	{
		return FString::Printf(TEXT("%s hair%s, %s %s"), *Hair, Who.Beard > 0 ? TEXT(" and beard") : TEXT(""), *Who.ClothTop2.Word,
			Who.Top <= Fabric::Shirt ? TEXT("polo shirt") : Top[FMath::Clamp(Who.Top, 0, Dice::Tops - 1)]);
	}
	return FString::Printf(TEXT("%s hair%s, %s %s"), *Hair, Who.Beard > 0 ? TEXT(" and beard") : TEXT(""),
		Colour[FMath::Clamp(Who.TopColour, 0, Dice::ClothColours - 1)], Top[FMath::Clamp(Who.Top, 0, Dice::Tops - 1)]);
}

void UDiceWardrobe::Dress(AActor* Person, const FRolledSurvivor& Who, bool bCloseUp) const
{
	const FDiceKit& Kit = this->Kit(Who.bMale);
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(Who.bMale);
	const FLinearColor SkinTone = SkinToneOf(Preset, Who.Skin);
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
				Own(Mesh, I)->SetVectorParameterValue(TEXT("Basecolor Global Multiply Post-Bake"), SkinTone);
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
	const FMASurvivorHairTone Tone = Preset && Preset->HairTones.IsValidIndex(Who.HairColour) ? Preset->HairTones[Who.HairColour] : FMASurvivorHairTone();
	if (Who.bMale)
	{
		// His beard is a groom of its own on his head, made when the first bearded man is dressed and hidden on a clean-shaven one.
		TInlineComponentArray<UGroomComponent*> Grooms(Person);
		UGroomComponent* Scalp = nullptr;
		UGroomComponent* Chin = nullptr;
		for (UGroomComponent* One : Grooms)
		{
			if (One->GetName() == TEXT("Hair"))
			{
				Scalp = One;
			}
			else if (One->GetName() == TEXT("Beard"))
			{
				Chin = One;
			}
		}
		const bool bWants = Kit.BeardGrooms.IsValidIndex(Who.Beard) && Kit.BeardGrooms[Who.Beard] && Kit.BeardBindings[Who.Beard];
		if (bWants && !Chin && Scalp)
		{
			Chin = NewObject<UGroomComponent>(Person, TEXT("Beard"));
			Chin->SetupAttachment(Scalp->GetAttachParent(), Scalp->GetAttachSocketName());
			Chin->RegisterComponent();
		}
		if (Chin)
		{
			Chin->SetVisibility(bWants);
			if (bWants && Chin->GroomAsset != Kit.BeardGrooms[Who.Beard])
			{
				Chin->EmptyOverrideMaterials();
				Chin->SetGroomAsset(Kit.BeardGrooms[Who.Beard], Kit.BeardBindings[Who.Beard]);
				Chin->SetForcedLOD(bCloseUp ? 0 : -1);
			}
		}
	}
	TInlineComponentArray<UGroomComponent*> Hairs(Person);
	for (UGroomComponent* Hair : Hairs)
	{
		if (!bCloseUp)
		{
			Speed::StreetHair(*Hair); // lashes too: they have no flat version and are not drawn from there
		}
		const bool bHead = Hair->GetName() == TEXT("Hair");
		if (!bHead && Hair->GetName() != TEXT("Eyebrows") && Hair->GetName() != TEXT("Beard"))
		{
			continue;
		}
		if (bHead && Kit.Grooms.IsValidIndex(Who.Hair) && Kit.Bindings.IsValidIndex(Who.Hair) && Kit.Grooms[Who.Hair] && Kit.Bindings[Who.Hair]
			&& Hair->GroomAsset != Kit.Grooms[Who.Hair])
		{
			Hair->EmptyOverrideMaterials();
			Hair->SetGroomAsset(Kit.Grooms[Who.Hair], Kit.Bindings[Who.Hair]);
			Hair->SetForcedLOD(bCloseUp ? 0 : -1); // in the street her hair thins with distance
		}
		const TArray<FName> Slots = Hair->GetMaterialSlotNames();
		for (int32 I = 0; I < Hair->GetNumMaterials(); ++I)
		{
			// Her strand material goes on strands only: the flat strips and the far-off shell have their own.
			const FString Slot = Slots.IsValidIndex(I) ? Slots[I].ToString() : FString();
			const bool bStrands = !Slot.Contains(TEXT("Cards")) && !Slot.Contains(TEXT("Helmet"));
			if (bHead && bStrands && Kit.HairLook && !Cast<UMaterialInstanceDynamic>(Hair->GetMaterial(I)))
			{
				Hair->SetMaterial(I, Kit.HairLook);
			}
			if (UMaterialInstanceDynamic* Strands = Own(Hair, I))
			{
				Strands->SetScalarParameterValue(TEXT("hairMelanin"), Tone.Melanin);
				Strands->SetScalarParameterValue(TEXT("hairRedness"), Tone.Redness);
				Strands->SetScalarParameterValue(TEXT("WhiteAmount"), Tone.White);
			}
		}
	}

	USkeletalMesh* Top = Kit.Clothes[Who.Top];
	const bool bJeans2 = Fabric::Wave() == 2 && Who.Bottom == 0 && Kit.Jeans2;
	if (bJeans2 && Kit.OverJeans2.IsValidIndex(Who.Top - 2) && Kit.OverJeans2[Who.Top - 2])
	{
		Top = Kit.OverJeans2[Who.Top - 2];
	}
	if (Fabric::Wave() == 2) // S118 step 3: wave 2's inner tops, the other tops stay wave 1's until step 4
	{
		// A tee or a shirt worn by itself is a polo (SPECS 5.25); the tee, henley and flannel wait to go under a jacket.
		const int32 Inner = Who.Inner >= 0 ? Who.Inner : (Who.Top <= Fabric::Shirt ? 3 : -1);
		if (Kit.Tops2.IsValidIndex(Inner) && Kit.Tops2[Inner])
		{
			Top = Kit.Tops2[Inner];
		}
	}
	Wear(Person, TEXT("Top"), Top, ClothToneOf(Preset, Who.TopColour), Who.ClothTop2);
	// An open jacket has a shirt under it (SPECS 5.25): without one it hung over a bare chest.
	const bool bOpen = Fabric::Wave() == 2 && Who.Inner < 0 && (Who.Top == Fabric::WorkJacket || Who.Top == Fabric::LeatherJacket);
	Wear(Person, TEXT("Under"), bOpen && Kit.Under2.IsValidIndex(Who.Under) ? Kit.Under2[Who.Under].Get() : nullptr, ClothToneOf(Preset, 7), // wave 1's grey
		Who.UnderLook.Fabric >= 0 ? Who.UnderLook : Fabric::Swatch(Fabric::Jersey, 1));
	USkeletalMesh* Bottom = Kit.Clothes[Dice::Tops + Who.Bottom];
	if (bJeans2) // S118: wave 2's jeans, wave 1's stay as they are
	{
		Bottom = Kit.Jeans2;
	}
	Wear(Person, TEXT("Bottom"), Bottom, BottomToneOf(Preset, Who.BottomColour), Who.ClothBottom2);
	Wear(Person, TEXT("Boots"), Kit.Clothes[Dice::Tops + Dice::Bottoms], BootToneOf(Preset, Who.BootColour), Who.ClothBoots2, true);
}
