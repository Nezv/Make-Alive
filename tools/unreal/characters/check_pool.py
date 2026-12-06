"""Checks the generator and the pool join (plain Python, seconds):
    python tools/unreal/characters/check_pool.py   (--write: also refresh pool/pick_vectors.json)
Same seed, same people; every draw inside the ranges; the pool has both sexes over the ages; the pick rule gives the vectors
game/survivors/survivor_pool.gd also gives (survivors_check.gd compares)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate  # noqa: E402
import pool_pick  # noqa: E402

failed = []


def ok(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        failed.append(what)


a, b = generate.generate(7, 60), generate.generate(7, 60)
ok(json.dumps(a) == json.dumps(b), "the same seed makes the same 60 people")
ok(json.dumps(generate.generate(8, 60)) != json.dumps(a), "another seed makes other people")
ok(json.dumps(generate.generate(7, 30)) == json.dumps(a[:30]), "the first 30 of 60 are the 30 of 30 (a bigger pool keeps the old people)")

many = generate.generate(3, 600)
mf = generate.MASC_FEM
bad = []
for p in many:
    c = p["body"]["constraints"]
    s = p["sex"]
    if not (20 <= p["age"] <= 60): bad.append("age")
    if not (generate.HEIGHT[s][2] <= c["Height"] <= generate.HEIGHT[s][3]): bad.append("height")
    if not (generate.MASC_FEM[s][2] <= c["Masculine/Feminine"] <= generate.MASC_FEM[s][3]): bad.append("masc/fem")
    if not (generate.BMI[s][2] <= p["body"]["bmi"] <= generate.BMI[s][3] + 0.1): bad.append("bmi")
    if not (-1.0 <= c["Fat"] <= 1.6): bad.append("fat")
    if abs(sum(p["face"]["presets"].values()) - 1) > 0.01: bad.append("face weights")
    if s == "female" and "beard" in p["groom"]: bad.append("woman with a beard")
    if not (0.0 <= p["skin"]["v"] <= 1.0 and 0.12 <= p["skin"]["u"] <= 0.97): bad.append("skin")
    if c["Inseam"] / c["Height"] < 0.41 or c["Inseam"] / c["Height"] > 0.50: bad.append("legs")
    for n in p["face"]["presets"]:
        if (s == "female") != (n in generate.load_presets()["female"]): bad.append("preset of the other sex")
ok(not bad, "600 people: every draw inside its range (%s)" % sorted(set(bad)))
women = sum(p["sex"] == "female" for p in many)
ok(240 < women < 360, "about half women (%d of 600)" % women)
ok(len({p["groom"]["hair"] for p in many}) >= 25, "many hairstyles are used (%d)" % len({p["groom"]["hair"] for p in many}))
ok(len({tuple(p["face"]["presets"]) for p in many}) > 300, "many different face blends")

people = pool_pick.load_people()
ok(len(people) >= 40, "the committed pool has %d people" % len(people))
ok({p["sex"] for p in people} == {"female", "male"}, "both sexes in the pool")
vectors = [
    (1, [("female", 30), ("male", 45), ("female", 22)]),
    (12345, [("male", 25), ("male", 60), ("female", 35)]),
    (987654321, [("female", 50), ("female", 50), ("female", 50)]),
]
GOT = [pool_pick.pick_group(s, v, people) for s, v in vectors]
for (s, v), got in zip(vectors, GOT):
    ok(len(set(got)) == 3 and all(got), "seed %d: three different people (%s)" % (s, got))
    ok(all(next(p for p in people if p["id"] == g)["sex"] == sex for g, (sex, _) in zip(got, v)), "seed %d: each of the sex rolled" % s)
ok(GOT == [pool_pick.pick_group(s, v, people) for s, v in vectors], "the pick is repeatable")
if "--write" in sys.argv:  # after the pool is regenerated: the vectors survivors_check.gd reads
    (Path(__file__).resolve().parent / "pool" / "pick_vectors.json").write_text(json.dumps(
        [{"seed": s, "survivors": [list(x) for x in v], "ids": g} for (s, v), g in zip(vectors, GOT)], indent=1) + chr(10), encoding="utf-8", newline=chr(10))
else:
    on_disk = json.load(open(Path(__file__).resolve().parent / "pool" / "pick_vectors.json"))
    ok([v["ids"] for v in on_disk] == GOT, "pool/pick_vectors.json is current (python tools/unreal/characters/check_pool.py --write)")
sys.exit(1 if failed else 0)
