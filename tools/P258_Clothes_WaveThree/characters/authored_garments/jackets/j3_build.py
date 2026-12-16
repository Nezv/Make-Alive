"""Jacket stage 3 (Blender -b): trimmed body -> full jacket: folds, turned hem / waistband, barrel cuffs, collar, front-edge storm placket
or zipper tape + teeth, pockets, snaps. Env: JACKET (work|leather), SEX, writes <WORK>/<ANAME>_<SEX>_geo.blend (object 'jacket').
Part ids (face attr 'part'): 0 body, 1 hem, 2 cuff_l, 3 cuff_r, 4 collar, 5 front edge (storm placket / zip tape + facing), 6 pocket, 7 hardware.
Material slots: 0 = cloth, 1 = hardware (snaps, zipper teeth, pulls). Collar vertices carry 'cu','cv' (UV0 in metres)."""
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

import jkit
from jkit import ArmGeo, Body, smoothstep, CFG, WORK, ANAME, JACKET

sex = os.environ.get("SEX", "F")
body = Body(sex)
j = body.j
ag = ArmGeo(j)
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"{ANAME}_body_{sex}.blend"))
jo = bpy.data.objects["body"]
meta = json.loads(jo["meta"])
loops = meta["loops"]
HEM0 = meta["hem0"]
A, B, CY = meta["ellipse"]
ZF = meta["zf"]
CUFF_H = meta["cuff_h"]
with bpy.data.libraries.load(os.path.join(WORK, f"{ANAME}_shell_{sex}.blend")) as (src, dst):
    dst.meshes = list(src.meshes)
shell_me = max(dst.meshes, key=lambda m: len(m.vertices))
SV = np.array([v.co[:] for v in shell_me.vertices])
shell_bvh = BVHTree.FromPolygons([tuple(v) for v in SV], [tuple(p.vertices) for p in shell_me.polygons])

PART = dict(body=0, hem=1, cuff_l=2, cuff_r=3, collar=4, front=5, pocket=6, hw=7)
STITCH = dict(collar=1, placket=2, pocket=3, band=4, seam=5, yoke=6)
ST = dict(
    work=dict(fold=0.0036, hang=0.0030, elbow=0.0034, thk=0.0042, hem_turn=0.022, stand=0.040, lean=0.006, rho=0.0060, ethk=0.0034,
              leaf=0.036, leaf_front=0.016, leaf_drop=-0.020, leaf_drop_front=-0.030, cuff_tight=0.0042, cuff_lift=0.0012),
    leather=dict(fold=0.0006, hang=0.0007, elbow=0.0030, thk=0.0036, hem_turn=0.016, stand=0.040, lean=0.008, rho=0.0040, ethk=0.0030,
                 leaf=0.006, leaf_front=0.004, leaf_drop=-0.002, leaf_drop_front=-0.004, cuff_tight=0.0034, cuff_lift=0.0010),
)[JACKET]

bm = bmesh.new()
bm.from_mesh(jo.data)
part_layer = bm.faces.layers.int.new("part")
st_layer = bm.verts.layers.int.new("stitch")
cu_layer = bm.verts.layers.float.new("cu")
cv_layer = bm.verts.layers.float.new("cv")
yoke_layer = bm.faces.layers.int.get("yoke")
side_layer = bm.faces.layers.int.get("side")
kind_layer = bm.verts.layers.int.get("edgekind")
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()
n0 = len(bm.verts)
kind = np.array([v[kind_layer] for v in bm.verts])
P = np.array([v.co[:] for v in bm.verts])
JV = list(bm.verts)

# ---- folds on the body -------------------------------------------------------------------------------------------------------------
bm.normal_update()
N = np.array([v.normal[:] for v in bm.verts])
bnd = kind > 0
kd = KDTree(int(bnd.sum()))
for i in np.nonzero(bnd)[0]:
    kd.insert(P[i], int(i))
kd.balance()
dist = np.array([kd.find(p)[2] for p in P])
vside = np.zeros(n0, int)
for f in bm.faces:
    s = f[side_layer]
    if s:
        for v in f.verts:
            vside[v.index] = 1 if s == 1 else -1
th = np.arctan2(P[:, 0], -(P[:, 1] - CY))
waist_z = j["spine_01"][2]
sh = smoothstep(j["spine_05"][2] + 0.04, j["spine_05"][2] + 0.11, P[:, 2])
phase = np.array([noise.noise(Vector((p[0] * 5, p[1] * 5, p[2] * 5))) for p in P])
hang = smoothstep(waist_z + 0.02, waist_z - 0.12, P[:, 2]) * smoothstep(0.0, 0.06, dist)
disp = ST["hang"] * hang * np.sin(th * 9 + 4 * phase) * (vside == 0)
fold = np.array([noise.fractal(Vector((p[0] * 8, p[1] * 8, p[2] * 8)), 0.55, 2.0, 3) for p in P])
disp += ST["fold"] * fold * smoothstep(0.0, 0.05, dist) * (1 - 0.7 * sh * (vside == 0))
for sd in (1, -1):
    m_ = vside == sd
    if m_.any():
        t_, rho_, ro_ = ag.param(P[m_], sd)
        elbow = np.exp(-((t_ - ag.L1) / 0.05) ** 2)
        gw = np.exp(-np.clip(dist[m_] - 0.02, 0, None) / 0.07)
        # duck-canvas / leather elbow creases: deep rounded folds across the elbow's crook, a few finer ones up and down the forearm
        disp[m_] += ST["elbow"] * elbow * np.sin(t_ * 190 + 2 * phase[m_]) * (np.cos(ro_) > -0.35) + 0.0012 * gw * np.sin(ro_ * 9 + 3 * phase[m_])
for i, v in enumerate(bm.verts):
    v.co = Vector(P[i] + N[i] * disp[i])
bm.verts.ensure_lookup_table()
P = np.array([v.co[:] for v in bm.verts])
body_bvh = BVHTree.FromBMesh(bm)
for f in bm.faces:
    f.material_index = 0
    f[part_layer] = PART["body"]
EXPECT = []                                            # (face, expected outward normal) for the parts oriented explicitly


def add_face(verts, part, expect=None):
    try:
        f = bm.faces.new(verts)
    except ValueError:
        return None
    f.material_index = 1 if part == PART["hw"] else 0
    f[part_layer] = part
    if expect is not None:
        EXPECT.append((f, np.asarray(expect, float)))
    return f


def onbody(p, h):
    loc, nrm, idx, d = body_bvh.find_nearest(Vector(p))
    nn = np.array(nrm[:])
    return np.array(loc[:]) + nn * h, nn


def surf(x, z, lift):
    hit = body_bvh.ray_cast(Vector((x, -1.0, z)), Vector((0, 1.0, 0)))
    if hit[0] is None:
        return np.array([x, -0.1, z]), np.array([0, -1.0, 0])
    nn = np.array(hit[1][:])
    nn /= np.linalg.norm(nn)
    return np.array([x, hit[0].y, z]) + nn * lift, nn


def surf_arc(u, z, lift):
    """A point on the front at signed arc length u (m, +x side positive) from the centre line at height z; walked round the closed eased shell
    (the jacket has no centre line: it is open), then snapped onto the jacket body. A patch keeps its width however far round the hip it sits."""
    f_ = shell_bvh.ray_cast(Vector((0, -1.0, z)), Vector((0, 1.0, 0)))
    b_ = shell_bvh.ray_cast(Vector((0, 1.0, z)), Vector((0, -1.0, 0)))
    cy = 0.5 * (f_[0].y + b_[0].y) if (f_[0] is not None and b_[0] is not None) else CY
    sgn = 1.0 if u >= 0 else -1.0
    want = abs(u)
    th_, acc, prev = 0.0, 0.0, None
    pt = None
    for _ in range(160):
        d = Vector((sgn * math.sin(th_), -math.cos(th_), 0.0))
        h_ = shell_bvh.ray_cast(Vector((0, cy, z)), d)
        if h_[0] is None:
            break
        pt = np.array(h_[0][:])
        if prev is not None:
            acc += np.linalg.norm(pt - prev)
        prev = pt
        if acc >= want:
            break
        th_ += 0.02
    if pt is None:
        return np.array([u, -0.1, z]), np.array([0, -1.0, 0])
    return onbody(pt, lift)


# ---- ordered chains from the main boundary loop: hem run, left / right front edge runs, neck run -------------------------------------
main = loops["main"]
cyc = list(main)
K = len(cyc)
# rotate so the sequence starts at a kind change
for s0 in range(K):
    if kind[cyc[s0]] != kind[cyc[s0 - 1]]:
        break
cyc = cyc[s0:] + cyc[:s0]
runs = []
for i in cyc:
    if runs and runs[-1][0] == kind[i]:
        runs[-1][1].append(i)
    else:
        runs.append([int(kind[i]), [i]])
hemr = [r for r in runs if r[0] == 1]
frontr = [r for r in runs if r[0] == 2]
neckr = [r for r in runs if r[0] == 3]
print("runs", [(r[0], len(r[1])) for r in runs])
hem_chain = max(hemr, key=lambda r: len(r[1]))[1]
neck_chain = max(neckr, key=lambda r: len(r[1]))[1]
front_chains = sorted([r[1] for r in frontr if len(r[1]) > 3], key=lambda c: P[c[len(c) // 2]][0])     # [right (x<0), left (x>0)]
print("chains hem", len(hem_chain), "neck", len(neck_chain), "front", [len(c) for c in front_chains])


def chain_frames(chain):
    """Per chain vertex: tangent T, outward normal n, inward surface direction t (into the cloth, across the edge)."""
    pts = np.array([P[i] for i in chain])
    T = np.gradient(pts, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    nrm = np.array([JV[i].normal[:] for i in chain])
    ins = []
    for k, i in enumerate(chain):
        v = JV[i]
        acc = np.zeros(3)
        for f in v.link_faces:
            acc += np.array(f.calc_center_median()[:]) - P[i]
        acc -= (acc @ T[k]) * T[k]
        acc -= (acc @ nrm[k]) * nrm[k]
        L = np.linalg.norm(acc)
        ins.append(acc / L if L > 1e-9 else np.array([0, 0, 1.0]))
    return pts, T, nrm, np.array(ins)


def smooth_arr(a, passes=4):
    a = a.copy()
    for _ in range(passes):
        a[1:-1] = 0.25 * a[:-2] + 0.5 * a[1:-1] + 0.25 * a[2:]
    return a


def turn_edge(chain, thk, width, part, stitch_tag=STITCH["band"]):
    """A turned edge: a rolled return of thickness `thk` under the edge, then a facing of `width` lying on the inside of the cloth."""
    pts, T, nrm, ins = chain_frames(chain)
    ins = smooth_arr(ins, 3)
    ins /= np.linalg.norm(ins, axis=1)[:, None]
    r1, r2 = [], []
    for k in range(len(chain)):
        a = pts[k] - nrm[k] * thk
        b = a + ins[k] * width - nrm[k] * 0.0006
        if JACKET == "leather" and part == PART["front"]:                 # P161L: lay the facing ON the inside of the cloth (the tangent runs out through a convex chest)
            b = onbody(a + ins[k] * width, 0.0)[0] - nrm[k] * (thk + 0.0004)
        r1.append(bm.verts.new(Vector(a)))
        r2.append(bm.verts.new(Vector(b)))
    for k in range(len(chain) - 1):
        add_face([JV[chain[k]], JV[chain[k + 1]], r1[k + 1], r1[k]], part, expect=-(ins[k] + ins[k + 1]))        # the rolled edge faces away from the cloth
        add_face([r1[k], r1[k + 1], r2[k + 1], r2[k]], part, expect=-(nrm[k] + nrm[k + 1]))                       # the facing faces the body
    for k in range(len(chain)):
        r2[k][st_layer] = stitch_tag
    return pts, T, nrm, ins


# ---- barrel cuffs (closed bands, as the flannel) ---------------------------------------------------------------------------------
def radial_shell(axis_pt, q):
    d = q - axis_pt
    d = d / np.linalg.norm(d)
    loc, nrm, idx, dist_ = shell_bvh.ray_cast(Vector(axis_pt + d * 0.004), Vector(d))
    if loc is None:
        loc, nrm, idx, dist_ = shell_bvh.find_nearest(Vector(q))
    return np.array(loc[:]), np.array(nrm[:])


def build_band(part, loop_ids, direction, height, nrows, tight, lift, axis_fn, smooth_passes=8, closed=True):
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
            if closed:
                cur = 0.25 * np.roll(cur, 1, 0) + 0.5 * cur + 0.25 * np.roll(cur, -1, 0)
            else:
                cur[1:-1] = 0.25 * cur[:-2] + 0.5 * cur[1:-1] + 0.25 * cur[2:]
        rings.append([bm.verts.new(Vector(c)) for c in cur])
    last = np.array([v.co[:] for v in rings[-1]])
    roll = []
    for p in last:
        loc, nrm = radial_shell(axis_fn(p), p)
        nn = nrm / np.linalg.norm(nrm)
        roll.append(bm.verts.new(Vector(p - nn * 0.0030 + direction * 0.0016)))
    rings.append(roll)
    for v in rings[1]:
        v[st_layer] = STITCH["band"]
    for v in rings[-2]:
        v[st_layer] = STITCH["seam"]
    rng_ = range(m_) if closed else range(m_ - 1)
    for a, b in zip(rings[:-1], rings[1:]):
        for k in rng_:
            add_face([a[k], a[(k + 1) % m_], b[(k + 1) % m_], b[k]], part)
    return rings


def regularize_loop(lp, cen_dir):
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


cuff_rings, cuff_info = {}, {}
for name, sd in (("cuff_l", 1), ("cuff_r", -1)):
    lp = loops[name]
    d = ag.fa * np.array([sd, 1, 1])
    regularize_loop(lp, d)
    cen = np.array([P[i] for i in lp]).mean(0)
    cuff_info[name] = (cen, d, sd)
    cuff_rings[name] = build_band(PART[name], lp, d, CUFF_H, 3, ST["cuff_tight"], ST["cuff_lift"], lambda q, cen=cen, d=d: cen + d * ((q - cen) @ d), smooth_passes=10)

# ---- hem: a turned hem (work) or a snug waistband (leather) -----------------------------------------------------------------------------
hem_pts = np.array([P[i] for i in hem_chain])
hem_c = hem_pts.mean(0)
if JACKET == "leather":
    build_band(PART["hem"], hem_chain, np.array([0, 0, -1.0]), 0.034, 3, 0.0040, 0.0, lambda q: np.array([hem_c[0], hem_c[1], q[2]]), closed=False)
else:
    turn_edge(hem_chain, ST["thk"], ST["hem_turn"], PART["hem"])

# ---- collar --------------------------------------------------------------------------------------------------------------------------
Pnk = np.array([P[i] for i in neck_chain])
# order the run so it goes from the wearer's right front round the back to the left front
if Pnk[0][0] > Pnk[-1][0]:
    neck_chain = neck_chain[::-1]
    Pnk = Pnk[::-1]
erun = list(neck_chain)
ez = smooth_arr(np.array([P[i][2] for i in erun]), 60 if JACKET == 'leather' else 6)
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
RHO, STAND, LEAN, THK = ST["rho"], ST["stand"], ST["lean"], ST["ethk"]
front = 1.0 - smoothstep(0.02, 0.14, s_tip)
taper = 0.55 + 0.45 * smoothstep(0.0, 0.014, s_tip)
dE = (ST["leaf"] + ST["leaf_front"] * front) * taper
endh = (ST["leaf_drop"] + (ST["leaf_drop_front"] - ST["leaf_drop"]) * front) * taper
if JACKET == "work":
    STANDv = STAND * (0.80 + 0.20 * smoothstep(0.0, 0.10, s_tip))                # the stand dips toward the opening
else:
    STANDv = STAND * (0.88 + 0.12 * smoothstep(0.0, 0.06, s_tip))


def collar_path(i):
    Sv = STANDv[i]
    pth = [(0.0, 0.0), (-LEAN * 0.45, Sv * 0.5), (-LEAN, Sv)]
    C = (-LEAN + RHO, Sv)
    for deg in (150, 90, 30):
        a = math.radians(deg)
        pth.append((C[0] + RHO * math.cos(a), C[1] + RHO * math.sin(a)))
    Fp = (-LEAN + 2 * RHO, Sv)
    pth.append(Fp)
    end = (Fp[0] + dE[i], endh[i])
    Q = (Fp[0] + 0.32 * dE[i], Fp[1] + 0.50 * (endh[i] - Fp[1]))
    for t in (0.34, 0.68, 1.0):
        pth.append(((1 - t) ** 2 * Fp[0] + 2 * (1 - t) * t * Q[0] + t * t * end[0], (1 - t) ** 2 * Fp[1] + 2 * (1 - t) * t * Q[1] + t * t * end[1]))
    return np.array(pth)


rings_c, rings_u = [], []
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
    rings_c.append(np.array([Pn[i] + out[i] * r + np.array([0, 0, h]) for (r, h) in ring2d]))
    rings_u.append(np.array(sv))
rings_c = np.array(rings_c)
Kc = rings_c.shape[1]
cv_ = [[bm.verts.new(Vector(rings_c[i, k])) for k in range(Kc)] for i in range(mE)]
nK = (Kc - 1) // 2
for i in range(mE):
    for k in range(Kc):
        cv_[i][k][cu_layer] = float(arc[i])
        cv_[i][k][cv_layer] = float(rings_u[i][k])
    for k in (nK - 1, nK + 2):
        cv_[i][k][st_layer] = STITCH["collar"]
pc = PART["collar"]
for i in range(mE - 1):
    for k in range(Kc):
        add_face([cv_[i][k], cv_[i][(k + 1) % Kc], cv_[i + 1][(k + 1) % Kc], cv_[i + 1][k]], pc)
for i in (0, mE - 1):
    add_face([cv_[i][k] for k in range(Kc)][::(1 if i == 0 else -1)], pc)
collar_ends = (Pn[0].copy(), Pn[-1].copy())
meta["collar_ends"] = [list(map(float, collar_ends[0])), list(map(float, collar_ends[1]))]

# ---- hardware -------------------------------------------------------------------------------------------------------------------------
def add_button(c, nrm, rad=0.0056, sides=10, tall=1.0):
    nrm = np.asarray(nrm, float)
    nrm /= np.linalg.norm(nrm)
    t1 = np.cross(nrm, [0, 0, 1.0])
    if np.linalg.norm(t1) < 0.2:
        t1 = np.cross(nrm, [1.0, 0, 0])
    t1 /= np.linalg.norm(t1)
    t2 = np.cross(nrm, t1)
    prof = [(rad * 0.97, 0.0004), (rad, 0.0016 * tall), (rad * 0.86, 0.0023 * tall), (rad * 0.55, 0.0017 * tall)]
    rings = [[bm.verts.new(Vector(c + nrm * h + (t1 * math.cos(2 * math.pi * k / sides) + t2 * math.sin(2 * math.pi * k / sides)) * r)) for k in range(sides)] for (r, h) in prof]
    ctr = bm.verts.new(Vector(c + nrm * 0.0013 * tall))
    for a, b_ in zip(rings[:-1], rings[1:]):
        for k in range(sides):
            add_face([a[k], a[(k + 1) % sides], b_[(k + 1) % sides], b_[k]], PART["hw"], expect=nrm)
    for k in range(sides):
        add_face([rings[-1][k], rings[-1][(k + 1) % sides], ctr], PART["hw"], expect=nrm)


def teeth_strip(pts, T, nrm, ins, s0, width, pitch=0.0046, h0=0.0014, h1=0.0036, onb=True):
    """A square-wave track of zipper teeth along a polyline (pts), lying on the cloth at inward offset s0, `width` across."""
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    nt = int(L[-1] / pitch)
    cols = []
    for k in range(nt):
        for ph, hh in ((0.0, h0), (0.04, h1), (0.5, h1), (0.54, h0)):
            u = (k + ph) * pitch
            idx = int(np.clip(np.searchsorted(L, u) - 1, 0, len(pts) - 2))
            w = (u - L[idx]) / max(L[idx + 1] - L[idx], 1e-9)
            p = pts[idx] * (1 - w) + pts[idx + 1] * w
            nn = nrm[idx] * (1 - w) + nrm[idx + 1] * w
            nn /= np.linalg.norm(nn)
            tt = ins[idx] * (1 - w) + ins[idx + 1] * w
            tt /= np.linalg.norm(tt)
            col = []
            for s in (s0, s0 + width):
                q = p + tt * s
                if onb:
                    q, nb = onbody(q, 0.0)
                else:
                    nb = nn
                col.append(bm.verts.new(Vector(q + nb * hh)))
            cols.append(col)
    for a, b_ in zip(cols[:-1], cols[1:]):
        add_face([a[0], b_[0], b_[1], a[1]], PART["hw"], expect=(nrm[len(nrm) // 2]))
    return nt


# ---- front edges -----------------------------------------------------------------------------------------------------------------------
chain_info = []
for ci, ch in enumerate(front_chains):
    pts_, T_, nrm_, ins_ = turn_edge(ch, ST["thk"], 0.030, PART["front"], STITCH["placket"])
    chain_info.append((ch, pts_, T_, nrm_, ins_))
if JACKET == "work":
    # the storm placket: a 34 mm flap on the outside of each front edge, two topstitch lines, a snap every 70 mm
    SS = [0.0, 0.0045, 0.0170, 0.0295, 0.0340]
    SH = [0.0030, 0.0034, 0.0034, 0.0034, 0.0004]
    for ch, pts_, T_, nrm_, ins_ in chain_info:
        rowsv = []
        for k in range(len(ch)):
            row = []
            for s, h in zip(SS, SH):
                q, nb = onbody(pts_[k] + ins_[k] * s, h)
                row.append(bm.verts.new(Vector(q)))
            row[1][st_layer] = STITCH["placket"]
            row[3][st_layer] = STITCH["placket"]
            rowsv.append(row)
        for k in range(len(ch) - 1):
            for jj in range(len(SS) - 1):
                add_face([rowsv[k][jj], rowsv[k][jj + 1], rowsv[k + 1][jj + 1], rowsv[k + 1][jj]], PART["front"], expect=nrm_[k])
        Lc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts_, axis=0), axis=1))])
        for u in np.arange(0.050, Lc[-1] - 0.03, 0.070):
            k = int(np.clip(np.searchsorted(Lc, u), 0, len(ch) - 1))
            q, nb = onbody(pts_[k] + ins_[k] * 0.0170, 0.0034)
            add_button(q, nb, rad=0.0058, sides=10)
else:
    # a zipper on each front edge: 16 mm tape and a track of square-wave metal teeth along the edge
    zip_n = 0
    for ch, pts_, T_, nrm_, ins_ in chain_info:
        SS = [0.0, 0.0030, 0.0160]
        SH = [0.0018, 0.0026, 0.0016]                                   # P161L: clear of the body (was 0.8-1.6 mm: z-fighting patches)
        rowsv = []
        for k in range(len(ch)):
            row = []
            for s, h in zip(SS, SH):
                q, nb = onbody(pts_[k] + ins_[k] * s, h)
                row.append(bm.verts.new(Vector(q)))
            row[2][st_layer] = STITCH["placket"]
            rowsv.append(row)
        for k in range(len(ch) - 1):
            for jj in range(len(SS) - 1):
                add_face([rowsv[k][jj], rowsv[k][jj + 1], rowsv[k + 1][jj + 1], rowsv[k + 1][jj]], PART["front"], expect=nrm_[k])
        zip_n += teeth_strip(pts_, T_, nrm_, ins_, 0.0006, 0.0048)
    # the slider and pull at the bottom of the left track
    ch, pts_, T_, nrm_, ins_ = chain_info[-1]
    k = 3
    q, nb = onbody(pts_[k] + ins_[k] * 0.003, 0.0)
    tdn = -(pts_[min(k + 3, len(ch) - 1)] - pts_[k])
    tdn /= np.linalg.norm(tdn)
    # slider body (a small box) + pull tab hanging down
    sl = [q + nb * 0.0040 + tdn * a_ + ins_[k] * b_ for a_ in (-0.007, 0.007) for b_ in (-0.0055, 0.0055)]
    sl_b = [q + nb * 0.0012 + tdn * a_ + ins_[k] * b_ for a_ in (-0.007, 0.007) for b_ in (-0.0055, 0.0055)]
    sv_ = [bm.verts.new(Vector(c)) for c in sl + sl_b]
    for quad in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        add_face([sv_[i] for i in quad], PART["hw"], expect=(np.array(sv_[quad[0]].co[:]) - q))
    pull = [q + nb * (0.0044 - 0.0005 * i_) + tdn * (0.007 + 0.011 * i_) + ins_[k] * b_ for i_ in (0, 1, 2) for b_ in (-0.0035, 0.0035)]
    pv_ = [bm.verts.new(Vector(c)) for c in pull]
    add_face([pv_[0], pv_[1], pv_[3], pv_[2]], PART["hw"], expect=nb)
    add_face([pv_[2], pv_[3], pv_[5], pv_[4]], PART["hw"], expect=nb)
    meta["zip_teeth"] = zip_n


# ---- pockets ---------------------------------------------------------------------------------------------------------------------------
def edge_grid(a, b, n):
    inner = np.linspace(a + 0.0125, b - 0.0125, n)
    return np.concatenate([[a, a + 0.005], inner, [b - 0.005, b]])


def patch(xc, zc, PW, PH, rc, rim, tilt=0.0, nx=6, nz=6, top_round=False, sink=0.0):
    """A raised patch (or welt) on the front: rounded bottom corners, a rim; optional tilt (radians) of the whole patch about its centre."""
    xs = edge_grid(-PW, PW, nx)
    zz = edge_grid(-PH, PH, nz)
    ca, sa = math.cos(tilt), math.sin(tilt)
    gp = []
    for z in zz:
        row = []
        for x in xs:
            xx, zz_ = x, z
            for cx, sgn in ((-PW + rc, -1), (PW - rc, 1)):
                for cz, sz in ((-PH + rc, -1),) + (((PH - rc, 1),) if top_round else ()):
                    if (zz_ - cz) * sz > 0 and (xx - cx) * sgn > 0:
                        d_ = np.array([xx - cx, zz_ - cz])
                        L_ = np.linalg.norm(d_)
                        if L_ > rc:
                            d_ = d_ / L_ * rc
                            xx, zz_ = cx + d_[0], cz + d_[1]
            db = min(xx + PW, PW - xx, zz_ + PH, PH - zz_)
            h = rim[0] + rim[1] * smoothstep(0.0, rim[2], db) - sink * (1 - smoothstep(0.0, 0.012, db))
            X = xc + xx * ca - zz_ * sa
            Z = zc + xx * sa + zz_ * ca
            p, nn = surf_arc(X, Z, h)
            v = bm.verts.new(Vector(p))
            row.append((v, db, nn))
        gp.append(row)
    for row in gp:
        for (v, db, nn) in row:
            if 0.0045 < db < 0.0055:
                v[st_layer] = STITCH["pocket"]
    for i in range(len(gp) - 1):
        for jj in range(len(xs) - 1):
            add_face([gp[i][jj][0], gp[i][jj + 1][0], gp[i + 1][jj + 1][0], gp[i + 1][jj][0]], PART["pocket"], expect=gp[i][jj][2])
    return gp


xch = 0.140 if sex == "F" else 0.150
zch = ZF - (0.150 if sex == "F" else 0.160)
zhp = HEM0 + (0.085 if JACKET == "work" else 0.050)
xhp = 0.185 if sex == "F" else 0.200
pk = {}
if JACKET == "work":
    for sd in (1, -1):
        # chest patch pocket with a flap and a snap
        patch(sd * xch, zch, 0.050, 0.055, 0.010, (0.0004, 0.0019, 0.0065))
        gf = patch(sd * xch, zch + 0.058, 0.053, 0.020, 0.006, (0.0012, 0.0030, 0.0055), top_round=True, nx=6, nz=3)
        fp, fnn = surf_arc(sd * xch, zch + 0.048, 0.0050)
        add_button(fp, fnn, rad=0.0050, sides=10)
        # hand patch pocket
        patch(sd * xhp, zhp, 0.068, 0.078, 0.014, (0.0004, 0.0021, 0.0075), tilt=sd * 0.10, nx=7, nz=7)
    pk = dict(chest_x=xch, chest_z=zch, hand_x=xhp, hand_z=zhp)
else:
    for sd in (1, -1):
        # slanted zip welt hand pockets: a long low rim round a sunk slot, a zip track along the slot
        gp = patch(sd * xhp, zhp, 0.062, 0.016, 0.008, (0.0006, 0.0030, 0.0050), tilt=sd * 0.20, nx=7, nz=3, top_round=True, sink=0.0028)
    # one angled zip chest pocket on the wearer's left
    patch(xch, zch, 0.050, 0.014, 0.007, (0.0006, 0.0026, 0.0045), tilt=-0.20, nx=6, nz=3, top_round=True, sink=0.0024)
    # zip teeth along each pocket slot
    for sd, xc_, zc_, tl in ((1, xhp, zhp, 0.20), (-1, -xhp, zhp, -0.20), (1, xch, zch, -0.20)):
        ang = tl if sd == 1 else tl
        pts = []
        for u in np.linspace(-0.052, 0.052, 24):
            X = xc_ + u * math.cos(ang)
            Z = zc_ + u * math.sin(ang)
            pts.append(surf_arc(X, Z, 0.0)[0])
        pts = np.array(pts)
        nrms = np.array([surf_arc(xc_ + u * math.cos(ang), zc_ + u * math.sin(ang), 0.0)[1] for u in np.linspace(-0.052, 0.052, 24)])
        Tt = np.gradient(pts, axis=0)
        Tt /= np.linalg.norm(Tt, axis=1)[:, None]
        insd = np.cross(nrms, Tt)
        insd /= np.linalg.norm(insd, axis=1)[:, None]
        teeth_strip(pts + nrms * 0.0014, Tt, nrms, insd, -0.0013, 0.0026, pitch=0.0042, h0=0.0006, h1=0.0020, onb=False)
    pk = dict(chest_x=xch, chest_z=zch, hand_x=xhp, hand_z=zhp)
meta["pockets"] = pk

# ---- cuff hardware: snap tab (work) / a short wrist zip (leather) ---------------------------------------------------------------------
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
    if JACKET == "work":
        add_button(pcur + radial * 0.0010, radial, rad=0.0058, sides=10)
    else:
        # zip: a strip of teeth running along the cuff at this angle (from the cuff edge up the forearm)
        ptsz = np.array([cen + d * (-0.002 - 0.014 * k_) + radial * (np.linalg.norm(pcur - (cen + d * ((pcur - cen) @ d))) + 0.0016) for k_ in range(0, 8)])
        ptsz_n = np.array([radial for _ in ptsz])
        Tt = np.array([d for _ in ptsz])
        insd = np.array([np.cross(radial, d) for _ in ptsz])
        teeth_strip(ptsz, Tt, ptsz_n, insd, -0.0013, 0.0026, pitch=0.0042, h0=0.0006, h1=0.0020, onb=False)

# ---- collar snaps -------------------------------------------------------------------------------------------------------------------
for e_i, (pe, sd_) in enumerate(((collar_ends[0], 1), (collar_ends[1], -1))):
    nn = np.array([pe[0] * 0.0, -1.0, 0.0]) + np.array([-sd_ * 0.35, 0, 0]) * 0
    add_button(pe + np.array([0.0, 0.0, STAND * 0.55]) + np.array([-sd_ * 0.001, -0.002, 0.0]), np.array([0.0, -1.0, 0.1]), rad=0.0046, sides=8)

# ---- yoke seam: stitch where a yoke face meets a body face --------------------------------------------------------------------------
if yoke_layer is not None:
    for e in bm.edges:
        fs = e.link_faces
        if len(fs) == 2 and fs[0][part_layer] == 0 and fs[1][part_layer] == 0 and fs[0][yoke_layer] != fs[1][yoke_layer] and fs[0][side_layer] == 0 and fs[1][side_layer] == 0:
            for v in e.verts:
                v[st_layer] = STITCH["yoke"]
if JACKET == "leather":
    # stitched panel seams down the sleeves and across the chest: tag a column of edge vertices
    pass

bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.link_faces and any(f[part_layer] == PART["pocket"] for f in v.link_faces)], dist=1e-5)
bm.faces.ensure_lookup_table()
bm.verts.ensure_lookup_table()
# ---- orient: explicit expectations, then the collar as a solid ------------------------------------------------------------------------------
bm.normal_update()
for f, ex in EXPECT:
    if f.is_valid and np.dot(np.array(f.normal[:]), ex) < 0:
        f.normal_flip()
bm.normal_update()
for f in bm.faces:
    pt = f[part_layer]
    if pt in (PART["body"], PART["collar"], PART["front"], PART["hw"]):
        continue
    if any(f is e[0] for e in EXPECT[:0]):
        continue
cf = [f for f in bm.faces if f[part_layer] == PART["collar"]]
bmesh.ops.recalc_face_normals(bm, faces=cf)
# cuff bands outward (radial), as the flannel
for f in bm.faces:
    pt = f[part_layer]
    if pt in (PART["cuff_l"], PART["cuff_r"]):
        cen, d, sd = cuff_info["cuff_l" if pt == PART["cuff_l"] else "cuff_r"]
        c = np.array(f.calc_center_median()[:])
        o = (c - cen) - ((c - cen) @ d) * d
        if np.dot(np.array(f.normal[:]), o) < 0:
            f.normal_flip()
    elif pt == PART["hem"] and JACKET == "leather":
        c = np.array(f.calc_center_median()[:])
        o = np.array([c[0] - hem_c[0], c[1] - hem_c[1], 0.0])
        if np.dot(np.array(f.normal[:]), o) < 0:
            f.normal_flip()
bm.normal_update()
dmesh = bpy.data.meshes.new("jacket")
bm.to_mesh(dmesh)
bm.free()
po = bpy.data.objects.new("jacket", dmesh)
bpy.context.collection.objects.link(po)
bpy.data.objects.remove(jo)
for p in dmesh.polygons:
    p.use_smooth = True
cloth_rgb = (0.43, 0.38, 0.30) if JACKET == "work" else (0.075, 0.072, 0.07)
dmesh.materials.append(jkit.material(f"{ANAME}_cloth", cloth_rgb, 0.95 if JACKET == "work" else 0.55))
dmesh.materials.append(jkit.material(f"{ANAME}_hw", (0.55, 0.53, 0.50), 0.35))
po["meta"] = json.dumps(meta)
print("jacket geo", len(dmesh.vertices), len(dmesh.polygons), "tris", sum(len(p.vertices) - 2 for p in dmesh.polygons))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{ANAME}_{sex}_geo.blend"))
