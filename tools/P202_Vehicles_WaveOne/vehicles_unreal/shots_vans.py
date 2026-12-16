"""P202b's pictures from Unreal, in the Street map of the open editor (nothing saved):

    python tools/unreal/live.py run tools/P202_Vehicles_WaveOne/vehicles_unreal/shots_vans.py

shots.py's way (Simulate, MA.Time noon / night, a scene capture), for the vans family:
  * the twelve (van / ambulance / suv4x4 / pickup x intact / crashed / burned) along the street, three clusters of four,
    each cluster one of every type; three views by day and the same three by night -> _p202b_<day|night>_<n>.png
  * studio: each intact model alone in the street's middle, seen as references 5 and 7 are (front left, from above)
    -> _p202b_studio_<model>.png
  * the fleet: sedan, pickup, 4x4, van and ambulance side by side, their fronts on one line -> _p202b_fleet.png
  * the frame cost of 30 vans side by side (as P202a's 30 sedans) -> P202b_perf.json, P202b_perf_row.png
tools/P202_Vehicles_WaveOne/vehicles/sheets_vans.py makes the sheets. Every actor it makes is removed again before it ends."""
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
TAG = "P202b"
EXPOSURE = {"day": float(os.environ.get("DAY_EV", "1.6")), "night": float(os.environ.get("NIGHT_EV", "0.8"))}

# street metres: x across (road +-4), y up, z along (the street runs to -z). (id, x, z, facing +1 = towards +z, yaw jitter,
# paint override). Cluster k holds type t in state (t + k) % 3.
CARS = [
    ("van_intact", -2.75, -9.0, -1, 3.0, None),
    ("ambulance_crashed", 2.70, -12.0, 1, -6.0, None),
    ("suv4x4_burned", -2.80, -17.5, -1, -4.0, None),
    ("pickup_intact", 2.75, -20.5, 1, 2.0, None),
    ("van_crashed", -2.70, -25.5, -1, 8.0, "Grey"),
    ("ambulance_burned", 2.85, -28.5, 1, 3.0, None),
    ("suv4x4_intact", -2.75, -34.0, -1, -2.0, None),
    ("pickup_crashed", 2.80, -37.0, 1, 7.0, "DullOlive"),
    ("van_burned", -2.75, -44.0, -1, -5.0, "Grey"),
    ("ambulance_intact", 2.75, -47.5, 1, 1.0, None),
    ("suv4x4_crashed", -2.60, -52.5, -1, 10.0, "DullOlive"),
    ("pickup_burned", 2.80, -56.0, 1, -3.0, "Khaki"),
]
VIEWS = [
    ((5.6, 4.4, -2.0), (-0.6, 0.6, -15.0), 62.0),
    ((-4.4, 3.3, -17.5), (1.0, 0.6, -31.0), 64.0),          # under the lamp heads (about 4.5 m)
    ((4.4, 3.4, -36.0), (-1.0, 0.5, -51.0), 62.0),
]
STUDIO = ["van_intact", "ambulance_intact", "suv4x4_intact", "pickup_intact"]
STUDIO_AT = (1.8, -11.0)                       # facing +z: its left side looks to +x; in the sun at noon
STUDIO_VIEW = ((7.0, 4.0, -3.6), (1.8, 1.0, -11.4), 46.0)
FLEET = ["sedan_intact", "pickup_intact", "suv4x4_intact", "van_intact", "ambulance_intact"]
FLEET_X = [-5.0, -2.5, 0.0, 2.5, 5.0]
FLEET_FRONT = -12.0
FLEET_VIEW = ((6.0, 3.6, -3.2), (-0.8, 1.0, -15.5), 60.0)
ROW = [(-0.0, 2.0 - 2.95 * i) for i in range(30)]
PERF_VIEW = ((0.0, 1.7, 9.0), (0.0, 1.0, -40.0), 90.0)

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
    """Actor yaw so the mesh's front looks along street z * facing (Unreal +Y * facing)."""
    s = info["front"]
    want = 90.0 if facing > 0 else -90.0
    return want - (90.0 if s > 0 else -90.0) + jitter


def front_extent(mesh):
    b = mesh.get_bounding_box()
    return (b.max.y if info["front"] > 0 else -b.min.y) / 100.0


def spawn(vid, x, z, yaw, tags, paint=None, hidden=False):
    mesh = ue.load_asset(f"{PKG}/{vid}")
    if mesh is None:
        raise RuntimeError(f"no {PKG}/{vid}: run import_vehicles.py FAMILY=vans first")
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


def place():
    info["front"] = front_sign()
    for vid, x, z, facing, jit, paint in CARS:
        spawn(vid, x, z, yaw_for(facing, jit), [f"{TAG}_car"], paint)
    for vid in STUDIO:
        spawn(vid, STUDIO_AT[0], STUDIO_AT[1], yaw_for(1, 0.0), [f"{TAG}_studio", f"{TAG}_{vid}"], hidden=True)
    for vid, x in zip(FLEET, FLEET_X):
        mesh = ue.load_asset(f"{PKG}/{vid}")
        spawn(vid, x, FLEET_FRONT - front_extent(mesh), yaw_for(1, 0.0), [f"{TAG}_fleet"],
              paint="Grey" if vid == "sedan_intact" else None, hidden=True)
    for i, (x, z) in enumerate(ROW):
        spawn("van_intact", x, z, yaw_for(1, 0.0) + 90.0 + (i % 3 - 1) * 4.0, [f"{TAG}_row"], hidden=True)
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
    ue.SystemLibrary.execute_console_command(None, "r.TextureStreaming 0")    # full mips: the atlas was just imported
    for _ in range(30):
        yield
    world = ues.get_game_world()
    if world is None:
        raise RuntimeError("Simulate did not start")
    cam = tagged(world, f"{TAG}_cam")[0]
    for pawn in ue.GameplayStatics.get_all_actors_of_class(world, ue.Character):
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
        for _ in range(60):
            comp.capture_scene()
            yield
        ue.RenderingLibrary.export_render_target(world, rt, str(OUT), name)
        yield

    for _ in range(400):
        yield
    log = {}
    for when, cmd, bias in (("day", "MA.Time noon 0", EXPOSURE["day"]), ("night", "MA.Time night 0", EXPOSURE["night"])):
        ue.SystemLibrary.execute_console_command(world, cmd)
        expose(bias)
        for _ in range(150):
            yield
        for n, view in enumerate(VIEWS, 1):
            aim(view)
            yield from shoot(f"_p202b_{when}_{n}.png")
            log[f"{when}_{n}"] = view
    # studio and fleet, by day, the street's cars away
    ue.SystemLibrary.execute_console_command(world, "MA.Time noon 0")
    expose(EXPOSURE["day"])
    for _ in range(90):
        yield
    show(world, f"{TAG}_car", False)
    aim(STUDIO_VIEW)
    for vid in STUDIO:
        show(world, f"{TAG}_{vid}", True)
        yield from shoot(f"_p202b_studio_{vid.split('_')[0]}.png")
        show(world, f"{TAG}_{vid}", False)
    show(world, f"{TAG}_fleet", True)
    aim(FLEET_VIEW)
    yield from shoot("_p202b_fleet.png")
    show(world, f"{TAG}_fleet", False)
    # frame cost of the row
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
            ue.RenderingLibrary.export_render_target(world, rt, str(OUT), "P202b_perf_row.png")
    van = ue.load_asset(f"{PKG}/van_intact")
    sizes = [1.0, 0.25, 0.08]
    radius = van.get_bounds().sphere_radius
    proj = 1.0 / math.tan(math.radians(PERF_VIEW[2]) / 2.0)
    eye = street(PERF_VIEW[0])
    lods, draws, tris = [0, 0, 0], 0, 0
    for a in row:
        d = (a.get_actor_location() - eye).length()
        s = radius * proj / max(d, 1.0)
        lod = 0 if s >= sizes[1] else 1 if s >= sizes[2] else 2
        lods[lod] += 1
        draws += van.get_num_sections(lod)
        tris += van.get_num_triangles(lod)
    med = {k: statistics.median(v) for k, v in times.items()}
    perf = {"capture_ms_median": med, "row_cost_ms": round(med["with"] - med["without"], 3),
            "samples": {k: [round(t, 3) for t in v] for k, v in times.items()},
            "row_lods": lods, "row_draw_calls": draws, "row_triangles": tris, "screen_sizes": sizes,
            "radius_cm": radius, "front_sign": info["front"], "views": log,
            "method": "30 van_intact; 4 scene captures per block, read back, 54 blocks each way, median"}
    (OUT / "P202b_perf.json").write_text(json.dumps(perf, indent=1), encoding="utf-8")
    ue.log(f"[vehicles] row of 30 vans: {perf['row_cost_ms']} ms per frame (capture {med}), LODs {lods}, {draws} draws, {tris} tris")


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
