"""The camera views of the furniture's pictures (S133), as MALightingShots' views files (tools/unreal/shots.py), for the map
/Game/Maps/PropsRoom (tools/unreal/prop_room.py).

    python tools/P168_Props_WaveFour/props_views/make_views.py <folder>    writes rooms.txt, closeups.txt and gallery.txt there

    MA_MAP=/Game/Maps/PropsRoom python tools/unreal/shots.py <folder>/rooms.txt <pictures folder> 1920 1080

Every views file starts with `cmd MA.PropTex <n>` for each of the TEX values (see `variants`), so one run takes the grey wave 1
(`MA.PropTex 0`) and wave 2 (`1`) one after the other. Without the console command (before wave 2 existed) pass `--plain`."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "unreal"))
import prop_layout  # noqa: E402

LAMP = "cmd MA.Fixture lamp ceiling {x} {y} {z}  0 -1 0  {cd}  0 0 0  none"
# name, lamp x z, eye, look, fov: (living, bedroom, kitchen) from the lighting comparison's furnished flat, and a second view of each
ROOMS = [
    ("living_a", (12.95, -15.75), (14.60, 6.55, -17.05), (11.60, 5.55, -14.55), 90),
    ("bedroom_a", (12.95, -6.97), (14.60, 6.55, -8.50), (12.00, 5.40, -5.80), 90),
    ("kitchen_a", (13.90, -19.60), (12.70, 6.55, -18.25), (15.20, 5.50, -20.30), 90),
    ("living_b", (12.95, -15.75), (11.15, 6.45, -17.40), (14.40, 5.30, -14.40), 90),
    ("bedroom_b", (12.95, -6.97), (14.60, 6.45, -5.20), (12.20, 5.45, -8.60), 90),
    ("kitchen_b", (13.90, -19.60), (11.40, 6.40, -20.80), (15.00, 5.60, -19.00), 90),
]
# the worst offenders close up: bed, sofa, desk, cabinet, fridge (in a room's lamp), toilet (in the gallery)
CLOSE = [
    ("bed", (12.95, -6.97), (14.80, 6.05, -8.20), (13.60, 5.45, -5.88), 62),
    ("sofa", (12.95, -15.75), (12.10, 6.10, -16.55), (14.50, 5.40, -15.10), 62),
    ("desk", (12.95, -15.75), (13.40, 6.05, -16.10), (11.20, 5.45, -14.90), 62),
    ("cabinet", (12.95, -15.75), (14.30, 6.00, -16.70), (14.50, 5.90, -13.85), 58),
    ("fridge", (13.90, -19.60), (13.20, 6.00, -19.60), (15.44, 5.95, -18.36), 62),
    ("toilet", None, None, None, 62),
]


def variants(plain):
    return [(None, "")] if plain else [("0", "grey"), ("1", "wave2")]


CD = float(os.environ.get("PROPS_CD", "1.2"))  # the lamp's candelas: more than the game's so a surface can be read


def block(name, lamp, eye, look, fov, time="night", cd=None):
    cd = CD if cd is None else cd
    out = ["cmd MA.FixtureClear"]
    if lamp:
        out.append(LAMP.format(x=lamp[0], y=8.05, z=lamp[1], cd=cd))
    out.append("shot %s %s %.2f %.2f %.2f %.2f %.2f %.2f %d" % ((name, time) + tuple(eye) + tuple(look) + (fov,)))
    return out


def toilet_view():
    cells = {i: (x, z) for i, x, z in prop_layout.gallery_cells()}
    x, z = cells["toilet"]
    return (x, z - 0.3), (x + 1.1, prop_layout.FLOOR + 1.2, z + 1.5), (x, prop_layout.FLOOR + 0.35, z), 55


def write(folder, plain=False):
    folder.mkdir(parents=True, exist_ok=True)
    head = ["cmd MA.Set WindowsOn 0", "cmd MA.Set FixtureHold 1", "cmd MA.Flashlight 0"]
    for stem, views in (("rooms", ROOMS), ("closeups", CLOSE)):
        lines = list(head)
        for tex, word in variants(plain):
            if tex is not None:
                lines.append(f"cmd MA.PropTex {tex}")
            for name, lamp, eye, look, fov in views:
                if name == "toilet":
                    lamp, eye, look, fov = toilet_view()
                    lines += block(f"{word}_{name}" if word else name, lamp, eye, look, fov)
                else:
                    lines += block(f"{word}_{name}" if word else name, lamp, eye, look, fov)
        (folder / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # the gallery under the open sky: six pictures of three rows by six columns of the grid
    cells = prop_layout.gallery_cells()
    xs = sorted({x for _, x, _ in cells})
    zs = sorted({z for _, _, z in cells})
    lines = list(head)
    for tex, word in variants(plain):
        if tex is not None:
            lines.append(f"cmd MA.PropTex {tex}")
        n = 0
        for rows in (zs[0:3], zs[3:6], zs[6:9]):
            for cols in (xs[0:6], xs[6:12]):
                cx, cz = (cols[0] + cols[-1]) / 2, (rows[0] + rows[-1]) / 2
                n += 1
                name = f"{word}_g{n}" if word else f"g{n}"
                lines.append("shot %s noon %.2f %.2f %.2f %.2f %.2f %.2f 68" % (
                    name, cx, prop_layout.FLOOR + 8.0, rows[-1] + 11.5, cx, prop_layout.FLOOR + 0.7, cz))
    (folder / "gallery.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    write(Path(args[0]), plain="--plain" in sys.argv)
    print("views written to", args[0])
