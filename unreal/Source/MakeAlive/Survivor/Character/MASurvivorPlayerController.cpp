#include "Survivor/Character/MASurvivorPlayerController.h"

#include "Camera/CameraActor.h"
#include "Camera/PlayerCameraManager.h"
#include "UI/Cards.h"
#include "Survivor/Creation/Dice.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h" // P187: TActorIterator in FindTalkCandidate
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerState.h"
#include "Framework/Application/SlateApplication.h" // P187: focus back to the game viewport on close (Options pattern)
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Items/MAInventoryComponent.h" // P187: the trade swap's packs (RemoveItem/AddItem on the server)
#include "Game/MAGameState.h"
#include "Survivor/Companions/MASurvivorAIController.h"
#include "Survivor/Character/MASurvivorAttributes.h" // P187: a candidate/speaker's Health for the alive checks
#include "Survivor/Character/MASurvivorCharacter.h"
#include "UI/MASurvivorHud.h"
#include "NightGunsComponent.h" // P187: AimAlpha decides "right-click when not aiming"
#include "UI/MADialogueRadial.h"
#include "Vehicles/MADrivableVehicle.h" // P273: E gets in and out of a drivable car
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAGroupSwitch, Log, All);
DEFINE_LOG_CATEGORY_STATIC(LogMADialogue, Log, All); // P187

namespace
{
	/** P110: how long the slow pull-back over a fallen possessed survivor runs (s). */
	constexpr float DeathCameraSeconds = 2.5f;
	/** P110: how far past the corpse (cm) and how high (cm) the pull-back ends. */
	constexpr float DeathCameraPullBackCm = 550.f;
	constexpr float DeathCameraRiseCm = 190.f;
	/** P110: the camera manager's blend into (and out of) the death camera (s). */
	constexpr float DeathCamBlendSeconds = 0.35f;
	/** P187: how close a survivor must be to talk to them, cm (SPECS 2.8 / plan: 3.2 m). */
	constexpr float TalkRangeCm = 320.f;
	/** P187: the open card closes itself past this distance, cm (slack over TalkRangeCm for a drifting speaker). */
	constexpr float TalkCloseCm = 450.f;
	/** P187: the view-cone dot for "looking at" them (0.5: within 60 degrees of the control rotation). */
	constexpr float TalkConeDot = 0.5f;

	/** P187: our pawn is aiming (RMB sights up): a right-click then belongs to the guns, not to talking. T still talks. */
	bool PawnIsAiming(const APawn* Pawn)
	{
		const UNightGunsComponent* Guns = Pawn ? Pawn->FindComponentByClass<UNightGunsComponent>() : nullptr;
		return Guns && Guns->AimAlpha() > 0.5f;
	}

	/** P272: the crosshair's cone for a right-click talk (0.94: within ~20 degrees of the view). RMB is also how
	 *  you raise the gun, so T's wide cone (and its point-blank "beside you" case) made every first aim near a
	 *  companion open the card instead: at the start, where the three stand facing you 2.5 m ahead, and in a fight
	 *  with one at your shoulder. A right-click talks only when you are really pointing at them (SPECS 2.8:
	 *  "right click them"); T talks to anyone near you are looking towards. */
	constexpr float TalkClickConeDot = 0.94f;

	bool CrosshairOn(const AController& Player, const APawn* Held, const AActor* Candidate)
	{
		if (!Held || !Candidate)
		{
			return false;
		}
		const FVector EyeCm = Held->GetActorLocation() + FVector(0.f, 0.f, 150.f);
		const FVector ChestCm = Candidate->GetActorLocation() + FVector(0.f, 0.f, 110.f);
		return FVector::DotProduct((ChestCm - EyeCm).GetSafeNormal(), Player.GetControlRotation().Vector()) >= TalkClickConeDot;
	}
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

	// P187: a queued order/close from the card runs here, out of the widget's own Tick (see CloseDialogueNow).
	if (bPendingDialogueOrder || bPendingDialogueClose)
	{
		const bool bOrder = bPendingDialogueOrder;
		const EMACompanionOrder Order = PendingDialogueOrder;
		bPendingDialogueOrder = false;
		bPendingDialogueClose = false;
		if (bOrder)
		{
			if (ASurvivorCharacter* Speaker = TalkSpeaker.Get())
			{
				Server_DialogueOrder(Speaker, Order);
			}
		}
		CloseDialogueNow();
	}

	// P187: talk input and the open card. Right-click talks only when not aiming (the guns own an aimed
	// RMB); T always talks. While the card is up it owns the tick's input story (Esc/range/death close it).
	if (Dialogue.IsValid())
	{
		TickDialogueOpen();
	}
	else if (!Menu.IsValid() && !bDeathCinematic && GetWorld() && !UGameplayStatics::IsGamePaused(GetWorld()))
	{
		const bool bTalkKey = WasInputKeyJustPressed(EKeys::T);
		const bool bTalkClick = WasInputKeyJustPressed(EKeys::RightMouseButton) && !PawnIsAiming(GetPawn());
		if (bTalkKey || bTalkClick)
		{
			ASurvivorCharacter* Candidate = FindTalkCandidate();
			if (Candidate && (bTalkKey || CrosshairOn(*this, GetPawn(), Candidate))) // P272: a click needs the crosshair on them
			{
				TryOpenDialogue(Candidate);
			}
		}
		// P273: E at a drivable car's driver door gets in; E at the wheel gets out beside the door.
		if (WasInputKeyJustPressed(EKeys::E))
		{
			if (ASurvivorCharacter* Held = Cast<ASurvivorCharacter>(GetPawn()))
			{
				if (AMADrivableVehicle* Seat = AMADrivableVehicle::FindSeatOf(Held))
				{
					Server_UseVehicle(Seat, false);
				}
				else if (AMADrivableVehicle* Car = AMADrivableVehicle::FindEnterable(Held))
				{
					Server_UseVehicle(Car, true);
				}
			}
		}
	}

	if (!Menu.IsValid() && !Dialogue.IsValid() && !bDeathCinematic && WasInputKeyJustPressed(EKeys::Tab))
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
	bDialogueSilentClose = true; // P187: no talk RPC into a tearing-down world
	CloseDialogue();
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
	// P187: a conversation belongs to the pawn that opened it: any other possession (TAB, the death
	// handoff) closes the card and resumes its speaker.
	if (Dialogue.IsValid() && InPawn && InPawn != TalkOpenerPawn.Get())
	{
		CloseDialogue();
	}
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
	// P273: a survivor at the wheel of a car is neither walking nor climbing: TAB leaves them parked in it
	const bool bAtTheWheel = AMADrivableVehicle::FindSeatOf(Current) != nullptr;
	if (!bAtTheWheel && (Current->IsClimbing() || !Current->GetCharacterMovement()->IsMovingOnGround()))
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
	CloseDialogue(); // P187: nobody talks through the pull-back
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

// ---------------------------------------------------------------------------------------------------------------------
// P187: talk dialogue. The card is local UI; everything that moves the world (the speaker's pause, their
// order, the trade swap) is a Server RPC the server re-validates against the live pawns, so a client can
// neither order a stranger nor trade from across the street.

ASurvivorCharacter* AMASurvivorPlayerController::FindTalkCandidate() const
{
	ASurvivorCharacter* HeldPawn = Cast<ASurvivorCharacter>(GetPawn()); // not "Pawn": that is AController's member
	UWorld* World = GetWorld();
	if (!HeldPawn || !World)
	{
		return nullptr;
	}
	const AMAGameState* GS = World->GetGameState<AMAGameState>();
	const FVector EyeCm = HeldPawn->GetActorLocation() + FVector(0.f, 0.f, 150.f);
	const FVector Forward = GetControlRotation().Vector();

	ASurvivorCharacter* Best = nullptr;
	float BestScore = -TNumericLimits<float>::Max();
	for (TActorIterator<ASurvivorCharacter> It(World); It; ++It)
	{
		ASurvivorCharacter* Candidate = *It;
		if (!Candidate || Candidate == HeldPawn || Candidate->IsClimbing())
		{
			continue;
		}
		if (Cast<APlayerController>(Candidate->GetController()) != nullptr)
		{
			continue; // held by a player (ours excluded above): nobody to talk to
		}
		if (!Cast<AMASurvivorAIController>(Candidate->GetController()))
		{
			continue; // only AI survivors (companions and strays) answer: they hold the brain that pauses
		}
		if (GS && GS->IsSurvivorDead(Candidate))
		{
			continue;
		}
		if (const UMASurvivorAttributeSet* Vitals = Candidate->GetAttributes(); Vitals && Vitals->GetHealth() <= 0.f)
		{
			continue;
		}
		const FVector ChestCm = Candidate->GetActorLocation() + FVector(0.f, 0.f, 110.f);
		const float DistCm = static_cast<float>(FVector::Dist(HeldPawn->GetActorLocation(), Candidate->GetActorLocation()));
		if (DistCm > TalkRangeCm)
		{
			continue;
		}
		const FVector ToCandidate = (ChestCm - EyeCm).GetSafeNormal();
		const float Dot = Forward.IsNearlyZero() ? 0.f : static_cast<float>(FVector::DotProduct(ToCandidate, Forward));
		if (Dot < TalkConeDot && DistCm > 180.f)
		{
			continue; // not looking at them (point-blank beside you still counts: turn not required)
		}
		// A wall between us ends it: "looking at" through brick is not a conversation.
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(MATalkLine), false, HeldPawn);
		if (World->LineTraceSingleByChannel(Hit, EyeCm, ChestCm, ECC_Visibility, Params))
		{
			if (Hit.GetActor() != Candidate && static_cast<float>(Hit.Distance) < DistCm - 40.f)
			{
				continue;
			}
		}
		const float Score = Dot * 1000.f - DistCm; // most looked-at, then nearest
		if (Score > BestScore)
		{
			BestScore = Score;
			Best = Candidate;
		}
	}
	return Best;
}

void AMASurvivorPlayerController::TryOpenDialogue(ASurvivorCharacter* Speaker)
{
	ASurvivorCharacter* HeldPawn = Cast<ASurvivorCharacter>(GetPawn()); // not "Pawn": that is AController's member
	if (Dialogue.IsValid() || !Speaker || !HeldPawn || Speaker == HeldPawn || !IsLocalController())
	{
		return;
	}
	const AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	// Your community (the replicated roster) are companions with orders; everyone else the P269 spawner
	// tagged MANPCStray (and any other AI survivor) is a stray: greeted, never ordered.
	const bool bCompanion = GS && GS->GetCommunity().Contains(Speaker);

	Dialogue = MakeShared<FMADialogueRadial>(this, Speaker, bCompanion);
	TalkSpeaker = Speaker;
	TalkOpenerPawn = HeldPawn;
	Dialogue->Attach(*this);
	if (!Dialogue->IsAttached())
	{
		Dialogue.Reset(); // no viewport (a headless run): nothing was shown, paused or sent
		TalkSpeaker.Reset();
		TalkOpenerPawn.Reset();
		return;
	}
	SetInputMode(FInputModeUIOnly().SetWidgetToFocus(Dialogue->GetWidget()));
	bShowMouseCursor = true;
	Server_SetTalking(Speaker, true);
	UE_LOG(LogMADialogue, Display, TEXT("TALK %s with %s (%s): \"%s\""), *GetName(),
		*Speaker->GetName(), bCompanion ? TEXT("companion") : TEXT("stray"),
		*MADialogueLines::GreetingFor(Speaker, bCompanion));
}

void AMASurvivorPlayerController::TickDialogueOpen()
{
	if (WasInputKeyJustPressed(EKeys::Escape))
	{
		CloseDialogue();
		return;
	}
	ASurvivorCharacter* Speaker = TalkSpeaker.Get();
	ASurvivorCharacter* HeldPawn = Cast<ASurvivorCharacter>(GetPawn()); // not "Pawn": that is AController's member
	const AMAGameState* GS = GetWorld() ? GetWorld()->GetGameState<AMAGameState>() : nullptr;
	const UMASurvivorAttributeSet* Vitals = Speaker ? Speaker->GetAttributes() : nullptr;
	const bool bGone = !Speaker || !HeldPawn || HeldPawn != TalkOpenerPawn.Get()
		|| (GS && GS->IsSurvivorDead(Speaker))
		|| (Vitals && Vitals->GetHealth() <= 0.f)
		|| FVector::Dist(HeldPawn->GetActorLocation(), Speaker->GetActorLocation()) > TalkCloseCm;
	if (bGone)
	{
		CloseDialogue();
	}
}

void AMASurvivorPlayerController::CloseDialogue()
{
	// P187: queue it: the card's own Tick/clicks reach here, and taking the widget off the viewport from
	// inside its own Tick is not risked. PlayerTick runs CloseDialogueNow next frame (EndPlay is immediate).
	if (bDialogueSilentClose)
	{
		CloseDialogueNow();
	}
	else
	{
		bPendingDialogueClose = true;
	}
}

void AMASurvivorPlayerController::CloseDialogueNow()
{
	if (!Dialogue.IsValid())
	{
		return;
	}
	ASurvivorCharacter* Speaker = TalkSpeaker.Get();
	Dialogue.Reset(); // the card's destructor takes it off the viewport
	TalkSpeaker.Reset();
	TalkOpenerPawn.Reset();

	if (!bDialogueSilentClose && Speaker)
	{
		Server_SetTalking(Speaker, false); // reliable, in order after any order RPC just sent
	}
	// P187: opening via RMB/T can leave the guns' aim/trigger held from the press that opened us (the pawn's
	// EnhancedInput goes quiet in UIOnly): put them down before the game takes the mouse back.
	if (APawn* Held = GetPawn())
	{
		if (UNightGunsComponent* Guns = Held->FindComponentByClass<UNightGunsComponent>())
		{
			Guns->SetTrigger(false);
			Guns->SetAim(false);
		}
	}
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;
	FSlateApplication::Get().SetAllUserFocusToGameViewport();
}

FString AMASurvivorPlayerController::Dialogue_JoinUs()
{
	ASurvivorCharacter* Speaker = TalkSpeaker.Get();
	const FString Answer = MADialogueLines::JoinAnswerFor(Speaker);
	UE_LOG(LogMADialogue, Display, TEXT("TALK Join us? asked of %s: stub (recruiting is a later item), answered \"%s\""),
		Speaker ? *Speaker->GetName() : TEXT("?"), *Answer);
	return Answer;
}

void AMASurvivorPlayerController::Dialogue_ChooseOrder(EMACompanionOrder Order)
{
	// P187: queue it for the next PlayerTick (this arrives from the card's own Tick): one click is still the
	// whole reply (SPECS 2.8) — the order RPC and the close land together next frame, the ack logged server-side.
	if (!Dialogue.IsValid())
	{
		return;
	}
	PendingDialogueOrder = Order;
	bPendingDialogueOrder = true;
}

void AMASurvivorPlayerController::Dialogue_TradeItem(FName ItemId, bool bGiveToSpeaker)
{
	if (ASurvivorCharacter* Speaker = TalkSpeaker.Get())
	{
		Server_DialogueTrade(Speaker, ItemId, bGiveToSpeaker);
	}
}

bool AMASurvivorPlayerController::ValidateTalkSpeaker(ASurvivorCharacter* Speaker, bool bRequireNearby, bool& bOutIsCompanion) const
{
	bOutIsCompanion = false;
	ASurvivorCharacter* HeldPawn = Cast<ASurvivorCharacter>(GetPawn()); // not "Pawn": that is AController's member
	UWorld* World = GetWorld();
	if (!HeldPawn || !Speaker || Speaker == HeldPawn || !World)
	{
		return false;
	}
	if (Cast<APlayerController>(Speaker->GetController()) != nullptr)
	{
		return false; // held by a player: not a talker
	}
	if (!Cast<AMASurvivorAIController>(Speaker->GetController()))
	{
		return false; // no brain to pause, order or trade with
	}
	if (Speaker->IsClimbing())
	{
		return false;
	}
	const AMAGameState* GS = World->GetGameState<AMAGameState>();
	if (GS && GS->IsSurvivorDead(Speaker))
	{
		return false;
	}
	if (const UMASurvivorAttributeSet* Vitals = Speaker->GetAttributes(); Vitals && Vitals->GetHealth() <= 0.f)
	{
		return false;
	}
	if (bRequireNearby && FVector::Dist(HeldPawn->GetActorLocation(), Speaker->GetActorLocation()) > TalkRangeCm)
	{
		return false;
	}
	bOutIsCompanion = GS && GS->GetCommunity().Contains(Speaker);
	return true;
}

void AMASurvivorPlayerController::Server_SetTalking_Implementation(ASurvivorCharacter* Speaker, bool bTalking)
{
	bool bCompanion = false;
	if (!ValidateTalkSpeaker(Speaker, bTalking, bCompanion))
	{
		return;
	}
	AMASurvivorAIController* Brain = Cast<AMASurvivorAIController>(Speaker->GetController());
	if (!Brain)
	{
		return;
	}
	if (bTalking)
	{
		Brain->BeginTalking(Cast<ASurvivorCharacter>(GetPawn()));
	}
	else
	{
		Brain->EndTalking();
	}
}

void AMASurvivorPlayerController::Server_DialogueOrder_Implementation(ASurvivorCharacter* Speaker, EMACompanionOrder Order)
{
	bool bCompanion = false;
	if (!ValidateTalkSpeaker(Speaker, true, bCompanion))
	{
		return;
	}
	if (!bCompanion)
	{
		UE_LOG(LogMADialogue, Warning, TEXT("TALK order %s rejected: %s is not in the community (strays keep their own orders)"),
			*AMASurvivorAIController::OrderWord(Order), *Speaker->GetName());
		return;
	}
	if (AMASurvivorAIController* Brain = Cast<AMASurvivorAIController>(Speaker->GetController()))
	{
		Brain->SetOrder(Order); // also ends the talk (SetOrderAtSpot clears it)
		UE_LOG(LogMADialogue, Display, TEXT("TALK order %s to %s: \"%s\""),
			*AMASurvivorAIController::OrderWord(Order), *Speaker->GetName(), *MADialogueLines::OrderAckFor(Order));
	}
}

void AMASurvivorPlayerController::Server_DialogueTrade_Implementation(ASurvivorCharacter* Speaker, FName ItemId, bool bGiveToSpeaker)
{
	bool bCompanion = false;
	if (!ValidateTalkSpeaker(Speaker, true, bCompanion) || ItemId.IsNone())
	{
		return;
	}
	if (!bCompanion && MADialogueLines::StrayRefusesTrade(Speaker))
	{
		UE_LOG(LogMADialogue, Display, TEXT("TALK trade refused by %s (their persona will not trade with strangers)"), *Speaker->GetName());
		return;
	}
	ASurvivorCharacter* HeldPawn = Cast<ASurvivorCharacter>(GetPawn()); // not "Pawn": that is AController's member
	UMAInventoryComponent* Mine = HeldPawn ? HeldPawn->GetInventory() : nullptr;
	UMAInventoryComponent* Theirs = Speaker->GetInventory();
	UMAInventoryComponent* Source = bGiveToSpeaker ? Mine : Theirs;
	UMAInventoryComponent* Destination = bGiveToSpeaker ? Theirs : Mine;
	if (!Source || !Destination)
	{
		return;
	}
	// The display name travels with the stack being given (AddItem keeps the existing one when merging).
	FText DisplayName;
	bool bFound = false;
	for (const FMAInventoryItem& Item : Source->GetItems())
	{
		if (Item.ItemId == ItemId && Item.Quantity > 0)
		{
			DisplayName = Item.DisplayName;
			bFound = true;
			break;
		}
	}
	if (!bFound)
	{
		return;
	}
	const int32 Moved = Source->RemoveItem(ItemId, 1); // exactly one, out first: nothing is duplicated
	if (Moved <= 0)
	{
		return;
	}
	Destination->AddItem(ItemId, DisplayName, Moved);
	UE_LOG(LogMADialogue, Display, TEXT("TALK trade: %s %d %s %s"), *GetName(), Moved, *ItemId.ToString(),
		bGiveToSpeaker ? *FString::Printf(TEXT("-> %s"), *Speaker->GetName()) : *FString::Printf(TEXT("<- %s"), *Speaker->GetName()));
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

void AMASurvivorPlayerController::Server_UseVehicle_Implementation(AMADrivableVehicle* Vehicle, bool bEnter)
{
	// P273: the car checks the door distance, the seat and the survivor itself (Enter/Exit run on the authority)
	ASurvivorCharacter* Held = Cast<ASurvivorCharacter>(GetPawn());
	if (!Vehicle || !Held)
	{
		return;
	}
	if (bEnter)
	{
		Vehicle->Enter(Held);
	}
	else if (Vehicle->GetDriver() == Held)
	{
		Vehicle->Exit();
	}
}
