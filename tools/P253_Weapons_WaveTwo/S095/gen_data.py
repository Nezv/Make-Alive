"""Writes the plugin's GunData.gen.h from assets/guns/*.glb (anchors) so no anchor is typed by hand.

    python tools/P253_Weapons_WaveTwo/S095/gen_data.py

glTF (Y up, barrel -Z, metres) to the camera's axes in Unreal (X forward, Y right, Z up, cm):
(x, y, z) -> (-z, x, y) * 100.
"""
import json
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE.parents[2] / "unreal/Plugins/NightGuns/Source/NightGuns/Private/GunData.gen.h"
NAMES = ["p19", "p90", "type95", "ak47", "asval", "usas12", "spas12", "t5000", "dragunov"]
ANCHORS = ["muzzle", "sight", "grip", "support", "mag_at", "port", "lens"]


def nodes(path):
    data = path.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + length])["nodes"]


def main():
    lines = ["// Written by tools/P253_Weapons_WaveTwo/S095/gen_data.py from assets/guns/*.glb. Camera axes, centimetres.",
             "#pragma once", "", "struct FGunAnchors", "{",
             "\tconst TCHAR* Id;", "\tFVector Muzzle, Sight, Grip, Support, MagAt, Port, Lens;",
             "\tbool bHasMag, bHasLens;", "};", "", "static const FGunAnchors GunAnchors[] = {"]
    for name in NAMES:
        by_name = {n["name"]: n for n in nodes(ROOT / f"assets/guns/{name}.glb")}
        at = []
        for a in ANCHORS:
            x, y, z = by_name.get(a, {}).get("translation", [0, 0, 0])
            at.append("FVector(%.2f, %.2f, %.2f)" % (-z * 100 + 0.0, x * 100 + 0.0, y * 100 + 0.0))
        flags = ("true" if "mag" in by_name else "false", "true" if "lens" in by_name else "false")
        lines.append('\t{ TEXT("%s"), %s, %s, %s },' % (name, ", ".join(at), *flags))
    lines += ["};", ""]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
