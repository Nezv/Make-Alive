"""P372: what the companions do, measured inside the game (check.py starts it: UnrealEditor -game on the ZombieTest map, fixed frames).

One scene after another (COMP_ONLY names some): the player is driven through the pawn's own functions, the companions by their brains.
Every frame a row for each of them into samples.json; side pictures into frames\\. Then the game quits."""
import json
import math
import os
import traceback

import unreal

OUT = os.environ["COMP_OUT"]
FRAMES = os.path.join(OUT, "frames")
os.makedirs(FRAMES, exist_ok=True)
ONLY = os.environ.get("COMP_ONLY", "").split()
RING = [(-2300, -2300), (2300, -2300), (2300, 2300), (-2300, 2300)]
S = {"stage": "boot", "t": 0.0, "i": -1, "samples": [], "corner": 0, "do": {}, "keys": set(), "later": [], "caps": False, "zombies": [], "zt": 0.0}


def log(text):
    unreal.log("COMPPROBE " + str(text))


def command(text):
    unreal.SystemLibrary.execute_console_command(S["world"], text)


def cls(path):
    return unreal.load_class(None, path)


def everyone(path):
    return list(unreal.GameplayStatics.get_all_actors_of_class(S["world"], cls(path)))


def player():
    return unreal.GameplayStatics.get_player_pawn(S["world"], 0)


def companions():
    return [a for a in S["group"] if a != player()]


def guns(pawn):
    return pawn.get_component_by_class(cls("/Script/NightGuns.NightGunsComponent"))


def call(thing, name, *args):
    return getattr(thing, name)(*args) if thing and hasattr(thing, name) else None


def live_zombies():
    return [z for z in everyone("/Script/MakeAlive.MAZombieCharacter") if z.is_activated() and not z.is_dead()]


# ---------------------------------------------------------------- the player: real keys, through the game's own mapping

def key(name, down):
    command("Input.%skey %s" % ("+" if down else "-", name))
    (S["keys"].add if down else S["keys"].discard)(name)


def tap(name):
    key(name, True)
    S["later"].append((S["t"] + 0.07, lambda: key(name, False)))


def go(gait, ring=False, heading=None):
    """gait None: stand. ring: round the square; else straight along heading (degrees), or the way they face."""
    S["do"] = {"gait": gait, "ring": ring, "heading": heading}
    for name, wanted in (("LeftControl", gait in ("sneak", "crouch")), ("LeftShift", gait == "sprint"), ("W", gait not in (None, "crouch"))):
        if wanted != (name in S["keys"]):
            key(name, wanted)
    if (gait == "walk") != S["caps"]:
        S["caps"] = not S["caps"]
        tap("CapsLock")
    log("player %s at %.2f" % (gait, S["st"]))


def drive():
    do, pawn = S["do"], player()
    if do.get("ring"):
        at = pawn.get_actor_location()
        x, y = RING[S["corner"]]
        if math.hypot(x - at.x, y - at.y) < 250.0:
            S["corner"] = (S["corner"] + 1) % 4
            x, y = RING[S["corner"]]
        yaw = math.degrees(math.atan2(y - at.y, x - at.x))
        old = pawn.get_controller().get_control_rotation().yaw
        turn = 240.0 * S["dt"]
        yaw = old + max(-turn, min(turn, (yaw - old + 180.0) % 360.0 - 180.0))
        pawn.get_controller().set_control_rotation(unreal.Rotator(0.0, 0.0, yaw))
    elif do.get("heading") is not None:
        pawn.get_controller().set_control_rotation(unreal.Rotator(0.0, do.get("pitch", 0.0), do["heading"]))


def place(x, y, yaw, spread=1.0):
    pawn = player()
    pawn.teleport(unreal.Vector(x, y, 100.0), unreal.Rotator(0.0, 0.0, yaw))
    pawn.get_controller().set_control_rotation(unreal.Rotator(0.0, 0.0, yaw))
    back = math.radians(yaw + 180.0)
    for n, one in enumerate(companions()):
        side = (-1 if n % 2 == 0 else 1) * 230.0 * spread  # the first goes on the right
        one.teleport(unreal.Vector(x + math.cos(back) * 270.0 * spread - math.sin(back) * side, y + math.sin(back) * 270.0 * spread + math.cos(back) * side, 100.0),
                     unreal.Rotator(0.0, 0.0, yaw))


# ---------------------------------------------------------------- what is written down

def sample():
    lead = player()
    here = lead.get_actor_location()
    if S["scene_zombies"] and S["t"] >= S["zt"]:
        S["zt"], S["zombies"] = S["t"] + 0.25, live_zombies()
    zombies = [z for z in S["zombies"] if z.is_activated()] if S["scene_zombies"] else []
    for one in S["group"]:
        move, at = one.get_movement_component(), one.get_actor_location()
        brain = one.get_controller()
        near = min((z.get_actor_location() - at).length() for z in zombies) if zombies else -1.0
        gun, v = guns(one), move.get_editor_property("velocity")
        row = {"scene": S["scene"], "t": round(S["st"], 3), "who": one.get_name()[-2:], "lead": one == lead, "loc": [round(at.x), round(at.y), round(at.z)],
               "speed": round(math.hypot(v.x, v.y), 1), "max": round(move.get_editor_property("max_walk_speed"), 1), "crouch": one.get_editor_property("is_crouched"),
               "gait": str(one.get_gait()).split(".")[-1].split(":")[0], "dist": round((at - here).length()), "near": round(near),
               "exhausted": one.is_exhausted()}
        hold = one.get_component_by_class(cls("/Script/MakeAlive.MASurvivorGrappleComponent"))
        row["held"] = bool(hold and hold.is_grappled())
        stress = one.get_component_by_class(cls("/Script/MakeAlive.MASurvivorStressComponent"))
        row["frozen"] = bool(call(stress, "is_frozen"))
        if one != lead and brain and hasattr(brain, "get_brain_state"):
            row.update(state=str(brain.get_brain_state()).split(".")[-1].split(":")[0], action=brain.get_combat_action_word(), spot=bool(brain.is_at_target()))
        if gun:
            row.update(gun=str(gun.gun_id()), rounds=gun.rounds_in_gun(), reserve=gun.rounds_in_reserve(), reload=gun.is_reloading(), raised=round(gun.raised(), 2),
                       drawn=bool(call(gun, "is_drawn")))
        S["samples"].append(row)


def summon(what):
    before = {a.get_name() for a in unreal.GameplayStatics.get_all_actors_of_class(S["world"], what)}
    command("EnableCheats")
    command("Summon " + what.get_path_name())
    return [a for a in unreal.GameplayStatics.get_all_actors_of_class(S["world"], what) if a.get_name() not in before][0]


def picture(name, away=520.0, side=60.0, high=190.0, fov=60.0, at=None):
    """The group from the front and a little to the side (side: degrees round from where the player faces)."""
    if "camera" not in S:
        S["target"] = unreal.RenderingLibrary.create_render_target2d(S["world"], 960, 540, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        S["camera"] = summon(unreal.SceneCapture2D.static_class())
        S["lens"] = S["camera"].get_editor_property("capture_component2d")
        for key, value in {"texture_target": S["target"], "capture_source": unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                           "capture_every_frame": False, "capture_on_movement": False}.items():
            S["lens"].set_editor_property(key, value)
    S["lens"].set_editor_property("fov_angle", fov)
    if at is None:
        spots = [a.get_actor_location() for a in S["group"]]
        at = unreal.Vector(sum(p.x for p in spots) / len(spots), sum(p.y for p in spots) / len(spots), sum(p.z for p in spots) / len(spots))
    turn = math.radians(player().get_actor_rotation().yaw + side)
    eye = unreal.Vector(at.x + math.cos(turn) * away, at.y + math.sin(turn) * away, high)
    S["camera"].set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, unreal.Vector(at.x, at.y, 85.0)), False, True)
    S["lens"].capture_scene()
    unreal.RenderingLibrary.export_render_target(S["world"], S["target"], FRAMES, "%s_%s.png" % (S["scene"], name))
    log("picture %s_%s" % (S["scene"], name))


def look_on():
    """The game's own view on the group too: a mesh the game has not drawn for a second keeps its old pose."""
    lead = player()
    if "view" not in S:
        S["view"] = summon(unreal.CameraActor.static_class())
    if lead.get_controller().get_view_target() != S["view"]:
        lead.get_controller().set_view_target_with_blend(S["view"], 0.0)
    at, turn = lead.get_actor_location(), math.radians(lead.get_actor_rotation().yaw + 50.0)
    eye = unreal.Vector(at.x + math.cos(turn) * 750.0, at.y + math.sin(turn) * 750.0, 260.0)
    S["view"].set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, at), False, True)


exec(open(os.path.join(os.environ["COMP_HERE"], "scenes.py")).read())


# ---------------------------------------------------------------- the clock

def begin():
    S["i"] += 1
    if S["i"] >= len(ORDER):
        return finish()
    S["scene"], S["st"], S["step"] = ORDER[S["i"]], 0.0, 0
    S["scene_zombies"] = False
    log("scene " + S["scene"])
    go(None)
    command("MA.Dev.FreezeZombies 0")
    command("MA.KillAllZombies")
    S["steps"] = sorted(SCENES[S["scene"]](), key=lambda step: step[0])


def step(dt):
    S["t"] += dt
    if S["stage"] == "boot":
        if S["t"] < 6.0:
            return
        # the game takes no keys at first: W is held until it moves somebody
        if "W" not in S["keys"]:
            key("W", True)
        if player().get_velocity().length() < 100.0:
            return
        key("W", False)
        log("keys work after %.1f s" % S["t"])
        command("MA.Dev.GodMode 1")
        command("MA.Dev.Time 12")
        command("MA.Debug.Companions 1")
        first = player()
        S["group"] = [first] + [a for a in everyone("/Script/MakeAlive.SurvivorCharacter") if a != first][:2]
        log("group %s" % [a.get_name() for a in S["group"]])
        S["stage"] = "run"
        return begin()
    S["st"] += dt
    S["dt"] = dt
    for due, what in [x for x in S["later"] if x[0] <= S["t"]]:
        what()
    S["later"] = [x for x in S["later"] if x[0] > S["t"]]
    if not S.get("own"):
        look_on()
    # steps: (seconds into the scene, what to do), the last one ends it
    while S["step"] < len(S["steps"]) and S["st"] >= S["steps"][S["step"]][0]:
        what = S["steps"][S["step"]][1]
        S["step"] += 1
        what()
    if S["step"] >= len(S["steps"]):
        return begin()
    drive()
    S["odd"] = not S.get("odd", False)
    if S["odd"]:
        sample()


def finish():
    unreal.unregister_slate_post_tick_callback(S["handle"])
    with open(os.path.join(OUT, "samples.json"), "w") as file:
        json.dump(S["samples"], file)
    log("end: done, %d samples" % len(S["samples"]))
    command("quit")


def tick(real):
    try:
        if "world" not in S:
            for world in unreal.ObjectIterator(unreal.World):
                try:
                    if unreal.GameplayStatics.get_player_pawn(world, 0):
                        S["world"] = world
                        break
                except Exception:
                    pass
        if "world" in S:
            step(unreal.GameplayStatics.get_world_delta_seconds(S["world"]))
    except Exception:
        log("FAILED " + traceback.format_exc())
        finish()


S["handle"] = unreal.register_slate_post_tick_callback(tick)
log("registered")
