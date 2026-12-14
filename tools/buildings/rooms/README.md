# Room dictionary (Nez 12-14)

One JSON per building use (`residential.json`, `commercial.json`, `office.json`, `school.json`, `hospital.json`,
`police.json`, `military.json`, ...). Each maps a room kind (the `kind` interior.py / topology/*.py give a room) to
what furnishes it, seeded:

    "kitchen": {
      "props": [ {"model": "fridge_closed", "count": [1, 1], "against": "wall", "need": true},
                 {"model": "cabinet_closed", "count": [2, 5], "against": "wall"}, ... ],
      "clutter": ["cardboard_box", ...],      // small things scattered, optional
      "loot": "kitchen",                       // loot table id for its storage (Loot.h), optional
      "missing": ["stove", "sink_unit"]        // models the room needs that tools/props does not make yet
    }

`model` names are the ones `tools/props` makes (`python tools/props/check.py` lists them; storage comes as
`<name>_closed` / `<name>_open`). populate.py places them per room from the building's seed.
