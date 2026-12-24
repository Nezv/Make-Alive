#pragma once

#include "CoreMinimal.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SLeafWidget.h"
#include "Rendering/DrawElements.h"
#include "NightGunsComponent.h"

/** The gun's name, mode and rounds bottom right, a dot in the middle, and the flat scope over a scoped view. */
class SNightGunsHud : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SNightGunsHud) {}
	SLATE_END_ARGS()

	void Construct(const FArguments&, UNightGunsComponent* InGuns)
	{
		Guns = InGuns;
		SetCanTick(false);
		SetVisibility(EVisibility::HitTestInvisible);
		ForceVolatile(true);
	}

	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }

	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Cull,
		FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override
	{
		const UNightGunsComponent* G = Guns.Get();
		if (!G || !G->IsLocallyActive())
		{
			return Layer;
		}
		const FVector2D Size = Geometry.GetLocalSize();
		const FVector2D Mid = Size * 0.5;
		const float U = Size.Y / 1080.f;
		const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
		auto Box = [&](float X, float Y, float W, float H, const FLinearColor& Colour)
		{
			FSlateDrawElement::MakeBox(Out, Layer, Geometry.ToPaintGeometry(FVector2D(W, H), FSlateLayoutTransform(FVector2D(X, Y))), White, ESlateDrawEffect::None, Colour);
		};
		const float Aim = G->AimAlpha();
		FTransform Lens;
		if (G->bFlatScope && !G->SeenFromBehind() && Aim > 0.92f && G->ScopeLens(Lens))
		{
			// Black everywhere but a circle, a strip at a time, then the crosshair.
			const float R = Size.Y * 0.44f;
			for (float Y = 0; Y < Size.Y; Y += 2.f)
			{
				const float D = Y + 1.f - Mid.Y;
				const float Half = FMath::Abs(D) < R ? FMath::Sqrt(R * R - D * D) : 0.f;
				Box(0, Y, Mid.X - Half, 2.f, FLinearColor::Black);
				Box(Mid.X + Half, Y, Size.X - Mid.X - Half, 2.f, FLinearColor::Black);
			}
			++Layer;
			const FLinearColor Ink(0, 0, 0, 0.95f);
			Box(Mid.X - R, Mid.Y - 0.75f * U, 2 * R, 1.5f * U, Ink);
			Box(Mid.X - 0.75f * U, Mid.Y - R, 1.5f * U, 2 * R, Ink);
			Box(Mid.X - R, Mid.Y - 4 * U, R * 0.62f, 8 * U, Ink);
			Box(Mid.X + R * 0.38f, Mid.Y - 4 * U, R * 0.62f, 8 * U, Ink);
			Box(Mid.X - 4 * U, Mid.Y + R * 0.38f, 8 * U, R * 0.62f, Ink);
		}
		else if (G->SeenFromBehind() ? G->Raised() > 0.5f : G->IsDrawn() && Aim < 0.5f) // from behind: only with the gun up
		{
			Box(Mid.X - 2 * U, Mid.Y - 2 * U, 4 * U, 4 * U, FLinearColor(1, 1, 1, 0.75f));
		}
		++Layer;
		const FString Rounds = FString::Printf(TEXT("%d / %d"), G->RoundsInGun(), G->RoundsInReserve());
		const FString Name = FString::Printf(TEXT("%s   %s"), *G->GunName(), G->IsReloading() ? TEXT("RELOADING") : *G->ModeName());
		auto Text = [&](const FString& What, float Points, float Y, const FLinearColor& Colour)
		{
			const FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle("Bold", FMath::RoundToInt(Points * U));
			const float Width = Points * U * 0.82f * What.Len();
			const FVector2D At(Size.X - Width - 30 * U, Y);
			FSlateDrawElement::MakeText(Out, Layer, Geometry.ToPaintGeometry(FVector2D(Width, Points * U * 2), FSlateLayoutTransform(At + FVector2D(2, 2))), What, Font, ESlateDrawEffect::None, FLinearColor(0, 0, 0, 0.7f));
			FSlateDrawElement::MakeText(Out, Layer + 1, Geometry.ToPaintGeometry(FVector2D(Width, Points * U * 2), FSlateLayoutTransform(At)), What, Font, ESlateDrawEffect::None, Colour);
		};
		Text(Name, 18, Size.Y - 135 * U, FLinearColor(0.85f, 0.85f, 0.85f));
		Text(Rounds, 38, Size.Y - 100 * U, G->RoundsInGun() > 0 ? FLinearColor::White : FLinearColor(1.f, 0.25f, 0.2f));
		if (!G->IsDrawn())
		{
			Text(TEXT("H  DRAW"), 14, Size.Y - 160 * U, FLinearColor(0.85f, 0.85f, 0.85f));
		}
		else if (G->IsSilenced())
		{
			Text(TEXT("SILENCED"), 14, Size.Y - 160 * U, FLinearColor(0.55f, 0.8f, 1.f));
		}
		if (G->NoticeLeft > 0.f)
		{
			const FString Line = G->NoticeText;
			const FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle("Bold", FMath::RoundToInt(22 * U));
			const float Width = 22 * U * 0.82f * Line.Len();
			const FVector2D At(Mid.X - Width * 0.5f, Size.Y * 0.72f);
			const float Fade = FMath::Clamp(G->NoticeLeft, 0.f, 1.f);
			FSlateDrawElement::MakeText(Out, Layer, Geometry.ToPaintGeometry(FVector2D(Width, 44 * U), FSlateLayoutTransform(At + FVector2D(2, 2))), Line, Font, ESlateDrawEffect::None, FLinearColor(0, 0, 0, 0.7f * Fade));
			FSlateDrawElement::MakeText(Out, Layer + 1, Geometry.ToPaintGeometry(FVector2D(Width, 44 * U), FSlateLayoutTransform(At)), Line, Font, ESlateDrawEffect::None, FLinearColor(1, 1, 1, Fade));
		}
		return Layer + 2;
	}

private:
	TWeakObjectPtr<UNightGunsComponent> Guns;
};
