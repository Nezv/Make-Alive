"""Quick look (Blender -b): the geo blend on the MetaHuman skin. Env: GARMENT, SEX, VIEWS=front,side,... TAG, TEE=1 (the tee underneath)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import hkit
from hkit import WORK, G, VIEWS, Body, material, shoot, studio, ROOT

sex = os.environ.get("SEX", "F")
body = Body(sex)
skin = body.skin
with bpy.data.libraries.load(os.path.join(WORK, f"{G}_{sex}_geo.blend")) as (src, dst):
    dst.objects = ["garment"]
go = dst.objects[0]
bpy.context.scene.collection.objects.link(go)
studio((900, 1000))
bpy.context.scene.view_settings.view_transform = 'Standard'
bpy.context.scene.view_settings.exposure = -1.3
cols = [material("cl", (0.30, 0.30, 0.29), 0.9), material("rb", (0.24, 0.24, 0.23), 0.9), material("tp", (0.62, 0.60, 0.55), 0.8), material("mt", (0.7, 0.7, 0.72), 0.3)]
go.data.materials.clear()
for m in cols:
    go.data.materials.append(m)
skin.data.materials.clear()
skin.data.materials.append(material("skinm", (0.55, 0.40, 0.33), 0.6))
for o in bpy.data.objects:
    if o.type == "MESH" and o not in (go, skin):
        o.hide_render = True
if os.environ.get("TEE", "1") == "1":
    mf = os.path.join(ROOT, "assets", "garments", "wave3", "tee", f"tee_{sex}_master.blend")
    with bpy.data.libraries.load(mf) as (src, dst):
        dst.objects = [f"tee_{sex}_LOD0"]
    tee = dst.objects[0]
    tee.modifiers.clear(); tee.parent = None
    bpy.context.scene.collection.objects.link(tee)
    tee.data.materials.clear(); tee.data.materials.append(material("tee", (0.80, 0.78, 0.72), 0.9))
    tee.hide_render = False
tag = os.environ.get("TAG", "v")
extra = {"hood": ((0.0, 0.9, 1.55), (0, 0.05, 1.3), 60), "hood_q": ((-0.7, 0.8, 1.55), (0, 0.05, 1.3), 60), "front_up": ((0.0, -0.9, 1.45), (0, 0, 1.3), 60),
         "pocket": ((0.3, -0.9, 1.05), (0.0, -0.05, 0.98), 60), "wrist": ((0.9, -1.0, 1.1), (0.45, -0.1, 1.0), 60), "side_up": ((-1.0, 0.0, 1.5), (0, 0.0, 1.3), 60),
         "hem": ((0.5, -1.0, 1.0), (0.0, 0.0, 0.9), 60), "top": ((0.0, 0.25, 2.0), (0, 0.0, 1.4), 60)}
V = dict(VIEWS)
V.update(extra)
for v in os.environ.get("VIEWS", "front,side").split(","):
    eye, tgt, lens = V[v]
    shoot(os.path.join(WORK, f"{tag}_{G}_{sex}_{v}.png"), eye, tgt, lens=lens)
print("DONE")
