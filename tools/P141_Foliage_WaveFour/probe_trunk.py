"""Blender (background): what the Poly Haven pine_tree_01 trunks look like (P335).

    blender -b --factory-startup --python tools/P141_Foliage_WaveFour/probe_trunk.py -- <blend>

Prints per variant/material: face count, vertex count, z range, UV range, and for the trunk: connected components
(are there multiple islands / separate root pieces?), radius at a few heights.
"""
import sys
from collections import defaultdict

import bpy

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
bpy.ops.wm.open_mainfile(filepath=str(a[0]))
for ob in [o for o in bpy.data.objects if o.name.endswith("_LOD0")]:
    bpy.data.objects.remove(ob, do_unlink=True)
for me in list(bpy.data.meshes):
    if me.users == 0:
        bpy.data.meshes.remove(me)

for m in bpy.data.materials:
    if m.use_nodes:
        imgs = [(n.name, n.image.name if n.image else None) for n in m.node_tree.nodes if n.type == "TEX_IMAGE"]
        print("MAT", m.name, imgs, flush=True)

for variant in ("a", "b", "c"):
    ob = bpy.data.objects[f"pine_tree_01_{variant}_LOD2"]
    me = ob.data
    uv = me.uv_layers.active.data if me.uv_layers.active else None
    bymat = defaultdict(list)
    for p in me.polygons:
        bymat[p.material_index].append(p)
    print(f"== variant {variant}: polys {len(me.polygons)} verts {len(me.vertices)} mats "
          f"{[m.name if m else None for m in me.materials]} uvlayers {[u.name for u in me.uv_layers]}", flush=True)
    for mi, polys in bymat.items():
        name = me.materials[mi].name if me.materials[mi] else None
        vidx = set()
        for p in polys:
            vidx.update(p.vertices)
        vs = [me.vertices[i].co for i in vidx]
        us = [uv[li].uv[0] for p in polys for li in p.loop_indices]
        vv = [uv[li].uv[1] for p in polys for li in p.loop_indices]
        print(f"  MAT {name}: polys {len(polys)} verts {len(vidx)} z {min(v.z for v in vs):.2f}..{max(v.z for v in vs):.2f} "
              f"uv u {min(us):.2f}..{max(us):.2f} v {min(vv):.2f}..{max(vv):.2f}", flush=True)
        # connected components over this material's faces
        adj = defaultdict(set)
        for p in polys:
            for e in p.edge_keys:
                adj[e[0]].add(e[1])
                adj[e[1]].add(e[0])
        seen, comps = set(), []
        for v in vidx:
            if v in seen:
                continue
            stack, comp = [v], []
            seen.add(v)
            while stack:
                x = stack.pop()
                comp.append(x)
                for y in adj[x]:
                    if y not in seen:
                        seen.add(y)
                        stack.append(y)
            comps.append(comp)
        comps.sort(key=len, reverse=True)
        if len(comps) > 1 or "trunk" in (name or ""):
            info = []
            for c in comps[:6]:
                cs = [me.vertices[i].co for i in c]
                info.append(f"{len(c)}v z{min(p.z for p in cs):.1f}-{max(p.z for p in cs):.1f}")
            print(f"    comps {len(comps)}: {info}", flush=True)
        if "trunk" in (name or "") or name == "pine_tree_01_bark":
            for z0 in (0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0, 18.0):
                band = [v for v in vs if z0 <= v.z < z0 + 0.5]
                if band:
                    print(f"    z {z0:4.1f}: verts {len(band):4d} r {min(v.xy.length for v in band):.2f}..{max(v.xy.length for v in band):.2f} "
                          f"centre ({sum(v.x for v in band)/len(band):+.2f},{sum(v.y for v in band)/len(band):+.2f})", flush=True)
print("PROBE done", flush=True)
