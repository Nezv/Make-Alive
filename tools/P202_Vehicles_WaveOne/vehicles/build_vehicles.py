"""Builds the vehicles (P202a kit; families: sedan, ...) into assets/vehicles/, in Blender without a window.

    blender -b --factory-startup --python tools/P202_Vehicles_WaveOne/vehicles/build_vehicles.py -- [--family sedan] [--only taxi,police]
                                                                            [--states intact,crashed] [--preview <dir>]
    (tools\\vehicles.ps1 runs it through the Blender slots, then check.py)

Per model and state: <id>_<state>.glb (LOD0 + UCX_<id>_<state>_NN hulls + the empties walk_hood, walk_roof, walk_trunk,
door_driver, trunk), <id>_<state>_lod1.glb, <id>_<state>_lod2.glb; per family <family>.json with the triangles, slots,
sizes, hulls, anchors and proportions. --preview: quick EEVEE pictures with the atlases on (a look at the UVs; Nez's
pictures come from Unreal, tools/P202_Vehicles_WaveOne/vehicles_unreal/shots.py)."""
import importlib
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import atlas  # noqa: E402
import kit  # noqa: E402

ROOT = HERE.parents[2]
OUT = ROOT / "assets" / "vehicles"
FAMILIES = {"sedan": "family_sedan"}
BUDGET = {"sedan": {"lod0": 12000, "lod1": 3000, "lod2": 400, "interior": 1500, "states_extra": 0.10}}


def build_lod(fam, model, state, lod, mats):
    b = fam.build(model, state, lod)
    bmesh.ops.remove_doubles(b.bm, verts=b.bm.verts, dist=1e-4)
    soft = getattr(fam, "SOFT", {}).get(lod)
    if soft:
        kit.soften(b, **soft)
    kit.assign_uvs(b, fam.colour(b))
    if state == "intact" and lod == 0:
        door = fam.door_faces(b)
        if door:
            hinge = fam.door_hinge(model) if hasattr(fam, "door_hinge") else (-0.97, fam.WS_BASE)
            kit.door_ajar(b, door, hinge, -16.0)
    fn = fam.deform_for(b, state)
    if fn:
        kit.apply_deform(b, fn)
    name = f"{model}_{state}" + ("" if lod == 0 else f"_lod{lod}")
    ob = kit.to_object(b, name, mats)
    return b, ob, fn


def build_one(fam, family, model, state):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = kit.make_materials()
    vid = f"{model}_{state}"
    lods, builders, fn0 = {}, {}, None
    for lod in (0, 1, 2):
        b, ob, fn = build_lod(fam, model, state, lod, mats)
        lods[lod], builders[lod] = ob, b
        if lod == 0:
            fn0 = fn
    b0 = builders[0]
    deform = fn0 or (lambda p, part: p)
    hulls = [kit.hull_object(f"UCX_{vid}_{i:02d}", [deform(p, kit.BODY) for p in pts]) for i, pts in enumerate(b0.hulls)]
    empties = []
    for name, at in b0.empties.items():
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.1
        e.location = deform(at, kit.BODY)
        bpy.context.scene.collection.objects.link(e)
        empties.append(e)
    OUT.mkdir(parents=True, exist_ok=True)
    kit.export([lods[0]] + hulls + empties, OUT / f"{vid}.glb")
    for lod in (1, 2):
        kit.export([lods[lod]], OUT / f"{vid}_lod{lod}.glb")
    lo, hi = kit.bounds_of(lods[0])
    info = {"id": vid, "model": model, "state": state, "family": family, "livery": fam.LIVERY[model],
            "files": {"lod0": f"{vid}.glb", "lod1": f"{vid}_lod1.glb", "lod2": f"{vid}_lod2.glb"},
            "slots": {f"lod{k}": [m.name.split(".")[0] for m in lods[k].data.materials] for k in lods},
            "triangles": {f"lod{k}": kit.tri_count(lods[k]) for k in lods},
            "triangles_no_interior": {f"lod{k}": kit.tri_count(lods[k], {"paint", "trim", "glass", "glass_far"}) for k in lods},
            "interior_triangles": kit.tri_count(lods[0], {"interior"}),
            "size_m": [round(hi[i] - lo[i], 3) for i in range(3)], "min_z_m": round(lo[2], 4),
            "bounds_m": {"min": [round(v, 3) for v in lo], "max": [round(v, 3) for v in hi]},
            "hulls": [dict(name=h.name, **kit.check_hull(h)) for h in hulls],
            "anchors": {e.name: [round(v, 3) for v in e.location] for e in empties},
            "uv_layers": [u.name for u in lods[0].data.uv_layers],
            "colour_layers": [c.name for c in lods[0].data.color_attributes]}
    print(f"vehicle {vid}: LOD {info['triangles']['lod0']}/{info['triangles']['lod1']}/{info['triangles']['lod2']} tris "
          f"(no interior {info['triangles_no_interior']['lod0']}, interior {info['interior_triangles']}), "
          f"{len(hulls)} hulls, size {info['size_m']}, min z {info['min_z_m']}", flush=True)
    return info


def summary(fam, family, entries):
    out = {"family": family, "models": list(fam.MODELS), "states": list(kit.STATES), "budget": budget_of(fam, family),
           "slots_contract": kit.LOD_SLOTS, "lod_screen_sizes": [1.0, 0.25, 0.08]}
    if hasattr(fam, "measure_model"):
        # a family of different vehicles (P202b on): reference ratios, model ratios and body size per model
        out.update({"reference_ratios": {}, "model_ratios": {},
                    "ratios_by_model": {m: {"reference": fam.REFERENCE[m],
                                            "model": {k: round(v, 4) for k, v in fam.measure_model(m).items()}}
                                        for m in fam.MODELS},
                    "body_by_model": fam.BODY_SIZE, "paint_by_model": getattr(fam, "PAINT", {})})
    else:
        out.update({"reference_ratios": fam.REFERENCE,
                    "model_ratios": {k: round(v, 4) for k, v in fam.measure(None).items()}})
    out.update({"atlas": "textures/atlas.json", "entries": entries})
    return out


def budget_of(fam, family):
    return getattr(fam, "BUDGET", None) or BUDGET[family]


# ------------------------------------------------------------------ preview (EEVEE, the atlases on)

PAINT = {"sedan": (0.30, 0.33, 0.20), "taxi": (0.80, 0.52, 0.04), "police": (0.02, 0.02, 0.022), "van": (0.80, 0.80, 0.77), "ambulance": (0.85, 0.83, 0.76),
         "suv4x4": (0.30, 0.26, 0.15), "pickup": (0.22, 0.13, 0.07),
         "firetruck": (0.42, 0.010, 0.007), "bus": (0.73, 0.64, 0.40), "military_truck": (0.077, 0.084, 0.030), "military": (0.077, 0.084, 0.030)}  # P202c (previews key on the id's first word)


def preview_material(name, kind, colour=None):
    tex = OUT / "textures"
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    if kind in ("paint", "trim"):
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UV1"
        d = nt.nodes.new("ShaderNodeTexImage")
        d.image = bpy.data.images.load(str(tex / "T_VehicleTrim_D.png"), check_existing=True)
        o = nt.nodes.new("ShaderNodeTexImage")
        o.image = bpy.data.images.load(str(tex / "T_VehicleTrim_ORM.png"), check_existing=True)
        o.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uv.outputs[0], d.inputs[0])
        nt.links.new(uv.outputs[0], o.inputs[0])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(o.outputs["Color"], sep.inputs[0])
        mix1 = nt.nodes.new("ShaderNodeMix")
        mix1.data_type = "RGBA"
        mix1.inputs[6].default_value = (colour or (0.3, 0.3, 0.3)) + (1,)
        nt.links.new(d.outputs["Color"], mix1.inputs[7])
        nt.links.new(d.outputs["Alpha"], mix1.inputs[0])
        mix2 = nt.nodes.new("ShaderNodeMix")
        mix2.data_type = "RGBA"
        nt.links.new(d.outputs["Color"], mix2.inputs[6])
        nt.links.new(mix1.outputs[2], mix2.inputs[7])
        nt.links.new(o.outputs["Alpha"], mix2.inputs[0])
        nt.links.new(mix2.outputs[2], bsdf.inputs["Base Color"])
        nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])
        bsdf.inputs["Coat Weight"].default_value = 0.6
    elif kind == "interior":
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UV1"
        d = nt.nodes.new("ShaderNodeTexImage")
        d.image = bpy.data.images.load(str(tex / "T_VehicleInterior_D.png"), check_existing=True)
        nt.links.new(uv.outputs[0], d.inputs[0])
        nt.links.new(d.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.7
    elif kind == "glass":
        bsdf.inputs["Base Color"].default_value = (0.05, 0.07, 0.08, 1)
        bsdf.inputs["Roughness"].default_value = 0.03
        bsdf.inputs["Alpha"].default_value = 0.35
        m.surface_render_method = "BLENDED"
    else:
        bsdf.inputs["Base Color"].default_value = (0.02, 0.025, 0.03, 1)
        bsdf.inputs["Roughness"].default_value = 0.05
    m.use_backface_culling = True
    return m


def preview(dirpath, items, lod=0):
    """items: [vid]; one picture per vehicle, three-quarter front and rear, culled backfaces so wrong normals show."""
    sys.path.insert(0, str(ROOT / "tools" / "P168_Props_WaveThree" / "props"))
    import street_cover as sc
    dirpath = Path(dirpath)
    dirpath.mkdir(parents=True, exist_ok=True)
    for vid in items:
        for yaw, tag in ((-38, "front"), (142, "rear"), (-90, "side")):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            sc.studio()
            stem = vid if lod == 0 else f"{vid}_lod{lod}"
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=str(OUT / f"{stem}.glb"))
            model = vid.split("_")[0]
            for o in set(bpy.data.objects) - before:
                if o.type != "MESH":
                    continue
                if o.name.startswith("UCX_"):
                    o.hide_render = True
                    continue
                if len(o.data.uv_layers) > 1:
                    o.data.uv_layers[1].name = "UV1"
                for i, slot in enumerate(o.material_slots):
                    kind = slot.material.name.split(".")[0] if slot.material else "paint"
                    o.material_slots[i].material = preview_material(f"pv_{kind}", kind, PAINT.get(model))
            sc_obj = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("UCX_") and o not in before]
            pts = [o.matrix_world @ Vector(c) for o in sc_obj for c in o.bound_box]
            centre = sum(pts, Vector()) / len(pts)
            cd = bpy.data.cameras.new("cam")
            cd.lens = 50
            cam = bpy.data.objects.new("cam", cd)
            bpy.context.scene.collection.objects.link(cam)
            bpy.context.scene.camera = cam
            ya, pi = math.radians(yaw), math.radians(14 if tag != "side" else 4)
            away = Vector((math.sin(ya) * math.cos(pi), math.cos(ya) * math.cos(pi), math.sin(pi)))
            cam.location = centre + away * 9.0
            cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
            sc_ = bpy.context.scene
            sc_.render.resolution_x, sc_.render.resolution_y = 960, 600
            sc_.render.filepath = str(dirpath / f"{stem}_{tag}.png")
            bpy.ops.render.render(write_still=True)
            print(f"preview {stem} {tag}", flush=True)


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"family": "sedan", "only": None, "states": list(kit.STATES), "preview": None, "preview_lod": 0, "skip_build": False}
    i = 0
    while i < len(a):
        k = a[i]
        if k == "--skip-build":
            out["skip_build"] = True
            i += 1
            continue
        v = a[i + 1]
        if k == "--family":
            out["family"] = v
        elif k == "--only":
            out["only"] = v.split(",")
        elif k == "--states":
            out["states"] = v.split(",")
        elif k == "--preview":
            out["preview"] = v
        elif k == "--preview-lod":
            out["preview_lod"] = int(v)
        i += 2
    return out


def main():
    a = args()
    family = a["family"]
    fam = importlib.import_module(FAMILIES.get(family, f"family_{family}"))
    models = [m for m in fam.MODELS if not a["only"] or m in a["only"]]
    info_path = OUT / f"{family}.json"
    old = {}
    if info_path.exists():
        old = {e["id"]: e for e in json.loads(info_path.read_text(encoding="utf-8")).get("entries", [])}
    done = []
    if not a["skip_build"]:
        for model in models:
            for state in a["states"]:
                t = time.time()
                e = build_one(fam, family, model, state)
                old[e["id"]] = e
                done.append(e["id"])
                print(f"vehicle {e['id']} done in {time.time() - t:.1f}s", flush=True)
        order = [f"{m}_{s}" for m in fam.MODELS for s in kit.STATES]
        entries = [old[k] for k in order if k in old]
        info_path.write_text(json.dumps(summary(fam, family, entries), indent=1) + "\n", encoding="utf-8", newline="\n")
    else:
        done = [f"{m}_{s}" for m in models for s in a["states"]]
    if a["preview"]:
        preview(a["preview"], done, a["preview_lod"])


if __name__ == "__main__":
    main()
