"""Review pictures for one sex: blender -b --python sheets.py -- <F|M>  -> work/s_<sex>_<name>.png"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
from mathutils import Matrix, Vector
import kit
A = kit.args(); SEX = A[0]
bpy.ops.wm.open_mainfile(filepath=os.path.join(kit.OUT_ASSETS, "jeans", f"jeans_{SEX}_master.blend"))
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
sk = next(o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith("SKM_"))
bootnames = [f"SKM_boots_{SEX}_LOD{i}" for i in range(4)]
with bpy.data.libraries.load(os.path.join(kit.OUT_ASSETS, "boots", f"boots_{SEX}_master.blend")) as (s, d):
    d.meshes = [n for n in s.meshes if n in bootnames]
boots = {}
for m in d.meshes:
    ob = bpy.data.objects.new(m.name, m); bpy.context.scene.collection.objects.link(ob)
    for p in ob.data.polygons: p.use_smooth = True
    boots[int(m.name[-1])] = ob
jeans = {i: bpy.data.objects[f"SKM_jeans_{SEX}_LOD{i}"] for i in range(4)}
for ob in list(jeans.values()) + list(boots.values()):
    if not any(m.type == 'ARMATURE' for m in ob.modifiers):
        md = ob.modifiers.new("arm", 'ARMATURE'); md.object = rig
    ob.parent = None
zs = [v.co.z for v in jeans[0].data.vertices]; ZT, ZB = max(zs), min(zs)
zk = ZB + 0.44 * (ZT - ZB)
out = os.path.join(kit.OUT_LIB, "work"); os.makedirs(out, exist_ok=True)
kit.setup_render((700, 900))
def shot(n, az, el, tgt, dist, show, lens=70, size=(700, 900)):
    kit.shoot(os.path.join(out, f"s_{SEX}_{n}.png"), tgt, az, el, dist, lens=lens, show=show, size=size)
base = [sk, jeans[0], boots[0]]
for n, az in (("front", 0), ("side", 90), ("back", 180), ("tq", 35)):
    shot(n, az, 4, (0, 0, 0.62), 3.4, base, lens=70)
shot("c_waist", 18, 10, (0, -0.10, ZT - 0.03), 0.62, base, lens=60)
shot("c_pocket", 28, 8, (0.02, -0.10, ZT - 0.17), 0.85, base, lens=60)
shot("c_knee", 150, 8, (0.0, 0.08, zk), 0.80, base, lens=60)
shot("c_cuff", 35, 10, (0.0, -0.02, ZB + 0.06), 0.75, base, lens=60)
shot("c_cuffback", 205, 10, (0.0, 0.0, ZB + 0.06), 0.75, base, lens=60)

def bend(name, deg, axis=Vector((1, 0, 0))):
    pb = rig.pose.bones[name]
    head = rig.matrix_world @ pb.head
    R = Matrix.Translation(head) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-head)
    pb.matrix = R @ pb.matrix
    bpy.context.view_layer.update()
def pose(spec):
    for pb in rig.pose.bones: pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    for nm, deg in spec: bend(nm, deg)
STRIDE = [("thigh_l", -32), ("calf_l", 8), ("thigh_r", 22), ("calf_r", 34)]
CROUCH = [("thigh_l", -75), ("calf_l", 105), ("thigh_r", -75), ("calf_r", 105)]
for pn, spec in (("stride", STRIDE), ("crouch", CROUCH)):
    pose(spec)
    shot(f"pose_{pn}_side", 90, 4, (0, -0.05, 0.55), 3.0, base, lens=70)
    shot(f"pose_{pn}_front", 0, 4, (0, 0, 0.55), 3.0, base, lens=70)
    shot(f"pose_{pn}_knee", 120, 6, (0, 0.05, 0.50), 1.3, base, lens=60)
# wireframes: Wireframe modifier after the armature, emission material
def wiremat(name, rgb):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs[0].default_value = (*rgb, 1); em.inputs[1].default_value = 2.0
    o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(em.outputs[0], o.inputs[0])
    return m
for lod in (0, 2):
    for ob, rgb in ((jeans[lod], (0.8, 0.85, 0.9)), (boots[lod], (1.0, 0.65, 0.3))):
        ob.data.materials.clear(); ob.data.materials.append(wiremat(f"w{lod}{ob.name}", rgb))
        for p in ob.data.polygons: p.material_index = 0
        md = ob.modifiers.new("wire", 'WIREFRAME'); md.thickness = 0.0007; md.use_replace = True; md.use_even_offset = False
for pn, spec in (("rest", []), ("pose", STRIDE)):
    pose(spec)
    for lod in (0, 2):
        kit.shoot(os.path.join(out, f"s_{SEX}_wire{lod}_{pn}.png"), (0, 0, 0.52), 90 if pn == "pose" else 20, 3, 2.7, lens=70,
                  show=[jeans[lod], boots[lod]], size=(900, 900))
