"""P370: what the new buildings' floors hold: `python tools/P370_City_WaveFive/plans.py [ids...]` prints the room kinds of
each planned floor, the furniture placed in each kind, and what the dictionaries say is missing."""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/P242_City_WaveFour/buildings"))
import interior as I  # noqa: E402
import openings as O  # noqa: E402
import tall  # noqa: E402
import wave5  # noqa: E402

ids = [a if a.startswith("lib_") else f"lib_{a}" for a in sys.argv[1:]]
for e in wave5.entries():
    if ids and e["id"] not in ids:
        continue
    sp = e["spec"]
    g = I.plan_rooms(sp, O.plan_openings(sp))
    print(e["id"], e["name"], "| closed", len(sp.get("closed") or []), "| warnings", g["warnings"][:3])
    seen = None
    for lv in range(sp["floors"]):
        n = Counter(r["kind"] for r in g["rooms"] if r["floor"] == lv)
        line = ", ".join(f"{k} {v}" if v > 1 else k for k, v in sorted(n.items()))
        if line != seen:
            print(f"   {lv:2d}: {line}")
        seen = line
