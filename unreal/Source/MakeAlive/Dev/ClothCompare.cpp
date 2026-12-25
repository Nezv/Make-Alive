#include "Dev/ClothCompare.h"

#include "Animation/AnimInstance.h"
#include "Camera/CameraActor.h"
#include "ClothingSimulationInterface.h"
#include "Components/CapsuleComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Survivor/Creation/Dice.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UnrealClient.h"
#include "UObject/UnrealType.h"

#if WITH_EDITOR
#include "ClothLODData.h"
#include "ClothPhysicalMeshData.h"
#include "ClothingAsset.h"
#include "ClothingAssetFactory.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PointWeightMap.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshModel.h"
#include "SkeletalMeshTypes.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogCloth, Log, All);

namespace
{
	const TCHAR* Names[3] = { TEXT("1   AS-IS: on the bones, as all clothes are now"), TEXT("2   NeDO"), TEXT("3   CHAOS CLOTH") };
	constexpr float EachFor = 25.f; // seconds before it moves on by itself
	constexpr float Pace = 140.f;

	// The walk: straights, wide and tight turns, and twice a stop with a start from standing.
	struct FLeg { float X, Y, Stop; };
	const FLeg Path[] = { { 700, 0, 0 }, { 900, 250, 0 }, { 700, 500, 3 }, { 0, 500, 0 }, { -250, 350, 0 }, { -100, 150, 0 }, { -300, 0, 0 }, { 0, 0, 3 } };

	/** The mannequin's own walking, on her body. It holds each foot on the mannequin's helper bones, which a MetaHuman body
	 *  has not, so that holding is turned off (as Group.cpp does in the street). */
	void Walks(USkeletalMeshComponent* Mesh, USkeletalMesh* Body)
	{
		Mesh->SetSkeletalMesh(Body);
		Mesh->SetHiddenInGame(true);
		Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		if (UClass* Moves = LoadClass<UAnimInstance>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed.ABP_Unarmed_C")))
		{
			Mesh->SetAnimInstanceClass(Moves);
		}
		UAnimInstance* Anim = Mesh->GetAnimInstance();
		if (!Anim || Mesh->GetBoneIndex(TEXT("ik_foot_l")) != INDEX_NONE)
		{
			return;
		}
		for (TFieldIterator<FStructProperty> Node(Anim->GetClass()); Node; ++Node)
		{
			if (Node->Struct->GetName() == TEXT("AnimNode_ControlRig"))
			{
				if (const FFloatProperty* Alpha = CastField<FFloatProperty>(Node->Struct->FindPropertyByName(TEXT("Alpha"))))
				{
					Alpha->SetPropertyValue_InContainer(Node->ContainerPtrToValuePtr<void>(Anim), 0.f);
				}
			}
		}
	}
}

AClothCompareMode::AClothCompareMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = nullptr;
}

void AClothCompareMode::StartPlay()
{
	Super::StartPlay();
	for (const TCHAR* Command : { TEXT("t.MaxFPS 0"), TEXT("r.VSync 0") })
	{
		GEngine->Exec(GetWorld(), Command);
	}
	Ground();
	if (!Woman())
	{
		UE_LOG(LogCloth, Error, TEXT("CLOTH she is not in this build: tools\\unreal.ps1 -Hero, -Dice"));
		return;
	}
	View = GetWorld()->SpawnActor<ACameraActor>();
	if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
		Player->SetViewTarget(View);
		Player->SetInputMode(FInputModeGameOnly());
	}
	FParse::Value(FCommandLine::Get(), TEXT("MAClothTest="), TestFolder);
	Choose(0);
}

void AClothCompareMode::Ground()
{
	UWorld* World = GetWorld();
	if (UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")))
	{
		AStaticMeshActor* Floor = World->SpawnActor<AStaticMeshActor>(FVector(0, 0, -50), FRotator::ZeroRotator);
		Floor->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
		Floor->GetStaticMeshComponent()->SetStaticMesh(Cube);
		Floor->SetActorScale3D(FVector(200, 200, 1));
		if (UMaterialInterface* Plain = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")))
		{
			UMaterialInstanceDynamic* Grey = UMaterialInstanceDynamic::Create(Plain, Floor);
			Grey->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.16f, 0.16f, 0.16f));
			Floor->GetStaticMeshComponent()->SetMaterial(0, Grey);
		}
	}
	World->SpawnActor<ASkyAtmosphere>();
	ADirectionalLight* Sun = World->SpawnActor<ADirectionalLight>(FVector(0, 0, 500), FRotator(-42, 35, 0));
	Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
	Sun->GetLightComponent()->SetIntensity(6.f);
	if (UDirectionalLightComponent* Light = Cast<UDirectionalLightComponent>(Sun->GetLightComponent()))
	{
		Light->SetAtmosphereSunLight(true);
	}
	ASkyLight* Sky = World->SpawnActor<ASkyLight>(FVector(0, 0, 300), FRotator::ZeroRotator);
	Sky->GetLightComponent()->SetMobility(EComponentMobility::Movable);
	Sky->GetLightComponent()->SetRealTimeCaptureEnabled(true);
}

bool AClothCompareMode::Woman()
{
	if (IConsoleVariable* Clothes = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.Clothes")))
	{
		Clothes->Set(2);
	}
	Wardrobe = NewObject<UDiceWardrobe>(this);
	if (!Wardrobe->Load())
	{
		return false;
	}
	FRolledSurvivor Who; // a plain top and jeans under the coat, as in Nez's picture
	Who.Height = UDiceWardrobe::BuiltHeight;
	Who.Skin = 1;
	Who.Hair = 0;
	Who.HairColour = 1;
	// The newest clothes, as the game wears them: the tee under the coat, the polo when there is no coat (SPECS 5.25).
	USkeletalMesh* CoatMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Dice/Clothes/SK_coat2.SK_coat2"), nullptr, LOAD_Quiet | LOAD_NoWarn);
	Who.Inner = CoatMesh ? 0 : 3;
	Who.Bottom = 0;
	FRandomStream Dyes(11);
	Who.Cloth2At(0) = Fabric::Swatch(CoatMesh ? Fabric::Jersey : Fabric::Pique, CoatMesh ? 1 : 0);
	Who.Cloth2At(1) = Fabric::Swatch(Fabric::Denim, 2);
	Who.Cloth2At(2) = Fabric::Roll(Fabric::Boots, Dyes);

	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Carrier = GetWorld()->SpawnActor<ACharacter>(FVector(0, 0, 95), FRotator::ZeroRotator, Always);
	UCharacterMovementComponent* Movement = Carrier->GetCharacterMovement();
	Movement->bRunPhysicsWithNoController = true; // nobody drives her but this class
	Movement->bOrientRotationToMovement = true;
	Movement->RotationRate = FRotator(0, 200, 0);
	Movement->MaxWalkSpeed = Pace;
	Carrier->bUseControllerRotationYaw = false;
	Movement->SetMovementMode(MOVE_Walking); // nobody possesses her, so the engine never says she may walk
	USkeletalMeshComponent* Pose = Carrier->GetMesh();
	Pose->SetRelativeLocationAndRotation(FVector(0, 0, -Carrier->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()), FRotator(0, -90, 0));
	Walks(Pose, Wardrobe->BodyMesh());

	AActor* Person = Wardrobe->Spawn(*GetWorld(), Pose->GetComponentTransform(), false);
	if (!Person)
	{
		return false;
	}
	Wardrobe->Dress(Person, Who, true); // close up: her hair as strands
	Person->SetActorEnableCollision(false);
	Person->AttachToComponent(Pose, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	if (USkeletalMesh* Mesh = CoatMesh)
	{
		Coat = NewObject<USkeletalMeshComponent>(Person, TEXT("Coat"));
		Coat->SetupAttachment(UDiceWardrobe::Part(Person, TEXT("Body")));
		Coat->SetSkeletalMesh(Mesh);
		Coat->RegisterComponent();
	}
	else
	{
		UE_LOG(LogCloth, Warning, TEXT("CLOTH no coat yet (/Game/Dice/Clothes/SK_coat2): she walks without it"));
	}
	TInlineComponentArray<USkeletalMeshComponent*> Meshes(Person);
	for (USkeletalMeshComponent* Mesh : Meshes)
	{
		if (Mesh->GetSkeletalMeshAsset())
		{
			Mesh->SetLeaderPoseComponent(Pose, true);
		}
	}
	return true;
}

void AClothCompareMode::Choose(int32 Which)
{
	Engine = Which;
	Since = 0.f;
	if (Coat)
	{
		Coat->bDisableClothSimulation = Which != 2;
		Coat->ForceClothNextUpdateTeleportAndReset();
	}
}

void AClothCompareMode::Walk(float DeltaSeconds)
{
	if (Waiting > 0.f)
	{
		Waiting -= DeltaSeconds;
		return;
	}
	FVector Way = FVector(Path[Leg].X, Path[Leg].Y, 0) - Carrier->GetActorLocation();
	Way.Z = 0;
	if (Way.Size() < 60.f)
	{
		Waiting = Path[Leg].Stop;
		Leg = (Leg + 1) % UE_ARRAY_COUNT(Path);
		return;
	}
	Carrier->AddMovementInput(Way.GetSafeNormal());
}

void AClothCompareMode::Watch(APlayerController& Player, float DeltaSeconds)
{
	float X = 0.f, Y = 0.f;
	Player.GetInputMouseDelta(X, Y);
	Turn += X * 2.5f;
	Tilt = FMath::Clamp(Tilt + Y * 2.f, -40.f, 15.f);
	// Behind her, coming round slowly as she turns; the mouse goes round her from there.
	Behind = FMath::RInterpTo(FRotator(0, Behind, 0), FRotator(0, Carrier->GetActorRotation().Yaw, 0), DeltaSeconds, 1.2f).Yaw;
	const FRotator Look(Tilt, Behind + Turn, 0);
	View->SetActorLocationAndRotation(Carrier->GetActorLocation() - FVector(0, 0, 8) - Look.Vector() * 270.f, Look);
}

void AClothCompareMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Carrier || !View || !Player)
	{
		return;
	}
	const FKey Keys[3] = { EKeys::One, EKeys::Two, EKeys::Three };
	for (int32 I = 0; I < 3; ++I)
	{
		if (Player->WasInputKeyJustPressed(Keys[I]))
		{
			bChosen = true;
			Choose(I);
		}
	}
	if (Player->WasInputKeyJustPressed(EKeys::Escape))
	{
		UKismetSystemLibrary::QuitGame(this, Player, EQuitPreference::Quit, false);
	}
	Since += DeltaSeconds;
	if (!bChosen && Since > (TestFolder.IsEmpty() ? EachFor : 14.f))
	{
		Choose((Engine + 1) % 3);
	}
	Walk(DeltaSeconds);
	Watch(*Player, DeltaSeconds);
	if (!TestFolder.IsEmpty()) // a run by itself that shows it works: a picture every 7 s, then it quits
	{
		Alive += DeltaSeconds;
		if (Coat)
		{
			Coat->bWaitForParallelClothTask = true; // so the log below can read the cloth
		}
		if (Alive > 8.f + 7.f * Taken)
		{
			int32 Simulated = 0;
			double Height = 0;
			if (Coat && !Coat->bDisableClothSimulation)
			{
				for (const auto& Part : Coat->GetCurrentClothingData_GameThread())
				{
					for (const FVector3f& Point : Part.Value.Positions)
					{
						Height += Point.Z;
						++Simulated;
					}
				}
			}
			UE_LOG(LogCloth, Display, TEXT("CLOTH test: engine %d, %.0f cm/s, %d points simulated, mean height %.2f"), Engine + 1,
				Carrier->GetVelocity().Size2D(), Simulated, Simulated ? Height / Simulated : 0.0);
			FScreenshotRequest::RequestScreenshot(TestFolder / FString::Printf(TEXT("cloth_%d.png"), Taken++), true, false);
		}
		if (Taken > 6)
		{
			UKismetSystemLibrary::QuitGame(this, Player, EQuitPreference::Quit, false);
		}
	}

	const float Frame = static_cast<float>(FApp::GetDeltaTime());
	Smooth = FMath::Lerp(Smooth, Frame, 0.05f);
	const bool bRuns = Engine != 1 && Coat; // NeDO is not running, and without a coat there is nothing to compare
	if (bRuns && Since > 2.f)
	{
		Frames[Engine].Add(Frame);
	}
	FString Line = Names[Engine];
	if (!Coat)
	{
		Line += TEXT("      (no coat in this build yet)");
	}
	else if (Engine == 1)
	{
		Line += TEXT("      NOT RUNNING: its code needs Linux. This is the coat as in 1.");
	}
	const FString Speed = FString::Printf(TEXT("%.0f FPS     %.1f ms a frame          keys 1  2  3,  Esc quits"), 1.f / Smooth, 1000.f * Smooth);
	GEngine->AddOnScreenDebugMessage(2, 1.f, FColor::White, Speed, false, FVector2D(2.f, 2.f));
	GEngine->AddOnScreenDebugMessage(1, 1.f, FColor::Yellow, Line, false, FVector2D(3.f, 3.f));
}

void AClothCompareMode::EndPlay(const EEndPlayReason::Type Reason)
{
	for (int32 I = 0; I < 3; ++I)
	{
		TArray<float>& All = Frames[I];
		if (All.Num() < 100)
		{
			continue;
		}
		All.Sort(TGreater<float>()); // the slowest first
		double Sum = 0, Slow = 0;
		const int32 Worst = All.Num() / 100;
		for (int32 J = 0; J < All.Num(); ++J)
		{
			Sum += All[J];
			Slow += J < Worst ? All[J] : 0.f;
		}
		UE_LOG(LogCloth, Display, TEXT("CLOTH %s: %.1f FPS on average, %.1f in the slowest 1%% (%d frames)"),
			Names[I], All.Num() / Sum, Worst / Slow, All.Num());
	}
	Super::EndPlay(Reason);
}

bool UClothCompareLibrary::MakeCoatCloth(USkeletalMesh* Mesh, UPhysicsAsset* Body, float PinHeight, float FreeHeight, float HalfWidth, float Reach)
{
#if WITH_EDITOR
	if (!Mesh || !Body || PinHeight <= FreeHeight)
	{
		return false;
	}
	UClothingAssetFactory* Factory = NewObject<UClothingAssetFactory>();
	FSkeletalMeshClothBuildParams Params;
	Params.AssetName = TEXT("CoatCloth");
	Params.LodIndex = 0;
	Params.SourceSection = 0;
	Params.bRemoveFromMesh = false;
	Params.PhysicsAsset = Body;
	// One rebuild of the mesh, at the end of this block: a rebuild half way through drops the binding.
	TUniquePtr<FScopedSkeletalMeshPostEditChange> Rebuild = MakeUnique<FScopedSkeletalMeshPostEditChange>(Mesh);
	Mesh->Modify();
	UClothingAssetCommon* Cloth = Cast<UClothingAssetCommon>(Factory->CreateFromSkeletalMesh(Mesh, Params));
	if (!Cloth || Cloth->LodData.Num() == 0)
	{
		return false;
	}
	Cloth->PhysicsAsset = Body;
	FClothPhysicalMeshData& Points = Cloth->LodData[0].PhysicalMeshData;
	// How far each point may leave the bones, as a painted mask: the engine builds the cloth's own maps from these.
	FPointWeightMap& Free = Cloth->LodData[0].PointWeightMaps.AddDefaulted_GetRef();
	Free.Initialize(Points.Vertices.Num());
	Free.Name = TEXT("MaxDistance");
	Free.CurrentTarget = static_cast<uint8>(EWeightMapTargetCommon::MaxDistance);
	Free.bEnabled = true;
	int32 Moving = 0;
	for (int32 I = 0; I < Points.Vertices.Num(); ++I)
	{
		const FVector3f P(Points.Vertices[I]);
		const float Down = FMath::Clamp((PinHeight - P.Z) / (PinHeight - FreeHeight), 0.f, 1.f);
		Free.Values[I] = FMath::Abs(P.X) > HalfWidth ? 0.f : Reach * Down;
		Moving += Free.Values[I] > 0.1f;
	}
	Cloth->ApplyParameterMasks(true);
	Mesh->AddClothingAsset(Cloth);
	if (!Cloth->BindToSkeletalMesh(Mesh, 0, 0, 0))
	{
		return false;
	}
	// Written a second time into what the mesh is rebuilt from, as the editor's own panel does: else the rebuild drops it.
	FSkeletalMeshLODModel& Model = Mesh->GetImportedModel()->LODModels[0];
	const FSkelMeshSection& Section = Model.Sections[0];
	FSkelMeshSourceSectionUserData& Kept = Model.UserSectionsData.FindOrAdd(Section.OriginalDataSectionIndex);
	Kept.CorrespondClothAssetIndex = Section.CorrespondClothAssetIndex;
	Kept.ClothingData.AssetGuid = Section.ClothingData.AssetGuid;
	Kept.ClothingData.AssetLodIndex = Section.ClothingData.AssetLodIndex;
	Cloth->PostUpdateAllAssets(); // the simulation settings, which a cloth made by script has none of
	Cloth->InvalidateFlaggedCachedData(EClothingCachedDataFlagsCommon::All);
	Rebuild.Reset();
	Mesh->MarkPackageDirty();
	UE_LOG(LogCloth, Display, TEXT("CLOTH %s: %d points, %d of them free to move, %d settings"), *Mesh->GetName(), Points.Vertices.Num(), Moving, Cloth->ClothConfigs.Num());
	return Moving > 0 && Mesh->HasActiveClothingAssets();
#else
	return false;
#endif
}
