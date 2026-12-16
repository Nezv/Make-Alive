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
