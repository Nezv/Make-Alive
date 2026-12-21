"""Blender (background): measures Poly Haven's pine_tree_01 (P335) so the card trees can copy its proportions.

    blender -b --factory-startup --python tools/P141_Foliage_WaveFour/analyze_tree.py -- <blend>

For each variant a/b/c it uses the LOD2 mesh (the lightest that still has the real boughs): the trunk's radius at
several heights, the needles' horizontal reach per 0.5 m slice (the crown's envelope), where the crown starts and
ends, and the total height. Also the twig LOD2 meshes that the card atlas is baked from: their box, UV layers and
the material's alpha wiring.
"""
import sys
from pathlib import Path

import bpy

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not a:
    raise SystemExit("usage: analyze_tree.py -- <blend>")
bpy.ops.wm.open_mainfile(filepath=str(Path(a[0])))

# the LOD0 meshes are 4-7M triangles each: drop them before measuring anything
for ob in [o for o in bpy.data.objects if o.name.endswith("_LOD0")]:
    bpy.data.objects.remove(ob, do_unlink=True)
for me in list(bpy.data.meshes):
    if me.users == 0:
        bpy.data.meshes.remove(me)

MATS = ("pine_tree_01_bark", "pine_tree_01_trunk_a", "pine_tree_01_trunk_b", "pine_tree_01_trunk_c",
        "pine_tree_01_twig", "pine_tree_01_dead_branches")


def classify(me):
    """{material name: set of vertex indices} for the mesh's slots."""
    out = {}
    for i, m in enumerate(me.materials):
        name = m.name if m else "none"
        out.setdefault(name, set())
    for p in me.polygons:
        name = me.materials[p.material_index].name if me.materials[p.material_index] else "none"
        out[name].update(p.vertices)
    return out


for variant in ("a", "b", "c"):
    ob = bpy.data.objects[f"pine_tree_01_{variant}_LOD2"]
    me = ob.data
    groups = classify(me)
    trunk_keys = [k for k in groups if k in MATS[:4]]
    twig_keys = [k for k in groups if k == "pine_tree_01_twig"]
    verts = [v.co for v in me.vertices]  # the trunk stands at the object's own origin
    zs = [v.z for v in verts]
    print(f"TREE {variant}: height {max(zs):.2f} m, min z {min(zs):.2f}, polys {len(me.polygons)}, "
          f"trunk slots {trunk_keys} twig slots {twig_keys}", flush=True)

    trunk_i = set().union(*[groups[k] for k in trunk_keys]) if trunk_keys else set()
    twig_i = set().union(*[groups[k] for k in twig_keys]) if twig_keys else set()
    step = 0.5
    z = 0.0
    while z < max(zs):
        tv = [verts[i] for i in trunk_i if z <= verts[i].z < z + step]
        wv = [verts[i] for i in twig_i if z <= verts[i].z < z + step]
        tr = max((v.xy.length for v in tv), default=0.0)
        wr = max((v.xy.length for v in wv), default=0.0)
        if tv or wv:
            print(f"SLICE {variant} z={z:4.1f} trunk_r={tr:5.2f} needle_r={wr:5.2f} "
                  f"trunk_verts={len(tv):5d} needle_verts={len(wv):5d}", flush=True)
        z += step

    # the crown: where needles reach out past 1.2 m
    wide = [verts[i].z for i in twig_i if verts[i].xy.length > 1.2]
    if wide:
        print(f"CROWN {variant}: needles past 1.2 m from z {min(wide):.2f} to {max(wide):.2f} m", flush=True)

for name in ("pine_tree_01_twig_a_LOD2", "pine_tree_01_twig_b_LOD2", "pine_tree_01_twig_c_LOD2",
             "pine_tree_01_twig_d_LOD2", "pine_tree_01_twig_e_LOD2", "pine_tree_01_branch_a",
             "pine_tree_01_branch_b", "pine_tree_01_branch_f"):
    ob = bpy.data.objects[name]
    me = ob.data
    cs = [v.co for v in me.vertices]
    lo = [min(c[i] for c in cs) for i in range(3)]
    hi = [max(c[i] for c in cs) for i in range(3)]
    print(f"TWIG {name}: verts {len(me.vertices)} polys {len(me.polygons)} "
          f"box {[round(hi[i] - lo[i], 3) for i in range(3)]} min {[round(v, 3) for v in lo]} "
          f"uv_layers {[u.name for u in me.uv_layers]}", flush=True)
    uv = me.uv_layers.active
    if uv:
        us = [d.uv[0] for d in uv.data]
        vs = [d.uv[1] for d in uv.data]
        print(f"TWIGUV {name}: u {min(us):.3f}..{max(us):.3f} v {min(vs):.3f}..{max(vs):.3f}", flush=True)

m = bpy.data.materials["pine_tree_01_twig"]
print(f"TWIGMAT nodes: {[(n.type, n.name) for n in m.node_tree.nodes]}", flush=True)
for lk in m.node_tree.links:
    print(f"TWIGMAT link {lk.from_node.name}.{lk.from_socket.name} -> {lk.to_node.name}.{lk.to_socket.name}", flush=True)
print("ANALYZE done", flush=True)
