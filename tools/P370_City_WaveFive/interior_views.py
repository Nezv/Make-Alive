#!/usr/bin/env python3
"""P370: cameras inside the new kinds of building of a rolled city, for tools\\verify.py --views.

    python tools/P370_City_WaveFive/interior_views.py <layout.json> <views.json> [--want church:nave gym:gym_floor ...]
    python tools/verify.py --city-seed 4242 --group-seed 7 --views <views.json> --out <run folder>

--want <program or lib_id>:<room kind>[@floor]. Each picture: the room of that program (ground floor) nearest the town's centre, from the corner with the most room, the
survivor behind the camera with the flashlight on (the same view as P367's pictures)."""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "P367_Interiors_WaveOne"))
import shoot  # noqa: E402  (its view_of: a room of a sidecar to a camera)

WANT = ["church:nave", "library:library_hall", "gym:gym_floor", "bank:banking_hall", "garage:repair_bay",
        "hotel:hotel_lobby", "bar:bar_room", "diner:diner_floor", "hardware:hardware_floor", "laundromat:laundry_floor",
        "fire_station:engine_bay", "office:lobby"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("layout")
    p.add_argument("out")
    p.add_argument("--want", nargs="+", default=WANT)
    p.add_argument("--library", default=str(ROOT / "models" / "library"))
    a = p.parse_args()
    shoot.LIBRARY = Path(a.library)
    layout = shoot.verify.read_json(a.layout)
    program = {e["id"]: e.get("program") for e in shoot.verify.read_json(shoot.LIBRARY / "library.json")["entries"]}
    cx, cz = shoot.verify.town_centre(layout)
    near = sorted((b for b in layout["buildings"] if b.get("mesh") in program),
                  key=lambda b: math.hypot(b["origin"][0] - cx, b["origin"][2] - cz))
    views = []
    for want in a.want:
        kind_of, kind = want.split(":")
        kind, _, level = kind.partition("@")
        for b in near:
            if kind_of not in (program[b["mesh"]], b["mesh"]):
                continue
            data = shoot.sidecar(b["mesh"])
            rooms = [r for r in data["rooms"]["rooms"] if r["kind"] == kind and r["floor"] == int(level or 0)]
            if rooms:
                room = max(rooms, key=lambda r: r["area"])
                view = shoot.view_of(layout, b, room, f"{kind_of}_{kind}" + (f"_{level}" if level else ""))
                if level:
                    view["stand_up"] = round(b["origin"][1] + shoot.floor_height(data["spec"], int(level)), 2)
                views.append(view)
                print(f"{want}: {b['id']} {b['mesh']} {room['id']} {room['area']:.0f} m2")
                break
        else:
            print(f"{want}: none in this city")
    Path(a.out).write_text(json.dumps({"views": views}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
