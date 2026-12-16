"""Builds the six open-world grey tree models (S051) into assets/trees/<id>_lod<0|1|2>.glb and trees.json,
inside Blender (background, no window):

    blender -b --factory-startup --python tools/P141_Foliage_WaveOne/trees/make.py -- [--only spruce_tall,oak_broad] [--out assets/trees]

Each .glb holds one joined mesh with 3 grey material slots (bark, foliage_dark, foliage_light),
custom outward-blended crown normals, and linear RGBA vertex colors (COLOR_0) encoding GPU WPO wind weights.
"""
import json
import sys
import time
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import species  # noqa: E402


def parse_args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"only": None, "out": str(ROOT / "assets" / "trees")}
    for k, v in zip(a[::2], a[1::2]):
        if k == "--only":
            out["only"] = v.split(",")
        elif k == "--out":
            out["out"] = v
    return out


def export_glb(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_normals=True,
        export_texcoords=True,
        export_vertex_color="ACTIVE",
        export_materials="EXPORT",
        export_image_format="NONE",
        export_extras=False,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_skins=False,
        export_morph=False,
    )


def main():
    a = parse_args()
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    info = {}
    if (out / "trees.json").exists():
        for entry in json.loads((out / "trees.json").read_text(encoding="utf-8")):
            info[entry["id"]] = entry

    for tid, builder in species.BUILDERS.items():
        if a["only"] and tid not in a["only"]:
            continue
        t0 = time.time()
        lods = {}
        bounds = None
        trunk_r = 0.25
        trunk_h = 3.5

        for lod in (0, 1, 2):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            mats = common.make_materials()
            tb = builder(lod=lod)
            ob = tb.build_object(f"{tid}_lod{lod}", bpy.context.scene.collection, mats)
            fname = f"{tid}.glb" if lod == 0 else f"{tid}_lod{lod}.glb"
            export_glb(ob, out / fname)
            tris = len(ob.data.loop_triangles)
            lods[f"lod{lod}"] = {"file": fname, "triangles": tris, "vertices": len(ob.data.vertices)}
            if lod == 0:
                verts = [v.co for v in ob.data.vertices]
                xs = [p.x for p in verts]
                ys = [p.y for p in verts]
                zs = [p.z for p in verts]
                bounds = {
                    "width_m": round(max(xs) - min(xs), 2),
                    "depth_m": round(max(ys) - min(ys), 2),
                    "height_m": round(max(zs), 2),
                    "min_z_m": round(min(zs), 2),
                }
                trunk_r = round(tb.trunk_radius_base, 3)
                trunk_h = round(tb.trunk_col_height, 2)

        info[tid] = {
            "id": tid,
            "lods": lods,
            "bounds": bounds,
            "collision_capsule": {"radius_m": trunk_r, "height_m": trunk_h},
            "slots": common.SLOT_LIST,
            "wind_channels": {
                "R": "trunk_sway (height^1.75, 0 at roots)",
                "G": "branch_flex (radial limb/bough bend)",
                "B": "foliage_flutter (outer cluster micro-motion)",
                "A": "cluster_phase (per-bough async phase 0..1)",
            },
        }
        print(
            f"TREE {tid}: LOD0={lods['lod0']['triangles']} LOD1={lods['lod1']['triangles']} "
            f"LOD2={lods['lod2']['triangles']} tris | {bounds['width_m']}x{bounds['depth_m']}x{bounds['height_m']}m "
            f"in {time.time() - t0:.2f}s",
            flush=True,
        )

    ordered = [info[k] for k in species.BUILDERS if k in info]
    (out / "trees.json").write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"TREES done: {len(ordered)} species in {out}", flush=True)


if __name__ == "__main__":
    main()
