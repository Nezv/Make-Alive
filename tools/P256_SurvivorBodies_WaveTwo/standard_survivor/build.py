"""A standard survivor as one uncut mesh: shape.py's level 2 pressed into the man's realistic base (the same mesh
for both sexes), with wave two's eyes moved with the head. Blender, no window.

    blender -b models/base/male_realistic.blend --factory-startup --python-exit-code 1
            --python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/build.py -- <sex>

-> models/standard_survivor/<sex>.blend: object survivor_<sex> (cage + 2 multires levels; the levels are the
detail levels: 0 about 21k triangles, 1 about 85k, 2 about 339k) and survivor_<sex>_eye.L/R.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, "models", "standard_survivor")
SEX = sys.argv[sys.argv.index("--") + 1]
assert SEX in ("male", "female")
LEVEL = 2

# each lips' outline seen from the front, in the face's own space (wave two's build.py): x, the upper edge there;
# x, the lower edge
LIP_LINES = {
    "female": (([0, 0.007, 0.015, 0.023], [1.4835, 1.4852, 1.4795, 1.4732]),
               ([0, 0.010, 0.018, 0.023], [1.4620, 1.4630, 1.4672, 1.4725])),
    "male": (([0, 0.007, 0.018, 0.027], [1.5128, 1.5150, 1.5092, 1.5025]),
             ([0, 0.012, 0.021, 0.027], [1.4965, 1.4970, 1.4995, 1.5020])),
}


def positions(me):
    a = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", a)
    return a.reshape(-1, 3).astype(float)


def level2(obj):
    return bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))


shaped = np.load(os.path.join(OUT, f"{SEX}_shaped.npz"))
target_points = shaped["verts"].astype(float)
head_from, head_to, head_scale = shaped["head_from"], shaped["head_to"], float(shaped["head_scale"])

body = bpy.data.objects["GEO-body_male_realistic"]
assert np.allclose(np.array(body.matrix_world), np.eye(4), atol=1e-6)
for o in list(bpy.data.objects):
    if o is not body:
        bpy.data.objects.remove(o)
bpy.context.view_layer.objects.active = body
body.select_set(True)
mod = body.modifiers[0]
mod.sculpt_levels = LEVEL
bpy.ops.object.multires_higher_levels_delete(modifier=mod.name)
mod.levels = mod.render_levels = LEVEL

# press the shaped level 2 into the multires, then fit the cage to it
dense = level2(body)
assert len(dense.vertices) == len(target_points), (len(dense.vertices), len(target_points))
dense.vertices.foreach_set("co", target_points.astype(np.float32).ravel())
dense.update()
target = bpy.data.objects.new("target", dense)
bpy.context.scene.collection.objects.link(target)
target.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.multires_reshape(modifier=mod.name)
bpy.data.objects.remove(target)
bpy.ops.object.multires_base_apply(modifier=mod.name)
got = positions(level2(body))
miss = np.linalg.norm(got - target_points, axis=1)
print("PRESSED level 2: worst %.2f mm, mean %.3f mm" % (miss.max() * 1000, miss.mean() * 1000), flush=True)


def material(name, rgb, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*rgb, 1)
    return m


# skin and lips, the lips found on the cage taken back into the face's space
me = body.data
cage = positions(me)
face_space = head_from + (cage - head_to) / head_scale
(tx, tz), (lx, lz) = LIP_LINES[SEX]
lips = set()
for p in me.polygons:
    c = face_space[list(p.vertices)].mean(0)
    x = abs(c[0])
    if x < tx[-1] and c[1] < -0.120 and np.interp(x, lx, lz) < c[2] < np.interp(x, tx, tz):
        lips.add(p.index)
me.materials.clear()
me.materials.append(material("skin", (0.36, 0.34, 0.32), 0.55))   # clay until a tone is picked
me.materials.append(material("lips", (0.34, 0.31, 0.29), 0.45))
for p in me.polygons:
    p.material_index = 1 if p.index in lips else 0
    p.use_smooth = True
body.name = me.name = f"survivor_{SEX}"

# wave two's eyes (round, with iris and pupil), moved with the head
move = np.eye(4)
move[:3, :3] *= head_scale
move[:3, 3] = head_to - head_scale * head_from
src = os.path.join(ROOT, "models", "standard_face", "wave2", f"{SEX}_face.blend")
with bpy.data.libraries.load(src) as (data_from, data_to):
    data_to.objects = [f"face_{SEX}_eye.{s}" for s in "LR"]
for side, e in zip("LR", data_to.objects):
    bpy.context.scene.collection.objects.link(e)
    world = np.array(e.parent.matrix_world @ e.matrix_parent_inverse @ e.matrix_basis)   # on the face file's head
    e.parent = body                                       # the body stands at the origin, unturned
    e.matrix_parent_inverse = Matrix.Identity(4)
    e.matrix_basis = Matrix((move @ world).tolist())
    e.name = e.data.name = f"survivor_{SEX}_eye.{side}"

mod.levels = 1                     # the game's level (as wave two); 2 for renders and baking, 0 for far away
mod.render_levels = LEVEL
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{SEX}.blend"), compress=True)
print("BUILT", SEX, "cage", len(me.vertices), "points", len(me.polygons), "faces; lips", len(lips), flush=True)
