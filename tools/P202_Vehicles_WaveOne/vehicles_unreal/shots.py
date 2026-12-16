"""P202a's pictures from Unreal, in the Street map of the open editor (nothing saved):

    python tools/unreal/live.py run tools/P202_Vehicles_WaveOne/vehicles_unreal/shots.py [FAMILY=sedan]

The nine cars (sedan / taxi / police x intact / crashed / burned) parked along the street, then Simulate (so the lighting
rig starts: MA.Time noon, then MA.Time night with the street lamps); three views at 3-6 m eye height by day and the same
three by night, into work/gated/vehicles/_shot_<day|night>_<n>.png (tools/P202_Vehicles_WaveOne/vehicles/sheets.py makes the 3x2 sheet).
Then the frame cost: 30 sedans side by side across the street, seen from one end, against the same view without them,
timed as crowd_ue.py does (blocks of four captures, read back so the GPU is finished), and the draw calls they add from
each car's LOD at its distance (sections per LOD: 4 / 2 / 1) -> P202a_perf.json.
Every actor it makes is removed again before it ends."""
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
FAM = os.environ.get("FAMILY", "sedan")
# the scene capture's exposure sits below the game's; this lifts it to what the game shows
EXPOSURE = {"day": float(os.environ.get("DAY_EV", "1.6")), "night": float(os.environ.get("NIGHT_EV", "0.8"))}

# street metres: x across (road +-4), y up, z along (the street runs to -z). (id, x, z, yaw degrees, paint override)
CARS = [
    ("sedan_intact", -2.75, -9.0, 4.0, "Grey"),
    ("taxi_crashed", 2.70, -13.5, 172.0, None),
    ("police_burned", -2.80, -17.5, -3.0, None),
    ("police_intact", 2.75, -24.5, 181.0, None),
    ("sedan_crashed", -2.70, -29.5, 9.0, "DullOlive"),
    ("taxi_burned", 2.85, -31.5, 176.0, None),
    ("taxi_intact", -2.75, -50.0, -2.0, None),
    ("sedan_burned", 2.80, -55.5, 183.0, "FadedBrown"),
    ("police_crashed", -2.60, -57.0, 12.0, None),
]
# (eye, look at, fov): from the pavements, 3.5-5 m up
VIEWS = [
    ((5.6, 4.2, -3.0), (-0.8, 0.5, -15.0), 62.0),
    ((-5.4, 4.6, -20.0), (1.2, 0.4, -30.5), 62.0),
    ((-5.0, 5.0, -38.5), (1.2, 0.3, -54.0), 58.0),
]
ROW = [(-0.0, 2.0 - 2.95 * i) for i in range(30)]          # 30 sedans side by side down the street's middle
PERF_VIEW = ((0.0, 1.7, 9.0), (0.0, 1.0, -40.0), 90.0)

actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ues = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
made = []


def street(p):
    x, y, z = p
    return ue.Vector(x * 100.0, z * 100.0, y * 100.0)


def look_rot(eye, at):
    d = [at[i] - eye[i] for i in range(3)]
    dx, dy, dz = d[0], d[2], d[1]           # Unreal x, y, z
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return ue.Rotator(roll=0.0, pitch=pitch, yaw=yaw)


def ground(world, x, z):
    start, end = street((x, 6.0, z)), street((x, -2.0, z))
    hit = ue.SystemLibrary.line_trace_single(world, start, end, ue.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [],
                                             ue.DrawDebugTrace.NONE, True)
    if hit:
        t = hit.to_tuple()
        if t[0]:
            return t[4].z
    return 0.0


def place(world):
    """The cars, the row and the camera in the editor's world (Simulate copies them). Tags find them again."""
    for vid, x, z, yaw, paint in CARS:
        mesh = ue.load_asset(f"{PKG}/{vid}")
        if mesh is None:
            raise RuntimeError(f"no {PKG}/{vid}: run import_vehicles.py first")
        loc = street((x, 0.0, z))
        a = actors.spawn_actor_from_object(mesh, loc, ue.Rotator(0.0, 0.0, yaw))
        a.tags = ["P202a", "P202a_car"]
        if paint:
            mi = ue.load_asset(f"{INST}/MI_VehiclePaint_{paint}" + ("_Burned" if vid.endswith("burned") else ""))
            for i in (0, 1):
                a.static_mesh_component.set_material(i, mi)
        made.append(a)
    sedan = ue.load_asset(f"{PKG}/sedan_intact")
    for i, (x, z) in enumerate(ROW):
        loc = street((x, 0.0, z))
        a = actors.spawn_actor_from_object(sedan, loc, ue.Rotator(0.0, 0.0, 90.0 + (i % 3 - 1) * 4.0))
        a.tags = ["P202a", "P202a_row"]
        a.set_actor_hidden_in_game(True)
        made.append(a)
    cam = actors.spawn_actor_from_class(ue.SceneCapture2D, street(VIEWS[0][0]))
    cam.tags = ["P202a", "P202a_cam"]
    made.append(cam)


def tagged(world, tag):
    return list(ue.GameplayStatics.get_all_actors_with_tag(world, tag))


def run():
    if ues.get_editor_world().get_path_name().split(".")[0] != MAP:
        ue.EditorLoadingAndSavingUtils.load_map(MAP)
        for _ in range(60):
            yield
    for a in actors.get_all_level_actors():     # anything an earlier, broken run left behind
        if "P202a" in [str(t) for t in a.tags]:
            actors.destroy_actor(a)
    place(ues.get_editor_world())
    level.editor_play_simulate()
    for _ in range(30):
        yield
    world = ues.get_game_world()
    if world is None:
        raise RuntimeError("Simulate did not start")
    cam = tagged(world, "P202a_cam")[0]
    for pawn in ue.GameplayStatics.get_all_actors_of_class(world, ue.Character):   # the player's body, out of the way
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

    # shaders and the rig settle
    for _ in range(400):
        yield
    log = {}
    for when, cmd, bias in (("day", "MA.Time noon 0", EXPOSURE["day"]), ("night", "MA.Time night 0", EXPOSURE["night"])):
        ue.SystemLibrary.execute_console_command(world, cmd)
        pp = comp.get_editor_property("post_process_settings")
        pp.set_editor_property("override_auto_exposure_bias", True)
        pp.set_editor_property("auto_exposure_bias", bias)
        for k, v in (("auto_exposure_speed_up", 40.0), ("auto_exposure_speed_down", 40.0)):
            pp.set_editor_property("override_" + k, True)
            pp.set_editor_property(k, v)
        comp.set_editor_property("post_process_settings", pp)
        comp.set_editor_property("post_process_blend_weight", 1.0)
        for _ in range(150):
            yield
        for n, view in enumerate(VIEWS, 1):
            aim(view)
            for _ in range(60):              # temporal effects and exposure catch up
                comp.capture_scene()
                yield
            ue.RenderingLibrary.export_render_target(world, rt, str(OUT), f"_shot_{when}_{n}.png")
            log[f"{when}_{n}"] = view
            yield
    # frame cost of the row, by day
    ue.SystemLibrary.execute_console_command(world, "MA.Time noon 0")
    for _ in range(60):
        yield
    for a in tagged(world, "P202a_car"):
        a.set_actor_hidden_in_game(True)
    row = tagged(world, "P202a_row")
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
            ue.RenderingLibrary.export_render_target(world, rt, str(OUT), "P202a_perf_row.png")
    # draw calls the row adds: each car's LOD from its screen size (UE: 2 * r * proj / distance)
    sedan = ue.load_asset(f"{PKG}/sedan_intact")
    sms = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    sizes = list(sms.get_lod_screen_sizes(sedan))
    if len(sizes) < 3:
        sizes = [1.0, 0.25, 0.08]       # what import_vehicles.py sets
    radius = sedan.get_bounds().sphere_radius
    proj = 1.0 / math.tan(math.radians(PERF_VIEW[2]) / 2.0)
    eye = street(PERF_VIEW[0])
    lods, draws, tris = [0, 0, 0], 0, 0
    for a in row:
        d = (a.get_actor_location() - eye).length()
        s = radius * proj / max(d, 1.0)
        lod = 0 if s >= sizes[1] else 1 if s >= sizes[2] else 2
        lods[lod] += 1
        draws += sedan.get_num_sections(lod)
        tris += sedan.get_num_triangles(lod)
    med = {k: statistics.median(v) for k, v in times.items()}
    perf = {"capture_ms_median": med, "row_cost_ms": round(med["with"] - med["without"], 3),
            "samples": {k: [round(t, 3) for t in v] for k, v in times.items()},
            "row_lods": lods, "row_draw_calls": draws, "row_triangles": tris, "screen_sizes": sizes,
            "radius_cm": radius, "views": log,
            "method": "4 scene captures per block, read back (GPU finished), 54 blocks each way, median; draws: sections of each car's LOD"}
    (OUT / "P202a_perf.json").write_text(json.dumps(perf, indent=1), encoding="utf-8")
    ue.log(f"[vehicles] row of 30: {perf['row_cost_ms']} ms per frame (capture {med}), LODs {lods}, {draws} draw calls, {tris} triangles")


def finish(error=None):
    try:
        if level.is_in_play_in_editor():
            level.editor_request_end_play()
    except Exception:
        pass
    wait = {"n": 0}

    def later(dt):                           # actors can only be removed once Simulate has ended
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
state = {"ending": 0}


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
