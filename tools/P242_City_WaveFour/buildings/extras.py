"""P370: what houses, shops and landmarks carry besides four walls: gable roofs, porches, chimneys, a steeple, a cinema's
marquee, a petrol station's canopy and pumps. Plain Python; exterior.py draws with it, collision.py asks for the solids.

A spec lists them in `extras`: [{"kind": "porch", ...}]. Lengths in metres, u along the named edge, x/y in lot space.
    gable(b, G, X)            the roof of roof.kind "gable" (a rectangle; `ridge` "x" or "y", else along the longer side)
    build(b, G, X, far)       draws every extra; `far`: the plain version for the far mesh
    solids(spec)              [(x0, y0, x1, y1, z0, z1)] what stops a body
    ramps(spec, openings)     [(low4, high4)] the ways up onto porches and porticos
"""
import math

PAVE = -0.30
ROAD = -0.45


def gable_plan(spec):
    """(ridge axis, half span, rise, bbox) of a gable roof."""
    xs, ys = [p[0] for p in spec["footprint"]], [p[1] for p in spec["footprint"]]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    roof = spec["roof"]
    axis = roof.get("ridge") or ("x" if x1 - x0 >= y1 - y0 else "y")
    half = (y1 - y0) / 2 if axis == "x" else (x1 - x0) / 2
    return axis, half, half * math.tan(math.radians(float(roof.get("pitch") or 35.0))), (x0, y0, x1, y1)


def gable(b, G, X, far=False):
    axis, half, rise, (x0, y0, x1, y1) = gable_plan(b.spec)
    fr = X.Frame((x0, y0), (x1, y0)) if axis == "x" else X.Frame((x0, y1), (x0, y0))
    g, gt, gm = G["roof"], G["trim"], G["metal"]
    clear = max(0.1, min(b.clear) - 0.2)
    eave, over = min(float(b.roof.get("eave") or 0.45), clear), min(float(b.roof.get("over") or 0.35), clear)
    t, tp = 0.16, rise / half
    z = b.wall_top + t
    top = z + rise
    for near, far_o in ((eave, -half), (-(2 * half + eave), -half)):
        low = z - eave * tp
        g.extrude(fr, [(near, low), (far_o, top), (far_o, top - t), (near, low - t)], -over, fr.L + over, "roof")
        if far:
            continue
        rows = int((half + eave) / math.cos(math.atan(tp)) / 0.7)
        for k in range(1, rows):                                       # courses: shallow steps along the eaves
            o = near + (far_o - near) * k / rows
            s = 0.05 if near > far_o else -0.05
            zz = low + (top - low) * k / rows
            g.extrude(fr, [(o + s, zz - abs(s) * tp + 0.03), (o, zz + 0.03), (o, zz - 0.01), (o + s, zz - abs(s) * tp - 0.01)],
                      -over, fr.L + over, "roof")
        gm.beam(fr.p(-over, near + (0.06 if near > far_o else -0.06), low - 0.05),
                fr.p(fr.L + over, near + (0.06 if near > far_o else -0.06), low - 0.05), 0.12, 0.1, "metal")
        for u in (-over - 0.02, fr.L + over + 0.02):                   # barge boards
            gt.beam(fr.p(u, near, low - t / 2), fr.p(u, far_o, top - t / 2), 0.05, 0.26, "wall_alt")
    for u, way in ((0.0, -1), (fr.L, 1)):                              # the gable walls
        G["walls" if not far else "roof"].part()
        G["walls" if not far else "roof"].face_out(
            [fr.p(u, 0, b.wall_top - 0.01), fr.p(u, -2 * half, b.wall_top - 0.01), fr.p(u, -half, b.wall_top + rise)],
            (fr.t[0] * way, fr.t[1] * way, 0), "wall")
        if rise > 1.7:                                                 # a round-topped attic light, dark
            f2 = X.Frame(fr.p(u, 0, 0)[:2], fr.p(u, -2 * half, 0)[:2]) if way > 0 else \
                X.Frame(fr.p(u, -2 * half, 0)[:2], fr.p(u, 0, 0)[:2])
            s, zz = 0.42, b.wall_top + 0.45
            gt.ebox(f2, half - s - 0.08, half + s + 0.08, 0.0, 0.05, zz - 0.08, zz + 1.0, "wall_alt", skip=("back",))
            gt.ebox(f2, half - s, half + s, 0.05, 0.06, zz, zz + 0.92, "glass", skip=("back",))
    if not far:
        gt.beam(fr.p(-over, -half, top + 0.03), fr.p(fr.L + over, -half, top + 0.03), 0.22, 0.1, "wall_alt")
        for u in (0.18, fr.L - 0.18):
            gm.pipe(fr.p(u, 0.08, b.wall_top - 0.1), fr.p(u, 0.08, PAVE), 0.045, "metal", n=6, caps=(False, False))
    b.ridge_z = top


# ------------------------------------------------------------------------------------------------- the list

def _edge(spec, e):
    a, c = spec["footprint"][e], spec["footprint"][(e + 1) % len(spec["footprint"])]
    n = math.dist(a, c)
    t = ((c[0] - a[0]) / n, (c[1] - a[1]) / n)
    return a, t, (t[1], -t[0]), n


def _box(spec, e, u0, u1, o0, o1, z0, z1):
    a, t, n, _ = _edge(spec, e)
    ps = [(a[0] + u * t[0] + o * n[0], a[1] + u * t[1] + o * n[1]) for u in (u0, u1) for o in (o0, o1)]
    xs, ys = [p[0] for p in ps], [p[1] for p in ps]
    return (min(xs), min(ys), max(xs), max(ys), z0, z1)


def _posts(x):
    n = max(2, int(x.get("n") or round((x["u1"] - x["u0"]) / 2.4) + 1))
    return [x["u0"] + 0.16 + i * (x["u1"] - x["u0"] - 0.32) / (n - 1) for i in range(n)]


def _pumps(x):
    """Pump islands under a canopy: [(cx, cy)] of each pump, islands along x."""
    n = int(x.get("pumps", 4))
    w = x["x1"] - x["x0"]
    cy = (x["y0"] + x["y1"]) / 2
    return [(x["x0"] + w * (i + 0.5) / n, cy) for i in range(n)]


def _legs(x):
    cy = (x["y0"] + x["y1"]) / 2
    return [(x["x0"] + 1.2, cy), (x["x1"] - 1.2, cy)]


def porches(spec):
    """[(edge, u0, u1, depth)] of the raised decks doors open onto."""
    return [(x.get("edge", 0), x["u0"], x["u1"], x["d"]) for x in spec.get("extras") or () if x["kind"] in ("porch", "portico")]


def solids(spec):
    out = []
    for x in spec.get("extras") or ():
        k = x["kind"]
        if k in ("porch", "portico"):
            out.append(_box(spec, x.get("edge", 0), x["u0"], x["u1"], 0.0, x["d"], ROAD - 0.1, 0.0))
            r = 0.09 if k == "porch" else 0.32
            out += [_box(spec, x.get("edge", 0), u - r, u + r, x["d"] - 0.12 - 2 * r, x["d"] - 0.12, 0.0, x["h"]) for u in _posts(x)]
        elif k == "canopy":
            out += [(cx - 0.2, cy - 0.2, cx + 0.2, cy + 0.2, PAVE, x["h"]) for cx, cy in _legs(x)]
            out += [(cx - 0.45, cy - 0.3, cx + 0.45, cy + 0.3, PAVE, 1.5) for cx, cy in _pumps(x)]
        elif k == "pylon":
            out.append((x["x"] - 0.2, x["y"] - 0.2, x["x"] + 0.2, x["y"] + 0.2, PAVE, x["h"]))
        elif k == "silo":
            r = x["r"] * 0.9
            out.append((x["x"] - r, x["y"] - r, x["x"] + r, x["y"] + r, PAVE, x["h"]))
        elif k == "hoarding":
            w, d = spec["lot"]["w"], spec["lot"]["d"]
            gap = x.get("gap", 5.0)
            y = 0.5
            out += [(0.4, y, w / 2 - gap / 2, y + 0.08, PAVE, 2.1), (w / 2 + gap / 2, y, w - 0.4, y + 0.08, PAVE, 2.1),
                    (0.4, y, 0.48, d - 0.4, PAVE, 2.1), (w - 0.48, y, w - 0.4, d - 0.4, PAVE, 2.1)]
    return out


def ramps(spec, openings):
    """A slope up onto each porch or portico in front of its doors, as (four low corners, four high corners)."""
    out = []
    for x in spec.get("extras") or ():
        if x["kind"] not in ("porch", "portico"):
            continue
        e = x.get("edge", 0)
        a, t, n, _ = _edge(spec, e)

        def p(u, o, z):
            return (a[0] + u * t[0] + o * n[0], a[1] + u * t[1] + o * n[1], z)
        d, run = x["d"], 1.25
        for o in openings:
            if o["edge"] == e and o["floor"] == 0 and o["kind"] in ("door", "shopfront") \
                    and x["u0"] - 0.1 <= o["u"] and o["u"] + o["w"] <= x["u1"] + 0.1:
                u0, u1 = o["u"] - 0.3, o["u"] + o["w"] + 0.3
                ring = [(u0, d - 0.05), (u0, d + run), (u1, d + run), (u1, d - 0.05)]
                out.append(([p(u, q, ROAD - 0.1) for u, q in ring], [p(u, q, 0.0 if q < d else ROAD) for u, q in ring]))
    return out


def build(b, G, X, far=False):
    """Every extra of the building. `far`: only what shows from a hundred metres."""
    g, gt, gm = G["roof"], G["trim"], G["metal"]
    ridge = getattr(b, "ridge_z", b.wall_top)
    if b.rk == "hip" and b.hips:
        r0 = max(b.hips, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
        ridge = b.wall_top + min(r0[2] - r0[0], r0[3] - r0[1]) / 2 * math.tan(math.radians(float(b.roof.get("pitch") or 32)))
    for x in b.spec.get("extras") or ():
        kind = x["kind"]
        if kind in ("porch", "portico"):
            fr, u0, u1, d, h = b.frames[x.get("edge", 0)], x["u0"], x["u1"], x["d"], x["h"]
            deck = x.get("deck", "wall_alt" if kind == "porch" else "ground")
            gt.ebox(fr, u0, u1, 0.0, d, ROAD - 0.2, 0.0, deck, skip=("back", "bottom"))
            if kind == "porch":
                rise = min(0.5, d * 0.28)
                g.extrude(fr, [(0.0, h + rise), (d + 0.25, h - 0.02), (d + 0.25, h - 0.14), (0.0, h + rise - 0.12)], u0 - 0.2, u1 + 0.2, "roof")
                gt.ebox(fr, u0, u1, d - 0.2, d - 0.08, h - 0.3, h - 0.08, "wall_alt")
            else:
                gt.ebox(fr, u0 - 0.15, u1 + 0.15, 0.0, d + 0.1, h, h + 0.55, "wall_alt", skip=("back",))
                gt.ebox(fr, u0 - 0.3, u1 + 0.3, 0.0, d + 0.25, h + 0.55, h + 0.72, "wall_alt", skip=("back",))
                if x.get("pediment", True):
                    mid, top = (u0 + u1) / 2, h + 0.72 + (u1 - u0) * 0.16
                    for o, m in ((d + 0.1, "wall_alt"),):
                        gt.part()
                        gt.face([fr.p(u0 - 0.2, o, h + 0.72), fr.p(u1 + 0.2, o, h + 0.72), fr.p(mid, o, top)], m)
                    for a, c in ((u0 - 0.35, mid), (u1 + 0.35, mid)):
                        p0, p1 = (a, h + 0.7), (c, top + 0.06)
                        g.part()
                        g.face_out([fr.p(p0[0], 0, p0[1]), fr.p(p0[0], d + 0.3, p0[1]), fr.p(p1[0], d + 0.3, p1[1]), fr.p(p1[0], 0, p1[1])],
                                   (0, 0, 1), "roof")
                        gt.beam(fr.p(a, d + 0.2, h + 0.78), fr.p(c, d + 0.2, top + 0.02), 0.22, 0.2, "wall_alt")
            for u in _posts(x):
                if kind == "porch":
                    gt.ebox(fr, u - 0.07, u + 0.07, d - 0.24, d - 0.1, 0.0, h - 0.08, "wall_alt", skip=("bottom", "top"))
                else:
                    c = d - 0.46
                    gt.pipe(fr.p(u, c, 0.22), fr.p(u, c, h - 0.2), 0.3, "wall_alt", n=8 if far else 14, caps=(False, False), r1=0.25)
                    gt.ebox(fr, u - 0.36, u + 0.36, c - 0.36, c + 0.36, 0.0, 0.22, "wall_alt", skip=("bottom",))
                    gt.ebox(fr, u - 0.34, u + 0.34, c - 0.34, c + 0.34, h - 0.2, h, "wall_alt", skip=("top",))
            if far:
                continue
            doors = [(o["u0"] - 0.3, o["u1"] + 0.3) for o in b.ops[x.get("edge", 0)] if o["floor"] == 0 and o["kind"] in ("door", "shopfront")]
            for a, c in doors:                                          # two steps down to the pavement
                if a >= u0 - 0.2 and c <= u1 + 0.2:
                    gt.ebox(fr, a, c, d, d + 0.36, PAVE - 0.02, -0.14, deck, skip=("back", "bottom"))
            if kind == "porch" and x.get("rail", True):
                stops = sorted([u0 + 0.16, u1 - 0.16] + [v for s in doors for v in s if u0 < v < u1])
                for a, c in zip(stops[::2], stops[1::2]):
                    if c - a < 0.4:
                        continue
                    for z, hh in ((0.92, 0.07), (0.16, 0.05)):
                        gt.ebox(fr, a, c, d - 0.2, d - 0.14, z, z + hh, "wall_alt")
                    n = int((c - a) / 0.22)
                    for i in range(1, n):
                        u = a + (c - a) * i / n
                        gt.ebox(fr, u - 0.02, u + 0.02, d - 0.19, d - 0.15, 0.2, 0.92, "wall_alt", skip=("top", "bottom"))
        elif kind == "chimney":
            cx, cy, w, d = x["x"], x["y"], x.get("w", 0.7), x.get("d", 0.55)
            top = max(ridge, b.wall_top) + x.get("over", 0.7)
            z0 = ROAD - 0.2 if x.get("outside") else b.roof_z
            g.wbox(cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2, z0, top, x.get("mat", "trim"), skip=("-z",))
            if not far:
                gt.wbox(cx - w / 2 - 0.07, cx + w / 2 + 0.07, cy - d / 2 - 0.07, cy + d / 2 + 0.07, top, top + 0.12, "wall_alt")
                gt.pipe((cx, cy, top + 0.12), (cx, cy, top + 0.42), 0.12, "trim", n=8)
        elif kind == "tower":                                           # a steeple, a clock tower
            x0, y0, w = x["x"], x["y"], x["w"]
            z0, z1 = x.get("z", b.roof_z), x["h"]
            m = x.get("mat", "wall")
            G["walls" if not far else "roof"].wbox(x0, x0 + w, y0, y0 + w, z0, z1, m, skip=("-z", "+z"))
            for z in (z1 - w * 1.25, z1):
                gt.wbox(x0 - 0.15, x0 + w + 0.15, y0 - 0.15, y0 + w + 0.15, z - 0.14, z + 0.14, "wall_alt")
            ring = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + w), (x0, y0 + w)]
            for i in range(4):
                f = X.Frame(ring[i], ring[(i + 1) % 4])
                a, c, zz = w * 0.3, w * 0.7, z1 - w * 1.05
                gt.ebox(f, a - 0.1, c + 0.1, 0.0, 0.06, zz - 0.1, zz + w * 0.8, "wall_alt", skip=("back",))
                if x.get("clock"):
                    q = [f.p(w / 2 + w * 0.3 * math.cos(2 * math.pi * k / 16), 0.09, zz + w * 0.38 + w * 0.3 * math.sin(2 * math.pi * k / 16))
                         for k in range(16)]
                    gt.part()
                    gt.face_out(q, f.n3, "ground")
                    if not far:
                        c0 = (w / 2, zz + w * 0.38)
                        gm.beam(f.p(c0[0], 0.11, c0[1]), f.p(c0[0] - w * 0.1, 0.11, c0[1] + w * 0.15), 0.06, 0.02, "metal")
                        gm.beam(f.p(c0[0], 0.12, c0[1]), f.p(c0[0] + w * 0.2, 0.12, c0[1] + w * 0.12), 0.05, 0.02, "metal")
                else:
                    gt.ebox(f, a, c, 0.06, 0.07, zz, zz + w * 0.7, "metal", skip=("back",))
                    for k in range(0 if far else int(w * 0.7 / 0.22)):
                        gt.ebox(f, a, c, 0.07, 0.12, zz + 0.06 + k * 0.22, zz + 0.1 + k * 0.22, "trim", skip=("back",))
            cap, cx, cy = x.get("cap", "spire"), x0 + w / 2, y0 + w / 2
            if cap in ("spire", "pyramid"):
                h = w * (2.6 if cap == "spire" else 0.75)
                o = 0.22
                base = [(x0 - o, y0 - o, z1 + 0.14), (x0 + w + o, y0 - o, z1 + 0.14), (x0 + w + o, y0 + w + o, z1 + 0.14), (x0 - o, y0 + w + o, z1 + 0.14)]
                g.part()
                for i in range(4):
                    p, q = base[i], base[(i + 1) % 4]
                    g.face_out([p, q, (cx, cy, z1 + h)], (q[1] - p[1], p[0] - q[0], 0.4), "roof")
                if x.get("cross"):
                    gm.wbox(cx - 0.05, cx + 0.05, cy - 0.05, cy + 0.05, z1 + h - 0.2, z1 + h + 1.6, "metal")
                    gm.wbox(cx - 0.45, cx + 0.45, cy - 0.05, cy + 0.05, z1 + h + 0.9, z1 + h + 1.02, "metal")
            else:
                g.fill([ring], z1 + 0.02, "roof")
        elif kind == "marquee":
            fr, u0, u1, d, z = b.frames[x.get("edge", 0)], x["u0"], x["u1"], x["d"], x["z"]
            gt.ebox(fr, u0, u1, 0.0, d, z, z + 0.9, "trim", skip=("back",))
            gt.ebox(fr, u0 + 0.15, u1 - 0.15, d, d + 0.04, z + 0.12, z + 0.78, "wall_alt", skip=("back",))
            if not far:
                for k in range(5):                                      # the rails the letters stood in
                    gm.ebox(fr, u0 + 0.15, u1 - 0.15, d + 0.04, d + 0.06, z + 0.16 + k * 0.14, z + 0.175 + k * 0.14, "metal", skip=("back",))
                n = int((u1 - u0) / 0.45)
                for i in range(n + 1):
                    gm.sphere(fr.p(u0 + (u1 - u0) * i / n, d - 0.05, z - 0.03), 0.05, "glass", seg=6, rings=3)
            if x.get("blade"):
                m = (u0 + u1) / 2
                gt.ebox(fr, m - 0.22, m + 0.22, 0.1, 1.2, z + 1.6, z + 1.6 + x["blade"], "trim")
                gt.ebox(fr, m - 0.26, m + 0.26, 0.2, 1.1, z + 1.75, z + 1.45 + x["blade"], "wall_alt")
                for zz in (z + 1.9, z + 1.2 + x["blade"]):
                    gm.ebox(fr, m - 0.05, m + 0.05, 0.0, 0.2, zz, zz + 0.1, "metal")
        elif kind == "canopy":
            x0, y0, x1, y1, h = x["x0"], x["y0"], x["x1"], x["y1"], x["h"]
            gt.wbox(x0, x1, y0, y1, h, h + 0.6, "wall_alt")
            gt.wbox(x0 - 0.03, x1 + 0.03, y0 - 0.03, y1 + 0.03, h + 0.14, h + 0.36, "trim")
            for cx, cy in _legs(x):
                gm.wbox(cx - 0.18, cx + 0.18, cy - 0.18, cy + 0.18, PAVE, h, "metal", skip=("-z", "+z"))
            for cx, cy in _pumps(x):
                gt.wbox(cx - 0.8, cx + 0.8, cy - 0.5, cy + 0.5, PAVE, PAVE + 0.14, "wall_alt", skip=("-z",))
                gt.wbox(cx - 0.42, cx + 0.42, cy - 0.26, cy + 0.26, PAVE + 0.14, 1.35, "trim", skip=("-z",))
                if not far:
                    gt.wbox(cx - 0.46, cx + 0.46, cy - 0.3, cy + 0.3, 1.35, 1.5, "wall_alt")
                    for s in (-1, 1):
                        a, c = sorted((cy + s * 0.26, cy + s * 0.275))
                        gt.wbox(cx - 0.3, cx + 0.3, a, c, 0.75, 1.2, "glass")
                        gm.pipe((cx + s * 0.44, cy, 0.95), (cx + s * 0.5, cy, 0.7), 0.03, "metal", n=6)
                        gm.beam((cx + s * 0.45, cy - 0.02, 0.9), (cx + s * 0.6, cy - 0.02, 0.1), 0.03, 0.03, "metal")
            b.civic_taken.append((x0 - 1.0, x1 + 1.0, y0 - 1.0, y1 + 1.0))
        elif kind == "pylon":
            px, py, h, w = x["x"], x["y"], x["h"], x.get("w", 1.8)
            gm.wbox(px - 0.12, px + 0.12, py - 0.12, py + 0.12, PAVE, h, "metal", skip=("-z",))
            gt.wbox(px - w / 2, px + w / 2, py - 0.16, py + 0.16, h - x.get("sign", 1.6), h, "trim")
            gt.wbox(px - w / 2 + 0.1, px + w / 2 - 0.1, py - 0.18, py + 0.18, h - x.get("sign", 1.6) + 0.12, h - 0.12, "wall_alt")
            b.civic_taken.append((px - 0.8, px + 0.8, py - 0.8, py + 0.8))
        elif kind == "sawtooth":
            x0, y0, x1, y1 = b.inner[0][0], b.inner[0][1], b.inner[2][0], b.inner[2][1]
            n, h, z = x.get("n", 4), x.get("h", 1.9), b.roof_z + 0.01
            step = (y1 - y0 - 1.0) / n
            for i in range(n):
                a = y0 + 0.5 + i * step
                c = a + step - 0.05
                g.part()
                g.face_out([(x0 + 0.5, a, z), (x1 - 0.5, a, z), (x1 - 0.5, c, z + h), (x0 + 0.5, c, z + h)], (0, -0.5, 1), "roof")
                g.face_out([(x0 + 0.5, c, z), (x1 - 0.5, c, z), (x1 - 0.5, c, z + h), (x0 + 0.5, c, z + h)], (0, 1, 0), "glass")
                for xx, way in ((x0 + 0.5, -1), (x1 - 0.5, 1)):
                    g.face_out([(xx, a, z), (xx, c, z), (xx, c, z + h)], (way, 0, 0), "wall_alt")
                if not far:
                    m = int((x1 - x0 - 1.0) / 1.6)
                    for k in range(m + 1):
                        xx = x0 + 0.5 + (x1 - x0 - 1.0) * k / m
                        gm.wbox(xx - 0.03, xx + 0.03, c, c + 0.05, z, z + h, "metal", skip=("-y",))
        elif kind == "stack":
            px, py, h, r = x["x"], x["y"], x["h"], x.get("r", 0.8)
            g.pipe((px, py, x.get("z", b.roof_z)), (px, py, h), r, "trim", n=8 if far else 14, r1=r * 0.72)
            gt.pipe((px, py, h - 0.7), (px, py, h - 0.4), r * 0.82, "wall_alt", n=8 if far else 14)
        elif kind == "silo":
            px, py, h, r = x["x"], x["y"], x["h"], x["r"]
            gt.pipe((px, py, PAVE), (px, py, h), r, "wall_alt", n=10 if far else 18, caps=(False, False))
            g.pipe((px, py, h), (px, py, h + r * 0.7), r * 1.03, "roof", n=10 if far else 18, r1=0.15)
            for k in range(0 if far else int(h / 1.2)):
                gm.pipe((px, py, 0.4 + k * 1.2), (px, py, 0.46 + k * 1.2), r + 0.02, "metal", n=18, caps=(True, True))
            b.civic_taken.append((px - r - 0.5, px + r + 0.5, py - r - 0.5, py + r + 0.5))
        elif kind == "hoarding":
            for x0, y0, x1, y1, z0, z1 in solids({"extras": [x], "lot": b.spec["lot"], "footprint": b.spec["footprint"]}):
                gt.wbox(x0, x1, y0, y1, z0, z1, "wall_alt" if not far else "trim", skip=("-z",))
                long_x = x1 - x0 > y1 - y0
                for k in range(0 if far else int(max(x1 - x0, y1 - y0) / 2.4) + 1):
                    u = min(k * 2.4, max(x1 - x0, y1 - y0) - 0.06)
                    q = (x0 + u, x0 + u + 0.06, y1, y1 + 0.06) if long_x else (x1, x1 + 0.06, y0 + u, y0 + u + 0.06)
                    gm.wbox(*q, z0, z1 + 0.05, "metal", skip=("-z",))
        else:
            raise ValueError(f"{b.id}: no extra called {kind!r}")
