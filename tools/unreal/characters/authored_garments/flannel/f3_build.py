"""Flannel stage 3 (Blender -b): shirt body -> full flannel: folds, rolled hem, barrel cuffs with buttons, a closed folded collar
(stand + leaf that lies down round the neck), straight button placket with buttons, patch pocket.
Env: SEX, OUT. Reads <OUT>/jersey_<SEX>.blend + shell_<SEX>.blend, writes <OUT>/flannel_<SEX>_geo.blend (object 'flannel').
Material slots: 0 = flannel (all cloth), 1 = button. Parts (face attribute 'part'): see PART. Collar vertices carry 'cu','cv' (UV0 in metres)."""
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

import pkit
from pkit import ArmGeo, Body, smoothstep

sex = os.environ.get("SEX", "F")
OUT = os.path.abspath(os.environ["OUT"])
body = Body(sex)
j = body.j
ag = ArmGeo(j)
bkd = KDTree(body.n)
for i_, p_ in enumerate(body.co):
    bkd.insert(p_, i_)
bkd.balance()
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, f"jersey_{sex}.blend"))
jo = bpy.data.objects["jersey"]
meta = json.loads(jo["meta"])
loops = meta["loops"]
HEM0 = meta["hem0"]
A, B, CY = meta["ellipse"]
ZF = meta["zf"]
CUFF_H = meta["cuff_h"]
SLEEVE_END = meta["sleeve_end"]
with bpy.data.libraries.load(os.path.join(OUT, f"shell_{sex}.blend")) as (src, dst):
    dst.meshes = list(src.meshes)
shell_me = max(dst.meshes, key=lambda m: len(m.vertices))
SV = np.array([v.co[:] for v in shell_me.vertices])
shell_bvh = BVHTree.FromPolygons([tuple(v) for v in SV], [tuple(p.vertices) for p in shell_me.polygons])

PART = dict(jersey=0, hem=1, cuff_l=2, cuff_r=3, collar=4, placket=5, pocket=6, button=7)
STITCH = dict(collar=1, placket=2, pocket=3, band=4, seam=5, yoke=6)

bm = bmesh.new()
bm.from_mesh(jo.data)
part_layer = bm.faces.layers.int.new("part")
st_layer = bm.verts.layers.int.new("stitch")
cu_layer = bm.verts.layers.float.new("cu")
cv_layer = bm.verts.layers.float.new("cv")
yoke_layer = bm.faces.layers.int.get("yoke")
side_layer = bm.faces.layers.int.get("side")
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()
n0 = len(bm.verts)
bnd = np.zeros(n0, bool)
for l in loops.values():
    bnd[l] = True
P = np.array([v.co[:] for v in bm.verts])
JV = list(bm.verts)

# ---- folds on the shirt body ---------------------------------------------------------------------------------------------------
bm.normal_update()
N = np.array([v.normal[:] for v in bm.verts])
kd = KDTree(int(bnd.sum()))
for i in np.nonzero(bnd)[0]:
    kd.insert(P[i], int(i))
kd.balance()
dist = np.array([kd.find(p)[2] for p in P])
vside = np.zeros(n0, int)                       # 0 torso, 1 left sleeve, -1 right sleeve (from the faces)
for f in bm.faces:
    s = f[side_layer]
    if s:
        for v in f.verts:
            vside[v.index] = 1 if s == 1 else -1
th = np.arctan2(P[:, 0], -(P[:, 1] - CY))
waist_z = j["spine_01"][2]
sh = smoothstep(j["spine_05"][2] + 0.04, j["spine_05"][2] + 0.11, P[:, 2])
phase = np.array([noise.noise(Vector((p[0] * 5, p[1] * 5, p[2] * 5))) for p in P])
gath = np.exp(-np.clip(dist - 0.02, 0, None) / 0.06) * smoothstep(0.0, 0.03, dist)
hang = smoothstep(waist_z + 0.02, waist_z - 0.12, P[:, 2]) * smoothstep(0.0, 0.06, dist)
disp = 0.0014 * gath * np.sin(th * 14 + 3 * phase)
disp += 0.0042 * hang * np.sin(th * 9 + 4 * phase) * (vside == 0)                      # the tail hangs in soft vertical folds
fold = np.array([noise.fractal(Vector((p[0] * 8, p[1] * 8, p[2] * 8)), 0.55, 2.0, 3) for p in P])
disp += 0.0040 * fold * smoothstep(0.0, 0.05, dist) * (1 - 0.7 * sh * (vside == 0))
# sleeves: wrinkles round the forearm and in the elbow's crook
for sd in (1, -1):
    m_ = vside == sd
    if m_.any():
        t_, rho_, ro_ = ag.param(P[m_], sd)
        elbow = np.exp(-((t_ - ag.L1) / 0.06) ** 2)
        gw = np.exp(-np.clip(dist[m_] - 0.02, 0, None) / 0.07)
        disp[m_] += 0.0020 * elbow * np.sin(t_ * 150 + 2 * phase[m_]) * (np.cos(ro_) > -0.2) + 0.0016 * gw * np.sin(ro_ * 9 + 3 * phase[m_])
for i, v in enumerate(bm.verts):
    v.co = Vector(P[i] + N[i] * disp[i])
bm.verts.ensure_lookup_table()
P = np.array([v.co[:] for v in bm.verts])
jersey_bvh = BVHTree.FromBMesh(bm)
for f in bm.faces:
    f.material_index = 0
    f[part_layer] = PART["jersey"]


def add_face(verts, part):
    try:
        f = bm.faces.new(verts)
    except ValueError:
        return None
    f.material_index = 1 if part == PART["button"] else 0
    f[part_layer] = part
    return f


def radial_shell(axis_pt, q):
    d = q - axis_pt
    d = d / np.linalg.norm(d)
    loc, nrm, idx, dist_ = shell_bvh.ray_cast(Vector(axis_pt + d * 0.004), Vector(d))
    if loc is None:
        loc, nrm, idx, dist_ = shell_bvh.find_nearest(Vector(q))
    return np.array(loc[:]), np.array(nrm[:])


def loop_order(l):
    return l


# ---- bands: the rolled hem and the barrel cuffs -------------------------------------------------------------------------------------
def build_band(part, loop_ids, direction, height, nrows, tight, lift, axis_fn, smooth_passes=8):
    pts = np.array([P[i] for i in loop_ids])
    m_ = len(loop_ids)
    rings = [[JV[i] for i in loop_ids]]
    for r in range(1, nrows + 1):
        h = height * r / nrows
        cur = []
        for k, p in enumerate(pts):
            q = p + direction * (h + 0.002)
            loc, nrm = radial_shell(axis_fn(q), q)
            nn = nrm / np.linalg.norm(nrm)
            cur.append(loc - nn * tight + nn * lift)
        cur = np.array(cur)
        for _ in range(smooth_passes):
            cur = 0.25 * np.roll(cur, 1, 0) + 0.5 * cur + 0.25 * np.roll(cur, -1, 0)
        rings.append([bm.verts.new(Vector(c)) for c in cur])
    last = np.array([v.co[:] for v in rings[-1]])
    roll = []
    for p in last:
        loc, nrm = radial_shell(axis_fn(p), p)
        nn = nrm / np.linalg.norm(nrm)
        roll.append(bm.verts.new(Vector(p - nn * 0.0022 + direction * 0.0016)))
    rings.append(roll)
    for v in rings[1]:
        v[st_layer] = STITCH["band"]
    for v in rings[-2]:
        v[st_layer] = STITCH["seam"]
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(m_):
            add_face([a[k], a[(k + 1) % m_], b[(k + 1) % m_], b[k]], part)
    return rings


def regularize_loop(lp, cen_dir, sd):
    """Flatten a cuff loop into the plane across the arm and round it off."""
    pts = np.array([P[i] for i in lp])
    cen = pts.mean(0)
    d = cen_dir
    rel = pts - cen
    rel -= np.outer(rel @ d, d)
    e1 = np.cross(d, [0, 0, 1.0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    th_ = np.arctan2(rel @ e2, rel @ e1)
    rad = np.linalg.norm(rel, axis=1)
    order = np.argsort(th_)
    rs = rad[order]
    for _ in range(6):
        rs = 0.25 * np.roll(rs, 1) + 0.5 * rs + 0.25 * np.roll(rs, -1)
    r_s = np.empty_like(rad)
    r_s[order] = rs
    r_s = np.minimum(r_s, np.median(r_s) * 1.2)
    new = cen + (np.cos(th_) * r_s)[:, None] * e1 + (np.sin(th_) * r_s)[:, None] * e2
    for i, np_ in zip(lp, new):
        P[i] = np_
        JV[i].co = Vector(np_)


hem_loop = loops["hem"]
hem_c = np.array([P[i] for i in hem_loop]).mean(0)
hem_rings = build_band(PART["hem"], hem_loop, np.array([0, 0, -1.0]), 0.012, 2, 0.0008, 0.0, lambda q: np.array([hem_c[0], hem_c[1], q[2]]))
cuff_rings = {}
cuff_info = {}
for name, sd in (("cuff_l", 1), ("cuff_r", -1)):
    lp = loops[name]
    d = ag.fa * np.array([sd, 1, 1])
    regularize_loop(lp, d, sd)
    cen = np.array([P[i] for i in lp]).mean(0)
    cuff_info[name] = (cen, d, sd)
    cuff_rings[name] = build_band(PART[name], lp, d, CUFF_H, 3, 0.0036, 0.0012, lambda q, cen=cen, d=d: cen + d * ((q - cen) @ d), smooth_passes=10)

# ---- the collar: a closed stand + a leaf that folds down and lies round the neck -------------------------------------------------------
neck = loops["neck"]
Pnk = np.array([P[i] for i in neck])
phi = np.arctan2(Pnk[:, 0] / A, -(Pnk[:, 1] - CY) / B)       # 0 = centre front
order = np.argsort(phi)
GAPX = 0.0045
sorted_ids = [neck[i] for i in order]
sorted_phi = phi[order]
# the run from the front-left gap edge round the back to the front-right gap edge: phi from +gap round to 2pi-gap
sel = [(i, p) for i, p in zip(sorted_ids, sorted_phi) if abs(P[i][0]) > GAPX or P[i][1] > CY]
ids_pos = [(i, p) for i, p in sel if p >= 0]
ids_neg = [(i, p + 2 * math.pi) for i, p in sel if p < 0]
erun = [i for i, p in sorted(ids_pos + ids_neg, key=lambda t: t[1])]
# smooth z of the run (the ray-cast leaves bumps)
ez = np.array([P[i][2] for i in erun])
for _ in range(6):
    ez[1:-1] = 0.25 * ez[:-2] + 0.5 * ez[1:-1] + 0.25 * ez[2:]
for i, z in zip(erun, ez):
    P[i][2] = z
    JV[i].co.z = z
Pn = np.array([P[i] for i in erun])
mE = len(Pn)
seg = np.linalg.norm(np.diff(Pn, axis=0), axis=1)
arc = np.concatenate([[0], np.cumsum(seg)])
total = arc[-1]
s_tip = np.minimum(arc, total - arc)
out = np.array([(p[0] / (A * A), (p[1] - CY) / (B * B), 0.0) for p in Pn])
out /= np.linalg.norm(out, axis=1)[:, None]
RHO, STAND, LEAN, THK = 0.0048, 0.0235, 0.0060, 0.0024
front = 1.0 - smoothstep(0.02, 0.12, s_tip)
taper = 0.55 + 0.45 * smoothstep(0.0, 0.014, s_tip)                       # a rounded point, not a square end
dE = (0.019 + 0.030 * front) * taper
endh = (-0.014 - 0.034 * front) * taper


def collar_path(i):
    pth = [(0.0, 0.0), (-LEAN * 0.45, STAND * 0.5), (-LEAN, STAND)]
    C = (-LEAN + RHO, STAND)
    for deg in (150, 90, 30):
        a = math.radians(deg)
        pth.append((C[0] + RHO * math.cos(a), C[1] + RHO * math.sin(a)))
    Fp = (-LEAN + 2 * RHO, STAND)
    pth.append(Fp)
    end = (Fp[0] + dE[i], endh[i])
    Q = (Fp[0] + 0.32 * dE[i], Fp[1] + 0.50 * (endh[i] - Fp[1]))
    for t in (0.34, 0.68, 1.0):
        pth.append(((1 - t) ** 2 * Fp[0] + 2 * (1 - t) * t * Q[0] + t * t * end[0], (1 - t) ** 2 * Fp[1] + 2 * (1 - t) * t * Q[1] + t * t * end[1]))
    return np.array(pth)


rings_c = []
rings_u = []
for i in range(mE):
    pth = collar_path(i)
    T = np.gradient(pth, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    Nn = np.stack([T[:, 1], -T[:, 0]], 1)
    side_a = pth + Nn * THK / 2
    side_b = pth - Nn * THK / 2
    ring2d = list(side_a) + [pth[-1] + T[-1] * 0.0007] + list(side_b[::-1])
    sp = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pth, axis=0), axis=1))])
    sv = list(sp) + [sp[-1]] + list(sp[::-1])
    Fr = -LEAN + 2 * RHO
    sgx = -np.sign(Pn[i][0]) if abs(Pn[i][0]) > 1e-4 else 0.0
    rings_c.append(np.array([Pn[i] + out[i] * r + np.array([sgx * 0.013 * front[i] * float(np.clip((r - Fr) / max(dE[i], 1e-4), 0, 1)), 0, h]) for (r, h) in ring2d]))
    rings_u.append(np.array(sv))
rings_c = np.array(rings_c)
K = rings_c.shape[1]
for i in range(mE):
    for k in range(K):
        p = rings_c[i, k]
        loc, nrm, idx, d_ = jersey_bvh.find_nearest(Vector(p))
        if loc is None:
            continue
        nn = np.array(nrm[:])
        sgn = np.dot(p - np.array(loc[:]), nn)
        if sgn < 0.0012 and np.dot(nn, out[i]) > -0.2 and p[2] < Pn[i][2] + 0.012:
            rings_c[i, k] = np.array(loc[:]) + nn * 0.0012
cv_ = [[bm.verts.new(Vector(rings_c[i, k])) for k in range(K)] for i in range(mE)]
nK = (K - 1) // 2
for i in range(mE):
    for k in range(K):
        cv_[i][k][cu_layer] = float(arc[i])
        cv_[i][k][cv_layer] = float(rings_u[i][k])
    for k in (3, K - 4):                          # the edge-stitch of the leaf, both faces
        pass
    for k in (nK - 1, nK + 2):
        cv_[i][k][st_layer] = STITCH["collar"]
pc = PART["collar"]
for i in range(mE - 1):
    for k in range(K):
        add_face([cv_[i][k], cv_[i][(k + 1) % K], cv_[i + 1][(k + 1) % K], cv_[i + 1][k]], pc)
for i in (0, mE - 1):
    add_face([cv_[i][k] for k in range(K)][::(1 if i == 0 else -1)], pc)
meta["collar_front"] = [float(Pn[0][0]), float(Pn[0][1]), float(Pn[0][2])]

# ---- relief pieces projected on the chest: placket, pocket ----------------------------------------------------------------------------
def front_hit(x, z):
    loc, nrm, idx, d = jersey_bvh.ray_cast(Vector((x, -1.0, z)), Vector((0, 1.0, 0)))
    if loc is None:
        return None, None
    return np.array(loc[:]), np.array(nrm[:])


def surf(x, z, lift):
    loc, nrm = front_hit(x, z)
    if loc is None:
        loc, nrm = np.array([x, -0.1, z]), np.array([0, -1.0, 0])
    nn = nrm / np.linalg.norm(nrm)
    return np.array([x, loc[1], z]) + nn * lift, nn


# placket: one straight strip, 3.3 cm wide, from under the collar to the hem
ZT = ZF - 0.012
hem_front = min(P[i][2] for i in hem_loop if abs(P[i][0]) < 0.02)
ZB = hem_front + 0.004
NZ = max(8, int((ZT - ZB) / 0.040))
zs = np.linspace(ZT, ZB, NZ)
PXS = [-0.0165, -0.0145, -0.0120, 0.0, 0.0120, 0.0145, 0.0165]
PH = [0.0004, 0.0022, 0.0025, 0.0026, 0.0025, 0.0022, 0.0004]
g = []
for z in zs:
    row = []
    for x, h in zip(PXS, PH):
        p, nn = surf(x, z, h)
        row.append(bm.verts.new(Vector(p)))
    row[2][st_layer] = STITCH["placket"]
    row[4][st_layer] = STITCH["placket"]
    g.append(row)
for i in range(len(g) - 1):
    for jj in range(len(PXS) - 1):
        add_face([g[i][jj], g[i + 1][jj], g[i + 1][jj + 1], g[i][jj + 1]], PART["placket"])
button_z = [ZF - 0.066 - k * ((ZF - 0.066) - (hem_front + 0.095)) / 5.0 for k in range(6)]

# patch pocket on the wearer's left (+x), top edge square, bottom corners rounded
xc_p = 0.098 if sex == "F" else 0.108
PW, PHt = 0.052, 0.058              # half width, half height
zc_p = ZF - (0.130 if sex == "F" else 0.138)
RC = 0.014


def edge_grid(a, b, n):
    inner = np.linspace(a + 0.0125, b - 0.0125, n)
    return np.concatenate([[a, a + 0.005], inner, [b - 0.005, b]])


xs = edge_grid(xc_p - PW, xc_p + PW, 6)
zz = edge_grid(zc_p - PHt, zc_p + PHt, 6)
gp = []
for z in zz:
    row = []
    for x in xs:
        xx, zz_ = x, z
        # rounded bottom corners: pull a point beyond a corner arc back onto it
        for cx, sgn in ((xc_p - PW + RC, -1), (xc_p + PW - RC, 1)):
            cz = zc_p - PHt + RC
            if zz_ < cz and (xx - cx) * sgn > 0:
                d_ = np.array([xx - cx, zz_ - cz])
                L_ = np.linalg.norm(d_)
                if L_ > RC:
                    d_ = d_ / L_ * RC
                    xx, zz_ = cx + d_[0], cz + d_[1]
        # distance to the patch border -> raised rim profile
        db = min(xx - (xc_p - PW), (xc_p + PW) - xx, zz_ - (zc_p - PHt), (zc_p + PHt) - zz_)
        h = 0.0004 + 0.0019 * smoothstep(0.0, 0.0065, db)
        p, nn = surf(xx, zz_, h)
        v = bm.verts.new(Vector(p))
        row.append((v, db))
    gp.append(row)
for ri, row in enumerate(gp):
    for ci, (v, db) in enumerate(row):
        if 0.0045 < db < 0.0055:
            v[st_layer] = STITCH["pocket"]
for i in range(len(gp) - 1):
    for jj in range(len(xs) - 1):
        add_face([gp[i][jj][0], gp[i][jj + 1][0], gp[i + 1][jj + 1][0], gp[i + 1][jj][0]], PART["pocket"])
meta["pocket"] = dict(x=xc_p, z=zc_p, w=PW, h=PHt)


# ---- buttons: a rimmed disc with a dished centre ---------------------------------------------------------------------------------------
def add_button(c, nrm, rad=0.0056, sides=10):
    nrm = np.asarray(nrm, float)
    nrm /= np.linalg.norm(nrm)
    t1 = np.cross(nrm, [0, 0, 1.0])
    if np.linalg.norm(t1) < 0.2:
        t1 = np.cross(nrm, [1.0, 0, 0])
    t1 /= np.linalg.norm(t1)
    t2 = np.cross(nrm, t1)
    prof = [(rad * 0.97, 0.0004), (rad, 0.0016), (rad * 0.86, 0.0023), (rad * 0.55, 0.0017)]
    rings = []
    for (r, h) in prof:
        rings.append([bm.verts.new(Vector(c + nrm * h + (t1 * math.cos(2 * math.pi * k / sides) + t2 * math.sin(2 * math.pi * k / sides)) * r)) for k in range(sides)])
    ctr = bm.verts.new(Vector(c + nrm * 0.0013))
    for a, b_ in zip(rings[:-1], rings[1:]):
        for k in range(sides):
            add_face([a[k], a[(k + 1) % sides], b_[(k + 1) % sides], b_[k]], PART["button"])
    for k in range(sides):
        add_face([rings[-1][k], rings[-1][(k + 1) % sides], ctr], PART["button"])


for z in button_z:
    p, nn = surf(0.0, z, 0.0026)
    add_button(p, nn)
# the collar button, across the stand's front join
cfr = Pn[0]
cfl = Pn[-1]
mid = (cfr + cfl) / 2
p0, n0_ = surf(0.0, ZF + 0.002, 0.0)
cb = np.array([0.0, (cfr[1] + cfl[1]) / 2 - 0.0030, ZF + 0.011])
add_button(cb, np.array([0.0, -1.0, 0.15]), rad=0.0046, sides=8)
for name in ("cuff_l", "cuff_r"):
    cen, d, sd = cuff_info[name]
    rr = cuff_rings[name]
    ring = rr[2]
    want = np.array([sd, 0.35, 0.1])
    want -= (want @ d) * d
    want /= np.linalg.norm(want)
    best = max(range(len(ring)), key=lambda k: (np.array(ring[k].co[:]) - (cen + d * ((np.array(ring[k].co[:]) - cen) @ d))) @ want)
    pcur = np.array(ring[best].co[:])
    radial = pcur - (cen + d * ((pcur - cen) @ d))
    radial /= np.linalg.norm(radial)
    add_button(pcur + radial * 0.0010, radial, rad=0.0050, sides=8)
meta["button_z"] = [float(z) for z in button_z]

# ---- yoke seam: stitch where a yoke face meets a body face ------------------------------------------------------------------------------
if yoke_layer is not None:
    for e in bm.edges:
        fs = e.link_faces
        if len(fs) == 2 and fs[0][part_layer] == 0 and fs[1][part_layer] == 0 and fs[0][yoke_layer] != fs[1][yoke_layer] and fs[0][side_layer] == 0 and fs[1][side_layer] == 0:
            for v in e.verts:
                v[st_layer] = STITCH["yoke"]

pv_ = list({v for f in bm.faces if f[part_layer] == PART["pocket"] for v in f.verts})
bmesh.ops.remove_doubles(bm, verts=pv_, dist=1e-5)
bm.faces.ensure_lookup_table()
bm.verts.ensure_lookup_table()
# ---- orient every added part, merge -----------------------------------------------------------------------------------------------------
bm.normal_update()
bm.faces.ensure_lookup_table()
for f in bm.faces:
    pt = f[part_layer]
    if pt == PART["jersey"] or pt == PART["collar"]:
        continue
    c = np.array(f.calc_center_median()[:])
    nrm = np.array(f.normal[:])
    if pt == PART["hem"]:
        o = np.array([c[0] - hem_c[0], c[1] - hem_c[1], 0.0])
    elif pt in (PART["cuff_l"], PART["cuff_r"]):
        cen, d, sd = cuff_info["cuff_l" if pt == PART["cuff_l"] else "cuff_r"]
        o = (c - cen) - ((c - cen) @ d) * d
    elif pt == PART["button"]:
        loc, nn, idx, dd = jersey_bvh.find_nearest(Vector(c))
        o = np.array(nn[:])
        if np.linalg.norm(c - np.array(loc[:])) > 0.05:      # cuff / collar buttons: away from the body axis
            o = np.array([c[0], c[1] - CY, 0.0]) if c[2] > 1.3 else o
    else:
        loc, nn, idx, dd = jersey_bvh.find_nearest(Vector(c))
        o = np.array(nn[:])
    if np.dot(nrm, o) < 0:
        f.normal_flip()
cf = [f for f in bm.faces if f[part_layer] == PART["collar"]]
bmesh.ops.recalc_face_normals(bm, faces=cf)
# buttons: face the way their rim points (outward from the cloth under them) - fix by their centre test above; cuff buttons by radial
for f in bm.faces:
    if f[part_layer] != PART["button"]:
        continue
    c = np.array(f.calc_center_median()[:])
    best = None
    for name in ("cuff_l", "cuff_r"):
        cen, d, sd = cuff_info[name]
        rel = c - cen
        al = rel @ d
        if 0.0 < al < CUFF_H + 0.01 and np.linalg.norm(rel - al * d) < 0.07:
            best = (cen, d)
    if best is not None:
        o = (c - best[0]) - ((c - best[0]) @ best[1]) * best[1]
        if np.dot(np.array(f.normal[:]), o) < 0:
            f.normal_flip()
bm.normal_update()
dmesh = bpy.data.meshes.new("flannel")
bm.to_mesh(dmesh)
bm.free()
po = bpy.data.objects.new("flannel", dmesh)
bpy.context.collection.objects.link(po)
bpy.data.objects.remove(jo)
for p in dmesh.polygons:
    p.use_smooth = True
dmesh.materials.append(pkit.material("flannel", (0.45, 0.45, 0.46), 0.95))
dmesh.materials.append(pkit.material("button", (0.80, 0.77, 0.70), 0.45))
po["meta"] = json.dumps(meta)
print("flannel geo", len(dmesh.vertices), len(dmesh.polygons), "collar ring", mE, "x", K)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"flannel_{sex}_geo.blend"))
