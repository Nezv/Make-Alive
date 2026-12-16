#include "Environment/MAWindAndFoliageSubsystem.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "NightRain.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAFoliage, Log, All);

namespace
{
	const TCHAR* const CollectionPath = TEXT("/Game/Authored/Environment/Foliage/MPC_FoliageInteraction.MPC_FoliageInteraction");

	TAutoConsoleVariable<int32> CVarFoliage(TEXT("MA.Foliage"), 1,
		TEXT("P142: 1 (default) the survivors and zombies part the bushes and crops; 0 the foliage only moves in the wind."), ECVF_Default);
	TAutoConsoleVariable<float> CVarWindDir(TEXT("MA.Wind.Dir"), 36.87f,
		TEXT("The direction the wind blows toward, degrees from world +X toward +Y."), ECVF_Default);
	TAutoConsoleVariable<float> CVarWindSpeed(TEXT("MA.Wind.Speed"), 3.f,
		TEXT("The wind in m/s (0 is still air, 3 a light breeze, 10 a gale)."), ECVF_Default);
	TAutoConsoleVariable<float> CVarWindGust(TEXT("MA.Wind.Gust"), 0.5f,
		TEXT("How much the wind surges, 0..1."), ECVF_Default);
	TAutoConsoleVariable<int32> CVarWindWeather(TEXT("MA.Wind.Weather"), 1,
		TEXT("P149: 1 (default) the wind follows the rain (calm 3 m/s dry, a gusty 10 m/s gale in a full storm) and the rain's streaks lean with it; 0 the MA.Wind.* values are used as set."), ECVF_Default);
	TAutoConsoleVariable<FString> CVarProbe(TEXT("MA.Foliage.Probe"), TEXT(""),
		TEXT("\"x y z [radius]\" (cm): a made-up interactor in the last slot, for pictures. Empty: none."), ECVF_Default);

	bool ParseProbe(FVector& Where, float& Radius)
	{
		const FString Text = CVarProbe.GetValueOnGameThread();
		if (Text.IsEmpty())
		{
			return false;
		}
		TArray<FString> Parts;
		Text.ParseIntoArrayWS(Parts);
		if (Parts.Num() < 3)
		{
			return false;
		}
		Where = FVector(FCString::Atod(*Parts[0]), FCString::Atod(*Parts[1]), FCString::Atod(*Parts[2]));
		Radius = Parts.Num() > 3 ? FCString::Atof(*Parts[3]) : 90.f;
		return true;
	}
}

bool UMAWindAndFoliageSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && World->GetNetMode() != NM_DedicatedServer && Super::ShouldCreateSubsystem(Outer);
}

TStatId UMAWindAndFoliageSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAWindAndFoliageSubsystem, STATGROUP_Tickables);
}

void UMAWindAndFoliageSubsystem::LoadCollection()
{
	bLoadTried = true;
	// made by build_foliage_materials.py: a build without the foliage has none, and that is not a warning
	Collection = LoadObject<UMaterialParameterCollection>(nullptr, CollectionPath, nullptr, LOAD_Quiet | LOAD_NoWarn);
	WindName = TEXT("WindDirectionSpeedGust");
	for (int32 i = 0; i < MaxInteractors; ++i)
	{
		InteractorNames[i] = *FString::Printf(TEXT("InteractorPosRadius_%d"), i);
		Sent[i] = FLinearColor(-1.f, -1.f, -1.f, -1.f);
	}
}

void UMAWindAndFoliageSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	LoadCollection();
	UE_LOG(LogMAFoliage, Display, TEXT("FOLIAGE ready: %s, %d interactor slots"),
		Collection.IsValid() ? TEXT("MPC_FoliageInteraction") : TEXT("no collection (no foliage in this build)"), MaxInteractors);
}

void UMAWindAndFoliageSubsystem::SetWind(float DirectionDeg, float SpeedMS, float Gust)
{
	CVarWindDir.AsVariable()->Set(DirectionDeg);
	CVarWindSpeed.AsVariable()->Set(FMath::Max(0.f, SpeedMS));
	CVarWindGust.AsVariable()->Set(FMath::Clamp(Gust, 0.f, 1.f));
}

int32 UMAWindAndFoliageSubsystem::GetActiveInteractors() const
{
	int32 Count = 0;
	for (const FSlot& Slot : Slots)
	{
		Count += Slot.Fade > 0.f ? 1 : 0;
	}
	return Count;
}

bool UMAWindAndFoliageSubsystem::CameraLocation(FVector& Out) const
{
	const UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}
	if (const APlayerController* Controller = World->GetFirstPlayerController())
	{
		if (const APlayerCameraManager* Camera = Controller->PlayerCameraManager)
		{
			Out = Camera->GetCameraLocation();
			return true;
		}
		if (const APawn* Pawn = Controller->GetPawn())
		{
			Out = Pawn->GetActorLocation();
			return true;
		}
	}
	return false;
}

void UMAWindAndFoliageSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (!bLoadTried)
	{
		LoadCollection();
	}
	UMaterialParameterCollection* Mpc = Collection.Get();
	if (!Mpc)
	{
		return;
	}
	UMaterialParameterCollectionInstance* Instance = World->GetParameterCollectionInstance(Mpc);
	if (!Instance)
	{
		return;
	}

	// ---- wind
	float DirDeg = CVarWindDir.GetValueOnGameThread();
	float SpeedMS = FMath::Max(0.f, CVarWindSpeed.GetValueOnGameThread());
	float GustAmt = FMath::Clamp(CVarWindGust.GetValueOnGameThread(), 0.f, 1.f);
	ANightRain* Rain = CVarWindWeather.GetValueOnGameThread() != 0 ? ANightRain::Find(World) : nullptr;
	if (Rain)
	{
		// P149: the rain sets how hard it blows: 0.25 of the scale dry (a breeze), 0.85 in a full storm (a gale), with
		// rolling Perlin gusts on top; the direction is the console's (the base azimuth) and wanders with the gusts.
		const float RainAmount = FMath::Clamp(Rain->GetRain(), 0.f, 1.f);
		const float Base = FMath::Lerp(0.25f, 0.85f, RainAmount);
		GustAmt = FMath::Lerp(0.3f, 1.f, RainAmount);
		WindClock += DeltaTime;
		const float GustWave = FMath::PerlinNoise1D(WindClock * 0.23f + 11.3f) * 1.6f; // about -1..1
		const float Wander = FMath::PerlinNoise1D(WindClock * 0.11f + 47.9f) * 1.6f;
		SpeedMS = FMath::Max(0.f, Base * WindScaleMS * (1.f + 0.5f * GustAmt * GustWave));
		DirDeg += 25.f * GustAmt * Wander;
	}
	const float Dir = FMath::DegreesToRadians(DirDeg);
	const FLinearColor NewWind(FMath::Cos(Dir), FMath::Sin(Dir), SpeedMS, GustAmt);
	if (Rain)
	{
		// the streaks lean along the same vector (cm/s on the ground; the plugin's own default is about 1.2 m/s)
		const float Lean = FMath::Min(SpeedMS * 100.f * RainLeanPerWind, 700.f);
		Rain->Wind = FVector2D(NewWind.R * Lean, NewWind.G * Lean);
	}
	if (!NewWind.Equals(SentWind, 1e-4f))
	{
		SentWind = NewWind;
		Instance->SetVectorParameterValue(WindName, NewWind);
	}

	// ---- who is near
	const bool bOn = CVarFoliage.GetValueOnGameThread() != 0;
	FVector Eye = FVector::ZeroVector;
	const bool bHaveEye = CameraLocation(Eye);
	const float RangeSq = FMath::Square(RangeCm);

	struct FCandidate { APawn* Pawn; float DistSq; };
	TArray<FCandidate, TInlineAllocator<32>> Near;
	if (bOn && bHaveEye)
	{
		// the world's actors are walked four times a second, not every frame; a frame only measures the pawns found
		KnownTimer -= DeltaTime;
		if (KnownTimer <= 0.f)
		{
			KnownTimer = 0.25f;
			Known.Reset();
			for (TActorIterator<ACharacter> It(World); It; ++It)
			{
				Known.Add(*It);
			}
		}
		for (const TWeakObjectPtr<ACharacter>& Weak : Known)
		{
			APawn* Pawn = Weak.Get();
			if (!Pawn || Pawn->IsHidden())
			{
				continue;
			}
			const float DistSq = FVector::DistSquared(Pawn->GetActorLocation(), Eye);
			if (DistSq <= RangeSq)
			{
				Near.Add({Pawn, DistSq});
			}
		}
		Near.Sort([](const FCandidate& A, const FCandidate& B) { return A.DistSq < B.DistSq; });
	}

	const int32 Real = MaxInteractors; // the last slot serves the probe while no pawn is in it
	FVector ProbeAt = FVector::ZeroVector;
	float ProbeRadius = 0.f;
	const bool bProbe = bOn && ParseProbe(ProbeAt, ProbeRadius);

	// a pawn that is still near keeps its slot; the rest fade out
	TArray<bool, TInlineAllocator<32>> Taken;
	Taken.Init(false, Near.Num());
	const float Step = DeltaTime / FMath::Max(FadeSeconds, 0.01f);
	for (int32 i = 0; i < MaxInteractors; ++i)
	{
		FSlot& Slot = Slots[i];
		int32 Found = INDEX_NONE;
		if (Slot.Pawn.IsValid())
		{
			for (int32 n = 0; n < Near.Num(); ++n)
			{
				if (Near[n].Pawn == Slot.Pawn.Get())
				{
					Found = n;
					break;
				}
			}
		}
		if (Found != INDEX_NONE && i < Real)
		{
			Taken[Found] = true;
			Slot.Fade = FMath::Min(1.f, Slot.Fade + Step);
		}
		else
		{
			Slot.Fade = FMath::Max(0.f, Slot.Fade - Step);
			if (Slot.Fade <= 0.f)
			{
				Slot.Pawn.Reset();
			}
		}
	}
	// the nearest unplaced pawns take the free slots (a slot that is still fading out is not free: no jumps)
	int32 Next = 0;
	for (int32 i = 0; i < Real; ++i)
	{
		FSlot& Slot = Slots[i];
		if (Slot.Pawn.IsValid() || Slot.Fade > 0.f)
		{
			continue;
		}
		while (Next < Near.Num() && Taken[Next])
		{
			++Next;
		}
		if (Next >= Near.Num())
		{
			break;
		}
		Slot.Pawn = Near[Next].Pawn;
		Slot.Fade = 0.f;
		Taken[Next] = true;
	}

	// ---- write
	for (int32 i = 0; i < MaxInteractors; ++i)
	{
		FSlot& Slot = Slots[i];
		FLinearColor Value(0.f, 0.f, 0.f, 0.f);
		if (const APawn* Pawn = Slot.Pawn.Get())
		{
			float CapsuleR = 34.f;
			if (const ACharacter* Character = Cast<ACharacter>(Pawn))
			{
				if (const UCapsuleComponent* Capsule = Character->GetCapsuleComponent())
				{
					CapsuleR = Capsule->GetScaledCapsuleRadius();
				}
			}
			Slot.Radius = CapsuleR * RadiusPerCapsuleRadius;
			Slot.Position = Pawn->GetActorLocation();
		}
		if (Slot.Fade > 0.f)
		{
			// smoothstep so the leaves ease open as the pawn arrives; a pawn that was destroyed fades where it stood
			const float F = Slot.Fade * Slot.Fade * (3.f - 2.f * Slot.Fade);
			Value = FLinearColor(Slot.Position.X, Slot.Position.Y, Slot.Position.Z, Slot.Radius * F);
		}
		else if (i == MaxInteractors - 1 && bProbe)
		{
			Value = FLinearColor(ProbeAt.X, ProbeAt.Y, ProbeAt.Z, ProbeRadius);
		}
		if (!Value.Equals(Sent[i], 1e-3f))
		{
			Sent[i] = Value;
			Instance->SetVectorParameterValue(InteractorNames[i], Value);
		}
	}
}
