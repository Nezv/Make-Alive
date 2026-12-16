"""The standard face shells (S029), built inside Blender from models/base/<sex>_realistic.blend:
    blender -b models/base/male_realistic.blend --python-exit-code 1 --python tools/P256_SurvivorBodies_WaveOne/standard_face/build.py
    blender -b models/base/female_realistic.blend --python-exit-code 1 --python tools/P256_SurvivorBodies_WaveOne/standard_face/build.py
-> models/standard_face/<sex>_face.blend: the head and neck (cage + 2 multires levels), the two eyes,
shape keys for the face's variance, vertex groups for what gets put on it, materials for its colours."""
import os
import sys

import bmesh
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import sculpt  # noqa: E402
import sculpt_female  # noqa: E402
import variants  # noqa: E402

LEVEL = 2
SEX = "female" if "GEO-body_female_realistic" in bpy.data.objects else "male"
FEMALE = SEX == "female"
BODY = f"GEO-body_{SEX}_realistic"
DROP = 0.036 if FEMALE else 0.0                            # the female's neck sits this much lower


def face_attr(me, name):
    a = np.zeros(len(me.polygons), np.int32)
    me.attributes[name].data.foreach_get("value", a)
    return a


def positions(me):
    a = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", a)
    return a.reshape(-1, 3).astype(float)


body = bpy.data.objects[BODY]
assert np.allclose(np.array(body.matrix_world), np.eye(4), atol=1e-6), "the base moved: the numbers assume it at 0"
bpy.context.view_layer.objects.active = body
body.select_set(True)
mod = body.modifiers[0]
mod.sculpt_levels = LEVEL
bpy.ops.object.multires_higher_levels_delete(modifier=mod.name)
mod.levels = mod.render_levels = LEVEL

# sculpt the level-2 surface and press it back into the multires
dense = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
v = positions(dense)
faces = [list(p.vertices) for p in dense.polygons]
new = (sculpt_female if FEMALE else sculpt).sculpt(v, faces, face_attr(dense, ".sculpt_face_set"), LEVEL)
dense.vertices.foreach_set("co", new.astype(np.float32).ravel())
dense.update()
target = bpy.data.objects.new("target", dense)
bpy.context.scene.collection.objects.link(target)
target.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.multires_reshape(modifier=mod.name)
bpy.data.objects.remove(target)
bpy.ops.object.multires_base_apply(modifier=mod.name)

# vertex groups and materials, on the cage while the whole body is there
me = body.data
cage = positions(me)
sets = face_attr(me, ".sculpt_face_set")
ear = np.zeros(len(cage))
lips = np.zeros(len(cage))
for p, s in zip(me.polygons, sets):
    for i in p.vertices:
        if s in sculpt.EARS:
            ear[i] = 1
        if s in sculpt.LIPS:
            lips[i] = 1
x, y, z = np.abs(cage[:, 0]), cage[:, 1], cage[:, 2]
band, ramp = sculpt.band, sculpt.ramp
hairline = 1.628 - 0.9 * np.clip(y + 0.05, 0, 0.2)            # high at the brow's front, low at the nape
groups = {
    "scalp": ramp(z, hairline - 0.006, hairline + 0.006) * (1 - ear),
    "brows": band(x, 0.006, 0.01, 0.052, 0.062) * band(z, 1.58, 1.585, 1.595, 1.60) * (y < -0.1),
    "beard": band(z, 1.435, 1.45, 1.515, 1.545) * (1 - ramp(y, -0.04, -0.01)) * (1 - lips) * (1 - ear),
    "lips": lips,
    "ears": ear,
    "nose": (1 - ramp(x, 0.016, 0.022)) * band(z, 1.522, 1.528, 1.565, 1.575) * (y < -0.128),
}

def outlined_lips():
    """The female's lips: the cage faces inside their outline seen from the front. (The base's face sets 7 and 8
    are the mouth's inside, not the lips.)"""
    found = set()
    for p in me.polygons:
        c = cage[list(p.vertices)].mean(0)
        x, z = abs(c[0]), c[2]
        top = np.interp(x, [0, 0.007, 0.015, 0.023], [1.4850, 1.4870, 1.4800, 1.4735])
        low = np.interp(x, [0, 0.010, 0.018, 0.023], [1.4620, 1.4630, 1.4672, 1.4725])
        if x < 0.023 and c[1] < -0.128 and low < z < top:
            found.add(p.index)
    return found


lip_faces = {p.index for p, s in zip(me.polygons, sets) if s in sculpt.LIPS}
if FEMALE:
    lip_faces = outlined_lips()
    lips = np.zeros(len(cage))
    for f in lip_faces:
        lips[list(me.polygons[f].vertices)] = 1
    groups = {
        "scalp": ramp(z, 1.592 - 0.9 * np.clip(y + 0.05, 0, 0.2) - 0.006,
                      1.592 - 0.9 * np.clip(y + 0.05, 0, 0.2) + 0.006) * (1 - ear),
        "brows": band(x, 0.006, 0.01, 0.052, 0.062) * band(z, 1.542, 1.547, 1.562, 1.567) * (y < -0.1),
        "lips": lips,
        "ears": ear,
        "nose": (1 - ramp(x, 0.015, 0.021)) * band(z, 1.488, 1.494, 1.528, 1.538) * (y < -0.128),
    }
for name, w in groups.items():
    g = body.vertex_groups.new(name=name)
    for i in np.where(w > 0.05)[0]:
        g.add([int(i)], float(min(w[i], 1.0)), "REPLACE")


def material(name, rgb, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*rgb, 1)
    return m


me.materials.clear()
me.materials.append(material("skin", (0.36, 0.34, 0.32), 0.55))   # clay until a tone is picked
me.materials.append(material("lips", (0.34, 0.31, 0.29), 0.45))
for p in me.polygons:
    p.material_index = 1 if p.index in lip_faces else 0
    p.use_smooth = True



def loop_from(edge):
    """The closed edge loop through an edge (straight on through every 4-way vertex), or None."""
    loop, e, v = [edge], edge, edge.verts[1]
    for _ in range(400):
        if len(v.link_edges) != 4:
            return None
        here = set(e.link_faces)
        e = next(n for n in v.link_edges if n is not e and not here & set(n.link_faces))
        if e is edge:
            return loop
        loop.append(e)
        v = e.other_vert(v)
    return None


def above(bm, cut):
    """The faces on the crown's side of an edge loop."""
    top = max(bm.faces, key=lambda f: f.calc_center_median().z)
    seen, stack = {top}, [top]
    while stack:
        for e in stack.pop().edges:
            if e not in cut:
                for f in e.link_faces:
                    if f not in seen:
                        seen.add(f)
                        stack.append(f)
    return seen


# head and neck only, cut along one of the base's own neck rings: a clean seam for the body to meet
bm = bmesh.new()
bm.from_mesh(me)
best, tried = None, set()
for edge in bm.edges:
    c = (edge.verts[0].co + edge.verts[1].co) / 2
    if edge in tried or not (1.37 - DROP < c.z < 1.53 - DROP and abs(c.x) < 0.1):
        continue
    loop = loop_from(edge)
    if not loop:
        continue
    tried.update(loop)
    pts = [q.co for e in loop for q in e.verts]
    lo, hi, wide = min(p.z for p in pts), max(p.z for p in pts), max(abs(p.x) for p in pts)
    if lo < 1.37 - DROP or hi > 1.55 - DROP or wide > 0.14 or min(p.x for p in pts) > -0.03 or max(p.x for p in pts) < 0.03:
        continue
    side = above(bm, set(loop))
    if len(side) > len(bm.faces) * 0.5:
        continue                                       # it does not part the head from the body
    score = sum(p.z for p in pts) / len(pts)           # the lowest ring: the longest neck
    print("RING", len(loop), round(lo, 3), round(hi, 3), round(wide, 3))
    if best is None or score < best[0]:
        best = (score, side)
assert best, "no neck ring found"
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in best[1]], context="FACES")
bm.to_mesh(me)
bm.free()
g = body.vertex_groups.new(name="neck_seam")
body.data.update()
bm = bmesh.new()
bm.from_mesh(me)
seam = [q.index for q in bm.verts if q.is_boundary and q.co.z < 1.50 - DROP]
bm.free()
g.add(seam, 1.0, "REPLACE")

# the variance: shape keys on the cage
cage = positions(me)
ear = np.zeros(len(cage))
gi = body.vertex_groups["ears"].index
for q in me.vertices:
    for gw in q.groups:
        if gw.group == gi:
            ear[q.index] = gw.weight
edges = np.array([e.vertices for e in me.edges])
edges = np.concatenate([edges, edges[:, ::-1]])
degree = np.maximum(np.bincount(edges[:, 0], minlength=len(ear)), 1)
for _ in range(3):                                     # soft edge, so ears_big leaves no step at the root
    ear = 0.5 * ear + 0.5 * np.bincount(edges[:, 0], ear[edges[:, 1]], len(ear)) / degree
body.shape_key_add(name="Basis")
frame = cage.copy()
if FEMALE:                                                 # the axes are drawn on the male's heights
    frame[:, 2] = np.interp(cage[:, 2], *zip(*sculpt_female.AS_MALE))
for name, off in variants.offsets(frame, ear).items():
    k = body.shape_key_add(name=name)
    k.slider_min, k.slider_max = -1.0, 1.0
    k.data.foreach_set("co", (cage + off).astype(np.float32).ravel())
    k.value = 0.0

body.name = body.data.name = f"face_{SEX}_standard"
eye = material("eyes", (0.10, 0.09, 0.09), 0.25)
for side in "LR":
    e = bpy.data.objects[f"{BODY}.eye.{side}"]
    e.name = e.data.name = f"face_{SEX}_eye.{side}"
    if FEMALE:
        e.scale *= sculpt_female.EYE_BIG
    e.data.materials.clear()
    e.data.materials.append(eye)

out = os.path.join(ROOT, "models", "standard_face")
os.makedirs(out, exist_ok=True)
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, f"{SEX}_face.blend"), compress=True)
print("FACE cage verts", len(me.vertices), "faces", len(me.polygons), "seam", len(seam),
      "keys", len(me.shape_keys.key_blocks) - 1)
