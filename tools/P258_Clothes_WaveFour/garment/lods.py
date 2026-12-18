"""Background Blender: LOD1-LOD4 from LOD0, and the files (P258, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P258_Clothes_WaveFour/garment/lods.py          (P258_ITEM: items.py)

Reads cache/bake.blend. Each LOD halves the one before it (SHARE of LOD0's triangles) by quadric edge collapse, which
keeps the silhouette, the open rims and the UVs, so all five wear LOD0's one material and its three textures. Unreal
needs LODs numbered without a gap, so LOD2 is made too. Writes work/gated/P258_<item>/:
  <item>_LOD0.glb ... <item>_LOD4.glb   each one file, textures inside (what library/outputs gets)
  <item>_lods.txt   triangles and vertices per LOD
and cache/gltf/<item>_LOD*.gltf (+ .bin, textures shared from cache/gltf/textures/: what import_ue.py reads, so Unreal
gets the three textures once) and cache/lods.blend.
"""
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import CACHE, NAME, OUT  # noqa: E402
SHARE = [1.0, 0.5, 0.25, 0.125, 0.0625]

bpy.ops.wm.open_mainfile(filepath=str(CACHE / 'bake.blend'))
scene = bpy.context.scene
lod0 = bpy.data.objects['lod0']
for o in list(scene.objects):
    if o is not lod0:
        bpy.data.objects.remove(o)


def select(active):
    bpy.ops.object.select_all(action='DESELECT')
    active.select_set(True)
    bpy.context.view_layer.objects.active = active


def triangles(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def uv_flips(obj):
    """Faces whose UVs are wound the other way round than the face: the texture shows mirrored there."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    layer = bm.loops.layers.uv.active
    bad = 0
    for f in bm.faces:
        uv = [l[layer].uv for l in f.loops]
        area = sum(uv[i].x * uv[i - 1].y - uv[i - 1].x * uv[i].y for i in range(len(uv)))
        bad += area > 0          # Blender winds UVs counter-clockwise: a positive sum here is clockwise in this order
    bm.free()
    return bad


base = triangles(lod0)
lods = [lod0]
for i, share in enumerate(SHARE[1:], 1):
    lod = lod0.copy()
    lod.data = lod0.data.copy()
    lod.name = lod.data.name = f'lod{i}'
    scene.collection.objects.link(lod)
    mod = lod.modifiers.new('reduce', 'DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.use_collapse_triangulate = True
    mod.ratio = share * base / triangles(lod)
    select(lod)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    lods.append(lod)

lines = []
flips0 = uv_flips(lod0)
for i, lod in enumerate(lods):
    lod.name = f'{NAME}_LOD{i}'
    lod.data.name = f'{NAME}_LOD{i}'
    for p in lod.data.polygons:
        p.use_smooth = True
    line = (f'LOD{i}  {triangles(lod):>6} triangles  {len(lod.data.vertices):>6} vertices  '
            f'{uv_flips(lod) - flips0:+d} mirrored UV faces against LOD0')
    print('LODS', line)
    lines.append(line)
    select(lod)
    common = dict(use_selection=True, export_tangents=True, export_yup=True, export_apply=True,
                  export_image_format='AUTO')
    bpy.ops.export_scene.gltf(filepath=str(CACHE / 'gltf' / f'{NAME}_LOD{i}.gltf'), export_format='GLTF_SEPARATE',
                              export_texture_dir='textures', **common)
    bpy.ops.export_scene.gltf(filepath=str(OUT / f'{NAME}_LOD{i}.glb'), export_format='GLB', **common)
(OUT / f'{NAME}_lods.txt').write_text('\n'.join(lines) + '\n', encoding='utf8')
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(CACHE / 'lods.blend'), compress=False)
