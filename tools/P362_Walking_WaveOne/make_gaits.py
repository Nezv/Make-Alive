#!/usr/bin/env python3
"""P362: the survivors' gait clips and their set, remade from the installed engine.

    python tools\\P362_Walking_WaveOne\\make_gaits.py [--fetch]

Step 1, once per PC (--fetch: again): the crouch clips out of the engine's MoverExamples plugin, as FBX, in a run of its own that
has the plugin on. Step 2: import_gaits.py in the editor kept open. Epic's clips may ship in the game, not in a public repo:
FBX and clips stay out of git, only DA_SurvivorGaits (which names them) is in it.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
HERE = Path(__file__).resolve().parent
OUT = ROOT / "work" / "gated" / "P362"


def main():
    if "--fetch" in sys.argv or not (OUT / "clips" / "MM_Unarmed_Crouch_Idle.fbx").exists():
        OUT.mkdir(parents=True, exist_ok=True)
        engine = unreal_dir()
        subprocess.run([sys.executable, str(ROOT / "tools" / "night" / "turn.py"), "--ue", "--",
                        str(engine / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"), str(ROOT / "unreal" / "MakeAlive.uproject"),
                        "-run=pythonscript", f"-script={HERE / 'fetch_clips.py'}", "-EnablePlugins=MoverExamples", "-unattended",
                        "-nosplash", "-nullrhi", f"-abslog={OUT / 'fetch.log'}"], cwd=ROOT)
    return subprocess.call([sys.executable, str(ROOT / "tools" / "unreal" / "live.py"), "run", str(HERE / "import_gaits.py")], cwd=ROOT)


if __name__ == "__main__":
    sys.exit(main())
