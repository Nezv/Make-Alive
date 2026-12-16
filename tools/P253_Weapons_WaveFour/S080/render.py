"""Pictures of the melee weapons (S080), inside Blender (background, no window):

    python tools/night/turn.py -- <blender> -b --factory-startup --python tools/P253_Weapons_WaveFour/S080/render.py --
        [--only crowbar] [--turn] [--no-stills]

Writes into models/night/S080/renders/: lineup.png (all five at one scale from the right side) with
lineup.json (where each anchor falls in it), <name>.png (three-quarter close-up) and, with --turn,
turn_00.png.. (all five standing, each turning on its own axis). tools/P253_Weapons_WaveFour/S080/sheet.py lays them out."""
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402
import kit  # noqa: E402
import models  # noqa: E402

OUT = build.OUT / "renders"
FRAMES = 36


def scene_setup(samples):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.eevee.taa_render_samples = samples
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = True
    # a studio dome, light above and darker below, so steel shows a gradient; the camera sees flat grey
    w = bpy.data.worlds.new("studio")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mapr = nt.nodes.new("ShaderNodeMapRange")
    mapr.inputs["From Min"].default_value = -1.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = (0.08, 0.08, 0.09, 1)
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = (0.9, 0.92, 0.96, 1)
    dome = nt.nodes.new("ShaderNodeBackground")
    dome.inputs["Strength"].default_value = 0.75
    flat = nt.nodes.new("ShaderNodeBackground")
    flat.inputs["Color"].default_value = (0.16, 0.165, 0.175, 1)
    path = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs[2], mapr.inputs["Value"])
    nt.links.new(mapr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], dome.inputs["Color"])
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(dome.outputs[0], mix.inputs[1])
    nt.links.new(flat.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    for name, rot, energy in (("key", (50, 0, 55), 2.4), ("rim", (60, 0, -130), 1.6), ("side", (20, 80, 0), 0.7)):
        d = bpy.data.lights.new(name, "SUN")
        d.energy = energy
        d.angle = math.radians(12)
        o = bpy.data.objects.new(name, d)
        o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)


def camera(at, target, width, height, ortho=None, lens=100):
    sc = bpy.context.scene
    d = bpy.data.cameras.new("cam")
    if ortho:
        d.type = "ORTHO"
        d.ortho_scale = ortho
    else:
        d.lens = lens
    cam = bpy.data.objects.new("cam", d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = at
    cam.rotation_euler = (target - at).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x = width
    sc.render.resolution_y = height
    bpy.context.view_layer.update()
    return cam


def render(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def weapons(only=None):
    """All weapons into one fresh scene: [(weapon, [objects])]."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    made = []
    for name, builder in zip(models.NAMES, models.BUILDERS):
        if only and name != only:
            continue
        w = builder()
        objs = kit.build(w, bpy.context.scene.collection)
        # names are taken once per scene: keep them apart
        for o in objs:
            o.name = f"{name}.{o.name}"
        for m in objs[0].data.materials:
            m.name = f"{name}.{m.name}"
        made.append((w, objs))
    return made


def corners(ob):
    return [ob.matrix_world @ v.co for v in ob.data.vertices]


def lineup():
    """Side by side from the right, one above the other, all at one scale, the grips on one line."""
    made = weapons()
    scene_setup(48)
    # game -z (forwards) is Blender +y: picture right. Rows downwards in Blender z.
    rows = {"kitchen_knife": 0.0, "machete": -0.130, "baseball_bat": -0.255, "fire_axe": -0.465,
            "crowbar": -0.715}
    for w, objs in made:
        for o in objs:
            o.location = o.location + Vector((0, 0, rows[w.name]))
    width, height, scale = 960, 960, 1.143  # 840 pixels a metre, the right 200 pixels left for names
    centre = Vector((0, 0.439, -0.385))
    cam = camera(centre + Vector((4, 0, 0)), centre, width, height, ortho=scale)
    sc = bpy.context.scene
    marks = {}
    for w, objs in made:
        marks[w.name] = {}
        for o in objs[1:]:
            p = world_to_camera_view(sc, cam, o.matrix_world.translation)
            marks[w.name][o.name.split(".")[1]] = [round(p.x * width, 1), round((1 - p.y) * height, 1)]
    render(OUT / "lineup.png")
    (OUT / "lineup.json").write_text(json.dumps(marks, indent=1), encoding="utf-8")


# per weapon: yaw from the right side towards the point, pitch up, the camera's roll
VIEWS = {"kitchen_knife": (28, 20), "machete": (30, 18), "baseball_bat": (34, 24), "fire_axe": (24, 16),
         "crowbar": (24, 20)}


def close(name):
    made = weapons(name)
    scene_setup(64)
    body = made[0][1][0]
    pts = corners(body)
    c = Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])
    yaw, pitch = (math.radians(a) for a in VIEWS[name])
    away = Vector((math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)))
    lens, width, height = 100, 960, 540
    cam = camera(c + away * 5, c, width, height, lens=lens)
    # fit: slide along the view until the widest point sits just inside the frame
    q = cam.rotation_euler.to_matrix()
    right, up, back = q.col[0], q.col[1], q.col[2]
    tx = 36 / 2 / lens
    ty = tx * height / width
    for _ in range(3):
        xs = [(p - c).dot(right) for p in pts]
        ys = [(p - c).dot(up) for p in pts]
        c = c + right * ((max(xs) + min(xs)) / 2) + up * ((max(ys) + min(ys)) / 2)
        dist = max(max(abs((p - c).dot(right)) / tx, abs((p - c).dot(up)) / ty) + (p - c).dot(back) for p in pts)
        cam.location = c + back * dist * 1.08
    render(OUT / f"{name}.png")


def ends():
    """The five striking ends side by side, points level, each turned a little to show its face."""
    made = weapons()
    scene_setup(64)
    stand = Matrix.Rotation(math.radians(90), 4, "X")
    place = {"kitchen_knife": (0.00, 25), "machete": (0.095, 25), "baseball_bat": (0.20, 25),
             "fire_axe": (0.39, 20), "crowbar": (0.57, 40)}
    for w, objs in made:
        body = objs[0]
        pts = [stand @ p for p in corners(body)]
        mid = Vector(((min(p.x for p in pts) + max(p.x for p in pts)) / 2,
                      (min(p.y for p in pts) + max(p.y for p in pts)) / 2, 0))
        along, yaw = place[w.name]
        ready = Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Translation(-mid) @ stand
        top = max((ready @ p).z for p in corners(body))
        body.matrix_world = Matrix.Translation((0, along, -top)) @ ready
    centre = Vector((0, 0.295, -0.165))
    camera(centre + Vector((4, 0, 1.1)), centre, 960, 540, ortho=0.72)
    render(OUT / "ends.png")


def turn():
    """All five standing point up, side by side, each turning about its own long axis."""
    made = weapons()
    scene_setup(24)
    gap = {"kitchen_knife": 0.00, "machete": 0.15, "baseball_bat": 0.30, "fire_axe": 0.54, "crowbar": 0.79}
    stand = Matrix.Rotation(math.radians(90), 4, "X")  # forwards (+y) up
    spin = []
    for w, objs in made:
        body = objs[0]
        pts = [stand @ p for p in corners(body)]
        low = min(p.z for p in pts)
        mid = Vector(((min(p.x for p in pts) + max(p.x for p in pts)) / 2,
                      (min(p.y for p in pts) + max(p.y for p in pts)) / 2, 0))
        spin.append((body, Matrix.Translation((0, gap[w.name], -low)), Matrix.Translation(-mid) @ stand))
        for o in objs[1:]:
            o.hide_render = True
    centre = Vector((0, 0.40, 0.43))
    camera(centre + Vector((4, 0, 0.55)), centre, 960, 840, ortho=1.08)
    for f in range(FRAMES):
        turned = Matrix.Rotation(2 * math.pi * f / FRAMES, 4, "Z")
        for body, place, ready in spin:
            body.matrix_world = place @ turned @ ready
        render(OUT / f"turn_{f:02d}.png")


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = a[a.index("--only") + 1] if "--only" in a else None
    OUT.mkdir(parents=True, exist_ok=True)
    if "--no-stills" not in a:
        if not only:
            lineup()
        for name in models.NAMES:
            if not only or name == only:
                close(name)
        if not only:
            ends()
    if "--turn" in a:
        turn()


if __name__ == "__main__":
    main()
