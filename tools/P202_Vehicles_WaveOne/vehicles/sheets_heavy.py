"""P202c's sheets from the Unreal shots of tools/P202_Vehicles_WaveOne/vehicles_unreal/shots_heavy.py (work/gated/vehicles/_p202c_*.png):

    python tools/P202_Vehicles_WaveOne/vehicles/sheets_heavy.py

  P202c_street_3x2.png   top row day, bottom row night, the same three views of the nine heavy vehicles
  fleet_4x2.png          top row day, bottom row night: the ten intact types, the blocked junction (two sides), and the
                         30-vehicle fleet row from a player's eye with its measured cost"""
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheets_vans import fit, label, sheet  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
G = ROOT / "work" / "gated" / "vehicles"


def main():
    cells = []
    for when in ("day", "night"):
        for n, name in ((1, "fire engine, bus, army truck"), (2, "burned and crashed"), (3, "past the side street")):
            cells.append(label(fit(Image.open(G / f"_p202c_{when}_{n}.png")), f"{when} {n}: {name}"))
    sheet(cells, 3, G / "P202c_street_3x2.png")

    perf = {}
    p = G / "P202c_perf.json"
    if p.exists():
        perf = json.loads(p.read_text(encoding="utf-8"))
    row_lines = []
    if perf:
        row_lines = [f"row of 30: {perf['row_cost_ms']:.2f} ms (target 1.0)",
                     f"{perf['row_draw_calls']} draw calls (target 400)",
                     f"LODs {perf['row_lods']}, {perf['row_triangles']} tris"]
    names = ["the ten types, intact", "blocked junction", "the junction, far side", "fleet row: 10 types x 3 states"]
    cells = []
    for when in ("day", "night"):
        for n, name in enumerate(names, 1):
            lines = row_lines if (n == 4 and when == "day") else ()
            cells.append(label(fit(Image.open(G / f"_p202c_fleet_{when}_{n}.png")), f"{when}: {name}", lines))
    sheet(cells, 4, G / "fleet_4x2.png")


if __name__ == "__main__":
    sys.exit(main())
