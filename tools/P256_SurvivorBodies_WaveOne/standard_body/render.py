"""Pictures of the body, in Blender without a window: from the references' fitted cameras, all round,
close up, and with the triangles drawn. Transparent background (sheet.py lays them out).

    blender -b --factory-startup --python tools/P256_SurvivorBodies_WaveOne/standard_body/render.py -- --mesh <.npz|.glb> --out <dir>
                                                                           [--only front,side] [--samples 32]
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
GREY = (0.31, 0.31, 0.33, 1.0)


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"mesh": "", "out": "", "only": "", "samples": "32", "scale": "4"}
    for i in range(0, len(a), 2):
        out[a[i].lstrip("-")] = a[i + 1]
    return out


def load(path):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    if path.endswith(".npz"):
        d = np.load(path)
        me = bpy.data.meshes.new("body")
        me.from_pydata(d["verts"].tolist(), [], d["tris"].tolist())
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        me.set_sharp_from_angle(angle=math.radians(float(d["sharp"]) if "sharp" in d else 31.0))
        o = bpy.data.objects.new("body", me)
        bpy.context.scene.collection.objects.link(o)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
        o = next(x for x in bpy.context.scene.objects if x.type == "MESH")
    o.data.materials.clear()
    o.data.materials.append(material("clay", GREY, 0.46))
    return o


def material(name, colour, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = colour
    b.inputs["Roughness"].default_value = rough
    return m


def setup(samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            break
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.15, 0.17, 0.22, 1.0)
    bg.inputs["Strength"].default_value = 0.40
    sc.world = w


def lights(yaw):
    """Fixed to the camera, as in the references: a key from the upper right, a rim from behind on the
    left, a weak one from behind on the right."""
    for o in [o for o in bpy.context.scene.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    right = Vector((math.cos(yaw), math.sin(yaw), 0))
    forward = Vector((-math.sin(yaw), math.cos(yaw), 0))
    up = Vector((0, 0, 1))
    for name, r, u, f, power, angle in (("key", 0.62, 0.70, -0.36, 2.7, 25), ("fill", -0.75, 0.05, -0.66, 0.16, 60),
                                        ("rim", -0.80, 0.22, 0.55, 3.8, 6), ("rim2", 0.82, 0.18, 0.54, 0.9, 15)):
        lamp = bpy.data.lights.new(name, "SUN")
        lamp.energy = power
        lamp.angle = math.radians(angle)
        o = bpy.data.objects.new(name, lamp)
        bpy.context.scene.collection.objects.link(o)
        toward = (right * r + up * u + forward * f).normalized()
        o.rotation_euler = toward.to_track_quat("Z", "Y").to_euler()


def camera(cam, scale, path, lit=True):
    """A pinhole camera in the references' pixels (measure.py), rendered `scale` times their size."""
    sc = bpy.context.scene
    w, h = int(cam["size"][0] * scale), int(cam["size"][1] * scale)
    data = bpy.data.cameras.new("c")
    data.sensor_width = 36.0
    m = max(w, h)
    data.lens = cam["focal"] * scale / m * data.sensor_width
    data.shift_x = -(cam["cx"] * scale - w / 2) / m
    data.shift_y = (cam["cy"] * scale - h / 2) / m
    o = bpy.data.objects.new("c", data)
    sc.collection.objects.link(o)
    yaw = cam["yaw"]
    o.location = (cam["distance"] * math.sin(yaw), -cam["distance"] * math.cos(yaw), cam["height"])
    o.rotation_euler = (math.pi / 2, 0, yaw)
    sc.camera = o
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    if lit:
        lights(yaw)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(o)
    print("rendered", os.path.basename(path), flush=True)


def look(yaw, centre, height_m, size):
    """A long-lens camera on the point `centre`, the frame `height_m` tall."""
    w, h = size
    dist = 7.0
    focal = h / height_m * dist
    cx, cy, cz = centre
    # the camera's own axis passes through `centre`: shift the picture sideways for a point off the middle
    side = cx * math.cos(yaw) + cy * math.sin(yaw)
    depth = dist - (cx * math.sin(yaw) - cy * math.cos(yaw))
    focal = h / height_m * depth
    return {"yaw": yaw, "distance": dist, "focal": focal, "cx": w / 2 - focal * side / depth, "cy": h / 2,
            "height": cz, "size": size}


def form_views(refs, out, only):
    """The shapes without lights or cast shadows: Blender's studio clay, lit from the eye, so every
    form reads the same from any side."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    shading = sc.display.shading
    shading.light = "MATCAP"
    shading.studio_light = "basic_side.exr"
    shading.color_type = "SINGLE"
    shading.single_color = (0.72, 0.72, 0.74)
    shading.show_cavity = True
    shading.cavity_type = "WORLD"
    shading.cavity_ridge_factor = 0.4
    shading.cavity_valley_factor = 0.6
    sc.display.render_aa = "8"
    views = {"form_ref_front": (refs["cameras"]["front"], 4), "form_ref_diagonal": (refs["cameras"]["diagonal"], 3)}
    for name, yaw in (("front", 0), ("34", 40), ("side", 90), ("back34", 140), ("back", 180)):
        views["form_" + name] = (look(math.radians(yaw), (0, 0, 0.83), 1.72, (520, 1180)), 1)
    for name, yaw, centre, tall in (("torso", 0, (0, -0.02, 1.20), 0.70), ("torso34", 40, (0, -0.02, 1.20), 0.70),
                                    ("torso_side", 90, (0, 0, 1.18), 0.74), ("hips_back", 180, (0, 0.03, 0.96), 0.50),
                                    ("hips_back34", 145, (0, 0.03, 0.96), 0.50), ("hips_front", 15, (0, -0.03, 0.98), 0.46)):
        views["form_" + name] = (look(math.radians(yaw), centre, tall, (760, 860)), 1)
    for name, (cam, scale) in views.items():
        if not only or any(name.startswith(p) for p in only):
            camera(cam, scale, os.path.join(out, name + ".png"), lit=False)


def wires(obj, thickness):
    copy = obj.copy()
    copy.data = obj.data.copy()
    bpy.context.scene.collection.objects.link(copy)
    mod = copy.modifiers.new("wire", "WIREFRAME")
    mod.thickness = thickness
    mod.use_replace = True
    mod.use_even_offset = False
    copy.data.materials.clear()
    copy.data.materials.append(material("line", (0.012, 0.014, 0.018, 1.0), 1.0))
    return copy


def main():
    a = args()
    out = os.path.abspath(a["out"])     # Blender reads a relative render path from the drive's root
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(HERE, "refs.json")) as f:
        refs = json.load(f)
    obj = load(os.path.abspath(a["mesh"]))
    setup(int(a["samples"]))
    only = [x for x in a["only"].split(",") if x]
    if only and all(x.startswith("form") for x in only):
        form_views(refs, out, only)
        return
    views = {}
    for name, scale in (("front", 4), ("diagonal", 3), ("side", 1)):
        views["ref_" + name] = (refs["cameras"][name], scale)
    for name, yaw in (("round_front", 0), ("round_34", 40), ("round_side", 90), ("round_back34", 140),
                      ("round_back", 180)):
        views[name] = (look(math.radians(yaw), (0, 0, 0.83), 1.72, (520, 1180)), 1)
    views["close_torso"] = (look(math.radians(18), (0, -0.02, 1.25), 0.66, (800, 900)), 1)
    views["close_back"] = (look(math.radians(162), (0, 0.02, 1.25), 0.66, (800, 900)), 1)
    views["close_hand"] = (look(math.radians(38), (0.26, -0.04, 0.87), 0.20, (600, 640)), 1)
    views["close_hand_front"] = (look(math.radians(-8), (0.26, -0.04, 0.87), 0.20, (600, 640)), 1)
    views["close_foot"] = (look(math.radians(48), (0.13, -0.05, 0.08), 0.28, (600, 440)), 1)
    views["close_legs"] = (look(math.radians(24), (0.05, 0, 0.50), 0.98, (600, 900)), 1)
    for name, (cam, scale) in views.items():
        if not only or any(name.startswith(p) for p in only):
            camera(cam, scale, os.path.join(out, name + ".png"))
    if not only or "wire" in only:
        copy = wires(obj, 0.0007)
        camera(look(math.radians(30), (0, 0, 0.83), 1.72, (700, 1560)), 1, os.path.join(out, "wire.png"))
        camera(look(math.radians(25), (0.05, -0.02, 1.24), 0.62, (800, 900)), 1, os.path.join(out, "wire_torso.png"))
        bpy.data.objects.remove(copy)
    if not only:
        form_views(refs, out, only)


if __name__ == "__main__":
    main()
