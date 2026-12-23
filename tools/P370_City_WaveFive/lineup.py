"""P370: every library building side by side by height, at one scale, in the game's colours (a Blender sheet).

    python tools/P370_City_WaveFive/lineup.py --out work/gated/P370/sheet_before.png [--ids lib_001,..] [--glb-dir D]
        [--library models/library/library.json] [--row 330] [--px 9] [--angle 28]

Plain Python: runs itself in Blender through tools/night/turn.py, then writes the labels with Pillow.
Rows are filled in order of height; every building is drawn at `--px` pixels a metre."""
import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "P340_BuildingLook_WaveOne"))
import preview as P  # noqa: E402  the runtime's palette rules


LOOKS = ROOT / "unreal/Source/MakeAlive/City/Generate/MACityFacade.h"
KINDS = {"brick": "Brick", "stone": "Stone", "render": "Render", "siding": "Siding", "corrugated": "Corrugated",
         "curtain": "Glass", "glass": "Glass"}


def looks():
    """The game's own table of facades: [(wall kind, wall, trim, roof, roughness)], read out of the C++."""
    row = re.compile(r'\{EWall::(\w+), TEXT\("(\w+)"\), TEXT\("(\w+)"\), TEXT\("(\w+)"\), ([\d.]+)f')
    return [(k, w, t, r, float(q)) for k, w, t, r, q in row.findall(LOOKS.read_text(encoding="utf-8"))]


def rows_of(items, width, gap):
    rows, cur, x = [], [], 0.0
    for it in items:
        w = it["w"] * 1.0 + it["d"] * 0.5 + gap
        if cur and x + w > width:
            rows.append(cur)
            cur, x = [], 0.0
        it["x"] = x + it["d"] * 0.25
        cur.append(it)
        x += w
    if cur:
        rows.append(cur)
    return rows


def in_blender(plan):
    import bpy
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "Standard"
    try:
        sc.eevee.taa_render_samples = 16
        sc.eevee.use_shadows = True
    except Exception:
        pass
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.62, 0.68, 0.76, 1.0)
    bg.inputs[1].default_value = 0.9
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.4
    sun.data.angle = math.radians(2.0)
    sun.rotation_euler = (math.radians(50), 0.0, math.radians(-38))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.clip_end = 2000.0
    sc.collection.objects.link(cam)
    sc.camera = cam
    mats = {}

    def mat(slot, v, low):
        role = P.role_of(slot)
        if (role, v, low) not in mats:
            base, rough, metal, _ = P.look_for(role, 0)
            _, wall, trim, roof, q = plan["looks"][v]
            if role in ("wall", "wall_alt", "trim"):
                base, rough = P.srgb_hex(trim if role == "trim" else wall), q
                base = tuple(c * 1.12 for c in base) if role == "wall_alt" else base
            elif role == "roof" and low:
                base = P.srgb_hex(roof)
            m = mats[(role, v, low)] = bpy.data.materials.new(f"{role}_{v}")
            m.use_nodes = True
            b = m.node_tree.nodes.get("Principled BSDF")
            b.inputs["Base Color"].default_value = (*base, 1.0)
            b.inputs["Roughness"].default_value = rough
            b.inputs["Metallic"].default_value = metal
        return mats[(role, v, low)]

    for n, row in enumerate(plan["rows"]):
        made = []
        top = 0.0
        for it in row:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=it["glb"])
            new = [o for o in bpy.data.objects if o not in before]
            v = it["variant"]
            for o in new:
                drop = o.type != "MESH" or "-colonly" in o.name or "_int_" in o.name or \
                    o.name.split(".")[0].endswith("_far") != plan["far"]
                if drop:
                    if o.type == "MESH":
                        bpy.data.objects.remove(o, do_unlink=True)
                    continue
                for s in o.material_slots:
                    if s.material:
                        s.material = mat(s.material.name.split(".")[0], v, it["floors"] <= 4)
                w = o.matrix_world.copy()
                o.parent = None
                w.translation = w.translation + Vector((it["x"] - it["x0"], 0.0, 0.0))
                o.matrix_world = w
                top = max(top, max((w @ Vector(c)).z for c in o.bound_box))
                made.append(o)
            for o in [o for o in bpy.data.objects if o not in before and o.type != "MESH"]:
                bpy.data.objects.remove(o, do_unlink=True)
        W, H = plan["width"], top + 3.0
        a = math.radians(plan["tilt"])
        sc.render.resolution_x = int(W * plan["px"])
        sc.render.resolution_y = int((H + 6) * plan["px"])
        cam.data.ortho_scale = max(W, H + 6)
        cam.rotation_euler = (math.radians(90) - a, 0.0, 0.0)
        mid = Vector((W / 2, 0.0, (H - 6) / 2))
        cam.location = mid + Vector((0.0, -math.cos(a), math.sin(a))) * 600
        sc.render.filepath = plan["tiles"][n]
        bpy.ops.render.render(write_still=True)
        for o in made:
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.ops.outliner.orphans_purge(do_recursive=True)
        mats.clear()
        print(f"ROW {n} {[it['id'] for it in row]} top {top:.1f}", flush=True)


def main():
    if "--plan" in sys.argv:
        in_blender(json.loads(Path(sys.argv[sys.argv.index("--plan") + 1]).read_text()))
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids")
    ap.add_argument("--library", default=str(ROOT / "models/library/library.json"))
    ap.add_argument("--glb-dir", default=str(ROOT / "models/library"))
    ap.add_argument("--row", type=float, default=330.0)
    ap.add_argument("--px", type=float, default=7.0)
    ap.add_argument("--tilt", type=float, default=9.0)
    ap.add_argument("--gap", type=float, default=5.0)
    ap.add_argument("--far", action="store_true", help="draw the far meshes instead")
    ap.add_argument("--title", default="")
    a = ap.parse_args()
    doc = json.loads(Path(a.library).read_text(encoding="utf-8"))
    want = set(a.ids.split(",")) if a.ids else None
    table = looks()
    of_kind = {k: [n for n, q in enumerate(table) if q[0] == k] for k in {q[0] for q in table}}
    items = []
    for e in doc["entries"]:
        glb = Path(a.glb_dir) / f"{e['id']}.glb"
        if (want and e["id"] not in want) or not glb.is_file():
            continue
        xs = [p[0] for p in e["spec"]["footprint"]]
        h = 2166136261
        for c in e["id"].encode():
            h = ((h ^ c) * 16777619) & 0xFFFFFFFF
        mine = of_kind[KINDS.get(e["wall"], "Concrete")]
        items.append({"id": e["id"], "glb": str(glb), "w": max(e["lot"][0], e["footprint"][0]), "d": 0.0, "x0": 0.0,
                      "h": e["height"], "floors": e["floors"], "variant": mine[P._mix(h) % len(mine)],
                      "name": e.get("name") or e.get("program") or f"{e['style']} {e['use']}"})
    items.sort(key=lambda i: (i["h"], i["id"]))
    rows = rows_of(items, a.row, a.gap)
    out = Path(a.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    tiles = [str(out.with_name(f"{out.stem}_row{n}.png")) for n in range(len(rows))]
    plan = out.with_suffix(".plan.json")
    plan.write_text(json.dumps({"rows": rows, "tiles": tiles, "width": a.row, "px": a.px, "tilt": a.tilt,
                                "looks": table, "far": a.far}))
    sys.path.insert(0, str(ROOT / "tools"))
    from exe_paths import blender
    r = subprocess.run([sys.executable, str(ROOT / "tools/night/turn.py"), "--", str(blender()), "-b", "--factory-startup",
                        "--python-exit-code", "1", "--python", str(Path(__file__).resolve()), "--", "--plan", str(plan)],
                       capture_output=True, text=True)
    print("\n".join(l for l in r.stdout.splitlines() if l.startswith(("ROW", "Trace", "Error", "  File"))))
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit(1)
    from PIL import Image, ImageDraw, ImageFont
    ims = [Image.open(t).convert("RGB") for t in tiles]
    lab = 46
    sheet = Image.new("RGB", (ims[0].width, sum(i.height + lab for i in ims) + 50), (22, 24, 27))
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype("segoeui.ttf", 17)
    d.text((12, 8), a.title or f"{len(items)} buildings by height", fill=(240, 240, 240), font=ImageFont.truetype("segoeui.ttf", 28))
    y = 50
    for im, row in zip(ims, rows):
        sheet.paste(im, (0, y))
        y += im.height
        for it in row:
            x = int(it["x"] * a.px)
            d.text((x, y + 2), f"{it['floors']} fl  {it['id'].replace('lib_', '')}", fill=(235, 235, 235), font=f)
            d.text((x, y + 21), it["name"][: max(8, int(it["w"] * a.px / 8))], fill=(165, 170, 175), font=ImageFont.truetype("segoeui.ttf", 14))
        y += lab
    sheet.save(out)
    for t in tiles:
        Path(t).unlink()
    plan.unlink()
    print("SHEET", out, sheet.size)


if __name__ == "__main__":
    main()
