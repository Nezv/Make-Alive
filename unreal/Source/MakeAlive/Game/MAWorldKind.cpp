#include "Game/MAWorldKind.h"

#include "Engine/World.h"
#include "Misc/PackageName.h"

EMAWorldKind MAWorld::KindOf(const UWorld* World)
{
	if (!World)
	{
		return EMAWorldKind::Test;
	}
	const FString Path = UWorld::RemovePIEPrefix(World->GetOutermost()->GetName());
	if (Path.Contains(TEXT("/Maps/Test/")))
	{
		return EMAWorldKind::Test;
	}
	const FString Map = FPackageName::GetShortName(Path);
	if (Map == TEXT("Menu"))
	{
		return EMAWorldKind::Menu;
	}
	if (Map == TEXT("RuntimeCity"))
	{
		return EMAWorldKind::City;
	}
	return Map.StartsWith(TEXT("Street")) ? EMAWorldKind::OldStreet : EMAWorldKind::Test;
}

bool MAWorld::IsPlayable(const UWorld* World)
{
	return World && World->IsGameWorld() && KindOf(World) != EMAWorldKind::Menu;
}
