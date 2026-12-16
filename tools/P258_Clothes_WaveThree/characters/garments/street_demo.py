"""Four dressed characters in the street at night in rain (S100), inside Blender (a stand-in for the Unreal scene, which
waits for S099's MetaHuman bodies).

  blender -b --factory-startup --python tools/P258_Clothes_WaveThree/characters/garments/street_demo.py -- <out png>
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
import bpy
import numpy as np
from mathutils import Vector
import body as B
import sim
import view
import wear_demo as W
import panels as P

CAST = [  # (build, sex, garments, wear, x)
    ("woman", "female", ["shirt", "jacket_leather", "jeans", "boots"], 0.55, -1.3),
    ("man", "male", ["tee", "jacket_work", "jeans", "boots"], 0.8, -0.45),
    ("broad", "female", ["hoodie", "skirt", "boots"], 0.35, 0.45),
    ("man", "male", ["hoodie", "jeans", "boots"], 1.0, 1.3),
]
OVER = {"shirt": 1.03, "tee": 1.03, "hoodie": 1.035, "jacket_leather": 1.065, "jacket_work": 1.07}


def main():
    out = sys.argv[sys.argv.index("--") + 1]
    fab = json.load(open(os.path.join(HERE, "fabrics.json")))
    for p in ("tee", "shirt", "jeans", "skirt", "hoodie", "jacket_leather", "jacket_work"):
        W.pat_fabric[p] = P.load_pattern(os.path.join(HERE, p + ".json"))['fabric']
    W.pat_fabric['boots'] = 'leather'
    data = {}
    for build, sex, *_ in CAST:
        if build in data:
            continue
        os.environ['GARMENT_BUILD'] = 'broad' if build == 'broad' else 'regular'
        bd = B.Body.load(os.path.join(ROOT, "models", "standard_survivor", f"{sex}.blend"), 1, sex)
        eyes = [(o.name, np.array(o.matrix_world.translation)) for o in bpy.data.objects if 'eye' in o.name]
        data[build] = (bd.v.copy(), bd.t.copy(), bd.m, eyes)
    # a fresh scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    allobjs = []
    for ci, (build, sex, gar, wear, x) in enumerate(CAST):
        v, t, m, eyes = data[build]
        class _B: pass
        bdo = _B(); bdo.v, bdo.m = v, m
        bo = sim.mk_object(f"body{ci}", v, t)
        for p in bo.data.polygons:
            p.use_smooth = True
        eye_objs = []
        for nm, loc in eyes:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.012, location=tuple(loc))
            e = bpy.context.active_object
            e.name = f"eye{ci}_{nm}"
            eye_objs.append(e)
        # eyes need the skin attribute landmark list
        W.bpy.data.objects  # noqa
        W.skin_attribute(bdo, bo, sex)
        bo.data.materials.append(W.skin_mat(bo, wear))
        parts = [bo] + eye_objs
        for g in gar:
            bl = os.path.join(W.FIN, build, f"{build}_{g}_master.blend")
            with bpy.data.libraries.load(bl) as (src, dst):
                dst.objects = [n for n in src.objects if n.endswith("_game")]
            o = dst.objects[0]
            sc.collection.objects.link(o)
            o.name = f"{build}_{g}_{ci}"
            if g in OVER:
                cy = v[:, 1].mean()
                for vv in o.data.vertices:
                    vv.co.x *= OVER[g]
                    vv.co.y = (vv.co.y - cy) * OVER[g] + cy
            for p in o.data.polygons:
                p.use_smooth = True
            o.data.materials.clear()
            o.data.materials.append(W.clothes_mat(o.name, g, build, wear, fab))
            parts.append(o)
        for o in parts:
            o.location.x += x
            o.location.z += 0.028
            o.location.y += 0.1 * (ci % 2)
        allobjs += parts
    # ground, lamps, rain, fog
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    gr = bpy.context.active_object
    gm = bpy.data.materials.new("wet")
    gm.use_nodes = True
    b = gm.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.02, 0.025, 1)
    b.inputs["Roughness"].default_value = 0.12
    gr.data.materials.append(gm)
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 48
    sc.cycles.device = 'CPU'
    sc.render.resolution_x, sc.render.resolution_y = 1400, 760
    sc.world = bpy.data.worlds.new("night")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.012, 0.016, 0.03, 1)
    bg.inputs[1].default_value = 1.0
    for loc, col, e in (((-2.2, 1.2, 3.2), (1.0, 0.62, 0.3), 900), ((2.4, 1.8, 3.2), (1.0, 0.6, 0.28), 700), ((0, -3.5, 1.8), (0.4, 0.55, 1.0), 60)):
        bpy.ops.object.light_add(type='POINT', location=loc)
        L = bpy.context.active_object
        L.data.energy = e
        L.data.color = col
        L.data.shadow_soft_size = 0.15
    # rain: thin bright streaks
    rng = np.random.default_rng(3)
    verts, faces = [], []
    for i in range(2600):
        x, y, z = rng.uniform(-4, 4), rng.uniform(-3, 3.5), rng.uniform(0.2, 4.5)
        L2 = rng.uniform(0.18, 0.4)
        k = len(verts)
        dx = 0.05
        verts += [(x, y, z), (x + 0.0015, y, z), (x + dx * 0.3, y, z - L2), (x + dx * 0.3 + 0.0015, y, z - L2)]
        faces.append((k, k + 1, k + 3, k + 2))
    me = bpy.data.meshes.new("rain")
    me.from_pydata(verts, [], faces)
    rn = bpy.data.objects.new("rain", me)
    sc.collection.objects.link(rn)
    rm = bpy.data.materials.new("rainm")
    rm.use_nodes = True
    nt = rm.node_tree
    nt.nodes.clear()
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs[0].default_value = (0.8, 0.85, 1.0, 1)
    em.inputs[1].default_value = 3.0
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value = 0.35
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], o.inputs[0])
    rn.data.materials.append(rm)
    rn.visible_shadow = False
    # fog
    bpy.ops.mesh.primitive_cube_add(size=14, location=(0, 0, 3))
    fg = bpy.context.active_object
    fm = bpy.data.materials.new("fog")
    fm.use_nodes = True
    nt = fm.node_tree
    nt.nodes.clear()
    vs = nt.nodes.new('ShaderNodeVolumeScatter')
    vs.inputs['Density'].default_value = 0.035
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(vs.outputs[0], o.inputs['Volume'])
    fg.data.materials.append(fm)
    fg.display_type = 'WIRE'
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.lens = 50
    cam.location = (0.1, -5.6, 1.15)
    cam.rotation_euler = (math.radians(88), 0, 0)
    sc.camera = cam
    sc.view_settings.view_transform = 'Filmic' if 'Filmic' in [x.identifier for x in sc.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Standard'
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print("DONE", out)


main()
