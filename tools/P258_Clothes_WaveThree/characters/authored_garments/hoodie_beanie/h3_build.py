"""Stage 3 (Blender -b): jersey -> full open zip hoodie: fleece folds, ribbed waistband + cuffs, zip tape + teeth along the open front, kangaroo split
pouch pockets, collar roll, a double-walled hood lying on the upper back (rolled rim), drawcords with aglets. Env: SEX.
Material slots: 0 fleece, 1 rib, 2 tape/cord, 3 metal. Face int 'part': 0 jersey, 1 waistband, 2 cuff_l, 3 cuff_r, 4 collar, 5 zip tape, 6 zip teeth, 7 hood,
8 cord, 9 aglet. Vertex int 'stitch' tags topstitch edges for the normal bake."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import hkit
from hkit import CFG, WORK, G, smoothstep

sex = os.environ.get("SEX", "F")
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"jersey_{G}_{sex}.blend"))
jo = bpy.data.objects["jersey"]
meta = json.loads(jo["meta"])
cuffs = meta["loops"]
main_ids = meta["main"]
lab = {int(k): v for k, v in meta["lab"].items()}
HEM_Z, HEM_EDGE = meta["hem_z"], meta["hem_edge"]
ua, fa = np.array(meta["ua"]), np.array(meta["fa"])
upl, lol = np.array(meta["upperarm"]), np.array(meta["lowerarm"])
A, BF, BB, CY = meta["ellipse"]
A0, BF0, BB0, _ = meta["ellipse_open"]
ZF = meta["zf"]
G0, SL, _zf = meta["slit"]
with bpy.data.libraries.load(os.path.join(WORK, f"shell_{G}_{sex}.blend")) as (src, dst):
    dst.meshes = list(src.meshes)
shell_me = max(dst.meshes, key=lambda m: len(m.vertices))
SV = np.array([v.co[:] for v in shell_me.vertices])
shell_bvh = BVHTree.FromPolygons([tuple(v) for v in SV], [tuple(p.vertices) for p in shell_me.polygons])
SC = A / 0.1226                        # size scale against the female reference neck

PART = dict(jersey=0, hem=1, cuff_l=2, cuff_r=3, neck=4, tape=5, teeth=6, hood=7, cord=8, aglet=9)
MAT = {0: 0, 1: 1, 2: 1, 3: 1, 4: 0, 5: 2, 6: 3, 7: 0, 8: 2, 9: 3}
STITCH = dict(neck=1, tape=2, hem=3, cuff=4, pocket=6, hood=7, teeth=8)

bm = bmesh.new()
bm.from_mesh(jo.data)
part_layer = bm.faces.layers.int.new("part")
st_layer = bm.verts.layers.int.new("stitch")
bm.verts.ensure_lookup_table()
bnd = np.zeros(len(bm.verts), bool)
bnd[main_ids] = True
for l in cuffs.values():
    bnd[l] = True
for f in bm.faces:
    loc, nrm, idx, d = shell_bvh.find_nearest(f.calc_center_median())
    if np.dot(f.normal[:], nrm[:]) < 0:
        f.normal_flip()
bm.normal_update()
P = np.array([v.co[:] for v in bm.verts])
N = np.array([v.normal[:] for v in bm.verts])
SEAM_Z = HEM_Z

# ---- fleece folds, waistband gather, pockets, zip facing ------------------------------------------------------------------------------
kd = KDTree(int(bnd.sum()))
for i in np.nonzero(bnd)[0]:
    kd.insert(P[i], int(i))
kd.balance()
dist = np.array([kd.find(p)[2] for p in P])
th = np.arctan2(P[:, 0], -(P[:, 1] - CY))
above = P[:, 2] - SEAM_Z
gath = np.exp(-np.clip(above, 0, None) / 0.07) * smoothstep(-0.005, 0.02, above) * (P[:, 2] < SEAM_Z + 0.2)
phase = np.array([noise.noise(Vector((p[0] * 5, p[1] * 5, p[2] * 5))) for p in P])
disp = 0.0026 * gath * np.sin(th * 17 + 4 * phase)
fold = np.array([noise.fractal(Vector((p[0] * 7, p[1] * 7, p[2] * 7)), 0.55, 2.0, 3) for p in P])
disp += 0.0055 * fold * smoothstep(0.0, 0.05, dist)
for sd in (1, -1):
    c = np.array([sd * 0.13, -0.02, upl[2] - 0.05])
    d = P - c
    ang = np.arctan2(d[:, 2], d[:, 0] * sd)
    r = np.hypot(d[:, 0], d[:, 2])
    disp += 0.0022 * np.sin(ang * 8) * np.exp(-r / 0.10) * smoothstep(0.0, 0.04, dist) * (np.abs(P[:, 0]) < 0.2)
    c = lol * np.array([sd, 1, 1])                      # sleeves bunch at the elbow crook and above the cuffs
    dd = np.linalg.norm(P - c, axis=1)
    disp += 0.0030 * np.exp(-(dd / 0.07) ** 2) * np.sin(P[:, 2] * 110 + sd) * smoothstep(0.0, 0.03, dist)
    cw = np.array(meta["lowerarm"]) * np.array([sd, 1, 1]) + fa * np.array([sd, 1, 1]) * meta["cuff_t"]
    dw = np.linalg.norm(P - cw, axis=1)
    disp += 0.0028 * np.exp(-(dw / 0.075) ** 2) * np.sin(np.arctan2(P[:, 2] - cw[2], P[:, 1] - cw[1]) * 7) * (np.abs(P[:, 0]) > 0.2)
front = N[:, 1] < -0.2
# the open front's facing: a folded double layer, a little proud of the body
dsl = np.full(len(P), 9.0)
for sd in (1, -1):
    edge_x = G0 + SL * (ZF - P[:, 2])
    dd = np.abs(P[:, 0]) - edge_x
    dsl = np.where((P[:, 1] < CY - 0.02) & (P[:, 2] < ZF + 0.02), np.minimum(dsl, dd), dsl)
disp += 0.0016 * (1 - smoothstep(0.012, 0.034, dsl)) * (dsl > -0.004)
# kangaroo split pouch: one patch per side, opening slanted from the side seam up toward the zip
XI, XO = 0.090, 0.215 * SC
ZTI, ZTO = SEAM_Z + 0.215, SEAM_Z + 0.085


def pocket_sd(p):
    """signed distance-ish (positive inside) of the pocket patch in the (|x|, z) plane."""
    x, z = abs(p[0]), p[2]
    zt = ZTI + (ZTO - ZTI) * np.clip((x - XI) / (XO - XI), 0, 1)
    return min(x - XI, XO - x, zt - z, z - SEAM_Z - 0.004)


psd = np.array([pocket_sd(p) if (N[i, 1] < -0.1 and p[1] < CY) else -1.0 for i, p in enumerate(P)])
disp += 0.0034 * smoothstep(0.0, 0.016, psd)
mouth_top = smoothstep(0.0, 0.010, psd) * (1 - smoothstep(0.010, 0.026, psd)) * ((P[:, 2] - SEAM_Z) > 0.07)
disp += 0.0016 * mouth_top
for i in range(len(P)):
    if abs(psd[i]) < 0.0045 and psd[i] > -0.0045:
        bm.verts[i][st_layer] = STITCH["pocket"]
for i, v in enumerate(bm.verts):
    v.co = Vector(P[i] + N[i] * disp[i])
bm.verts.ensure_lookup_table()
P = np.array([v.co[:] for v in bm.verts])
jersey_bvh = BVHTree.FromBMesh(bm)
JV = list(bm.verts)
for f in bm.faces:
    f.material_index = 0
    f[part_layer] = PART["jersey"]


def add_face(verts, part):
    try:
        f = bm.faces.new(verts)
    except ValueError:
        return None
    f.material_index = MAT[part]
    f[part_layer] = part
    return f


def on_shell(p):
    loc, nrm, idx, d = shell_bvh.find_nearest(Vector(p))
    nn = np.array(nrm[:])
    return np.array(loc[:]), nn / np.linalg.norm(nn)


def taubin_ring(q, closed=True, iters=6):
    q = q.copy()
    for _ in range(iters):
        for f in (0.5, -0.53):
            if closed:
                nb = 0.5 * (np.roll(q, 1, 0) + np.roll(q, -1, 0))
                q = q + f * (nb - q)
            else:
                nb = 0.5 * (q[:-2] + q[2:])
                q[1:-1] = q[1:-1] + f * (nb - q[1:-1])
    return q


def strip(base_ids, rows, bands, closed, stitch_rows=(), stitch_tag=0, base_verts=None):
    """rows: list of (n,3) arrays following base_ids. bands[k]: part of the quads between ring k and k+1. Winding follows the shell's normals."""
    rings = [[JV[i] for i in base_ids] if base_verts is None else base_verts]
    for pts in rows:
        rings.append([bm.verts.new(Vector(q)) for q in pts])
    m_ = len(rings[0])
    nq = m_ if closed else m_ - 1
    a, b = rings[0], rings[1]
    k = m_ // 2 if not closed else 0
    p0 = [np.array(v.co[:]) for v in (a[k], a[(k + 1) % m_], b[(k + 1) % m_], b[k])]
    nrm = np.cross(p0[1] - p0[0], p0[3] - p0[0])
    _, sn = on_shell(sum(p0) / 4)
    rev = np.dot(nrm, sn) < 0
    for ri, (a, b) in enumerate(zip(rings[:-1], rings[1:])):
        for k in range(nq):
            q = [a[k], a[(k + 1) % m_], b[(k + 1) % m_], b[k]]
            add_face(q[::-1] if rev else q, bands[min(ri, len(bands) - 1)])
    for sr in stitch_rows:
        for v in rings[sr]:
            v[st_layer] = stitch_tag
    return rings


def make_rows(pts, direction_fn, length, rows_s, lifts, lip_in, closed, tight=0.0, tight_len=0.0):
    rows = []
    for s, lift in zip(rows_s, lifts):
        row = []
        for p in pts:
            q0 = p + direction_fn(p) * length * s
            loc, nn = on_shell(q0)
            pull = tight * smoothstep(0.0, tight_len, length * s) if tight else 0.0
            row.append(loc + nn * (lift - pull))
        rows.append(np.array(row))
    for r in range(len(rows)):
        rows[r] = taubin_ring(rows[r], closed, 4)
    lipr = []
    for p in rows[-1]:
        _, nn = on_shell(p)
        lipr.append(p - nn * lip_in - direction_fn(p) * 0.0006)
    rows.append(np.array(lipr))
    return rows


# ---- split the main loop into hem / slit / neck runs ---------------------------------------------------------------------------------
m = len(main_ids)
st0 = next(i for i in range(m) if lab[main_ids[i]] != lab[main_ids[i - 1]])
rot = main_ids[st0:] + main_ids[:st0]
runs = []
for vid in rot:
    if runs and runs[-1][0] == lab[vid]:
        runs[-1][1].append(vid)
    else:
        runs.append([lab[vid], [vid]])
print("runs", [(r[0], len(r[1])) for r in runs])
run_of = {}
for name, ids in runs:
    run_of.setdefault(name, []).append(ids)
# the neighbours share corner vertices: extend each run by one vertex at both ends so strips meet cleanly
hem_run = max(run_of["hem"], key=len)
neck_run = max(run_of["neck"], key=len)
slit_runs = run_of["slit"]

# ---- ribbed waistband --------------------------------------------------------------------------------------------------------------------
down = lambda p: np.array([0.0, 0.0, -1.0])
HH = CFG["hem_h"]
pts = np.array([P[i] for i in hem_run])
rows = make_rows(pts, down, HH, [0.06, 0.16, 0.28, 0.40, 0.52, 0.64, 0.76, 0.88, 1.0], [-0.0003, 0.0007, 0.0010, 0.0011, 0.0011, 0.0011, 0.0010, 0.0009, 0.0008], 0.0030, False)
strip(hem_run, rows, [PART["hem"]], False, stitch_rows=(0,), stitch_tag=STITCH["hem"])

# ---- cuffs ---------------------------------------------------------------------------------------------------------------------------------
end_h = CFG["end_h"]
for name, sd in (("cuff_l", 1), ("cuff_r", -1)):
    axd = fa * np.array([sd, 1, 1])
    pts = np.array([P[i] for i in cuffs[name]])
    rows = make_rows(pts, lambda p, axd=axd: axd, end_h, [0.07, 0.19, 0.31, 0.43, 0.55, 0.67, 0.79, 0.90, 1.0],
                     [-0.0003, 0.0007, 0.0011, 0.0013, 0.0013, 0.0013, 0.0012, 0.0011, 0.0010], 0.0012, True, tight=0.0035, tight_len=0.030)
    strip(cuffs[name], rows, [PART[name]], True, stitch_rows=(0,), stitch_tag=STITCH["cuff"])

# ---- zip tape + teeth along each open edge -----------------------------------------------------------------------------------------------
for ids in slit_runs:
    pts = np.array([P[i] for i in ids])
    sd = 1 if pts[:, 0].mean() > 0 else -1
    dirx = lambda p, sd=sd: np.array([-sd, 0.0, 0.0])
    rows = make_rows(pts, dirx, 0.0175, [0.10, 0.28, 0.46, 0.62, 0.74, 0.80, 0.88, 0.96, 1.0],
                     [0.0004, 0.0010, 0.0013, 0.0013, 0.0013, 0.0021, 0.0027, 0.0027, 0.0022], 0.0016, False)
    strip(ids, rows, [PART["tape"]] * 5 + [PART["teeth"]] * 4, False, stitch_rows=(0, 4), stitch_tag=STITCH["tape"])

# ---- collar roll (inward from the neck seam) --------------------------------------------------------------------------------------------
erun = list(neck_run)
Pn = np.array([P[i] for i in erun])
ez = Pn[:, 2].copy()
for _ in range(6):
    ez[1:-1] = 0.25 * ez[:-2] + 0.5 * ez[1:-1] + 0.25 * ez[2:]
for i, z in zip(erun, ez):
    P[i][2] = z
    JV[i].co.z = z
Pn[:, 2] = ez
S_ROWS = [0.14, 0.34, 0.56, 0.78, 0.94, 1.0]
LIFT = [0.0022, 0.0036, 0.0044, 0.0046, 0.0040, 0.0030]
neck_rows = []
for s, lift in zip(S_ROWS, LIFT):
    row = []
    for p in Pn:
        dx, dy = p[0], p[1] - CY
        Bseam = BF if dy < 0 else BB
        Bopen = BF0 if dy < 0 else BB0
        As = A - (A - A0) * s
        Bs = Bseam - (Bseam - Bopen) * s
        x, y = dx * As / A, CY + dy * Bs / Bseam
        hit = shell_bvh.ray_cast(Vector((x, y, float(Pn[:, 2].max()) + 0.25)), Vector((0, 0, -1)))
        z = hit[0].z if hit[0] is not None else p[2]
        _, nn = on_shell(np.array([x, y, z]))
        row.append(np.array([x, y, z]) + nn * lift)
    neck_rows.append(np.array(row))
for r in range(len(neck_rows)):
    neck_rows[r] = taubin_ring(neck_rows[r], False, 5)
lip = []
for p in neck_rows[-1]:
    inward = np.array([-(p[0]), -(p[1] - CY), 0.0])
    inward /= max(np.linalg.norm(inward), 1e-9)
    _, nn = on_shell(p)
    lip.append(p - nn * 0.0030 + inward * 0.0010)
neck_rows.append(np.array(lip))
strip(erun, neck_rows, [PART["neck"]], False, stitch_rows=(0,), stitch_tag=STITCH["neck"])

# ---- the hood, lying down on the upper back: double-walled, rolled rim -----------------------------------------------------------------------
NK, NS_ = 72, 15
ch = np.array([P[i] for i in erun])
# resample the neck chain by arc length
seg = np.linalg.norm(np.diff(ch, axis=0), axis=1)
cum = np.concatenate([[0], np.cumsum(seg)])
tt = np.linspace(0, cum[-1], NK)
res = np.stack([np.interp(tt, cum, ch[:, d]) for d in range(3)], 1)
res = taubin_ring(res, False, 5)
if res[0, 0] < res[-1, 0]:
    pass
bw = np.clip(((res[:, 1] - CY) / BB + 0.35) / 1.35, 0, 1) ** 1.4
Lh = (0.050 + 0.105 * bw) * SC
a_ = 0.25 + 0.75 * (1 - bw)
b_ = 0.35 + 0.65 * bw
tap = smoothstep(0, 5, np.minimum(np.arange(NK), NK - 1 - np.arange(NK)))
cl = lambda x: float(np.clip(x, 0, 1))


def lift_of(s, k):
    base = 0.0012 + 0.0042 * smoothstep(0, 0.06, s) + 0.030 * smoothstep(0.02, 0.38, s) - 0.009 * smoothstep(0.55, 1.0, s)
    fn = noise.noise(Vector((k * 0.17, s * 2.1, 7.3)))
    ridge = 0.35 * math.exp(-((k - NK / 2) / 2.2) ** 2) * math.sin(math.pi * min(s, 1.0)) * -1.0
    return base * (0.72 + 0.62 * bw[k]) * (0.15 + 0.85 * tap[k]) * (1.0 + 0.16 * fn + ridge * 0.4 + 0.08 * math.sin(k * 0.55 + 4 * s))


rim_rows = []
cur = res.copy()
step_s = np.linspace(0, 1, NS_ + 1)[1:]
rows_pts = [np.array([p + on_shell(p)[1] * lift_of(0.0, k) for k, p in enumerate(cur)])]
rows_pts[0] = rows_pts[0]
ctr_xy = np.array([0.0, CY])
for si in range(1, NS_ + 1):
    s0, s1 = step_s[si - 1] if si > 1 else 0.0, step_s[si - 1]
    nxt = np.empty_like(cur)
    for k in range(NK):
        loc, nn = on_shell(cur[k])
        rv = np.array([cur[k][0] - 0.0, cur[k][1] - CY, 0.0])
        rv /= max(np.linalg.norm(rv), 1e-9)
        d = a_[k] * rv + b_[k] * np.array([0, 0, -1.0])
        d = d - nn * np.dot(d, nn)
        d /= max(np.linalg.norm(d), 1e-9)
        q = cur[k] + d * (Lh[k] / NS_) * (0.65 if k < 2 or k > NK - 3 else 1.0)
        nxt[k] = on_shell(q)[0]
    cur = taubin_ring(nxt, False, 2)
    rows_pts.append(np.array([cur[k] + on_shell(cur[k])[1] * lift_of(step_s[si - 1], k) for k in range(NK)]))
# rim roll: a half circle from the top of the outer wall back down onto the body
rim_top = rows_pts[-1]
lips = []
for ph in np.linspace(0.0, math.pi, 7)[1:]:
    row = []
    for k in range(NK):
        loc, nn = on_shell(cur[k])
        rv = np.array([cur[k][0], cur[k][1] - CY, 0.0])
        rv /= max(np.linalg.norm(rv), 1e-9)
        d = a_[k] * rv + b_[k] * np.array([0, 0, -1.0])
        d = d - nn * np.dot(d, nn)
        d /= max(np.linalg.norm(d), 1e-9)
        top = lift_of(1.0, k)
        rr = max(top / 2.0, 0.0012)
        q = on_shell(cur[k] + d * rr * math.sin(ph))
        row.append(q[0] + q[1] * (rr + (top - rr) * math.cos(ph) * 1.0 if False else rr + rr * math.cos(ph)))
    lips.append(np.array(row))
hood_rows = rows_pts[1:] + lips
base_pts = rows_pts[0]
base_v = [bm.verts.new(Vector(p)) for p in base_pts]
rings_h = strip(None, hood_rows, [PART["hood"]], False, base_verts=base_v)
# stitch: centre-back seam and the rim topstitch
for r in rings_h[1:NS_ + 1]:
    r[NK // 2][st_layer] = STITCH["hood"]
for v in rings_h[NS_ - 1]:
    v[st_layer] = STITCH["hood"]
hood_rim = np.array(rim_top)

# ---- drawcords with aglets --------------------------------------------------------------------------------------------------------------
def front_hit(x, z):
    loc, nrm, idx, d = jersey_bvh.ray_cast(Vector((x, -1.0, z)), Vector((0, 1.0, 0)))
    if loc is None:
        return None, None
    return np.array(loc[:]), np.array(nrm[:]) / np.linalg.norm(nrm[:])


def tube(path, radius, part, nseg=8, cap_end=True, taper_end=0.0):
    path = np.asarray(path)
    T = np.gradient(path, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    ref = np.array([0.0, -1.0, 0.0])
    rings = []
    for i, c in enumerate(path):
        t1 = np.cross(T[i], ref)
        if np.linalg.norm(t1) < 1e-6:
            t1 = np.cross(T[i], [1.0, 0, 0])
        t1 /= np.linalg.norm(t1)
        t2 = np.cross(T[i], t1)
        rr = radius * (1.0 if not taper_end else 1.0 - taper_end * (i / (len(path) - 1)) ** 4)
        rings.append([bm.verts.new(Vector(c + (t1 * math.cos(2 * math.pi * k / nseg) + t2 * math.sin(2 * math.pi * k / nseg)) * rr)) for k in range(nseg)])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(nseg):
            add_face([a[k], a[(k + 1) % nseg], b[(k + 1) % nseg], b[k]], part)
    if cap_end:
        tip = bm.verts.new(Vector(path[-1] + T[-1] * radius * 0.6))
        for k in range(nseg):
            add_face([rings[-1][k], rings[-1][(k + 1) % nseg], tip], part)
    return rings


cord_info = []
for sd in (1, -1):
    # start at the hood rim's front-most point on this side
    tgt = np.array([sd * 0.075 * SC, -0.07, ZF - 0.03])
    ri = int(np.argmin(np.linalg.norm(hood_rim - tgt, axis=1)))
    x0 = float(np.clip(hood_rim[ri][0], sd * 0.052 * SC, sd * 0.095 * SC)) if abs(hood_rim[ri][0]) > 0.04 else sd * 0.07
    z0 = float(hood_rim[ri][2]) - 0.004
    zs = np.linspace(z0, z0 - 0.19, 22)
    path = []
    for i, z in enumerate(zs):
        x = x0 + sd * 0.006 * math.sin(i * 0.35 + (0 if sd > 0 else 1.7)) * i / 21
        loc, nn = front_hit(x, z)
        if loc is None:
            continue
        path.append(loc + nn * 0.0048)
    path = np.array(path)
    tube(path[:-2], 0.0030, PART["cord"], 8, cap_end=False)
    end = path[-3:]
    ad = end[-1] - end[0]
    ad /= np.linalg.norm(ad)
    ap = np.array([end[0] + ad * k * 0.0042 for k in range(0, 6)])
    tube(ap, 0.0034, PART["aglet"], 8, cap_end=True, taper_end=0.35)
    cord_info.append(dict(x=float(x0), z0=float(z0)))
meta["cords"] = cord_info

# ---- keep clear of the rig's real skin ---------------------------------------------------------------------------------------------------
CLR = 0.0020
sV, sF = hkit.rig_skin_points(sex)
sel_m = (sV[:, 2] > 0.85) & (sV[:, 2] < 1.395)
for sd in (1, -1):
    rel = sV * np.array([sd, 1, 1]) - lol
    tt_ = rel @ fa
    sel_m &= ~((tt_ > -0.015) & (sV[:, 0] * sd > 0.15))
sel = np.nonzero(sel_m)[0]
pushable = np.zeros(len(bm.verts), bool)
for f in bm.faces:
    if f[part_layer] in (PART["jersey"], PART["hem"]):
        for v in f.verts:
            pushable[v.index] = True
for it in range(3):
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    gbvh = BVHTree.FromBMesh(bm)
    gkd = KDTree(len(bm.verts))
    for v in bm.verts:
        gkd.insert(v.co, v.index)
    gkd.balance()
    need = np.zeros(len(bm.verts))
    for si in sel:
        sp = Vector(sV[si])
        loc, nrm, idx, dist_ = gbvh.find_nearest(sp, 0.0045)
        if loc is None:
            continue
        s = float(np.dot(np.array((sp - loc)[:]), np.array(nrm[:])))
        amt = (dist_ + CLR) if s > 0 else (CLR - dist_)
        if amt <= 0:
            continue
        for co_, vi, dd in gkd.find_range(sp, 0.016):
            need[vi] = max(need[vi], amt * (1 - dd / 0.018))
    moved = np.nonzero((need > 1e-5) & pushable)[0]
    for vi in moved:
        bm.verts[vi].co = bm.verts[vi].co + bm.verts[vi].normal * need[vi]
    print("clearance pass", it, "moved", len(moved), "max push mm", round(need.max() * 1000, 2))
    if len(moved) == 0:
        break

bm.normal_update()
bm.faces.ensure_lookup_table()
me = bpy.data.meshes.new("garment")
bm.to_mesh(me)
bm.free()
go = bpy.data.objects.new("garment", me)
bpy.context.collection.objects.link(go)
bpy.data.objects.remove(jo)
for p in me.polygons:
    p.use_smooth = True
me.materials.append(hkit.material("fleece", (0.36, 0.36, 0.35), 0.95))
me.materials.append(hkit.material("rib", (0.31, 0.31, 0.30), 0.95))
me.materials.append(hkit.material("trim", (0.62, 0.61, 0.58), 0.85))
me.materials.append(hkit.material("metal", (0.55, 0.55, 0.56), 0.35))
for k in ("lab", "main"):
    meta.pop(k, None)
go["meta"] = json.dumps(meta)
print("garment geo", len(me.vertices), len(me.polygons), "tris", sum(len(p.vertices) - 2 for p in me.polygons))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{G}_{sex}_geo.blend"))
