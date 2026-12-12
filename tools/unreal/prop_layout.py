"""Where the furniture stands in the test map /Game/Maps/PropsRoom (S133): plain Python, shared by prop_room.py (the map)
and props_views/make_views.py (the camera views). Street metres as in rooms.py: x, z (Unreal y), the floor 4.96 m up."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLOOR = 4.96
CEILING = 8.10
# the three furnished rooms' insides: x0, x1, z0, z1 (rooms.py's notes)
SHELLS = {
    "living": (10.82, 15.02, -17.88, -13.61),
    "bedroom": (10.82, 15.02, -9.11, -4.84),
    "kitchen": (10.82, 15.77, -21.31, -18.00),
}
# the gallery: every prop of assets/props/props.json on a grid, closed beside open, fronts toward street +z
GALLERY_X0, GALLERY_Z0 = 30.0, -26.0   # the first cell's middle
CELL = 3.0
COLS = 12


def props():
    return json.loads((ROOT / "assets/props/props.json").read_text(encoding="utf-8"))


def gallery_cells(info=None):
    """[(id, x, z)] in street metres: row after row, left to right, the order of props.json."""
    info = info or props()
    return [(e["id"], GALLERY_X0 + CELL * (i % COLS), GALLERY_Z0 + CELL * (i // COLS)) for i, e in enumerate(info)]
