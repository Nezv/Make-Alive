"""The flashlight (S105), built with the guns' kit in the guns' style, in three colours: black, olive, orange.

    blender -b --factory-startup --python tools/P245_Lighting_WaveTwo/flashlight/build.py -- [--render] [--only olive] [--out assets/flashlight]

Axes and parts as in tools/P253_Weapons_WaveTwo/guns/kit.py (metres, x right, y up, z back, the beam pointing -z, the origin at the middle
of the hand). Each .glb holds `body` (the head, the barrel, the grips, the clip, the tail), `action` (the tail switch,
which clicks) and the lens in the body's `glass` slot; anchors are empties: muzzle (where the beam starts), grip (the
hand), support (the other hand), tail. `flashlight.json` beside them: the triangle counts and the beam's start.
With --render: pictures into renders/flashlight/<colour>_side.png and _34.png, the guns' studio light."""
import json
import math
import sys
import time
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
GUNS = HERE.parents[1] / "P253_Weapons_WaveTwo" / "guns"
sys.path.insert(0, str(GUNS))
import build as gun_build  # noqa: E402
import kit  # noqa: E402
import models  # noqa: E402
import render as gun_render  # noqa: E402
from kit import Gun, cyl, lathe, prism, rbox, ring_band  # noqa: E402
from models import B, GUNMETAL, M, P, R, RUBBER, lathe_r  # noqa: E402

ROOT = HERE.parents[2]

# the three bodies (linear colours): the polymer barrel and its grip rings take them
COLOURS = {
    "black": (0.026, 0.026, 0.029),
    "olive": (0.050, 0.060, 0.030),
    "orange": (0.62, 0.15, 0.016),
}
LENS = (0.42, 0.48, 0.52)
LED = (0.9, 0.86, 0.62)


def flashlight(name, tint):
    g = Gun(f"flashlight_{name}")

    # --- the head: a hollow cup, the reflector inside, a strike bezel with notches round the rim
    head = lathe_r([(-0.066, 0.0172), (-0.074, 0.0172), (-0.080, 0.0238, 0.002), (-0.097, 0.0249, 0.0015),
                    (-0.099, 0.0232, 0.0008),
                    (-0.099, 0.0209), (-0.094, 0.0204), (-0.082, 0.0096), (-0.0795, 0.0080), (-0.066, 0.0080)],
                   (0, 0, 0), "z", 32, closed=True, **M(tint=GUNMETAL, bev=0.0006))
    for i in range(8):
        head.cut(rbox((0.0046, 0.0052, 0.0042), (0, 0.0250, -0.0975), 0.0003).rot("Z", i * math.pi / 4))
    g.body(head)
    g.body(cyl(0.0209, -0.0980, -0.0952, (0, 0), "z", 32, slot="glass", tint=LENS, bev=0))   # the lens
    g.body(cyl(0.0064, -0.0806, -0.0794, (0, 0), "z", 16, **B(tint=LED, bev=0)))              # the emitter

    # --- the barrel: the coloured polymer tube, stippled, with five rubber rings
    g.body(lathe_r([(-0.067, 0.0138), (-0.066, 0.0156, 0.001), (-0.040, 0.0161), (0.060, 0.0161),
                    (0.078, 0.0152, 0.001), (0.079, 0.0138)], (0, 0, 0), "z", 32, **P(tint, tex="stipple", bev=0.0006)))
    for k in range(5):
        z = -0.046 + k * 0.0185
        g.body(ring_band(0.0160, z, z + 0.0105, thick=0.0007, **R(tint=RUBBER, bev=0.0003)))

    # --- the tail: a steel cap with a flat for standing it up, and the rubber switch
    g.body(lathe_r([(0.078, 0.0150), (0.0795, 0.0174, 0.001), (0.097, 0.0174, 0.003), (0.1005, 0.0148, 0.003),
                    (0.1005, 0.0)], (0, 0, 0), "z", 32, **M(tint=GUNMETAL, bev=0.0006)))
    g.action(lathe_r([(0.0990, 0.0), (0.0990, 0.0076), (0.1052, 0.0080, 0.002), (0.1068, 0.0050, 0.002),
                      (0.1068, 0.0)], (0, 0, 0), "z", 24, **R(tint=(0.03, 0.03, 0.034), bev=0.0004)))

    # --- the pocket clip: a spring strap standing off the barrel, hooked over at the head end
    g.body(prism([(0.066, 0.0150), (0.066, 0.0202, 0.002), (-0.011, 0.0202), (-0.0125, 0.0226, 0.0015),
                  (-0.0152, 0.0226), (-0.0152, 0.0192), (0.062, 0.0187), (0.062, 0.0150)],
                 -0.0040, 0.0040, **M(tint=(0.2, 0.2, 0.21), bev=0.0004)))

    g.anchor(muzzle=(0, 0, -0.0985), grip=(0, 0, 0.0), support=(0, 0, -0.055), tail=(0, 0, 0.1068))
    return g


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"only": None, "out": str(ROOT / "assets" / "flashlight"), "render": "--render" in a}
    for i, k in enumerate(a):
        if k == "--only":
            out["only"] = a[i + 1].split(",")
        elif k == "--out":
            out["out"] = a[i + 1]
    return out


def studio(objs):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.eevee.taa_render_samples = 64
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = True
    from mathutils import Vector
    gun_render.world()
    lo, hi = gun_render.bounds(objs)
    gun_render.backdrop(lo.z - 0.002)
    c = (lo + hi) / 2
    gun_render.light("key", "AREA", c + Vector((0.5, 0.9, 1.3)), 22, 0.5, c)
    gun_render.light("rim", "AREA", c + Vector((-0.6, -0.7, 0.6)), 18, 0.5, c)
    gun_render.light("fill", "AREA", c + Vector((1.0, -0.6, 0.2)), 6, 1.2, c).data.specular_factor = 0.0
    sun = gun_render.light("sun", "SUN", c + Vector((0, 0, 2)), 0.6, target=c + Vector((-0.25, 0.15, -1)))
    sun.data.angle = math.radians(4)


def main():
    a = args()
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    info_path = out / "flashlight.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    renders = ROOT / "renders" / "flashlight"
    for name, tint in COLOURS.items():
        if a["only"] and name not in a["only"]:
            continue
        t = time.time()
        g, objs = gun_build.build_one(lambda n=name, c=tint: flashlight(n, c))
        gun_build.export(objs, out / f"flashlight_{name}.glb")
        tris = {o.name: kit.triangles([o]) for o in objs if o.type == "MESH"}
        info[name] = {"triangles": tris, "total": sum(tris.values()), "muzzle": list(g.anchors["muzzle"])}
        print(f"flashlight {name}: {sum(tris.values())} triangles {tris} in {time.time() - t:.1f}s", flush=True)
        if a["render"]:
            renders.mkdir(parents=True, exist_ok=True)
            studio(objs)
            gun_render.shoot(objs, renders / f"{name}_side.png", 0.0, math.radians(4), 1280)
            gun_render.shoot(objs, renders / f"{name}_34.png", math.radians(38), math.radians(16), 1280)
            print(f"rendered {name}", flush=True)
    info = {k: info[k] for k in COLOURS if k in info}
    info_path.write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
