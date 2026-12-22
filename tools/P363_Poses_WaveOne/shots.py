"""P363: every pose on the dice screen's own people (ADiceStage, dressed by the wardrobe), her and him, from the front. In the editor kept open:

    python tools/unreal/live.py run tools/P363_Poses_WaveOne/shots.py [SEED=1] [ONLY=name,name] [WARM_S=100] [HALF=her] --timeout 40

Pictures: work/gated/P363/game/<her|his>/<name>.jpg. Checks each clip: the bones stand where build_poses.py put them, and over the loop
the feet do not slide and the second hand stays on the weapon. Then: python tools/P363_Poses_WaveOne/sheet.py"""
import json
import os
import time
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/P363/game"
DOC = json.loads((ROOT / "work/gated/P363/build/poses.json").read_text())
ONLY = [n for n in os.environ.get("ONLY", "").split(",") if n]
SEED, WARM = int(os.environ.get("SEED", "1")), float(os.environ.get("WARM_S", "100"))
SIZE = (520, 900)
KEPT = globals().get("LIVE")
report = {}


def log(*a):
    unreal.log("P363 " + " ".join(str(x) for x in a))


def part(person, name):
    return next((c for c in person.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == name), None)


def at(body, bone):
    v = body.get_socket_transform(bone, unreal.RelativeTransformSpace.RTS_COMPONENT).translation
    return [v.x, v.y, v.z]


def far(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def sequence():
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for old in actors.get_all_level_actors():
        if isinstance(old, unreal.DiceStage):
            for person in old.get_people():
                if person:
                    person.destroy_actor()
        if isinstance(old, (unreal.DiceStage, unreal.SceneCapture2D)):
            old.destroy_actor()
    for cmd in ("r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.Streaming.PoolSize 4000", "MA.Clothes 3", "MA.MenuPoses 0"):
        unreal.SystemLibrary.execute_console_command(world, cmd)
    for s in "FM":
        unreal.MutableGraphLib.compile_now(unreal.load_asset("/Game/Authored/Characters/Mutable/CO_Survivor_Pilot_%s" % s), False)
    cap = actors.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector())
    comp = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
    for k, v in (("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("capture_every_frame", False), ("capture_on_movement", False), ("always_persist_rendering_state", True), ("fov_angle", 8.6)):
        comp.set_editor_property(k, v)
    pp = comp.get_editor_property("post_process_settings")
    for prop, value in (("auto_exposure_min_brightness", 1.0), ("auto_exposure_max_brightness", 1.0), ("auto_exposure_bias", 2.4)):
        pp.set_editor_property("override_" + prop, True)
        pp.set_editor_property(prop, value)
    comp.set_editor_property("post_process_settings", pp)
    target = unreal.RenderingLibrary.create_render_target2d(world, SIZE[0], SIZE[1], unreal.TextureRenderTargetFormat.RTF_RGBA8)
    comp.set_editor_property("texture_target", target)
    stage = actors.spawn_actor_from_class(unreal.DiceStage, unreal.Vector(0, 0, 0))

    def look(person):
        y = person.get_actor_location().y
        eye = unreal.Vector(862, y, 96)
        cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, unreal.Vector(0, y, 92)), False, False)

    if not stage.build_and_roll(SEED):
        raise RuntimeError("the dice stage did not build")

    def sexes():
        return ["his" if "Male" in p.get_class().get_name() and "Female" not in p.get_class().get_name() else "her" for p in stage.get_people()]
    seed = SEED
    while len(set(sexes())) < 2:
        seed += 1
        stage.reroll(seed)
        yield 5
    log("seed", seed, sexes())
    t0 = time.time()
    while time.time() - t0 < WARM:
        look(stage.get_people()[0])
        comp.capture_scene()
        yield 1
    people = {}
    for who, person in zip(sexes(), stage.get_people()):
        people.setdefault(who, person)
    t0 = time.time()
    while time.time() - t0 < 150 and any(c and c.is_updating() for c in (p.get_component_by_class(unreal.MutableWardrobeComponent) for p in stage.get_people())):
        yield 1
    yield 60
    chosen = unreal.load_asset("/Game/Authored/Data/Survivors/DA_PoseSet")
    names = [str(p.get_editor_property("name")) for p in chosen.get_editor_property("poses")]
    things = []
    for who in ("her", "his"):
        person, folder = people[who], OUT / who
        folder.mkdir(parents=True, exist_ok=True)
        body = part(person, "MenuDriver") or part(person, "Body")
        body.set_update_animation_in_editor(True)
        lib = unreal.EditorAssetLibrary
        native = lib.load_asset("/Game/Characters/Hero/MetaHumans/MHC_Hero%s/Body/SKM_MHC_Hero%s_BodyMesh" % (("Female",) * 2 if who == "her" else ("Male",) * 2))
        log(who, "wears", body.get_name(), body.get_skeletal_mesh_asset().get_path_name(), "bounds", body.get_skeletal_mesh_asset().get_bounds().box_extent, "native", native.get_bounds().box_extent)
        for b in ("pelvis", "spine_03", "neck_01", "head", "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "thigh_l", "calf_l", "foot_l"):
            log(who, "bone", b, "now", [round(v, 2) for v in body.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_PARENT_BONE_SPACE).translation.to_tuple()])
        for other in stage.get_people():
            other.set_actor_hidden_in_game(other != person)
        look(person)
        for pose in DOC["poses"]:
            n = pose["name"]
            if ONLY and n not in ONLY:
                continue
            for t in things:
                t.destroy_component(t)
            things = list(chosen.stand(body, names.index(n), who == "his", 0.0))
            yield 2
            want = pose["clips"][who]["at"]
            off = {b: round(far(at(body, b), want[b]), 2) for b in want}
            main = str(pose["items"][who][0]["bone"]) if pose["items"][who] else ""
            slide = grip = 0.0
            if main:
                rel = lambda: far(at(body, "hand_l"), at(body, "hand_r"))
                start = rel()
            foot = {b: at(body, b) for b in ("foot_l", "foot_r")}
            for k in range(1, 8):
                body.set_position(k * 1.0, False)
                yield 1
                slide = max(slide, *(far(at(body, b), foot[b]) for b in foot))
                if main and pose["hands"] == 2:
                    grip = max(grip, abs(rel() - start))
            body.set_position(0.0, False)
            for _ in range(12):
                comp.capture_scene()
                yield 1
            unreal.RenderingLibrary.export_render_target(world, target, str(folder), n + ".png")
            report["%s %s" % (n, who)] = {"off_cm": off, "slide_cm": round(slide, 2), "grip_cm": round(grip, 2), "things": len(things)}
            log(who, n, "off", max(off.values()), off if max(off.values()) > 0.5 else "", "slide", round(slide, 2), "grip", round(grip, 2), "things", len(things))
    (OUT / "report.json").write_text(json.dumps(report, indent=1))
    for p in stage.get_people():
        p.destroy_actor()
    stage.destroy_actor()
    cap.destroy_actor()
    log("done", len(report), "pictures; worst off", max(max(r["off_cm"].values()) for r in report.values()), "slide", max(r["slide_cm"] for r in report.values()), "grip", max(r["grip_cm"] for r in report.values()))


steps, wait, finish = sequence(), [0], KEPT.defer() if KEPT else None


def tick(_dt):
    if steps.gi_running:  # building the stage pumps Slate itself
        return
    if wait[0] > 0:
        wait[0] -= 1
        return
    try:
        wait[0] = (next(steps) or 1) - 1
    except StopIteration:
        unreal.unregister_slate_post_tick_callback(handle)
        finish and finish()
    except Exception as e:  # noqa: BLE001: said in the log, then the editor is free again
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.log_error("P363 " + repr(e))
        finish and finish(repr(e))


handle = unreal.register_slate_post_tick_callback(tick)
