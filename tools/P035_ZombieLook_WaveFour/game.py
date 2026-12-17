"""Background Blender: the game mesh of the Tripo zombie with legs, and its textures (P318, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P035_ZombieLook_WaveFour/game.py -- [triangles=25000] [texture=2048]

Reads cache/legs.blend. Joins body and legs, decimates with the head and hands held dense, unwraps, and bakes colour,
normal and roughness from the 5M original (and the full-density legs). Writes work/gated/zombie_w4/zombie_game.glb, the
three textures beside it, and cache/game.blend.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'work/gated/zombie_w4'
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
TRIANGLES = int(args[0]) if args else 25000
SIZE = int(args[1]) if len(args) > 1 else 2048

bpy.ops.wm.open_mainfile(filepath=str(OUT / 'cache/legs.blend'))
high, work, legs = (bpy.data.objects[n] for n in ('high', 'work', 'legs'))
scene = bpy.context.scene


def coords(obj):
    co = np.empty(len(obj.data.vertices) * 3, np.float32)
    obj.data.vertices.foreach_get('co', co)
    return co.reshape(-1, 3).astype(float)


def select(active, *others):
    bpy.ops.object.select_all(action='DESELECT')
    for o in (active, *others):
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


# ---- one mesh, decimated: each part of the body to its own budget
low = work.copy()
low.data = work.data.copy()
low.name = 'zombie'
scene.collection.objects.link(low)
extra = legs.copy()
extra.data = legs.data.copy()
scene.collection.objects.link(extra)
low.data.materials.clear()
extra.data.materials.clear()
select(low, extra)
bpy.ops.object.join()
bm = bmesh.new()
bm.from_mesh(low.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
bmesh.ops.triangulate(bm, faces=bm.faces)
bm.to_mesh(low.data)
bm.free()

BUDGET = {'head': 0.22, 'hands': 0.18, 'torso and arms': 0.36, 'jeans and feet': 0.24}
co = coords(low)
top = co[:, 2].max()
head = co[co[:, 2] > top - 0.13].mean(0)
hands = []
for x in (1, -1):
    side = co[(co[:, 0] * x > 0.2) & (co[:, 2] > 0.7) & (co[:, 2] < 1.1)]
    tip = side[(side[:, 0] * x).argmax()]
    for _ in range(3):
        tip = co[np.linalg.norm(co - tip, axis=1) < 0.12].mean(0)
    hands.append(tip)
print('GAME head and hands at', [c.round(2).tolist() for c in (head, *hands)])


def region_of():
    me = low.data
    centre = np.empty(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get('center', centre)
    centre = centre.reshape(-1, 3)
    out = np.where(centre[:, 2] < 0.95, 'jeans and feet', 'torso and arms').astype('<U16')
    out[np.linalg.norm(centre - head, axis=1) < 0.17] = 'head'
    out[np.minimum(*(np.linalg.norm(centre - h, axis=1) for h in hands)) < 0.14] = 'hands'
    return out


for name, share in BUDGET.items():
    chosen = region_of() == name
    faces = int(chosen.sum())
    select(low)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    low.data.polygons.foreach_set('select', chosen)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.decimate(ratio=min(1.0, share * TRIANGLES / faces))
    bpy.ops.object.mode_set(mode='OBJECT')
bm = bmesh.new()
bm.from_mesh(low.data)
bmesh.ops.triangulate(bm, faces=bm.faces)
bm.to_mesh(low.data)
bm.free()
low.data.update()
counts = region_of()
print(f'GAME {len(counts)} triangles:', ', '.join(f'{n} {(counts == n).sum()}' for n in BUDGET))
p = coords(low)
for poly in low.data.polygons:
    poly.use_smooth = True
if 'custom_normal' in low.data.attributes:
    low.data.attributes.remove(low.data.attributes['custom_normal'])

# ---- unwrap
while low.data.uv_layers:
    low.data.uv_layers.remove(low.data.uv_layers[0])
low.data.uv_layers.new(name='uv')
select(low)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=0.002)
bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(margin=0.002)
bpy.ops.object.mode_set(mode='OBJECT')


# ---- bake
def node_material(mat, colour_source, rough, bump_scale, bump_strength):
    """A source material for the legs: vertex colour, a fine grain in the normal."""
    mat.use_nodes = True
    n, links = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    out = n.new('ShaderNodeOutputMaterial')
    bsdf = n.new('ShaderNodeBsdfPrincipled')
    col = n.new('ShaderNodeAttribute')
    col.attribute_name = colour_source
    grain = n.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value = bump_scale
    grain.inputs['Detail'].default_value = 6
    place = n.new('ShaderNodeNewGeometry')
    bump = n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = 0.002
    links.new(place.outputs['Position'], grain.inputs['Vector'])
    links.new(grain.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(col.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = rough
    links.new(bsdf.outputs[0], out.inputs['Surface'])


node_material(bpy.data.materials['jeans'], 'col', 0.75, 420, 0.5)
node_material(bpy.data.materials['shin'], 'col', 0.5, 180, 0.6)

target_mat = bpy.data.materials.new('zombie')
target_mat.use_nodes = True
low.data.materials.clear()
low.data.materials.append(target_mat)
nodes = target_mat.node_tree.nodes
slot = nodes.new('ShaderNodeTexImage')
nodes.active = slot
images = {}
FILL = {'basecolor': (0.30, 0.27, 0.23, 1), 'normal': (0.5, 0.5, 1.0, 1), 'roughness': (0.75, 0.75, 0.75, 1)}   # where a ray finds nothing
for name, space in (('basecolor', 'sRGB'), ('normal', 'Non-Color'), ('roughness', 'Non-Color')):
    images[name] = bpy.data.images.new(f'zombie_{name}', SIZE, SIZE, alpha=False)
    images[name].colorspace_settings.name = space
    images[name].generated_color = FILL[name]

scene.render.engine = 'CYCLES'
scene.cycles.samples = 4
prefs = bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX', 'CUDA', 'HIP'):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = 'GPU'
            break
    except TypeError:
        pass
for o in scene.collection.objects:
    o.hide_render = o not in (high, legs, low)


def bake(name, kind):
    slot.image = images[name]
    nodes.active = slot
    select(low, high, legs)
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.008, max_ray_distance=0.03, margin=6, use_clear=False)
    images[name].filepath_raw = str(OUT / f'zombie_{name}.png')
    images[name].file_format = 'PNG'
    images[name].save()
    print('GAME baked', name)


def emit_colour(mat):
    """Sends a material's colour out as light, so it bakes as it is. Returns what undoes it."""
    n, links = mat.node_tree.nodes, mat.node_tree.links
    out = next(x for x in n if x.type == 'OUTPUT_MATERIAL')
    bsdf = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    emit = n.new('ShaderNodeEmission')
    links.new(bsdf.inputs['Base Color'].links[0].from_socket, emit.inputs['Color'])
    links.new(emit.outputs[0], out.inputs['Surface'])

    def undo():
        links.new(bsdf.outputs[0], out.inputs['Surface'])
        n.remove(emit)
    return undo


sources = list(high.data.materials) + list(legs.data.materials)
undo = [emit_colour(m) for m in sources]
bake('basecolor', 'EMIT')
for u in undo:
    u()
bake('normal', 'NORMAL')
bake('roughness', 'ROUGHNESS')

# ---- the finished material and file
links = target_mat.node_tree.links
bsdf = next(x for x in nodes if x.type == 'BSDF_PRINCIPLED')
nodes.remove(slot)
tex = {}
for name in images:
    tex[name] = nodes.new('ShaderNodeTexImage')
    tex[name].image = images[name]
normal_map = nodes.new('ShaderNodeNormalMap')
links.new(tex['basecolor'].outputs['Color'], bsdf.inputs['Base Color'])
links.new(tex['normal'].outputs['Color'], normal_map.inputs['Color'])
links.new(normal_map.outputs['Normal'], bsdf.inputs['Normal'])
links.new(tex['roughness'].outputs['Color'], bsdf.inputs['Roughness'])
select(low)
bpy.ops.export_scene.gltf(filepath=str(OUT / 'zombie_game.glb'), use_selection=True, export_format='GLB',
                          export_tangents=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'cache/game.blend'), compress=False)
print('GAME wrote zombie_game.glb')
