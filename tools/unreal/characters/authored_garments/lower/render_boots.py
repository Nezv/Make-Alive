"""Boots pictures for one sex: blender -b --python render_boots.py -- <F|M> -> library/.../work/boots_<sex>_<view>.png"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, bmesh, numpy as np
import kit, bootbuild as BB
A = kit.args(); SEX = A[0]
bpy.ops.wm.open_mainfile(filepath=os.path.join(kit.OUT_ASSETS, "boots", f"boots_{SEX}_master.blend"))
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
sk = next(o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith(("SKM_", "boots_")))
lod = bpy.data.objects[f"SKM_boots_{SEX}_LOD0"]
for o in bpy.data.objects:
    if o.name.startswith(("SKM_boots_" + SEX + "_LOD",)) and o is not lod:
        o.hide_render = True
def side(name, keep_left):
    ob = lod.copy(); ob.data = lod.data.copy(); ob.name = name
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    kill = [f for f in bm.faces if (f.calc_center_median().x > 0) != keep_left]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bm.to_mesh(ob.data); bm.free()
    ob.modifiers.clear(); ob.parent = None
    return ob
L = side("bl", True); R = side("br", False)
lod.hide_render = True
for o in (L, R):
    for p in o.data.polygons: p.use_smooth = True
BB.shade(L, 60); BB.shade(R, 60)
kit.setup_render((800, 800))
out = os.path.join(kit.OUT_LIB, "work"); os.makedirs(out, exist_ok=True)
c = (0.0, -0.03, 0.10)
def shot(n, az, el, tgt, dist, show, lens=85, size=(800, 800)):
    kit.shoot(os.path.join(out, f"boots_{SEX}_{n}.png"), tgt, az, el, dist, lens=lens, show=show, size=size)
tl = (0.128, -0.06, 0.09)
shot("front", 0, 8, (0, -0.03, 0.10), 1.5, [L, R])
shot("outer", 90, 6, tl, 1.0, [L])
shot("inner", 270, 6, tl, 1.0, [L])
shot("back", 180, 8, (0, 0.02, 0.10), 1.5, [L, R])
shot("close", 38, 22, (0.13, -0.10, 0.09), 0.55, [L], lens=70)
shot("sole", 90, 0, (0.128, -0.06, 0.03), 0.8, [L], lens=100)
shot("fit", 25, 6, (0, -0.02, 0.45), 2.2, [L, R, sk], lens=75, size=(800, 800))
shot("solebottom", 0, -89, (0.128, -0.06, 0.0), 0.7, [L], lens=70)
