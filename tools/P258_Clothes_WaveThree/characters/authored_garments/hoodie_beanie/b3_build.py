"""Beanie stage (Blender -b): the MetaHuman head -> a folded-cuff ribbed knit beanie (cap + turned cuff, real rib geometry, rolled edges).
Env: SEX. Writes <WORK>/beanie_<SEX>_geo.blend (object 'garment'; face int 'part' 0 cap / 1 cuff; vertex int 'stitch'; byte-colour 'HairClip').
Materials: 0 knit, 1 rib (cuff). meta: rim z per azimuth, the head centre, offsets, for the Mutable hair clip."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import hkit
from hkit import WORK, G, Body, smoothstep

sex = os.environ.get("SEX", "F")
body = Body(sex)
bpy.ops.wm.open_mainfile(filepath=hkit.PLAIN[sex])
me0 = max(bpy.data.meshes, key=lambda m: len(m.vertices))
V0 = np.array([v.co[:] for v in me0.vertices])
zcut = body.j["neck_02"][2] + 0.03
F0 = [tuple(p.vertices) for p in me0.polygons if all(V0[i, 2] > zcut for i in p.vertices)]
bvh = BVHTree.FromPolygons([tuple(v) for v in V0], F0)
hv = V0[V0[:, 2] > zcut]
top = float(hv[:, 2].max())
head_pts = V0[V0[:, 2] > top - 0.16]
yc = float((head_pts[:, 1].max() + head_pts[:, 1].min()) / 2)
zc = top - 0.095
C = np.array([0.0, yc, zc])
print("head top", top, "centre", C)

NSEG, NCUFF, NCAP = 120, 12, 17
CUFF_H = 0.050
OFF_CAP, OFF_CUFF = 0.0085, 0.0125


def zrim_of(phi):
    """phi: 0 = front (-y), pi = back. The rim sits above the brows, lifted over the ears at the sides, a little higher at the back so the lower locks hang out."""
    c = math.cos(phi)
    return top - (0.092 - 0.011 * c + 0.0035 * math.sin(phi) ** 2)


def hit_dir(d, far=0.6):
    d = np.asarray(d, float)
    d /= np.linalg.norm(d)
    h = bvh.ray_cast(Vector(C + d * far), Vector(-d))
    return (np.array(h[0][:]), np.array(h[1][:])) if h[0] is not None else (None, None)


def dir_of(phi, e):
    return np.array([-math.sin(phi) * math.cos(e) * -1 * 0 + math.sin(phi) * math.cos(e) * 0, 0, 0])


def unit(phi, e):
    # phi 0 = front (-y), pi/2 = the character's left (+x), pi = back (+y)
    return np.array([math.sin(phi) * math.cos(e), -math.cos(phi) * math.cos(e), math.sin(e)])


# rim elevation per azimuth: the first elevation where the skull's outer surface reaches the rim height
phis = np.linspace(0, 2 * math.pi, NSEG, endpoint=False)
e_rim = np.zeros(NSEG)
for k, phi in enumerate(phis):
    zr = zrim_of(min(phi, 2 * math.pi - phi) if phi > math.pi else phi)
    lo = None
    for e in np.radians(np.arange(-50, 60, 0.5)):
        p, n = hit_dir(unit(phi, e))
        if p is not None and p[2] >= zr:
            lo = e
            break
    e_rim[k] = lo if lo is not None else math.radians(10)
print("e_rim deg", np.degrees(e_rim.min()), np.degrees(e_rim.max()))
# smooth around the circle
for _ in range(4):
    e_rim = 0.25 * np.roll(e_rim, 1) + 0.5 * e_rim + 0.25 * np.roll(e_rim, -1)

# grid of skull samples (rows from the rim up to the crown)
NR = NCUFF + NCAP
ts = np.linspace(0, 1, NR + 1)[:-1]
ts = ts ** 1.0
grid = np.zeros((NR, NSEG, 3))
nrm = np.zeros((NR, NSEG, 3))
for j, t in enumerate(ts):
    for k, phi in enumerate(phis):
        e = e_rim[k] + (math.pi / 2 - e_rim[k]) * (t ** 0.9) * 0.985
        p, n = hit_dir(unit(phi, e))
        grid[j, k] = p
        nrm[j, k] = n
# smooth the skull samples (ears, eyelids) so the cloth bridges them
for it in range(6):
    g2 = grid.copy()
    g2[:, :] = 0.5 * grid + 0.25 * (np.roll(grid, 1, 1) + np.roll(grid, -1, 1))
    g2[1:-1] = 0.5 * g2[1:-1] + 0.25 * (g2[:-2] + g2[2:])
    grid = g2
# radial normals from the smoothed grid
cen = C
for j in range(NR):
    for k in range(NSEG):
        d = grid[j, k] - cen
        nrm[j, k] = d / np.linalg.norm(d)
# profile offsets: the knit stands off the hair/skull; the cuff is double thickness with a rolled fold edge
off = np.zeros(NR)
for j, t in enumerate(ts):
    hz = t * 0.0 + j / NCUFF
    if j < NCUFF:
        u = j / (NCUFF - 1)
        off[j] = OFF_CUFF + 0.0009 * math.sin(math.pi * u)
    else:
        off[j] = OFF_CAP + 0.0045 * ((j - NCUFF) / NCAP) ** 3
ribs = np.zeros((NR, NSEG))
for j in range(NR):
    amp = 0.0011 if j < NCUFF else 0.0007 * (1 - 0.6 * ((j - NCUFF) / NCAP))
    ribs[j] = amp * np.where(np.arange(NSEG) % 2 == 0, 1.0, -1.0)
# the fold: a rounded roll on the cuff's top edge
fold = np.zeros(NR)
fold[NCUFF - 3] = 0.0020
fold[NCUFF - 2] = 0.0034
fold[NCUFF - 1] = 0.0030
fold[NCUFF] = 0.0012
ribs_scale = np.ones(NR)
ribs_scale[NCUFF - 1:NCUFF + 1] = 0.3
pts = grid + nrm * (off[:, None, None] + fold[:, None, None] + (ribs * ribs_scale[:, None])[:, :, None])
# the cuff's lower edge rolls under: two more rows
low = []
for step, (dz, inw) in enumerate(((-0.0016, 0.0040), (-0.0024, 0.0085))):
    row = []
    for k in range(NSEG):
        d = nrm[0, k]
        q = grid[0, k] + d * (off[0] * 0.92 - inw * 0.7) + np.array([0, 0, dz])
        row.append(q)
    low.append(np.array(row))
# rows ordered from the lip up to the crown
rows = [low[1], low[0]] + [pts[j] for j in range(NR)]
# apex
apex_p, apex_n = hit_dir(np.array([0.0, 0.0, 1.0]))
apex = apex_p + np.array([0, 0, 1.0]) * (OFF_CAP + 0.0045 + 0.0005)

bm = bmesh.new()
part_l = bm.faces.layers.int.new("part")
st_l = bm.verts.layers.int.new("stitch")
vr = [[bm.verts.new(Vector(p)) for p in row] for row in rows]
av = bm.verts.new(Vector(apex))
NRW = len(rows)
cuff_top_row = 2 + NCUFF            # row index of the first cap row
for a in range(NRW - 1):
    for k in range(NSEG):
        part = 1 if a + 1 <= cuff_top_row - 1 else 0
        f = bm.faces.new([vr[a][k], vr[a][(k + 1) % NSEG], vr[a + 1][(k + 1) % NSEG], vr[a + 1][k]])
        f[part_l] = part
        f.material_index = part
for k in range(NSEG):
    f = bm.faces.new([vr[-1][k], vr[-1][(k + 1) % NSEG], av])
    f[part_l] = 0
    f.material_index = 0
for v in vr[cuff_top_row - 1]:
    v[st_l] = 3
for v in vr[2]:
    v[st_l] = 4
bm.normal_update()
# outward: the head centre is inside
bad = 0
for f in bm.faces:
    if np.dot(np.array(f.normal[:]), np.array(f.calc_center_median()[:]) - C) < 0:
        f.normal_flip()
        bad += 1
print("flipped", bad)
# HairClip: R = 1 over the cap (crown hair is compressed under it), G = fade-in from the rim over 2.5 cm; B = cuff
me = bpy.data.meshes.new("garment")
bm.to_mesh(me)
bm.free()
V = np.array([v.co[:] for v in me.vertices])
zr_v = np.array([zrim_of(min(math.atan2(v[0], -(v[1] - yc)) % (2 * math.pi), 2 * math.pi - math.atan2(v[0], -(v[1] - yc)) % (2 * math.pi))) for v in V])
ca = me.color_attributes.new("HairClip", "BYTE_COLOR", "POINT")
R = np.ones(len(V))
Gc = smoothstep(0.0, 0.025, V[:, 2] - zr_v)
Bc = (np.arange(len(V)) < NSEG * (cuff_top_row)).astype(float)
ca.data.foreach_set("color", np.stack([R, Gc, Bc, np.ones(len(V))], 1).astype(np.float32).ravel())
go = bpy.data.objects.new("garment", me)
bpy.context.collection.objects.link(go)
for o in list(bpy.data.objects):
    if o is not go:
        bpy.data.objects.remove(o)
for p in me.polygons:
    p.use_smooth = True
me.materials.append(hkit.material("knit", (0.30, 0.30, 0.29), 0.95))
me.materials.append(hkit.material("rib", (0.26, 0.26, 0.25), 0.95))
meta = dict(sex=sex, garment=G, hem_z=float(top - 0.092), head_top=top, centre=C.tolist(), rim_z=[float(zrim_of(min(p, 2 * math.pi - p))) for p in phis],
            rim_azimuth_deg=[float(np.degrees(p)) for p in phis], off_cap=OFF_CAP, off_cuff=OFF_CUFF, cuff_h=CUFF_H, upperarm=[0, 0, 0], lowerarm=[0, 0, 0], arm_axis=[0, 0, -1],
            ua=[0, 0, -1], fa=[0, 0, -1], neck_c=[0, 0, 1.4], pelvis_z=0.9, long=True)
go["meta"] = json.dumps(meta)
print("beanie", len(me.vertices), len(me.polygons), "tris", sum(len(p.vertices) - 2 for p in me.polygons))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{G}_{sex}_geo.blend"))
