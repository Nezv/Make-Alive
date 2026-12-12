"""Stage 3 (Blender -b): jersey -> full polo: folds, rib hem + cuffs, folded stand collar, V placket, welt pocket.
Env: SEX, OUT. Reads <OUT>/jersey_<SEX>.blend + shell_<SEX>.blend, writes <OUT>/polo_<SEX>_geo.blend (object 'polo').
Material slots: 0 = pique (jersey, placket, pocket), 1 = rib (hem, cuffs, collar). Parts are in custom int attribute 'part'."""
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

import pkit
from pkit import smoothstep

sex = os.environ.get("SEX", "F")
OUT = os.environ["OUT"]
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, f"jersey_{sex}.blend"))
jo = bpy.data.objects["jersey"]
meta = json.loads(jo["meta"])
loops = meta["loops"]
HEM_Z = meta["hem_z"]
ax = np.array(meta["arm_axis"])
upl = np.array(meta["upperarm"])
A, B, CY = meta["ellipse"]
ZF, APEX, VK = meta["zf"], meta["apex"], meta["vk"]
with bpy.data.libraries.load(os.path.join(OUT, f"shell_{sex}.blend")) as (src, dst):
    dst.meshes = list(src.meshes)
shell_me = max(dst.meshes, key=lambda m: len(m.vertices))
SV = np.array([v.co[:] for v in shell_me.vertices])
shell_bvh = BVHTree.FromPolygons([tuple(v) for v in SV], [tuple(p.vertices) for p in shell_me.polygons])

PART = dict(jersey=0, hem=1, cuff_l=2, cuff_r=3, collar=4, placket=5, pocket=6)
MAT = {0: 0, 1: 1, 2: 1, 3: 1, 4: 1, 5: 0, 6: 0}

# ---- the jersey as bmesh -----------------------------------------------------------------------------------------------------
bm = bmesh.new()
bm.from_mesh(jo.data)
part_layer = bm.faces.layers.int.new("part")
st_layer = bm.verts.layers.int.new("stitch")
bm.verts.ensure_lookup_table()
n0 = len(bm.verts)
bnd = np.zeros(n0, bool)
for l in loops.values():
    bnd[l] = True
P = np.array([v.co[:] for v in bm.verts])

# smooth the neckline's z along the loop (the ray-cast leaves bumps), keeping x,y
neck = loops["neck"]
on_v = np.array([(P[i][2] < ZF - 0.002) and abs(abs(P[i][0]) - VK * (P[i][2] - APEX)) / math.sqrt(1 + VK * VK) < 2e-4 for i in neck])
m = len(neck)
# the V run is contiguous (cyclic): rotate so the ellipse run is first
start = next(i for i in range(m) if on_v[i] and not on_v[(i - 1) % m])
rot = neck[start:] + neck[:start]
onv_r = [on_v[(start + i) % m] for i in range(m)]
nv = sum(onv_r)
vrun = rot[:nv]               # the V from one top, down to the apex, up the other
erun = rot[nv:]               # the ellipse part, from the V's second top round to the first top
assert all(onv_r[:nv]) and not any(onv_r[nv:]), "V run not contiguous"
# smooth z of the ellipse run (ends fixed)
ez = np.array([P[i][2] for i in erun])
for _ in range(6):
    ez[1:-1] = 0.25 * ez[:-2] + 0.5 * ez[1:-1] + 0.25 * ez[2:]
for i, z in zip(erun, ez):
    P[i][2] = z
    bm.verts[i].co.z = z
vrun_pts = np.array([P[i] for i in vrun])
print("V run", nv, "ellipse run", len(erun))

# ---- folds on the jersey ------------------------------------------------------------------------------------------------------
bm.normal_update()
N = np.array([v.normal[:] for v in bm.verts])
# distance to the nearest boundary vertex (euclidean, enough)
from mathutils.kdtree import KDTree
kd = KDTree(int(bnd.sum()))
for i in np.nonzero(bnd)[0]:
    kd.insert(P[i], int(i))
kd.balance()
dist = np.array([kd.find(p)[2] for p in P])
th = np.arctan2(P[:, 0], -(P[:, 1] - CY))
gath = np.exp(-np.clip(dist - 0.025, 0, None) / 0.07) * smoothstep(0.0, 0.03, dist)
phase = np.array([noise.noise(Vector((p[0] * 5, p[1] * 5, p[2] * 5))) for p in P])
disp = 0.0016 * gath * np.sin(th * 13 + 3 * phase) * (0.5 + 0.5 * (P[:, 2] < HEM_Z + 0.25))
fold = np.array([noise.fractal(Vector((p[0] * 9, p[1] * 9, p[2] * 9)), 0.55, 2.0, 3) for p in P])
disp += 0.0035 * fold * smoothstep(0.0, 0.05, dist)
# tension creases from the armpits towards the chest/ribs
for sd in (1, -1):
    c = np.array([sd * 0.13, -0.02, upl[2] - 0.05])
    d = P - c
    ang = np.arctan2(d[:, 2], d[:, 0] * sd)
    r = np.hypot(d[:, 0], d[:, 2])
    disp += 0.0013 * np.sin(ang * 9) * np.exp(-r / 0.10) * smoothstep(0.0, 0.04, dist) * (np.abs(P[:, 0]) < 0.2)
for i, v in enumerate(bm.verts):
    v.co = Vector(P[i] + N[i] * disp[i])
bm.verts.ensure_lookup_table()
P = np.array([v.co[:] for v in bm.verts])
jersey_bvh = BVHTree.FromBMesh(bm)
JV = list(bm.verts)
for f in bm.faces:
    f.material_index = 0
STITCH = dict(collar=1, placket=2, pocket=3, band=4, seam=5)
for f in bm.faces:
    f[part_layer] = PART["jersey"]


def add_face(verts, part):
    try:
        f = bm.faces.new(verts)
    except ValueError:
        return None
    f.material_index = MAT[part]
    f[part_layer] = part
    return f


def nearest_shell(p):
    loc, nrm, idx, d = shell_bvh.find_nearest(Vector(p))
    return np.array(loc[:]), np.array(nrm[:])


def radial_shell(axis_pt, q):
    """The shell's surface along the ray from a point on the body's axis out through q."""
    d = q - axis_pt
    d = d / np.linalg.norm(d)
    loc, nrm, idx, dist = shell_bvh.ray_cast(Vector(axis_pt + d * 0.004), Vector(d))
    if loc is None:
        return nearest_shell(q)
    return np.array(loc[:]), np.array(nrm[:])


def smooth_nrm(bvh, p):
    loc, nrm, idx, d = bvh.find_nearest(Vector(p))
    return np.array(loc[:]), np.array(nrm[:])


# ---- rib bands (hem + cuffs) --------------------------------------------------------------------------------------------------
def order_loop(l):
    return l


def build_band(name, loop_ids, direction, height, rows, tight, step_in, axis_fn):
    """Rings hanging off a boundary loop: row 0 is the loop, row 1 the seam groove, then the rib body. `direction` is a unit vector."""
    pts = np.array([P[i] for i in loop_ids])
    cen = pts.mean(0)
    base = [JV[i] for i in loop_ids]
    rings = [base]
    ease0 = []
    rowsp = []
    for r in range(1, rows + 1):
        h = height * ((r - 1) / (rows - 1)) if rows > 1 else 0.0
        ring = []
        for k, p in enumerate(pts):
            q = p + direction * (0.0035 if r == 1 else 0.0035 + h)
            loc, nrm = radial_shell(axis_fn(q), q)
            # shell surface point, pulled in to a tight fit; the first row is the groove (pulled in more)
            ease = 0.0035 + 0.0007 * math.sin(h * 2 * math.pi / 0.009) if r > 1 else 0.0035 - 0.0012
            nn = nrm / np.linalg.norm(nrm)
            # shell has ~(its own ease) above the skin; tighten by `tight`
            tp = loc - nn * tight + nn * (ease - 0.0035)
            if r == rows:
                tp = tp - direction * 0.0
            ring.append(bm.verts.new(Vector(tp)))
        # smooth the ring along the loop: the shell under it is bumpy at this scale
    cur = np.array([v.co[:] for v in ring])
    for _ in range(10):
        cur = 0.25 * np.roll(cur, 1, 0) + 0.5 * cur + 0.25 * np.roll(cur, -1, 0)
    for v, q in zip(ring, cur):
        v.co = Vector(q)
    rings.append(ring)
    # the last row rolls under a little to give the cut edge some thickness
    last = rings[-1]
    roll = []
    for k, v in enumerate(last):
        p = np.array(v.co[:])
        loc, nrm = radial_shell(axis_fn(p), p)
        nn = nrm / np.linalg.norm(nrm)
        roll.append(bm.verts.new(Vector(p - nn * 0.0022 + direction * 0.0016)))
    rings.append(roll)
    m_ = len(loop_ids)
    for v in rings[1]:
        v[st_layer] = STITCH["band"]
    for v in rings[0]:
        v[st_layer] = STITCH["seam"]
    part = PART[name]
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(m_):
            add_face([a[k], a[(k + 1) % m_], b[(k + 1) % m_], b[k]], part)
    return rings


tight_hem = 0.011
tight_cuff = 0.0105
hem_loop = loops["hem"]
cl = loops["cuff_l"]
cr = loops["cuff_r"]
BAND_H = 0.0385
CUFF_H = 0.019
hem_c = np.array([P[i] for i in hem_loop]).mean(0)
hem_rings = build_band("hem", hem_loop, np.array([0, 0, -1.0]), BAND_H, 6, tight_hem, 0.003, lambda q: np.array([0.0, hem_c[1], q[2]]))
def regularize_cuff(lp, sd):
    """Flatten a cuff loop into the plane across the arm axis and round it off (radius smoothed round the loop)."""
    a = ax * np.array([sd, 1, 1])
    u0 = upl * np.array([sd, 1, 1]) if False else upl
    pts = np.array([P[i] for i in lp])
    q = pts * np.array([sd, 1, 1])
    t = (q - upl) @ ax
    tm = t.mean()
    cen = upl + ax * tm
    rel = q - cen
    rel -= np.outer(rel @ ax, ax)
    e1 = np.cross(ax, [0, 0, 1.0]); e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)
    th = np.arctan2(rel @ e2, rel @ e1)
    rad = np.linalg.norm(rel, axis=1)
    order = np.argsort(th)
    r_s = rad.copy()
    rs = rad[order]
    for _ in range(6):
        rs = 0.25 * np.roll(rs, 1) + 0.5 * rs + 0.25 * np.roll(rs, -1)
    r_s[order] = rs
    # median clip of outliers
    r_s = np.minimum(r_s, np.median(r_s) * 1.25)
    new = cen + (np.cos(th) * r_s)[:, None] * e1 + (np.sin(th) * r_s)[:, None] * e2
    new = new * np.array([sd, 1, 1])
    for i, np_ in zip(lp, new):
        P[i] = np_
        JV[i].co = Vector(np_)


regularize_cuff(cl, 1)
regularize_cuff(cr, -1)
cuff_rings = {}
for name, lp, sd in (("cuff_l", cl, 1), ("cuff_r", cr, -1)):
    a = ax * np.array([sd, 1, 1])
    def axis_fn(q, sd=sd):
        qq = q * np.array([sd, 1, 1])
        t = (qq - upl) @ ax
        return (upl + ax * t) * np.array([sd, 1, 1])
    cuff_rings[name] = build_band(name, lp, a, CUFF_H, 5, tight_cuff, 0.003, axis_fn)

# ---- the folded stand collar --------------------------------------------------------------------------------------------------
Pn = np.array([P[i] for i in erun])
mE = len(Pn)
seg = np.linalg.norm(np.diff(Pn, axis=0), axis=1)
arc = np.concatenate([[0], np.cumsum(seg)])
total = arc[-1]
s_tip = np.minimum(arc, total - arc)
# plan-view outward direction at each collar vertex (from the ellipse's centre)
out = np.array([(p[0] / (A * A), (p[1] - CY) / (B * B), 0.0) for p in Pn])
out /= np.linalg.norm(out, axis=1)[:, None]
RHO, STAND, LEAN, THK = 0.0050, 0.0215, 0.0065, 0.0024
front = smoothstep(0.0, 0.085, total * 0.5 - np.abs(arc - total * 0.5))   # 0 at the back, 1 near the tips
front = 1.0 - smoothstep(0.02, 0.11, s_tip)                                # 1 at the tips, 0 from 11 cm along
dE = 0.018 + 0.026 * front          # leaf end, horizontal reach beyond the fold
endh = -0.012 - 0.026 * front        # leaf end height relative to the neckline


def collar_path(i):
    pth = [(0.0, 0.0), (-LEAN * 0.15, 0.0065), (-LEAN * 0.55, 0.0135), (-LEAN, STAND)]
    C = (-LEAN + RHO, STAND)
    for deg in (150, 120, 90, 60, 30):
        a = math.radians(deg)
        pth.append((C[0] + RHO * math.cos(a), C[1] + RHO * math.sin(a)))
    Fp = (-LEAN + 2 * RHO, STAND)
    pth.append(Fp)
    end = (Fp[0] + dE[i], endh[i])
    Q = (Fp[0] + 0.30 * dE[i], Fp[1] + 0.55 * (endh[i] - Fp[1]))
    for t in (0.2, 0.4, 0.6, 0.8, 1.0):
        pth.append(((1 - t) ** 2 * Fp[0] + 2 * (1 - t) * t * Q[0] + t * t * end[0], (1 - t) ** 2 * Fp[1] + 2 * (1 - t) * t * Q[1] + t * t * end[1]))
    return np.array(pth)


rings_c = []
for i in range(mE):
    pth = collar_path(i)
    T = np.gradient(pth, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    Nn = np.stack([T[:, 1], -T[:, 0]], 1)
    side_a = pth + Nn * THK / 2
    side_b = pth - Nn * THK / 2
    ring2d = list(side_a) + [pth[-1] + T[-1] * 0.0007] + list(side_b[::-1])
    ring3d = []
    for (r, h) in ring2d:
        p3 = Pn[i] + out[i] * r + np.array([0, 0, h])
        ring3d.append(p3)
    rings_c.append(np.array(ring3d))
rings_c = np.array(rings_c)          # (mE, K, 3)
K = rings_c.shape[1]
# push the leaf out of the jersey (and keep the stand off the neck)
for i in range(mE):
    for k in range(K):
        p = rings_c[i, k]
        loc, nrm, idx, d = jersey_bvh.find_nearest(Vector(p))
        if loc is None:
            continue
        nn = np.array(nrm[:])
        sgn = np.dot(p - np.array(loc[:]), nn)
        if sgn < 0.0012 and np.dot(nn, out[i]) > -0.2 and p[2] < Pn[i][2] + 0.012:
            rings_c[i, k] = np.array(loc[:]) + nn * 0.0012
cv = [[bm.verts.new(Vector(rings_c[i, k])) for k in range(K)] for i in range(mE)]
for i in range(mE):
    for k in (10, 20):
        cv[i][k][st_layer] = STITCH["collar"]
pc = PART["collar"]
for i in range(mE - 1):
    for k in range(K):
        add_face([cv[i][k], cv[i][(k + 1) % K], cv[i + 1][(k + 1) % K], cv[i + 1][k]], pc)
for i in (0, mE - 1):
    add_face([cv[i][k] for k in range(K)][::(1 if i == 0 else -1)], pc)

# ---- relief pieces projected on the chest: placket strips and welt pocket ---------------------------------------------------------
def front_hit(x, z, xclamp=None):
    xx = x if xclamp is None else xclamp
    loc, nrm, idx, d = jersey_bvh.ray_cast(Vector((xx, -1.0, z)), Vector((0, 1.0, 0)))
    if loc is None:
        return None, None
    return np.array(loc[:]), np.array(nrm[:])


def relief_grid(xs, zs, height_fn, part, xin=None):
    """Grid over (x, z), rows along z; height_fn(i,j) -> lift. Returns vertices grid."""
    g = []
    for i, z in enumerate(zs):
        row = []
        for j, x in enumerate(xs[i]):
            xc = x if xin is None else max(x, xin[i]) if xin[i] >= 0 else x
            loc, nrm = front_hit(x, z, xclamp=xc)
            if loc is None:
                loc, nrm = np.array([x, -0.1, z]), np.array([0, -1.0, 0])
            nn = nrm / np.linalg.norm(nrm)
            p = np.array([x, loc[1], z]) + nn * height_fn(i, j)
            row.append(bm.verts.new(Vector(p)))
        g.append(row)
    for i in range(len(g) - 1):
        for j in range(len(g[0]) - 1):
            add_face([g[i][j], g[i][j + 1], g[i + 1][j + 1], g[i + 1][j]], part)
    return g


def prof(u, H, edge=0.2):
    t = np.clip(min(u, 1 - u) / edge, 0, 1)
    return H * (1 - (1 - t) ** 2) + 0.0004


PW = 0.0185
ZT = ZF - 0.010
ZB = APEX - 0.036
NZ, NX = 13, 9
zs = np.linspace(ZT, ZB, NZ)
for sd in (1, -1):
    xs = []
    xin = []
    for z in zs:
        e = VK * max(z - APEX, 0.0) - 0.0015
        xs.append([sd * (e + PW * (j / (NX - 1))) for j in range(NX)])
        xin.append(sd * 1e-4)  # clamp not needed: the strip starts at the slit's edge inside the cloth
    # clamp sample x into the cloth: use the strip's centre column for the ray when the edge column is in the slit
    g = []
    for i, z in enumerate(zs):
        row = []
        for j in range(NX):
            x = xs[i][j]
            xc = sd * (VK * max(z - APEX, 0.0) + 0.0008 + PW * 0.5 * (j / (NX - 1)) * 0.0)
            xcl = x if abs(x) >= abs(xc) else xc
            loc, nrm = front_hit(x, z, xclamp=xcl)
            if loc is None:
                loc, nrm = np.array([x, -0.1, z]), np.array([0, -1.0, 0])
            nn = nrm / np.linalg.norm(nrm)
            H = 0.0026 + (0.0005 if sd > 0 else 0.0)
            p = np.array([x, loc[1], z]) + nn * prof(j / (NX - 1), H, 0.12)
            row.append(bm.verts.new(Vector(p)))
        g.append(row)
    for row in g:
        row[1][st_layer] = STITCH["placket"]
        row[NX - 2][st_layer] = STITCH["placket"]
    for i in range(len(g) - 1):
        for j in range(NX - 1):
            if sd > 0:
                add_face([g[i][j], g[i][j + 1], g[i + 1][j + 1], g[i + 1][j]], PART["placket"])
            else:
                add_face([g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]], PART["placket"])

# welt pocket on the wearer's left (+x)
xc_p = 0.095 if sex == "F" else 0.105
zc_p = ZF - (0.100 if sex == "F" else 0.108)
PWID = 0.050
for z0, z1 in ((zc_p + 0.0015, zc_p + 0.0135), (zc_p - 0.0145, zc_p - 0.0025)):
    NXp, NZp = 17, 6
    xs = np.linspace(xc_p - PWID, xc_p + PWID, NXp)
    zz = np.linspace(z0, z1, NZp)
    g = []
    for i, z in enumerate(zz):
        row = []
        for j, x in enumerate(xs):
            loc, nrm = front_hit(x, z)
            nn = nrm / np.linalg.norm(nrm)
            u = i / (NZp - 1)
            h = prof(u, 0.0025, 0.22) * smoothstep(0.0, 0.18, 1 - abs(2 * j / (NXp - 1) - 1)) ** 0.5
            row.append(bm.verts.new(Vector(np.array([x, loc[1], z]) + nn * (h + 0.0004))))
        g.append(row)
    for i in (1, NZp - 2):
        for j in range(1, NXp - 1):
            g[i][j][st_layer] = STITCH["pocket"]
    for i in range(NZp - 1):
        for j in range(NXp - 1):
            add_face([g[i][j], g[i][j + 1], g[i + 1][j + 1], g[i + 1][j]], PART["pocket"])

# ---- out: orient every added part, merge ----------------------------------------------------------------------------------------
bm.normal_update()
bm.faces.ensure_lookup_table()
neck_c = np.array(meta["neck_c"])
for f in bm.faces:
    pt = f[part_layer]
    if pt == PART["jersey"]:
        continue
    c = np.array(f.calc_center_median()[:])
    nrm = np.array(f.normal[:])
    if pt == PART["hem"]:
        o = np.array([c[0], c[1] - 0.0, 0.0])
        o[:2] = c[:2] - np.array([0, CY + 0.01])
    elif pt in (PART["cuff_l"], PART["cuff_r"]):
        sd = 1 if pt == PART["cuff_l"] else -1
        d = c * np.array([sd, 1, 1]) - upl
        o = d - (d @ ax) * ax
        o = o * np.array([sd, 1, 1])
    elif pt == PART["collar"]:
        continue
    else:
        o = np.array([0, -1.0, 0])
        loc, nn, idx, dd = jersey_bvh.find_nearest(Vector(c))
        o = np.array(nn[:])
    if np.dot(nrm, o) < 0:
        f.normal_flip()
# the closed collar: let Blender decide
cf = [f for f in bm.faces if f[part_layer] == PART["collar"]]
bmesh.ops.recalc_face_normals(bm, faces=cf)
bm.normal_update()
me = bpy.data.meshes.new("polo")
bm.to_mesh(me)
bm.free()
po = bpy.data.objects.new("polo", me)
bpy.context.collection.objects.link(po)
bpy.data.objects.remove(jo)
for p in me.polygons:
    p.use_smooth = True
me.materials.append(pkit.material("pique", (0.78, 0.80, 0.83), 0.9))
me.materials.append(pkit.material("rib", (0.70, 0.72, 0.76), 0.92))
po["meta"] = json.dumps(meta)
print("polo geo", len(me.vertices), len(me.polygons))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"polo_{sex}_geo.blend"))
