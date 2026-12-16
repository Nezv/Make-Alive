"""The five bottoms (S065), each a small table of rings over the one trouser loft."""
import numpy as np

import details as d
from body import Surface
from cloth import Mesh, Skin
from shells import Trunk, leg_z, trousers, waist_rows

HIP_ROWS = (1.0, 0.45)  # torso levels every pair of trousers has a ring at, below its waist


def fit_trousers(body, mesh, clear):
    # the body is not quite symmetric and the cloth is: both legs are fitted to both of the body's sides
    flip = np.array((-1.0, 1, 1))
    both = Surface.join([(body.v, body.torso_t), (body.v * flip, body.torso_t[:, ::-1])])
    mesh.fit([("trunk", Surface(body.v, body.torso_t), lambda p: p[:, 2] > body.crotch - 0.015),
              ("legs", both, lambda p: (p[:, 0] > -0.001) & (p[:, 2] < body.crotch + 0.03)),
              ("legs", both, lambda p: (p[:, 0] < 0.001) & (p[:, 2] < body.crotch + 0.03))], clear)
    keep_sides(mesh)


def keep_sides(mesh):
    """The legs are mirrored and never cross the middle."""
    side = {}
    for f, part in zip(mesh.f, mesh.part):
        if part == "legs":
            s = np.sign(sum(mesh.v[i][0] for i in f))
            for i in f:
                if abs(mesh.v[i][0]) > 1e-4:
                    side[i] = s
    for i, s in side.items():
        if mesh.v[i][0] * s < 0.0016:
            mesh.v[i][0] = 0.0016 * s


def pants(body, top, ease, legs, mat, band_mat, clear=0.0028, crotch_gap=0.009, band=0.024, high=0.013):
    """top: the waist's torso level. ease: (waist, hip, seat)."""
    m = Mesh()
    z_top = body.z(top)
    z_low = body.crotch + high
    rows = [(z_top, ease[0] + 0.0022, {}),
            (z_top - band, ease[0] + 0.0022, {"mat": band_mat, "sharp": True}),
            (z_top - band - 0.004, ease[0], {"sharp": True}),
            (body.z((top + 1.0) / 2 - 0.06), ease[1], {}),
            (body.z(1.0), ease[1], {}),
            ((body.z(1.0) + z_low) / 2, ease[2], {}),
            (z_low, ease[2], {})]
    g = trousers(body, m, rows, crotch_gap, legs, mat)
    fit_trousers(body, m, clear)
    return m, g


def leg_cover(body, top, u_end, band=0.0):
    return dict(trunk=(body.crotch + 0.02, body.z(top) - 0.012), legs=(leg_z(body, u_end) + 0.015, body.crotch - 0.0))


def finish(mesh, thick=0.003):
    mesh.rim(thick, 0.012)
    return mesh


def leggings(body):
    e = 0.0032
    legs = [(0.10, e, {}), (0.22, e, {}), (0.45, e, {}), (0.70, e, {}), (0.88, e, {}), (1.0, e + 0.0006, {}),
            (1.12, e, {}), (1.36, e, {}), (1.62, e, {}), (1.84, e, {}),
            (1.95, e, {"sharp": True}), (1.995, e + 0.0006, {})]
    m, g = pants(body, 1.78, (0.0030, 0.0034, 0.0034), legs, "legging", "legging_trim", clear=0.0022,
                 crotch_gap=0.009, band=0.032)
    return finish(m, 0.0022), leg_cover(body, 1.78, 1.97)


def jeans(body):
    legs = [(0.10, 0.008, {}), (0.24, 0.008, {}), (0.48, 0.009, {"rmin": 1.34}), (0.74, 0.009, {"rmin": 1.34}),
            (0.90, 0.011, {"rmin": 1.38}), (0.98, 0.008, {"rmin": 1.30, "sharp": True}),
            (1.07, 0.011, {"rmin": 1.40}), (1.30, 0.010, {"rmin": 1.40}), (1.56, 0.010, {"rmin": 1.39}),
            (1.76, 0.010, {"rmin": 1.38}), (1.84, 0.015, {"rmin": 1.52, "sharp": True}),
            (1.885, 0.008, {"rmin": 1.34, "sharp": True}), (1.935, 0.015, {"rmin": 1.50, "sharp": True}),
            (1.985, 0.012, {"rmin": 1.42, "sharp": True}),
            (2.01, 0.0125, {"rmin": 1.43, "mat": "denim_trim"})]
    m, g = pants(body, 1.62, (0.0055, 0.008, 0.0085), legs, "denim", "denim_trim")
    skin = Skin(m, ("trunk",))
    trunk, zt = g["trunk"], body.z(1.62)
    # fly, back pockets, front pocket mouths, belt loops, button
    d.torso_patch(m, skin, trunk, [(zt - 0.028, [0.5, 8]), (body.z(0.9), [0.5, 8]), (body.crotch + 0.036, [0.5, 3])],
                  0.0032, "denim", sides=(1,))
    d.torso_patch(m, Skin(m, ("trunk", "legs")), trunk, [(zt - 0.031, [132, 148, 164]), (body.z(0.75), [131, 148, 165]),
                                   (body.crotch + 0.006, [140, 151, 162])],
                  lambda r, c: 0.0045 if r < 2 else 0.0035, "denim_panel")
    d.torso_patch(m, skin, trunk, [(zt - 0.030, [27, 31]), (zt - 0.060, [38, 44]), (body.z(0.95), [56, 62]),
                                   (body.z(0.88), [70, 74])], 0.0028, "denim_trim")
    for theta in (36, 120):
        d.torso_patch(m, skin, trunk, [(zt + 0.002, [theta - 2.5, theta + 2.5]),
                                       (zt - 0.030, [theta - 2.5, theta + 2.5])], 0.005, "denim_trim")
    p, n = d.torso_at(skin, trunk, 0.2, zt - 0.012)
    m.button(p + n * 0.001, n, 0.0065, "metal")
    return finish(m), leg_cover(body, 1.62, 1.99)


def cargo(body):
    legs = [(0.10, 0.012, {}), (0.26, 0.017, {}), (0.50, 0.020, {"rmin": 1.68}), (0.74, 0.019, {"rmin": 1.62}),
            (0.90, 0.021, {"rmin": 1.62}), (0.98, 0.012, {"rmin": 1.42, "sharp": True}),
            (1.07, 0.022, {"rmin": 1.66}), (1.34, 0.022, {"rmin": 1.60}), (1.60, 0.022, {"rmin": 1.54}),
            (1.74, 0.028, {"rmin": 1.70, "sharp": True}), (1.82, 0.016, {"rmin": 1.22, "sharp": True}),
            (1.855, 0.006, {"sharp": True, "mat": "cargo_trim"}), (1.99, 0.0055, {"mat": "cargo_trim"})]
    m, g = pants(body, 1.58, (0.0075, 0.012, 0.012), legs, "cargo", "cargo_trim", clear=0.003)
    skin = Skin(m, ("trunk",))
    legskin = Skin(m, ("legs",))
    trunk, zt = g["trunk"], body.z(1.58)
    at = lambda u: leg_z(body, u)
    # the side pockets and their flaps
    d.leg_patch(m, legskin, g["centre_at"], [(at(0.46), [52, 74, 96, 120]), (at(0.64), [50, 74, 96, 122]),
                                             (at(0.84), [52, 74, 96, 120])],
                lambda r, c: (0.007 if c in (1, 2) else 0.0025) + (0.002 if r == 1 else 0.0), "cargo")
    d.leg_patch(m, legskin, g["centre_at"], [(at(0.36), [48, 72, 98, 125]), (at(0.47), [48, 72, 98, 125]),
                                             (at(0.52), [56, 78, 92, 116])],
                lambda r, c: 0.0105 if c in (1, 2) else 0.0048, "cargo_trim")
    d.torso_patch(m, skin, trunk, [(body.z(1.10), [134, 150, 166]), (body.z(0.80), [134, 150, 166])], 0.006,
                  "cargo_trim")
    d.torso_patch(m, skin, trunk, [(zt - 0.028, [0.5, 8]), (body.z(0.9), [0.5, 8]), (body.crotch + 0.036, [0.5, 3])],
                  0.0035, "cargo", sides=(1,))
    for theta in (30, 90, 150):
        d.torso_patch(m, skin, trunk, [(zt + 0.003, [theta - 3.5, theta + 3.5]),
                                       (zt - 0.032, [theta - 3.5, theta + 3.5])], 0.0065, "cargo")
    d.torso_patch(m, skin, trunk, [(zt - 0.002, [0.4, 8.5]), (zt - 0.024, [0.4, 8.5])], 0.0045, "metal", sides=(1,))
    d.torso_patch(m, skin, trunk, [(zt - 0.002, [0.4, 8.5]), (zt - 0.024, [0.4, 8.5])], 0.0045, "metal", sides=(-1,))
    return finish(m), leg_cover(body, 1.58, 1.97)


def shorts(body):
    legs = [(0.10, 0.007, {}), (0.22, 0.009, {}), (0.38, 0.011, {"rmin": 1.45}),
            (0.50, 0.012, {"rmin": 1.45, "sharp": True}), (0.505, 0.017, {"rmin": 1.58, "sharp": True,
                                                                           "mat": "denim_trim"}),
            (0.60, 0.018, {"rmin": 1.60, "mat": "denim_trim"})]
    m, g = pants(body, 1.55, (0.0055, 0.0075, 0.008), legs, "denim_light", "denim_trim")
    skin = Skin(m, ("trunk",))
    trunk, zt = g["trunk"], body.z(1.55)
    d.torso_patch(m, skin, trunk, [(zt - 0.028, [0.5, 8]), (body.z(0.9), [0.5, 8]), (body.crotch + 0.036, [0.5, 3])],
                  0.0032, "denim_light", sides=(1,))
    d.torso_patch(m, Skin(m, ("trunk", "legs")), trunk, [(zt - 0.030, [132, 148, 164]), (body.z(0.70), [131, 148, 165]),
                                   (body.crotch + 0.004, [140, 151, 162])],
                  lambda r, c: 0.0045 if r < 2 else 0.0035, "denim_light")
    d.torso_patch(m, skin, trunk, [(zt - 0.030, [27, 31]), (zt - 0.058, [38, 44]), (body.z(0.92), [58, 64]),
                                   (body.z(0.86), [72, 76])], 0.0028, "denim_trim")
    for theta in (36, 120, 180):
        d.torso_patch(m, skin, trunk, [(zt + 0.002, [theta - 2.5, theta + 2.5]),
                                       (zt - 0.030, [theta - 2.5, theta + 2.5])], 0.005, "denim_trim",
                      sides=(1,) if theta == 180 else (1, -1))
    p, n = d.torso_at(skin, trunk, 0.2, zt - 0.012)
    m.button(p + n * 0.001, n, 0.0065, "metal")
    return finish(m), leg_cover(body, 1.55, 0.59)


def skirt(body):
    m = Mesh()
    trunk = Trunk(body)
    top = 1.80
    z_top = body.z(top)
    z_end = body.knee + 0.035 * body.tall
    rows = [(z_top, 0.0058, {}), (z_top - 0.034, 0.0058, {"mat": "skirt_trim", "sharp": True}),
            (z_top - 0.038, 0.0036, {"sharp": True}), (body.z(1.35), 0.0075, {}), (body.z(1.0), 0.010, {})]
    span = body.z(1.0) - z_end
    # below the hips the cloth falls in an A, with four pleats pressed into it
    for k, (f, flare) in enumerate(((0.12, 0.011), (0.27, 0.012), (0.46, 0.013), (0.66, 0.015), (0.88, 0.017),
                                    (0.945, 0.018), (1.0, 0.019))):
        z = body.z(1.0) - span * f
        deep = 1.0 - 0.085 * min(1.0, f * 2.2)
        opt = {"drape": -0.075, "pull": {2: deep, 8: deep, 1: 1 + (1 - deep) * 0.25, 3: 1 + (1 - deep) * 0.25,
                                          7: 1 + (1 - deep) * 0.25, 9: 1 + (1 - deep) * 0.25}}
        if k == 5:
            opt["sharp"] = True
        if k == 6:
            opt["mat"] = "skirt"
        rows.append((z, flare if k < 5 else flare + 0.0015, opt))
    rings = waist_rows(body, trunk, m, rows, "skirt")
    for col in (1, 2, 3, 7, 8, 9, 11, 12, 13, 17, 18, 19):
        for r in range(3, len(rings) - 1):
            m.edge(rings[r][col], rings[r + 1][col])
    surface = Surface(body.v, body.torso_t)
    m.fit([("trunk", surface, lambda p: p[:, 2] > z_end - 0.02)], 0.0035)
    skin = Skin(m, ("trunk",))
    d.torso_patch(m, skin, trunk, [(z_top - 0.006, [0.5, 6.5]), (z_top - 0.028, [0.5, 6.5])], 0.0045, "metal")
    for z0, z1 in ((z_top - 0.040, body.z(0.9)),):
        d.torso_patch(m, skin, trunk, [(z0, [178.2, 181.8]), ((z0 + z1) / 2, [178.2, 181.8]), (z1, [178.2, 181.8])],
                      0.0028, "skirt_trim", sides=(1,))
    d.torso_patch(m, skin, trunk, [(z_top - 0.050, [24, 28]), (z_top - 0.082, [40, 45]), (body.z(0.95), [62, 68])],
                  0.003, "skirt_trim")
    m.rim(0.003, 0.012)
    return m, dict(skirt=True, trunk=(z_end + 0.015, z_top - 0.012))


BOTTOMS = {"leggings": leggings, "jeans": jeans, "cargo": cargo, "shorts": shorts, "skirt": skirt}
