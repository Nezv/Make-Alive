"""The pool join (S100): which built person is which survivor. The rule, written once; game/survivors/survivor_pool.gd is the
same rule in GDScript and tools/P256_SurvivorBodies_WaveThree/characters/check_pool.py holds the vectors both must give.

A survivor group is three (sex, age) rolled by S030 from the survivor seed. For survivor i (0, 1, 2), in order:
  candidates = pool people of that sex, not yet taken by an earlier survivor of the group, sorted by id;
  keep those within AGE_BAND years of the survivor's age (all of them if fewer than 3 are left);
  take number  fnv1a32("<seed>:<i>") % len(candidates).
Nothing here uses the roll's random numbers, so the roll (and every old save) is unchanged."""
import json
from pathlib import Path

AGE_BAND = 8
MANIFEST = Path(__file__).resolve().parent / "pool" / "manifest.json"


def fnv1a32(text):
    h = 2166136261
    for b in text.encode("utf-8"):
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h


def pick_group(seed, survivors, people):
    """survivors: [(sex, age)]; people: manifest['people']. Returns the pool ids ('' when a sex has no one left)."""
    taken, out = set(), []
    for i, (sex, age) in enumerate(survivors):
        left = sorted((p for p in people if p["sex"] == sex and p["id"] not in taken), key=lambda p: p["id"])
        near = [p for p in left if abs(p["age"] - age) <= AGE_BAND]
        pool = near if len(near) >= 3 else left
        if not pool:
            out.append("")
            continue
        chosen = pool[fnv1a32("%d:%d" % (seed, i)) % len(pool)]["id"]
        taken.add(chosen)
        out.append(chosen)
    return out


def load_people(path=MANIFEST):
    return json.load(open(path))["people"]
