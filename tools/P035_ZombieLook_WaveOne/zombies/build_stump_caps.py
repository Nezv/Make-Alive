"""P038 [ZOM-04 / S055]: dismemberment stump caps + severed-limb end caps, Female and Male MetaHuman rigs (Blender only).

Run:  python tools\
ight\\turn.py -- <blender.exe> -b -P tools\\P035_ZombieLook_WaveOne\\zombies\\build_stump_caps.py -- [build|sheet|all]

Five cuts per sex (rig space: metres, Z up, the body faces -Y, the character's left is +X):
  HeadNeck  neck_01 -> neck_02, 40 % along          (cut in the head+neck mesh `her.blend` / `his.blend`)
  ArmL/R    upperarm -> lowerarm, mid                 (cut in the rig skin)
  LegL/R    thigh -> calf, mid                        (cut in the rig skin)
For each cut two closed, watertight meshes are built from the skin's own cross-section at the cut plane:
  Stump_<cut>    sits on the body: its +Z points away from the body (distal; up for the neck).
  LimbCap_<cut>  sits on the flying piece: its +Z points back toward the body.
Both: back plate + skin skirt that overlaps 12 mm of limb (outside the skin by 0.2 %-1 %, so any ragged truncation
edge is covered), torn skin rim with flaps, the skin's inner wall, a domed wet muscle section, and a snapped
hollow bone with a dark marrow cone (the neck also has a windpipe stub). Origin = the cut point, +Z = outward,
rim plane = XY. LOD0 <= 450 triangles, LOD1 ~240, LOD2 ~135, LOD3 <= 80. Materials: MI_Stump_Skin / _Flesh / _Bone / _Marrow.
UV0 = box projection in metres (tiling textures go straight on); vertex colour `Col` carries a base colour per region.

Outputs: assets/zombies/stumps/{F,M}/SM_Stump_*_LOD0-3.fbx + SM_LimbCap_*, stump_caps.json (cut frames, bone, tris,
checks), stump_caps_master.blend; work/gated/zombies/stumps_sheet_3x2.png + stumps_report.md.
"""
import json
import math
import os
import sys
import time

import numpy as np

try:
    import bmesh
    import bpy
    from mathutils import Matrix, Vector
except ImportError:     # --compose runs in plain Python (Pillow)
    bpy = None

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUTA = os.path.join(ROOT, "assets", "zombies", "stumps")
OUTG = os.path.join(ROOT, "work", "gated", "zombies")
WORK = os.path.join(OUTG, "work_stumps")
RIGS = {"F": os.path.join(ROOT, "models", "dice", "her_rig.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his_rig.blend")}
PLAIN = {"F": os.path.join(ROOT, "models", "dice", "her.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his.blend")}

SEAL_PNG = os.path.join(ROOT, "work", "gated", "zombies", "work_stumps", f"seal_{os.getpid()}.png")
DIST = float(os.environ.get("STUMP_DIST", "1"))
SKIRT = 0.012   # how far the skirt reaches back onto the limb
# name: (bone head, bone toward, fraction along, source mesh, bone radius / mean contour radius, spine offset toward the back)
CUTS = {
    "HeadNeck": ("neck_01", "neck_02", 0.40, "plain", 0.26, 0.10),
    "ArmL": ("upperarm_l", "lowerarm_l", 0.50, "rig", 0.28, 0.0),
    "ArmR": ("upperarm_r", "lowerarm_r", 0.50, "rig", 0.28, 0.0),
    "LegL": ("thigh_l", "calf_l", 0.50, "rig", 0.25, 0.0),
    "LegR": ("thigh_r", "calf_r", 0.50, "rig", 0.25, 0.0),
}
# LOD: ring count N, bone sides M, which rings are kept, marrow cone, windpipe
LODS = [
    dict(N=24, M=12, rings=("R0", "R1", "R2", "R3", "R4", "R5"), marrow=True, trachea=8),
    dict(N=16, M=8, rings=("R0", "R1", "R2", "R3", "R4", "R5"), marrow=True, trachea=0),
    dict(N=14, M=8, rings=("R0", "R2", "R4"), marrow=True, trachea=0),
    dict(N=8, M=6, rings=("R0", "R2", "R4"), marrow=False, trachea=0),
]
# base = the MetaHuman as it is (survivors); zombie = the gaunt body of ref_body_zombie.jpg: limbs and neck thinned around
# the cut axis (radius x `thin`), bone cores a larger share of the thin limb, a flatter muscle dome, a thinner skin ring.
STYLES = {"base": dict(thin=None, bone=1.0, dome=1.0, skin=1.0),
          "zombie": dict(thin=None, use_zombie_body=True, bone=1.3, dome=0.55, skin=0.75)}
MATS = ["MI_Stump_Skin", "MI_Stump_Flesh", "MI_Stump_Bone", "MI_Stump_Marrow"]
SKIN, FLESH, BONE, MARROW = 0, 1, 2, 3
COL = {SKIN: (0.62, 0.45, 0.38), FLESH: (0.30, 0.03, 0.03), BONE: (0.80, 0.76, 0.64), MARROW: (0.14, 0.02, 0.02)}


# ------------------------------------------------------------------------------------------------------ rig + slicing
def mesh_arrays(obj):
    me = obj.data
    V = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    tris = []
    for p in me.polygons:
        vs = list(p.vertices)
        for k in range(1, len(vs) - 1):
            tris.append((vs[0], vs[k], vs[k + 1]))
    return V, np.array(tris, dtype=np.int64)


def load_rig(sex, variant="zombie"):
    """Opens the rig file; returns (rig-skin verts, tris, plain head+neck body verts, tris, bone heads dict)."""
    bpy.ops.wm.open_mainfile(filepath=RIGS[sex])
    skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
    rig = bpy.data.objects["root"]
    sv, st = mesh_arrays(skin)
    heads = {b.name: np.array(b.head_local[:]) for b in rig.data.bones}
    gname = {g.index: g.name for g in skin.vertex_groups}
    dom = []
    for v in skin.data.vertices:
        dom.append(gname[max(v.groups, key=lambda g: g.weight).group] if len(v.groups) else "")
    parent = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
    heads["__dom"] = dom
    heads["__parent"] = parent
    with bpy.data.libraries.load(PLAIN[sex]) as (src, dst):
        dst.meshes = [m for m in src.meshes]
    mesh = max(dst.meshes, key=lambda m: len(m.vertices))
    ob = bpy.data.objects.new("plain_tmp", mesh)
    pv, pt = mesh_arrays(ob)
    bpy.data.objects.remove(ob)
    zb_path = os.path.join(ROOT, "assets", "zombies", "body", f"ZombieBody_{sex}.npz")
    if STYLES[variant].get("use_zombie_body") and os.path.exists(zb_path):
        zb = np.load(zb_path)
        pv = (zb["rest"] + zb["gaunt"]).astype(float)
        sv = pv[:len(sv)].copy()
        for bn, h in zip(zb["bone_names"], zb["heads"]):
            heads[str(bn)] = h.astype(float)
    for o in bpy.data.objects:      # the rig file's own skin and armature stay out of the pictures; we draw the cut copies
        o.hide_render = True
        o.hide_viewport = True
    return sv, st, pv, pt, heads


def slice_loop(V, T, O, A, pick="outer"):
    """The closed contour of the mesh at the plane (O, A) that encloses O; returns the ordered 3D points or None."""
    d = (V - O) @ A
    s = d > 0
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    cross = (s[a] != s[b]) | (s[b] != s[c])
    segs = []
    pts = {}

    def pt(i, j):
        key = (min(i, j), max(i, j))
        if key not in pts:
            t = d[i] / (d[i] - d[j])
            pts[key] = V[i] + (V[j] - V[i]) * t
        return key

    for tri in T[cross]:
        keys = []
        for i, j in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            if s[i] != s[j]:
                keys.append(pt(i, j))
        if len(keys) == 2 and keys[0] != keys[1]:
            segs.append(keys)
    adj = {}
    for k0, k1 in segs:
        adj.setdefault(k0, []).append(k1)
        adj.setdefault(k1, []).append(k0)
    seen = set()
    loops = []
    for start in adj:
        if start in seen:
            continue
        loop = [start]
        seen.add(start)
        cur = start
        prev = None
        while True:
            nxt = [n for n in adj[cur] if n != prev and n not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            seen.add(cur)
            loop.append(cur)
        if len(loop) >= 8:
            loops.append(np.array([pts[k] for k in loop]))
    # the loop that encloses O
    Ax = np.cross(A, [0.3, 0.5, 0.8])
    Ax /= np.linalg.norm(Ax)
    Ay = np.cross(A, Ax)
    enclosing = []
    for lp in loops:
        xy = np.stack([(lp - O) @ Ax, (lp - O) @ Ay], 1)
        if point_in_poly(0.0, 0.0, xy):
            x, y = xy[:, 0], xy[:, 1]
            area = abs((x * np.roll(y, -1) - np.roll(x, -1) * y).sum()) / 2
            enclosing.append((area, lp))
    if pick == "all":
        return enclosing
    if not enclosing:
        return None
    return max(enclosing, key=lambda e: e[0])[1]      # the outermost: the skin, not a shell inside it


def point_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def frame_for(A, side_hint=(1.0, 0.0, 0.0)):
    """Right-handed frame with +Z = A; X = character-left projected off A."""
    z = np.array(A, float) / np.linalg.norm(A)
    x = np.array(side_hint[:], float)
    x = x - z * (x @ z)
    if np.linalg.norm(x) < 0.3:
        x = np.array([0, 1.0, 0]) - z * z[1]
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return x, y, z


def contour_polar(loop3, O, fx, fy, fz, n_dummy=None):
    """Loop in the frame at O -> (centre xy, function r(theta))."""
    xy = np.stack([(loop3 - O) @ fx, (loop3 - O) @ fy], 1)
    # area centroid
    x, y = xy[:, 0], xy[:, 1]
    x2, y2 = np.roll(x, -1), np.roll(y, -1)
    cr = x * y2 - x2 * y
    area = cr.sum() / 2
    cx = ((x + x2) * cr).sum() / (6 * area)
    cy = ((y + y2) * cr).sum() / (6 * area)
    c = np.array([cx, cy])
    rel = xy - c
    ang = np.arctan2(rel[:, 1], rel[:, 0])
    rad = np.hypot(rel[:, 0], rel[:, 1])
    order = np.argsort(ang)
    ang, rad = ang[order], rad[order]
    ang = np.concatenate([ang - 2 * math.pi, ang, ang + 2 * math.pi])
    rad = np.concatenate([rad, rad, rad])

    def r_of(theta):
        return np.interp(((np.asarray(theta) + math.pi) % (2 * math.pi)) - math.pi, ang, rad)
    return c, r_of, abs(area)


def thin_mesh(V, O, A, g, r_core, d_in=0.10, d_out=0.35):
    """Thins the limb around the axis (O, A): radius x g inside r_core, easing back to 1 by 2.5 r_core, and along the axis
    from d_in to d_out. This stands in for the gaunt morph (the real morph is a Mutable/DNA job); the caps are cut from it."""
    rel = V - O
    d = rel @ A
    perp = rel - np.outer(d, A)
    rho = np.linalg.norm(perp, axis=1)
    t = np.clip((rho - r_core) / (1.5 * r_core), 0, 1)
    fr = g + (1 - g) * (t * t * (3 - 2 * t))
    u = np.clip((np.abs(d) - d_in) / (d_out - d_in), 0, 1)
    fd = 1 - u * u * (3 - 2 * u)
    f = 1 + (fr - 1) * fd
    return O + np.outer(d, A) + perp * f[:, None]


# ------------------------------------------------------------------------------------------------------ noise shapes
class Shape:
    """Smooth angular noise: the same tear at every LOD."""

    def __init__(self, seed):
        rg = np.random.default_rng(seed)
        self.ph = rg.uniform(0, 2 * math.pi, 8)
        self.am = rg.uniform(0.4, 1.0, 8) / np.arange(1, 9) ** 0.6
        self.flaps = [(rg.uniform(0, 2 * math.pi), rg.uniform(0.35, 0.65), rg.uniform(0.004, 0.009)) for _ in range(3)]
        self.bone_phase = rg.uniform(0, 2 * math.pi)
        self.bone_ph = rg.uniform(0, 2 * math.pi, 4)
        self.dome_ph = rg.uniform(0, 2 * math.pi, 5)

    def g(self, th):
        th = np.asarray(th, float)
        out = np.zeros_like(th)
        for m in range(8):
            out += self.am[m] * np.cos((m + 1) * th + self.ph[m])
        return out / 1.6   # about -1..1

    def rim_height(self, th):
        th = np.asarray(th, float)
        h = 0.005 + 0.005 * (0.5 + 0.5 * self.g(th))
        for c, w, a in self.flaps:
            dth = np.abs(((th - c) + math.pi) % (2 * math.pi) - math.pi)
            t = np.clip(1 - dth / w, 0, 1)
            h = h + a * (t * t * (3 - 2 * t))
        return h

    def dome(self, th):
        th = np.asarray(th, float)
        return 0.0035 * sum(np.cos((i + 2) * th + self.dome_ph[i]) for i in range(5)) / 2.2

    def bone_top(self, ph):
        ph = np.asarray(ph, float)
        slope = 0.5 + 0.5 * np.cos(ph - self.bone_phase)
        jag = np.abs(np.sin(3 * ph + self.bone_ph[0])) - 0.5
        return 0.010 + 0.030 * slope + 0.016 * jag


# ------------------------------------------------------------------------------------------------------ mesh builder
class Build:
    def __init__(self):
        self.v = []
        self.col = []
        self.f = []     # (a, b, c, mat)

    def ring(self, pts, color):
        i0 = len(self.v)
        self.v.extend([tuple(p) for p in pts])
        cols = color if isinstance(color, list) else [color] * len(pts)
        self.col.extend(cols)
        return list(range(i0, i0 + len(pts)))

    def vert(self, p, color):
        self.v.append(tuple(p))
        self.col.append(color)
        return len(self.v) - 1

    def band(self, a, b, mat):
        """Equal-sized rings, both CCW seen from +Z; normal = tangent x (b - a)."""
        n = len(a)
        for i in range(n):
            j = (i + 1) % n
            self.f.append((a[i], a[j], b[j], mat))
            self.f.append((a[i], b[j], b[i], mat))

    def merge(self, a, b, mat, ang_a, ang_b):
        """Unequal rings (outer a, inner b), joined by walking both by angle."""
        na, nb = len(a), len(b)
        ia = ib = 0
        while ia < na or ib < nb:
            ta = (ia + 1) / na
            tb = (ib + 1) / nb
            if ia < na and (ib >= nb or ta <= tb):
                self.f.append((a[ia % na], a[(ia + 1) % na], b[ib % nb], mat))
                ia += 1
            else:
                self.f.append((a[ia % na], b[(ib + 1) % nb], b[ib % nb], mat))
                ib += 1

    def fan(self, ring, apex, mat, up=True):
        n = len(ring)
        for i in range(n):
            j = (i + 1) % n
            self.f.append((ring[i], ring[j], apex, mat) if up else (ring[j], ring[i], apex, mat))


def box_uv(co, tri):
    n = np.cross(co[1] - co[0], co[2] - co[0])
    ax = np.argmax(np.abs(n))
    keep = [k for k in range(3) if k != ax]
    return [(float(p[keep[0]]), float(p[keep[1]])) for p in co]


def make_cap(name, contour_fns, back, sh, bone_ratio, spine_off, lod, style=None, windpipe=False):
    """Builds one cap in its local frame (origin = cut point, +Z outward). Returns a bpy object.

    contour_fns: (c0, r0_fn, c1, r1_fn, rmean): contour at t=-SKIRT and at t=0 (local xy centre + radius function)."""
    style = style or STYLES["base"]
    sk = style["skin"]
    bone_ratio = bone_ratio * style["bone"]
    N, M = lod["N"], lod["M"]
    c0, r0, c1, r1, rmean = contour_fns
    th = np.arange(N) * 2 * math.pi / N
    cs, sn = np.cos(th), np.sin(th)
    fit = 1.012 + 1.0 * (1 / math.cos(math.pi / N) - 1)
    B = Build()
    h = sh.rim_height(th)
    zf = h - 0.0025
    # R0: back ring (t = -SKIRT), outside the skin
    rad0 = r0(th) * fit
    P0 = np.stack([c0[0] + rad0 * cs, c0[1] + rad0 * sn, np.full(N, -SKIRT)], 1)
    rad1 = r1(th) * fit
    P1 = np.stack([c1[0] + rad1 * cs, c1[1] + rad1 * sn, np.zeros(N)], 1)
    rn = -0.0015 * (0.5 + 0.5 * sh.g(th + 1.0)) * sk       # organic inward-clinging edge, never flaring out
    # rim: P2 stays flush at rad1 * fit so chords never dip inside the limb, then rolls gently inward onto the bulging muscle
    P2 = np.stack([c1[0] + (rad1 * fit) * cs, c1[1] + (rad1 * fit) * sn, h], 1)
    P3 = np.stack([c1[0] + (rad1 - 0.0035 * sk + rn) * cs, c1[1] + (rad1 - 0.0035 * sk + rn) * sn, h - 0.0010], 1)
    P4 = np.stack([c1[0] + (rad1 - 0.0080 * sk) * cs, c1[1] + (rad1 - 0.0080 * sk) * sn, zf], 1)
    dm = sh.dome(th)
    dome_h = (0.011 + 0.25 * h.mean()) * style["dome"]
    P5 = np.stack([c1[0] + 0.62 * (rad1 - 0.0080 * sk) * cs, c1[1] + 0.62 * (rad1 - 0.0080 * sk) * sn, zf + dome_h + dm], 1)
    skin_c, rim_c, wall_c = COL[SKIN], (0.72, 0.38, 0.34), (0.50, 0.16, 0.14)
    fl_dark, fl_mid = (0.09, 0.008, 0.008), (0.27, 0.025, 0.022)
    names = {"R0": P0, "R1": P1, "R2": P2, "R3": P3, "R4": P4, "R5": P5}
    cols = {"R0": skin_c, "R1": skin_c, "R2": rim_c, "R3": rim_c, "R4": fl_dark, "R5": fl_mid}
    kept = lod["rings"]
    idx = {}
    for k in kept:
        pts = names[k]
        if k == "R4" and "R3" not in kept:      # the low LODs fold the rim and the wall into one
            pts = np.stack([pts[:, 0], pts[:, 1], pts[:, 2]], 1)
        idx[k] = B.ring(pts, cols[k])
    # wet blood on the lower skin
    # back plate
    ctr0 = B.vert((c0[0], c0[1], -SKIRT - 0.002), skin_c)
    B.fan(idx[kept[0]], ctr0, SKIN, up=False)
    order = list(kept)
    mats = {("R0", "R1"): SKIN, ("R1", "R2"): SKIN, ("R0", "R2"): SKIN, ("R2", "R3"): SKIN, ("R3", "R4"): SKIN,
            ("R2", "R4"): SKIN, ("R4", "R5"): FLESH}
    for a, b in zip(order[:-1], order[1:]):
        B.band(idx[a], idx[b], mats[(a, b)])
    last = order[-1]
    # bone
    ctr = np.array(c1) + back * spine_off * rmean    # the spine sits toward the body's back
    Rb = bone_ratio * rmean
    zbase = float(zf.mean() + dome_h + 0.002)
    ph = np.arange(M) * 2 * math.pi / M
    # the bone base ring has to lie inside the last flesh ring
    clearance = 0.62 * (rad1.min() - 0.0080 * sk) - np.linalg.norm(ctr - np.array(c1)) - Rb * 1.12
    if clearance < 0.001:
        Rb = max(0.006, Rb - (0.001 - clearance) / 1.12)
    zr = zbase
    Pb0 = np.stack([ctr[0] + 1.12 * Rb * np.cos(ph), ctr[1] + 1.12 * Rb * np.sin(ph), np.full(M, zr)], 1)
    top = zbase + sh.bone_top(ph)
    Pb1 = np.stack([ctr[0] + Rb * np.cos(ph), ctr[1] + Rb * np.sin(ph), top], 1)
    Pb2 = np.stack([ctr[0] + 0.45 * Rb * np.cos(ph), ctr[1] + 0.45 * Rb * np.sin(ph), top - 0.003], 1)
    ib0 = B.ring(Pb0, (0.55, 0.40, 0.33))
    ib1 = B.ring(Pb1, COL[BONE])
    B.merge(idx[last], ib0, FLESH, th, ph)
    B.band(ib0, ib1, BONE)
    if lod["marrow"]:
        ib2 = B.ring(Pb2, (0.55, 0.30, 0.24))
        B.band(ib1, ib2, BONE)
        apex = B.vert((ctr[0], ctr[1], float(top.mean() - 0.018)), COL[MARROW])
        B.fan(ib2, apex, MARROW, up=True)
    else:
        apex = B.vert((ctr[0], ctr[1], float(top.mean() - 0.002)), COL[BONE])
        B.fan(ib1, apex, BONE, up=True)
    # windpipe stub (neck only): a small closed tube set into the flesh toward -y (the front)
    nt = lod["trachea"] if windpipe else 0
    if nt:
        tc = np.array(c1) - back * 0.40 * rmean
        rt = 0.17 * rmean
        pt_ = np.arange(nt) * 2 * math.pi / nt
        base = np.stack([tc[0] + rt * np.cos(pt_), tc[1] + rt * np.sin(pt_), np.full(nt, zbase - 0.020)], 1)
        mid = np.stack([tc[0] + rt * np.cos(pt_), tc[1] + rt * np.sin(pt_), np.full(nt, zbase + 0.006)], 1)
        tipo = np.stack([tc[0] + rt * np.cos(pt_), tc[1] + rt * np.sin(pt_), np.full(nt, zbase + 0.014)], 1)
        tipi = np.stack([tc[0] + 0.55 * rt * np.cos(pt_), tc[1] + 0.55 * rt * np.sin(pt_), np.full(nt, zbase + 0.012)], 1)
        tb = B.ring(base, (0.55, 0.30, 0.28))
        tm = B.ring(mid, (0.75, 0.6, 0.55))
        to = B.ring(tipo, (0.78, 0.66, 0.6))
        ti = B.ring(tipi, COL[MARROW])
        tapex = B.vert((tc[0], tc[1], zbase + 0.003), COL[MARROW])
        tbase_c = B.vert((tc[0], tc[1], zbase - 0.022), (0.55, 0.30, 0.28))
        B.fan(tb, tbase_c, FLESH, up=False)
        B.band(tb, tm, FLESH)
        B.band(tm, to, FLESH)
        B.band(to, ti, FLESH)
        B.fan(ti, tapex, MARROW, up=True)
    # object
    V = np.array(B.v)
    faces = [(a, b, c) for a, b, c, m in B.f]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in faces])
    me.update()
    for i, p in enumerate(me.polygons):
        p.material_index = B.f[i][3]
    uv = me.uv_layers.new(name="UV0")
    for p in me.polygons:
        co = np.array([V[i] for i in p.vertices])
        for li, uvc in zip(p.loop_indices, box_uv(co, p.vertices)):
            uv.data[li].uv = uvc
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for i, c in enumerate(B.col):
        ca.data[i].color = (c[0], c[1], c[2], 1.0)
    bm = bmesh.new()      # smooth shading with hard edges where the surface turns more than ~40 degrees
    bm.from_mesh(me)
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 1.35)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    for m in MATS:
        mat = bpy.data.materials.get(m) or make_material(m)
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def make_material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    nt.links.new(vc.outputs[0], bsdf.inputs["Base Color"])
    rough = {"MI_Stump_Skin": 0.55, "MI_Stump_Flesh": 0.16, "MI_Stump_Bone": 0.45, "MI_Stump_Marrow": 0.3}[name]
    bsdf.inputs["Roughness"].default_value = rough
    return mat


# ------------------------------------------------------------------------------------------------------ checks
def check_mesh(ob):
    """tris, watertight (every edge in two faces with opposite direction), signed volume, loose verts."""
    me = ob.data
    edges = {}
    vol = 0.0
    V = [np.array(v.co[:]) for v in me.vertices]
    tris = 0
    for p in me.polygons:
        vs = list(p.vertices)
        tris += len(vs) - 2
        for k in range(1, len(vs) - 1):
            a, b, c = V[vs[0]], V[vs[k]], V[vs[k + 1]]
            vol += a @ np.cross(b, c) / 6
        for i in range(len(vs)):
            e = (vs[i], vs[(i + 1) % len(vs)])
            edges.setdefault(e, 0)
            edges[e] += 1
    bad = 0
    for (a, b), n in edges.items():
        if n != 1 or edges.get((b, a), 0) != 1:
            bad += 1
    used = {i for p in me.polygons for i in p.vertices}
    return dict(tris=tris, verts=len(me.vertices), nonmanifold_edges=bad, volume_cm3=round(vol * 1e6, 2), loose=len(me.vertices) - len(used))


# ------------------------------------------------------------------------------------------------------ contexts
def poly_radius(pts, c, angles):
    """Radius of the polygon `pts` (2D, closed) along rays from c at `angles` (farthest crossing)."""
    out = np.zeros(len(angles))
    p = np.asarray(pts, float)
    q = np.roll(p, -1, axis=0)
    for i, a in enumerate(angles):
        d = np.array([math.cos(a), math.sin(a)])
        best = 0.0
        for p0, p1 in zip(p, q):
            e = p1 - p0
            den = d[0] * (-e[1]) - d[1] * (-e[0])
            if abs(den) < 1e-12:
                continue
            w = p0 - c
            t = (w[0] * (-e[1]) - w[1] * (-e[0])) / den
            u = (d[0] * w[1] - d[1] * w[0]) / den
            if t > 0 and -1e-9 <= u <= 1 + 1e-9:
                best = max(best, t)
        out[i] = best
    return out


def compute(sex, variant="zombie"):
    """Opens the rig and builds every cap at every LOD. Returns the context."""
    sv, st, pv, pt, heads = load_rig(sex, variant)
    dom, parent = heads.pop("__dom"), heads.pop("__parent")
    style = STYLES[variant]
    ctx = dict(sex=sex, variant=variant, style=style, cuts={}, objs={}, report={})
    for cut, (b0, b1, fr, src, bone_ratio, spine_off) in CUTS.items():
        O = heads[b0] + (heads[b1] - heads[b0]) * fr
        A = heads[b1] - heads[b0]
        A = A / np.linalg.norm(A)
        V, T = (sv, st) if src == "rig" else (pv, pt)
        fx, fy, fz = frame_for(A)
        if style["thin"]:
            r0_ = math.sqrt(contour_polar(slice_loop(V, T, O, A), O, fx, fy, fz)[2] / math.pi)
            V = thin_mesh(V, O, A, style["thin"][cut], 1.35 * r0_)
        loops = {}
        for t in (-SKIRT, 0.0, SKIRT):
            lp = slice_loop(V, T, O + A * t, A)
            if lp is None:
                raise RuntimeError(f"{sex} {cut}: no contour at t={t}")
            loops[t] = lp
        info = {"sex": sex, "variant": variant, "thin_radius_x": (style["thin"] or {}).get(cut, 1.0), "cut": cut, "bone": b0, "bone_to": b1, "source": "rig skin" if src == "rig" else "head+neck body mesh",
                "origin_rig_m": [round(float(x), 5) for x in O], "axis_distal": [round(float(x), 5) for x in A]}
        # the faces beyond the cut belong to the limb's own bones (the corrective and twist bones are not its children)
        side = "_" + b0.rsplit("_", 1)[1]
        pre = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky") if "arm" in b0 else ("thigh", "calf", "foot", "ball")
        vflag = np.array([d.endswith(side) and d.startswith(pre) for d in dom]) if src == "rig" else None
        cinfo = dict(O=O, A=A, src=src, frames={}, info=info, V=V, T=T, vflag=vflag)
        for kind, s in (("Stump", +1), ("LimbCap", -1)):
            z = s * A
            x = fx - z * (fx @ z)
            x /= np.linalg.norm(x)
            y = np.cross(z, x)
            lp_back = loops[-SKIRT] if s == +1 else loops[SKIRT]
            c0, r0, a0 = contour_polar(lp_back, O + A * (-s * SKIRT), x, y, z)
            c1, r1, a1 = contour_polar(loops[0.0], O, x, y, z)
            back = np.array([x[1], y[1]])
            back /= np.linalg.norm(back)
            rmean = math.sqrt(a1 / math.pi)
            info["cut_area_cm2"] = round(float(a1) * 1e4, 2)
            info["radius_mean_cm"] = round(rmean * 100, 2)
            info[f"{kind}_frame_xyz_rig"] = [[round(float(c), 5) for c in v] for v in (x, y, z)]
            sh = Shape(sum(map(ord, sex + cut + kind)) * 7919)
            cinfo["frames"][kind] = (x, y, z)
            for li, lod in enumerate(LODS):
                name = f"SM_{kind}_{cut}_{sex}_LOD{li}"
                ob = make_cap(name, (c0, r0, c1, r1, rmean), back, sh, bone_ratio, spine_off, lod, style, windpipe=(cut == "HeadNeck"))
                ctx["objs"][(cut, kind, li)] = ob
                chk = check_mesh(ob)
                # seal margin at the back ring (always the first N vertices): how far the cap ring sits outside the skin contour
                N = lod["N"]
                ring = np.array([ob.data.vertices[i].co[:2] for i in range(N)])
                ang = np.linspace(0, 2 * math.pi, 180, endpoint=False)
                marg = poly_radius(ring, c0, ang) - r0(ang)
                chk["seal_margin_mm"] = [round(float(marg.min()) * 1000, 2), round(float(marg.max()) * 1000, 2)]
                ctx["report"][f"{cut}/{kind}/LOD{li}"] = chk
        ctx["cuts"][cut] = cinfo
    return ctx


def export_all(ctx):
    sex = ctx["sex"]
    out_dir = os.path.join(OUTA, sex) if ctx["variant"] == "zombie" else os.path.join(OUTA, "base", sex)
    os.makedirs(out_dir, exist_ok=True)
    for (cut, kind, li), ob in ctx["objs"].items():
        for o in bpy.data.objects:
            o.select_set(False)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(out_dir, ob.name + ".fbx"), use_selection=True, object_types={"MESH"},
                                 add_leaf_bones=False, use_mesh_modifiers=False, mesh_smooth_type="EDGE", bake_anim=False,
                                 apply_scale_options="FBX_SCALE_NONE", colors_type="LINEAR")


def place(ob, ctx, cut, kind, offset=(0, 0, 0)):
    """Puts a cap at its cut, in rig space."""
    c = ctx["cuts"][cut]
    x, y, z = c["frames"][kind]
    M = Matrix(((x[0], y[0], z[0], c["O"][0] + offset[0]), (x[1], y[1], z[1], c["O"][1] + offset[1]),
                (x[2], y[2], z[2], c["O"][2] + offset[2]), (0, 0, 0, 1)))
    ob.matrix_world = M


# ------------------------------------------------------------------------------------------------------ the cut body
def split_body(V, T, O, A, by_sign=False, vflag=None):
    """Returns dict of (V, F) arrays: distal (the flying piece), prox_all (the rest), prox_local (the limb's own shell near the cut)."""
    bm = bmesh.new()
    vs = [bm.verts.new(tuple(map(float, v))) for v in V]
    for t in T:
        try:
            bm.faces.new((vs[t[0]], vs[t[1]], vs[t[2]]))
        except ValueError:
            pass
    lay = bm.verts.layers.float.new("dist")
    if vflag is not None:
        for i, v in enumerate(bm.verts):
            v[lay] = 1.0 if vflag[i] else 0.0
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=tuple(map(float, O)),
                           plane_no=tuple(map(float, A)), dist=1e-6)
    bm.verts.index_update()
    bm.faces.index_update()
    bm.faces.ensure_lookup_table()
    cen = np.array([f.calc_center_median()[:] for f in bm.faces])
    sgn = ((cen - O) @ A) > 0

    def flood(seed_pt, want, limit=None):
        cand = np.where(sgn == want)[0]
        seed = int(cand[np.argmin(np.linalg.norm(cen[cand] - seed_pt, axis=1))])
        seen = {seed}
        stack = [seed]
        while stack:
            f = bm.faces[stack.pop()]
            for e in f.edges:
                for g in e.link_faces:
                    gi = g.index
                    if gi in seen or sgn[gi] != want:
                        continue
                    if limit is not None and np.linalg.norm(cen[gi] - O) > limit:
                        continue
                    seen.add(gi)
                    stack.append(gi)
        return seen

    if vflag is not None:
        distal = {f.index for f in bm.faces if sgn[f.index] and np.mean([v[lay] for v in f.verts]) > 0.5}
    else:
        distal = set(np.where(sgn)[0].tolist())    # the neck: the head's loose parts (lashes, eyes) lie beyond the plane
    if vflag is None:
        # the neck: the shoulders and the chest are separate shells from the neck's, so a flood from the neck would miss them and the
        # test would look through them; take every proximal face near the cut
        prox_local = {i for i in range(len(bm.faces)) if i not in distal and np.linalg.norm(cen[i] - O) <= 0.45}
    else:
        prox_local = flood(O - A * 0.12, False, 0.45)
    out = {}
    for key, idx in (("distal", distal), ("prox_all", set(range(len(bm.faces))) - distal), ("prox_local", prox_local)):
        remap, verts, faces = {}, [], []
        for fi in idx:
            f = bm.faces[fi]
            tri = []
            for v in f.verts:
                if v.index not in remap:
                    remap[v.index] = len(verts)
                    verts.append(tuple(v.co))
                tri.append(remap[v.index])
            faces.append(tuple(tri))
        out[key] = (verts, faces)
    bm.free()
    return out


def mesh_obj(name, vf, mat):
    verts, faces = vf
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.visible_shadow = False      # the skin shells overlap (two layers per limb): their shadows speckle black
    bpy.context.collection.objects.link(ob)
    return ob


def plain_mat(name, rgb, rough=0.55):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def backface_mat():
    m = bpy.data.materials.get("bf_test")
    if m:
        return m
    m = bpy.data.materials.new("bf_test")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    e1 = nt.nodes.new("ShaderNodeEmission")
    e1.inputs["Color"].default_value = (0.5, 0.5, 0.5, 1)
    e2 = nt.nodes.new("ShaderNodeEmission")
    e2.inputs["Color"].default_value = (1, 0, 1, 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(geo.outputs["Backfacing"], mix.inputs[0])
    nt.links.new(e1.outputs[0], mix.inputs[1])
    nt.links.new(e2.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


# ------------------------------------------------------------------------------------------------------ looking
def studio(res):
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.05, 0.05, 0.055, 1)
    bg.inputs[1].default_value = 1.0
    return sc


def clear_lights():
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)


def shoot(path, target, direction, dist, lens=80, lights=True, flat=False):
    sc = bpy.context.scene
    target = Vector(target)
    d = Vector(direction).normalized()
    eye = target + d * dist
    cam = bpy.data.objects.get("cam")
    if cam is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        bpy.context.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = lens
    cam.data.clip_start, cam.data.clip_end = 0.01, 20
    cam.location = eye
    cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    clear_lights()
    if lights and not flat:
        right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
        up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
        for nm, off, en, sz in (("key", right * -0.45 + up * 0.55 + d * 0.15, 38, 0.35), ("fill", right * 0.6 + up * 0.1 + d * 0.1, 14, 0.5),
                                ("rim", right * 0.1 + up * 0.5 - d * 0.5, 30, 0.3)):
            ld = bpy.data.lights.new(nm, "AREA")
            ld.energy = en * (dist / 0.35) ** 2 * 0.35
            ld.size = sz
            lo = bpy.data.objects.new(nm, ld)
            bpy.context.collection.objects.link(lo)
            lo.location = target + off * (dist / 0.35)
            lo.rotation_euler = (target - lo.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path
    for attempt in range(6):      # another program may hold the file for a moment
        try:
            bpy.ops.render.render(write_still=True)
            break
        except RuntimeError:
            if attempt == 5:
                raise
            time.sleep(1.5)


def hide(objs, state):
    for o in objs:
        o.hide_render = state
        o.hide_viewport = state


RING_PX = [None]      # radius (pixels) of the disc around the cut inside which a leak would show


def magenta_count(path):
    """(whole image, inside the cut's disc). Body shells overlap, so the whole-image number also holds old backfaces
    far from the cut; the disc only holds what the cap ring itself could leak."""
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:]).reshape(h, w, 4)
    bpy.data.images.remove(img)
    m = (px[..., 0] > 0.7) & (px[..., 2] > 0.7) & (px[..., 1] < 0.25)
    yy, xx = np.mgrid[0:h, 0:w]
    disc = ((xx - w / 2.0) ** 2 + (yy - h / 2.0) ** 2) <= (RING_PX[0] or w) ** 2
    return int(m.sum()), int((m & disc).sum())


def sphere_dirs(polars, n_az, full=False):
    out = [(0.0, 0.0, 1.0)]
    for pol in polars:
        for k in range(n_az):
            az = 2 * math.pi * k / n_az
            out.append((math.sin(math.radians(pol)) * math.cos(az), math.sin(math.radians(pol)) * math.sin(az), math.cos(math.radians(pol))))
    if full:
        out.append((0.0, 0.0, -1.0))
    return out


# ------------------------------------------------------------------------------------------------------ the sheet passes
def render_sex(ctx, panels, seal=True):
    """panels: cuts to draw for the sheet. Seal test runs for all five cuts of the sex."""
    sex = ctx["sex"]
    os.makedirs(WORK, exist_ok=True)
    studio((800, 800))
    skin_m = plain_mat("body_skin", (0.60, 0.44, 0.37), 0.5)
    bf = backface_mat()
    done_file = os.path.join(WORK, f"seal_{ctx['variant']}_{sex}.json")
    results = json.load(open(done_file)) if os.path.exists(done_file) else {}
    caps = ctx["objs"]
    for ob in caps.values():
        hide([ob], True)
    for cut in CUTS:
        c = ctx["cuts"][cut]
        O, A = c["O"], c["A"]
        parts = split_body(c["V"], c["T"], O, A, vflag=c["vflag"])
        body = mesh_obj(f"body_{cut}", parts["prox_all"], skin_m)
        piece = mesh_obj(f"piece_{cut}", parts["distal"], skin_m)
        local = mesh_obj(f"local_{cut}", parts["prox_local"], bf)
        hide([body, piece, local], True)
        stump, cap = caps[(cut, "Stump", 0)], caps[(cut, "LimbCap", 0)]
        place(stump, ctx, cut, "Stump")
        place(cap, ctx, cut, "LimbCap")
        if cut in panels:
            # stump on the body: from the distal side, in front and a little to the side
            front = Vector((0, -1, 0))
            Av = Vector(A)
            fr = (front - Av * front.dot(Av)).normalized()
            side = Av.cross(fr).normalized()
            hide([body, stump], False)
            shoot(os.path.join(WORK, f"panel_{sex}_{cut}_main.png"), Vector(O) + Av * 0.012, Av * 0.75 + fr * 0.5 + side * 0.28, DIST * max(0.34, 7.0 * c["info"]["radius_mean_cm"] / 100), 60)
            hide([body, stump], True)
            hide([piece, cap], False)
            shoot(os.path.join(WORK, f"panel_{sex}_{cut}_inset.png"), Vector(O) - Av * 0.012, -Av * 0.75 + fr * 0.5 + side * 0.28, DIST * max(0.34, 7.0 * c["info"]["radius_mean_cm"] / 100), 60)
            hide([piece, cap], True)
        if seal and cut not in results:
            studio((256, 256))
            res = {"views": 0, "with_cap": 0, "without_cap": 0, "cap_alone": 0}
            rr = (c["info"]["radius_mean_cm"] * 1.35 + 3.0) / 100.0       # ring + skirt + bulge, metres
            RING_PX[0] = 55.0 / 36.0 * 256 * rr / 0.28
            res["ring_px"] = round(RING_PX[0], 1)
            dirs = sphere_dirs((35, 75), 6)
            Av = Vector(A)
            ez = Av
            ex = Vector(frame_for(A)[0].tolist())
            ey = ez.cross(ex)
            wcap_s = [bf] * 4
            # (1) stump on the proximal shell: the stump covers the open ring from every camera on the distal side
            for ob in (stump, cap):
                for i in range(len(ob.data.materials)):
                    ob.data.materials[i] = bf
            for orig in (True, False):
                hide([local], False)
                hide([stump], not orig)
                tot = ring = 0
                for k, (a, b, cz) in enumerate(dirs):
                    dv = ex * a + ey * b + ez * cz
                    shoot(SEAL_PNG, Vector(O), dv, 0.28, 55, lights=False)
                    t1, t2 = magenta_count(SEAL_PNG)
                    tot += t1
                    ring += t2
                res["with_cap" if orig else "without_cap"] = tot
                res["ring_with_cap" if orig else "ring_without_cap"] = ring
                res["views"] = len(dirs)
            hide([local, stump], True)
            # (2) the cap on its flying piece, same test from the proximal side
            for orig in (True, False):
                p2 = mesh_obj("piece_bf", parts["distal"], bf)
                hide([cap], not orig)
                tot = ring = 0
                for k, (a, b, cz) in enumerate(dirs):
                    dv = ex * a + ey * b - ez * cz
                    shoot(SEAL_PNG, Vector(O), dv, 0.28, 55, lights=False)
                    t1, t2 = magenta_count(SEAL_PNG)
                    tot += t1
                    ring += t2
                res["piece_with_cap" if orig else "piece_without_cap"] = tot
                res["ring_piece_with_cap" if orig else "ring_piece_without_cap"] = ring
                bpy.data.objects.remove(p2)
            hide([cap], True)
            # (3) each cap alone from every direction (closed mesh: a backface would show as magenta)
            tot = 0
            for kind in ("Stump", "LimbCap"):
                for li in (0, len(LODS) - 1):
                    o = caps[(cut, kind, li)]
                    place(o, ctx, cut, kind)
                    hide([o], False)
                    for dv in sphere_dirs((60, 120), 4, full=True):
                        # cameras are placed in the cap's own frame, so every side is seen
                        x, y, z = c["frames"][kind]
                        w = Vector(x.tolist()) * dv[0] + Vector(y.tolist()) * dv[1] + Vector(z.tolist()) * dv[2]
                        shoot(SEAL_PNG, Vector(O), w, 0.22, 55, lights=False)
                        tot += magenta_count(SEAL_PNG)[0]
                    hide([o], True)
            res["cap_alone_all_lods_all_views"] = tot
            # restore the cap materials
            for kind in ("Stump", "LimbCap"):
                for li in range(len(LODS)):
                    o = caps[(cut, kind, li)]
                    for i, mn in enumerate(MATS):
                        o.data.materials[i] = bpy.data.materials[mn]
            results[cut] = res
            with open(done_file, "w") as fh:
                json.dump(results, fh)
            studio((800, 800))
        for o in (body, piece, local):
            bpy.data.objects.remove(o)
    return results


def render_lods(ctx, cut):
    """The four LODs of one stump, solid + wire, plus the severed end (the P6 panel)."""
    studio((600, 600))
    wire_m = bpy.data.materials.new("wire_k")
    wire_m.use_nodes = True
    b = wire_m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1)
    b.inputs["Roughness"].default_value = 1.0
    caps = ctx["objs"]
    for ob in caps.values():
        hide([ob], True)
    x, y, z = ctx["cuts"][cut]["frames"]["Stump"]
    for li in range(len(LODS)):
        o = caps[(cut, "Stump", li)]
        place(o, ctx, cut, "Stump")
        w = o.copy()
        w.data = o.data.copy()
        bpy.context.collection.objects.link(w)
        w.modifiers.new("wf", "WIREFRAME")
        w.modifiers["wf"].thickness = 0.0006
        w.modifiers["wf"].use_replace = True
        w.data.materials.clear()
        w.data.materials.append(wire_m)
        w.matrix_world = o.matrix_world
        hide([o, w], False)
        shoot(os.path.join(WORK, f"lod_{ctx['sex']}_{cut}_LOD{li}.png"), Vector(ctx["cuts"][cut]["O"]) + Vector(z.tolist()) * 0.02,
              Vector(z.tolist()) * 0.8 + Vector(x.tolist()) * 0.45 + Vector(y.tolist()) * -0.3, 0.22, 85)
        hide([o, w], True)
        bpy.data.objects.remove(w)


# ------------------------------------------------------------------------------------------------------ the sheet
def compose(info):
    from PIL import Image, ImageDraw, ImageFont

    def font(sz, bold=False):
        for f in (("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"), "C:/Windows/Fonts/arial.ttf"):
            if os.path.exists(f):
                return ImageFont.truetype(f, sz)
        return ImageFont.load_default()
    PW = 800
    TOP = 56
    sheet = Image.new("RGB", (PW * 3, (PW + TOP) * 2 + 40), (14, 14, 17))
    dr = ImageDraw.Draw(sheet)
    dr.text((18, 8), "P038 · dismemberment stump caps (LOD0) + severed-limb end caps · MetaHuman F/M · closed meshes: back plate, skin skirt, torn rim, wet muscle dome, snapped bone", fill=(210, 214, 222), font=font(20, True))
    panels = [("F", "HeadNeck"), ("F", "ArmL"), ("F", "LegL"), ("M", "ArmR"), ("M", "LegR")]
    for i, (sex, cut) in enumerate(panels):
        col, row = i % 3, i // 3
        ox, oy = col * PW, 40 + row * (PW + TOP)
        main = Image.open(os.path.join(WORK, f"panel_{sex}_{cut}_main.png")).convert("RGB")
        inset = Image.open(os.path.join(WORK, f"panel_{sex}_{cut}_inset.png")).convert("RGB").resize((320, 320), Image.LANCZOS)
        sheet.paste(main, (ox, oy + TOP))
        sheet.paste(inset, (ox + PW - 330, oy + TOP + PW - 330))
        dr.rectangle((ox + PW - 331, oy + TOP + PW - 331, ox + PW - 9, oy + TOP + PW - 9), outline=(120, 120, 130), width=2)
        key = f"{sex}/{cut}"
        t = info[key]
        dr.text((ox + 14, oy + 8), f"{'Female' if sex == 'F' else 'Male'} · Stump_{cut}", fill=(235, 238, 245), font=font(24, True))
        dr.text((ox + 14, oy + 34), f"LOD0 {t['stump_tris']} tris · cut at {t['bone']} → {t['bone_to']} · section r {t['radius_mean_cm']} cm · inset: LimbCap_{cut} ({t['cap_tris']} tris) on the flying piece",
                fill=(150, 156, 168), font=font(14))
    # panel 6: Nez's zombie reference beside the LOD ladder and the seal result
    ox, oy = 2 * PW, 40 + (PW + TOP)
    dr.text((ox + 14, oy + 8), "Reference + LOD ladder", fill=(235, 238, 245), font=font(24, True))
    lt = info["lod_tris"]
    dr.text((ox + 14, oy + 34), "left: library/references/ref_body_zombie.jpg (target: thin limbs, sinewy neck) · caps are cut from limbs thinned like it", fill=(150, 156, 168), font=font(13))
    ref = Image.open(os.path.join(ROOT, "library", "references", "ref_body_zombie.jpg")).convert("RGB")
    rh = 500
    ref = ref.resize((int(ref.width * rh / ref.height), rh), Image.LANCZOS)
    sheet.paste(ref, (ox + 8, oy + TOP))
    wrap = ["Stump_HeadNeck (M)", "zombie style: neck x0.78", "bone core 1.3x of the section", "flatter muscle dome, thin skin ring", "", "LOD triangles:"] + [f"  LOD{li}: {lt[li]}" for li in range(4)] + ["", "budget: <= 450 (LOD0) -> 80 (LOD3)"]
    for k, t in enumerate(wrap):
        dr.text((ox + 20 + ref.width, oy + TOP + 8 + k * 24), t, fill=(215, 220, 230), font=font(16, k == 0))
    for li in range(4):
        im = Image.open(os.path.join(WORK, f"lod_M_HeadNeck_LOD{li}.png")).convert("RGB").resize((196, 196), Image.LANCZOS)
        px, py = ox + 8 + li * 198, oy + TOP + rh + 14
        sheet.paste(im, (px, py))
        dr.text((px + 6, py + 4), f"LOD{li} · {lt[li]}", fill=(255, 235, 150), font=font(14, True))
    yy = oy + TOP + rh + 14 + 204
    for k, line in enumerate(info["seal_lines"]):
        dr.text((ox + 10, yy + k * 18), line, fill=(120, 230, 150) if info["seal_ok"] else (255, 110, 110), font=font(13, True))
    sheet.save(os.path.join(OUTG, "stumps_sheet_3x2.png"))
    return os.path.join(OUTG, "stumps_sheet_3x2.png")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = args[0] if args else "all"
    os.makedirs(OUTA, exist_ok=True)
    os.makedirs(OUTG, exist_ok=True)
    os.makedirs(WORK, exist_ok=True)
    data = {}
    if os.path.exists(os.path.join(WORK, "data.json")):      # runs for one variant/sex at a time add to the same file
        with open(os.path.join(WORK, "data.json")) as fh:
            data = json.load(fh)
    variants = os.environ.get("STUMP_VARIANTS", "zombie,base").split(",")
    sexes = os.environ.get("STUMP_SEXES", "F,M").split(",")
    for variant in variants:
        for sex in sexes:
            ctx = compute(sex, variant)
            pre = f"{variant}/{sex}"
            for k, v in ctx["report"].items():
                data[f"{pre}/{k}"] = v
            for cut, cinfo in ctx["cuts"].items():
                data[f"{pre}/{cut}/info"] = cinfo["info"]
            if mode in ("build", "all"):
                export_all(ctx)
                bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUTA, f"stump_caps_{variant}_{sex}.blend"), copy=True)
            if mode in ("sheet", "all"):
                if variant == "zombie":
                    panels = ("HeadNeck", "ArmL", "LegL") if sex == "F" else ("ArmR", "LegR")
                else:
                    panels = ()
                seal = render_sex(ctx, panels, seal=not os.environ.get("STUMP_NOSEAL"))
                for cut, r in seal.items():
                    data[f"{pre}/{cut}/seal"] = r
                if variant == "zombie" and sex == "M":
                    render_lods(ctx, "HeadNeck")
    if mode in ("build", "all"):
        with open(os.path.join(OUTA, "stump_caps.json"), "w") as fh:
            json.dump(data, fh, indent=1)
    with open(os.path.join(WORK, "data.json"), "w") as fh:
        json.dump(data, fh, indent=1)
    print("DONE", mode)


def compose_main():
    with open(os.path.join(WORK, "data.json")) as fh:
        data = json.load(fh)
    info = {}
    seal_ok = True
    lines = []
    for variant in ("zombie", "base"):
        tw = two = 0
        for sex in ("F", "M"):
            for cut in CUTS:
                pre = f"{variant}/{sex}/{cut}"
                if variant == "zombie":
                    s = data[f"{pre}/Stump/LOD0"]
                    c = data[f"{pre}/LimbCap/LOD0"]
                    i = data[f"{pre}/info"]
                    info[f"{sex}/{cut}"] = dict(stump_tris=s["tris"], cap_tris=c["tris"], bone=i["bone"], bone_to=i["bone_to"], radius_mean_cm=i["radius_mean_cm"])
                r = data.get(f"{pre}/seal")
                if r:
                    w1, w2 = r.get("ring_with_cap", r["with_cap"]), r.get("ring_piece_with_cap", r["piece_with_cap"])
                    if w1 or w2 or r["cap_alone_all_lods_all_views"]:
                        seal_ok = False
                    tw += w1 + w2 + r["cap_alone_all_lods_all_views"]
                    two += r.get("ring_without_cap", r["without_cap"]) + r.get("ring_piece_without_cap", r["piece_without_cap"])
        lines.append(f"Seal test {variant}: backface px at the cut with caps = {tw} (10 cuts, 25 views)")
        lines.append(f"   same views without caps = {two} (control: the hollow limb shows)")
    info["lod_tris"] = [data[f"zombie/M/HeadNeck/Stump/LOD{l}"]["tris"] for l in range(4)]
    info["seal_ok"] = seal_ok
    info["seal_lines"] = lines
    print(compose(info))
    L = ["# P038 stump caps report", "", "Sheet: `stumps_sheet_3x2.png`. Assets: `assets/zombies/stumps/{F,M}` (zombie / gaunt style, the default) and `assets/zombies/stumps/base/{F,M}` (the MetaHuman as it is).", "",
         "| set | cut | section r cm | LOD0 / LOD1 / LOD2 / LOD3 tris (Stump) | LimbCap LOD0 | non-manifold edges | seal margin mm (LOD0 back ring) | backface px at the cut with caps / without |", "|---|---|---|---|---|---|---|---|"]
    for variant in ("zombie", "base"):
        for sex in ("F", "M"):
            for cut in CUTS:
                pre = f"{variant}/{sex}/{cut}"
                tr = [data[f"{pre}/Stump/LOD{l}"]["tris"] for l in range(4)]
                nm = sum(data[f"{pre}/{k}/LOD{l}"]["nonmanifold_edges"] for k in ("Stump", "LimbCap") for l in range(4))
                sm = data[f"{pre}/Stump/LOD0"]["seal_margin_mm"]
                r = data.get(f"{pre}/seal")
                sl = (f"{r.get('ring_with_cap', r['with_cap']) + r.get('ring_piece_with_cap', r['piece_with_cap']) + r['cap_alone_all_lods_all_views']} / "
                      f"{r.get('ring_without_cap', r['without_cap']) + r.get('ring_piece_without_cap', r['piece_without_cap'])} (whole image {r['with_cap'] + r['piece_with_cap']} / {r['without_cap'] + r['piece_without_cap']})") if r else "n/a"
                L.append(f"| {variant} {sex} | {cut} | {data[pre + '/info']['radius_mean_cm']} | {' / '.join(map(str, tr))} | {data[pre + '/LimbCap/LOD0']['tris']} | {nm} | {sm[0]}..{sm[1]} | {sl} |")
    L += ["", "Seal test: the proximal shell of the cut body (distal faces removed) + the Stump, rendered with a material that paints back faces magenta, from 25 cameras on the distal hemisphere at 28 cm; the same for the flying piece + LimbCap from the proximal hemisphere; each cap alone (4 LODs) from 18 directions around it. Control = same views without the cap.",
          "", "Zombie style: limbs thinned around the cut axis (neck x0.78, arms x0.70, legs x0.72) as in `library/references/ref_body_zombie.jpg`; bone core 1.3x, flatter muscle dome, thinner skin ring.",
          "", "Use: each FBX has origin = the cut point, +Z = outward from its own piece, rim in the XY plane. Rig-space placement (origin, axis, frame) is in `stump_caps.json` (`<set>/<sex>/<cut>/info`). Attach the Stump to the bone `bone` (the body's side) and the LimbCap to the same bone on the flying piece. Materials MI_Stump_Skin / Flesh / Bone / Marrow; UV0 box projection in metres; vertex colour `Col`."]
    with open(os.path.join(OUTG, "stumps_report.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    if bpy is None or "--compose" in sys.argv:
        compose_main()
    else:
        main()
