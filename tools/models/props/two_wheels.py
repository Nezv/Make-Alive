"""Scooter and delivery moped (S183). Cards: references/elements/<name>.md.

scooter: the common 125 cc step-through scooter of French streets: 12-inch wheels, the leg
shield and floorboard, the long seat over the engine's body, a top box; leaning on its side stand.
moped_delivery: a smaller moped with a square insulated delivery box on its rack (an invented
word, LIVRAISON, no brand), leaning on its side stand.

Metres, Y up; forward is -Z; the wheels on y = 0 (the lean is about the line through the two
tyres' contact points).
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lettering  # noqa: E402
import shapes as S  # noqa: E402
import vehicle_kit as K  # noqa: E402
from poly import Mesh  # noqa: E402
from props import Material, Part  # noqa: E402

SCOOTER = dict(L=1.88, wheel_r=0.255, wb=1.33, seat_y=0.79, paint=(0.20, 0.22, 0.26), box=False, top_box=True, lean=8.0)
MOPED = dict(L=1.75, wheel_r=0.235, wb=1.24, seat_y=0.76, paint=(0.70, 0.12, 0.10), box=True, top_box=False, lean=8.0)


def materials(sp):
    m = dict(K.materials())
    for t in ("lens", "amber", "red", "dial"):
        m[t] = Material(m[t].paint, kind="glass", chip=0.0, rusts=False, grain=0.02, sheds=False)
    m["paint"] = Material(sp["paint"], under=(0.55, 0.55, 0.55), bare=(0.30, 0.30, 0.30), chip=0.06, rusts=False, grain=0.02, peel=0.0)   # plastic panels: few chips, but they burn
    m["box"] = Material((0.88, 0.50, 0.10), under=(0.5, 0.5, 0.5), bare=(0.4, 0.4, 0.4), chip=0.1, kind="rubber", rusts=False, grain=0.04)
    m["seat"] = Material((0.06, 0.06, 0.06), kind="rubber", chip=0.0, rusts=False, grain=0.10)
    m["steel"] = Material((0.20, 0.20, 0.21), under=(0.3, 0.3, 0.3), bare=(0.42, 0.30, 0.20), chip=0.4, grain=0.04)
    return m


def _wheel(r, lod):
    """A small wheel: the tyre a lathe round x, a five-spoke disc, the drum."""
    w = 0.11
    sides = [28, 16, 10][lod]
    m = Mesh()
    prof = [(-w / 2 + 0.005, r - 0.07), (-w / 2, r - 0.04), (-w / 2 + 0.01, r - 0.006), (0.0, r),
            (w / 2 - 0.01, r - 0.006), (w / 2, r - 0.04), (w / 2 - 0.005, r - 0.07)]
    t = S.lathe(prof, sides, tag="tyre", caps=(False, False))
    t.faces = [tuple(reversed(f)) for f in t.faces]
    m.merge(S.along(t, (1, 0, 0), (0, r, 0)))
    m.merge(S.along(S.lathe([(-0.045, 0.0), (-0.045, r - 0.07), (0.045, r - 0.07), (0.045, 0.0)], [16, 10, 6][lod], tag="alloy"), (1, 0, 0), (0, r, 0)))
    return m


def build_two(sp):
    def build(lod):
        r, wb = sp["wheel_r"], sp["wb"]
        zf, zr = -wb / 2, wb / 2
        m = Mesh()
        for z in (zf, zr):
            m.merge(_wheel(r, lod).transformed(np.eye(3), (0, 0, z)))
        ch = 0.02 if lod < 2 else 0.0
        box = (lambda c, h, t: S.chamfer_box(c, h, ch, t)) if ch else (lambda c, h, t: S.box(c, h, t))
        # the floorboard and the tunnel under it, the leg shield rising to the bars, the apron
        m.merge(box((0, 0.30, -0.05), (0.17, 0.04, 0.30), "paint"))
        m.merge(box((0, 0.22, -0.05), (0.12, 0.05, 0.28), "dark"))
        shield = [(-0.21, 0.30), (0.21, 0.30), (0.20, 0.72), (0.13, 0.98), (-0.13, 0.98), (-0.20, 0.72)]
        m.merge(S.extrude(shield, 0.12, 0.02 if lod < 2 else 0.0, "paint", origin=(0, 0, zf + 0.42), right=(-1, 0, 0), up=(0, 1, 0)))
        # the front mudguard over the wheel, the fork's legs
        m.merge(box((0, r * 2 + 0.03, zf), (0.07, 0.025, 0.20), "paint"))
        for s in (-1, 1):
            m.merge(S.sweep([(s * 0.065, r, zf), (s * 0.06, 0.95, zf + 0.25)], S.circle(0.018, [8, 6, 4][lod]), "steel"))
        # the rear body over the engine: a tapering block, the seat on it
        rb = Mesh()
        rings = []
        for z, hw, y0, y1 in ((0.20, 0.17, 0.30, 0.70), (0.55, 0.16, 0.36, 0.74), (0.85, 0.12, 0.48, 0.74), (0.98, 0.07, 0.58, 0.70)):
            rings.append([(-hw, y0, z), (hw, y0, z), (hw, y1, z), (-hw, y1, z)])
        rb.loft(rings, "paint")
        m.merge(rb)
        m.merge(S.bevel_box((0, sp["seat_y"] - 0.02, 0.50), (0.15, 0.05, 0.36), 0.03, "seat") if lod == 0 else box((0, sp["seat_y"] - 0.02, 0.50), (0.15, 0.05, 0.36), "seat"))
        # the engine and swingarm by the rear wheel, the exhaust on the right
        m.merge(box((-0.10, r + 0.05, zr - 0.20), (0.06, 0.09, 0.28), "steel"))
        m.merge(S.sweep([(0.13, 0.30, 0.20), (0.15, 0.32, zr - 0.05), (0.15, 0.40, zr + 0.15)], S.circle(0.045, [10, 6, 4][lod]), "chrome"))
        # the handlebar and its cover, the headlamp in it, the mirrors, the speedo
        hb = np.array([0, 1.02, zf + 0.30])
        m.merge(box(tuple(hb), (0.14, 0.05, 0.08), "paint"))
        m.merge(S.sweep([(-0.34, 1.03, zf + 0.33), (0.34, 1.03, zf + 0.33)], S.circle(0.012, [8, 6, 4][lod]), "steel"))
        for s in (-1, 1):
            m.merge(S.sweep([(s * 0.36, 1.03, zf + 0.33), (s * 0.28, 1.03, zf + 0.33)], S.circle(0.018, [8, 6, 4][lod]), "seat"))
        m.merge(box((0, 0.99, zf + 0.21), (0.07, 0.04, 0.02), "lens"))
        m.merge(box((0, 1.06, zf + 0.31), (0.06, 0.02, 0.04), "dial"))
        if lod < 2:
            for s in (-1, 1):
                m.merge(S.sweep([(s * 0.22, 1.04, zf + 0.33), (s * 0.27, 1.22, zf + 0.30)], S.circle(0.006, 4), "steel"))
                m.merge(box((s * 0.28, 1.24, zf + 0.30), (0.05, 0.035, 0.01), "housing"))
        # the tail lamp, the plate on its hanger
        m.merge(box((0, 0.66, 0.985), (0.06, 0.03, 0.01), "red"))
        if lod < 2:
            m.merge(box((0, 0.48, zr + 0.20), (0.10, 0.07, 0.005), "plate"))
        if sp["top_box"]:
            m.merge(box((0, 0.88, 0.86), (0.19, 0.13, 0.17), "housing"))
        if sp["box"]:
            m.merge(box((0, 0.76, 0.86), (0.13, 0.02, 0.15), "steel"))
            m.merge(box((0, 0.98, 0.86), (0.22, 0.20, 0.20), "box"))
        # the side stand on the left, down to the ground
        m.merge(S.sweep([(-0.15, 0.30, 0.10), (-0.30, 0.01, 0.12)], S.circle(0.012, 5), "steel"))
        # leaning on it: turn about the line along the wheels' contact points (z axis)
        lean = S.rotation((0, 0, 1), np.radians(sp["lean"]))
        return {"body": Part(m.transformed(lean))}
    return build


def _box_word(P, N, tag, tags, state, col):
    N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)   # the baked normals are not unit length
    on = tag == tags.index("box")
    out = col
    lean = S.rotation((0, 0, 1), np.radians(MOPED["lean"]))
    for s, right in ((-1, (0, 0, 1)), (1, (0, 0, -1))):
        face = on & (N[:, 0] * s > 0.6)
        c = lean @ np.array([s * 0.22, 0.98, 0.86])
        txt = lettering.mask(P, "LIVRAISON", c.astype(np.float32), 0.045, right, tuple(lean @ np.array([0, 1, 0])), weight=1.4) & face
        out = np.where(txt[:, None], np.array([0.98, 0.97, 0.92], np.float32), out)
    return out


_SPEC = dict(states=["clean", "abandoned", "damaged", "burnt"], lods=3, edge_radius=0.003)

ELEMENTS = {
    "scooter": dict(build=build_two(SCOOTER), materials=materials(SCOOTER), close=(0.0, 0.9, -0.4), **_SPEC),
    "moped_delivery": dict(build=build_two(MOPED), materials=materials(MOPED), close=(0.2, 0.9, 0.8), extra=_box_word, **_SPEC),
}
