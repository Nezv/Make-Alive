"""Blender (background): what is inside Poly Haven's pine_tree_01_4k.blend (P335).

    blender -b --factory-startup --python tools/P141_Foliage_WaveFour/inspect_blend.py -- <blend> [--eval]

Prints, per object: type, collection, base-mesh vertices/faces, dimensions, modifiers and the node groups they use,
material slots and the images those materials read. --eval also evaluates the depsgraph (slow and heavy on the 4-7M
triangle LOD0s) so geometry-node output counts show.
"""
import sys
from pathlib import Path

import bpy

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not a:
    raise SystemExit("usage: inspect_blend.py -- <blend> [--eval]")
blend = Path(a[0])
do_eval = "--eval" in a
bpy.ops.wm.open_mainfile(filepath=str(blend))

print(f"INSPECT blend {blend.name}", flush=True)
print(f"INSPECT scenes {[s.name for s in bpy.data.scenes]}", flush=True)
print(f"INSPECT collections {[c.name for c in bpy.data.collections]}", flush=True)
for c in bpy.data.collections:
    print(f"INSPECT collection {c.name}: hide_viewport={c.hide_viewport} hide_render={c.hide_render} "
          f"objects={[o.name for o in c.objects]}", flush=True)
print(f"INSPECT node_groups {[g.name for g in bpy.data.node_groups]}", flush=True)
for img in bpy.data.images:
    print(f"INSPECT image {img.name}: {img.size[0]}x{img.size[1]} packed={img.packed_file is not None} "
          f"filepath={img.filepath}", flush=True)

dg = bpy.context.evaluated_depsgraph_get() if do_eval else None
for ob in bpy.data.objects:
    line = [f"INSPECT object {ob.name}", f"type={ob.type}", f"parent={ob.parent.name if ob.parent else None}",
            f"loc={tuple(round(v, 3) for v in ob.location)}", f"rot={tuple(round(v, 3) for v in ob.rotation_euler)}",
            f"scale={tuple(round(v, 3) for v in ob.scale)}", f"hide_vp={ob.hide_viewport}",
            f"collections={[c.name for c in ob.users_collection]}"]
    if ob.type == "MESH":
        me = ob.data
        line += [f"verts={len(me.vertices)}", f"polys={len(me.polygons)}", f"dims={tuple(round(v, 3) for v in ob.dimensions)}"]
        line.append(f"mods={[(m.type, getattr(m, 'node_group', None).name if getattr(m, 'node_group', None) else None) for m in ob.modifiers]}")
        line.append(f"mats={[m.name if m else None for m in me.materials]}")
        if do_eval:
            ev = ob.evaluated_get(dg)
            eme = ev.to_mesh()
            line.append(f"eval_verts={len(eme.vertices)}")
            line.append(f"eval_polys={len(eme.polygons)}")
            ev.to_mesh_clear()
    print(" ".join(line), flush=True)

for m in bpy.data.materials:
    if not m.use_nodes:
        print(f"INSPECT material {m.name}: no nodes", flush=True)
        continue
    imgs = [n.image.name for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    print(f"INSPECT material {m.name}: images={imgs}", flush=True)
print("INSPECT done", flush=True)
