"""The realistic base (Blender Studio's Human Base Meshes, CC0) written out as numpy for shape.py: the cage and
the sculpt's level 2, whole and uncut. Man and woman share one mesh (same points, same faces), so everything
that follows works on the same point numbers for both. Blender, no window.

    blender -b models/base/<sex>_realistic.blend --factory-startup --python-exit-code 1
            --python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/dump.py -- models/standard_survivor/<sex>_base.npz
"""
import os
import sys

import bpy
import numpy as np

LEVEL = 2
out = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
sex = "female" if "GEO-body_female_realistic" in bpy.data.objects else "male"
body = bpy.data.objects[f"GEO-body_{sex}_realistic"]
assert np.allclose(np.array(body.matrix_world), np.eye(4), atol=1e-6)
mod = body.modifiers[0]
mod.levels = LEVEL
bpy.context.view_layer.update()


def grab(me):
    v = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    sizes = np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", sizes)
    loops = np.zeros(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    sets = np.zeros(len(me.polygons), np.int32)
    if ".sculpt_face_set" in me.attributes:
        me.attributes[".sculpt_face_set"].data.foreach_get("value", sets)
    e = np.zeros(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    return v.reshape(-1, 3), (loops.reshape(-1, 4) if (sizes == 4).all() else (loops, sizes)), sets, e.reshape(-1, 2)


dense = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
v2, q2, s2, e2 = grab(dense)
v0, q0, s0, e0 = grab(body.data)
eyes = {}
for side in "LR":
    e = bpy.data.objects.get(f"GEO-body_{sex}_realistic.eye.{side}")
    if e:
        eyes[side] = np.array(e.matrix_world)
os.makedirs(os.path.dirname(out), exist_ok=True)
np.savez_compressed(out, verts=v2, quads=q2, sets=s2, edges=e2, cage=v0, cage_loops=q0[0], cage_sizes=q0[1], cage_sets=s0,
                    cage_edges=e0, eye_L=eyes.get("L", np.eye(4)), eye_R=eyes.get("R", np.eye(4)))
print("DUMPED", sex, "level 2: %d points %d quads; cage %d points" % (len(v2), len(q2), len(v0)), flush=True)
