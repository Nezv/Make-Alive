"""The vans family's cells in the shared atlases (P202b), loaded by atlas.py (register, draw, draw_interior).

Trim atlas, the spare livery row (row 5, y 1120..1344), cut in four 512 wide slices:
  0..512     livery_van_L/R      shut lines of the cargo van, both sides in one region (unflipped: lines only)
  512..1024  livery_suv4x4_L/R   the 4x4's
  1024..1536 livery_pickup_L/R   the pickup's
  1536..2048 top half: amb_front (the ambulance's mirrored front sign, a trim cell); bottom half left free (P202c)
The ambulance uses its own row (ambulance, left and right regions) with a longer and taller span.
Interior atlas: spare_i1 crate (planks), spare_i2 tarp (canvas), spare_i3 cardboard.

The positions here are the vans' own (tools/P202_Vehicles_WaveOne/vehicles/family_vans.py imports DOORS from this file)."""
ROW_Y = 5 * 224
SLICES = {"van": (0, 512), "suv4x4": (512, 1024), "pickup": (1024, 1536)}

# door and panel lines along each vehicle (metres, y front +): (front y, back y, sill z, top z)
DOORS = {
    "van": {"front": (1.38, 0.42, 0.40, 1.20), "slide": (0.26, -0.86, 0.40, 1.90)},
    "ambulance": {"front": (1.58, 0.80, 0.42, 1.22), "side": (-0.06, -0.96, 0.46, 2.30)},
    "suv4x4": {"front": (0.99, -0.18, 0.50, 1.20), "rear": (-0.26, -1.05, 0.50, 1.20)},
    "pickup": {"front": (1.22, -0.10, 0.44, 1.21), "bed": (-0.38, -0.38, 0.46, 1.15)},
}
SPANS = {
    "van": {"y": (-2.62, 2.62), "z": (0.0, 2.20), "shared": True},
    "suv4x4": {"y": (-2.45, 2.45), "z": (0.0, 1.90), "shared": True},
    "pickup": {"y": (-2.72, 2.72), "z": (0.0, 1.90), "shared": True},
    "ambulance": {"y": (-3.22, 2.92), "z": (0.0, 2.80)},
}


def register(at):
    for name, (x0, x1) in SLICES.items():
        for side in ("L", "R"):
            at.PX[f"livery_{name}_{side}"] = (x0, ROW_Y, x1, ROW_Y + 224)
    at.PX["amb_front"] = (1536, ROW_Y, 2048, ROW_Y + 112)
    for k in [k for k in at.PX if k.startswith("livery_") or k == "amb_front"]:
        at.CELLS[k] = at.uv_rect(k)
    for alias, spare in (("crate", "spare_i1"), ("tarp", "spare_i2"), ("cardboard", "spare_i3")):
        at.IPX[alias] = at.IPX[spare]
        at.INTERIOR_CELLS[alias] = at.uv_rect(alias, True)
    at.LIVERY_SPAN.update(SPANS)


def _box(at, name, side, ya, yb, za, zb):
    pa, pb = at.side_px(name, side, ya, za), at.side_px(name, side, yb, zb)
    return [min(pa[0], pb[0]), min(pa[1], pb[1]), max(pa[0], pb[0]), max(pa[1], pb[1])]


def _door(a, at, name, side, ya, yb, za, zb, handle=True, alpha=205):
    d = a.d
    P = lambda y, z: at.side_px(name, side, y, z)  # noqa: E731
    pts = [P(ya, za), P(yb, za), P(yb, zb), P(ya, zb)]
    d.line(pts + [pts[0]], fill=(14, 14, 14, alpha), width=2)
    if handle:
        yh = yb + 0.12
        zh = min(zb - 0.16, za + 0.64)
        x0, y0 = P(yh + 0.07, zh + 0.02)
        x1, y1 = P(yh - 0.07, zh - 0.02)
        d.rectangle([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], fill=(150, 150, 146, 255))


def _marker(a, at, name, side, y, z, col):
    x0, y0 = at.side_px(name, side, y + 0.05, z + 0.03)
    x1, y1 = at.side_px(name, side, y - 0.05, z - 0.03)
    a.d.rectangle([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], fill=col + (255,))


def draw(a, at):
    amber, red = (210, 120, 20), (150, 18, 14)
    # the three civilians: one region per model serves both sides (lines only)
    v = DOORS["van"]
    _door(a, at, "van", "R", *v["front"])
    _door(a, at, "van", "R", *v["slide"])
    a.d.line([at.side_px("van", "R", -0.30, 0.40), at.side_px("van", "R", -0.30, 1.90)], fill=(14, 14, 14, 90), width=1)
    _marker(a, at, "van", "R", 2.30, 0.80, amber)
    _marker(a, at, "van", "R", -2.38, 0.80, red)
    s = DOORS["suv4x4"]
    _door(a, at, "suv4x4", "R", *s["front"])
    _door(a, at, "suv4x4", "R", *s["rear"])
    _marker(a, at, "suv4x4", "R", -1.98, 1.02, red)
    p = DOORS["pickup"]
    _door(a, at, "pickup", "R", *p["front"])
    y = p["bed"][0]
    a.d.line([at.side_px("pickup", "R", y, 0.44), at.side_px("pickup", "R", y, 1.15)], fill=(10, 10, 10, 230), width=3)
    a.d.line([at.side_px("pickup", "R", 2.30, 1.12), at.side_px("pickup", "R", 0.99, 1.17)], fill=(14, 14, 14, 110), width=1)
    _marker(a, at, "pickup", "R", 2.36, 0.86, amber)
    _marker(a, at, "pickup", "R", -2.45, 0.92, red)
    _marker(a, at, "pickup", "R", -0.60, 0.92, amber)
    # the ambulance: its own row, text reads on both sides
    red_band, blue = (176, 26, 24), (24, 52, 150)
    n = "ambulance"
    for side in ("L", "R"):
        a.d.rectangle(_box(at, n, side, 2.86, -3.16, 0.86, 1.12), fill=red_band + (255,))
        a.d.rectangle(_box(at, n, side, 0.70, -3.16, 2.30, 2.37), fill=blue + (255,))
        at.draw_text_fit(a, _box(at, n, side, -0.62, -2.70, 1.38, 1.74), "AMBULANCE", blue)
        at.draw_text_fit(a, _box(at, n, side, -1.50, -2.60, 2.04, 2.22), "DIAL 911", (176, 26, 24))
        at.draw_text_fit(a, _box(at, n, side, 2.30, 1.70, 0.92, 1.06), "M-12", (238, 236, 228))
        at.draw_text_fit(a, _box(at, n, side, -1.20, -2.80, 1.82, 1.96), "BARKHEAD COUNTY EMS", blue, bold=False)
        # our own mark: a blue plus in a ring
        cx, cy = at.side_px(n, side, 0.20, 1.60)
        r = abs(at.side_px(n, side, 0.20 + 0.28, 1.60)[0] - cx)
        rz = abs(at.side_px(n, side, 0.20, 1.60 + 0.28)[1] - cy)
        a.d.ellipse([cx - r, cy - rz, cx + r, cy + rz], fill=blue + (255,))
        a.d.ellipse([cx - r * 0.82, cy - rz * 0.82, cx + r * 0.82, cy + rz * 0.82], fill=(238, 236, 228, 255))
        a.d.rectangle([cx - r * 0.18, cy - rz * 0.62, cx + r * 0.18, cy + rz * 0.62], fill=blue + (255,))
        a.d.rectangle([cx - r * 0.62, cy - rz * 0.18, cx + r * 0.62, cy + rz * 0.18], fill=blue + (255,))
        _door(a, at, n, side, *DOORS[n]["front"])
        _marker(a, at, n, side, 2.62, 0.78, amber)
        _marker(a, at, n, side, -2.98, 2.50, red)
        _marker(a, at, n, side, 0.60, 2.50, amber)
    _door(a, at, n, "R", *DOORS[n]["side"])
    # the front sign: mirrored so it reads in a mirror ahead
    x0, y0, x1, y1 = at.PX["amb_front"]
    a.d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(128, 128, 128, 0))
    a.o.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(255, int(0.35 * 255), 0, 255))
    a.d.rectangle([x0, y0 + 76, x1 - 1, y1 - 8], fill=red_band + (255,))
    at.draw_text_fit(a, (x0 + 24, y0 + 10, x1 - 24, y0 + 70), "AMBULANCE", red_band, mirror=True)


def draw_interior(img, at):
    import numpy as np
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(img)
    n = at._noise(128, 18, 9)
    for name, rgb, var in (("crate", (128, 96, 60), 0.22), ("tarp", (78, 82, 52), 0.18), ("cardboard", (150, 116, 74), 0.10)):
        x0, y0, x1, y1 = at.IPX[name]
        arr = np.stack([np.full((128, 128), c, float) for c in rgb], -1) * (1 - var + 2 * var * n[..., None])
        img.paste(Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB"), (x0, y0))
    x0, y0, x1, y1 = at.IPX["crate"]
    for k in range(1, 5):                                  # planks
        d.line([(x0, y0 + k * 25), (x1, y0 + k * 25)], fill=(70, 50, 30), width=3)
    d.rectangle([x0 + 2, y0 + 2, x1 - 3, y1 - 3], outline=(80, 58, 34), width=4)
    x0, y0, x1, y1 = at.IPX["tarp"]
    for k in range(0, 128, 32):                            # folds
        d.line([(x0 + k, y0), (x0 + k + 30, y1)], fill=(58, 62, 38), width=3)
    x0, y0, x1, y1 = at.IPX["cardboard"]
    d.line([(x0, (y0 + y1) // 2), (x1, (y0 + y1) // 2)], fill=(200, 180, 140), width=10)   # tape
