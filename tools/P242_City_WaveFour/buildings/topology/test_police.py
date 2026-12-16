"""Checks for topology/police.py (P279). Plain Python, no Blender.

    python tools/P242_City_WaveFour/buildings/topology/test_police.py            20 city seeds (2611..2630), program + interior checks, sheet
    python tools/P242_City_WaveFour/buildings/topology/test_police.py --no-sheet  checks only
    python tools/P242_City_WaveFour/buildings/topology/test_police.py --first 1   seeds 1..20 instead

The default seeds are the reference city seed's range (2611 is city_layout's own example seed).
For each seed: city_layout.make_archetypes(seed) -> the police archetype (spec["program"] == "police"),
interior.plan_rooms(spec, openings), then
  * the room program: ground floor reception/waiting/interview x2-3/booking/holding corridor/cell x3-6/
    evidence/armory/locker room/toilet, and every upper floor corridor/bullpen/chief office/briefing/
    records/break room/radio room/toilet (rooms of at least 4.3 m2 count: repair() folds smaller ones);
  * the entry room behind the street door is the reception;
  * every room reachable from the street door (links graph);
  * every cell and the booking opens off the holding corridor by a door-sized wall run (>= 1.30 m of
    usable shared wall, the same threshold the holding-block gameplay needs);
  * corridor and holding-corridor legs at least interior.CW (1.57 m) wide (SPECS 6.15);
  * check_interior.check_building (strict stair), with a grid walk on the first seed;
  * replay every seed twice through plan_rooms and require the same graph;
  * variation across the seed range: shapes, floor counts, interview 2/3, cells 3-6, upper toilet
    1/2 and bullpen counts must actually vary (not one frozen plan).
Writes work/gated/topology/police/plans_3x2.png: the first six seeds, every floor, rooms coloured
and labelled by kind.
"""
import argparse
import math
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILDINGS = HERE.parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(BUILDINGS))
sys.dont_write_bytecode = True

import city_layout  # noqa: E402
import interior as I  # noqa: E402
import check_interior as C  # noqa: E402

SEEDS = list(range(2611, 2631))
OUT = ROOT / "work" / "gated" / "topology" / "police" / "plans_3x2.png"
GROUND_REQ = (("reception", 1, 1), ("waiting", 1, None), ("interview", 2, 3), ("booking", 1, 1),
              ("holding_corridor", 1, 1), ("cell", 3, 6), ("evidence", 1, 1), ("armory", 1, 1),
              ("locker_room", 1, 1), ("toilet", 1, None))
UPPER_REQ = (("corridor", 1), ("bullpen", 1), ("chief_office", 1), ("briefing", 1), ("records", 1),
             ("break_room", 1), ("radio_room", 1), ("toilet", 1))
HOLD_TOUCH = 1.30


def counts(graph, level):
    return Counter(r["kind"] for r in graph["rooms"] if r["floor"] == level and r["area"] >= 4.3)


def check_corridor_legs(shell, rooms, fails, who):
    """rooms: iterable of (kind, rects, area, id). Corridor legs must be at least CW wide."""
    for kind, rects, area, rid in rooms:
        if kind in ("corridor", "holding_corridor"):
            thin = I.thin_parts([tuple(x) for x in rects], I.CW - 0.02)
            thin_area = sum(shell.reg_area([t]) for t in thin)
            if thin_area > max(1.0, 0.18 * area):
                fails.append(f"{who}: {kind} {rid} has {thin_area:.2f} m2 narrower than {I.CW} m")


def check_holding_adjacency(shell, rooms, fails, who):
    """rooms: iterable of (kind, rects, id). Every cell and booking needs a door-sized run."""
    holding = [rects for kind, rects, _rid in rooms if kind == "holding_corridor"]
    if not holding:
        return
    for kind, rects, rid in rooms:
        if kind not in ("cell", "booking"):
            continue
        best = max(I.touch_length(shell, rects, h) for h in holding)
        if not any(I.usable_segments(shell, rects, h, HOLD_TOUCH) for h in holding):
            fails.append(f"{who}: {kind} {rid} touches holding corridor for {best:.2f} m (want >= {HOLD_TOUCH:.2f} m)")


def check_program(spec, graph, fails, who):
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    rooms = {r["id"]: r for r in graph["rooms"]}
    g0 = counts(graph, 0)
    for kind, lo, hi in GROUND_REQ:
        n = g0[kind]
        if n < lo or (hi is not None and n > hi):
            fails.append(f"{who}: ground {kind} x{n} (want {lo}..{hi if hi is not None else '+'})")
    for level in range(1, spec["floors"]):
        cf = counts(graph, level)
        for kind, lo in UPPER_REQ:
            if cf[kind] < lo:
                fails.append(f"{who}: floor {level} {kind} x{cf[kind]} (want {lo}+)")
    entry = rooms.get(graph["entry"])
    if entry is None or entry["kind"] != "reception":
        fails.append(f"{who}: entry room is {entry['kind'] if entry else None}, want reception")
    # reachable from the street door
    near = {r: [] for r in rooms}
    for a, b, _k in graph["links"]:
        near[a].append(b)
        near[b].append(a)
    seen, todo = {graph["entry"]}, [graph["entry"]]
    while todo:
        for n in near[todo.pop()]:
            if n not in seen:
                seen.add(n)
                todo.append(n)
    if len(seen) != len(rooms):
        fails.append(f"{who}: {len(rooms) - len(seen)} rooms unreachable from the street door")
    # cells and booking must open off the holding corridor with a door-sized wall run
    check_holding_adjacency(
        shell,
        [(r["kind"], [tuple(x) for x in r["rects"]], r["id"]) for r in graph["rooms"] if r["floor"] == 0],
        fails, who)
    # corridor legs at least CW wide (2 cm tolerance for settle snapping)
    check_corridor_legs(
        shell,
        [(r["kind"], [tuple(x) for x in r["rects"]], r["area"], r["id"])
         for r in graph["rooms"] if r["floor"] < spec["floors"]],
        fails, who)


def program_table(spec, graph):
    g0 = counts(graph, 0)
    gtxt = " ".join(f"{k}×{g0[k]}" for k, _lo, _hi in GROUND_REQ)
    utxts = []
    for level in range(1, spec["floors"]):
        cf = counts(graph, level)
        utxts.append(" ".join(f"{k}×{cf[k]}" for k, _lo in UPPER_REQ))
    upper = utxts[0] if utxts and all(u == utxts[0] for u in utxts) else " | ".join(utxts)
    return gtxt, upper


# ------------------------------------------------------------------ the sheet

COLOURS = {"stair": (214, 205, 188), "corridor": (232, 226, 214), "reception": (250, 230, 190),
           "waiting": (246, 243, 220), "interview": (240, 236, 250), "booking": (250, 214, 200),
           "holding_corridor": (225, 205, 205), "cell": (245, 190, 190), "evidence": (230, 220, 245),
           "armory": (215, 200, 235), "locker_room": (210, 235, 240), "toilet": (200, 230, 250),
           "bullpen": (238, 244, 230), "chief_office": (250, 230, 190), "briefing": (240, 240, 210),
           "records": (230, 225, 210), "break_room": (245, 240, 220), "radio_room": (210, 225, 245),
           "storage": (235, 232, 228)}


def font(size, bold=False):
    from PIL import ImageFont
    for name in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def fit_font(draw, text, max_w, bold=True):
    for size in (13, 12, 11, 10, 9, 8):
        f = font(size, bold)
        if draw.textlength(text, font=f) <= max_w:
            return f, size
    return font(8, bold), 8


def make_sheet(plans, path):
    """plans: [(seed, spec, graph, openings)] -> one 3x2 sheet, every floor of every seed."""
    from PIL import Image, ImageDraw
    cols, rows = 3, 2
    cell_w, cell_h, header = 1240, 640, 52
    legend_h = 84
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h + legend_h), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    kinds_seen = []
    for idx, (seed, spec, graph, openings) in enumerate(plans[:6]):
        ox, oy = (idx % cols) * cell_w, (idx // cols) * cell_h
        shell = I.Shell(spec["footprint"], spec["wall_t"])
        xs = [p[0] for p in spec["footprint"]]
        ys = [p[1] for p in spec["footprint"]]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        bw, bd = x1 - x0, y1 - y0
        d.text((ox + 16, oy + 10),
               f"seed {seed} · {spec['id']} · {spec.get('shape')} · {spec['floors']} floors · police",
               font=font(20, True), fill=(0, 0, 0))
        nf = spec["floors"]
        pw = (cell_w - 18 * (nf + 1)) // nf
        scale = pw / bw
        ph = int(bd * scale)
        py = oy + header + max(0, (cell_h - header - ph) // 2)
        for level in range(nf):
            px0 = ox + 18 + level * (pw + 18)
            label = "ground" if level == 0 else f"floor {level}"
            d.text((px0, oy + 30), label, font=font(15, True), fill=(40, 40, 40))

            def px(p, px0=px0, py=py):
                return (px0 + (p[0] - x0) * scale, py + (y1 - p[1]) * scale)

            def rect(r):
                a, b = px((r[0], r[1])), px((r[2], r[3]))
                return (a[0], b[1], b[0], a[1])

            d.polygon([px(p) for p in spec["footprint"]], fill=(92, 88, 84))
            d.polygon([px(p) for p in shell.poly], fill=(255, 255, 255))
            rooms = [r for r in graph["rooms"] if r["floor"] == level]
            for room in rooms:
                kinds_seen.append(room["kind"])
                for r in room["rects"]:
                    for poly in shell.pieces(tuple(r)):
                        d.polygon([px(p) for p in poly], fill=COLOURS.get(room["kind"], (240, 240, 240)))
            for wall in graph["walls"][level]:
                for poly in shell.pieces(tuple(wall)):
                    d.polygon([px(p) for p in poly], fill=(52, 50, 48))
            for door in (x for x in graph["doors"] if x["floor"] == level):
                c, u, half, t = door["c"], door["u"], door["hole_w"] / 2, door["t"] / 2 + 0.02
                gap = (c - t, u - half, c + t, u + half) if door["axis"] == "x" else (u - half, c - t, u + half, c + t)
                d.rectangle(rect(gap), fill=(255, 255, 255))
                for end in (u - half, u + half):
                    a, b = ((c - t, end), (c + t, end)) if door["axis"] == "x" else ((end, c - t), (end, c + t))
                    d.line((px(a), px(b)), fill=(176, 108, 40), width=3)
            for op in openings:
                if op["floor"] != level:
                    continue
                a, along, n = I.opening_frame(spec, op)
                pts = [(a[0] + along[0] * u + n[0] * v, a[1] + along[1] * u + n[1] * v)
                       for u, v in ((op["u"], 0), (op["u"] + op["w"], 0),
                                    (op["u"] + op["w"], spec["wall_t"]), (op["u"], spec["wall_t"]))]
                colour = (200, 120, 40) if op["kind"] in ("door", "shopfront") else (130, 184, 220)
                d.polygon([px(p) for p in pts], fill=colour)
            for room in rooms:
                best = max(room["rects"], key=lambda r: min(r[2] - r[0], r[3] - r[1]) * 3 + (r[2] - r[0]) * (r[3] - r[1]) * 0.1)
                spot = ((best[0] + best[2]) / 2, (best[1] + best[3]) / 2)
                room_w = (best[2] - best[0]) * scale
                text = room["kind"]
                f, _sz = fit_font(d, text, max(30, room_w * 1.7))
                cx, cy = px(spot)
                d.text((cx, cy - 4), text, font=f, fill=(20, 20, 20), anchor="mm")
                if (best[3] - best[1]) * scale > 30:
                    d.text((cx, cy + 9), f"{room['area']:.0f} m²", font=font(9), fill=(70, 70, 70), anchor="mm")
        d.rectangle((ox, oy, ox + cell_w - 1, oy + cell_h - 1), outline=(180, 180, 180), width=2)
    # legend
    ly = rows * cell_h + 14
    d.text((16, ly - 4), "kinds:", font=font(15, True), fill=(0, 0, 0))
    x = 110
    for kind in sorted(set(kinds_seen)):
        wlabel = d.textlength(kind, font=font(13, True))
        if x + 26 + wlabel > cols * cell_w - 10:
            break
        d.rectangle((x, ly, x + 20, ly + 16), fill=COLOURS.get(kind, (240, 240, 240)), outline=(52, 50, 48))
        d.text((x + 26, ly + 1), kind, font=font(13, True), fill=(0, 0, 0))
        x += 30 + wlabel + 14
    d.text((16, ly + 34), "orange ticks in walls = doorways · blue in the outer wall = windows · orange blocks = street doors",
           font=font(13), fill=(70, 70, 70))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
    print(f"wrote {path}")
    return path


# ------------------------------------------------------------------ main

def check_variation(stats, fails, label):
    """The seed range must exercise more than one police plan, not one frozen layout."""
    shapes, floors, inter, cells, toilets, bullpens = (
        stats["shapes"], stats["floors"], stats["interview"], stats["cells"],
        stats["upper_toilets"], stats["bullpens"])
    if len(shapes) < 4:
        fails.append(f"{label}: shapes do not vary enough: {dict(shapes)}")
    if not {4, 5} <= set(floors):
        fails.append(f"{label}: floor counts do not vary (4/5): {dict(floors)}")
    if set(inter) != {2, 3}:
        fails.append(f"{label}: ground interview counts do not vary (2/3): {dict(inter)}")
    if len(cells) < 3 or min(cells) != 3 or max(cells) < 4:
        fails.append(f"{label}: ground cell counts do not vary enough (3..6): {dict(cells)}")
    if any(n < 3 or n > 6 for n in cells):
        fails.append(f"{label}: cell count outside 3..6: {dict(cells)}")
    if not {1, 2} <= set(toilets):
        fails.append(f"{label}: upper toilets do not vary (1/2): {dict(toilets)}")
    if 1 not in bullpens or max(bullpens) < 2:
        fails.append(f"{label}: upper bullpen counts do not vary: {dict(bullpens)}")


def main(argv):
    ap = argparse.ArgumentParser(description="Check topology/police.py")
    ap.add_argument("--no-sheet", action="store_true")
    ap.add_argument("--seeds", type=int, default=20, help="city seeds through plan_rooms (FIRST..FIRST+N-1)")
    ap.add_argument("--first", type=int, default=2611, help="first city seed (default 2611, the reference city)")
    a = ap.parse_args(argv)
    seeds = list(range(a.first, a.first + a.seeds))
    fails = []
    plans = []
    stats = {"shapes": Counter(), "floors": Counter(), "interview": Counter(), "cells": Counter(),
             "upper_toilets": Counter(), "bullpens": Counter()}
    print(f"police topology: {len(seeds)} city seeds")
    for n, seed in enumerate(seeds):
        arcs, _roles, ops = city_layout.make_archetypes(seed)
        spec = [x for x in arcs if x.get("program") == "police"][0]
        openings = ops[spec["id"]]
        graph = I.plan_rooms(spec, openings)
        who = f"seed {seed} ({spec['id']}, {spec.get('shape')}, {spec['floors']} floors)"
        check_program(spec, graph, fails, who)
        res = C.Result()
        C.check_building(spec, openings, graph, res, who, True, walk=(n == 0))
        for rule, _who, what in res.fails:
            fails.append(f"{who}: check_interior [{rule}] {what}")
        # every seed replays identically, not only the first few
        if I.plan_rooms(spec, openings) != graph:
            fails.append(f"{who}: not repeatable (same seed, different plan)")
        gtxt, utxt = program_table(spec, graph)
        print(f"  seed {seed:>4} {spec.get('shape'):<8} {spec['floors']} fl  ground: {gtxt}")
        print(f"           upper: {utxt}")
        stats["shapes"][spec.get("shape")] += 1
        stats["floors"][spec["floors"]] += 1
        g0 = counts(graph, 0)
        stats["interview"][g0["interview"]] += 1
        stats["cells"][g0["cell"]] += 1
        for level in range(1, spec["floors"]):
            cf = counts(graph, level)
            stats["upper_toilets"][cf["toilet"]] += 1
            stats["bullpens"][cf["bullpen"]] += 1
        if n < 6:
            plans.append((seed, spec, graph, openings))
    if len(seeds) >= 10:
        check_variation(stats, fails, f"seeds {seeds[0]}..{seeds[-1]}")
    if not a.no_sheet:
        make_sheet(plans, OUT)
    print("variation: " + "  ".join(
        f"{name}={dict(stats[key])}" for name, key in (
            ("shapes", "shapes"), ("floors", "floors"), ("interview", "interview"),
            ("cells", "cells"), ("upper_toilets", "upper_toilets"), ("bullpens", "bullpens"))))
    if fails:
        print(f"FAIL: {len(fails)} problems")
        for f in fails[:60]:
            print(f"  {f}")
        return 1
    print(f"OK: all {len(seeds)} police buildings hold the program, are reachable, every cell and booking "
          f"touches the holding corridor (>= {HOLD_TOUCH:.2f} m), corridors >= {I.CW} m, replay identically, "
          f"and pass check_interior (seed {seeds[0]} also walked)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
