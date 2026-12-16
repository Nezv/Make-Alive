"""P099: the no-PIE melee check (UMAMeleeCombatTools::RunMeleeSelfTest). Seed first: tools/P253_Weapons_WaveFour/combat/seed_melee_data.py.

    python tools/unreal/live.py run tools/P253_Weapons_WaveFour/combat/test_melee.py [MESH=/Game/... PHYSICS=/Game/...]

A transient world, a stand-in pawn and real AMAZombieCharacter actors: sweeps each of the eight weapons' blade over a zombie (hits, bone, damage,
sever yes/no), the broken-weapon scale, a thin-pole tunnelling control and the crowd shove. Output: work/gated/weekly/P099_melee_test.txt.
Nothing here calls quit_editor.
"""
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/weekly/P099_melee_test.txt"
IDS = ["knife", "machete", "tire_iron", "crowbar", "katana", "fire_axe", "shovel", "bat"]
MESH = os.environ.get("MESH", "/Game/Authored/Characters/BodyWave2/SKM_W2_Zombie.SKM_W2_Zombie")
PHYSICS = os.environ.get("PHYSICS", "/Game/Authored/Physics/PA_MetaHuman_Human.PA_MetaHuman_Human")

log = unreal.MAMeleeCombatTools.run_melee_self_test(IDS, MESH, PHYSICS)
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(log, encoding="utf-8")
print(log)
