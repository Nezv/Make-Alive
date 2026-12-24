#!/usr/bin/env python3
"""P360: a test copy of the installed game with another exe, to time code changes without packaging.

    python tools\\P360_Performance_WaveOne\\stage.py <name>

Makes work\\gated\\P360\\stage\\<name>\\Windows: hard links of the installed game's files (no disk used) and a copy of
unreal\\Binaries\\Win64\\MakeAlive.exe (the game target: Build.bat MakeAlive Win64 Development). The content is the
installed package's, so a change may not add or reorder a UPROPERTY. Run it with session.py --exe <the path printed>.
"""
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALLED = Path.home() / "AppData/Local/Programs/MakeAlive/Windows"
EXE = Path("MakeAlive/Binaries/Win64/MakeAlive.exe")


def main():
    stage = ROOT / "work" / "gated" / "P360" / "stage" / sys.argv[1] / "Windows"
    if stage.exists():
        sys.exit(f"stage: {stage} exists")
    for folder, _, files in os.walk(INSTALLED):
        to = stage / Path(folder).relative_to(INSTALLED)
        to.mkdir(parents=True, exist_ok=True)
        for name in files:
            source = Path(folder) / name
            if source.relative_to(INSTALLED) == EXE:
                shutil.copy2(ROOT / "unreal" / "Binaries" / "Win64" / "MakeAlive.exe", to / name)
            elif "Saved" not in source.relative_to(INSTALLED).parts:
                os.link(source, to / name)
    print(stage / EXE)


if __name__ == "__main__":
    main()
