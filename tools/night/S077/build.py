"""Builds the wave two ak47, type95 and asval (S077) inside Blender, without a window:

    python tools/night/turn.py -- <blender> -b --factory-startup --python tools/night/S077/build.py [-- --only ak47]

Into models/night/S077/: <gun>.glb (at most 15,000 triangles), <gun>_light.glb (at most 4,000) and build.json (per
gun and copy: triangles per part and any piece that touches nothing). Same contract as assets/guns/<gun>.glb: nodes
body, mag, action; surfaces' materials named by slot; anchors as empties; flat colours in the vertex colour (alpha
0.5, UV u 0.5: no wear, no texture). The shipped files are not touched."""
import json
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ar_models  # noqa: E402
import parts  # noqa: E402

OUT = HERE.parents[2] / "models" / "night" / "S077"

# slot: (metallic, roughness)
FINISH = {"metal": (0.65, 0.42), "metal_worn": (0.85, 0.34), "polymer": (0.0, 0.52), "wood": (0.0, 0.48),
          "rubber": (0.0, 0.82), "glass": (0.0, 0.08)}


def materials():
    """The six slots as flat materials: the vertex colour, one metallic and roughness each."""
    mats = {}
    for name, (metallic, rough) in FINISH.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        col = nt.nodes.new("ShaderNodeVertexColor")
        col.layer_name = "Col"
        nt.links.new(col.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = rough
        mats[name] = m
    return mats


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
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = a[a.index("--only") + 1].split(",") if "--only" in a else None
    OUT.mkdir(parents=True, exist_ok=True)
    info_path = OUT / "build.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    for name, builder in zip(ar_models.NAMES, ar_models.BUILDERS):
        if only and name not in only:
            continue
        for light, suffix in ((False, ""), (True, "_light")):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            parts.LIGHT = light
            objs, loose = parts.build(builder(), bpy.context.scene.collection, materials())
            export(objs, OUT / f"{name}{suffix}.glb")
            tris = {o.name: parts.triangles(o) for o in objs if o.type == "MESH"}
            info[name + suffix] = {"triangles": tris, "total": sum(tris.values()), "loose": loose}
            print(f"gun {name}{suffix}: {sum(tris.values())} triangles {tris}", flush=True)
            for n, c in loose:
                print(f"gun {name}{suffix}: LOOSE {n} at {c}", flush=True)
    info_path.write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
