"""P276 checks for road-aligned irregular farm fields in both producers.

    python tools/P242_City_WaveFour/world/test_farm_shapes.py
    python tools/P242_City_WaveFour/world/test_farm_shapes.py --world-seed 1 --legacy-seed 2611

Plain Python. Checks:
  * world_roll fields: deterministic replay, numeric row_angle_deg, seeded
    irregular convex polygons aligned to nearby main roads, clear of roads,
    water and settlement cells, and unchanged world checks / weights.
  * city_gen farm stage: world farm polygons and row_angle_deg carried into
    city farm records, replay matches, fields clear of city roads, water and
    settlement cell footprints (access farm tracks excluded as field spurs).
  * city_layout (Barkhead): deterministic farm replay, numeric row_angle_deg,
    irregular polygons aligned to nearby roads, clear of every road corridor
    (including farm tracks), water, urban outline and each other, plot count
    and crop/pasture weights preserved.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "P242_City_WaveFour" / "buildings"))
sys.dont_write_bytecode = True

import world_roll as WR       # noqa: E402
import city_weights as CW     # noqa: E402
import city_gen as CG         # noqa: E402
import city_layout as CL      # noqa: E402


def poly_area(poly):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2.0


def point_in_poly(p, poly):
    px, py = p
    hit = False
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[1] > py) != (b[1] > py) and px < a[0] + (py - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            hit = not hit
    return hit


def point_seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1.0)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def segments_cross(a, b, c, d):
    def side(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)

    def within(p, q, r):
        return (min(p[0], q[0]) - 1e-9 <= r[0] <= max(p[0], q[0]) + 1e-9
                and min(p[1], q[1]) - 1e-9 <= r[1] <= max(p[1], q[1]) + 1e-9)

    s1, s2, s3, s4 = side(a, b, c), side(a, b, d), side(c, d, a), side(c, d, b)
    if s1 * s2 < 0 and s3 * s4 < 0:
        return True
    return ((s1 == 0 and within(a, b, c)) or (s2 == 0 and within(a, b, d))
            or (s3 == 0 and within(c, d, a)) or (s4 == 0 and within(c, d, b)))


def seg_seg_dist(a, b, c, d):
    if segments_cross(a, b, c, d):
        return 0.0
    return min(point_seg_dist(a, c, d), point_seg_dist(b, c, d),
               point_seg_dist(c, a, b), point_seg_dist(d, a, b))


def poly_seg_dist(poly, a, b):
    if point_in_poly(a, poly) or point_in_poly(b, poly):
        return 0.0
    return min(seg_seg_dist(p, q, a, b) for p, q in zip(poly, poly[1:] + poly[:1]))


def poly_poly_dist(pa, pb):
    if point_in_poly(pa[0], pb) or point_in_poly(pb[0], pa):
        return 0.0
    return min(seg_seg_dist(a, b, c, d)
               for a, b in zip(pa, pa[1:] + pa[:1])
               for c, d in zip(pb, pb[1:] + pb[:1]))


def poly_rect_overlap(poly, x0, y0, x1, y1):
    """Separating-axis overlap for a convex polygon and an axis-aligned cell square."""
    rect = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    axes = [(1.0, 0.0), (0.0, 1.0)]
    for a, b in zip(poly, poly[1:] + poly[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        if abs(dx) + abs(dy) > 1e-12:
            axes.append((-dy, dx))
    for ax, ay in axes:
        n = math.hypot(ax, ay) or 1.0
        ax, ay = ax / n, ay / n
        pa = [p[0] * ax + p[1] * ay for p in poly]
        pb = [p[0] * ax + p[1] * ay for p in rect]
        if max(pa) < min(pb) - 1e-5 or max(pb) < min(pa) - 1e-5:
            return False
    return True


def centroid(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def norm_angle(deg):
    a = float(deg) % 180.0
    return a - 180.0 if a > 90.0 else a


def angle_diff(a, b):
    return abs(((float(a) - float(b) + 90.0) % 180.0) - 90.0)


def check_row_angle(farm, label):
    assert "row_angle_deg" in farm, f"{label}: missing row_angle_deg"
    a = farm["row_angle_deg"]
    assert isinstance(a, (int, float)) and not isinstance(a, bool), f"{label}: row_angle_deg {a!r} not numeric"
    assert math.isfinite(a), f"{label}: non-finite row_angle_deg"
    assert -90.0001 <= a <= 90.0001, f"{label}: row_angle_deg {a} outside (-90, 90]"
    return float(a)


def check_shape(poly, label, min_verts=5):
    assert isinstance(poly, list) and len(poly) >= 3, f"{label}: polygon has {len(poly)} vertices"
    for p in poly:
        assert len(p) == 2 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in p), \
            f"{label}: bad vertex {p!r}"
    assert poly_area(poly) > 1.0, f"{label}: degenerate polygon"
    if min_verts:
        assert len(poly) >= min_verts, f"{label}: expected irregular polygon with >= {min_verts} vertices, got {len(poly)}"
    # Not an axis-aligned rectangle.
    if len(poly) == 4 and all(abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6
                              for a, b in zip(poly, poly[1:] + poly[:1])):
        raise AssertionError(f"{label}: axis-aligned rectangle")


def nearest_segment_angle(point, segments):
    best = None
    for a, b in segments:
        d = point_seg_dist(point, a, b)
        if best is None or d < best[0] - 1e-12:
            ang = norm_angle(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
            best = (d, ang)
    assert best is not None, "no road segments to align with"
    return best[0], best[1]


def nearby_road_alignment(point, angle, segments, near_m=50.0):
    """Best row-angle match among the nearest road segments (ties/corners)."""
    ds = []
    for a, b in segments:
        d = point_seg_dist(point, a, b)
        ang = norm_angle(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
        ds.append((d, ang))
    dmin = min(d for d, _a in ds)
    return min(angle_diff(angle, ang) for d, ang in ds if d <= dmin + near_m)


def world_road_segments(world, include_local=True):
    segs = []
    for rd in world["roads"]:
        if not include_local and rd.get("class") == "local":
            continue
        pts = rd.get("polyline") or []
        for a, b in zip(pts, pts[1:]):
            segs.append(((a[0], a[1]), (b[0], b[1])))
    return segs


def check_world_producer(seed):
    rules = json.loads((HERE / "world_rules.json").read_text(encoding="utf-8"))
    w1 = WR.roll_world(seed, rules)
    w2 = WR.roll_world(seed, rules)
    assert json.dumps(w1, sort_keys=True, separators=(",", ":")) == \
        json.dumps(w2, sort_keys=True, separators=(",", ":")), "world_roll replay differs"
    fails = WR.check_world(w1, rules)
    assert not fails, f"world_roll check_world failed: {fails[:4]}"
    farms = w1["farms"]
    assert farms, "world seed has no farms"
    cols, rows, cell_m = w1["map"]["cols"], w1["map"]["rows"], w1["map"]["cell_m"]
    water_rows = w1["grid"]["water"]
    road_cells = set()
    for rd in w1["roads"]:
        road_cells.update(rd.get("cells", []))
    settlement_cells = set()
    for s in w1["settlements"]:
        settlement_cells.update(s.get("cells", []))
    align_segments = world_road_segments(w1, include_local=False)
    align_diffs = []
    kinds = {}
    for f in farms:
        label = f"world {seed} {f['id']}"
        poly = [(p[0], p[1]) for p in f["polygon"]]
        check_shape(poly, label, min_verts=5)
        angle = check_row_angle(f, label)
        kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
        assert f.get("cells"), f"{label}: no farm cells"
        for cell in f["cells"]:
            c, r = cell % cols, cell // cols
            assert water_rows[r][c] == ".", f"{label}: covers water cell {cell}"
            assert cell not in road_cells, f"{label}: covers road cell {cell}"
            assert cell not in settlement_cells, f"{label}: covers settlement cell {cell}"
        # Hard road clearance against every world road corridor.
        min_clr = None
        for rd in w1["roads"]:
            pts = rd.get("polyline") or []
            half = float(rd["width_m"]) / 2.0
            for a, b in zip(pts, pts[1:]):
                d = poly_seg_dist(poly, (a[0], a[1]), (b[0], b[1]))
                if min_clr is None or d < min_clr:
                    min_clr = d
                assert d >= half + 0.5, f"{label}: {d:.2f} m from {rd['id']} corridor (half {half})"
        # Water and settlement cells are full grid squares in the city.
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        c0, c1 = int(math.floor(min(xs) / cell_m)), int(math.floor(max(xs) / cell_m))
        r0, r1 = int(math.floor(min(ys) / cell_m)), int(math.floor(max(ys) / cell_m))
        for rr in range(max(0, r0), min(rows - 1, r1) + 1):
            for cc in range(max(0, c0), min(cols - 1, c1) + 1):
                cell = rr * cols + cc
                if water_rows[rr][cc] != "." or cell in settlement_cells:
                    assert not poly_rect_overlap(poly, cc * cell_m, rr * cell_m,
                                                 (cc + 1) * cell_m, (rr + 1) * cell_m), \
                        f"{label}: polygon touches water/settlement cell {cell}"
        # Row alignment: the polygon long axis follows a nearby main/highway road.
        align_diffs.append(nearby_road_alignment(centroid(poly), angle, align_segments))
    assert set(kinds) <= {"crop", "pasture"} and kinds, f"world {seed}: bad kinds {kinds}"
    assert max(align_diffs) <= 10.0, \
        f"world {seed}: row angle not road-aligned, max {max(align_diffs):.1f} deg"
    total_cells = sum(len(f["cells"]) for f in farms)
    farm_pct = w1["summary"]["land_use_pct"]["farms"]
    assert abs(farm_pct - total_cells / (cols * rows) * 100.0) < 0.05, "farm coverage summary drifted"
    assert sum(1 for k in kinds.values() if k) >= 2, f"world {seed}: only one field kind {kinds}"
    print(f"world_roll seed {seed}: {len(farms)} farms, {total_cells} cells ({farm_pct:.2f}% map), "
          f"max align {max(align_diffs):.1f} deg, replay OK")
    return w1, rules


def check_city_gen_producer(world, rules, seed):
    # Build the city through farm tracks (the P276 city_gen farm methods and
    # their road/water context) without triggering unrelated interior topology.
    rc = CG.RollCity(world, rules, seed)
    rc.build_land_water()
    rc.build_farms()
    rc.build_world_roads()
    rc._promote_main_street()
    rc.build_streets()
    rc._ensure_main_street()
    rc.build_farm_tracks()
    farms = json.loads(json.dumps(rc.farms))
    assert farms, "city_gen has no farms"
    src = {f["id"]: f for f in world["farms"]}
    roads = rc.roads
    cells_owner = sorted(rc.cell_owner)
    cm = rc.cell_m
    full_shapes = 0
    for f in farms:
        label = f"city_gen {seed} {f['id']}"
        poly = [(p[0], p[1]) for p in f["polygon"]]
        check_shape(poly, label, min_verts=1)
        if len(poly) >= 5:
            full_shapes += 1
        angle = check_row_angle(f, label)
        wf = src.get(f.get("region"))
        assert wf is not None, f"{label}: source world farm {f.get('region')!r} missing"
        assert angle_diff(angle, check_row_angle(wf, f"world {wf['id']}")) <= 0.011, \
            f"{label}: row_angle_deg not carried from world"
        for r in roads:
            if r.get("farm_track"):
                continue
            corridor = r["road_w"] / 2.0 + r["curb_w"]
            d = poly_seg_dist(poly, (r["a"][0], r["a"][1]), (r["b"][0], r["b"][1]))
            assert d >= corridor - 0.05, f"{label}: {d:.2f} m from road {r['id']} (corridor {corridor})"
        for wp in rc.water_polys:
            assert poly_poly_dist(poly, wp) > 0.05, f"{label}: polygon touches city water"
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        for (c, r) in cells_owner:
            x0, z0 = c * cm - rc.ox, r * cm - rc.oz
            if x0 > max(xs) + 0.1 or x0 + cm < min(xs) - 0.1 or z0 > max(ys) + 0.1 or z0 + cm < min(ys) - 0.1:
                continue
            assert not poly_rect_overlap(poly, x0, z0, x0 + cm, z0 + cm), \
                f"{label}: polygon touches settlement cell ({c},{r})"
    assert full_shapes >= max(1, len(farms) - 2), \
        f"city_gen {seed}: clipped fields lost their irregular shapes ({full_shapes}/{len(farms)})"
    print(f"city_gen seed {seed}: {len(farms)} farms carry row_angle_deg and pass road/water/settlement clearance")
    return farms


def legacy_farm_city(seed):
    c = CL.City(seed)
    c.build_fixed()
    c.build_farm_grid()
    c.build_plots()
    return c


def check_legacy_producer(seed):
    c1 = legacy_farm_city(seed)
    c2 = legacy_farm_city(seed)
    f1 = json.dumps(c1.farms, sort_keys=True, separators=(",", ":"))
    f2 = json.dumps(c2.farms, sort_keys=True, separators=(",", ":"))
    assert f1 == f2, "city_layout farm replay differs"
    farms = json.loads(f1)  # the same records make_city puts in surfaces.farms
    assert 28 <= len(farms) <= 36, f"city_layout {seed}: {len(farms)} farms outside 28-36"
    want = random.Random(f"plots:{seed}").randint(30, 34)
    assert len(farms) == want, f"city_layout {seed}: {len(farms)} farms, want rolled {want}"
    roads = c1.roads
    fixed_segments = []
    for r in roads:
        if r["name"] != "Farm Track":
            fixed_segments.append(((r["a"][0], r["a"][1]), (r["b"][0], r["b"][1])))
    for f in farms:
        label = f"legacy {seed} {f['id']}"
        poly = [(p[0], p[1]) for p in f["polygon"]]
        check_shape(poly, label, min_verts=5)
        angle = check_row_angle(f, label)
        for r in roads:
            corridor = r["road_w"] / 2.0 + r["curb_w"]
            d = poly_seg_dist(poly, (r["a"][0], r["a"][1]), (r["b"][0], r["b"][1]))
            assert d >= corridor - 0.02, f"{label}: {d:.2f} m from {r['id']} corridor {corridor}"
        _d, road_ang = nearest_segment_angle(centroid(poly), fixed_segments)
        assert angle_diff(angle, road_ang) <= 8.0, \
            f"{label}: row angle {angle} not aligned to nearest road {road_ang}"
        water = [(p[0], p[1]) for p in c1.water]
        assert poly_poly_dist(poly, water) > 0.5, f"{label}: polygon touches water"
        urban = [(p[0], p[1]) for p in c1.urban]
        assert poly_poly_dist(poly, urban) > 0.5, f"{label}: polygon touches urban outline"
    for i in range(len(farms)):
        pi = [(p[0], p[1]) for p in farms[i]["polygon"]]
        for j in range(i + 1, len(farms)):
            pj = [(p[0], p[1]) for p in farms[j]["polygon"]]
            if CL.boxes_meet(CL.bbox(pi, 1.0), CL.bbox(pj)):
                assert poly_poly_dist(pi, pj) > 0.5, f"legacy {seed}: {farms[i]['id']} overlaps {farms[j]['id']}"
    kinds = {}
    for f in farms:
        assert f["kind"] in ("crop", "pasture"), f"legacy {seed}: bad kind {f['kind']!r}"
        kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
    assert 0.25 <= kinds.get("crop", 0) / len(farms) <= 0.95, f"legacy {seed}: crop weight skewed {kinds}"
    area_total = sum(poly_area([(p[0], p[1]) for p in f["polygon"]]) for f in farms)
    region_area = sum(poly_area([(p[0], p[1]) for p in r]) for r in c1.farm_regions.values())
    ratio = area_total / max(region_area, 1.0)
    assert 0.30 <= ratio <= 0.55, f"legacy {seed}: farm coverage {ratio:.2%} of farm belt outside expected range"
    print(f"city_layout seed {seed}: {len(farms)} farms ({kinds}), area {area_total:.0f} m2 ({ratio:.1%} belt), replay OK")
    return c1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--world-seed", type=int, default=1)
    ap.add_argument("--legacy-seed", type=int, default=2611)
    ap.add_argument("--skip-legacy", action="store_true")
    a = ap.parse_args(argv)
    weights_bad = CW.verify()
    assert not weights_bad, f"city weights drifted: {weights_bad[:4]}"
    world, rules = check_world_producer(a.world_seed)
    check_city_gen_producer(world, rules, a.world_seed)
    if not a.skip_legacy:
        check_legacy_producer(a.legacy_seed)
    print("PASS: farm shapes, row angles, road clearance and deterministic replay")
    return 0


if __name__ == "__main__":
    sys.exit(main())
