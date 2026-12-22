"""Background Blender: LOD0's UVs and textures, baked from the full-density garment (P258, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P258_Clothes_WaveFour/garment/bake.py -- [size=2048]          (P258_ITEM: items.py)

Reads cache/reduce.blend. Unwraps `lod0` (every LOD shares these UVs and textures), then bakes with Cycles from
`closed` (the full source with its 1024 px Tripo textures; closed, so rays near the cut edges still land on an
outside): base colour, roughness and metallic as they are (sent out as emission), and a
tangent-space normal map carrying the folds, seams, zipper teeth and knit LOD0 does not have.
Tripo painted the light into its base colour (white streaks along the folds: the silver look, whatever the roughness), so
that is taken out: the colour's brightness averaged over DELIGHT_OVER of cloth is evened towards the garment's own middle
(the item's `delight`, 1 = all of it) and what is left of a glint is capped; stitches, knit and seams stay. The normal map
and the game's lights make the folds instead. Occlusion stays white. Writes work/gated/P258_<item>/textures/:
<item>_basecolor.png (sRGB), <item>_normal.png (OpenGL, +Y), <item>_orm.png (R occlusion, G roughness, B metallic,
the glTF and Unreal packing), and cache/bake.blend with `lod0` wearing them.
"""
import sys
from collections import Counter
from pathlib import Path

import bmesh
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import CACHE, ITEM, NAME, TEX, UE_MATERIAL  # noqa: E402
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SIZE = int(args[0]) if args else 2048
TEX.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(CACHE / 'reduce.blend'))
scene = bpy.context.scene
high, low = bpy.data.objects['closed'], bpy.data.objects['lod0']   # the bake source: closed, textured


def select(active, *others):
    bpy.ops.object.select_all(action='DESELECT')
    for o in (active, *others):
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


# ---- UVs. Smart projection breaks a wrinkled surface into hundreds of specks (each a seam the LODs must keep), so
# the charts are made here: every face goes to the axis its normal points nearest, the labels are smoothed over the
# surface until the wrinkles no longer split them, specks join a neighbour, charts that are not discs are halved, and
# the borders become the seams. Each chart is then flattened with least stretch, scaled to one texel density and packed.
AXES = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
bm = bmesh.new()
bm.from_mesh(low.data)
bm.faces.ensure_lookup_table()
normal = np.array([f.normal[:] for f in bm.faces])
around = [[g.index for e in f.edges for g in e.link_faces if g is not f] for f in bm.faces]
label = np.argmax(normal @ AXES.T, axis=1)
for _ in range(90):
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
    small = [c for c in charts() if len(c) < 350]
    if not small:
        break
    for c in small:
        inside = set(c)
        border = [label[b] for a in c for b in around[a] if b not in inside]
        if border:
            label[c] = Counter(border).most_common(1)[0][0]


def euler(part):
    faces = [bm.faces[i] for i in part]
    return len({v for f in faces for v in f.verts}) - len({e for f in faces for e in f.edges}) + len(faces)


fresh = len(AXES)


def halve(c):
    global fresh
    middle = np.array([bm.faces[i].calc_center_median()[:] for i in c])
    k = np.argmax(np.ptp(middle, axis=0))
    label[np.array(c)[middle[:, k] > np.median(middle[:, k])]] = fresh
    fresh += 1


for _ in range(8):                             # a chart that is not a disc (a ring round a sleeve, a frame round a
    rings = [c for c in charts() if euler(c) != 1]  # closed hole) cannot be flattened: halve it across its longest extent
    for c in rings:
        halve(c)
    if not rings:
        break
while low.data.uv_layers:
    low.data.uv_layers.remove(low.data.uv_layers[0])
low.data.uv_layers.new(name='UVMap')
select(low)
for attempt in range(8):                       # a chart that folds over itself flattens badly (part of it upside down
    found = charts()                           # in UV, or out of all scale with the rest): halve it and flatten again
    low.data.edges.foreach_set('use_seam', [bool(len(e.link_faces) == 2 and label[e.link_faces[0].index] != label[e.link_faces[1].index])
                                            for e in bm.edges])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', margin=0.0)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(len(low.data.loops) * 2)
    low.data.uv_layers.active.data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    signed = np.zeros(len(low.data.polygons))
    for poly in low.data.polygons:
        q = uv[poly.loop_start:poly.loop_start + poly.loop_total]
        signed[poly.index] = (q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum() / 2
    surface = np.array([poly.area for poly in low.data.polygons])
    bad = []
    for c in found:
        flipped = min((signed[c] > 0).sum(), (signed[c] < 0).sum()) / len(c)
        scale = np.abs(signed[c]).sum() / max(np.abs(signed).sum(), 1e-12) / (surface[c].sum() / surface.sum())
        if len(c) > 8 and (flipped > 0.01 or not 0.5 < scale < 2.0):
            bad.append(c)
    if not bad:
        break
    print(f'BAKE {len(bad)} charts fold over or lose their scale: halved')
    for c in bad:
        halve(c)
bm.free()
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.pack_islands(margin=0.004, rotate=True, rotate_method='ANY', shape_method='CONCAVE')
bpy.ops.object.mode_set(mode='OBJECT')
print(f'BAKE unwrapped: {len(found)} charts ({fresh - len(AXES)} halvings), {sum(e.use_seam for e in low.data.edges)} seam edges')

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

target = bpy.data.materials.new(UE_MATERIAL)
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
        'normal': (0.5, 0.5, 1.0, 1)}         # where a ray finds nothing
DELIGHT_OVER, GLINT = 0.012, 1.3              # m; how much brighter than its surroundings a spot may stay


def delight():
    """The local brightness of the source's colour as a vertex attribute, and the emission strength that evens it out."""
    me = high.data
    link = src_bsdf.inputs['Base Color'].links[0].from_socket
    img = link.node.image
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    rgb = px.reshape(h, w, 4)[..., :3]
    if img.colorspace_settings.name == 'sRGB':
        rgb = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2) % 1.0
    corner = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', corner)
    n = len(me.vertices)
    at = lum[np.minimum((uv[:, 1] * h).astype(int), h - 1), np.minimum((uv[:, 0] * w).astype(int), w - 1)]
    L = np.bincount(corner, at, n) / np.maximum(np.bincount(corner, minlength=n), 1)
    ev = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', ev)
    ev = ev.reshape(-1, 2)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    step = float(np.sqrt((np.linalg.norm(co[ev[:, 0]] - co[ev[:, 1]], axis=1) ** 2).mean()))
    near = np.maximum(np.bincount(ev.ravel(), minlength=n), 1)
    for _ in range(int(min((DELIGHT_OVER / step) ** 2, 400))):
        L = 0.5 * L + 0.5 * (np.bincount(ev[:, 0], L[ev[:, 1]], n) + np.bincount(ev[:, 1], L[ev[:, 0]], n)) / near
    L = np.maximum(L, 0.004)
    flag = np.empty(len(me.polygons), np.int32)
    me.attributes['keep'].data.foreach_get('value', flag)
    middle = float(np.median(L[corner.reshape(-1, 3)[flag > 0]]))
    me.attributes.new('lum', 'FLOAT', 'POINT').data.foreach_set('value', L.astype(np.float32))
    a = src_nodes.new('ShaderNodeAttribute')
    a.attribute_name = 'lum'
    grey = src_nodes.new('ShaderNodeRGBToBW')
    src_links.new(link, grey.inputs[0])

    def math(op, x, y):
        m = src_nodes.new('ShaderNodeMath')
        m.operation = op
        for k, v in enumerate((x, y)):
            if isinstance(v, (int, float)):
                m.inputs[k].default_value = v
            else:
                src_links.new(v, m.inputs[k])
        return m.outputs[0]

    lum_here = math('MAXIMUM', grey.outputs[0], 0.002)
    spot = math('MINIMUM', math('DIVIDE', lum_here, a.outputs['Fac']), GLINT)
    ground = math('MULTIPLY', math('POWER', math('DIVIDE', a.outputs['Fac'], middle), 1 - ITEM['delight']),
                  ITEM.get('albedo', middle))
    print(f'BAKE the colour\'s middle brightness {middle:.3f}, 5th to 95th percentile '
          f'{np.percentile(L, 5):.3f}-{np.percentile(L, 95):.3f}: evened by {ITEM["delight"]}')
    return math('DIVIDE', math('MULTIPLY', ground, spot), lum_here)


def image(name, colour):
    img = bpy.data.images.new(f'{NAME}_{name}', SIZE, SIZE, alpha=False, float_buffer=False)
    img.colorspace_settings.name = 'sRGB' if name == 'basecolor' else 'Non-Color'
    img.generated_color = FILL[name]
    return img


def bake(name, kind, socket=None, strength=None):
    img = image(name, FILL[name])
    slot.image = img
    nodes.active = slot
    if socket is not None:                     # the source's value for this input, sent out as light
        inp = src_bsdf.inputs[socket]
        if inp.links:
            links_to = src_links.new(inp.links[0].from_socket, emit.inputs['Color'])
        else:
            emit.inputs['Color'].default_value = (inp.default_value,) * 3 + (1,)
        for old in list(emit.inputs['Strength'].links):
            src_links.remove(old)
        emit.inputs['Strength'].default_value = 1.0
        if strength is not None:
            src_links.new(strength, emit.inputs['Strength'])
        src_links.new(emit.outputs[0], src_out.inputs['Surface'])
    select(low, high)
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.004, max_ray_distance=0.012,
                        normal_space='TANGENT', use_clear=False, margin=8)
    src_links.new(src_bsdf.outputs[0], src_out.inputs['Surface'])
    print('BAKE baked', name)
    return img


images = {
    'basecolor': bake('basecolor', 'EMIT', 'Base Color', delight()),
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

orm = bpy.data.images.new(f'{NAME}_orm', SIZE, SIZE, alpha=False)
orm.colorspace_settings.name = 'Non-Color'
packed = np.ones((SIZE, SIZE, 4), np.float32)
rough = pixels(images['roughness'])[..., 0]
if ITEM.get('roughness'):                      # the source's own roughness reads wrong for the cloth (Tripo made the
    lo, hi = ITEM['roughness']                 # cotton sweatshirt satin): its spread is kept, moved into the item's range
    a, b = np.percentile(rough, [1, 99])
    rough = lo + (hi - lo) * np.clip((rough - a) / max(b - a, 1e-3), 0, 1)
packed[..., 1] = rough
packed[..., 2] = pixels(images['metallic'])[..., 0]
if ITEM.get('metallic') is not None:          # Tripo sprinkles 0.1-0.4 metallic over plain cloth: capped
    packed[..., 2] = np.minimum(packed[..., 2], ITEM['metallic'])
orm.pixels.foreach_set(packed.ravel())
for name, img in (('basecolor', images['basecolor']), ('normal', images['normal']), ('orm', orm)):
    img.filepath_raw = str(TEX / f'{NAME}_{name}.png')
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
