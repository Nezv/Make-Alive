"""Quick look (Blender -b): the geo blend on the MetaHuman skin. Env: GARMENT, SEX, FILE (geo|prep), VIEWS=front,side,... TAG."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import ikit
from ikit import WORK, G, VIEWS, Body, material, shoot, studio

sex = os.environ.get("SEX", "F")
body = Body(sex)
skin = body.skin
with bpy.data.libraries.load(os.path.join(WORK, f"{G}_{sex}_geo.blend")) as (src, dst):
    dst.objects = ["garment"]
go = dst.objects[0]
bpy.context.scene.collection.objects.link(go)
studio((900, 1000))
cloth = material("cl", (0.80, 0.80, 0.78), 0.8)
rib = material("rb", (0.66, 0.66, 0.64), 0.9)
btn = material("bt", (0.9, 0.88, 0.8), 0.4)
go.data.materials.clear()
for m in (cloth, rib, btn):
    go.data.materials.append(m)
sm = material("skinm", (0.55, 0.40, 0.33), 0.6)
skin.data.materials.clear()
skin.data.materials.append(sm)
for o in bpy.data.objects:
    if o.type == "MESH" and o not in (go, skin):
        o.hide_render = True
tag = os.environ.get("TAG", "v")
if os.environ.get("HIDESKIN"):
    skin.hide_render = True
print("MESHES", [(o.name, o.hide_render) for o in bpy.data.objects if o.type == "MESH"])
extra = {"neck": ((0.0, -0.75, 1.62), (0, -0.0, 1.40), 60), "neck_q": ((0.35, -0.55, 1.58), (0, -0.02, 1.40), 60),
         "neck_top": ((0.0, -0.25, 1.95), (0, 0.0, 1.40), 60), "wrist": ((0.9, -1.0, 1.1), (0.45, -0.1, 1.0), 60),
         "placket": ((0.0, -0.42, 1.33), (0, -0.04, 1.32), 60), "placket_q": ((0.22, -0.40, 1.36), (0, -0.04, 1.32), 60), "shoulder": ((0.45, -0.55, 1.45), (0.16, 0.0, 1.32), 60), "hem": ((0.5, -1.0, 1.05), (0.0, 0.0, 0.9), 60)}
V = dict(VIEWS)
V.update(extra)
for v in os.environ.get("VIEWS", "front,side").split(","):
    eye, tgt, lens = V[v]
    shoot(os.path.join(WORK, f"{tag}_{G}_{sex}_{v}.png"), eye, tgt, lens=lens)
print("DONE")
