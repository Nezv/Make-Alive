"""Pictures of the room props (S107), inside Blender (background, no window), from the exported .glb files: the gun
sheet's studio light (tools/P253_Weapons_WaveTwo/guns/render.py) made furniture sized, a grey sweep, and one camera for every picture.

    blender -b --factory-startup --python tools/P168_Props_WaveThree/props/pictures.py -- [--batch 3] [--out renders/props] [--close desk_open]

Writes <out>/<id>.png for the six pictures of one batch's sheet. --close <id> writes nearer looks (<id>_close_N.png) instead,
for checking the work."""
import importlib.util
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools" / "P253_Weapons_WaveTwo" / "guns"))
sys.path.insert(0, str(HERE))
import batches  # noqa: E402
_spec = importlib.util.spec_from_file_location("gun_render", ROOT / "tools" / "P253_Weapons_WaveTwo" / "guns" / "render.py")
studio = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(studio)

# batch -> the camera every picture of its sheet shares, and picture name -> (model, how far it is turned, degrees
# [, its own camera pitch])
BATCHES = {
    "1": {"size": (640, 800), "pitch": 13, "shots": {
        "cabinet_closed": ("cabinet_closed", 0.0), "shelf_full": ("shelf_full", 0.0), "armchair": ("armchair", 0.0),
        "cabinet_open": ("cabinet_open", 0.0), "shelf_empty": ("shelf_empty", 0.0),
        "armchair_back": ("armchair", 145.0)}},
    "2": {"size": (640, 560), "pitch": 25, "shots": {
        "drawers_closed": ("drawers_closed", 0.0), "desk_closed": ("desk_closed", 0.0),
        "office_chair": ("office_chair", 0.0), "drawers_open": ("drawers_open", 0.0),
        "desk_open": ("desk_open", 0.0), "office_chair_back": ("office_chair", 145.0)}},
    "3": {"size": (640, 480), "pitch": 20, "shots": {
        "sideboard_closed": ("sideboard_closed", 0.0), "sofa": ("sofa", 0.0), "coffee_table": ("coffee_table", 0.0),
        "sideboard_open": ("sideboard_open", 0.0), "sofa_back": ("sofa", 145.0),
        "coffee_table_high": ("coffee_table", 0.0, 50)}},
    "4": {"size": (640, 800), "pitch": 18, "shots": {
        "fridge_closed": ("fridge_closed", 0.0), "stove_closed": ("stove_closed", 0.0),
        "kitchen_base_closed": ("kitchen_base_closed", 0.0), "fridge_open": ("fridge_open", 0.0),
        "stove_open": ("stove_open", 0.0), "kitchen_base_open": ("kitchen_base_open", 0.0)}},
    "5": {"size": (640, 560), "pitch": 18, "shots": {
        "kitchen_wall_closed": ("kitchen_wall_closed", 0.0), "dining_table": ("dining_table", 0.0),
        "dining_chair": ("dining_chair", 0.0), "kitchen_wall_open": ("kitchen_wall_open", 0.0),
        "dining_table_high": ("dining_table", 0.0, 50), "dining_chair_back": ("dining_chair", 145.0)}},
    "6": {"size": (640, 640), "pitch": 22, "shots": {
        "bed": ("bed", 0.0), "wardrobe_closed": ("wardrobe_closed", 0.0),
        "nightstand_closed": ("nightstand_closed", 0.0), "bed_high": ("bed", 0.0, 45),
        "wardrobe_open": ("wardrobe_open", 0.0), "nightstand_open": ("nightstand_open", 0.0)}},
    "7": {"size": (640, 560), "pitch": 26, "shots": {
        "toilet": ("toilet", 0.0), "washbasin_closed": ("washbasin_closed", 0.0), "bathtub": ("bathtub", 0.0),
        "toilet_side": ("toilet", 90.0), "washbasin_open": ("washbasin_open", 0.0),
        "bathtub_high": ("bathtub", 0.0, 50)}},
    "8": {"size": (640, 720), "pitch": 18, "shots": {
        "floor_lamp": ("floor_lamp", 0.0), "tv": ("tv", 0.0),
        "cardboard_box_closed": ("cardboard_box_closed", 0.0), "floor_lamp_high": ("floor_lamp", 0.0, 45),
        "tv_back": ("tv", 145.0), "cardboard_box_open": ("cardboard_box_open", 0.0)}},
    "9": {"size": (640, 640), "pitch": 24, "shots": {
        "kitchen_sink_closed": ("kitchen_sink_closed", 0.0), "washing_machine_closed": ("washing_machine_closed", 0.0),
        "filing_cabinet_closed": ("filing_cabinet_closed", 0.0), "kitchen_sink_open": ("kitchen_sink_open", 0.0),
        "washing_machine_open": ("washing_machine_open", 0.0), "filing_cabinet_open": ("filing_cabinet_open", 0.0)}},
}
YAW, LENS = math.radians(27), 85.0
for _n in batches.MORE:
    BATCHES[str(_n)] = {"size": (640, 640), "pitch": 24, "shots": {
        s: (s[:-5], 145.0) if s.endswith("_back") else (s, 0.0) for row in batches.rows(_n) for s in row}}
SIZE, PITCH = BATCHES["3"]["size"], math.radians(BATCHES["3"]["pitch"])   # main() sets them for the batch asked
RIG = 2.5   # the gun studio is for things about 1 m long on a table; this is for 2 m of furniture

# nearer looks, for the maker: (yaw, pitch, aim (x, height, towards the front), distance)
CLOSE = {
    "cabinet_closed": [(20, 8, (0, 1.05, 0.2), 2.2), (35, 28, (0.2, 1.75, 0.1), 1.8)],
    "cabinet_open": [(12, 14, (0, 1.0, 0.1), 2.6), (-30, 20, (0.0, 1.1, 0.1), 2.0)],
    "shelf_full": [(10, 10, (0, 1.35, 0.1), 1.9), (-18, 22, (0, 0.55, 0.1), 1.9)],
    "shelf_empty": [(24, 20, (-0.1, 0.8, 0.0), 2.0)],
    "drawers_closed": [(22, 16, (0.1, 0.70, 0.22), 2.0)],
    "drawers_open": [(48, 32, (0.0, 0.65, 0.30), 2.4)],
    "desk_closed": [(14, 34, (0.0, 0.80, 0.0), 2.9)],
    "desk_open": [(40, 36, (0.2, 0.45, 0.35), 2.8)],
    "office_chair": [(30, 20, (0, 0.65, 0.0), 2.4), (68, 8, (0, 0.55, 0.0), 2.8)],
    "sideboard_closed": [(24, 18, (0.1, 0.50, 0.2), 1.9)],
    "sideboard_open": [(14, 28, (0.0, 0.45, 0.2), 2.9)],
    "sofa": [(30, 24, (0.35, 0.45, 0.1), 2.4), (8, 42, (0, 0.45, 0.0), 3.2)],
    "coffee_table": [(30, 18, (0.25, 0.25, 0.1), 1.7), (0, 62, (0, 0.40, 0.0), 2.3)],
    "armchair": [(30, 24, (0, 0.45, 0.1), 2.0), (80, 12, (0, 0.45, 0.0), 2.2), (5, 40, (0, 0.5, 0.0), 2.0)],
}


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"out": str(ROOT / "renders" / "props"), "close": None, "batch": "3"}
    for k, v in zip(a[::2], a[1::2]):
        out[k[2:]] = v
    return out


def load(pid, turn=0.0):
    """The model from its .glb into the scene, turned on the spot; `col` is not drawn."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ROOT / "assets" / "props" / f"{pid}.glb"))
    got = [o for o in bpy.data.objects if o not in before]
    for o in got:
        if o.name.split(".")[0] == "col":
            o.hide_render = True
    spin = Matrix.Rotation(math.radians(turn), 4, "Z")
    bpy.context.view_layer.update()
    for o in got:
        if o.parent is None:
            o.matrix_world = spin @ o.matrix_world
    bpy.context.view_layer.update()
    return got


def seen(objs):
    return [o for o in objs if o.type == "MESH" and not o.hide_render]


def corners(objs):
    return [o.matrix_world @ Vector(c) for o in seen(objs) for c in o.bound_box]


def sweep_backdrop():
    """Floor curving up into a wall behind, square to the camera: no horizon line."""
    radius, behind = 2.0, 4.2
    prof = [(14.0, 0.0), (0.0, 0.0)]
    prof += [(-radius * math.sin(a), radius * (1 - math.cos(a))) for a in
             [math.pi / 2 * i / 16 for i in range(1, 17)]]
    prof += [(-radius, 9.0)]
    away = Vector((math.sin(YAW), -math.cos(YAW), 0.0))     # towards the camera
    side = Vector((math.cos(YAW), math.sin(YAW), 0.0))
    verts, faces = [], []
    for d, z in prof:
        base = away * (d - (behind - radius))
        for s in (-12.0, 12.0):
            verts.append(base + side * s + Vector((0, 0, z - 0.001)))
    for i in range(len(prof) - 1):
        faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    me = bpy.data.meshes.new("sweep")
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    m = bpy.data.materials.new("backdrop")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.055, 0.055, 0.057, 1)
    b.inputs["Roughness"].default_value = 0.9
    me.materials.append(m)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("sweep", me))


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.eevee.taa_render_samples = 64
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = True
    studio.world()
    sweep_backdrop()
    # the gun studio's three lights and sun, turned so that "the camera's side" is the props' front
    c = Vector((0, 0, 0.9))

    def at(x, y, z):
        return c + Vector((y, -x, z)) * RIG

    key = studio.light("key", "AREA", at(0.5, 0.45, 0.9), 22 * RIG * RIG * 1.15, 0.5 * RIG, c)
    studio.light("rim", "AREA", at(-0.6, -0.7, 0.6), 18 * RIG * RIG * 0.8, 0.5 * RIG, c)
    fill = studio.light("fill", "AREA", at(1.0, -0.6, 0.2), 6 * RIG * RIG * 1.2, 1.2 * RIG, c)
    fill.data.specular_factor = 0.0
    sun = studio.light("sun", "SUN", c + Vector((0, 0, 3)), 0.6, target=c + Vector((0.15, 0.25, -1)))
    sun.data.angle = math.radians(6)
    del key


def camera(yaw, pitch, target, dist):
    d = bpy.data.cameras.new("cam")
    d.lens = LENS
    cam = bpy.data.objects.new("cam", d)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    # from the front (Blender -y), swung towards the prop's right by yaw, raised by pitch
    away = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    cam.location = Vector(target) + away * dist
    studio.look(cam, Vector(target))
    bpy.context.view_layer.update()
    return cam


def fit(points):
    """One camera that holds every point of every picture."""
    lo = Vector([min(p[i] for p in points) for i in range(3)])
    hi = Vector([max(p[i] for p in points) for i in range(3)])
    target = (lo + hi) / 2
    dist = 3.0
    margin = 0.035
    while True:
        cam = camera(YAW, PITCH, target, dist)
        uv = [world_to_camera_view(bpy.context.scene, cam, p) for p in points]
        us, vs = [p.x for p in uv], [p.y for p in uv]
        # slide the aim until the group sits in the middle, then step back until it fits
        du, dv = (min(us) + max(us)) / 2 - 0.5, (min(vs) + max(vs)) / 2 - 0.5
        if abs(du) > 0.004 or abs(dv) > 0.004:
            q = cam.matrix_world.to_quaternion()
            height = dist * cam.data.sensor_width / cam.data.lens      # the sensor fits the taller side
            target += q @ Vector((du * height * SIZE[0] / SIZE[1], dv * height, 0))
            bpy.data.objects.remove(cam)
            continue
        fits = max(us) - min(us) < 1 - 2 * margin and max(vs) - min(vs) < 1 - 2 * margin
        bpy.data.objects.remove(cam)
        if fits:
            return target, dist
        dist *= 1.02


def shoot(path, size):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    global SIZE, PITCH
    a = args()
    batch = BATCHES[a["batch"]]
    SIZE, PITCH = batch["size"], math.radians(batch["pitch"])
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    if a["close"]:
        for pid in a["close"].split(","):
            # a model with no looks written down gets two: from the front right, and from above on the other side
            for i, view in enumerate(CLOSE.get(pid) or [(30, 18), (-24, 45)]):
                scene()
                got = load(pid)
                if len(view) == 2:
                    pts = corners(got)
                    lo = Vector([min(p[k] for p in pts) for k in range(3)])
                    hi = Vector([max(p[k] for p in pts) for k in range(3)])
                    camera(math.radians(view[0]), math.radians(view[1]), (lo + hi) / 2, (hi - lo).length * 2.5)
                else:
                    yaw, pitch, (x, h, z), dist = view
                    camera(math.radians(yaw), math.radians(pitch), (x, -z, h), dist)
                shoot(out / f"{pid}_close_{i + 1}.png", (900, 900))
                print(f"rendered {pid}_close_{i + 1}", flush=True)
        return
    scene()
    points = []
    for pid, turn, *_ in batch["shots"].values():
        got = load(pid, turn)
        points += corners(got)
        for o in got:
            bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = SIZE
    target, dist = fit(points)
    for name, (pid, turn, *pitch) in batch["shots"].items():
        scene()
        load(pid, turn)
        camera(YAW, math.radians(pitch[0]) if pitch else PITCH, target, dist)
        shoot(out / f"{name}.png", SIZE)
        print(f"rendered {name}", flush=True)


if __name__ == "__main__":
    main()
