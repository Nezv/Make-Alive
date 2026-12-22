// P258: the verification routine's pictures of clothes, on the new-game stage. -MAVerifyGarments=F/Sweatshirt/Slim+Heavy+Broad;M/Jacket/Own
// rolls three women in the sweatshirt, then three men in the jacket, and photographs each alone: near (front, three quarters, back) and
// at the game's own distance (front, back). tools/P258_Clothes_WaveFour/garment/verify_outer.py asks for it and lays the pictures out.
#include "Dev/MAVerify.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "DynamicRHI.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

#include "Game/Modes.h"
#include "Survivor/Creation/Dice.h"
#include "Survivor/Creation/MutableWardrobe.h"

DEFINE_LOG_CATEGORY_STATIC(LogVerifyGarments, Log, All);

namespace
{
	/** The person turns, the stage's camera and lights stay on their side (as ADiceStage::TopsView does). */
	struct FGarmentView
	{
		const TCHAR* Name;
		float Yaw, Up, Away, Pitch, Fov;
	};
	constexpr FGarmentView GarmentViews[] = {
		{ TEXT("near_front"), -90.f, 116.f, 210.f, 0.f, 34.f },
		{ TEXT("near_side"), -140.f, 116.f, 210.f, 0.f, 34.f },
		{ TEXT("near_back"), 90.f, 116.f, 210.f, 0.f, 34.f },
		{ TEXT("play_front"), -90.f, 165.f, 330.f, -12.f, 60.f },
		{ TEXT("play_back"), 90.f, 165.f, 330.f, -12.f, 60.f } };
	constexpr int32 PeopleOnStage = 3;

	/** The first group seed whose three are all women, or all men. */
	int32 SeedOf(bool bMale)
	{
		for (int32 Seed = 1; Seed < 2000; ++Seed)
		{
			const TArray<FRolledSurvivor> Group = Dice::RollGroup(Seed);
			if (Group.Num() == PeopleOnStage && !Group.ContainsByPredicate([bMale](const FRolledSurvivor& One) { return One.bMale != bMale; }))
			{
				return Seed;
			}
		}
		return INDEX_NONE;
	}
}

bool UMAVerifySubsystem::WardrobesSettled(double Waited)
{
	if (Waited < LastBusy)
	{
		LastBusy = 0.0; // a new wait began
	}
	const AMenuMode* Menu = GetWorld()->GetAuthGameMode<AMenuMode>();
	const ADiceStage* Stage = Menu ? Menu->GetStage() : nullptr;
	for (const AActor* One : Stage ? Stage->GetPeople() : TArray<AActor*>())
	{
		const UMutableWardrobeComponent* Wardrobe = One ? One->FindComponentByClass<UMutableWardrobeComponent>() : nullptr;
		if (Wardrobe && Wardrobe->IsUpdating())
		{
			LastBusy = Waited;
		}
	}
	const bool bSettled = (Waited > 8.0 && Waited - LastBusy > 3.0) || Waited > 120.0;
	if (bSettled)
	{
		UE_LOG(LogVerifyGarments, Display, TEXT("VERIFY group after %.1f s (wardrobes last busy at %.1f s)"), Waited, LastBusy);
	}
	return bSettled;
}

bool UMAVerifySubsystem::ReadGarmentRounds()
{
	FString Text;
	if (!FParse::Value(FCommandLine::Get(), TEXT("MAVerifyGarments="), Text, false))
	{
		return false;
	}
	Text.TrimQuotes().ParseIntoArray(GarmentRounds, TEXT(";"));
	return GarmentRounds.Num() > 0;
}

void UMAVerifySubsystem::TickGarments(AMenuMode& Menu, double Waited)
{
	ADiceStage* Stage = Menu.GetStage();
	const TArray<AActor*> People = Stage ? Stage->GetPeople() : TArray<AActor*>();
	ACameraActor* Eye = Stage ? Cast<ACameraActor>(Stage->Camera()) : nullptr;
	if (People.Num() != PeopleOnStage || !Eye)
	{
		Finish(TEXT("FAILED, no new-game stage for the garment pictures"));
		return;
	}
	const int32 Shots = PeopleOnStage * UE_ARRAY_COUNT(GarmentViews);
	if (GarmentShot < 0) // between rounds: roll the next three, then wait for them
	{
		if (bShot)
		{
			if (WardrobesSettled(Waited))
			{
				bShot = false;
				GarmentShot = 0;
				Since = FPlatformTime::Seconds();
			}
			return;
		}
		if (Waited < 1.5)
		{
			return; // the last picture is written on the next drawn frame
		}
		if (!GarmentRounds.IsValidIndex(++Round))
		{
			Finish(TEXT("done"));
			return;
		}
		TArray<FString> Of;
		GarmentRounds[Round].ParseIntoArray(Of, TEXT("/"));
		IConsoleVariable* Outer = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.Outer"));
		IConsoleVariable* Build = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.Build"));
		const int32 Seed = Of.Num() == 3 ? SeedOf(Of[0] == TEXT("M")) : INDEX_NONE;
		if (Seed == INDEX_NONE || !Outer || !Build)
		{
			Finish(*FString::Printf(TEXT("FAILED, garment round '%s' is not <F or M>/<OuterLayer>/<Build+Build+Build>"), *GarmentRounds[Round]));
			return;
		}
		Outer->Set(*Of[1], ECVF_SetByConsole);
		Build->Set(*Of[2], ECVF_SetByConsole);
		for (AActor* One : People)
		{
			One->SetActorHiddenInGame(false);
			One->SetActorRotation(FRotator(0, -90, 0));
		}
		Menu.Roll(Seed);
		UE_LOG(LogVerifyGarments, Display, TEXT("VERIFY garments round %d: %s, group seed %d"), Round, *GarmentRounds[Round], Seed);
		bShot = true;
		Since = FPlatformTime::Seconds();
		return;
	}

	const int32 Who = GarmentShot / UE_ARRAY_COUNT(GarmentViews);
	const FGarmentView& V = GarmentViews[GarmentShot % UE_ARRAY_COUNT(GarmentViews)];
	if (!bAimed)
	{
		for (int32 Slot = 0; Slot < PeopleOnStage; ++Slot)
		{
			People[Slot]->SetActorHiddenInGame(Slot != Who);
		}
		People[Who]->SetActorRotation(FRotator(0, V.Yaw, 0));
		const FVector At = People[Who]->GetActorLocation();
		Eye->SetActorLocationAndRotation(FVector(At.X + V.Away, At.Y, V.Up), FRotator(V.Pitch, 180, 0));
		Eye->GetCameraComponent()->SetFieldOfView(V.Fov);
		bAimed = true;
		GpuSum = 0.0;
		GpuFrames = 0;
		Since = FPlatformTime::Seconds();
	}
	else if (!bShot && Waited > 1.5) // textures and temporal AA settle
	{
		Shot(FString::Printf(TEXT("g%d_%d_%s"), Round, Who, V.Name), false);
		UE_LOG(LogVerifyGarments, Display, TEXT("VERIFY gpu %s/%d/%s %.3f ms over %d frames"), *GarmentRounds[Round], Who, V.Name, GpuSum / FMath::Max(GpuFrames, 1), GpuFrames);
		bShot = true;
		Since = FPlatformTime::Seconds();
	}
	else if (!bShot && Waited > 0.6) // the frame's GPU time with this one person on the stage
	{
		GpuSum += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
		++GpuFrames;
	}
	else if (bShot && Waited > 0.4)
	{
		bAimed = bShot = false;
		GarmentShot = GarmentShot + 1 < Shots ? GarmentShot + 1 : -1;
		Since = FPlatformTime::Seconds();
	}
}
