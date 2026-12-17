"""Turf patches (P320): the grass that covers the ground, many short blades a patch so that few patches close it. P141's
kits (tall verge, dune) stand among them as tufts.

    blender -b --factory-startup --python-exit-code 1 --python tools/P320_Ground_WaveOne/turf.py

Into assets/foliage/turf: turf.glb, turf_dry.glb and their _lod1 (far: fewer, wider, one triangle a blade). Vertex
colour as P141's kits: R off the patch's middle, G flutter, B height (0 at the root), A shade.
"""
import math
import random
from pathlib import Path

import bpy

OUT = Path(__file__).resolve().parents[2] / "assets/foliage/turf"
SLOTS = {"grass_dark": (0.040, 0.066, 0.026), "grass_light": (0.105, 0.140, 0.052), "dry": (0.215, 0.185, 0.100)}
RADIUS = 0.55
TALL = 0.34
# name: how many of each slot's blades in a hundred
MIXES = {"turf": (48, 40, 12), "turf_dry": (22, 20, 58)}


def patch(mix, far, seed):
    dice = random.Random(seed)
    verts, colours, faces, slots = [], [], [], []

    def vert(x, y, z):
        rise = max(0.0, min(1.0, z / TALL))
        verts.append((x, y, z))
        colours.append((min(1.0, math.hypot(x, y) / RADIUS), rise, rise, 0.45 + 0.55 * rise ** 0.5))
        return len(verts) - 1

    for _ in range(26 if far else 84):
        at, out = dice.random() * math.tau, RADIUS * dice.random() ** 0.62   # a little thicker in the middle
        x, y = out * math.cos(at), out * math.sin(at)
        heading = dice.random() * math.tau
        lx, ly = math.cos(heading), math.sin(heading)
        tall = TALL * dice.uniform(0.45, 1.0) * (1.0 - 0.25 * out / RADIUS)
        lean = tall * dice.uniform(0.2, 0.75)
        half = dice.uniform(0.006, 0.010) * (2.6 if far else 1.0)
        px, py = -ly * half, lx * half
        slot = dice.choices(range(3), mix)[0]
        a, b = vert(x + px, y + py, -0.01), vert(x - px, y - py, -0.01)
        tip = vert(x + lx * lean, y + ly * lean, tall)
        if far:
            faces.append((a, b, tip))
            slots.append(slot)
            continue
        mx, my = x + lx * lean * 0.32, y + ly * lean * 0.32
        c, d = vert(mx + px * 0.75, my + py * 0.75, tall * 0.62), vert(mx - px * 0.75, my - py * 0.75, tall * 0.62)
        faces += [(a, b, d), (a, d, c), (c, d, tip)]
        slots += [slot] * 3
    return verts, colours, faces, slots


def material(name, colour):
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    node = made.node_tree.nodes["Principled BSDF"]
    node.inputs["Base Color"].default_value = (*colour, 1.0)
    node.inputs["Roughness"].default_value = 0.9
    made.use_backface_culling = False
    return made


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials = [material(name, colour) for name, colour in SLOTS.items()]
    for seed, (kit, mix) in enumerate(MIXES.items()):
        for far in (False, True):
            name = kit + ("_lod1" if far else "")
            verts, colours, faces, slots = patch(mix, far, 320 + seed * 2 + far)
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            weights = mesh.color_attributes.new(name="WindWeights", type="FLOAT_COLOR", domain="POINT")
            mesh.color_attributes.active_color = weights
            mesh.color_attributes.render_color_index = 0
            for i, colour in enumerate(colours):
                weights.data[i].color = colour
            for made in materials:
                mesh.materials.append(made)
            for polygon, slot in zip(mesh.polygons, slots):
                polygon.material_index = slot
                polygon.use_smooth = True
            thing = bpy.data.objects.new(name, mesh)
            bpy.context.scene.collection.objects.link(thing)
            bpy.ops.object.select_all(action="DESELECT")
            thing.select_set(True)
            bpy.context.view_layer.objects.active = thing
            bpy.ops.export_scene.gltf(
                filepath=str(OUT / f"{name}.glb"), export_format="GLB", use_selection=True, export_yup=True,
                export_normals=True, export_texcoords=False, export_vertex_color="ACTIVE",
                export_active_vertex_color_when_no_material=True, export_materials="EXPORT", export_cameras=False,
                export_lights=False, export_animations=False, export_skins=False, export_morph=False)
            print(f"TURF {name}: {len(faces)} triangles")


main()
