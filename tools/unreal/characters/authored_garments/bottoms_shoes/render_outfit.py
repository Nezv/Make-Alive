"""P163 pictures of a lower garment on the body, for my own checks: blender -b --python render_outfit.py -- <skirt|cargo|leggings> <F|M> [--shoes boots|sneakers] [--tag x]
-> library/gated/S127/work/<kind>_<sex>[_tag]_<view>.png.  Opens the garment's master .blend (rig, body, LOD0); the shoes are appended from theirs."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "lower"))
import bpy
import kit
A = kit.args(); KIND, SEX = A[0], A[1]
SHOES = A[A.index("--shoes") + 1] if "--shoes" in A else None
TAG = ("_" + A[A.index("--tag") + 1]) if "--tag" in A else ""
D = {"skirt": ("leggings_skirt", "skirt"), "cargo": ("cargo_trousers", "cargo"), "leggings": ("leggings_skirt", "leggings")}[KIND]
bpy.ops.wm.open_mainfile(filepath=os.path.join(kit.OUT_ASSETS, D[0], f"{D[1]}_{SEX}_master.blend") if KIND == "skirt" else os.path.join(kit.OUT_ASSETS, D[0], f"{D[1]}_{SEX}_master.blend"))
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
lod = next(o for o in bpy.data.objects if o.name == f"SKM_{D[1]}_{SEX}_LOD0")
sk = next(o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith(("SKM_", D[1] + "_")))
for o in bpy.data.objects:
    if o.name.startswith("SKM_") and o is not lod: o.hide_render = True
show = [lod, sk]
if SHOES:
    p = os.path.join(kit.OUT_ASSETS, SHOES, f"{SHOES}_{SEX}_master.blend")
    with bpy.data.libraries.load(p) as (src, dst):
        dst.objects = [n for n in src.objects if n == f"SKM_{SHOES}_{SEX}_LOD0"]
    for ob in dst.objects:
        bpy.context.scene.collection.objects.link(ob); ob.parent = rig
        ob.matrix_parent_inverse = ob.matrix_parent_inverse.__class__.Identity(4)
        if not any(m.type == 'ARMATURE' for m in ob.modifiers): ob.modifiers.new("rig", "ARMATURE").object = rig
        show.append(ob)
kit.setup_render((800, 1000))
out = os.path.join(kit.ROOT, "library", "gated", "S127", "work"); os.makedirs(out, exist_ok=True)
def shot(n, az, el, tgt, dist, lens=60, size=(800, 1000)):
    kit.shoot(os.path.join(out, f"{KIND}_{SEX}{TAG}_{n}.png"), tgt, az, el, dist, lens=lens, show=show, size=size)
zc = {"skirt": 0.80, "cargo": 0.62, "leggings": 0.62}[KIND]
shot("front", 0, 5, (0, 0, zc), 3.0)
shot("back", 180, 5, (0, 0, zc), 3.0)
shot("side", 90, 5, (0, 0, zc), 3.0)
shot("q34", 35, 12, (0, 0, zc), 3.0)
shot("hem", 30, 8, (0.1, -0.02, 0.2 if KIND != "skirt" else 0.45), 1.0, lens=70, size=(800, 800))
shot("waist", 25, 22, (0.0, 0, 1.0), 1.1, lens=70, size=(800, 800))
shot("pocket", 90, 5, (0.1, 0, 0.7), 1.0, lens=70, size=(800, 800))
shot("top", 0, 88, (0, 0, 1.0), 2.0, lens=60, size=(800, 800))
if KIND == "skirt":
    shot("bandclose", 0, 10, (0.0, -0.1, 1.085), 0.45, lens=70, size=(900, 600))
