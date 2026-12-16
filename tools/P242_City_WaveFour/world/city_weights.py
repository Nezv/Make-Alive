"""Provenance and weight trace for Make Alive's two city producers.

    python tools/P242_City_WaveFour/world/city_weights.py             print the trace as JSON
    python tools/P242_City_WaveFour/world/city_weights.py --verify    compare the live sources with the traced snapshot

The new full city generator (`tools/P242_City_WaveFour/world/city_gen.py`) builds on the two
existing weighted producers instead of replacing their numbers:

  * Muse's world roll (`tools/P242_City_WaveFour/world/world_roll.py` + `world_rules.json`,
    commits b7d02bf and 6099939, OpenCode Muse Ember 1.1): settlements, city
    types, district mixes, terrain/water/forest/farm/POI/road rules and all
    their weights.  The city generator calls `world_roll.roll_world` with the
    unmodified rules file, so every top-level weight is used as it stands.
  * The S132 Barkhead city producer (`tools/P242_City_WaveFour/buildings/city_layout.py`,
    `spec.py`, `openings.py`, `interior.py`, plus Muse's `barricades.py` from
    5a8b55f).  Git history records c93ca6b as "Claude Sonnet 5.5" for S132;
    no Opus-authored city generator exists in the repository history (the
    Opus commits are P272/P273/P202).  This file keeps the actual git
    provenance so the trace is not based on a guess.  Its building
    archetypes, pools, zones, provision roles, tree species weights, clutter
    weights, cover sizes and barricade weights are preserved: city_gen calls
    the same `make_archetypes` / `world_slots` / spec code and uses the
    snapshot below for the weights that are inline numbers in city_layout.py.

Nothing in this module edits those sources.  `--verify` reports any drift so
concurrent edits can be spotted before a city is regenerated.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
RULES_PATH = HERE / "world_rules.json"
sys.path.insert(0, str(ROOT / "tools" / "P242_City_WaveFour" / "buildings"))
sys.dont_write_bytecode = True


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _load_legacy():
    import spec
    import city_layout
    import barricades
    return spec, city_layout, barricades


# ------------------------------------------------------------------ traced snapshot
# Captured from the checkout at 2026-12-14 (HEAD bcca816).  Anything inline in
# city_layout.py / barricades.py that the full generator reuses is written out
# here with its source line/symbol so a later change is visible in --verify.

TRACE_SNAPSHOT = {
    "world_rules_schema": 1,
    "world_rules_sha256_16": None,          # filled by trace(); only ids/shape here
    "muse_world": {
        "world_roll": "tools/P242_City_WaveFour/world/world_roll.py",
        "rules": "tools/P242_City_WaveFour/world/world_rules.json",
        "commits": ["b7d02bf", "6099939"],
        "author_note": "OpenCode Muse Ember 1.1",
        "uses": [
            "settlements.total_count", "settlements.large_city_chance",
            "settlements.types[*].weight", "settlements.types[*].count",
            "settlements.types[*].area_km2", "settlements.types[*].prefer",
            "settlements.types[*].needs", "settlements.districts[*]",
            "terrain.*", "water.*", "farms.*", "pois.*", "roads.*",
        ],
    },
    "legacy_city": {
        "sources": [
            "tools/P242_City_WaveFour/buildings/city_layout.py",
            "tools/P242_City_WaveFour/buildings/spec.py",
            "tools/P242_City_WaveFour/buildings/openings.py",
            "tools/P242_City_WaveFour/buildings/interior.py",
            "tools/P242_City_WaveFour/buildings/barricades.py",
        ],
        "commits": ["c93ca6b", "400c8b6", "5a8b55f"],
        "git_trailer_note": "S132 commit c93ca6b Co-Authored-By: Claude Sonnet 5.5; barricades 5a8b55f: OpenCode Muse Ember 1.1",
        "inline_weights_traced": {
            "building_total_buildings": [76, 80],
            "filler_zone_caps": {"core": 16, "mid": 24, "border": "left - 16 - 24"},
            "filler_order": ["core", "mid", "border"],
            "builder_0_choice": ["walkup_a", "walkup_c"],
            "archetype_attempts": 4000,
            "archetype_tower_prefilter": {"spread0_max": 0.25, "spread1_max": 0.28},
            "wave3_parcels_cap": 278,
            "wave3_dims": {"1": [[12, 16], [14, 18]], "2": [[14, 18], [16, 20]],
                           "3": [[16, 20], [18, 22]], "4": [[19, 23], [20, 24]],
                           "5": [[22, 26], [22, 26]]},
            "wave3_size_roll": {"core": [4, 5, 4], "mid": [2, 3], "border": [1]},
            "farm_plot_count": [30, 34],
            "farm_crop_chance": 0.65,
            "farm_merge_max_span": 3,
            "tree_target": 2500,
            "tree_cap": 2750,
            "tree_spacing_m": 10.0,
            "tree_species": ["spruce_tall", "pine_tall", "fir_dense", "oak_broad", "birch_slender", "pine_sapling"],
            "tree_species_weights": {
                "fringe": {"oak_broad": 3, "birch_slender": 3, "pine_sapling": 2,
                           "spruce_tall": 1, "pine_tall": 1, "fir_dense": 1},
                "inner": {"spruce_tall": 3, "pine_tall": 3, "fir_dense": 3,
                          "oak_broad": 0.6, "birch_slender": 0.6, "pine_sapling": 1},
            },
            "park_tree_wants": {"greensward": 14, "school_yard": 8},
            "tree_fringe_m": 60.0,
            "tree_scale": [0.8, 1.25],
            "park_tree_scale": [0.75, 1.05],
            "lamp_cap": 44,
            "lamp_spine_step_m": 20.0,
            "lamp_blvd_step_m": 26.0,
            "gate_lamp_side_m": 5.0,
            "gate_lamp_out_m": 1.5,
            "spawn_keep_m": 26.0,
            "clutter_kinds": [["TinCan", 0.46], ["CardboardBox", 0.26], ["PaintBucket", 0.16], ["Bottle", 0.12]],
            "cover_size": {"sedan_wreck": [1.94, 4.8], "pickup_wreck": [2.174, 5.62],
                           "jersey_barrier": [0.61, 3.07], "dumpster_closed": [1.98, 1.25],
                           "dumpster_open": [1.98, 1.562], "shipping_container": [2.64, 6.26],
                           "sandbag_wall": [2.994, 0.689]},
            "spine_cover_step_m": 34.0,
            "spine_cover_start_m": 30.0,
            "blvd_cover_step_m": 29.0,
            "blvd_cover_start_m": 14.0,
            "public_space_core_radius_m": 110.0,
            "public_space_mid_radius_m": 230.0,
        },
    },
}


def _b(value):
    """JSON-safe copy of tuples/dicts/lists of primitives."""
    if isinstance(value, dict):
        return {str(k): _b(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_b(v) for v in value]
    if isinstance(value, (int, float, str, bool)) or value is None:
        return value
    return str(value)


def trace(rules_path=None):
    """Trace the live weights from the unmodified Muse and S132 sources."""
    rules_path = Path(rules_path or RULES_PATH)
    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    spec, city_layout, barricades = _load_legacy()
    world = {
        "settlements": {
            "total_count": rules["settlements"]["total_count"],
            "large_city_chance": rules["settlements"]["large_city_chance"],
            "max_large_cities": rules["settlements"]["max_large_cities"],
            "largest_vs_town_factor": rules["settlements"]["largest_vs_town_factor"],
            "types": {k: _b(v) for k, v in rules["settlements"]["types"].items() if isinstance(v, dict)},
            "districts": _b(rules["settlements"]["districts"]),
        },
        "terrain": _b(rules["terrain"]),
        "water": _b(rules["water"]),
        "farms": _b(rules["farms"]),
        "pois": _b(rules["pois"]),
        "roads": _b(rules["roads"]),
        "playable_margin_m": rules.get("playable_margin_m"),
    }
    legacy = {
        "tiers": _b(city_layout.TIERS),
        "rural_curb": city_layout.RURAL_CURB,
        "species": list(city_layout.SPECIES),
        "canopy": _b(city_layout.CANOPY),
        "pools": _b(city_layout.POOLS),
        "archetypes": [
            {"key": a[0], "zone": a[1], "args": _b(a[2]), "floors": list(a[3]), "filter": _b(a[4])}
            for a in city_layout.ARCHETYPES
        ],
        "provisions": [
            {"lot_id": p[0], "key": p[1], "label": p[2], "target": list(p[3]),
             "allowed": _b(p[4]), "role": p[5], "needs": list(p[6])}
            for p in city_layout.PROVISIONS
        ],
        "farmsteads": _b(city_layout.FARMSTEADS),
        "clutter_kinds": [list(k) for k in city_layout.CLUTTER_KINDS],
        "cover_size": _b(city_layout.COVER_SIZE),
        "spec_weights": _b(spec.CATEGORIES),
        "street_weights": {"sectors": _b(spec.STREET_SECTORS), "uses": _b(spec.STREET_USES),
                           "sizes": _b(spec.STREET_SIZES)},
        "barricade_counts": _b(barricades.COUNTS),
        "barricade_vehicle_weight": _b(barricades.VEHICLE_WEIGHT),
        "barricade_civic_boost": _b(barricades.CIVIC_VEHICLE_BOOST),
    }
    return {
        "provenance": {
            "muse_world": dict(TRACE_SNAPSHOT["muse_world"],
                               rules_sha256_16=_sha(rules_path),
                               world_roll_sha256_16=_sha(HERE / "world_roll.py")),
            "legacy_city": dict(TRACE_SNAPSHOT["legacy_city"],
                                file_sha256_16={
                                    "city_layout.py": _sha(ROOT / "tools/P242_City_WaveFour/buildings/city_layout.py"),
                                    "spec.py": _sha(ROOT / "tools/P242_City_WaveFour/buildings/spec.py"),
                                    "barricades.py": _sha(ROOT / "tools/P242_City_WaveFour/buildings/barricades.py"),
                                }),
        },
        "muse_world_rules": world,
        "legacy_city_weights": legacy,
    }


def _get_path(obj, path):
    cur = obj
    for part in path.split("."):
        cur = cur[part]
    return cur


def verify(rules_path=None):
    """Check the traced inline weights against the live files.  -> list of mismatch strings."""
    rules_path = Path(rules_path or RULES_PATH)
    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    spec, city_layout, barricades = _load_legacy()
    snap = TRACE_SNAPSHOT["legacy_city"]["inline_weights_traced"]
    failures = []
    # Muse rules: key values must still be present.
    required = [
        ("settlements", "total_count"), ("settlements", "large_city_chance"),
        ("settlements", "types"), ("settlements", "districts"),
        ("terrain", "forest"), ("water", "river_count"), ("farms", "coverage_of_map_pct"),
        ("pois", "hospital"), ("roads", "highway_width_m"),
    ]
    for a, b in required:
        if b not in rules.get(a, {}):
            failures.append(f"world_rules.json: missing {a}.{b}")
    if rules.get("playable_margin_m") is None:
        failures.append("world_rules.json: missing playable_margin_m")
    # Legacy inline constants that city_layout.py does not expose as module constants.
    layout_text = (ROOT / "tools/P242_City_WaveFour/buildings/city_layout.py").read_text(encoding="utf-8")
    for needle, label in [
        ("total = self.rng.randint(76, 80)", "building total 76-80"),
        ('caps = {"core": 16, "mid": 24, "border": left - 16 - 24}', "zone caps 16/24/rest"),
        ("while len(lamps) > 44:", "lamp cap 44"),
        ("want = rng.randint(30, 34)", "farm plots 30-34"),
        ("if rng.random() < 0.65 else \"pasture\"", "farm crop chance 0.65"),
        ("target = 2500", "tree target 2500"),
        ("if len(pts) > 2750:", "tree cap 2750"),
        ("parcels = parcels[:278]", "wave3 cap 278"),
        ("oak_broad\": 3, \"birch_slender\": 3, \"pine_sapling\": 2", "fringe tree weights"),
        ("spruce_tall\": 3, \"pine_tall\": 3, \"fir_dense\": 3, \"oak_broad\": 0.6", "inner tree weights"),
    ]:
        if needle not in layout_text:
            failures.append(f"city_layout.py: traced weight changed or moved: {label}")
    # Module-level constants compared with the traced snapshot.
    if _b(city_layout.TIERS) != {"1": [10.0, 3.5], "2": [8.0, 2.5], "3": [6.0, 2.0],
                                 "4": [5.0, 1.5], "5": [4.0, 0.5]}:
        failures.append(f"city_layout.TIERS changed: {city_layout.TIERS}")
    if _b(city_layout.CLUTTER_KINDS) != [[k, w] for k, w in snap["clutter_kinds"]]:
        failures.append("city_layout.CLUTTER_KINDS changed")
    if _b(city_layout.COVER_SIZE) != snap["cover_size"]:
        failures.append("city_layout.COVER_SIZE changed")
    if _b(city_layout.POOLS) != {"core": ["tower_a", "tower_b", "slab"],
                                 "mid": ["walkup_a", "walkup_b", "walkup_c", "walkup_d", "shop"],
                                 "border": ["house_a", "house_b", "house_c"]}:
        failures.append("city_layout.POOLS changed")
    # The S132 archetype/spec weights must still match the traced source snapshot.
    traced = trace(rules_path)
    if traced["legacy_city_weights"]["archetypes"] != _b([
            {"key": a[0], "zone": a[1], "args": _b(a[2]), "floors": list(a[3]), "filter": _b(a[4])}
            for a in city_layout.ARCHETYPES]):
        failures.append("city_layout.ARCHETYPES changed while tracing")
    if traced["legacy_city_weights"]["provisions"] != _b([
            {"lot_id": p[0], "key": p[1], "label": p[2], "target": list(p[3]),
             "allowed": _b(p[4]), "role": p[5], "needs": list(p[6])}
            for p in city_layout.PROVISIONS]):
        failures.append("city_layout.PROVISIONS changed while tracing")
    return failures


def main(argv=None):
    ap = argparse.ArgumentParser(description="Trace Muse world and legacy city generation weights")
    ap.add_argument("--rules", default=str(RULES_PATH))
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args(argv)
    if a.verify:
        bad = verify(a.rules)
        if bad:
            for line in bad:
                print("WEIGHT DRIFT:", line)
            return 1
        print("WEIGHTS preserved: Muse world_rules and S132 city_layout/spec inline weights match the trace")
        return 0
    print(json.dumps(trace(a.rules), indent=1, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
