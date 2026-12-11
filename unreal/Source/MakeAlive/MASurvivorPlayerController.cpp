#include "MASurvivorPlayerController.h"

#include "Cards.h"
#include "Dice.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerState.h"
#include "InputCoreTypes.h"
#include "MAGameState.h"
#include "MASurvivorAIController.h"
#include "MASurvivorCharacter.h"
#include "MASurvivorHud.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAGroupSwitch, Log, All);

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

	if (!Menu.IsValid() && WasInputKeyJustPressed(EKeys::Tab))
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
}

void AMASurvivorPlayerController::EndPlay(const EEndPlayReason::Type Reason)
{
	CloseSwitchMenu();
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
	if (!GS || GS->GetCommunity().Num() <= 1)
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
		const TCHAR* Header = bMe ? TEXT("You") : (bOtherPlayer ? TEXT("In Use") : TEXT(" "));
		const FLinearColor HeaderColour = bMe
			? FLinearColor(1.f, 0.62f, 0.08f)
			: (bOtherPlayer ? FLinearColor(0.55f, 0.55f, 0.55f) : FLinearColor(1.f, 0.62f, 0.08f));
		const FRolledSurvivor& Profile = Who->GetProfile();

		TWeakObjectPtr<AMASurvivorPlayerController> Self(this);
		Row->AddSlot().AutoWidth().Padding(10, 0)
		[
			SNew(SBorder).BorderImage(White).Padding(4)
			.BorderBackgroundColor_Lambda([Self, I, bOtherPlayer]() -> FSlateColor
			{
				if (!Self.IsValid() || Self->Choice != I)
				{
					return FLinearColor(0.f, 0.f, 0.f, 0.f);
				}
				return bOtherPlayer ? FLinearColor(0.45f, 0.45f, 0.45f) : FLinearColor(1.f, 0.62f, 0.08f);
			})
			[
				SNew(SBorder).BorderImage(White)
				.BorderBackgroundColor(bOtherPlayer ? FLinearColor(0.05f, 0.05f, 0.05f, 0.7f) : FLinearColor(0.f, 0.f, 0.f, 0.85f))
				.ColorAndOpacity(bOtherPlayer ? FLinearColor(0.45f, 0.45f, 0.45f, 0.55f) : FLinearColor::White)
				.Padding(18, 14)
				[
					SNew(SBox).WidthOverride(250)
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
							[SurvivorCards::Words(Header, 16, HeaderColour, "Bold")]
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 2, 0, 8)
							[SurvivorCards::Words(UDiceWardrobe::Describe(Profile), 11, FLinearColor::White)]
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
							[SurvivorCards::Card(Profile)]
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
	if (Count > 0)
	{
		Choice = ((Choice + Delta) % Count + Count) % Count;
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
	if (!Target || Target == GetPawn() || Target->GetPlayerState() != nullptr)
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
	if (!GS->GetCommunity().Contains(Target) || Target->GetPlayerState() != nullptr)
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
	}

	Possess(Target);
	SetControlRotation(TargetFacing);
	ClientSetRotation(TargetFacing, false);
	Target->SettleView();

	UE_LOG(LogMAGroupSwitch, Display, TEXT("GROUP %s switched to survivor %s"), *GetName(), *Target->GetName());
}
