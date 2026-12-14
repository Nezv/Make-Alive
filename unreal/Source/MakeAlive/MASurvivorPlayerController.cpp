#include "MASurvivorPlayerController.h"

#include "Camera/CameraActor.h"
#include "Camera/PlayerCameraManager.h"
#include "Cards.h"
#include "Dice.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerState.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "MAGameState.h"
#include "MASurvivorAIController.h"
#include "MASurvivorCharacter.h"
#include "MASurvivorHud.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAGroupSwitch, Log, All);

namespace
{
	/** P110: how long the slow pull-back over a fallen possessed survivor runs (s). */
	constexpr float DeathCameraSeconds = 2.5f;
	/** P110: how far past the corpse (cm) and how high (cm) the pull-back ends. */
	constexpr float DeathCameraPullBackCm = 550.f;
	constexpr float DeathCameraRiseCm = 190.f;
	/** P110: the camera manager's blend into (and out of) the death camera (s). */
	constexpr float DeathCamBlendSeconds = 0.35f;
}

void AMASurvivorPlayerController::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);

	if (!IsLocalController())
	{
		return;
	}

	if (!SurvivalHud.IsValid())
	{
		SurvivalHud = MakeShared<FMASurvivorHud>();
	}
	SurvivalHud->Update(*this, DeltaTime);
	TickFallenWatch(); // P110: a new fallen record for our pawn starts the death cinematic below

	if (!Menu.IsValid() && !bDeathCinematic && WasInputKeyJustPressed(EKeys::Tab))
	{
		OpenSwitchMenu();
	}

	if (Menu.IsValid())
	{
		const int32 Turn = (WasInputKeyJustPressed(EKeys::MouseScrollDown) ? 1 : 0)
			- (WasInputKeyJustPressed(EKeys::MouseScrollUp) ? 1 : 0);
		if (Turn != 0)
		{
			StepSwitchChoice(Turn);
		}
		if (WasInputKeyJustReleased(EKeys::Tab) || !IsInputKeyDown(EKeys::Tab))
		{
			const int32 Picked = Choice;
			CloseSwitchMenu();
			SwitchToIndex(Picked);
		}
	}

	TickDeathCinematic(DeltaTime); // P110
}

void AMASurvivorPlayerController::EndPlay(const EEndPlayReason::Type Reason)
{
	CloseSwitchMenu();
	if (ACameraActor* Cam = DeathCamActor.Get())
	{
		Cam->Destroy();
	}
	DeathCamActor.Reset();
	bShowMouseCursor = false; // P110: the wipe screen's cursor never outlives the controller
	SurvivalHud.Reset();
	Super::EndPlay(Reason);
}

void AMASurvivorPlayerController::SetPawn(APawn* InPawn)
{
	if (APawn* PrevPawn = GetPawn(); PrevPawn && PrevPawn != InPawn)
	{
		PrevPawn->Tags.Remove(TEXT("WheelTaken"));
	}
	Super::SetPawn(InPawn);
	// P110: possession reached a new survivor after the death cinematic: blend back to the pawn's
	// own camera and take the pull-back camera away. The null step between the two possessions
	// (InPawn null) is not the handoff landing, so it leaves the cinematic running.
	if (InPawn && bDeathCinematic && InPawn != DeathFallenPawn.Get())
	{
		SetViewTargetWithBlend(InPawn, DeathCamBlendSeconds + 0.1f, VTBlend_Linear);
		if (ACameraActor* Cam = DeathCamActor.Get())
		{
			Cam->Destroy();
		}
		DeathCamActor.Reset();
		bDeathCinematic = false;
		DeathFallenPawn.Reset();
		DeathCinematicLeft = 0.f;
	}
	if (SurvivalHud.IsValid())
	{
		SurvivalHud->Show(GetPawn());
	}
	if (Menu.IsValid() && InPawn)
	{
		InPawn->Tags.AddUnique(TEXT("WheelTaken"));
	}
}

int32 AMASurvivorPlayerController::PlayingIndex() const
{
	const AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	if (!GS)
	{
		return INDEX_NONE;
	}
	const APawn* CurrentPawn = GetPawn();
	const TArray<TObjectPtr<ASurvivorCharacter>>& Community = GS->GetCommunity();
	for (int32 I = 0; I < Community.Num(); ++I)
	{
		if (Community[I].Get() == CurrentPawn)
		{
			return I;
		}
	}
	return INDEX_NONE;
}

void AMASurvivorPlayerController::OpenSwitchMenu()
{
	if (Menu.IsValid() || !IsLocalController())
	{
		return;
	}
	AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	// P110: nowhere to switch when at most one survivor lives, and no wheel over the death cinematic.
	if (!GS || GS->LivingCount() <= 1 || bDeathCinematic)
	{
		return;
	}
	ULocalPlayer* Local = GetLocalPlayer();
	UGameViewportClient* Viewport = Local && Local->ViewportClient ? Local->ViewportClient.Get() : (GEngine ? GEngine->GameViewport.Get() : nullptr);
	if (!Viewport)
	{
		return;
	}

	const TArray<TObjectPtr<ASurvivorCharacter>>& Community = GS->GetCommunity();
	const int32 CurrentIdx = PlayingIndex();
	Choice = CurrentIdx != INDEX_NONE ? CurrentIdx : 0;

	const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
	TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
	for (int32 I = 0; I < Community.Num(); ++I)
	{
		ASurvivorCharacter* Who = Community[I].Get();
		if (!Who)
		{
			continue;
		}
		const bool bMe = (Who == GetPawn());
		const bool bOtherPlayer = (Who->GetPlayerState() != nullptr && !bMe);
		const bool bDead = GS->IsSurvivorDead(Who); // P110: the fallen stay on the wheel, crossed out
		const TCHAR* Header = bDead ? TEXT("Fallen") : (bMe ? TEXT("You") : (bOtherPlayer ? TEXT("In Use") : TEXT(" ")));
		const FLinearColor HeaderColour = bDead
			? FLinearColor(0.3f, 0.3f, 0.3f)
			: (bMe ? FLinearColor(1.f, 0.62f, 0.08f)
				: (bOtherPlayer ? FLinearColor(0.55f, 0.55f, 0.55f) : FLinearColor(1.f, 0.62f, 0.08f)));
		const FRolledSurvivor& Profile = Who->GetProfile();

		TWeakObjectPtr<AMASurvivorPlayerController> Self(this);
		Row->AddSlot().AutoWidth().Padding(10, 0)
		[
			SNew(SBorder).BorderImage(White).Padding(4)
			.BorderBackgroundColor_Lambda([Self, I, bOtherPlayer, bDead]() -> FSlateColor
			{
				if (!Self.IsValid() || Self->Choice != I)
				{
					return FLinearColor(0.f, 0.f, 0.f, 0.f);
				}
				return bDead ? FLinearColor(0.35f, 0.35f, 0.35f) : (bOtherPlayer ? FLinearColor(0.45f, 0.45f, 0.45f) : FLinearColor(1.f, 0.62f, 0.08f));
			})
			[
				SNew(SBorder).BorderImage(White)
				.BorderBackgroundColor(bDead ? FLinearColor(0.08f, 0.08f, 0.08f, 0.85f) : (bOtherPlayer ? FLinearColor(0.05f, 0.05f, 0.05f, 0.7f) : FLinearColor(0.f, 0.f, 0.f, 0.85f)))
				.ColorAndOpacity(bDead ? FLinearColor(0.3f, 0.3f, 0.3f, 0.75f) : (bOtherPlayer ? FLinearColor(0.45f, 0.45f, 0.45f, 0.55f) : FLinearColor::White))
				.Padding(18, 14)
				[
					SNew(SBox).WidthOverride(250)
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
							[SurvivorCards::Words(Header, 16, HeaderColour, "Bold")]
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 2, 0, 8)
							[SurvivorCards::Words(UDiceWardrobe::Describe(Profile), 11, bDead ? FLinearColor(0.45f, 0.45f, 0.45f) : FLinearColor::White)]
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
							[
								// P110: the fallen card keeps its stats, struck through in dark grey.
								SNew(SOverlay)
								+ SOverlay::Slot()[SurvivorCards::Card(Profile)]
								+ SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Center)
									[
										SNew(SBox).HeightOverride(5)
										.Visibility(bDead ? EVisibility::Visible : EVisibility::Collapsed)
										[
											SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.28f, 0.28f, 0.28f))
										]
									]
							]
					]
				]
			]
		];
	}

	Menu = SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0, 0, 0, 90))
		.Visibility(EVisibility::HitTestInvisible)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[Row]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 12, 0, 0)
				[SurvivorCards::Words(TEXT("Turn the mouse wheel to choose, let go of TAB to switch"), 13, FLinearColor(0.8f, 0.8f, 0.8f))]
		];

	Viewport->AddViewportWidgetContent(Menu.ToSharedRef(), 20);
	MenuViewport = Viewport;
	if (APawn* CurrentPawn = GetPawn())
	{
		CurrentPawn->Tags.AddUnique(TEXT("WheelTaken"));
	}
}

void AMASurvivorPlayerController::CloseSwitchMenu()
{
	if (Menu.IsValid())
	{
		if (UGameViewportClient* Viewport = MenuViewport.Get())
		{
			Viewport->RemoveViewportWidgetContent(Menu.ToSharedRef());
		}
		else if (GEngine && GEngine->GameViewport)
		{
			GEngine->GameViewport->RemoveViewportWidgetContent(Menu.ToSharedRef());
		}
		Menu.Reset();
		MenuViewport.Reset();
	}
	if (APawn* CurrentPawn = GetPawn())
	{
		CurrentPawn->Tags.Remove(TEXT("WheelTaken"));
	}
}

void AMASurvivorPlayerController::StepSwitchChoice(int32 Delta)
{
	const AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	const int32 Count = GS ? GS->GetCommunity().Num() : 0;
	if (!GS || Count == 0)
	{
		return;
	}
	// P110: the wheel steps over the fallen (they show crossed out, but nothing can switch to them).
	for (int32 Step = 1; Step <= Count; ++Step)
	{
		const int32 I = ((Choice + Delta * Step) % Count + Count) % Count;
		ASurvivorCharacter* Candidate = GS->GetCommunity()[I].Get();
		if (Candidate && !GS->IsSurvivorDead(Candidate))
		{
			Choice = I;
			return;
		}
	}
}

bool AMASurvivorPlayerController::SwitchToIndex(int32 Index)
{
	const AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	if (!GS || !GS->GetCommunity().IsValidIndex(Index))
	{
		return false;
	}
	ASurvivorCharacter* Target = GS->GetCommunity()[Index].Get();
	if (!Target || Target == GetPawn() || Target->GetPlayerState() != nullptr || GS->IsSurvivorDead(Target) || bDeathCinematic)
	{
		return false;
	}
	Server_SwitchToSurvivor(Target);
	return true;
}

void AMASurvivorPlayerController::Server_SwitchToSurvivor_Implementation(ASurvivorCharacter* Target)
{
	AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	ASurvivorCharacter* Current = Cast<ASurvivorCharacter>(GetPawn());
	if (!GS || !Target || !Current || Target == Current)
	{
		return;
	}
	if (!GS->GetCommunity().Contains(Target) || Target->GetPlayerState() != nullptr || GS->IsSurvivorDead(Target))
	{
		return;
	}
	if (Cast<APlayerController>(Target->GetController()) != nullptr)
	{
		return;
	}
	if (Current->IsClimbing() || !Current->GetCharacterMovement()->IsMovingOnGround())
	{
		return;
	}
	if (Current->IsCrouched())
	{
		Current->GetCharacterMovement()->bWantsToCrouch = false;
		Current->GetCharacterMovement()->UnCrouch(false);
		if (Current->IsCrouched())
		{
			return;
		}
	}

	const FRotator CurrentFacing(0.f, GetControlRotation().Yaw, 0.f);
	const FRotator TargetFacing(0.f, Target->GetActorRotation().Yaw, 0.f);

	// P185: the hand-over lands mid-stride: possession itself stops the pawn (HandlePossessionLost in
	// UnPossessed, and the AI's OnPossess), so its velocity is kept here and given back below.
	const FVector PreservedVelocity = Current->GetCharacterMovement()->Velocity;

	Current->GetCharacterMovement()->StopMovementImmediately();
	Target->GetCharacterMovement()->StopMovementImmediately();
	Current->SetActorRotation(CurrentFacing);

	AController* TargetOldController = Target->GetController();
	AMASurvivorAIController* RecycledAI = Cast<AMASurvivorAIController>(TargetOldController);
	if (TargetOldController)
	{
		TargetOldController->UnPossess();
	}

	UnPossess();

	if (!RecycledAI && GetWorld())
	{
		RecycledAI = GetWorld()->SpawnActor<AMASurvivorAIController>();
	}
	if (RecycledAI)
	{
		RecycledAI->Possess(Current);
		Current->SetActorRotation(CurrentFacing);
		// P185: the previous survivor is already a companion of the new one, still in its stride.
		RecycledAI->BeginFollowAfterHandover(Target, PreservedVelocity);
	}

	Possess(Target);
	SetControlRotation(TargetFacing);
	ClientSetRotation(TargetFacing, false);
	Target->SettleView();

	UE_LOG(LogMAGroupSwitch, Display, TEXT("GROUP %s switched to survivor %s"), *GetName(), *Target->GetName());
}

// ---------------------------------------------------------------------------------------------------------------------
// P110: permadeath handoff. The game state marks the fallen (replicated); this local controller only reacts: the
// sting hook is the FallenWatch poll below plus the game state's OnSurvivorFallen delegate (no sting asset or
// playback exists yet to play here).

void AMASurvivorPlayerController::TickFallenWatch()
{
	AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	if (!GS)
	{
		return;
	}

	// The wipe's mouse: up for the summary button once the last pull-back has settled (the overlay
	// waits for it too, in the HUD), and the switch wheel never overlaps either.
	const bool bWipeShown = GS->IsCommunityWiped() && (!bDeathCinematic || DeathCinematicLeft <= 0.f);
	if (bWipeShown != bWipeCursorShown)
	{
		bWipeCursorShown = bWipeShown;
		bShowMouseCursor = bWipeShown;
		if (bWipeShown)
		{
			CloseSwitchMenu();
		}
	}

	const TArray<FMAFallenSurvivor>& Fallen = GS->GetFallen();
	while (SeenFallenCount < Fallen.Num())
	{
		const FMAFallenSurvivor& Record = Fallen[SeenFallenCount++];
		ASurvivorCharacter* Who = Record.Survivor.Get();
		UE_LOG(LogMAGroupSwitch, Display, TEXT("SURVIVOR FALLEN %s (%s)"), Who ? *Who->GetName() : TEXT("?"), *Record.CauseText);
		if (Who && Who == GetPawn())
		{
			BeginDeathCinematic(Who);
		}
	}
}

void AMASurvivorPlayerController::BeginDeathCinematic(ASurvivorCharacter* FallenPawn)
{
	if (bDeathCinematic || !FallenPawn || !GetWorld())
	{
		return;
	}
	CloseSwitchMenu();
	bDeathCinematic = true;
	DeathFallenPawn = FallenPawn;
	DeathCinematicLeft = DeathCameraSeconds;
	DeathCamCorpse = FallenPawn->GetActorLocation() + FVector(0.f, 0.f, 60.f);

	const APlayerCameraManager* Cameras = PlayerCameraManager;
	DeathCamStart = Cameras ? Cameras->GetCameraLocation() : DeathCamCorpse + FVector(0.f, 0.f, DeathCameraRiseCm);

	FVector Away = DeathCamStart - DeathCamCorpse;
	Away.Z = 0.f;
	if (Away.IsNearlyZero())
	{
		Away = -FallenPawn->GetActorForwardVector();
		Away.Z = 0.f;
	}
	Away = Away.GetSafeNormal();
	DeathCamEnd = DeathCamCorpse + Away * DeathCameraPullBackCm + FVector(0.f, 0.f, DeathCameraRiseCm);

	// The pull-back is a local camera actor: the corpse's own camera keeps its place under it, and
	// only this machine ever sees the actor (it does not replicate).
	ACameraActor* Cam = GetWorld()->SpawnActor<ACameraActor>(DeathCamStart, (DeathCamCorpse - DeathCamStart).Rotation());
	if (Cam)
	{
		DeathCamActor = Cam;
		SetViewTargetWithBlend(Cam, DeathCamBlendSeconds, VTBlend_Linear);
	}
}

void AMASurvivorPlayerController::TickDeathCinematic(float DeltaSeconds)
{
	if (!bDeathCinematic)
	{
		return;
	}
	DeathCinematicLeft -= DeltaSeconds;

	if (ACameraActor* Cam = DeathCamActor.Get())
	{
		const float Raw = FMath::Clamp(1.f - FMath::Max(DeathCinematicLeft, 0.f) / DeathCameraSeconds, 0.f, 1.f);
		const float Alpha = Raw * Raw * (3.f - 2.f * Raw); // smoothstep: slow away, slow settle, never a snap
		const FVector Pos = FMath::Lerp(DeathCamStart, DeathCamEnd, Alpha);
		Cam->SetActorLocationAndRotation(Pos, (DeathCamCorpse - Pos).Rotation(), false, nullptr, ETeleportType::TeleportPhysics);
	}
	if (DeathCinematicLeft > 0.f)
	{
		return;
	}

	// The pull-back is done. On a wipe the view freezes here and the HUD's summary takes the screen;
	// otherwise possession passes on. Nothing below may touch this controller's members after the
	// RPC: on the listen host it lands inside this call and SetPawn clears the cinematic first.
	AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	if (!GS || GS->IsCommunityWiped())
	{
		return;
	}
	ASurvivorCharacter* Target = GS->FindNextLiving(DeathFallenPawn.Get());
	if (!Target)
	{
		return; // every living survivor is held by another player: retry next tick until one frees up
	}
	Server_HandoffAfterDeath(Target);
}

void AMASurvivorPlayerController::Server_HandoffAfterDeath_Implementation(ASurvivorCharacter* Target)
{
	AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	ASurvivorCharacter* Current = Cast<ASurvivorCharacter>(GetPawn());
	if (!GS || !Target || !Current || Target == Current)
	{
		return;
	}
	// Only from the fallen pawn, only to a living, unheld survivor. The living switch RPC's ground
	// and climb guards would refuse a ragdoll outright; they do not apply to a corpse.
	if (!GS->IsSurvivorDead(Current) || !GS->IsLiving(Target) || Target->GetPlayerState() != nullptr)
	{
		return;
	}
	if (Cast<APlayerController>(Target->GetController()) != nullptr)
	{
		return;
	}

	const FRotator TargetFacing(0.f, Target->GetActorRotation().Yaw, 0.f);

	if (AController* TargetOldController = Target->GetController())
	{
		TargetOldController->UnPossess();
	}
	UnPossess(); // the corpse keeps no controller: no AI is recycled onto a ragdoll

	Possess(Target);
	SetControlRotation(TargetFacing);
	ClientSetRotation(TargetFacing, false);
	Target->SettleView();

	UE_LOG(LogMAGroupSwitch, Display, TEXT("HANDOFF %s to survivor %s after death"), *GetName(), *Target->GetName());
}

void AMASurvivorPlayerController::ReturnToMainMenuAfterWipe()
{
	AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	const bool bCleared = GS ? GS->ClearActiveSaveSlot() : false;
	UE_LOG(LogMAGroupSwitch, Display, TEXT("WIPE return to main menu: active save slot %s"), bCleared ? TEXT("cleared") : TEXT("had no file"));
	if (UWorld* World = GetWorld())
	{
		UGameplayStatics::OpenLevel(World, TEXT("/Game/Maps/Menu"));
	}
}
