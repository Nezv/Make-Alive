# Room dictionary (Nez 12-14)

One JSON per building use (`residential.json`, `commercial.json`, `office.json`, `school.json`, `hospital.json`,
`police.json`, `military.json`, ...). Each maps a room kind (the `kind` interior.py / topology/*.py give a room) to
what furnishes it, seeded:

    "kitchen": {
      "props": [ {"model": "fridge_closed", "count": [1, 1], "against": "wall", "need": true},
                 {"model": "cabinet_closed", "count": [2, 5], "against": "wall"}, ... ],
      "clutter": ["cardboard_box", ...],      // small things scattered, optional
      "loot": "kitchen",                       // loot table id for its storage (Loot.h), optional
      "missing": ["stove", "sink_unit"]        // models the room needs that tools/P168_Props_WaveThree/props does not make yet
    }

`model` names are the ones `tools/P168_Props_WaveThree/props` makes (`python tools/P168_Props_WaveThree/props/check.py` lists them; storage comes as
`<name>_closed` / `<name>_open`). populate.py places them per room from the building's seed.

## Where a piece goes (P301)

`against` says where on the floor plan: `wall` (back to a wall), `corner`, `floor` (anywhere free). Three more
placements lift a piece off the floor; the item's `at` y is the floor plus the lift, nothing else changes:

    {"model": "wall_clock",       "count": [0, 1], "against": "hung", "height": 2.0}      // on a wall, bottom 2.0 m up
    {"model": "computer_monitor", "count": [1, 2], "against": "on",   "on": ["desk"]}     // on top of a placed piece
    {"model": "range_hood",       "count": [1, 1], "against": "hung", "above": ["stove_closed"], "height": 1.5}

`on` / `above` list models or catalog groups (`desk` = `desk_closed`); if none is placed in the room the piece is
skipped. Lifted pieces are placed after the floor ones, collide only with pieces that reach their height, and
never block the walk. `kitchen_wall_closed` and `bathroom_shelves_closed` hang by default (1.45 m / 1.1 m).
Names in `missing` that stand for a catalog model by another name (`grab_bar` = `grab_rail`) leave `missing` once
the room holds that model; `work/gated/P301/apply_p301.py` holds the table and the rules.
Stair rooms are never furnished (populate.py skips them), so their `missing` stays as it was.

## Pieces in order (P370)

Three placements for rooms whose furniture stands in order. They run first, in the order they are written:

    {"model": "bench_seating", "count": [36, 36], "against": "rows", "need": true, "face": "back", "block": 2, "aisle": 1.7}
    {"model": "washing_machine_closed", "count": [8, 14], "against": "wall-row", "gap": 0.02}   // side by side along the longest free wall
    {"model": "stage", "count": [1, 1], "against": "wall-mid", "face": "street", "off": 0.6}      // middle of the wall it backs on

`rows` fills the room up to `count`. `face`: where the pieces look, `street`, `back`, `left` or `right` (default `back`); `gap`: between
two pieces of a row (0.02 m); `block`: pieces before an aisle (4); `aisle`: its width (1.2 m); `margin`: free along the walls (0.9 m);
`pitch`: from one row to the next (the piece's depth + 1.1 m); `pair`: rows back to back; `lost`: the share left out (0.05);
`seat`: a chair pulled up to each piece; `face` as a list: one of them, by the building's seed.
`wall-mid` also takes `height`: the piece hangs that high over whatever stands there; and `aside`: metres along the wall from
its middle (the curtains beside a cinema screen). `"against": "ceiling"` hangs a piece from the ceiling over the middle of the
room (a chandelier). `"ground": true` keeps a piece on the ground floor (a shop's gear out of the flats above it).
`still.json` lists city models that also stand still in rooms (parked cars, the fire engine, a container): tools/unreal/city_props.py
copies each to /Game/Props. `refurnish.py` furnishes the built library again without rebuilding it.

A big floor holds more: `"per": 15, "from": 110, "most": 26` adds one piece per 15 m2, at most 26, in rooms of 110 m2 and up. It works
with every `against` and adds to `count` (which is then often `[0, 0]`):

    {"model": "teacher_desk", "count": [0, 0], "per": 15, "from": 110, "most": 26, "against": "rows", "seat": "visitor_chair"}
Every program of the third city wave (`tools/P242_City_WaveFour/buildings/wave5.py`) has its own file here: hotel, motel, bank, church, library, cinema,
gym, diner, bar, laundromat, clothes, hardware, pharmacy, gun_shop, garage, petrol, warehouse, factory, fire_station, town_hall,
construction, parking, barn. A room kind the file lacks is looked up under the building's use, as before.
