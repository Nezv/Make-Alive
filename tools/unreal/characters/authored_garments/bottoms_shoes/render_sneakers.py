"""Sneaker pictures for one sex: blender -b --python render_sneakers.py -- <F|M> -> library/gated/S127/work/sneakers_<sex>_<view>.png"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "lower"))
import bpy, bmesh
import kit, bootbuild as BB
A = kit.args(); SEX = A[0]
bpy.ops.wm.open_mainfile(filepath=os.path.join(kit.OUT_ASSETS, "sneakers", f"sneakers_{SEX}_master.blend"))
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
sk = next(o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith(("SKM_", "sneakers_")))
lod = bpy.data.objects[f"SKM_sneakers_{SEX}_LOD0"]
for o in bpy.data.objects:
    if o.name.startswith("SKM_sneakers_") and o is not lod: o.hide_render = True
def side(name, keep_left):
    ob = lod.copy(); ob.data = lod.data.copy(); ob.name = name
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    kill = [f for f in bm.faces if (f.calc_center_median().x > 0) != keep_left]
    bmesh.ops.delete(bm, geom=kill, context='FACES'); bm.to_mesh(ob.data); bm.free()
    ob.modifiers.clear(); ob.parent = None
    return ob
L = side("bl", True); R = side("br", False); lod.hide_render = True
BB.shade(L, 60); BB.shade(R, 60)
kit.setup_render((800, 800))
out = os.path.join(kit.ROOT, "library", "gated", "S127", "work"); os.makedirs(out, exist_ok=True)
def shot(n, az, el, tgt, dist, show, lens=85, size=(800, 800)):
    kit.shoot(os.path.join(out, f"sneakers_{SEX}_{n}.png"), tgt, az, el, dist, lens=lens, show=show, size=size)
tl = (0.128, -0.06, 0.07)
shot("front", 0, 8, (0, -0.03, 0.08), 1.4, [L, R])
shot("outer", 90, 6, tl, 0.85, [L])
shot("inner", 270, 6, tl, 0.85, [L])
shot("back", 180, 8, (0, 0.02, 0.08), 1.4, [L, R])
shot("close", 38, 22, (0.13, -0.10, 0.08), 0.5, [L], lens=70)
shot("fit", 25, 6, (0, -0.02, 0.4), 2.2, [L, R, sk], lens=75)
shot("bottom", 0, -89, (0.128, -0.06, 0.0), 0.7, [L], lens=70)
shot("top", 0, 80, (0.128, -0.06, 0.05), 0.7, [L], lens=70)
