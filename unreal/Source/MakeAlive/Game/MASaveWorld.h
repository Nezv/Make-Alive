#pragma once

#include "CoreMinimal.h"

class AActor;
class FJsonObject;

/**
 * P119: what was changed in one city: doors, broken panes, searched containers, packs on the ground.
 *
 * The city is made again from its seed, so only the changes are kept. A thing is known by what it is and where the
 * generator put it (never by its place in a list): a saved change finds its actor within MatchCm of there, when that
 * actor is spawned (the city streams buildings in as the player comes near). Changes whose actor is not there yet are
 * carried into the next save unharmed.
 */
class FMASaveWorld
{
public:
	static constexpr double MatchCm = 30.0;

	/** Takes over a saved game's changes. */
	void Read(const FJsonObject& Data);
	/** Every actor spawned in the city; looked at on the next Settle, when its spawner is done with it. */
	void Spawned(AActor* Actor);
	/** Looks at the new actors and makes the saved changes on them. */
	void Settle();
	/** The packs of the saved game, back on the ground. */
	void DropPacks(UWorld& World);
	void Write(FJsonObject& Data);
	/** How many saved changes found their thing, and of the rest how many lie nearer than RadiusCm to At (those
	 *  should have been there: the city is not the one that was saved). */
	void Count(const FVector& At, double RadiusCm, int32& OutMatched, int32& OutUnmatchedNear, int32& OutWaiting) const;

private:
	enum class EKind : uint8 { Door, Window, Container, Num };

	struct FRecord
	{
		TSharedPtr<FJsonObject> Data;
		FVector At = FVector::ZeroVector;
		bool bUsed = false;
	};

	struct FTracked
	{
		TWeakObjectPtr<AActor> Actor;
		EKind Kind = EKind::Door;
		FVector At = FVector::ZeroVector; // where the generator put it
		bool bFoundSearched = false;      // searched already when the city was made
	};

	void Track(AActor& Actor);
	FRecord* Find(EKind Kind, const FString& Tag, const FVector& At);
	static FIntVector Cell(const FVector& At);

	TArray<FRecord> Records[static_cast<int32>(EKind::Num)];
	TMultiMap<FIntVector, int32> Grid[static_cast<int32>(EKind::Num)];
	TArray<TWeakObjectPtr<AActor>> New;
	TArray<FTracked> Tracked;
	TArray<TWeakObjectPtr<AActor>> Packs;
	TArray<TSharedPtr<FJsonObject>> SavedPacks; // not on the ground yet
};
