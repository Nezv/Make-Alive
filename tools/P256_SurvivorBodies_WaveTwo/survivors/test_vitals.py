"""P104 (MECH-08): the no-PIE check of the survivor vitals (UMASurvivorAttributeSet: Trauma, Fatigue, Infection, Bleeding).

    python tools/unreal/live.py run tools/P256_SurvivorBodies_WaveTwo/survivors/test_vitals.py

Runs the set's own self test (a bite, claws, a fall and a blast, a 30 minute outing, treatment, a rest, an untreated
infection) and prints the Trauma, Fatigue and Infection curves with the checks. Output: work/gated/weekly/P104_vitals_test.txt.
Nothing here calls quit_editor.
"""
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/weekly/P104_vitals_test.txt"

log = unreal.MASurvivorAttributeSet.run_vitals_self_test()
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(log, encoding="utf-8")
print(log)
