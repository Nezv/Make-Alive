"""P319b's surface pictures from Unreal (Street map of the open editor, nothing saved):

    python tools/unreal/live.py run tools/P202_Vehicles_WaveOne/vehicles_unreal/shots_surfaces.py TAG=before|after

Cars of all families parked along the street, Simulate, MA.Time noon / night; three wide views and three close-ups (glass,
rear quarter, burned body) per time of day -> work/gated/P319/surfaces/<TAG>_<day|night>_<n>.png. No frame-cost run.
Every actor it makes is removed again before it ends."""
import json
import math
import os
import traceback
from pathlib import Path

import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).parent
OUT = ROOT / "work" / "gated" / "P319" / "surfaces"
OUT.mkdir(parents=True, exist_ok=True)
MAP = "/Game/Maps/Street"
PKG = "/Game/Vehicles"
INST = "/Game/Authored/Environment/Vehicles/Instances"
W, H = 1280, 760
TAG = os.environ.get("TAG", "after")
# the scene capture's exposure sits below the game's; this lifts it to what the game shows
EXPOSURE = {"day": float(os.environ.get("DAY_EV", "5.4")), "night": float(os.environ.get("NIGHT_EV", "5.4"))}

# street metres: x across (road +-4), y up, z along (the street runs to -z). (id, x, z, yaw degrees, paint override)
CARS = [
    ("sedan_intact", -2.75, -9.0, 4.0, "Grey"),
    ("taxi_crashed", 2.70, -13.5, 172.0, None),
    ("police_burned", -2.80, -17.5, -3.0, None),
    ("police_intact", 2.75, -24.5, 181.0, None),
    ("sedan_crashed", -2.70, -29.5, 9.0, "DullOlive"),
    ("taxi_burned", 2.85, -31.5, 176.0, None),
    ("van_intact", 2.75, -40.5, 181.0, None),
    ("pickup_intact", -2.75, -41.0, -2.0, None),
    ("ambulance_intact", 2.70, -47.5, 178.0, None),
    ("taxi_intact", -2.75, -50.0, -2.0, None),
    ("sedan_burned", 2.80, -55.5, 183.0, "FadedBrown"),
    ("police_crashed", -2.60, -57.0, 12.0, None),
]
# (eye, look at, fov): from the pavements, 3.5-5 m up
VIEWS = [
    ((5.6, 4.2, -3.0), (-0.8, 0.5, -15.0), 62.0),
    ((-5.4, 4.6, -20.0), (1.2, 0.4, -30.5), 62.0),
    ((-5.0, 5.0, -38.5), (1.2, 0.3, -54.0), 58.0),
    ((0.4, 1.7, -5.6), (-2.75, 1.05, -9.0), 52.0),      # the grey sedan's glass, from the road
    ((0.3, 1.1, -17.0), (2.7, 0.6, -13.5), 58.0),       # the crashed taxi's rear quarter, low
    ((-0.3, 1.5, -14.4), (-2.8, 0.75, -17.5), 58.0),    # the burned police car
]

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
        a.tags = ["P319b", "P319b_car"]
        if paint:
            mi = ue.load_asset(f"{INST}/MI_VehiclePaint_{paint}" + ("_Burned" if vid.endswith("burned") else ""))
            for i in (0, 1):
                a.static_mesh_component.set_material(i, mi)
        made.append(a)
    cam = actors.spawn_actor_from_class(ue.SceneCapture2D, street(VIEWS[0][0]))
    cam.tags = ["P319b", "P319b_cam"]
    made.append(cam)


def spawn(cls, loc, rot=None, tag="stage"):
    a = actors.spawn_actor_from_class(cls, loc, rot or ue.Rotator(0.0, 0.0, 0.0))
    a.tags = ["P319b", f"P319b_{tag}"]
    made.append(a)
    return a


def box(loc, scale, colour, tag="stage"):
    """A cube of the engine's shapes, a flat colour: ground, houses to be reflected."""
    a = actors.spawn_actor_from_object(ue.load_asset("/Engine/BasicShapes/Cube"), loc, ue.Rotator(0.0, 0.0, 0.0))
    a.set_actor_scale3d(scale)
    a.tags = ["P319b", f"P319b_{tag}"]
    mat = ue.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    try:
        mid = ue.MaterialLibrary.create_dynamic_material_instance(ues.get_editor_world(), mat)
        mid.set_vector_parameter_value("Color", ue.LinearColor(*colour, 1.0))
        a.static_mesh_component.set_material(0, mid)
    except Exception as err:
        ue.log_warning(f"[vehicles] stage colour: {err}")
        a.static_mesh_component.set_material(0, mat)
    made.append(a)
    return a


def stage():
    """A blank level of our own (the Street map's lighting is not what it was): asphalt, two rows of houses, a sun, sky and
    four lamps. Day and night are switched in the Simulate world by sun_state()."""
    ue.EditorLoadingAndSavingUtils.new_blank_map(False)
    box(street((0, -0.5, -30)), ue.Vector(40.0, 160.0, 1.0), (0.05, 0.05, 0.055))              # 40 x 160 m of asphalt
    for side in (-1, 1):
        for k in range(4):
            box(street((side * 16.0, 7.0, -8.0 - k * 22.0)), ue.Vector(8.0, 14.0, 14.0), (0.3, 0.28, 0.25), "house")
    sun = spawn(ue.DirectionalLight, street((0, 20, 0)), ue.Rotator(0.0, -48.0, 35.0), "sun")
    sun.get_component_by_class(ue.DirectionalLightComponent).set_mobility(ue.ComponentMobility.MOVABLE)
    spawn(ue.SkyAtmosphere, street((0, 0, 0)), None, "sky")
    sl = spawn(ue.SkyLight, street((0, 10, 0)), None, "skylight")
    c = sl.get_component_by_class(ue.SkyLightComponent)
    c.set_mobility(ue.ComponentMobility.MOVABLE)
    c.set_editor_property("real_time_capture", True)
    for k in range(4):
        for side in (-1, 1):
            lamp = spawn(ue.PointLight, street((side * 4.8, 5.2, -6.0 - k * 15.0)), None, "lamp")
            lc = lamp.get_component_by_class(ue.PointLightComponent)
            lc.set_mobility(ue.ComponentMobility.MOVABLE)
            lc.set_editor_property("light_color", ue.Color(255, 176, 92, 255))
            lc.set_editor_property("attenuation_radius", 2600.0)
            lc.set_editor_property("source_radius", 18.0)
            lc.set_editor_property("intensity", 0.0)


def sun_state(world, when):
    """day: the sun high, lamps off. night: a moon's glow, lamps on."""
    for a in tagged(world, "P319b_sun"):
        lc = a.get_component_by_class(ue.DirectionalLightComponent)
        lc.set_editor_property("intensity", 90.0 if when == "day" else 3.5)
        lc.set_editor_property("light_color", ue.Color(255, 246, 232, 255) if when == "day" else ue.Color(150, 175, 255, 255))
        a.set_actor_rotation(ue.Rotator(0.0, -48.0, 35.0) if when == "day" else ue.Rotator(0.0, -38.0, 110.0), False)
    for a in tagged(world, "P319b_sky"):
        a.set_actor_hidden_in_game(when != "day")
    for a in tagged(world, "P319b_skylight"):
        c = a.get_component_by_class(ue.SkyLightComponent)
        c.set_editor_property("intensity", 1.0 if when == "day" else 0.2)
        c.recapture_sky()
    for a in tagged(world, "P319b_lamp"):
        a.get_component_by_class(ue.PointLightComponent).set_editor_property("intensity", 0.0 if when == "day" else 600.0)


def tagged(world, tag):
    return list(ue.GameplayStatics.get_all_actors_with_tag(world, tag))


def run():
    stage()
    for _ in range(30):
        yield
    place(ues.get_editor_world())
    level.editor_play_simulate()
    for _ in range(30):
        yield
    world = ues.get_game_world()
    if world is None:
        raise RuntimeError("Simulate did not start")
    cam = tagged(world, "P319b_cam")[0]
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
    for when, cmd, bias in (("day", "", EXPOSURE["day"]), ("night", "", EXPOSURE["night"])):
        sun_state(world, when)
        pp = comp.get_editor_property("post_process_settings")
        pp.set_editor_property("override_auto_exposure_method", True)
        pp.set_editor_property("auto_exposure_method", ue.AutoExposureMethod.AEM_MANUAL)   # one fixed exposure: night stays dark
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
            ue.RenderingLibrary.export_render_target(world, rt, str(OUT), f"{TAG}_{when}_{n}.png")
            log[f"{when}_{n}"] = view
            yield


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
