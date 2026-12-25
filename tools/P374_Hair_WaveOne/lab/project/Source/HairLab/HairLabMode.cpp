#include "HairLabMode.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "GroomComponent.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "ProfilingDebugging/CsvProfiler.h"
#include "RHI.h"
#include "RHIStats.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogHairLab, Log, All);

namespace
{
	FVector Vec(const FJsonObject& From, const TCHAR* Name, const FVector& Else)
	{
		const TArray<TSharedPtr<FJsonValue>>* V = nullptr;
		if (!From.TryGetArrayField(FString(Name), V) || V->Num() != 3)
		{
			return Else;
		}
		return FVector((*V)[0]->AsNumber(), (*V)[1]->AsNumber(), (*V)[2]->AsNumber());
	}

	double Num(const FJsonObject& From, const TCHAR* Name, double Else)
	{
		double V = Else;
		From.TryGetNumberField(FString(Name), V);
		return V;
	}

	FString Str(const FJsonObject& From, const TCHAR* Name)
	{
		FString V;
		From.TryGetStringField(FString(Name), V);
		return V;
	}

	template <class T> T* Asset(const FString& Path)
	{
		if (Path.IsEmpty())
		{
			return nullptr;
		}
		T* Found = LoadObject<T>(nullptr, *Path);
		if (!Found)
		{
			UE_LOG(LogHairLab, Error, TEXT("missing asset %s"), *Path);
		}
		return Found;
	}

	template <class T> T* Add(AActor* To)
	{
		T* Part = NewObject<T>(To);
		if constexpr (TIsDerivedFrom<T, USceneComponent>::Value)
		{
			if (To->GetRootComponent())
			{
				Part->SetupAttachment(To->GetRootComponent());
			}
			else
			{
				To->SetRootComponent(Part);
			}
		}
		return Part;
	}

	void SetTone(UMeshComponent* On, const FVector& Tone)
	{
		for (int32 I = 0; I < On->GetNumMaterials(); ++I)
		{
			if (UMaterialInterface* Base = On->GetMaterial(I))
			{
				UMaterialInstanceDynamic* Own = UMaterialInstanceDynamic::Create(Base, On);
				Own->SetScalarParameterValue(TEXT("hairMelanin"), Tone.X);
				Own->SetScalarParameterValue(TEXT("hairRedness"), Tone.Y);
				Own->SetScalarParameterValue(TEXT("WhiteAmount"), Tone.Z);
				On->SetMaterial(I, Own);
			}
		}
	}
}

AHairLabMode::AHairLabMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = nullptr;
}

void AHairLabMode::BeginPlay()
{
	Super::BeginPlay();
	FString Path, Text;
	if (!FParse::Value(FCommandLine::Get(), TEXT("LabPlan="), Path))
	{
		return; // opened by hand
	}
	if (!FFileHelper::LoadFileToString(Text, *Path) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Plan) || !Plan)
	{
		UE_LOG(LogHairLab, Error, TEXT("cannot read the plan %s"), *Path);
		FPlatformMisc::RequestExit(false);
		return;
	}
	OutDir = Str(*Plan, TEXT("out"));
	BuildStage();
	Camera = GetWorld()->SpawnActor<ACameraActor>();
	Camera->GetCameraComponent()->SetConstraintAspectRatio(false);
	Shot = 0;
	BeginShot();
}

void AHairLabMode::BuildStage()
{
	Stage = GetWorld()->SpawnActor<AActor>();
	USceneComponent* Root = Add<USceneComponent>(Stage);
	Root->RegisterComponent();

	// The game's noon: a sun with cascaded shadows and a sky. "sun" is its pitch and yaw.
	const FVector Sun = Vec(*Plan, TEXT("sun"), FVector(-42, 215, 8));
	UDirectionalLightComponent* Light = Add<UDirectionalLightComponent>(Stage);
	Light->SetMobility(EComponentMobility::Movable);
	Light->SetWorldRotation(FRotator(Sun.X, Sun.Y, 0));
	Light->SetIntensity(Sun.Z);
	Light->DynamicShadowDistanceMovableLight = 6000.f;
	Light->DynamicShadowCascades = 2;
	Light->bAtmosphereSunLight = true;
	Light->bCastDeepShadow = Num(*Plan, TEXT("deep"), 0) > 0; // the hair's own shadow map, a light at a time
	Light->RegisterComponent();
	USkyAtmosphereComponent* Air = Add<USkyAtmosphereComponent>(Stage);
	Air->RegisterComponent();
	USkyLightComponent* Sky = Add<USkyLightComponent>(Stage);
	Sky->SetMobility(EComponentMobility::Movable);
	Sky->bRealTimeCapture = true;
	Sky->SetIntensity(Num(*Plan, TEXT("sky"), 1.0));
	Sky->RegisterComponent();

	// A flashlight, when asked for: at the camera's side, as a survivor's own is.
	if (Num(*Plan, TEXT("lamp"), 0) > 0)
	{
		USpotLightComponent* Lamp = Add<USpotLightComponent>(Stage);
		Lamp->SetMobility(EComponentMobility::Movable);
		Lamp->SetWorldLocationAndRotation(FVector(120, 260, 190), (FVector(0, 0, 160) - FVector(120, 260, 190)).Rotation());
		Lamp->SetIntensityUnits(ELightUnits::Candelas);
		Lamp->SetIntensity(Num(*Plan, TEXT("lamp"), 0));
		Lamp->SetAttenuationRadius(1500.f);
		Lamp->RegisterComponent();
	}
	UStaticMeshComponent* Floor = Add<UStaticMeshComponent>(Stage);
	Floor->SetStaticMesh(Asset<UStaticMesh>(TEXT("/Engine/BasicShapes/Plane.Plane")));
	Floor->SetWorldScale3D(FVector(200));
	if (UMaterialInterface* Grey = Asset<UMaterialInterface>(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")))
	{
		UMaterialInstanceDynamic* Dark = UMaterialInstanceDynamic::Create(Grey, Floor);
		Dark->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.09f, 0.1f, 0.11f));
		Floor->SetMaterial(0, Dark);
	}
	Floor->RegisterComponent();
	UStaticMeshComponent* Wall = Add<UStaticMeshComponent>(Stage);
	Wall->SetStaticMesh(Floor->GetStaticMesh());
	Wall->SetWorldLocationAndRotation(FVector(0, -900, 0), FRotator(0, 0, 90));
	Wall->SetWorldScale3D(FVector(100, 30, 1));
	Wall->SetMaterial(0, Floor->GetMaterial(0));
	Wall->SetVisibility(Num(*Plan, TEXT("wall"), 1) > 0);
	Wall->RegisterComponent();
}

/** {"face", "at", "yaw", "tone", "brows":[{groom,binding,material}], "groom", "binding", "material", "cards_material", "mesh", "lod", "sim"} */
void AHairLabMode::AddHead(const FJsonObject& Head)
{
	AActor* Person = GetWorld()->SpawnActor<AActor>();
	Heads.Add(Person);
	USkeletalMeshComponent* Face = Add<USkeletalMeshComponent>(Person);
	Face->SetSkeletalMesh(Asset<USkeletalMesh>(Str(Head, TEXT("face"))));
	Face->SetForcedLOD(Num(Head, TEXT("face_lod"), 0));
	Face->RegisterComponent();
	Person->SetActorLocationAndRotation(Vec(Head, TEXT("at"), FVector::ZeroVector), FRotator(0, Num(Head, TEXT("yaw"), 0), 0));
	const FVector Tone = Vec(Head, TEXT("tone"), FVector(0.75, 0.2, 0));

	auto Wear = [&](const FJsonObject& What, const TCHAR* Name) -> UGroomComponent*
	{
		UGroomAsset* Groom = Asset<UGroomAsset>(Str(What, TEXT("groom")));
		if (!Groom)
		{
			return nullptr;
		}
		UGroomComponent* Hair = NewObject<UGroomComponent>(Person, Name);
		Hair->SetupAttachment(Face);
		Hair->SetGroomAsset(Groom, Asset<UGroomBindingAsset>(Str(What, TEXT("binding"))));
		Hair->RegisterComponent();
		const TArray<FName> Slots = Hair->GetMaterialSlotNames();
		UMaterialInterface* Strands = Asset<UMaterialInterface>(Str(What, TEXT("material")));
		UMaterialInterface* Cards = Asset<UMaterialInterface>(Str(What, TEXT("cards_material")));
		for (int32 I = 0; I < Hair->GetNumMaterials(); ++I)
		{
			const FString Slot = Slots.IsValidIndex(I) ? Slots[I].ToString() : FString();
			const bool bFlat = Slot.Contains(TEXT("Card")) || Slot.Contains(TEXT("Helmet")) || Slot.Contains(TEXT("Mesh"));
			if (UMaterialInterface* Own = bFlat ? Cards : Strands)
			{
				Hair->SetMaterial(I, Own);
			}
			UE_LOG(LogHairLab, Display, TEXT("%s slot %d %s: %s"), *Groom->GetName(), I, *Slot, *GetNameSafe(Hair->GetMaterial(I)));
		}
		SetTone(Hair, Tone);
		return Hair;
	};
	const TArray<TSharedPtr<FJsonValue>>* Brows = nullptr;
	if (Head.TryGetArrayField(FString(TEXT("brows")), Brows))
	{
		int32 I = 0;
		for (const TSharedPtr<FJsonValue>& Brow : *Brows)
		{
			if (UGroomComponent* On = Wear(*Brow->AsObject(), *FString::Printf(TEXT("Brow%d"), I++)))
			{
				On->SetUseCards(Num(Head, TEXT("brow_cards"), 0) > 0);
			}
		}
	}
	if (UGroomComponent* Hair = Wear(Head, TEXT("Hair")))
	{
		Hair->AttachmentName = Str(Head, TEXT("attach")); // for a level bound rigidly: the bone it hangs on
		if (Num(Head, TEXT("cards"), 0) > 0)
		{
			Hair->SetUseCards(true);
		}
		Hair->ComponentTags.Add(TEXT("LabHair"));
		if (Num(Head, TEXT("lod"), -1) >= 0)
		{
			Hair->SetForcedLOD(Num(Head, TEXT("lod"), -1));
		}
	}
	if (USkeletalMesh* Mesh = Asset<USkeletalMesh>(Str(Head, TEXT("mesh")))) // today's hair: rigid on the head, its own space is the face's
	{
		USkeletalMeshComponent* Hair = NewObject<USkeletalMeshComponent>(Person, TEXT("HairMesh"));
		Hair->SetupAttachment(Face);
		Hair->SetSkeletalMesh(Mesh);
		Hair->RegisterComponent();
		Hair->ComponentTags.Add(TEXT("LabHair"));
		Hair->SetForcedLOD(Num(Head, TEXT("lod"), -1) + 1);
		if (UMaterialInterface* Own = Asset<UMaterialInterface>(Str(Head, TEXT("material"))))
		{
			for (int32 I = 0; I < Hair->GetNumMaterials(); ++I)
			{
				Hair->SetMaterial(I, Own);
			}
		}
		SetTone(Hair, Tone);
	}
}

/** The heads of one set (a head without a set is in all), so many at the most; the others do not exist, so they cost nothing. */
void AHairLabMode::Dress(const FString& Set, int32 Count)
{
	const FString Key = FString::Printf(TEXT("%s/%d"), *Set, Count);
	if (Key == Dressed)
	{
		return;
	}
	Dressed = Key;
	for (AActor* Head : Heads)
	{
		Head->Destroy();
	}
	Heads.Reset();
	GEngine->ForceGarbageCollection(true);
	for (const TSharedPtr<FJsonValue>& One : Plan->GetArrayField(TEXT("heads")))
	{
		const FString Its = Str(*One->AsObject(), TEXT("set"));
		if ((Its.IsEmpty() || Its == Set) && (Count < 0 || Heads.Num() < Count))
		{
			AddHead(*One->AsObject());
		}
	}
}

/** {"name", "set", "count", "cam", "look", "fov", "settle", "measure", "picture", "hide", "turn", "cvars", "lod"} */
void AHairLabMode::BeginShot()
{
	const TArray<TSharedPtr<FJsonValue>>& Shots = Plan->GetArrayField(TEXT("shots"));
	const FJsonObject& This = *Shots[Shot]->AsObject();
	Frame = 0;
	GpuMs.Reset();
	Settle = Num(This, TEXT("settle"), 60);
	Measure = Num(This, TEXT("measure"), 0);
	bPicture = Num(This, TEXT("picture"), 1) > 0;
	Turn = Num(This, TEXT("turn"), 0);

	for (const TPair<FString, FString>& Old : Before) // the last shot's settings go back
	{
		if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(*Old.Key))
		{
			Var->Set(*Old.Value, ECVF_SetByConsole);
		}
	}
	Before.Reset();
	const TSharedPtr<FJsonObject>* Vars = nullptr;
	if (This.TryGetObjectField(FString(TEXT("cvars")), Vars))
	{
		for (const auto& One : (*Vars)->Values)
		{
			const FString Name(One.Key);
			if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(*Name))
			{
				Before.Add(Name, Var->GetString());
				Var->Set(*One.Value->AsString(), ECVF_SetByConsole);
			}
			else
			{
				UE_LOG(LogHairLab, Error, TEXT("no such setting: %s"), *Name);
			}
		}
	}
	const FVector From = Vec(This, TEXT("cam"), FVector(0, 100, 160));
	Camera->SetActorLocationAndRotation(From, (Vec(This, TEXT("look"), FVector(0, 0, 160)) - From).Rotation());
	Camera->GetCameraComponent()->SetFieldOfView(Num(This, TEXT("fov"), 30));
	if (APlayerController* Who = GetWorld()->GetFirstPlayerController())
	{
		Who->SetViewTarget(Camera);
	}
	Dress(Str(This, TEXT("set")), Num(This, TEXT("count"), -1));
	const int32 Only = Num(This, TEXT("only"), -1);   // one head alone
	const bool bHide = Num(This, TEXT("hide"), 0) > 0;
	const int32 Lod = Num(This, TEXT("lod"), -2);
	for (int32 I = 0; I < Heads.Num(); ++I)
	{
		const bool bShow = Only < 0 || Only == I;
		Heads[I]->SetActorHiddenInGame(!bShow);
		TInlineComponentArray<UMeshComponent*> Parts(Heads[I]);
		for (UMeshComponent* Part : Parts)
		{
			if (Part->ComponentHasTag(TEXT("LabHair")))
			{
				Part->SetVisibility(!bHide);
				if (UGroomComponent* Hair = Cast<UGroomComponent>(Part); Hair && Lod > -2)
				{
					Hair->SetForcedLOD(Lod);
				}
			}
		}
	}
}

void AHairLabMode::Tick(float Seconds)
{
	Super::Tick(Seconds);
	if (Shot < 0)
	{
		return;
	}
	const FJsonObject& This = *Plan->GetArrayField(TEXT("shots"))[Shot]->AsObject();
	const FString Name = Str(This, TEXT("name"));
	if (Turn != 0.f)
	{
		for (AActor* Head : Heads)
		{
			Head->AddActorLocalRotation(FRotator(0, Turn * FMath::Cos(Frame * 0.05f), 0));
		}
	}
	++Frame;
#if CSV_PROFILER
	if (Measure > 0 && Frame == Settle)
	{
		FCsvProfiler::Get()->BeginCapture(Measure, OutDir, Name + TEXT(".csv"));
	}
#endif
	if (Measure > 0 && Frame > Settle && Frame <= Settle + Measure)
	{
		GpuMs.Add(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
	}
	const int32 End = Settle + Measure + 8;
	if (bPicture && Frame == End)
	{
		FScreenshotRequest::RequestScreenshot(OutDir / (Name + TEXT(".png")), false, false);
	}
	if (Frame < End + 6)
	{
		return;
	}
#if CSV_PROFILER
	if (FCsvProfiler::Get()->IsCapturing())
	{
		return;
	}
#endif
	TSharedRef<FJsonObject> Row = MakeShared<FJsonObject>();
	Row->SetStringField(TEXT("name"), Name);
	if (GpuMs.Num() > 0)
	{
		GpuMs.Sort();
		Row->SetNumberField(TEXT("gpu_ms"), GpuMs[GpuMs.Num() / 2]);
	}
	FTextureMemoryStats Tex;
	RHIGetTextureMemoryStats(Tex);
	const FPlatformMemoryStats Mem = FPlatformMemory::GetStats();
	Row->SetNumberField(TEXT("ram_mb"), Mem.UsedPhysical / 1048576.0);
	int32 Strands = 0;
	for (AActor* Head : Heads)
	{
		if (Head->IsHidden())
		{
			continue;
		}
		TInlineComponentArray<UGroomComponent*> Hairs(Head);
		for (UGroomComponent* Hair : Hairs)
		{
			for (uint32 G = 0; G < Hair->GetGroupCount(); ++G)
			{
				if (const FHairGroupInstance* In = Hair->GetGroupInstance(G); In && In->HairGroupPublicData && Hair->ComponentHasTag(TEXT("LabHair")))
				{
					const auto& D = *In->HairGroupPublicData;
					Row->SetStringField(FString::Printf(TEXT("hair%d"), Strands++), FString::Printf(TEXT("%s g%d lod %.2f screen %.3f curves %u of %u points %u"),
						*GetNameSafe(Hair->GroomAsset), G, D.GetLODIndex(), D.ContinuousLODScreenSize, D.ContinuousLODCurveCount, D.RestCurveCount, D.ContinuousLODPointCount));
				}
			}
		}
	}
	Results.Add(MakeShared<FJsonValueObject>(Row));
	UE_LOG(LogHairLab, Display, TEXT("shot %s done, card %.2f ms"), *Name, GpuMs.Num() ? GpuMs[GpuMs.Num() / 2] : 0.0);
	if (++Shot >= Plan->GetArrayField(TEXT("shots")).Num())
	{
		Finish();
		return;
	}
	BeginShot();
}

void AHairLabMode::Finish()
{
	Shot = -1;
	TSharedRef<FJsonObject> All = MakeShared<FJsonObject>();
	All->SetArrayField(TEXT("shots"), Results);
	FString Text;
	FJsonSerializer::Serialize(All, TJsonWriterFactory<>::Create(&Text));
	FFileHelper::SaveStringToFile(Text, *(OutDir / TEXT("results.json")));
	FPlatformMisc::RequestExit(false);
}
