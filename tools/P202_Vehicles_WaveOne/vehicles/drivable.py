"""P273: the drivable versions of the intact vehicles, in Blender without a window.

    blender -b --factory-startup --python tools/P202_Vehicles_WaveOne/vehicles/drivable.py -- [--only sedan,pickup,van]
    (through the Blender slots: python tools/night/turn.py -- <blender> -b --factory-startup --python ...)

Per model, into assets/vehicles/drivable/:
  <model>_drivable.glb      the body (LOD0, no wheels), skinned to an armature: bone `root` at the origin on the ground and
                            one bone per wheel (wheel_fl, wheel_fr, wheel_rl, wheel_rr; wheel_ml/wheel_mr on a middle axle)
                            at the wheel's centre. The body is all `root`; each wheel bone holds 2 % of one body vertex
                            near its arch so every importer keeps it (the bones never move: nothing shows it).
  <model>_wheel_<pos>.glb   that wheel (a dual rear: both tyres) on its own, its pivot on the axle centre.
  drivable.json             per model: the wheels (bone, centre, radius, width, front/rear), the hulls (UCX points),
                            the driver's door, the body's size, all in the drivable frame below.

The drivable frame: the car looks along +X, its right side is -Y, up +Z, metres (Blender's axes, the built car turned
-90 degrees about Z). Through glTF (Y up) Unreal reads it as X forward, Y right, Z up: what Chaos Vehicles expects.
import_drivable.py checks that against the imported bones before it trusts it.

Different from the set-dressing intact car: every tyre round (the abandoned look's flat tyre and dropped corner are left
out), the driver's door shut, one LOD (the body is ~2-5k triangles)."""
import importlib
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit  # noqa: E402

ROOT = HERE.parents[2]
OUT = ROOT / "assets" / "vehicles" / "drivable"
FAMILY_OF = {"sedan": "family_sedan", "taxi": "family_sedan", "police": "family_sedan",
             "van": "family_vans", "ambulance": "family_vans", "suv4x4": "family_vans", "pickup": "family_vans",
             "firetruck": "family_heavy", "bus": "family_heavy", "military_truck": "family_heavy"}
DEFAULT = ("sedan", "pickup", "van")
TURN = Matrix.Rotation(-math.pi / 2, 4, "Z")   # built car: front +Y, driver (left) -X  ->  front +X, left +Y


def turned(p):
    v = TURN @ Vector(p)
    return (v.x, v.y, v.z)


# every tyre round for the drivable build: the families ask kit.wheel for "flat" on the abandoned intact car
_wheel = kit.wheel


def _round_wheel(b, x, y, r, width, kind="intact", rim_r=0.21, drop=0.0):
    return _wheel(b, x, y, r, width, "intact" if kind == "flat" else kind, rim_r, 0.0)


kit.wheel = _round_wheel


def wheel_groups(wheels):
    """b.wheels [(x, y, r)] (built frame) -> [{pos, side, axle_y, members}] one per side and axle (duals share one)."""
    axles = sorted({round(w[1], 2) for w in wheels}, reverse=True)       # front first
    out = []
    for k, ay in enumerate(axles):
        tag = "f" if k == 0 else ("r" if k == len(axles) - 1 else "m")
        for side, s in (("l", -1), ("r", 1)):
            members = [w for w in wheels if round(w[1], 2) == ay and (w[0] > 0) == (s > 0)]
            if members:
                out.append({"pos": f"{tag}{side}", "bone": f"wheel_{tag}{side}", "side": s, "axle_y": ay,
                            "members": members, "front": k == 0})
    return out


def select_only(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def split_wheels(ob, groups, tyre_w):
    """Moves each wheel group's faces out of ob into its own object -> {pos: object}. Faces are told by the 'part'
    attribute (kit.WHEEL) and given to the nearest wheel centre."""
    centres = []
    for g in groups:
        for (x, y, r) in g["members"]:
            centres.append((g["pos"], x, y, r))

    def owners(me):
        part = me.attributes.get("part")
        if part is None:
            raise RuntimeError("the built mesh lost its 'part' face attribute")
        parts = [0] * len(me.polygons)
        part.data.foreach_get("value", parts)
        own = {}
        for poly in me.polygons:
            if parts[poly.index] != kit.WHEEL:
                continue
            c = poly.center
            own[poly.index] = min(centres, key=lambda t: (c.x - t[1]) ** 2 + (c.y - t[2]) ** 2 + (c.z - t[3]) ** 2)[0]
        return own

    out = {}
    for g in groups:
        select_only(ob)
        bpy.ops.object.mode_set(mode="OBJECT")
        me = ob.data
        owner = owners(me)          # again each time: separating renumbers the faces
        for poly in me.polygons:
            poly.select = owner.get(poly.index) == g["pos"]
        if not any(p.select for p in me.polygons):
            raise RuntimeError(f"no faces for wheel {g['pos']}")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        new = [o for o in bpy.context.selected_objects if o is not ob][0]
        new.name = new.data.name = g["pos"]
        out[g["pos"]] = new
    return out


def wheel_centre(g):
    xs = [w[0] for w in g["members"]]
    r = g["members"][0][2]
    return (sum(xs) / len(xs), g["axle_y"], r)


def build_model(model):
    fam = importlib.import_module(FAMILY_OF[model])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = kit.make_materials()
    b = fam.build(model, "intact", 0)
    bmesh.ops.remove_doubles(b.bm, verts=b.bm.verts, dist=1e-4)
    soft = getattr(fam, "SOFT", {}).get(0)
    if soft:
        kit.soften(b, **soft)
    kit.assign_uvs(b, fam.colour(b))
    # no door_ajar, no deform_for: the doors shut and the body level on round tyres
    groups = wheel_groups(b.wheels)
    tyre_w = {}
    hull_pts = [list(h) for h in b.hulls]
    empties = dict(b.empties)
    ob = kit.to_object(b, f"{model}_drivable", mats)
    wheel_obs = split_wheels(ob, groups, tyre_w)
    # into the drivable frame (front +X): the rotation applied to the data (custom normals follow)
    for o in [ob] + list(wheel_obs.values()):
        select_only(o)
        o.matrix_world = TURN @ o.matrix_world
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    info_wheels = []
    for g in groups:
        cx, cy, cz = wheel_centre(g)
        c = Vector(turned((cx, cy, cz)))
        wo = wheel_obs[g["pos"]]
        pts = [v.co for v in wo.data.vertices]
        width = max(p.y for p in pts) - min(p.y for p in pts)
        radius = max(max(p.z for p in pts) - c.z, c.z - min(p.z for p in pts))
        info_wheels.append({"pos": g["pos"], "bone": g["bone"], "front": g["front"], "dual": len(g["members"]) > 1,
                            "centre_m": [round(c.x, 4), round(c.y, 4), round(c.z, 4)],
                            "radius_m": round(g["members"][0][2], 4), "drawn_radius_m": round(radius, 4),
                            "width_m": round(width, 4)})
        g["centre"] = c
    # the armature: root on the ground at the origin, a bone per wheel at its centre
    arm_data = bpy.data.armatures.new(f"{model}_rig")
    arm = bpy.data.objects.new(f"{model}_rig", arm_data)
    bpy.context.scene.collection.objects.link(arm)
    select_only(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    root = arm_data.edit_bones.new("root")
    root.head, root.tail = (0, 0, 0), (0.5, 0, 0)
    for g in groups:
        eb = arm_data.edit_bones.new(g["bone"])
        eb.head = g["centre"]
        eb.tail = g["centre"] + Vector((0.25, 0, 0))
        eb.parent = root
    bpy.ops.object.mode_set(mode="OBJECT")
    # skin the body: all root, 2 % of the nearest vertex to each wheel arch on that wheel's bone
    vg_root = ob.vertex_groups.new(name="root")
    vg_root.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    used = set()
    for g in groups:
        c = g["centre"]
        best = min((v for v in ob.data.vertices if v.index not in used), key=lambda v: (v.co - c).length)
        used.add(best.index)
        vg = ob.vertex_groups.new(name=g["bone"])
        vg.add([best.index], 0.02, "REPLACE")
        vg_root.add([best.index], 0.98, "REPLACE")
    ob.parent = arm
    mod = ob.modifiers.new("rig", "ARMATURE")
    mod.object = arm
    # export: the skinned body, then each wheel on its own with its pivot on the axle
    OUT.mkdir(parents=True, exist_ok=True)
    export_skinned([arm, ob], OUT / f"{model}_drivable.glb")
    for g in groups:
        wo = wheel_obs[g["pos"]]
        wo.data.transform(Matrix.Translation(-g["centre"]))
        wo.location = (0, 0, 0)
        kit.export([wo], OUT / f"{model}_wheel_{g['pos']}.glb")
    lo, hi = kit.bounds_of(ob)
    door = empties.get("door_driver")
    info = {"model": model, "family": FAMILY_OF[model], "body": f"{model}_drivable.glb",
            "wheels": info_wheels,
            "wheel_files": {g["pos"]: f"{model}_wheel_{g['pos']}.glb" for g in groups},
            "hulls_m": [[[round(v, 4) for v in turned(p)] for p in h] for h in hull_pts],
            "door_driver_m": [round(v, 4) for v in turned(door)] if door else None,
            "anchors_m": {k: [round(v, 4) for v in turned(p)] for k, p in empties.items()},
            "bounds_m": {"min": [round(v, 4) for v in lo], "max": [round(v, 4) for v in hi]},
            "size_m": [round(hi[i] - lo[i], 3) for i in range(3)],
            "triangles": kit.tri_count(ob),
            "slots": [m.name.split(".")[0] for m in ob.data.materials]}
    print(f"drivable {model}: {len(groups)} wheels, {info['triangles']} tris, size {info['size_m']}, "
          f"wheels {[(w['bone'], w['centre_m'], w['radius_m']) for w in info_wheels]}", flush=True)
    return info


def export_skinned(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kw = dict(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
              export_normals=True, export_texcoords=True, export_materials="EXPORT", export_image_format="NONE",
              export_extras=False, export_cameras=False, export_lights=False, export_animations=False,
              export_skins=True, export_morph=False, export_def_bones=False)
    for extra in ({"export_armature_object_remove": True, "export_rest_position_armature": True}, {}):
        try:
            bpy.ops.export_scene.gltf(**kw, **extra, export_vertex_color="ACTIVE",
                                      export_active_vertex_color_when_no_material=True)
            return
        except TypeError:
            continue
    bpy.ops.export_scene.gltf(**kw, export_colors=True)


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = list(DEFAULT)
    if "--only" in a:
        only = a[a.index("--only") + 1].split(",")
    path = OUT / "drivable.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"models": {}}
    for model in only:
        old["models"][model] = build_model(model)
    old["frame"] = "metres; X forward, Y left (Blender) = Unreal X forward, Y right after the glTF import; Z up"
    OUT.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(old, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"drivable: {', '.join(only)} -> {OUT}", flush=True)


if __name__ == "__main__":
    main()
