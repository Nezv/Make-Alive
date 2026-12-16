"""S118 (12-10): the coat's copy of the tops' helpers (tools/P258_Clothes_WaveThree/characters/dice/tops.py as of 12-10), frozen here so the
coat does not move when the tops change. Generated from tops.py; edit here, not there.
"""
import json
import math
import os
import subprocess
import sys
import zlib

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
GARMENTS = os.path.join(HERE, "..", "garments")
PANELS = {"front": 0, "back": 1, "sleeve.L": 2, "sleeve.R": 3, "collar": 4, "placket": 5, "pocket": 6}
ARM = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def base_surface(blend, count, neck_top):
    """The body's points and faces, and the head's neck up to `neck_top`, welded where they meet. her.blend is the body's points
    (the first `count`, the skin's own order), then the head's."""
    with bpy.data.libraries.load(blend) as (src, dst):
        dst.meshes = [m for m in src.meshes]
    mesh = max(dst.meshes, key=lambda m: len(m.vertices))
    V = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    faces = [list(p.vertices) for p in mesh.polygons]
    for m in dst.meshes:
        bpy.data.meshes.remove(m)
    keep = [f for f in faces if all(i < count or V[i, 2] < neck_top for i in f)]
    bm = bmesh.new()
    body = bm.verts.layers.int.new("body")  # the skin's point it came from, -1 for the head's
    vs = [bm.verts.new(c) for c in V]
    for i, v in enumerate(vs):
        v[body] = i if i < count else -1
    for f in keep:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0003)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    return bm


def arrays(bm):
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    V = np.array([v.co[:] for v in bm.verts])
    N = np.array([v.normal[:] for v in bm.verts])
    E = np.array([[e.verts[0].index, e.verts[1].index] for e in bm.edges])
    return V, N, E


def neighbour_mean(X, E, n):
    """The mean of each point's neighbours (X: one value or one vector a point)."""
    c = np.maximum(np.bincount(E[:, 0], minlength=n) + np.bincount(E[:, 1], minlength=n), 1)
    if X.ndim == 1:
        return (np.bincount(E[:, 0], X[E[:, 1]], n) + np.bincount(E[:, 1], X[E[:, 0]], n)) / c
    return np.stack([(np.bincount(E[:, 0], X[E[:, 1], k], n) + np.bincount(E[:, 1], X[E[:, 0], k], n)) / c
                     for k in range(X.shape[1])], 1)


def smooth_scalar(x, E, rounds, keep=0.5):
    for _ in range(rounds):
        x = keep * x + (1 - keep) * neighbour_mean(x, E, len(x))
    return x


def hold(P, idx, tree, low, high):
    """Each point in idx kept between `low` and `high` off the skin."""
    for i in idx:
        q, nq, _, _ = tree.find_nearest(Vector(P[i]))
        if q is None:
            continue
        d = Vector(P[i]) - q
        off = d.dot(nq)
        if off < low[i]:
            P[i] += np.array(nq) * (low[i] - off)
        elif off > high[i]:
            P[i] -= np.array(nq) * (off - high[i])


def hold_soft(P, idx, tree, low, E):
    """As `hold`, but the pushes out are spread and evened over the neighbours, so a point held off the skin leaves no dent or
    bump round it."""
    n = len(P)
    need = np.zeros(n)
    nrm = np.zeros((n, 3))
    for i in idx:
        q, nq, _, _ = tree.find_nearest(Vector(P[i]))
        if q is None:
            continue
        nrm[i] = nq
        need[i] = max(0.0, low[i] - (Vector(P[i]) - q).dot(nq))
    for _ in range(12):
        need = np.maximum(need, 0.85 * neighbour_mean(need, E, n))
    for _ in range(6):
        need = 0.5 * need + 0.5 * neighbour_mean(need, E, n)
    nrm = neighbour_mean(nrm, E, n) + nrm
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-9)[:, None]
    P[idx] += nrm[idx] * need[idx, None]


def reach_of(P, axis_y):
    rx, ry = P[:, 0], P[:, 1] - axis_y
    r = np.maximum(np.hypot(rx, ry), 1e-6)
    return r, np.stack([rx / r, ry / r, np.zeros(len(P))], 1)


def wrap(P, E, idx, tree, low, high, rounds, hang=None, axis_y=0.0):
    """A stretched sheet over the skin: every point drawn to its neighbours' mean, never nearer the skin than `low` (nor farther
    than `high`), and, where `hang` says, never in from the body's axis less than it. It bridges every dip, the navel, the spine,
    under the bust, and lies on what sticks out."""
    P = P.copy()
    for r in range(rounds):
        M = neighbour_mean(P, E, len(P))
        P[idx] += 0.6 * (M[idx] - P[idx])
        if r % 3 == 2 or r == rounds - 1:
            hold(P, idx, tree, low, high)
            if hang is not None:
                reach, out = reach_of(P, axis_y)
                short = idx[(hang[idx] > reach[idx])]
                P[short] += out[short] * (hang[short] - reach[short])[:, None]
    return P


def drape_grid(P, mask, axis_y, z_top, z_bottom, slope, bins=240, dz=0.005):
    """Cloth hangs: below what sticks out most (the bust, the shoulder blades, a belly) it falls nearly straight down, tucking in
    by `slope` metres a metre, instead of following the body back in. Worked out on a grid round the body (angle by height),
    evened out there, and read back: the reach from the body's axis each point must keep (0: no need)."""
    reach, _ = reach_of(P, axis_y)
    ang = (np.arctan2(P[:, 1] - axis_y, P[:, 0]) + math.pi) / (2 * math.pi) * bins
    rows = int((z_top - z_bottom) / dz) + 1
    R = np.full((rows, bins), -1.0)
    sel = np.nonzero(mask & (P[:, 2] < z_top) & (P[:, 2] > z_bottom))[0]
    ri = ((z_top - P[sel, 2]) / dz).astype(int)
    ci = ang[sel].astype(int) % bins
    np.maximum.at(R, (ri, ci), reach[sel])
    # empty cells: the nearest filled one in the row
    for r in range(rows):
        row = R[r]
        ok = row > 0
        if ok.any() and not ok.all():
            idx = np.nonzero(ok)[0]
            allc = np.arange(bins)
            row[~ok] = np.interp(allc[~ok], idx, row[idx], period=bins)
    # hanging: from the top down, never in faster than the slope
    H = R.copy()
    for r in range(1, rows):
        H[r] = np.maximum(R[r], H[r - 1] - slope * dz)
    # evened out round the body and down it
    for _ in range(12):
        H = 0.5 * H + 0.25 * (np.roll(H, 1, 1) + np.roll(H, -1, 1))
    for _ in range(10):
        H[1:-1] = 0.5 * H[1:-1] + 0.25 * (H[:-2] + H[2:])
    need = np.zeros(len(P))
    need[sel] = H[ri, ci]
    return need


def clearance(V, N, bottoms, zone):
    """How far out each point must stand to be outside the bottoms (jeans, skirt) right over it, 0 where none is."""
    need = np.zeros(len(V))
    for tree in bottoms:
        for i in np.nonzero(zone)[0]:
            q, nq, _, far = tree.find_nearest(Vector(V[i]), 0.04)
            if q is None:
                continue
            out = (np.array(q) - V[i]) @ N[i]
            sideways = np.linalg.norm(np.array(q) - V[i] - N[i] * out)
            if out > -0.005 and sideways < 0.012:
                need[i] = max(need[i], out + 0.006)
    return need


def split(bm, f, mask=None):
    """Cut the mesh where the field `f` (a float layer) is 0, along a clean line; new points carry f = 0 and every float layer
    interpolated. Only edges with both ends in `mask` (a float layer > 0.5) are cut."""
    layers = list(bm.verts.layers.float.values())
    cut = []
    for e in list(bm.edges):
        a, b = e.verts
        fa, fb = a[f], b[f]
        if fa * fb >= 0 or (mask is not None and (a[mask] < 0.5 or b[mask] < 0.5)):
            continue
        t = fa / (fa - fb)
        vals = {L: a[L] + (b[L] - a[L]) * t for L in layers}
        co = a.co.lerp(b.co, t)
        _, nv = bmesh.utils.edge_split(e, a, t)
        nv.co = co
        for L, x in vals.items():
            nv[L] = x
        nv[f] = 0.0
        cut.append(nv)
    on = cut + [v for v in bm.verts if v[f] == 0.0 and v not in cut]
    if on:
        bmesh.ops.connect_verts(bm, verts=on, check_degenerate=False)
    return on


def drop(bm, f):
    """Throw away the side of a cut where f < 0."""
    gone = [face for face in bm.faces if min(v[f] for v in face.verts) < -1e-9 and max(v[f] for v in face.verts) <= 1e-9]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")


def keep_part(bm, near):
    """Only the piece of the mesh nearest the point `near` stays."""
    bm.verts.ensure_lookup_table()
    start = min(bm.verts, key=lambda v: (v.co - near).length)
    seen, todo = {start}, [start]
    while todo:
        v = todo.pop()
        for e in v.link_edges:
            w = e.other_vert(v)
            if w not in seen:
                seen.add(w)
                todo.append(w)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in seen], context="VERTS")


class Marks:
    def __init__(self, rig):
        b = rig.data.bones
        h = lambda n: Vector(b[n].head_local)
        self.neck = h("neck_01")
        self.clav = h("clavicle_l")
        self.shoulder = {1: h("upperarm_l"), -1: h("upperarm_r")}
        self.elbow = {1: h("lowerarm_l"), -1: h("lowerarm_r")}
        self.wrist = {1: h("hand_l"), -1: h("hand_r")}
        self.chest = h("spine_05")
        self.waist = h("spine_03")
        self.pelvis = h("pelvis")
        self.hip = h("thigh_l")


def arm_frame(p, s, mk):
    """Where a point is along side s's arm (metres from the shoulder joint, past the elbow down the forearm), and the arm's frame
    there: a point on its axis, the axis, the arm's underside and across it, turning smoothly from the upper arm to the forearm."""
    S, E, W = mk.shoulder[s], mk.elbow[s], mk.wrist[s]
    a1, a2 = (E - S).normalized(), (W - E).normalized()
    L1 = (E - S).length
    t1 = (p - S).dot(a1)
    t2 = (p - E).dot(a2)
    along = t1 if t2 < 0 else L1 + t2
    b = float(smoothstep(L1 - 0.06, L1 + 0.06, along))
    axis = (a1 * (1 - b) + a2 * b).normalized()
    o = S + a1 * along if along < L1 else E + a2 * (along - L1)
    under = Vector((0, 0, -1)) - axis * axis.z
    under.normalize()
    return along, o, axis, under, axis.cross(under)


def surface_at(tree, x, y, z_from, down=True):
    """The first point of the surface straight below (or behind) a place."""
    hit = tree.ray_cast(Vector((x, y, z_from)), Vector((0, 0, -1)) if down else Vector((0, 1, 0)), 2.0)
    return hit[0]


def atlas(obj):
    """UV1: every panel's flat pattern at one common scale, packed in rows into the square (as finish.py packs the sewn ones).
    Returns, a panel, (its flat box's corner, atlas units a metre, where the box sits) for construction.py."""
    me = obj.data
    pid = me.attributes["panel"].data
    flat = me.uv_layers["UV_flat"].data
    at = me.uv_layers["UV_atlas"].data
    loops = {}
    for f in me.polygons:
        loops.setdefault(pid[f.index].value, []).extend(f.loop_indices)
    box = {}
    for k, ls in loops.items():
        U = np.array([flat[i].uv[:] for i in ls])
        box[k] = (U.min(0), U.max(0))
    size = {k: b[1] - b[0] for k, b in box.items()}
    scale = 0.9 / math.sqrt(sum(w * h for w, h in size.values()) * 1.2)
    for _ in range(60):
        x = y = row = 0.0
        pos, fits = {}, True
        for k in sorted(size, key=lambda k: -size[k][1]):
            w, h = size[k] * scale
            if x + w > 0.98:
                x, y, row = 0.0, y + row + 0.012, 0.0
            pos[k] = np.array((x, y)) + 0.006
            x += w + 0.012
            row = max(row, h)
            fits &= y + h < 0.985
        if fits:
            break
        scale *= 0.95
    for k, ls in loops.items():
        for i in ls:
            at[i].uv = (np.array(flat[i].uv[:]) - box[k][0]) * scale + pos[k]
    names = {v: n for n, v in PANELS.items()}
    # construction.py puts a feature at (p - corner) * scale + position + 0.005
    return {names[k]: (box[k][0].tolist(), float(scale), (pos[k] - 0.005).tolist()) for k in loops}


def cut(users, flat):
    """Whether an edge's two faces, of one panel, see it at different places of the unwrap."""
    (_, a1, b1, v1), (_, a2, b2, v2) = users
    if v1 != v2:  # the faces run the edge opposite ways: a1 meets b2
        a2, b2 = b2, a2
    return (Vector(flat[a1].uv) - Vector(flat[a2].uv)).length > 1e-4 or (Vector(flat[b1].uv) - Vector(flat[b2].uv)).length > 1e-4


def tidy(line_u, pts3, step=0.004):
    """A chain's flat points made fit for construction.py's splines: a loop that crosses a cut of its panel's unwrap (a cuff,
    across the sleeve's underarm) is opened there, and the points are spaced evenly and smoothed, since the cuts leave
    edges a fraction of a millimetre long that make the splines loop."""
    U = np.array(line_u, float)
    X = np.array([p[:] for p in pts3], float)
    du = np.linalg.norm(np.diff(U, axis=0), axis=1)
    dx = np.linalg.norm(np.diff(X, axis=0), axis=1)
    jumps = np.where((du > 0.015) & (du > 4 * dx + 0.005))[0]
    if len(jumps):
        j = jumps[0] + 1
        U = np.vstack([U[j:], U[:j]])
    seg = np.linalg.norm(np.diff(U, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    n = max(2, int(round(cum[-1] / step)))
    s = np.linspace(0, cum[-1], n + 1)
    Q = np.stack([np.interp(s, cum, U[:, 0]), np.interp(s, cum, U[:, 1])], 1)
    for _ in range(3):
        Q[1:-1] = 0.25 * Q[:-2] + 0.5 * Q[1:-1] + 0.25 * Q[2:]
    return Q.tolist()


def lathe(bm, profile, sides, to_world):
    """A turned part (garments/finish.py's): `profile` is [(radius, height), ...] from the rim in; round `sides` times."""
    rings = []
    for r, h in profile:
        if r <= 1e-9:
            rings.append([bm.verts.new(to_world @ Vector((0, 0, h)))])
        else:
            rings.append([bm.verts.new(to_world @ Vector((r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides), h)))
                          for k in range(sides)])
    made = []
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(sides):
            k2 = (k + 1) % sides
            made.append(bm.faces.new([a[k], a[k2], b[0]] if len(b) == 1 else [a[k], a[k2], b[k2], b[k]]))
    for f in made:
        f.smooth = True
    return made


def boundary_loops(bm):
    """The mesh's free edges as closed loops of points, in order."""
    nxt = {}
    for e in bm.edges:
        if e.is_boundary:
            a, b = e.verts
            nxt.setdefault(a, []).append(b)
            nxt.setdefault(b, []).append(a)
    seen, loops = set(), []
    for start in list(nxt):
        if start in seen:
            continue
        loop, prev, cur = [start], None, start
        seen.add(start)
        while True:
            go = [w for w in nxt[cur] if w is not prev and w not in seen]
            if not go:
                break
            prev, cur = cur, go[0]
            seen.add(cur)
            loop.append(cur)
        loops.append(loop)
    return loops


def colours(obj, name):
    """Per corner: R the panel's number / 8, G how near a free edge, B where it tears first (lower tears sooner)."""
    me = obj.data
    pid = me.attributes["panel"].data
    co = np.array([v.co[:] for v in me.vertices])
    edge_count = {}
    for f in me.polygons:
        vs = list(f.vertices)
        for j in range(len(vs)):
            k = (min(vs[j], vs[j - 1]), max(vs[j], vs[j - 1]))
            edge_count[k] = edge_count.get(k, 0) + 1
    free = np.array(sorted({i for k, c in edge_count.items() if c == 1 for i in k}))
    near = np.ones(len(co))
    if len(free):
        tree = BVHTree.FromPolygons([Vector(c) for c in co[free]], [])
        from mathutils.kdtree import KDTree
        kd = KDTree(len(free))
        for j, i in enumerate(free):
            kd.insert(co[i], j)
        kd.balance()
        near = np.array([math.exp(-kd.find(Vector(c))[2] / 0.05) for c in co])
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    tear = np.ones(len(co))
    for _ in range(7):
        c = co[rng.integers(len(co))]
        r = rng.uniform(0.012, 0.035)
        inside = np.linalg.norm(co - c, axis=1) * rng.uniform(0.7, 1.3, len(co)) < r
        tear[inside] = np.minimum(tear[inside], rng.uniform(0.35, 0.95))
    attr = me.color_attributes.new("panel", "FLOAT_COLOR", "CORNER")
    cols = np.zeros((len(me.loops), 4))
    for f in me.polygons:
        for li in f.loop_indices:
            v = me.loops[li].vertex_index
            cols[li] = (pid[f.index].value / 8.0, near[v], tear[v], 1.0)
    attr.data.foreach_set("color", cols.ravel())


def maps(name, where, features, out, P):
    """The fold map (flat: the folds are in the mesh) and the detail map (construction.py, through garments/detail.py)."""
    img = bpy.data.images.new("flat", 64, 64, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.tile(np.array([0.5, 0.5, 1.0, 1.0], np.float32), 64 * 64))
    img.filepath_raw, img.file_format = os.path.join(out, f"{P}_{name}_normal.png"), "PNG"
    img.save()
    bpy.data.images.remove(img)
    cons = os.path.join(out, f"{P}_{name}_construction.json")
    with open(cons, "w") as fh:
        json.dump({"size": 2048, "panels": where, "features": features}, fh)
    py = os.environ.get("PYTHON", "python")
    r = subprocess.run([py, os.path.join(GARMENTS, "detail.py"), cons, os.path.join(out, f"{P}_{name}_detail.png"), "2048"],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("detail.py failed: %s" % r.stderr[-1500:])
    print("TOPS", r.stdout.strip())


BUTTON = [(0.0055, 0.0), (0.0055, 0.0009), (0.0052, 0.0017), (0.0040, 0.0020), (0.0031, 0.0017), (0.0026, 0.0011), (0.0012, 0.0010), (0.0, 0.0011)]
