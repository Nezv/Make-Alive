# The scenes of probe.py (run inside it). Each gives [(second, what), ...]; the last time ends the scene.

def zombies(text, hunt=True):
    S["scene_zombies"], S["zt"] = True, S["t"] + 0.5
    command("MA.SpawnZombies " + text + (" hunt" if hunt else ""))


def beside(one, away, turn=0.0):
    """One of the zombies there is, set down this far from a survivor, on the side they face plus turn."""
    pool = live_zombies()
    at, yaw = one.get_actor_location(), math.radians(player().get_actor_rotation().yaw + turn)
    if pool:
        pool[0].set_actor_location(unreal.Vector(at.x + math.cos(yaw) * away, at.y + math.sin(yaw) * away, 100.0), False, True)
        log("zombie set %.0f cm from %s" % (away, one.get_name()))
    else:
        log("NO ZOMBIE to set")


def sight():
    """Which zombies there are within 20 m of a companion, and what lies between."""
    one = companions()[0]
    eye = one.get_actor_location() + unreal.Vector(0, 0, 120)
    for z in live_zombies():
        at = z.get_actor_location()
        if (at - eye).length() < 2000:
            hit = unreal.SystemLibrary.line_trace_single(S["world"], eye, at + unreal.Vector(0, 0, 100), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [one, z], unreal.DrawDebugTrace.NONE, True)
            found = hit.to_tuple() if hit else None
            log("sight %s at %s hidden %s collision %s: %s" % (z.get_name(), [round(v) for v in (at.x, at.y, at.z)], z.get_editor_property("hidden"),
                z.get_actor_enable_collision(), "clear" if not found else "%s %s at %.0f cm" % (found[9].get_name() if found[9] else None, found[10].get_name() if found[10] else None, found[3])))


def shot(name, **how):
    return lambda: picture(name, **how)


def gaits():
    place(-2300, -2300, 0)
    paces = [("walk", 4.0), ("run", 4.0), ("sprint", 3.5), ("run", 3.0), ("walk", 3.0), (None, 2.5), ("sneak", 5.0), ("crouch", 2.0), ("sneak", 2.0), ("run", 3.0), (None, 2.5)]
    steps, t = [], 1.0
    for n, (pace, seconds) in enumerate(paces):
        steps.append((t, lambda pace=pace: go(pace, ring=True)))
        if n in (0, 1, 2, 6, 7):
            steps.append((t + seconds - 0.4, shot("%d_%s" % (n, pace), away=800.0, side=75.0)))
        t += seconds
    return steps + [(t, lambda: None)]


def draw():
    """H, twice; then the sights, which draw too; then away again."""
    place(0, 0, 90)
    return [(1.0, shot("0_away")), (1.2, lambda: tap("H")), (3.0, shot("1_drawn")), (3.2, lambda: tap("H")), (5.0, shot("2_away")),
            (5.2, lambda: key("RightMouseButton", True)), (6.6, shot("3_aiming")), (6.8, lambda: key("RightMouseButton", False)),
            (7.2, lambda: go("run", ring=True)), (9.6, shot("4_run_drawn", away=800.0, side=75.0)), (9.8, lambda: go("sneak", ring=True)),
            (12.6, shot("5_sneak_drawn", away=700.0, side=75.0)), (12.8, lambda: go(None)), (13.6, lambda: tap("H")), (15.0, lambda: None)]


def near():
    """A zombie that has seen them, beside a companion, the player's weapon away: nobody draws."""
    place(0, 0, 90)
    return [(0.2, lambda: zombies("2 shambler")), (1.5, lambda: beside(companions()[0], 220.0)), (2.6, shot("0_beside", away=600.0)),
            (4.5, lambda: beside(companions()[1], 180.0)), (5.3, shot("1_beside", away=600.0)), (12.0, lambda: None)]


def quiet():
    """Weapons drawn, sneaking, a zombie in plain sight that knows of nobody: nobody shoots, until the player does."""
    place(-1500, -2300, 0)  # nothing stands between there
    def fire():
        S["do"]["pitch"] = 25.0  # over its head
        log("the player fires at %.2f" % S["st"])
        tap("LeftMouseButton")
    return [(0.2, lambda: command("MA.Dev.FreezeZombies 1")), (0.3, lambda: zombies("1 shambler", hunt=False)), (1.0, lambda: go("crouch", heading=0.0)),
            (1.2, lambda: tap("H")), (2.0, lambda: beside(player(), 900.0)), (3.0, sight), (4.0, shot("0_holding", side=70.0)), (9.0, fire),
            (10.2, shot("1_shooting", side=70.0)), (14.0, lambda: go(None)), (14.2, lambda: command("MA.Dev.FreezeZombies 0")), (14.5, lambda: tap("H")), (15.5, lambda: None)]


def guard():
    """One is told to stay; the player walks off, draws and puts away: the guard stays, and its weapon does the same."""
    place(-1500, -2300, 0)
    one = companions()[0]
    orders = unreal.MACompanionOrder
    return [(0.3, lambda: one.get_controller().set_order(orders.HOLD_AND_GUARD_SPOT)), (0.6, lambda: go("run", heading=0.0)), (4.0, lambda: go(None)),
            (4.3, lambda: tap("H")), (6.0, shot("0_drawn", away=500.0, at=one.get_actor_location())), (6.3, lambda: tap("H")),
            (8.0, lambda: one.get_controller().set_order(orders.FOLLOW_LEADER)), (12.0, lambda: None)]


def bandage():
    """A companion bleeds with two Bandages in the pack: it uses one."""
    place(-1500, -2300, 0)
    one = companions()[0]
    pack = one.get_component_by_class(cls("/Script/MakeAlive.MAInventoryComponent"))
    def wound():
        pack.add_item("Bandage", unreal.Text("Bandage"), 2)
        vitals = [a for a in unreal.ObjectIterator(unreal.MASurvivorAttributeSet) if a.get_outer() == one]
        vitals[0].set_bleeding(True)
        S["vitals"] = vitals[0]
    def told():
        log("bandages left %s, bleeding %s" % ([i.get_editor_property("quantity") for i in pack.get_items() if str(i.get_editor_property("item_id")) == "Bandage"] if hasattr(pack, "get_items") else "?",
            S["vitals"].is_bleeding()))
    return [(1.0, wound), (1.3, told), (6.0, told), (6.5, lambda: None)]


def held(armed=False):
    """Zombies set down in front of the player again and again, every weapon away: the companions get them off."""
    place(-1500, -2300, 0)
    if armed:
        tap("H")
    def grab():
        if not any(r["held"] for r in S["samples"][-3:]):
            beside(player(), 90.0)
    return [(0.3, lambda: zombies("3 shambler"))] + [(2.0 + 2.5 * n, grab) for n in range(8)] + [(9.0, shot("0", away=520.0)), (23.0, lambda: tap("H") if armed else None), (24.0, lambda: None)]


def fight():
    """Zombies come at them with weapons drawn; then the player goes round the square for a minute, others still about."""
    place(0, 0, 90)
    return [(0.3, lambda: tap("H")), (0.5, lambda: zombies("10 mix")), (6.0, shot("0", away=700.0)), (9.0, shot("1", away=700.0)), (12.0, shot("2", away=700.0)),
            (18.0, lambda: zombies("4 mix")), (20.0, lambda: go("run", ring=True)), (35.0, shot("3_run", away=900.0)), (50.0, lambda: go("walk", ring=True)),
            (65.0, shot("4_walk", away=800.0)), (80.0, lambda: go(None)), (83.0, lambda: tap("H")), (84.0, lambda: None)]


def bare():
    """The same with every weapon put away: shoves and dodging, and still they keep up."""
    place(0, 0, 90)
    return [(0.5, lambda: zombies("6 shambler")), (9.0, shot("0", away=700.0)), (16.0, lambda: go("run", ring=True)), (40.0, lambda: go(None)), (43.0, lambda: None)]


def tab():
    """The next survivor taken in the middle of a sneak, Ctrl held all the while."""
    place(-2300, -2300, 0)
    def turn():
        key("MouseScrollDown", True)
        S["later"].append((S["t"] + 0.01, lambda: key("MouseScrollDown", False)))
    return [(0.5, lambda: tap("H")), (1.5, lambda: go("sneak", ring=True)), (5.0, shot("0_before", away=700.0, side=75.0)), (5.2, lambda: key("Tab", True)),
            (5.5, turn), (5.9, lambda: key("Tab", False)), (6.3, lambda: log("now held: %s" % player().get_name())), (8.0, shot("1_after", away=700.0, side=75.0)),
            (9.5, lambda: go("run", ring=True)), (12.0, shot("2_run", away=800.0, side=75.0)), (12.5, lambda: go(None)), (14.0, lambda: tap("H")), (15.5, lambda: None)]


def eyes():
    """The player's own screen, HUD and all, from behind and from the eyes: away, drawn, away."""
    place(0, 0, 90)
    def own(on):
        S["own"] = on
        if on:
            player().get_controller().set_view_target_with_blend(player(), 0.0)
    screen = lambda name: lambda: (command("Shot showui"), log("screen " + name))
    return [(0.2, lambda: own(True)), (1.5, screen("behind_away")), (2.0, lambda: tap("H")), (3.2, screen("behind_drawn")), (3.6, lambda: tap("H")),
            (5.0, lambda: tap("T")), (7.0, screen("eyes_away")), (7.4, lambda: tap("H")), (8.8, screen("eyes_drawn")), (9.2, lambda: key("RightMouseButton", True)),
            (10.4, screen("eyes_aimed")), (10.6, lambda: key("RightMouseButton", False)), (11.0, lambda: tap("H")), (12.2, screen("eyes_away_again")),
            (12.6, lambda: tap("T")), (14.0, lambda: own(False)), (14.5, lambda: None)]


SCENES = {"quiet": quiet, "gaits": gaits, "draw": draw, "near": near, "tab": tab, "eyes": eyes, "guard": guard, "bandage": bandage, "held": held, "armed": lambda: held(True), "bare": bare, "fight": fight}
ORDER = [n for n in SCENES if not ONLY or n in ONLY]
