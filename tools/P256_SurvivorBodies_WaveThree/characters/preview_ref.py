"""The built hero drawn from ref_body_female_proportions_3.jpg's own camera (S099): the same framing, so she can be put beside it
untouched, not stretched. 736x1135 there: head to below the knees, a long lens, level with her chest, 0.14 cm to a pixel.
Drawn at three times the size, so the same crop of both pictures (her head, say) can be put side by side.

Run in the editor kept open: the first time sets the stage and waits for her hair, every later one takes seconds.
    python tools/unreal/live.py run tools/P256_SurvivorBodies_WaveThree/characters/preview_ref.py PREVIEW_OUT=work/gated/S099/look5 PREVIEW_KEY=7
Light and exposure (defaults in LIGHT below): PREVIEW_KEY, PREVIEW_FILL, PREVIEW_RIM (lux), PREVIEW_SKY, PREVIEW_EV (exposure bias).
PREVIEW_AS_IS=1 takes the picture with the lights as they stand in the window (after moving them by hand).
PREVIEW_BUILT=1 draws the assembled character (what the game would use), not the MetaHuman Creator's preview of her.
No floor: the reference has a plain dark background."""
import os
import time
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / os.environ.get("PREVIEW_OUT", "work/gated/S099/look4")
OUT.mkdir(parents=True, exist_ok=True)
SETTLE = 60
WARM_S = float(os.environ.get("PREVIEW_WARM_S", "150"))  # the hair builds in wall-clock time, not in ticks
# camera position (cm, she stands at the origin facing +Y), look-at, horizontal fov, picture size
EYE, LOOK, FOV, SIZE = (0, 374, 110), (0, 0, 107), 15.7, (2208, 3405)
# key from the front right and above, a soft fill from the left, a rim from behind: the references' studio light
LIGHT = {"KEY": (9.0, unreal.Rotator(0, -30, -110)), "FILL": (4.0, unreal.Rotator(0, -10, -50)), "RIM": (4.5, unreal.Rotator(0, -25, 60))}
WHO = os.environ.get("PREVIEW_WHO", "female")  # "male": the man (S117), the whole body from further off (ref_body_male_proportions_2)
if WHO == "male":
    EYE, LOOK = (0, 480, 92), (0, 0, 92)
BP = "/Game/Characters/Hero/MetaHumans/MHC_Hero%s/BP_MHC_Hero%s" % (WHO.capitalize(), WHO.capitalize())
BUILT = bool(os.environ.get("PREVIEW_BUILT"))
KEPT = globals().get("LIVE")  # the editor kept open (tools/unreal/live_editor.py); None: this run closes the editor itself


def log(*a):
    unreal.log("HERO " + " ".join(str(x) for x in a))


class Stage:
    def __init__(self):
        unreal.EditorLoadingAndSavingUtils.new_blank_map(False)  # nothing saved, nothing to delete afterwards
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.suns = {}
        for name, (_, rot) in LIGHT.items():
            a = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 300))
            a.set_actor_rotation(rot, False)
            a.set_actor_label("Light_" + name.lower())
            self.suns[name] = a
        self.sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300))
        self.eas, self.heroes = eas, {}  # False: the Creator preview, True: the assembled one; (actor, when put there)
        self.target = unreal.RenderingLibrary.create_render_target2d(self.world, SIZE[0], SIZE[1], unreal.TextureRenderTargetFormat.RTF_RGBA8)
        self.cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector())
        self.comp = self.cap.get_component_by_class(unreal.SceneCaptureComponent2D)
        self.comp.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        self.comp.set_editor_property("capture_every_frame", False)
        self.comp.set_editor_property("capture_on_movement", False)
        self.comp.set_editor_property("always_persist_rendering_state", True)
        self.comp.set_editor_property("texture_target", self.target)
        self.comp.set_editor_property("fov_angle", float(FOV))
        eye, look = unreal.Vector(*EYE), unreal.Vector(*LOOK)
        facing = unreal.MathLibrary.find_look_at_rotation(eye, look)
        self.cap.set_actor_location_and_rotation(eye, facing, False, False)
        # the window looks at her from the same place, for whoever is watching
        unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(eye, facing)

    def alive(self):
        return unreal.SystemLibrary.is_valid(self.cap)

    def show(self, built):
        """Puts the wanted one on the stage (once) and the other away; returns when she was put there."""
        if built not in self.heroes:
            if built:
                actor = self.eas.spawn_actor_from_class(unreal.EditorAssetLibrary.load_blueprint_class(BP), unreal.Vector())
                for c in actor.get_components_by_class(unreal.SkeletalMeshComponent):
                    c.set_forced_lod(1)  # 1 = LOD0
            else:
                sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
                ch = unreal.load_asset("/Game/Characters/Hero/MHC_Hero" + WHO.capitalize())
                assert sub.try_add_object_to_edit(ch)
                sub.assemble_for_preview(character=ch)
                actor = sub.spawn_meta_human_actor(character=ch)
            self.heroes[built] = (actor, time.time())
        for kind, (actor, _) in self.heroes.items():  # the other one goes far below, out of the picture
            actor.set_actor_location(unreal.Vector(0, 0, 0 if kind == built else -50000), False, True)
        return self.heroes[built][1]

    def light(self):
        if os.environ.get("PREVIEW_AS_IS"):
            return
        for name, (lux, rot) in LIGHT.items():
            comp = self.suns[name].get_component_by_class(unreal.DirectionalLightComponent)
            comp.set_editor_property("intensity", float(os.environ.get("PREVIEW_" + name, lux)))
            self.suns[name].set_actor_rotation(rot, False)
        sky = self.sky.get_component_by_class(unreal.SkyLightComponent)
        sky.set_editor_property("intensity", float(os.environ.get("PREVIEW_SKY", "1")))
        pp = self.comp.get_editor_property("post_process_settings")
        for prop, value in (("auto_exposure_min_brightness", 1.0), ("auto_exposure_max_brightness", 1.0),
                            ("auto_exposure_bias", float(os.environ.get("PREVIEW_EV", "0")))):
            pp.set_editor_property("override_" + prop, True)
            pp.set_editor_property(prop, value)
        self.comp.set_editor_property("post_process_settings", pp)


class Shoot:
    def __init__(self, stage, done):
        self.stage, self.done, self.ticks = stage, done, 0
        stage.light()
        self.born = stage.show(BUILT)
        self.handle = unreal.register_slate_post_tick_callback(self.tick)

    def tick(self, _dt):
        try:
            self.ticks += 1
            self.stage.comp.capture_scene()
            if self.ticks < SETTLE or time.time() - self.born < WARM_S:
                return
            unreal.RenderingLibrary.export_render_target(self.stage.world, self.stage.target, str(OUT), "body_ref.png")
            log("SHOT", OUT / "body_ref.png")
            self.stop(None)
        except Exception:
            unreal.log_error(traceback.format_exc())
            self.stop(traceback.format_exc())

    def stop(self, error):
        unreal.unregister_slate_post_tick_callback(self.handle)
        log("SHOT done")
        if self.done:
            self.done(error)
        else:
            unreal.SystemLibrary.quit_editor()


kept = KEPT.state.get("hero_stage_" + WHO) if KEPT else None  # the stage's plain data, so this file as edited works on it
stage = None
if kept:
    stage = Stage.__new__(Stage)
    stage.__dict__ = kept
if stage is None or not stage.alive():
    stage = Stage()
    if KEPT:
        KEPT.state["hero_stage_" + WHO] = stage.__dict__
SHOOT = Shoot(stage, KEPT.defer() if KEPT else None)
