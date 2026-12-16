"""The shaped base (base_shape.py) with its head off at the neck and closed, writing the dense mesh for
finish.py. Blender, no window.

    blender -b --factory-startup --python tools/P256_SurvivorBodies_WaveOne/standard_body/base_cut.py --
            --in models/standard_body/base_shaped.npz --out models/standard_body/male_dense.npz
"""
import os
import sys

import bmesh
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
NECK_FRONT = np.array((0.0, -0.075, 1.552))       # as measure.py's (Blender has no scipy to import it)
NECK_BACK = np.array((0.0, 0.065, 1.603))


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    a = {a[i].lstrip("-"): a[i + 1] for i in range(0, len(a), 2)}
    d = np.load(os.path.abspath(a["in"]))
    me = bpy.data.meshes.new("body")
    me.from_pydata(d["verts"].tolist(), [], d["tris"].tolist())
    along = NECK_BACK - NECK_FRONT
    normal = np.array((0.0, -along[2], along[1]))
    normal /= np.linalg.norm(normal)
    bm = bmesh.new()
    bm.from_mesh(me)
    top = [f for f in bm.faces if f.calc_center_median().z > 1.50 and abs(f.calc_center_median().x) < 0.14]
    geom = list({g for f in top for g in (f, *f.edges, *f.verts)})
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=NECK_FRONT, plane_no=normal, clear_outer=True, dist=1e-6)
    rest = [x for x in bm.verts if (np.array(x.co) - NECK_FRONT) @ normal > 1e-4 and abs(x.co.x) < 0.2]
    bmesh.ops.delete(bm, geom=rest, context="VERTS")
    # only the body itself: not the eyes, teeth and other loose pieces
    left = set(bm.faces)
    pieces = []
    while left:
        stack, piece = [left.pop()], []
        while stack:
            f = stack.pop()
            piece.append(f)
            for e in f.edges:
                for n in e.link_faces:
                    if n in left:
                        left.remove(n)
                        stack.append(n)
        pieces.append(piece)
    small = [f for piece in sorted(pieces, key=len)[:-1] for f in piece]
    if small:
        bmesh.ops.delete(bm, geom=list({v for f in small for v in f.verts}), context="VERTS")
    rim = [e for e in bm.edges if len(e.link_faces) == 1]
    bmesh.ops.holes_fill(bm, edges=rim, sides=0)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update()
    verts = np.array([x.co for x in bm.verts], np.float32)
    tris = np.array([[x.index for x in f.verts] for f in bm.faces], np.int32)
    open_edges = sum(len(e.link_faces) != 2 for e in bm.edges)
    bm.free()
    out = os.path.abspath(a["out"])
    np.savez_compressed(out, verts=verts, tris=tris, sharp=d["sharp"])
    print("base cut: %d pieces, %d triangles kept, %d open edges" % (len(pieces), len(tris), open_edges), flush=True)


if __name__ == "__main__":
    main()
