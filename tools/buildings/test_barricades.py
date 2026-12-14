"""P275 checks for tools/buildings/barricades.py, plain Python:

    python tools/buildings/test_barricades.py

Over 20 barricade seeds on the Barkhead layout of models/city/city.json (the roads are the traced tables of
city_layout.py, fixed for every seed; only the dressing moves): the same seed twice gives the same json, the road
graph stays walk-connected, and the keep-outs hold - 25 m around the spawn, front-door aprons, fire-escape feet,
building footprints. It also checks the kinds are all there, cars follow their lane (a bus goes across), and that
city_layout.make_city's own barricades (the live-City path) match the dict path exactly.
"""
import copy
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import barricades as B  # noqa: E402

SEEDS = (2611, 7, 42, 1234, 2026, 31415, 1, 2, 3, 99, 555, 8080, 17, 23, 777, 2024, 5, 11, 314, 2718)
CLUSTER_KINDS = {"fallen_tree", "abandoned_car", "pile_up", "car_jam",
                 "military_barricade", "military_checkpoint", "civilian_barricade"}
ITEM_KINDS = {"vehicle", "fallen_tree", "jersey_block", "sandbag_wall", "razor_wire",
              "checkpoint_booth", "checkpoint_gate", "crate", "furniture"}


def item_poly(it):
    centre = B._xz3(it["at"])
    w, ln, _h = it["size_m"]
    return B._rect_poly(centre, B._xz2(it["dir"]), ln, w), centre


def door_zone(door):
    """The apron in front of a front door, as the generator keeps it clear (4.5 m out, door width + 1.8 m)."""
    p = B._xz3(door["at"])
    n = B._unit(B._xz2(door["normal"]))
    t = (-n[1], n[0])
    hw = door["w"] / 2.0 + 0.9
    return [(p[0] - n[0] * 0.3 - t[0] * hw, p[1] - n[1] * 0.3 - t[1] * hw),
            (p[0] - n[0] * 0.3 + t[0] * hw, p[1] - n[1] * 0.3 + t[1] * hw),
            (p[0] + n[0] * 4.5 + t[0] * hw, p[1] + n[1] * 4.5 + t[1] * hw),
            (p[0] + n[0] * 4.5 - t[0] * hw, p[1] + n[1] * 4.5 - t[1] * hw)]


def check_seed(js, bar, seed, models_seen):
    where = f"seed {seed}"
    assert bar["seed"] == seed, where
    clusters, items = bar["clusters"], bar["items"]
    assert len(clusters) >= 40 and len(items) >= 120, f"{where}: only {len(clusters)} clusters / {len(items)} items"
    assert {c["kind"] for c in clusters} >= CLUSTER_KINDS, f"{where}: cluster kinds {sorted(c['kind'] for c in clusters)}"
    assert {i["kind"] for i in items} >= ITEM_KINDS, f"{where}: item kinds missing"
    checkpoints = [c for c in clusters if c["kind"] == "military_checkpoint"]
    assert len(checkpoints) == 5, f"{where}: {len(checkpoints)} checkpoints, want gate + hospital + 3 police"
    assert any(c["road_name"] == "Military Access" for c in checkpoints), f"{where}: no checkpoint at the outpost gate"
    assert any(i["model"].startswith("bus_") for i in items), f"{where}: no bus barricade"
    for c in clusters:
        assert c["story"] in B.STORY_TAGS, f"{where}: bad story tag {c['story']!r}"
        if c["blocks_walk"]:
            assert c["gap_m"] < B.COUNTS["min_gap_m"], f"{where}: {c['id']} blocks with gap {c['gap_m']}"
        else:
            assert c["gap_m"] >= B.COUNTS["min_gap_m"] - 0.05, f"{where}: {c['id']} leaky gap {c['gap_m']}"
    assert sum(1 for c in clusters if c["blocks_walk"]) <= 6, f"{where}: too many full blocks"
    farm = sum(1 for c in clusters if c["district"] == "farm_belt")
    assert farm <= 8, f"{where}: {farm} farm-belt clusters, farm roads should be rare"
    assert sum(1 for c in clusters if c["zone"] == "core") >= 6, f"{where}: downtown should be dense"

    assert len({c["id"] for c in clusters}) == len(clusters), f"{where}: duplicate cluster ids"
    assert len({i["id"] for i in items}) == len(items), f"{where}: duplicate item ids"
    for c in clusters:
        assert [i["id"] for i in c["items"]] == [i["id"] for i in items if i["cluster"] == c["id"]], \
            f"{where}: {c['id']} items disagree with the flat list"

    road_list = js["surfaces"]["roads"]
    spawn = B._xz3(js["spawn"]["at"])
    footprints = [(b["id"], [tuple(p) for p in b["footprint"]], B._bbox([tuple(p) for p in b["footprint"]]))
                  for b in js["buildings"]]
    zones = [door_zone(d) for b in js["buildings"] for d in b.get("doors", []) if d.get("front")]
    zone_boxes = [B._bbox(z) for z in zones]
    fire_segments = []
    for b in js["buildings"]:
        fp = [tuple(p) for p in b["footprint"]]
        for i in (b.get("spec", {}).get("style", {}) or {}).get("fire_escape_edges") or []:
            if 0 <= int(i) < len(fp):
                fire_segments.append((fp[int(i)], fp[(int(i) + 1) % len(fp)]))
    existing = []
    for c in js.get("world_physics", {}).get("cover", []):
        w, ln = B.COVER_SIZE.get(c.get("model", ""), (2.0, 4.5))
        existing.append(B._rect_poly(B._xz3(c["at"]), B._xz2(c.get("dir", [1.0, 0.0])), ln, w))
    existing_boxes = [B._bbox(p) for p in existing]
    cluster_kind = {c["id"]: c["kind"] for c in clusters}

    for it in items:
        poly, centre = item_poly(it)
        bb = B._bbox(poly)
        assert all(v > 0 for v in it["size_m"]), f"{where}: {it['id']} non-positive size"
        assert abs(math.hypot(it["dir"][0], it["dir"][1]) - 1.0) < 0.02, f"{where}: {it['id']} dir not a unit vector"
        assert math.dist(centre, spawn) >= 25.0, f"{where}: {it['id']} centre within 25 m of the spawn"
        assert all(math.dist(corner, spawn) >= 24.9 for corner in poly), f"{where}: {it['id']} reaches the spawn keep-out"
        for bid, fp, fb in footprints:
            if B._bbox_meet(bb, fb, 0.6):
                assert B._poly_distance(poly, fp) >= 0.5, f"{where}: {it['id']} on building {bid}'s footprint"
        for zone, zb in zip(zones, zone_boxes):
            if B._bbox_meet(bb, zb, 0.25):
                assert B._poly_distance(poly, zone) >= 0.15, f"{where}: {it['id']} on a front door"
        for a, b in fire_segments:
            assert min(B._segment_distance(a, b, c, d) for c, d in B._edges(poly)) >= 1.7, \
                f"{where}: {it['id']} on a fire-escape foot"
        for ep, eb in zip(existing, existing_boxes):
            if B._bbox_meet(bb, eb, 0.5):
                assert B._poly_distance(poly, ep) >= 0.4, f"{where}: {it['id']} on a P031 cover piece"
        if it["kind"] == "vehicle":
            model, state = it["model"].rsplit("_", 1)
            assert model in B.VEHICLE_SIZE and state in B.STATES, f"{where}: {it['id']} bad vehicle {it['model']}"
            models_seen.add(model)
            # the farm tracks all share one city id, so take the segment of that id nearest the car
            cands = [r for r in road_list if r["id"] == it["road"]]
            road = min(cands, key=lambda r: B._point_segment(centre, tuple(r["a"]), tuple(r["b"])))
            u = B._unit((road["b"][0] - road["a"][0], road["b"][1] - road["a"][1]))
            d = B._xz2(it["dir"])
            angle = math.degrees(math.acos(max(-1.0, min(1.0, abs(B._dot(u, d))))))
            kind = cluster_kind[it["cluster"]]
            if kind in ("abandoned_car", "car_jam"):
                assert angle <= 40.0, f"{where}: {it['id']} a {kind} {angle:.0f} deg off its lane"
            elif kind == "pile_up":
                assert angle <= 65.0, f"{where}: {it['id']} a pile-up {angle:.0f} deg off its leg"
            elif kind == "civilian_barricade" and model == "bus":
                assert angle >= 50.0, f"{where}: {it['id']} bus not across the street ({angle:.0f} deg)"
    assert B.walk_connected(js["surfaces"]["roads"], bar), f"{where}: road graph disconnected for a walker"
    return checkpoints


def main():
    base = json.loads((ROOT / "models" / "city" / "city.json").read_text(encoding="utf-8"))
    models_seen = set()
    for seed in SEEDS:
        js = copy.deepcopy(base)
        js["seed"] = seed
        bar = B.build_barricades(js)
        again = B.build_barricades(copy.deepcopy(js))
        assert json.dumps(bar, sort_keys=True) == json.dumps(again, sort_keys=True), f"seed {seed}: not deterministic"
        check_seed(js, bar, seed, models_seen)
        c = bar["counts"]["clusters_by_kind"]
        print(f"seed {seed}: {len(bar['clusters'])} clusters, {len(bar['items'])} items "
              f"(trees {c.get('fallen_tree')}, singles {c.get('abandoned_car')}, pile-ups {c.get('pile_up')}, "
              f"jams {c.get('car_jam')}, military {c.get('military_barricade')}+{c.get('military_checkpoint')}, "
              f"civilian {c.get('civilian_barricade')}; full blocks {sum(1 for x in bar['clusters'] if x['blocks_walk'])})")
    assert models_seen >= set(B.VEHICLE_MODELS), f"vehicle models never used over {len(SEEDS)} seeds: {sorted(set(B.VEHICLE_MODELS) - models_seen)}"

    import city_layout
    js = city_layout.make_city(2611)
    assert "barricades" in js, "city_layout.make_city carries no barricades key"
    assert B.build_barricades(js) == js["barricades"], "live-City path differs from the dict path"
    check_seed(js, js["barricades"], 2611, models_seen)
    assert B.walk_connected(js["surfaces"]["roads"], js["barricades"])
    print(f"integration: make_city(2611) barricades match the dict path ({len(js['barricades']['clusters'])} clusters)")
    print(f"PASS: {len(SEEDS)} seeds deterministic, connected, keep-outs held; models used {sorted(models_seen)}")


if __name__ == "__main__":
    main()
