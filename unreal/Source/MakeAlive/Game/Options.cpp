#include "Game/Options.h"

#include "Dev/DevSpace.h"
#include "Game/VfxSettings.h"

#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RHI.h"
#include "Styling/CoreStyle.h"
#include "UnrealClient.h"
#include "UnrealEngine.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h" // P292: the Dev page's city-seed field
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/SBoxPanel.h" // P272: SHorizontalBox lives here (was Widgets/Layout/SHorizontalBox.h, which does not exist)
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SScaleBox.h"
// P272: SVerticalBox is in Widgets/SBoxPanel.h above (Widgets/Layout/SVerticalBox.h does not exist)
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"
#if MA_WITH_DLSS
#include "DLSSLibrary.h"
#include "StreamlineLibraryDLSSG.h"
#include "StreamlineLibraryReflex.h"
#endif

namespace
{
	/** The options of World's game instance. Null without one (the editor's own world). */
	UMAOptionsSubsystem* OptionsOf(const UWorld* World)
	{
		const UGameInstance* Game = World ? World->GetGameInstance() : nullptr;
		return Game ? Game->GetSubsystem<UMAOptionsSubsystem>() : nullptr;
	}

	/** A run without a player: the game as it is, whatever this PC's player chose. */
	bool ByItself()
	{
		FString Ignored;
		for (const TCHAR* Run : { TEXT("MAWalk="), TEXT("MakeAliveCheck="), TEXT("MakeAliveShots="), TEXT("MAGroupShots="), TEXT("MADiceSheet="), TEXT("ScopeShots=") })
		{
			if (FParse::Value(FCommandLine::Get(), Run, Ignored))
			{
				return true;
			}
		}
		return !FPlatformMisc::GetEnvironmentVariable(TEXT("MA_SHOTS")).IsEmpty();
	}

	/** -MAOptionsFile=<path>: another file, which a run without a player uses too (to try the page). */
	bool OwnFile(FString& Path)
	{
		return FParse::Value(FCommandLine::Get(), TEXT("MAOptionsFile="), Path);
	}

	FString File()
	{
		FString Own;
		return OwnFile(Own) ? Own : FPaths::Combine(FPlatformProcess::UserSettingsDir(), TEXT("MakeAlive"), TEXT("options.txt"));
	}

	bool UsesFile()
	{
		FString Own;
		return OwnFile(Own) || !ByItself();
	}

	float Setting(const TCHAR* Name)
	{
		const IConsoleVariable* Found = IConsoleManager::Get().FindConsoleVariable(Name);
		return Found ? Found->GetFloat() : 0.f;
	}

	void Set(const TCHAR* Name, float Value)
	{
		if (IConsoleVariable* Found = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			Found->Set(*FString::SanitizeFloat(Value), ECVF_SetByCode);
		}
	}

	/** Lumen and virtual shadows run only here. */
	bool HasSM6()
	{
		return GMaxRHIFeatureLevel >= ERHIFeatureLevel::SM6;
	}

#if MA_WITH_DLSS
	/** NVIDIA's DLSS (S116): on an RTX card only. Saved as NVIDIA's own numbers for the modes. */
	bool HasDlss() { return UDLSSLibrary::IsDLSSSupported(); }
	bool HasFrameGen() { return UStreamlineLibraryDLSSG::IsDLSSGSupported(); }
	bool HasReflex() { return UStreamlineLibraryReflex::IsReflexSupported(); }

	/** What DLSS draws at, in % of the screen: DLAA the whole screen, the others what NVIDIA says suits the mode. */
	float DlssScale(UDLSSMode Mode)
	{
		if (Mode == UDLSSMode::DLAA)
		{
			return 100.f;
		}
		bool bSupported = false, bFixed = false;
		float Optimal = 100.f, Least = 0.f, Most = 0.f, Unused = 0.f;
		UDLSSLibrary::GetDLSSModeInformation(Mode, FVector2D(GSystemResolution.ResX, GSystemResolution.ResY), bSupported, Optimal, bFixed, Least, Most, Unused);
		return bSupported && Optimal > 0.f ? Optimal : 100.f;
	}
#endif

	/** The frame rate of the last half second, top left. */
	class SFpsCounter : public SCompoundWidget
	{
	public:
		SLATE_BEGIN_ARGS(SFpsCounter) {}
			SLATE_ARGUMENT(TWeakObjectPtr<UMAOptionsSubsystem>, Options)
		SLATE_END_ARGS()

		void Construct(const FArguments& Args)
		{
			const TWeakObjectPtr<UMAOptionsSubsystem> Options = Args._Options;
			SetVisibility(TAttribute<EVisibility>::CreateLambda([Options]() { return Options.IsValid() && Options->ShowFps() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; }));
			ChildSlot.HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(14.f, 8.f)
			[
				SAssignNew(Words, STextBlock)
				.Font(FCoreStyle::GetDefaultFontStyle("Bold", 20))
				.ColorAndOpacity(FLinearColor::White)
				.ShadowOffset(FVector2D(2.f, 2.f))
				.ShadowColorAndOpacity(FLinearColor::Black)
			];
		}

		virtual void Tick(const FGeometry&, const double, const float) override
		{
			// A screenshot stalls and paints again: the number in it is the one from before it was asked for.
			if (GFrameCounter == Counted || FScreenshotRequest::IsScreenshotRequested())
			{
				return;
			}
			Counted = GFrameCounter;
			const double Now = FPlatformTime::Seconds();
			if (Now - Since > 2.0) // was hidden
			{
				Since = Now;
				Frames = 0;
				return;
			}
			++Frames;
			if (Now - Since >= 0.5)
			{
				const double Fps = Frames / (Now - Since);
				Words->SetText(FText::FromString(FString::Printf(TEXT("%.0f FPS   %.1f ms"), Fps, 1000.0 / Fps)));
				Since = Now;
				Frames = 0;
			}
		}

	private:
		TSharedPtr<STextBlock> Words;
		double Since = 0.0;
		uint64 Counted = 0;
		int32 Frames = 0;
	};

	/** P274: the small DEV tag over the game while a Dev cheat is on (session only, puts the FPS counter's
	 *  place under it). Names what is on, so a picture never quietly comes from a cheat. */
	class SDevTag : public SCompoundWidget
	{
	public:
		SLATE_BEGIN_ARGS(SDevTag) {}
			SLATE_ARGUMENT(TWeakObjectPtr<UMAOptionsSubsystem>, Options)
		SLATE_END_ARGS()

		void Construct(const FArguments& Args)
		{
			const TWeakObjectPtr<UMAOptionsSubsystem> Options = Args._Options;
			SetVisibility(TAttribute<EVisibility>::CreateLambda([Options]() { return Options.IsValid() && Options->AnyDevCheatOn() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; }));
			ChildSlot.HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(14.f, 44.f)
			[
				SNew(STextBlock)
				.Text_Lambda([Options]()
				{
					FString Text;
					if (UMAOptionsSubsystem* Own = Options.Get())
					{
						if (Own->DevGodMode()) { Text += TEXT("DEV GOD  "); }
						if (Own->DevInfiniteAmmo()) { Text += TEXT("DEV AMMO  "); }
						if (Own->DevZombiesOff()) { Text += TEXT("DEV NO ZOMBIES  "); }
						if (Own->DevFreezeZombies()) { Text += TEXT("DEV FROZEN  "); }
						if (Own->DevFly()) { Text += TEXT("DEV FLY  "); }
						if (!FMath::IsNearlyEqual(Own->DevTimeScale(), 1.f, 0.01f)) { Text += FString::Printf(TEXT("DEV TIME x%.2f  "), Own->DevTimeScale()); }
					}
					return FText::FromString(Text);
				})
				.Font(FCoreStyle::GetDefaultFontStyle("Bold", 15))
				.ColorAndOpacity(FLinearColor(1.f, 0.75f, 0.25f))
				.ShadowOffset(FVector2D(2.f, 2.f))
				.ShadowColorAndOpacity(FLinearColor::Black)
			];
		}
	};

	/** One line of the page: what it is called, what it can be, and which of those it is. */
	struct FRow
	{
		FString Label;
		TArray<FString> Names;
		TFunction<int32()> Which;   // index into Names
		TFunction<void(int32)> Take;
		bool bByDlss = false; // reads DLSS while DLSS is on, which stands in for it
	};

	int32 Near(const TArray<int32>& Values, float Now)
	{
		int32 Best = 0;
		for (int32 I = 1; I < Values.Num(); ++I)
		{
			if (FMath::Abs(Values[I] - Now) < FMath::Abs(Values[Best] - Now))
			{
				Best = I;
			}
		}
		return Best;
	}

	/** A row over a number: saved under Key, read from the saved choice or else from the game as it is. */
	FRow Numbers(TWeakObjectPtr<UMAOptionsSubsystem> Options, const TCHAR* Label, const TCHAR* Key, TArray<FString> Names, TArray<int32> Values, TFunction<float()> AsIs)
	{
		return { Label, Names,
			[Options, Key, Values, AsIs]() { const int32* Chosen = Options.IsValid() ? Options->SavedValue(Key) : nullptr; return Near(Values, Chosen ? *Chosen : AsIs()); },
			[Options, Key, Values](int32 I)
			{
				if (UMAOptionsSubsystem* Own = Options.Get())
				{
					Own->Keep(Key, Values[I]);
					Own->Apply(Own->GetPageWorld());
				}
			} };
	}

	/** The rows of one tab: 0 SCREEN, 1 CONTROLS, 2 AUDIO, 3 VIDEO, 5 GAMEPLAY. Tabs 4 (VFX, P274) and
	 *  6 (DEV, P240) have no rows here: their sliders are built in SOptions::Build, where scrolling lives. */
	TArray<FRow> Rows(TWeakObjectPtr<UMAOptionsSubsystem> Options, int32 Tab)
	{
		TArray<FRow> Out;
		if (Tab == 0)
		{
			Out.Add({ TEXT("Resolution"), { TEXT("1280 x 720"), TEXT("1600 x 900"), TEXT("1920 x 1080") },
				[Options]() { const int32* Chosen = Options.IsValid() ? Options->SavedValue(TEXT("Width")) : nullptr; return Near({ 1280, 1600, 1920 }, Chosen ? *Chosen : GSystemResolution.ResX); },
				[Options](int32 I)
				{
					static const int32 Of[][2] = { { 1280, 720 }, { 1600, 900 }, { 1920, 1080 } };
					if (UMAOptionsSubsystem* Own = Options.Get())
					{
						Own->Keep(TEXT("Width"), Of[I][0]);
						Own->Keep(TEXT("Height"), Of[I][1]);
						Own->Apply(Own->GetPageWorld());
					}
				} });
			Out.Add(Numbers(Options, TEXT("Window Mode"), TEXT("WindowMode"), { TEXT("Fullscreen"), TEXT("Borderless"), TEXT("Windowed") }, { 0, 1, 2 },
				[]() { return static_cast<float>(GSystemResolution.WindowMode); }));
			Out.Add(Numbers(Options, TEXT("Vertical Sync"), TEXT("VSync"), { TEXT("Off"), TEXT("On") }, { 0, 1 }, []() { return Setting(TEXT("r.VSync")); }));
		}
		else if (Tab == 1)
		{
			TArray<FString> FovNames;
			TArray<int32> FovValues;
			for (int32 Fov = 75; Fov <= 100; Fov += 5)
			{
				FovNames.Add(FString::Printf(TEXT("%d"), Fov));
				FovValues.Add(Fov);
			}
			Out.Add(Numbers(Options, TEXT("Third-Person FOV"), TEXT("ThirdPersonFov"), FovNames, FovValues, []() { return 80.f; }));
			Out.Add(Numbers(Options, TEXT("Shoulder"), TEXT("AimShoulder"), { TEXT("Auto"), TEXT("Right"), TEXT("Left") }, { 2, 0, 1 }, []() { return 2.f; }));
			Out.Add(Numbers(Options, TEXT("Camera View"), TEXT("CameraView"), { TEXT("Third Person"), TEXT("First Person") }, { 0, 1 }, []() { return 0.f; }));
			Out.Add(Numbers(Options, TEXT("Camera Sway"), TEXT("CameraSway"), { TEXT("Off"), TEXT("Low"), TEXT("Full") }, { 0, 1, 2 }, []() { return 2.f; }));
			Out.Add(Numbers(Options, TEXT("Smart Camera"), TEXT("SmartCamera"), { TEXT("Off"), TEXT("On") }, { 0, 1 }, []() { return 1.f; }));
			TArray<FString> SensitivityNames;
			TArray<int32> SensitivityValues;
			for (int32 Percent = 50; Percent <= 200; Percent += 25)
			{
				SensitivityNames.Add(FString::Printf(TEXT("%d%%"), Percent));
				SensitivityValues.Add(Percent);
			}
			Out.Add(Numbers(Options, TEXT("Mouse Sensitivity"), TEXT("MouseSensitivity"), SensitivityNames, SensitivityValues, []() { return 100.f; }));
			Out.Add(Numbers(Options, TEXT("Invert Y"), TEXT("InvertY"), { TEXT("Off"), TEXT("On") }, { 0, 1 }, []() { return 0.f; }));
		}
		else if (Tab == 2)
		{
			TArray<FString> Names;
			TArray<int32> Values;
			for (int32 Percent = 0; Percent <= 100; Percent += 10)
			{
				Names.Add(FString::Printf(TEXT("%d%%"), Percent));
				Values.Add(Percent);
			}
			const auto Volume = [Options, Names, Values](const TCHAR* Label, const TCHAR* Key)
			{
				return Numbers(Options, Label, Key, Names, Values, []() { return 100.f; });
			};
			Out.Add(Volume(TEXT("Master Volume"), TEXT("MasterVolume")));
			Out.Add(Volume(TEXT("SFX / Guns"), TEXT("SfxVolume")));
			Out.Add(Volume(TEXT("Ambient / Rain"), TEXT("AmbientVolume")));
			Out.Add(Volume(TEXT("Voices"), TEXT("VoicesVolume")));
		}
		else if (Tab == 5)
		{
			Out.Add(Numbers(Options, TEXT("Time of Day"), TEXT("TimeOfDay"), { TEXT("Night"), TEXT("Dynamic 45m"), TEXT("Sunrise"), TEXT("Day"), TEXT("Dusk") }, { 0, 1, 2, 3, 4 }, []() { return 0.f; }));
		}
		else if (Tab == 3)
		{
			Out.Add(Numbers(Options, TEXT("Anti-Aliasing"), TEXT("AntiAliasing"), { TEXT("Off"), TEXT("FXAA"), TEXT("TAA"), TEXT("TSR") }, { 0, 1, 2, 4 }, []() { return Setting(TEXT("r.AntiAliasingMethod")); }));
			Out.Last().bByDlss = true;
			Out.Add(Numbers(Options, TEXT("Render Scale"), TEXT("RenderScale"), { TEXT("Auto"), TEXT("58%"), TEXT("73%"), TEXT("100%") }, { 0, 58, 73, 100 }, []() { return 0.f; }));
			Out.Last().bByDlss = true;
			Out.Add(Numbers(Options, TEXT("FPS Limit"), TEXT("FpsLimit"), { TEXT("30"), TEXT("60"), TEXT("120"), TEXT("Unlimited") }, { 30, 60, 120, 0 },
				[]() { return Setting(TEXT("t.MaxFPS")); }));
			Out.Add({ TEXT("FPS Counter"), { TEXT("Off"), TEXT("On") },
				[Options]() { return Options.IsValid() && Options->ShowFps() ? 1 : 0; },
				[Options](int32 I) { if (Options.IsValid()) { Options->Keep(TEXT("ShowFps"), I); } } });
			Out.Add(Numbers(Options, TEXT("Grass"), TEXT("Grass"), { TEXT("Off"), TEXT("Low"), TEXT("High") }, { 0, 1, 2 },
				[]() { return Setting(TEXT("MA.City.Grass")); }));
			if (HasSM6())
			{
				Out.Add(Numbers(Options, TEXT("Lighting"), TEXT("Lighting"), { TEXT("SM5"), TEXT("SM6") }, { 5, 6 },
					[]() { return Setting(TEXT("r.Shadow.Virtual.Enable")) > 0.f ? 6.f : 5.f; }));
			}
#if MA_WITH_DLSS
			// Only what this PC's card can do (S116): an RTX card has DLSS and Reflex, an RTX 40 or later Frame Generation.
			if (HasDlss())
			{
				TArray<FString> Names;
				TArray<int32> Values;
				const TArray<UDLSSMode> Can = UDLSSLibrary::GetSupportedDLSSModes();
				for (const UDLSSMode Mode : { UDLSSMode::Off, UDLSSMode::DLAA, UDLSSMode::Quality, UDLSSMode::Balanced, UDLSSMode::Performance, UDLSSMode::UltraPerformance })
				{
					if (Mode == UDLSSMode::Off || Can.Contains(Mode))
					{
						Names.Add(StaticEnum<UDLSSMode>()->GetDisplayNameTextByValue(static_cast<int64>(Mode)).ToString());
						Values.Add(static_cast<int32>(Mode));
					}
				}
				Out.Add(Numbers(Options, TEXT("NVIDIA DLSS"), TEXT("Dlss"), Names, Values, []() { return static_cast<float>(UDLSSMode::Off); }));
			}
			if (HasFrameGen())
			{
				TArray<FString> Names = { TEXT("Off") };
				TArray<int32> Values = { 0 };
				const TArray<EStreamlineDLSSGMode> Can = UStreamlineLibraryDLSSG::GetSupportedDLSSGModes();
				for (const EStreamlineDLSSGMode Mode : { EStreamlineDLSSGMode::On2X, EStreamlineDLSSGMode::On3X, EStreamlineDLSSGMode::On4X })
				{
					if (Can.Contains(Mode))
					{
						Names.Add(StaticEnum<EStreamlineDLSSGMode>()->GetDisplayNameTextByValue(static_cast<int64>(Mode)).ToString());
						Values.Add(static_cast<int32>(Mode));
					}
				}
				Out.Add(Numbers(Options, TEXT("Frame Generation"), TEXT("FrameGen"), Names, Values, []() { return static_cast<float>(UStreamlineLibraryDLSSG::GetDLSSGMode()); }));
			}
			if (HasReflex())
			{
				Out.Add(Numbers(Options, TEXT("NVIDIA Reflex"), TEXT("Reflex"), { TEXT("Off"), TEXT("On"), TEXT("Boost") },
					{ static_cast<int32>(EStreamlineReflexMode::Off), static_cast<int32>(EStreamlineReflexMode::Enabled), static_cast<int32>(EStreamlineReflexMode::Boost) },
					[]() { return static_cast<float>(UStreamlineLibraryReflex::GetReflexMode()); }));
			}
#endif
		}
		return Out;
	}

	const float PageWide = 1000.f, PageHigh = 600.f;
	const FLinearColor Line(0.75f, 0.75f, 0.75f), Grey(0.2f, 0.2f, 0.2f);

	TSharedRef<STextBlock> Words(const FString& Text, int32 Size, const FLinearColor& Colour)
	{
		return SNew(STextBlock).Text(FText::FromString(Text)).Font(FCoreStyle::GetDefaultFontStyle("Bold", Size)).ColorAndOpacity(Colour);
	}

	TSharedRef<SButton> Bare(const TSharedRef<SWidget>& Inside, TFunction<void()> Press)
	{
		return SNew(SButton)
			.ButtonStyle(&FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("NoBorder"))
			.ContentPadding(FMargin(12.f, 4.f))
			.OnClicked_Lambda([Press]() { Press(); return FReply::Handled(); })
			[Inside];
	}

	class SOptions : public SCompoundWidget
	{
	public:
		SLATE_BEGIN_ARGS(SOptions) {}
			SLATE_ARGUMENT(TWeakObjectPtr<UMAOptionsSubsystem>, Options)
		SLATE_END_ARGS()

		void Construct(const FArguments& Args)
		{
			Subsystem = Args._Options;
			Build();
		}

		/** (Re)builds the page for the tab in Tab. */
		void Build()
		{
			const TWeakObjectPtr<UMAOptionsSubsystem> Options = Subsystem;
			const bool bInStreet = Options.IsValid() && Options->IsPageInStreet();
			TSharedRef<SConstraintCanvas> Canvas = SNew(SConstraintCanvas);
			// Placed by its middle (X, Y) on the page.
			auto At = [&Canvas](float X, float Y, const TSharedRef<SWidget>& What)
			{
				Canvas->AddSlot().Anchors(FAnchors(0.f, 0.f)).Alignment(FVector2D(0.5f, 0.5f)).Offset(FMargin(X, Y, 0.f, 0.f)).AutoSize(true)[What];
			};
			auto Bar = [&Canvas](float X, float Y, float Wide, float High)
			{
				Canvas->AddSlot().Anchors(FAnchors(0.f, 0.f)).Alignment(FVector2D::ZeroVector).Offset(FMargin(X, Y, Wide, High))
					[SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(Line)];
			};
			// The frame, its top edge open around the title.
			Bar(0, 30, 360, 3);
			Bar(640, 30, PageWide - 640, 3);
			Bar(0, 30, 3, PageHigh - 30);
			Bar(PageWide - 3, 30, 3, PageHigh - 30);
			Bar(0, PageHigh - 3, PageWide, 3);
			At(500, 30, Words(TEXT("OPTIONS"), 30, FLinearColor::White));
			// Tab order: SCREEN, CONTROLS, AUDIO, VIDEO, VFX (P274, after VIDEO), GAMEPLAY, then the Dev
			// page (P240/P274) after the shipped pages, while MA.Dev.Show is on (default 1).
			const bool bShowDev = MADevSpace::ShowPage();
			const int32 ShownTab = Tab == 6 && !bShowDev ? 3 : Tab;
			TArray<const TCHAR*> Tabs = { TEXT("SCREEN"), TEXT("CONTROLS"), TEXT("AUDIO"), TEXT("VIDEO"), TEXT("VFX"), TEXT("GAMEPLAY") };
			TArray<float> Across = { 95, 255, 415, 565, 675, 865 };
			if (bShowDev)
			{
				Tabs.Add(TEXT("DEV"));
				Across = { 80, 215, 350, 475, 570, 710, 895 };
			}
			for (int32 I = 0; I < Tabs.Num(); ++I)
			{
				At(Across[I], 90, Bare(Words(Tabs[I], 18, I == ShownTab ? FLinearColor::White : Line), [this, I]() { ShowTab(I); }));
			}
			const TArray<FRow> All = ShownTab == 4 || ShownTab == 6 ? TArray<FRow>() : Rows(Options, ShownTab);
			for (int32 I = 0; I < All.Num(); ++I)
			{
				const FRow Row = All[I];
				// 50 apart, closer when there are more lines than fit (the DLSS ones)
				const float Down = 160.f + FMath::Min(50.f, 340.f / FMath::Max(1, All.Num() - 1)) * I;
				const auto Step = [Row](int32 By) { Row.Take((Row.Which() + By + Row.Names.Num()) % Row.Names.Num()); };
				const TSharedRef<SButton> Left = Bare(Words(TEXT("«"), 24, Line), [Step]() { Step(-1); });
				const TSharedRef<SButton> Right = Bare(Words(TEXT("»"), 24, Line), [Step]() { Step(1); });
				const TWeakPtr<SButton> WeakLeft = Left, WeakRight = Right;
				Canvas->AddSlot().Anchors(FAnchors(0.f, 0.f)).Alignment(FVector2D(0.f, 0.5f)).Offset(FMargin(235, Down, 0, 0)).AutoSize(true)
				[
					SNew(STextBlock)
					.Text(FText::FromString(Row.Label))
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 17))
					.ColorAndOpacity_Lambda([WeakLeft, WeakRight]()
					{
						const bool bOver = (WeakLeft.IsValid() && WeakLeft.Pin()->IsHovered()) || (WeakRight.IsValid() && WeakRight.Pin()->IsHovered());
						return FSlateColor(bOver ? FLinearColor::White : Grey);
					})
				];
				At(565, Down, Left);
				At(675, Down, SNew(STextBlock)
					.Text_Lambda([Row, Options]() { return FText::FromString(Row.bByDlss && Options.IsValid() && Options->DlssOn() ? FString(TEXT("DLSS")) : Row.Names[Row.Which()]); })
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
					.ColorAndOpacity(Line));
				At(785, Down, Right);
			}
			if (ShownTab == 4)
			{
				// P274: the VFX page. A Preset row sets every row (VfxSettings); each row below it is one real
				// variable (its name in small grey under its label), a slider (or on/off) set straight on the
				// CVar, Reset per row. Touching a row turns the preset Custom (MAVfxSettings::SetValue).
				TSharedRef<SVerticalBox> List = SNew(SVerticalBox);
				const auto PageWorld = [Options]() { return Options.IsValid() ? Options->GetPageWorld() : nullptr; };
				const auto Release = [Options]() { if (UMAOptionsSubsystem* Own = Options.Get()) { Own->SaveNow(); } };
				List->AddSlot().AutoHeight().Padding(0, 0, 0, 4)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
					[
						Words(TEXT("Preset sets every row; touching a row makes it Custom. Medium is the game's today (Speed.cpp's shadow values included)."), 13, Grey)
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
					[
						Bare(Words(TEXT("Reset page"), 15, Line), [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MAVfxSettings::ResetPage(Own, PageWorld()); } })
					]
				];
				// The Preset row: Low / Medium / High buttons and the preset the page is currently on.
				List->AddSlot().AutoHeight().Padding(0, 2, 0, 6)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
					[
						SNew(SBox).WidthOverride(280)
						[
							SNew(STextBlock)
							.Text(FText::FromString(TEXT("Preset")))
							.Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
							.ColorAndOpacity(Grey)
						]
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10, 0)
					[
						Bare(Words(TEXT("Low"), 15, Line), [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MAVfxSettings::ApplyPreset(Own, 0, PageWorld()); } })
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10, 0)
					[
						Bare(Words(TEXT("Medium"), 15, Line), [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MAVfxSettings::ApplyPreset(Own, 1, PageWorld()); } })
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 14, 0)
					[
						Bare(Words(TEXT("High"), 15, Line), [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MAVfxSettings::ApplyPreset(Own, 2, PageWorld()); } })
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
					[
						SNew(STextBlock)
						.Text_Lambda([Options]()
						{
							static const TCHAR* Names[4] = { TEXT("Low"), TEXT("Medium"), TEXT("High"), TEXT("Custom") };
							return FText::FromString(Names[FMath::Clamp(MAVfxSettings::PresetIndex(Options.Get()), 0, 3)]);
						})
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
						.ColorAndOpacity(Line)
					]
				];
				FString LastGroup;
				for (const FVfxVar& Var0 : MAVfxSettings::Vars())
				{
					const FVfxVar Var = Var0;
					if (LastGroup != Var.Group)
					{
						LastGroup = Var.Group;
						List->AddSlot().AutoHeight().Padding(0, 12, 0, 2)[Words(Var.Group, 16, FLinearColor::White)];
					}
					const FString VarName = Var.bStoredOnly ? FString::Printf(TEXT("%s · stored only (no CVar)"), Var.Name) : FString(Var.Name);
					TSharedRef<SHorizontalBox> RowBox = SNew(SHorizontalBox);
					RowBox->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
					[
						SNew(SBox).WidthOverride(280)
						[
							SNew(SVerticalBox)
							+ SVerticalBox::Slot().AutoHeight()
							[
								SNew(STextBlock)
								.Text(FText::FromString(Var.Label))
								.Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
								.ColorAndOpacity(Grey)
							]
							+ SVerticalBox::Slot().AutoHeight()
							[
								SNew(STextBlock)
								.Text(FText::FromString(VarName))
								.Font(FCoreStyle::GetDefaultFontStyle("Regular", 11))
								.ColorAndOpacity(FLinearColor(0.55f, 0.55f, 0.55f))
							]
						]
					];
					if (Var.bBool)
					{
						const auto ToggleVar = [Var, Options, PageWorld]()
						{
							if (UMAOptionsSubsystem* Own = Options.Get())
							{
								MAVfxSettings::SetValue(Own, Var, MAVfxSettings::EffectiveValue(Own, Var) > 0.5f ? 0.f : 1.f, true, PageWorld());
							}
						};
						RowBox->AddSlot().AutoWidth().VAlign(VAlign_Center)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().AutoWidth()[Bare(Words(TEXT("«"), 20, Line), ToggleVar)]
							+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0)
							[
								SNew(SBox).WidthOverride(44)
								[
									SNew(STextBlock)
									.Text_Lambda([Var, Options]() { return FText::FromString(MAVfxSettings::EffectiveValue(Options.Get(), Var) > 0.5f ? TEXT("On") : TEXT("Off")); })
									.Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
									.ColorAndOpacity(Line)
								]
							]
							+ SHorizontalBox::Slot().AutoWidth()[Bare(Words(TEXT("»"), 20, Line), ToggleVar)]
						];
					}
					else
					{
						RowBox->AddSlot().AutoWidth().VAlign(VAlign_Center)
						[
							SNew(SBox).WidthOverride(340).HeightOverride(24)
							[
								SNew(SSlider)
								.MinValue(Var.Min)
								.MaxValue(Var.Max)
								.Value_Lambda([Var, Options]() { return MAVfxSettings::EffectiveValue(Options.Get(), Var); })
								.OnValueChanged_Lambda([Var, Options, PageWorld](float V) { if (UMAOptionsSubsystem* Own = Options.Get()) { MAVfxSettings::SetValue(Own, Var, V, false, PageWorld()); } })
								.OnMouseCaptureEnd_Lambda([Release]() { Release(); })
							]
						];
						RowBox->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)
						[
							SNew(SBox).WidthOverride(70)
							[
								SNew(STextBlock)
								.Text_Lambda([Var, Options]()
								{
									const float V = MAVfxSettings::EffectiveValue(Options.Get(), Var);
									if (MAVfxSettings::IsChoiceRow(Var))
									{
										return FText::FromString(MAVfxSettings::ChoiceText(Var, V));
									}
									return FText::FromString(Var.Decimals == 0 ? FString::Printf(TEXT("%.0f"), V) : Var.Decimals == 1 ? FString::Printf(TEXT("%.1f"), V) : FString::Printf(TEXT("%.2f"), V));
								})
								.Font(FCoreStyle::GetDefaultFontStyle("Bold", 15))
								.ColorAndOpacity(Line)
							]
						];
					}
					RowBox->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(10, 0, 0, 0)
					[
						Bare(Words(TEXT("Reset"), 13, Line), [Var, Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MAVfxSettings::ResetRow(Own, Var, PageWorld()); } })
					];
					List->AddSlot().AutoHeight().Padding(0, 2)[RowBox];
				}
				Canvas->AddSlot().Anchors(FAnchors(0.f, 0.f)).Alignment(FVector2D::ZeroVector).Offset(FMargin(60, 135, 880, 400))
				[
					SNew(SBox).WidthOverride(880).HeightOverride(400)
					[
						SNew(SScrollBox) + SScrollBox::Slot()[List] // P272: a scroll box takes slots, not a [child]
					]
				];
			}
			if (ShownTab == 6)
			{
				// P240: the Dev page. Each slider changes the running world as it moves (DevSpace, not yet
				// written to the file); letting go writes the choices beside the other pages' (SaveNow).
				// P274: the page is a scrolling list now - P240's rows first (same order, same setters),
				// then the cheats, teleports and debug overlays below them.
				TSharedRef<SVerticalBox> List = SNew(SVerticalBox);
				auto Heading = [&List](const TCHAR* Text)
				{
					List->AddSlot().AutoHeight().Padding(0, 12, 0, 2)[Words(Text, 16, FLinearColor::White)];
				};
				auto Note = [&List](const TCHAR* Text)
				{
					List->AddSlot().AutoHeight().Padding(0, 2, 0, 2)[Words(Text, 12, Grey)];
				};
				auto SliderRow = [&List](const TCHAR* Label, float Min, float Max, TFunction<float()> Get, TFunction<void(float)> Set, TFunction<FString()> Show, TFunction<void()> Release)
				{
					List->AddSlot().AutoHeight().Padding(0, 2)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[
							SNew(SBox).WidthOverride(260)
							[
								SNew(STextBlock)
								.Text(FText::FromString(Label))
								.Font(FCoreStyle::GetDefaultFontStyle("Bold", 17))
								.ColorAndOpacity(Grey)
							]
						]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
						[
							SNew(SBox).WidthOverride(340).HeightOverride(24)
							[
								SNew(SSlider)
								.MinValue(Min)
								.MaxValue(Max)
								.Value_Lambda([Get]() { return Get(); })
								.OnValueChanged_Lambda([Set](float V) { Set(V); })
								.OnMouseCaptureEnd_Lambda([Release]() { Release(); })
							]
						]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)
						[
							SNew(STextBlock)
							.Text_Lambda([Show]() { return FText::FromString(Show()); })
							.Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
							.ColorAndOpacity(Line)
						]
					];
				};
				auto ToggleRow = [&List](const TCHAR* Label, TFunction<FText()> Show, TFunction<void()> Toggle)
				{
					List->AddSlot().AutoHeight().Padding(0, 2)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[
							SNew(SBox).WidthOverride(260)
							[
								SNew(STextBlock)
								.Text(FText::FromString(Label))
								.Font(FCoreStyle::GetDefaultFontStyle("Bold", 17))
								.ColorAndOpacity(Grey)
							]
						]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Bare(Words(TEXT("«"), 20, Line), Toggle)]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4, 0)
						[
							SNew(SBox).WidthOverride(52)
							[
								SNew(STextBlock)
								.Text_Lambda([Show]() { return Show(); })
								.Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
								.ColorAndOpacity(Line)
							]
						]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Bare(Words(TEXT("»"), 20, Line), Toggle)]
					];
				};
				auto ButtonRow = [&List](const FString& Text, TFunction<void()> Press)
				{
					List->AddSlot().AutoHeight().Padding(0, 1)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth()[Bare(Words(Text, 15, Line), Press)]
					];
				};
				const auto PageWorld = [Options]() { return Options.IsValid() ? Options->GetPageWorld() : nullptr; };
				const auto Release = [Options]() { if (UMAOptionsSubsystem* Own = Options.Get()) { Own->SaveNow(); } };
				Heading(TEXT("Weather and light"));
				SliderRow(TEXT("Time of Day"), 0.f, 24.f,
					[Options, PageWorld]() { return MADevSpace::TimeHourForDisplay(Options.Get(), PageWorld()); },
					[Options, PageWorld](float V) { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetTimeHour(Own, V, PageWorld(), false); } },
					[Options, PageWorld]() { return FString::Printf(TEXT("%.1f h"), MADevSpace::TimeHourForDisplay(Options.Get(), PageWorld())); },
					Release);
				List->AddSlot().AutoHeight().Padding(268, 0, 0, 2)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 14, 0)[Bare(Words(TEXT("Noon"), 15, Line), [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetTimeHour(Own, 12.f, PageWorld(), true); } })]
					+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 14, 0)[Bare(Words(TEXT("Dusk"), 15, Line), [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetTimeHour(Own, 17.5f, PageWorld(), true); } })]
					+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 14, 0)[Bare(Words(TEXT("Night"), 15, Line), [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetTimeHour(Own, 0.f, PageWorld(), true); } })]
					+ SHorizontalBox::Slot().AutoWidth()[Bare(Words(TEXT("Off"), 15, Line), [Options]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::ClearTimeHour(Own); } })]
				];
				SliderRow(TEXT("Rain"), 0.f, 1.f,
					[Options, PageWorld]() { return MADevSpace::RainForDisplay(Options.Get(), PageWorld()); },
					[Options, PageWorld](float V) { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetRain(Own, V, PageWorld(), false); } },
					[Options, PageWorld]() { return FString::Printf(TEXT("%.0f%%"), MADevSpace::RainForDisplay(Options.Get(), PageWorld()) * 100.f); },
					Release);
				SliderRow(TEXT("Fog Density"), 0.f, 3.f,
					[Options]() { return Options.IsValid() ? Options->DevFogMultiplier() : 1.f; },
					[Options, PageWorld](float V) { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetFogMultiplier(Own, V, PageWorld(), false); } },
					[Options]() { return FString::Printf(TEXT("x%.1f"), Options.IsValid() ? Options->DevFogMultiplier() : 1.f); },
					Release);
				SliderRow(TEXT("Sun Intensity"), 0.f, 4.f,
					[Options]() { return Options.IsValid() ? Options->DevSunMultiplier() : 1.f; },
					[Options, PageWorld](float V) { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetSunMultiplier(Own, V, PageWorld(), false); } },
					[Options]() { return FString::Printf(TEXT("x%.1f"), Options.IsValid() ? Options->DevSunMultiplier() : 1.f); },
					Release);
				ToggleRow(TEXT("Neutral Light"),
					[Options]() { return FText::FromString(Options.IsValid() && Options->DevNeutralLight() ? TEXT("On") : TEXT("Off")); },
					[Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetNeutralLight(Own, !Own->DevNeutralLight(), PageWorld(), true); } });
				Note(TEXT("Neutral Light: white daylight on the new-game screen, for skin and hair. MA.Dev.Show 0 hides this page."));

				// P292: the runtime city's seed, typed for the next New Game. Enter commits it (saved as
				// DevCitySeed in DevSpace); empty or 0 clears it, and the dice screen's roll is in charge.
				Heading(TEXT("Runtime city"));
				List->AddSlot().AutoHeight().Padding(0, 2)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
					[
						SNew(SBox).WidthOverride(260)
						[
							SNew(STextBlock)
							.Text(FText::FromString(TEXT("City Seed")))
							.Font(FCoreStyle::GetDefaultFontStyle("Bold", 17))
							.ColorAndOpacity(Grey)
						]
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
					[
						SNew(SBox).WidthOverride(160)
						[
							SNew(SEditableTextBox)
							.Text(FText::FromString(Options.IsValid() && MADevSpace::CitySeedOverride(Options.Get()) > 0
								? FString::FromInt(MADevSpace::CitySeedOverride(Options.Get())) : TEXT("")))
							.OnTextCommitted_Lambda([Options](const FText& Text, ETextCommit::Type Commit)
							{
								if (Commit == ETextCommit::OnEnter)
								{
									if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetCitySeed(Own, FCString::Atoi(*Text.ToString()), true); }
								}
							})
						]
					]
				];
				Note(TEXT("City Seed + Enter: the seed the next New Game builds its runtime city from, while [MACity] bRuntimeCity is on in DefaultGame.ini. MA.Dev.CitySeed does the same."));

				// P274: the cheats. Session only (never saved, off at launch); a DEV tag shows on the HUD while one is on.
				Heading(TEXT("Cheats - this session only, off at launch"));
				const auto OnOff = [](bool bOn) { return FText::FromString(bOn ? TEXT("On") : TEXT("Off")); };
				ToggleRow(TEXT("God Mode"),
					[Options, OnOff]() { return OnOff(Options.IsValid() && Options->DevGodMode()); },
					[Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetGodMode(Own, !Own->DevGodMode(), PageWorld()); } });
				ToggleRow(TEXT("Zombies Off"),
					[Options, OnOff]() { return OnOff(Options.IsValid() && Options->DevZombiesOff()); },
					[Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetZombiesOff(Own, !Own->DevZombiesOff(), PageWorld()); } });
				ToggleRow(TEXT("Freeze Zombies"),
					[Options, OnOff]() { return OnOff(Options.IsValid() && Options->DevFreezeZombies()); },
					[Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetFreezeZombies(Own, !Own->DevFreezeZombies(), PageWorld()); } });
				ToggleRow(TEXT("Fly"),
					[Options, OnOff]() { return OnOff(Options.IsValid() && Options->DevFly()); },
					[Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetFly(Own, !Own->DevFly(), PageWorld()); } });
				ToggleRow(TEXT("Infinite Ammo"),
					[Options, OnOff]() { return OnOff(Options.IsValid() && Options->DevInfiniteAmmo()); },
					[Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetInfiniteAmmo(Own, !Own->DevInfiniteAmmo(), PageWorld()); } });
				SliderRow(TEXT("Time Scale"), 0.25f, 2.f,
					[Options]() { return Options.IsValid() ? Options->DevTimeScale() : 1.f; },
					[Options, PageWorld](float V) { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetTimeScale(Own, V, PageWorld()); } },
					[Options]() { return FString::Printf(TEXT("x%.2f"), Options.IsValid() ? Options->DevTimeScale() : 1.f); },
					Release);
				Note(TEXT("Zombies Off sets MA.Zombie.PoolSize and the active cap to 0 and despawns the activated zombies now. Freeze stops the spawned zombie actors."));

				Heading(TEXT("Teleport - the local pawn goes there"));
				for (const MADevSpace::FDevTeleportSpot& Spot : MADevSpace::TeleportSpots(PageWorld()))
				{
					const FString SpotId = Spot.Id;
					ButtonRow(Spot.Label, [SpotId, PageWorld]() { MADevSpace::TeleportToSpot(PageWorld(), SpotId); });
				}

				Heading(TEXT("Debug overlays"));
				for (const TCHAR* DebugName : { TEXT("MA.Companion.Debug"), TEXT("MA.NPC.Debug"), TEXT("MA.Zombie.HordeDebug"), TEXT("MA.Zombie.SightDebug"), TEXT("MA.Zombie.AngerDebug"), TEXT("MA.Acoustic.Debug") })
				{
					ToggleRow(DebugName,
						[DebugName, OnOff]() { return OnOff(MADevSpace::DebugOverlayOn(DebugName)); },
						[DebugName]() { MADevSpace::SetDebugOverlay(DebugName, !MADevSpace::DebugOverlayOn(DebugName)); });
				}
				Canvas->AddSlot().Anchors(FAnchors(0.f, 0.f)).Alignment(FVector2D::ZeroVector).Offset(FMargin(60, 135, 880, 400))
				[
					SNew(SBox).WidthOverride(880).HeightOverride(400)
					[
						SNew(SScrollBox) + SScrollBox::Slot()[List] // P272: a scroll box takes slots, not a [child]
					]
				];
			}
			At(135, PageHigh - 45, Bare(Words(bInStreet ? TEXT("BACK TO GAME") : TEXT("BACK"), 18, Line), [Options]()
			{
				if (UMAOptionsSubsystem* Own = Options.Get())
				{
					Own->Close();
				}
			}));
			if (bInStreet)
			{
				At(880, PageHigh - 45, Bare(Words(TEXT("MAIN MENU"), 18, Line), [Options]()
				{
					if (UMAOptionsSubsystem* Own = Options.Get())
					{
						UWorld* World = Own->GetPageWorld();
						Own->Close();
						if (World)
						{
							UGameplayStatics::OpenLevel(World, TEXT("/Game/Maps/Menu"));
						}
					}
				}));
			}
			At(500, PageHigh - 45, Bare(Words(TEXT("RESET DEFAULTS"), 18, Line), [Options]()
			{
				if (UMAOptionsSubsystem* Own = Options.Get())
				{
					Own->ResetDefaults(Own->GetPageWorld());
				}
			}));
			ChildSlot
			[
				SNew(SOverlay)
				+ SOverlay::Slot()
				[
					SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor(0.f, 0.f, 0.f, 0.9f))
				]
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
				[
					SNew(SScaleBox).Stretch(EStretch::ScaleToFit).StretchDirection(EStretchDirection::DownOnly)
					[
						SNew(SBox).WidthOverride(PageWide).HeightOverride(PageHigh)[Canvas]
					]
				]
			];
		}

		virtual bool SupportsKeyboardFocus() const override { return true; }

		virtual FReply OnKeyDown(const FGeometry&, const FKeyEvent& Pressed) override
		{
			if (Pressed.GetKey() == EKeys::Escape)
			{
				if (UMAOptionsSubsystem* Own = Subsystem.Get())
				{
					Own->Close();
				}
				return FReply::Handled();
			}
			return FReply::Unhandled();
		}

		virtual FReply OnMouseButtonDown(const FGeometry&, const FPointerEvent&) override { return FReply::Handled(); }

		virtual void Tick(const FGeometry&, const double, const float) override
		{
			// Next frame, not in the tab button's own click: rebuilding there would take the button down under its click.
			if (bPendingTab)
			{
				bPendingTab = false;
				Build();
			}
		}

	private:
		void ShowTab(int32 I)
		{
			if (Tab != I)
			{
				Tab = I;
				bPendingTab = true;
			}
		}

		TWeakObjectPtr<UMAOptionsSubsystem> Subsystem;
		int32 Tab = 3; // VIDEO, as the page opened before the other tabs had rows
		bool bPendingTab = false;
	};

	FAutoConsoleCommandWithWorldAndArgs FpsCommand(TEXT("MA.ShowFps"), TEXT("MA.ShowFps 0|1: the FPS counter in the top left."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UMAOptionsSubsystem* Options = OptionsOf(World))
			{
				Options->Keep(TEXT("ShowFps"), Args.Num() > 0 ? FCString::Atoi(*Args[0]) : !Options->ShowFps());
			}
		}));

	FAutoConsoleCommandWithWorld PageCommand(TEXT("MA.Options"), TEXT("Opens the options page."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) { MAOptions::Open(World, true); }));
}

void UMAOptionsSubsystem::Deinitialize()
{
	if (UGameViewportClient* View = Viewport.Get())
	{
		if (Page)
		{
			View->RemoveViewportWidgetContent(Page.ToSharedRef());
		}
		if (Counter)
		{
			View->RemoveViewportWidgetContent(Counter.ToSharedRef());
		}
		if (DevTag)
		{
			View->RemoveViewportWidgetContent(DevTag.ToSharedRef());
		}
	}
	Page.Reset();
	Counter.Reset();
	DevTag.Reset();
	Viewport.Reset();
	PageWorld.Reset();
	bPageInStreet = false;
	Super::Deinitialize();
}

void UMAOptionsSubsystem::Read()
{
	if (bRead)
	{
		return;
	}
	bRead = true;
	TArray<FString> Lines;
	if (UsesFile() && FFileHelper::LoadFileToStringArray(Lines, *File()))
	{
		for (const FString& One : Lines)
		{
			FString Name, Value;
			if (One.Split(TEXT("="), &Name, &Value))
			{
				Saved.Add(Name, FCString::Atoi(*Value));
			}
		}
	}
	CaptureDefaults();
}

void UMAOptionsSubsystem::CaptureDefaults()
{
	if (bCapturedDefaults)
	{
		return;
	}
	bCapturedDefaults = true;
	// Before the first Apply: the game as it is now is the shipped look on this PC.
	if (ScaleAtStart < 0.f)
	{
		ScaleAtStart = Setting(TEXT("r.ScreenPercentage"));
	}
	DefaultWidth = static_cast<int32>(GSystemResolution.ResX);
	DefaultHeight = static_cast<int32>(GSystemResolution.ResY);
	DefaultWindowMode = static_cast<int32>(GSystemResolution.WindowMode);
	DefaultVSync = Setting(TEXT("r.VSync"));
	DefaultAntiAliasing = Setting(TEXT("r.AntiAliasingMethod"));
	DefaultMaxFps = Setting(TEXT("t.MaxFPS"));
	DefaultLighting = Setting(TEXT("r.Shadow.Virtual.Enable")) > 0.f ? 6 : 5;
	DefaultGrass = FMath::RoundToInt(Setting(TEXT("MA.City.Grass")));
#if MA_WITH_DLSS
	DefaultDlss = static_cast<int32>(UDLSSMode::Off);
	if (HasFrameGen())
	{
		DefaultFrameGen = static_cast<int32>(UStreamlineLibraryDLSSG::GetDLSSGMode());
	}
	if (HasReflex())
	{
		DefaultReflex = static_cast<int32>(UStreamlineLibraryReflex::GetReflexMode());
	}
#endif
	MAVfxSettings::CaptureDefaults(); // P274: the VFX defaults, taken with the rest (Speed.cpp already ran)
}

void UMAOptionsSubsystem::Keep(const TCHAR* Name, int32 Value)
{
	Saved.Add(Name, Value);
	SaveFile();
}

void UMAOptionsSubsystem::Stage(const TCHAR* Name, int32 Value)
{
	Saved.Add(Name, Value);
}

void UMAOptionsSubsystem::SaveNow() const
{
	SaveFile();
}

void UMAOptionsSubsystem::Forget(const TCHAR* Name)
{
	Saved.Remove(Name);
	SaveFile();
}

void UMAOptionsSubsystem::SaveFile() const
{
	if (!UsesFile())
	{
		return;
	}
	TArray<FString> Lines;
	for (const TPair<FString, int32>& One : Saved)
	{
		Lines.Add(FString::Printf(TEXT("%s=%d"), *One.Key, One.Value));
	}
	FFileHelper::SaveStringArrayToFile(Lines, *File());
}

bool UMAOptionsSubsystem::ShowFps() const
{
	const int32* Chosen = Saved.Find(TEXT("ShowFps"));
	return Chosen ? *Chosen != 0 : !ByItself();
}

bool UMAOptionsSubsystem::DlssOn() const
{
#if MA_WITH_DLSS
	const int32* Mode = Saved.Find(TEXT("Dlss"));
	return Mode && *Mode != static_cast<int32>(UDLSSMode::Off) && HasDlss();
#else
	return false;
#endif
}

float UMAOptionsSubsystem::ThirdPersonFov() const
{
	const int32* Chosen = Saved.Find(TEXT("ThirdPersonFov"));
	return Chosen ? FMath::Clamp(static_cast<float>(*Chosen), 75.f, 100.f) : 80.f;
}

EMAAimShoulder UMAOptionsSubsystem::DefaultAimShoulder() const
{
	const int32* Chosen = Saved.Find(TEXT("AimShoulder"));
	return Chosen && *Chosen == 1 ? EMAAimShoulder::Left : EMAAimShoulder::Right;
}

bool UMAOptionsSubsystem::AutoShoulder() const
{
	const int32* Chosen = Saved.Find(TEXT("AimShoulder"));
	return !Chosen || *Chosen == 2;
}

bool UMAOptionsSubsystem::SmartCamera() const
{
	const int32* Chosen = Saved.Find(TEXT("SmartCamera"));
	return !Chosen || *Chosen != 0;
}

float UMAOptionsSubsystem::CameraSway() const
{
	const int32* Chosen = Saved.Find(TEXT("CameraSway"));
	return Chosen ? FMath::Clamp(*Chosen, 0, 2) * 0.5f : 1.f;
}

float UMAOptionsSubsystem::MouseSensitivity() const
{
	const int32* Chosen = Saved.Find(TEXT("MouseSensitivity"));
	return Chosen ? FMath::Clamp(static_cast<float>(*Chosen), 50.f, 200.f) / 100.f : 1.f;
}

bool UMAOptionsSubsystem::InvertY() const
{
	const int32* Chosen = Saved.Find(TEXT("InvertY"));
	return Chosen && *Chosen != 0;
}

EMATimeOfDayMode UMAOptionsSubsystem::TimeOfDayMode() const
{
	const int32* Chosen = Saved.Find(TEXT("TimeOfDay"));
	const int32 Mode = Chosen ? FMath::Clamp(*Chosen, 0, 4) : 0;
	return static_cast<EMATimeOfDayMode>(Mode);
}

float UMAOptionsSubsystem::MasterVolume() const
{
	const int32* Chosen = Saved.Find(TEXT("MasterVolume"));
	return Chosen ? FMath::Clamp(static_cast<float>(*Chosen), 0.f, 100.f) / 100.f : 1.f;
}

float UMAOptionsSubsystem::SfxVolume() const
{
	const int32* Chosen = Saved.Find(TEXT("SfxVolume"));
	return Chosen ? FMath::Clamp(static_cast<float>(*Chosen), 0.f, 100.f) / 100.f : 1.f;
}

float UMAOptionsSubsystem::AmbientVolume() const
{
	const int32* Chosen = Saved.Find(TEXT("AmbientVolume"));
	return Chosen ? FMath::Clamp(static_cast<float>(*Chosen), 0.f, 100.f) / 100.f : 1.f;
}

float UMAOptionsSubsystem::VoicesVolume() const
{
	const int32* Chosen = Saved.Find(TEXT("VoicesVolume"));
	return Chosen ? FMath::Clamp(static_cast<float>(*Chosen), 0.f, 100.f) / 100.f : 1.f;
}

float UMAOptionsSubsystem::DevTimeHour() const
{
	const int32* Chosen = Saved.Find(TEXT("DevHour"));
	return Chosen ? FMath::Clamp(static_cast<float>(*Chosen), 0.f, 240.f) / 10.f : -1.f;
}

float UMAOptionsSubsystem::DevRain() const
{
	const int32* Chosen = Saved.Find(TEXT("DevRain"));
	return Chosen ? FMath::Clamp(static_cast<float>(*Chosen), 0.f, 100.f) / 100.f : -1.f;
}

float UMAOptionsSubsystem::DevFogMultiplier() const
{
	const int32* Chosen = Saved.Find(TEXT("DevFog"));
	return Chosen ? FMath::Clamp(static_cast<float>(*Chosen), 0.f, 30.f) / 10.f : 1.f;
}

float UMAOptionsSubsystem::DevSunMultiplier() const
{
	const int32* Chosen = Saved.Find(TEXT("DevSun"));
	return Chosen ? FMath::Clamp(static_cast<float>(*Chosen), 0.f, 40.f) / 10.f : 1.f;
}

bool UMAOptionsSubsystem::DevNeutralLight() const
{
	const int32* Chosen = Saved.Find(TEXT("DevNeutral"));
	return Chosen && *Chosen != 0;
}

void UMAOptionsSubsystem::ResetDefaults(UWorld* World)
{
	Read();
	CaptureDefaults();
	// The shipped values, through the same Apply the saved ones go through; then nothing is saved,
	// so the next start is the shipped game on this PC (the capture above) as well.
	TMap<FString, int32> Shipped;
	if (DefaultWidth > 0 && DefaultHeight > 0)
	{
		Shipped.Add(TEXT("Width"), DefaultWidth);
		Shipped.Add(TEXT("Height"), DefaultHeight);
	}
	if (DefaultWindowMode >= 0 && DefaultWindowMode <= 2)
	{
		Shipped.Add(TEXT("WindowMode"), DefaultWindowMode);
	}
	Shipped.Add(TEXT("VSync"), FMath::RoundToInt(DefaultVSync));
	Shipped.Add(TEXT("AntiAliasing"), FMath::RoundToInt(DefaultAntiAliasing));
	Shipped.Add(TEXT("RenderScale"), 0);
	Shipped.Add(TEXT("FpsLimit"), FMath::RoundToInt(DefaultMaxFps));
	Shipped.Add(TEXT("Lighting"), DefaultLighting);
	Shipped.Add(TEXT("Grass"), DefaultGrass);
#if MA_WITH_DLSS
	Shipped.Add(TEXT("Dlss"), DefaultDlss);
	Shipped.Add(TEXT("FrameGen"), DefaultFrameGen);
	Shipped.Add(TEXT("Reflex"), DefaultReflex);
#endif
	MAVfxSettings::AddCapturedDefaults(Shipped); // P274: the VFX page resets with the rest, in this session too
	Saved = Shipped;
	Apply(World);
	Saved.Empty();
	SaveFile();
}

void UMAOptionsSubsystem::Apply(UWorld* World)
{
	if (ScaleAtStart < 0.f)
	{
		ScaleAtStart = Setting(TEXT("r.ScreenPercentage"));
	}
	if (const int32* Value = Saved.Find(TEXT("Lighting")); Value && HasSM6())
	{
		const bool bFull = *Value == 6;
		Set(TEXT("r.Shadow.Virtual.Enable"), bFull ? 1 : 0);
		Set(TEXT("r.DynamicGlobalIlluminationMethod"), bFull ? 1 : 0); // Lumen, or none
		Set(TEXT("r.ReflectionMethod"), bFull ? 1 : 2);                // Lumen, or screen space
		// P360: Lumen's light version (7 ms of card time less, looks the same here); the old look keeps the engine's 3.
		Set(TEXT("sg.GlobalIlluminationQuality"), bFull ? 1 : 3);
		Set(TEXT("r.Shadow.DistanceScale"), bFull ? 1.f : 0.5f);       // Speed.cpp's half is for the old shadows
	}
	if (const int32* Value = Saved.Find(TEXT("Grass")))
	{
		Set(TEXT("MA.City.Grass"), *Value);
	}
	if (const int32* Value = Saved.Find(TEXT("AntiAliasing")))
	{
		Set(TEXT("r.AntiAliasingMethod"), *Value);
	}
	const int32* Scale = Saved.Find(TEXT("RenderScale"));
	if (Scale || Saved.Contains(TEXT("Dlss")))
	{
		Set(TEXT("r.ScreenPercentage"), Scale && *Scale ? *Scale : ScaleAtStart);
	}
#if MA_WITH_DLSS
	// DLSS takes the place of the smoothing and the render scale while it is on.
	if (const int32* Mode = Saved.Find(TEXT("Dlss")); Mode && HasDlss())
	{
		if (DlssOn())
		{
			const float Method = Setting(TEXT("r.AntiAliasingMethod"));
			if (Method != 2.f && Method != 4.f) // DLSS stands in for a temporal one
			{
				Set(TEXT("r.AntiAliasingMethod"), 4);
			}
			Set(TEXT("r.ScreenPercentage"), DlssScale(static_cast<UDLSSMode>(*Mode)));
		}
		UDLSSLibrary::EnableDLSS(DlssOn());
	}
	if (const int32* Mode = Saved.Find(TEXT("FrameGen")); Mode && HasFrameGen())
	{
		UStreamlineLibraryDLSSG::SetDLSSGMode(static_cast<EStreamlineDLSSGMode>(*Mode));
	}
	if (const int32* Mode = Saved.Find(TEXT("Reflex")); Mode && HasReflex())
	{
		UStreamlineLibraryReflex::SetReflexMode(static_cast<EStreamlineReflexMode>(*Mode));
	}
#endif
	if (const int32* Value = Saved.Find(TEXT("VSync")))
	{
		Set(TEXT("r.VSync"), *Value);
	}
	if (const int32* Value = Saved.Find(TEXT("FpsLimit")))
	{
		Set(TEXT("t.MaxFPS"), *Value);
	}
	const int32* Wide = Saved.Find(TEXT("Width"));
	const int32* High = Saved.Find(TEXT("Height"));
	const int32* Mode = Saved.Find(TEXT("WindowMode"));
	if (GEngine && ((Wide && High) || Mode))
	{
		const int32 How = Mode ? *Mode : GSystemResolution.WindowMode;
		GEngine->Exec(World, *FString::Printf(TEXT("r.SetRes %dx%d%s"), Wide ? *Wide : static_cast<int32>(GSystemResolution.ResX),
			High ? *High : static_cast<int32>(GSystemResolution.ResY), How == 0 ? TEXT("f") : How == 1 ? TEXT("wf") : TEXT("w")));
	}
	MAVfxSettings::ApplySaved(this, World); // P274: saved VFX rows, after the Lighting block above (a saved
	                                      // r.Shadow.DistanceScale wins over it; unsaved rows stay untouched)
	MADevSpace::ApplyWorld(this, World); // P240: the saved dev time and rain, and the helper that holds them
}

APlayerController* UMAOptionsSubsystem::LocalController(UWorld* World) const
{
	const UGameInstance* Game = GetGameInstance();
	return World && Game ? Game->GetFirstLocalPlayerController(World) : nullptr;
}

void UMAOptionsSubsystem::Begin(UWorld* World)
{
	const UGameInstance* Game = GetGameInstance();
	UGameViewportClient* View = Game ? Game->GetGameViewportClient() : nullptr;
	if (!World || !View)
	{
		return;
	}
	Read();
	Apply(World);
	if (Counter)
	{
		View->RemoveViewportWidgetContent(Counter.ToSharedRef());
	}
	Counter = SNew(SFpsCounter).Options(this);
	View->AddViewportWidgetContent(Counter.ToSharedRef(), 60);
	if (DevTag)
	{
		View->RemoveViewportWidgetContent(DevTag.ToSharedRef());
	}
	DevTag = SNew(SDevTag).Options(this); // P274: on only while a Dev cheat is on
	View->AddViewportWidgetContent(DevTag.ToSharedRef(), 61);
	Viewport = View;
}

void UMAOptionsSubsystem::Open(UWorld* World, bool bInStreet)
{
	const UGameInstance* Game = GetGameInstance();
	UGameViewportClient* View = Game ? Game->GetGameViewportClient() : nullptr;
	if (!World || !View)
	{
		return;
	}
	Close();
	Read();
	PageWorld = World;
	bPageInStreet = bInStreet;
	Page = SNew(SOptions).Options(this);
	View->AddViewportWidgetContent(Page.ToSharedRef(), 50);
	Viewport = View;
	if (APlayerController* Player = LocalController(World))
	{
		Player->SetInputMode(FInputModeUIOnly().SetWidgetToFocus(Page));
		Player->bShowMouseCursor = true;
		if (bInStreet && !ByItself()) // a run without a player goes on by the game's clock
		{
			UGameplayStatics::SetGamePaused(World, true);
		}
	}
}

void UMAOptionsSubsystem::Close()
{
	if (!Page)
	{
		return;
	}
	if (UGameViewportClient* View = Viewport.Get())
	{
		View->RemoveViewportWidgetContent(Page.ToSharedRef());
	}
	Page.Reset();
	UWorld* World = PageWorld.Get();
	APlayerController* Player = LocalController(World);
	if (!Player)
	{
		return;
	}
	if (bPageInStreet)
	{
		UGameplayStatics::SetGamePaused(World, false);
		Player->SetInputMode(FInputModeGameOnly());
		Player->bShowMouseCursor = false;
	}
	else
	{
		Player->SetInputMode(FInputModeGameAndUI());
		Player->bShowMouseCursor = true;
	}
	FSlateApplication::Get().SetAllUserFocusToGameViewport(); // the title screen's keys again
}

void MAOptions::Begin(UWorld* World)
{
	if (UMAOptionsSubsystem* Options = OptionsOf(World))
	{
		Options->Begin(World);
	}
}

void MAOptions::Open(UWorld* World, bool bInStreet)
{
	if (UMAOptionsSubsystem* Options = OptionsOf(World))
	{
		Options->Open(World, bInStreet);
	}
}

void MAOptions::Close()
{
	if (!GEngine)
	{
		return;
	}
	// Whichever game instance has a page up: one, except with several players in one editor.
	for (const FWorldContext& Context : GEngine->GetWorldContexts())
	{
		const UGameInstance* Game = Context.OwningGameInstance;
		if (UMAOptionsSubsystem* Options = Game ? Game->GetSubsystem<UMAOptionsSubsystem>() : nullptr)
		{
			Options->Close();
		}
	}
}

void MAOptions::Close(UWorld* World)
{
	if (UMAOptionsSubsystem* Options = OptionsOf(World))
	{
		Options->Close();
	}
}
