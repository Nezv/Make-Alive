"""P340: game-look previews of library building glbs (models/library/lib_*.glb).

Runs in plain Python; re-execs itself inside Blender 5.3 (no fixed slot: previews are short).
The glb is rendered with the same slot -> role -> palette rules the runtime city uses
(unreal/Source/MakeAlive/City/Runtime/MACityStreetFurniture.cpp: Palettes / LookFor / SfRoleOf),
so the picture shows roughly what the game shows after tools\\unreal.ps1 -CityLib.

    python tools/P340_BuildingLook_WaveOne/preview.py --ids lib_001,lib_010 --tag before --sheet

Writes work/gated/P340/<tag>/<id>_<view>.png and <id>.png tiles, then <sheet>.png.
"""
import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "work" / "gated" / "P340"
TAG_DEFAULT = "preview"

# ---------------------------------------------------------------- the runtime's facade rules (kept in sync by hand)
PALETTES = [
    ("46494b", 0.88, 0.80), ("525557", 0.82, 0.55), ("5a5d5c", 0.91, 0.95),
    ("4a3b36", 0.88, 0.90), ("584942", 0.84, 0.65),
    ("444946", 0.90, 0.75), ("4b514d", 0.85, 1.00),
]
GLASS_TINTS = ["0d1216", "11171a", "151c20"]


def srgb_hex(h):
    return tuple((int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))


def _mix(h):
    x = h & 0xFFFFFFFF
    x ^= x >> 16
    x = (x * 0x7FEB352D) & 0xFFFFFFFF
    x ^= x >> 15
    x = (x * 0x846CA68B) & 0xFFFFFFFF
    x ^= x >> 16
    return x


def variant_of(bid, forced=None):
    if forced is not None:
        return forced % len(PALETTES)
    h = 2166136261
    for c in bid.encode():
        h = ((h ^ c) * 16777619) & 0xFFFFFFFF
    return _mix(h) % len(PALETTES)


def role_of(slot):
    s = slot.lower()
    if "glass" in s or "pane" in s:
        return "glass"
    if "trim" in s:
        return "trim"
    if "roof" in s:
        return "roof"
    if "metal" in s or "frame" in s:
        return "metal"
    if any(k in s for k in ("ground", "floor", "plinth", "pad", "slab", "step", "foundation", "podium",
                            "paving", "pavement")) or ("base" in s and "wall" not in s):
        return "ground"
    if "wall_alt" in s:
        return "wall_alt"
    return "wall"


def look_for(role, v):
    hexc, rough, grime = PALETTES[v]
    wall = srgb_hex(hexc)
    scale = lambda k: tuple(min(1.0, c * k) for c in wall)
    if role == "wall":
        return wall, rough, 0.0, grime
    if role == "wall_alt":
        return scale(1.12), max(0.78, rough - 0.03), 0.0, grime
    if role == "trim":
        return scale(0.55), min(0.92, rough + 0.04), 0.0, min(1.0, grime + 0.2)
    if role == "roof":
        return srgb_hex("383b3c"), 0.90, 0.0, 0.4
    if role == "metal":
        return srgb_hex("1b1d1f"), 0.50, 0.6, 0.5
    if role == "ground":
        return srgb_hex("454849"), 0.92, 0.0, 0.95
    return srgb_hex(GLASS_TINTS[v % 3]), 0.12 + 0.03 * (v % 3), 0.15, 0.55 + 0.08 * (v % 4)


# ---------------------------------------------------------------- blender side
def render_in_blender(args):
    import bpy
    from mathutils import Vector

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    libdir = ROOT / "models" / "library"

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = args.width
    sc.render.resolution_y = args.height
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "Standard"
    ee = sc.eevee
    for k, v in (("taa_render_samples", 32), ("use_shadows", True), ("use_raytracing", True),
                 ("ray_tracing_method", "SCREEN"), ("use_fast_gi", True),
                 ("fast_gi_method", "GLOBAL_ILLUMINATION"), ("fast_gi_resolution", "2"),
                 ("fast_gi_ray_count", 3), ("fast_gi_step_count", 12), ("fast_gi_quality", 0.5),
                 ("shadow_ray_count", 2), ("shadow_step_count", 8), ("shadow_pool_size", "1024")):
        try:
            setattr(ee, k, v)
        except Exception:
            pass

    # world + sun
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.55, 0.63, 0.74, 1.0)
    bg.inputs[1].default_value = 0.85
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 3.6
    sun_data.angle = math.radians(2.0)
    sun_data.color = (1.0, 0.96, 0.88)
    sun = bpy.data.objects.new("sun", sun_data)
    sc.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(52), 0.0, math.radians(-35))

    # ground
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, -0.302))
    ground = bpy.context.object
    gm = bpy.data.materials.new("preview_ground")
    gm.use_nodes = True
    gb = gm.node_tree.nodes.get("Principled BSDF")
    gb.inputs["Base Color"].default_value = (*srgb_hex("6a6c68"), 1.0)
    gb.inputs["Roughness"].default_value = 0.95
    ground.data.materials.append(gm)

    # camera
    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam_data.clip_start = 0.2
    cam_data.clip_end = 1000.0

    def role_mat(role, v, cached):
        key = (role, v)
        if key in cached:
            return cached[key]
        base, rough, metal, grime = look_for(role, v)
        m = bpy.data.materials.new(f"R_{role}_{v}")
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        # world-space breakup + grime band, a rough stand-in for M_Building's HLSL
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        n1 = nt.nodes.new("ShaderNodeTexNoise")
        n1.inputs["Scale"].default_value = 0.35
        n1.inputs["Detail"].default_value = 3.0
        n1.inputs["Roughness"].default_value = 0.6
        nt.links.new(geo.outputs["Position"], n1.inputs["Vector"])
        n2 = nt.nodes.new("ShaderNodeTexNoise")
        n2.inputs["Scale"].default_value = 1.9
        n2.inputs["Detail"].default_value = 2.0
        nt.links.new(geo.outputs["Position"], n2.inputs["Vector"])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY_ADD"
        nt.links.new(n1.outputs["Fac"], mul.inputs[0])
        mul.inputs[1].default_value = 0.55
        mul.inputs[2].default_value = 0.68
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "MULTIPLY_ADD"
        nt.links.new(n2.outputs["Fac"], add.inputs[0])
        add.inputs[1].default_value = 0.16
        nt.links.new(mul.outputs[0], add.inputs[2])
        # vertical grime: darker toward the foot of the building
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Position"], sep.inputs[0])
        low = nt.nodes.new("ShaderNodeMapRange")
        low.inputs["From Min"].default_value = 0.0
        low.inputs["From Max"].default_value = 5.5
        low.inputs["To Min"].default_value = 1.0 - 0.42 * grime
        low.inputs["To Max"].default_value = 1.0
        nt.links.new(sep.outputs["Z"], low.inputs["Value"])
        k = nt.nodes.new("ShaderNodeMath")
        k.operation = "MULTIPLY"
        nt.links.new(add.outputs[0], k.inputs[0])
        nt.links.new(low.outputs[0], k.inputs[1])
        col = nt.nodes.new("ShaderNodeVectorMath")
        col.operation = "SCALE"
        col.inputs[0].default_value = (base[0], base[1], base[2])
        nt.links.new(k.outputs[0], col.inputs["Scale"])
        nt.links.new(col.outputs["Vector"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        cached[key] = m
        return m

    def clear():
        for o in list(bpy.data.objects):
            if o.name.startswith("lib_"):
                bpy.data.objects.remove(o, do_unlink=True)
        for m in list(bpy.data.materials):
            if m.name.startswith("R_") or m.name in {s for s in SLOT_NAMES}:
                bpy.data.materials.remove(m)

    manifest = {"ids": args.ids, "out": str(out), "views": args.views, "tiles": []}
    for bid in args.ids:
        clear()
        glb = Path(args.glb_dir) / f"{bid}.glb" if args.glb_dir else libdir / f"{bid}.glb"
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        objs = [o for o in bpy.data.objects if o not in before]
        keep = []
        for o in objs:
            if "-colonly" in o.name or "_collision" in o.name or o.type != "MESH":
                if o.type == "MESH":
                    o.hide_render = True
                continue
            keep.append(o)
        # map imported materials to the runtime roles
        v = variant_of(bid, args.variant)
        cached = {}
        renamed = {}
        for o in keep:
            for slot in o.material_slots:
                m = slot.material
                if m is None:
                    continue
                slot_name = m.name
                if slot_name not in renamed:
                    role = role_of(slot_name)
                    rm = role_mat(role, v, cached)
                    renamed[slot_name] = rm
                slot.material = renamed[slot_name]
        # bounds
        pts = []
        for o in keep:
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                pts.append(w)
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
        W, D, H = hi.x - lo.x, hi.y - lo.y, hi.z - lo.z
        centre = Vector((cx, cy, lo.z + H * 0.48))
        span = max(W, D, H)
        files = {}
        for view in args.views:
            if view == "street":
                cam_data.lens = 28.0
                cam.location = (lo.x - 3.2, lo.y - max(7.0, D * 0.85), lo.z + 1.75)
                target = Vector((cx, cy, lo.z + min(H * 0.42, 9.0)))
            elif view == "hero":
                cam_data.lens = 48.0
                az, el = math.radians(38), math.radians(16)
                dist = span * 1.65 + 6.0
                cam.location = (cx - dist * math.sin(az) * math.cos(el), cy - dist * math.cos(az) * math.cos(el),
                                lo.z + H * 0.42 + dist * math.sin(el))
                target = centre
            elif view == "aerial":
                cam_data.lens = 42.0
                az, el = math.radians(40), math.radians(32)
                dist = span * 1.55 + 8.0
                cam.location = (cx - dist * math.sin(az) * math.cos(el), cy - dist * math.cos(az) * math.cos(el),
                                lo.z + H * 0.4 + dist * math.sin(el))
                target = centre
            else:
                raise SystemExit(f"unknown view {view}")
            d = target - cam.location
            cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
            f = out / f"{bid}_{view}.png"
            sc.render.filepath = str(f)
            bpy.ops.render.render(write_still=True)
            files[view] = str(f)
        manifest["tiles"].append({"id": bid, "variant": v, "files": files})
        print(f"PREVIEW {bid} variant {v} -> {list(files.values())}", flush=True)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")


SLOT_NAMES = set()


def compose(args):
    from PIL import Image, ImageDraw, ImageFont

    out = Path(args.out)
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    views = man["views"]

    def font(size):
        for name in ("segoeui.ttf", "arial.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                pass
        return ImageFont.load_default()

    for t in man["tiles"]:
        imgs = [Image.open(t["files"][v]).convert("RGB") for v in views]
        tw = imgs[0].width
        th = sum(i.height for i in imgs) + 34
        tile = Image.new("RGB", (tw, 34 + sum(i.height for i in imgs)), (16, 18, 20))
        d = ImageDraw.Draw(tile)
        d.text((10, 6), f"{t['id']}   palette {t['variant']}", fill=(235, 235, 235), font=font(20))
        y = 34
        for im in imgs:
            tile.paste(im, (0, y))
            y += im.height
        tile.save(out / f"{t['id']}.png")

    # sheet per view
    for v in views:
        tiles = []
        for t in man["tiles"]:
            im = Image.open(t["files"][v]).convert("RGB")
            tiles.append((im, t["id"]))
        if not tiles:
            continue
        cols = min(len(tiles), args.cols)
        rows = (len(tiles) + cols - 1) // cols
        tw, th = tiles[0][0].size
        head = 40
        sheet = Image.new("RGB", (cols * tw, rows * (th + head)), (14, 16, 18))
        d = ImageDraw.Draw(sheet)
        for i, (im, bid) in enumerate(tiles):
            x, y = (i % cols) * tw, (i // cols) * (th + head)
            d.text((x + 10, y + 8), f"{bid}  ({args.tag})", fill=(235, 235, 235), font=font(22))
            sheet.paste(im, (x, y + head))
        if args.scale != 1.0:
            sheet = sheet.resize((round(sheet.width * args.scale), round(sheet.height * args.scale)),
                                 Image.LANCZOS)
        sheet.save(out / f"sheet_{v}.png")
        print(f"SHEET {out / f'sheet_{v}.png'} ({len(tiles)} tiles)")
    if args.compose_only:
        return
    # all views per building sheet (2 per tile)
    full = []
    for t in man["tiles"]:
        full.append((Image.open(out / f"{t['id']}.png").convert("RGB"), t["id"]))
    if full:
        cols = min(len(full), args.cols)
        rows = (len(full) + cols - 1) // cols
        tw, th = full[0][0].size
        sh = Image.new("RGB", (cols * tw, rows * th), (10, 12, 14))
        for i, (im, bid) in enumerate(full):
            sh.paste(im, ((i % cols) * tw, (i // cols) * th))
        if args.scale != 1.0:
            sh = sh.resize((round(sh.width * args.scale), round(sh.height * args.scale)), Image.LANCZOS)
        sh.save(out / "sheet.png")
        print(f"SHEET {out / 'sheet.png'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="")
    ap.add_argument("--tag", default=TAG_DEFAULT)
    ap.add_argument("--out", default="")
    ap.add_argument("--views", default="street,hero")
    ap.add_argument("--variant", type=int, default=None)
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--height", type=int, default=640)
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--glb-dir", default="")
    ap.add_argument("--compose-only", action="store_true")
    ap.add_argument("--blender", action="store_true")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
    # collect ids from models/library if none given
    if not a.ids:
        a.ids = ",".join(sorted(p.stem for p in (ROOT / "models" / "library").glob("lib_*.glb")))
    a.ids = [x.strip() for x in a.ids.split(",") if x.strip()]
    if not a.out:
        a.out = str(OUT / a.tag)
    a.views = [x.strip() for x in a.views.split(",") if x.strip()]
    if a.blender:
        render_in_blender(a)
        return
    if not a.compose_only:
        # run inside Blender (no fixed slot: these previews are seconds)
        sys.path.insert(0, str(ROOT / "tools"))
        import exe_paths
        cmd = [exe_paths.blender(), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
               str(Path(__file__).resolve()), "--", "--blender", "--ids", ",".join(a.ids), "--out", a.out,
               "--views", ",".join(a.views), "--width", str(a.width), "--height", str(a.height)]
        if a.variant is not None:
            cmd += ["--variant", str(a.variant)]
        if a.glb_dir:
            cmd += ["--glb-dir", a.glb_dir]
        sys.stdout.flush()
        r = subprocess.run(cmd)
        if r.returncode != 0:
            sys.exit(r.returncode)
    compose(a)


if __name__ == "__main__":
    main()
