"""P054 (ZOM-20): the no-PIE check of the zombie crowd steering (UMAZombieMovementProcessor) in the Street map.

    python tools/unreal/live.py run tools/P035_ZombieLook_WaveOne/zombies/test_steering.py [COUNT=20] [SEED=54] [TX=0] [TY=-200] [TZ=5] [MIN=1500] [MAX=3500] [SECONDS=90] [TAG=_name] [HALF=3800]

20 Hunting entities start on reachable navmesh points 15-35 m from a fixed point near the spawn and walk to it; the processor
makes them a ring (95-220 cm). Nothing is spawned in the world, no physics, no PIE. Output: work/gated/weekly/P054_steering_test.txt,
P054_steering_top.png (top view: navmesh, trails, final positions, the 95 / 157 / 220 cm rings). Nothing here calls quit_editor.
"""
import json
import math
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/weekly"
MAP = "/Game/Maps/Street"


def env(name, default):
    return type(default)(os.environ.get(name, default))


count, seed = env("COUNT", 20), env("SEED", 54)
tx, ty, tz = env("TX", 0.0), env("TY", -200.0), env("TZ", 5.0)
tag = env("TAG", "")
dmin, dmax, seconds = env("MIN", 1500.0), env("MAX", 3500.0), env("SECONDS", 90.0)

editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
world = editor.get_editor_world()
if world.get_path_name().split(".")[0] != MAP:
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError(f"could not open {MAP}")
    world = editor.get_editor_world()

log = unreal.MAZombieMovementTools.run_steering_self_test(world, count, unreal.Vector(tx, ty, tz), seed, dmin, dmax, seconds)
OUT.mkdir(parents=True, exist_ok=True)
text = "\n".join(line for line in log.splitlines() if not line.startswith("JSON "))
(OUT / f"P054_steering_test{tag}.txt").write_text(text + "\n", encoding="utf-8")
print(text)

data = None
for line in log.splitlines():
    if line.startswith("JSON "):
        data = json.loads(line[5:])
if data is None:
    raise RuntimeError("no JSON line from the self-test")


def on_navmesh(x, y, z):
    res = unreal.NavigationSystemV1.project_point_to_navigation(world, unreal.Vector(x, y, z), None, None, unreal.Vector(30.0, 30.0, 150.0))
    return res is not None and res[0] if isinstance(res, tuple) else False


# the navmesh around the target on a 1 m grid (for the picture), one level
cx, cy = data["target"]
half = int(env('HALF', 3800.0))
grid = []
step = 100
for gx in range(int(cx - half), int(cx + half) + 1, step):
    for gy in range(int(cy - half), int(cy + half) + 1, step):
        loc = unreal.NavigationSystemV1.project_point_to_navigation(world, unreal.Vector(gx, gy, tz), None, None, unreal.Vector(20.0, 20.0, 60.0))
        ok = loc[0] if isinstance(loc, tuple) else bool(loc)
        if ok:
            grid.append([gx, gy])
data["navmesh"] = grid
(OUT / f"P054_steering_data{tag}.json").write_text(json.dumps(data), encoding="utf-8")
print(f"navmesh samples for the picture: {len(grid)}")

if "LIVE" not in globals():
    unreal.SystemLibrary.quit_editor()
