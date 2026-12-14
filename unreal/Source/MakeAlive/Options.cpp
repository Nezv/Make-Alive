#include "Options.h"

#include "DevSpace.h"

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
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/Layout/SScaleBox.h"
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

	/** The rows of one tab: 0 SCREEN, 1 CONTROLS, 2 AUDIO, 3 VIDEO, 4 GAMEPLAY. Tab 5 (DEV, P240) has no rows:
	 *  its sliders are built in SOptions::Build, where the time slider can live. */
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
			Out.Add(Numbers(Options, TEXT("Aim Shoulder"), TEXT("AimShoulder"), { TEXT("Right"), TEXT("Left") }, { 0, 1 }, []() { return 0.f; }));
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
		else if (Tab == 4)
		{
			Out.Add(Numbers(Options, TEXT("Time of Day"), TEXT("TimeOfDay"), { TEXT("Night"), TEXT("Dynamic 45m"), TEXT("Sunrise"), TEXT("Day"), TEXT("Dusk") }, { 0, 1, 2, 3, 4 }, []() { return 0.f; }));
		}
		else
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
			// The Dev page (P240) sits after the shipped pages, while MA.Dev.Show is on (default 1).
			const bool bShowDev = MADevSpace::ShowPage();
			const int32 ShownTab = Tab == 5 && !bShowDev ? 3 : Tab;
			TArray<const TCHAR*> Tabs = { TEXT("SCREEN"), TEXT("CONTROLS"), TEXT("AUDIO"), TEXT("VIDEO"), TEXT("GAMEPLAY") };
			TArray<float> Across = { 120, 295, 485, 665, 860 };
			if (bShowDev)
			{
				Tabs.Add(TEXT("DEV"));
				Across = { 105, 260, 415, 570, 725, 885 };
			}
			for (int32 I = 0; I < Tabs.Num(); ++I)
			{
				At(Across[I], 90, Bare(Words(Tabs[I], 18, I == ShownTab ? FLinearColor::White : Line), [this, I]() { ShowTab(I); }));
			}
			const TArray<FRow> All = ShownTab == 5 ? TArray<FRow>() : Rows(Options, ShownTab);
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
			if (ShownTab == 5)
			{
				// P240: the Dev page. Each slider changes the running world as it moves (DevSpace, not yet
				// written to the file); letting go writes the choices beside the other pages' (SaveNow).
				auto Label = [&Canvas](float Y, const TCHAR* Text)
				{
					Canvas->AddSlot().Anchors(FAnchors(0.f, 0.f)).Alignment(FVector2D(0.f, 0.5f)).Offset(FMargin(235, Y, 0, 0)).AutoSize(true)
					[
						SNew(STextBlock)
						.Text(FText::FromString(Text))
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 17))
						.ColorAndOpacity(Grey)
					];
				};
				auto Slider = [&At](float Y, float Min, float Max, TFunction<float()> Get, TFunction<void(float)> Set, TFunction<FString()> Show, TFunction<void()> Release)
				{
					At(600, Y, SNew(SBox).WidthOverride(340).HeightOverride(24)
					[
						SNew(SSlider)
						.MinValue(Min)
						.MaxValue(Max)
						.Value_Lambda([Get]() { return Get(); })
						.OnValueChanged_Lambda([Set](float V) { Set(V); })
						.OnMouseCaptureEnd_Lambda([Release]() { Release(); })
					]);
					At(845, Y, SNew(STextBlock)
						.Text_Lambda([Show]() { return FText::FromString(Show()); })
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
						.ColorAndOpacity(Line));
				};
				const auto PageWorld = [Options]() { return Options.IsValid() ? Options->GetPageWorld() : nullptr; };
				const auto Release = [Options]() { if (UMAOptionsSubsystem* Own = Options.Get()) { Own->SaveNow(); } };
				Label(170, TEXT("Time of Day"));
				Slider(170, 0.f, 24.f,
					[Options, PageWorld]() { return MADevSpace::TimeHourForDisplay(Options.Get(), PageWorld()); },
					[Options, PageWorld](float V) { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetTimeHour(Own, V, PageWorld(), false); } },
					[Options, PageWorld]() { return FString::Printf(TEXT("%.1f h"), MADevSpace::TimeHourForDisplay(Options.Get(), PageWorld())); },
					Release);
				At(480, 208, Bare(Words(TEXT("Noon"), 16, Line), [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetTimeHour(Own, 12.f, PageWorld(), true); } }));
				At(590, 208, Bare(Words(TEXT("Dusk"), 16, Line), [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetTimeHour(Own, 17.5f, PageWorld(), true); } }));
				At(700, 208, Bare(Words(TEXT("Night"), 16, Line), [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetTimeHour(Own, 0.f, PageWorld(), true); } }));
				At(810, 208, Bare(Words(TEXT("Off"), 16, Line), [Options]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::ClearTimeHour(Own); } }));
				Label(258, TEXT("Rain"));
				Slider(258, 0.f, 1.f,
					[Options, PageWorld]() { return MADevSpace::RainForDisplay(Options.Get(), PageWorld()); },
					[Options, PageWorld](float V) { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetRain(Own, V, PageWorld(), false); } },
					[Options, PageWorld]() { return FString::Printf(TEXT("%.0f%%"), MADevSpace::RainForDisplay(Options.Get(), PageWorld()) * 100.f); },
					Release);
				Label(308, TEXT("Fog Density"));
				Slider(308, 0.f, 3.f,
					[Options]() { return Options.IsValid() ? Options->DevFogMultiplier() : 1.f; },
					[Options, PageWorld](float V) { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetFogMultiplier(Own, V, PageWorld(), false); } },
					[Options]() { return FString::Printf(TEXT("x%.1f"), Options.IsValid() ? Options->DevFogMultiplier() : 1.f); },
					Release);
				Label(358, TEXT("Sun Intensity"));
				Slider(358, 0.f, 4.f,
					[Options]() { return Options.IsValid() ? Options->DevSunMultiplier() : 1.f; },
					[Options, PageWorld](float V) { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetSunMultiplier(Own, V, PageWorld(), false); } },
					[Options]() { return FString::Printf(TEXT("x%.1f"), Options.IsValid() ? Options->DevSunMultiplier() : 1.f); },
					Release);
				Label(420, TEXT("Neutral Light"));
				const auto ToggleNeutral = [Options, PageWorld]() { if (UMAOptionsSubsystem* Own = Options.Get()) { MADevSpace::SetNeutralLight(Own, !Own->DevNeutralLight(), PageWorld(), true); } };
				At(565, 420, Bare(Words(TEXT("«"), 24, Line), ToggleNeutral));
				At(675, 420, SNew(STextBlock)
					.Text_Lambda([Options]() { return FText::FromString(Options.IsValid() && Options->DevNeutralLight() ? TEXT("On") : TEXT("Off")); })
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
					.ColorAndOpacity(Line));
				At(785, 420, Bare(Words(TEXT("»"), 24, Line), ToggleNeutral));
				At(500, 478, Words(TEXT("Neutral Light: white daylight on the new-game screen, for skin and hair. MA.Dev.Show 0 hides this page."), 13, Grey));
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
	}
	Page.Reset();
	Counter.Reset();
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
	return Chosen && *Chosen != 0 ? EMAAimShoulder::Left : EMAAimShoulder::Right;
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
#if MA_WITH_DLSS
	Shipped.Add(TEXT("Dlss"), DefaultDlss);
	Shipped.Add(TEXT("FrameGen"), DefaultFrameGen);
	Shipped.Add(TEXT("Reflex"), DefaultReflex);
#endif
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
		Set(TEXT("r.Shadow.DistanceScale"), bFull ? 1.f : 0.5f);       // Speed.cpp's half is for the old shadows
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
