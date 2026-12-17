"""Sync only the MeleeSet initializer from export_melee.py. Use --write after re-export."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
DICE = ROOT / "unreal/Source/MakeAlive/Survivor/Creation/Dice.cpp"


def transform(item):
    x, y, z = item["loc_m"]
    w, i, j, k = item["rot_wxyz"]
    # Reflect Y for Unreal. The quaternion vector is an axial vector.
    return (100*x, -100*y, 100*z), (-i, j, -k, w)


def values(row, digits):
    return "{ " + ", ".join(f"{v:.{digits}f}f" for v in row) + " }"


def table(poses):
    lines = []
    if [e["number"] for e in poses.values()] != list(range(11, 21)):
        raise ValueError("Expected melee slots 11 through 20 in order")
    for pid, e in poses.items():
        lines.append(f'\t\t\t{{ TEXT("{pid}"), {e["number"]}, {{')
        items = []
        for her, his in zip(e["her"], e["his"], strict=True):
            mesh, bone = Path(her["mesh"]).stem, her["bone"]
            if her["mesh"] != his["mesh"] or bone != his["bone"]:
                raise ValueError(pid)
            if transform(her) != transform(his):
                raise ValueError(f'{pid} needs distinct local offsets')
            loc, rot = transform(her)
            items.append(f'\t\t\t\t{{ TEXT("{mesh}"), TEXT("{bone}"), {values(loc, 2)}, {values(rot, 5)} }}')
        lines.extend([",\n".join(items), "\t\t\t} },"])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    poses = json.loads((ROOT / "assets/poses/melee_11_20/attachments.json").read_text())["poses"]
    src = DICE.read_bytes()
    nl = b"\r\n" if b"\r\n" in src else b"\n"
    start = src.index(nl, src.index(b"static const TArray<FMeleePose> Set = {")) + len(nl)
    end = src.index(b"\t\t};", start)
    updated = src[:start] + table(poses).encode().replace(b"\n", nl) + src[end:]
    if updated != src:
        if sys.argv[1:] != ["--write"]:
            raise SystemExit("MeleeSet differs from attachments.json")
        DICE.write_bytes(updated)
