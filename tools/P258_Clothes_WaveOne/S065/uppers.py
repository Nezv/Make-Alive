"""The five uppers (S065). Each is fitted over the body and over every bottom (`unders`), so any pair works."""
import numpy as np

import details as d
from body import Surface
from cloth import Mesh, Skin
from shells import around, sleeve, table, upper_trunk


def fit_upper(body, mesh, g, unders, clear, extra=(), parts=("trunk",), **how):
    trunk_target = [(body.v, body.torso_t)] + [u.arrays(("trunk", "legs")) for u in unders] + list(extra)
    target = Surface.join(trunk_target)
    for u in unders:  # pockets and loops: asked for from straight outside only (their own walls face every way)
        v, t = u.arrays(("detail",))
        if len(t):
            p = Surface(v, t).p
            p = p[p[:, 2] > body.crotch]
            out = (p - (0, body.neck_y, 0)) * (1, 1, 0)
            target.p = np.vstack((target.p, p))
            target.n = np.vstack((target.n, out / np.linalg.norm(out, axis=1)[:, None]))
    arms = Surface(body.v, body.arm_t)
    xa, zb = g["xa"], g["z_bot"]

    def torso(p):
        return (np.abs(p[:, 0]) < xa - 0.006) | (p[:, 2] < zb - 0.012)

    pairs = [(part, target, torso if "arm" in mesh.part else None) for part in parts]  # no sleeves: all of it
    if "arm" in mesh.part:
        end = g["arm_end"]
        a, b = body.arm_axis(end)

        def arm(p):
            q = np.abs(p[:, 0])
            along = (np.stack((q, p[:, 1], p[:, 2]), axis=1) - a) @ b
            return along < -0.002

        pairs.append(("arm", arms, arm))
    mesh.fit(pairs, clear, **how)


def upper_cover(body, g, hem, arm=None, top_level=None):
    return dict(hem=hem, torso_top=g["z_bot"] - 0.012, arm=arm, open=g.get("opening"))


def sleeves(body, mesh, g, stations, mat, **kw):
    sleeve(body, mesh, g, stations, mat, **kw)
    g["arm_end"] = stations[-1][0]


# ---- 1: the reference's open hooded jacket over a long curved-hem tee -------------------------------------------
def long_tee(body, unders):
    m = Mesh()
    g = upper_trunk(body, m, unders, dict(
        hem=around(-0.62, -0.20, -0.62), rows=(0, 0.05, 0.17, 0.32, 0.48, 0.64, 0.82, 1.0),
        ease=[(-0.7, 0.0085), (1.0, 0.0075), (2.0, 0.0055), (4.0, 0.0050)], drape=0.45,
        armhole=dict(bottom=3.72, x=0.88, lift=0.005, deep=0.002), neck=dict(rx=1.30, front=4.62, back=4.88),
        top_ease=0.0045, sharp_rows=(1,)), "tee")
    fit_upper(body, m, g, unders, 0.0025)
    d.band(m, g["ids"][-1], 0.008, -0.003, "tee_trim", centre=np.array((0, body.neck_y, 0)))
    return m, g


def jacket(body, unders):
    tee, tg = long_tee(body, unders)
    m = Mesh()
    gap = [(-0.2, 25.0), (1.0, 23.0), (2.0, 21.0), (3.0, 23.0), (4.0, 31.0), (5.0, 46.0)]
    hem = around(-0.16, -0.12, -0.24)
    g = upper_trunk(body, m, list(unders), dict(
        hem=hem, rows=(0, 0.085, 0.20, 0.36, 0.52, 0.68, 0.85, 1.0),
        ease=[(-0.3, 0.0230), (0.0, 0.0250), (1.0, 0.0280), (2.0, 0.0300), (3.0, 0.0250), (4.0, 0.0180)], drape=0.05,
        boxy=0.99,
        row_ease={0.085: 0.0015}, open=gap,
        armhole=dict(bottom=3.55, x=0.95, lift=0.018, deep=0.017, lean=0.012),
        neck=dict(rx=1.62, front=4.55, back=5.06, lift=0.013), top_ease=0.0192, sharp_rows=(1,),
        sharp_cols=(7, 13), mat_at=lambda r, i: "jacket_trim" if r == 0 else "jacket"), "jacket")
    g["opening"] = gap
    sleeves(body, m, g, [
        (0.27, 0.0180, {}), (0.40, 0.0170, {}), (0.485, 0.0200, {}), (0.53, 0.0165, {"sharp": True}),
        (0.60, 0.0190, {}), (0.74, 0.0185, {}), (0.875, 0.0230, {"sharp": True, "drop": 0.008}),
        (0.915, 0.0115, {"sharp": True}), (0.925, 0.0135, {"sharp": True, "mat": "jacket_trim"}),
        (1.005, 0.0120, {"mat": "jacket_trim"})], "jacket", cap_out=0.018)
    under = tee.arrays(("trunk",))
    fit_upper(body, m, g, unders, 0.0050, extra=[under])
    skin = Skin(m, ("trunk",))
    trunk = g["trunk"]
    z = body.z
    half = lambda zz: table(gap, body.level(zz))

    # two big lighter pockets low on the front, their top edge slanting to the side
    def pocket(zz, far, near=3.0):
        a = half(zz) + near
        return (zz, [a, a + (far - a) * 0.35, a + (far - a) * 0.70, far])

    z_low = z(hem(40)) + 0.022
    d.torso_patch(m, skin, trunk, [pocket(z(2.05), 44), pocket(z(1.55), 66), pocket(z(0.75), 75),
                                   pocket(z_low, 71)],
                  lambda r, c: (0.0050, 0.0200, 0.0190, 0.0060)[c] * (0.6, 1.0, 1.15, 0.5)[r] + 0.001,
                  "jacket_panel")
    # the wide collar: down the front edges to the chest, notched, round the neck behind
    ids, base = g["ids"], g["base"]
    edge = [ids[base - 1][0], ids[base][0], ids[base + 1][0], ids[base + 2][0], ids[base + 3][0], ids[base + 4][0]]
    path = [m.v[i].copy() for i in edge]
    path[0] = path[0] * 0.5 + path[1] * 0.5
    mid = path[3] * 0.5 + path[4] * 0.5
    path.insert(4, mid)
    ring = [m.v[ids[-1][i]].copy() for i in (2, 4, 6, 8, 10)]
    ways = [(1, 0, -0.1)] * 3 + [(1, 0, -0.15), (1, 0, -0.35), (1, 0, -0.55), (0.9, -0.1, -0.7)]
    widths = [0.006, 0.044, 0.068, 0.088, 0.062, 0.096, 0.068]
    for k, i in enumerate((2, 4, 6, 8, 10)):
        p = ring[k]
        out = d.unit((p - np.array((0, body.neck_y, p[2]))) * (1, 1, 0))
        ways.append(out * (0.8, 0.8, 0) + np.array((0, 0, -0.65)))
        widths.append((0.058, 0.046, 0.044, 0.054, 0.060)[k])
    d.flap(m, Skin(m, ("trunk", "arm")), path + ring, [np.array(w, float) for w in ways], widths, "jacket_panel",
           lift=(0.0065, 0.0140, 0.0085))
    d.band(m, ids[-1], 0.010, -0.001, "jacket", closed=False, centre=np.array((0, body.neck_y, 0)))
    # the hood lying on the back
    d.hood_down(m, skin, trunk, [(z(4.85), 0.066, 0.022), (z(4.45), 0.094, 0.047), (z(3.75), 0.090, 0.058),
                                 (z(3.22), 0.056, 0.038), (z(2.98), 0.016, 0.010)], "jacket")
    # one big button, cords with toggles
    p, n = d.torso_at(skin, trunk, half(z(3.35)) + 9, z(3.35))
    m.button(p, n, 0.0105, "button", high=0.006, sides=8)
    skin = Skin(m, ("trunk", "detail"))
    for sgn in (1, -1):
        d.cord(m, skin, trunk, 40, z(0.55), z(hem(40)) - 0.085 * body.tall, "jacket_trim", sgn, off=0.016)
    m.rim(0.0040, 0.014)
    tee.rim(0.0025, 0.010)
    m.merge(tee)
    cover = dict(hem=(z(-0.62) + 0.045, z(-0.12) + 0.015), torso_top=g["z_bot"] - 0.012,
                 arm=(0.23, 0.97), open=None)
    return m, cover


def shell(body, unders, spec, mat, stations=None, clear=0.0030, cap_out=0.008, sleeve_mat=None, **how):
    """The trunk and sleeves of an upper, fitted over body and bottoms: what the other four are made from."""
    m = Mesh()
    g = upper_trunk(body, m, unders, spec, mat)
    if stations:
        sleeves(body, m, g, stations, sleeve_mat or mat, cap_out=cap_out)
    fit_upper(body, m, g, unders, clear, **how)
    return m, g


def done(body, m, g, hem, arm=None, thick=0.0028, depth=0.011):
    m.rim(thick, depth)
    zs = [body.z(hem(t)) for t in range(0, 181, 15)]
    return m, dict(hem=(min(zs), max(zs) + 0.022), torso_top=g["z_bot"] - 0.012, arm=arm, open=None)


def neck_centre(body):
    return np.array((0, body.neck_y, 0))


# ---- 2: a fitted tee, short sleeves, crew neck ------------------------------------------------------------------
def fitted(body, unders):
    hem = around(0.78, 0.72, 0.72)
    m, g = shell(body, unders, dict(
        hem=hem, rows=(0, 0.045, 0.17, 0.32, 0.48, 0.64, 0.82, 1.0),
        ease=[(0.5, 0.0065), (1.0, 0.0062), (2.0, 0.0046), (4.0, 0.0044)], drape=0.9,
        armhole=dict(bottom=3.70, x=0.89, lift=0.005, deep=0.002), neck=dict(rx=1.28, front=4.66, back=4.95),
        top_ease=0.0042, sharp_rows=(1,)), "fitted",
        [(0.22, 0.0040, {}), (0.29, 0.0034, {"sharp": True}), (0.33, 0.0032, {"sharp": True}),
         (0.355, 0.0040, {"mat": "fitted_trim"})], clear=0.0026, cap_out=0.019)
    d.band(m, g["ids"][-1], 0.008, -0.003, "fitted_trim", centre=neck_centre(body))
    return done(body, m, g, hem, arm=(0.23, 0.31), thick=0.0024)


# ---- 3: a tank top: deep scoop, narrow straps, ribbed edges ------------------------------------------------------
def tank(body, unders):
    hem = around(0.85, 0.80, 0.85)
    m, g = shell(body, unders, dict(
        hem=hem, rows=(0, 0.05, 0.17, 0.32, 0.48, 0.64, 0.82, 1.0),
        ease=[(0.5, 0.0060), (1.0, 0.0056), (2.0, 0.0040), (4.0, 0.0040)], drape=0.9,
        armhole=dict(bottom=3.78, x=0.83, lift=0.0065, deep=0.002, lean=0.003),
        neck=dict(rx=1.52, front=4.20, back=4.72, round=1.2), top_ease=0.0040, sharp_rows=(1,),
        mat_at=lambda r, i: "tank_trim" if r == 0 else "tank"), "tank", clear=0.0026, outward=True)
    d.band(m, g["ids"][-1], 0.0045, -0.002, "tank_trim", centre=neck_centre(body))
    return done(body, m, g, hem, thick=0.0030, depth=0.008)


# ---- 4: a hoodie: loose, ribbed hem and cuffs, kangaroo pocket, hood down ----------------------------------------
def hoodie(body, unders):
    hem = around(0.45, 0.42, 0.40)
    m, g = shell(body, unders, dict(
        hem=hem, rows=(0, 0.10, 0.17, 0.33, 0.50, 0.67, 0.84, 1.0),
        ease=[(0.0, 0.0170), (1.0, 0.0240), (2.0, 0.0270), (3.0, 0.0230), (4.0, 0.0160)], drape=0.05, boxy=0.99,
        row_ease={0.0: -0.0055, 0.10: -0.0050, 0.17: 0.0045},
        armhole=dict(bottom=3.50, x=0.96, lift=0.016, deep=0.016, lean=0.011),
        neck=dict(rx=1.55, front=4.50, back=5.02, lift=0.012), top_ease=0.0170, sharp_rows=(1, 2),
        mat_at=lambda r, i: "hoodie_trim" if r == 0 else "hoodie"), "hoodie",
        [(0.27, 0.0170, {}), (0.40, 0.0165, {}), (0.50, 0.0190, {}), (0.58, 0.0150, {"sharp": True}),
         (0.66, 0.0185, {}), (0.78, 0.0180, {}), (0.885, 0.0220, {"sharp": True, "drop": 0.008}),
         (0.915, 0.0085, {"sharp": True}), (0.925, 0.0090, {"mat": "hoodie_trim"}),
         (1.005, 0.0080, {"mat": "hoodie_trim"})], clear=0.0048, cap_out=0.016)
    trunk, z = g["trunk"], body.z
    skin = Skin(m, ("trunk",))
    low = z(hem(0)) + 0.040
    # the kangaroo pocket: one panel across the belly, its sides slanting in to hand openings
    for sgn in (1, -1):
        d.torso_patch(m, skin, trunk, [(z(1.95), [0.0, 10, 20, 27]), (z(1.55), [0.0, 13, 28, 42]),
                                       (z(1.05), [0.0, 17, 35, 56]), (low, [0.0, 17, 35, 54])],
                      lambda r, c: (0.0120, 0.0125, 0.0110, 0.0065)[c], "hoodie", sides=(sgn,))
    d.band(m, g["ids"][-1], 0.015, 0.0010, "hoodie_trim", centre=neck_centre(body))
    d.hood_down(m, skin, trunk, [(z(4.85), 0.072, 0.026), (z(4.45), 0.104, 0.052), (z(3.70), 0.100, 0.064),
                                 (z(3.05), 0.070, 0.044), (z(2.70), 0.020, 0.012)], "hoodie")
    skin = Skin(m, ("trunk", "detail"))
    for sgn in (1, -1):
        d.cord(m, skin, trunk, 11, z(4.30), z(2.35), "cord", sgn, off=0.0065, steps=7)
    return done(body, m, g, hem, arm=(0.23, 0.97), thick=0.0040, depth=0.014)


# ---- 5: a button shirt: curved tails, pointed collar, sleeves rolled to above the elbow -------------------------
def shirt(body, unders):
    hem = around(0.30, 1.00, 0.22)
    m, g = shell(body, unders, dict(
        hem=hem, rows=(0, 0.05, 0.18, 0.33, 0.50, 0.66, 0.83, 1.0),
        ease=[(0.0, 0.0105), (1.0, 0.0105), (2.0, 0.0095), (3.0, 0.0085), (4.0, 0.0072)], drape=0.35,
        armhole=dict(bottom=3.62, x=0.91, lift=0.008, deep=0.006, lean=0.007),
        neck=dict(rx=1.30, front=4.60, back=4.98, lift=0.008), top_ease=0.0068, sharp_rows=(1,),
        sharp_cols=(7, 13)), "shirt",
        [(0.24, 0.0095, {}), (0.33, 0.0092, {}), (0.400, 0.0100, {"sharp": True}),
         (0.408, 0.0165, {"sharp": True, "mat": "shirt_trim"}), (0.440, 0.0125, {"sharp": True, "mat": "shirt_trim"}),
         (0.448, 0.0170, {"sharp": True, "mat": "shirt_trim"}),
         (0.480, 0.0150, {"sharp": True, "mat": "shirt_trim"}), (0.488, 0.0075, {"mat": "shirt_trim"})],
        clear=0.0032, cap_out=0.018)
    trunk, z = g["trunk"], body.z
    skin = Skin(m, ("trunk",))
    top = g["front"][1] - 0.006
    low = z(hem(0)) + 0.008
    zs = np.linspace(top, low, 9)
    d.torso_patch(m, skin, trunk, [(float(h), [-4.2, 4.2]) for h in zs], 0.0030, "shirt_trim", sides=(1,))
    patched = Skin(m, ("trunk", "detail"))
    for h in np.linspace(top - 0.030, low + 0.045, 5):
        p, n = d.torso_at(patched, trunk, 0.3, float(h))
        m.button(p, n, 0.0048, "button", high=0.0026)
    d.torso_patch(m, skin, trunk, [(z(3.45), [17, 29, 42]), (z(2.95), [17, 29, 42]), (z(2.78), [20, 29, 39])],
                  0.0040, "shirt", sides=(1,))
    d.torso_patch(m, skin, trunk, [(z(3.58), [16.5, 29, 42.5]), (z(3.43), [16.5, 29, 42.5])], 0.0058,
                  "shirt_trim", sides=(1,))
    # the collar: a short stand, then its leaf turned down over it to two points
    stand = d.band(m, g["ids"][-1], 0.013, -0.0025, "shirt", centre=neck_centre(body))
    path = [m.v[stand[i]].copy() for i in range(0, 11)]
    path[0] = path[0] * 0.7 + path[1] * 0.3
    ways, widths = [], [0.040, 0.041, 0.027, 0.025, 0.025, 0.025, 0.025, 0.025, 0.025, 0.025, 0.025]
    for k, p in enumerate(path):
        out = d.unit((p - np.array((0, body.neck_y, p[2]))) * (1, 1, 0))
        ways.append(d.unit(out * 0.75 + np.array((0.12 if k < 2 else 0, 0, -0.75))))
    d.flap(m, Skin(m, ("trunk",)), path, ways, widths, "shirt_trim", lift=(0.0030, 0.0085, 0.0062))
    return done(body, m, g, hem, arm=(0.23, 0.45))


UPPERS = {"jacket": jacket, "fitted": fitted, "tank": tank, "hoodie": hoodie, "shirt": shirt}
