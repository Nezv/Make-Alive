"""The vehicles' surfaces (P319b), loaded by atlas.py as a plugin (register, draw, extra_textures): the trim cells redrawn
with depth (supersampled, so edges are crisp), after atlas.py's own plain versions and before the families' add-ons.

Cells redrawn (same names, same rectangles, same ORM meaning: R occlusion, G roughness, B metallic, A paint mask 0):
  chrome, rubber, black_plastic, grille, headlamp, taillamp, amber, plate, tread, wheel_disc, rim_burnt, taxi_sign,
  lightbar, glass_dark, steel.
Plus T_VehicleDetail.png (1024, tiles once per 0.8 m on UV0): R, G a tangent-space normal (orange peel + a slow body
waviness, so a clear coat catches the sky unevenly), B fine scratches, A metallic flake noise.
The draw order inside a cell is the picture: dark base, lit shapes over it, edges last."""
import math

S = 3   # supersampling


def register(at):
    pass


def _np():
    import numpy as np
    return np


class Cell:
    """One atlas cell drawn at S times its size (RGB colour, RGB orm), pasted back downsampled with alpha 0 (a trim cell)."""

    def __init__(self, at, a, name):
        from PIL import Image, ImageDraw
        self.at, self.a, self.name = at, a, name
        x0, y0, x1, y1 = at.PX[name]
        self.x0, self.y0, self.w, self.h = x0, y0, x1 - x0, y1 - y0
        self.d = Image.new("RGB", (self.w * S, self.h * S), (128, 128, 128))
        self.o = Image.new("RGB", (self.w * S, self.h * S), (255, 140, 0))
        self.dd, self.od = ImageDraw.Draw(self.d), ImageDraw.Draw(self.o)

    def px(self, fx0, fy0, fx1, fy1):
        return [fx0 * self.w * S, fy0 * self.h * S, fx1 * self.w * S - 1, fy1 * self.h * S - 1]

    def shape(self, kind, box, rgb, rough, metal, ao=255, radius=0, width=0, outline=None):
        """kind rect | round | ellipse; box in cell fractions."""
        b = self.px(*box)
        r = radius * S
        fo = (int(ao), int(rough * 255), int(metal * 255))
        for dr, col in ((self.dd, tuple(int(c) for c in rgb)), (self.od, fo)):
            if kind == "rect":
                dr.rectangle(b, fill=col)
            elif kind == "round":
                dr.rounded_rectangle(b, radius=r, fill=col)
            else:
                dr.ellipse(b, fill=col)

    def grad(self, kind, box, fn, rough=0.3, metal=0.0, ao=255, radius=0, rough_fn=None, ao_fn=None):
        """A gradient fill: fn(u, v) -> (n, m, 3) colours 0..255 for u, v in 0..1 across the box, clipped to the shape."""
        np = _np()
        from PIL import Image, ImageDraw
        b = [int(round(v)) for v in self.px(*box)]
        wpx, hpx = max(b[2] - b[0] + 1, 1), max(b[3] - b[1] + 1, 1)
        v, u = np.mgrid[0:hpx, 0:wpx]
        u = (u + 0.5) / wpx
        v = (v + 0.5) / hpx
        col = np.clip(fn(u, v), 0, 255).astype("uint8")
        mask = Image.new("L", (wpx, hpx), 0)
        md = ImageDraw.Draw(mask)
        if kind == "round":
            md.rounded_rectangle([0, 0, wpx - 1, hpx - 1], radius=radius * S, fill=255)
        elif kind == "ellipse":
            md.ellipse([0, 0, wpx - 1, hpx - 1], fill=255)
        else:
            md.rectangle([0, 0, wpx - 1, hpx - 1], fill=255)
        self.d.paste(Image.fromarray(col, "RGB"), (b[0], b[1]), mask)
        rg = rough_fn(u, v) if rough_fn else np.full(u.shape, rough)
        ag = ao_fn(u, v) if ao_fn else np.full(u.shape, ao / 255.0)
        orm = np.stack([np.clip(ag, 0, 1) * 255, np.clip(rg, 0, 1) * 255, np.full(u.shape, metal * 255)], -1).astype("uint8")
        self.o.paste(Image.fromarray(orm, "RGB"), (b[0], b[1]), mask)

    def line(self, p0, p1, rgb, rough, metal, ao=255, width=1):
        pts = [(p0[0] * self.w * S, p0[1] * self.h * S), (p1[0] * self.w * S, p1[1] * self.h * S)]
        self.dd.line(pts, fill=tuple(int(c) for c in rgb), width=max(int(width * S), 1))
        self.od.line(pts, fill=(int(ao), int(rough * 255), int(metal * 255)), width=max(int(width * S), 1))

    def commit(self):
        from PIL import Image
        d = self.d.resize((self.w, self.h), Image.LANCZOS)
        o = self.o.resize((self.w, self.h), Image.LANCZOS)
        zero = Image.new("L", (self.w, self.h), 0)
        self.a.d_img.paste(Image.merge("RGBA", (*d.split(), zero)), (self.x0, self.y0))
        self.a.orm_img.paste(Image.merge("RGBA", (*o.split(), zero)), (self.x0, self.y0))


def _speckle(shape, seed, amount):
    np = _np()
    rng = np.random.default_rng(seed)
    return 1.0 + (rng.random(shape) - 0.5) * 2 * amount


def _lerp(a, b, t):
    return a + (b - a) * t


def _col(c, shape):
    np = _np()
    return np.stack([np.full(shape, float(v)) for v in c], -1)


# ------------------------------------------------------------------ the cells

def chrome(at, a):
    np = _np()
    c = Cell(at, a, "chrome")
    noise = at._noise(256, 6, 31)[: c.h * S // S, :]

    def fn(u, v):
        # a polished bumper: bright sky above, a dark horizon band, warmer ground below, a thin hot line
        sky = 232 - 40 * v
        band = np.exp(-((v - 0.52) / 0.08) ** 2)
        g = sky - 120 * band + 28 * np.exp(-((v - 0.80) / 0.05) ** 2)
        g = g * (0.97 + 0.06 * np.interp(u * 255, np.arange(256), noise[0]))
        return np.stack([g, g, g + 4], -1)
    c.grad("rect", (0, 0, 1, 1), fn, rough=0.15, metal=1.0,
           rough_fn=lambda u, v: 0.13 + 0.05 * np.abs(np.sin(u * 40)) * 0.3 + 0.0 * v)
    c.commit()


def rubber(at, a):
    np = _np()
    c = Cell(at, a, "rubber")
    sp = _speckle((c.h * S, c.w * S), 5, 0.10)

    def fn(u, v):
        base = 24 + 5 * np.sin(v * 8)
        g = base * sp[: v.shape[0], : v.shape[1]]
        return np.stack([g, g, g * 0.98], -1)
    c.grad("rect", (0, 0, 1, 1), fn, rough=0.82, metal=0.0, ao_fn=lambda u, v: 0.92 + 0.0 * u)
    c.commit()


def black_plastic(at, a):
    np = _np()
    c = Cell(at, a, "black_plastic")
    sp = _speckle((c.h * S, c.w * S), 6, 0.06)

    def fn(u, v):
        g = (34 + 6 * v) * sp[: v.shape[0], : v.shape[1]]
        return np.stack([g, g, g * 1.02], -1)
    c.grad("rect", (0, 0, 1, 1), fn, rough=0.52, metal=0.0)
    c.commit()


def grille(at, a):
    np = _np()
    c = Cell(at, a, "grille")
    c.shape("rect", (0, 0, 1, 1), (8, 8, 9), 0.7, 0.0, ao=120)
    # egg-crate: a recess (low occlusion) crossed by bars with a bright top edge and a dark underside
    for i in range(1, 15):
        x = i / 15
        c.shape("rect", (x - 0.014, 0.08, x + 0.014, 0.92), (78, 78, 80), 0.32, 0.9, ao=255)
        c.shape("rect", (x - 0.014, 0.08, x - 0.006, 0.92), (150, 150, 152), 0.25, 1.0)
        c.shape("rect", (x + 0.008, 0.08, x + 0.014, 0.92), (34, 34, 36), 0.5, 0.6, ao=160)
    for j in range(1, 4):
        y = j / 4
        c.shape("rect", (0.03, y - 0.05, 0.97, y + 0.05), (90, 90, 92), 0.30, 0.9)
        c.shape("rect", (0.03, y - 0.05, 0.97, y - 0.032), (170, 170, 172), 0.22, 1.0)
        c.shape("rect", (0.03, y + 0.035, 0.97, y + 0.05), (30, 30, 32), 0.5, 0.6, ao=150)
    # chrome frame with a bevel
    for box in ((0, 0, 1, 0.08), (0, 0.92, 1, 1), (0, 0, 0.03, 1), (0.97, 0, 1, 1)):
        c.shape("rect", box, (196, 196, 198), 0.16, 1.0)
    c.shape("rect", (0, 0, 1, 0.012), (240, 240, 242), 0.1, 1.0)
    c.shape("rect", (0, 0.07, 1, 0.08), (60, 60, 62), 0.4, 1.0, ao=140)
    c.commit()


def _lamp_lens(c, box, rim, lens_fn, radius=14, rim_w=0.0):
    c.shape("round", box, rim, 0.2, 1.0, radius=radius)
    x0, y0, x1, y1 = box
    mx, my = (x1 - x0) * 0.07, (y1 - y0) * 0.09
    c.grad("round", (x0 + mx, y0 + my, x1 - mx, y1 - my), lens_fn, rough=0.06, metal=0.0, radius=max(radius - 6, 2))


def headlamp(at, a):
    np = _np()
    c = Cell(at, a, "headlamp")
    c.shape("rect", (0, 0, 1, 1), (150, 150, 152), 0.2, 1.0)
    c.shape("rect", (0, 0, 1, 0.04), (230, 230, 232), 0.12, 1.0)

    def lens(u, v):
        # reflector bowl: a hot bulb in the middle, a bowl falling off to the rim, fine lens flutes over it
        r = np.sqrt(((u - 0.5) / 0.5) ** 2 + ((v - 0.5) / 0.5) ** 2)
        bowl = np.clip(1.0 - r, 0, 1)
        g = 70 + 150 * bowl ** 1.6 + 35 * np.exp(-(r / 0.16) ** 2)
        g = g * (0.94 + 0.06 * np.cos(u * 95))
        # a sharp specular arc up left
        arc = np.exp(-(((u - 0.3) ** 2 + (v - 0.3) ** 2) ** 0.5 - 0.22) ** 2 / 0.0007) * (u < 0.45) * (v < 0.45)
        g = g + 55 * arc
        return np.stack([g * 0.97, g * 0.98, g * 0.92], -1)
    for fx in (0.05, 0.53):
        _lamp_lens(c, (fx, 0.10, fx + 0.42, 0.90), (190, 190, 192), lens, radius=18)
    c.commit()


def taillamp(at, a):
    np = _np()
    c = Cell(at, a, "taillamp")
    c.shape("rect", (0, 0, 1, 1), (36, 36, 38), 0.4, 0.6)
    c.shape("rect", (0, 0, 1, 0.05), (150, 150, 152), 0.2, 1.0)
    c.shape("rect", (0, 0.95, 1, 1), (150, 150, 152), 0.2, 1.0)

    def red(u, v):
        # deep red, ribbed vertically, lighter round the bulb, a dark seam at the edges
        r = np.sqrt(((u - 0.5) / 0.5) ** 2 + ((v - 0.5) / 0.5) ** 2)
        k = 0.55 + 0.45 * np.clip(1.0 - r, 0, 1) ** 1.2
        rib = 0.92 + 0.08 * np.cos(u * 70)
        spec = 70 * np.exp(-(((u - 0.28) ** 2 + (v - 0.28) ** 2) ** 0.5 - 0.20) ** 2 / 0.004)
        return np.stack([(170 * k + 20) * rib + spec, (14 + 6 * k) * rib + spec * 0.4, (12 + 6 * k) * rib + spec * 0.4], -1)

    def clear(u, v):
        r = np.sqrt(((u - 0.5) / 0.5) ** 2 + ((v - 0.5) / 0.5) ** 2)
        g = 120 + 120 * np.clip(1.0 - r, 0, 1) ** 1.5
        return np.stack([g, g, g * 0.96], -1)
    for k in range(3):
        c.shape("round", (0.02 + k * 0.25, 0.09, 0.265 + k * 0.25, 0.91), (60, 12, 10), 0.3, 0.2, radius=6)
        c.grad("round", (0.035 + k * 0.25, 0.15, 0.25 + k * 0.25, 0.85), red, rough=0.07, radius=4)
    c.shape("round", (0.785, 0.09, 0.98, 0.91), (190, 190, 190), 0.2, 0.8, radius=6)
    c.grad("round", (0.80, 0.15, 0.965, 0.85), clear, rough=0.06, radius=4)
    c.commit()


def amber(at, a):
    np = _np()
    c = Cell(at, a, "amber")
    c.shape("rect", (0, 0, 1, 1), (150, 150, 150), 0.2, 1.0)

    def lens(u, v):
        r = np.sqrt(((u - 0.5) / 0.5) ** 2 + ((v - 0.5) / 0.5) ** 2)
        k = 0.6 + 0.4 * np.clip(1 - r, 0, 1)
        return np.stack([225 * k, 118 * k, 14 * k], -1)
    c.grad("rect", (0.04, 0.12, 0.96, 0.88), lens, rough=0.06)
    c.commit()


def plate(at, a):
    np = _np()
    from PIL import Image, ImageDraw
    c = Cell(at, a, "plate")
    sp = _speckle((c.h * S, c.w * S), 8, 0.03)

    def fn(u, v):
        g = np.stack([218 + 0 * u, 216 + 0 * u, 200 + 0 * u], -1) * sp[: u.shape[0], : u.shape[1], None]
        return g
    c.grad("rect", (0, 0, 1, 1), fn, rough=0.45, metal=0.0)
    # embossed border: a dark line and a light line beside it
    c.shape("round", (0.02, 0.02, 0.98, 0.98), (60, 66, 100), 0.5, 0.0, radius=10)
    c.shape("round", (0.055, 0.055, 0.945, 0.945), (222, 220, 204), 0.5, 0.0, radius=6)
    for fx in (0.10, 0.90):
        c.shape("ellipse", (fx - 0.025, 0.10, fx + 0.025, 0.10 + 0.05), (140, 140, 138), 0.3, 1.0)
        c.shape("ellipse", (fx - 0.025, 0.85, fx + 0.025, 0.85 + 0.05), (140, 140, 138), 0.3, 1.0)
    c.commit()
    # lettering, drawn after the downsample so it stays sharp (the same words as before)
    x0, y0, x1, y1 = at.PX["plate"]
    at.draw_text_fit(a, (x0 + 22, y0 + 18, x1 - 22, y0 + 64), "BARKHEAD", (46, 56, 100), alpha=0)
    at.draw_text_fit(a, (x0 + 18, y0 + 72, x1 - 18, y1 - 34), "4KD 219", (22, 22, 28), alpha=0)


def tread(at, a):
    np = _np()
    c = Cell(at, a, "tread")
    sp = _speckle((c.h * S, c.w * S), 9, 0.10)

    def fn(u, v):
        g = 22 * sp[: u.shape[0], : u.shape[1]]
        return np.stack([g, g, g], -1)
    c.grad("rect", (0, 0, 1, 1), fn, rough=0.88, metal=0.0, ao_fn=lambda u, v: 0.6 + 0.0 * u)
    for i in range(16):
        for fx0, fx1 in ((0.06, 0.44), (0.56, 0.94)):
            off = 0.03 if fx0 < 0.5 else 0.0
            y0 = i / 16 + off
            c.shape("rect", (fx0, y0, fx1, y0 + 0.034), (30, 30, 30), 0.9, 0.0, ao=255)
            c.shape("rect", (fx0, y0, fx1, y0 + 0.008), (46, 46, 46), 0.9, 0.0, ao=255)
    c.shape("rect", (0.47, 0.0, 0.53, 1.0), (10, 10, 10), 0.95, 0.0, ao=90)
    c.commit()


def wheel_disc(at, a, burnt=False):
    np = _np()
    c = Cell(at, a, "rim_burnt" if burnt else "wheel_disc")
    w, h = c.w * S, c.h * S
    cx, cy = w / 2, h / 2
    R = min(w, h) / 2 - 2 * S

    def radial(fn):
        def f(u, v):
            r = np.sqrt(((u - 0.5) * w) ** 2 + ((v - 0.5) * h) ** 2) / R
            ang = np.arctan2((v - 0.5) * h, (u - 0.5) * w)
            return fn(r, ang)
        return f
    noise = at._noise(256, 10, 77)

    def colour(r, ang):
        n = noise[(np.clip(r, 0, 1) * 120).astype(int) % 256, ((ang + math.pi) / (2 * math.pi) * 255).astype(int) % 256]
        if burnt:
            # no tyre: a rusted dish, bare steel at the rim
            t = np.clip((r - 0.30) / 0.7, 0, 1)
            base = np.stack([_lerp(92, 66, t) * (0.6 + 0.7 * n), _lerp(58, 40, t) * (0.6 + 0.7 * n), _lerp(36, 28, t) * (0.6 + 0.6 * n)], -1)
            return base
        tyre = np.stack([24 + 6 * np.cos(r * 70), 24 + 6 * np.cos(r * 70), 24 + 6 * np.cos(r * 70)], -1)
        # the tyre's raised rim ring and a faint lettering ring
        ring = np.exp(-((r - 0.80) / 0.012) ** 2)[..., None] * np.array([30.0, 30, 30])
        text = (np.exp(-((r - 0.84) / 0.025) ** 2) * (0.5 + 0.5 * np.sign(np.sin(ang * 22))))[..., None] * np.array([20.0, 20, 20])
        steel = np.stack([_lerp(120, 72, np.clip((r - 0.30) / 0.4, 0, 1))] * 3, -1) * (0.9 + 0.2 * n[..., None])
        steel[..., 2] *= 1.02
        out = np.where((r < 0.70)[..., None], steel, tyre + ring + text)
        # a lighter lip where the wheel meets the tyre, a dark groove under it
        lip = np.exp(-((r - 0.70) / 0.015) ** 2)[..., None] * np.array([70.0, 72, 74])
        groove = np.exp(-((r - 0.725) / 0.012) ** 2)[..., None] * -14.0
        out = out + lip + groove
        # chrome hub cap
        cap = (r < 0.28)[..., None]
        hub = np.stack([_lerp(210, 120, np.clip(r / 0.28, 0, 1)) + 30 * np.cos(ang + 1.0) * (r > 0.12)] * 3, -1)
        return np.where(cap, hub, out)

    def rough_fn(u, v):
        r = np.sqrt(((u - 0.5) * w) ** 2 + ((v - 0.5) * h) ** 2) / R
        if burnt:
            return 0.88 + 0.0 * r
        return np.where(r < 0.28, 0.18, np.where(r < 0.70, 0.5, 0.86))

    def ao_fn(u, v):
        r = np.sqrt(((u - 0.5) * w) ** 2 + ((v - 0.5) * h) ** 2) / R
        return 0.45 + 0.55 * np.clip(np.abs(r - 0.72) / 0.05, 0, 1) ** 0.5
    c.grad("rect", (0, 0, 1, 1), radial(colour), rough=0.8, metal=0.0, rough_fn=rough_fn, ao_fn=ao_fn)
    # metallic parts: the steel wheel and the cap (B channel), painted straight into the orm image
    if not burnt:
        for rr, m in ((0.70, 0.55), (0.28, 1.0)):
            c.od.ellipse([cx - R * rr, cy - R * rr, cx + R * rr, cy + R * rr],
                         fill=(255, int((0.18 if rr < 0.5 else 0.5) * 255), int(m * 255)))
    else:
        c.od.ellipse([cx - R * 0.70, cy - R * 0.70, cx + R * 0.70, cy + R * 0.70], fill=(255, int(0.88 * 255), int(0.45 * 255)))
    # lug nuts and vent slots
    for k in range(5):
        ang = 2 * math.pi * k / 5 + 0.3
        px, py = cx + math.cos(ang) * R * 0.20, cy + math.sin(ang) * R * 0.20
        rr = R * 0.045
        c.dd.ellipse([px - rr, py - rr, px + rr, py + rr], fill=(60, 60, 62))
        c.dd.ellipse([px - rr * 0.6, py - rr * 0.6 - rr * 0.2, px + rr * 0.6, py + rr * 0.6 - rr * 0.2], fill=(150, 150, 152))
        c.od.ellipse([px - rr, py - rr, px + rr, py + rr], fill=(170, int(0.3 * 255), 255))
    for k in range(8):
        ang = 2 * math.pi * (k + 0.5) / 8
        px, py = cx + math.cos(ang) * R * 0.52, cy + math.sin(ang) * R * 0.52
        rr = R * 0.055
        c.dd.ellipse([px - rr, py - rr * 1.3, px + rr, py + rr * 1.3], fill=(8, 8, 8))
        c.od.ellipse([px - rr, py - rr * 1.3, px + rr, py + rr * 1.3], fill=(40, 200, 0))
    c.commit()


def taxi_sign(at, a):
    np = _np()
    c = Cell(at, a, "taxi_sign")
    c.shape("rect", (0, 0, 1, 1), (14, 14, 14), 0.4, 0.0)

    def lens(u, v):
        k = 0.82 + 0.18 * np.sin(np.clip(v, 0, 1) * math.pi)
        return np.stack([240 * k, 184 * k, 26 * k], -1)
    c.grad("round", (0.02, 0.06, 0.98, 0.94), lens, rough=0.22, radius=8)
    c.commit()
    x0, y0, x1, y1 = at.PX["taxi_sign"]
    at.draw_text_fit(a, (x0 + 30, y0 + 40, x1 - 30, y1 - 40), "TAXI", (14, 14, 14), alpha=0)


def lightbar(at, a):
    np = _np()
    c = Cell(at, a, "lightbar")
    c.shape("rect", (0, 0, 1, 1), (22, 22, 24), 0.4, 0.4)

    def mk(base):
        def lens(u, v):
            r = np.abs(v - 0.5) * 2
            k = 0.45 + 0.55 * (1 - r ** 2) * (0.85 + 0.15 * np.cos(u * 90))
            return np.stack([base[0] * k, base[1] * k, base[2] * k], -1)
        return lens
    for box, col in (((0.012, 0.10, 0.395, 0.90), (30, 70, 215)), ((0.41, 0.10, 0.59, 0.90), (225, 225, 225)),
                     ((0.605, 0.10, 0.988, 0.90), (215, 26, 26))):
        c.grad("round", box, mk(col), rough=0.06, radius=8)
    c.commit()


def glass_dark(at, a):
    np = _np()
    c = Cell(at, a, "glass_dark")
    c.grad("rect", (0, 0, 1, 1), lambda u, v: np.stack([10 + 8 * v, 12 + 8 * v, 14 + 9 * v], -1), rough=0.06, metal=0.0)
    c.commit()


def steel(at, a):
    np = _np()
    c = Cell(at, a, "steel")
    noise = at._noise(256, 4, 41)[: c.h, : c.w]
    big = np.kron(noise, np.ones((S, S)))[: c.h * S, : c.w * S]

    def fn(u, v):
        g = 82 + 34 * (big[: u.shape[0], : u.shape[1]] - 0.5)
        return np.stack([g, g * 0.98, g * 0.94], -1)
    c.grad("rect", (0, 0, 1, 1), fn, rough=0.48, metal=1.0, rough_fn=lambda u, v: 0.42 + 0.2 * big[: u.shape[0], : u.shape[1]])
    c.commit()


# ------------------------------------------------------------------ paint detail

def extra_textures(out, at):
    np = _np()
    from PIL import Image, ImageDraw
    n = 1024
    peel = at._noise(n, 150, 51, 3)                      # ~7 px blobs: orange peel
    wave = at._noise(n, 6, 52, 2)                        # slow body waviness (about 20 cm across)
    mid = at._noise(n, 40, 53, 2)
    h = (peel - 0.5) * 0.7 + (mid - 0.5) * 0.9 + (wave - 0.5) * 3.2
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5      # wrapping, so the tile tiles
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    k = 3.5
    nx, ny = -gx * k, -gy * k
    nz = np.ones_like(nx)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny = nx / ln, ny / ln
    scr = Image.new("L", (n, n), 0)
    sd = ImageDraw.Draw(scr)
    rng = np.random.default_rng(54)
    for _ in range(120):                                  # fine hairline scratches, mostly one way (a cloth's)
        x, y = rng.integers(0, n, 2)
        ang = rng.normal(0.35, 0.5)
        ln_ = rng.integers(30, 180)
        x2, y2 = x + math.cos(ang) * ln_, y + math.sin(ang) * ln_
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                sd.line([(x + ox, y + oy), (x2 + ox, y2 + oy)], fill=int(rng.integers(120, 255)), width=1)
    flake = np.random.default_rng(55).random((n, n)) ** 3
    rgba = np.stack([0.5 + 0.5 * nx, 0.5 + 0.5 * ny, np.asarray(scr, float) / 255.0, flake], -1)
    Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype("uint8"), "RGBA").save(out / "T_VehicleDetail.png")


def draw(a, at):
    for fn in (chrome, rubber, black_plastic, grille, headlamp, taillamp, amber, plate, tread, taxi_sign, lightbar,
               glass_dark, steel):
        fn(at, a)
    wheel_disc(at, a, burnt=False)
    wheel_disc(at, a, burnt=True)
