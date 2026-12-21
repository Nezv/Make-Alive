// P327: the loading screen. A plain dark background, and at the bottom right a heartbeat line that keeps
// tracing beside the game's name. No seed, no stage text, no debug lines: those go to the log
// (UMALoadingScreenSubsystem, LogMALoading). Drawn in code (no textures), so it needs no cooked content.
#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SLeafWidget.h"

/** The animated icon: a heartbeat trace (flat, P, QRS spike, T) swept by a bright head with a fading tail. */
class MAKEALIVE_API SMALoadingIcon : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SMALoadingIcon)
		: _Color(FLinearColor(0.78f, 0.13f, 0.11f))
		, _Size(FVector2D(76.f, 30.f))
		, _Period(1.4f)
	{}
		SLATE_ARGUMENT(FLinearColor, Color)
		SLATE_ARGUMENT(FVector2D, Size)
		/** Seconds per sweep. */
		SLATE_ARGUMENT(float, Period)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);

	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
		FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override;
	virtual FVector2D ComputeDesiredSize(float) const override { return Size; }

private:
	EActiveTimerReturnType Animate(double CurrentTime, float DeltaTime);

	FLinearColor Color;
	FVector2D Size;
	float Period = 1.4f;
	double StartTime = 0.0;
};

/** The whole screen: background, and the icon plus the name anchored bottom right. */
class MAKEALIVE_API SMALoadingScreen : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SMALoadingScreen) {}
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
};
