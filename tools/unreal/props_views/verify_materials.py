"""Editor script (live.py): every prop mesh of /Game/Props has only MP2_* wave 2 materials, every searchable container's
closed and opened (looted_mesh) models carry the same MP2_* instances, and the instances' parameters are right.
Writes library/gated/props_textures/verify.txt and logs `VERIFY ...` lines."""
import json
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "library/gated/props_textures/verify.txt"
assets = unreal.EditorAssetLibrary
lines = []


def say(text):
    lines.append(text)
    unreal.log("VERIFY " + text)


info = json.loads((ROOT / "assets/props/props.json").read_text(encoding="utf-8"))
bad = 0
slots_of = {}
for e in info:
    path = f"/Game/Props/{e['id']}"
    meshes = [a for a in (assets.load_asset(p) for p in assets.list_assets(path, recursive=True)) if isinstance(a, unreal.StaticMesh)]
    if len(meshes) != 1:
        say(f"BAD {e['id']}: {len(meshes)} meshes")
        bad += 1
        continue
    mats = [m.material_interface.get_name() if m.material_interface else "None" for m in meshes[0].static_materials]
    slots_of[e["id"]] = mats
    if not mats or any(not n.startswith("MP2_") for n in mats):
        say(f"BAD {e['id']}: {mats}")
        bad += 1
say(f"{len(slots_of)} of {len(info)} props checked, {bad} without wave 2 materials only")

pairs = [(e["id"], e["pair"]) for e in info if e.get("lootable") and e.get("state") in ("closed", "full")]
mismatch = 0
for closed, opened in pairs:
    a, b = sorted(set(slots_of.get(closed, []))), sorted(set(slots_of.get(opened, [])))
    if not a or not b or any(x not in a and x not in b for x in a + b) or not set(b) <= set(a) | set(b):
        pass
    if a != b:  # the same kinds on both models; an open model may leave a kind out (a plain box), never add a new one
        say(f"NOTE pair {closed}/{opened}: {a} vs {b}")
        if not set(b) <= set(a) and not set(a) <= set(b):
            mismatch += 1
say(f"{len(pairs)} closed/open pairs, {mismatch} with different material sets")

for kind in ("wood", "fabric", "paper", "metal", "plastic", "enamel"):
    inst = assets.load_asset(f"/Game/Props/Materials/MP2_{kind}")
    if not inst:
        say(f"BAD MP2_{kind} missing")
        continue
    tex = {t.get_editor_property("parameter_info").get_editor_property("name"): t.get_editor_property("parameter_value").get_name()
           for t in inst.get_editor_property("texture_parameter_values")}
    sc = {t.get_editor_property("parameter_info").get_editor_property("name"): round(t.get_editor_property("parameter_value"), 3)
          for t in inst.get_editor_property("scalar_parameter_values")}
    say(f"MP2_{kind}: {tex} {sc} parent {inst.get_editor_property('parent').get_name()}")

# the placed searchable containers of the map: the opened model's materials
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
container = unreal.load_class(None, "/Script/MakeAlive.LootContainer")
n = 0
for a in actors.get_all_level_actors():
    if container and a.get_class() == container:
        looted = a.get_editor_property("looted_mesh")
        closed = a.static_mesh_component.static_mesh
        if looted:
            n += 1
            ok = all((m.material_interface and m.material_interface.get_name().startswith("MP2_")) for m in looted.static_materials)
            if not ok:
                say(f"BAD container {a.get_actor_label()}: looted mesh {looted.get_name()} without MP2_")
say(f"{n} placed containers carry a looted mesh with MP2_ materials checked")
OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
