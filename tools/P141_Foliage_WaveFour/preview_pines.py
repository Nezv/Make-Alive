"""Blender (background): previews of the P335 pine card trees (assets/trees/pine_01_{a,b,c}*.glb).

    blender -b --factory-startup --python tools/P141_Foliage_WaveFour/preview_pines.py -- [--only pine_01_a]
                                                                                       [--lods]

Renders front and side views of every variant's LOD0, and (with --lods) front views of LOD0/1/2 for the LOD sheet,
into work/gated/P335/renders/. Materials are rebuilt from the real card textures (T_Pine_Cards_CA/N, T_Pine_Bark_C)
with the same tiling the Unreal importer uses, since the GLBs carry material names only.
tools/P141_Foliage_WaveFour/compose_pines.py assembles the labelled sheets from these PNGs.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets/trees"
CARDS = ASSETS / "cards"
OUT = ROOT / "work/gated/P335/renders"
IDS = ["pine_01_a", "pine_01_b", "pine_01_c"]


def parse_args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"only": None, "lods": "--lods" in a}
    for k, v in zip(a[::2], a[1::2]):
        if k == "--only":
            out["only"] = v.split(",")
    return out


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def setup_studio(height, width):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.transparent_max_bounces = 24
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.film_transparent = False

    w = bpy.data.worlds.new("PineStudio")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.10, 0.14, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.9
    sc.world = w

    # ground
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=max(30.0, width * 5), depth=0.2, location=(0, 0, -0.1))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("ground")
    gm.use_nodes = True
    bsdf = gm.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.085, 0.10, 0.085, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.95
    gnd.data.materials.append(gm)

    c = Vector((0.0, 0.0, height * 0.45))
    for name, ltype, loc, energy, size, color in (
            ("sun_key", "SUN", (12, -16, 26), 3.2, 4.0, (1.0, 0.95, 0.88)),
            ("rim_cool", "AREA", (-16, 16, height * 0.9), 26000.0 * max(1.0, height / 15.0), 12.0, (0.72, 0.85, 1.0)),
            ("fill_low", "AREA", (18, -12, height * 0.3), 9000.0 * max(1.0, height / 15.0), 16.0, (0.88, 0.92, 1.0))):
        ld = bpy.data.lights.new(name, ltype)
        ld.energy = energy
        ld.color = color
        if ltype == "AREA":
            ld.size = size
        else:
            ld.angle = math.radians(6.0)
        ob = bpy.data.objects.new(name, ld)
        ob.location = Vector(loc)
        sc.collection.objects.link(ob)
        look_at(ob, c)

    # 1.75 m human-scale post beside the tree
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.14, depth=1.75, location=(width * 0.5 + 1.2, 0.0, 0.875))
    post = bpy.context.active_object
    pm = bpy.data.materials.new("scale_ref")
    pm.use_nodes = True
    pm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.5, 0.5, 0.53, 1.0)
    pm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    post.data.materials.append(pm)
    return sc


def make_materials():
    ca = bpy.data.images.load(str(CARDS / "T_Pine_Cards_CA.png"))
    nrm = bpy.data.images.load(str(CARDS / "T_Pine_Cards_N.png"))
    nrm.colorspace_settings.name = "Non-Color"
    bark = bpy.data.images.load(str(CARDS / "T_Pine_Bark_C.png"))

    needles = bpy.data.materials.new("PineNeedlesPreview")
    needles.use_nodes = True
    nt = needles.node_tree
    nt.nodes.clear()
    n = nt.nodes.new
    out = n("ShaderNodeOutputMaterial")
    bsdf = n("ShaderNodeBsdfPrincipled")
    uv = n("ShaderNodeUVMap")
    col = n("ShaderNodeTexImage")
    col.image = ca
    nt.links.new(uv.outputs["UV"], col.inputs["Vector"])
    nt.links.new(col.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.82
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    nt_img = n("ShaderNodeTexImage")
    nt_img.image = nrm
    nt.links.new(uv.outputs["UV"], nt_img.inputs["Vector"])
    nmap = n("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(nt_img.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    # alpha clip 0.45 (masked, two-sided)
    clip = n("ShaderNodeMath")
    clip.operation = "GREATER_THAN"
    clip.inputs[1].default_value = 0.45
    nt.links.new(col.outputs["Alpha"], clip.inputs[0])
    clear = n("ShaderNodeBsdfTransparent")
    mix = n("ShaderNodeMixShader")
    nt.links.new(clip.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(clear.outputs["BSDF"], mix.inputs[1])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    trunk = bpy.data.materials.new("PineTrunkPreview")
    trunk.use_nodes = True
    nt = trunk.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeUVMap")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bark
    # same tiling as import_pine_cards.py: the Poly Haven trunk's own UVs, one bark picture
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
    nt.links.new(uv.outputs["UV"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.9
    return {"trunk": trunk, "needles": needles}


def import_tree(glb_path, mats):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    got = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in got:
        for i, slot in enumerate(o.material_slots):
            m = slot.material
            name = (m.name if m else "").lower()
            if "needle" in name:
                slot.material = mats["needles"]
            elif "trunk" in name:
                slot.material = mats["trunk"]
    for m in bpy.data.materials:
        for poly in got[0].data.polygons if got else []:
            pass
    bpy.context.view_layer.update()
    return got


def render_view(out_path, eye, target, size=(600, 800), lens=50.0):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.clip_end = 500.0
    cam = bpy.data.objects.new("cam", cd)
    cam.location = Vector(eye)
    sc.collection.objects.link(cam)
    sc.camera = cam
    look_at(cam, target)
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)


def main():
    a = parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {e["id"]: e for e in json.loads((ASSETS / "trees.json").read_text(encoding="utf-8"))}
    for tid in IDS:
        if a["only"] and tid not in a["only"]:
            continue
        info = meta[tid]
        h = info["bounds"]["height_m"]
        w = max(info["bounds"]["width_m"], info["bounds"]["depth_m"])
        span = max(h * 1.04, w * 1.2)
        dist = span * 1.55 + 2.0
        if not a["lods"]:
            for view, yaw in (("front", 0.0), ("side", 90.0)):
                sc = setup_studio(h, w)
                mats = make_materials()
                import_tree(ASSETS / f"{tid}.glb", mats)
                ang = math.radians(yaw)
                eye = (dist * math.sin(ang), -dist * math.cos(ang), h * 0.50 + dist * 0.06)
                target = (0.0, 0.0, h * 0.48)
                render_view(OUT / f"{tid}_{view}.png", eye, target)
                print(f"PREVIEW {tid} {view}", flush=True)
        else:
            for lod in (0, 1, 2):
                sc = setup_studio(h, w)
                mats = make_materials()
                fname = f"{tid}.glb" if lod == 0 else f"{tid}_lod{lod}.glb"
                import_tree(ASSETS / fname, mats)
                eye = (dist * 0.28, -dist * 0.96, h * 0.50 + dist * 0.06)
                render_view(OUT / f"{tid}_lod{lod}.png", eye, (0.0, 0.0, h * 0.48))
                print(f"PREVIEW {tid} lod{lod}", flush=True)
    print("PREVIEW done", flush=True)


main()
