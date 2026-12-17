"""P319c: the final close-ups of the light cars, from Unreal, on a blank map of our own (the city map is never loaded:
its 65k primitives are what removed the GPU device in P319b/c; nothing is saved).

    python tools/unreal/live.py run tools/P202_Vehicles_WaveOne/vehicles_unreal/shots_final.py [MODELS=sedan_intact,...] [CARS=sedan,taxi]
        [DAY_EV=5.4] [NIGHT_EV=5.4] [LAMP=3000] [OUT_TAG=final]

One car at a time on asphalt in front of two houses, Simulate, two 3/4 views per car (front-left 35 deg, rear-right 215 deg, the
same as work/gated/P319/shapes/after) by day (sun and sky) and at night (a dim moon, two warm street lamps by the car) ->
work/gated/P319/finish/<OUT_TAG>_<model>_<day|night>_<1|2>.png. Every actor it makes is removed again before it ends."""
import math
import os
import traceback
from pathlib import Path

import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).parent
OUT = ROOT / "work" / "gated" / "P319" / "finish"
OUT.mkdir(parents=True, exist_ok=True)
TAG = os.environ.get("OUT_TAG", "final")
PKG = "/Game/Vehicles"
W, H = 1280, 760
BASES = ["sedan", "taxi", "police", "van", "ambulance", "suv4x4", "pickup"]
STATES = ["intact", "crashed", "burned"]
CARS = [c for c in os.environ.get("CARS", "").split(",") if c] or BASES
MODELS = [m for m in os.environ.get("MODELS", "").split(",") if m] or [f"{b}_{s}" for b in CARS for s in STATES]
EXPOSURE = {"day": float(os.environ.get("DAY_EV", "5.4")), "night": float(os.environ.get("NIGHT_EV", "5.4"))}
LAMP = float(os.environ.get("LAMP", "4500"))    # candela: ~100 lux on the car from 5 m
ANGLES = [float(a) for a in os.environ.get("ANGLES", "35,215").split(",")]
RADIUS, EYE_H, AIM_H = 7.5, 1.9, 0.75           # metres
ORIGIN = ue.Vector(0.0, 0.0, 0.0)

actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ues = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
made = []


def look_rot(eye, at):
    d = at - eye
    return ue.Rotator(roll=0.0, pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))),
                      yaw=math.degrees(math.atan2(d.y, d.x)))


def spawn(cls, loc, rot=None, tag="stage"):
    a = actors.spawn_actor_from_class(cls, loc, rot or ue.Rotator(0.0, 0.0, 0.0))
    a.tags = ["P319c", f"P319c_{tag}"]
    made.append(a)
    return a


def box(loc, scale, colour, tag="stage"):
    a = actors.spawn_actor_from_object(ue.load_asset("/Engine/BasicShapes/Cube"), loc, ue.Rotator(0.0, 0.0, 0.0))
    a.set_actor_scale3d(scale)
    a.tags = ["P319c", f"P319c_{tag}"]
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
    ue.EditorLoadingAndSavingUtils.new_blank_map(False)
    box(ue.Vector(0, 0, -50), ue.Vector(120.0, 120.0, 1.0), (0.06, 0.06, 0.065))         # 120 x 120 m of asphalt
    box(ue.Vector(2200, 0, 700), ue.Vector(6.0, 40.0, 14.0), (0.32, 0.30, 0.27), "house")    # two walls to be reflected
    box(ue.Vector(-2200, 0, 700), ue.Vector(6.0, 40.0, 14.0), (0.30, 0.27, 0.24), "house")
    sun = spawn(ue.DirectionalLight, ue.Vector(0, 0, 3000), ue.Rotator(0.0, -48.0, 35.0), "sun")
    sun.get_component_by_class(ue.DirectionalLightComponent).set_mobility(ue.ComponentMobility.MOVABLE)
    spawn(ue.SkyAtmosphere, ORIGIN, None, "sky")
    sl = spawn(ue.SkyLight, ue.Vector(0, 0, 1000), None, "skylight")
    c = sl.get_component_by_class(ue.SkyLightComponent)
    c.set_mobility(ue.ComponentMobility.MOVABLE)
    c.set_editor_property("real_time_capture", True)
    for k in range(2):
        lamp = spawn(ue.PointLight, ORIGIN, None, "lamp")
        lc = lamp.get_component_by_class(ue.PointLightComponent)
        lc.set_mobility(ue.ComponentMobility.MOVABLE)
        lc.set_editor_property("light_color", ue.Color(92, 176, 255, 255))   # B,G,R order: warm
        lc.set_editor_property("attenuation_radius", 3000.0)
        lc.set_editor_property("source_radius", 18.0)
        lc.set_editor_property("intensity", 0.0)


def tagged(world, tag):
    return list(ue.GameplayStatics.get_all_actors_with_tag(world, tag))


MOON = float(os.environ.get("MOON", "0.05"))
LOGGED = {}
SUN_YAW = {"day": None, "night": None}


def sun_state(world, when, cam_deg=35.0):
    # light travels from the camera's side towards the car, 40 degrees off the view axis: the lit side faces the camera
    yaw = cam_deg + 180.0 - (40.0 if when == "day" else 70.0)
    for a in tagged(world, "P319c_sun"):
        lc = a.get_component_by_class(ue.DirectionalLightComponent)
        lc.set_editor_property("intensity", 90.0 if when == "day" else MOON)
        lc.set_editor_property("light_color", ue.Color(232, 246, 255, 255) if when == "day" else ue.Color(255, 175, 150, 255))
        a.set_actor_rotation(ue.Rotator(0.0, -45.0 if when == "day" else -38.0, yaw), False)
    for a in tagged(world, "P319c_skylight"):
        c = a.get_component_by_class(ue.SkyLightComponent)
        c.set_editor_property("intensity", 1.0 if when == "day" else 0.15)
        c.recapture_sky()


def run():
    stage()
    for _ in range(30):
        yield
    for model in MODELS:
        mesh = ue.load_asset(f"{PKG}/{model}")
        if mesh is None:
            ue.log_warning(f"[P319c] no {PKG}/{model}")
            continue
        c = actors.spawn_actor_from_object(mesh, ORIGIN, ue.Rotator(0, 0, 0))
        c.tags = ["P319c", "P319c_car", model]
        c.set_actor_hidden_in_game(True)         # the game swaps visible *_intact cars for drivable ones at world start
        made.append(c)
    cam = spawn(ue.SceneCapture2D, ORIGIN + ue.Vector(-700, 0, 200), None, "cam")
    level.editor_play_simulate()
    for _ in range(30):
        yield
    world = ues.get_game_world()
    if world is None:
        raise RuntimeError("Simulate did not start")
    cam = tagged(world, "P319c_cam")[0]
    lamps = [a.get_component_by_class(ue.PointLightComponent) for a in tagged(world, "P319c_lamp")]
    lamp_actors = tagged(world, "P319c_lamp")
    cars = {}
    for m in MODELS:
        found = tagged(world, m)
        if found:
            cars[m] = found[0]
    for pawn in ue.GameplayStatics.get_all_actors_of_class(world, ue.Character):
        pawn.set_actor_hidden_in_game(True)
    comp = cam.get_component_by_class(ue.SceneCaptureComponent2D)
    for k, v in (("capture_every_frame", False), ("capture_on_movement", False),
                 ("capture_source", ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("always_persist_rendering_state", True)):
        comp.set_editor_property(k, v)
    rt = ue.RenderingLibrary.create_render_target2d(world, W, H, ue.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    comp.set_editor_property("texture_target", rt)
    comp.set_editor_property("fov_angle", 50.0)
    for _ in range(200):
        yield
    for when in ("day", "night"):
        sun_state(world, when)
        pp = comp.get_editor_property("post_process_settings")
        pp.set_editor_property("override_auto_exposure_method", True)
        pp.set_editor_property("auto_exposure_method", ue.AutoExposureMethod.AEM_MANUAL)   # one fixed exposure: night stays dark
        pp.set_editor_property("override_auto_exposure_bias", True)
        pp.set_editor_property("auto_exposure_bias", EXPOSURE[when])
        comp.set_editor_property("post_process_settings", pp)
        comp.set_editor_property("post_process_blend_weight", 1.0)
        for _ in range(60):
            yield
        for model in MODELS:
            if model not in cars:
                continue
            for k, c in cars.items():
                c.set_actor_hidden_in_game(k != model)
            for n, ang in enumerate(ANGLES, 1):
                a = math.radians(ang)
                eye = ORIGIN + ue.Vector(math.cos(a) * RADIUS * 100.0, math.sin(a) * RADIUS * 100.0, EYE_H * 100.0)
                at = ORIGIN + ue.Vector(0, 0, AIM_H * 100.0)
                cam.set_actor_location_and_rotation(eye, look_rot(eye, at), False, False)
                sun_state(world, when, ang)
                for pawn in ue.GameplayStatics.get_all_actors_of_class(world, ue.Pawn):
                    pawn.set_actor_hidden_in_game(True)
                for sk in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor):
                    if "P319c" in [str(t) for t in sk.tags] or model in [str(t) for t in sk.tags]:
                        continue
                    if sk.get_component_by_class(ue.SkeletalMeshComponent) is not None:
                        if not LOGGED.get(sk.get_class().get_name()):
                            LOGGED[sk.get_class().get_name()] = True
                            ue.log(f"[P319c] hiding {sk.get_class().get_name()}")
                        sk.set_actor_hidden_in_game(True)
                # two warm lamps like street lamps: one over the camera's shoulder, one across the car
                lamp_actors[0].set_actor_location(eye + ue.Vector(-math.sin(a) * 250.0, math.cos(a) * 250.0, 220.0), False, False)
                lamp_actors[1].set_actor_location(ORIGIN + ue.Vector(-math.cos(a) * 450.0, -math.sin(a) * 450.0 + 250.0, 420.0), False, False)
                for lc in lamps:
                    lc.set_editor_property("intensity", 0.0 if when == "day" else LAMP)
                for _ in range(20):
                    comp.capture_scene()
                    yield
                ue.RenderingLibrary.export_render_target(world, rt, str(OUT), f"{TAG}_{model}_{when}_{n}.png")
                yield
    ue.log(f"[P319c] pictures in {OUT}")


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
