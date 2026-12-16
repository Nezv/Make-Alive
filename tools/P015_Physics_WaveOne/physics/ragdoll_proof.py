"""P019 (PHYS-05): assigns PA_MetaHuman_Human to the MetaHuman body meshes and proves the ragdoll in a Simulate-in-Editor run.

  python tools/unreal/live.py run tools/P015_Physics_WaveOne/physics/ragdoll_proof.py [ONLY=Female|Male] [SKIP_SHOTS=1]

Needs the module MakeAlive compiled with Physics/* (P017, P018) and PA_MetaHuman_Human built (P017). In the open editor:
  1. physics_asset = PA_MetaHuman_Human on SKM_MHC_Hero{Female,Male}_BodyMesh, saved (those meshes are rebuilt by -Hero: run this again after it);
  2. a throw-away level (/Game/Maps/P019_RagdollProof, disposable folder) with a floor (MA_SimpleWorld), lights, one SkeletalMeshActor per
     body carrying UMAPhysicalHitReactionComponent + UMARagdollComponent, and a scene capture per body;
  3. Simulate in Editor: a shoulder hit (flinch), then a lethal hit (mid-fall), then the settled, sleep-frozen corpse. Pictures go to
     work/gated/physics/parts/<Who>_<stage>.png (ragdoll_sheet.py joins them into ragdoll_proof_3x2.png); the numbers (flinch
     excursion, return to the animated pose, bone lengths against the reference pose, time to freeze, pose drift after the freeze) go to
     work/gated/physics/ragdoll_proof.md.
Never calls quit_editor (it runs through live.py)."""
import os
import time
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/physics"
PARTS = OUT / "parts"
LEVEL = "/Game/Maps/P019_RagdollProof"
FAR = unreal.Vector(40000.0, 40000.0, 0.0)  # far from the origin, where other scripts of the shared live editor place their actors
PA = {"Female": "/Game/Authored/Physics/PA_MetaHuman_Human", "Male": "/Game/Authored/Physics/PA_MetaHuman_Human_Male"}
MESH = "/Game/Characters/Hero/MetaHumans/MHC_Hero%s/Body/SKM_MHC_Hero%s_BodyMesh"
WHO = [w for w in ("Female", "Male") if os.environ.get("ONLY", w) == w]
LIMBS = [("upperarm_l", "lowerarm_l"), ("lowerarm_l", "hand_l"), ("upperarm_r", "lowerarm_r"), ("lowerarm_r", "hand_r"),
         ("thigh_l", "calf_l"), ("calf_l", "foot_l"), ("thigh_r", "calf_r"), ("calf_r", "foot_r"),
         ("pelvis", "spine_02"), ("spine_02", "spine_04"), ("spine_04", "neck_01"), ("neck_01", "head")]
FLINCH_BONES = ("upperarm_l", "lowerarm_l", "hand_l", "spine_04", "head")
REPORT = []


def say(msg):
    REPORT.append(msg)
    unreal.log("P019 " + msg)


def vec(v):
    return "(%.1f, %.1f, %.1f)" % (v.x, v.y, v.z)


def dist(a, b):
    return (a - b).length()


# ---------------------------------------------------------------------------------------------------------------------
# 1. the physics asset onto the meshes

def assign_physics_asset():
    for who in ("Female", "Male"):
        pa = unreal.load_asset(PA[who])
        if pa is None:
            raise RuntimeError("no " + PA[who])
        mesh = unreal.load_asset(MESH % (who, who))
        if mesh is None:
            say("(no %s body mesh)" % who)
            continue
        mesh.set_editor_property("physics_asset", pa)
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)
        back = unreal.load_asset(MESH % (who, who)).get_editor_property("physics_asset")
        say("%s body mesh physics_asset = %s" % (who, back.get_path_name() if back else None))
        if back is None or back.get_path_name().split(".")[0] != PA[who]:
            raise RuntimeError("physics asset did not stick on " + who)


# ---------------------------------------------------------------------------------------------------------------------
# 2. the set

BP_DIR, BP_NAME = "/Game/Maps/P019", "BP_P019_Dummy"


def make_dummy_blueprint():
    """A SkeletalMeshActor blueprint with the two game components (Python cannot add components to a placed actor)."""
    path = "%s/%s" % (BP_DIR, BP_NAME)
    if unreal.EditorAssetLibrary.does_asset_exist(path):  # never deleted from the editor (a delete of a referenced asset waits on a dialog)
        return unreal.EditorAssetLibrary.load_blueprint_class(path)
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", unreal.SkeletalMeshActor)
    bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(BP_NAME, BP_DIR, unreal.Blueprint, factory)
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    root = sds.k2_gather_subobject_data_for_blueprint(bp)[0]
    for cls in (unreal.MARagdollComponent, unreal.MAPhysicalHitReactionComponent):
        params = unreal.AddNewSubobjectParams(parent_handle=root, new_class=cls, blueprint_context=bp)
        handle, fail = sds.add_new_subobject(params)
        if str(fail):
            raise RuntimeError("could not add %s: %s" % (cls.__name__, fail))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    return bp.generated_class()

def build_set():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    name = LEVEL + time.strftime("_%H%M%S")  # a new file each run: new_level refuses an existing one
    if not les.new_level(name):
        raise RuntimeError("new_level failed for " + name)
    for old in (ROOT / "unreal/Content/Maps").glob("P019_RagdollProof_*.umap"):  # earlier runs' levels, none of them open now
        if old.stem != name.rsplit("/", 1)[1]:
            old.unlink()
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    dummy = make_dummy_blueprint()

    floor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(FAR.x, FAR.y, -5))
    floor.set_actor_scale3d(unreal.Vector(40, 40, 0.1))
    floor.static_mesh_component.set_static_mesh(cube)
    floor.static_mesh_component.set_collision_profile_name("MA_SimpleWorld")
    floor.set_actor_label("P019_Floor")
    try:
        m = floor.static_mesh_component.create_dynamic_material_instance(0, unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
        m.set_vector_parameter_value("Color", unreal.LinearColor(0.16, 0.16, 0.17, 1))
    except Exception as e:  # the floor stays the default grey
        say("floor colour: %r" % e)

    def rect(loc, intensity, w, h, target):
        a = eas.spawn_actor_from_class(unreal.RectLight, unreal.Vector(*loc))
        a.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*loc), unreal.Vector(*target)), False)
        c = a.get_component_by_class(unreal.RectLightComponent)
        c.set_editor_property("source_width", w)
        c.set_editor_property("source_height", h)
        c.set_editor_property("intensity", intensity)
        c.set_editor_property("attenuation_radius", 1600.0)
        return a

    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(FAR.x, FAR.y, 400))
    sun.set_actor_rotation(unreal.Rotator(roll=0, pitch=-50, yaw=-35), False)
    sun.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("intensity", 4.0)
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(FAR.x, FAR.y, 300))
    sky.get_component_by_class(unreal.SkyLightComponent).set_editor_property("intensity", 0.6)

    for i, who in enumerate(WHO):
        origin = unreal.Vector(FAR.x, FAR.y + 700.0 * i, 0)
        actor = eas.spawn_actor_from_class(dummy, origin)
        actor.set_actor_label("P019_" + who)
        actor.tags = [unreal.Name("P019_" + who)]
        comp = actor.skeletal_mesh_component
        comp.set_editor_property("skeletal_mesh_asset", unreal.load_asset(MESH % (who, who)))
        comp.set_collision_profile_name("MA_HitboxMesh")
        rect((origin.x + 300, origin.y - 250, 330), 8.0, 200, 200, (origin.x, origin.y, 60))
        rect((origin.x - 320, origin.y + 260, 260), 4.0, 160, 160, (origin.x, origin.y, 60))

        rt = unreal.RenderingLibrary.create_render_target2d(world, 1080, 810, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, origin)
        cap.set_actor_label("P019_Cap_" + who)
        cap.tags = [unreal.Name("P019_Cap_" + who)]
        cc = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
        cc.set_editor_property("texture_target", rt)
        cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cc.set_editor_property("capture_every_frame", False)
        cc.set_editor_property("capture_on_movement", False)
        pp = cc.get_editor_property("post_process_settings")
        pp.override_auto_exposure_method = True
        pp.auto_exposure_method = unreal.AutoExposureMethod.AEM_MANUAL
        pp.override_auto_exposure_bias = True
        pp.auto_exposure_bias = 1.0
        cc.set_editor_property("post_process_settings", pp)


# ---------------------------------------------------------------------------------------------------------------------
# 3. the run (tick-driven: Simulate in Editor takes real time)

class Run:
    def __init__(self, done):
        self.done = done
        self.world = None
        self.t0 = None
        self.stage = 0
        self.mark = 0.0
        self.who = {}
        self.started = time.time()
        self.handle = unreal.register_slate_post_tick_callback(self.tick)

    def finish(self, error=None):
        try:
            unreal.unregister_slate_post_tick_callback(self.handle)
        except Exception:
            pass
        try:
            unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
        except Exception:
            pass
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "ragdoll_proof.md").write_text("\n".join(["# P019 ragdoll proof", "", "```"] + REPORT + ["```"]), encoding="utf-8")
        self.done(error)

    def now(self):
        return unreal.GameplayStatics.get_time_seconds(self.world)

    def find(self):
        found = {}
        for a in unreal.GameplayStatics.get_all_actors_of_class(self.world, unreal.SkeletalMeshActor):
            for who in WHO:
                if unreal.Name("P019_" + who) in a.tags:
                    found[who] = {"actor": a, "mesh": a.skeletal_mesh_component,
                                  "ragdoll": None, "react": None}
        for a in unreal.GameplayStatics.get_all_actors_of_class(self.world, unreal.SceneCapture2D):
            for who in WHO:
                if who in found and unreal.Name("P019_Cap_" + who) in a.tags:
                    found[who]["cap"] = a
                    found[who]["cc"] = a.get_component_by_class(unreal.SceneCaptureComponent2D)
        return found

    def pose(self, who):
        mesh = self.who[who]["mesh"]
        names = set(b for pair in LIMBS for b in pair) | {"ball_l", "foot_l"}
        return {b: mesh.get_socket_location(b) for b in names}

    def shoot(self, who, label, look_z=90.0):
        d = self.who[who]
        loc = d["mesh"].get_socket_location("pelvis")
        side = d["side"]
        eye = unreal.Vector(loc.x + side.x * 430, loc.y + side.y * 430, 130)
        look = unreal.Vector(loc.x, loc.y, look_z)
        d["cap"].set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, look), False, False)
        d["cc"].set_editor_property("fov_angle", 42.0)
        d["cc"].capture_scene()
        unreal.RenderingLibrary.export_render_target(self.world, d["cc"].get_editor_property("texture_target"), str(PARTS), "%s_%s.png" % (who, label))
        say("%s: shot %s" % (who, label))

    def tick(self, _dt):
        try:
            self.step()
        except Exception:
            err = traceback.format_exc()
            unreal.log_error(err)
            say("FAILED " + err.strip().splitlines()[-1])
            self.finish(err)

    def step(self):
        if time.time() - self.started > 300:
            raise RuntimeError("proof ran over 300 s (stage %d)" % self.stage)
        if self.world is None:
            w = unreal.EditorLevelLibrary.get_game_world()
            if w is None:
                return
            self.world = w
            self.who = self.find()
            if len(self.who) != len(WHO) or any("cc" not in v for v in self.who.values()):
                raise RuntimeError("the simulate world has %s" % list(self.who))
            floors = [a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.StaticMeshActor) if a.get_actor_label() == "P019_Floor"]
            for who, d in self.who.items():
                # only the floor and this body are drawn: the live editor is shared, other scripts' actors may stand in the level
                d["cc"].set_editor_property("primitive_render_mode", unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
                for a in floors + [d["actor"]]:
                    d["cc"].show_only_actor_components(a, False)
                d["ragdoll"] = d["actor"].get_component_by_class(unreal.MARagdollComponent)
                d["react"] = d["actor"].get_component_by_class(unreal.MAPhysicalHitReactionComponent)
                if d["ragdoll"] is None or d["react"] is None:
                    raise RuntimeError("%s has no game components: %s / %s" % (who, d["ragdoll"], d["react"]))
                for env, prop in (("SETTLE_ANG", "settle_angular_speed_deg"), ("SETTLE_LIN", "settle_linear_speed")):  # tuning experiments
                    if os.environ.get(env):
                        d["ragdoll"].set_editor_property(prop, float(os.environ[env]))
                        say("%s: %s = %s" % (who, prop, os.environ[env]))
            unreal.SystemLibrary.execute_console_command(w, "r.Streaming.FullyLoadUsedTextures 1")
            unreal.SystemLibrary.execute_console_command(w, "r.ForceLOD 0")
            self.t0 = self.now()
            return
        t = self.now() - self.t0
        if self.stage == 0:  # let textures and physics settle
            if t < 3.0:
                return
            for who, d in self.who.items():
                p = self.pose(who)
                fwd = p["ball_l"] - p["foot_l"]
                fwd = unreal.Vector(fwd.x, fwd.y, 0)
                fwd = fwd / max(fwd.length(), 1e-3)
                d["fwd"] = fwd
                d["side"] = unreal.Vector(-fwd.y, fwd.x, 0)  # the character's left: the camera looks at the hit shoulder from there
                d["rest"] = p
                d["lengths0"] = {a: dist(p[a], p[b]) for a, b in LIMBS}
                pa = d["mesh"].get_editor_property("skeletal_mesh_asset").get_editor_property("physics_asset")
                say("%s: facing %s, physics asset %s, collision profile %s" % (who, vec(fwd), pa.get_name() if pa else None, d["mesh"].get_collision_profile_name()))
                self.shoot(who, "0_idle")
            self.mark = t
            self.stage = 1
        elif self.stage == 1:  # shoulder hit: the flinch
            for who, d in self.who.items():
                d["react"].react_to_hit(unreal.Name("upperarm_l"), d["fwd"] * -1100.0 + d["side"] * -250.0)
                d["flinch_t"] = self.now()
                d["max_move"] = 0.0
                d["flinch_shot"] = False
            self.mark = t
            self.stage = 2
        elif self.stage == 2:  # excursion every frame, the picture at 0.07 s
            for who, d in self.who.items():
                p = self.pose(who)
                move = max(dist(p[b], d["rest"][b]) for b in FLINCH_BONES)
                d["max_move"] = max(d["max_move"], move)
                if not d["flinch_shot"] and self.now() - d["flinch_t"] >= 0.07:
                    d["flinch_shot"] = True
                    d["shot_move"] = move
                    self.shoot(who, "1_flinch", 120.0)
            if t - self.mark >= 1.2:
                for who, d in self.who.items():
                    p = self.pose(who)
                    back = max(dist(p[b], d["rest"][b]) for b in FLINCH_BONES)
                    say("%s: flinch reacting=%s, max bone excursion %.1f cm (%.1f cm at the picture), %.2f cm off the animated pose 1.2 s later" % (
                        who, d["react"].is_reacting(), d["max_move"], d.get("shot_move", -1.0), back))
                    if d["max_move"] < 1.0:
                        say("%s: WARNING the shoulder hit moved nothing: no flinch" % who)
                self.mark = t
                self.stage = 3
        elif self.stage == 3:  # lethal hit in the chest
            for who, d in self.who.items():
                d["ragdoll"].start_ragdoll(unreal.Name("spine_04"), d["fwd"] * -1800.0)
                d["death_t"] = self.now()
                d["shots"] = set()
                d["freeze_t"] = None
                say("%s: start_ragdoll, ragdolling=%s" % (who, d["ragdoll"].is_ragdolling()))
            self.mark = t
            self.stage = 4
        elif self.stage == 4:  # mid-fall at 0.55 s, then until frozen (or 22 s)
            alive = False
            for who, d in self.who.items():
                age = self.now() - d["death_t"]
                if d["freeze_t"] is None and age >= d.get("log_at", 1.0):  # which bone is still moving, every second
                    d["log_at"] = age + 1.0
                    p = self.pose(who)
                    prev, prev_t = d.get("prev", (p, age - 1.0))
                    speeds = sorted(((dist(p[b], prev[b]) / max(age - prev_t, 1e-3), b) for b in p), reverse=True)
                    d["prev"] = (p, age)
                    spin = sorted(((d["mesh"].get_physics_angular_velocity_in_degrees(unreal.Name(b)).length(), b) for pair in LIMBS for b in pair), reverse=True)
                    vel = sorted(((d["mesh"].get_physics_linear_velocity(unreal.Name(b)).length(), b) for pair in LIMBS for b in pair), reverse=True)
                    say("%s: t=%.1f s ragdolling=%s settled %.1f s, bone drift cm/s: %s; instant body speed cm/s: %s; spin deg/s: %s" % (
                        who, age, d["ragdoll"].is_ragdolling(), d["ragdoll"].get_settled_seconds(), ", ".join("%s %.1f" % (b, v) for v, b in speeds[:2]),
                        ", ".join("%s %.1f" % (b, v) for v, b in vel[:3]), ", ".join("%s %.1f" % (b, v) for v, b in spin[:3])))
                if "fall" not in d["shots"] and age >= 0.55:
                    d["shots"].add("fall")
                    self.shoot(who, "2_fall", 90.0)
                if d["ragdoll"].is_frozen():
                    if d["freeze_t"] is None:
                        d["freeze_t"] = age
                        d["frozen_pose"] = self.pose(who)
                        self.shoot(who, "3_settled", 40.0)
                else:
                    alive = True
            if not alive:
                self.mark = t
                self.stage = 5
            elif t - self.mark > 22.0:
                for who, d in self.who.items():
                    if d["freeze_t"] is None:
                        say("%s: WARNING never froze in 22 s (settled %.1f s)" % (who, d["ragdoll"].get_settled_seconds()))
                        d["frozen_pose"] = self.pose(who)
                        self.shoot(who, "3_settled", 40.0)
                self.mark = t
                self.stage = 5
        elif self.stage == 5:  # after the freeze: drift and bone lengths
            if t - self.mark < 2.0:
                return
            bad = False
            for who, d in self.who.items():
                p = self.pose(who)
                drift = max(dist(p[b], d["frozen_pose"][b]) for b in d["frozen_pose"])
                worst, worst_pair = 0.0, ""
                for a, b in LIMBS:
                    ratio = abs(dist(p[a], p[b]) - d["lengths0"][a]) / max(d["lengths0"][a], 1e-3)
                    if ratio > worst:
                        worst, worst_pair = ratio, "%s->%s" % (a, b)
                say("%s: frozen after %s s of ragdoll, pose drift in the 2 s after the freeze %.3f cm, "
                    "worst limb length change %.2f %% (%s), pelvis at %s" % (
                        who, ("%.2f" % d["freeze_t"]) if d["freeze_t"] is not None else "never",
                        drift, worst * 100.0, worst_pair, vec(p["pelvis"])))
                if d["freeze_t"] is None or drift > 0.05 or worst > 0.03:
                    bad = True
            say("RESULT: " + ("FAIL" if bad else "PASS"))
            self.finish("proof failed: see ragdoll_proof.md" if bad else None)


def main():
    PARTS.mkdir(parents=True, exist_ok=True)
    assign_physics_asset()
    if os.environ.get("SKIP_SHOTS"):
        return None
    build_set()
    finish = LIVE.defer()
    LIVE.state["p019_run"] = Run(finish)  # the tick callback holds it; the state keeps it alive
    unreal.EditorLevelLibrary.editor_play_simulate()
    return None


try:
    error = main()
except Exception:
    error = traceback.format_exc()
    unreal.log_error(error)
if error:
    raise RuntimeError(error)
