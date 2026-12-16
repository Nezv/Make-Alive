"""P275 checks for tools/P242_City_WaveFour/buildings/barricades.py, plain Python:

    python tools/P242_City_WaveFour/buildings/test_barricades.py

Over 20 barricade seeds on the Barkhead layout of models/city/city.json (the roads are the traced tables of
city_layout.py, fixed for every seed; only the dressing moves): the same seed twice gives the same json, the road
graph stays walk-connected, and the keep-outs hold - 25 m around the spawn, front-door aprons, fire-escape feet,
building footprints. It also checks the kinds are all there, cars follow their lane (a bus goes across), and that
city_layout.make_city's own barricades (the live-City path) match the dict path exactly. Rolled city_gen district
data (including unreal/Saved/FlashCity.json when present), cumulative full-block access, multi-polygon water
keep-outs and the place_barricades blockout fallbacks / missing-mesh diagnostics are checked too.
"""
import copy
import importlib.util
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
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


def check_seed(js, bar, seed, models_seen, legacy_military=True):
    where = f"seed {seed}"
    assert bar["seed"] == seed, where
    clusters, items = bar["clusters"], bar["items"]
    assert len(clusters) >= 40 and len(items) >= 120, f"{where}: only {len(clusters)} clusters / {len(items)} items"
    assert {c["kind"] for c in clusters} >= CLUSTER_KINDS, f"{where}: cluster kinds {sorted(c['kind'] for c in clusters)}"
    assert {i["kind"] for i in items} >= ITEM_KINDS, f"{where}: item kinds missing"
    checkpoints = [c for c in clusters if c["kind"] == "military_checkpoint"]
    assert 1 <= len(checkpoints) <= 5, f"{where}: {len(checkpoints)} checkpoints, want at most gate + hospital + 3 police"
    for c in checkpoints:
        kinds = {i["kind"] for i in c["items"]}
        assert {"checkpoint_gate", "checkpoint_booth"} <= kinds, \
            f"{where}: {c['id']} is a plain line mislabelled as a checkpoint"
    if legacy_military:
        assert any(c["road_name"] == "Military Access" and c["kind"] in ("military_checkpoint", "military_barricade")
                   for c in clusters), f"{where}: no anchored military line at the outpost gate"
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


def _road(rid, a, b, **extra):
    out = {"id": rid, "name": rid, "tier": 3, "a": list(a), "b": list(b),
           "road_w": 4.0, "curb_w": 0.5, "kind": "asphalt"}
    out.update(extra)
    return out


def _mini_city(roads, *, water=None, buildings=None, city_gen=None, target_settlement=None,
               spawn=(0.0, -40.0), seed=1):
    js = {
        "seed": seed, "layout_type": "city", "spawn": {"at": [spawn[0], 0.0, spawn[1]]},
        "surfaces": {"roads": roads, "plazas": [], "water": water or {}, "military_walls": [],
                     "piers": [], "military_gate": {}},
        "buildings": buildings or [], "forest": [], "world_physics": {"cover": []}, "farm_regions": {},
    }
    if city_gen is not None:
        js["city_gen"] = city_gen
    if target_settlement is not None:
        js["target_settlement"] = target_settlement
    return js


def _block_doc(clusters):
    out_clusters, flat = [], []
    for cid, kind, road_id, items in clusters:
        citems = []
        for j, it in enumerate(items):
            item = dict(it, id=f"{cid}_{j:02d}", cluster=cid)
            citems.append(item)
            flat.append(item)
        out_clusters.append({"id": cid, "kind": kind, "story": "roadblock", "segment_road": road_id,
                             "items": citems})
    return {"seed": 1, "version": 1, "clusters": out_clusters, "items": flat}


def _across_item(road_id, x, z):
    return {"kind": "jersey_block", "model": "jersey_barrier", "at": [x, 0.0, z],
            "dir": [0.0, 1.0], "yaw_deg": 90.0, "size_m": [1.0, 6.0, 1.0],
            "road": road_id, "road_uid": road_id}


def check_safe_access_cumulative():
    roads = [_road("r_e0", (40, 0), (80, 0)), _road("r_e1", (80, 0), (80, 40)),
             _road("r_e2", (80, 40), (40, 40)), _road("r_e3", (40, 40), (40, 0))]
    js = _mini_city(roads)
    one = _block_doc([("b0001", "abandoned_car", "r_e0", [_across_item("r_e0", 60, 0)])])
    assert B.validate_barricades(js, one) == [], "one full block on a loop must stay walkable"
    assert B.walk_connected(js["surfaces"]["roads"], one)
    both = _block_doc([
        ("b0001", "abandoned_car", "r_e0", [_across_item("r_e0", 60, 0)]),
        ("b0002", "abandoned_car", "r_e2", [_across_item("r_e2", 60, 40)]),
    ])
    problems = B.validate_barricades(js, both)
    assert any("b0002" in p and "full block" in p for p in problems), \
        f"two individually walkable full blocks together disconnect the loop: {problems}"
    assert not B.walk_connected(js["surfaces"]["roads"], both)

    water = {"polygons": [[[50, -5], [70, -5], [70, 5], [50, 5]]]}
    wet = _mini_city([_road("r_w", (40, 0), (80, 0))], water=water)
    wet_doc = _block_doc([("b0001", "abandoned_car", "r_w", [_across_item("r_w", 60, 0)])])
    problems = B.validate_barricades(wet, wet_doc)
    assert any("breaks a keep-out" in p for p in problems), "city_gen multi-polygon water was not enforced"
    print("safe access: cumulative full blocks and multi-polygon water checked")


def check_rolled_districts():
    types = sorted(B.WORLD_TO_LEGACY_DISTRICT)
    roads = []
    for i, world_type in enumerate(types):
        x = i * 40.0
        roads.append(_road(f"r_{world_type}", (x, -5), (x, 5), world_district=world_type))
    roads.append(_road("r_unlabeled", (500, -10), (500, 10)))
    building = {"id": "b_rolled", "footprint": [[495, 0], [505, 0], [505, 10], [495, 10]],
                "lot": [[490, -5], [510, -5], [510, 15], [490, 15]], "doors": [],
                "road": "r_unlabeled", "world_district": "residential", "district": "northway",
                "zone": "mid", "spec": {}}
    meta = {"target_settlement": "s1", "settlements": [
        {"id": "s1", "centre": [0, 0], "radius_m": 100.0, "is_largest": True,
         "districts": [{"type": "downtown", "legacy_id": "centre", "centre": [0, 0]},
                       {"type": "park", "legacy_id": "the_star", "centre": [100, 0]}]}]}
    js = _mini_city(roads, buildings=[building], city_gen=meta, target_settlement="s1", spawn=(-200, -200))
    ctx = B._build_context(js, None, 1, None)
    for i, world_type in enumerate(types):
        x = i * 40.0
        r = next(r for r in ctx.roads if r["id"] == f"r_{world_type}")
        want = B.WORLD_TO_LEGACY_DISTRICT[world_type]
        assert B._district_of(ctx, (x, 0), r) == want, f"rolled road {world_type}: {B._district_of(ctx, (x, 0), r)}"
        assert B._district_of(ctx, (x, 0)) == want, f"rolled point {world_type}: {B._district_of(ctx, (x, 0))}"
    assert B._district_of(ctx, (500, 0)) == "northway", "rolled building district label not used"

    zone_roads = [_road("r_dt", (10, -5), (10, 5), world_district="downtown"),
                  _road("r_res", (60, -5), (60, 5), world_district="residential"),
                  _road("r_sub", (80, -5), (80, 5), world_district="suburbs")]
    zjs = _mini_city(zone_roads, city_gen=meta, target_settlement="s1", spawn=(-200, -200))
    zctx = B._build_context(zjs, None, 1, None)
    assert B._zone_for(zctx, (10, 0)) == "core"
    assert B._zone_for(zctx, (60, 0)) == "mid"
    assert B._zone_for(zctx, (80, 0)) == "border"

    meta_only = {"target_settlement": "s1", "settlements": [{"id": "s1", "centre": [0, 0], "radius_m": 100.0,
                                                              "is_largest": True,
                                                              "districts": [{"type": "downtown", "legacy_id": "centre", "centre": [0, 0]},
                                                                            {"type": "park", "legacy_id": "the_star", "centre": [100, 0]}]}]}
    cjs = _mini_city([], city_gen=meta_only, target_settlement="s1", spawn=(-200, -200))
    cctx = B._build_context(cjs, None, 1, None)
    assert B._district_of(cctx, (10, 0)) == "centre"
    assert B._district_of(cctx, (95, 0)) == "the_star"
    print("rolled districts: city_gen world_district mapping, labels, zones and metadata fallback checked; "
          "multi-polygon water checked")


def check_flash_city(models_seen):
    path = ROOT / "unreal" / "Saved" / "FlashCity.json"
    if not path.exists():
        print("city_gen fixture unreal/Saved/FlashCity.json not present; skipped")
        return
    js = json.loads(path.read_text(encoding="utf-8"))
    assert js.get("generated_by") == "tools/P242_City_WaveFour/world/city_gen.py", "FlashCity is not a city_gen output"
    bar = B.build_barricades(copy.deepcopy(js))
    again = B.build_barricades(copy.deepcopy(js))
    assert json.dumps(bar, sort_keys=True) == json.dumps(again, sort_keys=True), "city_gen barricades not deterministic"
    assert B.validate_barricades(js, bar) == [], f"FlashCity validation: {B.validate_barricades(js, bar)[:4]}"
    allowed = {B._legacy_district_name(r.get("world_district")) for r in js["surfaces"]["roads"]
               if r.get("world_district")}
    allowed |= {B._legacy_district_name(b.get("world_district")) for b in js["buildings"]
                if b.get("world_district")}
    allowed |= {b.get("district") for b in js["buildings"] if b.get("district")}
    allowed |= {"farm_belt", "military_outpost"}
    for c in bar["clusters"]:
        assert c["district"] in allowed, f"city_gen cluster {c['id']} has stray district {c['district']!r}"
    assert not ({"privlands", "pear_harbour", "glassfield", "se_peninsula"} & {c["district"] for c in bar["clusters"]}), \
        "legacy Barkhead rectangles leaked into a rolled city's districts"
    check_seed(js, bar, js["seed"], models_seen, legacy_military=False)
    print(f"city_gen: FlashCity.json reproducible, {len(bar['clusters'])} clusters / {len(bar['items'])} items, "
          f"districts {sorted({c['district'] for c in bar['clusters']})}")


def check_place_barricades():
    logs, warnings, spawned = [], [], []
    assets_bank = {}

    class Name(str):
        pass

    class Vec:
        def __init__(self, x=0.0, y=0.0, z=0.0):
            self.x, self.y, self.z = x, y, z

    class Rotator:
        def __init__(self, roll=0.0, pitch=0.0, yaw=0.0):
            self.roll, self.pitch, self.yaw = roll, pitch, yaw

    class Box:
        def __init__(self, lo, hi):
            self.min = Vec(*lo)
            self.max = Vec(*hi)

    class Mesh:
        def __init__(self, name, lo=(-100, -50, -50), hi=(100, 50, 50)):
            self.name, self._box = name, Box(lo, hi)

        def get_bounding_box(self):
            return self._box

    class Material:
        def __init__(self, path):
            self.path = path

    class Expr:
        def set_editor_property(self, *_args):
            pass

    class Component:
        def __init__(self):
            self.mesh = None
            self.material = None
            self.profile = None
            self.mobility = None

        def set_mobility(self, value):
            self.mobility = value

        def set_static_mesh(self, mesh):
            self.mesh = mesh

        def set_material(self, index, material):
            if index == 0:
                self.material = material

        def set_collision_profile_name(self, name):
            self.profile = name

    class Actor:
        def __init__(self, loc, rot):
            self.loc = loc
            self.rot = rot
            self.label = ""
            self.folder = ""
            self.tags = []
            self.scale = (1.0, 1.0, 1.0)
            self.static_mesh_component = Component()

        def set_actor_label(self, label):
            self.label = label

        def get_actor_label(self):
            return self.label

        def set_folder_path(self, folder):
            self.folder = folder

        def set_actor_scale3d(self, scale):
            self.scale = (scale.x, scale.y, scale.z)

    class AssetTools:
        def create_asset(self, name, folder, cls, factory):
            mat = cls(f"{folder}/{name}")
            assets_bank[f"{folder}/{name}"] = mat
            return mat

    class Assets:
        def does_asset_exist(self, path):
            return path in assets_bank

        def load_asset(self, path):
            return assets_bank.get(path)

        def make_directory(self, _path):
            pass

        def save_loaded_asset(self, _asset):
            pass

    class Mel:
        def create_material_expression(self, *_args):
            return Expr()

        def connect_material_property(self, *_args):
            pass

        def recompile_material(self, *_args):
            pass

    class Actors:
        def spawn_actor_from_class(self, _cls, loc, rot):
            actor = Actor(loc, rot)
            spawned.append(actor)
            return actor

        def get_all_level_actors(self):
            return list(spawned)

        def destroy_actor(self, actor):
            if actor in spawned:
                spawned.remove(actor)

    class FakeUnreal:
        class Paths:
            @staticmethod
            def project_dir():
                return str(ROOT / "unreal")

            @staticmethod
            def convert_relative_path_to_full(path):
                return str(path)

        class AssetToolsHelpers:
            @staticmethod
            def get_asset_tools():
                return AssetTools()

        class MaterialEditingLibrary:
            pass

        class LinearColor:
            def __init__(self, *args):
                self.args = args

        class MaterialProperty:
            MP_BASE_COLOR = "base"
            MP_ROUGHNESS = "rough"

        class MaterialExpressionConstant3Vector:
            pass

        class MaterialExpressionConstant:
            pass

        class ComponentMobility:
            STATIC = "static"

        class StaticMesh:
            pass

        class MaterialFactoryNew:
            pass

        class LevelEditorSubsystem:
            pass

        class EditorActorSubsystem:
            pass

        StaticMeshActor = object

        @staticmethod
        def log(text):
            logs.append(str(text))

        @staticmethod
        def log_warning(text):
            warnings.append(str(text))

    fake = FakeUnreal()
    fake.Vector, fake.Rotator, fake.Name = Vec, Rotator, Name
    fake.Material, fake.MaterialFactoryNew, fake.StaticMesh = Material, type("Factory", (), {}), Mesh
    assets = Assets()
    fake.EditorAssetLibrary = assets
    fake.MaterialEditingLibrary = Mel()
    actors = Actors()
    fake.get_editor_subsystem = lambda cls: actors if cls is FakeUnreal.EditorActorSubsystem else object()

    cube = Mesh("/Engine/BasicShapes/Cube", (-50, -50, -50), (50, 50, 50))
    cyl = Mesh("/Engine/BasicShapes/Cylinder", (-50, -50, -50), (50, 50, 50))
    ambulance = Mesh("/Game/Vehicles/ambulance_intact", (-100, -300, 0), (100, 200, 250))
    sedan = Mesh("/Game/Vehicles/sedan_intact", (-120, -270, 0), (120, 270, 140))
    sandbag = Mesh("/Game/CityKit/Cover/sandbag_wall/sandbag_wall", (-150, -70, 0), (150, 70, 110))
    assets_bank.update({"/Engine/BasicShapes/Cube": cube, "/Engine/BasicShapes/Cylinder": cyl,
                        "/Game/Vehicles/ambulance_intact": ambulance, "/Game/Vehicles/sedan_intact": sedan,
                        "/Game/CityKit/Cover/sandbag_wall/sandbag_wall": sandbag})

    path = ROOT / "tools" / "unreal" / "place_barricades.py"
    old = sys.modules.get("unreal")
    sys.modules["unreal"] = fake
    try:
        spec = importlib.util.spec_from_file_location("_test_place_barricades", str(path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        if old is None:
            sys.modules.pop("unreal", None)
        else:
            sys.modules["unreal"] = old

    def item(iid, kind, model, at, direction, size):
        return {"id": iid, "cluster": "b0001", "kind": kind, "model": model,
                "at": list(at), "dir": list(direction), "size_m": list(size)}

    items = [
        item("i01", "vehicle", "sedan_intact", (10, 0, 5), (1, 0), (2.45, 5.45, 1.4)),
        item("i02", "vehicle", "sedan_crashed", (20, 0, 5), (1, 0), (2.45, 5.45, 1.4)),
        item("i03", "vehicle", "sedan_crashed", (30, 0, 5), (0, 1), (2.45, 5.45, 1.4)),
        item("i04", "jersey_block", "jersey_barrier", (40, 0, 5), (0, 1), (0.61, 3.07, 0.81)),
        item("i05", "sandbag_wall", "sandbag_wall", (50, 0, 5), (0, 1), (0.69, 3.0, 1.1)),
        item("i06", "fallen_tree", "fallen_tree", (60, 0, 5), (1, 0), (2.0, 8.0, 0.8)),
        item("i07", "razor_wire", "razor_wire", (70, 0, 5), (0, 1), (0.9, 2.2, 0.9)),
        item("i08", "checkpoint_gate", "checkpoint_gate", (80, 0, 5), (0, 1), (0.35, 4.0, 1.0)),
        item("i09", "checkpoint_booth", "checkpoint_booth", (90, 0, 5), (1, 0), (2.4, 2.4, 2.6)),
        item("i10", "crate", "crate", (100, 0, 5), (1, 0), (0.9, 0.9, 0.9)),
        item("i11", "furniture", "furniture_sofa", (110, 0, 5), (1, 0), (0.95, 2.2, 0.9)),
    ]
    street = {"barricades": {"clusters": [{"id": "b0001", "kind": "pile_up"}], "items": items}}
    mod.apply(street)
    assert len(spawned) == len(items), f"one actor per barricade item: {len(spawned)} != {len(items)}"
    assert {a.label for a in spawned} == {f"MABarricade_{it['id']}" for it in items}
    assert sum(mod.counts.values()) == len(items)
    by_label = {a.label: a for a in spawned}
    # preserved fallback visuals: sizes/orientations/materials on cubes and cylinders
    cube_actor = by_label["MABarricade_i02"]
    assert cube_actor.static_mesh_component.mesh is cube
    assert abs(cube_actor.scale[0] - 5.45) < 1e-9 and abs(cube_actor.scale[1] - 2.45) < 1e-9
    assert abs(cube_actor.loc.z - 70.0) < 1e-9  # y + h/2 in metres -> Unreal Z cm
    tree = by_label["MABarricade_i06"]
    assert tree.static_mesh_component.mesh is cyl
    assert abs(tree.rot.pitch - 90.0) < 1e-9 and abs(tree.scale[0] - 0.55) < 1e-9 and abs(tree.scale[2] - 8.0) < 1e-9
    razor = by_label["MABarricade_i07"]
    assert abs(razor.scale[0] - 0.9) < 1e-9 and abs(razor.scale[2] - 2.2) < 1e-9
    gate = by_label["MABarricade_i08"]
    assert gate.static_mesh_component.mesh is cube and abs(gate.loc.z - 105.0) < 1e-9
    assert by_label["MABarricade_i01"].static_mesh_component.mesh is sedan
    assert by_label["MABarricade_i05"].static_mesh_component.mesh is sandbag

    all_warn = "\n".join(warnings)
    assert "/Game/Vehicles/sedan_crashed" in all_warn and "asset does not exist" in all_warn
    assert "import_vehicles.py FAMILY=sedan" in all_warn
    assert "2 item(s)" in all_warn and "i02" in all_warn and "i03" in all_warn
    assert "/Game/CityKit/Cover/jersey_barrier/jersey_barrier" in all_warn
    assert "place_world_physics.py (cover)" in all_warn
    assert any("blockout-only kinds:" in line and "fallen_tree 1" in line for line in logs)
    assert any("missing mesh summary" in line and "2 asset(s) missing" in line for line in warnings), warnings

    mod.apply(street)
    assert len(spawned) == len(items), "re-running apply must replace its own actors and reset counts"
    assert sum(mod.counts.values()) == len(items)
    print(f"place_barricades: blockout fallbacks preserved, {len(items)} items, missing diagnostics checked")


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
    assert B.validate_barricades(js, js["barricades"]) == []
    assert B.walk_connected(js["surfaces"]["roads"], js["barricades"])
    print(f"integration: make_city(2611) barricades match the dict path ({len(js['barricades']['clusters'])} clusters)")
    check_rolled_districts()
    check_safe_access_cumulative()
    check_flash_city(models_seen)
    check_place_barricades()
    print("placement: fallback blockouts preserved and missing-mesh diagnostics verified offline")
    print(f"PASS: {len(SEEDS)} seeds deterministic, connected, keep-outs held; models used {sorted(models_seen)}")


if __name__ == "__main__":
    main()
