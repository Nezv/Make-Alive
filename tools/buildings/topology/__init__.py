"""Floor plans for buildings with a program of their own (Nez 12-14): school, hospital, police station, military post.

Each module here is one building program (`school.py` -> spec["program"] == "school", set by city_layout.PROGRAM; spec["use"] stays commercial/residential for the facade) and defines

    plan_floor(floor, free, st, stair_room, rng, entry, level, spec) -> list[Room]

with the same arguments and return as interior.py's shop_floor / office_floor / home_floor (read them): `floor` the
Floor, `free` the region left after the stair core, `rng` the building's seeded random.Random, `entry` the street door
on level 0 (else None). Return Rooms whose `kind` comes from that use's room program; interior.py then repairs,
shaves and links them as for any building. Same seed, same plan: use only `rng`, never global random.
"""
import importlib

SHOPS = ("pizza", "burger", "supermarket", "convenience")
USES = ("school", "hospital", "police", "military") + SHOPS


def planner(use):
    """The plan_floor of a use, or None when no module for it exists (yet)."""
    if use not in USES:
        return None
    try:
        return importlib.import_module(f"topology.{use}").plan_floor
    except ModuleNotFoundError as exc:
        if exc.name != f"topology.{use}":
            raise
        return None
