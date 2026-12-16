"""Renders individual studio & diagnostic PNGs of the six grey tree models (S051) inside Blender (EEVEE).
Run tools/P141_Foliage_WaveOne/trees/sheet.py (system Python + PIL) afterwards to compose the 3x2 contact sheets.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ASSETS = ROOT / "assets" / "trees"

SPECIES_ORDER = [
    "spruce_tall",
    "pine_tall",
    "fir_dense",
    "oak_broad",
    "birch_slender",
    "pine_sapling",
]


def parse_args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"out": str(ROOT / "renders" / "trees")}
    for k, v in zip(a[::2], a[1::2]):
        if k == "--out":
            out["out"] = v
    return out


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def add_light(name, ltype, loc, energy, size=4.0, target=None, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, ltype)
    ld.energy = energy
    ld.color = color
    if ltype == "AREA":
        ld.size = size
    elif ltype == "SUN":
        ld.angle = math.radians(5.0)
    ob = bpy.data.objects.new(name, ld)
    ob.location = Vector(loc)
    bpy.context.scene.collection.objects.link(ob)
    if target is not None:
        look_at(ob, target)
    return ob


def setup_studio(height_scale=16.0, show_scale_post=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.eevee.taa_render_samples = 48
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = True

    # Moody twilight/studio world so grey silhouettes pop clearly
    w = bpy.data.worlds.new("TreeStudio")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.042, 0.048, 0.064, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    sc.world = w

    # Ground disc
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=36.0, depth=0.2, location=(0, 0, -0.1))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("ground")
    gm.use_nodes = True
    bsdf = gm.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.055, 0.058, 0.062, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.92
    gnd.data.materials.append(gm)

    # Human scale marker (1.75 m silhouette post beside the tree)
    if show_scale_post:
        post_x = 3.6 if height_scale > 8.0 else 1.8
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.16, depth=1.75, location=(post_x, 0.0, 0.875))
        man = bpy.context.active_object
        mm = bpy.data.materials.new("scale_ref")
        mm.use_nodes = True
        mm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.45, 0.48, 1.0)
        mm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
        man.data.materials.append(mm)

    c = Vector((0.0, 0.0, height_scale * 0.45))
    add_light("sun_key", "SUN", (12, -16, 22), 2.5, target=c, color=(1.0, 0.96, 0.92))
    add_light("rim_cool", "AREA", (-14, 14, height_scale * 0.85), 35000.0, size=10.0, target=c, color=(0.70, 0.84, 1.0))
    add_light("fill_low", "AREA", (16, -10, height_scale * 0.25), 9500.0, size=14.0, target=c, color=(0.85, 0.90, 1.0))


def import_tree(glb_path, loc=(0, 0, 0), yaw_deg=0.0, pure_grey=True):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    got = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in got:
        o.location = Vector(loc)
        o.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
        if pure_grey:
            # glTF importer multiplies COLOR_0 (wind weights) into Base Color; disconnect it so studio renders show true grey!
            for mat in o.data.materials:
                if mat and mat.use_nodes:
                    nt = mat.node_tree
                    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf and bsdf.inputs["Base Color"].is_linked:
                        src_link = bsdf.inputs["Base Color"].links[0]
                        mix_node = src_link.from_node
                        col_val = (0.20, 0.20, 0.20, 1.0)
                        if mix_node.type == "MIX":
                            for inp in mix_node.inputs:
                                if inp.type == "RGBA" and not inp.is_linked:
                                    col_val = tuple(inp.default_value)
                                    break
                        nt.links.remove(src_link)
                        bsdf.inputs["Base Color"].default_value = col_val
    bpy.context.view_layer.update()
    return got


def apply_wind_debug_material(objs):
    """Display baked vertex color (R=trunk sway, G=branch flex, B=foliage flutter) directly."""
    m = bpy.data.materials.new("WindDebug")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    emit.inputs["Strength"].default_value = 1.25
    nt.links.new(vcol.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(m)


def render_view(out_path, eye, target, lens=52.0, size=(640, 640)):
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
    sc.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)


def main():
    a = parse_args()
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    meta = {e["id"]: e for e in json.loads((ASSETS / "trees.json").read_text(encoding="utf-8"))}

    # 1. All 6 species studio views (LOD0)
    for tid in SPECIES_ORDER:
        info = meta[tid]
        h = info["bounds"]["height_m"]
        w = max(info["bounds"]["width_m"], info["bounds"]["depth_m"])
        setup_studio(height_scale=max(h, 5.5))
        import_tree(ASSETS / f"{tid}.glb", loc=(0, 0, 0), yaw_deg=22.0)
        span = max(h * 1.06, w * 1.25)
        dist = span * 1.52
        eye = (dist * 0.34, -dist * 0.94, h * 0.48 + dist * 0.09)
        target = (0.0, 0.0, h * 0.47)
        render_view(out / f"{tid}.png", eye, target)
        print(f"RENDERED {tid}", flush=True)

    # 2. LOD0 / LOD1 / LOD2 silhouette check on spruce_tall
    info = meta["spruce_tall"]
    h = info["bounds"]["height_m"]
    for lod_i in (0, 1, 2):
        setup_studio(height_scale=h)
        fname = "spruce_tall.glb" if lod_i == 0 else f"spruce_tall_lod{lod_i}.glb"
        import_tree(ASSETS / fname, loc=(0, 0, 0), yaw_deg=22.0)
        dist = h * 1.60
        render_view(out / f"diag_spruce_lod{lod_i}.png", (dist * 0.34, -dist * 0.94, h * 0.52), (0, 0, h * 0.47))
        print(f"RENDERED diag_spruce_lod{lod_i}", flush=True)

    # 3. Wind vertex-color diagnostic on 3 archetypes
    for tid in ("spruce_tall", "oak_broad", "pine_tall"):
        info = meta[tid]
        h = info["bounds"]["height_m"]
        w = max(info["bounds"]["width_m"], info["bounds"]["depth_m"])
        setup_studio(height_scale=h, show_scale_post=False)
        objs = import_tree(ASSETS / f"{tid}.glb", loc=(0, 0, 0), yaw_deg=22.0)
        apply_wind_debug_material(objs)
        span = max(h * 1.06, w * 1.25)
        dist = span * 1.52
        render_view(out / f"diag_wind_{tid}.png", (dist * 0.34, -dist * 0.94, h * 0.48 + dist * 0.09), (0, 0, h * 0.47))
        print(f"RENDERED diag_wind_{tid}", flush=True)


if __name__ == "__main__":
    main()
