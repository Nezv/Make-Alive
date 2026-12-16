"""S081: builds every prop into models/night/S081/<name>.glb with ammo.json beside them. Inside Blender:

    python tools/night/turn.py -- <blender> -b --factory-startup --python tools/P253_Weapons_WaveFour/S081/make.py -- [--only a,b]

Each .glb: one mesh node (`mag` for magazines, `body` for the rest), materials named by the guns' slots, the
anchors as empties. No window."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "tools" / "P253_Weapons_WaveTwo" / "guns")]

import build as gunbuild  # noqa: E402  (tools/P253_Weapons_WaveTwo/guns/build.py: the guns' own scene and export)
import guninfo  # noqa: E402
import kit  # noqa: E402
import parts  # noqa: E402

OUT = ROOT / "models" / "night" / "S081"


def only():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return a[a.index("--only") + 1].split(",") if "--only" in a else None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pick = only()
    info_path = OUT / "ammo.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    for name, kind, builder in parts.props():
        if pick and name not in pick:
            continue
        g, objs = gunbuild.build_one(builder)
        parts.finish(g, objs)
        gunbuild.export(objs, OUT / f"{name}.glb")
        mesh = [o for o in objs if o.type == "MESH"]
        e = {"kind": kind, "triangles": kit.triangles(mesh),
             "anchors": {k: [round(v, 5) for v in at] for k, at in g.anchors.items()}}
        xs = [o.matrix_world @ v.co for o in mesh for v in o.data.vertices]
        # Blender (x, y, z) -> game (x, z, -y)
        pts = [(p.x, p.z, -p.y) for p in xs]
        e["min"] = [round(min(p[i] for p in pts), 5) for i in range(3)]
        e["max"] = [round(max(p[i] for p in pts), 5) for i in range(3)]
        if kind == "silencer":
            gid = name[4:]
            e["gun"] = gid
            e["fits_at"] = [round(v, 5) for v in guninfo.anchors(gid)["muzzle"]]
        elif kind == "laser":
            e["gun"] = "p19"
            e["fits_at"] = list(parts.LASER_MOUNT)
        elif kind == "magazine":
            gid = name[4:]
            e.update(gun=gid, calibre=parts.MAG_CAL[gid], in_gun=g.in_gun)
        else:
            cal = name.split("_", 1)[1]
            c = parts.CALIBRES[cal]
            e.update(calibre=cal, game_ammo=c["label"], guns=c["guns"])
            if kind == "box":
                e["rounds"] = c["box"]
        info[name] = e
        print(f"prop {name}: {e['triangles']} triangles", flush=True)
    names = [n for n, _, _ in parts.props()]
    info = {n: info[n] for n in names if n in info}
    info_path.write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
