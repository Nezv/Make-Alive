"""The vehicles' shared textures (P202a), plain Python (PIL + numpy): python tools/P202_Vehicles_WaveOne/vehicles/atlas.py [--out assets/vehicles/textures]

T_VehicleTrim_D.png    2048 RGBA  trim colours; liveries (taxi, police...) in RGB with A = how much of the livery covers the paint
T_VehicleTrim_ORM.png  2048 RGBA  R occlusion, G roughness, B metallic, A paint mask (1 = the instance's paint colour shows here)
T_VehicleInterior_D.png 512 RGB   seats, dash, carpet, door cards, headliner, wheel, airbag
T_VehicleGrunge.png    1024 RGBA  tiling, one tile per 2 m: R dust, G mud splash, B rust blotches, A fine orange peel / scratches
T_VehicleGlassCrack.png 512 RGBA  tiling, one tile per 1.5 m: R cracks, G dirt film, B rain streaks, A unused (1)

Every vehicle's mesh carries UV0 in metres (box projection: the grunge, glass dirt and cracks) and UV1 into these atlases
(CELLS: the trim atlas; INTERIOR_CELLS: the interior atlas). A paint face's UV1 lands in a livery's side or top region
(LIVERIES), so the same paint material draws the livery, the door shut lines and the handles. The layout is the contract
P202b and P202c build on: add cells into the spare rows, never move one."""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "assets" / "vehicles" / "textures"
SIZE = 2048
ISIZE = 512
LIVERY_H = 224
LIVERY_ROWS = ["civ_sedan", "taxi", "police", "fire", "ambulance", "spare"]   # row k: left side x 0..1024, right 1024..2048
TOP_ROW_Y = 6 * LIVERY_H                                                       # tops: four 512 wide cells
TOPS = ["civ_sedan", "taxi", "police", "spare"]
TRIM_Y = 7 * LIVERY_H                                                          # 1568: two rows of eight 256 x 240 cells
TRIM_ROWS = [["chrome", "rubber", "black_plastic", "grille", "headlamp", "taillamp", "amber", "plate"],
             ["tread", "wheel_disc", "rim_burnt", "taxi_sign", "lightbar", "glass_dark", "plain_paint", "steel"]]
# the side region of a livery spans this much of the vehicle (metres along y, up z); a family may set its own span
SIDE_SPAN = {"y": (-2.75, 2.75), "z": (0.0, 1.50)}
TOP_SPAN = {"x": (-1.05, 1.05), "y": (-2.75, 2.75)}
# per livery (P202b on): its own span; "shared": both sides use one region, unflipped (shut lines only, no text)
LIVERY_SPAN = {}


def _px_cells():
    """name -> (x0, y0, x1, y1) in atlas pixels, y down (PIL)."""
    out = {}
    for k, name in enumerate(LIVERY_ROWS):
        out[f"livery_{name}_L"] = (0, k * LIVERY_H, 1024, (k + 1) * LIVERY_H)
        out[f"livery_{name}_R"] = (1024, k * LIVERY_H, 2048, (k + 1) * LIVERY_H)
    for k, name in enumerate(TOPS):
        out[f"top_{name}"] = (k * 512, TOP_ROW_Y, (k + 1) * 512, TOP_ROW_Y + LIVERY_H)
    for r, row in enumerate(TRIM_ROWS):
        for c, name in enumerate(row):
            out[name] = (c * 256, TRIM_Y + r * 240, (c + 1) * 256, TRIM_Y + (r + 1) * 240)
    return out


PX = _px_cells()
INTERIOR_GRID = [["seat", "seat_dark", "dash", "gauges"], ["carpet", "door_card", "headliner", "wheel"],
                 ["airbag", "char", "char_seat", "spare_i1"], ["spare_i2", "spare_i3", "spare_i4", "spare_i5"]]
IPX = {name: (c * 128, r * 128, (c + 1) * 128, (r + 1) * 128) for r, row in enumerate(INTERIOR_GRID) for c, name in enumerate(row)}
INSET = 3   # pixels kept off each cell's edge so mip maps do not bleed


def uv_rect(name, interior=False):
    """A cell as (u0, v0, u1, v1) in Blender UV (v up), inset by a few pixels."""
    x0, y0, x1, y1 = (IPX if interior else PX)[name]
    s = ISIZE if interior else SIZE
    i = INSET if not interior else 2
    return ((x0 + i) / s, 1 - (y1 - i) / s, (x1 - i) / s, 1 - (y0 + i) / s)


CELLS = {k: uv_rect(k) for k in PX}
INTERIOR_CELLS = {k: uv_rect(k, True) for k in IPX}


# ------------------------------------------------------------------ drawing (plain Python)

def _font(size, bold=True):
    from PIL import ImageFont
    for p in (("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf") if bold else
              ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf")):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _noise(n, scale, seed, octaves=4):
    """Tiling value noise in 0..1 (sum of FFT-filtered octaves)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    acc = np.zeros((n, n))
    amp, total = 1.0, 0.0
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(n)[None, :]
    f = np.sqrt(fx * fx + fy * fy)
    for o in range(octaves):
        cut = scale * (2 ** o) / n
        spec = np.fft.fft2(rng.standard_normal((n, n))) * np.exp(-(f / max(cut, 1e-6)) ** 2)
        layer = np.real(np.fft.ifft2(spec))
        layer = (layer - layer.mean()) / (layer.std() + 1e-9)
        acc += amp * layer
        total += amp
        amp *= 0.5
    acc /= total
    return np.clip(0.5 + acc * 0.28, 0.0, 1.0)


def _lin_to_u8(a):
    import numpy as np
    return (np.clip(a, 0, 1) * 255 + 0.5).astype("uint8")


class Atlas:
    def __init__(self):
        from PIL import Image, ImageDraw
        self.d_img = Image.new("RGBA", (SIZE, SIZE), (128, 128, 128, 0))
        self.orm_img = Image.new("RGBA", (SIZE, SIZE), (255, 140, 0, 255))   # AO 1, rough 0.55, metal 0, paint mask 1
        self.d = ImageDraw.Draw(self.d_img)
        self.o = ImageDraw.Draw(self.orm_img)

    def fill(self, name, rgb, rough, metal, mask=0, alpha=0):
        x0, y0, x1, y1 = PX[name]
        self.d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=tuple(rgb) + (alpha,))
        self.o.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(255, int(rough * 255), int(metal * 255), int(mask * 255)))

    def rect(self, name, fx0, fy0, fx1, fy1, rgb=None, rough=None, metal=None, alpha=None, mask=None):
        """A box inside a cell, in fractions of the cell (y down)."""
        x0, y0, x1, y1 = PX[name]
        w, h = x1 - x0, y1 - y0
        box = [x0 + fx0 * w, y0 + fy0 * h, x0 + fx1 * w - 1, y0 + fy1 * h - 1]
        if rgb is not None:
            self.d.rectangle(box, fill=tuple(rgb) + (255 if alpha is None else alpha,))
        if rough is not None or metal is not None or mask is not None:
            cur = self.orm_img.getpixel((int(box[0]) + 1, int(box[1]) + 1))
            self.o.rectangle(box, fill=(255, int((rough if rough is not None else cur[1] / 255) * 255),
                                        int((metal if metal is not None else cur[2] / 255) * 255),
                                        int((mask if mask is not None else cur[3] / 255) * 255)))


def side_px(name, side, y, z):
    """Metres on the vehicle's side to pixels inside the livery region (both sides read front to back as seen)."""
    x0, y0, x1, y1 = PX[f"livery_{name}_{side}"]
    span = LIVERY_SPAN.get(name, SIDE_SPAN)
    ya, yb = span["y"]
    za, zb = span["z"]
    u = min(max((y - ya) / (yb - ya), 0.0), 1.0)
    v = min(max((z - za) / (zb - za), 0.0), 1.0)
    if side == "L" and not span.get("shared"):
        u = 1 - u          # the left side, seen from outside: the front is to the viewer's left
    return x0 + u * (x1 - x0), y1 - v * (y1 - y0)


def top_px(name, x, y):
    x0, y0, x1, y1 = PX[f"top_{name}"]
    ya, yb = TOP_SPAN["y"]
    xa, xb = TOP_SPAN["x"]
    return x0 + (y - ya) / (yb - ya) * (x1 - x0), y0 + (xb - x) / (xb - xa) * (y1 - y0)


def shut_line(a, pts, strength=1.0):
    """A panel gap: a dark core with a faint light lip under it (P319b), drawn as livery over the paint."""
    a.d.line([(x, y + 2) for x, y in pts], fill=(255, 255, 255, int(46 * strength)), width=1)
    a.d.line(pts, fill=(8, 8, 8, int(235 * strength)), width=3)


def part_box(a, box, rgb, rough, metal, ao=255):
    """A part that is not paint (handle, lamp): its colour in the livery picture, its own roughness and metal in the orm."""
    a.d.rectangle(box, fill=tuple(rgb) + (255,))
    a.o.rectangle(box, fill=(ao, int(rough * 255), int(metal * 255), 0))


def sedan_lines(a, name):
    """Shut lines, handles and the fuel flap of the sedan family's sides, drawn as livery (a dark line over the paint)."""
    d = a.d
    for side in ("L", "R"):
        def P(y, z):
            return side_px(name, side, y, z)
        # front door: 0.94 .. -0.30 ; rear door: -0.34 .. -1.48 (y), sill 0.30 to belt 0.93
        for ya, yb in ((0.92, -0.30), (-0.36, -1.40)):
            pts = [P(ya, 0.33), P(yb, 0.33), P(yb, 0.92), P(ya, 0.92)]
            shut_line(a, pts + [pts[0]])
        # handles: a chrome bar with a dark shadow under it
        for yh in (-0.12, -1.20):
            x0, y0 = P(yh + 0.07, 0.80)
            x1, y1 = P(yh - 0.07, 0.765)
            box = [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)]
            d.rectangle([box[0], box[1] + 2, box[2], box[3] + 3], fill=(8, 8, 8, 150))
            part_box(a, box, (196, 196, 192), 0.22, 1.0)
            d.line([(box[0], box[1]), (box[2], box[1])], fill=(250, 250, 246, 255), width=1)
        # hood and trunk side shut lines (a short line where hood meets fender, near the belt)
        shut_line(a, [P(2.45, 0.88), P(0.98, 0.915)], 0.55)
        shut_line(a, [P(-1.62, 0.925), P(-2.50, 0.905)], 0.55)
        # fuel flap on the right rear quarter
        if side == "R":
            cx, cy = P(-1.98, 0.80)
            shut_line(a, [(cx - 9, cy - 9), (cx + 9, cy - 9), (cx + 9, cy + 9), (cx - 9, cy + 9), (cx - 9, cy - 9)], 0.8)
        # side marker lamps: glossy lenses
        for yy, col in ((2.40, (210, 120, 20)), (-2.45, (150, 18, 14))):
            x0, y0 = P(yy + 0.05, 0.74)
            x1, y1 = P(yy - 0.05, 0.69)
            part_box(a, [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], col, 0.08, 0.0)
    # top: hood and trunk shut lines across
    for y in (0.98, -1.62):
        shut_line(a, [top_px(name, 0.92, y), top_px(name, -0.92, y)], 0.65)


def draw_text_fit(a, box, text, rgb, alpha=255, bold=True, mirror=False):
    """Text centred in a pixel box, as large as fits."""
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = box
    w, h = int(x1 - x0), int(y1 - y0)
    size = h
    while size > 6:
        f = _font(size, bold)
        bb = f.getbbox(text)
        if bb[2] - bb[0] <= w * 0.96 and bb[3] - bb[1] <= h * 0.9:
            break
        size -= 1
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    bb = f.getbbox(text)
    ld.text(((w - (bb[2] - bb[0])) / 2 - bb[0], (h - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f, fill=tuple(rgb) + (alpha or 255,))
    if mirror:
        layer = layer.transpose(Image.FLIP_LEFT_RIGHT)
    if alpha:
        a.d_img.alpha_composite(layer, (int(x0), int(y0)))
    else:   # a trim cell (alpha 0 = no livery): paint the letters' colour in, keep the cell's alpha
        under = a.d_img.crop((int(x0), int(y0), int(x0) + w, int(y0) + h))
        keep = under.getchannel("A")
        solid = layer.copy()
        solid.putalpha(layer.getchannel("A"))
        under = under.convert("RGB").convert("RGBA")
        under.alpha_composite(solid)
        under.putalpha(keep)
        a.d_img.paste(under, (int(x0), int(y0)))


def side_box(name, side, ya, yb, za, zb):
    pa = side_px(name, side, ya, za)
    pb = side_px(name, side, yb, zb)
    return (min(pa[0], pb[0]), min(pa[1], pb[1]), max(pa[0], pb[0]), max(pa[1], pb[1]))


def checker(a, box, rows, cols, rgb, alpha=255):
    x0, y0, x1, y1 = box
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    for r in range(rows):
        for c in range(cols):
            if (r + c) % 2 == 0:
                a.d.rectangle([x0 + c * cw, y0 + r * ch, x0 + (c + 1) * cw - 1, y0 + (r + 1) * ch - 1], fill=tuple(rgb) + (alpha,))


def livery_taxi(a):
    for side in ("L", "R"):
        # "TAXI" and a two-row checker on the front doors, like the reference; our own lettering
        draw_text_fit(a, side_box("taxi", side, 0.62, -0.10, 0.60, 0.76), "TAXI", (12, 12, 12))
        checker(a, side_box("taxi", side, 0.56, -0.04, 0.48, 0.58), 2, 10, (12, 12, 12))
        draw_text_fit(a, side_box("taxi", side, -0.55, -1.30, 0.62, 0.70), "BARKHEAD CAB CO.", (12, 12, 12), bold=False)
        draw_text_fit(a, side_box("taxi", side, -1.70, -2.40, 0.55, 0.62), "No. 214", (12, 12, 12), bold=False)


def livery_police(a):
    white = (232, 232, 228)
    for side in ("L", "R"):
        # white across both doors, from the sill to the belt (the reference's two-tone), black paint elsewhere
        x0, y0, x1, y1 = side_box("police", side, 0.94, -1.46, 0.30, 0.95)
        a.d.rectangle([x0, y0, x1, y1], fill=white + (255,))
        # the pillars and roof rails above the doors white too (reference 4)
        x0, y0, x1, y1 = side_box("police", side, 0.94, -1.62, 0.95, 1.50)
        a.d.rectangle([x0, y0, x1, y1], fill=white + (255,))
        draw_text_fit(a, side_box("police", side, 0.70, -1.20, 0.58, 0.74), "POLICE", (16, 18, 30))
        draw_text_fit(a, side_box("police", side, 0.60, -1.10, 0.46, 0.54), "BARKHEAD  ·  DIAL 911", (16, 18, 30), bold=False)
        # unit number on the rear quarter
        draw_text_fit(a, side_box("police", side, -1.75, -2.35, 0.62, 0.74), "27", white)
    # roof: white, unit number big
    tx0, ty0 = top_px("police", 0.95, 0.30)
    tx1, ty1 = top_px("police", -0.95, -1.02)
    a.d.rectangle([min(tx0, tx1), min(ty0, ty1), max(tx0, tx1), max(ty0, ty1)], fill=white + (255,))
    b = (min(tx0, tx1), min(ty0, ty1), max(tx0, tx1), max(ty0, ty1))
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    draw_text_fit(a, (cx - 40, cy - 34, cx + 40, cy + 34), "27", (16, 18, 30))


def build_trim(a):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    # paint regions: livery mask 0, paint mask 1 (the default of the ORM image)
    for k in PX:
        if k.startswith(("livery_", "top_")):
            a.fill(k, (128, 128, 128), 0.35, 0.0, mask=1, alpha=0)
    for name in ("civ_sedan", "taxi", "police"):
        sedan_lines(a, name)
    livery_taxi(a)
    livery_police(a)
    # chrome: a sky-ground streak so even an unlit capture reads as polished metal
    x0, y0, x1, y1 = PX["chrome"]
    for y in range(y0, y1):
        t = (y - y0) / (y1 - y0)
        g = int(225 - 70 * t + 25 * math.sin(t * 9))
        a.d.line([(x0, y), (x1 - 1, y)], fill=(g, g, g + 4, 0))
    a.o.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(255, int(0.16 * 255), 255, 0))
    a.fill("rubber", (22, 22, 22), 0.78, 0.0)
    a.fill("black_plastic", (28, 28, 29), 0.55, 0.0)
    # grille: a dark egg-crate behind a chrome frame (fits a face of about 0.95 x 0.20 m: bars are drawn wide in x)
    a.fill("grille", (12, 12, 13), 0.6, 0.0)
    for i in range(1, 15):
        a.rect("grille", i / 15 - 0.012, 0.08, i / 15 + 0.012, 0.92, (70, 70, 72), 0.35, 0.8)
    for j in range(1, 4):
        a.rect("grille", 0.03, j / 4 - 0.05, 0.97, j / 4 + 0.05, (82, 82, 84), 0.35, 0.8)
    for fx0, fy0, fx1, fy1 in ((0, 0, 1, 0.08), (0, 0.92, 1, 1), (0, 0, 0.03, 1), (0.97, 0, 1, 1)):
        a.rect("grille", fx0, fy0, fx1, fy1, (190, 190, 192), 0.18, 1.0)
    # headlamp: two square sealed beams side by side in a chrome bezel (fits 0.32 x 0.15 m)
    a.fill("headlamp", (170, 170, 172), 0.2, 1.0)
    for fx in (0.06, 0.53):
        a.rect("headlamp", fx, 0.12, fx + 0.41, 0.88, (235, 236, 230), 0.08, 0.0)
        a.rect("headlamp", fx + 0.05, 0.22, fx + 0.36, 0.78, (205, 208, 206), 0.08, 0.0)
        for k in range(4):
            a.rect("headlamp", fx + 0.05 + k * 0.08, 0.22, fx + 0.06 + k * 0.08, 0.78, (180, 182, 180), 0.1, 0.0)
    # tail lamp: red lens in three segments, a clear reverse lamp (fits 0.48 x 0.15 m)
    a.fill("taillamp", (40, 40, 40), 0.4, 0.5)
    for k in range(3):
        a.rect("taillamp", 0.03 + k * 0.25, 0.10, 0.26 + k * 0.25, 0.90, (150, 12, 10), 0.12, 0.0)
        a.rect("taillamp", 0.05 + k * 0.25, 0.18, 0.24 + k * 0.25, 0.82, (176, 20, 16), 0.12, 0.0)
    a.rect("taillamp", 0.80, 0.10, 0.97, 0.90, (220, 220, 214), 0.1, 0.0)
    a.fill("amber", (205, 110, 14), 0.12, 0.0)
    a.rect("amber", 0.0, 0.0, 1.0, 0.1, (150, 150, 150), 0.2, 1.0)
    a.rect("amber", 0.0, 0.9, 1.0, 1.0, (150, 150, 150), 0.2, 1.0)
    # plate: off-white with the fictional town, a number (fits 0.30 x 0.15 m)
    a.fill("plate", (214, 212, 196), 0.5, 0.0)
    x0, y0, x1, y1 = PX["plate"]
    a.d.rectangle([x0 + 4, y0 + 4, x1 - 5, y1 - 5], outline=(40, 50, 90, 0), width=5)
    draw_text_fit(a, (x0 + 14, y0 + 14, x1 - 14, y0 + 62), "BARKHEAD", (40, 50, 90), alpha=0)
    draw_text_fit(a, (x0 + 12, y0 + 70, x1 - 12, y1 - 26), "4KD 219", (25, 25, 30), alpha=0)
    # tread: blocks across the tyre's width
    a.fill("tread", (20, 20, 20), 0.85, 0.0)
    for i in range(16):
        for fx0, fx1 in ((0.06, 0.44), (0.56, 0.94)):
            off = 0.03 if fx0 < 0.5 else 0.0
            a.rect("tread", fx0, i / 16 + off, fx1, i / 16 + off + 0.034, (8, 8, 8), 0.95, 0.0)
    # wheel disc: tyre sidewall, a steel wheel with a small chrome hub cap (the outer cap of every wheel)
    x0, y0, x1, y1 = PX["wheel_disc"]
    a.d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(18, 18, 18, 0))
    a.o.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(255, int(0.85 * 255), 0, 0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    R = min(x1 - x0, y1 - y0) / 2 - 2
    for rr, col, rough, metal in ((R, (24, 24, 24), 0.85, 0.0), (R * 0.93, (30, 30, 30), 0.8, 0.0),
                                  (R * 0.66, (88, 90, 92), 0.45, 0.6), (R * 0.58, (52, 54, 56), 0.5, 0.6),
                                  (R * 0.44, (168, 170, 172), 0.2, 1.0), (R * 0.36, (196, 198, 200), 0.15, 1.0),
                                  (R * 0.10, (60, 60, 60), 0.4, 1.0)):
        a.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col + (0,))
        a.o.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(255, int(rough * 255), int(metal * 255), 0))
    for k in range(5):
        ang = 2 * math.pi * k / 5
        px, py = cx + math.cos(ang) * R * 0.25, cy + math.sin(ang) * R * 0.25
        a.d.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(70, 70, 70, 0))
    for k in range(8):   # vent slots in the steel wheel
        ang = 2 * math.pi * (k + 0.5) / 8
        px, py = cx + math.cos(ang) * R * 0.52, cy + math.sin(ang) * R * 0.52
        a.d.ellipse([px - 7, py - 7, px + 7, py + 7], fill=(14, 14, 14, 0))
    # burnt rim: rusty bare steel disc
    x0, y0, x1, y1 = PX["rim_burnt"]
    n = _noise(256, 10, 77)[: y1 - y0, : x1 - x0]
    base = np.stack([60 + 70 * n, 40 + 40 * n, 28 + 20 * n], -1)
    a.d_img.paste(Image.fromarray(base.astype("uint8"), "RGB").convert("RGBA"), (x0, y0))
    a.d.rectangle([x0, y0, x1 - 1, y1 - 1], outline=None)
    alpha_zero = Image.new("L", (x1 - x0, y1 - y0), 0)
    a.d_img.paste(Image.merge("RGBA", (*a.d_img.crop((x0, y0, x1, y1)).split()[:3], alpha_zero)), (x0, y0))
    a.o.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(255, int(0.9 * 255), int(0.5 * 255), 0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for k in range(8):
        ang = 2 * math.pi * (k + 0.5) / 8
        px, py = cx + math.cos(ang) * R * 0.52, cy + math.sin(ang) * R * 0.52
        a.d.ellipse([px - 7, py - 7, px + 7, py + 7], fill=(10, 8, 7, 0))
    # taxi sign: yellow box, black "TAXI" (fits 0.55 x 0.14 m)
    a.fill("taxi_sign", (12, 12, 12), 0.4, 0.0)
    a.rect("taxi_sign", 0.02, 0.06, 0.98, 0.94, (236, 178, 22), 0.3, 0.0)
    x0, y0, x1, y1 = PX["taxi_sign"]
    draw_text_fit(a, (x0 + 30, y0 + 40, x1 - 30, y1 - 40), "TAXI", (14, 14, 14), alpha=0)
    # light bar: blue | clear | red lenses on a dark base (fits 1.20 x 0.12 m)
    a.fill("lightbar", (24, 24, 26), 0.4, 0.0)
    a.rect("lightbar", 0.01, 0.12, 0.40, 0.88, (18, 40, 170), 0.1, 0.0)
    a.rect("lightbar", 0.41, 0.12, 0.59, 0.88, (220, 220, 220), 0.1, 0.0)
    a.rect("lightbar", 0.60, 0.12, 0.99, 0.88, (175, 16, 16), 0.1, 0.0)
    a.fill("glass_dark", (10, 12, 14), 0.08, 0.0)
    a.fill("plain_paint", (128, 128, 128), 0.35, 0.0, mask=1, alpha=0)
    a.fill("steel", (92, 90, 86), 0.5, 1.0)


def build_interior():
    from PIL import Image, ImageDraw
    import numpy as np
    img = Image.new("RGB", (ISIZE, ISIZE), (60, 50, 40))
    d = ImageDraw.Draw(img)
    n = _noise(128, 18, 5)

    def cell(name, rgb, var=0.12):
        x0, y0, x1, y1 = IPX[name]
        arr = np.stack([np.full((128, 128), c, float) for c in rgb], -1) * (1 - var + 2 * var * n[..., None])
        img.paste(Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB"), (x0, y0))

    cell("seat", (112, 62, 40))                      # brown vinyl, like the references
    x0, y0, x1, y1 = IPX["seat"]
    for k in range(1, 6):                            # pleats
        d.line([(x0, y0 + k * 21), (x1, y0 + k * 21)], fill=(80, 42, 26), width=2)
    cell("seat_dark", (70, 40, 28))
    cell("dash", (44, 36, 32))
    cell("gauges", (30, 28, 26))
    x0, y0, x1, y1 = IPX["gauges"]
    for k in range(3):
        cx = x0 + 22 + k * 40
        d.ellipse([cx - 15, y0 + 40, cx + 15, y0 + 70], fill=(12, 12, 12), outline=(150, 150, 140))
        d.line([(cx, y0 + 55), (cx + 10, y0 + 46)], fill=(220, 120, 40), width=2)
    cell("carpet", (52, 40, 32), 0.25)
    cell("door_card", (96, 58, 40))
    x0, y0, x1, y1 = IPX["door_card"]
    d.rectangle([x0 + 10, y0 + 70, x1 - 10, y0 + 78], fill=(60, 36, 24))
    cell("headliner", (150, 136, 112), 0.08)
    cell("wheel", (26, 24, 22))
    cell("airbag", (214, 212, 204), 0.05)
    cell("char", (20, 18, 17), 0.5)
    cell("char_seat", (34, 28, 24), 0.6)
    return img


def build_grunge():
    import numpy as np
    from PIL import Image
    n = 1024
    dust = _noise(n, 4, 11)
    mud = _noise(n, 6, 12, 5)
    spl = _noise(n, 40, 13, 2)
    mud = np.clip((mud - 0.42) * 3.0 + (spl - 0.5) * 1.2, 0, 1)
    rust = _noise(n, 9, 14, 5)
    rust = np.clip((rust - 0.55) * 4.0, 0, 1)
    peel = _noise(n, 220, 15, 2)
    scr = np.zeros((n, n))
    rng = np.random.default_rng(16)
    for _ in range(260):     # thin scratches (wrapping, so the tile still tiles)
        x, y = rng.integers(0, n, 2)
        ang = rng.uniform(0, math.pi)
        L = rng.integers(20, 120)
        for t in range(L):
            scr[(y + int(t * math.sin(ang))) % n, (x + int(t * math.cos(ang))) % n] = 1.0
    a = np.clip(peel * 0.8 + scr * 0.6, 0, 1)
    rgba = np.stack([dust, mud, rust, a], -1)
    return Image.fromarray(_lin_to_u8(rgba), "RGBA")


def build_crack():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    n = 512
    img = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(21)
    for cx, cy in ((180, 230), (390, 120)):          # two impacts, radial cracks and rings
        for k in range(14):
            ang = 2 * math.pi * k / 14 + rng.uniform(-0.15, 0.15)
            x, y = cx, cy
            for s in range(rng.integers(5, 10)):
                nx = x + math.cos(ang) * rng.uniform(14, 40)
                ny = y + math.sin(ang) * rng.uniform(14, 40)
                d.line([(x % n, y % n), (nx % n, ny % n)], fill=255, width=2)
                x, y = nx, ny
                ang += rng.uniform(-0.35, 0.35)
        for r in (18, 38, 66):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=170, width=1)
    crack = np.asarray(img.filter(ImageFilter.GaussianBlur(0.6)), float) / 255
    film = _noise(n, 5, 22)
    streak = np.clip(_noise(n, 3, 23) * np.abs(np.sin(np.linspace(0, 40, n)))[None, :], 0, 1)
    rgba = np.stack([crack, film, streak, np.ones((n, n))], -1)
    return Image.fromarray(_lin_to_u8(rgba), "RGBA")


def main():
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else OUT
    out.mkdir(parents=True, exist_ok=True)
    a = Atlas()
    build_trim(a)
    for plug in PLUGINS:
        plug.draw(a, sys.modules[__name__])
    a.d_img.save(out / "T_VehicleTrim_D.png")
    a.orm_img.save(out / "T_VehicleTrim_ORM.png")
    cabin = build_interior()
    for plug in PLUGINS:
        if hasattr(plug, "draw_interior"):
            plug.draw_interior(cabin, sys.modules[__name__])
    cabin.save(out / "T_VehicleInterior_D.png")
    build_grunge().save(out / "T_VehicleGrunge.png")
    build_crack().save(out / "T_VehicleGlassCrack.png")
    for plug in PLUGINS:
        if hasattr(plug, "extra_textures"):
            plug.extra_textures(out, sys.modules[__name__])
    (out / "atlas.json").write_text(json.dumps({"size": SIZE, "interior_size": ISIZE, "cells_px": PX, "interior_cells_px": IPX,
                                                 "side_span": SIDE_SPAN, "top_span": TOP_SPAN}, indent=1) + "\n",
                                    encoding="utf-8", newline="\n")
    print(f"atlas written: {out}")


def _load_plugins():
    """Family add-ons (P202b on): tools/P202_Vehicles_WaveOne/vehicles/atlas_<family>.py, each with register(atlas) (new regions inside the spare
    rows: PX / CELLS, IPX / INTERIOR_CELLS, LIVERY_SPAN) and draw(a, atlas) (optionally draw_interior(img, atlas))."""
    import importlib.util
    out = []
    for path in sorted(Path(__file__).resolve().parent.glob("atlas_*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.register(sys.modules[__name__])
        out.append(mod)
    return out


PLUGINS = _load_plugins()


if __name__ == "__main__":
    main()
