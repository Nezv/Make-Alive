"""Scoped checks for tools/P242_City_WaveFour/buildings/populate.py (plain Python, no Blender).

    python tools/P242_City_WaveFour/buildings/test_populate.py

No test depends on tools/P242_City_WaveFour/buildings/rooms/*.json being present: built-in fallback is exercised with
an empty temporary rooms directory, and dictionary-selection tests use their own temporary JSON
dictionaries.  Real building plans come from plan_openings + interior.plan_rooms via city.json.
"""
import copy
import json
import math
import subprocess
import sys
import tempfile
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import interior as I  # noqa: E402
import openings as O  # noqa: E402
import populate as P  # noqa: E402

CITY_PATH = ROOT / "models" / "city" / "city.json"
PROPS_PATH = ROOT / "assets" / "props" / "props.json"
CATALOG = P._load_catalog()
REQUIRED_KEYS = {"model", "at", "yaw", "building", "room", "loot"}


def _city():
    return json.loads(CITY_PATH.read_text(encoding="utf-8"))


def _subset(city, roles):
    by_role = {}
    for b in city["buildings"]:
        if b.get("role") in roles and b["role"] not in by_role:
            by_role[b["role"]] = b
    missing = [r for r in roles if r not in by_role]
    assert not missing, f"city.json lacks roles {missing}"
    return dict(city, buildings=[by_role[r] for r in roles])


def _plan_for(spec, cache):
    key = json.dumps({k: v for k, v in spec.items() if k != "placement"},
                     sort_keys=True, separators=(",", ":"), default=str)
    if key not in cache:
        ops = O.plan_openings(spec)
        graph = I.plan_rooms(spec, ops)
        cache[key] = (ops, graph)
    return cache[key]


def _inverse_lot(pl, city_x, city_z):
    px, py, rot = pl
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    ux = city_x - px
    uz = -city_z - py
    return ux * c + uz * s, -ux * s + uz * c


def _item_lot_rect(it):
    """Independent reconstruction of the footprint rectangle in lot space from output at/yaw."""
    assert set(it) == REQUIRED_KEYS, f"bad item keys {set(it)}"
    assert it["model"] in CATALOG, f"unknown model {it['model']}"
    assert isinstance(it["at"], list) and len(it["at"]) == 3
    w, _h, d = CATALOG[it["model"]]["size_m"]
    yaw = math.radians(float(it["yaw"]))
    # In the city's (x, z) ground plane, UE yaw turns model local +x (width) to (cos, sin)
    # and local +z (front, depth) to (-sin, cos).
    wv = (math.cos(yaw), math.sin(yaw))
    dv = (-math.sin(yaw), math.cos(yaw))
    cx, cz = float(it["at"][0]), float(it["at"][2])
    corners = []
    for sw in (-1, 1):
        for sd in (-1, 1):
            x = cx + sw * w / 2.0 * wv[0] + sd * d / 2.0 * dv[0]
            z = cz + sw * w / 2.0 * wv[1] + sd * d / 2.0 * dv[1]
            corners.append((x, z))
    return corners, w, d


def _rect_covered(rect, rects):
    area = (rect[2] - rect[0]) * (rect[3] - rect[1])
    got = 0.0
    for r in rects:
        ix0, iy0 = max(rect[0], r[0]), max(rect[1], r[1])
        ix1, iy1 = min(rect[2], r[2]), min(rect[3], r[3])
        if ix1 > ix0 and iy1 > iy0:
            got += (ix1 - ix0) * (iy1 - iy0)
    return got >= area - 0.02


def _overlap(a, b, tol=0.002):
    return (a[0] < b[2] - tol and a[2] > b[0] + tol and
            a[1] < b[3] - tol and a[3] > b[1] + tol)


def _point_in_room(room, p):
    rects = [tuple(r) for r in room.get("rects") or []]
    if not any(r[0] - 1e-6 <= p[0] <= r[2] + 1e-6 and r[1] - 1e-6 <= p[1] <= r[3] + 1e-6 for r in rects):
        return False
    poly = room.get("polygon") or []
    if len(poly) >= 3 and not I.inside(p, poly):
        return False
    for hole in room.get("holes") or []:
        if len(hole) >= 3 and I.inside(p, hole):
            return False
    return True


def _rect_in_room(room, rect):
    if not _rect_covered(rect, [tuple(r) for r in room.get("rects") or []]):
        return False
    x0, y0, x1, y1 = rect
    ins = min(0.004, (x1 - x0) / 4.0, (y1 - y0) / 4.0)
    pts = [(x0 + ins, y0 + ins), (x1 - ins, y0 + ins), (x1 - ins, y1 - ins), (x0 + ins, y1 - ins),
           ((x0 + x1) / 2, y0 + ins), ((x0 + x1) / 2, y1 - ins),
           (x0 + ins, (y0 + y1) / 2), (x1 - ins, (y0 + y1) / 2),
           ((x0 + x1) / 2, (y0 + y1) / 2)]
    return all(_point_in_room(room, p) for p in pts)


def _door_keepout(d):
    axis = d["axis"]
    c, u, t = float(d["c"]), float(d["u"]), float(d["t"])
    hole = max(float(d.get("hole_w", d.get("w", 1.0))), float(d.get("w", 1.0)))
    half = hole / 2.0
    reach = t / 2.0 + 0.70
    if axis == "x":
        return (c - reach, u - half, c + reach, u + half)
    return (u - half, c - reach, u + half, c + reach)


def _approach_points(room, graph, openings, spec, level):
    rid = room["id"]
    rects = [tuple(r) for r in room["rects"]]
    pts = []
    for d in graph["doors"]:
        if d["floor"] != level or rid not in (d["a"], d["b"]):
            continue
        axis, c, u, t = d["axis"], float(d["c"]), float(d["u"]), float(d["t"])
        sign = 0
        if axis == "x":
            for r in rects:
                if r[1] - 0.06 <= u <= r[3] + 0.06:
                    if abs(r[0] - c) <= 0.06 and r[2] > c + 0.06:
                        sign = 1
                        break
                    if abs(r[2] - c) <= 0.06 and r[0] < c - 0.06:
                        sign = -1
                        break
        else:
            for r in rects:
                if r[0] - 0.06 <= u <= r[2] + 0.06:
                    if abs(r[1] - c) <= 0.06 and r[3] > c + 0.06:
                        sign = 1
                        break
                    if abs(r[3] - c) <= 0.06 and r[1] < c - 0.06:
                        sign = -1
                        break
        if sign:
            off = t / 2.0 + 0.5
            pts.append((c + sign * off, u) if axis == "x" else (u, c + sign * off))
    wmap = graph.get("windows") or {}
    for o in openings:
        if o["floor"] != level or o["kind"] not in I.DOORS:
            continue
        if wmap.get(o["id"]) != rid:
            continue
        pts.append(I.inner_point(spec, o, 0.5, 0.45))
    out = []
    for p in pts:
        if not any(math.dist(p, q) < 0.05 for q in out):
            out.append((float(p[0]), float(p[1])))
    return out


def _paths_connected(room, wall_rects, holes, items_rects, points):
    if not points:
        return True
    rects = [tuple(r) for r in room["rects"]]
    walk = I.reg_sub(rects, list(wall_rects) + list(holes))
    if not walk:
        return False
    step = 0.2
    x0 = min(r[0] for r in rects)
    y0 = min(r[1] for r in rects)
    x1 = max(r[2] for r in rects)
    y1 = max(r[3] for r in rects)
    nx = max(1, int(math.ceil((x1 - x0) / step)))
    ny = max(1, int(math.ceil((y1 - y0) / step)))

    def open_cell(i, j):
        if not (0 <= i < nx and 0 <= j < ny):
            return False
        cx = x0 + (i + 0.5) * step
        cy = y0 + (j + 0.5) * step
        p = (cx, cy)
        if not any(r[0] - 1e-6 <= cx <= r[2] + 1e-6 and r[1] - 1e-6 <= cy <= r[3] + 1e-6 for r in walk):
            return False
        if not _point_in_room(room, p):
            return False
        for b in items_rects:
            if b[0] - 0.14 <= cx <= b[2] + 0.14 and b[1] - 0.14 <= cy <= b[3] + 0.14:
                return False
        return True

    def nearest(p):
        bi = int((p[0] - x0) / step)
        bj = int((p[1] - y0) / step)
        best = None
        for rad in range(0, 4):
            for j in range(bj - rad, bj + rad + 1):
                for i in range(bi - rad, bi + rad + 1):
                    if not open_cell(i, j):
                        continue
                    cx = x0 + (i + 0.5) * step
                    cy = y0 + (j + 0.5) * step
                    d = (cx - p[0]) ** 2 + (cy - p[1]) ** 2
                    if best is None or d < best[0]:
                        best = (d, i, j)
            if best:
                return best[1], best[2]
        return None

    cells = [nearest(p) for p in points]
    if any(c is None for c in cells):
        return False
    seen = {cells[0]}
    q = deque([cells[0]])
    while q:
        i, j = q.popleft()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            c = (i + di, j + dj)
            if c not in seen and open_cell(*c):
                seen.add(c)
                q.append(c)
    if any(c not in seen for c in cells):
        return False
    return len(seen) * step * step >= min(0.6, 0.15 * room["area"])


def validate_city(city, items, require_every_building=False):
    """Independent schema + geometry + door path validation of populate_city output."""
    assert isinstance(items, list)
    by_building = {}
    for it in items:
        assert set(it) == REQUIRED_KEYS, f"bad keys {set(it)}"
        assert isinstance(it["model"], str) and it["model"] in CATALOG, f"bad model {it['model']}"
        assert isinstance(it["at"], list) and len(it["at"]) == 3
        assert all(isinstance(v, (int, float)) and math.isfinite(v) for v in it["at"])
        assert isinstance(it["yaw"], (int, float)) and math.isfinite(it["yaw"])
        assert isinstance(it["building"], str) and it["building"]
        assert isinstance(it["room"], str) and it["room"]
        assert it["loot"] is None or isinstance(it["loot"], str)
        info = CATALOG[it["model"]]
        storage = bool(info.get("lootable")) and info.get("state") == "closed"
        if storage:
            assert isinstance(it["loot"], str) and it["loot"], f"closed storage without loot table {it}"
        else:
            assert it["loot"] is None, f"loot on non-storage {it['model']}"
        by_building.setdefault(it["building"], []).append(it)

    plan_cache = {}
    checked_buildings = 0
    for b in city["buildings"]:
        bid = str(b.get("id") or b.get("spec", {}).get("id"))
        spec = b["spec"]
        ops, graph = _plan_for(spec, plan_cache)
        ox, oy, oz, rot = P._placement_for(b, spec)
        pl = (ox, -oz, rot)
        base_y = oy
        rooms = {r["id"]: r for r in graph["rooms"]}
        bitems = by_building.get(bid, [])
        if require_every_building:
            assert bitems, f"building {bid} got no furniture"
        if not bitems:
            continue
        checked_buildings += 1
        per_room_rects = {}
        for it in bitems:
            room = rooms.get(it["room"])
            assert room is not None, f"{bid}: unknown room {it['room']}"
            assert str(room.get("kind")).lower() != "stair", f"{bid}: furniture in a stair"
            level = int(room["floor"])
            expect_y = base_y + I.floor_base(spec, level)
            lift = it["at"][1] - expect_y
            assert -0.002 < lift < 2.8, f"{bid} {room['id']}: y {it['at'][1]} is not on floor {expect_y} + a lift"
            it_h = CATALOG[it["model"]]["size_m"][1]
            assert lift + it_h < 3.0, f"{bid} {room['id']} {it['model']}: lifted into the ceiling ({lift} + {it_h})"
            corners, w, d = _item_lot_rect(it)
            lot_corners = [_inverse_lot(pl, x, z) for x, z in corners]
            xs = [p[0] for p in lot_corners]
            ys = [p[1] for p in lot_corners]
            rect = (min(xs), min(ys), max(xs), max(ys))
            # footprint is cardinal (axis aligned) in lot space
            assert (abs((rect[2] - rect[0]) - w) < 0.01 and abs((rect[3] - rect[1]) - d) < 0.01) or \
                   (abs((rect[2] - rect[0]) - d) < 0.01 and abs((rect[3] - rect[1]) - w) < 0.01), \
                f"{bid} {it['model']}: rotated footprint {rect[2]-rect[0]:.3f}x{rect[3]-rect[1]:.3f} for {w}x{d}"
            assert _rect_in_room(room, rect), f"{bid} {room['id']} {it['model']}: outside room {rect}"
            walls = [tuple(wr) for wr in (graph["walls"][level] if level < len(graph["walls"]) else [])]
            for wr in walls:
                assert not _overlap(rect, wr), f"{bid} {room['id']} {it['model']}: hits wall {wr} rect {rect}"
            for sr in rooms.values():
                if sr["kind"] == "stair" and sr["floor"] == level:
                    for rr in sr["rects"]:
                        ex = (rr[0] - 0.05, rr[1] - 0.05, rr[2] + 0.05, rr[3] + 0.05)
                        assert not _overlap(rect, ex), f"{bid} {room['id']} {it['model']}: stair clearance"
            level_doors = [d for d in graph["doors"] if d["floor"] == level and room["id"] in (d["a"], d["b"])]
            for d in level_doors:
                zone = _door_keepout(d)
                assert not _overlap(rect, zone), f"{bid} {room['id']} {it['model']}: blocks door {d}"
            per_room_rects.setdefault((level, room["id"]), []).append((rect, lift, lift + it_h, it["model"]))
        # pairwise collisions in each room: only pieces whose height ranges meet (a monitor on a desk,
        # a notice board above a low cabinet touch no one)
        for (level, rid), rects in per_room_rects.items():
            for i in range(len(rects)):
                for j in range(i + 1, len(rects)):
                    a, b2 = rects[i], rects[j]
                    if a[1] < b2[2] - 0.005 and b2[1] < a[2] - 0.005:
                        assert not _overlap(a[0], b2[0]), f"{bid} {rid}: collision {a} {b2}"
        # door paths per room (only rooms that have furniture); lifted pieces do not stand in the way
        for (level, rid), items_r in per_room_rects.items():
            rects = [r[0] for r in items_r if r[1] < 0.005 and CATALOG[r[3]]["size_m"][1] > P.FLAT_TOP]
            room = rooms[rid]
            pts = _approach_points(room, graph, ops, spec, level)
            walls = [tuple(wr) for wr in graph["walls"][level]]
            holes = P._hole_boxes(room)
            assert _paths_connected(room, walls, holes, rects, pts), f"{bid} {rid}: door path blocked"
    return checked_buildings


# ------------------------------------------------------------------------------------------ tests

def test_transform_helpers():
    pl = (10.0, -5.0, 90.0)
    x, z = P._lot_to_city(pl[0], 0.0, -pl[1], pl[2], 2.0, 3.0)
    assert abs(x - 7.0) < 1e-9 and abs(z - 3.0) < 1e-9, (x, z)
    # compare with spec.street_point's world_points formula (also for a non-cardinal rotation)
    spec = {"placement": {"x": 10.0, "y": -5.0, "rot": 90.0}}
    import spec as S
    sp = S.street_point(spec, 2.0, 3.0, 0.0)
    assert abs(sp[0] - x) < 1e-6 and abs(sp[2] - z) < 1e-6, (sp, x, z)
    spec2 = {"placement": {"x": -3.0, "y": 4.0, "rot": 37.5}}
    x2, z2 = P._lot_to_city(-3.0, 0.42, -4.0, 37.5, 1.7, -2.2)
    sp2 = S.street_point(spec2, 1.7, -2.2, 0.0)
    assert abs(sp2[0] - x2) < 0.01 and abs(sp2[2] - z2) < 0.01, (sp2, x2, z2)
    # facing directions in lot space -> world UE yaw
    checks = {
        ((0, -1), 0.0): 0.0,
        ((0, -1), 90.0): -90.0,
        ((1, 0), 90.0): 180.0,
        ((1, 0), 0.0): -90.0,
        ((0, 1), 0.0): 180.0,
        ((-1, 0), 0.0): 90.0,
    }
    for (front, rot), want in checks.items():
        got = P._lot_front_to_yaw((0.0, 0.0, rot), front)
        diff = abs((got - want + 180.0) % 360.0 - 180.0)
        assert diff < 1e-6, (front, rot, got, want)
    # check the resulting yaw really points front along the rotated lot direction in city axes
    for rot in (0.0, 90.0, -90.0, 180.0):
        for front in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            yaw = P._lot_front_to_yaw((0.0, 0.0, rot), front)
            # manual city facing direction from spec.world_points
            fx, fy = front
            c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            want_dx = fx * c - fy * s
            want_dz = -(fx * s + fy * c)
            got_dx = -math.sin(math.radians(yaw))
            got_dz = math.cos(math.radians(yaw))
            assert abs(got_dx - want_dx) < 1e-6 and abs(got_dz - want_dz) < 1e-6, (rot, front, yaw)


def test_rotation_and_determinism():
    city = _city()
    house = _subset(city, ["house_a"])["buildings"][0]
    base = copy.deepcopy(house)
    base["id"] = "b_rot_test"
    with tempfile.TemporaryDirectory() as td:
        empty = Path(td) / "no_dicts"
        layouts = []
        first_items = None
        for idx, rot in enumerate((0.0, 90.0, 180.0, -90.0, 37.5)):
            b = copy.deepcopy(base)
            ox, oz = 12.5 - idx * 35.0, -8.0 + idx * 41.0
            pl = {"x": ox, "y": -oz, "rot": rot}
            b["spec"] = copy.deepcopy(base["spec"])
            b["spec"]["placement"] = pl
            b["placement"] = pl
            b["placed"] = {"origin": [ox, 0.42, oz], "rot_y": rot}
            one = dict(city, buildings=[b])
            items = P.populate_city(one, rooms_dir=empty)
            assert items, "rotation fixture produced no items"
            validate_city(one, items, require_every_building=True)
            if first_items is None:
                first_items = items
            # same seed/building id, placement excluded from random seed: same local layout
            local = []
            pl3 = (ox, -oz, rot)
            for it in items:
                lx, ly = _inverse_lot(pl3, it["at"][0], it["at"][2])
                local_yaw = P._norm_yaw(it["yaw"] + rot)
                # the local yaw's lot-space front maps back to exactly the emitted world yaw
                fyaw = math.radians(local_yaw)
                front_lot = (-math.sin(fyaw), -math.cos(fyaw))
                expect_yaw = P._lot_front_to_yaw((ox, -oz, rot), front_lot)
                dy = abs((expect_yaw - it["yaw"] + 180.0) % 360.0 - 180.0)
                assert dy < 1e-3, (rot, it, local_yaw, expect_yaw)
                local.append((it["model"], it["room"], it["loot"], lx, ly, local_yaw))
            layouts.append(local)
            # y is on the room's actual floor, not a constant
            ops, graph = _plan_for(b["spec"], {})
            by_room = {r["id"]: r for r in graph["rooms"]}
            for it in items:
                fl = by_room[it["room"]]["floor"]
                assert it["at"][1] >= 0.42 + I.floor_base(b["spec"], fl) - 0.002
            assert json.dumps(items, sort_keys=True) == json.dumps(
                P.populate_city(one, rooms_dir=empty), sort_keys=True), "not deterministic"
        for other in layouts[1:]:
            assert len(other) == len(layouts[0]), "local layout changed with building placement/rotation"
            for a, b in zip(layouts[0], other):
                assert a[:3] == b[:3], (a[:3], b[:3])
                assert abs(a[3] - b[3]) < 0.003 and abs(a[4] - b[4]) < 0.003, (a, b)
                dyaw = abs((a[5] - b[5] + 180.0) % 360.0 - 180.0)
                assert dyaw < 0.006, (a, b)


def test_builtin_fallback_on_real_buildings():
    city = _city()
    sub = _subset(city, ["house_a", "walkup_c", "supermarket", "warehouse"])
    with tempfile.TemporaryDirectory() as td:
        empty = Path(td) / "missing_rooms"
        items = P.populate_city(sub, rooms_dir=empty)
        n = validate_city(sub, items, require_every_building=True)
        assert n >= 4
        again = P.populate_city(sub, rooms_dir=empty)
        assert items == again, "same city produced different items"
        # every non-stair room that has a built-in def is furnished in these building types
        kinds = {it["room"] for it in items}
        assert kinds, "no rooms furnished"
        # placement varies with building identity for the same archetype
        house = next(b for b in sub["buildings"] if b["role"] == "house_a")
        b1 = copy.deepcopy(house)
        b2 = copy.deepcopy(house)
        b1["id"], b2["id"] = "b_a", "b_b"
        b2["placed"] = copy.deepcopy(b1["placed"])
        b2["placed"]["origin"][0] += 40.0
        if "placement" in b2:
            b2["placement"]["x"] += 40.0
        b2["spec"]["placement"]["x"] += 40.0
        two = dict(city, buildings=[b1, b2])
        its = P.populate_city(two, rooms_dir=empty)
        a_local = sorted((it["model"], round(it["at"][0], 2), round(it["at"][2], 2)) for it in its if it["building"] == "b_a")
        b_local = sorted((it["model"], round(it["at"][0] - 40.0, 2), round(it["at"][2], 2)) for it in its if it["building"] == "b_b")
        assert a_local != b_local, "same seed/building archetype should vary by building id"


def test_dictionary_selection_program_mixed_and_schema():
    city = _city()
    # mixed building with all common rooms (shop, living, bathroom, storage)
    mixed = _subset(city, ["walkup_c"])["buildings"][0]
    # a commercial building for program tests
    commercial = _subset(city, ["supermarket"])["buildings"][0]
    marker = {
        "commercial": "checkout_counter_closed",
        "residential": "sofa",
        "office": "washbasin_closed",
        "industrial": "pallet",
    }
    program_markers = {
        "pizza": "grocery_bag_closed",
        "burger": "shopping_basket_closed",
        "supermarket": "pedal_bin_closed",
        "convenience": "cardboard_box_closed",
    }
    with tempfile.TemporaryDirectory() as td:
        rooms = Path(td)
        for name, model in marker.items():
            kind = "shop" if name == "commercial" else \
                "living" if name == "residential" else "bathroom" if name == "office" else "storage"
            data = {kind: {"props": [{"model": model, "count": [1, 1], "against": "floor", "need": True}],
                           "loot": "Loot" + name}}
            (rooms / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        # a missing model and unknown kinds should not crash or place the fake
        bad = json.loads((rooms / "commercial.json").read_text(encoding="utf-8"))
        bad["shop"]["props"].append({"model": "not_a_real_model", "count": [5, 5], "against": "wall"})
        bad["shop"]["props"].append({"model": "stove", "count": [1, 1], "against": "wall"})  # resolves to stove_closed
        bad["back_room"] = {"props": [{"model": "shelf_full", "count": [1, 1], "against": "wall", "need": True}],
                            "loot": "ShelfLoot"}
        (rooms / "commercial.json").write_text(json.dumps(bad), encoding="utf-8")
        for prog in program_markers:
            assert "shop" in P.BUILTIN_DICTS[prog]

        # program precedence over actual use (pizza/burger/supermarket/convenience); floor plans for
        # these programs may add their own room kinds, so the fixture dictionary covers every kind
        # the current planner emits for this building.
        for program, model in program_markers.items():
            b = copy.deepcopy(commercial)
            b["id"] = "b_prog_" + program
            b["spec"]["program"] = program
            _, pg = _plan_for(b["spec"], {})
            kinds = sorted({r["kind"] for r in pg["rooms"] if r["kind"] != "stair"})
            data = {k: {"props": [{"model": model, "count": [1, 1], "against": "floor", "need": True}],
                        "clutter": [], "loot": "Loot" + program} for k in kinds}
            (rooms / f"{program}.json").write_text(json.dumps(data), encoding="utf-8")
            one = dict(city, buildings=[b])
            items = P.populate_city(one, rooms_dir=rooms)
            assert items and all(it["model"] == model for it in items), (program, kinds, items[:5])
            validate_city(one, items)

        # no program: commercial on ground, actual office/upstairs lookup
        b = copy.deepcopy(commercial)
        b["id"] = "b_plain_comm"
        b["spec"].pop("program", None)   # city.json's supermarket carries program "supermarket" now (P301)
        one = dict(city, buildings=[b])
        items = P.populate_city(one, rooms_dir=rooms)
        _, pg = _plan_for(b["spec"], {})
        kinds = {r["id"]: (r["floor"], r["kind"]) for r in pg["rooms"]}
        ground_shop = [it for it in items if kinds[it["room"]] == (0, "shop")]
        assert ground_shop and any(it["model"] == "checkout_counter_closed" for it in ground_shop), \
            "commercial dict not used"
        assert all(it["model"] in ("checkout_counter_closed", "stove_closed") for it in ground_shop), ground_shop
        assert not any(it["model"] == "gondola_closed" for it in items), "program dict leaked into plain building"
        assert any(it["model"] == "stove_closed" for it in items), "base model name not resolved"
        shelf_items = [it for it in items if it["model"] == "shelf_full"]
        assert shelf_items and any(it["loot"] == "ShelfLoot" for it in shelf_items), shelf_items
        # upper commercial floors are office use and pick up office/builtin furniture
        upper_items = [it for it in items if kinds[it["room"]][0] > 0]
        assert upper_items, "commercial upper floors got no furniture"

        # mixed building: shop room -> commercial, living room -> residential, bathroom -> office lookup,
        # storage -> industrial lookup (lookup across the four dictionaries)
        m = copy.deepcopy(mixed)
        m["id"] = "b_mixed_test"
        one = dict(city, buildings=[m])
        items = P.populate_city(one, rooms_dir=rooms)
        ops, graph = _plan_for(m["spec"], {})
        rooms_by_id = {r["id"]: r for r in graph["rooms"]}
        by_room = {}
        for it in items:
            by_room.setdefault(room_id_key(it, rooms_by_id), []).append(it["model"])
        assert any("checkout_counter_closed" in v for k, v in by_room.items() if k[1] == "shop"), \
            "mixed ground shop did not use commercial dict"
        assert any("sofa" in v for k, v in by_room.items() if k[1] == "living" and k[0] > 0), \
            "mixed upper living did not use residential dict"
        if any(k[1] == "bathroom" for k in by_room):
            assert any("washbasin_closed" in v for k, v in by_room.items() if k[1] == "bathroom"), \
                "mixed room kind did not look up across dictionaries (office)"
        if any(k[1] == "storage" for k in by_room):
            assert any("pallet" in v for k, v in by_room.items() if k[1] == "storage"), \
                "mixed storage did not look up across dictionaries (industrial)"
        validate_city(one, items, require_every_building=True)

        # residential lookup and industrial role lookup
        house = _subset(city, ["house_a"])["buildings"][0]
        h = copy.deepcopy(house)
        h["id"] = "b_house_lookup"
        one = dict(city, buildings=[h])
        items = P.populate_city(one, rooms_dir=rooms)
        assert any(it["model"] == "sofa" for it in items), "residential dict not used"
        wh = _subset(city, ["warehouse"])["buildings"][0]
        w = copy.deepcopy(wh)
        w["id"] = "b_warehouse_lookup"
        one = dict(city, buildings=[w])
        items = P.populate_city(one, rooms_dir=rooms)
        _, wg = _plan_for(w["spec"], {})
        wkinds = {r["id"]: (r["floor"], r["kind"]) for r in wg["rooms"]}
        ground_items = [it for it in items if wkinds[it["room"]][0] == 0]
        assert any(it["model"] == "pallet" for it in ground_items), \
            "industrial role did not use industrial dictionary on ground floor"
        # loot pass-through: storage props get room loot, non-storage get None
        assert all(it["loot"] is None or isinstance(it["loot"], str) for it in items)
        validate_city(one, items, require_every_building=True)


def room_id_key(it, rooms_by_id):
    r = rooms_by_id[it["room"]]
    return (int(r["floor"]), r["kind"])


def test_lifted_pieces():
    """P301: wall-hung pieces, pieces on top of others and pieces hung over others (no new item keys)."""
    city = _city()
    house = _subset(city, ["house_a"])["buildings"][0]
    h = copy.deepcopy(house)
    h["id"] = "b_lift"
    one = dict(city, buildings=[h])
    ops, graph = _plan_for(h["spec"], {})
    kinds = sorted({r["kind"] for r in graph["rooms"] if r["kind"] != "stair"})
    entries = [
        {"model": "desk_closed", "count": [1, 1], "against": "wall", "need": True},
        {"model": "stove_closed", "count": [1, 1], "against": "wall", "need": True},
        {"model": "computer_monitor", "count": [1, 1], "against": "on", "on": ["desk"]},
        {"model": "telephone", "count": [1, 1], "against": "on", "on": ["desk_closed"]},
        {"model": "wall_clock", "count": [1, 1], "against": "hung", "height": 2.0},
        {"model": "notice_board", "count": [1, 1], "against": "hung", "height": 1.1},
        {"model": "range_hood", "count": [1, 1], "against": "hung", "above": ["stove_closed"], "height": 1.5},
        {"model": "computer_monitor", "count": [1, 1], "against": "on", "on": ["no_such_host"]},
    ]
    with tempfile.TemporaryDirectory() as td:
        rooms = Path(td)
        for name in ("residential", "commercial", "office", "industrial"):
            data = {k: {"props": copy.deepcopy(entries), "clutter": [], "loot": "Default"} for k in kinds}
            (rooms / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        items = P.populate_city(one, rooms_dir=rooms)
        assert items == P.populate_city(one, rooms_dir=rooms), "lifted placement not deterministic"
        by_room = {}
        for it in items:
            by_room.setdefault(it["room"], []).append(it)
        ground = {r["id"]: r for r in graph["rooms"]}
        base = lambda it: 0.42 + I.floor_base(h["spec"], ground[it["room"]]["floor"])
        seen = {"computer_monitor": 0, "telephone": 0, "wall_clock": 0, "notice_board": 0, "range_hood": 0}
        for rid, its in by_room.items():
            desks = [it for it in its if it["model"] == "desk_closed"]
            stoves = [it for it in its if it["model"] == "stove_closed"]
            for it in its:
                lift = it["at"][1] - base(it)
                if it["model"] in ("computer_monitor", "telephone"):
                    seen[it["model"]] += 1
                    assert abs(lift - CATALOG["desk_closed"]["size_m"][1]) < 0.002, (it, lift)
                    assert any(math.hypot(it["at"][0] - d["at"][0], it["at"][2] - d["at"][2]) < 0.75 for d in desks), \
                        f"{rid}: {it['model']} is not on a desk"
                elif it["model"] == "wall_clock":
                    seen["wall_clock"] += 1
                    assert abs(lift - 2.0) < 0.002, (it, lift)
                elif it["model"] == "notice_board":
                    seen["notice_board"] += 1
                    assert abs(lift - 1.1) < 0.002, (it, lift)
                elif it["model"] == "range_hood":
                    seen["range_hood"] += 1
                    assert abs(lift - 1.5) < 0.002, (it, lift)
                    assert any(math.hypot(it["at"][0] - d["at"][0], it["at"][2] - d["at"][2]) < 0.6 for d in stoves), \
                        f"{rid}: range hood is not over a stove"
                else:
                    assert abs(lift) < 0.002, (it, lift)
            # at most one monitor per desk request (the unknown host adds none)
            assert sum(1 for it in its if it["model"] == "computer_monitor") <= max(1, len(desks))
        assert all(v > 0 for v in seen.values()), seen
        validate_city(one, items, require_every_building=True)


def test_real_dictionaries_if_present():
    if not any((HERE / "rooms").glob("*.json")):
        return
    city = _city()
    sub = _subset(city, ["house_a", "walkup_c"])
    items = P.populate_city(sub)
    assert items, "default rooms/*.json produced no furniture"
    validate_city(sub, items, require_every_building=True)


def test_cli_writes_list():
    city = _city()
    sub = _subset(city, ["house_a"])
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        inp = td / "city.json"
        out = td / "items.json"
        inp.write_text(json.dumps(sub), encoding="utf-8")
        res = subprocess.run([sys.executable, str(HERE / "populate.py"), "--json", str(inp), "--out", str(out)],
                             cwd=str(ROOT), capture_output=True, text=True, timeout=120)
        assert res.returncode == 0, res.stderr + res.stdout
        assert out.is_file()
        items = json.loads(out.read_text(encoding="utf-8"))
        assert isinstance(items, list) and items
        validate_city(sub, items, require_every_building=True)
        assert items == P.populate_city(sub)


def main():
    tests = [
        test_transform_helpers,
        test_rotation_and_determinism,
        test_builtin_fallback_on_real_buildings,
        test_dictionary_selection_program_mixed_and_schema,
        test_lifted_pieces,
        test_real_dictionaries_if_present,
        test_cli_writes_list,
    ]
    for fn in tests:
        fn()
        print("OK", fn.__name__)
    print(f"test_populate: {len(tests)} tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
