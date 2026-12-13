"""Render-only hair proxy: shoulder-length hair with a clip volume under the beanie (hair above the rim is compressed to the skull); locks below
the rim hang out at the sides and back. Mirrors the Mutable crown-hair clip described in the beanie's hairclip json."""
import math
import bpy, bmesh, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import hkit


def build(head, beanie, meta):
    C = np.array(meta["centre"]); top = meta["head_top"]
    me = head.data
    V = np.array([v.co[:] for v in me.vertices])
    F = [tuple(p.vertices) for p in me.polygons if all(V[i, 2] > top - 0.40 for i in p.vertices)]
    bvh = BVHTree.FromPolygons([tuple(v) for v in V], F)
    rim = np.array(meta["rim_z"]); N = len(rim)
    NS, NR = 120, 16
    bm = bmesh.new()
    grid = {}
    for k in range(NS):
        phi = 2 * math.pi * k / NS
        s, c = math.sin(phi), -math.cos(phi)
        fa = abs(((phi + math.pi) % (2 * math.pi)) - math.pi)          # angle from the front
        if fa < math.radians(52):
            continue
        zr = rim[int(round(phi / (2 * math.pi) * N)) % N]
        fade = np.clip((fa - math.radians(52)) / math.radians(30), 0, 1)
        z_end = top - (0.17 + 0.09 * fade) - 0.022 * abs(math.sin(k * 1.9)) - 0.012 * math.sin(k * 0.37)
        for j in range(NR):
            t = j / (NR - 1)
            z = (zr + 0.012) * (1 - t) + z_end * t
            org = np.array([C[0] + s * 0.5, C[1] + c * 0.5, z])
            tgt = np.array([C[0], C[1], z])
            d = tgt - org; d /= np.linalg.norm(d)
            h = bvh.ray_cast(Vector(org), Vector(d))
            r_sk = 0.5 - h[3] if h[0] is not None else 0.085
            r = max(r_sk, 0.082) + 0.013 + 0.010 * t + 0.005 * math.sin(k * 0.8 + 1.3 * t) * t
            grid[(j, k)] = bm.verts.new(Vector((C[0] + s * r, C[1] + c * r, z)))
    for k in range(NS):
        k2 = (k + 1) % NS
        for j in range(NR - 1):
            q = [grid.get((j, k)), grid.get((j, k2)), grid.get((j + 1, k2)), grid.get((j + 1, k))]
            if all(q):
                bm.faces.new(q)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = bpy.data.meshes.new("hairproxy"); bm.to_mesh(m); bm.free()
    for p in m.polygons: p.use_smooth = True
    o = bpy.data.objects.new("hairproxy", m); bpy.context.collection.objects.link(o)
    o.data.materials.append(hkit.material("hair", (0.10, 0.07, 0.05), 0.7))
    return o
