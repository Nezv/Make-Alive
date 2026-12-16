"""Background Blender: a preset's body pulled onto real anatomy (P318).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P035_ZombieLook_WaveThree/anatomy.py -- [Lorenzo] [check.png]

Poses BodyParts3D's bones and muscles (anatomy_parts.py) onto the preset's joints, moves the skin to lie on them and
doubles the body's triangles. Writes work/gated/zombie_mh/lean/<name>_{Head,Body}.fbx for transfer.py and <name>_lean.blend
(rig and weights kept). Bone and muscle data: BodyParts3D, (c) The Database Center for Life Science, licensed under
CC Attribution 4.0 International.
"""
import json
import math
import re
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'work/gated/zombie_mh'
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
NAME = args[0] if args else 'Lorenzo'
CHECK = args[1] if len(args) > 1 else None
FORWARD, UP = np.array([0.0, -1.0, 0.0]), np.array([0.0, 0.0, 1.0])
GIRTH = 1.04                    # bone thickness, the preset over the donor
JAW = (1.525, 1.575)            # skin moves below the first height, not at all above the second (the face stays)

# how far the skin lies outside a part's surface, mm: fat goes, muscle stays (below zero only where a zombie runs hollow)
OFFSETS = [(r'intercostal', -4.0), (r'pectoralis', -3.0), (r'oblique|abdomin|transvers', -6.0),
           (r'gluteus', -4.0), (r'vastus|femoris|adductor|semi|sartorius|gracilis|pectineus|fasciae', -2.0)]
MUSCLE, BONE, CARTILAGE = 1.0, 2.5, 2.0
INSIDE = (r'pharyn|palat|gloss|lingu|aryten|thyro|crico|stylo|hyo|digastric|diaphragm|perine|coccyg|levator ani|sphincter|'
          r'psoas|iliacus|rotator|interspinal|intertransvers|longus c|obturator|gemellus|piriformis|quadratus femoris|'
          r'(inferior|superior|medial|lateral) rectus|(inferior|superior) oblique|palpebrae|innermost|internal intercostal|'
          r'cavernos|cremaster|detrusor|urethr|pubo')
SKULL = (r'frontal|parietal|occipital|temporal|sphenoid|ethmoid|maxilla|mandible|nasal|zygomatic|lacrimal|palatine|vomer|'
         r'concha')
ORDINAL = ['first', 'second', 'third', 'fourth', 'fifth']
DIGITS = ['thumb', 'index', 'middle', 'ring', 'pinky']


def unit(v):
    return v / np.linalg.norm(v)


def side(part):
    n = part['name']
    if re.search(r'\bleft\b', n):
        return 'l'
    if re.search(r'\bright\b', n):
        return 'r'
    return 'l' if part['v'][:, 0].mean() > 0 else 'r'


def bone_segment(part):
    n, s = part['name'], side(part)
    if 'humerus' in n:
        return f'upperarm_{s}'
    if re.search(r'^(left |right )?(radius|ulna)$', n):
        return f'forearm_{s}'
    if re.search(r'scaphoid|lunate|triquetral|pisiform|trapezium|trapezoid|capitate|hamate', n):
        return f'hand_{s}'
    m = re.search(r'(first|second|third|fourth|fifth) metacarpal', n)
    if m:
        return f'{DIGITS[ORDINAL.index(m[1])]}0_{s}'
    m = re.search(r'(proximal|middle|distal) phalanx of (?:left|right) (thumb|index|middle|ring|little) ?(finger)?$', n)
    if m:
        digit = 'pinky' if m[2] == 'little' else m[2]
        k = {'proximal': 1, 'middle': 2, 'distal': 3}[m[1]]
        return f'{digit}{2 if digit == "thumb" and k == 3 else k}_{s}'
    if 'femur' in n:
        return f'thigh_{s}'
    if re.search(r'tibia|fibula|patella', n):
        return f'calf_{s}'
    if re.search(r'calcaneus|talus|cuboid|navicular|cuneiform|metatarsal|toe', n):
        return f'foot_{s}'
    if 'clavicle' in n:
        return f'clavicle_{s}'
    if 'scapula' in n:
        return f'scapula_{s}'
    if re.search(SKULL, n):
        return 'skull'
    return 'torso'


def sphere_centre(p):
    a = np.column_stack([2 * p, np.ones(len(p))])
    return np.linalg.lstsq(a, (p ** 2).sum(1), rcond=None)[0][:3]


def donor_joints(parts):
    def bones(pattern, s):
        found = [p['v'] for p in parts if p['kind'] == 'bone' and re.search(pattern, p['name']) and side(p) == s]
        assert found, f'no bone {pattern} {s}'
        return np.concatenate(found)

    def low(v, depth):
        return v[v[:, 2] < v[:, 2].min() + depth].mean(0)

    def ball_end(v, top, width):
        v = v[v[:, 2] > v[:, 2].max() - top]
        return sphere_centre(v[np.abs(v[:, 0]) < np.abs(v[:, 0]).min() + width])

    j = {}
    for s in 'lr':
        femur, clavicle = bones(r'femur$', s), bones(r'clavicle$', s)
        j[f'hip_{s}'] = ball_end(femur, 0.06, 0.035)
        j[f'knee_{s}'] = low(femur, 0.03)
        j[f'ankle_{s}'] = low(bones(r'tibia$', s), 0.015)
        j[f'ball_{s}'] = np.mean([m[m[:, 1] < m[:, 1].min() + 0.012].mean(0) for m in
                                  [p['v'] for p in parts if 'metatarsal' in p['name'] and side(p) == s]], axis=0)
        j[f'shoulder_{s}'] = ball_end(bones(r'humerus$', s), 0.045, 0.035)
        j[f'elbow_{s}'] = low(bones(r'humerus$', s), 0.02)
        j[f'wrist_{s}'] = (low(bones(r'radius$', s), 0.012) + low(bones(r'ulna$', s), 0.012)) / 2
        j[f'mcp_{s}'] = low(bones(r'third metacarpal', s), 0.012)
        near = np.abs(clavicle[:, 0])
        j[f'sc_{s}'] = clavicle[near < near.min() + 0.015].mean(0)
        j[f'ac_{s}'] = clavicle[near > near.max() - 0.015].mean(0)
    for key, name in (('atlas', r'^atlas$'), ('t1', r'^first thoracic vertebra$')):
        j[key] = next(p['v'] for p in parts if re.search(name, p['name'])).mean(0)
    return j


def frame(axis, second):
    e1 = unit(axis)
    e2 = unit(second - e1 * (second @ e1))
    return np.column_stack([e1, e2, np.cross(e1, e2)])


def limb(p0, p1, second_s, q0, q1, second_t, twist_to=None):
    """Carries the donor's segment p0-p1 onto q0-q1, `second` fixing the roll. twist_to (donor direction, target
    direction) turns the far end further, as the forearm does between elbow and wrist."""
    fs, ft = frame(p1 - p0, second_s), frame(q1 - q0, second_t)
    k = np.linalg.norm(q1 - q0) / np.linalg.norm(p1 - p0)
    angle = 0.0
    if twist_to is not None:
        axis = ft[:, 0]
        have, want = (ft @ fs.T @ unit(twist_to[0]), unit(twist_to[1]))
        have, want = unit(have - axis * (have @ axis)), unit(want - axis * (want @ axis))
        angle = math.atan2(np.cross(have, want) @ axis, have @ want)

    def carry(v):
        local = (v - p0) @ fs
        t = np.clip(local[:, 0] / np.linalg.norm(p1 - p0), 0, 1)
        c, s = np.cos(angle * t), np.sin(angle * t)
        b, d = local[:, 1] * GIRTH, local[:, 2] * GIRTH
        return q0 + np.stack([local[:, 0] * k, b * c - d * s, b * s + d * c], 1) @ ft.T
    return carry


def midline(points, z, half=0.012):
    m = (np.abs(points[:, 0]) < 0.02) & (np.abs(points[:, 2] - z) < half)
    return (points[m, 1].min(), points[m, 1].max()) if m.any() else (np.nan, np.nan)


def torso_map(src, tgt, donor_skin, skin):
    """Heights through hips, shoulders, neck and atlas; width by the shoulders; depth by the chest, hung on the back."""
    zs = np.array([(src['hip_l'][2] + src['hip_r'][2]) / 2, (src['shoulder_l'][2] + src['shoulder_r'][2]) / 2,
                   src['t1'][2], src['atlas'][2]])
    zt = np.array([tgt['thigh_l'][2], tgt['upperarm_l'][2], tgt['neck_01'][2], tgt['head'][2]])

    def height(z):
        out = np.interp(z, zs, zt)
        out = np.where(z < zs[0], zt[0] + (z - zs[0]), out)
        return np.where(z > zs[-1], zt[-1] + (z - zs[-1]), out)

    wide = tgt['upperarm_l'][0] / src['shoulder_l'][0]
    levels = np.arange(zs[0] - 0.15, zs[-1] + 0.02, 0.02)
    back_s = np.array([midline(donor_skin, z)[1] for z in levels])
    back_t = np.array([midline(skin, z)[1] for z in height(levels)])
    deep = []
    for z in zs[1] - np.array([0.14, 0.11, 0.08]):
        (f0, b0), (f1, b1) = midline(donor_skin, z), midline(skin, float(height(z)))
        deep.append((b1 - f1) / (b0 - f0))
    deep = float(np.mean(deep))
    for curve in (back_s, back_t):
        ok = ~np.isnan(curve)
        curve[:] = np.interp(levels, levels[ok], curve[ok])
    kernel = np.ones(5) / 5
    back_s, back_t = (np.convolve(np.pad(c, 2, 'edge'), kernel, 'valid') for c in (back_s, back_t))
    print(f'ANATOMY torso: width x{wide:.2f}, depth x{deep:.2f}')

    def carry(v):
        below = np.interp(v[:, 2], levels, back_s) - v[:, 1]
        return np.stack([v[:, 0] * wide, np.interp(v[:, 2], levels, back_t) - below * deep, height(v[:, 2])], 1)
    return carry


def segment_maps(parts, src, tgt, donor_skin, skin):
    torso = torso_map(src, tgt, donor_skin, skin)
    maps = {'torso': torso, 'skull': lambda v: tgt['head'] + (v - src['atlas']) * GIRTH}
    for s in 'lr':
        x = 1.0 if s == 'l' else -1.0
        upper = unit(tgt[f'lowerarm_{s}'] - tgt[f'upperarm_{s}'])
        fore = unit(tgt[f'hand_{s}'] - tgt[f'lowerarm_{s}'])
        thumb = tgt[f'thumb_01_{s}'] - tgt[f'hand_{s}']
        outward = np.array([x, 0.0, 0.0])
        maps[f'upperarm_{s}'] = limb(src[f'shoulder_{s}'], src[f'elbow_{s}'], FORWARD,
                                     tgt[f'upperarm_{s}'], tgt[f'lowerarm_{s}'], fore)
        maps[f'forearm_{s}'] = limb(src[f'elbow_{s}'], src[f'wrist_{s}'], FORWARD, tgt[f'lowerarm_{s}'], tgt[f'hand_{s}'],
                                    fore * (fore @ upper) - upper, twist_to=(outward, thumb))
        maps[f'hand_{s}'] = limb(src[f'wrist_{s}'], src[f'mcp_{s}'], outward,
                                 tgt[f'hand_{s}'], tgt[f'middle_01_{s}'], thumb)
        for digit in DIGITS:
            if digit == 'thumb':
                chain = [tgt[f'thumb_0{k}_{s}'] for k in (1, 2, 3)]
            else:
                chain = [tgt[f'{digit}_metacarpal_{s}']] + [tgt[f'{digit}_0{k}_{s}'] for k in (1, 2, 3)]
            chain.append(chain[-1] + (chain[-1] - chain[-2]) * 0.85)
            for k, (q0, q1) in enumerate(zip(chain, chain[1:])):
                bone = [p for p in parts if p['kind'] == 'bone' and bone_segment(p) == f'{digit}{k}_{s}']
                if not bone:
                    continue
                v = bone[0]['v']
                axis = np.linalg.svd(v - v.mean(0))[2][0]
                along = (v - v.mean(0)) @ axis
                ends = [v[along < along.min() + 0.004].mean(0), v[along > along.max() - 0.004].mean(0)]
                ends.sort(key=lambda e: np.linalg.norm(e - src[f'wrist_{s}']))
                maps[f'{digit}{k}_{s}'] = limb(ends[0], ends[1], outward, q0, q1, thumb)
        maps[f'thigh_{s}'] = limb(src[f'hip_{s}'], src[f'knee_{s}'], FORWARD, tgt[f'thigh_{s}'], tgt[f'calf_{s}'], FORWARD)
        maps[f'calf_{s}'] = limb(src[f'knee_{s}'], src[f'ankle_{s}'], FORWARD, tgt[f'calf_{s}'], tgt[f'foot_{s}'], FORWARD)
        maps[f'foot_{s}'] = limb(src[f'ankle_{s}'], src[f'ball_{s}'], UP, tgt[f'foot_{s}'], tgt[f'ball_{s}'], UP)
        shift = tgt[f'upperarm_{s}'] - torso(src[f'shoulder_{s}'][None])[0]
        inner, outer = abs(src[f'sc_{s}'][0]), abs(src[f'ac_{s}'][0])
        maps[f'clavicle_{s}'] = lambda v, d=shift, a=inner, b=outer: torso(v) + np.clip(
            (np.abs(v[:, 0]) - a) / (b - a), 0, 1)[:, None] * d
        maps[f'scapula_{s}'] = lambda v, d=shift: torso(v) + 0.8 * d
    return maps


def pose_anatomy(parts, maps):
    """Every part in the preset's pose: a bone with its segment, a muscle shared between the bones it is attached to."""
    trees = {}
    for p in parts:
        if p['kind'] == 'bone':
            p['seg'] = bone_segment(p)
            trees.setdefault(p['seg'], []).extend(p['v'][::2])
    for key, points in trees.items():
        tree = KDTree(len(points))
        for i, v in enumerate(points):
            tree.insert(v, i)
        tree.balance()
        trees[key] = tree
    used = []
    for p in parts:
        if p['kind'] == 'bone':
            p['posed'] = maps[p['seg']](p['v'])
        elif p['kind'] == 'cartilage':
            p['seg'] = 'skull' if 'nasal' in p['name'] or 'alar' in p['name'] else 'torso'
            p['posed'] = maps[p['seg']](p['v'])
        elif p['kind'] == 'muscle' and not re.search(INSIDE, p['name']):
            v = p['v']
            sample = v[::max(1, len(v) // 1500)]
            near = {k: np.array([t.find(q)[2] for q in sample]) for k, t in trees.items()
                    if side(p) == k[-1] or k in ('torso', 'skull')}
            joined = [k for k, d in near.items() if (d < 0.008).sum() >= max(3, len(sample) // 100)]
            joined = joined or [min(near, key=lambda k: np.median(near[k]))]
            d = np.stack([[trees[k].find(q)[2] for q in v] for k in joined])
            w = (d + 0.005) ** -4
            w /= w.sum(0)
            p['posed'] = sum(w[i][:, None] * maps[k](v) for i, k in enumerate(joined))
            p['seg'] = joined[int(w.sum(1).argmax())]
        else:
            continue
        used.append(p)
    return used


def latissimus(used, tgt, s):
    """BodyParts3D has no latissimus dorsi, so it is drawn: from the lower spine and hip crest to the upper humerus, held
    outside what lies under it."""
    x = 1.0 if s == 'l' else -1.0
    spine = [p['posed'] for name in ('seventh thoracic', 'eleventh thoracic', 'third lumbar')
             for p in used if p['kind'] == 'bone' and p['name'] == f'{name} vertebra']
    hip = np.concatenate([p['posed'] for p in used if p['kind'] == 'bone' and 'hip bone' in p['name'] and side(p) == s])
    crest = hip[(hip[:, 2] > hip[:, 2].max() - 0.03) & (np.abs(hip[:, 0]) > 0.055)]
    origin = [v[v[:, 1].argmax()] for v in spine] + [crest[crest[:, 1].argmax()]]
    under, _, _ = target_tree(used, {'torso', f'scapula_{s}'})
    ribs = np.concatenate([p['posed'] for p in used if p['kind'] == 'bone' and p['name'].endswith(' rib')])
    centre = (ribs[:, 1].min() + ribs[:, 1].max()) / 2
    arm = tgt[f'lowerarm_{s}'] - tgt[f'upperarm_{s}']
    nu, nv = 25, 25
    grid = np.zeros((nu, nv, 3))
    for i, u in enumerate(np.linspace(0, 1, nu)):
        start = np.array([np.interp(u, np.linspace(0, 1, len(origin)), [o[k] for o in origin]) for k in range(3)])
        end = tgt[f'upperarm_{s}'] + arm * (0.23 - 0.10 * u) + np.array([-0.006 * x, -0.006, 0])
        flank = np.array([x * (0.135 - 0.02 * u), centre + 0.045, end[2] - 0.08 - 0.20 * u])
        for j, v in enumerate(np.linspace(0, 1, nv)):
            q = (1 - v) ** 2 * start + 2 * v * (1 - v) * flank + v ** 2 * end
            axis = np.array([0.0, centre, q[2]])
            radius = np.linalg.norm(q - axis)
            out = (q - axis) / radius
            hit = under.ray_cast(Vector(axis + out * 0.4), Vector(-out), 0.4)
            if hit[0] is not None:
                held = min(1.0, (1 - v) / 0.25)
                radius += max(0.0, 0.4 - hit[3] + 0.004 - radius) * held
            grid[i, j] = axis + out * radius
    tris = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a, b, c, d = i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1
            tris += [(a, b, c), (a, c, d)]
    return {'kind': 'muscle', 'name': f'{s} latissimus dorsi', 'seg': 'torso', 'posed': grid.reshape(-1, 3),
            't': np.array(tris)}


def offset_of(p):
    if p['kind'] == 'bone':
        return (7.0 if 'hip bone' in p['name'] else BONE) / 1000     # the crest stands out as a shelf otherwise
    if p['kind'] == 'cartilage':
        return CARTILAGE / 1000
    return next((o for pattern, o in OFFSETS if re.search(pattern, p['name'])), MUSCLE) / 1000


def target_tree(used, segments):
    verts, tris, offsets, ids, at = [], [], [], [], 0
    for number, p in enumerate(used):
        if p['seg'] in segments:
            verts.append(p['posed'])
            tris.append(p['t'] + at)
            offsets.append(np.full(len(p['t']), offset_of(p)))
            ids.append(np.full(len(p['t']), number))
            at += len(p['posed'])
    tris = np.concatenate(tris)
    return (BVHTree.FromPolygons(np.concatenate(verts).tolist(), tris.tolist()), np.concatenate(offsets),
            np.concatenate(ids))


def reach(group):
    """The anatomy a region of skin may lie on."""
    if group == 'torso':
        return {'torso', 'skull'} | {f'{k}_{s}' for k in ('clavicle', 'scapula', 'upperarm') for s in 'lr'}
    kind, s = group.rsplit('_', 1)
    digits = {f'{d}{k}' for d in DIGITS for k in range(4)}
    names = {'upperarm': {'upperarm', 'forearm', 'clavicle', 'scapula'}, 'forearm': {'forearm', 'upperarm', 'hand'},
             'hand': {'hand', 'forearm'} | digits, 'thigh': {'thigh', 'calf'}, 'calf': {'calf', 'thigh', 'foot'},
             'foot': {'foot', 'calf'}}[kind]
    out = {f'{k}_{s}' for k in names}
    if kind == 'thigh':
        out.add('torso')
    return out


def skin_group(bone):
    s = bone.rsplit('_', 1)[-1]
    s = s if s in ('l', 'r') else ('l' if '_l_' in bone or bone.endswith('_l') else 'r')
    for pattern, group in ((r'upperarm', 'upperarm'), (r'lowerarm|wrist', 'forearm'),
                           (r'hand|thumb|index|middle|ring|pinky', 'hand'), (r'thigh', 'thigh'), (r'calf', 'calf'),
                           (r'foot|ball|bigtoe|indextoe|middletoe|ringtoe|littletoe', 'foot')):
        if re.match(pattern, bone):
            return f'{group}_{s}'
    return 'torso'


def vertex_groups(obj):
    """Per vertex: the body region that weighs most, and how much the head and face, and the fingers and toes, hold
    it."""
    names = [g.name for g in obj.vertex_groups]
    region = [skin_group(n) for n in names]
    face = [n == 'head' or n.startswith('FACIAL') for n in names]
    digit = [bool(re.match(r'thumb_0[23]|(index|middle|ring|pinky)_0\d|\w*toe', n)) for n in names]
    groups, held, fingers = [], np.zeros(len(obj.data.vertices)), np.zeros(len(obj.data.vertices))
    for i, v in enumerate(obj.data.vertices):
        total = {}
        for g in v.groups:
            total[region[g.group]] = total.get(region[g.group], 0) + g.weight
            if face[g.group]:
                held[i] += g.weight
            if digit[g.group]:
                fingers[i] += g.weight
        groups.append(max(total, key=total.get) if total else 'torso')
    return groups, held, fingers


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    mesh = next(o for o in new if o.type == 'MESH')
    arm = next(o for o in new if o.type == 'ARMATURE')
    world = mesh.matrix_world.copy()
    mesh.parent = None
    for m in list(mesh.modifiers):
        mesh.modifiers.remove(m)
    mesh.data.transform(world)
    mesh.matrix_world.identity()
    return mesh, arm


def coords(mesh):
    return np.array([v.co[:] for v in mesh.data.vertices])


def skin_faces(mesh):
    """Indices of the faces that are skin: all of the body, the Head slot of the head."""
    slots = [s.name for s in mesh.material_slots]
    return [p.index for p in mesh.data.polygons if len(slots) == 1 or 'Head' in slots[p.material_index]]


def triangles(mesh, faces):
    return sum(len(mesh.data.polygons[i].vertices) - 2 for i in faces)


def subdivide(mesh, chosen):
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    bm.faces.ensure_lookup_table()
    edges = list({e for i in chosen for e in bm.faces[i].edges})
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
    bm.to_mesh(mesh.data)
    bm.free()


def double(meshes):
    """Splits faces in four, regions in order of how much anatomy shows in them, until the body below the jaw holds twice
    its triangles."""
    info, before = [], 0
    for mesh in meshes:
        co, groups = coords(mesh), vertex_groups(mesh)[0]
        faces = [i for i in skin_faces(mesh) if co[list(mesh.data.polygons[i].vertices), 2].mean() < JAW[1]]
        by = {}
        for i in faces:
            ids = list(mesh.data.polygons[i].vertices)
            kind = max((groups[v] for v in ids), key=[groups[v] for v in ids].count).rsplit('_', 1)[0]
            by.setdefault(kind, []).append(i)
        info.append(by)
        before += triangles(mesh, faces)
    chosen, extra = [[] for _ in meshes], 0
    for kind in ('torso', 'upperarm', 'forearm', 'hand', 'thigh', 'calf', 'foot'):
        cost = sum(3 * triangles(m, by.get(kind, [])) for m, by in zip(meshes, info))
        if extra and abs(extra + cost - before) > abs(extra - before):
            continue
        extra += cost
        for k, by in enumerate(info):
            chosen[k] += by.get(kind, [])
    for mesh, faces in zip(meshes, chosen):
        subdivide(mesh, faces)
    after = 0
    for mesh in meshes:
        mesh.data.calc_loop_triangles()
        co = coords(mesh)
        after += triangles(mesh, [i for i in skin_faces(mesh)
                                  if co[list(mesh.data.polygons[i].vertices), 2].mean() < JAW[1]])
    print(f'ANATOMY triangles below the jaw: {before} -> {after} (x{after / before:.2f})')


def weld(meshes):
    """The skin of all meshes as one surface: points (n, 3), triangles, and each mesh's vertex -> point (-1: not skin)."""
    points, lookup, tris, maps = [], {}, [], []
    for mesh in meshes:
        to = np.full(len(mesh.data.vertices), -1)
        for i in skin_faces(mesh):
            ids = []
            for v in mesh.data.polygons[i].vertices:
                if to[v] < 0:
                    co = mesh.data.vertices[v].co
                    key = tuple(int(round(c * 5000)) for c in co)
                    if key not in lookup:
                        lookup[key] = len(points)
                        points.append(co[:])
                    to[v] = lookup[key]
                ids.append(to[v])
            tris += [(ids[0], ids[k], ids[k + 1]) for k in range(1, len(ids) - 1)]
        maps.append(to)
    return np.array(points), np.array(tris), maps


class Surface:
    def __init__(self, points, tris):
        e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
        self.edges = np.concatenate([e, e[:, ::-1]])
        self.n = len(points)
        self.count = np.bincount(self.edges[:, 0], minlength=self.n)[:, None]
        face = np.cross(points[tris[:, 1]] - points[tris[:, 0]], points[tris[:, 2]] - points[tris[:, 0]])
        normals = np.zeros((self.n, 3))
        for k in range(3):
            np.add.at(normals, tris[:, k], face)
        self.normals = normals / np.maximum(np.linalg.norm(normals, axis=1), 1e-12)[:, None]

    def smooth(self, values, times):
        for _ in range(times):
            total = np.zeros_like(values)
            np.add.at(total, self.edges[:, 0], values[self.edges[:, 1]])
            values = 0.5 * values + 0.5 * total / np.maximum(self.count, 1)
        return values


def unfold(surface, points, tris, move):
    """Where the move turned a triangle over (armpits, between fingers), neighbours share their movement until it
    faces outward again."""
    def normals(p):
        n = np.cross(p[tris[:, 1]] - p[tris[:, 0]], p[tris[:, 2]] - p[tris[:, 0]])
        return n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]

    before = normals(points)
    for _ in range(80):
        bad = (before * normals(points - move)).sum(1) < 0.25
        if not bad.any():
            break
        mark = np.zeros(len(points))
        mark[tris[bad].ravel()] = 1
        mark = surface.smooth(mark[:, None], 3)[:, 0] > 0.02
        for _ in range(4):
            move = np.where(mark[:, None], surface.smooth(move, 1), move)
    print(f'ANATOMY triangles still folded: {int(bad.sum())} of {len(tris)}')
    return move


def sink(points, tris, groups, held, fingers, joints, used):
    """The inward movement (m) of each skin point that lays the skin on the anatomy below it."""
    surface = Surface(points, tris)
    rays = surface.smooth(surface.normals, 12)
    rays /= np.linalg.norm(rays, axis=1)[:, None]
    trees = {}
    depth, known, out = np.zeros(len(points)), np.zeros(len(points), bool), 0.025
    x, y, z = points.T
    lies_on = np.full(len(points), -1)             # which part is under each skin point
    groin = (np.abs(x) < 0.08) & (z > 0.83) & (z < 0.975) & (y < 0)
    for i, (p, n, group) in enumerate(zip(points, rays, groups)):
        if groin[i]:
            continue
        if group not in trees:
            trees[group] = target_tree(used, reach(group))
        tree, offsets, ids = trees[group]
        hit = tree.ray_cast(Vector(p + n * out), Vector(-n), out + 0.065)
        if hit[0] is not None:
            depth[i] = np.clip(hit[3] - out - offsets[hit[2]], -0.014, 0.045)
            lies_on[i] = ids[hit[2]]
            known[i] = True
    missed = int((~known).sum())
    while not known.all():
        front = surface.edges[~known[surface.edges[:, 0]] & known[surface.edges[:, 1]]]
        if not len(front):
            break
        total, count = np.zeros(len(points)), np.zeros(len(points))
        np.add.at(total, front[:, 0], depth[front[:, 1]])
        np.add.at(count, front[:, 0], 1)
        depth[count > 0] = total[count > 0] / count[count > 0]
        known |= count > 0
    print(f'ANATOMY {len(points)} skin points, {missed} with nothing below (filled), median sink '
          f'{np.median(depth) * 1000:.1f} mm, 95% {np.percentile(depth, 95) * 1000:.1f} mm')

    ribs = np.concatenate([p['posed'] for p in used if p['kind'] == 'bone' and p['name'].endswith(' rib')])
    hips = np.concatenate([p['posed'] for p in used if p['kind'] == 'bone' and 'hip bone' in p['name']])
    low, high = hips[:, 2].max() - 0.04, ribs[:, 2].min() + 0.07
    bell = np.sin(math.pi * np.clip((z - low) / (high - low), 0, 1)) ** 2
    front = np.clip(-surface.normals[:, 1] * 1.6, 0, 1)
    belly = bell * np.clip(1 - (x / 0.13) ** 2, 0, 1) * front
    depth += 0.012 * belly

    # where skin folds or the donor's anatomy is thin, only the broad shape is kept
    def near(joint, radius, fade):
        d = np.minimum(*(np.linalg.norm(points - joints[f'{joint}_{s}'], axis=1) for s in 'lr'))
        return np.clip((radius - d) / fade, 0, 1)

    hollows = [joints[f'upperarm_{s}'] + np.array([-0.025 if s == 'l' else 0.025, 0, -0.085]) for s in 'lr']
    armpit = np.clip((0.085 - np.minimum(*(np.linalg.norm(points - h, axis=1) for h in hollows))) / 0.035, 0, 1)
    creases = 0.5 * np.maximum(near('lowerarm', 0.06, 0.03), near('hand', 0.06, 0.03))
    seat = ((np.abs(x) < 0.09) & (y > 0) & (z > 0.78) & (z < 1.03)).astype(float)
    # bone ends and crest edges would stand out as knobs and ledges
    shoulder_top = near('upperarm', 0.12, 0.04) * np.clip((z - joints['upperarm_l'][2] + 0.01) / 0.02, 0, 1)
    crest = np.clip((0.04 - np.abs(z - hips[:, 2].max() + 0.02)) / 0.02, 0, 1) * (np.abs(x) > 0.07)
    calm = np.maximum.reduce([armpit, np.clip(belly * 1.2, 0, 1), seat, creases, 0.7 * shoulder_top, 0.7 * crest])
    calm = surface.smooth(calm[:, None], 8)[:, 0]
    fine, broad = surface.smooth(depth[:, None], 3)[:, 0], surface.smooth(depth[:, None], 60)[:, 0]
    # each muscle reads on its own: what stands out stands out more, and a furrow runs where one meets the next
    relief = np.clip(fine - surface.smooth(fine[:, None], 30)[:, 0], -0.006, 0.006)
    a, b = surface.edges.T
    border = np.zeros(len(points))
    border[a[(lies_on[a] >= 0) & (lies_on[b] >= 0) & (lies_on[a] != lies_on[b])]] = 1
    furrow = np.clip(surface.smooth(border[:, None], 3)[:, 0] * 1.6, 0, 1)
    detail = np.where([g.startswith(('forearm', 'hand')) for g in groups], 0.3, 1.0)    # thin tendons turn to noise
    depth = fine + (0.7 * relief + 0.0025 * furrow) * detail * (1 - calm) + (broad - fine) * calm
    depth = np.where(shoulder_top > 0, np.maximum(depth, -0.014 + 0.012 * shoulder_top), depth)
    depth = np.where(armpit > 0, np.minimum(depth, 0.045 - 0.025 * armpit), depth)

    strength = np.clip((JAW[1] - z) / (JAW[1] - JAW[0]), 0, 1) * np.clip(1 - held * 1.5, 0, 1)
    hand = np.array([g.startswith('hand') for g in groups])
    foot = np.array([g.startswith('foot') for g in groups])
    depth = np.where(hand | foot, np.clip(depth, -0.002, 0.007), depth)
    strength *= np.where(foot, 0.5, 1.0) * np.clip(1 - fingers * 1.6, 0, 1)
    strength = surface.smooth(strength[:, None], 6)[:, 0]
    strength[z > JAW[1]] = 0
    move = surface.smooth(rays * (depth * strength)[:, None], 2)
    move[z > JAW[1]] = 0

    moved = points - move                          # the groin goes flat, as under cloth
    flat = surface.smooth(groin.astype(float)[:, None], 6) > 0.05
    for _ in range(250):
        moved = np.where(flat, surface.smooth(moved, 1), moved)
    return unfold(surface, points, tris, points - moved)


def render(path, objects, colour):
    """Working picture only: front, three quarters, side, back."""
    scene = bpy.context.scene
    hidden = {o: o.hide_render for o in scene.collection.objects}
    for o in hidden:
        o.hide_render = True
    made = []
    for column, yaw in enumerate([0, 40, 90, 180]):
        root = bpy.data.objects.new(f'view{column}', None)
        scene.collection.objects.link(root)
        root.location.x, root.rotation_euler.z = (column - 1.5) * 0.85, math.radians(yaw)
        made.append(root)
        for o in objects:
            c = o.copy()
            c.parent, c.hide_render, c.color = root, False, (*colour, 1)
            scene.collection.objects.link(c)
            made.append(c)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.type, cam.data.ortho_scale = 'ORTHO', 3.5
    cam.location, cam.rotation_euler = Vector((0, -6, 0.93)), (math.radians(90), 0, 0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light, sh.color_type, sh.show_cavity, sh.cavity_type = 'STUDIO', 'OBJECT', True, 'BOTH'
    scene.render.resolution_x, scene.render.resolution_y = 2400, 1320
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in made + [cam]:
        bpy.data.objects.remove(o)
    for o, was in hidden.items():
        o.hide_render = was


def main():
    data = np.load(WORK / 'anatomy/parts.npz')
    index = json.loads((WORK / 'anatomy/parts.json').read_text(encoding='utf-8'))
    parts = [dict(p, v=data[p['id'] + '/v'].astype(float) / 1000, t=data[p['id'] + '/t'])
             for p in index if p['kind'] != 'tooth']
    donor_skin = next(p['v'] for p in parts if p['kind'] == 'skin')

    bpy.ops.wm.read_factory_settings(use_empty=True)
    body, arm = load(WORK / f'raw/{NAME}_Body.fbx')
    head, head_arm = load(WORK / f'raw/{NAME}_Head.fbx')
    tgt = {b.name: np.array(arm.matrix_world @ b.head_local) for b in arm.data.bones}

    double([head, body])
    points, tris, maps = weld([head, body])
    groups, held, fingers = [None] * len(points), np.zeros(len(points)), np.zeros(len(points))
    for mesh, to in zip((head, body), maps):
        g, h, f = vertex_groups(mesh)
        for v, i in enumerate(to):
            if i >= 0:
                groups[i], held[i], fingers[i] = g[v], h[v], f[v]
    seam = len(set(maps[0][maps[0] >= 0]) & set(maps[1][maps[1] >= 0]))
    print(f'ANATOMY seam: {seam} points shared by head and body')
    assert seam > 100, 'head and body do not meet'

    src = donor_joints(parts)
    used = pose_anatomy(parts, segment_maps(parts, src, tgt, donor_skin, points))
    used += [latissimus(used, tgt, s) for s in 'lr']
    print(f'ANATOMY posed {len(used)} parts')
    move = sink(points, tris, groups, held, fingers, tgt, used)
    for mesh, to in zip((head, body), maps):
        for v, i in enumerate(to):
            if i >= 0:
                mesh.data.vertices[v].co -= Vector(move[i])
        mesh.data.update()

    anatomy = []
    for kind in ('bone', 'muscle'):
        chosen = [p for p in used if p['kind'] == kind]
        verts, faces, at = [], [], 0
        for p in chosen:
            verts.append(p['posed'])
            faces += (p['t'] + at).tolist()
            at += len(p['posed'])
        me = bpy.data.meshes.new(f'anatomy_{kind}')
        me.from_pydata(np.concatenate(verts).tolist(), [], faces)
        o = bpy.data.objects.new(f'anatomy_{kind}', me)
        bpy.context.scene.collection.objects.link(o)
        anatomy.append(o)

    head.name, body.name = f'{NAME}_head', f'{NAME}_body'
    if CHECK:
        render(CHECK, [head, body], (0.6, 0.48, 0.38))
        render(CHECK.replace('.png', '_bones.png'), [anatomy[0]], (0.85, 0.8, 0.65))
        render(CHECK.replace('.png', '_muscles.png'), anatomy, (0.55, 0.2, 0.18))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / f'{NAME}_lean.blend'), compress=True)
    (WORK / 'lean').mkdir(exist_ok=True)
    for mesh, part in ((head, 'Head'), (body, 'Body')):
        bpy.ops.object.select_all(action='DESELECT')
        mesh.select_set(True)
        bpy.context.view_layer.objects.active = mesh
        bpy.ops.export_scene.fbx(filepath=str(WORK / f'lean/{NAME}_{part}.fbx'), use_selection=True, object_types={'MESH'},
                                 mesh_smooth_type='FACE', apply_scale_options='FBX_SCALE_UNITS')
        print(f'ANATOMY wrote lean/{NAME}_{part}.fbx')


main()
