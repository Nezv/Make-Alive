"""Blender (background): extracts & decimates the three Poly Haven pine_tree_01 trunks (P335).

    blender -b --factory-startup --python tools/P141_Foliage_WaveFour/extract_trunks.py -- [--blend <blend>]

Poly Haven's `pine_tree_01_trunk_{a,b,c}` material is the real trunk (one connected component, z = -0.09 .. 17.5 m);
`pine_tree_01_bark` is the bough wood and `pine_tree_01_twig` the needles. For each variant the trunk faces are taken
alone, the top open ring (if any) is extruded up to the tree's full height, and the result is collapsed-decimated to
LOD0/1/2 triangle counts. Writes work/gated/P335/trunks/<variant>_lod<lod>.json:

    {"variant", "height", "verts": [[x,y,z]...], "tris": [[i,j,k]...], "uvs": [[[u,v],[u,v],[u,v]]...],
     "axis": [[z, x, y, r]...], "bounds": [...], "base": [x, y], "boundary_edges": n}

All coordinates are metres, Z up, shifted in X/Y so the base centre sits at the origin.
"""
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "work/gated/P335/src/pine_tree_01_4k.blend"
OUT = ROOT / "work/gated/P335/trunks"
TARGET_HEIGHT = {"a": 19.8, "b": 14.79, "c": 17.46}  # a: source 20.32 m brought into the 20 m budget
TRIS = {0: 380, 1: 150, 2: 64}


def parse():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    blend = SRC
    for k, v in zip(a[::2], a[1::2]):
        if k == "--blend":
            blend = Path(v)
    return blend


def axis_samples(coords, step=0.25, half=0.14, zmax=None):
    """[[z, x, y, r]...] from slices of the trunk's vertices (before decimation)."""
    coords = np.asarray(coords, dtype=np.float64)
    zmax = float(coords[:, 2].max()) if zmax is None else zmax
    out = []
    z = 0.0
    while z < zmax:
        band = coords[np.abs(coords[:, 2] - z) < half]
        if len(band) < 6:
            band = coords[np.abs(coords[:, 2] - z) < 0.35]
        if len(band) >= 3:
            cx, cy = float(band[:, 0].mean()), float(band[:, 1].mean())
            r = float(np.sqrt((band[:, 0] - cx) ** 2 + (band[:, 1] - cy) ** 2).max())
            out.append([round(z, 3), round(cx, 4), round(cy, 4), round(r, 4)])
        z += step
    return out


def main():
    blend = parse()
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    for ob in [o for o in bpy.data.objects if o.type == "MESH" and not o.name.endswith("_LOD2")]:
        bpy.data.objects.remove(ob, do_unlink=True)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)

    for variant in ("a", "b", "c"):
        ob = bpy.data.objects[f"pine_tree_01_{variant}_LOD2"]
        src = ob.data
        mat_name = f"pine_tree_01_trunk_{variant}"
        mi = next(i for i, m in enumerate(src.materials) if m and m.name == mat_name)
        H = TARGET_HEIGHT[variant]

        bm = bmesh.new()
        bm.from_mesh(src)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != mi], context="FACES")
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        co = np.array([v.co[:] for v in bm.verts])
        base = co[co[:, 2] < 0.15][:, :2].mean(axis=0)
        dx, dy = -float(base[0]), -float(base[1])
        for v in bm.verts:
            v.co.x += dx
            v.co.y += dy
        co = np.array([v.co[:] for v in bm.verts])
        top_z = float(co[:, 2].max())
        axis = axis_samples(co)
        boundary = [e for e in bm.edges if len(e.link_faces) == 1]
        top_b = [e for e in boundary if min(v.co.z for v in e.verts) > top_z - 0.25]
        print(f"TRUNK {variant}: faces {len(bm.faces)} verts {len(bm.verts)} z {co[:,2].min():.2f}..{top_z:.2f} "
              f"base shift ({dx:+.3f},{dy:+.3f}) boundary {len(boundary)} top_boundary {len(top_b)}", flush=True)

        # extend the leader to the full height: extrude the open top boundary ring in a few steps, tapering
        if top_b and H > top_z + 0.05:
            src_uv = bm.loops.layers.uv.active
            v_span = float(np.median([l[src_uv].uv.y for e in top_b for l in e.link_faces[0].loops])) if top_b else 0.0
            steps = 6
            # axis direction at the top from the last two axis samples
            (z0, x0, y0, r0), (z1, x1, y1, r1) = axis[-2], axis[-1]
            slope = ((x1 - x0) / (z1 - z0), (y1 - y0) / (z1 - z0))
            # UV v per metre from the source trunk's v range over its height
            v_per_m = 1.0 / max(top_z, 1.0)
            edges = top_b
            for s in range(steps):
                z_prev = top_z + (H - top_z) * s / steps
                z_next = top_z + (H - top_z) * (s + 1) / steps
                res = bmesh.ops.extrude_edge_only(bm, edges=edges)
                new_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
                cx_prev, cy_prev = x1 + slope[0] * (z_prev - z1), y1 + slope[1] * (z_prev - z1)
                cx_next, cy_next = x1 + slope[0] * (z_next - z1), y1 + slope[1] * (z_next - z1)
                scale = 0.18 + 0.82 * (1.0 - (s + 1) / steps) ** 0.8
                for v in new_verts:
                    # where this vertex sat on the previous ring (relative to its centre)
                    ox, oy = v.co.x - cx_prev, v.co.y - cy_prev
                    v.co.x = cx_next + ox * scale
                    v.co.y = cy_next + oy * scale
                    v.co.z = z_next
                edges = [g for g in res["geom"] if isinstance(g, bmesh.types.BMEdge)
                         and all(abs(v.co.z - z_next) < 1e-5 for v in g.verts)]
                # new faces' UVs: carry v upward
                for f in bm.faces:
                    if f.tag:
                        continue
                    zs = [v.co.z for v in f.verts]
                    if max(zs) > top_z - 0.05:
                        for l in f.loops:
                            u, vv = l[src_uv].uv
                            # map the old v to the new height via linear stretch of the top ring
                            l[src_uv].uv = (u, min(0.999, max(0.001, vv + (l.vert.co.z - top_z) * v_per_m
                                                                      * (0.35 if l.vert.co.z > top_z else 0.0))))
            axis = axis_samples(np.array([v.co[:] for v in bm.verts]))
            print(f"TRUNK {variant}: extended {top_z:.2f} -> {H:.2f} m ({len(bm.verts)} verts)", flush=True)

        tmp_me = bpy.data.meshes.new(f"trunk_{variant}_full")
        bm.to_mesh(tmp_me)
        bm.free()
        if not tmp_me.uv_layers:
            tmp_me.uv_layers.new(name="UVMap")
        tmp_me.calc_loop_triangles()
        ntri = len(tmp_me.loop_triangles)
        uv_all = tmp_me.uv_layers.active.data
        us = [d.uv[0] for d in uv_all]
        vs = [d.uv[1] for d in uv_all]
        print(f"TRUNK {variant}: full tris {ntri} uv u {min(us):.2f}..{max(us):.2f} v {min(vs):.2f}..{max(vs):.2f}", flush=True)

        for lod, target in TRIS.items():
            obj = bpy.data.objects.new(f"trunk_{variant}_dec{lod}", tmp_me)
            bpy.context.scene.collection.objects.link(obj)
            mod = obj.modifiers.new("dec", "DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = min(1.0, target / ntri)
            mod.use_collapse_triangulate = True
            dg = bpy.context.evaluated_depsgraph_get()
            dg.update()
            ev = obj.evaluated_get(dg)
            me2 = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
            me2.calc_loop_triangles()
            verts = [[round(float(c), 4) for c in v.co] for v in me2.vertices]
            tris, uvs = [], []
            uvl = me2.uv_layers.active.data if me2.uv_layers.active else None
            for lt in me2.loop_triangles:
                tris.append([int(i) for i in lt.vertices])
                if uvl:
                    uvs.append([[round(float(uvl[li].uv[0]), 5), round(float(uvl[li].uv[1]), 5)] for li in lt.loops])
                else:
                    uvs.append([[0.0, 0.0]] * 3)
            zs = [v[2] for v in verts]
            data = {"variant": variant, "lod": lod, "height": H, "verts": verts, "tris": tris, "uvs": uvs,
                    "axis": axis, "bounds": [round(min(v[i] for v in verts), 3) for i in range(3)]
                    + [round(max(v[i] for v in verts), 3) for i in range(3)],
                    "tris_count": len(tris)}
            (OUT / f"{variant}_lod{lod}.json").write_text(json.dumps(data), encoding="utf-8")
            print(f"TRUNK {variant} lod{lod}: {len(tris)} tris {len(verts)} verts z {min(zs):.2f}..{max(zs):.2f}", flush=True)
            bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.meshes.remove(me2)
        bpy.data.meshes.remove(tmp_me)
    print("EXTRACT done", flush=True)


main()
