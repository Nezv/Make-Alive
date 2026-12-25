"""A top-down picture of the city the game makes for a seed. The C++ generator (the only one) writes the layout; this
only draws it, so what is here is what the game builds.

    python tools/P242_City_WaveFour/preview.py --seeds 7            one city (also a range: 1-6); needs the C++ compiled
    python tools/P242_City_WaveFour/preview.py --json city_7.json   draw a layout already written

Writes city_plan_seed<N>.png to work/gated/city_preview/: water and piers, farm plots, the forest by species, the
roads by tier, the military walls, the buildings by size with their floors, civic and military labels, street doors
(red), lamps (amber), the spawn (green), a compass, a scale bar and a legend. North (-Z) is at the top.
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402

PX = 2.0  # pixels per metre
SIZE_FILL = {1: (232, 214, 170), 2: (214, 180, 132), 3: (190, 140, 96), 4: (150, 104, 76), 5: (96, 108, 150)}
TIER_STYLE = {  # asphalt colour, curb colour
    1: ((52, 54, 60), (196, 194, 188)),
    2: ((74, 76, 84), (204, 202, 196)),
    3: ((96, 98, 106), (210, 208, 202)),
    4: ((120, 122, 128), (214, 212, 206)),
    5: ((160, 140, 104), (196, 184, 156)),
}
SPECIES_FILL = {"spruce_tall": (58, 96, 70), "pine_tall": (78, 112, 72), "fir_dense": (46, 82, 62),
                "oak_broad": (112, 140, 76), "birch_slender": (150, 170, 104), "pine_sapling": (124, 150, 96)}
BG = (238, 230, 204)
WATER = (104, 146, 132)
FARM = {"crop": (196, 210, 150), "pasture": (176, 200, 140)}


def font(size, bold=False):
    names = ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw(js: dict, out: Path) -> Path:
    base = js["surfaces"]["base"]
    x0, z0 = base["min"]
    x1, z1 = base["max"]
    top, left, legend_w = 70, 20, 440
    W = int((x1 - x0) * PX) + left * 2 + legend_w
    H = int((z1 - z0) * PX) + top + 30
    img = Image.new("RGB", (W, H), (250, 248, 242))
    d = ImageDraw.Draw(img)

    def P(x, z):
        return (left + (x - x0) * PX, top + (z - z0) * PX)

    def poly(pts, **kw):
        d.polygon([P(p[0], p[1]) for p in pts], **kw)

    f_s, f_m, f_b, f_t = font(12), font(15), font(18, True), font(24, True)
    poly([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], fill=BG)
    surf = js["surfaces"]
    # farm plots, hatched
    for f in surf["farms"]:
        pts = f["polygon"]
        # parcels in two or three greens, as a patchwork (Barkhead): the shade follows where the parcel lies
        tone = (round(pts[0][0]) * 31 + round(pts[0][1]) * 17) % 3 * 7 - 7
        base = FARM.get(f["kind"], next(iter(FARM.values())))
        poly(pts, fill=(base[0] + tone, base[1] + tone // 2, base[2] + tone), outline=(124, 146, 88))
        angle = math.radians(f.get("row_angle_deg", -45.0))
        dx, dz = math.cos(angle), math.sin(angle)
        across = [z * dx - x * dz for x, z in pts]
        step = 6.0 if f["kind"] == "crop" else 11.0
        c = min(across) + step / 2
        while c < max(across):
            hits = []
            for i, (ax, az) in enumerate(pts):
                j = (i + 1) % len(pts)
                if (across[i] <= c) != (across[j] <= c):
                    t = (c - across[i]) / (across[j] - across[i])
                    bx, bz = pts[j]
                    hits.append((ax + (bx - ax) * t, az + (bz - az) * t))
            hits.sort(key=lambda p: p[0] * dx + p[1] * dz)
            for start, end in zip(hits[::2], hits[1::2]):
                d.line([P(*start), P(*end)], fill=(150, 170, 110), width=1)
            c += step
    # the bay, seawalls, piers
    if "waters" in surf:
        # sea and lakes rounded between their 50 m cells, as the game cuts the shore (MACityWater)
        cells = Image.new("L", (max(1, round((x1 - x0) / 50)), max(1, round((z1 - z0) / 50))), 0)
        mark = ImageDraw.Draw(cells)
        for water in surf["waters"]:
            if water["kind"] == "river" and surf.get("rivers"):
                continue
            for ring in water["polygons"]:
                xs, zs = [p[0] for p in ring], [p[1] for p in ring]
                mark.rectangle([round((min(xs) - x0) / 50), round((min(zs) - z0) / 50),
                                round((max(xs) - x0) / 50) - 1, round((max(zs) - z0) / 50) - 1], fill=255)
        corner, far = P(x0, z0), P(x1, z1)
        size = (round(far[0] - corner[0]), round(far[1] - corner[1]))
        shore = cells.resize(size, Image.BILINEAR).point(lambda v: 255 if v > 127 else 0)
        img.paste(WATER, (round(corner[0]), round(corner[1])), shore)
        for river in surf.get("rivers", []):
            pts = river["points"]
            for a, b in zip(pts, pts[1:]):
                wpx = max(1, int(round((a[2] + b[2]) / 2 * PX)))
                d.line([P(a[0], a[1]), P(b[0], b[1])], fill=WATER, width=wpx)
                px, pz = P(b[0], b[1])
                d.ellipse([px - wpx / 2, pz - wpx / 2, px + wpx / 2, pz + wpx / 2], fill=WATER)
    else:
        poly(surf["water"]["polygon"], fill=WATER)
    for sw in surf["seawalls"]:
        d.line([P(*sw["a"]), P(*sw["b"])], fill=(90, 86, 80), width=4)
    # forest
    for t in js["forest"]:
        x, _, z = t["at"]
        r = {"spruce_tall": 3.9, "pine_tall": 3.4, "fir_dense": 3.6, "oak_broad": 4.6, "birch_slender": 2.6,
             "pine_sapling": 1.6}.get(t["species"], 1.4 if "sapling" in t["species"] else 3.6) * t["scale"] * PX * 0.8
        cx, cz = P(x, z)
        d.ellipse([cx - r, cz - r, cx + r, cz + r], fill=SPECIES_FILL.get(t["species"], (78, 112, 74)))
    # plazas
    for pl in surf["plazas"]:
        col = {"town_square": (206, 196, 177), "greensward": (170, 200, 140), "school_yard": (210, 206, 190), "military_pad": (200, 196, 176)}[pl["kind"]]
        poly(pl["polygon"], fill=col, outline=(120, 120, 110))
    # roads: curbs first, then asphalt, joints rounded
    roads = sorted(surf["roads"], key=lambda r: -r["tier"])
    for layer in (1, 0):
        for r in roads:
            a, b = P(*r["a"]), P(*r["b"])
            w = r["road_w"] + (2 * r["curb_w"] if layer else 0)
            col = TIER_STYLE[r["tier"]][layer and 1 or 0]
            if r["kind"] == "dirt":
                col = (176, 152, 110) if not layer else (206, 194, 160)
            wpx = max(1, int(round(w * PX)))
            d.line([a, b], fill=col, width=wpx)
            for p in (a, b):
                h = wpx / 2
                d.ellipse([p[0] - h, p[1] - h, p[0] + h, p[1] + h], fill=col)
    for r in surf["roads"]:
        if r.get("bridge"):
            d.line([P(*r["a"]), P(*r["b"])], fill=(200, 60, 200), width=max(3, int(round(r["road_w"] * PX))))
    for r in surf["roads"]:
        if r["tier"] == 1:
            d.line([P(*r["a"]), P(*r["b"])], fill=(226, 220, 180), width=1)
    for pr in surf["piers"]:
        poly(pr["polygon"], fill=(150, 120, 86), outline=(80, 60, 40))
    # military walls and gate
    for w in surf["military_walls"]:
        d.line([P(*w["a"]), P(*w["b"])], fill=(120, 30, 30), width=5)
    if surf["military_walls"]:
        g = surf["military_gate"]
        gx, gz = P(*g["at"])
        d.text((gx - 44, gz - 22), "gate", fill=(120, 30, 30), font=f_s)
    # wave 3 parcels: dashed outlines
    for p in js["wave3_lots"]:
        pts = p["polygon"] + [p["polygon"][0]]
        for a, b in zip(pts, pts[1:]):
            pa, pb = P(*a), P(*b)
            L = math.dist(pa, pb)
            n = max(1, int(L / 6))
            for k in range(0, n, 2):
                t0, t1 = k / n, min(1.0, (k + 1) / n)
                d.line([(pa[0] + (pb[0] - pa[0]) * t0, pa[1] + (pb[1] - pa[1]) * t0),
                        (pa[0] + (pb[0] - pa[0]) * t1, pa[1] + (pb[1] - pa[1]) * t1)], fill=(150, 140, 120), width=1)
    # wave 2 buildings
    for b in js["buildings"]:
        poly(b["lot"], outline=(150, 150, 150))
        poly(b["footprint"], fill=SIZE_FILL[b["size"]], outline=(50, 40, 30))
        poly(b["core"], fill=(110, 100, 92))
        for dr in b["doors"]:
            x, _, z = dr["at"]
            n = dr["normal"]
            col = (220, 30, 20) if dr["front"] else (220, 120, 110)
            d.line([P(x, z), P(x + n[0] * 5.0, z + n[1] * 5.0)], fill=col, width=3)
            tip = P(x + n[0] * 5.0, z + n[1] * 5.0)
            d.ellipse([tip[0] - 2.5, tip[1] - 2.5, tip[0] + 2.5, tip[1] + 2.5], fill=col)
        cx = sum(p[0] for p in b["footprint"]) / len(b["footprint"])
        cz = sum(p[1] for p in b["footprint"]) / len(b["footprint"])
        px, pz = P(cx, cz)
        s = str(b["floors"])
        d.text((px - d.textlength(s, font=f_s) / 2, pz - 7), s, fill=(255, 255, 255) if b["size"] >= 4 else (20, 20, 20), font=f_s)
    # lamps
    for l in js["lamps"]:
        lx, lz = P(l["at"][0], l["at"][2])
        d.ellipse([lx - 4, lz - 4, lx + 4, lz + 4], fill=(255, 176, 20), outline=(120, 70, 0))
    # labels: civic and military, then the districts and roads
    for b in js["buildings"]:
        if "provision" not in b:
            continue
        lab = b["provision"]["label"]
        if b["provision"]["role"] in ("military",) and lab != "MILITARY HQ":
            continue
        cx = sum(p[0] for p in b["footprint"]) / len(b["footprint"])
        cz = sum(p[1] for p in b["footprint"]) / len(b["footprint"])
        px, pz = P(cx, cz)
        w = d.textlength(lab, font=f_b)
        d.rectangle([px - w / 2 - 3, pz - 34, px + w / 2 + 3, pz - 13], fill=(255, 255, 255), outline=(60, 60, 60))
        d.text((px - w / 2, pz - 33), lab, fill=(150, 20, 20), font=f_b)
    mil = [b for b in js["buildings"] if b.get("provision", {}).get("role") == "military"]
    if mil:
        cx = sum(b["placed"]["origin"][0] for b in mil) / len(mil)
        cz = min(b["placed"]["origin"][2] for b in mil) - 50
        px, pz = P(cx, cz)
        s = "MILITARY OUTPOST"
        w = d.textlength(s, font=f_t)
        d.text((px - w / 2, pz), s, fill=(120, 30, 30), font=f_t)
    # spawn
    sx, _, sz = js["spawn"]["at"]
    px, pz = P(sx, sz)
    d.ellipse([px - 9, pz - 9, px + 9, pz + 9], fill=(30, 170, 60), outline=(255, 255, 255), width=2)
    d.text((px + 12, pz - 9), "spawn", fill=(20, 120, 40), font=f_b)
    # compass and scale bar
    cx, cz = left + (x1 - x0) * PX - 80, top + 80
    d.ellipse([cx - 50, cz - 50, cx + 50, cz + 50], outline=(40, 40, 40), width=2)
    d.polygon([(cx, cz - 46), (cx - 10, cz), (cx + 10, cz)], fill=(40, 40, 40))
    d.polygon([(cx, cz + 46), (cx - 10, cz), (cx + 10, cz)], outline=(40, 40, 40))
    d.text((cx - 6, cz - 72), "N", fill=(20, 20, 20), font=f_b)
    bx, bz = left + 30, top + (z1 - z0) * PX - 40
    d.rectangle([bx, bz, bx + 100 * PX, bz + 8], fill=(30, 30, 30))
    d.rectangle([bx + 100 * PX, bz, bx + 250 * PX, bz + 8], fill=(250, 250, 250), outline=(30, 30, 30))
    for m, lab in ((0, "0"), (100, "100"), (250, "250 m")):
        d.text((bx + m * PX - 4, bz - 20), lab, fill=(20, 20, 20), font=f_m)
    # title
    bs = js["buildings"]
    d.text((left, 18), f"{js.get('name', 'city')}, seed {js['seed']}: {len(bs)} buildings from {len(js['archetypes'])} archetypes, "
                       f"{len(js['wave3_lots'])} parcels, {len(surf['farms'])} farm plots, {len(js['forest'])} trees "
                       f"(S132, top down, north up, {js['scale_m_per_px']} m a map pixel)", fill=(20, 20, 20), font=f_t)
    # legend
    lx, ly = W - legend_w + 10, top
    d.text((lx, ly), "Building footprint by size (floors written)", fill=(20, 20, 20), font=f_b)
    ly += 28
    names = {1: "1: houses, farmsteads (1-2 fl)", 2: "2: shops, workshops (3 fl)", 3: "3: walk-ups, civic (4-5 fl)",
             4: "4: slabs (6-8 fl)", 5: "5: towers (9-10 fl)"}
    for n, col in SIZE_FILL.items():
        cnt = sum(1 for b in bs if b["size"] == n)
        d.rectangle([lx, ly, lx + 30, ly + 16], fill=col, outline=(50, 40, 30))
        d.text((lx + 40, ly), f"size {names[n]}  x{cnt}", fill=(20, 20, 20), font=f_m)
        ly += 22
    ly += 10
    d.text((lx, ly), "Roads", fill=(20, 20, 20), font=f_b)
    ly += 26
    tiers = {1: "tier 1: 10 m + 3.5 m curbs (spine, harbour)", 2: "tier 2: 8 m (rings, arterials, highways)",
             3: "tier 3: 6 m + 2 m (district streets)", 4: "tier 4: 5 m + 1.5 m (border lanes)",
             5: "tier 5: 4 m track (farms, military, piers)"}
    for t, lab in tiers.items():
        asph, curb = TIER_STYLE[t]
        d.rectangle([lx, ly + 2, lx + 30, ly + 14], fill=curb)
        d.rectangle([lx, ly + 5, lx + 30, ly + 11], fill=asph if t < 5 else (176, 152, 110))
        d.text((lx + 40, ly), lab, fill=(20, 20, 20), font=f_m)
        ly += 22
    ly += 10
    d.text((lx, ly), "Surfaces and marks", fill=(20, 20, 20), font=f_b)
    ly += 26
    for col, lab, kind in ((WATER, "Water", "box"), ((90, 86, 80), "seawall", "line"),
                           ((150, 120, 86), "pier", "box"), (FARM["crop"], "farm plot: crop", "box"),
                           ((200, 60, 200), "street bridge", "line"),
                           (FARM["pasture"], "farm plot: pasture", "box"), ((170, 200, 140), "Greensward", "box"),
                           ((210, 206, 190), "school yard", "box"), ((200, 196, 176), "military pad", "box"),
                           ((120, 30, 30), "military wall", "line"), ((150, 140, 120), "parcel (dashed)", "line"),
                           ((150, 150, 150), "lot line", "line"), ((110, 100, 92), "stair core", "box"),
                           ((220, 30, 20), "front street door, way out", "line"),
                           ((220, 120, 110), "other street door", "line"),
                           ((255, 176, 20), "street lamp", "dot"), ((30, 170, 60), "spawn", "dot")):
        if kind == "box":
            d.rectangle([lx, ly, lx + 30, ly + 16], fill=col)
        elif kind == "line":
            d.line([(lx, ly + 8), (lx + 30, ly + 8)], fill=col, width=4)
        else:
            d.ellipse([lx + 9, ly + 2, lx + 21, ly + 14], fill=col)
        d.text((lx + 40, ly), lab, fill=(20, 20, 20), font=f_m)
        ly += 22
    ly += 10
    d.text((lx, ly), "Forest by species", fill=(20, 20, 20), font=f_b)
    ly += 26
    for sp, col in SPECIES_FILL.items():
        cnt = sum(1 for t in js["forest"] if t["species"] == sp)
        d.ellipse([lx + 7, ly, lx + 23, ly + 16], fill=col)
        d.text((lx + 40, ly), f"{sp}  x{cnt}", fill=(20, 20, 20), font=f_m)
        ly += 22
    ly += 10
    d.text((lx, ly), "Provisions", fill=(20, 20, 20), font=f_b)
    ly += 26
    for b in bs:
        if "provision" in b:
            pr = b["provision"]
            d.text((lx, ly), f"{pr['label']:<14} s{b['size']} {b['floors']} fl  {b['district']}", fill=(40, 40, 40), font=f_s)
            ly += 16
    ly += 10
    zones = {}
    for b in bs:
        zones.setdefault(b["zone"], []).append(b["height"])
    d.text((lx, ly), "Mean height by ring", fill=(20, 20, 20), font=f_b)
    ly += 24
    for z in ("core", "mid", "border"):
        if z in zones:
            d.text((lx, ly), f"{z}: {sum(zones[z]) / len(zones[z]):.1f} m over {len(zones[z])}", fill=(40, 40, 40), font=f_m)
            ly += 20
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"city_plan_seed{js['seed']}.png"
    img.save(path)
    return path


def generate(seeds, out):
    """The C++ generator's layouts for the seeds (a number or a range), as files in out."""
    engine = unreal_dir()
    out.mkdir(parents=True, exist_ok=True)
    started = {p: p.stat().st_mtime for p in out.glob("city_*.json")}
    cmd = [sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--",
           str(engine / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"), str(ROOT / "unreal/MakeAlive.uproject"),
           "-run=MACityLayoutDump", f"-seeds={seeds}", f"-out={out.as_posix()}",
           "-unattended", "-nullrhi", "-nosplash", "-NoSound"]
    done = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    made = sorted(p for p in out.glob("city_*.json") if started.get(p) != p.stat().st_mtime)
    if done.returncode or not made:
        lines = [s for s in done.stdout.splitlines() if "CITYLAYOUT" in s or "Error" in s]
        raise SystemExit(f"the generator failed (exit {done.returncode}):\n" + "\n".join(lines[-12:]))
    return made


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--seeds", help="a seed (7) or a range (1-6)")
    which.add_argument("--json", type=Path, help="a layout the generator wrote")
    ap.add_argument("--out", type=Path, default=ROOT / "work" / "gated" / "city_preview")
    a = ap.parse_args(argv)
    out = a.out.resolve()
    for path in (generate(a.seeds, out) if a.seeds else [a.json]):
        print("wrote", draw(json.loads(path.read_text(encoding="utf-8-sig")), out))


if __name__ == "__main__":
    main(sys.argv[1:])
