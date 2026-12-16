"""P202c's pictures from Unreal, in the Street map of the open editor (nothing saved):

    python tools/unreal/live.py run tools/P202_Vehicles_WaveOne/vehicles_unreal/shots_heavy.py

shots_vans.py's way (Simulate, MA.Time noon / night, a scene capture), for the heavy family and the whole fleet:
  * the nine (firetruck / bus / military_truck x intact / crashed / burned) parked along the street; three views by day
    and the same three by night -> _p202c_<day|night>_<n>.png
  * the fleet (the ten types), four views by day and by night -> _p202c_fleet_<day|night>_<n>.png:
      1 the ten intact types in two rows, from street level
      2 the blocked junction (the side street at z -40): a bus slewed across it, a fire engine nosed in, a sedan pile-up
      3 the same junction from the far side, at eye height
      4 the fleet row: 10 types x 3 states = 30 vehicles jammed in three lines, from a player's eye (1.7 m)
  * the frame cost of that row (with / without, scene captures read back) and its draw calls and triangles at the LODs
    the eye picks -> P202c_perf.json
tools/P202_Vehicles_WaveOne/vehicles/sheets_heavy.py makes the sheets. Every actor it makes is removed again before it ends."""
import json
import math
import os
import statistics
import time
import traceback
from pathlib import Path

import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).parent
OUT = ROOT / "work" / "gated" / "vehicles"
OUT.mkdir(parents=True, exist_ok=True)
MAP = "/Game/Maps/Street"
PKG = "/Game/Vehicles"
INST = "/Game/Authored/Environment/Vehicles/Instances"
W, H = 1280, 760
TAG = "P202c"
EXPOSURE = {"day": float(os.environ.get("DAY_EV", "1.6")), "night": float(os.environ.get("NIGHT_EV", "0.8"))}
TYPES = ["sedan", "taxi", "police", "pickup", "suv4x4", "van", "ambulance", "military_truck", "firetruck", "bus"]
STATES = ["intact", "crashed", "burned"]

# street metres: x across (road +-4, the fronts at +-7), y up, z along (6 .. -86, the side street at z -35.5 .. -44.5).
# (id, x, z, facing +1 = towards +z, yaw jitter, paint override)
CARS = [
    ("firetruck_intact", -2.65, -6.5, -1, 1.5, None),
    ("bus_crashed", 2.70, -10.0, 1, -2.5, None),
    ("military_truck_burned", -2.70, -18.5, -1, -4.0, None),
    ("military_truck_intact", 2.65, -23.0, 1, 2.0, None),
    ("bus_burned", -2.75, -29.0, -1, 2.0, None),
    ("firetruck_crashed", 2.60, -31.0, 1, 9.0, None),
    ("bus_intact", 2.70, -54.0, 1, 0.0, None),
    ("firetruck_burned", -2.70, -53.0, -1, -3.0, None),
    ("military_truck_crashed", -2.55, -66.0, -1, 12.0, None),
]
VIEWS = [
    ((5.4, 4.0, 3.5), (-0.8, 0.9, -14.0), 64.0),
    ((-4.6, 3.2, -11.5), (1.2, 0.9, -30.0), 64.0),
    ((4.6, 3.4, -40.0), (-1.0, 0.8, -58.0), 64.0),
]
# the fleet: two rows, fronts on one line (row 1 at z -8, row 2 at z -20), all facing +z
LINEUP = [("sedan_intact", -5.2, -8.0), ("taxi_intact", -2.6, -8.0), ("police_intact", 0.0, -8.0),
          ("pickup_intact", 2.6, -8.0), ("suv4x4_intact", 5.2, -8.0),
          ("van_intact", -5.4, -19.0), ("ambulance_intact", -2.7, -19.0), ("military_truck_intact", 0.0, -19.0),
          ("firetruck_intact", 2.75, -19.0), ("bus_intact", 5.5, -19.0)]
# the blocked junction: (id, x, z, yaw offset from facing -z (degrees), paint)
JUNCTION = [
    ("bus_crashed", 0.4, -40.5, 72.0, None),
    ("firetruck_intact", -2.4, -29.0, -14.0, None),
    ("sedan_crashed", 2.3, -33.5, 28.0, None),
    ("sedan_burned", 0.9, -30.0, -38.0, "Grey"),
    ("police_crashed", 3.1, -27.0, 12.0, None),
    ("taxi_crashed", 1.6, -24.0, -8.0, None),
    ("sedan_crashed", -0.6, -46.5, 160.0, "DullOlive"),
    ("pickup_burned", 2.6, -49.5, 175.0, None),
]
FLEET_VIEWS = [
    ((-3.6, 2.4, 5.0), (1.0, 1.4, -18.0), 62.0),
    ((-0.6, 1.7, -14.0), (0.6, 1.2, -38.0), 64.0),
    ((-1.8, 1.7, -62.0), (0.6, 1.4, -40.0), 64.0),
    ((1.4, 1.7, 9.0), (0.0, 1.0, -40.0), 90.0),
]
ROW_LINES = [-3.0, 0.0, 3.0]
ROW_FRONT = 3.0
ROW_GAP = 0.9
PERF_VIEW = FLEET_VIEWS[3]

actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ues = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
made = []
info = {}


def street(p):
    x, y, z = p
    return ue.Vector(x * 100.0, z * 100.0, y * 100.0)


def look_rot(eye, at):
    d = [at[i] - eye[i] for i in range(3)]
    dx, dy, dz = d[0], d[2], d[1]
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return ue.Rotator(roll=0.0, pitch=pitch, yaw=yaw)


def front_sign():
    """+1 if the imported meshes' fronts look along their +Y: the ambulance is longer behind its origin than before it."""
    b = ue.load_asset(f"{PKG}/ambulance_intact").get_bounding_box()
    return 1 if (b.min.y + b.max.y) < 0 else -1


def yaw_for(facing, jitter):
    s = info["front"]
    want = 90.0 if facing > 0 else -90.0
    return want - (90.0 if s > 0 else -90.0) + jitter


def extent(mesh):
    """(metres in front of the origin, metres behind it)."""
    b = mesh.get_bounding_box()
    if info["front"] > 0:
        return b.max.y / 100.0, -b.min.y / 100.0
    return -b.min.y / 100.0, b.max.y / 100.0


def spawn(vid, x, z, yaw, tags, paint=None, hidden=False):
    mesh = ue.load_asset(f"{PKG}/{vid}")
    if mesh is None:
        raise RuntimeError(f"no {PKG}/{vid}: run import_vehicles.py for its family first")
    a = actors.spawn_actor_from_object(mesh, street((x, 0.0, z)), ue.Rotator(0.0, 0.0, yaw))
    a.tags = [TAG] + tags
    if paint:
        mi = ue.load_asset(f"{INST}/MI_VehiclePaint_{paint}" + ("_Burned" if vid.endswith("burned") else ""))
        for i in (0, 1):
            a.static_mesh_component.set_material(i, mi)
    if hidden:
        a.set_actor_hidden_in_game(True)
    made.append(a)
    return a


def row_layout():
    """10 types x 3 states in three lines along the street, nose to tail, each line every type once and every state
    about a third of the time; -> [(vid, x, z_origin)]."""
    out = []
    for k, x in enumerate(ROW_LINES):
        order = TYPES[k * 3:] + TYPES[:k * 3]
        z = ROW_FRONT
        for i, t in enumerate(order):
            vid = f"{t}_{STATES[(i + k) % 3]}"
            front, back = extent(ue.load_asset(f"{PKG}/{vid}"))
            out.append((vid, x + (0.15 if i % 2 else -0.15), z - front))
            z -= front + back + ROW_GAP
    return out


def place():
    info["front"] = front_sign()
    for vid, x, z, facing, jit, paint in CARS:
        spawn(vid, x, z, yaw_for(facing, jit), [f"{TAG}_car"], paint)
    for vid, x, zf in LINEUP:
        front, _ = extent(ue.load_asset(f"{PKG}/{vid}"))
        spawn(vid, x, zf - front, yaw_for(1, 0.0), [f"{TAG}_lineup"], paint="Grey" if vid == "sedan_intact" else None,
              hidden=True)
    for vid, x, z, yaw, paint in JUNCTION:
        spawn(vid, x, z, yaw_for(-1, yaw), [f"{TAG}_junction"], paint, hidden=True)
    info["row"] = row_layout()
    for i, (vid, x, z) in enumerate(info["row"]):
        spawn(vid, x, z, yaw_for(1, (i % 3 - 1) * 3.0), [f"{TAG}_row"], hidden=True)
    cam = actors.spawn_actor_from_class(ue.SceneCapture2D, street(VIEWS[0][0]))
    cam.tags = [TAG, f"{TAG}_cam"]
    made.append(cam)


def tagged(world, tag):
    return list(ue.GameplayStatics.get_all_actors_with_tag(world, tag))


def show(world, tag, on):
    for a in tagged(world, tag):
        a.set_actor_hidden_in_game(not on)


def run():
    if ues.get_editor_world().get_path_name().split(".")[0] != MAP:
        ue.EditorLoadingAndSavingUtils.load_map(MAP)
        for _ in range(60):
            yield
    for a in actors.get_all_level_actors():
        if TAG in [str(t) for t in a.tags]:
            actors.destroy_actor(a)
    place()
    level.editor_play_simulate()
    ue.SystemLibrary.execute_console_command(None, "r.TextureStreaming 0")
    for _ in range(30):
        yield
    world = ues.get_game_world()
    if world is None:
        raise RuntimeError("Simulate did not start")
    cam = tagged(world, f"{TAG}_cam")[0]
    for pawn in ue.GameplayStatics.get_all_actors_of_class(world, ue.Pawn):   # the player and the street's zombies
        pawn.set_actor_hidden_in_game(True)
    comp = cam.get_component_by_class(ue.SceneCaptureComponent2D)
    comp.set_editor_property("capture_every_frame", False)
    comp.set_editor_property("capture_on_movement", False)
    comp.set_editor_property("capture_source", ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    comp.set_editor_property("always_persist_rendering_state", True)
    rt = ue.RenderingLibrary.create_render_target2d(world, W, H, ue.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    comp.set_editor_property("texture_target", rt)

    def aim(view):
        eye, at, fov = view
        cam.set_actor_location_and_rotation(street(eye), look_rot(eye, at), False, False)
        comp.set_editor_property("fov_angle", fov)

    def expose(bias):
        pp = comp.get_editor_property("post_process_settings")
        pp.set_editor_property("override_auto_exposure_bias", True)
        pp.set_editor_property("auto_exposure_bias", bias)
        for k, v in (("auto_exposure_speed_up", 40.0), ("auto_exposure_speed_down", 40.0)):
            pp.set_editor_property("override_" + k, True)
            pp.set_editor_property(k, v)
        comp.set_editor_property("post_process_settings", pp)
        comp.set_editor_property("post_process_blend_weight", 1.0)

    def shoot(name):
        for a in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor):   # survivors and zombies spawned since
            if a.get_component_by_class(ue.SkeletalMeshComponent):
                a.set_actor_hidden_in_game(True)
        for _ in range(60):
            comp.capture_scene()
            yield
        ue.RenderingLibrary.export_render_target(world, rt, str(OUT), name)
        yield

    for _ in range(400):
        yield
    log = {}
    scenes = [("lineup", f"{TAG}_lineup"), ("junction", f"{TAG}_junction"), ("junction", f"{TAG}_junction"),
              ("row", f"{TAG}_row")]
    for when, cmd, bias in (("day", "MA.Time noon 0", EXPOSURE["day"]), ("night", "MA.Time night 0", EXPOSURE["night"])):
        ue.SystemLibrary.execute_console_command(world, cmd)
        expose(bias)
        for _ in range(150):
            yield
        show(world, f"{TAG}_car", True)
        for n, view in enumerate(VIEWS, 1):
            aim(view)
            yield from shoot(f"_p202c_{when}_{n}.png")
            log[f"{when}_{n}"] = view
        show(world, f"{TAG}_car", False)
        for n, ((name, tag), view) in enumerate(zip(scenes, FLEET_VIEWS), 1):
            show(world, tag, True)
            aim(view)
            yield from shoot(f"_p202c_fleet_{when}_{n}.png")
            show(world, tag, False)
            log[f"fleet_{when}_{n}"] = [name, view]
    # frame cost of the row, by day
    ue.SystemLibrary.execute_console_command(world, "MA.Time noon 0")
    expose(EXPOSURE["day"])
    for _ in range(90):
        yield
    row = tagged(world, f"{TAG}_row")
    aim(PERF_VIEW)

    def block():
        start = time.perf_counter()
        for _ in range(4):
            comp.capture_scene()
        ue.RenderingLibrary.read_render_target_pixel(world, rt, W // 2, H // 2)
        return (time.perf_counter() - start) * 250.0

    times = {"without": [], "with": []}
    for rnd in range(6):
        for key in ("without", "with"):
            for a in row:
                a.set_actor_hidden_in_game(key == "without")
            for _ in range(8):
                block()
                yield
            for _ in range(9):
                times[key].append(block())
                yield
        if rnd == 5:
            ue.RenderingLibrary.export_render_target(world, rt, str(OUT), "P202c_perf_row.png")
    sizes = [1.0, 0.25, 0.08]
    proj = 1.0 / math.tan(math.radians(PERF_VIEW[2]) / 2.0)
    eye = street(PERF_VIEW[0])
    lods, draws, tris, per = [0, 0, 0], 0, 0, []
    for a in row:
        mesh = a.static_mesh_component.static_mesh
        vid = mesh.get_name()
        radius = mesh.get_bounds().sphere_radius
        d = (a.get_actor_location() - eye).length()
        s = radius * proj / max(d, 1.0)
        lod = 0 if s >= sizes[1] else 1 if s >= sizes[2] else 2
        lods[lod] += 1
        dc, tc = mesh.get_num_sections(lod), mesh.get_num_triangles(lod)
        draws += dc
        tris += tc
        per.append({"id": vid, "distance_m": round(d / 100.0, 1), "screen": round(s, 3), "lod": lod, "draws": dc, "tris": tc})
    med = {k: statistics.median(v) for k, v in times.items()}
    perf = {"capture_ms_median": med, "row_cost_ms": round(med["with"] - med["without"], 3),
            "samples": {k: [round(t, 3) for t in v] for k, v in times.items()},
            "row_lods": lods, "row_draw_calls": draws, "row_triangles": tris, "screen_sizes": sizes,
            "vehicles": per, "front_sign": info["front"], "views": log,
            "targets": {"gpu_ms": 1.0, "draw_calls": 400},
            "method": "30 vehicles (10 types x 3 states) in three lines from a 1.7 m eye; 4 scene captures per block, "
                      "read back, 54 blocks each way, median; draws = mesh sections at the LOD the eye picks (base pass)"}
    (OUT / "P202c_perf.json").write_text(json.dumps(perf, indent=1), encoding="utf-8")
    ue.log(f"[vehicles] fleet row of 30: {perf['row_cost_ms']} ms per frame (capture {med}), LODs {lods}, {draws} draws, {tris} tris")


def finish(error=None):
    try:
        ue.SystemLibrary.execute_console_command(None, "r.TextureStreaming 1")
    except Exception:
        pass
    try:
        if level.is_in_play_in_editor():
            level.editor_request_end_play()
    except Exception:
        pass
    wait = {"n": 0}

    def later(dt):
        wait["n"] += 1
        if level.is_in_play_in_editor() and wait["n"] < 600:
            return
        ue.unregister_slate_post_tick_callback(wait["h"])
        for a in made:
            try:
                actors.destroy_actor(a)
            except Exception:
                pass
        done(error) if error else done()
    wait["h"] = ue.register_slate_post_tick_callback(later)


done = LIVE.defer()
gen = run()


def tick(dt):
    try:
        next(gen)
        return
    except StopIteration:
        error = None
    except Exception:
        error = traceback.format_exc()
    ue.unregister_slate_post_tick_callback(handle)
    finish(error)


handle = ue.register_slate_post_tick_callback(tick)
