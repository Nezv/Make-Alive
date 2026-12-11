"""Unreal editor, run with -RenderOffScreen (no window): street pictures into library/gated/S039/, or, when
MA_STREET is a city (models/city), six of the city into library/gated/new_city/.

Each view is captured for a number of frames so shadows and bounced light settle, then written. The pictures are
taken in a plain daylight of their own (the map's night lighting starts with the game); the map is not saved.
"""
import os
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
CITY = (Path(os.environ.get("MA_STREET") or ROOT / "models/street") / "city.json").exists()
OUT = ROOT / ("library/gated/new_city" if CITY else "library/gated/S039")
OUT.mkdir(parents=True, exist_ok=True)
WARMUP = 900 if CITY else 240   # editor ticks before the first picture (shaders, sky capture)
SETTLE = 90    # ticks per view

# name: eye and target in the street's own metres (x across, y up, z along; the street runs to -z), field of view
VIEWS = [
    ("1_from_spawn", (0.0, 1.7, 3.2), (0.0, 3.0, -30.0), 85),
    ("2_mid_street", (-3.0, 1.7, -26.0), (4.0, 4.5, -52.0), 85),
    ("3_from_far_end", (1.5, 1.7, -82.0), (-0.5, 3.5, -50.0), 85),
    ("4_above_spawn", (0.0, 24.0, 22.0), (0.0, 2.0, -34.0), 70),
    ("5_overview", (-55.0, 62.0, 40.0), (2.0, 0.0, -45.0), 60),
]
# Barkhead: x east, z south (the bay)
CITY_VIEWS = [
    ("1_main_spine", (0.0, 2.2, 3.2), (0.0, 14.0, -130.0), 85),          # from the spawn, north to the towers
    ("2_harbour_plaza", (50.0, 110.0, -200.0), (10.0, 0.0, 0.0), 75),     # the greensward, the castle, all six piers
    ("3_old_town_schools", (-95.0, 55.0, -55.0), (-195.0, 0.0, -165.0), 75),
    ("4_hospital_east", (75.0, 65.0, -95.0), (200.0, 5.0, -185.0), 75),
    ("5_military_farms", (200.0, 120.0, -230.0), (355.0, 0.0, -405.0), 75),
    ("6_overview", (0.0, 780.0, 880.0), (0.0, 0.0, -130.0), 70),          # the whole map, the horizon's land round it
]
if CITY:
    VIEWS = CITY_VIEWS


def place(p):
    return unreal.Vector(p[0] * 100.0, p[2] * 100.0, p[1] * 100.0)


def daylight():
    """The sky light to capture. A map with the lighting rig in it (-Night) has no daylight to photograph: the rig
    is taken out of this unsaved copy and a sun, a sky and a fixed exposure put in, as build_street.py's."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    everything = actors.get_all_level_actors()
    found = [a for a in everything if isinstance(a, unreal.SkyLight)]
    if found:
        return found[0].get_component_by_class(unreal.SkyLightComponent)
    for actor in everything:
        if actor.get_class().get_name() == "MALightingRig":
            actors.destroy_actor(actor)

    def light(cls, rot=None):
        return actors.spawn_actor_from_class(cls, unreal.Vector(0, 0, 2000), rot or unreal.Rotator())

    sun = light(unreal.DirectionalLight, unreal.Rotator(roll=0.0, pitch=-48.0, yaw=-62.0))
    comp = sun.get_component_by_class(unreal.DirectionalLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_editor_property("intensity", 6.0)
    comp.set_editor_property("atmosphere_sun_light", True)
    comp.set_editor_property("dynamic_shadow_distance_movable_light", 40000.0)
    light(unreal.SkyAtmosphere)
    sky = light(unreal.SkyLight).get_component_by_class(unreal.SkyLightComponent)
    sky.set_mobility(unreal.ComponentMobility.MOVABLE)
    sky.set_editor_property("real_time_capture", True)
    sky.set_editor_property("intensity", 4.0)
    sky.set_editor_property("lower_hemisphere_is_black", False)
    volume = light(unreal.PostProcessVolume)
    volume.set_editor_property("unbound", True)
    volume.set_editor_property("priority", 100.0)
    settings = volume.get_editor_property("settings")
    settings.set_editor_property("override_auto_exposure_method", True)
    settings.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM)
    settings.set_editor_property("override_auto_exposure_min_brightness", True)
    settings.set_editor_property("auto_exposure_min_brightness", 1.0)
    settings.set_editor_property("override_auto_exposure_max_brightness", True)
    settings.set_editor_property("auto_exposure_max_brightness", 1.0)
    volume.set_editor_property("settings", settings)
    return sky


class Shoot:
    def __init__(self):
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Street")
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        self.target = unreal.RenderingLibrary.create_render_target2d(
            self.world, 1920, 1080, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        actor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(
            unreal.SceneCapture2D, unreal.Vector())
        self.actor = actor
        comp = actor.get_component_by_class(unreal.SceneCaptureComponent2D)
        comp.set_editor_property("texture_target", self.target)
        comp.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        comp.set_editor_property("capture_every_frame", False)
        comp.set_editor_property("capture_on_movement", False)
        comp.set_editor_property("always_persist_rendering_state", True)
        self.comp = comp
        self.sky = daylight()
        self.finish_compiles()
        self.view = 0
        self.ticks = -WARMUP
        self.aim()
        self.handle = unreal.register_slate_post_tick_callback(self.tick)

    def finish_compiles(self):
        """Async static mesh, distance field, card and shader builds finish here, or the capture draws only the
        procedural meshes (roads) and a default checkerboard where a material is still compiling."""
        for cmd in ("Editor.AsyncAssetCompilationFinishAll", "FinishAllShaderCompilation"):
            unreal.SystemLibrary.execute_console_command(self.world, cmd)

    def aim(self):
        _, eye, look, fov = VIEWS[self.view]
        start, end = place(eye), place(look)
        self.actor.set_actor_location_and_rotation(
            start, unreal.MathLibrary.find_look_at_rotation(start, end), False, False)
        self.comp.set_editor_property("fov_angle", float(fov))

    def tick(self, _dt):
        try:
            self.ticks += 1
            if self.ticks < 0 and self.ticks % 100 == 0:
                self.finish_compiles()
            if self.ticks == 0:
                self.finish_compiles()
                self.sky.recapture_sky()  # the sky light, once the sky itself has drawn
            self.comp.capture_scene()  # by hand: a still editor does not redraw a moved capture
            if self.ticks < SETTLE:
                return
            name = VIEWS[self.view][0]
            unreal.RenderingLibrary.export_render_target(self.world, self.target, str(OUT), f"{name}.png")
            unreal.log(f"SHOT {name}")
            self.view += 1
            self.ticks = 0
            if self.view < len(VIEWS):
                self.aim()
            else:
                self.stop()
        except Exception:
            unreal.log_error(traceback.format_exc())
            self.stop()

    def stop(self):
        unreal.unregister_slate_post_tick_callback(self.handle)
        unreal.SystemLibrary.quit_editor()


try:
    shoot = Shoot()
except Exception:
    unreal.log_error(traceback.format_exc())
    unreal.SystemLibrary.quit_editor()
