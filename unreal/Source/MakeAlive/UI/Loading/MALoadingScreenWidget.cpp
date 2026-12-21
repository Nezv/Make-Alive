#include "UI/Loading/MALoadingScreenWidget.h"

#include "Framework/Application/SlateApplication.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace MALoadingLook
{
	// Near black, a hair warm: the plain background.
	const FLinearColor Background(0.006f, 0.0055f, 0.005f, 1.f);
	// Off-white for the name.
	const FLinearColor Name(0.80f, 0.78f, 0.74f, 1.f);

	// The heartbeat, x 0..1 left to right, y -1 (top) .. 1 (bottom); every corner on a multiple of 1/40,
	// so the 1/80 samples below hit each corner exactly and the spike keeps its point.
	const FVector2D Trace[] = {
		{0.000, 0.00}, {0.300, 0.00}, {0.350, -0.14}, {0.400, 0.00}, {0.475, 0.00}, {0.525, 0.28},
		{0.575, -1.00}, {0.625, 0.62}, {0.675, 0.00}, {0.725, -0.20}, {0.800, 0.00}, {1.000, 0.00},
	};

	double TraceY(double X)
	{
		for (int32 I = 1; I < UE_ARRAY_COUNT(Trace); ++I)
		{
			if (X <= Trace[I].X)
			{
				const double A = (X - Trace[I - 1].X) / FMath::Max(1e-6, Trace[I].X - Trace[I - 1].X);
				return FMath::Lerp(Trace[I - 1].Y, Trace[I].Y, A);
			}
		}
		return 0.0;
	}
}

void SMALoadingIcon::Construct(const FArguments& InArgs)
{
	Color = InArgs._Color;
	Size = InArgs._Size;
	Period = FMath::Max(0.2f, InArgs._Period);
	StartTime = FSlateApplication::IsInitialized() ? FSlateApplication::Get().GetCurrentTime() : 0.0;
	RegisterActiveTimer(0.f, FWidgetActiveTimerDelegate::CreateSP(this, &SMALoadingIcon::Animate));
}

EActiveTimerReturnType SMALoadingIcon::Animate(double, float)
{
	Invalidate(EInvalidateWidgetReason::Paint);
	return EActiveTimerReturnType::Continue;
}

int32 SMALoadingIcon::OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
	FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const
{
	const FVector2D Local = AllottedGeometry.GetLocalSize();
	const double W = Local.X, H = Local.Y;
	const double Amp = H * 0.46;
	auto At = [&](double X) { return FVector2D(X * W, H * 0.5 + MALoadingLook::TraceY(X) * Amp); };

	const double Now = FSlateApplication::IsInitialized() ? FSlateApplication::Get().GetCurrentTime() : 0.0;
	const double Tail = 0.45;                      // tail length, in widths
	const double Phase = FMath::Fmod(Now - StartTime, (double)Period) / Period;
	const double Head = Phase * (1.0 + Tail);      // the head leaves the right edge before the next sweep starts
	const float Opacity = InWidgetStyle.GetColorAndOpacityTint().A;
	const FPaintGeometry Geo = AllottedGeometry.ToPaintGeometry();

	// The whole trace, faint: the icon still reads as a heartbeat between sweeps.
	{
		TArray<FVector2D> Line;
		for (int32 I = 0; I < UE_ARRAY_COUNT(MALoadingLook::Trace); ++I)
		{
			Line.Add(At(MALoadingLook::Trace[I].X));
		}
		FLinearColor Faint = Color;
		Faint.A = 0.16f * Opacity;
		FSlateDrawElement::MakeLines(OutDrawElements, LayerId, Geo, Line, ESlateDrawEffect::None, Faint, true, 1.5f);
	}

	// The sweep: short segments, brighter toward the head.
	const int32 Steps = 80;
	for (int32 S = 0; S < Steps; ++S)
	{
		const double X0 = double(S) / Steps, X1 = double(S + 1) / Steps;
		if (X1 > Head || X0 < Head - Tail)
		{
			continue;
		}
		const double Fade = 1.0 - (Head - X1) / Tail; // 1 at the head, 0 at the tail's end
		FLinearColor Tint = Color;
		Tint.A = float(FMath::Clamp(Fade * Fade, 0.0, 1.0)) * Opacity;
		TArray<FVector2D> Seg{ At(X0), At(X1) };
		FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 1, Geo, Seg, ESlateDrawEffect::None, Tint, true, 2.2f);
	}

	// The head: a small bright dot.
	if (Head >= 0.0 && Head <= 1.0)
	{
		const FVector2D P = At(Head);
		const float R = 2.6f;
		FLinearColor Dot = FLinearColor::LerpUsingHSV(Color, FLinearColor(1.f, 0.85f, 0.8f), 0.35f);
		Dot.A = Opacity;
		FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 2,
			AllottedGeometry.ToPaintGeometry(FVector2f(R * 2.f, R * 2.f), FSlateLayoutTransform(FVector2f(P.X - R, P.Y - R))),
			FCoreStyle::Get().GetBrush(TEXT("WhiteBrush")), ESlateDrawEffect::None, Dot);
	}
	return LayerId + 2;
}

void SMALoadingScreen::Construct(const FArguments& InArgs)
{
	FSlateFontInfo NameFont = FCoreStyle::GetDefaultFontStyle(TEXT("Bold"), 20);
	NameFont.LetterSpacing = 320;

	ChildSlot
	[
		SNew(SBorder)
		.BorderImage(FCoreStyle::Get().GetBrush(TEXT("WhiteBrush")))
		.BorderBackgroundColor(MALoadingLook::Background)
		.Padding(0.f)
		[
			SNew(SOverlay)
			+ SOverlay::Slot()
			.HAlign(HAlign_Right)
			.VAlign(VAlign_Bottom)
			.Padding(FMargin(0.f, 0.f, 64.f, 52.f))
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot()
				.AutoWidth()
				.VAlign(VAlign_Center)
				.Padding(FMargin(0.f, 0.f, 18.f, 0.f))
				[
					SNew(SMALoadingIcon)
				]
				+ SHorizontalBox::Slot()
				.AutoWidth()
				.VAlign(VAlign_Center)
				[
					SNew(STextBlock)
					.Text(FText::FromString(TEXT("MAKE ALIVE")))
					.Font(NameFont)
					.ColorAndOpacity(MALoadingLook::Name)
				]
			]
		]
	];
}
