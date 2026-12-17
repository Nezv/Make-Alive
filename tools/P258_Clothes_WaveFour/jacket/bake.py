"""Background Blender: LOD0's UVs and textures, baked from the full-density jacket (P258, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P258_Clothes_WaveFour/jacket/bake.py -- [size=2048]

Reads cache/cut.blend. Unwraps `lod0` (every LOD shares these UVs and textures), then bakes with Cycles from
`closed` (the 4.9M-triangle source with its 1024 px Tripo textures; closed, so rays near the cut edges still land on an
outside): base colour, roughness and metallic as they are (sent out as emission), and a
tangent-space normal map carrying the folds, seams, zipper teeth and knit the 24k-triangle surface does not have.
The source colour already holds its own shading, so occlusion stays white. Writes work/gated/P258_jacket/textures/:
jacket_basecolor.png (sRGB), jacket_normal.png (OpenGL, +Y), jacket_orm.png (R occlusion, G roughness, B metallic,
the glTF and Unreal packing), and cache/bake.blend with `lod0` wearing them.
"""
import sys
from collections import Counter
from pathlib import Path

import bmesh
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / 'work/gated/P258_jacket/cache'
TEX = ROOT / 'work/gated/P258_jacket/textures'
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SIZE = int(args[0]) if args else 2048
TEX.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(CACHE / 'cut.blend'))
scene = bpy.context.scene
high, low = bpy.data.objects['closed'], bpy.data.objects['lod0']   # the bake source: closed, textured


def select(active, *others):
    bpy.ops.object.select_all(action='DESELECT')
    for o in (active, *others):
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


# ---- UVs. Smart projection breaks a wrinkled surface into hundreds of specks (each a seam the LODs must keep), so
# the charts are made here: every face goes to the axis its normal points nearest, the labels are smoothed over the
# surface until the wrinkles no longer split them, specks join a neighbour, and the borders become the seams. Each chart
# is then flattened with least stretch, scaled to one texel density and packed.
AXES = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
bm = bmesh.new()
bm.from_mesh(low.data)
bm.faces.ensure_lookup_table()
normal = np.array([f.normal[:] for f in bm.faces])
around = [[g.index for e in f.edges for g in e.link_faces if g is not f] for f in bm.faces]
label = np.argmax(normal @ AXES.T, axis=1)
for _ in range(40):
    label = np.array([Counter([label[i], label[i]] + [label[j] for j in around[i]]).most_common(1)[0][0]
                      for i in range(len(label))])


def charts():
    seen, out = np.zeros(len(label), bool), []
    for i in range(len(label)):
        if seen[i]:
            continue
        stack, part = [i], []
        seen[i] = True
        while stack:
            a = stack.pop()
            part.append(a)
            for b in around[a]:
                if not seen[b] and label[b] == label[i]:
                    seen[b] = True
                    stack.append(b)
        out.append(part)
    return out


for _ in range(10):
    small = [c for c in charts() if len(c) < 150]
    if not small:
        break
    for c in small:
        inside = set(c)
        border = [label[b] for a in c for b in around[a] if b not in inside]
        if border:
            label[c] = Counter(border).most_common(1)[0][0]
found = charts()
for e in bm.edges:
    e.seam = bool(len(e.link_faces) == 2 and label[e.link_faces[0].index] != label[e.link_faces[1].index])
bm.to_mesh(low.data)
bm.free()
while low.data.uv_layers:
    low.data.uv_layers.remove(low.data.uv_layers[0])
low.data.uv_layers.new(name='UVMap')
select(low)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', margin=0.0)
bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(margin=0.004, rotate=True, rotate_method='ANY', shape_method='CONCAVE')
bpy.ops.object.mode_set(mode='OBJECT')
print(f'BAKE unwrapped: {len(found)} charts, {sum(e.use_seam for e in low.data.edges)} seam edges')

# ---- bake set-up
scene.render.engine = 'CYCLES'
scene.cycles.samples = 4
scene.render.bake.margin = 8
prefs = bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX', 'CUDA'):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = 'GPU'
            print('BAKE on', kind)
            break
    except TypeError:
        pass
for o in scene.objects:
    o.hide_render = o not in (high, low)

target = bpy.data.materials.new('MI_Jacket')
target.use_nodes = True
target.use_backface_culling = False            # one sheet of cloth, seen from inside at the openings: two-sided
low.data.materials.clear()
low.data.materials.append(target)
nodes, links = target.node_tree.nodes, target.node_tree.links
slot = nodes.new('ShaderNodeTexImage')
source = high.data.materials[0]
src_nodes, src_links = source.node_tree.nodes, source.node_tree.links
src_out = next(n for n in src_nodes if n.type == 'OUTPUT_MATERIAL')
src_bsdf = next(n for n in src_nodes if n.type == 'BSDF_PRINCIPLED')
emit = src_nodes.new('ShaderNodeEmission')
FILL = {'basecolor': (0.03, 0.03, 0.03, 1), 'roughness': (0.6, 0.6, 0.6, 1), 'metallic': (0, 0, 0, 1),
        'normal': (0.5, 0.5, 1.0, 1)}         # where a ray finds no jacket


def image(name, colour):
    img = bpy.data.images.new(f'jacket_{name}', SIZE, SIZE, alpha=False, float_buffer=False)
    img.colorspace_settings.name = 'sRGB' if name == 'basecolor' else 'Non-Color'
    img.generated_color = FILL[name]
    return img


def bake(name, kind, socket=None):
    img = image(name, FILL[name])
    slot.image = img
    nodes.active = slot
    if socket is not None:                     # the source's value for this input, sent out as light
        inp = src_bsdf.inputs[socket]
        if inp.links:
            links_to = src_links.new(inp.links[0].from_socket, emit.inputs['Color'])
        else:
            emit.inputs['Color'].default_value = (inp.default_value,) * 3 + (1,)
        src_links.new(emit.outputs[0], src_out.inputs['Surface'])
    select(low, high)
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.008, max_ray_distance=0.02,
                        normal_space='TANGENT', use_clear=False, margin=8)
    src_links.new(src_bsdf.outputs[0], src_out.inputs['Surface'])
    print('BAKE baked', name)
    return img


images = {
    'basecolor': bake('basecolor', 'EMIT', 'Base Color'),
    'roughness': bake('roughness', 'EMIT', 'Roughness'),
    'metallic': bake('metallic', 'EMIT', 'Metallic'),
    'normal': bake('normal', 'NORMAL'),
}
src_nodes.remove(emit)


def pixels(img):
    p = np.empty(SIZE * SIZE * 4, np.float32)
    img.pixels.foreach_get(p)
    return p.reshape(SIZE, SIZE, 4)


# a tangent normal tilted past 70 degrees is a ray that found the wrong surface (a fold behind, the form at a cut
# edge), never cloth detail at this scale: those texels, and two around them, go flat
nmap = pixels(images['normal'])
n = nmap[..., :3] * 2 - 1
wrong = n[..., 2] < 0.34
for _ in range(2):
    wrong = wrong | np.roll(wrong, 1, 0) | np.roll(wrong, -1, 0) | np.roll(wrong, 1, 1) | np.roll(wrong, -1, 1)
nmap[wrong, :3] = (0.5, 0.5, 1.0)
images['normal'].pixels.foreach_set(nmap.ravel())
print(f'BAKE normal: {wrong.mean() * 100:.2f} % of texels flattened')

orm = bpy.data.images.new('jacket_orm', SIZE, SIZE, alpha=False)
orm.colorspace_settings.name = 'Non-Color'
packed = np.ones((SIZE, SIZE, 4), np.float32)
packed[..., 1] = pixels(images['roughness'])[..., 0]
packed[..., 2] = pixels(images['metallic'])[..., 0]
orm.pixels.foreach_set(packed.ravel())
for name, img in (('basecolor', images['basecolor']), ('normal', images['normal']), ('orm', orm)):
    img.filepath_raw = str(TEX / f'jacket_{name}.png')
    img.file_format = 'PNG'
    img.save()
    img.filepath = img.filepath_raw
print('BAKE roughness', packed[..., 1].mean().round(3), 'metallic', packed[..., 2].mean().round(3),
      'base colour mean', pixels(images['basecolor'])[..., :3].mean().round(3))

# ---- the finished material, as glTF reads it
nodes.remove(slot)
bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
col = nodes.new('ShaderNodeTexImage')
col.image = images['basecolor']
nor = nodes.new('ShaderNodeTexImage')
nor.image = images['normal']
rm = nodes.new('ShaderNodeTexImage')
rm.image = orm
split = nodes.new('ShaderNodeSeparateColor')
normal_map = nodes.new('ShaderNodeNormalMap')
links.new(col.outputs['Color'], bsdf.inputs['Base Color'])
links.new(rm.outputs['Color'], split.inputs['Color'])
links.new(split.outputs['Green'], bsdf.inputs['Roughness'])
links.new(split.outputs['Blue'], bsdf.inputs['Metallic'])
links.new(nor.outputs['Color'], normal_map.inputs['Color'])
links.new(normal_map.outputs['Normal'], bsdf.inputs['Normal'])
for name in ('roughness', 'metallic'):
    bpy.data.images.remove(images[name])
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(CACHE / 'bake.blend'), compress=False)
