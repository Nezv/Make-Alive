"""P360: several sessions in one turn of the Unreal slot. batch.py <key> (a key of BATCHES); a session that exists is skipped."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parents[1] / "work" / "gated" / "P360"
SM5, SM6 = "Lighting=5 DevHour=120", "Lighting=6 DevHour=120"

LATE = ["--start", "5200"]  # after the stray survivor groups have come (15 s after the loading screen)

ONE_STEP = ["--extra=-ini:Engine:[/Script/Engine.PhysicsSettings]:bSubstepping=False"]  # physics once a frame, not once per 16.7 ms

# The physics tree of every movable body (the whole city) is copied after each rebuild; two engine switches that change that
CHAOS = "--extra=-ini:Engine:[SystemSettings]:p.Chaos.AccelerationStructure"


def one(name, plan, view, options, *more):
    return [name, "--plan", plan, "--view", view, "--options", options, *more]


BATCHES = {
    "parts": [one("l5_street_sm5", "sm5", "street", SM5, "--quiet"), one("l6_street_sm6", "sm6", "street", SM6, "--quiet")],
    "more": [one("l5_street_more", "more", "street", SM5, "--quiet"), one("l6_street_sets", "sets6", "street", SM6, "--quiet")],
    "crowd": [one("l5_crowd_npc", "crowd", "street", SM5, *LATE), one("l5_crowd_nonpc", "crowd", "street", SM5, "--no-npc", *LATE),
              one("l5_trace", "trace", "street", SM5, "--trace", *LATE),
              one("l5_loading", "loading", "street", SM5, "--trace", "--start", "2200", "--settle", "0", "--frames", "1100")],
    "physics": [one("play5_now", "play5", "street", SM5, *LATE),
                one("play5_static_tree", "play5", "street", SM5, *LATE, CHAOS + "UseDynamicTree=0"),
                one("play5_one_step", "play5", "street", SM5, *LATE, *ONE_STEP),
                one("play5_no_leaf_cache", "play5", "street", SM5, *LATE, CHAOS + "CacheOverlappingLeaves=0"),
                one("play5_together", "play5", "street", SM5, "--no-npc", *LATE, ONE_STEP[0] + ",[SystemSettings]:p.Chaos.AccelerationStructureUseDynamicTree=0"),
                one("play6_together", "play6", "street", SM6, "--no-npc", *LATE, ONE_STEP[0] + ",[SystemSettings]:p.Chaos.AccelerationStructureUseDynamicTree=0")],
    "play": [one("play5_now", "play5", "street", SM5, *LATE), one("play5_one_step", "play5", "street", SM5, *LATE, *ONE_STEP),
             one("play5_one_step_no_strays", "play5", "street", SM5, "--no-npc", *LATE, *ONE_STEP),
             one("play6_now", "play6", "street", SM6, *LATE), one("play6_one_step_no_strays", "play6", "street", SM6, "--no-npc", *LATE, *ONE_STEP)],
    "traces": [one("l5_trace2", "trace", "street", SM5, "--trace", *LATE), one("l6_render", "render6", "street", SM6, "--quiet", "--trace")],
    "street": [one("l5_street", "views5", "street", SM5, "--quiet"), one("l6_street", "views6", "street", SM6, "--quiet")],
    "views": [one(f"l{n}_{v}", f"views{n}", v, o, "--quiet") for v in ("overview", "farm", "supermarket") for n, o in ((5, SM5), (6, SM6))],
    "editor": [one("editor_street_l6", "base", "street", SM6, "--quiet", "--build", "editor"),
               one("editor_street_l5", "base", "street", SM5, "--quiet", "--build", "editor")],
    "night": [one("l5_street_night", "base", "street", "Lighting=5"), one("l5_noclutter", "base", "street", SM5, "--quiet", "--no-clutter")],
}

for run in BATCHES[sys.argv[1]]:
    if (OUT / run[0]).exists():
        print("batch: have", run[0], flush=True)
        continue
    subprocess.run([sys.executable, str(HERE / "session.py"), *run])
