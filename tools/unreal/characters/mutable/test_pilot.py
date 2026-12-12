"""Compiles a pilot CO, makes an instance, runs updates (default / dressed / cut) and logs sections, tris and times into test_pilot.txt."""
import os, time
import unreal
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "library/gated/characters/M1_mutable_foundation/test_pilot.txt"
G = unreal.MutableGraphLib
L = []
def log(s): L.append(str(s)); unreal.log("TP " + str(s)); OUT.write_text("\n".join(L), encoding="utf-8")
co = unreal.load_asset("/Game/Authored/Characters/Mutable/" + os.environ.get("CO", "CO_Survivor_Pilot_F_t1"))
t0 = time.time(); ok = G.compile_now(co, False); log("compile ok=%s %.1fs" % (ok, time.time() - t0))
for l in G.list_parameters(co): log("param " + l)
inst = co.create_instance()
STEPS = [("default", {}), ("dressed", {"InnerTop": 1, "OuterLayer": 0, "Bottoms": 1, "Footwear": 1}), ("cut_armL", {"InnerTop": 1, "Bottoms": 1, "Cut_ArmL": 1})]
done = LIVE.defer()
st = {"i": -1, "h": None, "n": 0}
def describe(label, sec):
    m = G.instance_mesh(inst, "Body")
    if not m: log("%s: no mesh (%.3fs)" % (label, sec)); return
    mats = m.get_editor_property("materials")
    log("%s: %.3fs sections=%d %s" % (label, sec, len(mats), [str(x.material_slot_name) for x in mats]))
    try:
        log("  lods=%d" % m.get_num_lods())
    except Exception: pass
def next_step():
    st["i"] += 1
    if st["i"] >= len(STEPS):
        unreal.unregister_slate_post_tick_callback(st["h"]); done(); return False
    label, params = STEPS[st["i"]]
    for k, v in params.items():
        try:
            if inst.contains_int_parameter(k): inst.set_int_parameter_selected_option(k, str(v) if False else (k and ("None" if v == 0 else None) or None) if False else v) if False else inst.set_enum_parameter_selected_option(k, "None" if v == 0 else (["On"] if k.startswith("Cut_") else [""])[0] if k.startswith("Cut_") else _opt(k, v))
        except Exception as e:
            log("set %s failed: %s" % (k, e))
    G.begin_update(inst); st["n"] = 0
    return True
OPTS = {"InnerTop": ["None", "Polo", "Tee"], "OuterLayer": ["None", "WorkJacket"], "Bottoms": ["None", "Jeans"], "Footwear": ["None", "Boots"]}
def _opt(k, v): return OPTS[k][v]
def tick(dt):
    st["n"] += 1
    res = G.update_status(inst)
    if res is None and st["n"] < 6000: return
    label = STEPS[st["i"]][0]
    describe(label, res[1] if res else -1)
    next_step()
st["h"] = unreal.register_slate_post_tick_callback(tick)
next_step()
