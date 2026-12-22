"""Background Blender: the survivors' body shapes as one smooth field per sex (P258).

  SEX=F blender -b --factory-startup --python body_shapes.py [-- sheet]

Slim, Heavy and Broad are how far places on her_rig's / his_rig's skin move in the rest pose: every bone's stretch of the
body is widened or narrowed about the line of its joints, blended by the skin's own weights, more to the front at the belly
and hardly at all between the legs. Nothing moves at the neck (the head is a mesh of its own), the hands and the feet.
import_shapes.py gives the body and every garment these moves as morph targets (UMutableGraphLib::AddShapeMorphs), so
one garment follows any mix of them. Heights and joints stay: a taller survivor is scaled, as before.

Writes work/gated/P258_fit/shapes_<S>.json: names, points and deltas in Unreal's component space (cm). With `sheet` also
work/gated/P258_fit/diag/shapes_<S>.png: the body and the three garments fitted so far in each shape, for diagnosis; and it
counts the cloth vertices inside the skin in every shape.
"""
import json
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fitkit as fk  # noqa: E402
from items import ROOT  # noqa: E402

SEX = os.environ.get('SEX', 'F')
RIG = ROOT / ('models/dice/her_rig.blend' if SEX == 'F' else 'models/dice_male/his_rig.blend')
OUT = ROOT / 'work/gated/P258_fit'
SPACING = 0.024                     # m between the points of the field
# bone stretch: (from joint, to joint) and how much wider it gets in each shape, across (x) and front to back (y)
#            Slim           Heavy         Broad
TRUNK = {
    'hips':  ((-0.10, -0.12), (0.17, 0.18), (0.03, 0.03)),
    'waist': ((-0.16, -0.18), (0.33, 0.32), (0.06, 0.05)),
    'chest': ((-0.10, -0.12), (0.17, 0.17), (0.12, 0.12)),
    'top':   ((-0.06, -0.09), (0.08, 0.12), (0.12, 0.14)),
}
LIMBS = {
    ('upperarm', 'lowerarm'): (-0.20, 0.26, 0.26),
    ('lowerarm', 'hand'): (-0.13, 0.15, 0.14),
    ('thigh', 'calf'): (-0.17, 0.22, 0.09),
    ('calf', 'foot'): (-0.11, 0.13, 0.07),
}
BELLY = (0.0, 0.045, 0.0)           # m more to the front, over the belly
NAMES = ['BodySlim', 'BodyHeavy', 'BodyBroad']
log = lambda *a: print('SHAPES', *a, flush=True)  # noqa: E731

bpy.ops.wm.open_mainfile(filepath=str(RIG))
skin = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_skin'))
rig = bpy.data.objects['root']
J = {b.name: np.array(rig.matrix_world @ b.head_local) for b in rig.data.bones}
size = J['head'][2] / 1.53
V = np.array([skin.matrix_world @ v.co for v in skin.data.vertices])
T = np.array([t for p in skin.data.polygons for t in ([p.vertices[:3]] if len(p.vertices) == 3 else
                                                       [(p.vertices[0], p.vertices[1], p.vertices[2]), (p.vertices[0], p.vertices[2], p.vertices[3])])])
share = {}
for v in skin.data.vertices:
    for g in v.groups:
        share.setdefault(skin.vertex_groups[g.group].name, np.zeros(len(V)))[v.index] = g.weight


def held(*parts, side=''):
    """How much of each vertex the bones whose names begin with one of `parts` hold."""
    got = [w for n, w in share.items() if n.startswith(parts) and (not side or n.endswith(side) or side + '_' in n)]
    return np.clip(np.sum(got, 0), 0, 1) if got else np.zeros(len(V))


def about(a, b, P):
    """From the nearest place on the line of the joints a-b to P."""
    d = b - a
    u = np.clip((P - a) @ d / (d @ d), 0, 1)
    return P - (a + u[:, None] * d)


arm = {s: held('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'wrist', side=s) for s in ('_l', '_r')}
leg = {s: held('thigh', 'calf', 'foot', 'ball', 'bigtoe', 'indextoe', 'middletoe', 'ringtoe', 'littletoe', 'ankle', side=s) for s in ('_l', '_r')}
trunk = np.clip(1 - arm['_l'] - arm['_r'] - leg['_l'] - leg['_r'], 0, 1)
z = V[:, 2]
hip, waist, chest, top = J['thigh_l'][2], J['spine_02'][2], J['spine_04'][2], J['upperarm_l'][2]
levels = np.array([hip, waist, chest, top])
mid_y = np.interp(z, [hip, waist, chest, top], [J['pelvis'][1], J['spine_02'][1] - 0.01, J['spine_04'][1] - 0.02, J['spine_05'][1]])
off = np.stack([V[:, 0], V[:, 1] - mid_y, np.zeros(len(V))], 1)
belly = np.exp(-((z - (hip + 0.10 * size)) / (0.10 * size)) ** 2) * fk.smoothstep(0.02, 0.10, -off[:, 1]) * np.exp(-(V[:, 0] / (0.13 * size)) ** 2)
# Nothing at the head's seam: the head's mesh reaches down over the collarbones and keeps its shape (the slim chest and the
# polo on it sank behind it)
spot = np.unique((V / 2e-5).round().astype(np.int64), axis=0, return_inverse=True)[1].ravel()
sides, uses = np.unique(np.sort(np.concatenate([spot[T[:, [0, 1]]], spot[T[:, [1, 2]]], spot[T[:, [2, 0]]]]), 1), axis=0, return_counts=True)
seam = V[np.isin(spot, sides[uses == 1])]
seam = seam[seam[:, 2] > J['spine_04'][2]]
fade = fk.smoothstep(0.0, 0.09 * size, np.array([np.linalg.norm(seam - v, axis=1).min() for v in V]))
log(f'{len(seam)} vertices of the seam with the head, z {seam[:, 2].min():.2f}-{seam[:, 2].max():.2f} m')
fields = []
for k in range(3):
    kx = np.interp(z, levels, [TRUNK[n][k][0] for n in ('hips', 'waist', 'chest', 'top')])
    ky = np.interp(z, levels, [TRUNK[n][k][1] for n in ('hips', 'waist', 'chest', 'top')])
    D = trunk[:, None] * (off * np.stack([kx, ky, 0 * z], 1) + np.stack([0 * z, -BELLY[k] * belly, 0 * z], 1))
    for s, sg in (('_l', 1), ('_r', -1)):
        # where an arm or a leg starts it goes out with the shoulder or the hip it hangs on
        root = J['upperarm' + s]
        D += arm[s][:, None] * np.array([root[0] * TRUNK['top'][k][0] * 0.7, 0, 0])
        hipk = TRUNK['hips'][k]
        near = fk.smoothstep(J['calf_l'][2] + 0.12, hip, z)
        D += (leg[s] * near)[:, None] * off * np.array([hipk[0], hipk[1], 0]) * 0.5
        for (a, b), amounts in LIMBS.items():
            ends = J[b + s] - J[a + s]
            u = np.clip((V - J[a + s]) @ ends / (ends @ ends), 0, 1)
            own = held(a, side=s) if a != 'thigh' else held('thigh', side=s)
            taper = 1 - fk.smoothstep(0.72, 1.0, u) if b in ('hand', 'foot') else 1.0
            R = about(J[a + s], J[b + s], V)
            if a in ('thigh', 'calf') and amounts[k] > 0:
                inward = R[:, 0] * sg < 0
                R[inward, 0] *= 0.25                       # the legs grow outwards: inwards they would meet
            D += (own * taper)[:, None] * R * amounts[k]
    fields.append(D * fade[:, None])
D = np.stack(fields)
E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
near = np.maximum(np.bincount(E.ravel(), minlength=len(V)), 1)[:, None]
for _ in range(40):                                         # the bones' borders evened out
    D = np.stack([0.5 * d + 0.5 * np.stack([(np.bincount(E[:, 0], d[E[:, 1], c], len(V)) + np.bincount(E[:, 1], d[E[:, 0], c], len(V))) for c in range(3)], 1) / near for d in D])
D *= fk.smoothstep(0.0, 0.04 * size, np.array([np.linalg.norm(seam - v, axis=1).min() for v in V]))[None, :, None]

pick, left = [], np.full(len(V), np.inf)                    # points of the field: spread evenly over the skin
at = int(np.argmin(z))
while left.max() > SPACING:
    pick.append(at)
    left = np.minimum(left, np.linalg.norm(V - V[at], axis=1))
    at = int(np.argmax(left))
pick = np.array(pick)
ue = lambda X: np.stack([X[..., 0], -X[..., 1], X[..., 2]], -1) * 100  # noqa: E731
(OUT / f'shapes_{SEX}.json').write_text(json.dumps({'names': NAMES, 'points': ue(V[pick]).round(3).tolist(), 'deltas': ue(D[:, pick]).round(4).tolist()}))
log(f'{len(pick)} points; most moved', {n: round(float(np.linalg.norm(d, axis=1).max() * 1000)) for n, d in zip(NAMES, D)}, 'mm')


def carried(P, k):
    """What AddShapeMorphs gives vertices P for shape k."""
    out = np.empty_like(P)
    for i in range(0, len(P), 2000):
        d2 = ((P[i:i + 2000, None] - V[pick][None]) ** 2).sum(-1)
        n = d2.min(1, keepdims=True)
        w = np.exp(-(d2 - n) / (2 * np.maximum(0.025, 0.4 * np.sqrt(n)) ** 2))
        out[i:i + 2000] = w @ D[k][pick] / w.sum(1, keepdims=True)
    return out


def sizes(X):
    got = {}
    for n, h in (('chest', J['spine_04'][2] + 0.02), ('waist', waist), ('hips', hip - 0.03)):
        loops = fk.slice_loops(X, T[(trunk[T].min(1) > 0.5) | ((n == 'hips') & (z[T].max(1) < hip + 0.1))], np.array([0, 0, h]), np.array([0, 0, 1.0]))
        P = np.concatenate(loops)
        got[n] = f'{np.ptp(P[:, 0]) * 100:.0f}x{np.ptp(P[:, 1]) * 100:.0f}'
    return got


shapes = [('Own', V)] + [(n[4:], V + carried(V, k)) for k, n in enumerate(NAMES)]
for n, X in shapes:
    log(n, 'width x depth cm', sizes(X))

if 'sheet' in sys.argv:
    cloth = []
    for f in sorted(OUT.glob(f'*_{SEX}.blend')):
        item = f.stem[:-2]
        with bpy.data.libraries.load(str(f)) as (src, dst):
            dst.objects = [n for n in src.objects if n == f'{item}_{SEX}_LOD0']
        if dst.objects:
            o = dst.objects[0]
            X = np.array([v.co for v in o.data.vertices])
            cloth.append((item, X, np.array([(p.vertices[0], p.vertices[i], p.vertices[i + 1]) for p in o.data.polygons
                                             for i in range(1, len(p.vertices) - 1)])))
            line = []
            for k, (n, B) in enumerate(shapes):
                Y = X if k == 0 else X + carried(X, k - 1)
                bvh = BVHTree.FromPolygons([tuple(v) for v in B], [tuple(t) for t in T])
                sd = []
                for p in Y:
                    loc, nrm, _, d = bvh.find_nearest(Vector(p), 0.1)
                    sd.append(9.0 if loc is None else d if (Vector(p) - loc).dot(nrm) >= 0 else -d)
                sd = np.array(sd)
                line.append(f'{n} {(sd < -0.002).sum()} in, deepest {min(sd.min(), 0) * -1000:.0f} mm')
            log(item, '; '.join(line))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    def add(name, X, F, colour, x, y):
        me = bpy.data.meshes.new(name)
        me.from_pydata((X + [x, y, 0]).tolist(), [], F.tolist())
        me.shade_smooth()
        m = bpy.data.materials.new(name)
        m.diffuse_color = colour
        me.materials.append(m)
        scene.collection.objects.link(bpy.data.objects.new(name, me))

    rows = [('body', None, None)] + cloth
    for r, (item, X, F) in enumerate(rows):
        for k, (n, B) in enumerate(shapes):
            add(f'{item}{n}b', B, T, (0.55, 0.4, 0.32, 1), 1.35 * k + 0.0, 0)
            if X is not None:
                add(f'{item}{n}', X if k == 0 else X + carried(X, k - 1), F, (0.35, 0.35, 0.37, 1), 1.35 * k, 0)
        scene.render.engine = 'BLENDER_WORKBENCH'
        scene.display.shading.color_type = 'MATERIAL'
        scene.display.shading.light = 'STUDIO'
        scene.display.shading.show_cavity = True
        scene.render.resolution_x, scene.render.resolution_y = 2000, 620
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = 5.6
        scene.collection.objects.link(cam)
        a = np.radians(25)
        c = Vector((1.35 * 1.5, 0, 0.85))
        cam.location = c + Vector((np.sin(a) * 0, -6, 0))
        cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
        for o in scene.objects:
            if o.type == 'MESH':
                off_x = 1.35 * round(np.mean([v.co.x for v in o.data.vertices[:]]) / 1.35)
                o.matrix_world = Matrix.Translation((off_x, 0, 0)) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((-off_x, 0, 0))
        scene.camera = cam
        scene.render.filepath = str(OUT / f'diag/shapes_{SEX}_{item}.png')
        bpy.ops.render.render(write_still=True)
        for o in list(scene.objects):
            bpy.data.objects.remove(o)
        log(scene.render.filepath)
