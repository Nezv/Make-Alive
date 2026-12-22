#pragma once

#include "CoreMinimal.h"
#include "Survivor/Camera/MACameraSettings.h"

class ASurvivorCharacter;

/**
 * P366: what is going on around the survivor, for the camera. The traces are spread over frames (one of four looks
 * every other frame); Weigh turns what was seen into the weights of the framing table's rows.
 */
struct FMACameraSenses
{
	/** One frame: Anchor is the eyes' point, Yaw the way the mouse looks. bAll looks at everything at once (a new body). */
	void Read(ASurvivorCharacter& Who, const FVector& Anchor, float Yaw, float DeltaSeconds, bool bAll);
	/** The weights of the situations held now (Aim and Squeezed are the camera's own and stay 0). */
	void Weigh(const ASurvivorCharacter& Who, float (&Out)[int32(EMAFraming::Count)]) const;

	/** The side the zombies round the survivor are on, seen along Yaw: -1 left to 1 right. */
	float ThreatSide = 0.f;
	/** Living zombies within ThreatRadius. */
	int32 Zombies = 0;
	/** The shoulder that sees much further than the other: 1 right, -1 left, 0 neither. */
	int32 OpenSide = 0;
	/** The other survivors close by. */
	TArray<TWeakObjectPtr<ASurvivorCharacter>> Others;

private:
	void LookRoom(const ASurvivorCharacter& Who, const FVector& Anchor, float Yaw);
	void LookPawns(const ASurvivorCharacter& Who, float Yaw);
	void LookShoulders(const ASurvivorCharacter& Who, const FVector& Anchor, float Yaw);
	void LookAhead(const ASurvivorCharacter& Who, float Yaw);
	/** How far along the way from From to To is clear, 0 to 1. */
	float Ray(const ASurvivorCharacter& Who, const FVector& From, const FVector& To) const;

	int32 Turn = 0;
	float Room = 0.f;
	/** How steep the way walked is: up positive. */
	float Climb = 0.f, Rise = 0.f;
	double LastFeet = 0.0;
	float Swung = 0.f; // seconds since the last blow, counted down
	bool bEdge = false, bCover = false, bLowRoof = false;
};
