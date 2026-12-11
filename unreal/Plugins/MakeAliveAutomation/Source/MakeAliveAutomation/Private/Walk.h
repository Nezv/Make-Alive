#pragma once

#include "CoreMinimal.h"

class ASurvivorCharacter;
class APlayerController;

/** -MAWalk=<folder> -MAWalkRoute=<file>: the player walks a route by itself, the frame rate is measured on the way and
 *  pictures are taken, then the game quits. For the comparisons only (tools/unreal/walk.py).
 *  Lines of the route, in the street's own metres (x across, y up, z along); others are ignored:
 *    jump <x> <y> <z> <yaw>   stand there, looking that way (3 s to settle, not measured)
 *    walk <x> <z>             walk there
 *    look <yaw>               turn the view that way
 *    wait <seconds>
 *    part <name>              frames from here on count into this part
 *    shot <name>              a picture, with the game's own FPS counter if on (the frames it costs are not counted)
 *    film <name>              with -MAWalkFilm: every frame of the next walk, <name>_000.png ... (not measured)
 *    cmd  <console command>
 *    click <x> <y>            the left button there, in the picture's pixels
 *    key  <name>              that key, down and up (Escape)
 */
class FWalkRun
{
public:
	static FString Folder();
	/** True when the route is done. */
	bool Tick(ASurvivorCharacter* Walker, APlayerController* Player, float DeltaSeconds);

private:
	struct FPart
	{
		FString Name;
		TArray<double> Ms, Gpu;
	};
	void Read();
	void Count();
	void Report() const;

	TArray<TArray<FString>> Steps;
	TArray<FString> Lines;
	TArray<FPart> Parts;
	FString Film;
	int32 Step = -1;
	int32 Skip = 0;      // frames not counted: a jump or a picture
	int32 Filmed = 0;
	int32 Stuck = 0;
	double Last = 0.0;
	float Age = 0.f, SinceNearer = 0.f, Nearest = 0.f;
};
