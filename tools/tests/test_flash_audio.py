"""Flash QA: spatial audio and gameplay-hearing edge checks (plain Python, no Unreal).

Run:  python -m unittest discover -s tools/tests -p "test_flash_*.py" -v

The C++ gameplay code is not compiled here. These tests are lightweight source-contract
checks for the defects / review items in FLASH_REVIEW.md; expectedFailure tests document
defects that are still present in the checkout. Once the production code is fixed they
turn into unexpected successes and should be promoted to normal tests.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "unreal/Source/MakeAlive"
STREET = ROOT / "unreal/Plugins/StreetAcoustics/Source/StreetAcoustics"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    return text


def production_cpp() -> list[Path]:
    files = list(SOURCE.rglob("*.cpp"))
    if STREET.exists():
        files += list(STREET.rglob("*.cpp"))
    return files


class FlashAudioContracts(unittest.TestCase):
    @unittest.expectedFailure
    def test_indoor_resolver_is_installed_in_gameplay(self):
        """FLASH-01 (expected failure): gameplay must install an indoor resolver on the acoustic bus.

        MAAcousticSubsystem::Hear only cuts a sound's radius when Event.bIndoorOrigin != bListenerIndoor
        (unless an opening lies between them). Every production emitter asks Bus->IsIndoor(...), which
        returns false when no resolver is set. The only SetIndoorResolver call today is in
        MAZombieAngerTools::RunAngerSelfTest.
        """
        offenders = []
        for path in production_cpp():
            text = strip_comments(read(path))
            if path.name == "MAZombieAngerProcessor.cpp":
                marker = text.find("RunAngerSelfTest")
                if marker >= 0:
                    text = text[:marker]
            if re.search(r"\bSetIndoorResolver\s*\(", text):
                offenders.append(path.relative_to(ROOT).as_posix())
        self.assertTrue(offenders, "no production SetIndoorResolver call found (wall dampening is dead in gameplay)")

    @unittest.expectedFailure
    def test_openings_are_registered_in_gameplay(self):
        """FLASH-01 (expected failure): doors/windows must register openings on the acoustic bus."""
        callers = []
        for path in production_cpp():
            if path.name == "MAAcousticSubsystem.cpp":
                continue
            text = strip_comments(read(path))
            if re.search(r"(?:\.|->)\s*RegisterOpening\s*\(", text):
                callers.append(path.relative_to(ROOT).as_posix())
        self.assertTrue(callers, "no gameplay owner calls RegisterOpening (noise never passes through doors/windows)")

    def test_street_acoustics_occlusion_keeps_base_volume(self):
        """UE 5.8 multiplies ComponentVolumeFader by VolumeMultiplier in ActiveSound.cpp."""
        cpp = read(STREET / "Private/StreetAcousticsSubsystem.cpp")
        body = cpp[cpp.index("void UStreetAcousticsSubsystem::Apply"):]
        self.assertIn("->AdjustVolume(", body)
        self.assertNotIn("->SetVolumeMultiplier(", body)

    def test_street_acoustics_dry_toggle_restores_lowpass(self):
        """Regression guard: MA.Acoustics 0 must clear LPF/muffle on already adopted sounds."""
        cpp = read(STREET / "Private/StreetAcousticsSubsystem.cpp")
        start = cpp.find("void UStreetAcousticsSubsystem::Apply")
        end = cpp.find("void UStreetAcousticsSubsystem::Tick", start)
        apply_body = cpp[start:end]
        self.assertIn("SetLowPassFilterEnabled(false)", apply_body)
        self.assertRegex(apply_body, r"!\s*bMuffle|else\s+if\s*\(\s*Sound\.bMuffled\s*\)|bMuffle\s*\?\s*")

    def test_acoustic_bus_hear_dampens_opposite_spaces(self):
        """Sanity check that the pure wall-dampening rule is present (runs once FLASH-01 is wired)."""
        text = read(SOURCE / "Zombies/AI/MAAcousticSubsystem.cpp")
        self.assertIn("Event.bIndoorOrigin != bListenerIndoor", text)
        self.assertIn("AnyOpeningOnSegment(Event.Origin, ListenerLocation)", text)
        self.assertIn("RadiusCm *= WallDampening", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
