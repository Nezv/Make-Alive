"""HS01: the new-game screen's own ADiceStage (the real UDiceWardrobe::Dress) with Astra's hair, wave 2's body and skin, in the editor kept open.

  python tools/unreal/live.py run tools/P155_Hair_WaveTwo/hair_swap/dice_shots.py [SEEDS=1,2,3] [WARM_S=40] [PICK=<seed>:<slot>,...] --timeout 40

For every seed: logs per person (sex, hair style, hair tone, body skin map, skin multiplier) into work/gated/hair_swap/rolls.json and
shoots the three together (frames/seed_<n>_wide.png). With PICK it also shoots those people alone, head to waist (frames/<seed>_<slot>_head.png)
and whole (frames/<seed>_<slot>_full.png). tools/P155_Hair_WaveTwo/hair_swap/compose.py makes the 3x2 sheets from the picks.
Never calls quit_editor (it runs through live.py)."""
import json
import os
import time
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/hair_swap"
FRAMES = OUT / "frames"
FRAMES.mkdir(parents=True, exist_ok=True)
SEEDS = [int(s) for s in os.environ.get("SEEDS", "1,2,3").split(",")]
WARM_S = float(os.environ.get("WARM_S", "40"))
PICK = [tuple(int(v) for v in p.split(":")) for p in os.environ.get("PICK", "").split(",") if p]
SETTLE = 30
WIDE = {"x": 460.0, "z": 98.0, "fov": 46.0, "size": (1500, 1000)}
KEPT = globals().get("LIVE")
M = {"rolls": {}, "log": []}


def log(*a):
    s = " ".join(str(x) for x in a)
    M["log"].append(s)
    unreal.log("HS01 " + s)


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

    def frame(self, y, spec, yaw_look=0.0):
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


def part(person, name):
    for c in person.get_components_by_class(unreal.SkeletalMeshComponent):
        if c.get_name() == name:
            return c
    return None


def describe(person):
    cls = person.get_class().get_name()
    d = {"sex": "M" if ("Male" in cls and "Female" not in cls) else "F"}
    hair = part(person, "HairMesh")
    if hair and hair.get_skeletal_mesh_asset():
        d["hair"] = hair.get_skeletal_mesh_asset().get_name()
        d["hair_visible"] = bool(hair.is_visible())
        mat = hair.get_material(0)
        if mat:
            try:
                d["hair_tone"] = [round(mat.get_scalar_parameter_value(n), 2) for n in ("hairMelanin", "hairRedness", "WhiteAmount")]
            except Exception:
                pass
    body = part(person, "Body")
    if body:
        d["body_mesh"] = body.get_skeletal_mesh_asset().get_name() if body.get_skeletal_mesh_asset() else None
        mat = body.get_material(0)
        if mat:
            d["body_mat"] = mat.get_name()
            try:
                p = mat.get_vector_parameter_value("Basecolor Global Multiply Post-Bake")
                d["skin_mul"] = [round(p.r, 2), round(p.g, 2), round(p.b, 2)]
            except Exception:
                pass
    groom = [c.get_name() for c in person.get_components_by_class(unreal.GroomComponent) if c.is_visible()]
    d["visible_grooms"] = groom
    return d


def sequence():
    rig = Rig()
    clear_old_stages(rig)
    for cmd in ("r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.Streaming.PoolSize 4000", "MA.MenuPoses 0", "MA.BodyW2 1"):
        unreal.SystemLibrary.execute_console_command(rig.world, cmd)
    stage = rig.eas.spawn_actor_from_class(unreal.DiceStage, unreal.Vector(0, 0, 0))
    if not stage.build_and_roll(SEEDS[0]):
        raise RuntimeError("the dice stage did not build (her model is not in this build)")
    born = time.time()
    while time.time() - born < WARM_S:
        rig.frame(0.0, WIDE)
        rig.comp.capture_scene()
        yield 1

    def settle(y, spec):
        for _ in range(SETTLE):
            rig.frame(y, spec)
            rig.comp.capture_scene()
            yield 1

    for seed in SEEDS:
        stage.reroll(seed)
        for _ in range(60):
            yield 1
        people = stage.get_people()
        M["rolls"][str(seed)] = [describe(p) for p in people]
        log("seed", seed, json.dumps(M["rolls"][str(seed)]))
        yield from settle(0.0, WIDE)
        rig.shoot("seed_%d_wide" % seed)
        for sd, slot in PICK:
            if sd != seed:
                continue
            y = (1 - slot) * 105.0
            # head to waist: the head's height is about 160 cm for a woman, 170 for a man
            head = {"x": 190.0, "z": 135.0, "fov": 34.0, "size": (1000, 1000)}
            full = {"x": 340.0, "z": 92.0, "fov": 27.0, "size": (1000, 1500)}
            yield from settle(y, head)
            rig.shoot("%d_%d_head" % (seed, slot))
            yield from settle(y, full)
            rig.shoot("%d_%d_full" % (seed, slot))


done = KEPT.defer()
gen = sequence()
handle = {}


def finish(error=None):
    unreal.unregister_slate_post_tick_callback(handle["h"])
    (OUT / "rolls.json").write_text(json.dumps(M, indent=1), encoding="utf-8")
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
