"""The nine guns (S026), built from kit.py's rounded parts, in the game's axes (x right, y up, z back, the barrel
along -z, the origin near the trigger, metres). Each keeps the silhouette and the anchors of the box guns it
replaces (game/guns/guns.gd before S026), so the viewmodel's poses, reloads and firing still fit.

Tints are linear colours. Order and file names follow Weapons (P19, P90, TYPE95, AK47, ASVAL, USAS12, SPAS12,
T5000, DRAGUNOV)."""
import math

from kit import (Gun, band, cyl, ellipse, fillet, lathe, pin, plan, prism, rail, rbox, ring_band, rrect, screw,
                 section, sweep)

# finishes (linear)
GUNMETAL = (0.12, 0.12, 0.13)
BLUED = (0.09, 0.095, 0.11)
BARE = (0.52, 0.52, 0.54)
BLACK = (0.028, 0.028, 0.031)
GREY = (0.065, 0.068, 0.072)
TAN = (0.26, 0.19, 0.105)
OLIVE = (0.06, 0.066, 0.04)
WALNUT = (0.11, 0.05, 0.022)
WALNUT_DARK = (0.065, 0.03, 0.014)
BAKELITE = (0.085, 0.026, 0.012)
RUBBER = (0.022, 0.022, 0.024)
BRASS = (0.62, 0.43, 0.15)
LENS = (0.03, 0.06, 0.1)

NAMES = ["p19", "p90", "type95", "ak47", "asval", "usas12", "spas12", "t5000", "dragunov"]


def M(**kw):
    kw.setdefault("slot", "metal")
    kw.setdefault("tint", GUNMETAL)
    return kw


def P(tint=BLACK, **kw):
    kw.setdefault("slot", "polymer")
    kw["tint"] = tint
    return kw


def W(tint=WALNUT, **kw):
    kw.setdefault("slot", "wood")
    kw["tint"] = tint
    return kw


def B(**kw):
    kw.setdefault("slot", "metal_worn")
    kw.setdefault("tint", BARE)
    return kw


def R(**kw):
    kw.setdefault("slot", "rubber")
    kw.setdefault("tint", RUBBER)
    return kw


def bez(p0, p1, p2, n=8):
    out = []
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** 2
        b = 2 * (1 - t) * t
        c = t * t
        out.append((a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1]))
    return out


def lathe_r(prof, at, axis="z", n=24, closed=False, **kw):
    """lathe() with rounded profile corners: prof [(t, r[, fillet])]."""
    pts = fillet(prof, 0.0, closed=closed, quarter=3)
    return lathe([(p.x, p.y) for p in pts], at, axis, n, closed=closed, **kw)


def trigger(g, z, y, drop=0.02, w=0.006, part="body", **kw):
    """A curved trigger hanging from (z, y)."""
    kw = kw or M(tint=BLUED)
    g.add(part, sweep([(z, y + 0.004), (z - 0.003, y - drop * 0.45, 0.008), (z + 0.0005, y - drop * 0.9, 0.006),
                       (z + 0.006, y - drop)], w, 0.0042, bev=0.0006, **kw))


def guard(g, z0, z1, y_top, depth=0.024, w=0.009, h=0.0042, part="body", front_r=0.007, **kw):
    """A trigger guard: a bent strap from (z0, y_top) down, back along the bottom, up to (z1, y_top)."""
    kw = kw or M(tint=BLUED)
    yb = y_top - depth
    g.add(part, sweep([(z0, y_top + 0.002), (z0 + 0.002, yb + 0.004, front_r), (z0 + 0.012, yb, front_r),
                       (z1 - 0.01, yb, 0.006), (z1, y_top - 0.004, 0.004), (z1 + 0.002, y_top + 0.002)],
                      w, h, bev=0.0008, **kw))


def grip(z_front, y_top, z_back, y_bot, rake=0.22, w=0.03, swell=0.004, flare=0.005, **kw):
    """A contoured pistol grip: front strap from (z_front, y_top) raked back by `rake` rad down to y_bot,
    a palm swell at the back, a flared base."""
    h = y_top - y_bot
    dz = h * math.tan(rake)
    zf, zb = z_front, z_back
    pts = [(zf, y_top + 0.004), (zf - 0.001, y_top - 0.01, 0.006), (zf + dz * 0.5 - 0.002, y_top - h * 0.5, 0.03),
           (zf + dz - flare * 0.4, y_bot + 0.006, 0.006), (zf + dz - flare, y_bot, 0.003),
           (zb + dz + flare * 0.6, y_bot, 0.004), (zb + dz + flare * 0.2, y_bot + 0.008, 0.006),
           (zb + dz * 0.45 + swell, y_top - h * 0.45, 0.04), (zb + 0.001, y_top - 0.012, 0.01), (zb + 0.004, y_top + 0.004)]
    kw.setdefault("bev", 0.0058)
    kw.setdefault("seg", 4)
    return prism(pts, -w / 2, w / 2, **kw)


def side_pins(g, spots, half, part="body", r=0.0018):
    for z, y in spots:
        g.add(part, pin(z, y, r, half=half))


def ak_receiver(g, z0, z1, y0, y1, w, cover_z0, port_z=(-0.08, -0.01), dimple=None):
    """A stamped AK-family receiver: the box, its rivets, a rounded top cover, the ejection port on the right
    with the bolt carrier showing; magazine dimples on both sides."""
    rec = prism([(z0, y1, 0.002), (z0, y0, 0.003), (z1 - 0.01, y0, 0.004), (z1, y0 + 0.012, 0.004), (z1, y1, 0.002)],
                -w / 2, w / 2, bev=0.002, seg=3, **M())
    pz0, pz1 = port_z
    rec.cut(rbox((0.006, 0.012, pz1 - pz0), (w / 2, y1 - 0.007, (pz0 + pz1) / 2), 0.002))
    if dimple:
        dz0, dz1 = dimple
        for s in (-1, 1):
            rec.cut(rbox((0.004, 0.012, dz1 - dz0), (s * (w / 2 + 0.001), y0 + 0.016, (dz0 + dz1) / 2), 0.0055))
    g.body(rec)
    cover = section([(-w / 2 + 0.0005, y1 - 0.004, 0.001), (w / 2 - 0.0005, y1 - 0.004, 0.001),
                     (w / 2 - 0.0005, y1 + 0.009, 0.011), (-w / 2 + 0.0005, y1 + 0.009, 0.011)],
                    cover_z0, z1 - 0.008, bev=0.0015, **M(tint=BLUED))
    g.body(cover)
    # cover ribs at the back and its release button
    for i in range(3):
        zz = z1 - 0.03 - i * 0.012
        g.body(section(fillet(rrect(w - 0.002, 0.004, 0.0018, 0, y1 + 0.009)), zz - 0.002, zz + 0.002, bev=0.0005,
                       **M(tint=BLUED)))
    g.body(lathe_r([(z1 - 0.009, 0.0), (z1 - 0.009, 0.0045), (z1 + 0.004, 0.0045, 0.002), (z1 + 0.004, 0.0)],
                   (0, y1 + 0.001, 0), n=14, **B(bev=0.0004)))
    # rivets
    spots = [(z0 + 0.008, y0 + 0.006), (z0 + 0.008, y1 - 0.012), (z1 - 0.012, y0 + 0.006), (z1 - 0.012, y1 - 0.014),
             (z0 + 0.06, y0 + 0.005), (0.035, y0 + 0.005)]
    side_pins(g, spots, w / 2, r=0.0016)
    # bolt carrier behind the port
    g.action(rbox((0.012, 0.011, pz1 - pz0 - 0.004), (w / 2 - 0.007, y1 - 0.007, (pz0 + pz1) / 2), 0.002, **B()))


def ak_handle(g, z, y, x):
    """The charging handle on the right of the bolt carrier."""
    g.action(lathe_r([(x - 0.006, 0.0), (x - 0.006, 0.003), (x + 0.012, 0.003, 0.002), (x + 0.013, 0.0055, 0.001),
                      (x + 0.022, 0.0055, 0.003), (x + 0.022, 0.0)], (0, y, z), "x", n=14, **B(bev=0.0004)))


def selector(g, z0, z1, y, x):
    """The AK's long selector lever on the right."""
    g.body(prism([(z0, y + 0.004, 0.002), (z1 - 0.008, y + 0.006, 0.002), (z1, y + 0.002, 0.003),
                  (z1 - 0.004, y - 0.008, 0.003), (z1 - 0.012, y - 0.004, 0.002), (z0, y - 0.003, 0.002)],
                 x, x + 0.0018, bev=0.0005, **M(tint=BLUED)))
    g.body(pin(z0 + 0.004, y, 0.003, x0=x, x1=x + 0.003))


def curved_mag(g, p0, p1, p2, half, w, tint, slot="polymer", ribs=True, bullet_y=None):
    spine = bez(p0, p1, p2, 10)
    body = prism(band(spine, half), -w / 2, w / 2, bev=0.0018, slot=slot, tint=tint)
    g.mag(body)
    if ribs:
        inner = spine[2:-1]
        rib = prism(band(inner, half * 0.62), w / 2 - 0.0005, w / 2 + 0.0012, bev=0.0006, slot=slot, tint=tint)
        g.mag(rib, rib.mirror_x())
    # floor plate at the bottom end
    a, b = spine[-2], spine[-1]
    t = ((b[0] - a[0]), (b[1] - a[1]))
    L = math.hypot(*t)
    t = (t[0] / L, t[1] / L)
    nrm = (-t[1], t[0])
    hw = half + 0.002
    c0 = (b[0] - t[0] * 0.004, b[1] - t[1] * 0.004)
    c1 = (b[0] + t[0] * 0.005, b[1] + t[1] * 0.005)
    plate = [(c0[0] + nrm[0] * hw, c0[1] + nrm[1] * hw, 0.002), (c1[0] + nrm[0] * hw, c1[1] + nrm[1] * hw, 0.003),
             (c1[0] - nrm[0] * hw, c1[1] - nrm[1] * hw, 0.003), (c0[0] - nrm[0] * hw, c0[1] - nrm[1] * hw, 0.002)]
    g.mag(prism(plate, -w / 2 - 0.0012, w / 2 + 0.0012, bev=0.0012, slot=slot, tint=tint))
    if bullet_y is not None:
        g.mag(lathe_r([(p0[0] + half * 0.7, 0.0), (p0[0] + half * 0.7, 0.0048), (p0[0] - half * 0.2, 0.0048),
                       (p0[0] - half * 0.9, 0.002, 0.003), (p0[0] - half * 0.95, 0.0)], (0, bullet_y, 0), n=12,
                      **B(tint=BRASS, bev=0.0003)))


def front_post(g, z, y_base, y_top, w=0.018, ears=True, d=0.014):
    """An AK-style front sight: base on the barrel, a round post, protective ears."""
    g.body(prism([(z - d / 2, y_base), (z - d / 2, y_top - 0.012, 0.004), (z - d / 2 + 0.003, y_top - 0.008, 0.002),
                  (z + d / 2 - 0.003, y_top - 0.008, 0.002), (z + d / 2, y_top - 0.012, 0.004), (z + d / 2, y_base)],
                 -0.0055, 0.0055, bev=0.001, **M()))
    g.body(cyl(0.0012, y_top - 0.01, y_top, (0, z), "y", 10, **M(bev=0.0003)))
    if ears:
        ear = prism([(z - d / 2 + 0.001, y_top - 0.014), (z - d / 2 + 0.001, y_top + 0.002, 0.004),
                     (z + d / 2 - 0.001, y_top + 0.002, 0.004), (z + d / 2 - 0.001, y_top - 0.014)],
                    w / 2 - 0.0025, w / 2, bev=0.0006, **M())
        g.body(ear, ear.mirror_x())


def barrel(g, z0, z1, y, r, r_front=None, bore=None, part="body", **kw):
    kw = kw or M(tint=BLUED)
    rf = r if r_front is None else r_front
    prof = [(z1, 0.0), (z1, rf, 0.001), (z0, r, 0.001), (z0, 0.0)]
    p = lathe_r(prof, (0, y, 0), n=20, **kw)
    if bore:
        p.cut(cyl(bore, z0 - 0.01, z0 + 0.02, (0, y), n=14))
    g.add(part, p)
    return p


def mag_box(g, pts, w, tint=GUNMETAL, slot="metal", ribs=(), plate=None, **kw):
    g.mag(prism(pts, -w / 2, w / 2, bev=0.0015, slot=slot, tint=tint))
    for (y, z0, z1) in ribs:
        g.mag(rbox((w + 0.002, 0.004, z1 - z0), (0, y, (z0 + z1) / 2), 0.0015, bev=0.0006, slot=slot, tint=tint))
    if plate:
        g.mag(prism(plate, -w / 2 - 0.0015, w / 2 + 0.0015, bev=0.0015, **P(GREY)))


# ================================================================== P19: a service pistol

def p19():
    g = Gun("p19")
    yb = 0.05
    slide = prism([(-0.15, 0.0362, 0.002), (-0.15, 0.06, 0.006), (-0.141, 0.066, 0.004), (0.044, 0.066, 0.003),
                   (0.048, 0.061, 0.003), (0.048, 0.0362, 0.002)], -0.014, 0.014, bev=0.0034, seg=3, **M())
    slide.cut(rbox((0.017, 0.016, 0.046), (0.0095, 0.068, -0.062), 0.0012))           # ejection port
    slide.cut(cyl(0.0068, -0.16, -0.13, (0, yb), n=18))                                # muzzle opening
    for i in range(8):                                                                 # rear serrations
        z = 0.012 + i * 0.0043
        for s in (-1, 1):
            slide.cut(rbox((0.003, 0.022, 0.0016), (s * 0.0148, 0.051, z), 0.0003).rot_x(-0.18, (0, 0.051, z)))
    for i in range(4):                                                                 # front serrations
        z = -0.13 + i * 0.0043
        for s in (-1, 1):
            slide.cut(rbox((0.003, 0.018, 0.0016), (s * 0.0148, 0.05, z), 0.0003).rot_x(0.18, (0, 0.05, z)))
    g.action(slide)
    # extractor and the sights
    g.action(prism([(-0.078, 0.055), (-0.077, 0.059, 0.001), (-0.04, 0.059, 0.001), (-0.038, 0.055)],
                   0.0138, 0.0152, bev=0.0004, **M(tint=BLUED)))
    g.action(prism([(-0.141, 0.065), (-0.141, 0.0705, 0.001), (-0.138, 0.0735, 0.0015), (-0.133, 0.0735, 0.001),
                    (-0.131, 0.065)], -0.0018, 0.0018, bev=0.0004, **M()))
    g.action(cyl(0.0009, 0.0716, 0.0732, (0, -0.1355), "y", 8, **B(tint=(0.8, 0.8, 0.78), bev=0)))  # the dot
    rear = prism([(0.027, 0.065), (0.029, 0.0745, 0.0012), (0.041, 0.0745, 0.0012), (0.045, 0.065)],
                 -0.0095, 0.0095, bev=0.0006, **M())
    rear.cut(rbox((0.0042, 0.006, 0.03), (0, 0.0748, 0.036), 0.0006))
    g.action(rear)
    # barrel: crown in the slide's mouth, the bright hood in the port
    g.body(lathe([(-0.1495, 0.0044), (-0.1495, 0.0064), (-0.12, 0.0064), (-0.12, 0.0044)], (0, yb, 0), "z", 18,
                 closed=True, **B(bev=0.0004)))
    g.body(rbox((0.0145, 0.0145, 0.05), (0.002, 0.0575, -0.062), 0.002, **B(bev=0.0008)))
    # frame
    g.body(prism([(-0.142, 0.0358), (-0.142, 0.025, 0.004), (-0.13, 0.016, 0.003), (-0.076, 0.016, 0.002),
                  (-0.07, 0.008, 0.003), (-0.012, 0.008, 0.002), (0.052, 0.017, 0.004), (0.056, 0.027, 0.003),
                  (0.048, 0.0358)], -0.0128, 0.0128, bev=0.003, seg=3, **P()))
    r = prism([(-0.134, 0.0165), (-0.134, 0.0118, 0.001), (-0.086, 0.0118, 0.001), (-0.086, 0.0165)],
              -0.0108, 0.0108, bev=0.0005, **P())
    for z in (-0.123, -0.11, -0.097):
        r.cut(rbox((0.03, 0.0035, 0.004), (0, 0.0118, z), 0.0004))
    g.body(r)
    g.body(grip(-0.012, 0.012, 0.048, -0.098, rake=0.2, w=0.0298, **P()))
    panel = prism([(-0.003, -0.012, 0.004), (0.006, -0.086, 0.004), (0.05, -0.086, 0.004), (0.043, -0.012, 0.004)],
                  0.0146, 0.0158, bev=0.0005, **P(tex="stipple"))
    g.body(panel, panel.mirror_x())
    guard(g, -0.074, -0.006, 0.012, depth=0.031, w=0.0105, h=0.0048, front_r=0.004, **P())
    trigger(g, -0.031, 0.009, drop=0.021, w=0.0058, **P())
    g.body(sweep([(-0.0305, 0.006), (-0.0325, -0.001, 0.006), (-0.0295, -0.008)], 0.0018, 0.0035,
                 **M(tint=BLUED, bev=0.0002)))                                         # trigger safety blade
    # slide stop, takedown levers, mag release, pins
    g.body(prism([(-0.05, 0.029), (-0.046, 0.0355, 0.0015), (-0.02, 0.0355, 0.001), (-0.016, 0.03, 0.002),
                   (-0.024, 0.027, 0.002)], -0.0142, -0.0128, bev=0.0004, **M()))
    for s in (-1, 1):
        g.body(rbox((0.0016, 0.0042, 0.011), (s * 0.0134, 0.026, -0.06), 0.0007, **M(bev=0.0003)))
    g.body(rbox((0.003, 0.0075, 0.0075), (-0.0146, 0.003, -0.002), 0.0015, **P(GREY, bev=0.0005)))
    side_pins(g, [(-0.04, 0.012), (0.03, 0.022), (-0.012, 0.024)], 0.0128)
    # magazine: steel body inside the grip, a round on top, polymer base plate
    g.mag(prism([(-0.003, 0.034), (0.032, 0.034), (0.052, -0.096), (0.013, -0.096)], -0.0108, 0.0108,
                bev=0.0012, **M(tint=BLUED)))
    g.mag(lathe_r([(0.024, 0.0), (0.024, 0.0045), (0.006, 0.0045), (0.0, 0.002, 0.003), (-0.001, 0.0)],
                  (0, 0.035, 0), n=12, **B(tint=BRASS, bev=0.0003)))
    g.mag(prism([(0.009, -0.095), (0.058, -0.095, 0.002), (0.062, -0.102, 0.003), (0.058, -0.108, 0.003),
                 (0.008, -0.108, 0.003), (0.005, -0.1, 0.002)], -0.0158, 0.0158, bev=0.0018, **P(GREY)))
    g.anchor(muzzle=(0, 0.05, -0.155), sight=(0, 0.076, 0.04), grip=(0, -0.05, 0.035), support=(-0.025, -0.07, 0.03),
             mag_at=(0, -0.08, 0.04))
    return g


# ================================================================== P90: the bullpup PDW, magazine on top

def p90():
    g = Gun("p90")
    yb = 0.02
    upper = prism([(-0.24, 0.0, 0.012), (-0.24, 0.036, 0.014), (-0.2, 0.058, 0.02), (0.25, 0.058, 0.012),
                   (0.262, 0.046, 0.008), (0.262, -0.035), (-0.2, -0.035), (-0.215, -0.016, 0.01)],
                  -0.026, 0.026, bev=0.011, seg=4, **P())
    upper.cut(rbox((0.06, 0.007, 0.07), (0, 0.035, -0.12), 0.0035))                   # the charging slots
    g.body(upper)
    lower = prism([(-0.205, -0.02), (-0.16, -0.026, 0.01), (-0.152, -0.07, 0.02), (-0.142, -0.116, 0.014),
                   (0.02, -0.116, 0.016), (0.06, -0.092, 0.03), (0.262, -0.088, 0.012), (0.262, -0.02)],
                  -0.021, 0.021, bev=0.01, seg=4, **P())
    lower.cut(prism([(-0.092, -0.033), (-0.096, -0.1), (-0.028, -0.1), (-0.026, -0.033)], -0.05, 0.05, r=0.012))
    lower.cut(prism([(0.03, -0.03), (0.034, -0.08), (0.13, -0.072), (0.124, -0.03)], -0.05, 0.05, r=0.014))
    g.body(lower)
    for z0, z1 in ((-0.135, -0.1), (-0.02, 0.022)):                                    # grip panels
        pn = prism([(z0, -0.038, 0.004), (z0 - 0.002, -0.1, 0.004), (z1, -0.1, 0.004), (z1 + 0.002, -0.038, 0.004)],
                   0.0205, 0.0218, bev=0.0005, **P(tex="stipple"))
        g.body(pn, pn.mirror_x())
    g.body(prism([(0.262, 0.05, 0.006), (0.272, 0.048, 0.006), (0.272, -0.086, 0.006), (0.262, -0.09, 0.006)],
                 -0.0245, 0.0245, bev=0.0025, **R(tex="lines_x")))
    # sight base over the magazine's front and the ring sight
    g.body(prism([(-0.205, 0.05), (-0.2, 0.094, 0.01), (-0.17, 0.1, 0.006), (0.02, 0.1, 0.004), (0.024, 0.0885, 0.003),
                  (-0.07, 0.0875, 0.004), (-0.078, 0.05)], -0.022, 0.022, bev=0.006, seg=4, **P()))
    hood = prism([(-0.135, 0.099), (-0.13, 0.13, 0.012), (-0.03, 0.138, 0.012), (-0.022, 0.099)], -0.0165, 0.0165,
                 bev=0.0055, seg=4, **P())
    hood.cut(cyl(0.0105, -0.2, 0.0, (0, 0.126), n=24))
    g.body(hood)
    g.body(lathe([(-0.12, 0.0), (-0.12, 0.0108), (-0.118, 0.0108), (-0.118, 0.0)], (0, 0.126, 0), n=24,
                 **dict(slot="glass", tint=LENS, bev=0)))
    g.body(lathe([(-0.13, 0.0105), (-0.13, 0.012), (-0.116, 0.012), (-0.116, 0.0105)], (0, 0.126, 0), n=24,
                 closed=True, **M(bev=0.0004)))
    for s in (-1, 1):                                                                  # back-up sights on the sides
        g.body(prism([(-0.19, 0.094), (-0.186, 0.108, 0.002), (-0.18, 0.108, 0.002), (-0.176, 0.094)],
                      s * 0.019 - 0.0015, s * 0.019 + 0.0015, bev=0.0004, **M()))
    # magazine: smoky polymer along the top, rounds showing through the side window
    g.mag(section(fillet(rrect(0.05, 0.026, 0.007, 0, 0.0715)), -0.068, 0.212, bev=0.002, **P(TAN)))
    g.mag(section(fillet(rrect(0.052, 0.028, 0.007, 0, 0.0715)), -0.078, -0.064, bev=0.0015, **P(GREY)))
    g.mag(section(fillet(rrect(0.051, 0.03, 0.008, 0, 0.0715)), 0.2, 0.222, bev=0.002, **P(GREY)))
    for s in (-1, 1):
        win = rbox((0.0012, 0.012, 0.23), (s * 0.0252, 0.0715, 0.07), 0.004, **dict(slot="glass", tint=(0.12, 0.09, 0.05), bev=0))
        g.mag(win)
    # muzzle: shroud ring and the slotted flash hider
    fh = lathe_r([(-0.2405, 0.0), (-0.2405, 0.011), (-0.284, 0.011, 0.002), (-0.29, 0.0095, 0.002), (-0.29, 0.0)],
                 (0, yb, 0), n=20, **M(tint=BLUED))
    fh.cut(cyl(0.0048, -0.3, -0.27, (0, yb), n=14))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        fh.cut(rbox((0.003, 0.03, 0.028), (0, yb, -0.272), 0.001).rot("Z", a, (0, yb, -0.272)))
    g.body(fh)
    # charging handles, selector dial, trigger, sling loops
    for s in (-1, 1):
        g.action(lathe_r([(0, 0.0), (0, 0.0055), (0.008, 0.0055, 0.002), (0.012, 0.0035, 0.002), (0.012, 0.0)],
                         (s * 0.0255, 0.035, -0.135), "x", n=14, **B(bev=0.0004)).rot("Z", 0 if s > 0 else math.pi,
                                                                                         (s * 0.0255, 0.035, -0.135)))
    g.body(lathe_r([(0, 0.0), (0, 0.0095, 0.002), (0.005, 0.0095, 0.002), (0.005, 0.0)], (0, -0.121, -0.06), "y",
                   n=20, **M(tex="knurl", bev=0.0004)))
    trigger(g, -0.07, -0.033, drop=0.024, w=0.007, **P())
    for z in (0.22, -0.2):
        g.body(sweep([(z - 0.008, -0.036 if z < 0 else -0.088), (z, -0.046 if z < 0 else -0.098, 0.005),
                      (z + 0.008, -0.036 if z < 0 else -0.088)], 0.006, 0.003, **M(tint=BLUED, bev=0.0003)))
    side_pins(g, [(0.1, 0.03), (0.18, 0.03), (-0.17, 0.0)], 0.026, r=0.0022)
    g.anchor(muzzle=(0, 0.02, -0.29), sight=(0, 0.126, 0.0), grip=(0, -0.06, 0.0), support=(0, -0.06, -0.11),
             mag_at=(0, 0.08, 0.1))
    return g


# ================================================================== Type 95: the bullpup rifle with a carry handle

def type95():
    g = Gun("type95")
    yb = 0.012
    shell = prism([(-0.235, 0.028, 0.012), (-0.235, -0.022, 0.01), (-0.21, -0.03, 0.01), (0.2, -0.03, 0.004),
                   (0.235, -0.045, 0.02), (0.302, -0.062, 0.006), (0.302, 0.05), (0.29, 0.052, 0.01),
                   (0.12, 0.052, 0.03), (-0.14, 0.046, 0.012), (-0.162, 0.03, 0.012)],
                  -0.0245, 0.0245, bev=0.009, seg=4, **P(GREY))
    shell.cut(rbox((0.006, 0.026, 0.06), (0.0245, 0.016, 0.115), 0.004))               # ejection port
    shell.cut(rbox((0.03, 0.03, 0.06), (0, -0.035, 0.165), 0.003))                    # magazine well
    for i in range(4):                                                                 # handguard vents
        z = -0.215 + i * 0.022
        shell.cut(rbox((0.06, 0.007, 0.012), (0, 0.008, z), 0.0034))
    g.body(shell)
    g.action(rbox((0.014, 0.016, 0.05), (0.014, 0.016, 0.115), 0.003, **B()))          # bolt in the port
    handle = prism([(-0.152, 0.042), (-0.145, 0.108, 0.012), (-0.13, 0.124, 0.008), (0.1, 0.124, 0.008),
                    (0.112, 0.105, 0.01), (0.116, 0.048)], -0.0105, 0.0105, bev=0.0045, seg=3, **P(GREY))
    handle.cut(prism([(-0.124, 0.058), (-0.12, 0.106), (0.088, 0.106), (0.094, 0.06)], -0.05, 0.05, r=0.01))
    g.body(handle)
    rs = prism([(0.077, 0.12), (0.08, 0.157, 0.005), (0.1, 0.157, 0.005), (0.102, 0.12)], -0.0085, 0.0085,
               bev=0.0012, **M())
    rs.cut(cyl(0.0024, 0.05, 0.12, (0, 0.147), n=14))
    g.body(rs)
    # front sight tower on the barrel, hooded post
    fs = prism([(-0.312, 0.004), (-0.312, 0.124, 0.004), (-0.307, 0.153, 0.004), (-0.291, 0.153, 0.004),
                (-0.286, 0.124, 0.004), (-0.284, 0.004)], -0.0075, 0.0075, bev=0.0012, **M())
    fs.cut(cyl(0.0058, -0.34, -0.26, (0, 0.142), n=16))
    g.body(fs)
    g.body(cyl(0.0011, 0.133, 0.146, (0, -0.298), "y", 8, **M(bev=0)))
    barrel(g, -0.24, -0.43, yb, 0.0092, 0.0086)
    fh = lathe_r([(-0.428, 0.0), (-0.428, 0.0118), (-0.476, 0.0118, 0.002), (-0.481, 0.0098, 0.002), (-0.481, 0.0)],
                 (0, yb, 0), n=20, **M(tint=BLUED))
    fh.cut(cyl(0.005, -0.49, -0.46, (0, yb), n=14))
    for k in range(3):
        a = math.pi / 2 + (k - 1) * 0.7
        fh.cut(rbox((0.0035, 0.03, 0.026), (0, yb, -0.462), 0.001).rot("Z", a, (0, yb, -0.462)))
    g.body(fh)
    g.body(ring_band(0.0092, -0.255, -0.24, (0, yb), 0.004, **M()))
    # grip, the full-hand guard and its front post
    g.body(grip(-0.044, -0.026, -0.006, -0.116, rake=0.2, w=0.031, **P(GREY, tex="stipple")))
    g.body(sweep([(-0.03, -0.112), (-0.09, -0.118, 0.012), (-0.168, -0.112, 0.012), (-0.176, -0.085)],
                 0.02, 0.008, bev=0.0015, **P(GREY)))
    g.body(prism([(-0.19, -0.028), (-0.188, -0.108, 0.008), (-0.166, -0.116, 0.008), (-0.161, -0.028)],
                 -0.0135, 0.0135, bev=0.003, seg=3, **P(GREY, tex="lines_x")))
    trigger(g, -0.07, -0.03, drop=0.024, w=0.0065, **M(tint=BLUED))
    # charging handle under the carry handle, selector behind the magazine, rubber butt pad
    g.action(prism([(-0.068, 0.046), (-0.064, 0.066, 0.002), (-0.04, 0.066, 0.002), (-0.035, 0.046)],
                   -0.0065, 0.0065, bev=0.0008, **B()))
    g.body(prism([(0.21, 0.004), (0.214, 0.014, 0.002), (0.236, 0.012, 0.002), (0.232, 0.002, 0.002)],
                 -0.0265, -0.0245, bev=0.0004, **M()))
    g.body(prism([(0.3, 0.05, 0.006), (0.313, 0.05, 0.006), (0.313, -0.062, 0.006), (0.3, -0.062, 0.006)],
                 -0.024, 0.024, bev=0.0025, **R(tex="lines_x")))
    g.body(prism([(0.13, 0.05), (0.15, 0.064, 0.012), (0.27, 0.064, 0.012), (0.288, 0.05)], -0.021, 0.021,
                 bev=0.004, seg=3, **R()))                                              # cheek rest
    side_pins(g, [(0.05, 0.03), (0.25, 0.02), (-0.1, 0.03), (0.2, -0.015)], 0.0245, r=0.002)
    # magazine behind the grip, curving forward
    curved_mag(g, (0.165, -0.012), (0.172, -0.1), (0.142, -0.19), 0.026, 0.0255, GREY, bullet_y=-0.006)
    g.anchor(muzzle=(0, 0.012, -0.48), sight=(0, 0.147, 0.09), grip=(0, -0.075, -0.015), support=(0, -0.07, -0.175),
             mag_at=(0, -0.12, 0.16))
    return g


# ================================================================== AK-47: steel, wood and the banana magazine

def ak47():
    g = Gun("ak47")
    yb = 0.014
    ak_receiver(g, -0.118, 0.155, -0.017, 0.036, 0.039, -0.082, port_z=(-0.085, -0.02), dimple=(-0.085, -0.035))
    ak_handle(g, -0.03, 0.029, 0.0195)
    selector(g, -0.06, 0.1, 0.017, 0.0195)
    # rear sight: base and the sloping leaf with its notch
    g.body(prism([(-0.142, 0.034), (-0.14, 0.057, 0.004), (-0.1, 0.061, 0.003), (-0.094, 0.034)], -0.0115, 0.0115,
                 bev=0.0012, **M()))
    leaf = prism([(-0.136, 0.059), (-0.134, 0.065, 0.001), (-0.099, 0.0755, 0.001), (-0.096, 0.0755),
                  (-0.096, 0.068), (-0.13, 0.059)], -0.009, 0.009, bev=0.0005, **M(tint=BLUED))
    leaf.cut(rbox((0.0034, 0.006, 0.012), (0, 0.0768, -0.097), 0.0005))
    g.body(leaf)
    g.body(rbox((0.021, 0.006, 0.008), (0, 0.067, -0.112), 0.0015, **M(bev=0.0005)))   # the slider
    # handguards
    g.body(section([(-0.0165, 0.031, 0.002), (0.0165, 0.031, 0.002), (0.0145, 0.054, 0.008), (-0.0145, 0.054, 0.008)],
                   -0.268, -0.142, bev=0.003, seg=3, **W(WALNUT_DARK)))
    g.body(section([(-0.011, -0.022, 0.005), (0.011, -0.022, 0.005), (0.0225, -0.007, 0.007), (0.022, 0.011, 0.003),
                    (0.0195, 0.017, 0.002), (0.0215, 0.025, 0.002), (0.0195, 0.031, 0.001), (-0.0195, 0.031, 0.001),
                    (-0.0215, 0.025, 0.002), (-0.0195, 0.017, 0.002), (-0.022, 0.011, 0.003), (-0.0225, -0.007, 0.007)],
                   -0.282, -0.13, bev=0.003, seg=3, **W()))
    g.body(section(fillet(rrect(0.046, 0.058, 0.012, 0, 0.005)), -0.131, -0.12, bev=0.001, **M()))
    g.body(section(fillet(rrect(0.04, 0.04, 0.012, 0, 0.003)), -0.292, -0.281, bev=0.001, **M()))
    # gas tube, gas block, barrel, cleaning rod, front sight, slant brake
    g.body(cyl(0.0085, -0.4, -0.262, (0, 0.045), n=18, **M(tint=BLUED, bev=0.0008)))
    g.body(prism([(-0.412, 0.006), (-0.412, 0.05, 0.006), (-0.394, 0.056, 0.004), (-0.38, 0.056, 0.002),
                  (-0.372, 0.006, 0.003)], -0.0105, 0.0105, bev=0.0012, **M()))
    barrel(g, -0.12, -0.588, yb, 0.0085, 0.0076)
    g.body(cyl(0.0027, -0.562, -0.29, (0, -0.002), n=10, **M(bev=0.0004)))
    g.body(lathe_r([(-0.566, 0.0), (-0.566, 0.004), (-0.56, 0.004, 0.001), (-0.56, 0.0)], (0, -0.002, 0), n=12, **M()))
    front_post(g, -0.53, 0.004, 0.076, w=0.019)
    brake = lathe_r([(-0.585, 0.0), (-0.585, 0.0108, 0.001), (-0.622, 0.0108, 0.001), (-0.622, 0.0)], (0, yb, 0),
                    n=20, **M(tint=BLUED))
    brake.cut(cyl(0.0048, -0.64, -0.6, (0, yb), n=14))
    brake.cut(rbox((0.04, 0.03, 0.04), (0, yb + 0.022, -0.632), 0.0).rot_x(-0.55, (0, yb + 0.012, -0.612)))
    g.body(brake)
    # stock and butt plate, grip, guard, trigger, magazine catch
    g.body(prism([(0.152, 0.034, 0.004), (0.4, 0.012, 0.006), (0.402, -0.1, 0.006), (0.3, -0.07, 0.06),
                  (0.152, -0.017, 0.004)], -0.0172, 0.0172, bev=0.006, seg=4, **W()))
    g.body(prism([(0.4, 0.0135, 0.003), (0.412, 0.0135, 0.004), (0.412, -0.1025, 0.004), (0.4, -0.1025, 0.003)],
                 -0.0178, 0.0178, bev=0.002, **M()))
    g.body(screw(0.0178, 0.406, 0.0, r=0.0022), screw(-0.0178, 0.406, -0.075, r=0.0022, side=-1))
    g.body(grip(0.058, -0.015, 0.098, -0.113, rake=0.28, w=0.029, **dict(slot="polymer", tint=BAKELITE, tex="lines_x")))
    guard(g, -0.036, 0.058, -0.016, depth=0.024, w=0.0095, h=0.0028)
    trigger(g, 0.01, -0.017, drop=0.02)
    g.body(prism([(-0.038, -0.016), (-0.036, -0.032, 0.002), (-0.031, -0.032, 0.002), (-0.03, -0.016)],
                 -0.0065, 0.0065, bev=0.0005, **M()))
    for z in (-0.28, 0.36):                                                            # sling loops
        y = -0.012 if z < 0 else -0.085
        g.body(sweep([(z - 0.008, y + 0.004), (z, y - 0.006, 0.005), (z + 0.008, y + 0.004)], 0.004, 0.003,
                     x=-0.019 if z < 0 else -0.018, **M(tint=BLUED, bev=0.0003)))
    # the banana magazine
    curved_mag(g, (-0.058, -0.004), (-0.064, -0.11), (-0.13, -0.198), 0.028, 0.025,
               BAKELITE, bullet_y=-0.002)
    g.mag(rbox((0.016, 0.008, 0.01), (0, -0.003, -0.087), 0.002, **dict(slot="polymer", tint=BAKELITE, bev=0.0008)))
    g.anchor(muzzle=(0, 0.014, -0.62), sight=(0, 0.079, -0.1), grip=(0, -0.065, 0.09), support=(0, -0.03, -0.2),
             mag_at=(0, -0.1, -0.075))
    return g


# ================================================================== AS Val: the integrally suppressed rifle

def asval():
    g = Gun("asval")
    yb = 0.016
    ak_receiver(g, -0.088, 0.125, -0.017, 0.035, 0.039, -0.055, port_z=(-0.06, -0.005))
    ak_handle(g, -0.02, 0.029, 0.0195)
    selector(g, -0.04, 0.085, 0.016, 0.0195)
    sup = lathe_r([(-0.112, 0.0), (-0.112, 0.0175, 0.002), (-0.118, 0.0198, 0.002), (-0.197, 0.0198, 0.001),
                   (-0.2, 0.0184), (-0.205, 0.0184), (-0.208, 0.021, 0.001), (-0.41, 0.021, 0.004),
                   (-0.425, 0.0175, 0.006), (-0.43, 0.009, 0.004), (-0.43, 0.0)], (0, yb, 0), n=28, **M())
    sup.cut(cyl(0.0045, -0.44, -0.415, (0, yb), n=14))
    g.body(sup)
    g.body(ring_band(0.021, -0.37, -0.355, (0, yb), 0.0022, **M(tint=BLUED)))
    front_post(g, -0.39, 0.03, 0.069, w=0.017, d=0.012)
    # rear sight
    g.body(prism([(-0.075, 0.042), (-0.072, 0.058, 0.003), (-0.04, 0.06, 0.002), (-0.035, 0.042)], -0.0105, 0.0105,
                 bev=0.001, **M()))
    leaf = prism([(-0.072, 0.058), (-0.07, 0.063, 0.001), (-0.05, 0.0715, 0.001), (-0.047, 0.0715), (-0.047, 0.065),
                  (-0.068, 0.058)], -0.008, 0.008, bev=0.0005, **M(tint=BLUED))
    leaf.cut(rbox((0.003, 0.005, 0.01), (0, 0.0725, -0.048), 0.0005))
    g.body(leaf)
    # handguard wrapped round the suppressor's back
    hg = section([(-0.012, -0.014, 0.006), (0.012, -0.014, 0.006), (0.0245, -0.002, 0.008), (0.0245, 0.023, 0.004),
                  (0.021, 0.027, 0.002), (-0.021, 0.027, 0.002), (-0.0245, 0.023, 0.004), (-0.0245, -0.002, 0.008)],
                 -0.19, -0.088, bev=0.005, seg=4, **P(tex="lines_x"))
    g.body(hg)
    # grip, guard, trigger, catch
    g.body(grip(0.052, -0.015, 0.092, -0.108, rake=0.25, w=0.029, **P(tex="stipple")))
    guard(g, -0.03, 0.052, -0.016, depth=0.023, w=0.0095, h=0.0028)
    trigger(g, 0.008, -0.017, drop=0.019)
    g.body(prism([(-0.032, -0.016), (-0.03, -0.03, 0.002), (-0.025, -0.03, 0.002), (-0.024, -0.016)],
                 -0.0065, 0.0065, bev=0.0005, **M()))
    # the skeleton stock
    g.body(prism([(0.118, 0.038), (0.118, -0.012), (0.142, -0.012, 0.004), (0.142, 0.038, 0.004)], -0.014, 0.014,
                 bev=0.0015, **M()))
    g.body(sweep([(0.135, 0.032), (0.368, 0.032)], 0.012, 0.011, round_=True, bev=0.0, **M(tint=BLUED)))
    g.body(sweep([(0.135, -0.004), (0.368, -0.05)], 0.012, 0.011, round_=True, bev=0.0, **M(tint=BLUED)))
    g.body(prism([(0.362, 0.045, 0.006), (0.382, 0.045, 0.006), (0.382, -0.069, 0.006), (0.362, -0.069, 0.006)],
                 -0.011, 0.011, bev=0.002, **M()))
    g.body(prism([(0.381, 0.044, 0.005), (0.39, 0.044, 0.005), (0.39, -0.068, 0.005), (0.381, -0.068, 0.005)],
                 -0.0115, 0.0115, bev=0.002, **R(tex="lines_x")))
    g.body(lathe_r([(-0.016, 0.0), (-0.016, 0.0045), (0.016, 0.0045), (0.016, 0.0)], (0, 0.0, 0.13), "x", n=14,
                   **B(bev=0.0005)))                                                   # the hinge
    # magazine
    curved_mag(g, (-0.032, -0.004), (-0.036, -0.075), (-0.062, -0.135), 0.024, 0.0245, GREY, bullet_y=-0.002)
    g.anchor(muzzle=(0, 0.016, -0.43), sight=(0, 0.074, -0.05), grip=(0, -0.06, 0.075), support=(0, -0.03, -0.14),
             mag_at=(0, -0.08, -0.05))
    return g


# ================================================================== USAS-12: the automatic shotgun

def usas12():
    g = Gun("usas12")
    yb = 0.014
    rec = prism([(-0.165, 0.056, 0.008), (-0.165, -0.032, 0.008), (-0.095, -0.036, 0.004), (0.07, -0.036, 0.004),
                 (0.16, -0.03, 0.005), (0.165, 0.056, 0.006)], -0.028, 0.028, bev=0.007, seg=4, **P())
    rec.cut(rbox((0.008, 0.008, 0.09), (0.028, 0.045, -0.06), 0.0035))                 # charging slot
    rec.cut(rbox((0.008, 0.024, 0.06), (0.028, 0.02, 0.0), 0.004))                      # ejection port
    rec.cut(rbox((0.044, 0.03, 0.082), (0, -0.04, -0.05), 0.003))                      # magazine well
    g.body(rec)
    g.action(rbox((0.016, 0.02, 0.055), (0.018, 0.02, 0.0), 0.003, **B()))
    handle = prism([(-0.11, 0.05), (-0.1, 0.112, 0.01), (-0.085, 0.128, 0.008), (0.1, 0.128, 0.008),
                    (0.11, 0.112, 0.008), (0.116, 0.05)], -0.0105, 0.0105, bev=0.0045, seg=3, **P())
    handle.cut(prism([(-0.078, 0.064), (-0.072, 0.112), (0.068, 0.112), (0.074, 0.064)], -0.05, 0.05, r=0.008))
    g.body(handle)
    rs = prism([(0.074, 0.124), (0.077, 0.157, 0.005), (0.094, 0.157, 0.005), (0.097, 0.124)], -0.0085, 0.0085,
               bev=0.0012, **M())
    rs.cut(cyl(0.0024, 0.04, 0.13, (0, 0.147), n=14))
    g.body(rs)
    # stock with a sling slot, ribbed butt pad
    st = prism([(0.15, 0.05, 0.005), (0.4, 0.04, 0.01), (0.405, 0.04), (0.405, -0.052), (0.4, -0.052, 0.01),
                (0.3, -0.046, 0.02), (0.2, -0.036, 0.02), (0.15, -0.03, 0.005)], -0.0245, 0.0245, bev=0.008, seg=4,
               **P())
    st.cut(prism([(0.33, 0.018), (0.38, 0.016), (0.38, 0.0), (0.33, 0.002)], -0.05, 0.05, r=0.006))
    g.body(st)
    g.body(prism([(0.404, 0.042, 0.008), (0.42, 0.042, 0.008), (0.42, -0.054, 0.008), (0.404, -0.054, 0.008)],
                 -0.025, 0.025, bev=0.003, **R(tex="lines_x")))
    # grip, guard, trigger, selector
    g.body(grip(0.066, -0.034, 0.104, -0.122, rake=0.25, w=0.032, **P(tex="stipple")))
    guard(g, 0.002, 0.066, -0.035, depth=0.024, w=0.011, h=0.005, **P())
    trigger(g, 0.032, -0.036, drop=0.019, w=0.0065)
    g.body(lathe_r([(0, 0.0), (0, 0.007, 0.001), (0.002, 0.007, 0.001), (0.002, 0.0)], (-0.028, 0.02, 0.055), "x",
                   n=16, **M()).rot("Z", math.pi, (-0.028, 0.02, 0.055)))
    g.body(prism([(0.052, 0.018), (0.056, 0.022, 0.002), (0.078, 0.012, 0.002), (0.074, 0.008)],
                 -0.0305, -0.0285, bev=0.0004, **M()))
    # handguard with vents, barrel and brake, front sight tower
    hg = section([(-0.03, -0.035, 0.012), (0.03, -0.035, 0.012), (0.03, 0.035, 0.01), (-0.03, 0.035, 0.01)],
                 -0.382, -0.165, bev=0.008, seg=4, **P(GREY))
    for i in range(5):
        hg.cut(rbox((0.08, 0.009, 0.026), (0, 0.012, -0.36 + i * 0.04), 0.0045))
    g.body(hg)
    barrel(g, -0.17, -0.53, yb, 0.0128)
    br = lathe_r([(-0.528, 0.0), (-0.528, 0.0155, 0.002), (-0.56, 0.0155, 0.003), (-0.56, 0.0)], (0, yb, 0), n=24,
                 **M(tint=BLUED))
    br.cut(cyl(0.0095, -0.57, -0.535, (0, yb), n=18))
    for z in (-0.54, -0.551):
        br.cut(rbox((0.05, 0.005, 0.006), (0, yb + 0.004, z), 0.002))
    g.body(br)
    fs = prism([(-0.418, 0.0), (-0.418, 0.112, 0.004), (-0.412, 0.155, 0.004), (-0.39, 0.155, 0.004),
                (-0.384, 0.112, 0.004), (-0.382, 0.0)], -0.008, 0.008, bev=0.0012, **M())
    fs.cut(cyl(0.0065, -0.44, -0.36, (0, 0.143), n=16))
    g.body(fs)
    g.body(cyl(0.0012, 0.132, 0.146, (0, -0.401), "y", 8, **M(bev=0)))
    side_pins(g, [(-0.14, 0.0), (0.13, 0.0), (0.12, 0.035), (-0.12, 0.04)], 0.028, r=0.0024)
    g.body(screw(0.0245, 0.2, 0.01), screw(-0.0245, 0.2, 0.01, side=-1))
    # charging handle
    g.action(lathe_r([(0.026, 0.0), (0.026, 0.0035), (0.038, 0.0035, 0.002), (0.039, 0.007, 0.001),
                      (0.05, 0.007, 0.003), (0.05, 0.0)], (0, 0.045, -0.08), "x", n=14, **B(bev=0.0004)))
    # the big box magazine
    mag_box(g, [(-0.088, -0.01), (-0.094, -0.208, 0.008), (-0.006, -0.212, 0.008), (-0.01, -0.01)], 0.042,
            ribs=[(-0.08, -0.096, -0.004), (-0.15, -0.098, -0.004)],
            plate=[(-0.098, -0.205), (-0.098, -0.222, 0.004), (-0.002, -0.226, 0.004), (-0.002, -0.209)])
    g.anchor(muzzle=(0, 0.014, -0.56), sight=(0, 0.147, 0.085), grip=(0, -0.075, 0.095), support=(0, -0.04, -0.28),
             mag_at=(0, -0.13, -0.05))
    return g


# ================================================================== SPAS-12: the pump shotgun with the heat shield

def spas12():
    g = Gun("spas12")
    yb = 0.034
    rec = prism([(-0.085, 0.05, 0.004), (-0.085, -0.022, 0.004), (0.06, -0.024, 0.004), (0.14, -0.02, 0.006),
                 (0.145, 0.046, 0.004), (0.12, 0.052, 0.01), (-0.06, 0.052, 0.006)], -0.023, 0.023, bev=0.005, seg=3,
                **M())
    rec.cut(rbox((0.03, 0.02, 0.07), (0, -0.028, -0.02), 0.004))                       # loading port
    rec.cut(rbox((0.008, 0.022, 0.06), (0.023, 0.03, -0.045), 0.004))                  # ejection port
    g.body(rec)
    g.body(rbox((0.024, 0.006, 0.06), (0, -0.016, -0.02), 0.002, **B()))               # elevator in the port
    g.body(rbox((0.016, 0.018, 0.055), (0.012, 0.03, -0.045), 0.003, **B()))           # bolt face
    # heat shield over the barrel, with its holes
    sh = lathe([(-0.448, 0.0185), (-0.448, 0.0215), (-0.086, 0.0215), (-0.086, 0.0185)], (0, yb, 0), "z", 28,
               closed=True, **M(bev=0.0008))
    for i in range(5):
        z = -0.13 - i * 0.06
        sh.cut(rbox((0.06, 0.012, 0.036), (0, yb + 0.006, z), 0.006))
        sh.cut(rbox((0.012, 0.06, 0.03), (0, yb + 0.01, z), 0.006))
    g.body(sh)
    barrel(g, -0.09, -0.49, yb, 0.0118, **B())
    mz = lathe_r([(-0.47, 0.0), (-0.47, 0.0135, 0.001), (-0.5, 0.0135, 0.002), (-0.5, 0.0)], (0, yb, 0), n=22,
                 **M(tint=BLUED))
    mz.cut(cyl(0.0092, -0.51, -0.48, (0, yb), n=18))
    g.body(mz)
    # tube magazine and its cap, barrel clamp, sling swivel
    g.body(lathe_r([(-0.08, 0.0), (-0.08, 0.0135), (-0.47, 0.0135, 0.001), (-0.47, 0.0)], (0, -0.006, 0), n=22,
                   **M(tint=BLUED)))
    g.body(lathe_r([(-0.468, 0.0), (-0.468, 0.0148, 0.001), (-0.492, 0.0148, 0.004), (-0.494, 0.0)], (0, -0.006, 0),
                   n=22, **M(tex="knurl")))
    g.body(prism([(-0.462, -0.02), (-0.462, 0.05, 0.008), (-0.446, 0.05, 0.008), (-0.446, -0.02, 0.008)],
                 -0.0165, 0.0165, bev=0.0015, **M()))
    g.body(sweep([(-0.462, -0.017), (-0.454, -0.028, 0.004), (-0.446, -0.017)], 0.005, 0.003, x=0.0,
                 **M(tint=BLUED, bev=0.0003)))
    # sights
    g.body(prism([(-0.44, 0.053), (-0.437, 0.067, 0.001), (-0.429, 0.067, 0.001), (-0.424, 0.053)], -0.0016, 0.0016,
                 bev=0.0004, **M()))
    for s in (-1, 1):
        g.body(prism([(-0.442, 0.053), (-0.441, 0.069, 0.002), (-0.426, 0.069, 0.002), (-0.424, 0.053)],
                     s * 0.008 - 0.0012, s * 0.008 + 0.0012, bev=0.0004, **M()))
    rs = prism([(0.008, 0.05), (0.01, 0.065, 0.002), (0.03, 0.065, 0.002), (0.032, 0.05)], -0.009, 0.009,
               bev=0.0008, **M())
    rs.cut(rbox((0.0036, 0.006, 0.04), (0, 0.066, 0.02), 0.0006))
    g.body(rs)
    # the pump, ribbed
    pump = section([(-0.024, -0.031, 0.012), (0.024, -0.031, 0.012), (0.0265, 0.012, 0.006), (0.022, 0.019, 0.003),
                    (-0.022, 0.019, 0.003), (-0.0265, 0.012, 0.006)], -0.305, -0.155, bev=0.006, seg=4, **P())
    for i in range(6):
        z = -0.29 + i * 0.024
        pump.cut(rbox((0.07, 0.008, 0.005), (0, -0.026, z), 0.002))
    g.action(pump)
    # grip, guard, trigger, safety, pins
    g.body(grip(0.066, -0.02, 0.104, -0.115, rake=0.25, w=0.031, **P(tex="stipple")))
    guard(g, 0.008, 0.066, -0.021, depth=0.024, w=0.0105, h=0.005, **P())
    trigger(g, 0.036, -0.022, drop=0.019, w=0.0062)
    g.body(rbox((0.006, 0.006, 0.006), (0, 0.004, 0.071), 0.002, **M(bev=0.0005)))
    side_pins(g, [(-0.07, 0.0), (0.12, 0.0), (0.1, 0.035)], 0.023, r=0.002)
    # folding stock: arm, hinge, butt and the hook
    g.body(lathe_r([(0.0, 0.0), (0.0, 0.007, 0.002), (0.014, 0.007, 0.002), (0.014, 0.0)], (0, 0.043, 0.14), "y",
                   n=16, **M()).rot("X", math.pi / 2, (0, 0.05, 0.14)).move(0, -0.008, 0))
    g.body(sweep([(0.14, 0.032), (0.405, 0.032)], 0.013, 0.011, round_=True, **M(tint=BLUED, bev=0)))
    g.body(prism([(0.4, 0.05, 0.006), (0.42, 0.05, 0.006), (0.42, -0.063, 0.006), (0.4, -0.063, 0.006)],
                 -0.0155, 0.0155, bev=0.002, **M()))
    g.body(prism([(0.419, 0.048, 0.005), (0.428, 0.048, 0.005), (0.428, -0.061, 0.005), (0.419, -0.061, 0.005)],
                 -0.016, 0.016, bev=0.002, **R(tex="lines_x")))
    g.body(sweep([(0.405, -0.055), (0.375, -0.067, 0.012), (0.35, -0.058, 0.008), (0.346, -0.05)], 0.02, 0.0075,
                 **M(bev=0.0012)))
    g.anchor(muzzle=(0, 0.034, -0.5), sight=(0, 0.071, 0.02), grip=(0, -0.07, 0.095), support=(0, -0.04, -0.23),
             port=(0, -0.045, -0.02))
    return g


# ================================================================== scopes

def scope(g, y, z_obj, z_eye, r_tube, r_obj, r_eye, lens_z, turret_z, eyecup=False):
    """A riflescope along z at height y: hollow tube, objective bell, eyepiece, glass recessed at both ends,
    turrets with knurled caps, a magnification ring. Returns the eyepiece glass's centre and radius."""
    ri_obj, ri_eye = r_obj - 0.0035, r_eye - 0.004
    prof = [(z_eye, r_eye - 0.002), (z_eye - 0.004, r_eye, 0.002), (z_eye - 0.04, r_eye, 0.004),
            (z_eye - 0.055, r_tube + 0.003, 0.004), (z_eye - 0.07, r_tube, 0.003),
            (z_obj + 0.075, r_tube, 0.003), (z_obj + 0.06, r_obj, 0.006), (z_obj + 0.004, r_obj, 0.002),
            (z_obj, r_obj - 0.0015), (z_obj, ri_obj), (z_obj + 0.012, ri_obj), (z_obj + 0.06, r_tube - 0.003),
            (z_eye - 0.04, r_tube - 0.003), (z_eye - 0.02, ri_eye), (z_eye, ri_eye)]
    g.body(lathe_r(prof, (0, y, 0), n=32, closed=True, **M(bev=0)))
    g.body(lathe([(z_obj + 0.013, 0.0), (z_obj + 0.0125, ri_obj * 0.6), (z_obj + 0.012, ri_obj),
                  (z_obj + 0.0135, ri_obj), (z_obj + 0.0145, 0.0)], (0, y, 0), n=32,
                 **dict(slot="glass", tint=LENS, bev=0)))
    g.body(lathe([(lens_z - 0.0015, 0.0), (lens_z - 0.0015, ri_eye), (lens_z, ri_eye), (lens_z + 0.0005, ri_eye * 0.6),
                  (lens_z + 0.001, 0.0)], (0, y, 0), n=32, **dict(slot="glass", tint=LENS, bev=0)))
    # magnification ring, knurled
    g.body(lathe_r([(z_eye - 0.058, r_tube + 0.0005), (z_eye - 0.056, r_tube + 0.0045, 0.001),
                    (z_eye - 0.044, r_tube + 0.0045, 0.001), (z_eye - 0.042, r_tube + 0.0005)], (0, y, 0), n=28,
                   **M(tex="knurl", bev=0)))
    # turret saddle and the turrets
    g.body(rbox((2 * r_tube + 0.006, 2 * r_tube + 0.004, 0.042), (0, y, turret_z), r_tube, **M(bev=0.0015)))
    g.body(lathe_r([(0, 0.0), (0, 0.0105, 0.001), (0.006, 0.0105), (0.0065, 0.0115, 0.001), (0.019, 0.0115, 0.002),
                    (0.019, 0.0)], (0, y + r_tube + 0.001, turret_z), "y", n=28, **M(tex="knurl", bev=0)))
    g.body(lathe_r([(0, 0.0), (0, 0.009, 0.001), (0.016, 0.009, 0.002), (0.016, 0.0)], (r_tube + 0.002, y, turret_z),
                   "x", n=24, **M(tex="knurl", bev=0)))
    g.body(lathe_r([(0, 0.0), (0, 0.008, 0.001), (0.01, 0.008, 0.002), (0.01, 0.0)], (-r_tube - 0.002, y, turret_z),
                   "x", n=24, **M(bev=0)).rot("Z", math.pi, (-r_tube - 0.002, y, turret_z)))
    return (0.0, y, lens_z), ri_eye


# ================================================================== T-5000: the bolt-action sniper rifle

def t5000():
    g = Gun("t5000")
    yb = 0.042
    ch = prism([(-0.262, 0.026, 0.006), (-0.262, -0.014, 0.006), (-0.2, -0.026, 0.008), (0.1, -0.026, 0.004),
                (0.1, 0.026, 0.004)], -0.023, 0.023, bev=0.004, seg=3, **M(tint=OLIVE))
    for i in range(4):                                                                 # M-LOK slots
        z = -0.24 + i * 0.04
        for s in (-1, 1):
            ch.cut(rbox((0.004, 0.009, 0.03), (s * 0.023, 0.002, z), 0.0045))
    ch.cut(rbox((0.034, 0.03, 0.08), (0, -0.03, 0.02), 0.003))                         # magazine well
    g.body(ch)
    g.body(rail(-0.25, -0.17, -0.034, w=0.02, **M()))                                   # bottom rail stub
    # round receiver, ejection port, bolt, bolt shroud, top rail
    rec = lathe_r([(-0.1, 0.0), (-0.1, 0.0175, 0.004), (0.16, 0.0175, 0.003), (0.16, 0.0)], (0, yb, 0), n=28, **M())
    rec.cut(rbox((0.016, 0.014, 0.065), (0.016, yb + 0.004, 0.05), 0.003))
    g.body(rec)
    g.body(lathe_r([(0.158, 0.0), (0.158, 0.0155), (0.19, 0.0145, 0.004), (0.192, 0.0)], (0, yb, 0), n=24,
                   **M(tint=BLUED)))
    g.body(rail(-0.098, 0.158, 0.057, w=0.021, **M()))
    g.action(cyl(0.0125, 0.02, 0.128, (0, yb), n=20, **B(bev=0.0008)))
    bolt_h = lathe_r([(0.01, 0.0), (0.01, 0.0036), (0.042, 0.0036, 0.002), (0.046, 0.0085, 0.003),
                      (0.062, 0.0085, 0.005), (0.062, 0.0)], (0, yb - 0.002, 0.115), "x", n=16, **B(bev=0.0004))
    g.action(bolt_h.rot("Z", -0.45, (0.0, yb - 0.002, 0.115)))
    # fluted heavy barrel, the ported brake
    bar = lathe_r([(-0.1, 0.0), (-0.1, 0.0128), (-0.3, 0.0125), (-0.6, 0.0112, 0.001), (-0.6, 0.0)], (0, yb, 0),
                  n=24, **M(tint=BLUED))
    for k in range(6):
        a = k * math.pi / 3
        bar.cut(rbox((0.0035, 0.004, 0.24), (0, yb + 0.0138, -0.4), 0.0017).rot("Z", a, (0, yb, -0.4)))
    g.body(bar)
    br = section(fillet(rrect(0.032, 0.026, 0.008, 0, yb)), -0.672, -0.6, bev=0.0015, **M())
    br.cut(cyl(0.0055, -0.69, -0.65, (0, yb), n=14))
    for z in (-0.618, -0.636, -0.654):
        br.cut(rbox((0.05, 0.016, 0.009), (0, yb, z), 0.003))
    g.body(br)
    # grip, guard, trigger, mag release
    g.body(grip(0.11, -0.025, 0.15, -0.118, rake=0.22, w=0.031, **P(tex="stipple")))
    guard(g, 0.05, 0.11, -0.026, depth=0.024, w=0.011, h=0.0045, **M(tint=OLIVE))
    trigger(g, 0.083, -0.027, drop=0.018, w=0.006)
    g.body(prism([(0.044, -0.026), (0.042, -0.04, 0.002), (0.05, -0.042, 0.002), (0.052, -0.026)], -0.008, 0.008,
                 bev=0.0005, **M()))
    # skeleton stock, cheek rest on posts, rubber pad, monopod
    st = prism([(0.095, 0.028, 0.004), (0.41, 0.028, 0.006), (0.418, 0.0, 0.005), (0.418, -0.065, 0.006),
                (0.395, -0.07, 0.008), (0.24, -0.06, 0.02), (0.16, -0.036, 0.01), (0.095, -0.026, 0.004)],
               -0.012, 0.012, bev=0.0035, seg=3, **M(tint=OLIVE))
    st.cut(prism([(0.17, 0.015), (0.385, 0.015), (0.39, -0.048), (0.24, -0.046), (0.175, -0.024)], -0.05, 0.05,
                 r=0.01))
    g.body(st)
    g.body(prism([(0.25, 0.034), (0.258, 0.07, 0.01), (0.37, 0.07, 0.01), (0.376, 0.034, 0.004)], -0.0185, 0.0185,
                 bev=0.004, seg=3, **R()))
    for z in (0.27, 0.355):
        g.body(cyl(0.0035, 0.024, 0.04, (0, z), "y", 12, **B(bev=0.0004)))
    g.body(prism([(0.417, 0.068, 0.008), (0.44, 0.068, 0.008), (0.44, -0.072, 0.008), (0.417, -0.072, 0.008)],
                 -0.021, 0.021, bev=0.003, **R(tex="lines_x")))
    g.body(cyl(0.006, -0.1, -0.06, (0, 0.36), "y", 16, **M(tint=OLIVE, bev=0.001)))
    g.body(lathe_r([(0, 0.0), (0, 0.009, 0.001), (0.006, 0.009, 0.002), (0.006, 0.0)], (0, -0.106, 0.36), "y", n=16,
                   **R()))
    side_pins(g, [(0.05, -0.012), (-0.06, 0.012)], 0.023, r=0.0022)
    # scope rings and the scope
    for z in (-0.05, 0.09):
        base = prism([(z - 0.011, 0.062), (z - 0.009, 0.104, 0.003), (z + 0.009, 0.104, 0.003), (z + 0.011, 0.062)],
                     -0.0118, 0.0118, bev=0.0012, **M())
        g.body(base)
        g.body(lathe_r([(z - 0.009, 0.015), (z - 0.009, 0.0185, 0.001), (z + 0.009, 0.0185, 0.001), (z + 0.009, 0.015)],
                       (0, 0.118, 0), n=28, closed=True, **M(bev=0)))
        g.body(screw(0.0118, z, 0.07, r=0.002), screw(-0.0118, z, 0.07, r=0.002, side=-1))
    lens, lr = scope(g, 0.118, -0.19, 0.196, 0.015, 0.0235, 0.0205, 0.186, 0.02)
    # box magazine
    mag_box(g, [(-0.016, -0.018), (-0.019, -0.09, 0.004), (0.058, -0.09, 0.004), (0.055, -0.018)], 0.03,
            plate=[(-0.021, -0.088), (-0.021, -0.096, 0.003), (0.06, -0.096, 0.003), (0.06, -0.088)])
    g.mag(lathe_r([(0.04, 0.0), (0.04, 0.0055), (0.0, 0.0055), (-0.01, 0.0025, 0.004), (-0.012, 0.0)],
                  (0, -0.013, 0), n=12, **B(tint=BRASS, bev=0.0003)))
    g.anchor(muzzle=(0, 0.042, -0.67), sight=(0, 0.118, 0.2), grip=(0, -0.07, 0.135), support=(0, -0.03, -0.12),
             mag_at=(0, -0.06, 0.02), lens=lens)
    g.lens_radius = lr
    return g


# ================================================================== Dragunov: the semi-automatic marksman rifle

def dragunov():
    g = Gun("dragunov")
    yb = 0.02
    ak_receiver(g, -0.118, 0.155, -0.017, 0.04, 0.038, -0.082, port_z=(-0.085, -0.02))
    ak_handle(g, -0.03, 0.033, 0.019)
    selector(g, -0.06, 0.1, 0.02, 0.019)
    # handguard with slanted vents
    hg = section([(-0.016, -0.013, 0.008), (0.016, -0.013, 0.008), (0.0225, 0.004, 0.008), (0.0215, 0.032, 0.008),
                  (0.012, 0.042, 0.006), (-0.012, 0.042, 0.006), (-0.0215, 0.032, 0.008), (-0.0225, 0.004, 0.008)],
                 -0.33, -0.12, bev=0.005, seg=4, **W())
    for i in range(3):
        z = -0.17 - i * 0.055
        hg.cut(rbox((0.07, 0.03, 0.009), (0, 0.016, z), 0.0045).rot_x(0.35, (0, 0.016, z)))
    g.body(hg)
    g.body(section(fillet(rrect(0.047, 0.058, 0.014, 0, 0.014)), -0.342, -0.328, bev=0.001, **M()))
    g.body(section(fillet(rrect(0.047, 0.058, 0.014, 0, 0.014)), -0.123, -0.112, bev=0.001, **M()))
    # gas block and tube, barrel, front sight, slotted flash hider
    g.body(cyl(0.0075, -0.415, -0.33, (0, 0.05), n=18, **M(tint=BLUED, bev=0.0008)))
    g.body(prism([(-0.425, 0.01), (-0.425, 0.055, 0.006), (-0.41, 0.06, 0.004), (-0.395, 0.06, 0.002),
                  (-0.388, 0.01, 0.003)], -0.0105, 0.0105, bev=0.0012, **M()))
    barrel(g, -0.12, -0.76, yb, 0.0095, 0.0078)
    front_post(g, -0.7, 0.012, 0.072, w=0.018)
    fh = lathe_r([(-0.75, 0.0), (-0.75, 0.0105, 0.001), (-0.83, 0.0105, 0.002), (-0.83, 0.0)], (0, yb, 0), n=24,
                 **M(tint=BLUED))
    fh.cut(cyl(0.006, -0.85, -0.8, (0, yb), n=14))
    for k in range(5):
        a = k * 2 * math.pi / 5 + 0.3
        fh.cut(rbox((0.0035, 0.02, 0.05), (0, yb + 0.012, -0.806), 0.0017).rot("Z", a, (0, yb, -0.806)))
    g.body(fh)
    # thumbhole stock, cheek pad, butt pad
    st = prism([(0.152, 0.04, 0.004), (0.44, 0.037, 0.008), (0.455, 0.03, 0.006), (0.458, -0.098, 0.008),
                (0.44, -0.106, 0.008), (0.24, -0.088, 0.02), (0.18, -0.098, 0.012), (0.157, -0.094, 0.008),
                (0.125, -0.02, 0.02), (0.12, -0.016)], -0.016, 0.016, bev=0.006, seg=4, **W())
    st.cut(prism([(0.2, 0.018), (0.43, 0.016), (0.432, -0.07), (0.25, -0.064), (0.192, -0.058), (0.186, 0.0)],
                 -0.05, 0.05, r=0.012))
    g.body(st)
    g.body(prism([(0.25, 0.036), (0.258, 0.058, 0.008), (0.358, 0.058, 0.008), (0.368, 0.036)], -0.0185, 0.0185,
                 bev=0.004, seg=3, **R(tint=(0.04, 0.03, 0.022))))
    g.body(prism([(0.455, 0.036, 0.005), (0.468, 0.036, 0.005), (0.468, -0.104, 0.005), (0.455, -0.104, 0.005)],
                 -0.0165, 0.0165, bev=0.002, **R(tex="lines_x")))
    guard(g, -0.034, 0.12, -0.016, depth=0.026, w=0.0095, h=0.0028)
    trigger(g, 0.01, -0.017, drop=0.02)
    g.body(prism([(-0.036, -0.016), (-0.034, -0.032, 0.002), (-0.029, -0.032, 0.002), (-0.028, -0.016)],
                 -0.0065, 0.0065, bev=0.0005, **M()))
    # PSO side mount (left), its arm over to the scope, the clamp lever
    g.body(prism([(-0.045, 0.012), (-0.045, 0.04, 0.003), (0.085, 0.04, 0.003), (0.085, 0.012)], -0.0205, -0.0185,
                 bev=0.0005, **M()))
    g.body(prism([(-0.04, 0.016), (-0.037, 0.093, 0.006), (0.075, 0.093, 0.006), (0.08, 0.016)], -0.03, -0.0205,
                 bev=0.0015, **M()))
    g.body(prism([(-0.035, 0.084), (-0.033, 0.097, 0.003), (0.07, 0.097, 0.003), (0.072, 0.084)], -0.024, 0.008,
                 bev=0.0012, **M()))
    g.body(sweep([(0.06, 0.03), (0.07, 0.022, 0.006), (0.1, 0.018)], 0.005, 0.004, x=-0.032, **M(bev=0.0004)))
    lens, lr = scope(g, 0.108, -0.15, 0.13, 0.0125, 0.019, 0.0175, 0.124, 0.0)
    g.body(lathe_r([(0.126, 0.012), (0.126, 0.0175, 0.001), (0.148, 0.0185, 0.003), (0.168, 0.0195, 0.002),
                    (0.168, 0.0165), (0.14, 0.0135), (0.13, 0.012)], (0, 0.108, 0), n=28, closed=True,
                   **R(tex="lines_x", bev=0)))                                          # rubber eyecup
    g.body(lathe_r([(0, 0.0), (0, 0.0065, 0.001), (0.012, 0.0065, 0.002), (0.012, 0.0)], (-0.016, 0.108, -0.03),
                   "x", n=16, **M()).rot("Z", math.pi, (-0.016, 0.108, -0.03)))         # reticle lamp housing
    # magazine
    curved_mag(g, (-0.045, -0.006), (-0.049, -0.07), (-0.066, -0.118), 0.034, 0.027, GUNMETAL, slot="metal",
               bullet_y=-0.002)
    g.anchor(muzzle=(0, 0.02, -0.83), sight=(0, 0.108, 0.17), grip=(0, -0.06, 0.145), support=(0, -0.02, -0.22),
             mag_at=(0, -0.08, -0.05), lens=lens)
    g.lens_radius = lr
    return g


BUILDERS = [p19, p90, type95, ak47, asval, usas12, spas12, t5000, dragunov]
