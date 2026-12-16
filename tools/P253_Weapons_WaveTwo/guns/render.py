"""Pictures of the nine guns (S026), inside Blender (background, no window): each gun from its left side and
three-quarter front, the same studio light for all, a grey backdrop like Nez's reference.

    blender -b --factory-startup --python tools/P253_Weapons_WaveTwo/guns/render.py -- [--only p19] [--out renders/guns] [--size 1280]

Writes <out>/<name>_side.png and <name>_34.png. tools/P253_Weapons_WaveTwo/guns/sheet.py lays them out beside the reference."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402
import models  # noqa: E402

ROOT = HERE.parents[2]


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"only": None, "out": str(ROOT / "renders" / "guns"), "size": 1280}
    i = 0
    while i < len(a):
        k = a[i]
        if k == "--only":
            out["only"] = a[i + 1].split(",")
        elif k == "--out":
            out["out"] = a[i + 1]
        elif k == "--size":
            out["size"] = int(a[i + 1])
        i += 2
    return out


def world():
    w = bpy.data.worlds.new("studio")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    # a soft studio dome: light above, darker below, so metal shows a gradient like a sky does
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.03, 0.03, 0.033, 1)
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = (0.75, 0.76, 0.8, 1)
    mapr = nt.nodes.new("ShaderNodeMapRange")
    mapr.inputs["From Min"].default_value = -1.0
    mapr.inputs["From Max"].default_value = 1.0
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs[2], mapr.inputs["Value"])
    nt.links.new(mapr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.45
    nt.links.new(bg.outputs[0], out.inputs["Surface"])


def backdrop(z):
    """A grey sweep under and behind the gun (the reference's look)."""
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, z))
    fl = bpy.context.object
    m = bpy.data.materials.new("backdrop")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.05, 0.05, 0.052, 1)
    b.inputs["Roughness"].default_value = 0.85
    fl.data.materials.append(m)


def light(name, kind, loc, energy, size=1.0, target=(0, 0, 0)):
    d = bpy.data.lights.new(name, kind)
    d.energy = energy
    if kind == "AREA":
        d.size = size
    o = bpy.data.objects.new(name, d)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    look(o, Vector(target))
    return o


def look(o, target):
    d = target - o.location
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def bounds(objs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for o in objs:
        if o.type != "MESH":
            continue
        for v in o.data.vertices:
            p = o.matrix_world @ v.co
            lo = Vector(map(min, lo, p))
            hi = Vector(map(max, hi, p))
    return lo, hi


def shoot(objs, path, yaw, pitch, size):
    lo, hi = bounds(objs)
    c = (lo + hi) / 2
    span = max(hi.y - lo.y, (hi.z - lo.z) * 16 / 9)
    cam_d = bpy.data.cameras.new("cam")
    cam_d.lens = 85
    cam = bpy.data.objects.new("cam", cam_d)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    fov = 2 * math.atan(cam_d.sensor_width / 2 / cam_d.lens)
    dist = span * 0.56 / math.tan(fov / 2) + (hi.x - lo.x)
    # from the gun's right (+x; Blender's +y is the game's -z, the muzzle), turned towards the muzzle by yaw,
    # raised by pitch: the barrel points right in the picture, as in the reference
    dirv = Vector((math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)))
    cam.location = c + dirv * dist
    look(cam, c)
    sc = bpy.context.scene
    sc.render.resolution_x = size
    sc.render.resolution_y = size * 9 // 16
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)


def main():
    a = args()
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    for name, builder in zip(models.NAMES, models.BUILDERS):
        if a["only"] and name not in a["only"]:
            continue
        g, objs = build.build_one(builder)
        sc = bpy.context.scene
        sc.render.engine = "BLENDER_EEVEE"
        sc.render.film_transparent = False
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
        sc.eevee.taa_render_samples = 64
        if hasattr(sc.eevee, "use_raytracing"):
            sc.eevee.use_raytracing = True
        world()
        lo, hi = bounds(objs)
        backdrop(lo.z - 0.002)
        c = (lo + hi) / 2
        light("key", "AREA", c + Vector((0.5, 0.9, 1.3)), 22, 0.5, c)
        light("rim", "AREA", c + Vector((-0.6, -0.7, 0.6)), 18, 0.5, c)
        # the fill lifts the shadows only: a big soft light mirrored in every flat steel face would turn them silver
        light("fill", "AREA", c + Vector((1.0, -0.6, 0.2)), 6, 1.2, c).data.specular_factor = 0.0
        sun = light("sun", "SUN", c + Vector((0, 0, 2)), 0.6, target=c + Vector((-0.25, 0.15, -1)))
        sun.data.angle = math.radians(4)
        shoot(objs, out / f"{name}_side.png", 0.0, math.radians(4), a["size"])
        shoot(objs, out / f"{name}_34.png", math.radians(38), math.radians(16), a["size"])
        print(f"rendered {name}", flush=True)


if __name__ == "__main__":
    main()
