"""The five uppers and five bottoms (S067), as data. Heights and positions are standard-space metres; ease is how
far the cloth stands off the body; s is the distance down the arm from the shoulder joint."""
import numpy as np
from mathutils import Vector

import bottoms as bt
import kit
import uppers as up

# ---- bottoms ---------------------------------------------------------------------------------------------------


def suit_trouser_details(B, P, S, rows, legs, surface):
    bt.belt(B, P, S, rows)
    bt.seam_line(B, P, surface, "front", [(0.006, 0.975), (0.022, 0.93), (0.018, 0.885), (0.002, 0.862)],
                 "trousers", 0.0018, False)
    bt.patch(B, P, surface, "back", [(0.098, 0.925), (0.038, 0.925), (0.038, 0.933), (0.098, 0.933)],
             "trousers", 0.0035)


SUIT_TROUSERS = {
    "name": "suit_trousers", "mat": "trousers", "crotch": 0.795, "crease": 0.0055,
    "pelvis": [(0.855, 0.011), (0.895, 0.011), (0.935, 0.0105), (0.968, 0.0095), (0.986, 0.0095), (1.014, 0.010)],
    "leg": [(0.762, 0.011, 0.0), (0.70, 0.011, 0.0), (0.63, 0.010, 0.061), (0.565, 0.011, 0.060),
            (0.528, 0.013, 0.060, {"slant": 0.008, "at": 80}),
            (0.500, 0.010, 0.056, {"slant": 0.022, "at": 95, "push": -0.005, "sharp": True, "nocrease": True}),
            (0.472, 0.013, 0.059, {"slant": 0.008, "at": 90}),
            (0.39, 0.012, 0.057), (0.29, 0.012, 0.055), (0.205, 0.012, 0.052),
            (0.150, 0.013, 0.052, {"slant": 0.006, "at": 30, "sharp": True}),
            (0.122, 0.009, 0.047, {"slant": 0.022, "at": -55, "push": -0.004, "sharp": True}),
            (0.100, 0.011, 0.051, {"slant": 0.010, "at": -30, "sharp": True}),
            (0.070, 0.007, 0.049, {"slant": 0.008, "at": 0})],
    "seams": (2, 10), "pelvis_creases": (3, 4), "details": suit_trouser_details,
}

def jeans_details(B, P, S, rows, legs, surface):
    top, low = bt.ring_of(rows, len(rows) - 1), bt.ring_of(rows, len(rows) - 2)
    bt.band(P, S, low, top, "denim", 0.004)
    bt.belt(B, P, S, rows, buckle=False, mat="denim")
    bt.patch(B, P, surface, "front", [(-0.006, 0.990), (0.006, 0.990), (0.006, 1.001), (-0.006, 1.001)], "metal",
             0.0085, False, 2, 2)
    bt.seam_line(B, P, surface, "front", [(0.060, 0.984), (0.076, 0.950), (0.103, 0.930), (0.140, 0.924)],
                 "denim", 0.0024)
    bt.seam_line(B, P, surface, "front", [(0.008, 0.978), (0.024, 0.93), (0.020, 0.885), (0.003, 0.862)],
                 "denim", 0.0022, False)
    bt.seam_line(B, P, surface, "back", [(0.004, 0.940), (0.050, 0.952), (0.100, 0.966), (0.140, 0.972)],
                 "denim", 0.0022)
    bt.patch(B, P, surface, "back", [(0.106, 0.878), (0.040, 0.864), (0.032, 0.935), (0.110, 0.940)], "denim",
             0.0045)


JEANS = {
    "name": "straight_jeans", "mat": "denim", "crotch": 0.797,
    "pelvis": [(0.855, 0.0085), (0.895, 0.0085), (0.935, 0.008), (0.968, 0.008), (0.986, 0.0085), (1.012, 0.009)],
    "leg": [(0.762, 0.008, 0.0), (0.70, 0.008, 0.0), (0.63, 0.008, 0.059), (0.565, 0.009, 0.058),
            (0.530, 0.011, 0.058, {"slant": 0.006, "at": 80}),
            (0.500, 0.008, 0.054, {"slant": 0.016, "at": 100, "push": -0.004, "sharp": True}),
            (0.470, 0.011, 0.057), (0.39, 0.010, 0.055), (0.29, 0.010, 0.054), (0.205, 0.010, 0.054),
            (0.150, 0.011, 0.054, {"slant": 0.006, "at": 20, "sharp": True}),
            (0.122, 0.009, 0.052, {"slant": -0.007, "at": 40, "push": -0.002, "sharp": True}),
            (0.095, 0.010, 0.053), (0.093, 0.012, 0.055, {"sharp": "all"}),
            (0.074, 0.0115, 0.0545, {"sharp": "all"})],
    "seams": (6, 14), "pelvis_creases": (3, 4), "details": jeans_details,
}


def cargo_details(B, P, S, rows, legs, surface):
    bt.belt(B, P, S, rows, mat="belt")
    bt.patch(B, P, surface, "side", [(-0.040, 0.585), (0.050, 0.585), (0.050, 0.690), (-0.040, 0.690)],
             "cargo", 0.013, True, 4, 4)
    bt.patch(B, P, surface, "side", [(-0.045, 0.683), (0.055, 0.683), (0.055, 0.718), (-0.045, 0.718)],
             "cargo_trim", 0.018, True, 4, 2)
    bt.patch(B, P, surface, "back", [(0.108, 0.862), (0.035, 0.862), (0.035, 0.922), (0.110, 0.922)], "cargo", 0.006)
    bt.patch(B, P, surface, "back", [(0.112, 0.915), (0.031, 0.915), (0.031, 0.942), (0.114, 0.942)],
             "cargo_trim", 0.010)
    for z in (0.458, 0.540):                               # the knee panel's two stitch lines
        bt.seam_line(B, P, surface, "front", [(0.072, z), (0.095, z + 0.004), (0.118, z + 0.003), (0.140, z)],
                     "cargo_trim", 0.0022)
    bt.seam_line(B, P, surface, "front", [(0.065, 0.984), (0.095, 0.945), (0.135, 0.918)], "cargo_trim", 0.003)


CARGO = {
    "name": "cargo_trousers", "mat": "cargo", "crotch": 0.782,
    "pelvis": [(0.855, 0.015), (0.895, 0.014), (0.935, 0.013), (0.968, 0.012), (0.986, 0.011), (1.012, 0.0115)],
    "leg": [(0.755, 0.016, 0.0), (0.70, 0.016, 0.074), (0.63, 0.015, 0.070), (0.565, 0.015, 0.069),
            (0.530, 0.019, 0.069, {"slant": 0.006, "at": 70}),
            (0.498, 0.012, 0.062, {"slant": 0.024, "at": 70, "push": -0.007, "sharp": True}),
            (0.465, 0.018, 0.067), (0.38, 0.016, 0.063), (0.28, 0.016, 0.062),
            (0.200, 0.017, 0.064, {"slant": 0.012, "at": -40, "sharp": True}),
            (0.150, 0.022, 0.069, {"slant": 0.016, "at": 40}),
            (0.122, 0.020, 0.067, {"slant": -0.006, "at": 0, "sharp": "all"}),
            (0.106, 0.007, 0.048, {"sharp": "all"}), (0.082, 0.007, 0.049, {"sharp": "all"})],
    "seams": (6, 14), "pelvis_creases": (3, 4), "details": cargo_details,
}


def shorts_details(B, P, S, rows, legs, surface):
    top, low = bt.ring_of(rows, len(rows) - 1), bt.ring_of(rows, len(rows) - 2)
    bt.band(P, S, low, top, "shorts", 0.0042)
    bt.belt(B, P, S, rows, buckle=False, mat="shorts")
    bt.seam_line(B, P, surface, "front", [(0.062, 0.984), (0.092, 0.940), (0.138, 0.912)], "shorts", 0.003)
    bt.seam_line(B, P, surface, "front", [(0.007, 0.978), (0.023, 0.93), (0.018, 0.885), (0.002, 0.862)],
                 "shorts", 0.0022, False)
    bt.patch(B, P, surface, "side", [(-0.034, 0.610), (0.044, 0.610), (0.044, 0.690), (-0.034, 0.690)],
             "shorts", 0.008, True, 4, 3)
    bt.patch(B, P, surface, "side", [(-0.038, 0.684), (0.048, 0.684), (0.048, 0.712), (-0.038, 0.712)],
             "shorts", 0.012, True, 4, 2)
    bt.patch(B, P, surface, "back", [(0.105, 0.868), (0.038, 0.868), (0.036, 0.932), (0.107, 0.934)], "shorts", 0.0045)


SHORTS = {
    "name": "shorts", "mat": "shorts", "crotch": 0.792, "hem_margin": 0.012,
    "pelvis": [(0.855, 0.012), (0.895, 0.012), (0.935, 0.011), (0.968, 0.0105), (0.986, 0.010), (1.012, 0.0105)],
    "leg": [(0.757, 0.013, 0.0), (0.705, 0.014, 0.072), (0.655, 0.014, 0.070, {"slant": 0.012, "at": 20}),
            (0.628, 0.010, 0.066, {"slant": 0.022, "at": 20, "push": -0.004, "sharp": True}),
            (0.590, 0.015, 0.069), (0.568, 0.015, 0.068), (0.566, 0.020, 0.073, {"sharp": "all"}),
            (0.535, 0.020, 0.073, {"sharp": "all"})],
    "seams": (6, 14), "pelvis_creases": (3, 4), "details": shorts_details,
}


def sweat_details(B, P, S, rows, legs, surface):
    top, low = bt.ring_of(rows, len(rows) - 1), bt.ring_of(rows, len(rows) - 3)
    bt.band(P, S, low, top, "rib", 0.0042)
    d = P.detail("cord")
    for side, end in ((1, 0.905), (-1, 0.888)):
        pts = []
        for x, z in ((0.008, 0.992), (0.017, 0.975), (0.021, 0.945), (0.023, end)):
            loc, out = surface.at("front", B.x(x) * side, B.z(z))
            pts.append(loc + out * 0.0085)
        kit.tube(d, pts, 0.0028, "shirt", 4)
        kit.tube(d, [pts[-1], pts[-1] + Vector((0, 0, -0.016))], 0.0042, "shirt", 4)
    bt.seam_line(B, P, surface, "front", [(0.092, 0.972), (0.118, 0.930), (0.140, 0.885)], "rib", 0.003)
    bt.patch(B, P, surface, "back", [(0.100, 0.872), (0.040, 0.872), (0.038, 0.930), (0.102, 0.930)], "sweat", 0.0045)


SWEATPANTS = {
    "name": "sweatpants", "mat": "sweat", "crotch": 0.776,
    "pelvis": [(0.855, 0.017), (0.895, 0.017), (0.935, 0.016), (0.962, 0.015), (0.986, 0.010), (1.012, 0.010)],
    "leg": [(0.750, 0.018, 0.0), (0.695, 0.019, 0.075), (0.62, 0.018, 0.070), (0.560, 0.018, 0.066),
            (0.525, 0.021, 0.068, {"slant": 0.010, "at": 60, "sharp": True}),
            (0.496, 0.013, 0.060, {"slant": 0.022, "at": 80, "push": -0.006, "sharp": True}),
            (0.465, 0.019, 0.066), (0.37, 0.017, 0.061), (0.27, 0.016, 0.058),
            (0.200, 0.019, 0.061, {"slant": 0.014, "at": 30, "sharp": True}),
            (0.165, 0.014, 0.055, {"slant": -0.012, "at": -30, "sharp": True}),
            (0.137, 0.020, 0.062, {"sharp": "all"}),
            (0.118, 0.006, 0.043, {"band": 0.001, "sharp": "all"}), (0.080, 0.005, 0.042, {"sharp": "all"})],
    "seams": (6, 14), "details": sweat_details,
}

# ---- uppers ----------------------------------------------------------------------------------------------------


def lapels(ctx, rows, mat, lift=0.0075):
    """The front opening's turned-back facings: (z, width, rise of the outer edge)."""
    B, S, T = ctx["B"], ctx["S"], ctx["T"]
    edge = [S.v[r[0][0]] for r in T.ids]
    edge = sorted(edge, key=lambda p: p.z)

    def at(z):
        for a, b in zip(edge, edge[1:]):
            if a.z <= z <= b.z:
                return a.lerp(b, (z - a.z) / max(b.z - a.z, 1e-6))
        return edge[-1] if z > edge[-1].z else edge[0]

    grid = []
    out = Vector((0, -1, 0))
    for z, w, rise in rows:
        e = at(B.z(z))
        row = [(e + Vector((-0.002, 0, 0)), out)]
        for part in (0.52, 1.0):
            loc, d = ctx["surface"].at("front", e.x + B.x(w) * part, B.z(z + rise * part))
            row.append((loc, d))
        grid.append(row)
    d = ctx["P"].detail("lapel")
    kit.slab(d, grid, mat, lift, 0.001, True)


def tie(ctx, mat="tie"):
    B, under = ctx["B"], ctx["under"]
    IS, inner = ctx["IS"], ctx["inner"]
    neck = IS.v[inner.neck_ids[0][0]]
    top = neck.z - 0.020
    out = Vector((0, -1, 0))
    zs = np.linspace(B.z(1.030), top, 15)
    rows = [(B.z(0.995), 0.002, None)]
    rows += [(z, float(np.interp(z / B.s[2], (1.03, 1.11, 1.20, 1.29, 1.37, 1.45), (0.028, 0.0255, 0.022, 0.0182,
                                                                                  0.0145, 0.0115))), None) for z in zs]
    step = (zs[1] - zs[0]) / 2
    rows = [(z, w, min(under.at("front", k * B.x(w), min(z + dz, top))[0].y
                       for k in (-1.0, -0.5, 0.0, 0.5, 1.0) for dz in (-step, 0.0, step))) for z, w, _ in rows]
    grid = [[(Vector((k * B.x(w), y - (0.003 if k == 0 else 0.0), z)), out) for k in (-1, 0, 1)] for z, w, y in rows]
    kit.slab(ctx["P"].detail("tie"), grid, mat, 0.0045, 0.0008)
    y = rows[-1][2]
    sections = []
    for z, w, front, back in ((top - 0.006, 0.0105, 0.012, y), (neck.z + 0.006, 0.020, 0.014, neck.y + 0.004)):
        yy = y if z < top else neck.y
        sections.append([Vector((-w, yy - 0.006, z)), Vector((0, yy - front, z)), Vector((w, yy - 0.006, z)),
                         Vector((0, back, z))])
    up.loft(ctx["P"], sections, mat, sharp=(1,))


def suit_details(ctx):
    lapels(ctx, [(1.085, 0.003, 0.0), (1.15, 0.022, 0.0), (1.23, 0.040, 0.0), (1.31, 0.054, 0.0),
                 (1.368, 0.066, 0.016), (1.388, 0.040, 0.004), (1.408, 0.058, 0.008), (1.452, 0.050, 0.0)], "jacket",
           0.009)
    up.collar_fold(ctx, 0.024, (0.026, 0.033, 0.030), "jacket", (0.010, 0.027))
    up.collar_fold(ctx, 0.024, (0.014, 0.003, 0.003), "shirt", (0.004, 0.026), ctx["inner"], ctx["IS"])
    tie(ctx)
    up.arm_band(ctx, 0.392, 0.424, 0.0075, "shirt", 0.0035, 0.031)
    up.patch(ctx, "front", [(0.062, 0.915), (0.128, 0.920), (0.128, 0.938), (0.062, 0.933)], "jacket", 0.005)
    up.patch(ctx, "front", [(0.082, 1.292), (0.122, 1.302), (0.122, 1.312), (0.082, 1.302)], "jacket", 0.004, False,
             3, 2)
    up.buttons(ctx, (1.082,), 0.071, "tie", 0.006)


SUIT = {
    "name": "suit_jacket", "mat": "jacket",
    "torso": [(0.822, 0.029), (0.868, 0.026), (0.925, 0.023), (0.985, 0.020), (1.045, 0.016), (1.105, 0.015),
              (1.19, 0.017)],
    "chest": [(1.275, 0.017), (1.37, 0.016)],
    "open": [(0.82, 0.092), (0.90, 0.071), (1.00, 0.052), (1.085, 0.046), (1.19, 0.062), (1.275, 0.074),
             (1.37, 0.074), (1.43, 0.060), (1.50, 0.050)],
    "hem_shape": (-0.012, 0.012, 0.0),
    "neck": {"rx": 0.074, "front": 0.060, "back": 0.065, "drop": 0.008, "ease": 0.013},
    "sleeve": [(0.112, 0.012, 0.0), (0.155, 0.012, 0.044), (0.195, 0.012, 0.043),
               (0.220, 0.014, 0.044, {"slant": 0.008, "at": 70}),
               (0.240, 0.010, 0.039, {"slant": 0.017, "at": 60, "push": -0.005, "sharp": True}),
               (0.262, 0.014, 0.043, {"slant": 0.006, "at": 70}),
               (0.315, 0.011, 0.039), (0.362, 0.010, 0.036), (0.404, 0.0105, 0.035, {"sharp": "all"})],
    "seams": (4, 8, 12), "sleeve_seams": (3, 10),
    "inner": {"mat": "shirt", "tucked": True, "armholes": False, "columns": 5,
              "torso": [(0.985, 0.0042), (1.03, 0.0048), (1.105, 0.005), (1.19, 0.005)],
              "chest": [(1.275, 0.0055), (1.37, 0.0055)],
              "neck": {"rx": 0.064, "front": 0.053, "back": 0.056, "drop": 0.010, "ease": 0.005}},
    "details": suit_details,
}

def edge_strip(ctx, zs, width, mat, lift=0.004):
    lapels(ctx, [(z, width, 0.0) for z in zs], mat, lift)


def tee_details(ctx):
    up.collar_stand(ctx, 0.010, "rib", 0.0, 0.004)
    up.arm_band(ctx, 0.154, 0.174, 0.0095, "tee", 0.0035)
    up.row_band(ctx, 0, 1, "tee", 0.0022)


TEE = {
    "name": "fitted_tee", "mat": "tee",
    "torso": [(0.952, 0.0095), (0.982, 0.0085), (1.040, 0.007), (1.105, 0.0065), (1.19, 0.0075)],
    "chest": [(1.275, 0.007), (1.37, 0.007)],
    "neck": {"rx": 0.070, "front": 0.064, "back": 0.061, "drop": 0.004, "ease": 0.006}, "shoulder_ease": 0.004,
    "sleeve": [(0.112, 0.007, 0.0), (0.142, 0.0065, 0.0), (0.170, 0.008, 0.0, {"sharp": "all"})],
    "seams": (6,), "sleeve_seams": (7,), "lip": 0.004, "details": tee_details,
}


def hood(ctx):
    """The hood lying down the back: flat-faced sections over the cloth."""
    B, surface = ctx["B"], ctx["surface"]
    sections = []
    for z, w, bulge in ((1.340, 0.044, 0.012), (1.385, 0.078, 0.030), (1.440, 0.096, 0.044),
                        (1.492, 0.104, 0.050), (1.535, 0.082, 0.030)):
        inner, outer = [], []
        for k in (-1.0, -0.6, 0.0, 0.6, 1.0):
            loc, out = surface.at("back", B.x(w) * k, B.z(min(z, 1.49)))
            p = Vector((B.x(w) * k, loc.y, B.z(z)))
            inner.append(p + Vector((0, 0.001, 0)))
            outer.append(p + Vector((0, 0.006 + bulge * (1 - 0.72 * k * k), -0.006 * (1 - k * k))))
        sections.append(inner + outer[::-1])
    up.loft(ctx["P"], sections, "hoodie", sharp=(0, 4, 5, 7, 9))


def hoodie_details(ctx):
    B, surface = ctx["B"], ctx["surface"]
    up.collar_stand(ctx, (0.012, 0.024, 0.032), "hoodie", 0.35, 0.007)
    hood(ctx)
    up.row_band(ctx, 0, 1, "rib", 0.0035)
    up.arm_band(ctx, 0.378, 0.416, 0.0095, "rib", 0.005, 0.0365)
    up.patch(ctx, "front", [(-0.108, 0.962), (0.108, 0.962), (0.070, 1.085), (-0.070, 1.085)], "hoodie", 0.0075,
             False, 7, 4)
    d = ctx["P"].detail("cord")
    for side, end in ((1, 1.285), (-1, 1.262)):
        pts = []
        for x, z in ((0.026, 1.462), (0.032, 1.42), (0.036, 1.36), (0.035, end)):
            loc, out = surface.at("front", B.x(x) * side, B.z(z))
            pts.append(loc + out * 0.007)
        kit.tube(d, pts, 0.0027, "shirt", 4)
        kit.tube(d, [pts[-1], pts[-1] + Vector((0, -0.001, -0.022))], 0.0042, "shirt", 4)


HOODIE = {
    "name": "hoodie", "mat": "hoodie", "over": 0.012,
    "torso": [(0.900, 0.017), (0.942, 0.017), (0.958, 0.032), (1.010, 0.030), (1.060, 0.024), (1.120, 0.023),
              (1.19, 0.024)],
    "chest": [(1.275, 0.023), (1.37, 0.021)],
    "neck": {"rx": 0.078, "front": 0.068, "back": 0.068, "drop": 0.016, "ease": 0.014},
    "sleeve": [(0.115, 0.019, 0.0), (0.158, 0.018, 0.052), (0.202, 0.019, 0.052),
               (0.226, 0.022, 0.054, {"slant": 0.008, "at": 60, "sharp": True}),
               (0.246, 0.013, 0.044, {"slant": 0.018, "at": 60, "push": -0.006, "sharp": True}),
               (0.270, 0.021, 0.052), (0.320, 0.019, 0.048),
               (0.362, 0.021, 0.050, {"slant": 0.010, "at": -40, "sharp": True}),
               (0.384, 0.007, 0.033, {"sharp": "all"}), (0.410, 0.007, 0.032)],
    "seams": (6, 12), "row_seams": (2,), "sleeve_seams": (3, 10), "details": hoodie_details,
}


def flannel_details(ctx):
    edge_strip(ctx, (0.93, 0.96, 0.99, 1.03, 1.07, 1.11, 1.15, 1.19, 1.23, 1.27, 1.31, 1.345, 1.38, 1.41, 1.435),
               0.017, "flannel_trim", 0.0075)
    up.collar_fold(ctx, 0.020, (0.030, 0.038, 0.030), "flannel", (0.018, 0.024))
    up.collar_stand(ctx, 0.010, "rib", 0.0, 0.0035, ctx["inner"], ctx["IS"], True)
    up.arm_band(ctx, 0.272, 0.318, 0.0175, "flannel", 0.008, 0.049)
    up.arm_band(ctx, 0.290, 0.300, 0.0205, "flannel_trim", 0.004, 0.052)
    up.patch(ctx, "front", [(0.084, 1.225), (0.134, 1.230), (0.134, 1.292), (0.084, 1.288)], "flannel", 0.004)
    up.patch(ctx, "front", [(0.081, 1.286), (0.137, 1.291), (0.137, 1.314), (0.081, 1.310)], "flannel_trim", 0.0075)
    for z, x in ((0.99, 0.072), (1.07, 0.066), (1.15, 0.068), (1.23, 0.072), (1.31, 0.075)):
        up.buttons(ctx, (z,), x, "metal", 0.0035, lift=0.0055)
    up.seam(ctx, "back", [(0.004, 1.385), (0.07, 1.39), (0.14, 1.40)], "flannel_trim", 0.0025)


FLANNEL = {
    "name": "open_flannel", "mat": "flannel",
    "torso": [(0.915, 0.027), (0.955, 0.024), (1.000, 0.019), (1.060, 0.0145), (1.120, 0.015), (1.19, 0.016)],
    "chest": [(1.275, 0.015), (1.37, 0.014)],
    "open": [(0.88, 0.098), (0.95, 0.074), (1.05, 0.056), (1.15, 0.058), (1.25, 0.065), (1.37, 0.067),
             (1.43, 0.056), (1.50, 0.052)],
    "hem_shape": (-0.006, 0.030, -0.016),
    "neck": {"rx": 0.076, "front": 0.062, "back": 0.066, "drop": 0.008, "ease": 0.012},
    "sleeve": [(0.112, 0.012, 0.0), (0.155, 0.012, 0.047), (0.200, 0.012, 0.045),
               (0.226, 0.015, 0.047, {"slant": 0.008, "at": 60, "sharp": True}),
               (0.246, 0.009, 0.040, {"slant": 0.016, "at": 60, "push": -0.004, "sharp": True}),
               (0.268, 0.013, 0.043), (0.294, 0.012, 0.042, {"sharp": "all"})],
    "seams": (4, 8, 12), "sleeve_seams": (3, 10),
    "inner": {"mat": "tee", "tucked": True, "armholes": False, "columns": 5,
              "torso": [(0.975, 0.0045), (1.045, 0.005), (1.105, 0.005), (1.19, 0.0055)],
              "chest": [(1.275, 0.0055), (1.37, 0.0055)],
              "neck": {"rx": 0.071, "front": 0.062, "back": 0.060, "drop": 0.012, "ease": 0.005}},
    "details": flannel_details,
}


def epaulettes(ctx):
    B, surface = ctx["B"], ctx["surface"]
    for side in (1, -1):
        sections = []
        for x, w in ((0.098, 0.019), (0.135, 0.017), (0.170, 0.014)):
            pts = []
            for dy in (-w, w):
                top = surface.tree.ray_cast(Vector((B.x(x) * side, B.y(0.012 + dy), B.z(1.75))), Vector((0, 0, -1)),
                                            0.5)[0]
                pts.append(top if top is not None else Vector((B.x(x) * side, B.y(0.012 + dy), B.z(1.47))))
            f, b = pts
            low = [f + Vector((0, 0, -0.001)), b + Vector((0, 0, -0.001))]
            high = [b + Vector((0, 0, 0.009)), f + Vector((0, 0, 0.009))]
            ring = low + high
            sections.append(ring if side < 0 else ring[::-1])
        up.loft(ctx["P"], sections, "field_trim", sharp=(0, 1, 2, 3))


def field_details(ctx):
    B, surface = ctx["B"], ctx["surface"]
    up.front_line(ctx, [0.852 + 0.578 * k / 18 for k in range(19)], 0.0, "field_trim", 0.032, 0.009)
    for z in (0.90, 0.975, 1.125, 1.21, 1.30, 1.385):
        up.buttons(ctx, (z,), 0.0, "metal", 0.0042, lift=0.0125)
    up.collar_fold(ctx, 0.030, (0.030, 0.036, 0.030), "field", (0.014, 0.018))
    up.row_band(ctx, 4, 5, "field_trim", 0.0032)
    for corners, mat, lift in (
            ([(0.040, 1.195), (0.116, 1.200), (0.116, 1.282), (0.040, 1.278)], "field", 0.0065),
            ([(0.037, 1.275), (0.119, 1.280), (0.119, 1.308), (0.037, 1.303)], "field_trim", 0.0105),
            ([(0.042, 0.868), (0.136, 0.874), (0.136, 0.968), (0.042, 0.962)], "field", 0.0085),
            ([(0.039, 0.956), (0.139, 0.962), (0.139, 0.994), (0.039, 0.988)], "field_trim", 0.013)):
        up.patch(ctx, "front", corners, mat, lift)
    epaulettes(ctx)
    up.arm_band(ctx, 0.386, 0.402, 0.0165, "field_trim", 0.004, 0.0425)


FIELD = {
    "name": "field_jacket", "mat": "field", "over": 0.012,
    "torso": [(0.842, 0.029), (0.885, 0.028), (0.945, 0.025), (0.995, 0.024), (1.030, 0.018), (1.062, 0.018),
              (1.095, 0.025), (1.19, 0.022)],
    "chest": [(1.275, 0.022), (1.37, 0.020)],
    "neck": {"rx": 0.078, "front": 0.064, "back": 0.068, "drop": 0.006, "ease": 0.015},
    "sleeve": [(0.115, 0.018, 0.0), (0.158, 0.017, 0.052), (0.202, 0.017, 0.050),
               (0.226, 0.020, 0.051, {"slant": 0.008, "at": 60, "sharp": True}),
               (0.246, 0.013, 0.043, {"slant": 0.017, "at": 60, "push": -0.005, "sharp": True}),
               (0.270, 0.019, 0.049), (0.330, 0.016, 0.044), (0.380, 0.013, 0.039),
               (0.408, 0.012, 0.038, {"sharp": "all"})],
    "seams": (4, 8, 12), "sleeve_seams": (3, 10), "details": field_details,
}

BOTTOMS = [SUIT_TROUSERS, JEANS, CARGO, SHORTS, SWEATPANTS]
UPPERS = [SUIT, TEE, HOODIE, FLANNEL, FIELD]
