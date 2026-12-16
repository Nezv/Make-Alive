"""The woman's base numbers its face corners differently from the man's (same points, same edges), so her level 2
comes out in another order. This finds, for each point of the man's level 2, the woman's point at the same place
in the mesh: both cages subdivided plainly (no sculpt), once with her own faces and once with his, and matched by
position. Blender, no window.

    blender -b models/base/female_realistic.blend --factory-startup --python-exit-code 1
            --python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/renumber.py -- models/standard_survivor
"""
import os
import sys

import bpy
import numpy as np
from mathutils.kdtree import KDTree

folder = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
male = np.load(os.path.join(folder, "male_base.npz"))
fem = np.load(os.path.join(folder, "female_base.npz"))
body = bpy.data.objects["GEO-body_female_realistic"]


def plain(me, cage):
    me = me.copy()
    me.vertices.foreach_set("co", cage.astype(np.float32).ravel())
    o = bpy.data.objects.new("m", me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("s", "SUBSURF")
    m.levels = 2
    m.quality = body.modifiers[0].quality
    m.uv_smooth = "NONE"
    bpy.context.view_layer.update()
    ev = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    co = np.zeros(len(ev.vertices) * 3)
    ev.vertices.foreach_get("co", co)
    lp = np.zeros(len(ev.loops), np.int32)
    ev.loops.foreach_get("vertex_index", lp)
    return co.reshape(-1, 3), lp.reshape(-1, 4)


cage = fem["cage"].astype(float)
with bpy.data.libraries.load(os.path.join(os.path.dirname(os.path.dirname(folder)), "models/base/male_realistic.blend")) as (src, dst):
    dst.objects = ["GEO-body_male_realistic"]
his_mesh = dst.objects[0].data
own, own_quads = plain(body.data, cage)
his, his_quads = plain(his_mesh, cage)
assert (own_quads == fem["quads"]).all(), "plain subdivision orders the points differently from the sculpt's"
assert (his_quads == male["quads"]).all(), "plain subdivision orders the points differently from the sculpt's"
tree = KDTree(len(own))
for i, p in enumerate(own):
    tree.insert(p, i)
tree.balance()
perm = np.zeros(len(his), np.int64)
worst = 0.0
for i, p in enumerate(his):
    _, j, d = tree.find(p)
    perm[i] = j
    worst = max(worst, d)
assert len(np.unique(perm)) == len(perm), "two points matched the same"
np.save(os.path.join(folder, "female_to_male.npy"), perm)
print("RENUMBERED %d points, worst distance %.2e" % (len(perm), worst), flush=True)
