"""Draws the hero as the MetaHuman editor sees her BEFORE the cloud steps (no rig, grey default skin): her face, build and
hair, so the shapes can be judged while the Epic sign-in is waiting. Run with -RenderOffScreen (no window); pictures into
library/gated/S099/preview/."""
import time
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
import os
OUT = ROOT / os.environ.get("PREVIEW_OUT", "library/gated/S099/preview")
OUT.mkdir(parents=True, exist_ok=True)
WARMUP, SETTLE = 1200, 60
WARM_S = float(os.environ.get("PREVIEW_WARM_S", "150"))  # the hair builds in the background in wall-clock time: ticks alone run too fast off screen  # hair is a groom binding built against her head: it appears only when that build has finished
# name: eye (cm, from her feet), look-at, fov
# she faces +Y
VIEWS = [("front", (0, 330, 100), (0, 0, 95), 30), ("three_quarter", (230, 230, 100), (0, 0, 95), 30),
         ("side", (330, 0, 100), (0, 0, 95), 30), ("back", (0, 330, 100), (0, 0, 95), 30),  # "back": drawn from the front with her turned round, so the light stays on her
        
         ("face", (0, 90, 152), (0, 0, 152), 28)]


def log(*a):
    unreal.log("HERO " + " ".join(str(x) for x in a))


class Shoot:
    def __init__(self):
        les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        les.new_level("/Game/Maps/HeroPreview")
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        for cls, rot in ((unreal.DirectionalLight, unreal.Rotator(0, -40, -115)), (unreal.SkyLight, unreal.Rotator())):
            a = eas.spawn_actor_from_class(cls, unreal.Vector(0, 0, 300))
            a.set_actor_rotation(rot, False)
        floor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector())
        floor.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
        floor.set_actor_scale3d(unreal.Vector(20, 20, 1))
        self.sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
        self.ch = unreal.load_asset("/Game/Characters/Hero/MHC_HeroFemale")
        assert self.sub.try_add_object_to_edit(self.ch)
        for sd in self.ch.internal_collection.default_instance.get_slot_selection_data():
            log("saved selection", sd.selection.slot_name, sd.selection.selected_item.to_asset_name_string())
        self.sub.assemble_for_preview(character=self.ch)
        self.hero = self.sub.spawn_meta_human_actor(character=self.ch)
        log("spawned", self.hero)
        self.target = unreal.RenderingLibrary.create_render_target2d(self.world, 1080, 1440, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector())
        self.comp = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
        self.comp.set_editor_property("texture_target", self.target)
        self.comp.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        self.comp.set_editor_property("capture_every_frame", False)
        self.comp.set_editor_property("capture_on_movement", False)
        self.cap = cap
        self.view, self.ticks, self.t0 = 0, -WARMUP, time.time()
        self.aim()
        self.handle = unreal.register_slate_post_tick_callback(self.tick)

    def aim(self):
        _, eye, look, fov = VIEWS[self.view]
        s, e = unreal.Vector(*eye), unreal.Vector(*look)
        self.cap.set_actor_location_and_rotation(s, unreal.MathLibrary.find_look_at_rotation(s, e), False, False)
        self.comp.set_editor_property("fov_angle", float(fov))
        self.hero.set_actor_rotation(unreal.Rotator(0, 0, 180 if VIEWS[self.view][0] == "back" else 0), False)

    def tick(self, _dt):
        try:
            self.ticks += 1
            self.comp.capture_scene()
            if self.ticks < SETTLE or (self.view == 0 and time.time() - self.t0 < WARM_S):
                return
            name = VIEWS[self.view][0]
            unreal.RenderingLibrary.export_render_target(self.world, self.target, str(OUT), name + ".png")
            log("SHOT", name)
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
        self.sub.remove_object_to_edit(self.ch)
        log("SHOT done")
        unreal.SystemLibrary.quit_editor()


SHOOT = Shoot()
