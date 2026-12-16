"""Stand-ins until the real modules land (library/references/buildings_contract.md).

stub_openings(spec): a plain window grid and one street door, in the contract's opening format.
load_fixture(name): one of tools/P242_City_WaveFour/buildings/fixtures/*.json.
Plain Python, no bpy.
"""
import json
import math
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    path = FIXTURES / (name if name.endswith(".json") else name + ".json")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def fixtures() -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8-sig")) for p in sorted(FIXTURES.glob("*.json"))]


def edges(spec: dict) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    pts = spec["footprint"]
    return [(tuple(pts[i]), tuple(pts[(i + 1) % len(pts)])) for i in range(len(pts))]


def floor_base(spec: dict, floor: int) -> float:
    return 0.0 if floor == 0 else spec["ground_h"] + (floor - 1) * spec["floor_h"]


def stub_openings(spec: dict) -> list[dict]:
    out = []
    for e, (a, b) in enumerate(edges(spec)):
        length = math.dist(a, b)
        bays = max(1, int((length - 1.0) // 3.0))
        bay = length / bays
        for floor in range(spec["floors"]):
            door_bay = bays // 2 if (floor == 0 and e in spec["street_edges"][:1]) else -1
            for i in range(bays):
                if i == door_bay:
                    out.append({"id": f"o{e}_{floor}_{i}", "kind": "door", "edge": e, "floor": floor,
                                "u": i * bay + (bay - 1.2) / 2, "sill": 0.0, "w": 1.2, "h": 2.4, "style": "plain"})
                elif bay >= 1.8:
                    out.append({"id": f"o{e}_{floor}_{i}", "kind": "window", "edge": e, "floor": floor,
                                "u": i * bay + (bay - 1.2) / 2, "sill": 0.9, "w": 1.2, "h": 1.5, "style": "plain"})
    return out


if __name__ == "__main__":
    for s in fixtures():
        print(s["id"], len(stub_openings(s)), "openings")
