"""P370 · A hotel's floors: the lobby with the rooms behind the desk, and above it a corridor of rooms, each with its bathroom.

`ground` is also the street floor of every tower with a lobby (offices, flats): one large hall round the core, the rooms
of the house behind it.
"""
import interior as I

ROOM = (17.0, 27.0)          # m2 of a hotel room, its bathroom included


def ground(floor, free, stair_room, rng, kind):
    """The street floor: a lobby of the given kind, and behind the core an office, a storeroom and toilets."""
    shell = floor.shell
    bb, core = I.reg_bbox(free), I.reg_bbox(stair_room.region) if stair_room else None
    want = max(core[3] if core else 0.0, bb[1] + (bb[3] - bb[1]) * 0.6)
    cut = floor.find_cut(free, "y", min(want, bb[3] - 2.6), bb[1] + 4.0, bb[3] - 2.2) if bb[3] - bb[1] > 7.5 else None
    if cut is None:
        made, rest = I.rooms_by_core(floor, free, stair_room, ["bathroom", "storage"], rng, []) if stair_room else ([], free)
        return made + [I.Room(kind, c) for c in shell.components(rest)]
    front, back = floor.halves(free, "y", cut)
    rooms = [I.Room(kind, c) for c in shell.components(front)]
    behind = []
    largest = max(rng.uniform(20.0, 30.0), shell.reg_area(back) / 6)
    for comp in shell.components(back):
        behind += [I.Room("storage", p) for p in I.split_rooms(floor, comp, largest, 2.0, rng)]
    behind.sort(key=lambda r: shell.reg_area(r.region))
    if len(behind) > 1 and shell.reg_area(behind[0].region) <= 24:
        behind[0].kind = "bathroom"
    lit = [r for r in behind if r.kind == "storage" and I.lit(floor, r.region)]
    if lit:
        lit[-1].kind = "office"
    return rooms + behind


def bedrooms(floor, free, st, stair_room, rng):
    """A corridor past the core and rooms along both sides of it."""
    shell = floor.shell
    corr = I.corridor_for(floor, free, st, stair_room, rng)
    if corr is None:
        return I.home_floor(floor, free, st, stair_room, rng, None)
    rooms = [I.Room("corridor", corr)]
    for block in shell.components(I.reg_sub(free, corr)):
        for part in I.split_rooms(floor, block, rng.uniform(*ROOM), 2.9, rng, need_light=True):
            room = I.Room("hotel_room", part)
            if not I.lit(floor, part):
                room.kind = "storage"
            elif shell.reg_area(part) >= 15:
                bath = I.carve_bath(floor, room, [*shell.shared(corr, part), *shell.shared(stair_room.region, part)])
                if bath is not None:
                    rooms.append(bath)
            rooms.append(room)
    return rooms


def plan_floor(floor, free, st, stair_room, rng, entry, level, spec):
    if level == 0:
        return ground(floor, free, stair_room, rng, "hotel_lobby")
    return bedrooms(floor, free, st, stair_room, rng)
