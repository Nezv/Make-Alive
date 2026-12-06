"""Blender: the test pieces for the pictures. Each gun of assets/guns as one mesh (parts joined, vertex colours and
slot names kept), and a pair of spectacles (slots frame, spectacle_lens), into models/night/S092/glb/.

    python tools/night/turn.py -- <blender> -b --factory-startup --python tools/night/S092/test_models.py
"""
import math
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "models/night/S092/glb"
OUT.mkdir(parents=True, exist_ok=True)


def export(name):
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), export_format="GLB",
                              export_vertex_color="ACTIVE", export_all_vertex_colors=True)


def join(objects, name):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = joined.data.name = name


for gun in ("p19", "p90", "ak47", "t5000", "dragunov"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(ROOT / f"assets/guns/{gun}.glb"))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    world = {o: o.matrix_world.copy() for o in meshes}
    for ob in meshes:
        ob.data = ob.data.copy()
        ob.parent = None
        ob.data.transform(world[ob])
        ob.matrix_world.identity()
    for ob in list(bpy.context.scene.objects):
        if ob not in world:
            bpy.data.objects.remove(ob)
    join(meshes, f"SM_{gun}")
    export(f"SM_{gun}")
    print("TEST", gun, [m.name for m in bpy.context.scene.objects[0].data.materials])

# Spectacles: 14 cm wide, lenses facing -Y (glTF +Z), standing on the origin.
bpy.ops.wm.read_factory_settings(use_empty=True)
frame, lens = bpy.data.materials.new("frame"), bpy.data.materials.new("spectacle_lens")
parts = []


def add(ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    parts.append(ob)


for side in (-1, 1):
    x = side * 0.034
    bpy.ops.mesh.primitive_torus_add(major_radius=0.026, minor_radius=0.0016, major_segments=40, minor_segments=8,
                                     location=(x, 0, 0), rotation=(math.pi / 2, 0, 0))
    add(bpy.context.object, frame)
    # a slightly domed lens
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=40, ring_count=16, location=(x, 0, 0))
    ob = bpy.context.object
    ob.scale = (0.025, 0.003, 0.025)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.shade_smooth()
    add(ob, lens)
    # the arm, back toward the ear
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 0.0615, 0.065, 0.006))
    ob = bpy.context.object
    ob.scale = (0.003, 0.13, 0.003)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    add(ob, frame)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.008))
ob = bpy.context.object
ob.scale = (0.018, 0.0025, 0.0025)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
add(ob, frame)
join(parts, "SM_spectacles")
export("SM_spectacles")
print("TEST done")
