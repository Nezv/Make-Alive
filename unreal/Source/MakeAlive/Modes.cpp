#include "Modes.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "MALightingShots.h"
#include "PipelineStateCache.h"
#include "Misc/Parse.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Styling/CoreStyle.h"
#include "Survivor.h"
#include "UnrealClient.h"
#include "Walker.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Text/STextBlock.h"

DEFINE_LOG_CATEGORY_STATIC(LogMakeAlive, Log, All);

namespace
{
	FString ShotsFolder()
	{
		FString Folder;
		FParse::Value(FCommandLine::Get(), TEXT("MakeAliveShots="), Folder);
		return Folder;
	}

	bool Checking()
	{
		FString Ignored;
		return FParse::Value(FCommandLine::Get(), TEXT("MakeAliveCheck="), Ignored);
	}
}

AMenuMode::AMenuMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = nullptr;
}

void AMenuMode::BeginPlay()
{
	Super::BeginPlay();
	if (!GEngine || !GEngine->GameViewport)
	{
		return;
	}
	SAssignNew(Menu, SBorder)
		.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
		.BorderBackgroundColor(FLinearColor::Black)
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Center)
		.OnMouseButtonDown_Lambda([](const FGeometry&, const FPointerEvent&) { return FReply::Handled(); })
		[
			SNew(SButton)
			.ContentPadding(FMargin(64, 18))
			.OnClicked_Lambda([this]() { Start(); return FReply::Handled(); })
			[
				SNew(STextBlock)
				.Text(FText::FromString(TEXT("Start")))
				.Font(FCoreStyle::GetDefaultFontStyle("Bold", 32))
				.ColorAndOpacity(FLinearColor::Black)
			]
		];
	GEngine->GameViewport->AddViewportWidgetContent(Menu.ToSharedRef());
	if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
		Player->SetInputMode(FInputModeGameAndUI());
		Player->bShowMouseCursor = true;
	}
}

void AMenuMode::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Menu && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Menu.ToSharedRef());
	}
	Menu.Reset();
	Super::EndPlay(Reason);
}

void AMenuMode::Start()
{
	UGameplayStatics::OpenLevel(this, TEXT("/Game/Maps/Street"));
}

void AMenuMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (Player && Player->WasInputKeyJustPressed(EKeys::Escape))
	{
		UKismetSystemLibrary::QuitGame(this, nullptr, EQuitPreference::Quit, false);
	}
	// The runs without a player: picture the menu, then press Start.
	const FString Shots = ShotsFolder();
	if (!Shots.IsEmpty() && Age > 2.f && !bShot)
	{
		bShot = true;
		FScreenshotRequest::RequestScreenshot(Shots / TEXT("menu.png"), true, false);
	}
	if ((Checking() && Age > 0.5f) || (!Shots.IsEmpty() && Age > 3.f))
	{
		Start();
	}
}

AStreetMode::AStreetMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = AWalker::StaticClass();
}

void AStreetMode::BeginPlay()
{
	Super::BeginPlay();
	ShotsDir = ShotsFolder();
	FString StreetJson;
	if (FParse::Value(FCommandLine::Get(), TEXT("MakeAliveCheck="), StreetJson))
	{
		ReadTries(StreetJson);
		// <repo>/models/street/street.json -> <repo>/unreal/Source_models/routes.json
		Routes.Read(FPaths::Combine(FPaths::GetPath(StreetJson), TEXT("../../unreal/Source_models/routes.json")));
	}
	SendSurvivorsWalking();
	if (!Checking() && GEngine && GEngine->GameViewport && FApp::CanEverRender())
	{
		// Pipelines and shaders of the buildings compile while the first frames draw, and a mesh whose pipelines
		// are not ready is not drawn: the first view showed only the lit windows. Cover it until they are.
		SAssignNew(Gate, SBorder)
			.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
			.BorderBackgroundColor(FLinearColor::Black)
			.Visibility(EVisibility::HitTestInvisible);
		GEngine->GameViewport->AddViewportWidgetContent(Gate.ToSharedRef(), 100);
		PipelineStateCache::PrecachePSOsBoostToHighestPriority(true); // nobody is playing yet: compile as fast as it can
	}
}

void AStreetMode::DropGate()
{
	if (Gate)
	{
		PipelineStateCache::PrecachePSOsBoostToHighestPriority(false);
	}
	if (Gate && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Gate.ToSharedRef());
	}
	Gate.Reset();
}

void AStreetMode::EndPlay(const EEndPlayReason::Type Reason)
{
	DropGate();
	Super::EndPlay(Reason);
}

/** Black until the world is ready (nothing compiling, no distance fields in the queue) and had a few frames
 *  of quiet, then a short fade. Gives up after 60 s: a slow machine sees the street a little early rather than never. */
void AStreetMode::TickGate(float DeltaSeconds)
{
	GateAge += DeltaSeconds;
	++GateFrames;
	if (!bGateOpen)
	{
		FString Busy;
		GateQuiet = MALightingWorldReady(&Busy) ? GateQuiet + 1 : 0;
		if ((GateFrames > 40 && GateQuiet > 20 && GateAge > 1.5f) || GateAge > 60.f)
		{
			bGateOpen = true;
			UE_LOG(LogMakeAlive, Display, TEXT("STREET ready after %.1f s, %d frames%s"), GateAge, GateFrames,
				GateAge > 60.f ? TEXT(" (gave up waiting)") : TEXT(""));
			if (!ShotsDir.IsEmpty())
			{
				DropGate(); // the pictures run: no fade in a picture
				Age = 0.f;
			}
		}
		return;
	}
	GateFade += DeltaSeconds;
	if (Gate)
	{
		Gate->SetBorderBackgroundColor(FLinearColor(0, 0, 0, FMath::Max(0.f, 1.f - GateFade / 0.7f)));
		if (GateFade > 0.7f)
		{
			DropGate();
		}
	}
}

/** The man on the left pavement, the woman on the right, up and down the near stretch from the moment of Start. */
void AStreetMode::SendSurvivorsWalking()
{
	for (int32 Which = 0; Which < 2; ++Which)
	{
		const float X = Which ? 560.f : -560.f;
		FActorSpawnParameters How;
		How.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		AWalkingSurvivor* One = GetWorld()->SpawnActor<AWalkingSurvivor>(
			FVector(X, -150.f, 130.f), FRotator(0, -90, 0), How);
		if (One)
		{
			One->Walk(Which == 1, FVector(X, -1800.f, 130.f));
			Walking.Add(One);
		}
	}
}

/** Both dressed, standing as tall as people, having walked along the pavement with their legs moving. */
void AStreetMode::CheckSurvivors()
{
	for (int32 Which = 0; Which < Walking.Num(); ++Which)
	{
		const AWalkingSurvivor* One = Walking[Which];
		const float Head = One->HeadHeight();
		const double Went = FVector::Dist2D(One->GetActorLocation(), WalkedFrom[Which]);
		const double Foot = FVector::Dist(One->FootPlace(), FootWas[Which]);
		const bool bOk = One->Wearing() && Head > 130.f && Head < 185.f && Went > 40 && Foot > 3;
		Failed += bOk ? 0 : 1;
		UE_LOG(LogMakeAlive, Display, TEXT("CHECK %s: %s walks (head bone %.0f cm up, went %.0f cm, a foot moved %.0f cm)"),
			bOk ? TEXT("PASS") : TEXT("FAIL"), Which ? TEXT("the woman") : TEXT("the man"), Head, Went, Foot);
	}
	if (Walking.Num() != 2)
	{
		++Failed;
		UE_LOG(LogMakeAlive, Display, TEXT("CHECK FAIL: %d survivors in the street"), Walking.Num());
	}
}

/** One walk through each front street door, and one into a front corner, which must stop. */
void AStreetMode::ReadTries(const FString& StreetJson)
{
	FString Text;
	TSharedPtr<FJsonObject> Street;
	if (!FFileHelper::LoadFileToString(Text, *StreetJson)
		|| !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Street))
	{
		UE_LOG(LogMakeAlive, Error, TEXT("CHECK FAIL: cannot read %s"), *StreetJson);
		FPlatformMisc::RequestExitWithStatus(false, 1);
		return;
	}
	for (const TSharedPtr<FJsonValue>& Value : Street->GetArrayField(TEXT("buildings")))
	{
		const TSharedPtr<FJsonObject> Building = Value->AsObject();
		for (const TSharedPtr<FJsonValue>& DoorValue : Building->GetArrayField(TEXT("doors")))
		{
			const TSharedPtr<FJsonObject> Door = DoorValue->AsObject();
			if (!Door->GetBoolField(TEXT("front")))
			{
				continue;
			}
			// The street's data: metres, Y up. Here: centimetres, (x, z, y).
			const TArray<TSharedPtr<FJsonValue>> At = Door->GetArrayField(TEXT("at"));
			const TArray<TSharedPtr<FJsonValue>> Out = Door->GetArrayField(TEXT("normal"));
			const FVector Outward(Out[0]->AsNumber(), Out[1]->AsNumber(), 0);
			const FVector Spot(At[0]->AsNumber() * 100, At[2]->AsNumber() * 100, 150);
			Tries.Add({ Building->GetStringField(TEXT("id")) + TEXT(" door"), Spot + Outward * 180, -Outward, true });
			break;
		}
	}
	// A wall must stop you: the first building's front, near the corner of its footprint.
	const TSharedPtr<FJsonObject> First = Street->GetArrayField(TEXT("buildings"))[0]->AsObject();
	const TArray<TSharedPtr<FJsonValue>> Corner = First->GetArrayField(TEXT("footprint"))[0]->AsArray();
	Tries.Add({ First->GetStringField(TEXT("id")) + TEXT(" wall"),
		FVector(-600, Corner[1]->AsNumber() * 100 - 35, 150), FVector(-1, 0, 0), false });
}

void AStreetMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Gate)
	{
		TickGate(DeltaSeconds);
		if (!ShotsDir.IsEmpty() && !bGateOpen)
		{
			return; // the pictures run starts its clock when the street is ready
		}
	}
	if (Tries.Num() > 0)
	{
		TickCheck(DeltaSeconds);
	}
	else if (!ShotsDir.IsEmpty())
	{
		TickShots(DeltaSeconds);
	}
}

void AStreetMode::TickCheck(float DeltaSeconds)
{
	AWalker* Walker = Cast<AWalker>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (!Walker)
	{
		return;
	}
	if (bRoutes)
	{
		if (Routes.Tick(Walker, DeltaSeconds))
		{
			const int32 Bad = Failed + Routes.Failed;
			UE_LOG(LogMakeAlive, Display, TEXT("CHECK DONE: %d failed of %d"), Bad,
				Tries.Num() + 6 + Routes.Passed + Routes.Failed);
			FPlatformMisc::RequestExitWithStatus(false, Bad ? 1 : 0);
			Tries.Reset();
		}
		return;
	}
	Age += DeltaSeconds;
	if (Index < 0 && WalkedFrom.IsEmpty() && Age > 0.5f)
	{
		for (AWalkingSurvivor* One : Walking)
		{
			// Nothing is drawn in this run: the bones are still to be worked out.
			One->GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			WalkedFrom.Add(One->GetActorLocation());
			FootWas.Add(One->FootPlace());
		}
	}
	if (Index >= 0)
	{
		Walker->AddMovementInput(Tries[Index].Into, 1.f);
	}
	if (Age < (Index < 0 ? 2.f : 1.5f))
	{
		return;
	}
	if (Index < 0)
	{
		if (ViewStep == 0)
		{
			const bool bGrounded = Walker->GetCharacterMovement()->IsMovingOnGround();
			Failed += bGrounded ? 0 : 1;
			UE_LOG(LogMakeAlive, Display, TEXT("CHECK %s: standing at the start (z %.0f)"),
				bGrounded ? TEXT("PASS") : TEXT("FAIL"), Walker->GetActorLocation().Z);
			CheckSurvivors();
		}
		if (!TickViews(Walker, DeltaSeconds))
		{
			return;
		}
	}
	else
	{
		const FTry& Try = Tries[Index];
		const double Went = FVector::DotProduct(Walker->GetActorLocation() - Try.From, Try.Into);
		// A door: 180 cm ahead, and past 265 the whole body (radius 40) is through the 45 cm wall.
		// The wall: its face is 300 cm ahead, so the body stops at 260.
		const bool bOk = Try.bShouldPass ? Went > 265 : Went < 270;
		Failed += bOk ? 0 : 1;
		UE_LOG(LogMakeAlive, Display, TEXT("CHECK %s: %s, walked %.0f cm, z %.0f"),
			bOk ? TEXT("PASS") : TEXT("FAIL"), *Try.Name, Went, Walker->GetActorLocation().Z);
	}
	Age = 0.f;
	if (++Index >= Tries.Num())
	{
		bRoutes = true;
		return;
	}
	Walker->GetCharacterMovement()->StopMovementImmediately();
	Walker->SetActorLocation(Tries[Index].From, false, nullptr, ETeleportType::TeleportPhysics);
}

/** The player's body and both views: run in third person, back to first, crouch. True when done. */
bool AStreetMode::TickViews(AWalker* Walker, float DeltaSeconds)
{
	auto Say = [this](bool bOk, const FString& What)
	{
		Failed += bOk ? 0 : 1;
		UE_LOG(LogMakeAlive, Display, TEXT("CHECK %s: %s"), bOk ? TEXT("PASS") : TEXT("FAIL"), *What);
	};
	ViewAge += DeltaSeconds;
	if (ViewStep == 0)
	{
		Walker->GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		PlayerFoot = Walker->FootPlace();
		FootSwing = 0.0;
		Walker->ToggleView();
		ViewStep = 1;
		ViewAge = 0.f;
	}
	else if (ViewStep == 1)
	{
		Walker->AddMovementInput(Walker->GetActorForwardVector(), 1.f);
		FootSwing = FMath::Max(FootSwing, FVector::Dist(Walker->FootPlace(), PlayerFoot));
		if (ViewAge > 1.f)
		{
			Say(Walker->Wearing() && FootSwing > 10, FString::Printf(TEXT("your body runs (a foot swung %.0f cm)"), FootSwing));
			Say(Walker->CameraDistance() > 150, FString::Printf(TEXT("V: third person (camera %.0f cm back)"), Walker->CameraDistance()));
			Walker->ToggleView();
			Walker->Crouch();
			ViewStep = 2;
			ViewAge = 0.f;
		}
	}
	else if (ViewAge > 1.5f)
	{
		const double Floor = Walker->GetActorLocation().Z - Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		const double Foot = Walker->GetMesh()->GetSocketLocation(TEXT("foot_l")).Z - Floor;
		Say(Walker->CameraDistance() < 25 && Walker->IsCrouched() && Foot > -5 && Foot < 30,
			FString::Printf(TEXT("V again: first person, crouched (camera %.0f cm, foot %.0f cm up)"), Walker->CameraDistance(), Foot));
		Walker->UnCrouch();
		return true;
	}
	return false;
}

/** After the walkers' pictures: yourself, from the eyes and from behind, standing and running. */
void AStreetMode::TickPlayerShots(float Since)
{
	AWalker* Walker = Cast<AWalker>(UGameplayStatics::GetPlayerPawn(this, 0));
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	struct FMine { const TCHAR* Name; bool bBehind, bRun; float Pitch; };
	static const FMine Mine[] = {
		{ TEXT("eyes_down"), false, false, -65 }, { TEXT("eyes_running"), false, true, -25 },
		{ TEXT("behind"), true, false, -10 }, { TEXT("behind_running"), true, true, -10 },
	};
	const int32 Now = FMath::FloorToInt32(Since / 3.f);
	if (!Walker || !Player || Now >= UE_ARRAY_COUNT(Mine))
	{
		FPlatformMisc::RequestExit(false);
		return;
	}
	const FMine& View = Mine[Now];
	if (MineStep == Now)
	{
		++MineStep;
		Player->SetViewTarget(Walker);
		Walker->GetCharacterMovement()->StopMovementImmediately();
		Walker->SetActorLocation(FVector(0, 320, 100), false, nullptr, ETeleportType::TeleportPhysics);
		Player->SetControlRotation(FRotator(View.Pitch, -90, 0));
		if (View.bBehind != (Walker->CameraDistance() > 100))
		{
			Walker->ToggleView();
		}
	}
	if (View.bRun)
	{
		Walker->AddMovementInput(FVector(0, -1, 0), 1.f);
	}
	if (Shot == Now && Since - 3.f * Now > 1.5f)
	{
		++Shot;
		FScreenshotRequest::RequestScreenshot(ShotsDir / FString(TEXT("player_")) + View.Name + TEXT(".png"), false, false);
	}
}

void AStreetMode::TickShots(float DeltaSeconds)
{
	Age += DeltaSeconds;
	if (Age > 2.f && !bShot)
	{
		Frames += 1;
		Timed += FApp::GetDeltaTime();
		if (Age > 3.5f)
		{
			bShot = true;
			UE_LOG(LogMakeAlive, Display, TEXT("SHOT street, %.1f ms a frame"), 1000.f * Timed / Frames);
			FScreenshotRequest::RequestScreenshot(ShotsDir / TEXT("street.png"), true, false);
		}
	}
	if (Age < 5.f || Walking.Num() != 2)
	{
		if (Age > 5.f)
		{
			FPlatformMisc::RequestExit(false);
		}
		return;
	}
	// Close pictures of the two walking: each whole from the front and the side, each face.
	struct FView { const TCHAR* Name; int32 Who; float Ahead, Aside, Height, At, Fov; };
	static const FView Views[] = {
		{ TEXT("male_front"), 0, 330, 90, 120, 95, 50 }, { TEXT("male_side"), 0, 40, 330, 110, 95, 50 },
		{ TEXT("male_face"), 0, 85, 22, 168, 168, 38 },
		{ TEXT("female_front"), 1, 330, -90, 120, 90, 50 }, { TEXT("female_side"), 1, 40, -330, 110, 90, 50 },
		{ TEXT("female_face"), 1, 85, -22, 157, 156, 38 },
	};
	const int32 Now = FMath::FloorToInt32((Age - 5.f) / 2.5f);
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Player)
	{
		FPlatformMisc::RequestExit(false);
		return;
	}
	if (Now >= UE_ARRAY_COUNT(Views))
	{
		if (MineStep == 0)
		{
			Shot = 0;
		}
		TickPlayerShots(Age - 5.f - 2.5f * UE_ARRAY_COUNT(Views));
		return;
	}
	if (!Portrait)
	{
		Portrait = GetWorld()->SpawnActor<ACameraActor>();
		Portrait->GetCameraComponent()->bConstrainAspectRatio = false;
	}
	const FView& View = Views[Now];
	const AWalkingSurvivor* One = Walking[View.Who];
	const FVector Feet = One->GetActorLocation() - FVector(0, 0, 90);
	const FVector From = Feet + One->GetActorForwardVector() * View.Ahead + One->GetActorRightVector() * View.Aside
		+ FVector(0, 0, View.Height);
	Portrait->SetActorLocationAndRotation(From, (Feet + FVector(0, 0, View.At) - From).Rotation());
	Portrait->GetCameraComponent()->SetFieldOfView(View.Fov);
	Player->SetViewTarget(Portrait);
	if (Shot == Now && Age - 5.f - 2.5f * Now > 1.8f)
	{
		++Shot;
		FScreenshotRequest::RequestScreenshot(ShotsDir / FString(TEXT("survivors_")) + View.Name + TEXT(".png"), false, false);
	}
}
