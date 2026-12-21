"""Blender background pass on gltfpack intermediates. Keep the source GLBs intact.

First run gltfpack 0.25 -i <original.glb> -o <work>/gearN.glb -noq -si 0.003 -se 0.06 -sp
for N=1,2,3 (1e407d81..., backpack, d5202a68...). Run Blender with --python gear.py -- <work>.
Outputs are fit candidates in original units, never auto-imported.
"""
from pathlib import Path
import sys
import bpy
import bmesh
from mathutils import Vector

folder = Path(sys.argv[-1]).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
for i in range(1, 4):
    bpy.ops.import_scene.gltf(filepath=str(folder / f"gear{i}.glb"))
    obj, = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    obj.name = f"Gear{i}"
    mod = obj.modifiers.new("Player mesh", "DECIMATE")
    mod.ratio = min(1, (18000 if i != 2 else 12000) / len(obj.data.polygons))
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.data.validate()
    obj.data.update()
    if i == 1:
        # The source is six separate vests arranged in a two-column contact sheet.
        # Assign whole islands to the closest cell so overlapping hems are never sliced.
        for row in range(3):
            for col in range(2):
                piece = obj.copy()
                piece.data = obj.data.copy()
                scene.collection.objects.link(piece)
                bm = bmesh.new()
                bm.from_mesh(piece.data)
                remove = []
                unseen = set(bm.verts)
                while unseen:
                    island = [unseen.pop()]
                    for vertex in island:
                        for edge in vertex.link_edges:
                            adjacent = edge.other_vert(vertex)
                            if adjacent in unseen:
                                unseen.remove(adjacent)
                                island.append(adjacent)
                    centre = sum((v.co for v in island), Vector()) / len(island)
                    if int(centre.x >= 0) != col or min(2, int(centre.z * 3)) != row:
                        remove.extend(island)
                bmesh.ops.delete(bm, geom=remove, context="VERTS")
                bm.to_mesh(piece.data)
                bm.free()
                piece.data.update()
                if len(piece.data.polygons) < 350:
                    raise RuntimeError("Unexpected vest arrangement")
                obj.select_set(False)
                piece.select_set(True)
                bpy.context.view_layer.objects.active = piece
                bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
                piece.location = (0, 0, 0)
                piece.name = f"Vest_{row}_{col}"
                bpy.ops.export_scene.gltf(filepath=str(folder / (piece.name + ".glb")), use_selection=True)
                bpy.data.objects.remove(piece, do_unlink=True)
                bpy.context.view_layer.objects.active = obj
                obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(folder / f"fit{i}.glb"), use_selection=True,
                              export_format="GLB", export_image_format="AUTO")
    obj.location.x += (i-2) * 1.15
    obj.location.z -= obj.dimensions.z / 2

scene.render.engine = "CYCLES"
scene.cycles.samples = 4
scene.cycles.max_bounces = 2
scene.render.resolution_x = 1200
scene.render.resolution_y = 440
scene.render.resolution_percentage = 100
scene.world = bpy.data.worlds.new("Studio")
scene.world.color = (.32, .32, .32)
bpy.ops.object.camera_add(location=(0, -6, .7))
cam = scene.camera = bpy.context.object
cam.data.type = "ORTHO"
cam.data.ortho_scale = 3.42
for side in (-1, 1):
    bpy.ops.object.light_add(type="AREA", location=(1, side*3, 3))
    light = bpy.context.object
    light.data.energy = 300
    light.data.shape = "DISK"
    light.data.size = 4
    light.rotation_euler = (-light.location).to_track_quat("-Z", "Y").to_euler()
for side in (-1, 1):
    cam.location.y = side * 6
    cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(folder / f"fit_side{side}.png")
    bpy.ops.render.render(write_still=True)
