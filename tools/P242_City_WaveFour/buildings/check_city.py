"""S132 check: Barkhead from city_layout.make_city over many seeds. Plain Python, no Blender.

    python tools/P242_City_WaveFour/buildings/check_city.py [--seeds 20] [--first 2611]

For every seed: at most 25 archetypes, none over 10 floors, every one used; 72-82 buildings, each a copy of its
archetype with only the placement changed (lot, footprint, core and doors recomputed from spec.street_point and
spec.street_fronts match city.json); buildings[0] on Main Street West (x = -8.5, facing +X) by the spawn;
footprints at least 1.5 m apart; no lot in a road corridor, the bay, a pier or a military wall; every building's
front door opens onto a road or plaza with at least 2 m clear; the trees (1,800-3,500, all six species) out of
roads, lots, farm plots, the bay and the military pad; at least 200 Wave 3 parcels, clear of the Wave 2 lots, the
roads and each other; 28-36 farm plots clear of the roads; 40-46 lamps, two at the
military gate and none in the farm regions; mean height core > middle ring > border;
the provisions (a hospital, two schools, the military outpost top right, three police departments and the rest).
The first seed is made twice: same seed, same city.json. Prints FAIL lines and a summary; exit code 1 on any.
"""
import argparse
import copy
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import spec as S  # noqa: E402
import city_layout as C  # noqa: E402

EPS = 0.05


def corridor(r):
    return r["road_w"] / 2 + r["curb_w"]


def grid_of(items, box_of, cell=40.0):
    g = C.Index(cell)
    for it in items:
        g.add(it, box_of(it))
    return g


def check(seed: int, twice: bool = False) -> tuple[list[str], dict]:
    bad = []
    js = C.make_city(seed)
    if twice and json.dumps(js, sort_keys=True) != json.dumps(C.make_city(seed), sort_keys=True):
        bad.append("same seed, different city.json")
    js = json.loads(json.dumps(js))  # as a reader sees it
    surf = js["surfaces"]
    for key in ("layout_type", "seed", "scale_m_per_px", "origin_px", "floor_y", "pavement_y", "road_half", "front_x",
                "archetypes", "surfaces", "buildings", "wave3_lots", "forest", "lamps", "ground_water", "rain_cover"):
        if key not in js:
            bad.append(f"no {key}")
    if js["layout_type"] != "city" or js["scale_m_per_px"] != 1.5 or js["origin_px"] != [370, 392]:
        bad.append("wrong layout_type, scale or origin")
    for key in ("base", "roads", "plazas", "water", "seawalls", "piers", "military_walls", "farms"):
        if key not in surf:
            bad.append(f"no surfaces.{key}")

    # archetypes
    archs = {a["id"]: a for a in js["archetypes"]}
    if len(archs) != len(js["archetypes"]):
        bad.append("archetype ids repeat")
    if len(archs) > 25:
        bad.append(f"{len(archs)} archetypes, more than 25")
    for a in js["archetypes"]:
        if a["floors"] > 10:
            bad.append(f"{a['id']}: {a['floors']} floors")
        if not a["id"].startswith(f"c{seed}_a"):
            bad.append(f"{a['id']}: not a c{seed}_aNN id")
        again = S.make_spec(a["seed"], use=a["use"], size=a["size"], sector=a["sector"], corner=a["corner"])
        again["id"] = a["id"]
        if "program" in a:  # city_layout.PROGRAM: the floor plan of its own (topology/), on top of make_spec
            again["program"] = a["program"]
        if json.dumps(again, sort_keys=True) != json.dumps(a, sort_keys=True):
            bad.append(f"{a['id']}: not what make_spec({a['seed']}) makes")
    used = {b["archetype"] for b in js["buildings"]}
    for a in archs:
        if a not in used:
            bad.append(f"{a}: archetype never placed")

    # buildings: copies of their archetype, placed
    bs = js["buildings"]
    if not 72 <= len(bs) <= 82:
        bad.append(f"{len(bs)} buildings, not 72-82")
    for b in bs:
        s = b["spec"]
        arch = archs.get(b["archetype"])
        if arch is None:
            bad.append(f"{b['id']}: unknown archetype")
            continue
        same = copy.deepcopy(arch)
        same["placement"] = s["placement"]
        if json.dumps(same, sort_keys=True) != json.dumps(s, sort_keys=True):
            bad.append(f"{b['id']}: spec differs from its archetype beyond the placement")
        if b["glb"] != f"{arch['id']}.glb":
            bad.append(f"{b['id']}: glb {b['glb']}")
        pl = s["placement"]
        if b["placed"] != {"origin": [pl["x"], C.FLOOR_Y, round(-pl["y"], 2) + 0.0], "rot_y": pl["rot"]}:
            bad.append(f"{b['id']}: placed does not follow the placement")
        lot = [[p[0], p[2]] for p in (S.street_point(s, x, y, 0) for x, y in S.rect_points(0, 0, s["lot"]["w"], s["lot"]["d"]))]
        fp = [[p[0], p[2]] for p in (S.street_point(s, x, y, 0) for x, y in s["footprint"])]
        fr = S.street_fronts(s)
        if lot != b["lot"] or fp != b["footprint"]:
            bad.append(f"{b['id']}: lot or footprint not from the spec")
        if fr["doors"] != b["doors"] or fr["sign_blanks"] != b["sign_blanks"]:
            bad.append(f"{b['id']}: doors not from the spec")
        if b["floors"] > 10:
            bad.append(f"{b['id']}: {b['floors']} floors")

    # buildings[0]: Main Street West by the spawn
    b0 = bs[0]
    o = b0["placed"]["origin"]
    if abs(o[0] - -8.5) > 1e-6 or abs(b0["placed"]["rot_y"] - 90.0) > 1e-6 or not -16.0 <= o[2] <= 2.0:
        bad.append(f"buildings[0] at {o}, turned {b0['placed']['rot_y']}: not Main Street West by the spawn")
    if not any(d["front"] and d["normal"][0] > 0.99 for d in b0["doors"]):
        bad.append("buildings[0]: no front door facing +X")
    if max(p[0] for p in b0["lot"]) > -8.5 + EPS:
        bad.append("buildings[0]: lot over the spine's lot line")

    roads = surf["roads"]
    road_grid = grid_of(roads, lambda r: C.bbox([r["a"], r["b"]], corridor(r)))
    water = [tuple(p) for p in surf["water"]["polygon"]]
    walls = surf["military_walls"]
    piers = surf["piers"]
    plazas = surf["plazas"]
    pad = next(pl["polygon"] for pl in plazas if pl["kind"] == "military_pad")
    open_plazas = [pl for pl in plazas if pl["kind"] != "military_pad"]
    fp_grid = grid_of(bs, lambda b: C.bbox(b["footprint"]))

    for b in bs:
        lot, fp = b["lot"], b["footprint"]
        for r in road_grid.near(C.bbox(lot, 2)):
            if C.poly_seg_dist(lot, r["a"], r["b"]) < corridor(r) - EPS:
                bad.append(f"{b['id']}: lot in the corridor of {r['id']}")
                break
        if C.poly_poly_dist(lot, water) <= 0.0:
            bad.append(f"{b['id']}: lot in the bay")
        for p in piers:
            if C.poly_poly_dist(lot, p["polygon"]) <= 0.0:
                bad.append(f"{b['id']}: lot on {p['id']}")
        for w in walls:
            if C.poly_seg_dist(lot, w["a"], w["b"]) < w["t"] / 2 + 0.5:
                bad.append(f"{b['id']}: lot against military wall {w['id']}")
        for pl in open_plazas:
            if C.overlaps(lot, pl["polygon"]):
                bad.append(f"{b['id']}: lot in plaza {pl['id']}")
        for other in fp_grid.near(C.bbox(fp, 2)):
            if other["id"] <= b["id"]:
                continue
            dd = C.poly_poly_dist(fp, other["footprint"])
            if dd < S.MIN_GAP - 1e-6:
                bad.append(f"{b['id']} and {other['id']}: footprints {dd:.2f} m apart")
        # the front door onto a road or plaza
        fronts = [d for d in b["doors"] if d["front"]]
        if not fronts:
            bad.append(f"{b['id']}: no front street door")
        for d in fronts:
            p = (d["at"][0], d["at"][2])
            n = d["normal"]
            reach, s = None, 0.25
            while s <= 14.0 and reach is None:
                q = (p[0] + n[0] * s, p[1] + n[1] * s)
                if any(S.point_segment(q, r["a"], r["b"]) <= corridor(r) for r in road_grid.near((q[0], q[1], q[0], q[1]))) \
                        or any(S.inside(q, pl["polygon"]) for pl in open_plazas):
                    reach = s
                s += 0.25
            if reach is None:
                bad.append(f"{b['id']} {d['id']}: the front door reaches no road")
                continue
            q0 = (p[0] + n[0] * 0.05, p[1] + n[1] * 0.05)
            q1 = (p[0] + n[0] * max(reach + 0.3, 2.0), p[1] + n[1] * max(reach + 0.3, 2.0))
            for other in fp_grid.near(C.bbox([q0, q1], 1)):
                poly = other["footprint"]
                if S.inside(q0, poly) or any(S.segments_cross(q0, q1, a, c) for a, c in S.edges_of(poly)):
                    bad.append(f"{b['id']} {d['id']}: {other['id']} stands in front of the door")
                    break
            for w in walls:
                if S.segment_distance(q0, q1, w["a"], w["b"]) < 0.3:
                    bad.append(f"{b['id']} {d['id']}: a military wall in front of the door")

    # roads keep out of the bay (all but the pier spurs, which end at the shore)
    for r in roads:
        if r["name"].startswith("Pier Spur"):
            continue
        if any(S.segment_distance(r["a"], r["b"], a, c) < corridor(r) for a, c in S.edges_of(water)) or S.inside(r["a"], water):
            bad.append(f"{r['id']}: road in the bay")
    tiers = {r["tier"] for r in roads}
    if tiers != {1, 2, 3, 4, 5}:
        bad.append(f"road tiers {sorted(tiers)}")

    # farm plots
    farms = surf["farms"]
    if not 28 <= len(farms) <= 36:
        bad.append(f"{len(farms)} farm plots, not 28-36")
    for f in farms:
        for r in road_grid.near(C.bbox(f["polygon"], 2)):
            if C.poly_seg_dist(f["polygon"], r["a"], r["b"]) < corridor(r):
                bad.append(f"{f['id']}: in the corridor of {r['id']}")
                break
    farm_grid = grid_of(farms, lambda f: C.bbox(f["polygon"]))
    lot_grid = grid_of(bs, lambda b: C.bbox(b["lot"]))

    # Wave 3
    w3 = js["wave3_lots"]
    if not 200 <= len(w3) <= 280:
        bad.append(f"{len(w3)} wave 3 lots, not 200-280")
    w3_grid = grid_of(w3, lambda p: C.bbox(p["polygon"]))
    for p in w3:
        poly = p["polygon"]
        for k in ("id", "center", "w", "d", "rot_y", "district", "target_size", "sector"):
            if k not in p:
                bad.append(f"{p['id']}: no {k}")
        if not 1 <= p["target_size"] <= 5:
            bad.append(f"{p['id']}: target size {p['target_size']}")
        for b in lot_grid.near(C.bbox(poly, 1)):
            if C.overlaps(poly, b["lot"]):
                bad.append(f"{p['id']}: on {b['id']}")
        for r in road_grid.near(C.bbox(poly, 2)):
            if C.poly_seg_dist(poly, r["a"], r["b"]) < corridor(r) - EPS:
                bad.append(f"{p['id']}: in the corridor of {r['id']}")
                break
        for q in w3_grid.near(C.bbox(poly)):
            if q["id"] > p["id"] and C.overlaps(poly, q["polygon"]):
                bad.append(f"{p['id']} and {q['id']}: overlap")

    # forest
    trees = js["forest"]
    wild = [t for t in trees if "park" not in t]
    if not 1800 <= len(trees) <= 3500:
        bad.append(f"{len(trees)} trees, not 1800-3500")
    if {t["species"] for t in trees} != set(C.SPECIES):
        bad.append("not all six tree species")
    water_box = C.bbox(water)
    for t in trees:
        q = (t["at"][0], t["at"][2])
        box = (q[0], q[1], q[0], q[1])
        where = None
        if any(S.point_segment(q, r["a"], r["b"]) < corridor(r) for r in road_grid.near(box)):
            where = "a road"
        elif any(S.inside(q, b["lot"]) for b in lot_grid.near(box)):
            where = "a lot"
        elif any(S.inside(q, f["polygon"]) for f in farm_grid.near(box)):
            where = "a farm plot"
        elif C.boxes_meet(box, water_box) and S.inside(q, water):
            where = "the bay"
        elif S.inside(q, pad):
            where = "the military outpost"
        elif "park" not in t and any(S.inside(q, p["polygon"]) for p in w3_grid.near(box)):
            where = "a wave 3 lot"
        if where:
            bad.append(f"tree at {q} in {where}")
            if len(bad) > 40:
                break

    # lamps
    if not 40 <= len(js["lamps"]) <= 46:
        bad.append(f"{len(js['lamps'])} lamps, not 40-46")
    # S132: the military gate is lit, the farms are dark (SPECS 6.29)
    gate = surf["military_gate"]["at"]
    lamp_xz = [(lamp["at"][0], lamp["at"][2]) for lamp in js["lamps"]]
    if sum(math.dist(q, gate) <= 25.0 for q in lamp_xz) < 2:
        bad.append("fewer than 2 lamps within 25 m of the military gate")
    farm_lamps = [q for q in lamp_xz for reg in js["farm_regions"].values() if S.inside(q, [tuple(p) for p in reg])]
    if farm_lamps:
        bad.append(f"{len(farm_lamps)} lamps in the farm regions, e.g. {farm_lamps[0]}")

    # the height gradient
    zones = {}
    for b in bs:
        c = (sum(p[0] for p in b["lot"]) / 4, sum(p[1] for p in b["lot"]) / 4)
        zones.setdefault(C.zone_of(c), []).append(b["height"])
    mean = {z: sum(v) / len(v) for z, v in zones.items()}
    if not all(z in mean for z in ("core", "mid", "border")) or not mean["core"] > mean["mid"] > mean["border"]:
        bad.append(f"height gradient broken: {mean}")

    # provisions
    roles = {}
    for b in bs:
        if "provision" in b:
            roles.setdefault(b["provision"]["role"], []).append(b)
            pr = b["provision"]
            if not pr.get("label") or not pr.get("needs"):
                bad.append(f"{b['id']}: provision without label or needs")
    want = {"hospital": 1, "school": 2, "police": 3, "military": 4, "castle_townhall": 1, "harbour_warehouse": 2,
            "fire_station": 1, "supermarket": 1, "gas_station": 2, "farmstead": 4}
    for role, n in want.items():
        if len(roles.get(role, [])) < n:
            bad.append(f"{len(roles.get(role, []))} {role}, want {n}")
    for b in roles.get("military", []):
        o = b["placed"]["origin"]
        if not (o[0] > 200 and o[2] < -200):
            bad.append(f"{b['id']}: military outside the top right")
    if len(roles.get("farmstead", [])) > 6:
        bad.append("more than 6 farmsteads")
    ids = [b["id"] for b in bs]
    for need in ("prov_hospital", "prov_school_west", "prov_school_east", "prov_military_hq", "prov_police_central",
                 "prov_police_west", "prov_police_east", "prov_castle_townhall"):
        if need not in ids:
            bad.append(f"no {need}")
    if len(set(ids)) != len(ids):
        bad.append("building ids repeat")

    stats = {"archetypes": len(archs), "buildings": len(bs), "wave3": len(w3), "farms": len(farms), "trees": len(trees),
             "wild": len(wild), "lamps": len(js["lamps"]), "provisions": sum(len(v) for v in roles.values()),
             "check_door": sum(1 for b in bs if b.get("check_door")), "mean": mean}
    return bad, stats


def _run(args):
    seed, twice = args
    try:
        return seed, *check(seed, twice)
    except Exception as exc:  # a city that cannot be made at all
        return seed, [f"make_city failed: {exc!r}"], None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--first", type=int, default=2611)
    a = ap.parse_args(argv)
    seeds = list(range(a.first, a.first + a.seeds))
    fails = 0
    totals = {}
    workers = max(1, min(len(seeds), (os.cpu_count() or 2) - 1, 8))
    with ProcessPoolExecutor(workers) as pool:
        for seed, bad, st in pool.map(_run, [(s, s == seeds[0]) for s in seeds]):
            for line in bad[:8]:
                print(f"FAIL seed {seed}: {line}")
            if len(bad) > 8:
                print(f"FAIL seed {seed}: ... and {len(bad) - 8} more")
            fails += 1 if bad else 0
            if st:
                m = st["mean"]
                print(f"seed {seed}: {st['archetypes']} archetypes, {st['buildings']} buildings ({st['provisions']} provisions, "
                      f"{st['check_door']} door checks), {st['wave3']} wave 3 lots, {st['farms']} farm plots, "
                      f"{st['trees']} trees, {st['lamps']} lamps; mean height core {m.get('core', 0):.1f} / "
                      f"mid {m.get('mid', 0):.1f} / border {m.get('border', 0):.1f} m")
    print(f"{len(seeds) - fails} of {len(seeds)} cities pass")
    print("PASS" if fails == 0 else "FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
