"""Builds the five melee weapons (S080) into models/night/S080/<name>.glb and melee.json, inside Blender:

    python tools/night/turn.py -- <blender> -b --factory-startup --python tools/P253_Weapons_WaveFour/S080/build.py

Each .glb holds one mesh node `body` (its materials named after their slots, one flat colour each) and the
anchors as empties. melee.json: per weapon its title, triangles, length, size, anchors (game axes) and slots."""
import json
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit  # noqa: E402
import models  # noqa: E402

ROOT = HERE.parents[2]
OUT = ROOT / "models" / "night" / "S080"


def build_one(builder):
    """A weapon built into a fresh empty scene: (weapon, objects)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w = builder()
    return w, kit.build(w, bpy.context.scene.collection)


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_normals=True, export_texcoords=False,
                              export_materials="EXPORT", export_image_format="NONE", export_extras=False,
                              export_cameras=False, export_lights=False, export_animations=False,
                              export_skins=False, export_morph=False)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    info = {}
    for name, builder in zip(models.NAMES, models.BUILDERS):
        w, objs = build_one(builder)
        export(objs, OUT / f"{name}.glb")
        body = objs[0]
        co = [(v.co.x, v.co.z, -v.co.y) for v in body.data.vertices]  # back to the game's axes
        size = [round(max(c[i] for c in co) - min(c[i] for c in co), 4) for i in range(3)]
        info[name] = {"title": w.title, "triangles": kit.triangles(body), "length": size[2], "size": size,
                      "anchors": {k: [round(float(x), 4) for x in v] for k, v in w.anchors.items()},
                      "slots": [m.name for m in body.data.materials]}
        print(f"melee {name}: {info[name]['triangles']} triangles, size {size}", flush=True)
    (OUT / "melee.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
