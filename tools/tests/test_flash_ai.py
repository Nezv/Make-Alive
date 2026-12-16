"""Flash QA: zombie AI edge checks (plain Python, no Unreal).

Run:  python -m unittest discover -s tools/tests -p "test_flash_*.py" -v

These are fast source-contract tests plus the lightweight pure-python geometry checks
that do not require the Mass world. The C++ runtime checks live in
unreal/Source/MakeAlive/Tests/MAFlashAutomationTests.cpp.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "unreal/Source/MakeAlive"
ZOMBIES = SOURCE / "Zombies"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def function_body(text: str, signature: str, next_signature: str | None = None) -> str:
    start = text.find(signature)
    if start < 0:
        return ""
    if next_signature is not None:
        end = text.find(next_signature, start + len(signature))
        return text[start:end if end >= 0 else len(text)]
    depth = 0
    seen = False
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
            seen = True
        elif text[i] == "}" and seen:
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return text[start:]


class FlashAIContracts(unittest.TestCase):
    def test_flashlight_uses_actual_toggle_state(self):
        """Regression guard: a dark torch must not give the player the 2.2x sight range or beam spike."""
        text = read(ZOMBIES / "AI/MAZombiePerception.cpp")
        body = function_body(text, "bool UMAZombiePerceptionProcessor::ReadFlashlightOn", "void UMAZombiePerceptionProcessor::GatherSurvivors")
        self.assertIn("GetFlashlight()", body)
        self.assertIn("IsLocalPlayerController()", body)

    def test_dead_survivors_are_not_sight_targets(self):
        """Regression guard: a corpse must not keep zombies permanently Frenzied at zero health."""
        text = read(ZOMBIES / "AI/MAZombiePerception.cpp")
        body = function_body(text, "void UMAZombiePerceptionProcessor::GatherSurvivors", "bool UMAZombiePerceptionProcessor::IsSightBlocked")
        self.assertRegex(body, r"GetHealth\(\)\s*<=\s*0(?:\.0+)?f?", "GatherSurvivors should skip zero-health survivors")

    def test_target_cleared_when_sight_is_lost(self):
        """FLASH-02 (fixed): losing line of sight clears TargetActorWeak so zombies chase the last seen place.

        MAZombieAngerProcessor::RunStep clears the pointer on the bSees false branch, leaving
        LastStimulusLocation as the memory the movement processor and brain fall back to.
        """
        text = read(ZOMBIES / "Crowd/MAZombieAngerProcessor.cpp")
        start = text.find("if (Entry.bSees)")
        end = text.find("if (!bStimulated", start)
        self.assertGreater(start, 0)
        branch = text[start:end]
        self.assertRegex(
            branch,
            r"else\s*\{[^}]*TargetActorWeak\.Reset\s*\(|!\s*Entry\.bSees[^;]*TargetActorWeak\.Reset\s*\(",
            "RunStep does not clear TargetActorWeak when Entry.bSees becomes false",
        )

    def test_world_origin_is_a_valid_stimulus_location(self):
        """FLASH-12 (fixed): FVector::ZeroVector is used as 'no memory'; a sound at world (0,0,0) is dropped.

        The city's Main Street runs through the world origin. LastStimulusLocation needs an explicit
        has-memory flag (or a sentinel outside the map) instead of IsZero()/IsNearlyZero().
        """
        ai = read(ZOMBIES / "AI/MAZombieAIController.cpp")
        movement = read(ZOMBIES / "Crowd/MAZombieMovementProcessor.cpp")
        fragments = read(ZOMBIES / "Crowd/MAZombieMassFragments.h")
        self.assertNotIn("!Anger->LastStimulusLocation.IsZero()", ai)
        self.assertNotIn("!Anger.LastStimulusLocation.IsNearlyZero()", movement)
        self.assertIn("bHasStimulus", fragments)
        anger = read(ZOMBIES / "Crowd/MAZombieAngerProcessor.cpp")
        self.assertNotRegex(anger, r"LastStimulusLocation\.Is(Nearly)?Zero\(\)")
        # every writer of the location sets the flag (cleared only where the memory is forgotten)
        for rel in ("AI/MAHordeDirectorSubsystem.cpp", "Attacks/MAZombieSpecialAbilities.cpp", "Crowd/MAZombieMovementProcessor.cpp", "Crowd/MAZombieAngerProcessor.cpp"):
            text = read(ZOMBIES / rel)
            writes = len(re.findall(r"LastStimulusLocation\s*=(?!\s*FVector::ZeroVector)", text))
            flags = len(re.findall(r"bHasStimulus\s*=\s*true", text))
            self.assertGreaterEqual(flags, writes, f"{rel}: a LastStimulusLocation write without bHasStimulus = true")

    def test_sight_and_trace_budget_guards_present(self):
        """Regression guard for concurrent AI fixes: vertical reach, sight budget and ring-slot state."""
        controller = read(ZOMBIES / "AI/MAZombieAIController.cpp")
        self.assertIn("VerticalCm <= AttackRangeCm", controller)
        self.assertIn("Local.Z <= -90.f", controller)
        anger = read(ZOMBIES / "Crowd/MAZombieAngerProcessor.cpp")
        self.assertIn("TraceBudgetLeft <= 0", anger)
        movement = read(ZOMBIES / "Crowd/MAZombieMovementProcessor.cpp")
        self.assertIn("Mode = EMAZombieSteerMode::Idle;", movement)

    def test_pure_perception_math_matches_review_cases(self):
        """Pure-python mirror of the P058 arithmetic used in the C++ automation test."""
        import math

        def scale(flash, crouch, bush, fs=2.2, cs=0.55):
            return (fs if flash else 1.0) * (cs if crouch else 1.0) * max(bush, 0.0)

        self.assertAlmostEqual(1800 * scale(True, True, 0.30), 653.4, places=2)
        self.assertAlmostEqual(500 * scale(True, False, 1.0), 1100.0, places=2)

        def in_cone(forward, origin, target, cone_deg):
            to = [target[i] - origin[i] for i in range(3)]
            fl = math.sqrt(sum(v * v for v in forward))
            tl = math.sqrt(sum(v * v for v in to))
            if fl == 0 or tl == 0 or cone_deg <= 0:
                return False
            dot = sum(forward[i] * to[i] for i in range(3)) / (fl * tl)
            return dot >= math.cos(math.radians(cone_deg * 0.5))

        self.assertTrue(in_cone((1, 0, 0), (0, 0, 0), (math.cos(math.radians(50)), math.sin(math.radians(50)), 0), 110))
        self.assertFalse(in_cone((1, 0, 0), (0, 0, 0), (math.cos(math.radians(60)), math.sin(math.radians(60)), 0), 110))


if __name__ == "__main__":
    unittest.main(verbosity=2)
