"""Unreal editor: pictures of SM_<Item> at each of its LODs (P258, Wave Four).

    python tools/unreal/live.py run tools/P258_Clothes_WaveFour/garment/shots_ue.py [P258_ITEM=sweatshirt] [ANGLES=30,210] [LIFT=0.85]
    ... shots_ue.py STAGES=1 SEX=F [P258_ITEM=...]      the garment's stages in Unreal under one light, LOD0, not its LODs

STAGES: the static mesh, the fitted skeletal mesh (SKM_<Item>_<S>, its rest pose) and what Mutable makes of it with the body,
the polo, the jeans and the boots -> shots/stage_<static|skinned|mutable>_<S>_<angle>.png: where the garment stops looking
like its source, stages.py's sheet carried on into the engine.

On a blank map of its own (the city is never loaded, nothing is saved): concrete underfoot, two far walls, the sun and a
sky, Simulate. The garment hangs at the height it has on a 165 cm woman (its z = 0 LIFT m up, the item's lift), alone: it
is not fitted to a body yet. The camera stands back as far as the mesh's bounds need. The camera and the sun stay put (the sun over the camera's shoulder, a weak fill from the other side) and the
garment turns. For every LOD, forced, a lit view from each of ANGLES (degrees round the jacket, 0 = straight at its front)
and the same views in wireframe, the garment alone on black -> work/gated/P258_<item>/shots/lod<n>_<angle>.png and
lod<n>_<angle>_wire.png.
The game mode is plain GameModeBase on this map and the capture draws only the stage's own actors, so the game's
survivors never stand in the picture. Every actor it makes is removed again before it ends.
"""
import math
import os
import sys
import traceback
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import ITEM, OUT as ITEM_OUT, UE_DIR, UE_MESH  # noqa: E402

OUT = ITEM_OUT / "shots"
OUT.mkdir(parents=True, exist_ok=True)
MESH = f"{UE_DIR}/{UE_MESH}"
W, H = 1000, 1150
ANGLES = [float(a) for a in os.environ.get("ANGLES", "30,210").split(",")]
LIFT = float(os.environ.get("LIFT", ITEM["lift"])) * 100.0      # cm
FRONT = float(os.environ.get("FRONT", "-90"))     # the yaw that turns the front (+Y after the glTF import) to the camera
FOV = 40.0                                         # degrees across
EV = float(os.environ.get("EV", "5.4"))
TAG = "P258s"
STAGES = bool(os.environ.get("STAGES"))
SEX = os.environ.get("SEX", "F")
MUTABLE = "/Game/Authored/Characters/Mutable"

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
    a.tags = [TAG, f"{TAG}_{tag}"]
    made.append(a)
    return a


def box(loc, scale, colour, tag="stage"):
    a = actors.spawn_actor_from_object(ue.load_asset("/Engine/BasicShapes/Cube"), loc, ue.Rotator(0.0, 0.0, 0.0))
    a.set_actor_scale3d(scale)
    a.tags = [TAG, f"{TAG}_{tag}"]
    mat = ue.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    mid = ue.MaterialLibrary.create_dynamic_material_instance(ues.get_editor_world(), mat)
    mid.set_vector_parameter_value("Color", ue.LinearColor(*colour, 1.0))
    a.static_mesh_component.set_material(0, mid)
    made.append(a)
    return a


def tagged(world, tag):
    return list(ue.GameplayStatics.get_all_actors_with_tag(world, tag))


def dressed(cap):
    """Generator: Mutable's own skeletal mesh of a body in the garment, polo, jeans and boots (yields None until it is built)."""
    graph = ue.MutableGraphLib
    pilot = ue.load_asset(f"{MUTABLE}/CO_Survivor_Pilot_{SEX}")
    for _ in range(3000):                 # its compiled data comes in later than the asset: options set before that are lost
        if pilot.is_compiled() and not pilot.is_loading():
            break
        yield None
    one = pilot.create_instance()
    for slot, option in (("InnerTop", "Polo"), ("OuterLayer", cap), ("Bottoms", "Jeans"), ("Footwear", "Boots")):
        one.set_enum_parameter_selected_option(slot, option)
    graph.begin_update(one)
    for _ in range(20000):
        said = graph.update_status(one)
        if said is not None:
            break
        yield None
    mesh = graph.instance_mesh(one, "Body")
    if mesh is None:
        raise RuntimeError(f"Mutable made no mesh for {cap} {SEX}: {said}")
    ue.log(f"[P258] Mutable {cap} {SEX}: {said}, triangles {list(graph.triangle_counts(mesh))}")
    yield mesh


def stages():
    """Generator: (name, asset) of each stage, the actors to picture in turn; None while Mutable works."""
    cap = UE_MESH[3:]
    yield "static", ue.load_asset(MESH)
    yield "skinned", ue.load_asset(f"{MUTABLE}/Wave4/SKM_{cap}_{SEX}")
    for mesh in dressed(cap):
        yield ("mutable", mesh) if mesh else None


def run():
    ue.EditorLoadingAndSavingUtils.new_blank_map(False)
    ues.get_editor_world().get_world_settings().set_editor_property("default_game_mode", ue.GameModeBase.static_class())
    box(ue.Vector(0, 0, -50), ue.Vector(60.0, 60.0, 1.0), (0.16, 0.155, 0.15))             # concrete
    box(ue.Vector(1400, 0, 600), ue.Vector(4.0, 30.0, 12.0), (0.32, 0.30, 0.27), "wall")
    box(ue.Vector(-1400, 0, 600), ue.Vector(4.0, 30.0, 12.0), (0.30, 0.27, 0.24), "wall")
    # the camera looks down -X; a light's rotation is the way its light travels
    for tag, pitch, yaw, lux, shadows in (("sun", -40.0, 215.0, 90.0, True), ("fill", -15.0, 125.0, 18.0, False)):
        light = spawn(ue.DirectionalLight, ue.Vector(0, 0, 3000), ue.Rotator(roll=0.0, pitch=pitch, yaw=yaw), tag)
        lc = light.get_component_by_class(ue.DirectionalLightComponent)
        lc.set_mobility(ue.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", lux)
        lc.set_editor_property("cast_shadows", shadows)
        if tag == "fill":
            lc.set_editor_property("atmosphere_sun_light", False)
    spawn(ue.SkyAtmosphere, ue.Vector(0, 0, 0), None, "sky")
    sl = spawn(ue.SkyLight, ue.Vector(0, 0, 1000), None, "skylight")
    c = sl.get_component_by_class(ue.SkyLightComponent)
    c.set_mobility(ue.ComponentMobility.MOVABLE)
    c.set_editor_property("real_time_capture", True)
    asset = ue.load_asset(MESH)
    bounds = asset.get_bounds()
    half_w = max(bounds.box_extent.x, bounds.box_extent.y) * 1.12
    half_h = bounds.box_extent.z * 1.12
    tall = math.atan(math.tan(math.radians(FOV / 2)) * H / W)
    radius = max(half_w / math.tan(math.radians(FOV / 2)), half_h / math.tan(tall)) + half_w * 0.5
    aim = LIFT + bounds.origin.z
    jacket = actors.spawn_actor_from_object(asset, ue.Vector(0, 0, LIFT), ue.Rotator(0, 0, 0))
    jacket.tags = [TAG, f"{TAG}_jacket"]
    jacket.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
    made.append(jacket)
    models = [jacket]
    if STAGES:
        for one in stages():
            if one is None:
                yield
                continue
            name, mesh = one
            if name != "static":     # both on the body's own coordinates: the garment's middle where the static one's is
                worn = ue.load_asset(f"{MUTABLE}/Wave4/SKM_{UE_MESH[3:]}_{SEX}").get_bounds().origin
                a = actors.spawn_actor_from_object(mesh, ue.Vector(0, 0, aim - worn.z), ue.Rotator(0, 0, 0))
                a.skeletal_mesh_component.set_forced_lod(1)
                a.skeletal_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
                made.append(a)
                models.append(a)
            models[-1].tags = [TAG, f"{TAG}_stage_{name}"]
    eye, at = ue.Vector(radius, 0, aim + radius * 0.2), ue.Vector(0, 0, aim)
    spawn(ue.SceneCapture2D, eye, look_rot(eye, at), "cam")
    for _ in range(30):
        yield
    level.editor_play_simulate()
    for _ in range(30):
        yield
    world = ues.get_game_world()
    if world is None:
        raise RuntimeError("Simulate did not start")
    for pawn in ue.GameplayStatics.get_all_actors_of_class(world, ue.Pawn):
        pawn.set_actor_hidden_in_game(True)
    cam = tagged(world, f"{TAG}_cam")[0]
    if STAGES:
        models = [(n, tagged(world, f"{TAG}_stage_{n}")[0]) for n in ("static", "skinned", "mutable")]
        jacket = models[0][1]
    else:
        jacket = tagged(world, f"{TAG}_jacket")[0]
    mesh = jacket.get_component_by_class(ue.StaticMeshComponent)
    lods = mesh.get_editor_property("static_mesh").get_num_lods()
    comp = cam.get_component_by_class(ue.SceneCaptureComponent2D)
    for k, v in (("capture_every_frame", False), ("capture_on_movement", False),
                 ("capture_source", ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("always_persist_rendering_state", True)):
        comp.set_editor_property(k, v)
    rt = ue.RenderingLibrary.create_render_target2d(world, W, H, ue.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    comp.set_editor_property("texture_target", rt)
    comp.set_editor_property("primitive_render_mode", ue.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
    stage = [a for a in tagged(world, TAG) if a.get_component_by_class(ue.StaticMeshComponent) and a != jacket]
    comp.set_editor_property("fov_angle", FOV)
    pp = comp.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", ue.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", EV)
    comp.set_editor_property("post_process_settings", pp)
    comp.set_editor_property("post_process_blend_weight", 1.0)
    for _ in range(200):
        yield
    if STAGES:
        for name, model in models:
            for ang in ANGLES:
                model.set_actor_rotation(ue.Rotator(roll=0.0, pitch=0.0, yaw=FRONT - ang), False)
                comp.set_editor_property("show_only_actors", stage + [model])
                for _ in range(90):                              # textures stream in
                    comp.capture_scene()
                    yield
                ue.RenderingLibrary.export_render_target(world, rt, str(OUT), f"stage_{name}_{SEX}_{int(ang)}.png")
                yield
        ue.log(f"[P258] the stages pictured into {OUT}")
        return
    comp.set_editor_property("show_only_actors", [jacket])      # the first wireframe frames after a cold start come
    comp.set_editor_property("show_flag_settings", [            # out black while its shaders compile: warm it up
        ue.EngineShowFlagsSetting(show_flag_name="Wireframe", enabled=True),
        ue.EngineShowFlagsSetting(show_flag_name="Atmosphere", enabled=False)])
    for _ in range(120):
        comp.capture_scene()
        yield
    for i in range(lods):
        mesh.set_forced_lod_model(i + 1)
        for ang in ANGLES:
            if not jacket.set_actor_rotation(ue.Rotator(roll=0.0, pitch=0.0, yaw=FRONT - ang), False):
                raise RuntimeError("the garment would not turn")
            for wire in (False, True):
                comp.set_editor_property("show_only_actors", [jacket] if wire else stage + [jacket])
                comp.set_editor_property("show_flag_settings", [
                    ue.EngineShowFlagsSetting(show_flag_name="Wireframe", enabled=wire),
                    ue.EngineShowFlagsSetting(show_flag_name="Atmosphere", enabled=not wire)])
                for _ in range(24):
                    comp.capture_scene()
                    yield
                name = f"lod{i}_{int(ang)}{'_wire' if wire else ''}.png"
                ue.RenderingLibrary.export_render_target(world, rt, str(OUT), name)
                yield
    ue.log(f"[P258] {lods} LODs pictured into {OUT}")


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
    if gen.gi_running:       # loading or spawning ticks the editor again from inside a step
        return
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
