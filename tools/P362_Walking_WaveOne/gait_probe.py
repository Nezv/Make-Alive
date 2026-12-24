"""P362: the gaits measured inside the game (gait_check.py starts it: UnrealEditor -game on the ZombieTest map, 60 fixed frames).

The player walks a straight lane at each gait and the companions follow. Every frame: speed, the balls of both feet, the
pelvis and the head of the player and of the companions. Side pictures of the player and of the nearest companion.
Writes samples.json and frames\\<phase>_<who>_<n>.png into the folder GAIT_OUT, then quits."""
import json
import os
import traceback

import unreal

OUT = os.environ["GAIT_OUT"]
FRAMES = os.path.join(OUT, "frames")
os.makedirs(FRAMES, exist_ok=True)
ONLY = os.environ.get("GAIT_ONLY", "").split()
X, Y0 = -3000.0, -3300.0
# name, seconds, what the player does: speed (None: standing), crouched, gun drawn, direction against the facing (forward, right), pictures
PHASES = [
    ("idle", 1.2, None, False, False, (0, 0), 1),
    ("sneak", 3.6, "Sneak", True, False, (1, 0), 6),
    ("walk", 3.6, "Walk", False, False, (1, 0), 6),
    ("run", 3.4, "Run", False, False, (1, 0), 6),
    ("sprint", 3.4, "Sprint", False, False, (1, 0), 6),
    ("run_back", 2.4, "Run", False, False, (-1, 0), 2),
    ("run_right", 2.4, "Run", False, False, (0, 1), 2),
    ("sneak_left", 2.6, "Sneak", True, False, (0, -1), 2),
    ("run_diagonal", 2.4, "Run", False, False, (1, 1), 2),
    ("crouch_idle", 1.4, None, True, False, (0, 0), 1),
    ("gun_idle", 1.4, None, False, True, (0, 0), 1),
    ("gun_crouch_idle", 1.4, None, True, True, (0, 0), 1),
    ("gun_sneak", 2.4, "Sneak", True, True, (1, 0), 3),
    ("gun_run", 2.4, "Run", False, True, (1, 0), 3),
    ("gun_sprint", 2.4, "Sprint", False, True, (1, 0), 3),
    ("stop", 2.2, "Run", False, False, (1, 0), 6),
    ("turn", 2.4, None, False, False, (0, 0), 6),
    ("jump", 1.8, "Run", False, False, (1, 0), 6),
]
# only when asked for by name (--only fall caps grab): a hard landing and its stagger, the walk switch, a zombie's hold
EXTRA = [
    ("fall", 2.6, "Run", False, False, (1, 0), 6),
    ("caps", 2.4, "Caps", False, False, (1, 0), 2),
    ("grab", 12.0, None, False, False, (0, 0), 6),
]
PHASES = [p for p in PHASES + EXTRA if (p[0] in ONLY if ONLY else p not in EXTRA)]
SPEEDS = {"Caps": None, "Walk": float(os.environ.get("GAIT_WALK", "275")), "Run": 500.0, "Sprint": 800.0, "Sneak": 500.0}
S = {"stage": "boot", "t": 0.0, "i": -1, "samples": [], "who": {}}


def log(text):
    unreal.log("GAITPROBE " + str(text))


def command(text):
    unreal.SystemLibrary.execute_console_command(S["world"], text)


def world_of():
    for world in unreal.ObjectIterator(unreal.World):
        try:
            if unreal.GameplayStatics.get_player_pawn(world, 0):
                return world
        except Exception:
            pass
    return None


def v3(v):
    return [round(v.x, 3), round(v.y, 3), round(v.z, 3)]


def body(pawn):
    return pawn.get_editor_property("mesh")


def sample(who, pawn):
    move, mesh = pawn.get_movement_component(), body(pawn)
    row = {"phase": PHASES[S["i"]][0], "pt": round(S["pt"], 4), "who": who, "loc": v3(pawn.get_actor_location()),
           "vel": v3(move.get_editor_property("velocity")), "max": move.get_editor_property("max_walk_speed"),
           "scale": round(mesh.get_world_scale().z, 4), "yaw": round(pawn.get_actor_rotation().yaw, 1),
           "half": pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()}
    for bone in ("ball_l", "ball_r", "foot_l", "foot_r", "pelvis", "head"):
        row[bone] = v3(mesh.get_socket_location(bone))
    anim = mesh.get_anim_instance()
    row["staggered"] = pawn.is_staggered()
    hold = pawn.get_component_by_class(unreal.load_class(None, "/Script/MakeAlive.MASurvivorGrappleComponent"))
    row["held"] = bool(hold and hasattr(hold, "is_grappled") and hold.is_grappled())
    row["anim"] = anim.get_class().get_name() if anim else None
    for name in ("get_gait", "get_moving_gait"):
        if hasattr(pawn, name):
            row[name] = str(getattr(pawn, name)())
    if anim and hasattr(anim, "get_clip_speed"):
        row["clip"] = round(anim.get_clip_speed(), 1)
    S["samples"].append(row)


def summon(cls):
    before = {a.get_name() for a in unreal.GameplayStatics.get_all_actors_of_class(S["world"], cls)}
    command("EnableCheats")
    command("Summon " + cls.get_path_name())
    return [a for a in unreal.GameplayStatics.get_all_actors_of_class(S["world"], cls) if a.get_name() not in before][0]


def picture(who, pawn, number):
    if "camera" not in S:
        S["target"] = unreal.RenderingLibrary.create_render_target2d(S["world"], 480, 600, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        S["camera"] = summon(unreal.SceneCapture2D.static_class())
        S["lens"] = S["camera"].get_editor_property("capture_component2d")
        for key, value in {"texture_target": S["target"], "capture_source": unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                           "capture_every_frame": False, "capture_on_movement": False, "fov_angle": 32.0}.items():
            S["lens"].set_editor_property(key, value)
    at = pawn.get_actor_location()
    ground = at.z - pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    S["camera"].set_actor_location_and_rotation(unreal.Vector(at.x - 480.0, at.y, ground + 95.0), unreal.Rotator(0.0, 0.0, 0.0), False, True)
    S["lens"].capture_scene()
    unreal.RenderingLibrary.export_render_target(S["world"], S["target"], FRAMES, "%s_%s_%d.png" % (PHASES[S["i"]][0], who, number))


def look_on():
    """The game's own view beside them too: a mesh the game has not drawn for a second keeps its old pose (the faces)."""
    player = S["who"]["player"]
    at = player.get_actor_location()
    if "view" not in S:
        S["view"] = summon(unreal.CameraActor.static_class())
        player.get_controller().set_view_target_with_blend(S["view"], 0.0)
    S["view"].set_actor_location_and_rotation(unreal.Vector(at.x - 700.0, at.y - 150.0, 160.0), unreal.Rotator(0.0, -5.0, 0.0), False, True)


def guns(pawn, out):
    """Aimed for a moment the gun comes up, and stays up a while after. Aiming writes the walking speed: it is set again after."""
    part = pawn.get_component_by_class(unreal.load_class(None, "/Script/NightGuns.NightGunsComponent"))
    if part:
        part.set_aim(out)


def begin():
    S["pt"], S["shots"], S["wasted"] = 0.0, 0, 0
    name, seconds, gait, crouched, gun, way, pictures = PHASES[S["i"]]
    log("phase " + name)
    player = S["who"]["player"]
    y = Y0 + 600.0 if way[0] >= 0 else -Y0 - 600.0
    player.teleport(unreal.Vector(X, y, 100.0), unreal.Rotator(0.0, 0.0, 90.0))
    player.get_controller().set_control_rotation(unreal.Rotator(0.0, 0.0, 90.0))
    for n, who in enumerate(k for k in S["who"] if k != "player"):
        S["who"][who].teleport(unreal.Vector(X + (230.0 if n == 0 else -270.0), y - 300.0 - 80.0 * n, 100.0), unreal.Rotator(0.0, 0.0, 90.0))
    # a companion's brain knows no walk: for that phase it is off, and the same path following walks the lane at the walk's speed
    pawn = S["who"].get("companion1")
    if pawn:
        brain = pawn.get_controller()
        brain.set_actor_tick_enabled(name != "walk")
        if name == "walk":
            pawn.un_crouch()
            pawn.get_movement_component().set_editor_property("max_walk_speed", SPEEDS["Walk"])
            log("companion1 walks: %s" % brain.move_to_location(unreal.Vector(X + 230.0, y + 2500.0, 100.0), 50.0))
    if name == "fall":
        player.teleport(unreal.Vector(X, y, 520.0), unreal.Rotator(0.0, 0.0, 90.0))
    if hasattr(player, "set_walking"):
        player.set_walking(gait == "Caps")
    if name == "grab":
        command("MA.Dev.GodMode 0")
        command("MA.SpawnZombies 6")
    if crouched:
        player.crouch()
    else:
        player.un_crouch()
    guns(player, gun)
    if name != "grab":
        command("MA.KillAllZombies")


def step(dt):
    S["t"] += dt
    if S["stage"] == "boot":
        if S["t"] < 6.0:
            return
        if "grab" not in ONLY:
            command("MA.Dev.ZombiesOff 1")
        command("MA.Dev.GodMode 1")
        command("MA.Dev.Time 12")
        cls = unreal.load_class(None, "/Script/MakeAlive.SurvivorCharacter")
        player = unreal.GameplayStatics.get_player_pawn(S["world"], 0)
        S["who"]["player"] = player
        rest = [a for a in unreal.GameplayStatics.get_all_actors_of_class(S["world"], cls) if a != player]
        for n, pawn in enumerate(rest[:2]):
            S["who"]["companion%d" % (n + 1)] = pawn
        log("who %s" % {k: v.get_name() for k, v in S["who"].items()})
        S["stage"] = "run"
        S["i"] = 0
        S["zombie"] = unreal.load_class(None, "/Script/MakeAlive.MAZombieCharacter")
        begin()
        return
    S["pt"] += dt
    for zombie in [] if PHASES[S["i"]][0] == "grab" else unreal.GameplayStatics.get_all_actors_of_class(S["world"], S["zombie"]):
        if zombie.get_actor_location().z > -5000.0:
            zombie.set_actor_enable_collision(False)
            zombie.set_actor_tick_enabled(False)
            zombie.set_actor_location(unreal.Vector(0.0, 60000.0, -9000.0), False, True)
    name, seconds, gait, crouched, gun, way, pictures = PHASES[S["i"]]
    player = S["who"]["player"]
    if gun and S["pt"] > 0.4:
        guns(player, False)
    if S["pt"] < 0.1 or "view" in S:
        look_on()
    if name == "turn" and S["pt"] > 0.4:
        player.get_controller().set_control_rotation(unreal.Rotator(0.0, 0.0, 90.0 + min(150.0, (S["pt"] - 0.4) * 120.0)))
    if gait and not (name == "stop" and S["pt"] > 1.2):
        if name not in ("fall", "caps") and not (gun and S["pt"] < 0.5):
            player.get_movement_component().set_editor_property("max_walk_speed", SPEEDS[gait])
        player.add_movement_input(unreal.Vector(-way[1], way[0], 0.0).normal(), 1.0, True)
    if name == "jump" and S["shots"] == 0 and S["pt"] > 0.8 and not S.get("jumped"):
        S["jumped"] = True
        player.jump()
    for who, pawn in S["who"].items():
        sample(who, pawn)
    # the pictures: spread over 0.7 s at the end, a stride's worth (the jump: over its flight)
    first = (S.setdefault("hold", S["pt"]) + S["shots"] * 0.35 if name == "grab" and S["samples"][-3]["held"] or "hold" in S else 99.0 if name == "grab" else 0.3 + S["shots"] * 0.2 if name == "fall" else 0.8 if name in ("jump", "turn") else 1.1 if name == "stop" else seconds - 0.75) if pictures > 1 else seconds - 0.1
    if S["shots"] < pictures and S["pt"] >= first + S["shots"] * 0.7 / max(pictures, 1):
        picture("player", player, S["shots"])
        others = [p for k, p in S["who"].items() if k != "player"]
        if others and (gait or crouched) and way == (1, 0) and name != "jump":
            picture("companion", others[0], S["shots"])
        S["shots"] += 1
    if S["pt"] >= seconds:
        S["i"] += 1
        if S["i"] >= len(PHASES):
            finish()
        else:
            begin()


def finish():
    unreal.unregister_slate_post_tick_callback(S["handle"])
    with open(os.path.join(OUT, "samples.json"), "w") as file:
        json.dump(S["samples"], file)
    log("end: done, %d samples" % len(S["samples"]))
    command("quit")


def tick(real):
    try:
        S.setdefault("world", None)
        S["world"] = S["world"] or world_of()
        if S["world"]:
            step(unreal.GameplayStatics.get_world_delta_seconds(S["world"]))
    except Exception:
        log("FAILED " + traceback.format_exc())
        finish()


S["handle"] = unreal.register_slate_post_tick_callback(tick)
log("registered")
