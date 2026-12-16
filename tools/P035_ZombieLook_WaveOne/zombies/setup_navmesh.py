"""P053 (ZOM-19 / S128): Barkhead's navigation mesh: bounds volumes over the live city, the RecastNavMesh that bakes into the map,
and the path tests that prove street -> front door -> rooms -> stairs is one piece.

    python tools/unreal/live.py run tools/P035_ZombieLook_WaveOne/zombies/setup_navmesh.py [STEP=all|volumes|bake|verify] [SAVE=1]
        in /Game/Maps/Street as it stands (the editor kept open; no PIE). `all` = volumes, bake, verify, save the level.
    tools/unreal/build_street.py (-Build -City) calls apply() so the volumes and the RecastNavMesh settings come back with every
        build; the baked tiles come from this script's `bake` (a build cannot wait for the async tile jobs), so run it after -Build.

The agent is the zombie's: radius 34 cm, step 38 cm, slope 46 degrees. RuntimeGeneration is DynamicModifiersOnly: the tiles are
baked here and saved in the map; in the game only the nav modifiers (AMADoorActor's NavModifier, a closed door costs
UMANavArea_DoorClosed) change areas, no tile is rebuilt from geometry.

Output: work/gated/P053/report.md, paths.json, samples.json (the top view's data; work/gated/P053/navmesh_view.py draws it).
Nothing here calls quit_editor.
"""
import json
import math
import os
import time
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
CITY_JSON = Path(os.environ.get("MA_STREET") or ROOT / "models/city") / "city.json"
MODELS = ROOT / "unreal/Source_models"
OUT = ROOT / "work/gated/P053"
MAP = "/Game/Maps/Street"
PREFIX = "NavBounds_"
AGENT = {"agent_radius": 34.0, "agent_height": 176.0, "agent_max_step_height": 38.0, "agent_max_slope": 46.0}
CELL_M = 40.0        # the bounds volumes are runs of 40 m cells that hold a lot, a road, a plaza or a pier
PAD_M = 15.0
FLOOR_BELOW_CM = -300.0
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(text):
    unreal.log(f"NAVMESH {text}")


def place(x, y, z):
    """The city's metres (Y up) to Unreal's centimetres."""
    return unreal.Vector(x * 100.0, z * 100.0, y * 100.0)


def world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


# ------------------------------------------------------------------------------------------------ the volumes

def occupied_cells(street):
    """The CELL_M cells the city lives in: every lot, road, plaza and pier, padded."""
    occ = set()
    surfaces = street["surfaces"]

    def mark(x0, z0, x1, z1):
        for i in range(math.floor(x0 / CELL_M), math.floor(x1 / CELL_M) + 1):
            for j in range(math.floor(z0 / CELL_M), math.floor(z1 / CELL_M) + 1):
                occ.add((i, j))

    for b in street["buildings"]:
        xs, zs = [p[0] for p in b["lot"]], [p[1] for p in b["lot"]]
        mark(min(xs) - PAD_M, min(zs) - PAD_M, max(xs) + PAD_M, max(zs) + PAD_M)
    for r in surfaces["roads"]:
        n = max(1, int(math.dist(r["a"], r["b"]) / 10.0))
        half = r["road_w"] / 2 + r["curb_w"] + PAD_M
        for k in range(n + 1):
            x = r["a"][0] + (r["b"][0] - r["a"][0]) * k / n
            z = r["a"][1] + (r["b"][1] - r["a"][1]) * k / n
            mark(x - half, z - half, x + half, z + half)
    for p in list(surfaces["plazas"]) + list(surfaces["piers"]):
        xs, zs = [q[0] for q in p["polygon"]], [q[1] for q in p["polygon"]]
        mark(min(xs) - PAD_M, min(zs) - PAD_M, max(xs) + PAD_M, max(zs) + PAD_M)
    return occ


def boxes(street):
    """The cells merged to boxes (x0, z0, x1, z1 in metres): runs along x, equal runs on neighbouring rows joined."""
    rows = {}
    for i, j in occupied_cells(street):
        rows.setdefault(j, []).append(i)
    runs = {}
    for j, cols in rows.items():
        cols.sort()
        start = prev = cols[0]
        for i in cols[1:] + [None]:
            if i is None or i != prev + 1:
                runs.setdefault((start, prev), []).append(j)
                start = i
            prev = i
    out = []
    for (i0, i1), js in runs.items():
        js.sort()
        first = last = js[0]
        for j in js[1:] + [None]:
            if j is None or j != last + 1:
                out.append((i0 * CELL_M, first * CELL_M, (i1 + 1) * CELL_M, (last + 1) * CELL_M))
                first = j
            last = j
    return sorted(out)


def top_cm(street):
    return (max(b["top"] for b in street["buildings"]) + 8.0) * 100.0


def remove_previous():
    removed = 0
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith(PREFIX):
            actors.destroy_actor(a)
            removed += 1
    return removed


def spawn_volumes(street):
    """One NavMeshBoundsVolume per box, from just under the ground to above the tallest roof."""
    top = top_cm(street)
    mid_z = (top + FLOOR_BELOW_CM) / 2.0
    count = 0
    for n, (x0, z0, x1, z1) in enumerate(boxes(street)):
        volume = actors.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector((x0 + x1) * 50.0, (z0 + z1) * 50.0, mid_z))
        _, half = volume.get_actor_bounds(False)
        if half.x < 1.0 or half.y < 1.0 or half.z < 1.0:
            raise RuntimeError("the nav bounds volume has no box")
        volume.set_actor_scale3d(unreal.Vector((x1 - x0) * 50.0 / half.x, (z1 - z0) * 50.0 / half.y, (top - FLOOR_BELOW_CM) / 2.0 / half.z))
        volume.set_actor_label(f"{PREFIX}{n:02d}")
        volume.set_folder_path("Navigation")
        count += 1
    return count


def recast_actors():
    return [a for a in actors.get_all_level_actors() if isinstance(a, unreal.RecastNavMesh)]


def configure(nav):
    """The zombie's agent and the runtime rule on one RecastNavMesh actor. The agent's numbers are protected properties (Python
    cannot set them): they come from DefaultEngine.ini ([/Script/NavigationSystem.RecastNavMesh] and SupportedAgents); what is set
    here is only what Python may set, and what the actor holds is logged."""
    for key, value in (("runtime_generation", unreal.RuntimeGenerationType.DYNAMIC_MODIFIERS_ONLY),):
        try:
            nav.set_editor_property(key, value)
        except Exception as err:
            log(f"{key} left to the ini: {str(err)[:90]}")
    nav.set_actor_label("RecastNavMesh-Barkhead")
    nav.set_folder_path("Navigation")
    held = {}
    for key in list(AGENT) + ["runtime_generation", "tile_size_uu", "cell_height", "cell_size"]:
        try:
            held[key] = nav.get_editor_property(key)
        except Exception:
            held[key] = "?"
    log(f"RecastNavMesh holds {held}")


def remove_recast():
    """The navmesh actor is made anew each bake, from the ini (an actor in the map keeps the numbers it was made with)."""
    gone = 0
    for nav in recast_actors():
        actors.destroy_actor(nav)
        gone += 1
    return gone


def prepare_doors():
    """AMADoorActor gives its UNavModifierComponent the real area (UMANavArea_DoorClosed, UNavArea_Default when open) only in
    BeginPlay; in the editor the component still holds the engine's default, UNavArea_Null: a hole through every doorway, baked
    into the tiles. For the bake every door is an open doorway (UNavArea_Default); at BeginPlay the game's own ApplyNav switches
    the closed ones to DoorClosed over the baked tiles (DynamicModifiersOnly)."""
    seen = {}
    for a in actors.get_all_level_actors():
        if a.get_class().get_name() != "MADoorActor":
            continue
        mod = a.get_component_by_class(unreal.NavModifierComponent)
        if mod is None:
            continue
        name = str(mod.get_editor_property("area_class").get_name())
        seen[name] = seen.get(name, 0) + 1
        if name != "NavArea_Default":
            mod.set_area_class(unreal.NavArea_Default)
    log(f"door nav modifiers before the bake: {seen}; all set to NavArea_Default")


def apply(street):
    """build_street.py: the bounds volumes (recreated every build) and, when the level already has one, the navmesh's settings.
    The baked tiles come from this file's `bake` step."""
    removed = remove_previous()
    count = spawn_volumes(street)
    log(f"volumes {count} (removed {removed} earlier, {remove_recast()} navmesh actors)")
    prepare_doors()


# ------------------------------------------------------------------------------------------------ the tests

def nav_system():
    return unreal.NavigationSystemV1.get_navigation_system(world())


def project(point, extent=(60.0, 60.0, 100.0)):
    """The point on the navmesh nearest `point` (within `extent`), or None."""
    res = unreal.NavigationSystemV1.project_point_to_navigation(world(), point, None, None, unreal.Vector(*extent))
    if isinstance(res, tuple):
        ok, out = res[0], res[1]
        return out if ok else None
    return res


def path(a, b):
    """-> {ok, partial, length_cm, points}"""
    p = unreal.NavigationSystemV1.find_path_to_location_synchronously(world(), a, b, None, None)
    if p is None:
        return {"ok": False, "partial": False, "length_cm": 0.0, "points": 0}
    return {"ok": bool(p.is_valid()), "partial": bool(p.is_partial()), "length_cm": float(p.get_path_length()), "points": len(p.path_points)}


def v(p):
    return [round(p.x), round(p.y), round(p.z)]


def stair_targets(street):
    """For each building with a stair: the floor beyond the top of the highest ramp of level 0 and of the last level."""
    by_label = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    seen = {}
    out = []
    for b in street["buildings"]:
        arch = b.get("archetype", b["id"])
        if arch not in seen:
            f = MODELS / f"{arch}_collision.json"
            seen[arch] = json.loads(f.read_text(encoding="utf-8"))["hulls"] if f.exists() else []
        ramps = [h for h in seen[arch] if h["group"] == "stairs" and h["kind"] == "ramp" and h["level"] is not None]
        actor = by_label.get(b["id"])
        if not ramps or actor is None:
            continue
        tf = actor.get_actor_transform()
        out.append((b, ramps, tf))
    return out


def stair_point(ramps, tf, level):
    """The point 1 m past the high end of the highest ramp of `level`, in the world (cm)."""
    mine = [h for h in ramps if h["level"] == level]
    if not mine:
        return None
    best = max(mine, key=lambda h: max(p[2] for p in h["verts"]))
    zmax = max(p[2] for p in best["verts"])
    zmin = min(p[2] for p in best["verts"])
    hi = [p for p in best["verts"] if p[2] > zmax - 1.0]
    lo = [p for p in best["verts"] if p[2] < zmin + 60.0 + 1.0 and p[2] > zmin - 1.0] or best["verts"]
    hx, hy = sum(p[0] for p in hi) / len(hi), sum(p[1] for p in hi) / len(hi)
    lx, ly = sum(p[0] for p in lo) / len(lo), sum(p[1] for p in lo) / len(lo)
    d = math.hypot(hx - lx, hy - ly) or 1.0
    px, py = hx + (hx - lx) / d * 100.0, hy + (hy - ly) / d * 100.0
    return tf.transform_location(unreal.Vector(px, py, zmax + 8.0))


def door_target(b):
    """A spot in the building's deepest room: the inner doorway farthest from its street door, a metre to the side
    that is on the navmesh."""
    doors = b["world_physics"]["doors"]
    fronts = [d for d in doors if d["kind"] == "front"] or doors[:1]
    inner = [d for d in doors if d["kind"] == "inner"]
    if not inner or not fronts:
        return None
    f = fronts[0]["at"]
    d = max(inner, key=lambda q: math.dist((q["at"][0], q["at"][2]), (f[0], f[2])))
    tx, tz = d["tan"]
    cand = []
    for s in (1.0, -1.0):
        cand.append(place(d["at"][0] - tz * s, d["at"][1] + 0.3, d["at"][2] + tx * s))
    return cand


def run_tests(street):
    start_m = street["spawn"]["at"]
    start = place(start_m[0], start_m[1] + 0.3, start_m[2])
    s_nav = project(start, (200.0, 200.0, 150.0))
    results, failures = [], []

    def test(kind, name, goal, note=""):
        g = project(goal)
        row = {"kind": kind, "name": name, "goal": v(goal), "note": note}
        if g is None:
            row.update(ok=False, why="goal not on the navmesh", partial=False, length_cm=0.0, points=0, straight_cm=0.0)
        elif s_nav is None:
            row.update(ok=False, why="spawn not on the navmesh", partial=False, length_cm=0.0, points=0, straight_cm=0.0)
        else:
            r = path(s_nav, g)
            row.update(r, goal_nav=v(g), straight_cm=round(math.dist((s_nav.x, s_nav.y, s_nav.z), (g.x, g.y, g.z))))
            row["ok"] = r["ok"] and not r["partial"]
            row["why"] = "" if row["ok"] else ("partial path" if r["partial"] else "no path")
        results.append(row)
        if not row["ok"]:
            failures.append(row)

    wanted = ("hospital", "townhall", "police", "police", "school", "school", "walkup_a", "tower_a", "slab", "tower_b")
    picked, used = [], set()
    pool = {}
    for b in street["buildings"]:
        pool.setdefault(b["role"], []).append(b)
    for role in wanted:
        for b in pool.get(role, []):
            if b["id"] not in used and door_target(b):
                picked.append(b)
                used.add(b["id"])
                break
    for b in street["buildings"]:   # fill up to ten with any building that has inner doors
        if len(picked) >= 10:
            break
        if b["id"] not in used and door_target(b) and len(b["world_physics"]["doors"]) >= 5:
            picked.append(b)
            used.add(b["id"])
    for b in picked[:10]:
        cand = door_target(b)
        goal = next((c for c in cand if project(c) is not None), cand[0])
        test("room", f"{b['id']} ({b['role']}, {b['district']})", goal)
    surfaces = street["surfaces"]
    for pier in surfaces["piers"][:3]:
        (ax, az), (bx, bz) = pier["a"], pier["b"]
        d = math.hypot(bx - ax, bz - az) or 1.0
        test("pier", f"{pier['id']} far end", place(bx - (bx - ax) / d * 1.5, pier["y"] + 0.3, bz - (bz - az) / d * 1.5))
    gate = surfaces["military_gate"]
    gx, gz = gate["at"]
    fx, fz = gate["facing"]
    test("gate", "military gate, outside (road side)", place(gx + fx * 4.0, 0.4, gz + fz * 4.0))
    test("gate", "military gate, doorway", place(gx, 0.4, gz))
    test("gate", "military gate, inside the compound", place(gx - fx * 8.0, 0.5, gz - fz * 8.0))
    pad = next((p for p in surfaces["plazas"] if p["id"] == "military_pad"), None)
    if pad:
        xs, zs = [q[0] for q in pad["polygon"]], [q[1] for q in pad["polygon"]]
        test("gate", "military pad centre", place(sum(xs) / 4.0, pad["y"] + 0.3, sum(zs) / 4.0))
    stairs = stair_targets(street)
    done_roles = set()
    for b, ramps, tf in stairs:
        levels = sorted({h["level"] for h in ramps})
        if b["role"] in done_roles or len(levels) < 1:
            continue
        done_roles.add(b["role"])
        for level in (levels[0], levels[-1]):
            p = stair_point(ramps, tf, level)
            if p is not None:
                test("stair", f"{b['id']} ({b['role']}) top of ramp level {level} (floor {level + 1})", p)
        if len(done_roles) >= 6:
            break
    return results, failures, s_nav


def sample_view(street, s_nav, district="centre", step_m=1.0):
    """The navmesh sampled on a grid over one district (the top view's data): [x_m, z_m, up_m] of every cell the navmesh covers."""
    inside = [b for b in street["buildings"] if b["district"] == district]
    xs = [p[0] for b in inside for p in b["lot"]]
    zs = [p[1] for b in inside for p in b["lot"]]
    x0, x1, z0, z1 = min(xs) - 12, max(xs) + 12, min(zs) - 12, max(zs) + 12
    x1 = min(x1, x0 + 190)
    z1 = min(z1, z0 + 190)
    hit = []
    x = x0
    while x <= x1:
        z = z0
        while z <= z1:
            g = project(place(x, 0.55, z), (step_m * 50.0, step_m * 50.0, 60.0))
            if g is not None:
                hit.append([round(x, 2), round(z, 2), round(g.z / 100.0, 2)])
            z += step_m
        x += step_m
    return {"district": district, "bounds_m": [x0, z0, x1, z1], "step_m": step_m, "cells": hit,
            "buildings": [{"id": b["id"], "footprint": b["footprint"], "doors": [d["at"] for d in b["world_physics"]["doors"]]} for b in street["buildings"]
                          if b["district"] == district]}


def verify(street):
    results, failures, s_nav = run_tests(street)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "paths.json").write_text(json.dumps({"spawn": v(s_nav) if s_nav else None, "results": results}, indent=1), encoding="utf-8")
    ok = [r for r in results if r["ok"]]
    lines = ["# P053 navmesh path tests", "",
             f"Start: the spawn {v(s_nav) if s_nav else 'NOT ON THE NAVMESH'} (cm). {len(ok)}/{len(results)} goals reached by a full path "
             "(`UNavigationSystemV1::FindPathToLocationSynchronously`, default agent, the editor world, no PIE).", "",
             "| kind | goal | goal (cm) | result | length m | points | straight m |", "|---|---|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['kind']} | {r['name']} | {r['goal']} | {'ok' if r['ok'] else 'FAIL: ' + r['why']} | {r['length_cm'] / 100:.1f} | {r['points']} | {r['straight_cm'] / 100:.1f} |")
    if failures:
        lines += ["", "## Failures", ""] + [f"- {r['kind']} {r['name']} at {r['goal']}: {r['why']}" for r in failures]
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for r in results:
        log(f"{'OK  ' if r['ok'] else 'FAIL'} {r['kind']:5s} {r['name']} -> length {r['length_cm'] / 100:.1f} m, {r['points']} points, straight {r['straight_cm'] / 100:.1f} m {r['why'] if not r['ok'] else ''}")
    log(f"{len(ok)}/{len(results)} paths ok")
    return results, failures, s_nav


# ------------------------------------------------------------------------------------------------ bake

class Bake:
    """Builds the tiles over ticks (the tile jobs run asynchronously), then runs `after`."""

    def __init__(self, street, after, finish):
        self.street, self.after, self.finish = street, after, finish
        self.ticks = 0
        self.calm = 0
        self.retries = 0
        self.stopped = False
        self.started = time.time()
        self.stage = "spawn"
        self.handle = unreal.register_slate_post_tick_callback(self.tick)

    def stop(self, error=None):
        if self.stopped:
            return
        self.stopped = True
        unreal.unregister_slate_post_tick_callback(self.handle)
        self.finish(error)

    def tick(self, _dt):
        if self.stopped:
            return
        try:
            self.ticks += 1
            w = world()
            if self.stage == "spawn":
                if self.ticks == 1:
                    prepare_doors()
                if self.ticks >= 30:   # the nav system takes the new volumes (and the removed navmesh) in over a few ticks
                    unreal.SystemLibrary.execute_console_command(w, "RebuildNavigation")
                    self.stage, self.ticks = "configure", 0
            elif self.stage == "configure":
                navs = recast_actors()
                if not navs and self.ticks % 100 == 0:
                    unreal.SystemLibrary.execute_console_command(w, "RebuildNavigation")
                if navs:
                    for nav in navs:
                        configure(nav)
                    unreal.SystemLibrary.execute_console_command(w, "RebuildNavigation")
                    self.stage, self.ticks = "build", 0
                    log(f"RecastNavMesh actors {len(navs)}: configured, building")
                elif self.ticks > 1500:
                    self.stop("no RecastNavMesh actor appeared (is there a NavMeshBoundsVolume?)")
            elif self.stage == "build":
                if time.time() - self.started > 1800:
                    self.stop("the navmesh build took more than 30 minutes")
                    return
                busy = unreal.NavigationSystemV1.is_navigation_being_built(w) if self.ticks > 5 else True
                self.calm = 0 if busy else self.calm + 1
                if self.ticks % 120 == 0:
                    log(f"building ... {time.time() - self.started:.0f} s")
                if self.calm >= 60:
                    spawn = self.street["spawn"]["at"]
                    if project(place(spawn[0], spawn[1] + 0.3, spawn[2]), (200.0, 200.0, 150.0)) is None:
                        self.retries += 1   # "not being built" before the first tile job was queued: the spawn has no navmesh yet
                        log(f"no navmesh at the spawn yet (try {self.retries}), building again")
                        if self.retries > 4:
                            self.stop("the navmesh never came up at the spawn")
                            return
                        unreal.SystemLibrary.execute_console_command(w, "RebuildNavigation")
                        self.calm, self.ticks = 0, 0
                        return
                    log(f"navmesh built in {time.time() - self.started:.0f} s")
                    self.after()
                    self.stop()
        except Exception:
            import traceback
            text = traceback.format_exc()
            unreal.log_error(text)
            self.stop(text)


def ensure_map():
    """Other scripts share this editor: the street must be the open level before anything here touches it."""
    if world().get_path_name().split(".")[0] != MAP:
        if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP):
            raise RuntimeError(f"could not open {MAP}")
        log(f"opened {MAP}")


def main():
    street = json.loads(CITY_JSON.read_text(encoding="utf-8"))
    step = os.environ.get("STEP", "all")
    ensure_map()
    if step in ("all", "volumes"):
        removed = remove_previous()
        log(f"volumes {spawn_volumes(street)} (removed {removed} earlier, {remove_recast()} navmesh actors)")
    if step == "volumes":
        return
    if step == "verify":
        verify(street)
        return

    def after():
        results, failures, s_nav = verify(street)
        if os.environ.get("VIEW", "1") != "0" and s_nav is not None:
            view = sample_view(street, s_nav, os.environ.get("DISTRICT", "centre"))
            (OUT / "samples.json").write_text(json.dumps(view), encoding="utf-8")
            log(f"sampled {len(view['cells'])} navmesh cells of district {view['district']}")
        if os.environ.get("SAVE", "1") != "0":
            unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
            log("level saved")

    if "LIVE" not in globals():
        raise RuntimeError("run this through tools/unreal/live.py (it needs the editor's ticks)")
    finish = LIVE.defer()   # noqa: F821
    LIVE.state["p053_bake"] = Bake(street, after, finish)   # noqa: F821


if __name__ == "__main__" or "LIVE" in globals():
    # imported by build_street.py (name is "setup_navmesh"): only apply() is used there
    main()
