"""The heavy family's cells in the shared atlases (P202c), loaded by atlas.py (register, draw, draw_interior).

Trim atlas:
  livery_fire_L/R     the fire row P202a reserved (row 3), full width: the fire engine's sides (white band and cap, the
                      pump panel, locker frames, "FIRE · CALL 911", "ENGINE 7")
  livery_bus_L/R      the spare top cell (x 1536..2048, y 1344..1568) cut in two rows of 512 x 112: the bus's sides from
                      the skirt to the window line (z 0.30..1.30); above that every face lands on the plain top row
  the vans' free half (x 1536..2048, y 1232..1344):
    dest_sign   256 x 56   "NOT IN SERVICE" (the bus's destination sign)
    mil_bumper  256 x 56   stencilled bumper numbers (paint shows round the letters)
    mil_door    128 x 56   stencilled door number
    white_paint, canvas, canvas_in, grey_paint, livery_military (plain paint) 48 x 56 each
Interior atlas: spare_i4 bus_seat (moulded seat), spare_i5 bus_floor (ribbed rubber).

Text and numbers are ours: the fictional town Barkhead, no real fleet, unit or brand."""
FREE_Y0, FREE_Y1 = 1232, 1344
SMALL = ["white_paint", "canvas", "canvas_in", "grey_paint", "livery_military"]
SPANS = {
    "fire": {"y": (-4.45, 4.45), "z": (0.0, 3.30)},
    "bus": {"y": (-6.05, 6.05), "z": (0.30, 1.30)},
    "military": {"y": (-3.8, 3.8), "z": (0.0, 3.0), "shared": True},
}
# fire engine geometry the livery is drawn to (family_heavy.py reads the same numbers)
FIRE = {"cab_f": 3.98, "cab_r": 1.07, "pump_r": 0.07, "rear": -4.25, "zb": 0.78, "band": (1.05, 1.42), "belt": 2.05,
        "wtop": 2.82, "body_top": 2.10, "door": (3.93, 2.88), "crew": (2.72, 1.15), "axle_r": -1.97}
BUS = {"door_r": (-0.42, -1.535), "zb": 0.32}


def register(at):
    at.PX["dest_sign"] = (1536, FREE_Y0, 1792, FREE_Y0 + 56)
    at.PX["mil_bumper"] = (1792, FREE_Y0, 2048, FREE_Y0 + 56)
    at.PX["mil_door"] = (1536, FREE_Y0 + 56, 1664, FREE_Y1)
    for k, name in enumerate(SMALL):
        at.PX[name] = (1664 + 48 * k, FREE_Y0 + 56, 1664 + 48 * (k + 1), FREE_Y1)
    at.PX["livery_military_L"] = at.PX["livery_military_R"] = at.PX["livery_military"]
    at.PX["livery_bus_L"] = (1536, 1344, 2048, 1456)
    at.PX["livery_bus_R"] = (1536, 1456, 2048, 1568)
    for k in ("dest_sign", "mil_bumper", "mil_door", "livery_bus_L", "livery_bus_R", "livery_military_L",
              "livery_military_R") + tuple(SMALL):
        at.CELLS[k] = at.uv_rect(k)
    for alias, spare in (("bus_seat", "spare_i4"), ("bus_floor", "spare_i5")):
        at.IPX[alias] = at.IPX[spare]
        at.INTERIOR_CELLS[alias] = at.uv_rect(alias, True)
    at.LIVERY_SPAN.update(SPANS)


def _box(at, name, side, ya, yb, za, zb):
    """A pixel box inside the side region (PIL boxes include their far edge: kept off the next region's first row)."""
    pa, pb = at.side_px(name, side, ya, za), at.side_px(name, side, yb, zb)
    rx0, ry0, rx1, ry1 = at.PX[f"livery_{name}_{side}"]
    return [max(min(pa[0], pb[0]), rx0), max(min(pa[1], pb[1]), ry0), min(max(pa[0], pb[0]), rx1 - 1),
            min(max(pa[1], pb[1]), ry1 - 1)]


def _rect(a, at, name, side, ya, yb, za, zb, rgb, alpha=255):
    a.d.rectangle(_box(at, name, side, ya, yb, za, zb), fill=tuple(rgb) + (alpha,))


def _frame(a, at, name, side, ya, yb, za, zb, rgb, w=0.04):
    for box in ((ya, yb, zb - w, zb), (ya, yb, za, za + w), (ya, ya - w, za, zb), (yb + w, yb, za, zb)):
        _rect(a, at, name, side, *box, rgb)


def _text(a, at, box, text, rgb, w_m, h_m, bold=True, stencil=False, alpha=255):
    """Text drawn at its real width/height ratio (w_m x h_m metres) then squeezed into the pixel box, so a cell or
    region whose pixels are not square still shows letters of the right shape."""
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    bw, bh = max(x1 - x0, 1), max(y1 - y0, 1)
    sh = 96
    sw = max(int(sh * w_m / h_m), 8)
    layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    size = int(sh * 0.86)
    while size > 6:
        f = at._font(size, bold)
        bb = f.getbbox(text)
        if bb[2] - bb[0] <= sw * 0.96 and bb[3] - bb[1] <= sh * 0.86:
            break
        size -= 1
    bb = f.getbbox(text)
    ld.text(((sw - (bb[2] - bb[0])) / 2 - bb[0], (sh - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f,
            fill=tuple(rgb) + (255,))
    if stencil:      # the bridges of a stencil: two thin horizontal gaps through every letter
        for fy in (0.40, 0.62):
            ld.rectangle([0, int(sh * fy), sw, int(sh * fy) + 3], fill=(0, 0, 0, 0))
    layer = layer.resize((bw, bh), Image.LANCZOS)
    under = a.d_img.crop((x0, y0, x0 + bw, y0 + bh))
    keep = under.getchannel("A")
    under.alpha_composite(layer)
    if not alpha:          # a trim cell (alpha 0 = no livery): the letters' colour painted in, the cell's alpha kept
        under.putalpha(keep)
    a.d_img.paste(under, (x0, y0))


def draw(a, at):
    red, white, grey, dark = (150, 18, 14), (236, 236, 230), (124, 126, 128), (16, 16, 16)
    amber = (210, 120, 20)
    # ---- small solid cells
    a.fill("white_paint", (232, 232, 226), 0.32, 0.0)
    a.fill("canvas", (92, 94, 62), 0.93, 0.0)
    a.fill("canvas_in", (50, 52, 36), 0.95, 0.0)
    a.fill("grey_paint", (120, 122, 124), 0.42, 0.25)
    a.fill("livery_military", (128, 128, 128), 0.35, 0.0, mask=1, alpha=0)
    # ---- the bus's destination sign: dark glass, amber letters (a 1.70 x 0.28 m face)
    a.fill("dest_sign", (14, 14, 12), 0.12, 0.0)
    x0, y0, x1, y1 = at.PX["dest_sign"]
    a.d.rectangle([x0, y0, x1 - 1, y0 + 2], fill=(60, 60, 60, 0))
    a.d.rectangle([x0, y1 - 3, x1 - 1, y1 - 1], fill=(60, 60, 60, 0))
    _text(a, at, (x0 + 10, y0 + 8, x1 - 10, y1 - 8), "NOT IN SERVICE", (255, 168, 40), 1.50, 0.18, alpha=0)
    # ---- military stencils: paint shows (mask 1), the letters are livery
    for cell in ("mil_bumper", "mil_door"):
        x0, y0, x1, y1 = at.PX[cell]
        a.d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(128, 128, 128, 0))
        a.o.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(255, int(0.35 * 255), 0, 255))
    x0, y0, x1, y1 = at.PX["mil_bumper"]          # a 2.30 x 0.22 m face: unit left, vehicle right
    xm = (x0 + x1) / 2
    _text(a, at, (x0 + 6, y0 + 10, xm - 30, y1 - 10), "BKH-2", (226, 224, 210), 0.55, 0.13, stencil=True)
    _text(a, at, (xm + 30, y0 + 10, x1 - 6, y1 - 10), "C-14", (226, 224, 210), 0.45, 0.13, stencil=True)
    x0, y0, x1, y1 = at.PX["mil_door"]            # a 0.60 x 0.30 m decal
    _text(a, at, (x0 + 6, y0 + 4, x1 - 6, y0 + 22), "BARKHEAD", (226, 224, 210), 0.50, 0.07, stencil=False)
    _text(a, at, (x0 + 10, y0 + 24, x1 - 10, y1 - 4), "07-312", (226, 224, 210), 0.48, 0.12, stencil=True)

    # ---- the fire engine (both sides; the left one mirrored by side_px so the text reads)
    f = FIRE
    n = "fire"
    for side in ("L", "R"):
        # the cab: white band, white cap above the windows
        _rect(a, at, n, side, f["cab_f"] + 0.10, f["cab_r"], f["band"][0], f["band"][1], white)
        _rect(a, at, n, side, f["cab_f"] + 0.10, f["cab_r"], f["wtop"] + 0.04, 3.40, white)
        # door and crew door shut lines, handles
        for (ya, yb) in (f["door"], f["crew"]):
            pts = [at.side_px(n, side, ya, f["zb"] + 0.06), at.side_px(n, side, yb, f["zb"] + 0.06),
                   at.side_px(n, side, yb, f["wtop"] + 0.03), at.side_px(n, side, ya, f["wtop"] + 0.03)]
            a.d.line(pts + [pts[0]], fill=(20, 8, 8, 210), width=2)
            _rect(a, at, n, side, yb + 0.16, yb + 0.04, 1.86, 1.90, (170, 170, 166))
        # the lettering (ours): FIRE · CALL 911 on the front door, ENGINE 7 on the crew door
        _text(a, at, _box(at, n, side, 3.80, 3.20, 1.50, 1.92), "FIRE", white, 0.60, 0.42)
        _text(a, at, _box(at, n, side, 3.14, 2.96, 1.74, 1.90), "CALL", white, 0.18, 0.12)
        _text(a, at, _box(at, n, side, 3.14, 2.96, 1.52, 1.72), "911", white, 0.18, 0.18)
        _text(a, at, _box(at, n, side, 2.60, 1.30, 1.58, 1.80), "ENGINE 7", white, 1.30, 0.20)
        _text(a, at, _box(at, n, side, 2.60, 1.30, 1.47, 1.56), "BARKHEAD FIRE DEPT.", dark, 1.30, 0.08, bold=False)
        # the pump panel (its own recessed faces, y cab_r..pump_r): grey, gauges, valves, a label strip
        _rect(a, at, n, side, f["cab_r"] + 0.02, f["pump_r"] - 0.02, 0.0, 3.4, grey)
        _rect(a, at, n, side, f["cab_r"] - 0.06, f["pump_r"] + 0.06, 1.70, 1.92, (40, 40, 42))
        for k in range(4):
            yy = f["cab_r"] - 0.16 - k * 0.22
            cx, cy = at.side_px(n, side, yy, 1.81)
            r = 7
            a.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(228, 228, 220, 255), outline=(20, 20, 20, 255))
        for k in range(3):
            yy = f["cab_r"] - 0.22 - k * 0.30
            _rect(a, at, n, side, yy + 0.07, yy - 0.07, 1.20, 1.50, (70, 72, 74))
            cx, cy = at.side_px(n, side, yy, 1.35)
            a.d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=(178, 178, 172, 255), outline=(30, 30, 30, 255))
            _rect(a, at, n, side, yy + 0.09, yy - 0.09, 1.56, 1.62, (190, 150, 30))
        # the lockers: grey frames, handles, the grey running board below them, the bottom strip
        lk = [(f["pump_r"] - 0.02, -1.30), (-1.36, -2.86), (-2.92, f["rear"] + 0.05)]
        for ya, yb in lk:
            za = f["zb"] + 0.10
            if ya > f["axle_r"] > yb:
                za = 1.50
            _frame(a, at, n, side, ya, yb, za, f["body_top"] - 0.06, grey)
            _rect(a, at, n, side, (ya + yb) / 2 + 0.08, (ya + yb) / 2 - 0.08, za + 0.50, za + 0.54, (176, 176, 170))
        _rect(a, at, n, side, f["pump_r"], f["rear"] - 0.2, 0.0, f["zb"] + 0.10, grey)
        _rect(a, at, n, side, f["pump_r"], f["rear"] - 0.2, f["body_top"] - 0.06, 3.4, grey)
        # side markers
        for yy, col in ((f["cab_f"] - 0.12, amber), (f["rear"] + 0.10, red)):
            _rect(a, at, n, side, yy + 0.05, yy - 0.05, 0.98, 1.04, col)

    # ---- the bus (z 0.30..1.30 of the side; the top row stays plain so the window pillars and roof are paint)
    n = "bus"
    brown, orange = (104, 42, 26), (214, 118, 30)
    for side in ("L", "R"):
        _rect(a, at, n, side, 6.05, -6.05, 1.06, 1.24, brown)
        _rect(a, at, n, side, 6.05, -6.05, 0.95, 1.00, orange)
        _rect(a, at, n, side, 6.05, -6.05, 0.30, 0.40, (60, 58, 54))           # rubbing strip / skirt
        _text(a, at, _box(at, n, side, 4.45, -0.30, 0.56, 0.84), "BARKHEAD  TRANSIT", brown, 4.6, 0.26)
        _text(a, at, _box(at, n, side, -4.95, -5.65, 1.08, 1.22), "112", (236, 230, 210), 0.66, 0.14)
        for yy, col in ((5.40, amber), (-2.20, amber), (-5.60, red)):
            _rect(a, at, n, side, yy + 0.05, yy - 0.05, 0.74, 0.80, col)
    # the closed rear door (right side) and the engine louvres (left side, rear)
    ya, yb = BUS["door_r"]
    pts = [at.side_px(n, "R", ya, 0.40), at.side_px(n, "R", yb, 0.40), at.side_px(n, "R", yb, 1.40),
           at.side_px(n, "R", ya, 1.40)]
    a.d.line(pts + [pts[0]], fill=(14, 14, 14, 220), width=3)
    a.d.line([at.side_px(n, "R", (ya + yb) / 2, 0.40), at.side_px(n, "R", (ya + yb) / 2, 1.40)], fill=(14, 14, 14, 220), width=2)
    _rect(a, at, n, "L", -4.40, -5.55, 0.46, 0.92, (54, 52, 48))
    for k in range(9):
        zz = 0.50 + k * 0.045
        _rect(a, at, n, "L", -4.45, -5.50, zz, zz + 0.018, (20, 20, 20))


def draw_interior(img, at):
    import numpy as np
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(img)
    n = at._noise(128, 18, 31)
    for name, rgb, var in (("bus_seat", (150, 78, 36), 0.10), ("bus_floor", (70, 70, 68), 0.16)):
        x0, y0, x1, y1 = at.IPX[name]
        arr = np.stack([np.full((128, 128), c, float) for c in rgb], -1) * (1 - var + 2 * var * n[..., None])
        img.paste(Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB"), (x0, y0))
    x0, y0, x1, y1 = at.IPX["bus_seat"]
    d.rectangle([x0 + 8, y0 + 8, x1 - 9, y1 - 9], outline=(110, 54, 24), width=3)
    x0, y0, x1, y1 = at.IPX["bus_floor"]
    for k in range(0, 128, 10):
        d.line([(x0, y0 + k), (x1, y0 + k)], fill=(46, 46, 44), width=3)
