#include "Zombies/Crowd/MAZombieMassTrait.h"

#include "MassCommonFragments.h"
#include "MassEntityTemplateRegistry.h"
#include "MassEntityUtils.h"
#include "MassMovementFragments.h"
#include "Engine/World.h"
#include "Data/MADataRegistry.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(MAZombieMassTrait)

FMAZombieMassParameters UMAZombieMassTrait::MakeParameters() const
{
	FMAZombieMassParameters Result = Parameters;
	Result.ZombieClass = ZombieClass;

	if (bReadArchetypeData)
	{
		if (const UMAZombieArchetypeData* Archetype = MAData::FindZombie(ZombieClass))
		{
			Result.MaxHealth = Archetype->MaxHealth;
			Result.WalkSpeed = Archetype->WalkSpeed;
			Result.ChaseSpeed = Archetype->ChaseSpeed;
			Result.HearingSensitivity = Archetype->HearingSensitivity;
			Result.AngerGainScale = Archetype->AngerGainScale;
			Result.AngerHalfLifeSeconds = Archetype->AngerHalfLifeSeconds;
		}
	}

	// Thresholds must rise, or StateForAnger skips a state.
	Result.MaxHealth = FMath::Max(Result.MaxHealth, 1.f);
	Result.HuntingAnger = FMath::Max(Result.HuntingAnger, Result.SuspiciousAnger);
	Result.FrenziedAnger = FMath::Max(Result.FrenziedAnger, Result.HuntingAnger);
	return Result;
}

void UMAZombieMassTrait::BuildTemplate(FMassEntityTemplateBuildContext& BuildContext, const UWorld& World) const
{
	FMassEntityManager& EntityManager = UE::Mass::Utils::GetEntityManagerChecked(World);

	const FMAZombieMassParameters Shared = MakeParameters();

	BuildContext.AddFragment<FTransformFragment>();
	BuildContext.AddFragment<FMassVelocityFragment>();
	BuildContext.AddTag<FMAZombieMassTag>();

	FMAZombieCombatFragment& Combat = BuildContext.AddFragment_GetRef<FMAZombieCombatFragment>();
	Combat.Health = Shared.MaxHealth;
	Combat.ArchetypeIdx = static_cast<uint8>(ZombieClass);
	Combat.bIsCrawler = (ZombieClass == EMAZombieClass::Crawler);

	BuildContext.AddFragment<FMAZombieAngerFragment>();

	BuildContext.AddConstSharedFragment(EntityManager.GetOrCreateConstSharedFragment(Shared));
}
