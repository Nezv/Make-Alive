"""Checks spec.py (S007). Plain Python:  python tools/P242_City_WaveFour/buildings/check_spec.py

500 seeds with the categories drawn by the generator, every sector x use x size x corner forced a few times,
and 200 streets of lots. Ends with "OK" and exit code 0, or lists what failed and exits 1.
"""
import json
import math
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import spec as S

SEEDS = 500
CELL = 0.5
EPS = 0.011
# The floor counts the contract asks of each size; size 5 is "nine and up".
SIZE_FLOORS = {1: (1, 2), 2: (3, 3), 3: (4, 5), 4: (6, 8), 5: (9, 18)}
CONTRACT_KEYS = ("id", "seed", "use", "size", "sector", "lot", "placement", "footprint", "street_edges",
                 "floors", "ground_h", "floor_h", "wall_t", "roof", "core", "style")

# The family names spec.py may ask for; read from openings.py (S008) itself when it is there
WINDOW_NAMES = {"sash_1x1", "sash_2x2", "casement", "arched", "segmental", "pivot", "ribbon", "curtain",
                "shuttered", "barred", "industrial_grid", "bathroom"}
DOOR_NAMES = {"panel_single", "panel_double", "shop_glazed", "shopfront_transom", "roll_shutter", "garage",
              "recessed_steps", "french"}
try:
    import openings as O
except Exception:  # not written yet, or being written
    O = None
else:
    WINDOW_NAMES = set(O.WINDOW_FAMILIES)
    DOOR_NAMES = set(O.DOOR_FAMILIES)

failures: list[str] = []
counted = Counter()


def check(ok: bool, what: str, s: dict | None = None) -> None:
    counted["checks"] += 1
    if not ok:
        failures.append(f"{what}  [{s['id']} {s['sector']} {s['use']} size {s['size']}]" if s else what)


def total_height(s):
    return s["ground_h"] + (s["floors"] - 1) * s["floor_h"]


def simple(poly) -> bool:
    e = S.edges_of(poly)
    n = len(e)
    for i in range(n):
        for j in range(i + 1, n):
            if (j - i) % n in (1, n - 1):
                continue
            if S.segment_distance(*e[i], *e[j]) < 0.05:
                return False
    for i in range(n):  # neighbours must turn, never fold back
        (a, b), (_, c) = e[i], e[(i + 1) % n]
        u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        if abs(u[0] * v[1] - u[1] * v[0]) < 1e-6 and u[0] * v[0] + u[1] * v[1] < 0:
            return False
    return True


def check_building(s: dict) -> None:
    check(all(k in s for k in CONTRACT_KEYS), "a contract key is missing", s)
    check(json.loads(json.dumps(s)) == s, "not plain JSON", s)
    sec = S.CATEGORIES["sector"][s["sector"]]
    poly, street, roof, core, style = s["footprint"], s["street_edges"], s["roof"], s["core"], s["style"]
    w, d, apron = s["lot"]["w"], s["lot"]["d"], s["lot"]["apron"]
    edges = S.edges_of(poly)
    n = len(edges)

    # footprint
    check(len(poly) >= 4 and simple(poly), "footprint is not simple", s)
    check(S.area(poly) > 30.0, "footprint is not counter-clockwise or is tiny", s)
    check(all(-EPS <= x <= w + EPS and -EPS <= y <= d + EPS for x, y in poly), "footprint leaves the lot", s)
    check(min(math.dist(a, b) for a, b in edges) >= 1.0, "an edge shorter than 1 m", s)

    # street edges and apron
    check(bool(street) and street[0] == 0 and len(set(street)) == len(street) and all(0 <= i < n for i in street),
          "bad street_edges", s)
    check(S.outward(*edges[0])[1] < -0.99, "edge 0 does not face the front street", s)
    check(math.dist(*edges[0]) >= 2.6, "the front edge is too short for a door", s)
    check(all(y >= apron - EPS for _, y in poly), "building on the front pavement", s)
    check(apron >= 1.5, "apron under 1.5 m", s)
    half = sec["gap"] / 2
    left, right = min(p[0] for p in poly), w - max(p[0] for p in poly)
    check(left >= (apron if s["corner"] == "left" else half) - EPS, "left side yard too small", s)
    check(right >= (apron if s["corner"] == "right" else half) - EPS, "right side yard too small", s)
    if s["corner"]:
        want = -1 if s["corner"] == "left" else 1
        check(any(S.outward(*edges[i])[0] * want > 0.99 for i in street), "corner lot without a side street edge", s)
        check(s["corner"] in s["lot"]["street_sides"], "lot.street_sides misses the corner", s)
    else:
        check(all(S.outward(*edges[i])[1] < -0.5 for i in street), "mid-block lot with a side street edge", s)

    # floors and heights
    lo, hi = SIZE_FLOORS[s["size"]]
    check(lo <= s["floors"] <= hi, f"{s['floors']} floors out of range", s)
    check(s["use"] != "mixed" or s["floors"] >= 2, "mixed use needs two floors", s)
    gh = sec["ground_shop"] if s["use"] != "residential" else sec["ground_home"]
    check(gh[0] - EPS <= s["ground_h"] <= gh[1] + EPS, "ground height out of range", s)
    check(sec["floor_h"][0] - EPS <= s["floor_h"] <= sec["floor_h"][1] + EPS, "floor height out of range", s)
    check(s["floor_h"] >= 2.9 and s["ground_h"] >= 2.9, "no room for 2.6 m clear", s)
    low = 2.9 + (lo - 1) * 2.9
    high = 6.0 + (hi - 1) * 4.5
    check(low - EPS <= total_height(s) <= high + EPS, "total height out of range", s)
    check(0.2 <= s["wall_t"] <= 0.5, "wall thickness", s)

    # stair core
    box = (core["x"], core["y"], core["w"], core["d"])
    tallest = max(s["ground_h"], s["floor_h"] if s["floors"] > 1 else 0)
    check(core["w"] >= 2.4 - EPS and core["d"] >= 4.6 - EPS, "core too small", s)
    check(core["d"] >= S.stair_depth_needed(tallest) - EPS, "core too short for the stair of this storey", s)
    check(S.rect_clearance(box, poly) >= s["wall_t"] - EPS, "core not inside the walls", s)
    check(S.rect_clearance(box, poly, street) >= 2.5 - EPS, "core on the street wall", s)

    # roof
    check(roof["kind"] in S.ROOFS, "unknown roof", s)
    check((roof["kind"] == "setback") == (s["size"] == 5), "setback roofs belong to towers", s)
    if roof["kind"] == "hip":
        check(s["shape"] in ("rect", "L") and 15 <= roof["pitch"] <= 50, "hip roof on an unfit shape", s)
        check(min(left, right, min(p[1] for p in poly), d - max(p[1] for p in poly)) >= roof["eave"] - EPS,
              "eave leaves the lot", s)
    else:
        check(0.4 <= roof["parapet_h"] <= 1.3, "parapet height", s)
    if roof["kind"] == "setback":
        pent = roof["penthouse"]["footprint"]
        xs, ys = [p[0] for p in pent], [p[1] for p in pent]
        prect = (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
        check(S.rect_clearance(prect, poly) >= s["wall_t"] - EPS, "penthouse outside the footprint", s)
        check(prect[0] <= box[0] + EPS and prect[1] <= box[1] + EPS and prect[0] + prect[2] >= box[0] + box[2] - EPS
              and prect[1] + prect[3] >= box[1] + box[3] - EPS, "penthouse does not cover the core", s)
        check(S.rect_clearance(prect, poly, street) >= 2.0, "penthouse not set back from the street", s)
        check(prect[2] * prect[3] <= 0.75 * S.area(poly), "penthouse as big as the roof", s)

    # style
    clear = style["edge_clear"]
    check(len(clear) == n and all(c > 0 for c in clear), "edge_clear wrong", s)
    for i in style["fire_escape_edges"]:
        check(clear[i] >= 1.3 and math.dist(*edges[i]) >= 4.5, "fire escape has no room", s)
        check(i not in s["street_edges"], "fire escape on a street wall", s)
    check(style["fire_escapes"] == bool(style["fire_escape_edges"]), "fire_escapes disagrees with its edges", s)
    if style["balcony"] == "hung":
        check(all(clear[i] >= 1.3 for i in style["balcony_edges"]), "hung balcony leaves the lot", s)
    check((style["balcony"] == "none") == (not style["balcony_edges"]), "balcony disagrees with its edges", s)
    check(style["window"] in style["window_families"], "window family list", s)
    check((style["shopfront"] is not None) == (s["use"] != "residential"), "shopfront and use disagree", s)
    if s["use"] != "residential":
        check(s["ground_h"] >= 3.4 - EPS, "shop floor too low", s)
    if style["wall"] == "curtain":
        check(style["base"] and 1 <= style["base"]["floors"] < s["floors"], "curtain wall without a base", s)
    check((style["wall"] == "curtain") == (style["window"] == "curtain"), "curtain wall and windows disagree", s)
    check(all(f in WINDOW_NAMES for f in style["window_families"]), "unknown window family", s)
    check(style["door"] in DOOR_NAMES and (style["shopfront"] is None or style["shopfront"] in DOOR_NAMES),
          "unknown door family", s)


def raster(s) -> int:
    """The footprint as a bit per half metre cell, from its own front-left corner."""
    poly = s["footprint"]
    x0, y0 = min(p[0] for p in poly), min(p[1] for p in poly)
    bits = 0
    for j in range(100):
        y = y0 + (j + 0.5) * CELL
        cuts = sorted(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                      for a, b in S.edges_of(poly) if (a[1] > y) != (b[1] > y))
        for a, b in zip(cuts[::2], cuts[1::2]):
            i0, i1 = math.ceil((a - x0) / CELL - 0.5), math.floor((b - x0) / CELL - 0.5)
            if i1 >= i0:
                bits |= ((1 << (i1 - i0 + 1)) - 1) << (j * 128 + i0)
    return bits


def silhouette_top(s) -> float:
    """Top of the parapet, the hip ridge or the penthouse: the height seen from the street."""
    roof = s["roof"]
    if roof["kind"] == "hip":
        xs, ys = [p[0] for p in s["footprint"]], [p[1] for p in s["footprint"]]
        return total_height(s) + math.tan(math.radians(roof["pitch"])) * min(max(xs) - min(xs), max(ys) - min(ys)) / 2
    return total_height(s) + (roof["penthouse"]["h"] if "penthouse" in roof else roof["parapet_h"])


def same_massing(a, b, bits_a=None, bits_b=None) -> bool:
    """Alike by all three: footprint (under 6 m2 apart), height (under 0.5 m) and roof (same kind and pitch)."""
    ra, rb = a["roof"], b["roof"]
    if ra["kind"] != rb["kind"] or abs(ra.get("pitch", 0) - rb.get("pitch", 0)) >= 6:
        return False
    if abs(silhouette_top(a) - silhouette_top(b)) >= 0.5:
        return False
    bits_a = raster(a) if bits_a is None else bits_a
    bits_b = raster(b) if bits_b is None else bits_b
    return (bits_a ^ bits_b).bit_count() * CELL * CELL < 6.0


def facade(s):
    st = s["style"]
    return (st["wall"], st["window"], st["ground"], st["door"], round(st["bay_w"] / 0.3), st["cornice"])


def check_difference(specs) -> str:
    """Two seeds differ by footprint, height or roof. Neighbouring seeds always; across all pairs a few small
    houses can coincide (there are only so many 7 x 9 m houses), never more than 2 in 10,000, and those must
    still differ on the facade (wall, windows, ground floor, door, bay width or cornice)."""
    bits = [raster(s) for s in specs]
    alike = [(i, j) for i, j in combinations(range(len(specs)), 2)
             if same_massing(specs[i], specs[j], bits[i], bits[j])]
    n = len(specs) * (len(specs) - 1) // 2
    near = [(specs[i]["id"], specs[j]["id"]) for i, j in alike if j - i == 1]
    twins = [(specs[i]["id"], specs[j]["id"]) for i, j in alike if facade(specs[i]) == facade(specs[j])]
    check(not near, f"neighbouring seeds look alike: {near[:5]}")
    check(not twins, f"two seeds look alike all over: {twins[:5]}")
    check(len(alike) <= n * 2e-4, f"{len(alike)} of {n} pairs alike by footprint, height and roof")
    big = sum(1 for i, j in alike if max(specs[i]["size"], specs[j]["size"]) >= 3)
    return (f"{n} pairs of seeds: {len(alike)} alike by footprint, height and roof ({big} of them of size 3 or more), "
            f"all of those differ on the facade; no neighbouring seeds alike")


def try_openings(specs) -> str:
    """Hands every spec to openings.py. A report only: that module has its own check."""
    if O is None:
        return "openings.py is not there yet: not tried"
    broke, doorless = [], []
    for s in specs:
        try:
            found = O.plan_openings(s)
        except Exception as exc:
            broke.append((s["id"], repr(exc)[:80]))
            continue
        if not any(o["floor"] == 0 and o["edge"] in s["street_edges"] and o["kind"] in ("door", "shopfront")
                   and o["w"] >= 1.0 and o["h"] >= 2.2 for o in found):
            doorless.append(s["id"])
    return (f"openings.py on {len(specs)} specs: {len(broke)} errors {broke[:3]}, "
            f"{len(doorless)} without a 1.0 x 2.2 m street door {doorless[:5]}")


def check_block(block, frontage=None) -> float:
    check(len({s["id"] for s in block}) == len(block), "two lots with one id")
    for k, s in enumerate(block):
        check_building(s)
        want = None if 0 < k < len(block) - 1 else ("left" if k == 0 else "right")
        check(s["corner"] == want, "corner lots are not at the ends", s)
        if want:
            check(len(s["street_edges"]) >= 2, "corner lot with one street edge", s)
    for a, b in zip(block, block[1:]):
        gap = a["placement"]["x"] + a["lot"]["w"] - b["placement"]["x"]
        check(abs(gap) < 0.02, f"lots overlap or leave a hole in the pavement ({gap:.2f} m)", b)
        check(not same_massing(a, b), "two neighbours look the same", b)
    closest = math.inf
    for a, b in combinations(block, 2):
        need = max(S.MIN_GAP, (S.CATEGORIES["sector"][a["sector"]]["gap"] + S.CATEGORIES["sector"][b["sector"]]["gap"]) / 2)
        dist = S.footprint_distance(a, b)
        closest = min(closest, dist)
        check(dist >= need - 0.03, f"footprints {dist:.2f} m apart, need {need:.2f}", b)
    return closest


def main() -> int:
    # 500 seeds, everything drawn by the generator
    specs = [S.make_spec(seed) for seed in range(SEEDS)]
    for s in specs:
        check_building(s)
    check(all(S.make_spec(s["seed"]) == s for s in specs), "same seed gave a different spec")
    check(all("b%d" % s["seed"] == s["id"] for s in specs), "ids do not follow the seed")

    # every category forced, mid-block and on both corners
    forced = [S.make_spec(1000 + 31 * k + n, use=use, size=size, sector=sector, corner=corner)
              for k, (sector, use, size, corner) in enumerate(
                  (a, b, c, e) for a in S.SECTORS for b in S.USES for c in S.SIZES for e in (None, "left", "right"))
              for n in range(12)]
    for s in forced:
        check_building(s)

    for key, wanted in (("sector", S.SECTORS), ("use", S.USES), ("size", S.SIZES), ("shape", S.SHAPES)):
        got = Counter(s[key] for s in specs)
        check(set(got) == set(wanted), f"500 seeds never give every {key}: {dict(got)}")
    roofs = Counter(s["roof"]["kind"] for s in specs)
    check(set(roofs) == set(S.ROOFS), f"500 seeds never give every roof: {dict(roofs)}")
    balconies = {s["style"]["balcony"] for s in specs}
    check(balconies == {"none", "juliet", "hung", "recessed"}, f"balcony kinds seen: {balconies}")
    families = {f for s in specs for f in s["style"]["window_families"]}
    check(len(families) >= 12, f"only {len(families)} window families asked for: {sorted(families)}")

    difference = check_difference(specs)

    # streets of lots
    closest = math.inf
    for seed in range(200):
        count = 1 + seed % 10
        kind = seed % 4
        kwargs = {}
        if kind == 1:
            kwargs["frontage"] = count * 21.0
        elif kind == 2:
            kwargs["frontage"] = count * 12.0
        elif kind == 3:
            kwargs["mix"] = [{"sector": S.SECTORS[(seed + i) % 5], "use": S.USES[(seed // 3 + i) % 3],
                              "size": 1 + (seed + 2 * i) % 5} for i in range(count)]
        block = S.make_block(seed, count, **kwargs)
        check(len(block) == count, "wrong number of lots")
        check(S.make_block(seed, count, **kwargs) == block, "same block seed gave a different block")
        closest = min(closest, check_block(block))
        if kind in (1, 2):
            length = sum(s["lot"]["w"] for s in block)
            spare = sum(sum(S._spare(s)) for s in block)
            if kind == 1 and count >= 2:
                check(length >= kwargs["frontage"] - 0.25, f"frontage {kwargs['frontage']} not filled: {length:.1f}")
            check(length <= kwargs["frontage"] + 0.1 or spare < 0.3 + 0.03 * count,
                  f"block longer than its frontage with {spare:.1f} m of side yard to spare")

    print(f"{SEEDS} seeds, {len(forced)} forced categories, 200 blocks, {counted['checks']} checks")
    for key in ("sector", "use", "size", "shape"):
        print(f"  {key}: " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(s[key] for s in specs).items(), key=str)))
    print("  roof: " + ", ".join(f"{k} {v}" for k, v in sorted(roofs.items())))
    print(f"  heights {min(map(total_height, specs)):.1f} to {max(map(total_height, specs)):.1f} m")
    print(f"  {difference}")
    print(f"  {try_openings(specs)}")
    print(f"  closest two footprints in any block: {closest:.2f} m")
    if failures:
        print(f"FAILED {len(failures)}:")
        for kind, n in Counter(f.split("  [")[0] for f in failures).most_common(30):
            first = next(f for f in failures if f.startswith(kind))
            print(f"  {n:>5} x {first}")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
