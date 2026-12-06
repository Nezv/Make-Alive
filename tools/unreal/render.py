"""Unreal editor, run with -RenderOffScreen (no window): street pictures into library/gated/S039/.

Each view is captured for a number of frames so shadows and bounced light settle, then written.
"""
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "library/gated/S039"
OUT.mkdir(parents=True, exist_ok=True)
WARMUP = 240   # editor ticks before the first picture (shaders, sky capture)
SETTLE = 90    # ticks per view

# name: eye and target in the street's own metres (x across, y up, z along; the street runs to -z), field of view
VIEWS = [
    ("1_from_spawn", (0.0, 1.7, 3.2), (0.0, 3.0, -30.0), 85),
    ("2_mid_street", (-3.0, 1.7, -26.0), (4.0, 4.5, -52.0), 85),
    ("3_from_far_end", (1.5, 1.7, -82.0), (-0.5, 3.5, -50.0), 85),
    ("4_above_spawn", (0.0, 24.0, 22.0), (0.0, 2.0, -34.0), 70),
    ("5_overview", (-55.0, 62.0, 40.0), (2.0, 0.0, -45.0), 60),
]


def place(p):
    return unreal.Vector(p[0] * 100.0, p[2] * 100.0, p[1] * 100.0)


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
        sky = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
               if isinstance(a, unreal.SkyLight)][0]
        self.sky = sky.get_component_by_class(unreal.SkyLightComponent)
        self.view = 0
        self.ticks = -WARMUP
        self.aim()
        self.handle = unreal.register_slate_post_tick_callback(self.tick)

    def aim(self):
        _, eye, look, fov = VIEWS[self.view]
        start, end = place(eye), place(look)
        self.actor.set_actor_location_and_rotation(
            start, unreal.MathLibrary.find_look_at_rotation(start, end), False, False)
        self.comp.set_editor_property("fov_angle", float(fov))

    def tick(self, _dt):
        try:
            self.ticks += 1
            if self.ticks == 0:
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
