// P051 (ZOM-17 / S128): the entity config trait of a world zombie.
//
// Add it to a UMassEntityConfigAsset (with the standard Movement / Assorted traits) and every entity spawned from the
// config gets FTransformFragment, FMassVelocityFragment, FMAZombieCombatFragment, FMAZombieAngerFragment, FMAZombieMassTag
// and one shared FMAZombieMassParameters (the archetype's numbers). The per-zombie rolls (pool variant, pre-severed limb,
// occupation) are written into FMAZombieCombatFragment by whatever spawns the entity (P052), from the world seed.
#pragma once

#include "CoreMinimal.h"
#include "MassEntityTraitBase.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "MAZombieMassTrait.generated.h"

UCLASS(meta = (DisplayName = "MA Zombie"))
class MAKEALIVE_API UMAZombieMassTrait : public UMassEntityTraitBase
{
	GENERATED_BODY()

public:
	/** The class this config makes. */
	UPROPERTY(EditAnywhere, Category = "Zombie")
	EMAZombieClass ZombieClass = EMAZombieClass::Shambler;

	/** Reads the numbers from the class's UMAZombieArchetypeData (MAData::FindZombie) when its asset is seeded; Parameters is the fallback and the source of the anger thresholds. */
	UPROPERTY(EditAnywhere, Category = "Zombie")
	bool bReadArchetypeData = true;

	/** The shared numbers when no archetype asset is read, and the anger thresholds and crawl-speed share always. ZombieClass is overwritten by the field above. */
	UPROPERTY(EditAnywhere, Category = "Zombie")
	FMAZombieMassParameters Parameters;

	virtual void BuildTemplate(FMassEntityTemplateBuildContext& BuildContext, const UWorld& World) const override;

	/** The parameters BuildTemplate shares: Parameters with the archetype asset's numbers laid over them. */
	FMAZombieMassParameters MakeParameters() const;
};
