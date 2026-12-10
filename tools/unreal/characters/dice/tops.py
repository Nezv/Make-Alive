"""S118 step 3, wave 2 (v2, 12-09): the tops (tee2, henley2, flannel2, polo2) shaped from the body's own surface, in Blender.

Nez, 12-09, of the first tops, sewn from flat panels and simulated: "Those are not fixed. They don't look like normal clothes."
Sewing and simulating left open seams at the back of the sleeves, bags and crumples, wide sagging necks. So a top here is not
sewn: it is the body's surface (the body and the neck of the head) pushed out, cut and finished.

1. The surface rises off the skin as a stretched membrane does: where the body dips (between the breasts, under them, the
   small of the back, the spine, the navel) it bridges, where it bulges it lies on it; then it stands off by the garment's
   ease (looser at the waist and hem, close on the shoulders). It is pushed outside the bottoms (jeans, skirt) there, with a
   long ramp above their waistband, so there is no ridge where it passes over them.
2. It is cut at the neckline (an ellipsoid through the front, back and side neck points: a crew neck close to the base of the
   neck), the hem (level, or a shirt-tail for the shirt) and the sleeve ends (across the arm); the armholes, side seams and
   shoulder seams are cut as seams. Every cut is a clean line through the mesh, not a row of faces.
3. Each panel (front, back, sleeves) is unwrapped flat: UV0 in metres, upright (the weave and the plaid run straight), lined up
   across the side seams; UV1 an atlas of the same panels for the fold and detail maps. The detail map (stitches, ribs, seam
   ridges, pockets) is drawn by garments/construction.py from the panels' own edges.
4. Edges are finished in the mesh: the hems and cuffs turned under (the cloth has a thickness at the edge), a rib band at the
   neck, the placket, the shirt's collar and buttons.

Out: the cloth object in her rest pose (metres, facing -Y), material 0 the cloth, material 1 the buttons; colour attribute
"panel" per corner: R the panel's number / 8 (front 0, back 1, sleeves 2 and 3, collar 4, placket 5, pocket 6), G how near a
free edge, B where it tears first (PROGRESS 3.3.20.8). dress.py then takes the skin's weights for it as for any garment.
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
ROUNDS = tuple(int(x) for x in os.environ.get("TOPS_ROUNDS", "45,30").split(","))  # the sheet: how far its pull reaches
ARM = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")

# The three tops, measured on the references (library/gated/S118/refs/tops/REF.md). Lengths in metres; `sleeve` ends either a
# share of the way down the upper arm or at the wrist; eases are the cloth's stand-off from the membrane.
SPECS = {
    "tee2": dict(
        neck=dict(front=0.004, back=0.014, side=0.018, lift=0.006),
        sleeve=("upper", 0.47), fly=0.48, tail=0.0,
        ease=dict(shoulder=0.004, chest=0.010, waist=0.013, hem=0.016, arm=0.008, end=0.010),
        rib=0.016, cuff=0.0, placket=None, collar=False),
    "henley2": dict(
        neck=dict(front=0.010, back=0.022, side=0.022, lift=0.007, v=0.042, v_width=0.020),  # tops v3: the top button undone
        sleeve=("wrist", 0.012), fly=0.44, tail=0.0,
        ease=dict(shoulder=0.004, chest=0.009, waist=0.014, hem=0.018, arm=0.009, end=0.006),
        rib=0.012, cuff=0.055, placket=dict(length=0.11, width=0.03, buttons=3, open=1), collar=False),
    "flannel2": dict(
        neck=dict(front=0.016, back=0.012, side=0.010, lift=0.004, v=0.028, v_width=0.0095),
        sleeve=("wrist", 0.016), fly=0.36, tail=0.045,
        ease=dict(shoulder=0.006, chest=0.016, waist=0.022, hem=0.026, arm=0.014, end=0.008),
        rib=0.0, cuff=0.06, placket=dict(length=None, width=0.034, buttons=7), collar=True, shirt=True),
    # Nez, 12-10 (SPECS 5.25, 5.29), what a character without a jacket wears, after library/gated/S118/refs/polo/ref_polo_2_*.jpg:
    # a firm collar over an open V with no buttons, a welt pocket, wide ribbed sleeve bands and waistband, and the body
    # bunching over the waistband in deep soft folds.
    "polo2": dict(
        neck=dict(front=0.030, back=0.012, side=0.014, lift=0.004, v=0.036, v_width=0.018),  # a man's: the V closes high
        sleeve=("upper", 0.60), fly=0.40, tail=0.0,
        ease=dict(shoulder=0.005, chest=0.012, waist=0.017, hem=0.011, arm=0.013, end=0.003),
        rib=0.0, cuff=0.032, cuff_rib=True, cuff_lift=0.0034, band=0.058, placket=None, thick=0.0026, turn=0.006,
        collar=True, collar_cut=dict(roll=0.0065, stand=0.028, front_low=0.85, spread=0.014, point=0.056, drop=0.013, tap=(0.0165, 0.0195)), folds=True,
        trim=0.012, pocket=dict(x=0.088, width=0.100, drop=0.076)),
}


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ---- the surface -------------------------------------------------------------------------------------------------------------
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


def folds(P, E, mk, hem_z, share, spec, arm_along, sleeve_end):
    """A knit's soft folds, where the polo's references have them: the body bunching over its waistband in creases that run
    round it, and others drawn down from each armpit. How far each point goes out."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    torso = 1.0 - smoothstep(0.25, 0.65, share)
    round_ = 0.91  # m round the body: creases are placed by the way round (0 the front's middle, + to her left) and height
    way = np.arctan2(x, -(y - mk.shoulder[1].y)) / (2 * math.pi) * round_
    top_of_band = hem_z + spec.get("band", 0.0)
    h = z - top_of_band
    # the bunching: out just over the band, back in higher up, so the band reads as drawing the cloth in
    out = 0.0115 * smoothstep(-0.001, 0.009, h) * (1.0 - smoothstep(0.028, 0.115, h))

    def crease(at, height, long, slope, deep, wide):
        ds = (way - at + round_ / 2) % round_ - round_ / 2
        dz = z - height
        c, s_ = 1.0 / math.hypot(1.0, slope), slope / math.hypot(1.0, slope)
        u = ds * c + dz * s_
        v = dz * c - ds * s_ - 1.2 * u * u  # a little bowed
        along = 1.0 - smoothstep(0.35, 1.0, np.abs(u) / (long / 2))
        return deep * along * (np.exp(-(v / wide) ** 2) - 0.45 * np.exp(-((v - 1.9 * wide) / wide) ** 2))

    rng = np.random.default_rng(7)  # the same folds every build
    low = np.zeros(len(P))
    for k in range(17):  # over the waistband, all round
        low += crease(round_ * k / 17 + rng.uniform(-0.025, 0.025), top_of_band + 0.016 + (k * 0.37 % 1.0) * 0.095,
                      rng.uniform(0.11, 0.22), rng.uniform(-0.42, 0.42), rng.uniform(0.0075, 0.0120), rng.uniform(0.0065, 0.0090))
    out += low * smoothstep(-0.004, 0.012, h)
    pit = mk.shoulder[1].z - 0.105
    for s in (1, -1):  # from the armpits, down toward the middle: three in front, two behind
        for at, drop, long, deep in ((0.17, 0.020, 0.13, 0.0062), (0.145, 0.055, 0.11, 0.0050), (0.185, 0.085, 0.09, 0.0045),
                                     (0.285, 0.035, 0.13, 0.0055), (0.265, 0.080, 0.10, 0.0042)):
            front = at < round_ / 4
            out += crease(s * at, pit - drop, long * 1.15, s * (0.75 if front else -0.7), deep * 1.55, 0.0075) * torso
    # the sleeve bunches a little over its band
    over_cuff = 0.0055 * np.exp(-(((arm_along - (sleeve_end - spec["cuff"] - 0.011)) / 0.010) ** 2)) * smoothstep(0.5, 0.8, share)
    return smooth_scalar(out * torso, E, 2) + smooth_scalar(over_cuff, E, 1)


# ---- cutting along a field ---------------------------------------------------------------------------------------------------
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


# ---- the body's landmarks ------------------------------------------------------------------------------------------------------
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


# ---- making one top ----------------------------------------------------------------------------------------------------------
def make(name, blend, skin, rig, bottoms, out, who, debug=None):
    """The top `name` on the body of `blend` (her.blend: body and head) and `skin`/`rig` (her_rig.blend), over the bottoms (mesh
    objects in her rest pose; jeans2's waistband sets the hem). Its maps go into `out`."""
    spec = SPECS[name]
    band = max((max(v.co.z for v in o.data.vertices) for o in bottoms if o.name == "jeans2"), default=None)
    bottoms = [BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [list(f.vertices) for f in o.data.polygons]) for o in bottoms]
    mk = Marks(rig)
    count = len(skin.data.vertices)
    bm = base_surface(blend, count, mk.neck.z + 0.06)
    V, N, E = arrays(bm)
    n = len(V)
    body = bm.verts.layers.int["body"]
    # how much each point belongs to an arm, from the skin's weights, evened out
    share = np.zeros(n)
    side = np.where(V[:, 0] >= 0, 1, -1)
    groups = {g.index: g.name for g in skin.vertex_groups}
    weight = {}
    for v in skin.data.vertices:
        weight[v.index] = sum(g.weight for g in v.groups if groups[g.group].split("_")[0] in ARM)
    for v in bm.verts:
        if v[body] >= 0:
            share[v.index] = weight[v[body]]
    share = smooth_scalar(share, E, 12)

    # 1 the membrane over the skin, outside the bottoms, and the ease
    tree_skin = BVHTree.FromBMesh(bm)
    # the skin it is held off: evened out first, so the nipples, the navel and the ribs do not catch the cloth
    sleek = V.copy()
    for _ in range(12):
        sleek = 0.5 * sleek + 0.5 * neighbour_mean(sleek, E, n)
    tree_sleek = BVHTree.FromPolygons([Vector(c) for c in sleek], [[v.index for v in f.verts] for f in bm.faces])
    z = V[:, 2]
    # the hem: at the hip, as the references' (REF.md), and always over the jeans' waistband
    crotch = tree_skin.ray_cast(Vector((0.0, mk.hip.y, 0.3)), Vector((0, 0, 1)), 1.0)[0].z
    hem_z = crotch + spec["fly"] * ((band or mk.hip.z + 0.1) - crotch)
    print("TOPS %s: hem at %.3f m (the jeans' waistband at %s, the crotch at %.3f)" % (name, hem_z, "%.3f" % band if band else "-", crotch))
    zone = (z > hem_z - 0.06) & (z < max(mk.waist.z, band or 0) + 0.03) & (share < 0.3)
    need = clearance(V, N, bottoms, zone)
    # over the bottoms' waistband the cloth comes out gradually, from well above it: no ridge where it passes over
    print("TOPS over the bottoms: up to %.3f m out" % need.max())
    for _ in range(30):
        need = np.maximum(need, 0.95 * neighbour_mean(need, E, n))
    low = np.full(n, 0.003) + need
    high = np.full(n, 0.06)
    moving = np.nonzero(z > hem_z - 0.12)[0]
    STAGE = int(os.environ.get("TOPS_STAGE", "9"))  # scratch: stop after a stage, to look at it
    P = V + N * low[:, None]
    if STAGE >= 1:
        P = wrap(P, E, moving, tree_sleek, low, high, ROUNDS[0])
    # then it hangs from the bust, the shoulder blades and the belly
    hang = drape_grid(P, share < 0.25, mk.shoulder[1].y, mk.shoulder[1].z - 0.06, hem_z - 0.04, spec.get("slope", 0.06))
    if STAGE >= 2:
        P = wrap(P, E, moving, tree_sleek, low, high + 0.03, ROUNDS[1], hang=hang, axis_y=mk.shoulder[1].y)
    e = spec["ease"]
    # the torso's ease by height: close over the shoulders, out to the chest, the waist and the hem
    zt = np.array([mk.shoulder[1].z + 0.06, mk.chest.z, mk.waist.z, hem_z])
    et = np.array([e["shoulder"], e["chest"], e["waist"], e["hem"]])
    torso = np.interp(-z, -zt, et)
    # the sleeves' by the way down the arm: from the armhole to the sleeve's end
    along = np.zeros(n)
    for s in (1, -1):
        S, Ew, W = mk.shoulder[s], mk.elbow[s], mk.wrist[s]
        up_len, low_len = (Ew - S).length, (W - Ew).length
        for i in np.nonzero(side == s)[0]:
            p = Vector(V[i])
            t1 = (p - S).dot((Ew - S).normalized())
            t2 = (p - Ew).dot((W - Ew).normalized())
            along[i] = t1 if t2 < 0 else up_len + t2
    end = (mk.elbow[1] - mk.shoulder[1]).length * spec["sleeve"][1] if spec["sleeve"][0] == "upper" else \
        (mk.elbow[1] - mk.shoulder[1]).length + (mk.wrist[1] - mk.elbow[1]).length + spec["sleeve"][1]
    arm = e["arm"] + (e["end"] - e["arm"]) * smoothstep(0.0, end, along)
    w = smoothstep(0.35, 0.75, share)
    # the bottoms' bulk is already room: over a waistband the cloth needs no more ease than the rest
    ease = smooth_scalar(np.maximum(torso * (1 - w) + arm * w - 0.8 * need, 0.003), E, 20)
    for v, p in zip(bm.verts, P):
        v.co = p
    bm.normal_update()
    Nc = np.array([v.normal[:] for v in bm.verts])
    if STAGE >= 3:
        P = P + Nc * ease[:, None]
    dots = (Nc * N).sum(1)
    reg = np.nonzero((V[:, 2] > 1.1) & (V[:, 2] < 1.3) & (V[:, 0] > 0.03) & (V[:, 0] < 0.15))[0]
    ap = reg[np.argmin(V[reg, 1])]
    print("TOPS bust apex skin", V[ap].round(3), "cloth", P[ap].round(3), "ease", round(float(ease[ap]), 4), "Nc", Nc[ap].round(2))
    for zz in (1.30, 1.25, 1.2, 1.15, 1.1, 1.05):
        col = np.nonzero((np.abs(V[:, 2] - zz) < 0.005) & (np.abs(V[:, 0] - V[ap, 0]) < 0.01))[0]
        if len(col):
            k = col[np.argmin(V[col, 1])]
            print("TOPS  z %.2f skin y %.3f cloth y %.3f" % (zz, V[k, 1], P[k, 1]))
    print("TOPS ease %s, normals against the skin's: %.2f%% turned in" % (np.percentile(ease, [1, 50, 99]).round(4), 100 * (dots[moving] < 0).mean()))
    # even out what the skin's small shapes left in it (the ribs, the abdomen), then nothing nearer the skin than the gap
    for k in range(int(os.environ.get("TOPS_EVEN", "6")) if STAGE >= 4 else 1):
        for r in range(80 if STAGE >= 4 else 0):
            P[moving] += (0.5 if r % 2 == 0 else -0.53) * (neighbour_mean(P, E, n)[moving] - P[moving])
        hold_soft(P, moving, tree_skin, np.maximum(low - 0.001, 0.002), E)
    for v, p in zip(bm.verts, P):
        v.co = p
    bm.normal_update()
    if spec.get("folds"):
        # finer where the creases are: the body's own points are a centimetre apart, too coarse to crease
        layer = bm.verts.layers.float.new("arm_share")
        for v in bm.verts:
            v[layer] = share[v.index]
        span = (hem_z - 0.03, mk.shoulder[1].z - 0.06)
        finer = [e for e in bm.edges if all(span[0] < v.co.z < span[1] and v[layer] < 0.6 for v in e.verts)]
        bmesh.ops.subdivide_edges(bm, edges=finer, cuts=1, use_grid_fill=True)
        bm.normal_update()
        P, Nf, E = arrays(bm)
        n = len(P)
        share = np.array([v[layer] for v in bm.verts])
        along = np.array([arm_frame(Vector(q), 1 if q[0] >= 0 else -1, mk)[0] for q in P])
        deep = folds(P, E, mk, hem_z, share, spec, along, end)
        print("TOPS folds: up to %.4f m" % deep.max())
        P = P + Nf * deep[:, None]
        for v, p in zip(bm.verts, P):
            v.co = p
        bm.normal_update()

    # 2 the cuts: fields on the points, then clean lines
    F = {k: bm.verts.layers.float.new(k) for k in ("neck", "hem", "sleeve", "armhole", "side", "under", "share", "along", "inarm")}
    neck = neckline(spec["neck"], mk, tree_skin)
    sp = {s: (mk.shoulder[s], mk.elbow[s], mk.wrist[s]) for s in (1, -1)}
    for v in bm.verts:
        i = v.index
        p = v.co
        s = 1 if p.x >= 0 else -1
        along[i], o, axis, under, across = arm_frame(p, s, mk)
        v[F["share"]] = share[i]
        v[F["along"]] = along[i]
        v[F["neck"]] = neck(p)
        v[F["hem"]] = p.z - hem_z - spec["tail"] * float(smoothstep(0.07, 0.17, abs(p.x)))  # a shirt's tail rises at the sides
        v[F["sleeve"]] = (end - along[i]) if share[i] > 0.2 else 1.0
        v[F["inarm"]] = 1.0 if share[i] > 0.2 else 0.0
        # the armhole: where the arm's share and the distance past the shoulder point say
        v[F["armhole"]] = share[i] - 0.5 + 4.0 * (s * p.x - (mk.shoulder[1].x + 0.012))
        v[F["side"]] = p.y - mk.shoulder[1].y
        v[F["under"]] = (p - o).dot(across) if (p - o).dot(under) > 0 else 1.0
    for f in ("sleeve", "hem", "neck"):
        split(bm, F[f], F["inarm"] if f == "sleeve" else None)
        drop(bm, F[f])
    keep_part(bm, Vector((0.0, -0.05, mk.chest.z)))
    # the skin's own small openings (it has slits under the arms) closed: a top has only its neck, hem and sleeve ends open
    for loop in boundary_loops(bm):
        if sum((loop[j].co - loop[j - 1].co).length for j in range(len(loop))) < 0.1:
            edges_of = [e for v in loop for e in v.link_edges if e.is_boundary]
            bmesh.ops.holes_fill(bm, edges=list(set(edges_of)), sides=0)
    # seams: cut, nothing thrown away
    for v in bm.verts:
        v[F["inarm"]] = 1.0 if v[F["armhole"]] > -0.08 else 0.0
    split(bm, F["armhole"])
    torso_mask = bm.verts.layers.float.new("torso")
    for v in bm.verts:
        v[torso_mask] = 1.0 if v[F["armhole"]] <= 1e-9 else 0.0
    split(bm, F["side"], torso_mask)
    under_mask = bm.verts.layers.float.new("undermask")
    for v in bm.verts:
        v[under_mask] = 1.0 if v[F["armhole"]] > -0.03 and v[F["under"]] != 1.0 else 0.0
    split(bm, F["under"], under_mask)
    bm.normal_update()

    # which panel each face is
    pid = bm.faces.layers.int.new("panel")
    panel = {}
    for face in bm.faces:
        c = face.calc_center_median()
        a = sum(v[F["armhole"]] for v in face.verts) / len(face.verts)
        if a > 0:
            panel[face] = "sleeve.L" if c.x > 0 else "sleeve.R"
        else:
            panel[face] = "front" if sum(v[F["side"]] for v in face.verts) < 0 else "back"
    for face in bm.faces:
        face.material_index = 0
        face.smooth = True
        face[pid] = PANELS[panel[face]]
    for edge in bm.edges:
        fs = edge.link_faces
        edge.seam = len(fs) == 2 and panel[fs[0]] != panel[fs[1]]
        if len(fs) == 2 and panel[fs[0]].startswith("sleeve") and panel[fs[0]] == panel[fs[1]]:
            if all(v[F["under"]] == 0.0 for v in edge.verts) and all(v[F["armhole"]] >= -1e-9 for v in edge.verts):
                edge.seam = True
    if spec["collar"]:
        collar(bm, panel, pid, mk, tree_skin, spec.get("collar_cut"))
    return finish(name, bm, panel, spec, mk, out, who, debug)


def collar(bm, panel, pid, mk, tree_skin, shape=None):
    """A shirt's collar on the neckline (tops v3, Nez 12-10: "make that collar more closed and bend around not keep it pointing
    up"): a low stand straight up round the neck, close to it, then the fall turned down over the stand and on down onto the
    shirt, lying on it all the way round: a little past the stand at the back, the points longest at the front, pointing down
    and a little out onto the chest. Only the top button is open, so the band's two ends stand a little apart at the throat.
    Its own panel, whose flat pattern is the strip unfolded: u along the neckline from the centre back, v up the stand and on
    over the fold, both in metres, so the plaid runs on over the fold as a real collar's does. `shape` changes the shirt's
    sizes: the polo's knit collar stands lower, has shorter points and is farther open."""
    size = dict(stand=0.018, reach=0.019, point=0.034, tap=(0.0055, 0.0085))
    size.update(shape or {})
    cu = bm.verts.layers.float.new("collar_u")  # layers first: a new layer leaves the vertices in hand stale
    cv = bm.verts.layers.float.new("collar_v")
    cloth = BVHTree.FromBMesh(bm)
    loop = max(boundary_loops(bm), key=lambda lp: sum(v.co.z for v in lp) / len(lp))
    cx = sum(v.co.x for v in loop) / len(loop)
    cy = sum(v.co.y for v in loop) / len(loop)
    tip = min(range(len(loop)), key=lambda j: loop[j].co.z if loop[j].co.y < cy and abs(loop[j].co.x - cx) < 0.03 else 9.0)
    loop = loop[tip:] + loop[:tip]
    up = Vector((0.0, 0.0, 1.0))
    # the band ends where the top button would close it, at the head of the small V; nothing of it goes on down the V
    tap = [float(smoothstep(size["tap"][0], size["tap"][1], abs(v.co.x - cx))) if v.co.y < cy else 1.0 for v in loop]
    keep = [j for j, t in enumerate(tap) if t > 0.5]
    ids = loop[keep[0]:keep[-1] + 1]
    count = len(ids)

    def off_skin(q, gap):
        for _ in range(3):
            sp, sn, _, _ = tree_skin.find_nearest(q)
            out = (q - sp).dot(sn)
            if out < gap:
                q = q + sn * (gap - out)
        return q

    def lie(q, gap):
        loc, nc, _, _ = cloth.find_nearest(q)
        if loc is None:
            return q
        if nc.dot(tree_skin.find_nearest(q)[1]) < 0:
            nc = -nc
        return off_skin(loc + nc * gap, gap + 0.002)

    def even(ring, times):
        for _ in range(times):
            ring = [ring[0]] + [(ring[j - 1] + 2 * ring[j] + ring[j + 1]) / 4 for j in range(1, count - 1)] + [ring[-1]]
        return ring

    if size.get("roll"):
        # The neckline itself smoothed: on him it turned a corner where its two cuts meet, and the collar stood up in a peak there.
        for v, q in zip(ids, even([v.co.copy() for v in ids], 60)):
            v.co = off_skin(q, 0.004)

    def hug(q, gap):
        """q pulled in to `gap` off the neck at its own height. The band is cut to the neck, not to the neckline under it:
        straight up from the neckline it stood out as a box round the neck, with two corners pointing up."""
        mid = Vector((cx, cy, q.z))
        away = Vector((q.x - cx, q.y - cy, 0.0))
        far = away.length
        hit = tree_skin.ray_cast(mid, away.normalized(), far)[0] if far > 1e-5 else None
        return q if hit is None else mid + away.normalized() * min(far, (hit - mid).length + gap)

    def clear(q, gap):
        """q kept `gap` over the shirt but not drawn onto it, as lie() does: a fall that hangs in the air."""
        loc, nc, _, _ = cloth.find_nearest(q)
        if loc is not None:
            if nc.dot(tree_skin.find_nearest(q)[1]) < 0:
                nc = -nc
            out = (q - loc).dot(nc)
            if out < gap:
                q = q + nc * (gap - out)
        return off_skin(q, gap)

    STAND = size["stand"]  # the band's height at the back; lower to its ends (a real band is cut so)
    stand_rows = [[], []]  # half way up, the top
    fold, over = [], [[], []]  # the fold, then the fall back down over the stand (top half, base)
    fall = [[], [], [], []]  # the fall on the shirt, out to its edge
    rolled = [[] for _ in range(6)]  # the polo's: the stand (2), the round fold (3), the edge of the fall
    if size.get("roll"):  # where the neckline is widest each side, and how far along it each point is
        wide = sorted((max(range(count), key=lambda j: ids[j].co.x), min(range(count), key=lambda j: ids[j].co.x)))
        along = np.concatenate([[0.0], np.cumsum([(ids[j].co - ids[j - 1].co).length for j in range(1, count)])])

    def outward(p):
        r = Vector((p.x - cx, p.y - cy, 0.0))
        return r.normalized() if r.length > 1e-5 else Vector((0, -1, 0))

    for j, v in enumerate(ids if size.get("roll") else []):
        # The polo's collar (Nez, 12-10: "it's the same piece but it folds downwards"): a high band round the neck, rolled over
        # at its top, and the fall dropping steeply outside it to an edge just over the shirt. The points go more out than down.
        p = v.co.copy()
        r = outward(p)
        front = float(smoothstep(0.0, 0.07, cy - p.y))
        h = STAND * (1.0 - size["front_low"] * front)
        if j < wide[0] or j > wide[1]:
            # From each side of the neck forward the band's top runs straight down to its end: following the neckline it stood
            # up in a peak on him.
            s, e = (wide[0], 0) if j < wide[0] else (wide[1], count - 1)
            part = float((along[j] - along[s]) / (along[e] - along[s]))
            high = [ids[k].co.z + STAND * (1.0 - size["front_low"] * float(smoothstep(0.0, 0.07, cy - ids[k].co.y))) for k in (s, e)]
            h = max(0.004, high[0] + (high[1] - high[0]) * part - p.z)
        a = off_skin(hug(p + up * h * 0.5, 0.007), 0.004)
        b = off_skin(hug(p + up * h, 0.0055), 0.004)
        nb = tree_skin.find_nearest(b)[1]
        nb = Vector((nb.x, nb.y, 0.0)).normalized() if Vector((nb.x, nb.y)).length > 1e-4 else r
        R = size["roll"] * (1.0 - 0.55 * float(smoothstep(0.6, 1.0, front)))  # the roll flattens into the ends
        top = [b + nb * R * out + up * R * high for out, high in ((0.25, 0.65), (0.95, 0.70), (1.50, 0.05))]
        # The lower edge: round the back it keeps `spread` out from the neckline; from each side of the neck it runs straight to
        # the point, which is `point` out from the band's end and `drop` under it. Curved, it pinched in half way down.
        edge = p + r * size["spread"]
        if j < wide[0] or j > wide[1]:
            tip_at = ids[e].co
            tip_end = tip_at + Vector((math.copysign(size["point"], tip_at.x - cx), 0.0, -size["drop"]))
            edge = (ids[s].co + outward(ids[s].co) * size["spread"]).lerp(tip_end, part)
        for row, q in zip(rolled, (a, b, *top, lie(edge, 0.006))):
            row.append(q)
    for v in [] if size.get("roll") else ids:
        p = v.co.copy()
        sn = tree_skin.find_nearest(p)[1]
        r = Vector((p.x - cx, p.y - cy, 0.0))
        r = r.normalized() if r.length > 1e-5 else Vector((0, -1, 0))
        front = float(smoothstep(0.0, 0.05, cy - p.y))  # 0 at the back and sides, 1 at the band's ends
        h = STAND * (1.0 - 0.4 * front)
        a = off_skin(hug(p + up * h * 0.5, 0.0055), 0.0035)
        b = off_skin(hug(p + up * h, 0.0035), 0.0035)
        stand_rows[0].append(a)
        stand_rows[1].append(b)
        nb = tree_skin.find_nearest(b)[1]
        nb = Vector((nb.x, nb.y, 0.0)).normalized() if Vector((nb.x, nb.y)).length > 1e-4 else r
        fold.append(b + nb * 0.0028 + up * 0.0025)
        over[0].append(off_skin(a + nb * 0.0048, 0.0085))
        over[1].append(p + nb * 0.004 + up * 0.001)
        # on down the shirt: down along it at the back and the chest, out along it over the shoulders; the points down and a
        # little out (a real collar's spread)
        reach = size["reach"] + size["point"] * front ** 3  # long only at the very ends: an even gain read as a round collar on him
        side = Vector((math.copysign(1.0, p.x - cx), 0.0, 0.0))
        q = over[1][-1]
        for k in range(4):
            n = cloth.find_nearest(q)[1] or sn
            if n.dot(tree_skin.find_nearest(q)[1]) < 0:
                n = -n
            td = (-up) - (-up).dot(n) * n
            tr = r - r.dot(n) * n
            td = td.normalized() if td.length > 1e-4 else tr.normalized()
            tr = tr.normalized() if tr.length > 1e-4 else td
            w = float(smoothstep(0.5, 0.9, abs(r.dot(n))))
            d = (1 - w) * tr + w * td + 0.3 * front * (side - side.dot(n) * n)
            q = lie(q + d.normalized() * reach / 4, 0.0042 + 0.0006 * k)
            fall[k].append(q)
    if size.get("roll"):
        # the band's rings smoothed round: on his thicker neck they bunched up behind
        ring = [even([off_skin(q, 0.004) for q in even(row, 30)], 6) for row in rolled[:5]]
        edge = even(rolled[5], 3)
        hang = [even([clear(ring[4][j].lerp(edge[j], t) + outward(ids[j].co) * bulge, 0.007) for j in range(count)], 3)
                for t, bulge in ((0.34, 0.003), (0.68, 0.0025))]
        rows = [[v.co.copy() for v in ids], *ring, *hang, edge]
        FALL = 5  # rows from here on are the fall: its outside is the side that shows
    else:
        rows = [[v.co.copy() for v in ids], even(stand_rows[0], 2), even(stand_rows[1], 2), even(fold, 2), even(over[0], 2),
                even(over[1], 2)] + [even(f, 5) for f in fall]
        rows[-4:] = [[lie(q, 0.0042 + 0.0006 * k) for q in row] for k, row in enumerate(rows[-4:])]
        FALL = 3
    # the flat pattern: u the way round from the centre back, v up the stand and on over the fold
    back = max(range(count), key=lambda j: ids[j].co.y - abs(ids[j].co.x - cx))
    arc = np.concatenate([[0.0], np.cumsum([(rows[0][j] - rows[0][j - 1]).length for j in range(1, count)])])
    arc -= arc[back]
    made = [ids] + [[bm.verts.new(q) for q in row] for row in rows[1:]]
    for j in range(count):
        down = 0.0
        for k, ring in enumerate(made):
            if k:
                down += (rows[k][j] - rows[k - 1][j]).length
            ring[j][cu] = arc[j]
            ring[j][cv] = down
    ring_mid = sum(rows[0], Vector()) / count
    faces, vote = [], 0.0
    for k in range(len(made) - 1):
        for j in range(count - 1):
            f = bm.faces.new([made[k][j], made[k][j + 1], made[k + 1][j + 1], made[k + 1][j]])
            f.normal_update()
            if k >= FALL:
                out = f.calc_center_median() - ring_mid
                out.z = max(out.z, 0.0) + 0.05
                vote += f.normal.dot(out.normalized()) * f.calc_area()
            f[pid] = PANELS["collar"]
            f.material_index = 0
            f.smooth = True
            panel[f] = "collar"
            faces.append(f)
    if vote < 0:  # one winding for the whole strip, the fall's outside out, so its normals stay smooth over the fold
        for f in faces:
            f.normal_flip()
    for e in bm.edges:
        fs = e.link_faces
        if len(fs) == 2 and (panel[fs[0]] == "collar") != (panel[fs[1]] == "collar"):
            e.seam = True
    bm.normal_update()


def neckline(nk, mk, tree):
    """The neckline as the field of an ellipsoid round the neck: its front point `front` m above the clavicles' height, its back
    point `back` m under the neck's base, its sides `side` m out from the neck."""
    zf = mk.clav.z + nk["front"]
    zb = mk.neck.z - nk["back"]
    hit_f = tree.ray_cast(Vector((0, -0.4, zf)), Vector((0, 1, 0)), 1.0)[0]
    hit_b = tree.ray_cast(Vector((0, 0.4, zb)), Vector((0, -1, 0)), 1.0)[0]
    yf, yb = hit_f.y, hit_b.y
    yc, zc = (yf + yb) / 2, (zf + zb) / 2
    c = 0.09
    b = abs(yb - yc) / math.sqrt(max(1e-6, 1 - ((zf - zc) / c) ** 2))
    # the side: the neck's half width at its base, and out by `side`
    hit_s = tree.ray_cast(Vector((0.3, yc, mk.neck.z + 0.035)), Vector((-1, 0, 0)), 1.0)[0]  # the neck itself, over the trapezius
    xs = hit_s.x + nk["side"]
    top = tree.ray_cast(Vector((xs, yc, 2.0)), Vector((0, 0, -1)), 2.0)[0]
    zs = top.z + nk["lift"]
    # tall enough that the sides, high on the trapezius, do not push the curve out wide (his neck sat in a scoop with c 0.09)
    c = max(c, 1.8 * abs(zs - zc), 1.8 * abs(zf - zc))
    b = abs(yb - yc) / math.sqrt(max(1e-6, 1 - ((zf - zc) / c) ** 2))
    a = xs / math.sqrt(max(1e-6, 1 - ((zs - zc) / c) ** 2))
    print("TOPS neckline: front %.3f, back %.3f, sides +-%.3f at %.3f (ellipsoid %.3f %.3f %.3f at y %.3f z %.3f)" % (zf, zb, xs, zs, a, b, c, yc, zc))
    # above the ellipsoid's middle everything goes (the neck's tube would come back outside it)
    # (and above the neckline's highest point, all of the neck's tube within a wider cylinder)
    upper = max(zf, zb, zs) + 0.004
    ring = lambda p: min((p.x / a) ** 2 + ((p.y - yc) / b) ** 2 + ((p.z - zc) / c) ** 2 - 1.0,
                         max((p.x / a) ** 2 + ((p.y - yc) / b) ** 2 - 1.0, (zc - p.z) * 20.0),
                         max((p.x / (1.4 * a)) ** 2 + ((p.y - yc) / (1.4 * b)) ** 2 - 1.0, (upper - p.z) * 20.0))
    if not nk.get("v"):
        return ring
    # a shirt worn open at the neck: a V down the front to the first button done up, `v_width` m apart at the neckline
    zv = zf - nk["v"]
    k = nk["v_width"] / nk["v"]
    print("TOPS the V: down to %.3f, %.3f m wide at the neckline" % (zv, 2 * nk["v_width"]))
    return lambda p: min(ring(p), max((abs(p.x) - k * (p.z - zv)) * 20.0, (zv - p.z) * 20.0, (p.y - yc) * 20.0))


# ---- unwrapping, atlas, maps ------------------------------------------------------------------------------------------------
def finish(name, bm, panel, spec, mk, out, P, debug):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    flat = mesh.uv_layers.new(name="UV_flat")
    mesh.uv_layers.new(name="UV_atlas")
    mesh.uv_layers.active = flat
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="CONFORMAL", margin=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    upright(obj, mk)
    where = atlas(obj)
    edges = outline(obj, mk)
    for e in edges:
        if e["kind"] != "seam" or len(e["verts"]) < 5:
            U = np.array(e["uv"])
            print("TOPS edge %s %s: %d points, %.3f m, from %s to %s" % (e["panel"], e["kind"], len(e["verts"]), np.linalg.norm(np.diff(U, axis=0), axis=1).sum(), U[0].round(3), U[-1].round(3)))
    shape_edges(obj, spec, edges, mk)
    features = construction(obj, spec, edges, where, mk)
    parts = hardware(obj, spec, mk)
    sewn_on(obj, spec, where, mk)
    lips(obj, spec, edges)
    if (spec.get("collar_cut") or {}).get("roll"):
        tuck(obj, mk)
    colours(obj, name)
    maps(name, where, features, out, P)
    print("TOPS %s: %d triangles, %d buttons" % (name, sum(len(f.vertices) - 2 for f in obj.data.polygons), parts))
    return obj


def tuck(obj, mk):
    """Puts under the collar whatever of the shirt came through the front of it: the corner where the neckline turns down into
    the V showed as a grey speck on each end of the polo's collar."""
    me = obj.data
    pid = [d.value for d in me.attributes["panel"].data]
    co = [v.co.copy() for v in me.vertices]
    collar = [list(f.vertices) for f in me.polygons if pid[f.index] == PANELS["collar"]]
    its = {i for f in collar for i in f}
    tree = BVHTree.FromPolygons(co, collar)
    out = Vector((0.0, -1.0, 0.35)).normalized()  # the way the front of the chest faces
    moved = 0
    for v in me.vertices:
        if v.index in its or abs(v.co.x) > 0.06 or v.co.y > mk.neck.y - 0.02 or v.co.z < mk.clav.z - 0.03:
            continue
        hit = tree.ray_cast(v.co - out * 0.0001, -out, 0.012)[0]
        if hit is not None:
            v.co = hit - out * 0.0015
            moved += 1
    me.update()
    print("TOPS tucked under the collar: %d points" % moved)


def sewn_on(obj, spec, where, mk):
    """The polo's pieces sewn on top of the shirt: the band that frames its open V, the tab at the V's foot and the pocket's two
    welts. Each is its own strip laid on the cloth, standing a little proud of it, so it catches the light as a second layer."""
    if not spec.get("trim") and not spec.get("pocket"):
        return
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    flat, at = bm.loops.layers.uv["UV_flat"], bm.loops.layers.uv["UV_atlas"]
    pid = bm.faces.layers.int["panel"]
    corner, scale, pos = where["front"]
    tree = BVHTree.FromPolygons([v.co.copy() for v in bm.verts],  # not the collar: the strips go under it
                                [[v.index for v in f.verts] for f in bm.faces if f[pid] != PANELS["collar"]])
    top = max(v.co.z for v in bm.verts if abs(v.co.x) < 0.04 and v.co.y < 0 and v.co.z < mk.neck.z + 0.05)
    foot = min((v.co.z for v in bm.verts if abs(v.co.x) < 0.006 and v.co.y < 0 and v.co.z > mk.chest.z and v.is_boundary), default=top)

    def strip(rows, lift, panel):
        place = {}

        def vert(x, z, high):
            hit, n, _, _ = tree.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 1.2)
            if hit is None:
                hit, n, _, _ = tree.find_nearest(Vector((x, -0.1, z)))
            if n.y > 0:
                n = -n
            v = bm.verts.new(hit + n * high)
            place[v] = (x, z)
            return v

        def face(vs, outward, smooth):
            f = bm.faces.new(vs)
            f.normal_update()
            if f.normal.dot(outward) < 0:
                f.normal_flip()
            f[pid], f.material_index, f.smooth = panel, 0, smooth
            for lp in f.loops:
                x, z = place[lp.vert]
                lp[flat].uv = (x, z)
                lp[at].uv = ((x - corner[0]) * scale + pos[0] + 0.005, (z - corner[1]) * scale + pos[1] + 0.005)

        up = [[vert(x, z, lift) for x, z in row] for row in rows]
        for i in range(len(up) - 1):
            for j in range(len(up[0]) - 1):
                face([up[i][j], up[i][j + 1], up[i + 1][j + 1], up[i + 1][j]], Vector((0, -1, 0)), True)
        n, m = len(up), len(up[0])
        round_ = [(0, j) for j in range(m)] + [(i, m - 1) for i in range(1, n)] + \
                 [(n - 1, j) for j in range(m - 2, -1, -1)] + [(i, 0) for i in range(n - 2, 0, -1)]
        down = [vert(*rows[i][j], 0.0003) for i, j in round_]
        middle = sum((up[i][j].co for i, j in round_), Vector()) / len(round_)
        for k in range(len(round_)):
            (i, j), (i2, j2) = round_[k], round_[(k + 1) % len(round_)]
            vs = [up[i][j], up[i2][j2], down[(k + 1) % len(round_)], down[k]]
            face(vs, (up[i][j].co + up[i2][j2].co) / 2 - middle, False)

    if spec.get("trim"):
        w, v, half = spec["trim"], spec["neck"]["v"], spec["neck"]["v_width"]
        for s in (1, -1):
            rows = []
            for i in range(17):
                z = foot + (v + 0.012) * i / 16  # on up under the collar: ending at the neckline it left a gap
                inner = half * min(1.0, max(0.0, z - foot) / v) + 0.0012
                rows.append([(s * (inner + w * k / 3), z) for k in range(4)])
            strip(rows, 0.0030, PANELS["placket"])
        strip([[(-w - 0.001 + (2 * w + 0.002) * k / 6, foot - 0.020 + 0.023 * i / 4) for k in range(7)] for i in range(5)],
              0.0040, PANELS["placket"])
    pk = spec.get("pocket")
    if pk:
        for low in (0.0, 0.0150):  # two welts, the slit between them
            strip([[(pk["x"] - pk["width"] / 2 + pk["width"] * k / 16, foot - pk["drop"] - low - 0.0110 * i / 2) for k in range(17)]
                   for i in range(3)], 0.0052, PANELS["pocket"])
    bm.to_mesh(me)
    bm.free()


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


def outline(obj, mk):
    """The garment's edges as polylines, each in 3D and in its panel's flat coordinates: free edges (neck, hem, cuffs) and the
    seams, per panel."""
    me = obj.data
    pid = me.attributes["panel"].data
    flat = me.uv_layers["UV_flat"].data
    names = {v: n for n, v in PANELS.items()}
    owner, us = {}, {}
    for f in me.polygons:
        us.setdefault(pid[f.index].value, []).extend(flat[i].uv[0] for i in f.loop_indices)
    mid = {k: (min(u) + max(u)) / 2 for k, u in us.items()}
    for f in me.polygons:
        ls = list(f.loop_indices)
        for j, li in enumerate(ls):
            a, b = me.loops[li].vertex_index, me.loops[ls[(j + 1) % len(ls)]].vertex_index
            owner.setdefault((min(a, b), max(a, b)), []).append((pid[f.index].value, li, ls[(j + 1) % len(ls)], a))
    segs = {}
    for key, users in owner.items():
        for k, la, lb, a in users:
            others = [u for u in users if u[0] != k]
            if len(users) == 1:
                kind = "free"
            elif others:
                kind = "seam"
            elif len(users) == 2 and cut(users, flat):  # the sleeve's underarm: one panel, sewn to itself; a chain each side
                kind = "seam<" if flat[la].uv[0] + flat[lb].uv[0] < 2 * mid[k] else "seam>"
            else:
                continue
            ua, ub = flat[la].uv[:], flat[lb].uv[:]
            va, vb = me.loops[la].vertex_index, me.loops[lb].vertex_index
            segs.setdefault((names[k], kind), []).append(((va, ua), (vb, ub)))
    co = [v.co.copy() for v in me.vertices]
    out = []
    for (pan, kind), ss in segs.items():
        nxt = {}
        for (va, ua), (vb, ub) in ss:
            nxt.setdefault(va, []).append((vb, ua, ub))
            nxt.setdefault(vb, []).append((va, ub, ua))
        seen = set()
        for start in list(nxt):
            if start in seen:
                continue
            # walk both ways from an end if there is one
            ends = [v for v in nxt if len(nxt[v]) == 1 and v not in seen]
            first = start
            line_v, line_u = [first], []
            seen.add(first)
            cur = first
            while True:
                go = [(w, ua, ub) for w, ua, ub in nxt[cur] if w not in seen]
                if not go:
                    break
                w, ua, ub = go[0]
                if not line_u:
                    line_u.append(ua)
                line_u.append(ub)
                line_v.append(w)
                seen.add(w)
                cur = w
            # and the other way from the start
            cur = first
            while True:
                go = [(w, ua, ub) for w, ua, ub in nxt[cur] if w not in seen]
                if not go:
                    break
                w, ua, ub = go[0]
                line_u.insert(0, ub)
                line_v.insert(0, w)
                seen.add(w)
                cur = w
            if len(line_v) < 3 or len(line_u) != len(line_v):
                continue
            pts3 = [co[v] for v in line_v]
            zmean = sum(p.z for p in pts3) / len(pts3)
            if kind == "free":
                where = "cuff" if pan.startswith("sleeve") else ("neck" if zmean > mk.chest.z else "hem")
            else:
                where = "seam"
            out.append(dict(panel=pan, kind=where, verts=line_v, uv=tidy(line_u, pts3), z=zmean))
    return out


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


def shape_edges(obj, spec, edges, mk):
    """Shapes in the mesh along the edges: the neck's rib band stands a little proud, a cuff's band too."""
    me = obj.data
    co = np.array([v.co[:] for v in me.vertices])
    nrm = np.array([v.normal[:] for v in me.vertices])
    lift = np.zeros(len(co))
    for e in edges:
        width = spec["rib"] if e["kind"] == "neck" else (spec["cuff"] if e["kind"] == "cuff" else 0.0)
        if not width:
            continue
        line = co[e["verts"]]
        d = np.min(np.linalg.norm(co[:, None, :] - line[None, :, :], axis=2), axis=1)  # every point of the edge: every other scalloped a narrow band (tops v3)
        band = np.clip(1.0 - (d - width) / 0.004, 0.0, 1.0)  # flat across the band, a soft step at its sewn edge
        lift = np.maximum(lift, band * (0.0012 if e["kind"] == "neck" else spec.get("cuff_lift", 0.0016)))
    co += nrm * lift[:, None]
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def construction(obj, spec, edges, where, mk):
    """The construction drawn on the detail map (garments/construction.py), in each panel's flat metres: seam ridges, the
    double-needle hems, the rib band at the neck, the cuffs, the placket and the pockets."""
    centre = {}
    me = obj.data
    pid = me.attributes["panel"].data
    flat = me.uv_layers["UV_flat"].data
    names = {v: n for n, v in PANELS.items()}
    for f in me.polygons:
        centre.setdefault(names[pid[f.index].value], []).extend(flat[i].uv[:] for i in f.loop_indices)
    centre = {k: np.mean(np.array(v), 0).tolist() for k, v in centre.items()}
    feats = []
    for e in edges:
        pan, pts, c = e["panel"], e["uv"], centre[e["panel"]]
        if e["kind"] == "seam":
            feats.append(dict(panel=pan, kind="ridge", pts=pts, offset=0.0025, width=0.0042, height=0.55, centre=c))
        elif e["kind"] == "neck" and spec["rib"]:
            feats.append(dict(panel=pan, kind="rib", pts=pts, width=spec["rib"], height=0.3, centre=c))
        elif e["kind"] == "neck":
            feats.append(dict(panel=pan, kind="stitch", type="single", pts=pts, offset=0.006, centre=c))
        elif e["kind"] == "cuff" and spec["cuff"] and (spec["rib"] or spec.get("cuff_rib")):
            feats.append(dict(panel=pan, kind="rib", pts=pts, width=spec["cuff"], height=0.3 if spec["rib"] else 0.7, pitch=0.002, centre=c))
            if spec.get("cuff_rib"):  # the polo's band is its own piece: the seam that joins it, stitched
                feats.append(dict(panel=pan, kind="ridge", pts=pts, offset=spec["cuff"], width=0.004, height=1.0, centre=c))
                feats.append(dict(panel=pan, kind="stitch", type="single", pts=pts, offset=spec["cuff"] + 0.0035, centre=c))
        elif e["kind"] == "cuff" and spec["cuff"]:  # a shirt's cuff: a band sewn on, stitched round
            feats.append(dict(panel=pan, kind="ridge", pts=pts, offset=spec["cuff"], width=0.004, height=0.7, centre=c))
            feats.append(dict(panel=pan, kind="stitch", type="single", pts=pts, offset=0.004, centre=c))
            feats.append(dict(panel=pan, kind="stitch", type="single", pts=pts, offset=spec["cuff"] - 0.004, centre=c))
        elif e["kind"] == "hem" and spec.get("band"):  # the polo's waistband: ribbed, joined on by a seam
            feats.append(dict(panel=pan, kind="rib", pts=pts, width=spec["band"], height=0.8, pitch=0.003, centre=c))
            feats.append(dict(panel=pan, kind="ridge", pts=pts, offset=spec["band"], width=0.005, height=1.0, centre=c))
            feats.append(dict(panel=pan, kind="stitch", type="single", pts=pts, offset=spec["band"] + 0.004, centre=c))
        else:  # a hem turned under and sewn with two needles
            feats.append(dict(panel=pan, kind="ridge", pts=pts, offset=0.0015, width=0.004, height=0.7, centre=c))
            feats.append(dict(panel=pan, kind="stitch", type="double", gap=0.0055, pts=pts, offset=0.019, centre=c))
    pl = spec["placket"]
    if pl:  # the front's placket, from the neck down (the henley's short, the shirt's to the hem)
        top = max((u[1] for e in edges if e["kind"] in ("neck", "seam") and e["panel"] == "front" for u in e["uv"] if abs(u[0]) < 0.06),
                  default=mk.clav.z)
        neck_front = min((u[1] for e in edges if e["kind"] == "neck" and e["panel"] == "front" for u in e["uv"] if abs(u[0]) < 0.02), default=top)
        v_foot = neck_front  # the foot of the open V; the placket itself starts at the neckline above it
        neck_front += spec["neck"].get("v", 0.0)
        bottom = neck_front - pl["length"] if pl["length"] else min(u[1] for e in edges if e["kind"] == "hem" and e["panel"] == "front" for u in e["uv"]) + 0.002
        w = pl["width"] / 2
        feats.append(dict(panel="front", kind="patch", pts=[[-w, neck_front], [w, neck_front], [w, bottom], [-w, bottom]], height=0.8,
                          inset=0.0035, stitch="single"))
        feats.append(dict(panel="front", kind="stitch", type="single", pitch=0.0026, pts=[[0.0, v_foot], [0.0, bottom]]))
        if pl["length"]:  # the henley's placket ends in a box stitch with a bar across its foot (tops v3)
            b, i = bottom + 0.0035, w - 0.0035
            feats.append(dict(panel="front", kind="stitch", type="single", pitch=0.002,
                              pts=[[-i, b], [i, b], [i, b + 0.009], [-i, b + 0.009], [-i, b], [i, b + 0.009]]))
            feats.append(dict(panel="front", kind="bartack", at=[0.0, bottom + 0.0015], dir=[1.0, 0.0], length=2 * w - 0.004, width=0.0026))
            feats.append(dict(panel="front", kind="ridge", pts=[[-w, bottom], [w, bottom]], width=0.003, height=0.8, centre=[0.0, bottom + 0.05]))
            for k in range(pl.get("open", 0)):  # the undone buttons' holes, on the flap across the opening from them
                z = neck_front - 0.016 - 0.045 * k
                part = spec["neck"].get("v_width", 0.0) * max(0.0, z - v_foot) / max(spec["neck"].get("v", 0.0), 1e-6)
                feats.append(dict(panel="front", kind="buttonhole", at=[part + 0.0085, z], dir=[0.0, 1.0], length=0.012))
    pk = spec.get("pocket")
    if pk:  # the polo's pocket stitched round, so that it reads from a few metres
        foot = min((u[1] for e in edges if e["kind"] == "neck" and e["panel"] == "front" for u in e["uv"] if abs(u[0]) < 0.02),
                   default=mk.clav.z - spec["neck"]["v"])
        x0, x1 = pk["x"] - pk["width"] / 2 - 0.004, pk["x"] + pk["width"] / 2 + 0.004
        z0, z1 = foot - pk["drop"] + 0.004, foot - pk["drop"] - 0.030
        feats.append(dict(panel="front", kind="patch", pts=[[x0, z0], [x1, z0], [x1, z1], [x0, z1]], height=1.4, inset=0.0022, stitch="single"))
    if spec.get("shirt"):  # the shirt: two chest pockets, a yoke across the back
        for sx in (1, -1):
            cx, cz = sx * 0.085, mk.chest.z + 0.005
            pw, ph = 0.06, 0.07
            feats.append(dict(panel="front", kind="patch", pts=[[cx - pw, cz], [cx + pw, cz], [cx + pw, cz - ph], [cx, cz - ph - 0.012], [cx - pw, cz - ph]],
                              height=0.9, inset=0.004, stitch="single"))
            feats.append(dict(panel="front", kind="patch", pts=[[cx - pw - 0.003, cz + 0.006], [cx + pw + 0.003, cz + 0.006], [cx + pw + 0.003, cz - 0.03],
                                                              [cx, cz - 0.04], [cx - pw - 0.003, cz - 0.03]], height=1.2, inset=0.004, stitch="single"))
        yz = mk.shoulder[1].z - 0.075
        feats.append(dict(panel="back", kind="ridge", pts=[[-0.3, yz], [0.3, yz]], width=0.004, height=0.6, centre=[0, 0]))
        feats.append(dict(panel="back", kind="stitch", type="double", gap=0.005, pts=[[-0.3, yz - 0.004], [0.3, yz - 0.004]]))
    return feats


def hardware(obj, spec, mk):
    """Buttons (material 1): the henley's three down its placket, the shirt's down its front and one on each cuff."""
    pl = spec["placket"]
    if not pl:
        return 0
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    tree = BVHTree.FromBMesh(bm)
    uvs = [bm.loops.layers.uv[k] for k in bm.loops.layers.uv.keys()]
    top = max(v.co.z for v in bm.verts if abs(v.co.x) < 0.01 and v.co.y < 0 and v.co.z < mk.neck.z + 0.05)
    neck_front = min((v.co.z for v in bm.verts if abs(v.co.x) < 0.006 and v.co.y < 0 and v.co.z > mk.chest.z and v.is_boundary), default=top)
    bottom = neck_front - pl["length"] if pl["length"] else min(v.co.z for v in bm.verts if abs(v.co.x) < 0.01 and v.co.y < 0) + 0.06
    v = spec["neck"].get("v", 0.0)
    if pl["length"]:  # the henley: the placket's length from the neckline, above the open V
        bottom = neck_front + v - pl["length"]
    first = neck_front + v - 0.016
    zs = [first - k * (first - bottom - 0.014) / max(1, pl["buttons"] - 1) for k in range(pl["buttons"])] if pl["length"] else \
        [neck_front - 0.012 - k * (neck_front - 0.012 - bottom) / max(1, pl["buttons"] - 1) for k in range(pl["buttons"])]  # the first done up just under the open V
    # an undone button sits on the under flap, beside the opening, its buttonhole across it on the other side
    foot = neck_front  # the foot of the open V: above it the flaps part, `v_width` apart each side at the neckline
    gap = lambda z: spec["neck"].get("v_width", 0.0) * max(0.0, z - foot) / max(v, 1e-6)
    places = [(Vector((-(gap(z) + 0.0085) if k < pl.get("open", 0) else 0.0, -0.5, z)), Vector((0, 1, 0))) for k, z in enumerate(zs)]
    size = 1.3 if pl["length"] else 1.12  # tops v3: buttons were too small to see in the game
    profile = [(r * size, h * size) for r, h in BUTTON]
    made = 0
    for origin, ray in places:
        hit, normal, _, _ = tree.ray_cast(origin, ray, 1.0)
        if hit is None:
            continue
        zax = normal if normal.y < 0 else -normal
        xax = Vector((1, 0, 0)) - zax * zax.x
        xax.normalize()
        yax = zax.cross(xax)
        frame = Matrix(((xax.x, yax.x, zax.x, 0), (xax.y, yax.y, zax.y, 0), (xax.z, yax.z, zax.z, 0), (0, 0, 0, 1)))
        frame.translation = hit + zax * 0.0012
        for f in lathe(bm, profile, 14, frame):
            f.material_index = 1
            for lp in f.loops:
                for layer in uvs:
                    lp[layer].uv = (0.0, 0.0)
        made += 1
    bm.to_mesh(me)
    bm.free()
    if len(me.materials) < 2:
        while len(me.materials) < 2:
            me.materials.append(bpy.data.materials.get("cloth") or bpy.data.materials.new("cloth"))
    return made


BUTTON = [(0.0055, 0.0), (0.0055, 0.0009), (0.0052, 0.0017), (0.0040, 0.0020), (0.0031, 0.0017), (0.0026, 0.0011), (0.0012, 0.0010), (0.0, 0.0011)]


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


def lips(obj, spec, edges):
    """Every free edge turned under: a rim the cloth's thickness deep, then the turned-back allowance lying inside (a hem, the
    neck band's inside, a cuff). The cloth has an edge you can see, not a paper-thin one."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    flat = bm.loops.layers.uv["UV_flat"]
    at = bm.loops.layers.uv["UV_atlas"]
    thick = spec.get("thick", 0.0022 if spec["rib"] else 0.0016)
    zmax = max(v.co.z for v in bm.verts)
    surface = BVHTree.FromBMesh(bm)  # the cloth before its rims: the allowance is laid under it
    panel_of = bm.faces.layers.int["panel"]
    for vs in boundary_loops(bm):
        if len(vs) < 6 or any(f.material_index == 1 for f in vs[0].link_faces):  # a button's rim lies on the cloth
            continue
        if any(f[panel_of] in (PANELS["placket"], PANELS["pocket"]) for f in vs[0].link_faces):  # so does a sewn-on strip's
            continue
        n = len(vs)
        neck = sum(v.co.z for v in vs) / n > zmax - 0.12
        # an open placket's edges are two layers of cloth and more: thicker there, so the two flaps read as layers (tops v3)
        vw = spec["neck"].get("v_width", 0.0) if spec["neck"].get("v") else 0.0
        depth = 0.012 if neck else spec.get("turn", 0.016)  # how much is turned under
        inner, back, uv_in, at_in = [], [], [], []
        for j, v in enumerate(vs):
            tang = (vs[(j + 1) % n].co - vs[j - 1].co).normalized()
            nrm = v.normal
            side = tang.cross(nrm).normalized()
            fc = sum((f.calc_center_median() for f in v.link_faces), Vector()) / max(1, len(v.link_faces))
            if side.dot(fc - v.co) < 0:
                side = -side
            p1 = v.co - nrm * (0.0036 if neck and vw and v.co.y < 0 and abs(v.co.x) < vw + 0.004 else thick)
            inner.append(p1)
            # under the cloth, not straight in along `side`: at a sharp corner (a collar's point, the foot of a V) that stuck out
            # as a spike (tops v3); and shallower there, as a real point's allowance is trimmed
            a, b = (v.co - vs[j - 1].co), (vs[(j + 1) % n].co - v.co)
            turn = a.normalized().dot(b.normalized()) if a.length > 1e-6 and b.length > 1e-6 else 1.0
            q = p1 + side * depth * (0.25 + 0.75 * float(smoothstep(-0.3, 0.8, turn)))
            loc, nc, _, _ = surface.find_nearest(q)
            if loc is not None:
                nc = nc if nc.dot(nrm) >= 0 else -nc
                q = loc - nc * thick
            back.append(q)
            lp = v.link_loops[0]
            # the turned-back allowance carries on the fabric's pattern inwards: with the edge's UV on all of it, one texel was
            # drawn across it in streaks, which showed at the back of the neck as a jagged grey band (S118 tops v2)
            loops = [l for f in v.link_faces for l in f.loops]
            mf = sum((l[flat].uv for l in loops), Vector((0.0, 0.0))) / len(loops) - lp[flat].uv
            ma = sum((l[at].uv for l in loops), Vector((0.0, 0.0))) / len(loops) - lp[at].uv
            reach = max((fc - v.co).length, 1e-6)
            uv_in.append((lp[flat].uv.copy(), lp[flat].uv + mf * (depth / reach)))
            at_in.append((lp[at].uv.copy(), lp[at].uv + ma * (depth / reach)))
        inner = [bm.verts.new(p) for p in inner]
        back = [bm.verts.new(p) for p in back]
        for j in range(n):
            k = (j + 1) % n
            for quad in ((vs[j], vs[k], inner[k], inner[j]), (inner[j], inner[k], back[k], back[j])):
                try:
                    f = bm.faces.new(quad)
                except ValueError:
                    continue
                f.smooth = True
                f.material_index = 0
                for lp in f.loops:
                    q = quad.index(lp.vert)
                    jj = j if q in (0, 3) else k
                    far = 1 if lp.vert is back[jj] else 0
                    lp[flat].uv = uv_in[jj][far]
                    lp[at].uv = at_in[jj][far]
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()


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


def upright(obj, mk):
    """Each panel's flat pattern at its true size in metres, upright: the torso's v is the height, lined up across the side
    seams; a sleeve's v runs up the arm to the shoulder."""
    me = obj.data
    pid = me.attributes["panel"].data
    uv = me.uv_layers["UV_flat"].data
    co = np.array([v.co[:] for v in me.vertices])
    for k in set(p.value for p in pid) - {PANELS["collar"]}:
        faces = [f for f in me.polygons if pid[f.index].value == k]
        loops = [li for f in faces for li in f.loop_indices]
        U = np.array([uv[li].uv[:] for li in loops])
        X = np.array([co[me.loops[li].vertex_index] for li in loops])
        a3 = sum(f.area for f in faces)
        a2 = 0.0
        gz = np.zeros(2)
        sign = 0.0
        for f in faces:
            ls = list(f.loop_indices)
            for j in range(1, len(ls) - 1):
                p0, p1, p2 = (np.array(uv[ls[q]].uv[:]) for q in (0, j, j + 1))
                d1, d2 = p1 - p0, p2 - p0
                cr = d1[0] * d2[1] - d1[1] * d2[0]
                a2 += abs(cr) / 2
                sign += cr
                x0, x1, x2 = (co[me.loops[ls[q]].vertex_index] for q in (0, j, j + 1))
                target = (lambda x: x[2]) if k in (0, 1) else (lambda x, s=1 if k == 2 else -1: -arm_frame(Vector(x), s, mk)[0])
                t1, t2 = target(x1) - target(x0), target(x2) - target(x0)
                m = np.array([[d1[0], d1[1]], [d2[0], d2[1]]])
                if abs(np.linalg.det(m)) > 1e-12:
                    gz += np.linalg.solve(m, np.array([t1, t2])) * abs(cr)
        scale = math.sqrt(a3 / max(a2, 1e-12))
        flip = -1.0 if sign < 0 else 1.0
        U = U * np.array([flip, 1.0])
        gz = gz * np.array([flip, 1.0])
        ang = math.atan2(gz[0], gz[1])  # turn the gradient of the height onto +v
        R = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
        U = U @ R.T * scale
        if k in (0, 1):
            U[:, 1] += np.mean(X[:, 2] - U[:, 1])
            mid = np.abs(X[:, 0]) < 0.01
            U[:, 0] -= np.mean(U[mid, 0]) if mid.any() else np.mean(U[:, 0])
            if k == 1:
                U[:, 0] *= 1  # the back seen from outside: x runs the other way, which the weave does not mind
        else:
            U -= U.mean(0)
        for li, q in zip(loops, U):
            uv[li].uv = q
    if "collar_u" in me.attributes:  # the collar: its strip unfolded, lined up with the back panel at the centre back
        cu, cv = me.attributes["collar_u"].data, me.attributes["collar_v"].data
        top = max(co[me.loops[li].vertex_index][2] for f in me.polygons if pid[f.index].value == PANELS["back"] for li in f.loop_indices)
        for f in me.polygons:
            if pid[f.index].value == PANELS["collar"]:
                for li in f.loop_indices:
                    i = me.loops[li].vertex_index
                    uv[li].uv = (cu[i].value, top + cv[i].value)


# ---- the run ---------------------------------------------------------------------------------------------------------------------
def load_bottoms(dice, P):
    """The bottoms the tops go over, as dress.py brings them in (glb, transforms applied). Their legs are not swung by the solver."""
    made = []
    for name in ("jeans2", "skirt"):
        path = f"{dice}/finished/{P}/{P}_{name}_game.glb"
        if not os.path.exists(path):
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
        obj = next(o for o in new if o.type == "MESH")
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        for o in bpy.data.objects:
            o.select_set(o == obj)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        for o in new:
            if o != obj:
                bpy.data.objects.remove(o)
        obj.name = obj.data.name = name
        made.append(obj)
    return made


def main():
    """blender -b --factory-startup --python tops.py -- <models/dice> [tee2 henley2 flannel2 polo2]  (DICE_WHO=male: his)
    Out: <dice>/finished/<P>/<P>_<name>_top.blend (the object, her rest pose, metres), _normal.png, _detail.png,
    _construction.json; dress.py takes the .blend in place of a sewn glb."""
    argv = sys.argv[sys.argv.index("--") + 1:]
    dice, names = argv[0], argv[1:] or list(SPECS)
    P = "his" if os.environ.get("DICE_WHO") == "male" else "her"
    out = f"{dice}/finished/{P}"
    os.makedirs(out, exist_ok=True)
    for name in names:
        bpy.ops.wm.open_mainfile(filepath=f"{dice}/{P}_rig.blend")
        rig = bpy.data.objects["root"]
        skin = bpy.data.objects[P + "_skin"]
        bottoms = load_bottoms(dice, P)
        obj = make(name, f"{dice}/{P}.blend", skin, rig, bottoms, out, P)
        keep = f"{out}/{P}_{name}_top.blend"
        bpy.data.libraries.write(keep, {obj}, fake_user=True, compress=True)
        print("TOPS wrote", keep)


if __name__ == "__main__":
    main()
