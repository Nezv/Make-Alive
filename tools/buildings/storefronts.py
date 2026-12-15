"""Assign businesses after lot placement, preserving the existing exterior and street doors."""
from collections import Counter
from copy import deepcopy
import random


def assign(city):
    buildings = city.lots
    roles = city.roles
    originals = city.arch
    if any("__store_" in key for key in originals):
        return
    counts = Counter(b["arch"] for b in buildings)
    originals[roles["supermarket"]]["program"] = "supermarket"

    def variant(program, lots):
        if not lots:
            return
        shell = lots[0]["arch"]
        assert all(b["arch"] == shell for b in lots)
        spec = deepcopy(originals[shell])
        key = shell + "__store_" + program
        spec.update(id=key, program=program)
        city.archetypes.append(spec)
        roles[program] = key
        counts[shell] -= len(lots)
        originals[key] = spec
        city.ops[key] = city.ops[shell]
        city.role_of[key] = program
        for lot in lots:
            lot["arch"] = key

    # Gas stations used the armory's small commercial shell. Never give them its military plan.
    gas = [b for b in buildings if (b.get("provision") or {}).get("role") == "gas_station"]
    variant("convenience", gas)
    rng = random.Random(f"storefronts:{city.seed}")
    groups = []
    for role in ("shop", "walkup_a", "walkup_c", "slab", "tower_b", "tower_a"):
        pool = sorted((b for b in buildings if city.role_of[b["arch"]] == role and not b.get("provision")
                       and not b.get("main_street") and not originals[b["arch"]].get("program")),
                      key=lambda b: b["id"])
        rng.shuffle(pool)
        groups.append(pool)
    for program in (("pizza", "burger") if gas else ("pizza", "burger", "convenience")):
        for pool in groups:
            if pool and counts[pool[-1]["arch"]] > 1:
                variant(program, [pool.pop()])
                break
        else:
            raise ValueError(f"No spare commercial lot for {program} in seed {city.seed}")
