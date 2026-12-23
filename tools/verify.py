#!/usr/bin/env python3
"""P307: the verification routine. Launch the game, New Game, roll the group, roll the map, teleport, take pictures.

    python tools\\verify.py                  everything, unattended (offscreen, the editor build in -game)
    python tools\\verify.py --packaged       the installed game the Desktop shortcut opens (needs a package with P307)
    python tools\\verify.py --cars           four close views of city vehicles
    python tools\\verify.py --manual         stops at the teleports until someone writes <run>\\views.json
    python tools\\verify.py summary <run>    what is in the rolled city, for choosing views
    --show (a window instead of offscreen), --group-seed N, --city-seed N (replay a run), --views file.json

    python tools\\verify.py --world   the world routine (P315): no dice screen, survivors, zombies or buildings
                                      ([MAWorld] bBuildings or --buildings draws them); six views of the terrain

Pictures: work\\gated\\verify\\<run>\\ 1_group, 2_map, 3_.. to 6_.., sheet.png. Exit 0 when all six are there.

views.json: {"views": [{"name": "plaza", "cam": [x, z, height], "look": [x, z, height], "fov": 75, "stand": [x, z]}]}
Metres, x east, z south, as in layout.json (whose own points are [x, up, z] or [x, z]). "stand" puts the survivor there; "stand_up": the height of
the floor, for a room upstairs.
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIEWS = 4
CIVIC = ("hospital", "school", "police", "military", "supermarket", "pizza", "burger", "shop", "store")


def read_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def write_json(path, data):
    temp = Path(str(path) + ".tmp")
    temp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(temp, path)


# ---------------------------------------------------------------- the city, seen from its layout

def centroid(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def inside(point, poly):
    x, z = point
    hit = False
    for i, (ax, az) in enumerate(poly):
        bx, bz = poly[i - 1]
        if (az > z) != (bz > z) and x < ax + (z - az) / (bz - az) * (bx - ax):
            hit = not hit
    return hit


def blocked(point, layout):
    return any(len(b["footprint"]) > 2 and inside(point, b["footprint"]) for b in layout["buildings"])


def kind(building):
    text = " ".join(str(building.get(k, "")) for k in ("use", "role", "mesh", "id")).lower()
    return next((c for c in CIVIC if c in text), "")


def town_centre(layout):
    if layout.get("plazas"):
        return centroid(layout["plazas"][0]["polygon"])
    return (layout["spawn"][0], layout["spawn"][2])


def street_view(layout):
    cx, cz = town_centre(layout)
    best = None
    for road in layout["roads"]:
        (ax, az), (bx, bz) = road["a"], road["b"]
        length = math.hypot(bx - ax, bz - az)
        if length < 30:
            continue
        ux, uz = (bx - ax) / length, (bz - az) / length
        t = max(0.0, min(length, (cx - ax) * ux + (cz - az) * uz))
        px, pz = ax + ux * t, az + uz * t
        score = (not road.get("main"), math.hypot(px - cx, pz - cz))
        if best is None or score < best[0]:
            forward = 1.0 if length - t >= t else -1.0
            best = (score, px, pz, ux * forward, uz * forward)
    if best is None:
        return None
    _, x, z, ux, uz = best
    return {"name": "street", "cam": [x, z, 2.4], "look": [x + ux * 40, z + uz * 40, 3.0], "fov": 75,
            "stand": [x + ux * 6 - uz * 1.5, z + uz * 6 + ux * 1.5]}


def building_view(layout, rng):
    cx, cz = town_centre(layout)
    found = []
    for b in layout["buildings"]:
        doors = [d for d in b["doors"] if d.get("front")] or b["doors"]
        if not doors:
            continue
        door = doors[0]
        x, z = door["at"][0], door["at"][2]
        rank = CIVIC.index(kind(b)) if kind(b) else len(CIVIC)
        found.append((rank, math.hypot(x - cx, z - cz), b["id"], b, x, z, door["normal"]))
    if not found:
        return None
    _, _, _, b, x, z, (nx, nz) = min(found, key=lambda f: f[:3])
    height = max(float(b.get("height", 8.0)), 6.0)
    # As far out as the street allows: a camera inside the house across the road sees nothing.
    distance = next((d for d in (26, 21, 17, 14, 11, 9) if not blocked((x + nx * d, z + nz * d), layout)), 9)
    side = rng.choice((-1.0, 1.0)) * distance * 0.35
    cam = [x + nx * distance - nz * side, z + nz * distance + nx * side, min(height * 0.5 + 2.0, 9.0)]
    if blocked(cam[:2], layout):
        cam[0], cam[1] = x + nx * distance, z + nz * distance
    return {"name": kind(b) or "building", "cam": cam, "look": [x, z, height * 0.4], "fov": 75,
            "stand": [x + nx * 3.5, z + nz * 3.5]}


def overview_view(layout):
    cx, cz = town_centre(layout)
    return {"name": "overview", "cam": [cx - 90, cz + 130, 95.0], "look": [cx, cz, 0.0], "fov": 70}


def edge_view(layout):
    cx, cz = town_centre(layout)
    farms = [centroid(f["polygon"]) for f in layout.get("farms", []) if len(f["polygon"]) > 2]
    if farms:
        x, z = min(farms, key=lambda p: math.hypot(p[0] - cx, p[1] - cz))
        name = "farm"
    else:
        far = max(layout["buildings"], key=lambda b: math.hypot(b["origin"][0] - cx, b["origin"][2] - cz))
        x, z = far["origin"][0], far["origin"][2]
        name = "edge"
    d = math.hypot(cx - x, cz - z) or 1.0
    ux, uz = (cx - x) / d, (cz - z) / d
    return {"name": name, "cam": [x - ux * 25, z - uz * 25, 9.0], "look": [x + ux * 40, z + uz * 40, 1.0], "fov": 75,
            "stand": [x - ux * 12, z - uz * 12]}


def pick_views(layout):
    rng = random.Random(layout.get("seed", 0))
    views = [street_view(layout), building_view(layout, rng), overview_view(layout), edge_view(layout)]
    return [v for v in views if v]


def car_views(layout):
    """Frame different models, preferring clear sight lines away from other cars."""
    cars = layout.get("vehicles", [])
    candidates = []
    for car in cars:
        x, y, z = car["at"]
        dx, dz = car["dir"]
        length = math.hypot(dx, dz)
        if not length:
            continue
        dx, dz = dx / length, dz / length
        model = car["model"]
        distance = 10 if model.startswith(("bus", "fire", "army", "military")) else 6.5
        for side, end in [(1, 1), (-1, 1), (1, -1), (-1, -1)]:
            ux = end * .6 * dx - side * .8 * dz
            uz = end * .6 * dz + side * .8 * dx
            cx, cz = x + ux * distance, z + uz * distance
            if any(blocked((x + ux * d, z + uz * d), layout) for d in (2, 4, distance)):
                continue
            clearance = min((math.hypot(other["at"][0] - x - ux * d, other["at"][2] - z - uz * d)
                             for other in cars if other is not car for d in (2, 4, distance)), default=100)
            candidates.append((clearance, {"name": model, "cam": [cx, cz, y + 2.1],
                                           "look": [x, z, y + .95], "fov": 58}))
    views = []
    while candidates and len(views) < VIEWS:
        used = {v["name"] for v in views}
        # Outlying roads can be buried by hills. Prefer the central road network.
        best = max(candidates, key=lambda c: (c[0] >= 3, math.hypot(*c[1]["look"][:2]) < 400,
                                              c[1]["name"] not in used, c[0]))
        views.append(best[1])
        candidates = [c for c in candidates if c[1]["look"] != best[1]["look"]]
    return views


def world_views(layout):
    """Six views of the ground itself: the whole map from above, two obliques, water, farm, street level."""
    ends = [r[k] for r in layout["roads"] for k in ("a", "b")]
    x0, x1 = min(p[0] for p in ends), max(p[0] for p in ends)
    z0, z1 = min(p[1] for p in ends), max(p[1] for p in ends)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    high = max((x1 - x0) / 1.45, (z1 - z0) / 0.8)
    views = [
        {"name": "map", "cam": [cx, cz + 1, high], "look": [cx, cz, 0.0], "fov": 75},
        {"name": "south", "cam": [cx, z1 + 250, 550.0], "look": [cx, cz, 0.0], "fov": 75},
        {"name": "north_west", "cam": [x0 - 150, z0 - 150, 450.0], "look": [cx, cz, 0.0], "fov": 75},
    ]
    points = [p for r in layout.get("rivers", []) for p in r["points"] if x0 <= p[0] <= x1 and z0 <= p[1] <= z1]
    if points:
        x, z = min(points, key=lambda p: math.hypot(p[0] - cx, p[1] - cz))
        views.append({"name": "water", "cam": [x - 90, z + 110, 75.0], "look": [x, z, 0.0], "fov": 75})
    farms = [centroid(f["polygon"]) for f in layout.get("farms", []) if len(f["polygon"]) > 2]
    if farms:
        x, z = min(farms, key=lambda p: math.hypot(p[0] - cx, p[1] - cz))
        views.append({"name": "farm", "cam": [x - 70, z + 90, 45.0], "look": [x, z, 0.0], "fov": 75})
    spawn = layout["spawn"]
    views.append({"name": "ground", "cam": [spawn[0], spawn[2] + 12, 3.0], "look": [spawn[0], spawn[2] - 40, 1.5], "fov": 80})
    peak = layout.get("peak")
    if peak and peak[1] > 10:  # the highest hill, seen from the town's side of it
        dx, dz = cx - peak[0], cz - peak[2]
        away = math.hypot(dx, dz) or 1.0
        reach = min(away, 650.0)
        views[2] = {"name": "hills", "cam": [peak[0] + dx / away * reach, peak[2] + dz / away * reach, 40 + peak[1] * 0.5],
                    "look": [peak[0], peak[2], peak[1] * 0.4], "fov": 80}
    for name, dx, dz in (("east", x1 + 250, cz), ("west", x0 - 250, cz)):
        if len(views) < 6:
            views.append({"name": name, "cam": [dx, dz, 400.0], "look": [cx, cz, 0.0], "fov": 75})
    return views[:6]


def summary(run):
    layout = read_json(run / "layout.json")
    print(f"seed {layout['seed']} Ã‚Â· {layout['name']} Ã‚Â· spawn [x,z] {layout['spawn'][0]:.0f},{layout['spawn'][2]:.0f}")
    cx, cz = town_centre(layout)
    print(f"town centre {cx:.0f},{cz:.0f} Ã‚Â· {len(layout['buildings'])} buildings, {len(layout['roads'])} roads, "
          f"{len(layout.get('farms', []))} farms, {len(layout.get('plazas', []))} plazas")
    main = [r for r in layout["roads"] if r.get("main")]
    for r in main[:6]:
        print(f"  main street {r['a'][0]:.0f},{r['a'][1]:.0f} -> {r['b'][0]:.0f},{r['b'][1]:.0f} ({r['width']:.0f} m)")
    seen = {}
    for b in layout["buildings"]:
        k = kind(b)
        if k and seen.get(k, 0) < 2 and b["doors"]:
            seen[k] = seen.get(k, 0) + 1
            d = ([d for d in b["doors"] if d.get("front")] or b["doors"])[0]
            print(f"  {k}: door {d['at'][0]:.0f},{d['at'][2]:.0f} faces {d['normal'][0]:.1f},{d['normal'][1]:.1f}, "
                  f"height {b['height']:.0f} m")
    print("suggested views:", json.dumps(pick_views(layout)))


# ---------------------------------------------------------------- the run

def game_command(args):
    if getattr(args, "package_exe", None):
        target = Path(args.package_exe).resolve()
        if not target.is_file():
            sys.exit(f"verify: missing executable {target}")
        return [str(target)]
    if args.packaged:
        query = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut("
                 "[Environment]::GetFolderPath('Desktop')+'\\Make Alive.lnk'); $s.TargetPath")
        target = subprocess.run(["powershell", "-NoProfile", "-Command", query],
                                capture_output=True, text=True).stdout.strip()
        if not target or not Path(target).is_file():
            sys.exit("verify: no installed game behind the Desktop shortcut 'Make Alive'")
        return [target]
    engine = Path(os.environ.get("UNREAL") or r"C:\Program Files\Epic Games\UE_5.8")
    editor = engine / "Engine" / "Binaries" / "Win64" / "UnrealEditor.exe"
    return [str(editor), str(ROOT / "unreal" / "MakeAlive.uproject"), "/Game/Maps/Menu", "-game"]


def stop(process):
    # Our own process tree only (turn.py and the game under it).
    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)


def sheet(run, shots):
    try:
        from PIL import Image
    except ImportError:
        return None
    w, h = 640, 360
    page = Image.new("RGB", (w * 3, h * 2), "black")
    for i, shot in enumerate(shots[:6]):
        with Image.open(shot) as image:
            page.paste(image.convert("RGB").resize((w, h)), ((i % 3) * w, (i // 3) * h))
    page.save(run / "sheet.png")
    return run / "sheet.png"


def play(args):
    combat = getattr(args, "combat", False)
    run = Path(args.out) if args.out else ROOT / "work" / "gated" / "verify" / (time.strftime("%m-%d_%H%M%S") + f"_{os.getpid()}")
    run = run.resolve()
    run.mkdir(parents=True, exist_ok=True)
    log = run / "game.log"
    if log.exists() or (run / "layout.json").exists() or any(run.glob("[1-9]_*.png")):
        sys.exit(f"verify: choose a fresh run folder to avoid stale results: {run}")
    command = game_command(args) + [
        f"-MAVerify={run}", f"-abslog={log}", f"-UserDir={run / 'profile'}",  # your own saves and options stay untouched
        "-ini:Game:[MACity]:bRuntimeCity=True", "-ResX=1920", "-ResY=1080", "-ForceRes",
        "-unattended", "-CrashForUAT", "-NoMetaHumanAccountPortalLoginFallback", "-nosplash",
        "-MACombatProbe" if combat else "-NoSound",
        "-windowed" if args.show else "-RenderOffScreen",
    ]
    if args.group_seed:
        command.append(f"-MAVerifyGroup={args.group_seed}")
    if args.world:
        command.append("-MAWorld")
        command.append(f"-MACitySeed={args.city_seed or random.randint(1, 999999)}")
        if args.buildings:
            command.append("-MABuildings=1")
    elif args.city_seed:
        command.append(f"-MAVerifyCity={args.city_seed}")
    print(f"verify: run folder {run}", flush=True)
    process = subprocess.Popen([sys.executable, str(ROOT / "tools" / "night" / "turn.py"), "--ue", "--wait-only", "--no-watch", "--"]
                               + command, cwd=ROOT)
    started = None
    asked = False
    while process.poll() is None:
        time.sleep(2)
        if started is None and log.exists():
            started = time.time()  # waiting for the one Unreal slot does not count
        if started and time.time() - started > args.timeout * 60:
            print(f"verify: FAILED, no end after {args.timeout} minutes", flush=True)
            stop(process)
            break
        if not asked and (run / "layout.json").exists():
            if combat:
                # Keep the camera and pawn at spawn until the shot has resolved.
                progress = log.read_text(encoding="utf-8", errors="replace")
                if "MACOMBAT PASS " not in progress and "MACOMBAT FAIL " not in progress:
                    continue
            asked = True
            if args.cars:
                views = car_views(read_json(run / "layout.json"))
                if len(views) != VIEWS:
                    print("verify: insufficient vehicle positions. Check the editor build and city seed.")
                    stop(process)
                    return 1
                write_json(run / "views.json", {"views": views})
            elif args.views:
                write_json(run / "views.json", read_json(args.views))
            elif args.manual:
                summary(run)
                print(f"verify: write {run / 'views.json'} (15 minutes)", flush=True)
            else:
                pick = world_views if args.world else pick_views
                write_json(run / "views.json", {"views": pick(read_json(run / "layout.json"))})

    shots = sorted(run.glob("[1-9]_*.png"))
    wanted = 6 if args.world else 2 + VIEWS
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    bad = [ln for ln in text.splitlines() if "Fatal error" in ln or "Ensure condition failed" in ln or ": Error:" in ln]
    for line in [ln for ln in text.splitlines() if "LogVerify" in ln or "DICE " in ln]:
        print("  " + line[30:200])
    print(f"verify: {len(shots)} of {wanted} pictures, {len(bad)} error lines in game.log")
    for line in list(dict.fromkeys(ln[30:220] for ln in bad))[:8]:
        print("  " + line)
    made = sheet(run, shots) if shots else None
    print(f"verify: {made or run}")
    if combat:
        print_combat(text)
        if ("MACOMBAT PASS spent=1 dead=1 shot_playing=1" not in text or "MACOMBAT FAIL" in text
                or "VERIFY end: done" not in text or bad):
            print("verify: combat failed, verification incomplete or engine errors detected")
            return 1
    if process.returncode != 0:
        print(f"verify: game failed or timed out (exit {process.returncode})")
        return 1
    return 0 if len(shots) >= wanted else 1


def print_combat(text):
    import statistics
    view = None
    for line in text.splitlines():
        if "MACOMBAT " in line:
            print(line)
        if "VERIFY view " in line:
            view = line.split("VERIFY view ")[1].split(":")[0]
            samples = []
            elapsed = 0
        if view and "MAFRAME " in line:
            row = [float(v.split("=")[1]) for v in line.split("MAFRAME ")[1].split()]
            if elapsed >= 1000:  # Skip the first second after teleporting.
                samples.append(row)
            elapsed += row[0]
        if view and "VERIFY shot " in line:
            if samples:
                wall, game, render, gpu = zip(*samples)
                print(f"{view} {len(samples)} frames, {1000/statistics.mean(wall):.1f} FPS,"
                      f" median ms game {statistics.median(game):.1f} render {statistics.median(render):.1f}"
                      f" GPU {statistics.median(gpu):.1f}")
            view = None


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "summary":
        summary(Path(sys.argv[2]))
        return 0
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    package = parser.add_mutually_exclusive_group()
    package.add_argument("--packaged", action="store_true")
    package.add_argument("--package-exe", help="test a staged package before changing the desktop shortcut")
    parser.add_argument("--combat", action="store_true", help="test a live shot with audio enabled and log frame timings")
    parser.add_argument("--manual", action="store_true")
    parser.add_argument("--world", action="store_true", help="terrain only: no characters, no buildings")
    parser.add_argument("--buildings", action="store_true", help="with --world: draw the buildings")
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--group-seed", type=int)
    parser.add_argument("--city-seed", type=int)
    parser.add_argument("--views", help="a views.json to use instead of picking")
    parser.add_argument("--out", help="run folder (default: work/gated/verify/<time>)")
    parser.add_argument("--timeout", type=float, default=30, help="minutes, from the game's start")
    parser.add_argument("--cars", action="store_true", help="frame four vehicles in the rolled city")
    args = parser.parse_args()
    if args.combat and args.world:
        parser.error("--combat requires a survivor, unavailable in --world")
    if args.cars and (args.world or args.manual or args.views):
        parser.error("--cars selects its own city views")
    return play(args)


if __name__ == "__main__":
    sys.exit(main())
