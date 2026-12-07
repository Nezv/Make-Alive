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
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Layout/SUniformGridPanel.h"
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

	/** -MADiceSheet=<folder>: the pictures of S104, then quit. */
	FString SheetFolder()
	{
		FString Folder;
		FParse::Value(FCommandLine::Get(), TEXT("MADiceSheet="), Folder);
		return Folder;
	}

	TSharedRef<STextBlock> Words(const FString& Text, int32 Size, const FLinearColor& Colour, const char* Weight = "Regular")
	{
		return SNew(STextBlock).Text(FText::FromString(Text)).Font(FCoreStyle::GetDefaultFontStyle(Weight, Size)).ColorAndOpacity(Colour);
	}

	TSharedRef<SWidget> Square(float Side, const FLinearColor& Colour)
	{
		return SNew(SBox).WidthOverride(Side).HeightOverride(Side)
			[SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(Colour)];
	}

	TSharedRef<SWidget> Button(const FString& Text, TFunction<void()> Press, int32 Size = 20)
	{
		return SNew(SButton)
			.ContentPadding(FMargin(Size * 2.f, Size * 0.55f))
			.OnClicked_Lambda([Press]() { Press(); return FReply::Handled(); })
			[Words(Text, Size, FLinearColor::Black, "Bold")];
	}

	/** One survivor's card: the age and the four skills, each with five squares. No names (SPECS 2.10). */
	TSharedRef<SWidget> Card(const FRolledSurvivor& Who)
	{
		const FLinearColor Pale(0.75f, 0.75f, 0.75f);
		TSharedRef<SVerticalBox> Rows = SNew(SVerticalBox);
		Rows->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 6)
			[Words(FString::Printf(TEXT("Age %d  -  %.2f m"), Who.Age, Who.Height / 100.f), 14, FLinearColor::White, "Bold")];
		const TPair<const TCHAR*, int32> Skills[] = {
			{ TEXT("Cardio"), Who.Cardio }, { TEXT("Wits"), Who.Wits }, { TEXT("Fighting"), Who.Fighting }, { TEXT("Shooting"), Who.Shooting } };
		for (const TPair<const TCHAR*, int32>& Skill : Skills)
		{
			TSharedRef<SHorizontalBox> Line = SNew(SHorizontalBox);
			Line->AddSlot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(90)[Words(Skill.Key, 13, Pale)]];
			for (int32 Star = 0; Star < 5; ++Star)
			{
				Line->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(2, 0)
					[Square(12, Star < Skill.Value ? FLinearColor(1.f, 0.62f, 0.08f) : FLinearColor(0.08f, 0.08f, 0.08f))];
			}
			Rows->AddSlot().AutoHeight().Padding(0, 2)[Line];
		}
		return Rows;
	}

	/** A die face: nine places, the pips of 1 to 6. */
	TSharedRef<SWidget> Face(int32 Number)
	{
		static const int32 Pips[6] = { 0x010, 0x044, 0x054, 0x145, 0x155, 0x16D };
		TSharedRef<SUniformGridPanel> Grid = SNew(SUniformGridPanel).SlotPadding(FMargin(4));
		for (int32 Place = 0; Place < 9; ++Place)
		{
			const bool bPip = (Pips[Number - 1] >> Place) & 1;
			Grid->AddSlot(Place % 3, Place / 3)[Square(11, bPip ? FLinearColor::Black : FLinearColor::Transparent)];
		}
		return Grid;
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
	ShowTitle();
	if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
		Player->SetInputMode(FInputModeGameAndUI());
		Player->bShowMouseCursor = true;
	}
}

void AMenuMode::Put(const TSharedRef<SWidget>& Screen)
{
	if (!GEngine || !GEngine->GameViewport)
	{
		return;
	}
	if (Menu)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Menu.ToSharedRef());
	}
	Menu = Screen;
	GEngine->GameViewport->AddViewportWidgetContent(Screen);
}

void AMenuMode::ShowTitle()
{
	bDice = false;
	Put(SNew(SBorder)
		.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
		.BorderBackgroundColor(FLinearColor::Black)
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Center)
		.OnMouseButtonDown_Lambda([](const FGeometry&, const FPointerEvent&) { return FReply::Handled(); })
		[
			Button(TEXT("New Game"), [this]() { ShowDice(); }, 32)
		]);
}

void AMenuMode::ShowDice()
{
	bDice = true;
	if (!Stage)
	{
		Stage = GetWorld()->SpawnActor<ADiceStage>();
		if (Stage && !Stage->Build())
		{
			Stage->Destroy();
			Stage = nullptr;
		}
	}
	if (APlayerController* Player = GetWorld()->GetFirstPlayerController(); Player && Stage)
	{
		Player->SetViewTarget(Stage->Camera());
	}
	TSharedRef<SConstraintCanvas> Canvas = SNew(SConstraintCanvas);
	auto At = [&Canvas](float X, float Y, const FMargin& Offset, const TSharedRef<SWidget>& What)
	{
		Canvas->AddSlot().Anchors(FAnchors(X, Y)).Alignment(FVector2D(0.5f, 1.f)).Offset(Offset).AutoSize(true)[What];
	};
	// The three stand at a quarter, the middle and three quarters of the way across: their cards under their feet.
	for (int32 I = 0; I < 3; ++I)
	{
		At(0.27f + 0.23f * I, 1.f, FMargin(0, -108), SAssignNew(Cards[I], SBox));
	}
	At(0.5f, 1.f, FMargin(0, -18), SNew(SButton)
		.ContentPadding(FMargin(8))
		.ToolTipText(FText::FromString(TEXT("Roll all three (R)")))
		.OnClicked_Lambda([this]() { Roll(FMath::Rand()); return FReply::Handled(); })
		[SAssignNew(Die, SBox)]);
	At(0.88f, 1.f, FMargin(0, -30), Button(TEXT("Start"), [this]() { Start(); }));
	At(0.12f, 1.f, FMargin(0, -30), Button(TEXT("Back"), [this]() { ShowTitle(); }));
	if (!Stage)
	{
		At(0.5f, 0.5f, FMargin(0), Words(TEXT("Her model is not in this build."), 18, FLinearColor::Gray));
	}
	Put(Canvas);
	int32 Asked = 0;
	Roll(FParse::Value(FCommandLine::Get(), TEXT("MASeed="), Asked) ? Asked : static_cast<int32>(FPlatformTime::Cycles()));
}

void AMenuMode::Roll(int32 WithSeed)
{
	Seed = WithSeed;
	Group = Dice::RollGroup(Seed);
	if (Stage)
	{
		Stage->Show(Group);
	}
	for (int32 I = 0; I < 3; ++I)
	{
		if (Cards[I])
		{
			Cards[I]->SetContent(Card(Group[I]));
		}
	}
	if (Die)
	{
		Die->SetContent(Face(1 + static_cast<int32>(static_cast<uint32>(Seed) % 6)));
	}
	UE_LOG(LogMakeAlive, Display, TEXT("DICE rolled with seed %d"), Seed);
}

/** The runs without a player: New Game must build, and a seed must always give the same three. */
void AMenuMode::CheckDice()
{
	ShowDice();
	const TArray<FRolledSurvivor> First = Dice::RollGroup(7), Again = Dice::RollGroup(7), Other = Dice::RollGroup(8);
	bool bSame = First.Num() == 3 && Again.Num() == 3 && Other.Num() == 3;
	bool bDiffers = false;
	for (int32 I = 0; bSame && I < 3; ++I)
	{
		bSame = First[I].Height == Again[I].Height && First[I].Hair == Again[I].Hair && First[I].Cardio == Again[I].Cardio;
		bDiffers |= First[I].Height != Other[I].Height;
	}
	Roll(7);
	const bool bOk = bSame && bDiffers;
	UE_LOG(LogMakeAlive, Display, TEXT("CHECK %s: New Game rolls three, a seed always the same ones (models %s)"),
		bOk ? TEXT("PASS") : TEXT("FAIL"), Stage ? TEXT("on screen") : TEXT("not in this build"));
	if (!bOk)
	{
		FPlatformMisc::RequestExitWithStatus(false, 1);
	}
}

/** S104's pictures: each part that changes, low to high with all else alike, then people as the die rolls them. */
void AMenuMode::TickSheet(float DeltaSeconds)
{
	const FString Folder = SheetFolder();
	struct FShot { FString Name; TArray<FRolledSurvivor> Three; int32 Close; };
	static TArray<FShot> Shots;
	if (SheetStep < 0)
	{
		ShowDice();
		Shots.Reset();
		FRolledSurvivor Plain;
		Plain.Top = 0;
		Plain.TopColour = 7;
		auto Three = [&Plain](TFunction<void(FRolledSurvivor&, int32)> Change)
		{
			TArray<FRolledSurvivor> Of;
			for (int32 I = 0; I < 3; ++I)
			{
				Of.Add(Plain);
				Change(Of.Last(), I);
			}
			return Of;
		};
		auto Add = [](const FString& Name, const TArray<FRolledSurvivor>& Of, bool bFaces)
		{
			if (!bFaces)
			{
				Shots.Add({ Name, Of, -1 });
				return;
			}
			for (int32 I = 0; I < 3; ++I)
			{
				Shots.Add({ FString::Printf(TEXT("%s_%d"), *Name, I), Of, I });
			}
		};
		Add(TEXT("height"), Three([](FRolledSurvivor& W, int32 I) { W.Height = FMath::Lerp(Dice::Shortest, Dice::Tallest, I / 2.f); }), false);
		Add(TEXT("skin"), Three([](FRolledSurvivor& W, int32 I) { static const int32 Of[] = { 0, 2, 5 }; W.Skin = Of[I]; }), true);
		Add(TEXT("dirt"), Three([](FRolledSurvivor& W, int32 I) { W.Dirt = I / 2.f; }), true);
		Add(TEXT("eyes"), Three([](FRolledSurvivor& W, int32 I) { static const int32 Of[] = { 1, 2, 3 }; W.Eyes = Of[I]; }), true);
		Add(TEXT("haircolour"), Three([](FRolledSurvivor& W, int32 I) { static const int32 Of[] = { 0, 4, 6 }; W.HairColour = Of[I]; W.Hair = 4; }), true);
		for (int32 First = 0; First < Dice::Hairs; First += 3)
		{
			Add(FString::Printf(TEXT("hair%d"), First / 3), Three([First](FRolledSurvivor& W, int32 I) { W.Hair = (First + I) % Dice::Hairs; W.HairColour = 2; }), true);
		}
		Add(TEXT("clothes0"), Three([](FRolledSurvivor& W, int32 I) { W.Top = I; W.TopColour = 5 - I * 2; W.BottomColour = I; }), false);
		Add(TEXT("clothes1"), Three([](FRolledSurvivor& W, int32 I) { W.Top = (3 + I) % Dice::Tops; W.TopColour = I * 3; W.Bottom = I == 2; W.BootColour = I; }), false);
		for (int32 With = 1; With <= 4; ++With)
		{
			Add(FString::Printf(TEXT("rolled%d"), With), Dice::RollGroup(With), false);
			Add(FString::Printf(TEXT("rolled%d_face"), With), Dice::RollGroup(With), true);
		}
		int32 Only = 0; // -MADiceShots=<n>: the first n, for a quick look
		if (FParse::Value(FCommandLine::Get(), TEXT("MADiceShots="), Only) && Only > 0 && Only < Shots.Num())
		{
			Shots.SetNum(Only);
		}
		SheetStep = 0;
		SheetAge = -8.f; // the first one waits for textures and hair to arrive
		return;
	}
	SheetAge += DeltaSeconds;
	if (!Stage || SheetStep >= Shots.Num())
	{
		if (SheetAge > 2.f)
		{
			UE_LOG(LogMakeAlive, Display, TEXT("DICE sheet done: %d pictures, %.1f ms a frame with three on screen"),
				Stage ? SheetStep : 0, Frames ? 1000.f * Timed / Frames : 0.f);
			FPlatformMisc::RequestExit(false);
		}
		return;
	}
	const FShot& Now = Shots[SheetStep];
	if (!bShot)
	{
		Stage->Show(Now.Three);
		Stage->Look(Now.Close);
		if (Menu)
		{
			Menu->SetVisibility(EVisibility::Hidden);
		}
		bShot = true;
	}
	if (Now.Close < 0 && SheetAge > 0.5f)
	{
		Timed += FApp::GetDeltaTime();
		++Frames;
	}
	// Not while shaders or textures are still on their way (a minute at the most).
	if (SheetAge > 2.f && !bDiceShot)
	{
		if (!MALightingWorldReady() && SheetAge < 60.f)
		{
			return;
		}
		bDiceShot = true;
		SheetAge = 2.f;
		FScreenshotRequest::RequestScreenshot(Folder / (Now.Name + TEXT(".png")), false, false);
	}
	if (SheetAge > 2.5f)
	{
		++SheetStep;
		SheetAge = 0.f;
		bShot = bDiceShot = false;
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
	if (!SheetFolder().IsEmpty())
	{
		if (Age > 0.5f)
		{
			TickSheet(DeltaSeconds);
		}
		return;
	}
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (Player && Player->WasInputKeyJustPressed(EKeys::Escape))
	{
		if (bDice)
		{
			ShowTitle();
		}
		else
		{
			UKismetSystemLibrary::QuitGame(this, nullptr, EQuitPreference::Quit, false);
		}
	}
	else if (Player && bDice && Player->WasInputKeyJustPressed(EKeys::R))
	{
		Roll(FMath::Rand());
	}
	else if (Player && bDice && Player->WasInputKeyJustPressed(EKeys::Enter))
	{
		Start();
	}
	// The runs without a player: picture the menu and the new-game screen, or check it, then press Start.
	const FString Shots = ShotsFolder();
	if (!Shots.IsEmpty() && Age > 2.f && !bShot)
	{
		bShot = true;
		FScreenshotRequest::RequestScreenshot(Shots / TEXT("menu.png"), true, false);
	}
	if (!Shots.IsEmpty() && Age > 3.f && !bDice)
	{
		ShowDice();
	}
	if (!Shots.IsEmpty() && Age > 11.f && !bDiceShot)
	{
		bDiceShot = true;
		FScreenshotRequest::RequestScreenshot(Shots / TEXT("dice.png"), true, false);
	}
	if (Checking() && Age > 0.5f && !bDice)
	{
		CheckDice();
	}
	if ((Checking() && Age > 1.5f) || (!Shots.IsEmpty() && Age > 12.f))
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
