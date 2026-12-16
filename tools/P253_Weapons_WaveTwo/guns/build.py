"""Builds the nine guns (S026) into assets/guns/<name>.glb, inside Blender (background, no window):

    blender -b --factory-startup --python tools/P253_Weapons_WaveTwo/guns/build.py -- [--only p19,ak47] [--out assets/guns]

Each .glb holds three mesh nodes, `body`, `mag` (absent on tube-fed guns) and `action`, every surface's material
named after its slot (metal, metal_worn, polymer, wood, rubber, glass), and the anchors as empties (muzzle, sight,
grip, support, mag_at, port, lens). `guns.json` beside them: per gun its lens radius (scoped guns) and its triangle
counts per part. The game reads both."""
import json
import sys
import time
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit  # noqa: E402
import materials  # noqa: E402
import models  # noqa: E402

ROOT = HERE.parents[2]


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"only": None, "out": str(ROOT / "assets" / "guns")}
    i = 0
    while i < len(a):
        if a[i] == "--only":
            out["only"] = a[i + 1].split(",")
            i += 2
        elif a[i] == "--out":
            out["out"] = a[i + 1]
            i += 2
        else:
            i += 1
    return out


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene.collection


def build_one(builder):
    """A gun built into a fresh empty scene: (gun, objects)."""
    coll = fresh()
    mats = materials.make()
    g = builder()
    objs = kit.build(g, coll, mats)
    for o in objs:
        if o.type == "MESH":
            me = o.data
            me.color_attributes.active_color = me.color_attributes["Col"]
            me.color_attributes.render_color_index = me.color_attributes.active_color_index
    return g, objs


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_normals=True, export_texcoords=True,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False,
                              export_materials="EXPORT", export_image_format="NONE", export_extras=False,
                              export_cameras=False, export_lights=False, export_animations=False,
                              export_skins=False, export_morph=False)


def main():
    a = args()
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    info_path = out / "guns.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    for name, builder in zip(models.NAMES, models.BUILDERS):
        if a["only"] and name not in a["only"]:
            continue
        t = time.time()
        g, objs = build_one(builder)
        export(objs, out / f"{name}.glb")
        tris = {o.name: kit.triangles([o]) for o in objs if o.type == "MESH"}
        info[name] = {"lens_radius": round(getattr(g, "lens_radius", 0.0), 5), "triangles": tris,
                      "total": sum(tris.values())}
        print(f"gun {name}: {sum(tris.values())} triangles {tris} in {time.time() - t:.1f}s", flush=True)
    info = {k: info[k] for k in models.NAMES if k in info}
    info_path.write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
