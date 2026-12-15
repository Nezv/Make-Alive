// Flash QA: lightweight, world-free Unreal automation tests for the zombie AI, spawn and
// acoustic-bus pure math reviewed in FLASH_REVIEW.md. They need no map, no Mass world and no
// editor launch, so they can run headless in the editor or a commandlet:
//
//   UnrealEditor-Cmd.exe MakeAlive.uproject -ExecCmds="Automation RunTests MakeAlive.Flash;Quit" -unattended -nullrhi
//
// These are compiled only in builds that enable WITH_DEV_AUTOMATION_TESTS. They are written
// against the public headers already owned by the module and do not add any UCLASS/USTRUCT.
#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"

#include "../Zombies/AI/MAAcousticSubsystem.h"
#include "../Zombies/AI/MAHordeDirectorSubsystem.h"
#include "../Zombies/AI/MAZombiePerception.h"
#include "../Zombies/Mass/MAZombieRepresentationProcessor.h"
#include "../Zombies/Mass/MAZombieAngerProcessor.h"
#include "../Zombies/Mass/MAZombieMassFragments.h"

namespace
{
	bool Near(float A, float B, float Tolerance = 0.01f)
	{
		return FMath::IsNearlyEqual(A, B, Tolerance);
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMAFlashPerceptionMathTest, "MakeAlive.Flash.AI.PerceptionMath",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMAFlashPerceptionMathTest::RunTest(const FString& Parameters)
{
	// P058 range multipliers: 18 m cone, 2.2x flashlight, 0.55x crouch, 0.30x bush.
	TestTrue(TEXT("plain cone range is 18 m"), Near(MAZombiePerception::EffectiveRangeCm(1800.f, false, false, 1.f, 2.2f, 0.55f), 1800.f));
	TestTrue(TEXT("flashlight range is 39.6 m"), Near(MAZombiePerception::EffectiveRangeCm(1800.f, true, false, 1.f, 2.2f, 0.55f), 3960.f));
	TestTrue(TEXT("crouched cone range is 9.9 m"), Near(MAZombiePerception::EffectiveRangeCm(1800.f, false, true, 1.f, 2.2f, 0.55f), 990.f));
	TestTrue(TEXT("all factors multiply"), Near(MAZombiePerception::EffectiveRangeCm(1800.f, true, true, 0.30f, 2.2f, 0.55f), 653.4f));
	TestTrue(TEXT("peripheral with flashlight is 11 m"), Near(MAZombiePerception::EffectiveRangeCm(500.f, true, false, 1.f, 2.2f, 0.55f), 1100.f));

	const FVector Origin = FVector::ZeroVector;
	const FVector Forward = FVector(1.0, 0.0, 0.0);
	auto AtAngle = [](float Degrees, float DistanceCm)
	{
		const float Rad = FMath::DegreesToRadians(Degrees);
		return FVector(FMath::Cos(Rad) * DistanceCm, FMath::Sin(Rad) * DistanceCm, 0.0);
	};
	TestTrue(TEXT("50 degrees is inside the 110 degree cone"), MAZombiePerception::IsInCone(Forward, Origin, AtAngle(50.f, 1000.f), 110.f));
	TestFalse(TEXT("60 degrees is outside the 110 degree cone"), MAZombiePerception::IsInCone(Forward, Origin, AtAngle(60.f, 1000.f), 110.f));
	TestFalse(TEXT("behind the zombie is outside the cone"), MAZombiePerception::IsInCone(Forward, Origin, AtAngle(180.f, 1000.f), 110.f));
	TestFalse(TEXT("degenerate forward sees nothing"), MAZombiePerception::IsInCone(FVector::ZeroVector, Origin, AtAngle(0.f, 1000.f), 110.f));

	TestTrue(TEXT("beam on the face axis at 10 m"), MAZombiePerception::IsBeamOnFace(Origin, Forward, AtAngle(0.f, 1000.f), 2200.f, 8.f));
	TestTrue(TEXT("beam 5 degrees off at 20 m"), MAZombiePerception::IsBeamOnFace(Origin, Forward, AtAngle(5.f, 2000.f), 2200.f, 8.f));
	TestFalse(TEXT("beam 20 degrees off is missed"), MAZombiePerception::IsBeamOnFace(Origin, Forward, AtAngle(20.f, 1000.f), 2200.f, 8.f));
	TestFalse(TEXT("face beyond the beam range is missed"), MAZombiePerception::IsBeamOnFace(Origin, Forward, AtAngle(0.f, 3000.f), 2200.f, 8.f));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMAFlashAngerModelTest, "MakeAlive.Flash.AI.AngerModel",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMAFlashAngerModelTest::RunTest(const FString& Parameters)
{
	FMAZombieAngerTuning T; // struct defaults: 18 s half-life, thresholds 15/45/80, hysteresis 2
	TestTrue(TEXT("12 s half-life scales to 18 s reference tuning"), Near(MAZombieAnger::HalfLifeFor(T, 12.f), 18.f));
	TestTrue(TEXT("decay rate is ln2 / half-life"), Near(MAZombieAnger::DecayRate(18.f), 0.69314718f / 18.f, 0.0001f));
	TestTrue(TEXT("lambda is zero while the target is visible"), MAZombieAnger::LambdaFor(T, 12.f, true) == 0.f);
	TestTrue(TEXT("visible target sight keeps lambda 0 in Integrate"),
		Near(MAZombieAnger::Integrate(50.f, 0.f, 1.f, 0.f, 14.f), 64.f));
	TestTrue(TEXT("80 halves to 40 over one 18 s half-life"),
		Near(MAZombieAnger::Integrate(80.f, MAZombieAnger::LambdaFor(T, 12.f, false), 18.f, 0.f, 0.f), 40.f));
	TestTrue(TEXT("anger clamps to 0..100"), Near(MAZombieAnger::Integrate(95.f, 0.f, 1.f, 20.f, 0.f), 100.f));
	TestTrue(TEXT("zero energy sound gives no gain"), MAZombieAnger::SoundGain(T, 0.f, 1.f, 10.f, 1.f) == 0.f);
	TestTrue(TEXT("sound gain falls with distance"),
		MAZombieAnger::SoundGain(T, 1.f, 2.f, 100.f, 1.f) > MAZombieAnger::SoundGain(T, 1.f, 30.f, 100.f, 1.f));

	TestTrue(TEXT("below suspicious is dormant"), MAZombieAnger::StateFor(T, 14.f, EMAZombieAngerState::Dormant) == EMAZombieAngerState::Dormant);
	TestTrue(TEXT("at 15 is suspicious"), MAZombieAnger::StateFor(T, 15.f, EMAZombieAngerState::Dormant) == EMAZombieAngerState::Suspicious);
	TestTrue(TEXT("hysteresis keeps hunting at 44"), MAZombieAnger::StateFor(T, 44.f, EMAZombieAngerState::Hunting) == EMAZombieAngerState::Hunting);
	TestTrue(TEXT("hysteresis drops hunting at 42"), MAZombieAnger::StateFor(T, 42.f, EMAZombieAngerState::Hunting) == EMAZombieAngerState::Suspicious);
	TestTrue(TEXT("hysteresis keeps suspicious at 14"), MAZombieAnger::StateFor(T, 14.f, EMAZombieAngerState::Suspicious) == EMAZombieAngerState::Suspicious);
	TestTrue(TEXT("hysteresis drops suspicious at 12"), MAZombieAnger::StateFor(T, 12.f, EMAZombieAngerState::Suspicious) == EMAZombieAngerState::Dormant);
	TestTrue(TEXT("frenzied at 80"), MAZombieAnger::StateFor(T, 80.f, EMAZombieAngerState::Hunting) == EMAZombieAngerState::Frenzied);

	// FMAZombieMassParameters thresholds must agree with P056 defaults (Medium/demotion path reads them).
	FMAZombieMassParameters Params;
	TestTrue(TEXT("mass params suspicious threshold is 15"), Params.SuspiciousAnger == 15.f);
	TestTrue(TEXT("mass params hunting threshold is 45"), Params.HuntingAnger == 45.f);
	TestTrue(TEXT("mass params frenzied threshold is 80"), Params.FrenziedAnger == 80.f);
	TestTrue(TEXT("StateForAnger 15 -> Suspicious"), Params.StateForAnger(15.f) == EMAZombieAngerState::Suspicious);
	TestTrue(TEXT("StateForAnger 45 -> Hunting"), Params.StateForAnger(45.f) == EMAZombieAngerState::Hunting);
	TestTrue(TEXT("StateForAnger 80 -> Frenzied"), Params.StateForAnger(80.f) == EMAZombieAngerState::Frenzied);

	for (uint32 Seed = 0; Seed < 200; ++Seed)
	{
		const float Look = MAZombieAnger::GetSearchLookAroundSeconds(Seed);
		TestTrue(TEXT("search look-around is 8..12 s"), Look >= 8.f && Look <= 12.f);
	}
	TestTrue(TEXT("cool-down time is positive"), MAZombieAnger::SecondsToCool(T, 12.f, 80.f, 45.f) > 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMAFlashHordeHeatTest, "MakeAlive.Flash.Spawn.HordeHeat",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMAFlashHordeHeatTest::RunTest(const FString& Parameters)
{
	// Horde director heat table (P057/P062): weight * PeakEnergy.
	TestTrue(TEXT("rifle shot at full energy is 1.0 heat"), Near(MAHordeDirector::HeatForKind(EMAAcousticKind::GunAssaultRifle, 1.f), 1.0f));
	TestTrue(TEXT("suppressed shot is 0.15 heat"), Near(MAHordeDirector::HeatForKind(EMAAcousticKind::GunSuppressed, 1.f), 0.15f));
	TestTrue(TEXT("explosion is 1.6 heat"), Near(MAHordeDirector::HeatForKind(EMAAcousticKind::Explosion, 1.f), 1.6f));
	TestTrue(TEXT("peak energy scales heat"), Near(MAHordeDirector::HeatForKind(EMAAcousticKind::GunAssaultRifle, 2.f), 2.0f));
	TestTrue(TEXT("zero energy adds no heat"), MAHordeDirector::HeatForKind(EMAAcousticKind::Explosion, 0.f) == 0.f);

	TestTrue(TEXT("heat halves over one half-life"), Near(MAHordeDirector::HeatAfterDecay(100.f, 20.f, 20.f), 50.f));
	TestTrue(TEXT("heat decays to 25 after two half-lives"), Near(MAHordeDirector::HeatAfterDecay(100.f, 40.f, 20.f), 25.f));
	TestTrue(TEXT("no elapsed time keeps heat"), Near(MAHordeDirector::HeatAfterDecay(100.f, 0.f, 20.f), 100.f));
	TestTrue(TEXT("invalid half-life leaves heat unchanged"), Near(MAHordeDirector::HeatAfterDecay(100.f, 5.f, 0.f), 100.f));

	// Grid cells anchor at the origin and floor toward negative coordinates.
	TestTrue(TEXT("origin is cell 0,0"), MAHordeDirector::HeatCellOf(FVector(0.0, 0.0, 0.0), 5000.f) == FIntPoint(0, 0));
	TestTrue(TEXT("positive coordinate floors"), MAHordeDirector::HeatCellOf(FVector(4999.0, 5001.0, 0.0), 5000.f) == FIntPoint(0, 1));
	TestTrue(TEXT("negative coordinate floors to -1"), MAHordeDirector::HeatCellOf(FVector(-1.0, -5000.0, 0.0), 5000.f) == FIntPoint(-1, -1));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMAFlashAcousticRadiiTest, "MakeAlive.Flash.Audio.CalibratedRadii",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMAFlashAcousticRadiiTest::RunTest(const FString& Parameters)
{
	// P062 calibrated gameplay hearing radii (metres).
	TestTrue(TEXT("sniper radius is 145 m"), Near(UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::GunSniper), 145.f));
	TestTrue(TEXT("shotgun radius is 145 m"), Near(UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::GunShotgun), 145.f));
	TestTrue(TEXT("assault rifle is 125 m"), Near(UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::GunAssaultRifle), 125.f));
	TestTrue(TEXT("pistol is 90 m"), Near(UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::GunPistol), 90.f));
	TestTrue(TEXT("suppressed is 20 m"), Near(UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::GunSuppressed), 20.f));
	TestTrue(TEXT("explosion is 180 m"), Near(UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::Explosion), 180.f));
	TestTrue(TEXT("breaking glass is 55 m"), Near(UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::BreakingGlass), 55.f));
	TestTrue(TEXT("door barge is 35 m"), Near(UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::DoorBarge), 35.f));
	TestTrue(TEXT("sprint hard surface is 22 m"), Near(UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::FootstepSprintHard), 22.f));
	TestTrue(TEXT("crouch step is 2.5 m"), Near(UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::FootstepCrouch), 2.5f));
	TestTrue(TEXT("custom has no default radius"), UMAAcousticSubsystem::GetCalibratedRadiusMeters(EMAAcousticKind::Custom) == 0.f);

	// Wall dampening constant used by Hear() and the anger processor's effective radius.
	TestTrue(TEXT("wall dampening constant is 0.45"), Near(UMAAcousticSubsystem::WallDampening, 0.45f));
	TestTrue(TEXT("history capacity is 256"), UMAAcousticSubsystem::HistoryCapacity == 256);
	TestTrue(TEXT("max pending per frame is 512"), UMAAcousticSubsystem::MaxPendingPerFrame == 512);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
