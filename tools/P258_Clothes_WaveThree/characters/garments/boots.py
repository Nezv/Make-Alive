"""Boots for a body (S100), inside Blender. Boots are rigid, so they are not draped: the upper is the body's own lower leg
and foot surface taken at the top height, offset outward by the leather and the gap, with a thick sole and a welt. Nothing is
modelled by coordinates of its own: every number is a measure of the body (ankle height) or of the boot (thicknesses).

  blender -b --factory-startup --python tools/P258_Clothes_WaveThree/characters/garments/boots.py -- <sex> <out.npz> [level]

Out: V, F, face_uv (per face corner, the body's own UVs of that region), face_mat (0 leather upper, 1 sole, 2 inner),
`thickness`. The master is at the body's level (level 2 = 339k triangles for the whole body, the boots a part of it).
"""
import os
import sys

import bmesh
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
import body as B

LEATHER = 0.0025       # upper thickness, m
GAP = 0.004            # air between foot and leather
SOLE = 0.028           # sole thickness added under the foot
WELT = 0.006           # the sole is wider than the upper by this


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    sex, out = a[0], a[1]
    level = int(a[2]) if len(a) > 2 else 2
    bd = B.Body.load(os.path.join(ROOT, "models", "standard_survivor", f"{sex}.blend"), level, sex)
    m = bd.m
    z_top = m['ankle_z'] + 0.02
    # the body as a bmesh with its UVs: the evaluated mesh of the standard survivor
    obj = [o for o in bpy.data.objects if o.type == 'MESH' and 'eye' not in o.name][0]
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.active
    k = {'slim': 0.90, 'regular': 1.0, 'broad': 1.15}[os.environ.get('GARMENT_BUILD', 'regular')]
    if k != 1.0:
        cy = np.mean([v.co.y for v in bm.verts])
        for v in bm.verts:
            v.co.x *= k
            v.co.y = (v.co.y - cy) * k + cy
    # keep the faces of the lower legs and feet
    kill = [f for f in bm.faces if f.calc_center_median().z > z_top or max(v.co.z for v in f.verts) > z_top + 0.02]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.normal_update()
    # the outside of the upper: a boot hides the toes. The foot part is taken to the convex hull of the foot (one toe box,
    # one heel), blended into the leg above, then smoothed
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    for side in (1, -1):
        part = [v for v in bm.verts if v.co.x * side > 0 and v.co.z < 0.11]
        tmp = bmesh.new()
        tv = [tmp.verts.new(v.co) for v in part]
        bmesh.ops.convex_hull(tmp, input=tv)
        tmp.faces.ensure_lookup_table()
        bvh = BVHTree.FromBMesh(tmp)
        for v in part:
            loc, nrm, idx, dist = bvh.find_nearest(v.co)
            f = float(np.clip((0.105 - v.co.z) / 0.04, 0, 1))
            v.co = v.co.lerp(loc, f)
        tmp.free()
    low = [v for v in bm.verts if v.co.z < 0.12]
    for _ in range(30):
        bmesh.ops.smooth_vert(bm, verts=low, factor=0.6, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for _ in range(4):
        bmesh.ops.smooth_vert(bm, verts=list(bm.verts), factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for v in bm.verts:
        z = v.co.z
        wlt = WELT * np.clip(1.0 - z / 0.05, 0, 1)
        v.co += v.normal * (GAP + LEATHER * 0.5 + wlt)
    # the sole: the lowest part of the foot moves down, so the boot has a thick flat sole
    for v in bm.verts:
        z = v.co.z
        t = np.clip(1.0 - z / 0.045, 0, 1)
        v.co.z = z - SOLE * t
    # faces: sole where the face centre is under the foot's own sole line
    face_mat = []
    for f in bm.faces:
        c = f.calc_center_median()
        face_mat.append(1 if c.z < -0.004 and abs(f.normal.z) > 0.5 else 0)
    bm.faces.ensure_lookup_table()
    tri = bmesh.ops.triangulate(bm, faces=list(bm.faces))
    V = np.array([v.co[:] for v in bm.verts])
    bm.verts.ensure_lookup_table()
    F, FUV, FM = [], [], []
    # the material index per triangle: from the face it came from (bmesh keeps `material_index` on the faces)
    for f in bm.faces:
        F.append([v.index for v in f.verts])
        FUV.append([list(l[uvl].uv) for l in f.loops])
        FM.append(f.material_index)
    F = np.array(F)
    FUV = np.array(FUV)
    # sole by the triangle's normal and height (material_index on faces was not set above)
    fm = []
    for f in bm.faces:
        c = f.calc_center_median()
        fm.append(1 if (c.z < -0.004 and abs(f.normal.z) > 0.55) else 0)
    np.savez(out, V=V, F=F, face_uv=FUV, face_mat=np.array(fm), thickness=LEATHER)
    print("boots", len(F), "triangles, top at z", round(z_top, 3))
    bm.free()


main()
