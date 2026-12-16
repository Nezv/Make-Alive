"""P032 (PHYS-18): functional torture run of the physics overhaul, in the open editor (Simulate in Editor).

  python tools/unreal/live.py run tools/P015_Physics_WaveOne/physics/verify_physics_overhaul.py [SKIP_SHOTS=1]

A throw-away level (/Game/Maps/P032_*, file removed on the next run) far from the origin holds: stairs, a sedan wreck, a walled room with a
door and a window pane, clutter, and wood / metal / concrete / glass target panels. 25 MetaHuman ragdolls (13 women, 12 men) are dropped
onto the stairs, the wreck and into the room; a SurvivorCharacter sprints into the door (barge); bursts are fired (UMABallisticsSubsystem
.fire_bullet, 8 rounds each, one per tick) at wood, metal, concrete, the glass pane (window shatter) and the clutter.
Pictures -> work/gated/physics/parts_p032/*.png, numbers -> work/gated/physics/report.md (sheet: verify_sheet.py is folded into
this script's last step: physics_overhaul_4x2.png). Every Chaos / frame number is taken in the laptop's Quiet power mode: NOT comparable.
Never calls quit_editor."""
import math
import os
import random
import time
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/physics"
PARTS = OUT / "parts_p032"
FAR = unreal.Vector(-60000.0, 60000.0, 0.0)  # this script's own corner of the shared editor
MESH = "/Game/Characters/Hero/MetaHumans/MHC_Hero%s/Body/SKM_MHC_Hero%s_BodyMesh"
PHYS = "/Game/Authored/Physics/"
DUMMY = "/Game/Maps/P019/BP_P019_Dummy"
REPORT = []
QUIET = "Quiet mode, not comparable"


def say(msg):
    REPORT.append(msg)
    unreal.log("P032 " + msg)


def V(x, y, z):
    return unreal.Vector(FAR.x + x, FAR.y + y, z)


def phys(name):
    return unreal.load_asset(PHYS + name)


# ---------------------------------------------------------------------------------------------------------------------
# set

class Set:
    pass


S = Set()


def cube_at(eas, loc, size, label, pm=None, profile="MA_SimpleWorld", grey=0.2):
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, loc)
    a.set_actor_scale3d(unreal.Vector(size[0] / 100.0, size[1] / 100.0, size[2] / 100.0))
    c = a.static_mesh_component
    c.set_static_mesh(cube)
    c.set_collision_profile_name(profile)
    a.set_actor_label(label)
    if pm:
        c.set_phys_material_override(phys(pm))
    try:
        m = c.create_dynamic_material_instance(0, unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
        m.set_vector_parameter_value("Color", unreal.LinearColor(grey, grey, grey, 1))
    except Exception:
        pass
    return a


def inject_test_decals():
    """DA_SurfaceImpacts has no decal material or Niagara system authored yet (Decals/ and FX/ folders do not exist). To still exercise the decal path,
    a plain deferred-decal material (disposable /Game/Maps/P032 folder) is put into the OPEN data asset in memory (never saved) and removed in
    restore_decals() when the run ends."""
    mel = unreal.MaterialEditingLibrary
    path = "/Game/Maps/P032/M_P032_Hole"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        mat = unreal.load_asset(path)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_P032_Hole", "/Game/Maps/P032", unreal.Material, unreal.MaterialFactoryNew())
        mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, 0)
        c.set_editor_property("constant", unreal.LinearColor(0.01, 0.01, 0.01, 1.0))
        mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
        o = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -350, 200)
        o.set_editor_property("r", 0.95)
        mel.connect_material_property(o, "", unreal.MaterialProperty.MP_OPACITY)
        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mat)
    da = unreal.load_asset(PHYS + "DA_SurfaceImpacts")
    entries = list(da.get_editor_property("entries"))
    S.da_old = {}
    for i, e in enumerate(entries):
        surf = e.get_editor_property("surface")
        if surf in (unreal.MASurfaceType.WOOD, unreal.MASurfaceType.METAL, unreal.MASurfaceType.CONCRETE, unreal.MASurfaceType.ASPHALT):
            S.da_old[i] = e.get_editor_property("decal_material")
            e.set_editor_property("decal_material", mat)
            entries[i] = e
    da.set_editor_property("entries", entries)
    S.da = da
    back = [x.get_editor_property("decal_material") for x in da.get_editor_property("entries")]
    say("decal slots read back: %s" % [b.get_name() if b else None for b in back])
    say("test decal material put into %d surfaces of DA_SurfaceImpacts in memory (not saved)" % len(S.da_old))


def restore_decals():
    try:
        entries = list(S.da.get_editor_property("entries"))
        for i, old in S.da_old.items():
            entries[i].set_editor_property("decal_material", old)
        S.da.set_editor_property("entries", entries)
        say("DA_SurfaceImpacts decal slots restored to empty in memory")
    except Exception as e:
        say("restore of DA_SurfaceImpacts in memory failed: %r" % e)


def build_set():
    inject_test_decals()
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    name = "/Game/Maps/P032_Chaos" + time.strftime("_%H%M%S")
    if not les.new_level(name):
        raise RuntimeError("new_level failed")
    for old in (ROOT / "unreal/Content/Maps").glob("P032_Chaos_*.umap"):
        if old.stem != name.rsplit("/", 1)[1]:
            try:
                old.unlink()
            except OSError:
                pass
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    # floor 80 x 60 m
    cube_at(eas, V(1500, 0, -5), (9000, 6000, 10), "P032_Floor", "PM_Asphalt", grey=0.14)
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 800))
    sun.set_actor_rotation(unreal.Rotator(roll=0, pitch=-45, yaw=-30), False)
    sun.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("intensity", 12.0)
    sky = eas.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 600))
    sky.get_component_by_class(unreal.SkyLightComponent).set_editor_property("intensity", 2.5)
    # stairs at x 0..: 8 steps 20 cm up, 45 deep, 300 wide, going +X; ragdolls drop on them
    S.stairs = []
    for i in range(8):
        S.stairs.append(cube_at(eas, V(i * 45, 0, 10 + i * 20), (45, 300, 20 + i * 40), "P032_Stair%d" % i, "PM_Concrete", grey=0.3))
    # car wreck
    wreck = unreal.load_asset("/Game/CityKit/Cover/sedan_wreck/sedan_wreck/StaticMeshes/sedan_wreck")
    car = eas.spawn_actor_from_class(unreal.StaticMeshActor, V(1000, -700, 0))
    car.static_mesh_component.set_static_mesh(wreck)
    car.static_mesh_component.set_collision_profile_name("MA_SimpleWorld")
    car.set_actor_label("P032_Car")
    S.car = car
    # room: x 1800..2600 (8 m), y -400..400, walls 250 high; open roof so ragdolls fall in
    S.room_x0, S.room_x1 = 1800, 2600
    cube_at(eas, V(2200, 400, 125), (800, 20, 250), "P032_WallN", "PM_Concrete", grey=0.5)
    cube_at(eas, V(1970, -400, 125), (340, 20, 250), "P032_WallS1", "PM_Concrete", grey=0.5)   # a 120 cm gap at x 2140..2260 for the pane
    cube_at(eas, V(2430, -400, 125), (340, 20, 250), "P032_WallS2", "PM_Concrete", grey=0.5)
    cube_at(eas, V(2200, -400, 45), (120, 20, 90), "P032_WallSill", "PM_Concrete", grey=0.5)
    cube_at(eas, V(2200, -400, 220), (120, 20, 60), "P032_WallHead", "PM_Concrete", grey=0.5)
    cube_at(eas, V(2600, 0, 125), (20, 800, 250), "P032_WallE", "PM_Concrete", grey=0.5)
    # west wall with a doorway (door 110 wide at y -55..55) and a window pane
    cube_at(eas, V(1800, 235, 125), (20, 330, 250), "P032_WallW1", "PM_Concrete", grey=0.5)
    cube_at(eas, V(1800, -235, 125), (20, 330, 250), "P032_WallW2", "PM_Concrete", grey=0.5)
    cube_at(eas, V(1800, 0, 232), (20, 140, 36), "P032_WallW3", "PM_Concrete", grey=0.5)
    # door: hinge at y=-55, closed leaf along +Y -> actor X along +Y (yaw 90); doorway normal = actor Y = -X
    S.door = eas.spawn_actor_from_class(unreal.MADoorActor, V(1800, -55, 0), unreal.Rotator(roll=0, pitch=0, yaw=90))
    S.door.set_actor_label("P032_Door")
    S.door.set_editor_property("door_width", 110.0)
    S.door.set_editor_property("door_height", 215.0)
    # window pane in the north wall: replace a wall chunk by a gap with a pane
    # (the north wall above is full; cut a window by shortening: spawn pane in front of the wall's outer face instead)
    S.window = eas.spawn_actor_from_class(unreal.MABreakableWindowActor, V(2200, -400, 140), unreal.Rotator(roll=0, pitch=0, yaw=90))
    S.window.set_actor_label("P032_Window")
    S.window.set_editor_property("pane_size_cm", unreal.Vector2D(120.0, 100.0))
    # ballistic targets: panels on a line at x=3600, shooter at x=3000 facing +X? use a firing line along +Y at x=3300
    S.panels = {}
    for i, (nm, pm, grey) in enumerate((("wood", "PM_Wood", 0.35), ("metal", "PM_Metal", 0.45), ("concrete", "PM_Concrete", 0.55))):
        a = cube_at(eas, V(3600, -700 + i * 450, 120), (30, 200, 240), "P032_Panel_" + nm, pm, "BlockAll", grey)
        S.panels[nm] = a
    # metal: the wreck also takes bursts. Clutter between the shooter and the panels: cans, bucket, bottles, box
    cls = unreal.MAPhysicsClutterActor
    kinds = [("TinCan", "Cylinder", (7.5, 7.5, 11.0)), ("PaintBucket", "Cylinder", (28, 28, 32)), ("Bottle", "Cylinder", (7, 7, 26)),
             ("CardboardBox", "Cube", (42, 30, 30))]
    S.clutter = []
    for i in range(12):
        k, shape, size = kinds[i % 4]
        a = eas.spawn_actor_from_class(cls, V(3300 + (i % 4) * 20, -550 + (i // 4) * 120 + (i % 4) * 25, size[2] / 2 + 0.5))
        a.set_editor_property("kind", getattr(unreal.MAClutterKind, {"TinCan": "TIN_CAN", "PaintBucket": "PAINT_BUCKET", "Bottle": "BOTTLE", "CardboardBox": "CARDBOARD_BOX"}[k]))
        comp = a.get_clutter_mesh()
        comp.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/" + shape))
        a.set_actor_scale3d(unreal.Vector(size[0] / 100.0, size[1] / 100.0, size[2] / 100.0))
        a.set_actor_label("P032_Clutter%d" % i)
        a.tags = [unreal.Name("P032_Clutter")]
        S.clutter.append(a)
    # ragdolls: 25. stairs 9 (above the top steps), car 8, room 8
    try:
        dummy = unreal.EditorAssetLibrary.load_blueprint_class(DUMMY)
    except Exception:
        dummy = None
    if dummy is None:
        raise RuntimeError("BP_P019_Dummy missing: run ragdoll_proof.py once")
    rng = random.Random(32)
    S.drops = []
    spots = []
    for i in range(9):
        spots.append(("stairs", V(120 + (i % 3) * 110, -90 + (i // 3) * 90 + rng.uniform(-20, 20), 380 + i * 25)))
    for i in range(8):
        spots.append(("car", V(1000 + rng.uniform(-110, 110), -700 + rng.uniform(-60, 60), 250 + i * 55)))
    for i in range(8):
        spots.append(("room", V(2000 + (i % 4) * 130 + rng.uniform(-20, 20), -200 + (i // 4) * 250 + rng.uniform(-30, 30), 300 + i * 40)))
    count = int(os.environ.get("COUNT", "25"))
    if count < len(spots):  # a short trial: evenly spread over stairs / car / room
        spots = [spots[int(i * len(spots) / count)] for i in range(count)]
    for i, (zone, loc) in enumerate(spots):
        who = "Female" if i % 2 == 0 else "Male"
        a = eas.spawn_actor_from_class(dummy, loc, unreal.Rotator(roll=0, pitch=rng.uniform(-60, 60), yaw=rng.uniform(0, 360)))
        a.set_actor_label("P032_Rag%02d_%s" % (i, zone))
        a.tags = [unreal.Name("P032_Rag"), unreal.Name("P032_" + zone)]
        comp = a.skeletal_mesh_component
        comp.set_editor_property("skeletal_mesh_asset", unreal.load_asset(MESH % (who, who)))
        comp.set_collision_profile_name("MA_HitboxMesh")
        S.drops.append((zone, a))
    # survivor for the barge, 5 m west of the door facing +X into the room
    S.survivor_start = V(1450, 0, 100)
    sv = eas.spawn_actor_from_class(unreal.SurvivorCharacter, S.survivor_start, unreal.Rotator(roll=0, pitch=0, yaw=0))
    sv.set_actor_label("P032_Survivor")
    sv.tags = [unreal.Name("P032_Survivor")]
    sv.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.DISABLED)
    # capture camera
    rt = unreal.RenderingLibrary.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8)
    cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 500))
    cap.set_actor_label("P032_Cap")
    cap.tags = [unreal.Name("P032_Cap")]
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
# run (tick driven)

def find_ballistics(w):
    """No Python accessor for world subsystems: the subsystem is a named sub-object of the world."""
    path = w.get_path_name()
    for name in ("MABallisticsSubsystem_0", "MABallisticsSubsystem"):
        for getter in (lambda: unreal.find_object(w, name), lambda: unreal.load_object(None, path + ":" + name), lambda: unreal.find_object(None, path + ":" + name)):
            try:
                o = getter()
            except Exception:
                o = None
            if o is not None:
                return o
    return None


class Run:
    def __init__(self, done):
        self.done = done
        self.world = None
        self.t0 = None
        self.stage = "init"
        self.mark = 0.0
        self.started = time.time()
        self.dts = []
        self.res = {}
        self.fire = None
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
        restore_decals()
        write_report(self.res)
        self.done(error)

    def now(self):
        return unreal.GameplayStatics.get_time_seconds(self.world)

    def actors(self, tag):
        return unreal.GameplayStatics.get_all_actors_with_tag(self.world, unreal.Name(tag))

    def shot(self, label, eye, look, fov=60.0):
        eye = V(*eye)
        look = V(*look)
        self.cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, look), False, False)
        self.cc.set_editor_property("fov_angle", fov)
        self.cc.capture_scene()
        unreal.RenderingLibrary.export_render_target(self.world, self.cc.get_editor_property("texture_target"), str(PARTS), label + ".png")
        say("shot " + label)

    def tick(self, dt):
        try:
            self.step(dt)
        except Exception:
            err = traceback.format_exc()
            unreal.log_error(err)
            say("FAILED " + err.strip().splitlines()[-1])
            self.res["error"] = err.strip().splitlines()[-1]
            self.finish(err)

    def rag_state(self):
        rags = self.actors("P032_Rag")
        frozen = awake = 0
        for a in rags:
            r = a.get_component_by_class(unreal.MARagdollComponent)
            if r is not None and r.is_frozen():
                frozen += 1
        return len(rags), frozen

    def step(self, dt):
        if time.time() - self.started > 420:
            raise RuntimeError("ran over 420 s (stage %s)" % self.stage)
        if self.world is None:
            w = unreal.EditorLevelLibrary.get_game_world()
            if w is None:
                return
            self.world = w
            self.cap = self.actors("P032_Cap")[0]
            self.cc = self.cap.get_component_by_class(unreal.SceneCaptureComponent2D)
            unreal.SystemLibrary.execute_console_command(w, "r.Streaming.FullyLoadUsedTextures 1")
            unreal.SystemLibrary.execute_console_command(w, "r.ForceLOD 0")
            unreal.SystemLibrary.execute_console_command(w, "MA.Ballistics.Log 1")
            self.t0 = self.now()
            self.mark = 0.0
            self.sub = find_ballistics(w)
            say("ballistics subsystem: %s" % (self.sub,))
            hosts = [a.get_name() for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Info)]
            say("Info actors in the game world: %s" % hosts)
            for fn in ("is_dedicated_server", "is_standalone", "is_server"):
                if hasattr(unreal.SystemLibrary, fn):
                    say("%s = %s" % (fn, getattr(unreal.SystemLibrary, fn)(w)))
            say("MABallisticsHost actors: %s" % [a.get_name() for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Actor) if "Ballistics" in a.get_actor_label() or "Ballistics" in a.get_name()])
            da = unreal.load_asset(PHYS + "DA_SurfaceImpacts")
            say("at play start decal slots: %s" % [(x.get_editor_property("decal_material").get_name() if x.get_editor_property("decal_material") else None) for x in da.get_editor_property("entries")])
            return
        t = self.now() - self.t0
        self.dts.append(dt)
        st = self.stage
        if st == "init":  # components attach, the ragdolls hang in the air animated; wait 2 s then switch them all on
            if t < 2.0:
                return
            self.spawn_z = {}
            for a in self.actors("P032_Rag"):  # guard: ground under every body, or abort before anything falls
                loc = a.get_actor_location()
                hit = unreal.SystemLibrary.line_trace_single(self.world, loc, loc - unreal.Vector(0, 0, 800), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                             False, [a], unreal.DrawDebugTrace.NONE, True)
                ok = bool(hit)
                if not ok:
                    raise RuntimeError("GUARD: no ground within 8 m under %s at z=%.0f: aborting before release" % (a.get_actor_label(), loc.z))
                self.spawn_z[a.get_actor_label()] = loc.z
            say("guard: ground found under all %d bodies" % len(self.spawn_z))
            for a in self.actors("P032_Rag"):
                r = a.get_component_by_class(unreal.MARagdollComponent)
                if r is None:
                    raise RuntimeError("dummy blueprint has no MARagdollComponent")
                r.start_ragdoll(unreal.Name("pelvis"), unreal.Vector(0, 0, 0))
            self.rag_t = self.now()
            self.mark = t
            self.stage = "fall"
            self.fell_shots = set()
            self.fall_dts = []
        elif st == "fall":
            self.fall_dts.append(dt)
            age = self.now() - self.rag_t
            if age >= 3.0:
                for a in self.actors("P032_Rag"):
                    if a.get_actor_location().z < self.spawn_z[a.get_actor_label()] - 1000.0:
                        raise RuntimeError("GUARD: %s fell more than 10 m below its spawn: the ground is missing" % a.get_actor_label())
            if "a" not in self.fell_shots and age >= 0.35:
                self.fell_shots.add("a")
                self.shot("1_stairs_fall", (-250, -500, 330), (200, 0, 180), 62)
            if "b" not in self.fell_shots and age >= 0.5:
                self.fell_shots.add("b")
                self.shot("2_room_car_fall", (1450, -1250, 520), (1700, -300, 120), 70)
            n, frozen = self.rag_state()
            self.res["frozen_t"] = age if frozen == n else None
            if frozen == n and n > 0:
                self.res["frozen_all_after_s"] = age
                self.mark = t
                self.stage = "settled"
            elif age > 25:
                self.res["frozen_all_after_s"] = None
                self.res["frozen_count"] = frozen
                self.mark = t
                self.stage = "settled"
        elif st == "settled":
            if t - self.mark < 2.5:
                self.settle_dts = getattr(self, "settle_dts", [])
                self.settle_dts.append(dt)
                return
            n, frozen = self.rag_state()
            self.res["rag_n"], self.res["rag_frozen"] = n, frozen
            self.res["active_dt_ms"] = 1000.0 * sum(self.fall_dts) / max(len(self.fall_dts), 1)
            self.res["peak_dt_ms"] = 1000.0 * max(self.fall_dts)
            self.res["settled_dt_ms"] = 1000.0 * sum(self.settle_dts) / max(len(self.settle_dts), 1)
            self.shot("3_settled", (1100, -1500, 700), (1000, -100, 40), 72)
            self.shot("3b_settled_stairs", (-250, -500, 330), (200, 0, 100), 62)
            # door: a survivor sprints into the closed door
            self.res["door_state_before"] = self.leaf_yaw()
            self.shot("4_door_closed", (1450, 250, 150), (1800, 0, 110), 62)
            sv = self.actors("P032_Survivor")[0]
            self.sv = sv
            cm = sv.get_component_by_class(unreal.CharacterMovementComponent)
            cm.set_editor_property("max_walk_speed", 800.0)
            self.sv_cm = cm
            self.mark = t
            self.stage = "barge"
            self.res["barge_speed_max"] = 0.0
        elif st == "barge":
            sv = self.sv
            loc = sv.get_actor_location()
            sv.add_movement_input(unreal.Vector(1, 0.15, 0), 1.0, True)
            sp = sv.get_velocity().size_xy() if hasattr(sv.get_velocity(), "size_xy") else math.hypot(sv.get_velocity().x, sv.get_velocity().y)
            self.res["barge_speed_max"] = max(self.res["barge_speed_max"], sp)
            state = self.leaf_yaw()
            if abs(float(state)) > 30.0 or t - self.mark > 6.0:
                self.res["door_state_after"] = state
                self.res["survivor_x"] = loc.x - FAR.x
                self.mark = t
                self.stage = "barge_wait"
        elif st == "barge_wait":
            if t - self.mark < 0.4:
                return
            self.res["door_angle"] = float(self.leaf_yaw())
            self.shot("5_door_barged", (1450, 250, 150), (1800, 0, 110), 62)
            self.sv.set_actor_location(V(1450, 0, 100), False, False)
            self.stage = "glass"
            self.mark = t
            self.glass_fired = 0
        elif st == "glass":
            win = self.window()
            if self.glass_fired == 0:
                self.shot("6_window_intact", (2200, -800, 150), (2200, -400, 140), 45)
                self.res["window_before"] = bool(win.is_shattered())
            if self.glass_fired < 8:
                p = unreal.MABulletParams()
                p.set_editor_property("origin", V(2200 + random.uniform(-25, 25), -900, 140 + random.uniform(-20, 20)))
                p.set_editor_property("direction", unreal.Vector(0, 1, 0))
                p.set_editor_property("range_cm", 3000.0)
                p.set_editor_property("damage", 25.0)
                p.set_editor_property("push", 0.7)
                p.set_editor_property("gun_id", unreal.Name("ak47"))
                r = self.sub.fire_bullet(p)
                self.res.setdefault("glass_hits", 0)
                self.res["glass_hits"] += r.get_editor_property("hits")
                self.glass_fired += 1
                if self.glass_fired == 2:
                    self.shot("6b_window_burst", (2200, -800, 150), (2200, -400, 140), 45)
                return
            self.res["window_after"] = bool(win.is_shattered())
            self.shot("7_window_shattered", (2200, -800, 150), (2200, -400, 140), 45)
            self.stage = "bursts"
            self.mark = t
            self.bt = ["wood", "metal", "concrete"]
            self.burst_i = 0
            self.burst_n = 0
            self.res["decals_start"] = self.sub.get_decals_placed()
            self.res["bursts_start"] = self.sub.get_bursts_spawned()
            self.clutter_start = {a.get_actor_label(): a.get_actor_location() for a in self.actors("P032_Clutter")}
        elif st == "bursts":
            # automatic bursts from the firing line (x=3000) at each panel, 8 rounds, one per tick
            if self.burst_i >= 3:
                self.stage = "bursts_car"
                self.burst_n = 0
                return
            nm = self.bt[self.burst_i]
            panel = self.panels(nm)
            tgt = panel.get_actor_location()
            p = unreal.MABulletParams()
            p.set_editor_property("origin", V(3000, tgt.y - FAR.y + random.uniform(-40, 40), 110 + random.uniform(-30, 30)))
            p.set_editor_property("direction", unreal.Vector(1, 0, 0))
            p.set_editor_property("range_cm", 2500.0)
            p.set_editor_property("damage", 25.0)
            p.set_editor_property("push", 0.7)
            p.set_editor_property("gun_id", unreal.Name("ak47"))
            r = self.sub.fire_bullet(p)
            surf = str(r.get_editor_property("first_surface"))
            self.res.setdefault("surfaces", {}).setdefault(nm, set()).add(surf)
            self.burst_n += 1
            if self.burst_n == 5:
                self.shot("8_%s_burst" % nm, (3000, tgt.y - FAR.y - 160, 150), (3600, tgt.y - FAR.y, 120), 55)
            if self.burst_n >= 8:
                self.burst_n = 0
                self.burst_i += 1
        elif st == "bursts_car":  # metal: the sedan wreck
            p = unreal.MABulletParams()
            p.set_editor_property("origin", V(1000 + random.uniform(-60, 60), -1100, 70 + random.uniform(-10, 20)))
            p.set_editor_property("direction", unreal.Vector(0, 1, 0))
            p.set_editor_property("range_cm", 1500.0)
            p.set_editor_property("damage", 25.0)
            p.set_editor_property("push", 0.7)
            p.set_editor_property("gun_id", unreal.Name("ak47"))
            r = self.sub.fire_bullet(p)
            self.res.setdefault("surfaces", {}).setdefault("car", set()).add(str(r.get_editor_property("first_surface")))
            self.burst_n += 1
            if self.burst_n >= 8:
                self.res["decals_end"] = self.sub.get_decals_placed()
                self.res["bursts_end"] = self.sub.get_bursts_spawned()
                self.shot("9_car_hits", (1100, -1000, 160), (1000, -700, 80), 60)
                self.stage = "clutter"
                self.mark = t
                self.kicked = False
        elif st == "clutter":
            if not self.kicked:
                self.shot("10_clutter_before", (2950, -300, 170), (3300, -400, 20), 60)
                for i, a in enumerate(self.actors("P032_Clutter")):
                    a.kick(unreal.Vector(380.0, random.uniform(-120, 120), 260.0), a.get_actor_location() + unreal.Vector(0, 0, 4))
                self.kicked = True
                self.mark = t
                return
            if t - self.mark > 0.5 and "shot" not in self.res:
                self.res["shot"] = True
                self.shot("11_clutter_kicked", (2950, -300, 170), (3350, -400, 20), 60)
            if t - self.mark > 3.0:
                moved = 0
                for a in self.actors("P032_Clutter"):
                    d = (a.get_actor_location() - self.clutter_start[a.get_actor_label()]).length()
                    if d > 20:
                        moved += 1
                self.res["clutter_moved"] = moved
                self.res["clutter_total"] = len(self.actors("P032_Clutter"))
                self.res["awake_after"] = sum(1 for a in self.actors("P032_Clutter") if a.is_clutter_awake())
                self.stage = "done"
        elif st == "done":
            self.finish(None)

    def leaf_yaw(self):
        """Degrees the door leaf has turned from closed (DoorState is not reflected: read the leaf mesh)."""
        d = self.door()
        comps = [c for c in d.get_components_by_class(unreal.StaticMeshComponent)]
        if not comps:
            return "0"
        base = d.get_actor_rotation().yaw
        c = comps[0]
        for fn in ("get_world_rotation", "k2_get_component_rotation", "get_component_rotation"):
            if hasattr(c, fn):
                y = getattr(c, fn)().yaw
                break
        else:
            y = c.get_world_transform().rotation.rotator().yaw if hasattr(c, "get_world_transform") else c.get_editor_property("relative_rotation").yaw
        return "%.1f" % (((y - base + 180.0) % 360.0) - 180.0)

    def door(self):
        return self.by_label("P032_Door", unreal.MADoorActor)

    def window(self):
        return self.by_label("P032_Window", unreal.MABreakableWindowActor)

    def panels(self, nm):
        return self.by_label("P032_Panel_" + nm, unreal.StaticMeshActor)

    def by_label(self, label, cls):
        for a in unreal.GameplayStatics.get_all_actors_of_class(self.world, cls):
            if a.get_actor_label() == label:
                return a
        raise RuntimeError("no actor " + label)


# ---------------------------------------------------------------------------------------------------------------------

def write_report(res):
    OUT.mkdir(parents=True, exist_ok=True)
    r = res
    lines = ["# P032 physics overhaul torture run", "",
             "Visible maximized editor, Simulate in Editor. **All timing numbers: %s** (laptop in Quiet power mode; Nez asked these never count as real). "
             "City FPS not measured. The `< 0.8 ms` / `0.0 ms` Chaos targets are NOT a gate for this run." % QUIET, "",
             "| check | result |", "|---|---|"]

    def row(k, v):
        lines.append("| %s | %s |" % (k, v))

    row("ragdolls spawned / frozen after the run", "%s / %s" % (r.get("rag_n"), r.get("rag_frozen")))
    row("all ragdolls sleep-frozen after", "%s s" % ("%.1f" % r["frozen_all_after_s"] if r.get("frozen_all_after_s") else "never (frozen %s)" % r.get("frozen_count")))
    row("frame time proxy, all ragdolls active, mean / peak (%s)" % QUIET, "%.1f ms / %.1f ms" % (r.get("active_dt_ms", -1), r.get("peak_dt_ms", -1)))
    row("frame time proxy, all settled (%s)" % QUIET, "%.1f ms" % r.get("settled_dt_ms", -1))
    row("Chaos ms (stat Chaos) (%s)" % QUIET, "not readable from the editor Python; frame-time proxy above is the whole editor tick, not Chaos alone")
    row("door barge: state before / after", "leaf yaw %s deg / %s deg (survivor peak %.0f cm/s, leaf angle %.0f deg)" % (
        r.get("door_state_before"), r.get("door_state_after"), r.get("barge_speed_max", 0), r.get("door_angle", 0)))
    row("window shattered by burst", "before %s -> after %s (%s rounds' hits)" % (r.get("window_before"), r.get("window_after"), r.get("glass_hits")))
    row("surfaces seen by the ballistics subsystem", "; ".join("%s: %s" % (k, ",".join(sorted(v))) for k, v in r.get("surfaces", {}).items()))
    row("decals placed / bursts (sparks, dust) spawned", "%s -> %s decals, %s -> %s bursts" % (r.get("decals_start"), r.get("decals_end"), r.get("bursts_start"), r.get("bursts_end")))
    row("clutter kicked and moved", "%s of %s moved >20 cm, %s still awake after 3 s" % (r.get("clutter_moved"), r.get("clutter_total"), r.get("awake_after")))
    if r.get("error"):
        row("ERROR", r["error"])
    lines += ["", "## Log", "```"] + REPORT + ["```"]
    (OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    PARTS.mkdir(parents=True, exist_ok=True)
    build_set()
    finish = LIVE.defer()
    LIVE.state["p032_run"] = Run(finish)
    unreal.EditorLevelLibrary.editor_play_simulate()
    return None


try:
    error = main()
except Exception:
    error = traceback.format_exc()
    unreal.log_error(error)
if error:
    raise RuntimeError(error)
