#pragma once

class UGroomComponent;

/** What lets the street run at 60 FPS on the laptop (S114): cheaper edge smoothing, flat-strip hair in the street and
 *  no shadows from tiny things. The console's MA.Fast 0 puts the full look back; 1 is how the game starts. */
namespace Speed
{
	/** Hair on someone in the street, not on a close-up screen: flat strips while MA.Fast is on. */
	void StreetHair(UGroomComponent& Hair);
}
