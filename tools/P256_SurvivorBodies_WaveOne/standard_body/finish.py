"""The dense mesh cut down to the triangle budget (mirrored, so both halves match), its hard edges
marked, written as GLB with a numpy copy for the checks. Blender, no window.

    blender -b --factory-startup --python tools/P256_SurvivorBodies_WaveOne/standard_body/finish.py -- --in <dense.npz> --out <dir>
                                                                          [--tris 15000] [--name standard_male_body]
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils.kdtree import KDTree


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    out = {"in": "", "out": "", "tris": "15000", "name": "standard_male_body"}
    for i in range(0, len(a), 2):
        out[a[i].lstrip("-")] = a[i + 1]
    return out


def repair(me):
    """Closes the few places where the dense mesh is not a clean surface: the faces round a bad edge
    are removed and the hole filled."""
    bm = bmesh.new()
    bm.from_mesh(me)
    for _ in range(4):
        bad = [e for e in bm.edges if len(e.link_faces) != 2]
        if not bad:
            break
        verts = {v for e in bad for v in e.verts}
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if any(v in verts for v in f.verts)], context="FACES")
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context="VERTS")
        rim = [e for e in bm.edges if len(e.link_faces) == 1]
        filled = bmesh.ops.holes_fill(bm, edges=rim, sides=0)["faces"]
        bmesh.ops.triangulate(bm, faces=filled)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


def measure(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    seen, parts = set(), 0
    for f in bm.faces:
        if f.index in seen:
            continue
        parts += 1
        stack = [f]
        seen.add(f.index)
        while stack:
            for e in stack.pop().edges:
                for n in e.link_faces:
                    if n.index not in seen:
                        seen.add(n.index)
                        stack.append(n)
    stats = {"triangles": len(bm.faces), "points": len(bm.verts), "parts": parts,
             "open_or_shared_edges": sum(len(e.link_faces) != 2 for e in bm.edges),
             "hard_edges": sum(not e.smooth for e in bm.edges), "volume_litres": round(bm.calc_volume() * 1000, 2)}
    co = np.array([v.co for v in bm.verts])
    bm.free()
    tree = KDTree(len(co))
    for i, p in enumerate(co):
        tree.insert(p, i)
    tree.balance()
    miss = max(tree.find((-p[0], p[1], p[2]))[2] for p in co)
    stats["mirror_miss_mm"] = round(miss * 1000, 2)
    stats["low"] = [round(float(v), 4) for v in co.min(0)]
    stats["high"] = [round(float(v), 4) for v in co.max(0)]
    return stats


def main():
    a = args()
    target = int(a["tris"])
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    d = np.load(os.path.abspath(a["in"]))
    me = bpy.data.meshes.new(a["name"])
    me.from_pydata(d["verts"].tolist(), [], d["tris"].tolist())
    repair(me)
    full = len(me.polygons)
    obj = bpy.data.objects.new(a["name"], me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    # the left half is cut down and mirrored, so both halves match exactly
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0),
                           clear_inner=True, dist=1e-6)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    half = len(me.polygons)
    ratio = target / 2 / half
    made = None
    for _ in range(8):
        mod = obj.modifiers.new("cut", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        made = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        obj.modifiers.remove(mod)
        made.calc_loop_triangles()
        got = len(made.loop_triangles)
        if target / 2 * 0.985 < got <= target / 2:
            break
        bpy.data.meshes.remove(made)
        ratio *= target / 2 * 0.993 / got
        made = None
    if made is None:
        raise SystemExit("could not reach %d triangles" % target)
    obj.data = me = made
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for v in {v for e in bm.edges if len(e.link_faces) == 1 for v in e.verts}:
        v.co.x = 0.0
    copy = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
    mirrored = [g for g in copy["geom"] if isinstance(g, bmesh.types.BMVert)]
    for v in mirrored:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=[g for g in copy["geom"] if isinstance(g, bmesh.types.BMFace)])
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.co.x == 0.0], dist=1e-7)
    bm.to_mesh(me)
    bm.free()
    repair(me)
    sharp = float(d["sharp"])
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.set_sharp_from_angle(angle=math.radians(sharp))
    stats = measure(me)
    stats["dense_triangles"] = full
    out = os.path.abspath(a["out"])
    os.makedirs(out, exist_ok=True)
    verts = np.array([v.co for v in me.vertices], np.float32)
    tris = np.array([p.vertices[:] for p in me.polygons], np.int32)
    np.savez_compressed(os.path.join(out, a["name"] + ".npz"), verts=verts, tris=tris, sharp=sharp)
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, a["name"] + ".glb"), export_format="GLB",
                              use_selection=True, export_materials="NONE", export_normals=True, export_yup=True)
    with open(os.path.join(out, a["name"] + ".json"), "w", newline="\n") as f:
        json.dump(stats, f, indent=1)
    print("finished", json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
