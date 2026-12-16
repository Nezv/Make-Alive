"""P011 (S119): the New Game screen's own ADiceStage with the melee poses, in the editor kept open (the real UDiceWardrobe::Dress, Mutable wardrobe).

  python tools/unreal/live.py run tools/P259_NewGame_WaveTwo/characters/poses/dice_poses_proof.py [SEEDS=1,2,3,4,5,6] [WARM_S=100] [CLOSE=1] --timeout 40

Rolls each seed, waits for the wardrobe, and takes the three together (frames/seed_<n>.png); with CLOSE=1 also each one's upper body close
(frames/seed_<n>_<slot>_close.png) for the hands. Checks: the three poses of a roll differ; the same roll gives the same three twice.
Frames and p011.json go to work/gated/S119/p011/; compose_dice_poses.py makes work/gated/S119/ingame_dice_3x2.png.
Never calls quit_editor (it runs through live.py)."""
import json
import os
import time
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/S119/p011"
FRAMES = OUT / "frames"
FRAMES.mkdir(parents=True, exist_ok=True)
SEEDS = [int(s) for s in os.environ.get("SEEDS", "1,2,3,4,5,6").split(",")]
WARM_S = float(os.environ.get("WARM_S", "100"))
CLOSE = os.environ.get("CLOSE", "0") == "1"
SETTLE = 36
WIDE = {"x": 460.0, "z": 98.0, "fov": 46.0, "size": (1500, 1000)}
KEPT = globals().get("LIVE")
M = {"seeds": {}, "log": []}


def log(*a):
    s = " ".join(str(x) for x in a)
    M["log"].append(s)
    unreal.log("P011 " + s)


class Rig:
    def __init__(self):
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.cap = self.eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector())
        self.comp = self.cap.get_component_by_class(unreal.SceneCaptureComponent2D)
        for k, v in (("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("capture_every_frame", False), ("capture_on_movement", False),
                     ("always_persist_rendering_state", True)):
            self.comp.set_editor_property(k, v)
        pp = self.comp.get_editor_property("post_process_settings")
        for prop, value in (("auto_exposure_min_brightness", 1.0), ("auto_exposure_max_brightness", 1.0), ("auto_exposure_bias", 0.0)):
            pp.set_editor_property("override_" + prop, True)
            pp.set_editor_property(prop, value)
        self.comp.set_editor_property("post_process_settings", pp)
        self.size = None
        self.target = None

    def frame(self, y, spec):
        if self.size != spec["size"]:
            self.size = spec["size"]
            self.target = unreal.RenderingLibrary.create_render_target2d(self.world, self.size[0], self.size[1], unreal.TextureRenderTargetFormat.RTF_RGBA8)
            self.comp.set_editor_property("texture_target", self.target)
        self.comp.set_editor_property("fov_angle", spec["fov"])
        eye, at = unreal.Vector(spec["x"], y, spec["z"]), unreal.Vector(0, y, spec["z"])
        rot = unreal.MathLibrary.find_look_at_rotation(eye, at)
        self.cap.set_actor_location_and_rotation(eye, rot, False, False)
        unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(eye, rot)

    def shoot(self, name):
        self.comp.capture_scene()
        unreal.RenderingLibrary.export_render_target(self.world, self.target, str(FRAMES), name + ".png")


def clear_old_stages(rig):
    """The editor is kept open between runs: a stage left by an earlier run (its three people, the stage's five lights at (0, 0, 400), a capture) would stand in the picture."""
    n = 0
    for old in rig.eas.get_all_level_actors():
        gone = isinstance(old, (unreal.DiceStage, unreal.SceneCapture2D)) and old != rig.cap
        if isinstance(old, unreal.DiceStage):
            for person in old.get_people():
                if person:
                    person.destroy_actor()
        if isinstance(old, unreal.DirectionalLight):
            at = old.get_actor_location()
            gone = abs(at.x) < 0.1 and abs(at.y) < 0.1 and abs(at.z - 400.0) < 0.1
        if gone:
            old.destroy_actor()
            n += 1
    log("cleared", n, "leftover actors")


def sequence():
    rig = Rig()
    clear_old_stages(rig)
    for cmd in ("r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.Streaming.PoolSize 4000", "MA.Clothes 3", "MA.MenuPoses 1"):
        unreal.SystemLibrary.execute_console_command(rig.world, cmd)
    for s in "FM":  # a fresh editor session has the COs uncompiled
        co = unreal.load_asset("/Game/Authored/Characters/Mutable/CO_Survivor_Pilot_%s" % s)
        t0 = time.time()
        log("compile", s, unreal.MutableGraphLib.compile_now(co, False), "%.1fs" % (time.time() - t0))
    stage = rig.eas.spawn_actor_from_class(unreal.DiceStage, unreal.Vector(0, 0, 0))
    if not stage.build_and_roll(SEEDS[0]):
        raise RuntimeError("the dice stage did not build (her model is not in this build)")
    born = time.time()
    while time.time() - born < WARM_S:  # hair and the wardrobe's first update
        rig.frame(0.0, WIDE)
        rig.comp.capture_scene()
        yield 1

    def wait_updates():
        t0 = time.time()
        while time.time() - t0 < 150:
            if not any((p.get_component_by_class(unreal.MutableWardrobeComponent) or None) and p.get_component_by_class(unreal.MutableWardrobeComponent).is_updating()
                       for p in stage.get_people()):
                break
            yield 1
        t2 = time.time()
        while time.time() - t2 < 4.0:
            yield 1

    def poses():
        return [stage.pose_of(i) for i in range(3)]

    for seed in SEEDS:
        stage.reroll(seed)
        yield from wait_updates()
        first = poses()
        sexes = ["M" if "Male" in p.get_class().get_name() and "Female" not in p.get_class().get_name() else "F" for p in stage.get_people()]
        M["seeds"][str(seed)] = {"poses_11_20": [n + 11 for n in first], "sexes": sexes}
        log("seed", seed, sexes, [n + 11 for n in first], "distinct" if len(set(first)) == 3 and min(first) >= 0 else "NOT DISTINCT")
        for _ in range(SETTLE):
            rig.frame(0.0, WIDE)
            rig.comp.capture_scene()
            yield 1
        rig.shoot("seed_%d" % seed)
        if CLOSE:
            for slot in range(3):
                y = (1 - slot) * 105.0
                for _ in range(SETTLE):
                    rig.frame(y, {"x": 250.0, "z": 120.0, "fov": 40.0, "size": (1000, 1000)})
                    rig.comp.capture_scene()
                    yield 1
                rig.shoot("seed_%d_%d_close" % (seed, slot))
    # the same roll again gives the same three
    stage.reroll(SEEDS[0])
    again = poses()
    M["deterministic"] = again == [p + 0 for p in [(M["seeds"][str(SEEDS[0])]["poses_11_20"][i] - 11) for i in range(3)]]
    log("same roll again", [n + 11 for n in again], "same" if M["deterministic"] else "DIFFERENT")


done = KEPT.defer()
gen = sequence()
handle = {}


def finish(error=None):
    unreal.unregister_slate_post_tick_callback(handle["h"])
    (OUT / "p011.json").write_text(json.dumps(M, indent=1), encoding="utf-8")
    done(error)


def tick(_dt):
    try:
        next(gen)
    except StopIteration:
        log("done")
        finish()
    except Exception:
        t = traceback.format_exc()
        unreal.log_error(t)
        finish(t)


handle["h"] = unreal.register_slate_post_tick_callback(tick)
