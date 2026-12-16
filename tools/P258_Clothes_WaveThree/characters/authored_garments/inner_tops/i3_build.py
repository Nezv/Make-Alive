"""Stage 3 (Blender -b): jersey -> full garment: gentle folds, crew rib band, turned hems, sleeve ends / ribbed cuffs, and for the henley
the 3-button placket with its top button open. Env: GARMENT, SEX. Reads <WORK>/jersey_<G>_<SEX>.blend + shell_<G>_<SEX>.blend,
writes <WORK>/<G>_<SEX>_geo.blend (object 'garment'). Material slots: 0 fabric, 1 rib, 2 button. Int face attribute 'part':
0 jersey, 1 hem, 2 cuff_l, 3 cuff_r, 4 neck rib, 5 placket, 6 button. Int vertex attribute 'stitch' tags seam edges for the normal bake."""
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

import ikit
from ikit import CFG, WORK, G, smoothstep

sex = os.environ.get("SEX", "F")
henley = G == "henley"
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"jersey_{G}_{sex}.blend"))
jo = bpy.data.objects["jersey"]
meta = json.loads(jo["meta"])
loops = meta["loops"]
HEM_Z, HEM_EDGE = meta["hem_z"], meta["hem_edge"]
ua, fa = np.array(meta["ua"]), np.array(meta["fa"])
upl, lol = np.array(meta["upperarm"]), np.array(meta["lowerarm"])
A, BF, BB, CY = meta["ellipse"]
A0, BF0, BB0, _ = meta["ellipse_open"]
ZF = meta["zf"]
long_sleeve = meta["long"]
with bpy.data.libraries.load(os.path.join(WORK, f"shell_{G}_{sex}.blend")) as (src, dst):
    dst.meshes = list(src.meshes)
shell_me = max(dst.meshes, key=lambda m: len(m.vertices))
SV = np.array([v.co[:] for v in shell_me.vertices])
shell_bvh = BVHTree.FromPolygons([tuple(v) for v in SV], [tuple(p.vertices) for p in shell_me.polygons])

PART = dict(jersey=0, hem=1, cuff_l=2, cuff_r=3, neck=4, placket=5, button=6)
RIBBED_CUFF = henley
MAT = {0: 0, 1: 0, 2: 1 if RIBBED_CUFF else 0, 3: 1 if RIBBED_CUFF else 0, 4: 1, 5: 0, 6: 2}
STITCH = dict(neck=1, placket=2, hem=3, cuff=4, seam=5)

bm = bmesh.new()
bm.from_mesh(jo.data)
part_layer = bm.faces.layers.int.new("part")
st_layer = bm.verts.layers.int.new("stitch")
bm.verts.ensure_lookup_table()
bnd = np.zeros(len(bm.verts), bool)
for l in loops.values():
    bnd[l] = True
P = np.array([v.co[:] for v in bm.verts])
bm.normal_update()
# face orientation: outward = the shell's normal
flip_votes = 0
for f in bm.faces:
    loc, nrm, idx, d = shell_bvh.find_nearest(f.calc_center_median())
    flip_votes += 1 if np.dot(f.normal[:], nrm[:]) < 0 else -1
nfl = 0
for f in bm.faces:
    loc, nrm, idx, d = shell_bvh.find_nearest(f.calc_center_median())
    if np.dot(f.normal[:], nrm[:]) < 0:
        f.normal_flip()
        nfl += 1
print("jersey faces flipped:", nfl, "of", len(bm.faces))
bm.normal_update()
N = np.array([v.normal[:] for v in bm.verts])

# ---- gentle folds (kept away from the seams; a fitted knit hangs smooth with some drag lines) --------------------------------------
kd = KDTree(int(bnd.sum()))
for i in np.nonzero(bnd)[0]:
    kd.insert(P[i], int(i))
kd.balance()
dist = np.array([kd.find(p)[2] for p in P])
th = np.arctan2(P[:, 0], -(P[:, 1] - CY))
gath = np.exp(-np.clip(dist - 0.02, 0, None) / 0.07) * smoothstep(0.0, 0.03, dist)
phase = np.array([noise.noise(Vector((p[0] * 5, p[1] * 5, p[2] * 5))) for p in P])
low_w = 0.5 + 0.5 * (P[:, 2] < HEM_Z + 0.25)
disp = 0.0014 * gath * np.sin(th * 13 + 3 * phase) * low_w
fold = np.array([noise.fractal(Vector((p[0] * 9, p[1] * 9, p[2] * 9)), 0.55, 2.0, 3) for p in P])
disp += 0.0030 * fold * smoothstep(0.0, 0.05, dist)
for sd in (1, -1):
    c = np.array([sd * 0.13, -0.02, upl[2] - 0.05])
    d = P - c
    ang = np.arctan2(d[:, 2], d[:, 0] * sd)
    r = np.hypot(d[:, 0], d[:, 2])
    disp += 0.0011 * np.sin(ang * 9) * np.exp(-r / 0.10) * smoothstep(0.0, 0.04, dist) * (np.abs(P[:, 0]) < 0.2)
if henley:      # the long sleeves bunch a little at the elbow crook
    for sd in (1, -1):
        c = lol * np.array([sd, 1, 1])
        d = np.linalg.norm(P - c, axis=1)
        disp += 0.0016 * np.exp(-(d / 0.06) ** 2) * np.sin(P[:, 2] * 140 + sd) * smoothstep(0.0, 0.03, dist)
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


def strip(base_ids, rows, part, closed, stitch_row=None, stitch_tag=0):
    """rows: list of (n,3) point arrays following base_ids. Builds quads between base (row 0) and the rows; returns the vertex rings.
    Winding is chosen so the first quad's normal agrees with the shell's."""
    rings = [[JV[i] for i in base_ids]]
    for pts in rows:
        rings.append([bm.verts.new(Vector(q)) for q in pts])
    m_ = len(base_ids)
    nq = m_ if closed else m_ - 1
    # decide the winding from the surface quads (rows 0..1)
    a, b = rings[0], rings[1]
    k = 0
    p0 = [np.array(v.co[:]) for v in (a[k], a[(k + 1) % m_], b[(k + 1) % m_], b[k])]
    nrm = np.cross(p0[1] - p0[0], p0[3] - p0[0]) + np.cross(p0[2] - p0[1], p0[0] - p0[1]) * 0
    ctr = sum(p0) / 4
    _, sn = on_shell(ctr)
    rev = np.dot(nrm, sn) < 0
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(nq):
            q = [a[k], a[(k + 1) % m_], b[(k + 1) % m_], b[k]]
            add_face(q[::-1] if rev else q, part)
    if stitch_row is not None:
        for v in rings[stitch_row]:
            v[st_layer] = stitch_tag
    return rings


def taubin_ring(q, closed=True, iters=6):
    """Smooth a polyline/ring of points without shrinking it (lambda|mu passes)."""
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


def order(loop_ids):
    return list(loop_ids)


# ---- crew rib band ---------------------------------------------------------------------------------------------------------------------------
neck_loop = loops["neck"]
if henley:
    nk = meta["vk"]
    apex = meta["apex"]
    on_v = [bool((P[i][2] < ZF - 0.002) and abs(abs(P[i][0]) - nk * (P[i][2] - apex)) / math.sqrt(1 + nk * nk) < 2e-4) for i in neck_loop]
    m = len(neck_loop)
    start = next(i for i in range(m) if on_v[i] and not on_v[(i - 1) % m])
    rot = neck_loop[start:] + neck_loop[:start]
    onv_r = [on_v[(start + i) % m] for i in range(m)]
    nv = sum(onv_r)
    erun = rot[nv:]                         # the ellipse run, V top to V top
    closed_neck = False
else:
    erun = list(neck_loop)
    closed_neck = True
Pn = np.array([P[i] for i in erun])
# smooth z along the run (the ray cast left bumps) keeping the ends
ez = Pn[:, 2].copy()
for _ in range(6):
    if closed_neck:
        ez = 0.25 * np.roll(ez, 1) + 0.5 * ez + 0.25 * np.roll(ez, -1)
    else:
        ez[1:-1] = 0.25 * ez[:-2] + 0.5 * ez[1:-1] + 0.25 * ez[2:]
for i, z in zip(erun, ez):
    P[i][2] = z
    JV[i].co.z = z
Pn[:, 2] = ez
S_ROWS = [0.14, 0.34, 0.56, 0.78, 0.94, 1.0]
LIFT = [0.0012, 0.0017, 0.0019, 0.0019, 0.0017, 0.0013]
RIBW = CFG["rib_w"]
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
# smooth each row along the run so the ray cast's z jitter goes
for r in range(len(neck_rows)):
    neck_rows[r] = taubin_ring(neck_rows[r], closed_neck, 5)
# the cut edge rolls under: a lip ring tucked inside the neck
lip = []
ctr = np.array([0.0, CY, 0.0])
for p in neck_rows[-1]:
    inward = np.array([-(p[0]), -(p[1] - CY), 0.0])
    inward /= max(np.linalg.norm(inward), 1e-9)
    _, nn = on_shell(p)
    lip.append(p - nn * 0.0016 + inward * 0.0009)
neck_rows.append(np.array(lip))
neck_rings = strip(erun, neck_rows, PART["neck"], closed_neck, stitch_row=0, stitch_tag=STITCH["neck"])
# the seam row's vertices carry the stitch tag; also stitch a second line along the band's outer third
for v in neck_rings[0]:
    v[st_layer] = STITCH["neck"]

# ---- turned hem, sleeve ends and cuffs ---------------------------------------------------------------------------------------------------------
def hanging(loop_ids, direction_fn, length, rows_s, lifts, lip_in, base_tag, tight=0.0, tight_len=0.0):
    ids = order(loop_ids)
    pts = np.array([P[i] for i in ids])
    rows = []
    for s, lift in zip(rows_s, lifts):
        row = []
        for p in pts:
            dvec = direction_fn(p)
            q0 = p + dvec * length * s
            loc, nn = on_shell(q0)
            pull = tight * smoothstep(0.0, tight_len, length * s) if tight else 0.0
            row.append(loc + nn * (lift - pull))
        rows.append(np.array(row))
    # smooth rows along the loop (the shell's quads are coarse)
    for r in range(len(rows)):
        rows[r] = taubin_ring(rows[r], True, 4)
    lipr = []
    for k, p in enumerate(rows[-1]):
        _, nn = on_shell(p)
        lipr.append(p - nn * lip_in - direction_fn(p) * 0.0006)
    rows.append(np.array(lipr))
    return ids, rows


down = lambda p: np.array([0.0, 0.0, -1.0])
HH = CFG["hem_h"]
ids, rows = hanging(loops["hem"], down, HH, [0.08, 0.35, 0.62, 0.86, 1.0], [-0.0004, 0.0007, 0.0009, 0.0009, 0.0008], 0.0022, None)
hem_rings = strip(ids, rows, PART["hem"], True, stitch_row=0, stitch_tag=STITCH["hem"])
for v in hem_rings[0]:
    v[st_layer] = STITCH["hem"]

ax_out = (fa if long_sleeve else ua)
end_h = CFG["end_h"]
for name, sd in (("cuff_l", 1), ("cuff_r", -1)):
    axd = ax_out * np.array([sd, 1, 1])
    dirfn = lambda p, axd=axd: axd
    if henley:
        # a ribbed cuff, drawn in tight to the wrist
        ids, rows = hanging(loops[name], dirfn, end_h, [0.06, 0.2, 0.36, 0.52, 0.68, 0.84, 1.0],
                            [-0.0003, 0.0006, 0.0011, 0.0013, 0.0013, 0.0012, 0.0010], 0.0009, None, tight=0.0030, tight_len=0.016)
    else:
        ids, rows = hanging(loops[name], dirfn, end_h, [0.1, 0.4, 0.7, 0.9, 1.0], [-0.0004, 0.0007, 0.0009, 0.0009, 0.0008], 0.0020, None)
    rg = strip(ids, rows, PART[name], True, stitch_row=0, stitch_tag=STITCH["cuff"])
    for v in rg[0]:
        v[st_layer] = STITCH["cuff"]

# ---- the henley's placket and buttons --------------------------------------------------------------------------------------------------------------
def front_hit(x, z, xclamp=None):
    xx = x if xclamp is None else xclamp
    loc, nrm, idx, d = jersey_bvh.ray_cast(Vector((xx, -1.0, z)), Vector((0, 1.0, 0)))
    if loc is None:
        return None, None
    return np.array(loc[:]), np.array(nrm[:])


def prof(u, H, edge=0.2):
    t = np.clip(min(u, 1 - u) / edge, 0, 1)
    return H * (1 - (1 - t) ** 2) + 0.0004


button_info = []
if henley:
    VK, APEX = meta["vk"], meta["apex"]
    PW = 0.0155
    ZT = ZF - 0.006
    ZB = ZF - 0.125
    NZ, NX = 21, 6

    def grid_pts(zs, xfn, H_fn, xclamp_fn, ncol):
        """Sample the jersey on an (x, z) grid, smooth the surface samples (the jersey's quads are coarse), lift along the normal."""
        Y = np.zeros((len(zs), ncol))
        NN = np.zeros((len(zs), ncol, 3))
        X = np.zeros((len(zs), ncol))
        for i, z in enumerate(zs):
            for j in range(ncol):
                x = xfn(i, z, j)
                loc, nrm = front_hit(x, z, xclamp=xclamp_fn(i, z, x))
                if loc is None:
                    loc, nrm = np.array([x, -0.1, z]), np.array([0, -1.0, 0])
                X[i, j] = x
                Y[i, j] = loc[1]
                NN[i, j] = nrm / np.linalg.norm(nrm)
        for _ in range(4):
            Y2 = Y.copy()
            Y2[1:-1] = 0.25 * Y[:-2] + 0.5 * Y[1:-1] + 0.25 * Y[2:]
            Y2[:, 1:-1] = 0.25 * Y2[:, :-2] + 0.5 * Y2[:, 1:-1] + 0.25 * Y2[:, 2:]
            Y = Y2
            N2 = NN.copy()
            N2[1:-1] = 0.25 * NN[:-2] + 0.5 * NN[1:-1] + 0.25 * NN[2:]
            NN = N2 / np.linalg.norm(N2, axis=-1, keepdims=True)
        return X, Y, NN

    zs = np.linspace(ZT, ZB, NZ)
    EDGE = lambda z: VK * max(z - APEX, 0.0)
    for sd in (1, -1):
        X, Y, NN = grid_pts(zs, lambda i, z, j: sd * (EDGE(z) - 0.0015 + PW * (j / (NX - 1))),
                            None, lambda i, z, x: (x if abs(x) >= abs(sd * (EDGE(z) + 0.0008)) else sd * (EDGE(z) + 0.0008)), NX)
        g = []
        for i, z in enumerate(zs):
            row = []
            for j in range(NX):
                H = 0.0026 + (0.0005 if sd > 0 else 0.0)
                p = np.array([X[i, j], Y[i, j], z]) + NN[i, j] * prof(j / (NX - 1), H, 0.12)
                row.append(bm.verts.new(Vector(p)))
            g.append(row)
        for row in g:
            row[1][st_layer] = STITCH["placket"]
            row[NX - 2][st_layer] = STITCH["placket"]
        for i in range(len(g) - 1):
            for j in range(NX - 1):
                q = [g[i][j], g[i][j + 1], g[i + 1][j + 1], g[i + 1][j]]
                add_face(q if sd > 0 else q[::-1], PART["placket"])
    # the placket facing: fabric behind the open slit, so the opening shows cloth rather than skin
    zs2 = np.linspace(ZT + 0.001, APEX - 0.004, 9)
    NXf = 5
    xw = lambda z: EDGE(z) + 0.003
    X, Y, NN = grid_pts(zs2, lambda i, z, j: (-1 + 2 * j / (NXf - 1)) * xw(z), None,
                        lambda i, z, x: (np.sign(x) if x != 0 else 1) * (EDGE(z) + 0.0008) if abs(x) < EDGE(z) + 0.0008 else x, NXf)
    gf = [[bm.verts.new(Vector(np.array([X[i, j], Y[i, j], z]) - NN[i, j] * 0.0024)) for j in range(NXf)] for i, z in enumerate(zs2)]
    for i in range(len(gf) - 1):
        for j in range(NXf - 1):
            add_face([gf[i][j], gf[i][j + 1], gf[i + 1][j + 1], gf[i + 1][j]], PART["placket"])
    # buttons: the top one open (its flap stands apart), the other two done up
    BR, BT = 0.0053, 0.0016
    for bi, dz in enumerate((0.022, 0.060, 0.098)):
        z = ZF - dz
        e = VK * max(z - APEX, 0.0) - 0.0015
        x = max(0.0015, e + 0.0060)
        loc, nrm = front_hit(x, z)
        nn = nrm / np.linalg.norm(nrm)
        c0 = np.array([x, loc[1], z]) + nn * (0.0031 + 0.0004)
        t1 = np.cross(nn, [0, 0, 1.0])
        t1 /= np.linalg.norm(t1)
        t2 = np.cross(nn, t1)
        prof_rz = [(BR, 0.0), (BR, BT * 0.75), (BR * 0.86, BT), (BR * 0.5, BT * 0.78), (0.0, BT * 0.62)]
        NS = 12
        vr = []
        for (r, h) in prof_rz:
            if r == 0.0:
                vr.append([bm.verts.new(Vector(c0 + nn * h))])
            else:
                vr.append([bm.verts.new(Vector(c0 + nn * h + (t1 * math.cos(2 * math.pi * k / NS) + t2 * math.sin(2 * math.pi * k / NS)) * r)) for k in range(NS)])
        for a_, b_ in zip(vr[:-2], vr[1:-1]):
            for k in range(NS):
                add_face([a_[k], a_[(k + 1) % NS], b_[(k + 1) % NS], b_[k]], PART["button"])
        for k in range(NS):
            add_face([vr[-2][k], vr[-2][(k + 1) % NS], vr[-1][0]], PART["button"])
        button_info.append(dict(z=float(z), x=float(x), open=bool(bi == 0)))
meta["buttons"] = button_info

# ---- keep clear of the rig's real skin: push the cloth out where a skin vertex is within CLR of it (or through it) ------------------------------------
CLR = 0.0020
sV, sF = ikit.rig_skin_points(sex)
sel_m = (sV[:, 2] > 0.85) & (sV[:, 2] < 1.395)
for sd in (1, -1):          # not the forearms and hands: the cuffs are fitted on their own
    rel = sV * np.array([sd, 1, 1]) - lol
    tt = rel @ fa
    sel_m &= ~((tt > -0.015) & (sV[:, 0] * sd > 0.15))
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
        loc, nrm, idx, dist = gbvh.find_nearest(sp, 0.0045)
        if loc is None:
            continue
        s = float(np.dot(np.array((sp - loc)[:]), np.array(nrm[:])))
        amt = (dist + CLR) if s > 0 else (CLR - dist)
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

# ---- orient everything outward and write ---------------------------------------------------------------------------------------------------------------------
bm.normal_update()
bm.faces.ensure_lookup_table()
bad = 0
for f in bm.faces:
    pt = f[part_layer]
    if pt in (PART["jersey"], PART["hem"], PART["cuff_l"], PART["cuff_r"], PART["neck"]):
        continue
    c = f.calc_center_median()
    loc, nn, idx, dd = jersey_bvh.find_nearest(c)
    if np.dot(np.array(f.normal[:]), np.array(nn[:])) < 0:
        f.normal_flip()
        bad += 1
print("flipped relief faces", bad)
me = bpy.data.meshes.new("garment")
bm.to_mesh(me)
bm.free()
go = bpy.data.objects.new("garment", me)
bpy.context.collection.objects.link(go)
bpy.data.objects.remove(jo)
for p in me.polygons:
    p.use_smooth = True
me.materials.append(ikit.material("fabric", (0.78, 0.78, 0.76), 0.92))
me.materials.append(ikit.material("rib", (0.70, 0.70, 0.68), 0.95))
me.materials.append(ikit.material("button", (0.86, 0.85, 0.80), 0.35))
go["meta"] = json.dumps(meta)
print("garment geo", len(me.vertices), len(me.polygons), "tris", sum(len(p.vertices) - 2 for p in me.polygons))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{G}_{sex}_geo.blend"))
