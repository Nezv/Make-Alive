"""The standard survivors, wave two (S063), inside Blender:
    blender -b --factory-startup --python tools/body_head/build.py -- <manny.fbx> <out folder> [male female] [0 1 2]

Same outputs as the game's rig.py: SK_<sex>_body_L<n>.fbx and SK_<sex>_head_L<n>.fbx for the three detail levels
(level 1 is the game's), <sex>.blend (level 1) and <sex>_L<n>.blend; head and body two models on the mannequin's
bones. What differs from wave one:
  - one neck surface: body and head are cut, lofted into one skin, weighted and shaded as one, and only then split
    along a ring both models hold exactly (positions, normals, weights);
  - the head sits lower (the references' neck length), at the face file's own size;
  - the neck and head are bound leaning back by what Unreal's walk leans them forward;
  - each level has its own ring, shared by that level's head and body.
The face files and the bodies are only read.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GAME = os.path.join(ROOT, ".worktrees", "game")
GAME = GAME if os.path.isdir(GAME) else ROOT
args = sys.argv[sys.argv.index("--") + 1:]
MANNY, OUT = args[:2]
SEXES = [a for a in args[2:] if a in ("male", "female")] or ["male", "female"]
# Detail level -> (body triangles at most, the face's subdivision, triangles an eye is cut to or None, loft points
# around, loft steps, how many times level 1's smoothing passes: finer meshes need more to reach as far). The head is
# never simplified. The female body file only holds about 17,000, so her levels 1 and 2 share its points.
LEVELS = {0: (8000, 0, 320, 56, 4, 0.3), 1: (30000, 1, None, 96, 6, 1.0), 2: (120000, 2, None, 160, 9, 3.2)}
ASKED = [int(a) for a in args[2:] if a.isdigit()] or list(LEVELS)
os.makedirs(OUT, exist_ok=True)

# Everything hair, beards, hats and clothes need to know about where the head went. Metres, the standing bodies'
# space (+x their left, -y their front).
NECK = {
    # head_at: face file -> body. scale: of the head. cut planes: (z at y=0, rise per metre back, rise per x^2)
    "male": {"head_at": (0.0, 0.012, 0.102), "scale": 1.0, "head_cut": (0.0, 0.0), "body_cut": (1.502, 0.36, 4.8),
             "body_xmax": 0.12, "ring": 0.34},
    "female": {"head_at": (0.0, 0.008, 0.019), "scale": 1.0, "head_cut": (0.0, 0.0), "body_cut": (1.398, 0.22, 5.0),
               "body_xmax": 0.10, "ring": 0.34},
}
# The head's cut, in the face file: its front and back points (y, z), under the chin and below the skull.
HEAD_CUT = {"male": ((-0.062, 1.416), (0.045, 1.458)), "female": ((-0.058, 1.392), (0.040, 1.432))}
# How far Unreal's walk pitches these bones forward from the mannequin's rest (degrees, the cycle's mean; lean.py).
LEAN = {"neck_01": 11.5, "neck_02": 11.5, "head": 14.0}

# Joints measured on each body as it stands (from wave one). Left side; the right mirrors it.
JOINTS = {
    "male": {
        "pelvis": (0, 0.005, 0.915), "spine_01": (0, 0.005, 0.97), "spine_02": (0, 0.0, 1.045),
        "spine_03": (0, -0.005, 1.12), "spine_04": (0, 0.0, 1.21), "spine_05": (0, 0.025, 1.36),
        "neck_01": (0, 0.025, 1.49), "neck_02": (0, 0.017, 1.545), "head": (0, 0.008, 1.595),
        "clavicle": (0.016, 0.0, 1.43), "upperarm": (0.188, 0.028, 1.385), "lowerarm": (0.234, 0.050, 1.16),
        "hand": (0.262, 0.012, 0.975),
        "thigh": (0.095, 0.005, 0.89), "calf": (0.108, 0.012, 0.50), "foot": (0.118, 0.042, 0.095),
        "ball": (0.138, -0.085, 0.025),
    },
    "female": {
        "pelvis": (0, -0.018, 0.99), "spine_01": (0, -0.025, 1.04), "spine_02": (0, -0.040, 1.095),
        "spine_03": (0, -0.045, 1.15), "spine_04": (0, -0.040, 1.215), "spine_05": (0, -0.010, 1.31),
        "neck_01": (0, 0.0, 1.395), "neck_02": (0, -0.004, 1.438), "head": (0, -0.012, 1.469),
        "clavicle": (0.014, -0.02, 1.37), "upperarm": (0.130, 0.008, 1.345), "lowerarm": (0.194, 0.010, 1.14),
        "hand": (0.220, -0.008, 0.945),
        "thigh": (0.082, -0.018, 0.965), "calf": (0.074, -0.012, 0.545), "foot": (0.066, 0.004, 0.09),
        "ball": (0.075, -0.085, 0.022),
    },
}
AIM = {"upperarm": "lowerarm", "lowerarm": "hand", "thigh": "calf", "calf": "foot"}  # limbs that change stance
DEFORM = ["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head"] + [
    f"{n}_{s}" for s in "lr" for n in ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball")]
COLOURS = {"skin": (0.36, 0.30, 0.26), "lips": (0.33, 0.20, 0.18), "eye": (0.55, 0.53, 0.50), "iris": (0.05, 0.035, 0.025)}


def side_of(name):
    return (name[:-2], name[-1]) if name[-2:] in ("_l", "_r") else (name, "")


def joint(sex, name):
    stem, side = side_of(name)
    p = JOINTS[sex].get(stem)
    return None if p is None else Vector((-p[0] if side == "r" else p[0], p[1], p[2]))


def only(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def material(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*COLOURS[name], 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
    m.diffuse_color = (*COLOURS[name], 1)
    return m


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- the two parts, cut

def load_body(sex, cap):
    bpy.ops.import_scene.gltf(filepath=f"{ROOT}/library/gated/S029/standard_pair/{sex}_smooth.glb")
    obj = bpy.context.selected_objects[0]
    only([obj])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(obj.data)
    bm.free()
    if obj.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    have = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if have > cap:
        m = obj.modifiers.new("d", "DECIMATE")
        m.ratio = cap / have
        m.use_symmetry, m.symmetry_axis = True, "X"
        bpy.ops.object.modifier_apply(modifier=m.name)
    return obj.data


def face_file(sex):
    for p in (f"{GAME}/models/standard_face/baseline/{sex}_face.blend",
              f"{ROOT}/models/standard_face/{sex}_face.blend"):
        if os.path.exists(p):
            return p
    raise SystemExit(f"no face file for {sex}")


def load_head(sex, level, eye_tris):
    """The face at one subdivision level with its sliders, and its two eyes (in the file's own space)."""
    with bpy.data.libraries.load(face_file(sex)) as (src, dst):
        dst.objects = [f"face_{sex}_standard", f"face_{sex}_eye.L", f"face_{sex}_eye.R"]
    head, *eyes = dst.objects
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    for m in head.modifiers:
        m.levels = level
    keys = head.data.shape_keys.key_blocks if head.data.shape_keys else []

    def evaluated():
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        return bpy.data.meshes.new_from_object(head.evaluated_get(graph))

    for k in keys[1:]:
        k.value = 0.0
    base = evaluated()
    sliders = {}
    for k in keys[1:]:
        k.value = 1.0
        me = evaluated()
        sliders[k.name] = np.array([v.co for v in me.vertices])
        k.value = 0.0
        bpy.data.meshes.remove(me)
    balls = []
    for eye in eyes:
        if eye_tris:
            have = sum(len(p.vertices) - 2 for p in eye.data.polygons)
            eye.modifiers.new("d", "DECIMATE").ratio = min(1.0, eye_tris / have)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(eye.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me.transform(eye.matrix_world)
        co = np.array([v.co for v in me.vertices])
        faces = [list(p.vertices) for p in me.polygons]
        centre = co.mean(0)
        mats = []
        for p in me.polygons:
            d = np.array(p.center) - centre
            mats.append("iris" if d[1] / np.linalg.norm(d) < -0.88 else "eye")
        balls.append((co, faces, mats))
    names = [m.name.lower() if m else "skin" for m in base.materials]
    mats = ["lips" if i < len(names) and ("lip" in names[i] or i == 1) else "skin"
            for i in (p.material_index for p in base.polygons)]
    for o in dst.objects:
        bpy.data.objects.remove(o)
    return base, sliders, mats, balls


def cut(mesh, surface, keep_above, select, extra=()):
    """Cuts the mesh along z = surface(x, y), keeping one side. Returns verts, faces, face index in the original, the
    ordered cut loop and the extra per-vertex fields (interpolated)."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    face_id = bm.faces.layers.int.new("id")
    for i, f in enumerate(bm.faces):
        f[face_id] = i
    layers = []
    for n, field in enumerate(extra):
        layer = bm.verts.layers.float_vector.new(f"x{n}")
        for i, v in enumerate(bm.verts):
            v[layer] = field[i]
        layers.append(layer)
    bm.verts.ensure_lookup_table()
    chosen = [f for f in bm.faces if select(f)]
    verts = {v for f in chosen for v in f.verts}
    for v in verts:  # flatten the cutting surface, cut with a plane, put it back
        v.co.z -= surface(v.co.x, v.co.y)
    geom = list(verts) + list({e for f in chosen for e in f.edges}) + chosen
    res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, 0), plane_no=(0, 0, 1), dist=1e-6)
    on_cut = {v for v in res["geom_cut"] if isinstance(v, bmesh.types.BMVert)}
    near = {f for f in res["geom"] if isinstance(f, bmesh.types.BMFace)}
    drop = [f for f in near if f.is_valid and (f.calc_center_median().z < 0) == keep_above]
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    touched = {v for f in near if f.is_valid for v in f.verts} | {v for v in on_cut if v.is_valid} | \
              {v for v in verts if v.is_valid}
    for v in touched:
        v.co.z += surface(v.co.x, v.co.y)
    # drop what the cut left unattached (only the largest piece stays)
    bm.verts.ensure_lookup_table()
    seen, pieces = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        stack, piece = [v], []
        seen.add(v)
        while stack:
            x = stack.pop()
            piece.append(x)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o not in seen:
                    seen.add(o)
                    stack.append(o)
        pieces.append(piece)
    pieces.sort(key=len, reverse=True)
    for piece in pieces[1:]:
        bmesh.ops.delete(bm, geom=piece, context="VERTS")
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    edges = [e for e in bm.edges if e.is_boundary and all(v in on_cut for v in e.verts)]
    link = {}
    for e in edges:
        a, b = e.verts
        link.setdefault(a, []).append(b)
        link.setdefault(b, []).append(a)
    loops, done = [], set()
    for start in link:
        if start in done:
            continue
        loop, prev, v = [], None, start
        while v is not None and v not in done:
            done.add(v)
            loop.append(v)
            nxt = [w for w in link[v] if w is not prev and w not in done]
            prev, v = v, (nxt[0] if nxt else None)
        loops.append(loop)
    loops.sort(key=len, reverse=True)
    if not loops or len(loops[0]) < 20 or any(len(link[v]) != 2 for v in loops[0]):
        raise SystemExit(f"the cut left no clean ring: {[len(x) for x in loops]}")
    if len(loops) > 1:
        print("BUILD warning: other open rings at the cut:", [len(x) for x in loops[1:]])
    loop = [v.index for v in loops[0]]
    # which way the surface runs on past the cut, at each ring point
    onward = []
    for v in loops[0]:
        back = Vector()
        for f in v.link_faces:
            back += f.calc_center_median() - v.co
        n = Vector()
        for f in v.link_faces:
            n += f.normal * f.calc_area()
        n.normalize()
        d = -back / max(1, len(v.link_faces))
        d -= n * d.dot(n)
        onward.append(d.normalized())
    co = np.array([v.co for v in bm.verts])
    faces = [[v.index for v in f.verts] for f in bm.faces]
    ids = [f[face_id] for f in bm.faces]
    fields = [np.array([v[layer] for v in bm.verts]) for layer in layers]
    bm.free()
    return co, faces, ids, loop, np.array(onward), fields


# ---------------------------------------------------------------- the loft

def angles(points, centre):
    return np.arctan2(points[:, 0] - centre[0], -(points[:, 1] - centre[1])) % (2 * math.pi)


def ordered(co, loop, onward, centre):
    """The ring running counter-clockwise from the throat, with its angles."""
    idx = np.array(loop)
    a = angles(co[idx], centre)
    turn = np.angle(np.exp(1j * np.diff(np.append(a, a[0])))).sum()
    if turn < 0:
        idx, onward, a = idx[::-1], onward[::-1], a[::-1]
    start = int(np.argmin(a))
    return np.roll(idx, -start), np.roll(onward, -start, 0), np.roll(a, -start)


def sample(a, values, at):
    order = np.argsort(a)
    a, values = a[order], values[order]
    a = np.concatenate([a[-1:] - 2 * math.pi, a, a[:1] + 2 * math.pi])
    values = np.concatenate([values[-1:], values, values[:1]])
    return np.stack([np.interp(at, a, values[:, k]) for k in range(3)], 1)


def zipper(ia, aa, ib, ab):
    """Triangles between two rings, each given as indices and rising angles."""
    na, nb = len(ia), len(ib)
    aa = np.append(aa, aa[0] + 2 * math.pi)
    ab = np.append(ab, ab[0] + 2 * math.pi)
    i = j = 0
    tris = []
    while i < na or j < nb:
        if j >= nb or (i < na and aa[i + 1] <= ab[j + 1]):
            tris.append([ia[i % na], ia[(i + 1) % na], ib[j % nb]])
            i += 1
        else:
            tris.append([ia[i % na], ib[(j + 1) % nb], ib[j % nb]])
            j += 1
    return tris


def vertex_normals(co, faces):
    n = np.zeros_like(co)
    for f in faces:
        p = co[f]
        fn = np.zeros(3)
        for k in range(len(f)):
            fn += np.cross(p[k], p[(k + 1) % len(f)])
        n[f] += fn
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def neighbours(count, faces):
    out = [set() for _ in range(count)]
    for f in faces:
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            out[a].add(b)
            out[b].add(a)
    return [list(s) for s in out]


def join(sex, level):
    """Body and head as one skin: returns everything about the merged surface."""
    s = NECK[sex]
    cap, subdivision, eye_tris, AROUND, ACROSS, passes = LEVELS[level]
    body_mesh = load_body(sex, cap)
    head_mesh, sliders, head_mats, eyes = load_head(sex, subdivision, eye_tris)
    z0, rise, bow = s["body_cut"]
    xmax = s["body_xmax"] + (0.025 if level == 0 else 0.0)  # level 0's faces are wide: reach further out
    b_co, b_faces, _, b_loop, b_on, _ = cut(
        body_mesh, lambda x, y: z0 + rise * y + bow * x * x, False,
        lambda f: all(abs(v.co.x) < xmax and v.co.z > z0 - 0.06 for v in f.verts))
    (y_a, z_a), (y_b, z_b) = HEAD_CUT[sex]
    slope = (z_b - z_a) / (y_b - y_a)
    base = np.array([v.co for v in head_mesh.vertices])
    h_co, h_faces, h_ids, h_loop, h_on, h_fields = cut(
        head_mesh, lambda x, y: z_a + slope * (y - y_a), True,
        lambda f: all(v.co.z < z_b + 0.04 for v in f.verts), [sliders[n] - base for n in sliders])
    at, scale = np.array(s["head_at"]), s["scale"]
    pivot = np.array((0.0, 0.0, (z_a + z_b) / 2))
    h_co = (h_co - pivot) * scale + pivot + at
    centre = np.array((0.0, (h_co[h_loop][:, 1].max() + h_co[h_loop][:, 1].min()) / 2))
    bi, bt, ba = ordered(b_co, b_loop, b_on, centre)
    hi, ht, ha = ordered(h_co, h_loop, h_on, centre)

    around = np.linspace(0, 2 * math.pi, AROUND, endpoint=False) + math.pi / AROUND
    B, H = sample(ba, b_co[bi], around), sample(ha, h_co[hi], around)
    # tangents: leaving the body upwards, arriving at the head upwards
    reach = np.linalg.norm(H - B, axis=1, keepdims=True)
    toward = (H - B) / np.maximum(reach, 1e-9)

    def tangent(d):
        d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        d = d * 0.7 + toward * 0.3
        for _ in range(8):
            d = (np.roll(d, 1, 0) + d * 2 + np.roll(d, -1, 0)) / 4
        return d / np.linalg.norm(d, axis=1, keepdims=True) * reach * 0.9

    mB, mH = tangent(sample(ba, bt, around)), tangent(-sample(ha, ht, around))
    rings = []
    for k in range(1, ACROSS):
        t = k / ACROSS
        t2, t3 = t * t, t * t * t
        rings.append((2 * t3 - 3 * t2 + 1) * B + (t3 - 2 * t2 + t) * mB + (-2 * t3 + 3 * t2) * H + (t3 - t2) * mH)

    nb, nl, nh = len(b_co), len(rings) * AROUND, len(h_co)
    co = np.concatenate([b_co, *rings, h_co])
    loft_at = lambda k: np.arange(AROUND) + nb + k * AROUND
    head_at = nb + nl
    body_faces = b_faces
    strips = [zipper(bi, ba, loft_at(0), around)]
    for k in range(len(rings) - 1):
        strips.append(zipper(loft_at(k), around, loft_at(k + 1), around))
    strips.append(zipper(loft_at(len(rings) - 1), around, hi + head_at, ha))
    head_faces = [[v + head_at for v in f] for f in h_faces]
    # outward: the strips wind as the body's faces do
    probe = strips[1]
    out = 0.0
    for tri in probe:
        p = co[tri]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        mid = p.mean(0)
        out += n[0] * (mid[0] - centre[0]) + n[1] * (mid[1] - centre[1])
    if out < 0:
        strips = [[t[::-1] for t in st] for st in strips]

    # the split: the ring this far up the loft
    split = max(0, min(len(rings) - 1, int(round(s["ring"] * ACROSS)) - 1))
    ring = loft_at(split)
    faces, part, mats = [], [], []

    def add(group, which, names=None):
        for n, f in enumerate(group):
            faces.append([int(v) for v in f])
            part.append(which)
            mats.append(names[n] if names else "skin")

    add(body_faces, 0)
    for k, st in enumerate(strips):
        add(st, 0 if k <= split else 1)
    add(head_faces, 1, [head_mats[i] for i in h_ids])

    # smooth the neck: the loft fully, fading into both parts
    nbr = neighbours(len(co), faces)
    seeds = list(range(nb, nb + nl))
    tree = KDTree(len(seeds))
    for i in seeds:
        tree.insert(co[i], i)
    tree.balance()
    far = np.array([tree.find(p)[2] for p in co])
    # (a wider reach below the loft than above it: the ridge is at the shoulders, the face must stay as made)
    reach_out = np.where(np.arange(len(co)) < nb, 0.055, 0.022)
    weight = 1.0 - smoothstep(far / reach_out)
    moving = np.nonzero(weight > 0.001)[0]
    for _ in range(round(40 * passes)):  # relax the ledge out
        new = np.array([co[nbr[i]].mean(0) for i in moving])
        co[moving] += (new - co[moving]) * (weight[moving] * 0.5)[:, None]
    for _ in range(round(14 * passes)):
        for lam in (0.55, -0.56):  # then without shrinking
            new = np.array([co[nbr[i]].mean(0) for i in moving])
            co[moving] += (new - co[moving]) * (weight[moving] * lam)[:, None]

    # sliders: only the head's own points, none within 2 cm of the loft
    still = smoothstep((far[head_at:] - 0.004) / 0.02)
    deltas = {n: np.concatenate([np.zeros((head_at, 3)), h_fields[k] * still[:, None] * scale])
              for k, n in enumerate(sliders)}
    cut_h = (z_a - y_a * slope, slope)  # the head's cut, now in the body's space
    base_z = z0 + rise * co[:, 1] + bow * np.minimum(co[:, 0] ** 2, 0.06 ** 2) - 0.012
    top_z = at[2] + cut_h[0] + cut_h[1] * (np.clip(co[:, 1] - at[1], y_a, y_b)) + 0.036
    eyes = [((c - pivot) * scale + pivot + at, f, m) for c, f, m in eyes]
    print(f"BUILD {sex}: neck loft {len(rings)} rings, split ring {AROUND} points, body ring {len(bi)}, "
          f"head ring {len(hi)}, gap {reach.min() * 100:.1f} to {reach.max() * 100:.1f} cm")
    return {"co": co, "faces": faces, "part": part, "mats": mats, "ring": [int(v) for v in ring],
            "deltas": deltas, "base": base_z, "top": top_z, "eyes": eyes, "neighbours": nbr, "loft_far": far,
            "passes": passes}


# ---------------------------------------------------------------- the skeleton (as wave one, plus the lean)

class Skeleton:
    def __init__(self, sex):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=MANNY)
        new = [o for o in bpy.data.objects if o not in before]
        self.rig = next(o for o in new if o.type == "ARMATURE")
        world = self.rig.matrix_world.copy()
        self.rig.parent = None
        self.rig.matrix_world = world
        only([self.rig])
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        for o in new:
            if o != self.rig:
                bpy.data.objects.remove(o)
        self.rig.name = "root"
        bones = self.rig.data.bones
        manny = {b.name: b.head_local.copy() for b in bones}
        ours = {n: joint(sex, n) for n in manny}
        scale = JOINTS[sex]["pelvis"][2] / manny["pelvis"].z
        self.q, self.t, self.turn = {}, {}, {}
        for bone in bones:
            name, parent = bone.name, bone.parent.name if bone.parent else None
            stem, side = side_of(name)
            if parent is None:
                self.q[name] = ours[name] if ours[name] is not None else manny[name] * scale
                self.t[name] = self.q[name].copy()
                self.turn[name] = Matrix.Identity(3)
                continue
            turn = self.turn[parent]
            if ours[name] is not None:
                self.q[name] = ours[name]
            else:
                self.q[name] = self.q[parent] + turn @ ((manny[name] - manny[parent]) * scale)
            self.t[name] = self.t[parent] + turn.inverted() @ (self.q[name] - self.q[parent])
            if stem in AIM:
                child = f"{AIM[stem]}_{side}"
                want = joint(sex, child) - self.q[name]
                have = manny[child] - manny[name]
                self.turn[name] = have.rotation_difference(want).to_matrix()
            elif stem in ("foot", "ball"):
                self.turn[name] = Matrix.Identity(3)
            elif name in LEAN:
                self.turn[name] = Matrix.Rotation(math.radians(LEAN[name]), 3, "X")
            else:
                self.turn[name] = turn
        for helper, of in (("ik_foot_l", "foot_l"), ("ik_foot_r", "foot_r"), ("ik_hand_gun", "hand_r"),
                           ("ik_hand_r", "hand_r"), ("ik_hand_l", "hand_l")):
            if helper in self.t:
                self.t[helper] = self.t[of].copy()
        self.manny = manny

    def temporary(self, sex):
        data = bpy.data.armatures.new("fit")
        obj = bpy.data.objects.new("fit", data)
        bpy.context.scene.collection.objects.link(obj)
        only([obj])
        bpy.ops.object.mode_set(mode="EDIT")
        ends = {"pelvis": "spine_01", "spine_01": "spine_02", "spine_02": "spine_03", "spine_03": "spine_04",
                "spine_04": "spine_05", "spine_05": "neck_01", "neck_01": "neck_02", "neck_02": "head",
                "clavicle": "upperarm", "upperarm": "lowerarm", "lowerarm": "hand", "thigh": "calf",
                "calf": "foot", "foot": "ball"}
        for name in DEFORM:
            stem, side = side_of(name)
            bone = data.edit_bones.new(name)
            bone.head = joint(sex, name)
            if stem in ends:
                bone.tail = joint(sex, ends[stem] + (f"_{side}" if side else ""))
            elif stem == "head":
                bone.tail = bone.head + Vector((0, 0, 0.18))
            elif stem == "hand":
                bone.tail = bone.head + (bone.head - joint(sex, f"lowerarm_{side}")).normalized() * 0.12
            else:
                bone.tail = bone.head + Vector((0, -0.07, 0))
        bpy.ops.object.mode_set(mode="OBJECT")
        return obj

    def settle(self, drop):
        only([self.rig])
        bpy.ops.object.mode_set(mode="EDIT")
        edit = self.rig.data.edit_bones
        for bone in edit:
            bone.use_connect = False
        for bone in edit:
            move = self.t[bone.name] - self.manny[bone.name]
            if bone.name not in ("ik_foot_root", "ik_hand_root", "interaction", "center_of_mass"):
                move.z -= drop
            else:
                move = Vector()
            bone.head += move
            bone.tail += move
        bpy.ops.object.mode_set(mode="OBJECT")


def weigh(sex, surface, skeleton):
    """Weights for the merged skin: automatic, the neck evened out, the head rigid above its cut."""
    co, faces = surface["co"], surface["faces"]
    # heat weights on a cleaned copy, ten times the size (the solver gives up on small or untidy meshes), and read
    # back by nearest point
    me = bpy.data.meshes.new("whole")
    me.from_pydata([tuple(p * 10) for p in co], [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.002)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("whole", me)
    bpy.context.scene.collection.objects.link(obj)
    fit = skeleton.temporary(sex)
    fit.data.transform(Matrix.Scale(10, 4))
    only([obj, fit])
    bpy.context.view_layer.objects.active = fit
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    names = [g.name for g in obj.vertex_groups]
    C = np.zeros((len(me.vertices), len(DEFORM)))
    for v in obj.data.vertices:
        for g in v.groups:
            if names[g.group] in DEFORM:
                C[v.index, DEFORM.index(names[g.group])] = g.weight
    clean = KDTree(len(me.vertices))
    for v in me.vertices:
        clean.insert(v.co, v.index)
    clean.balance()
    W = C[[clean.find(p * 10)[1] for p in co]]
    bpy.data.objects.remove(obj)
    bpy.data.objects.remove(fit)
    if not (C.sum(1) > 0.01).mean() > 0.9:
        raise SystemExit(f"{sex}: automatic weights failed ({(C.sum(1) > 0.01).sum()} of {len(C)} points)")
    total = W.sum(1)
    solved = np.nonzero(total > 0.01)[0]
    tree = KDTree(len(solved))
    for i in solved:
        tree.insert(co[i], int(i))
    tree.balance()
    for i in np.nonzero(total <= 0.01)[0]:
        W[i] = W[tree.find(co[i])[1]]
    W /= W.sum(1, keepdims=True)
    print(f"BUILD {sex}: {len(co) - len(solved)} of {len(co)} points took a neighbour's weights")
    # the neck, by its own measure: 0 under the loft (as the body bends) to 1 above the head's cut (rigid), passing
    # through the two neck bones, so a turn is spread over the whole neck and nothing creases where one part ends
    u = np.clip((co[:, 2] - surface["base"]) / np.maximum(surface["top"] - surface["base"], 0.02), 0, 1)
    u[(co[:, 2] < JOINTS[sex]["neck_01"][2] - 0.03) | (np.abs(co[:, 0]) > 0.11)] = 0.0
    stops = [("neck_01", 0.30), ("neck_02", 0.60), ("head", 1.0)]
    low = 0.0
    for bone, high in stops:
        k = smoothstep((u - low) / (high - low))
        W *= (1 - k)[:, None]
        W[:, DEFORM.index(bone)] += k
        low = high
    nbr = surface["neighbours"]
    near = np.nonzero((surface["loft_far"] < 0.05) & (u < 0.97))[0]
    for _ in range(round(30 * surface["passes"])):
        W[near] = 0.5 * W[near] + 0.5 * np.array([W[nbr[i]].mean(0) for i in near])
    # four bones a point
    keep = np.argsort(-W, axis=1)[:, :4]
    top = np.zeros_like(W)
    rows = np.arange(len(co))[:, None]
    top[rows, keep] = W[rows, keep]
    top[top < 0.001] = 0
    return top / top.sum(1, keepdims=True)


def restance(coords, W, skeleton):
    out = np.zeros_like(coords)
    for b, name in enumerate(DEFORM):
        rows = np.nonzero(W[:, b])[0]
        if not len(rows):
            continue
        turn = np.array(skeleton.turn[name].inverted())
        q, t = np.array(skeleton.q[name]), np.array(skeleton.t[name])
        out[rows] += (t + (coords[rows] - q) @ turn.T) * W[rows, b][:, None]
    return out


# ---------------------------------------------------------------- the two models

def make(name, co, faces, mats, normals, weights, keys, rig):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in co], [], faces)
    used = [m for m in COLOURS if m in mats]
    for m in used:
        me.materials.append(material(m))
    me.polygons.foreach_set("material_index", np.array([used.index(m) for m in mats], np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.set_sharp_from_angle(angle=math.radians(75))
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    me.normals_split_custom_set_from_vertices([tuple(n) for n in normals])
    groups = {}
    for i, row in enumerate(weights):
        for b in np.nonzero(row)[0]:
            bone = DEFORM[b]
            if bone not in groups:
                groups[bone] = obj.vertex_groups.new(name=bone)
            groups[bone].add([i], float(row[b]), "REPLACE")
    if keys:
        obj.shape_key_add(name="Basis", from_mix=False)
        for n, c in keys.items():
            k = obj.shape_key_add(name=n, from_mix=False)
            k.data.foreach_set("co", np.ascontiguousarray(c, np.float32).ravel())
            k.value = 0.0
    obj.parent = rig
    obj.modifiers.new("rig", "ARMATURE").object = rig
    return obj


def split(sex, surface, W, skeleton):
    co = restance(surface["co"], W, skeleton)
    keys = {n: restance(surface["co"] + d, W, skeleton) for n, d in surface["deltas"].items()}
    drop = co[:, 2].min()
    co[:, 2] -= drop
    for c in keys.values():
        c[:, 2] -= drop
    skeleton.settle(float(drop))
    faces, part, mats = surface["faces"], surface["part"], surface["mats"]
    normals = vertex_normals(co, faces)  # of the one surface: both models shade the ring from the same numbers
    # keep the body's own creases away from the neck (a zero normal means "as the mesh says")
    soft = surface["loft_far"] < 0.055
    out = {}
    for which, name in ((0, "body"), (1, "head")):
        mine = [i for i, p in enumerate(part) if p == which]
        used = sorted({v for i in mine for v in faces[i]})
        back = {v: n for n, v in enumerate(used)}
        v_co = co[used]
        v_n = np.where(soft[used][:, None], normals[used], 0.0)
        v_w = W[used]
        f = [[back[v] for v in faces[i]] for i in mine]
        m = [mats[i] for i in mine]
        v_keys = {n: c[used] for n, c in keys.items()} if which else {}
        if which:  # the eyes, rigid on the head bone
            for e_co, e_faces, e_mats in surface["eyes"]:
                w = np.zeros((len(e_co), len(DEFORM)))
                w[:, DEFORM.index("head")] = 1
                moved = restance(e_co, w, skeleton)
                moved[:, 2] -= drop
                n0 = len(v_co)
                v_co = np.concatenate([v_co, moved])
                v_n = np.concatenate([v_n, np.zeros_like(moved)])
                v_w = np.concatenate([v_w, w])
                f += [[v + n0 for v in face] for face in e_faces]
                m += e_mats
                v_keys = {n: np.concatenate([c, moved]) for n, c in v_keys.items()}
        obj = make(f"{sex}_{name}", v_co, f, m, v_n, v_w, v_keys, skeleton.rig)
        obj["ring"] = [back[v] for v in surface["ring"]]
        out[name] = obj
    return out["body"], out["head"]


def export(path, rig, mesh):
    only([rig, mesh])
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, use_mesh_modifiers=False, mesh_smooth_type="FACE",
                             bake_anim=False, apply_scale_options="FBX_SCALE_NONE")


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


for sex in SEXES:
    for level in ASKED:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        surface = join(sex, level)
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        skeleton = Skeleton(sex)
        W = weigh(sex, surface, skeleton)
        body, head = split(sex, surface, W, skeleton)
        top = max(v.co.z for v in head.data.vertices)
        print(f"BUILD {sex} level {level}: body {tris(body.data)} head {tris(head.data)} triangles, {top:.3f} m, "
              f"{len(head.data.shape_keys.key_blocks) - 1 if head.data.shape_keys else 0} face sliders")
        bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{sex}.blend" if level == 1 else f"{OUT}/{sex}_L{level}.blend")
        bpy.context.scene.unit_settings.scale_length = 0.01
        grow = Matrix.Scale(100, 4)
        skeleton.rig.data.transform(grow)
        for o in (body, head):
            o.data.transform(grow, shape_keys=True)
        export(f"{OUT}/SK_{sex}_body_L{level}.fbx", skeleton.rig, body)
        export(f"{OUT}/SK_{sex}_head_L{level}.fbx", skeleton.rig, head)
print("BUILD done")
