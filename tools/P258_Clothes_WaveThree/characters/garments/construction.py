"""Construction drawn into maps (S118 step 2): stitches, seam ridges, hems, pockets and belt loops of a pattern's
`construction` block, in the garment's atlas. Plain Python (numpy, Pillow, scipy), no Blender.

  maps = render(features, atlas, size=2048)      # {'height': mm, 'thread': 0..1, 'edge': 0..1}
  rgba = pack(maps, size)                        # (size, size, 4) uint8: R,G the detail normal's x,y; B the thread; A the cavity

`features` is what `panels.construction_of` made (flat coordinates of each panel, metres). `atlas(panel)` says where a
panel's flat box sits: (box_min (2,), scale (atlas units per metre), position (2,)), as finish.py packed it. The picture
is drawn at twice the size and brought down, so a 1.3 mm thread is a clean line.

The pixel is the unit the drawing is done in, and its size in the cloth is known (the atlas's scale), so a stitch is 3 mm
wherever the panel was packed. The height is in millimetres: a thread stands 0.25 mm, a felled seam 0.9 mm.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

SS = 2          # drawn at this many times the size
THREAD_H = 0.28  # mm, a stitch standing above the cloth


def catmull(pts, step):
    pts = np.asarray(pts, float)
    if len(pts) < 3:
        return pts
    P = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        n = max(2, int(np.linalg.norm(p2 - p1) / step))
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1])
    return np.array(out)


def offset(pts, d, centre):
    """The curve moved d toward `centre` (a point inside the panel)."""
    pts = np.asarray(pts, float)
    tang = np.gradient(pts, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1), 1e-9)[:, None]
    nrm = np.stack([-tang[:, 1], tang[:, 0]], 1)
    side = np.sign(((np.asarray(centre) - pts) * nrm).sum(1).mean()) or 1.0
    return pts + nrm * (d * side)


def resample(pts, step):
    """Points every `step` along a polyline: (k,2), and the unit tangent at each."""
    pts = np.asarray(pts, float)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    n = max(1, int(round(cum[-1] / step)))
    s = np.linspace(0, cum[-1], n + 1)
    q = np.stack([np.interp(s, cum, pts[:, 0]), np.interp(s, cum, pts[:, 1])], 1)
    t = np.gradient(q, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
    return q, t


class Sheet:
    """The three canvases of a garment, and the way flat metres become pixels."""

    def __init__(self, size, atlas):
        self.n = size * SS
        self.atlas = atlas
        self.h = np.zeros((self.n, self.n), np.float32)
        self.t = np.zeros((self.n, self.n), np.float32)

    def px(self, panel, pts):
        bmin, scale, pos = self.atlas(panel)
        a = (np.asarray(pts, float) - bmin) * scale + pos + 0.005
        return np.stack([a[..., 0] * self.n, (1.0 - a[..., 1]) * self.n], -1)

    def per_m(self, panel):
        return self.atlas(panel)[1] * self.n

    # ---- the drawing: each shape on a small canvas of its own, then onto the sheet -------------------------------
    def _canvas(self, pxs, pad):
        lo = np.floor(pxs.min(0) - pad).astype(int)
        hi = np.ceil(pxs.max(0) + pad).astype(int)
        lo = np.maximum(lo, 0)
        hi = np.minimum(hi, self.n)
        if (hi <= lo).any():
            return None
        return lo, hi

    def line(self, panel, pts, width_m, height, blur=0.0, layer="h", mode="max"):
        """A line of `width_m` metres: raised by `height` (mm) in the height layer, or 1.0 in the thread layer."""
        pxs = self.px(panel, pts)
        w = max(1.0, width_m * self.per_m(panel))
        box = self._canvas(pxs, w + 6 * blur + 4)
        if box is None:
            return
        lo, hi = box
        im = Image.new("F", (hi[0] - lo[0], hi[1] - lo[1]), 0.0)
        d = ImageDraw.Draw(im)
        p = [tuple(q) for q in (pxs - lo)]
        d.line(p, fill=float(height), width=int(round(w)), joint="curve")
        for q in (p[0], p[-1]):  # round the ends
            r = w / 2
            d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=float(height))
        a = np.asarray(im)
        if blur:
            a = gaussian_filter(a, blur)
        self._put(layer, lo, hi, a, mode)

    def poly(self, panel, pts, height, blur=0.0, layer="h", mode="max"):
        pxs = self.px(panel, pts)
        box = self._canvas(pxs, 6 * blur + 4)
        if box is None:
            return
        lo, hi = box
        im = Image.new("F", (hi[0] - lo[0], hi[1] - lo[1]), 0.0)
        ImageDraw.Draw(im).polygon([tuple(q) for q in (pxs - lo)], fill=float(height))
        a = np.asarray(im)
        if blur:
            a = gaussian_filter(a, blur)
        self._put(layer, lo, hi, a, mode)

    def _put(self, layer, lo, hi, a, mode):
        tgt = self.h if layer == "h" else self.t
        sl = tgt[lo[1]:hi[1], lo[0]:hi[0]]
        if mode == "max":
            np.maximum(sl, a, out=sl)
        else:
            sl += a


# ---- the kinds of construction ----------------------------------------------------------------------------------------

def stitch(sh, f):
    """A row of stitches along a curve. type single / double (two rows `gap` apart) / chain (a rope) / bartack."""
    pan = f["panel"]
    pts = catmull(f["pts"], 0.004)
    if f.get("offset"):
        pts = offset(pts, f["offset"], f["centre"])
    kind = f.get("type", "single")
    pitch = f.get("pitch", 0.0032 if kind != "chain" else 0.0042)
    wid = f.get("thread", 0.0013)
    rows = [0.0]
    if kind == "double":
        g = f.get("gap", 0.006)
        rows = [-g / 2, g / 2]
    q, t = resample(pts, pitch)
    nrm = np.stack([-t[:, 1], t[:, 0]], 1)
    for row in rows:
        c = q + nrm * row
        if kind == "chain":  # a rope: short strokes slanting alternately
            for k in range(len(c)):
                a = c[k] - t[k] * pitch * 0.5 + nrm[k] * wid * 0.45 * (1 if k % 2 else -1)
                b = c[k] + t[k] * pitch * 0.5 - nrm[k] * wid * 0.45 * (1 if k % 2 else -1)
                _dash(sh, pan, a, b, wid * 1.15)
        else:
            for k in range(len(c) - 1):
                a = c[k] + t[k] * pitch * 0.07
                b = c[k + 1] - t[k] * pitch * 0.07
                _dash(sh, pan, a, b, wid)


def _dash(sh, pan, a, b, wid):
    sh.line(pan, [a, b], wid, THREAD_H, blur=0.6)
    sh.line(pan, [a, b], wid * 0.8, 1.0, layer="t")


def bartack(sh, f):
    """A short dense zigzag across a point: `at`, `dir` (a flat direction), `length`, `width`."""
    pan = f["panel"]
    a = np.asarray(f["at"], float)
    d = np.asarray(f.get("dir", [0.0, 1.0]), float)
    d /= max(np.linalg.norm(d), 1e-9)
    n = np.array([-d[1], d[0]])
    L, W = f.get("length", 0.008), f.get("width", 0.002)
    for k in np.linspace(-L / 2, L / 2, 10):
        _dash(sh, pan, a + d * k - n * W / 2, a + d * k + n * W / 2, 0.0007)


def ridge(sh, f):
    """A soft raised line (a seam allowance, a folded edge): `width` m across, `height` mm."""
    pts = catmull(f["pts"], 0.004)
    if f.get("offset"):
        pts = offset(pts, f["offset"], f["centre"])
    w = f.get("width", 0.004)
    sh.line(f["panel"], pts, w * 0.55, f.get("height", 0.8), blur=max(1.0, 0.22 * w * sh.per_m(f["panel"])))


def patch(sh, f):
    """A piece sewn on (a pocket): a plateau `height` mm over the cloth, its edge a ridge, and the stitching round it."""
    pan = f["panel"]
    pts = np.asarray(f["pts"], float)
    h = f.get("height", 0.7)
    sh.poly(pan, pts, h, blur=max(1.2, 0.0012 * sh.per_m(pan)))
    ring = np.vstack([pts, pts[:1]])
    sh.line(pan, ring, 0.0016, h * 0.5, blur=1.2)
    s = f.get("stitch", "single")
    if s:
        inner = offset(np.vstack([pts, pts[:1]]), f.get("inset", 0.006), pts.mean(0))
        stitch(sh, {"panel": pan, "pts": inner, "type": s, "gap": f.get("gap", 0.004)})
    for row in f.get("hems", []):  # stitch lines across the top, (w offset from the top edge)
        pass


def loop(sh, f):
    """A belt loop: a strip `width` wide at `u` from w0 to w1, bar-tacked at both ends."""
    pan = f["panel"]
    u, w0, w1, wd = f["u"], f["w0"], f["w1"], f.get("width", 0.011)
    quad = [[u - wd / 2, w0], [u + wd / 2, w0], [u + wd / 2, w1], [u - wd / 2, w1]]
    sh.poly(pan, quad, f.get("height", 0.9), blur=max(1.2, 0.0010 * sh.per_m(pan)))
    for w in (w0 + 0.004, w1 - 0.004):
        bartack(sh, {"panel": pan, "at": [u, w], "dir": [1, 0], "length": wd * 0.85, "width": 0.0025})
    stitch(sh, {"panel": pan, "pts": [[u - wd / 2 + 0.002, w0], [u - wd / 2 + 0.002, w1]], "type": "single", "pitch": 0.003})
    stitch(sh, {"panel": pan, "pts": [[u + wd / 2 - 0.002, w0], [u + wd / 2 - 0.002, w1]], "type": "single", "pitch": 0.003})


def rib(sh, f):
    """A knitted band along a curve (a neck, a cuff, a waist band): fine ribs across it, the band's seam a ridge, its edge a roll.
    `pts` the band's outer edge, `width` the band across (towards the panel's `centre`), `pitch` between ribs."""
    pan = f["panel"]
    edge = catmull(f["pts"], 0.003)
    q, t = resample(edge, f.get("pitch", 0.0019))
    W = f.get("width", 0.014)
    inner = offset(q, W, f["centre"])
    h = f.get("height", 0.28)
    for a, b in zip(q, inner):
        sh.line(pan, [a, b], 0.00075, h, blur=0.5)
    far = offset(edge, W, f["centre"])
    sh.line(pan, far, 0.0030, f.get("seam", 0.6), blur=1.2)   # where the band is sewn on
    sh.line(pan, edge, 0.0024, f.get("roll", 0.45), blur=1.0)  # the folded edge
    if f.get("stitch", "double"):
        stitch(sh, {"panel": pan, "pts": offset(edge, W + 0.0045, f["centre"]), "type": f.get("stitch", "double"), "gap": 0.0035})


def buttonhole(sh, f):
    """A worked buttonhole: a dense oval of thread, `length` m along `dir`."""
    L = f.get("length", 0.011)
    d = np.asarray(f.get("dir", [1.0, 0.0]), float)
    d /= max(np.linalg.norm(d), 1e-9)
    bartack(sh, {"panel": f["panel"], "at": f["at"], "dir": d.tolist(), "length": L, "width": 0.0034})
    n = np.array([-d[1], d[0]])
    a = np.asarray(f["at"], float)
    sh.line(f["panel"], [a - d * L * 0.5, a + d * L * 0.5], 0.0008, 0.0, blur=0.5)


KINDS = {"stitch": stitch, "bartack": bartack, "ridge": ridge, "patch": patch, "loop": loop, "rib": rib, "buttonhole": buttonhole}


def render(features, atlas, size=2048):
    sh = Sheet(size, atlas)
    for f in features:
        k = KINDS.get(f.get("kind"))
        if k:
            k(sh, f)
    def down(a):
        return np.asarray(Image.fromarray(a, "F").resize((size, size), Image.BOX))
    return {"height": down(sh.h), "thread": np.clip(down(sh.t), 0, 1), "mm_per_px": None}


def pack(maps, size, mm_per_px, strength=1.0):
    """RGBA8: R,G the detail normal's x,y (OpenGL, flat = 128), B the thread, A the cavity beside what stands up."""
    h = maps["height"]
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 / mm_per_px
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 / mm_per_px  # down the picture; v runs up it
    n = np.stack([-gx * strength, gy * strength, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    cav = np.clip((gaussian_filter(h, 2.5) - h) / 0.35, 0, 1) * 0.85
    out = np.zeros((size, size, 4), np.uint8)
    out[..., 0] = np.clip((n[..., 0] * 0.5 + 0.5) * 255 + 0.5, 0, 255)
    out[..., 1] = np.clip((n[..., 1] * 0.5 + 0.5) * 255 + 0.5, 0, 255)
    out[..., 2] = np.clip(maps["thread"] * 255 + 0.5, 0, 255)
    out[..., 3] = np.clip((1.0 - cav) * 255 + 0.5, 0, 255)
    return out
