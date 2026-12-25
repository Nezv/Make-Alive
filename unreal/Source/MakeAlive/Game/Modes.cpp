#include "Game/Modes.h"
#include "UnrealClient.h"
#include "HAL/IConsoleManager.h"

#include "UI/Cards.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Game/MAGameState.h"
#include "Game/MALoadScreen.h"
#include "Game/MASaveSubsystem.h"
#include "MALightingShots.h"
#include "Survivor/Companions/MASurvivorAIController.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Character/MASurvivorPlayerController.h"
#include "Misc/App.h"
#include "Containers/Ticker.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Game/Options.h"
#include "PipelineStateCache.h"
#include "Styling/CoreStyle.h"
#include "Survivor/Character/Survivor.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/Layout/SUniformGridPanel.h"
#include "Widgets/SBoxPanel.h"
#include "City/Runtime/MACityRuntime.h"
#include "City/Runtime/MACityLoader.h" // P292: the city seed's roll and the [MACity] bRuntimeCity flag
#include "City/Runtime/MACityMapPreview.h"
#include "City/Generate/MACityGen.h"
#include "City/Generate/MACityWater.h"
#include "Engine/Texture2D.h"
#include "Misc/Paths.h"
#include "Styling/SlateBrush.h"
#include "Widgets/Images/SImage.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Body/MAZombiePoolSubsystem.h"
#include "Dev/MADebugMode.h"

DEFINE_LOG_CATEGORY_STATIC(LogMakeAlive, Log, All);

namespace
{
	/** The same generation inputs the runtime loader uses (cmdline, else the staged Content/Authored/CityGen, else empty). */
	void MapDataPaths(FString& OutRules, FString& OutLibrary)
	{
		OutRules.Empty();
		OutLibrary.Empty();
		FParse::Value(FCommandLine::Get(), TEXT("MACityRules="), OutRules);
		FParse::Value(FCommandLine::Get(), TEXT("MACityLibrary="), OutLibrary);
		if (!OutRules.IsEmpty() && !OutLibrary.IsEmpty())
		{
			return;
		}
		const FString Staged = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Authored/CityGen"));
		const FString Rules = FPaths::Combine(Staged, TEXT("world_rules.json"));
		const FString Library = FPaths::Combine(Staged, TEXT("library.json"));
		if (FPaths::FileExists(Rules) && FPaths::FileExists(Library))
		{
			OutRules = Rules;
			OutLibrary = Library;
		}
	}

	using SurvivorCards::Words;
	using SurvivorCards::Square;

	TSharedRef<SWidget> Button(const FString& Text, TFunction<void()> Press, int32 Size = 20)
	{
		return SNew(SButton)
			.ContentPadding(FMargin(Size * 2.f, Size * 0.55f))
			.OnClicked_Lambda([Press]() { Press(); return FReply::Handled(); })
			[Words(Text, Size, FLinearColor::Black, "Bold")];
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

	int32 GZombiePoolSize = 56;
	FAutoConsoleVariableRef CVarZombiePoolSize(TEXT("MA.Zombie.PoolSize"), GZombiePoolSize,
		TEXT("W005: parked AMAZombieCharacter actors warmed when a Street game starts (default 56: the director's ActiveCap 20 plus margin, per REPORTS' P052 note). Read once at BeginPlay, clamped 0..128; restart the level to apply."), ECVF_Cheat);
}

AMenuMode::AMenuMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = nullptr;
}

void AMenuMode::BeginPlay()
{
	Super::BeginPlay();
	if (MACityLoader::IsWorldOnly())
	{
		// P315: the world routine has no dice screen and no survivors: straight to the city.
		if (USurvivorGroup* Kept = GetGameInstance()->GetSubsystem<USurvivorGroup>())
		{
			Kept->CitySeed = MACityLoader::CitySeedForRoll(GetWorld(), 0);
			UE_LOG(LogMakeAlive, Display, TEXT("DICE world only: city seed %d"), Kept->CitySeed);
		}
		UGameplayStatics::OpenLevel(this, TEXT("/Game/Maps/RuntimeCity"));
		return;
	}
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
	MAOptions::Begin(GetWorld());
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

void AMenuMode::SetMenuVisible(bool bVisible)
{
	if (Menu)
	{
		Menu->SetVisibility(bVisible ? EVisibility::Visible : EVisibility::Hidden);
	}
}

bool AMenuMode::RegeneratePreview()
{
	bHasPreview = false;
	PreviewLayout = FMACityLayout();
	FString Rules, Library, Err;
	MapDataPaths(Rules, Library);
	if (!MACityGen::Generate(CitySeed, Rules, Library, PreviewLayout, Err))
	{
		UE_LOG(LogMakeAlive, Warning, TEXT("DICE map preview: generation of seed %d failed: %s"), CitySeed, *Err);
		MapPreviewTexture = nullptr;
		return false;
	}
	FMACityWater Water;
	Water.Init(PreviewLayout);
	MapPreviewTexture = MACityMapPreview::BuildTexture(PreviewLayout, Water, 1024);
	MapPreviewBrush = FSlateBrush();
	MapPreviewBrush.ImageSize = FVector2D(680, 680);
	MapPreviewBrush.DrawAs = ESlateBrushDrawType::Image;
	MapPreviewBrush.ImageType = ESlateBrushImageType::FullColor;
	if (MapPreviewTexture)
	{
		MapPreviewBrush.SetResourceObject(MapPreviewTexture);
	}
	UE_LOG(LogMakeAlive, Display, TEXT("DICE map preview: seed %d, %d buildings, texture %s (resource %s)"), CitySeed,
		PreviewLayout.Buildings.Num(), MapPreviewTexture ? *MapPreviewTexture->GetName() : TEXT("none"),
		MapPreviewTexture && MapPreviewTexture->GetResource() ? TEXT("ok") : TEXT("none"));
	bHasPreview = true;
	PreviewSeed = CitySeed;
	return true;
}

void AMenuMode::RefreshMapDice()
{
	if (MapTitle)
	{
		MapTitle->SetContent(Words(FString::Printf(TEXT("%s  ·  Seed %d"), *PreviewLayout.Name, CitySeed), 26, FLinearColor::White, "Bold"));
	}
	if (MapStats)
	{
		MapStats->SetContent(Words(bHasPreview
			? FString::Printf(TEXT("%d buildings  ·  %d roads  ·  %d farms"), PreviewLayout.Buildings.Num(), PreviewLayout.Roads.Num(), PreviewLayout.Farms.Num())
			: FString(TEXT("The city could not be generated for this seed.")), 16, FLinearColor::Gray));
	}
	if (MapImage)
	{
		// A new SImage each time: an image whose brush changes in place is not repainted under Slate's invalidation.
		MapImage->SetContent(MapPreviewTexture
			? StaticCastSharedRef<SWidget>(SNew(SImage).Image(&MapPreviewBrush))
			: StaticCastSharedRef<SWidget>(SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center)[Words(TEXT("No map preview"), 18, FLinearColor::Gray)]));
	}
	if (MapDie)
	{
		MapDie->SetContent(Face(1 + static_cast<int32>(static_cast<uint32>(CitySeed) % 6)));
	}
}

void AMenuMode::RerollMap()
{
	CitySeed = Dice::RollCitySeed();
	RegeneratePreview();
	RefreshMapDice();
	UE_LOG(LogMakeAlive, Display, TEXT("DICE map screen reroll: city seed %d, preview %s"), CitySeed, bHasPreview ? TEXT("ok") : TEXT("failed"));
}

void AMenuMode::ConfirmMap()
{
	bMapChosen = true;
	if (USurvivorGroup* Kept = GetGameInstance()->GetSubsystem<USurvivorGroup>())
	{
		Kept->CitySeed = CitySeed;
		Kept->bHasPreviewLayout = bHasPreview;
		Kept->PreviewLayoutSeed = CitySeed;
		if (bHasPreview)
		{
			Kept->PreviewLayout = PreviewLayout;
		}
	}
	bMapScreen = false;
	UE_LOG(LogMakeAlive, Display, TEXT("DICE map confirmed: city seed %d"), CitySeed);
	ShowDice();
}

void AMenuMode::ShowMapDice()
{
	bDice = false;
	bMapScreen = true;
	bMapChosen = false;
	if (CitySeed <= 0)
	{
		CitySeed = MACityLoader::CitySeedForRoll(GetWorld(), 0);
	}
	if (!bHasPreview || PreviewSeed != CitySeed)
	{
		RegeneratePreview();
	}
	Put(SNew(SBorder)
		.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
		.BorderBackgroundColor(FLinearColor(0.02f, 0.02f, 0.025f, 1.f))
		.OnMouseButtonDown_Lambda([](const FGeometry&, const FPointerEvent&) { return FReply::Handled(); })
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 22, 0, 0)[Words(TEXT("CHOOSE YOUR WORLD"), 14, FLinearColor(0.6f, 0.6f, 0.6f, 1.f), "Bold")]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 6, 0, 0)[SAssignNew(MapTitle, SBox)]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 4, 0, 12)[SAssignNew(MapStats, SBox)]
			+ SVerticalBox::Slot().FillHeight(1.f).HAlign(HAlign_Center).VAlign(VAlign_Center)
				[
					SNew(SBorder)
					.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
					.BorderBackgroundColor(FLinearColor(0.32f, 0.3f, 0.26f, 1.f))
					.Padding(2.f)
					[
						SNew(SBox).WidthOverride(680.f).HeightOverride(680.f)[SAssignNew(MapImage, SBox)]
					]
				]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 12, 0, 24)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(16, 0)[Button(TEXT("Back"), [this]() { ShowTitle(); }, 18)]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(16, 0)
						[
							SNew(SButton)
							.ContentPadding(FMargin(8))
							.ToolTipText(FText::FromString(TEXT("Roll a new world (R)")))
							.OnClicked_Lambda([this]() { RerollMap(); return FReply::Handled(); })
							[SAssignNew(MapDie, SBox)]
						]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(16, 0)[Button(TEXT("Confirm"), [this]() { ConfirmMap(); }, 18)]
				]
		]);
	RefreshMapDice();
	UE_LOG(LogMakeAlive, Display, TEXT("DICE map screen: city seed %d, preview %s"), CitySeed, bHasPreview ? TEXT("ok") : TEXT("failed"));
}

void AMenuMode::ShowTitle()
{
	bDice = false;
	bMapScreen = false;
	bLoadScreen = false;
	Put(SNew(SBorder)
		.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
		.BorderBackgroundColor(FLinearColor::Black)
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Center)
		.OnMouseButtonDown_Lambda([](const FGeometry&, const FPointerEvent&) { return FReply::Handled(); })
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[Button(TEXT("New Game"), [this]() { ShowMapDice(); }, 32)]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 16, 0, 0)
				[Button(TEXT("Load Game"), [this]() { ShowLoad(); }, 26)]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 24, 0, 0)
				[Button(TEXT("Options"), [this]() { MAOptions::Open(GetWorld(), false); }, 20)]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 12, 0, 0)
				[Button(TEXT("Debug"), [this]() { OpenDebug(); }, 20)]
		]);
}

void AMenuMode::ShowLoad()
{
	bDice = false;
	bMapScreen = false;
	bLoadScreen = true;
	const TWeakObjectPtr<AMenuMode> Menu_(this);
	Put(MALoadScreen::Make(
		[Menu_](FName Slot) { if (AMenuMode* Mode = Menu_.Get()) { Mode->LoadSlot(Slot); } },
		[Menu_]() { if (AMenuMode* Mode = Menu_.Get()) { Mode->ShowTitle(); } }));
}

void AMenuMode::LoadSlot(FName Slot)
{
	UMASaveSubsystem* Save = UMASaveSubsystem::Get(GetWorld());
	if (!MACityLoader::IsRuntimeCityEnabled())
	{
		UE_LOG(LogMakeAlive, Error, TEXT("LOAD %s: saves are of the seeded city, and [MACity] bRuntimeCity is off"), *Slot.ToString());
	}
	else if (Save && Save->BeginLoad(Slot))
	{
		OpenCity();
	}
	else
	{
		ShowLoad(); // the file went bad since the list was made: the list says so now
	}
}

void AMenuMode::OpenCity()
{
	// P292: [MACity] bRuntimeCity (DefaultGame.ini, default false) goes to the empty RuntimeCity map, where the loader
	// builds the rolled (or saved) city before the survivors spawn.
	const bool bRuntimeCity = MACityLoader::IsRuntimeCityEnabled();
	UE_LOG(LogMakeAlive, Display, TEXT("DICE start: %s (city seed %d)"),
		bRuntimeCity ? TEXT("runtime city") : TEXT("baked street"), CitySeed);
	UGameplayStatics::OpenLevel(this, bRuntimeCity ? TEXT("/Game/Maps/RuntimeCity") : TEXT("/Game/Maps/Street"));
}

void AMenuMode::OpenDebug()
{
	// P349: the rolled group's seed (7 if nothing rolled yet) on the bare debug island.
	const int32 UseSeed = Seed > 0 ? Seed : 7;
	const FString Map = FString::Printf(TEXT("/Game/Maps/Menu?game=%s?MASeed=%d"),
		*AMADebugMode::StaticClass()->GetPathName(), UseSeed);
	UE_LOG(LogMakeAlive, Display, TEXT("DEBUG opening %s"), *Map);
	UGameplayStatics::OpenLevel(this, FName(*Map), true);
}

void AMenuMode::ShowDice()
{
	bDice = true;
	bMapScreen = false;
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
	At(0.5f, 1.f, FMargin(170, -42), SAssignNew(CityLine, SBox)); // P292: the city seed (beside the die, clear of the cards)
	At(0.88f, 1.f, FMargin(0, -30), Button(TEXT("Start"), [this]() { Start(); }));
	At(0.12f, 1.f, FMargin(0, -30), Button(TEXT("Back"), [this]() { ShowMapDice(); })); // P330: back to the world picker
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
	if (!bMapChosen && CitySeed <= 0)
	{
		// Nobody chose a map first (probe, pictures): typed on the Dev page, else this roll's own seed
		CitySeed = MACityLoader::CitySeedForRoll(GetWorld(), Seed);
	}
	if (!bHasPreview || PreviewSeed != CitySeed)
	{
		RegeneratePreview();
	}
	if (Stage)
	{
		Stage->Show(Group);
	}
	for (int32 I = 0; I < 3; ++I)
	{
		if (Cards[I])
		{
			Cards[I]->SetContent(SurvivorCards::Card(Group[I]));
		}
	}
	if (Die)
	{
		Die->SetContent(Face(1 + static_cast<int32>(static_cast<uint32>(Seed) % 6)));
	}
	if (CityLine)
	{
		CityLine->SetContent(Words(FString::Printf(TEXT("City seed %d"), CitySeed), 16, FLinearColor::White));
	}
	UE_LOG(LogMakeAlive, Display, TEXT("DICE rolled with seed %d, city seed %d"), Seed, CitySeed);
}

void AMenuMode::RollMap(int32 NewCitySeed)
{
	CitySeed = NewCitySeed;
	bMapChosen = true;
	RegeneratePreview();
	if (CityLine)
	{
		CityLine->SetContent(Words(FString::Printf(TEXT("City seed %d"), CitySeed), 16, FLinearColor::White));
	}
	UE_LOG(LogMakeAlive, Display, TEXT("DICE map rolled: city seed %d"), CitySeed);
}

void AMenuMode::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Menu && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Menu.ToSharedRef());
	}
	Menu.Reset();
	MAOptions::Close();
	Super::EndPlay(Reason);
}

void AMenuMode::Start()
{
	// All three go to the street, in a save slot of their own (P119). Without her models, the standard man alone.
	if (USurvivorGroup* Kept = GetGameInstance()->GetSubsystem<USurvivorGroup>())
	{
		Kept->Chosen = Stage ? Group : TArray<FRolledSurvivor>();
		Kept->CitySeed = CitySeed; // P292: carried to the runtime city (its loader reads it there)
		if (bHasPreview && PreviewSeed == CitySeed)
		{
			Kept->bHasPreviewLayout = true; // the previewed layout is what gets built
			Kept->PreviewLayoutSeed = CitySeed;
			Kept->PreviewLayout = PreviewLayout;
		}
		else
		{
			Kept->bHasPreviewLayout = false;
		}
	}
	if (UMASaveSubsystem* Save = UMASaveSubsystem::Get(GetWorld()))
	{
		Save->BeginNewGame();
	}
	OpenCity();
}

void AMenuMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
#if !UE_BUILD_SHIPPING
	// Capture the actual menu including its Slate cards, without starting a world.
	static FString PreviewDir;
	static const bool bPreview = FParse::Value(FCommandLine::Get(), TEXT("MACharacterPreview="), PreviewDir);
	if (bPreview)
	{
		static int32 Step = 0;
		static float Age = 0.f;
		Age += DeltaSeconds;
		if (!bDice)
		{
			ShowDice();
			Age = 0.f;
		}
		else if (Age > 3.f && Step % 2 == 0)
		{
			FScreenshotRequest::RequestScreenshot(PreviewDir / FString::Printf(TEXT("menu%d.png"), Step / 2), true, false);
			++Step;
			Age = 0.f;
		}
		else if (Age > 0.6f && Step % 2 == 1)
		{
			if (Step >= 7)
			{
				FPlatformMisc::RequestExit(false);
				return;
			}
			auto& Console = IConsoleManager::Get();
			if (Step == 3)
			{
				Console.FindConsoleVariable(TEXT("MA.BodyW2"))->Set(0, ECVF_SetByCode);
				Console.FindConsoleVariable(TEXT("MA.WearClothes"))->Set(1, ECVF_SetByCode);
			}
			Console.FindConsoleVariable(TEXT("MA.MenuPoses"))->Set(Step == 3 ? 1 : 0, ECVF_SetByCode);
			Roll(Seed);
			++Step;
			Age = 0.f;
		}
		return;
	}
	if (FlowDir.IsEmpty() ? FParse::Value(FCommandLine::Get(), TEXT("MANewGameFlow="), FlowDir) : true)
	{
		TickFlowProbe(DeltaSeconds);
		return;
	}
	// Exercise both real menu actions once per process, including travel and the group seed.
	static bool bProbeStarted = false;
	if (!bProbeStarted && FParse::Param(FCommandLine::Get(), TEXT("MAProbeNewGame")))
	{
		bProbeStarted = true;
		ShowDice();
		Start();
		return;
	}
#endif
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (Player && Player->WasInputKeyJustPressed(EKeys::Escape))
	{
		if (bDice)
		{
			ShowMapDice(); // P330: the group picker goes back to the world picker
		}
		else if (bMapScreen || bLoadScreen)
		{
			ShowTitle();
		}
		else
		{
			UKismetSystemLibrary::QuitGame(this, nullptr, EQuitPreference::Quit, false);
		}
	}
	else if (Player && bMapScreen && Player->WasInputKeyJustPressed(EKeys::R))
	{
		RerollMap();
	}
	else if (Player && bMapScreen && Player->WasInputKeyJustPressed(EKeys::Enter))
	{
		ConfirmMap();
	}
	else if (Player && bDice && Player->WasInputKeyJustPressed(EKeys::R))
	{
		Roll(FMath::Rand());
	}
	else if (Player && bDice && Player->WasInputKeyJustPressed(EKeys::Enter))
	{
		Start();
	}
}

#if !UE_BUILD_SHIPPING
void AMenuMode::TickFlowProbe(float DeltaSeconds)
{
	// P330: the real buttons' actions in order, a picture of the screen (UI included) after each has settled.
	FlowAge += DeltaSeconds;
	auto Shot = [this](const TCHAR* Name)
	{
		FScreenshotRequest::RequestScreenshot(FlowDir / FString::Printf(TEXT("%s.png"), Name), true, false);
		UE_LOG(LogMakeAlive, Display, TEXT("NEWGAME FLOW shot %s"), Name);
	};
	struct FStep { float Wait; const TCHAR* Shot; };
	static const FStep Steps[] = {
		{ 2.f, TEXT("1_menu") }, { 3.f, TEXT("2_world_picker") }, { 3.f, TEXT("3_world_reroll") },
		{ 5.f, TEXT("4_group_picker") }, { 3.f, TEXT("5_group_reroll") } };
	const int32 Shots = UE_ARRAY_COUNT(Steps);
	// Even steps wait and take the picture; odd steps press the next button.
	if (FlowStep / 2 >= Shots)
	{
		return;
	}
	if (FlowStep % 2 == 0)
	{
		if (FlowAge >= Steps[FlowStep / 2].Wait)
		{
			Shot(Steps[FlowStep / 2].Shot);
			if (FlowStep == 2 || FlowStep == 4)
			{
				// what the screen's texture was made from, straight from the generator, for comparison
				FMACityWater Water;
				Water.Init(PreviewLayout);
				MACityMapPreview::SavePng(PreviewLayout, Water, 512, FlowDir / FString::Printf(TEXT("%s_generator.png"), Steps[FlowStep / 2].Shot));
			}
			++FlowStep;
			FlowAge = 0.f;
		}
		return;
	}
	if (FlowAge < 0.6f)
	{
		return; // the screenshot is taken on the next drawn frame
	}
	FlowAge = 0.f;
	switch (FlowStep++)
	{
	case 1: ShowMapDice(); break;             // New Game
	case 3: RerollMap(); break;               // the world picker's die
	case 5: ConfirmMap(); break;              // Confirm
	case 7: Roll(FMath::Rand()); break;       // the group picker's die
	case 9:
	{
		// Start hands off to the level travel (and whatever loading screen covers it). Pictures follow the travel.
		const FString Dir = FlowDir;
		const double Began = FPlatformTime::Seconds();
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Dir, Began, Next = 0](float) mutable
		{
			static const double At[] = { 0.5, 3.0, 10.0, 25.0, 45.0, 90.0, 130.0, 150.0 };
			const double Now = FPlatformTime::Seconds() - Began;
			if (Next < static_cast<int32>(UE_ARRAY_COUNT(At)) && Now >= At[Next])
			{
				const FString Name = FString::Printf(TEXT("6_after_start_%03ds"), FMath::RoundToInt32(At[Next]));
				FScreenshotRequest::RequestScreenshot(Dir / (Name + TEXT(".png")), true, false);
				UE_LOG(LogMakeAlive, Display, TEXT("NEWGAME FLOW shot %s (world %s)"), *Name,
					GEngine && GEngine->GetWorldContexts().Num() && GEngine->GetWorldContexts()[0].World() ? *GEngine->GetWorldContexts()[0].World()->GetMapName() : TEXT("?"));
				++Next;
			}
			if (Now > 155.0)
			{
				UE_LOG(LogMakeAlive, Display, TEXT("NEWGAME FLOW done"));
				FPlatformMisc::RequestExit(false);
				return false;
			}
			return true;
		}));
		Start();
		break;
	}
	default: break;
	}
}
#endif

AStreetMode::AStreetMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = nullptr;
	PlayerControllerClass = AMASurvivorPlayerController::StaticClass();
	GameStateClass = AMAGameState::StaticClass();
}

void AStreetMode::BeginPlay()
{
	Super::BeginPlay();
	WarmZombiePool(); // before the horde director's first tick seeds its entities
	MAOptions::Begin(GetWorld());
	SpawnCommunity();
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get(); PC && !PC->GetPawn())
		{
			AssignSurvivorToPlayer(PC);
		}
	}
	if (const auto* City = UMACityRuntimeSubsystem::Get(GetWorld()); !City || !City->IsSpawned())
	{
		SendSurvivorsWalking(); // fixed waypoints belong to the baked street
	}
	if (!bAllowGateBypass && GEngine && GEngine->GameViewport && FApp::CanEverRender())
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

/** W005 (closes the E001 gap): the one Configure + WarmUp call the game was missing. Authority only, once per game
 *  world: clients get the pooled zombies replicated, and the pool subsystem is not even created outside game worlds. */
void AStreetMode::WarmZombiePool()
{
	if (bZombiePoolWarmed)
	{
		return;
	}
	bZombiePoolWarmed = true;

	UWorld* World = GetWorld();
	if (!World || !HasAuthority() || World->GetNetMode() == NM_Client || !World->IsGameWorld())
	{
		return;
	}
	UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(World);
	if (!Pool)
	{
		UE_LOG(LogMakeAlive, Warning, TEXT("Zombies: no zombie pool subsystem in this world; no zombie bodies will spawn"));
		return;
	}

	int32 WorldSeed = 1;
	FParse::Value(FCommandLine::Get(), TEXT("MASeed="), WorldSeed); // the street's own seed, as SpawnCommunity has it

	FMAZombiePoolConfig Config;
	if (const auto* Loader = UMACityLoaderSubsystem::Get(GetWorld()); Loader && Loader->IsDone() && !Loader->HasFailed())
	{
		WorldSeed = Loader->GetSeed();
	}
	Config.WorldSeed = WorldSeed;
	Config.ActorClass = AMAZombieCharacter::StaticClass();
	Config.ActorPoolSize = FMath::Clamp(GZombiePoolSize, 0, 128);
	// The current slow variant shares the Play rig across the pool.
	const TSoftObjectPtr<USkeletalMesh> Placeholder{ FSoftObjectPath(TEXT("/Game/Authored/Characters/SlowWalker/SK_SlowWalker.SK_SlowWalker")) };
	Config.PlaceholderMeshesFemale.Add(Placeholder);
	Config.PlaceholderMeshesMale.Add(Placeholder);

	Pool->Configure(Config);
	Pool->WarmUp();
	UE_LOG(LogMakeAlive, Display, TEXT("Zombies: pool warming (seed %d, %d actors, placeholder mesh %s)"), WorldSeed, Config.ActorPoolSize, *Placeholder.GetAssetName());
}

void AStreetMode::PostLogin(APlayerController* NewPlayer)
{
	Super::PostLogin(NewPlayer);
	SpawnCommunity();
	AssignSurvivorToPlayer(NewPlayer);
}

void AStreetMode::SpawnCommunity()
{
	if (bCommunitySpawned)
	{
		return;
	}
	bCommunitySpawned = true;

	UWorld* World = GetWorld();
	AMAGameState* GS = GetGameState<AMAGameState>();
	if (!World || !GS)
	{
		return;
	}

	FVector StartLoc(0.f, 320.f, 100.f);
	FRotator StartRot(0.f, -90.f, 0.f);
	if (const auto* City = UMACityRuntimeSubsystem::Get(GetWorld()); City && City->IsSpawned())
	{
		StartLoc = City->GetSpawnLocationCm() + FVector(0., 0., 100.); // capsule centre above road
		StartRot = FRotator(0., City->GetSpawnYawDegrees(), 0.);
	}
	else if (AActor* StartSpot = FindPlayerStart(nullptr))
	{
		StartLoc = StartSpot->GetActorLocation();
		StartRot = FRotator(0.f, StartSpot->GetActorRotation().Yaw, 0.f);
	}

	// P119: a loaded game brings its own survivors, dead ones included.
	if (UMASaveSubsystem* Save = UMASaveSubsystem::Get(World); Save && Save->HasSavedCommunity(World))
	{
		Save->SpawnSavedCommunity(*GS);
		UE_LOG(LogMakeAlive, Display, TEXT("STREET spawned %d saved survivors"), GS->GetCommunity().Num());
		return;
	}

	TArray<FRolledSurvivor> Profiles;
	if (const USurvivorGroup* Chosen = GetGameInstance() ? GetGameInstance()->GetSubsystem<USurvivorGroup>() : nullptr;
		Chosen && Chosen->Chosen.Num() == 3)
	{
		Profiles = Chosen->Chosen;
	}
	else if (GS->GetOrLoadWardrobe() != nullptr)
	{
		int32 StreetSeed = 1;
		FParse::Value(FCommandLine::Get(), TEXT("MASeed="), StreetSeed);	// the pictures' own seed, as the menu has it
		Profiles = Dice::RollGroup(StreetSeed);
	}
	else
	{
		// Build without MetaHuman hero assets: fall back to a single standard survivor, matching legacy behavior.
		Profiles.AddDefaulted();
	}

	// P272: the two companions start in their follow slots (MASurvivorAIController::ComputeFormationSlot: rank 1
	// 2.7 m behind and 2.3 m right, rank 2 3.5 m behind and 2.7 m left), facing your way. They used to stand
	// 2.5 m ahead facing you; since P185 they walk to those slots behind you at once, straight through you: the
	// first steps forward were blocked by a companion pressed against you, and a right-click at the start talked.
	static const FVector Slots[] = { FVector::ZeroVector, FVector(-270.f, 230.f, 0.f), FVector(-350.f, -270.f, 0.f) };
	const FRotator BaseFacing(0.f, StartRot.Yaw, 0.f);

	for (int32 I = 0; I < Profiles.Num(); ++I)
	{
		const FVector SpawnLoc = StartLoc + BaseFacing.RotateVector(Slots[FMath::Min(I, 2)]);
		const FRotator SpawnRot = BaseFacing;

		FActorSpawnParameters How;
		How.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		ASurvivorCharacter* Survivor = World->SpawnActor<ASurvivorCharacter>(SpawnLoc, SpawnRot, How);
		if (!Survivor)
		{
			continue;
		}
		Survivor->SetSurvivorProfile(Profiles[I]);
		GS->RegisterSurvivor(Survivor);

		if (AMASurvivorAIController* AI = World->SpawnActor<AMASurvivorAIController>())
		{
			AI->Possess(Survivor);
		}
	}
	UE_LOG(LogMakeAlive, Display, TEXT("STREET spawned %d community survivors"), GS->GetCommunity().Num());
}

void AStreetMode::AssignSurvivorToPlayer(APlayerController* NewPlayer)
{
	AMAGameState* GS = GetGameState<AMAGameState>();
	if (!NewPlayer || NewPlayer->GetPawn() || !GS)
	{
		return;
	}

	ASurvivorCharacter* Target = nullptr;
	// P119: the one who was controlled when the game was saved, if nobody has them yet
	if (const UMASaveSubsystem* Save = UMASaveSubsystem::Get(GetWorld()))
	{
		if (ASurvivorCharacter* Saved = Save->PreferredSurvivor(); Saved && !Cast<APlayerController>(Saved->GetController()) && GS->IsLiving(Saved))
		{
			Target = Saved;
		}
	}
	for (ASurvivorCharacter* Candidate : GS->GetCommunity())
	{
		if (!Target && Candidate && !GS->IsSurvivorDead(Candidate) && !Cast<APlayerController>(Candidate->GetController()) && Candidate->GetPlayerState() == nullptr)
		{
			Target = Candidate;
			break;
		}
	}

	if (!Target && GetWorld())
	{
		FVector StartLoc(0.f, 320.f, 100.f);
		FRotator StartRot(0.f, -90.f, 0.f);
		if (const auto* City = UMACityRuntimeSubsystem::Get(GetWorld()); City && City->IsSpawned())
		{
			StartLoc = City->GetSpawnLocationCm() + FVector(0., 0., 100.); // capsule centre above road
			StartRot = FRotator(0., City->GetSpawnYawDegrees(), 0.);
		}
		else if (AActor* StartSpot = FindPlayerStart(NewPlayer))
		{
			StartLoc = StartSpot->GetActorLocation();
			StartRot = FRotator(0.f, StartSpot->GetActorRotation().Yaw, 0.f);
		}
		FActorSpawnParameters How;
		How.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		Target = GetWorld()->SpawnActor<ASurvivorCharacter>(StartLoc, StartRot, How);
		if (Target)
		{
			FRolledSurvivor ExtraProfile;
			if (GS->GetOrLoadWardrobe() != nullptr)
			{
				const TArray<FRolledSurvivor> Rolled = Dice::RollGroup(100 + GS->GetCommunity().Num());
				if (Rolled.Num() > 0)
				{
					ExtraProfile = Rolled[0];
				}
			}
			Target->SetSurvivorProfile(ExtraProfile);
			GS->RegisterSurvivor(Target);
		}
	}

	if (!Target)
	{
		return;
	}

	if (AController* OldAI = Target->GetController())
	{
		OldAI->UnPossess();
		OldAI->Destroy();
	}

	NewPlayer->Possess(Target);
	const FRotator Facing(0.f, Target->GetActorRotation().Yaw, 0.f);
	NewPlayer->SetControlRotation(Facing);
	NewPlayer->ClientSetRotation(Facing, false);
	Target->SettleView();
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
	MAOptions::Close();
	Super::EndPlay(Reason);
}

/** Black until the world is ready (nothing compiling, no distance fields in the queue) and had a few frames
 *  of quiet, then a short fade. Uses a shorter timeout for the streaming city: a slow machine sees the street a little early rather than never. */
void AStreetMode::TickGate(float DeltaSeconds)
{
	GateAge += DeltaSeconds;
	++GateFrames;
	if (!bGateOpen)
	{
		FString Busy;
		GateQuiet = MALightingWorldReady(&Busy) ? GateQuiet + 1 : 0;
		// A runtime city keeps streaming distant buildings after the start area is ready.
		const auto* City = UMACityRuntimeSubsystem::Get(GetWorld());
		const float MaxGateAge = City && City->IsSpawned() ? 8.f : 60.f;
		if ((GateFrames > 40 && GateQuiet > 20 && GateAge > 1.5f) || GateAge > MaxGateAge)
		{
			bGateOpen = true;
			UE_LOG(LogMakeAlive, Display, TEXT("STREET ready after %.1f s, %d frames%s"), GateAge, GateFrames,
				GateAge > MaxGateAge ? TEXT(" (gave up waiting)") : TEXT(""));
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

void AStreetMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Gate)
	{
		TickGate(DeltaSeconds);
	}
}
