#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MACombatProbe.generated.h"

class AMAZombieCharacter;

// Disposable verification session only. Never instantiated in a normal game.
UCLASS()
class UMACombatProbe : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual TStatId GetStatId() const override;
	virtual void Tick(float DeltaTime) override;
private:
	TWeakObjectPtr<AMAZombieCharacter> Target;
	int32 Frames = 0;
	float DrawSeconds = 0.f;
	int32 Ammo = 0;
	bool bShotPlaying = false;
	bool bFinished = false;
	double PreviousTime = 0.0;
};
