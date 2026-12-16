"""Builds the room props (S107) into assets/props/<id>.glb and props.json, inside Blender (background, no window):

    blender -b --factory-startup --python tools/P168_Props_WaveThree/props/make.py -- [--only cabinet,armchair] [--out assets/props]

--only takes groups (cabinet, shelf, armchair) or ids (shelf_full). Each .glb holds the mesh objects named by part,
the unseen collision boxes `col`, and the anchors `front`, `interact`, `hinge_<part>` and `slide_<part>` as empties. The materials
are the grey slots (wood, fabric, metal, paper, plastic)."""
import importlib
import json
import os
import sys
import time
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import armchair  # noqa: E402
import batches  # noqa: E402
import cabinet  # noqa: E402
import coffee_table  # noqa: E402
import common  # noqa: E402
import desk  # noqa: E402
import drawers  # noqa: E402
import office_chair  # noqa: E402
import shelf  # noqa: E402
import sideboard  # noqa: E402
import sofa  # noqa: E402

ROOT = HERE.parents[2]
BUILDERS = {**cabinet.BUILDERS, **shelf.BUILDERS, **armchair.BUILDERS,
            **drawers.BUILDERS, **desk.BUILDERS, **office_chair.BUILDERS,
            **sofa.BUILDERS, **coffee_table.BUILDERS, **sideboard.BUILDERS}
# batches 4 to 8, one module a piece, written side by side
LATER = ["fridge", "stove", "kitchen_base", "kitchen_wall", "dining_table", "dining_chair", "bed", "wardrobe",
         "nightstand", "toilet", "washbasin", "bathtub", "floor_lamp", "tv", "cardboard_box",
         "kitchen_sink", "washing_machine", "filing_cabinet"]
LATER += [name for n in batches.MORE for name, _ in batches.pieces(n)]


def wanted(name, only):
    return any(name == o or name.startswith(o + "_") for o in only)


def later(only):
    """Takes in the later modules there are. A broken one stops the run only if it was asked for."""
    for name in LATER:
        if not (HERE / f"{name}.py").exists():
            continue
        try:
            BUILDERS.update(importlib.import_module(name).BUILDERS)
        except Exception as err:  # noqa: BLE001
            if only and (wanted(name, only) or any(o.startswith(name + "_") for o in only)):
                raise
            print(f"prop {name}: left out, {type(err).__name__}: {err}", flush=True)


def save(info_path, new):
    """props.json is shared by whoever is building: read, merge and write under a lock."""
    lock = info_path.with_suffix(".lock")
    for _ in range(600):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except (FileExistsError, PermissionError):
            time.sleep(0.1)
    else:
        raise RuntimeError(f"{lock} is held: delete it if no build is running")
    try:
        info = {e["id"]: e for e in json.loads(info_path.read_text(encoding="utf-8"))} if info_path.exists() else {}
        info.update(new)
        order = [k for k in BUILDERS if k in info] + sorted(k for k in info if k not in BUILDERS)
        info_path.write_text(json.dumps([info[k] for k in order], indent=1) + "\n", encoding="utf-8", newline="\n")
    finally:
        lock.unlink()


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"only": None, "out": str(ROOT / "assets" / "props")}
    for k, v in zip(a[::2], a[1::2]):
        if k == "--only":
            out["only"] = v.split(",")
        elif k == "--out":
            out["out"] = v
    return out


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_normals=True, export_texcoords=True,
                              export_vertex_color="NONE", export_materials="EXPORT", export_image_format="NONE",
                              export_extras=False, export_cameras=False, export_lights=False,
                              export_animations=False, export_skins=False, export_morph=False)


def main():
    a = args()
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    info = {}
    later(a["only"])
    for pid, builder in BUILDERS.items():
        prop = None
        if a["only"] and not wanted(pid, a["only"]):
            continue
        t = time.time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        prop = builder()
        objs = common.build(prop, bpy.context.scene.collection)
        export(objs, out / f"{pid}.glb")
        seen = [o for o in objs if o.type == "MESH" and o.name != "col"]
        tris = common.triangles(objs)
        x0, x1 = min(b[0] for b in prop.col), max(b[1] for b in prop.col)
        y0, y1 = min(b[2] for b in prop.col), max(b[3] for b in prop.col)
        z0, z1 = min(b[4] for b in prop.col), max(b[5] for b in prop.col)
        info[pid] = {"id": pid, "file": f"{pid}.glb", "group": prop.group, "lootable": prop.lootable,
                     "state": prop.state, "pair": prop.pair,
                     "size_m": [round(x1 - x0, 3), round(y1 - y0, 3), round(z1 - z0, 3)], "triangles": tris,
                     "slots": sorted({m.name for o in seen for m in o.data.materials})}
        per = {o.name: common.triangles([o]) for o in seen}
        # how far the seen meshes reach (the game's axes), to hold them against the footprint
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ v.co for o in seen for v in o.data.vertices]
        lo = [min(p.x for p in pts), min(p.z for p in pts), min(-p.y for p in pts)]
        hi = [max(p.x for p in pts), max(p.z for p in pts), max(-p.y for p in pts)]
        print(f"prop {pid}: {tris} triangles {per}", flush=True)
        print("prop " + pid + " reaches " + " ".join(f"{k} {a_:+.4f}..{b_:+.4f}" for k, a_, b_ in zip("xyz", lo, hi))
              + f" in {time.time() - t:.1f}s", flush=True)
    save(out / "props.json", info)


if __name__ == "__main__":
    main()
