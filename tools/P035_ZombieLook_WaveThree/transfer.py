"""Background Blender: HeroMale's scream onto a preset leaned by anatomy.py (P318).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P035_ZombieLook_WaveThree/transfer.py -- [Lorenzo] [check.png]

MetaHuman heads share UVs, so each preset vertex takes the movement found at its UV on the posed head. Writes
work/gated/zombie_mh/SM_<name>_Scream.fbx, SM_<name>_Closed.fbx and <name>_stage0.blend.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'work/gated/zombie_mh'
SOURCE = ROOT / 'work/gated/zombie_mh/lean'
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
NAME = args[0] if args else 'Lorenzo'
CHECK = args[1] if len(args) > 1 else None
scream = np.load(OUT / 'scream_heromale.npz')
GRID = 128


def to_blender(p):
    """DNA (cm, Y up, face +Z) to Blender (m, Z up, face -Y)."""
    return np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1) / 100


class UVSurface:
    def __init__(self, name):
        layouts, at = scream[f'{name}/face_layouts'], 0
        tris = []
        for n in scream[f'{name}/face_sizes']:
            f = layouts[at:at + n]
            at += n
            tris += [(f[0], f[k], f[k + 1]) for k in range(1, n - 1)]
        tris = np.array(tris)
        self.uv = scream[f'{name}/uvs'][scream[f'{name}/layout_uv'][tris]].astype(float)     # (t, 3, 2)
        ids = scream[f'{name}/layout_pos'][tris]
        self.neutral = to_blender(scream[f'{name}/neutral'])[ids]                            # (t, 3, 3)
        self.delta = to_blender(scream[f'{name}/posed'] - scream[f'{name}/neutral'])[ids]
        self.tongue = scream[f'{name}/tongue'][ids]                                         # (t, 3)
        self.cells = {}
        lo, hi = (np.floor(f(self.uv, axis=1) * GRID).astype(int) for f in (np.min, np.max))
        for t, (a, b) in enumerate(zip(lo, hi)):
            for i in range(a[0], b[0] + 1):
                for j in range(a[1], b[1] + 1):
                    self.cells.setdefault((i, j), []).append(t)

    def at(self, q, near=None):
        """neutral position and movement at each UV of q (n, 2), and how far outside the surface each UV fell. Where
        islands share UVs (upper and lower teeth), near (n, 3), in the source's space, picks the closer one."""
        neutral, delta, outside = np.zeros((len(q), 3)), np.zeros((len(q), 3)), np.zeros(len(q))
        tongue = np.zeros(len(q))
        for n, uv in enumerate(q):
            c = np.floor(uv * GRID).astype(int)
            found = []
            for r in range(4):
                found = [t for i in range(c[0] - r, c[0] + r + 1) for j in range(c[1] - r, c[1] + r + 1)
                         for t in self.cells.get((i, j), ())]
                if found:
                    break
            if not found:
                outside[n] = 1
                continue
            a, b, d = self.uv[found, 0], self.uv[found, 1], self.uv[found, 2]
            e0, e1, p = b - a, d - a, uv - a
            den = e0[:, 0] * e1[:, 1] - e1[:, 0] * e0[:, 1]
            den[np.abs(den) < 1e-12] = 1e-12
            v = (p[:, 0] * e1[:, 1] - e1[:, 0] * p[:, 1]) / den
            w = (e0[:, 0] * p[:, 1] - p[:, 0] * e0[:, 1]) / den
            bary = np.stack([1 - v - w, v, w], 1)
            best = bary.min(1).argmax()
            inside = np.flatnonzero(bary.min(1) > -0.002)
            if near is not None and len(inside) > 1:
                at_uv = np.einsum('ik,ikj->ij', np.clip(bary[inside], 0, 1), self.neutral[np.array(found)[inside]])
                best = inside[((at_uv - near[n]) ** 2).sum(1).argmin()]
            k = np.clip(bary[best], 0, 1)
            k /= k.sum()
            neutral[n], delta[n] = k @ self.neutral[found[best]], k @ self.delta[found[best]]
            tongue[n] = k @ self.tongue[found[best]]
            outside[n] = max(-bary[best].min(), 0)
        return neutral, delta, outside, tongue


def fit_scale(a, b):
    """Uniform scale of the similarity that best carries points a onto b, and the residual after it."""
    a0, b0 = a - a.mean(0), b - b.mean(0)
    u, s, vt = np.linalg.svd(b0.T @ a0)
    r = u @ np.diag([1, 1, np.sign(np.linalg.det(u @ vt))]) @ vt
    scale = s.sum() / (a0 ** 2).sum()
    return scale, np.linalg.norm(scale * a0 @ r.T - b0, axis=1)


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    mesh = next(o for o in new if o.type == 'MESH')
    world = mesh.matrix_world.copy()
    mesh.parent = None
    for m in list(mesh.modifiers):
        mesh.modifiers.remove(m)
    mesh.data.transform(world)
    mesh.matrix_world.identity()
    for o in new:
        if o is not mesh:
            bpy.data.objects.remove(o)
    return mesh


def arrays(mesh):
    co = np.array([v.co[:] for v in mesh.data.vertices])
    uv = np.zeros((len(co), 2))
    layer = mesh.data.uv_layers[0].data
    for loop in mesh.data.loops:
        uv[loop.vertex_index] = layer[loop.index].uv[:]
    return co, uv


def fill(mesh, ids, delta, good):
    """Movement for every one of ids: vertices the UV match missed take their neighbours' (split vertices count as one,
    so seams cannot open)."""
    co = np.array([v.co[:] for v in mesh.data.vertices])
    weld = np.unique(np.round(co, 6), axis=0, return_inverse=True)[1].reshape(-1)
    n = weld.max() + 1
    total, count = np.zeros((n, 3)), np.zeros(n)
    np.add.at(total, weld[ids[good]], delta[good])
    np.add.at(count, weld[ids[good]], 1)
    value, known = total / np.maximum(count, 1)[:, None], count > 0
    edges = weld[np.array([e.vertices[:] for e in mesh.data.edges])]
    edges = np.concatenate([edges, edges[:, ::-1]])
    while True:
        front = edges[known[edges[:, 0]] & ~known[edges[:, 1]]]
        if not len(front):
            return value[weld[ids]]
        total, count = np.zeros((n, 3)), np.zeros(n)
        np.add.at(total, front[:, 1], value[front[:, 0]])
        np.add.at(count, front[:, 1], 1)
        value[count > 0] = total[count > 0] / count[count > 0, None]
        known |= count > 0


def move(mesh, source, mask, label):
    """Moves mesh.vertices[mask] by the source surface's scream; returns neutral and screaming positions."""
    co, uv = arrays(mesh)
    ids = np.flatnonzero(mask)
    query = uv[ids] % 1.0
    # which way up the file's V runs: the one whose UV matches lie on the same anatomy
    trial = {}
    for flip in (False, True):
        q = query.copy()
        if flip:
            q[:, 1] = 1 - q[:, 1]
        sample = np.arange(0, len(q), max(1, len(q) // 1500))
        neutral = source.at(q[sample])[0]
        trial[flip] = (fit_scale(neutral, co[ids][sample])[1].mean(), q)
    flip = min(trial, key=lambda k: trial[k][0])
    # the two meshes sit at different heights: line their boxes up before positions are compared
    points = source.neutral.reshape(-1, 3)
    offset = (co[ids].min(0) + co[ids].max(0) - points.min(0) - points.max(0)) / 2
    neutral, delta, outside, tongue = source.at(trial[flip][1], co[ids] - offset)
    good = outside < 0.02
    top = good & (co[ids][:, 2] > co[ids][:, 2].max() - 0.26)       # the head: anatomy.py moved what hangs below it
    scale, residual = fit_scale(neutral[top], co[ids][top])
    mean_mm = residual.mean() * 1000
    print(f'TRANSFER {label}: {len(ids)} verts, V flipped {flip}, match {mean_mm:.1f} mm (other way '
          f'{trial[not flip][0] * 1000:.1f}), scale {scale:.3f}, {int((~good).sum())} outside')
    assert mean_mm < 8, f'{label}: UV match is not the same anatomy'
    posed = co.copy()
    posed[ids] += fill(mesh, ids, delta, good) * scale
    return co, posed, tongue


def sculptable(name, mesh, neutral, posed, colour, tongue=None):
    """A plain static copy: the given positions, flat materials (the tongue its own)."""
    out = bpy.data.meshes.new(name)
    out.from_pydata(posed.tolist(), [], [list(p.vertices) for p in mesh.data.polygons])
    out.polygons.foreach_set('use_smooth', [True] * len(out.polygons))
    uv = out.uv_layers.new(name='UVMap').data
    src = mesh.data.uv_layers[0].data
    for k, loop in enumerate(out.loops):
        uv[k].uv = src[k].uv
    mat = bpy.data.materials.get(colour[0]) or bpy.data.materials.new(colour[0])
    mat.diffuse_color = (*colour[1], 1)
    out.materials.append(mat)
    if tongue is not None:
        red = bpy.data.materials.get('tongue') or bpy.data.materials.new('tongue')
        red.diffuse_color = (0.12, 0.02, 0.02, 1)
        out.materials.append(red)
        for poly in out.polygons:
            poly.material_index = int(tongue[list(poly.vertices)].mean() > 0.5)
    o = bpy.data.objects.new(name, out)
    bpy.context.scene.collection.objects.link(o)
    o.color = (*colour[1], 1)
    return o


def keep_slots(mesh, slots):
    """A copy of mesh with only the faces of the named material slots."""
    copy = mesh.copy()
    copy.data = mesh.data.copy()
    bpy.context.scene.collection.objects.link(copy)
    wanted = [i for i, s in enumerate(copy.material_slots) if any(x in s.name for x in slots)]
    bm = bmesh.new()
    bm.from_mesh(copy.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in wanted], context='FACES')
    bm.to_mesh(copy.data)
    bm.free()
    assert len(copy.data.vertices), f'no faces in slots {slots}'
    return copy


bpy.ops.wm.read_factory_settings(use_empty=True)
head = load(SOURCE / f'{NAME}_Head.fbx')
skin = (0.30, 0.19, 0.13)
bone = (0.62, 0.55, 0.40)
dark = (0.03, 0.02, 0.015)
# head and headless body as MetaHuman assembles them; the movement is all on the head file (the rig's own UVs)
body = load(SOURCE / f'{NAME}_Body.fbx')
face = keep_slots(head, ('Head',))
neutral, posed, _ = move(face, UVSurface('head_lod1_mesh'), np.ones(len(face.data.vertices), bool), 'head')
# the neck seam: the head's open edge below the chin must not move, or it parts from the body
edges = {}
for p in face.data.polygons:
    for key in p.edge_keys:
        edges[key] = edges.get(key, 0) + 1
rim = [v for key, n in edges.items() if n == 1 for v in key if neutral[v, 2] < neutral[:, 2].min() + 0.11]
seam = np.linalg.norm(posed[rim] - neutral[rim], axis=1).max() * 1000
print(f'TRANSFER neck seam: {len(rim)} edge verts, most moved {seam:.2f} mm')
assert seam < 1.0, 'the scream pulls the head off the body'
parts = [('head', face, 'skin', skin, neutral, posed),
         ('body', body, 'skin', skin, arrays(body)[0], arrays(body)[0])]
piece = keep_slots(head, ('Teeth',))
neutral, posed, tongue = move(piece, UVSurface('teeth_lod1_mesh'), np.ones(len(piece.data.vertices), bool), 'teeth')
parts.append(('teeth', piece, 'teeth', bone, neutral, posed))
piece = keep_slots(head, ('Eyes',))
parts.append(('eyes', piece, 'eyes', dark, arrays(piece)[0], arrays(piece)[0]))

built = {'Scream': [], 'Closed': []}
for label, mesh, mat, colour, neutral, posed in parts:
    red = tongue if label == 'teeth' else None
    built['Closed'].append(sculptable(f'{NAME}_{label}_closed', mesh, neutral, neutral, (mat, colour), red))
    built['Scream'].append(sculptable(f'{NAME}_{label}_scream', mesh, neutral, posed, (mat, colour), red))
for o in [o for o in bpy.data.objects if not any(o in v for v in built.values())]:
    bpy.data.objects.remove(o)

OUT.mkdir(parents=True, exist_ok=True)
for state, objects in built.items():
    bpy.ops.object.select_all(action='DESELECT')
    copies = []
    for o in objects:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c)
        c.select_set(True)
        copies.append(c)
    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = f'SM_{NAME}_{state}'
    bm = bmesh.new()                            # head and body as one skin: no shading line where they meet
    bm.from_mesh(joined.data)
    skin_slot = [m.name for m in joined.data.materials].index('skin')
    bmesh.ops.remove_doubles(bm, verts=list({v for f in bm.faces if f.material_index == skin_slot for v in f.verts}),
                             dist=1e-4)
    bm.to_mesh(joined.data)
    bm.free()
    bpy.ops.export_scene.fbx(filepath=str(OUT / f'SM_{NAME}_{state}.fbx'), use_selection=True, object_types={'MESH'},
                             mesh_smooth_type='FACE', apply_scale_options='FBX_SCALE_UNITS')
    height = max(v.co.z for v in joined.data.vertices)
    print(f'TRANSFER wrote SM_{NAME}_{state}.fbx: {len(joined.data.vertices)} verts, top {height:.3f} m')
    bpy.data.objects.remove(joined)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f'{NAME}_stage0.blend'), compress=True)

if CHECK:   # working picture only: closed | scream, front and 3/4, head and shoulders
    scene = bpy.context.scene
    for column, (state, yaw) in enumerate([('Closed', 0), ('Scream', 0), ('Closed', 45), ('Scream', 45)]):
        root = bpy.data.objects.new(f'r{column}', None)
        scene.collection.objects.link(root)
        for o in built[state]:
            c = o.copy()
            c.parent = root
            c.location.z = -1.65
            scene.collection.objects.link(c)
        root.rotation_euler.z = math.radians(yaw)
        root.location.x = (column - 1.5) * 0.40
    for objects in built.values():
        for o in objects:
            o.hide_render = True
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.type, cam.data.ortho_scale = 'ORTHO', 1.6
    cam.location, cam.rotation_euler = Vector((0, -5, -0.04)), (math.radians(90), 0, 0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light, sh.color_type, sh.show_cavity, sh.show_shadows = 'STUDIO', 'MATERIAL', True, False
    scene.render.resolution_x, scene.render.resolution_y = 2000, 640
    scene.render.filepath = CHECK
    bpy.ops.render.render(write_still=True)
