"""A dust screen of polythene sheet (P373, batch 71), not lootable: `plastic_sheet`. 1.80 x 2.20 x 0.55 m.

A free standing timber frame on two feet, a sheet stapled to its top batten hanging in deep folds with a slit half
open at one side, tape strips, and a spare roll of sheeting lying at its foot."""
import math

import bmesh

import common as c
from common import kit

W, H, D = 1.80, 2.20, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Z = -0.09


def film(p, x0, x1, nx, hem, seed, open_side=0.0):
    """A hanging sheet from the top batten: folds grow towards the floor."""
    ny = 14
    top = H - 0.07
    bm = bmesh.new()

    def at(i, j, dz):
        u, v = i / nx, j / ny                        # v: 0 top, 1 bottom
        x = x0 + (x1 - x0) * u
        x -= open_side * v * v * u                  # the slit's edge pulls aside
        amp = 0.006 + 0.050 * v
        z = Z + 0.028 + amp * math.sin(u * (x1 - x0) * 21 + seed + 1.6 * v) + 0.014 * math.sin(u * 7 + v * 9 + seed)
        y = top - (top - hem) * v + (0.025 * math.sin(u * 13 + seed) if j == ny else 0.0)
        return (x, y, z + dz)

    for dz, flip in ((0.0015, False), (-0.0015, True)):
        g = [[bm.verts.new(at(i, j, dz)) for j in range(ny + 1)] for i in range(nx + 1)]
        for i in range(nx):
            for j in range(ny):
                f = (g[i][j], g[i][j + 1], g[i + 1][j + 1], g[i + 1][j])
                bm.faces.new(tuple(reversed(f)) if flip else f)
    p.add("body", c.piece(bm, "enamel"))


def plastic_sheet():
    p = c.Prop("plastic_sheet", "plastic_sheet")
    for s in (-1, 1):
        x = s * (HW - 0.035)
        p.add("body", c.box(x - 0.025, x + 0.025, 0.05, H, Z - 0.035, Z + 0.015, bev=0.004, seg=1))
        p.add("body", c.box(x - 0.035, x + 0.035, 0.0, 0.05, BACK, FRONT, bev=0.006, seg=1))
        brace = c.tube([(x, 0.04, BACK + 0.06), (x, 0.55, Z - 0.035)], 0.018, 4, closed=False, slot="wood")
        p.add("body", brace)
        brace = c.tube([(x, 0.04, FRONT - 0.20), (x, 0.55, Z - 0.010)], 0.018, 4, closed=False, slot="wood")
        p.add("body", brace)
    p.add("body", c.box(-HW + 0.01, HW - 0.01, H - 0.065, H - 0.005, Z - 0.015, Z + 0.035, bev=0.004, seg=1))
    p.add("body", c.box(-HW + 0.06, HW - 0.06, 0.30, 0.34, Z - 0.035, Z - 0.010, bev=0.003, seg=1))
    film(p, -0.83, 0.22, 40, 0.035, 0.4)
    film(p, 0.18, 0.83, 26, 0.060, 2.1, open_side=0.0)
    # tape over the seam and the staples along the top
    p.add("body", c.box(-0.82, 0.82, H - 0.115, H - 0.070, Z + 0.036, Z + 0.044, slot="fabric", bev=0.001, seg=1))
    for i in range(12):
        x = -0.77 + 0.14 * i
        p.add("body", c.box(x - 0.010, x + 0.010, H - 0.040, H - 0.034, Z + 0.035, Z + 0.040, slot="metal", bev=0))
    # the spare roll
    y, z = 0.075, FRONT - 0.085
    p.add("body", kit.cyl(0.075, -0.55, 0.45, (y, z), "x", 24, slot="enamel", bev=0.006))
    for x in (-0.555, 0.45):
        p.add("body", kit.cyl(0.030, x, x + 0.006, (y, z), "x", 14, slot="paper", bev=0.001))
        p.add("body", kit.cyl(0.018, x - 0.001, x + 0.007, (y, z), "x", 10, slot="plastic", bev=0))
    for x in (-0.35, 0.22):
        p.add("body", kit.cyl(0.0765, x, x + 0.05, (y, z), "x", 24, slot="fabric", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.1, FRONT)
    p.col = [(-HW, HW, 0.0, H, Z - 0.08, Z + 0.14), (-HW, -HW + 0.08, 0.0, 0.3, BACK, FRONT),
             (HW - 0.08, HW, 0.0, 0.3, BACK, FRONT), (-0.56, 0.46, 0.0, 0.16, FRONT - 0.17, FRONT)]
    return p


BUILDERS = {"plastic_sheet": plastic_sheet}
