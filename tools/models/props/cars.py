"""Cars (S180), built on the vehicle kit (S179, `vehicle_kit.py`): each body is a few numbers on
one generator, and the kit gives the wheels, lamps, plates, mirrors, seats and dashboard. Cards:
references/elements/<name>.md; the workflow: references/elements/WORKFLOW.md.

car_hatch: the commonest small five-door hatchback of French streets (no brand's shapes or
badges): 4.05 m, a short bonnet, the steep hatch.
car_estate: the family estate: 4.60 m, the roof carried to a near-upright tailgate, roof rails.
car_taxi: the estate as a taxi, black, the lit roof sign (TAXI) on its bar.
car_police: the hatchback in a generic blue-and-white livery (POLICE, no real force's markings)
with a light bar on the roof.

How a body is made (`body(spec, lod)`): stations along the car, each a cross-section ring. The
lower body is one ring loft from the front bumper to the rear: its bottom rises over each wheel
(the arches, lined dark inside), its top is the bonnet, the belt under the windows and the boot.
The cabin is a second loft on it from the windscreen's foot to the rear glass's foot: its sides
are glass between the pillars, its top the roof. Under the cabin both are open, so the two are
one shell, lined inside (the `trim` faces turned inward) so an open door shows the inside. The
doors, the bonnet and the tailgate are the shell's own faces between stations, taken out as
parts: a door is its panel and its window, hinged at its front edge.

Metres, Y up; the car's forward is -Z; it stands on y = 0, centred on its wheelbase's middle.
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

R = K.TYRE["r"]

# --- The bodies, measured from the class (no one model): length, width without mirrors, height,
# wheelbase, front overhang, the deck's heights along the car, the cabin's stations ------------------
HATCH = dict(
    L=4.05, W=1.73, H=1.45, wb=2.59, fo=0.80, sill=0.24, track_in=0.13,
    # (fraction of length from the nose, top of the lower body)
    deck=[(0.0, 0.58), (0.02, 0.66), (0.07, 0.74), (0.22, 0.84), (0.27, 0.90), (0.95, 0.98), (0.985, 0.96), (1.0, 0.86)],
    # the cabin: (fraction, roof height) from the windscreen's foot to the rear glass's foot
    cabin=[(0.27, None), (0.33, None), (0.45, 1.43), (0.50, 1.45), (0.66, 1.445), (0.82, 1.42), (0.86, 1.40), (0.97, None)],
    pillars=[(0.505, 0.535), (0.80, 0.86)],          # B and C pillars: no glass between these
    doors=[(0.33, 0.535), (0.535, 0.76)],              # front and rear door, front edge hinged
    bonnet=(0.025, 0.27), tailgate=(0.86, 0.99),
    tumble=0.13, roof_round=0.07, rails=False, wheels="steel",
    paint=(0.55, 0.10, 0.09), seats_rear=True,
)
ESTATE = dict(HATCH, L=4.60, W=1.78, H=1.50, wb=2.70, fo=0.88,
              deck=[(0.0, 0.58), (0.02, 0.66), (0.07, 0.74), (0.22, 0.84), (0.26, 0.90), (0.96, 0.98), (0.985, 0.96), (1.0, 0.86)],
              cabin=[(0.26, None), (0.32, None), (0.43, 1.47), (0.48, 1.50), (0.70, 1.50), (0.90, 1.49), (0.95, 1.46), (0.985, None)],
              pillars=[(0.485, 0.51), (0.735, 0.765), (0.93, 0.95)],
              doors=[(0.32, 0.51), (0.51, 0.705)],
              bonnet=(0.025, 0.26), tailgate=(0.95, 0.99), rails=True, wheels="alloy",
              paint=(0.30, 0.36, 0.42))
TAXI = dict(ESTATE, paint=(0.06, 0.06, 0.07), sign="TAXI")
POLICE = dict(HATCH, paint=(0.90, 0.91, 0.92), bar=True, livery="POLICE", wheels="steel")


def materials(spec):
    m = dict(K.materials())
    for t in ("lens", "amber", "red", "dial"):     # an abandoned car's lamps are dark: no glow
        m[t] = Material(m[t].paint, kind="glass", chip=0.0, rusts=False, grain=0.02, sheds=False)
    m["paint"] = Material(spec["paint"], under=(0.62, 0.62, 0.60), bare=(0.35, 0.28, 0.22), chip=0.25, grain=0.02, peel=0.25)
    m["glass"] = Material((0.16, 0.19, 0.21), kind="glass", chip=0.0, rusts=False, grain=0.02, sheds=False)
    m["trim"] = Material((0.13, 0.13, 0.14), kind="rubber", chip=0.0, rusts=False, grain=0.10)
    m["under"] = Material((0.08, 0.075, 0.07), under=(0.2, 0.15, 0.1), bare=(0.30, 0.18, 0.10), chip=0.3, grain=0.12)
    m["blue"] = Material((0.08, 0.18, 0.62), kind="glass", chip=0.0, rusts=False, grain=0.02, sheds=False)
    m["sign"] = Material((0.92, 0.86, 0.40), kind="glass", chip=0.0, rusts=False, grain=0.02, sheds=False)
    return m


# --- The generator --------------------------------------------------------------------------------------

def _interp(table, f):
    xs, ys = zip(*table)
    return float(np.interp(f, xs, ys))


class Body:
    """Where everything is on one spec: stations, heights and half-widths as functions of z."""

    def __init__(self, sp):
        self.sp = sp
        self.L, self.W = sp["L"], sp["W"]
        self.zf = -sp["wb"] / 2 - sp["fo"]              # the nose
        self.zr = self.zf + self.L                      # the tail
        self.axles = (-sp["wb"] / 2, sp["wb"] / 2)
        self.arch = R + 0.055

    def z(self, f):
        return self.zf + f * self.L

    def f(self, z):
        return (z - self.zf) / self.L

    def hw(self, z):      # half-width in plan: rounded at both ends
        f = self.f(z)
        k = _interp([(0.0, 0.86), (0.015, 0.93), (0.06, 0.985), (0.12, 1.0), (0.90, 1.0), (0.97, 0.98), (0.995, 0.93), (1.0, 0.89)], f)
        return self.W / 2 * k

    def top(self, z):
        return _interp(self.sp["deck"], self.f(z))

    def bottom(self, z):
        y = self.sp["sill"] if self.zf + 0.12 < z < self.zr - 0.12 else self.sp["sill"] + 0.02
        for a in self.axles:
            d = abs(z - a)
            if d < self.arch:
                y = max(y, R + np.sqrt(self.arch ** 2 - d ** 2) * 0.92)
        return y

    def roof(self, z):
        pts = [(f, y) for f, y in self.sp["cabin"] if y is not None]
        return _interp(pts, self.f(z))

    def cabin_z(self):
        return self.z(self.sp["cabin"][0][0]), self.z(self.sp["cabin"][-1][0])

    def stations(self, lod):
        """The lower body's stations: the ends, every edge of a door, the bonnet and the tailgate,
        the cabin's stations, and a fan over each wheel arch."""
        sp = self.sp
        fs = {0.0, 1.0}
        fs |= {f for f, _ in sp["deck"]}
        fs |= {f for f, _ in sp["cabin"]}
        for a, b in sp["doors"]:
            fs |= {a, b}
        fs |= set(sp["bonnet"]) | set(sp["tailgate"])
        zs = {self.z(f) for f in fs if 0.0 <= f <= 1.0}
        n = [9, 5, 3][lod]
        for a in self.axles:
            for t in np.linspace(-1, 1, n):
                zs.add(a + t * self.arch)
            zs.add(a - self.arch - 0.002)
            zs.add(a + self.arch + 0.002)
        zs = sorted(zs)
        out = []
        for z in zs:           # stations closer than 1 cm are one
            if not out or z - out[-1] > 0.01:
                out.append(z)
        return out


def _ring_lower(B, z):
    """The lower body's section at z: 8 points round it, starting bottom left, going up the left
    side, across the top, down the right (seen from the front)."""
    hw, yb, yt = B.hw(z), B.bottom(z), B.top(z)
    c, s = 0.05, min(0.06, (yt - yb) * 0.25)
    return [(-hw + c, yb), (-hw, yb + c), (-hw, yt - s), (-hw + s * 1.4, yt),
            (hw - s * 1.4, yt), (hw, yt - s), (hw, yb + c), (hw - c, yb)]


def _ring_cabin(B, z, f_roof):
    """The cabin's section: its foot on the belt, the glass leaning in (tumblehome), the roof's
    rounded edges. `f_roof` 0 at the windscreen's and the rear glass's foot (a flat ring)."""
    sp = B.sp
    yb = B.top(z)
    hb = B.hw(z) - 1.4 * min(0.06, (yb - B.bottom(z)) * 0.25)     # on the lower body's shoulder
    yr = yb + (B.roof(z) - yb) * f_roof
    hr = hb - sp["tumble"] * f_roof
    r = sp["roof_round"] * f_roof
    return [(-hb, yb), (-hr, yr - r), (-hr + r * 1.2, yr), (hr - r * 1.2, yr), (hr, yr - r), (hb, yb)]


def _loft(rings, zs, assign, closed=True, inward=False, shrink=0.0):
    """Join rings (lists of (x, y)) at stations zs. `assign(i, j)` names the (part, tag) of the
    face between station i and i + 1 at side j, or None to leave it out. Returns {part: Mesh}."""
    out = {}
    n = len(rings[0])
    for i in range(len(zs) - 1):
        for j in range(n if closed else n - 1):
            k = (j + 1) % n
            a = assign(i, j)
            if a is None:
                continue
            part, tag = a
            q = [(rings[i][j], zs[i]), (rings[i][k], zs[i]), (rings[i + 1][k], zs[i + 1]), (rings[i + 1][j], zs[i + 1])]
            pts = np.array([(x, y, z) for (x, y), z in q])
            if shrink:
                c = np.array([0.0, 0.62, pts[:, 2].mean()])
                pts = pts + (c - pts) * np.array([1, 1, 0]) * (shrink / np.maximum(np.linalg.norm((c - pts)[:, :2], axis=1), 1e-6))[:, None]
            uniq = []
            for p in pts:
                if not any(np.allclose(p, u, atol=1e-6) for u in uniq):
                    uniq.append(p)
            if len(uniq) < 3:
                continue
            m = out.setdefault(part, Mesh())
            b = m.add(uniq)
            idx = list(range(b, b + len(uniq)))
            m.face(idx[::-1] if not inward else idx, tag)
    return out


def _in(f, span):
    return span[0] - 1e-6 <= f <= span[1] + 1e-6


def body(sp, lod):
    """The shell (lower body + cabin), its parts taken out, the liner; {part: Mesh}."""
    B = Body(sp)
    zs = B.stations(lod)
    z0, z1 = B.cabin_z()
    lower = [_ring_lower(B, z) for z in zs]

    def door_of(fm, side):
        for k, span in enumerate(sp["doors"]):
            if _in(fm, span):
                return ("door_%s%d" % ("lr"[side], k))
        return None

    parts_on = lod == 0

    def lower_assign(i, j):
        fm = B.f((zs[i] + zs[i + 1]) / 2)
        under_cabin = z0 - 1e-6 <= (zs[i] + zs[i + 1]) / 2 <= z1 + 1e-6
        if j == 7:
            return ("body", "under")
        if j == 3:      # the top: open under the cabin, the bonnet, the boot lid under the tailgate
            if under_cabin:
                return None
            if parts_on and _in(fm, sp["bonnet"]):
                return ("bonnet", "paint")
            if parts_on and _in(fm, sp["tailgate"]):
                return ("tailgate", "paint")
            if "bed" in sp and _in(fm, sp["bed"]):
                return ("body", "trim")       # the pickup's bed under its cover
            return ("body", "paint")
        side = 0 if j in (0, 1, 2) else 1
        if parts_on and j in (1, 2, 4, 5):
            d = door_of(fm, side)
            if d:
                return (d, "paint")
            if j in (2, 4) and _in(fm, sp["bonnet"]):
                return ("bonnet", "paint")
            if j in (2, 4) and _in(fm, sp["tailgate"]):
                return ("tailgate", "paint")
        return ("body", "paint")

    meshes = _loft(lower, zs, lower_assign)
    # the ends: the nose and the tail closed flat (the bumpers go over them)
    for z, ring, flip in ((zs[0], lower[0], False), (zs[-1], lower[-1], True)):
        m = meshes.setdefault("body", Mesh())
        b = m.add([(x, y, z) for x, y in ring])
        idx = list(range(b, b + len(ring)))
        m.face(idx if not flip else idx[::-1], "paint")

    # the cabin
    cz = [z for z in zs if z0 - 1e-6 <= z <= z1 + 1e-6]
    fr = []
    for z in cz:
        if abs(z - z0) < 1e-6 or abs(z - z1) < 1e-6:
            fr.append(0.0)
        else:
            f = B.f(z)
            fA, fC = sp["cabin"][1][0], sp["cabin"][-2][0]
            fr.append(float(np.clip(min((f - sp["cabin"][0][0]) / max(fA - sp["cabin"][0][0], 1e-3),
                                        (sp["cabin"][-1][0] - f) / max(sp["cabin"][-1][0] - fC, 1e-3)), 0, 1)))
    cab = [_ring_cabin(B, z, t) for z, t in zip(cz, fr)]

    def cabin_assign(i, j):
        fm = B.f((cz[i] + cz[i + 1]) / 2)
        first, last = i == 0, i == len(cz) - 2
        if j in (1, 2, 3):
            if first:
                return ("body", "glass" if j == 2 else "paint")      # the windscreen, its pillars' tops
            if fr[i] < 0.999 or fr[i + 1] < 0.999:
                if fm > 0.5:
                    t = "glass" if j == 2 else "paint"
                    return ("tailgate", t) if parts_on and _in(fm, sp["tailgate"]) else ("body", t)
                return ("body", "glass" if j == 2 else "paint")
            return ("body", "paint")
        side = 0 if j == 0 else 1
        pillar = any(_in(fm, p) for p in sp["pillars"]) or first
        tag = "paint" if pillar else "glass"
        if parts_on:
            d = None
            for k, span in enumerate(sp["doors"]):
                if _in(fm, span):
                    d = "door_%s%d" % ("lr"[side], k)
            if d:
                return (d, tag)
            if _in(fm, sp["tailgate"]) and last:
                return ("tailgate", tag)
        return ("body", tag)

    for k, v in _loft(cab, cz, cabin_assign, closed=False).items():
        meshes.setdefault(k, Mesh()).merge(v)

    if lod == 0:  # the liner: the same shell turned inward, 3 cm in, under and in the cabin
        iz = cz
        il = [_ring_lower(B, z) for z in iz]
        liner = _loft(il, iz, lambda i, j: ("body", "trim") if j in (0, 1, 2, 5, 6, 7) else None, inward=True, shrink=0.035)
        liner2 = _loft(cab, cz, lambda i, j: ("body", "trim") if j < 5 else None, closed=False, inward=True, shrink=0.035)
        for d in (liner, liner2):
            for k, v in d.items():
                meshes.setdefault(k, Mesh()).merge(v)
        for name in list(meshes):     # a door's inside: its own faces again 5 cm in, turned inward
            if name.startswith("door"):
                m = meshes[name]
                inner = Mesh()
                side = -1 if name[5] == "l" else 1
                inner.verts = [v - np.array([side * 0.05, 0, 0]) for v in m.verts]
                inner.faces = [tuple(reversed(f)) for f in m.faces]
                inner.tags = ["trim"] * len(m.faces)
                inner.units = [0] * len(m.faces)
                inner.vdata = [None] * len(m.verts)
                m.merge(inner)
    return B, meshes


def _wheel(kind, lod):
    return (K.wheel_alloy if kind == "alloy" else K.wheel_steel)(lod)["body"].mesh


def details(B, lod):
    """The kit's pieces and the body's trim: wheels, arch liners, bumpers, grille, lamps, plates,
    mirrors, handles, wipers, the interior."""
    sp = B.sp
    m = Mesh()
    tx = B.W / 2 - sp["track_in"]
    for z in B.axles:
        w = _wheel(sp["wheels"], lod)
        m.merge(w.transformed(np.eye(3), (-tx + 0.0, 0.0, z)))
        m.merge(w.mirrored().transformed(np.eye(3), (tx, 0.0, z)))
        for s in (-1, 1):   # the arch's liner: a dark wall inboard of the wheel, and the arch's roof
            m.merge(S.box((s * (tx - 0.16), (R + B.arch * 0.92) / 2 + 0.1, z), (0.01, (R + B.arch * 0.92) / 2 - 0.08, B.arch * 0.9), "under"))
    hf, hr = B.hw(B.zf + 0.02), B.hw(B.zr - 0.02)
    yb = sp["sill"] + 0.02
    # bumpers: dark plastic wrapping the ends, a little proud
    for z, hwid, s in ((B.zf, hf, -1), (B.zr, hr, 1)):
        bump = (S.chamfer_box((0, yb + 0.12, z + s * 0.01), (hwid + 0.015, 0.12, 0.06), 0.025, "housing") if lod < 2
                else S.box((0, yb + 0.12, z + s * 0.01), (hwid + 0.015, 0.12, 0.06), "housing"))
        m.merge(bump)
    # the grille between the headlamps, the lamps, the plates
    yl = B.top(B.zf + 0.06) - 0.10
    m.merge(S.box((0, yl - 0.02, B.zf - 0.004), (hf - 0.38, 0.05, 0.01), "dark"))
    if lod < 2:
        lamp = K.headlamp(min(lod, 2))["body"].mesh
        for s in (-1, 1):
            x = s * (hf - 0.24)
            g = lamp if s < 0 else lamp.mirrored()
            m.merge(g.transformed(np.eye(3), (x, yl, B.zf - 0.006)))
        tail = K.tail_lamp(min(lod, 1))["body"].mesh
        turn = S.rotation((0, 1, 0), np.pi)
        yt = B.top(B.zr - 0.05) - 0.12
        for s in (-1, 1):
            g = tail if s > 0 else tail.mirrored()
            m.merge(g.transformed(turn, (s * (hr - 0.18), yt, B.zr + 0.006)))
        plate = K.plate_fr(min(lod, 1))["body"].mesh
        m.merge(plate.transformed(np.eye(3), (0, yb + 0.07, B.zf - 0.075)))
        m.merge(plate.transformed(turn, (0, yb + 0.30, B.zr + 0.075)))
    else:   # the far LOD keeps the plates: it wears LOD 0's texture, and a bumper alone would pick up the plate's white
        turn = S.rotation((0, 1, 0), np.pi)
        plate = K.plate_fr(1)["body"].mesh
        m.merge(plate.transformed(np.eye(3), (0, yb + 0.07, B.zf - 0.075)))
        m.merge(plate.transformed(turn, (0, yb + 0.30, B.zr + 0.075)))
        for s in (-1, 1):
            m.merge(S.box((s * (hf - 0.24), yl, B.zf - 0.004), (0.15, 0.06, 0.01), "white"))
            m.merge(S.box((s * (hr - 0.18), B.top(B.zr) - 0.12, B.zr + 0.004), (0.13, 0.06, 0.01), "red"))
    z0, z1 = B.cabin_z()
    if lod < 2:   # the mirrors on the front doors' corners
        zm = B.z(sp["doors"][0][0]) + 0.12
        mir = K.wing_mirror(min(lod, 1))["body"].mesh
        hb = B.hw(zm) - 0.05
        y = B.top(zm) + 0.02
        m.merge(mir.transformed(np.eye(3), (hb, y, zm)))
        m.merge(mir.mirrored().transformed(np.eye(3), (-hb, y, zm)))
    if sp.get("rails"):
        zr0, zr1 = B.z(sp["cabin"][2][0]) + 0.1, B.z(sp["cabin"][-2][0]) - 0.05
        for s in (-1, 1):
            x = s * (B.hw(0.0) - 0.055 - sp["tumble"] + 0.09)
            path = [(x, B.roof(zr0) - 0.01, zr0 - 0.04), (x, B.roof(zr0) + 0.05, zr0 + 0.04),
                    (x, B.roof(zr1) + 0.05, zr1 - 0.04), (x, B.roof(zr1) - 0.01, zr1 + 0.04)]
            m.merge(S.sweep(path, [(-0.012, -0.012), (0.012, -0.012), (0.012, 0.012), (-0.012, 0.012)], "housing"))
    if sp.get("sign"):     # the taxi's sign on its bar over the front seats
        zs = (z0 + z1) / 2 - 0.25
        y = B.roof(zs)
        m.merge(S.box((0, y + 0.015, zs), (0.40, 0.015, 0.06), "housing"))
        m.merge(S.chamfer_box((0, y + 0.08, zs), (0.20, 0.05, 0.07), 0.02, "sign") if lod < 2 else S.box((0, y + 0.08, zs), (0.20, 0.05, 0.07), "sign"))
    if sp.get("bar"):      # the police car's light bar
        zs = (z0 + z1) / 2 - 0.15 if "bar_f" not in sp else B.z(sp["bar_f"])
        y = B.roof(zs)
        m.merge(S.box((0, y + 0.02, zs), (0.55, 0.02, 0.12), "housing"))
        for s in (-1, 1):
            m.merge(S.chamfer_box((s * 0.28, y + 0.075, zs), (0.25, 0.045, 0.11), 0.02, "blue") if lod < 2 else S.box((s * 0.28, y + 0.075, zs), (0.25, 0.045, 0.11), "blue"))
        m.merge(S.box((0, y + 0.07, zs), (0.035, 0.04, 0.10), "white"))
    if lod == 0:
        # wipers along the windscreen's foot; the door handles; the exhaust
        for x in (-0.28, 0.32):
            m.merge(S.box((x, B.top(z0) + 0.015, z0 + 0.06), (0.26, 0.008, 0.012), "dark"))
        for a, b in sp["doors"]:
            za = B.z(b) - 0.12
            for s in (-1, 1):
                m.merge(S.box((s * (B.hw(za) + 0.006), B.top(za) - 0.07, za), (0.008, 0.012, 0.06), "housing"))
        m.merge(S.along(S.lathe([(0.0, 0.025), (0.12, 0.025)], 8, tag="chrome", caps=(False, True)), (0, 0, 1), (0.45, yb + 0.02, B.zr - 0.04)))
        # inside: the floor, the dashboard, the seats
        m.merge(S.box((0, sp["sill"] + 0.06, (z0 + z1) / 2), (B.W / 2 - 0.12, 0.02, (z1 - z0) / 2 - 0.05), "trim"))
        dash = K.dashboard(0)["body"].mesh
        P = np.array(dash.verts)
        lo, hi = P.min(0), P.max(0)
        zd = z0 + 0.12
        m.merge(dash.transformed(np.eye(3), (-(lo[0] + hi[0]) / 2, B.top(zd) + 0.02 - hi[1], zd - lo[2])))
        seat = K.car_seat(1)["body"].mesh
        zfs = B.z(sp["doors"][0][1]) - 0.42
        low = np.diag([0.95, 0.86, 0.95])      # the kit's seat is a tall one: a small car's sits lower
        for x in (-0.37, 0.37):
            m.merge(seat.transformed(low, (x, sp["sill"] + 0.04, zfs)))
        if sp.get("seats_rear"):
            zrs = B.z(sp["doors"][1][1]) - 0.30
            m.merge(S.chamfer_box((0, sp["sill"] + 0.25, zrs), (B.W / 2 - 0.22, 0.08, 0.26), 0.04, "seat"))
            m.merge(S.chamfer_box((0, sp["sill"] + 0.55, zrs + 0.28), (B.W / 2 - 0.22, 0.28, 0.07), 0.04, "seat"))
    return m


def build_car(sp):
    def build(lod):
        B, meshes = body(sp, lod)
        meshes["body"].merge(details(B, lod))
        parts = {"body": Part(meshes.pop("body"))}
        if lod == 0:
            for k, (a, b) in enumerate(sp["doors"]):
                for side, s in (("l", -1), ("r", 1)):
                    name = "door_%s%d" % (side, k)
                    if name in meshes:
                        z = B.z(a)
                        motion = ({"move": [s * 0.09, 0.0, 0.85 * (B.z(b) - z)]} if k in sp.get("slide", ())
                                  else {"rotate": [[0, 1, 0], 62.0 * s]})
                        parts[name] = Part(meshes.pop(name), (s * B.hw(z), 0.0, z), motion)
            if "bonnet" in meshes:
                z = B.z(sp["bonnet"][1])
                parts["bonnet"] = Part(meshes.pop("bonnet"), (0.0, B.top(z), z), {"rotate": [[1, 0, 0], 55.0]})
            if "tailgate" in meshes:
                z = B.z(sp["tailgate"][0])
                parts["tailgate"] = Part(meshes.pop("tailgate"), (0.0, B.roof(z) if sp["cabin"][-2][0] <= sp["tailgate"][0] else B.top(z), z),
                                         {"rotate": [[1, 0, 0], -75.0]})
        for k, v in meshes.items():     # anything left joins the body
            parts["body"].mesh.merge(v)
        return parts
    return build


def _livery(sp):
    """Paint by position: the police car's blue band and its word on both sides and the bonnet."""
    B = Body(sp)
    word = sp.get("livery")
    sign = sp.get("sign")

    def extra(P, N, tag, tags, state, col):
        N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)   # the baked normals are not unit length
        out = col
        if word:
            paint = tag == tags.index("paint")
            side = paint & (np.abs(N[:, 0]) > 0.6)
            yb = np.array([B.top(z) for z in P[:, 2]])
            b0, b1 = sp.get("band_y", (-0.30, -0.12))
            band = side & (P[:, 1] > yb + b0) & (P[:, 1] < yb + b1)
            blue = np.array(sp.get("band_col", (0.08, 0.16, 0.50)), np.float32)
            if sp.get("chequer"):     # two rows of squares, the band's colour and white
                q = (b1 - b0) / 2
                odd = (np.floor(P[:, 2] / q) + np.floor((P[:, 1] - yb - b0) / q)) % 2 == 1
                out = np.where((band & odd)[:, None], blue, np.where(band[:, None], np.array([0.93, 0.93, 0.9], np.float32), out))
            else:
                out = np.where(band[:, None], blue, out)
            zc = (B.z(sp["doors"][0][0]) + B.z(sp["doors"][-1][1])) / 2 + sp.get("word_dz", 0.0)
            wc = np.array(sp.get("word_col", (0.95, 0.95, 0.95)), np.float32)
            for s, right in ((-1, (0, 0, 1)), (1, (0, 0, -1))):
                on = side & (np.sign(P[:, 0]) == s)
                txt = lettering.mask(P, word, np.array([s * B.W / 2, B.top(zc) + sp.get("word_y", -0.21), zc], np.float32),
                                     sp.get("word_h", 0.10), right, (0, 1, 0), weight=1.5) & on
                out = np.where(txt[:, None], wc, out)
            top = paint & (N[:, 1] > 0.6) & (P[:, 2] < B.z(sp["bonnet"][1]))
            zb = B.z((sp["bonnet"][0] + sp["bonnet"][1]) / 2)
            txt = lettering.mask(P, word, np.array([0.0, 0.8, zb], np.float32), 0.14, (-1, 0, 0), (0, 0, 1), weight=1.6) & top
            out = np.where(txt[:, None], blue, out)
        if sign:
            on = tag == tags.index("sign")
            for s, right in ((-1, (-1, 0, 0)), (1, (1, 0, 0))):
                face = on & (N[:, 2] * s > 0.6)
                z0, z1 = B.cabin_z()
                zs = (z0 + z1) / 2 - 0.25 + s * 0.07
                txt = lettering.mask(P, sign, np.array([0.0, B.roof(zs - s * 0.07) + 0.08, zs], np.float32), 0.05,
                                     (1, 0, 0) if s > 0 else (-1, 0, 0), (0, 1, 0), weight=1.6) & face
                out = np.where(txt[:, None], np.array([0.05, 0.05, 0.05], np.float32), out)
        return out
    return extra


_SPEC = dict(states=["clean", "abandoned", "damaged", "burnt"], lods=3, edge_radius=0.004, tex=2048)


def _element(sp):
    e = dict(build=build_car(sp), materials=materials(sp), close=(Body(sp).hw(0) - 0.2, 0.85, Body(sp).z(sp["doors"][0][0]) - 0.3), **_SPEC)
    if sp.get("livery") or sp.get("sign"):
        e["extra"] = _livery(sp)
    return e


ELEMENTS = {
    "car_hatch": _element(HATCH),
    "car_estate": _element(ESTATE),
    "car_taxi": _element(TAXI),
    "car_police": _element(POLICE),
}
