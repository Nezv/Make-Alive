"""P056 (ZOM-22): the no-PIE check of the zombie anger model (UMAZombieAngerProcessor).

    python tools/unreal/live.py run tools/P035_ZombieLook_WaveOne/zombies/test_anger.py

Builds a transient game world with the acoustic bus, three zombie entities (near, behind a wall, far), fires a rifle burst
and then stays quiet; prints anger over time and the checks. Output: work/gated/weekly/P056_anger_test.txt.
Nothing here calls quit_editor.
"""
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/weekly/P056_anger_test.txt"

log = unreal.MAZombieAngerTools.run_anger_self_test()
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(log, encoding="utf-8")
print(log)
