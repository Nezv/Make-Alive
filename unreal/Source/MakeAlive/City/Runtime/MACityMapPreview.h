#pragma once

#include "CoreMinimal.h"
#include "Commandlets/Commandlet.h"
#include "MACityMapPreview.generated.h"

struct FMACityLayout;
class FMACityWater;
class UTexture2D;

namespace MACityMapPreview
{
	/** Renders a Barkhead/Watabou-style top-down parchment map into Size x Size BGRA pixels. */
	MAKEALIVE_API void RenderPixels(const FMACityLayout& Layout, const FMACityWater& Water, int32 Size, TArray<FColor>& OutPixels);

	/** Builds a transient UTexture2D suitable for Slate SImage preview in the Menu / Map Dice screen. */
	MAKEALIVE_API UTexture2D* BuildTexture(const FMACityLayout& Layout, const FMACityWater& Water, int32 Size = 1024);

	/** Renders and writes a PNG file directly to disk (used by the fast CLI preview commandlet). */
	MAKEALIVE_API bool SavePng(const FMACityLayout& Layout, const FMACityWater& Water, int32 Size, const FString& FilePath);
}

/** Fast headless CLI: UnrealEditor-Cmd.exe MakeAlive.uproject -run=MACityMapPreview -seed=710684 -out=path.png [-size=1600] */
UCLASS()
class MAKEALIVE_API UMACityMapPreviewCommandlet : public UCommandlet
{
	GENERATED_BODY()

public:
	virtual int32 Main(const FString& Params) override;
};
