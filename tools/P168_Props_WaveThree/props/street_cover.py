"""Street and outskirts cover wrecks (P030): six grounded grey models with LOD0-2 and simple UCX_ collision hulls.

    blender -b --factory-startup --python tools/P168_Props_WaveThree/props/street_cover.py -- [--only sedan_wreck,...] [--out assets/props/street_cover]
                                                                          [--tiles <dir>]    (also render the pictures)
    python tools/P168_Props_WaveThree/props/street_cover.py --sheet <tiles dir> <sheet.png>                      (compose the 3x2 sheet; PIL)

Models (Blender axes: x right, y front, z up; origin on the ground at the middle of the footprint; the .glb is Y up):
    sedan_wreck, pickup_wreck, jersey_barrier, dumpster_closed + dumpster_open, shipping_container, sandbag_wall

Every model is ONE mesh object (material slots by surface: metal, concrete, fabric, plastic = the shared tiling sets
MP2_<slot>, SPECS 6.30) with UVs in metres (box projection), so a tiling texture goes straight on. <id>.glb also holds
the hulls `UCX_<id>_NN` (Unreal reads the prefix as simple collision, <= 5 convex hulls, tops flat where a player
stands), and the empties `front`, `interact` and `walk_<name>` (the middle of each standable top: where a climb or a
vault ends). <id>_lod1.glb and <id>_lod2.glb hold the mesh alone."""
import json
import math
import sys
import time
from pathlib import Path

try:
    import bmesh
    import bpy
    from mathutils import Matrix, Vector
except ImportError:   # the sheet is composed by plain Python
    bpy = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "assets" / "props" / "street_cover"

# slot -> (grey, linear; roughness; metallic): wave 1 is grey; each slot is the MP2_<slot> instance's name in Unreal
SLOTS = {"metal": (0.20, 0.45, 0.6), "concrete": (0.36, 0.92, 0.0), "fabric": (0.27, 0.95, 0.0),
         "plastic": (0.045, 0.55, 0.0)}
SLOT_LIST = list(SLOTS)
MAX_TRIS = 3500
MAX_HULLS = 5
DETAIL = 0   # the LOD being built: builders read it for tyre sides, small parts and corrugation


# ------------------------------------------------------------------ geometry (bmesh, Blender axes)

class Soup:
    """Closed pieces gathered into one mesh, a material slot on every face."""

    def __init__(self):
        self.bm = bmesh.new()

    def _close(self, faces):
        bmesh.ops.recalc_face_normals(self.bm, faces=faces)

    def poly(self, pts, mat):
        vs = [self.bm.verts.new(p) for p in pts]
        f = self.bm.faces.new(vs)
        f.material_index = SLOT_LIST.index(mat)
        return f

    def box(self, x0, x1, y0, y1, z0, z1, mat):
        return self.hexa([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
                         [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], mat)

    def hexa(self, bottom, top, mat):
        """Eight corners, the bottom four then the top four above them (any convex slab)."""
        v = [self.bm.verts.new(p) for p in list(bottom) + list(top)]
        faces = [self.bm.faces.new(q) for q in ((v[0], v[3], v[2], v[1]), (v[4], v[5], v[6], v[7]),
                                                 (v[0], v[1], v[5], v[4]), (v[1], v[2], v[6], v[5]),
                                                 (v[2], v[3], v[7], v[6]), (v[3], v[0], v[4], v[7]))]
        for f in faces:
            f.material_index = SLOT_LIST.index(mat)
        self._close(faces)

    def loft(self, stations, mat, face_mat=None, caps=True):
        """Rings of points (the same count) skinned in order; face_mat(segment, ring edge) -> slot name."""
        bm = self.bm
        rings = [[bm.verts.new(p) for p in s] for s in stations]
        n = len(rings[0])
        faces = []
        for k, (a, b) in enumerate(zip(rings, rings[1:])):
            for i in range(n):
                j = (i + 1) % n
                f = bm.faces.new((a[i], a[j], b[j], b[i]))
                f.material_index = SLOT_LIST.index(face_mat(k, i) if face_mat else mat)
                faces.append(f)
        if caps:
            for ring in (rings[0], rings[-1]):
                f = bm.faces.new(ring)
                f.material_index = SLOT_LIST.index(mat)
                faces.append(f)
        self._close(faces)

    def prism(self, outline, z0, z1, mat, caps=True):
        """A polygon (x, y) pulled up from z0 to z1."""
        self.loft([[(x, y, z0) for x, y in outline], [(x, y, z1) for x, y in outline]], mat, caps=caps)

    def cyl(self, centre, axis, r, length, n, mat, r2=None):
        cx, cy, cz = centre
        rings = []
        for t in (-0.5, 0.5):
            rr = r if t < 0 or r2 is None else r2
            ring = []
            for k in range(n):
                a = 2 * math.pi * k / n
                c, s = math.cos(a) * rr, math.sin(a) * rr
                ring.append({"x": (cx + t * length, cy + c, cz + s), "y": (cx + c, cy + t * length, cz + s),
                             "z": (cx + c, cy + s, cz + t * length)}[axis])
            rings.append(ring)
        self.loft(rings, mat)

    def pillow(self, centre, size, mat, seg=(2, 2, 2), round_=0.55, spin=0.0, bulge=1.0):
        """A stuffed sack: a box grid pulled towards an ellipsoid."""
        cx, cy, cz = centre
        hx, hy, hz = [s / 2 for s in size]
        nx, ny, nz = seg
        bm = self.bm
        made = {}

        def vert(i, j, k):
            if (i, j, k) not in made:
                u, v, w = 2 * i / nx - 1, 2 * j / ny - 1, 2 * k / nz - 1
                ln = math.sqrt(u * u + v * v + w * w) or 1.0
                f = 1 - round_ + round_ * 1.0 / ln * max(abs(u), abs(v), abs(w))   # lerp box -> sphere
                u, v, w = u * f, v * f, w * f
                # the middle of each broad side swells
                w *= 1 + 0.06 * bulge * (1 - abs(u)) * (1 - abs(v)) * (1 if abs(w) > 0.5 else 0)
                x, y = u * hx, v * hy
                ca, sa = math.cos(spin), math.sin(spin)
                made[(i, j, k)] = bm.verts.new((cx + x * ca - y * sa, cy + x * sa + y * ca, cz + w * hz))
            return made[(i, j, k)]

        faces = []
        dims = (nx, ny, nz)
        for fixed in range(3):
            u_ax, v_ax = [a for a in range(3) if a != fixed]
            for end in (0, dims[fixed]):
                for a in range(dims[u_ax]):
                    for b in range(dims[v_ax]):
                        quad = []
                        for da, db in ((0, 0), (1, 0), (1, 1), (0, 1)):
                            idx = [0, 0, 0]
                            idx[fixed], idx[u_ax], idx[v_ax] = end, a + da, b + db
                            quad.append(vert(*idx))
                        try:
                            f = bm.faces.new(quad)
                        except ValueError:
                            continue
                        f.material_index = SLOT_LIST.index(mat)
                        faces.append(f)
        self._close(faces)


def sym_ring(half_pts):
    """[(x, z)...] for the left side, bottom to top, mirrored into a closed ring."""
    return [(-x, z) for x, z in half_pts] + [(x, z) for x, z in reversed(half_pts)]


def convex_hull(points):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=list(bm.verts), use_existing_faces=False)
    dead = {v for v in res["geom_interior"] + res["geom_unused"] if isinstance(v, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(dead), context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.0), verts=bm.verts, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def box_pts(x0, x1, y0, y1, z0, z1):
    return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def jitter(*key):
    """Deterministic 0..1 from any numbers."""
    h = math.sin(sum((i + 1) * 12.9898 * float(v) for i, v in enumerate(key)) + 78.233) * 43758.5453
    return h - math.floor(h)


# ------------------------------------------------------------------ the models

class Model:
    def __init__(self, mid, group, state="single", pair=None, lootable=False, ratios=(0.5, 0.2)):
        self.id, self.group, self.state, self.pair, self.lootable = mid, group, state, pair, lootable
        self.ratios = ratios
        self.s = Soup()
        self.hulls = []       # lists of points
        self.anchors = {}     # name -> (x, y, z)
        self.walk = {}        # name -> (x, y, z, w, d): a standable top, middle and size


def wheel(m, x, y, z, r, width, side):
    """A flat-sitting tyre and its rim; the hub faces `side` (+1 right, -1 left)."""
    n = (12, 8, 4)[DETAIL]   # a ring with a vertex straight down, so the tyre touches the ground
    m.s.cyl((x, y, z), "x", r, width, n, "plastic")
    if DETAIL < 2:
        m.s.cyl((x + side * width * 0.5, y, z), "x", r * 0.62, width * 0.12, 8, "metal")
        m.s.cyl((x, y, z), "x", r * 0.55, width * 1.02, 8, "metal")


def sedan():
    m = Model("sedan_wreck", "cover_car", ratios=(1.0, 1.0))
    s = m.s
    # lower body: stations (y, top z, bottom z, width scale)
    st = [(2.32, 0.62, 0.30, 0.86), (2.20, 0.78, 0.24, 0.96), (1.60, 0.87, 0.22, 1.0), (0.95, 0.90, 0.22, 1.0),
          (-1.30, 0.90, 0.22, 1.0), (-2.12, 0.88, 0.22, 1.0), (-2.30, 0.66, 0.30, 0.88)]
    rings, pts_hull = [], []
    if DETAIL:
        st = [q for q in st if q[0] not in (1.60, -1.30)]
    for y, zt, zb, k in st:
        ring = sym_ring([(0.78 * k, zb), (0.90 * k, zb + 0.14), (0.92 * k, min(0.66, zt - 0.10)), (0.84 * k, zt)])
        rings.append([(x, y, z) for x, z in ring])
        pts_hull += [(x, y, min(z, 0.87)) for x, z in [(0.78 * k, 0.0), (-0.78 * k, 0.0), (0.92 * k, min(0.66, zt - 0.10)),
                                                         (-0.92 * k, min(0.66, zt - 0.10)), (0.84 * k, zt), (-0.84 * k, zt)]]
    s.loft(rings, "metal")
    m.hulls.append(pts_hull)
    # greenhouse: stations (y, roof z, roof half width) ; windows on the pillar-free segments
    gh = [(0.95, 0.90, 0.74), (0.34, 1.42, 0.70), (0.26, 1.42, 0.70), (-0.12, 1.42, 0.70), (-0.24, 1.42, 0.70),
          (-0.68, 1.42, 0.70), (-0.80, 1.42, 0.70), (-1.30, 0.94, 0.74)]
    rings = []
    for y, zr, hr in gh:
        rings.append([(x, y, z) for x, z in [(-0.80, 0.87), (-hr - 0.04, zr - 0.10 if zr > 1.0 else zr - 0.02),
                                              (-hr, zr), (hr, zr), (hr + 0.04, zr - 0.10 if zr > 1.0 else zr - 0.02),
                                              (0.80, 0.87)]])

    def gmat(k, i):
        if i in (0, 4):
            return "plastic" if k in (2, 4) else "metal"          # side windows
        if i == 2:
            return "plastic" if k in (0, 6) else "metal"          # windscreen and back glass
        return "metal"

    s.loft(rings, "metal", gmat)
    m.hulls.append([p for r in rings for p in r if p[2] > 0.5])
    m.hulls[-1] += [(p[0], p[1], 0.86) for r in rings for p in r if p[2] > 0.5 and abs(p[0]) > 0.7]
    for sx in (-1, 1):
        for y in (1.50, -1.45):
            wheel(m, sx * 0.84, y, 0.31, 0.31, 0.22, sx)
        if DETAIL < 2:
            s.box(sx * 0.93 - 0.04, sx * 0.93 + 0.04, 0.52, 0.64, 1.00, 1.08, "plastic")       # mirror
    if DETAIL < 2:
        s.box(-0.40, 0.40, 2.19, 2.34, 0.42, 0.56, "plastic")                                  # grille
    s.box(-0.88, 0.88, 2.24, 2.40, 0.26, 0.34, "metal")                                        # bumpers
    s.box(-0.88, 0.88, -2.40, -2.24, 0.26, 0.34, "metal")
    m.anchors.update({"front": (0.0, 3.0, 0.0), "interact": (0.0, 0.0, 1.0)})
    m.walk.update({"hood": (0.0, 1.27, 0.87, 1.5, 0.65), "roof": (0.0, -0.22, 1.42, 1.3, 1.0),
                   "trunk": (0.0, -1.70, 0.90, 1.5, 0.8)})
    return m


def pickup():
    m = Model("pickup_wreck", "cover_car", ratios=(1.0, 1.0))
    s = m.s
    st = [(2.70, 0.78, 0.38, 0.88), (2.55, 0.97, 0.30, 0.96), (1.95, 1.04, 0.30, 1.0), (1.05, 1.06, 0.30, 1.0),
          (-0.45, 1.06, 0.30, 1.0)]
    rings, hull_front = [], []
    for y, zt, zb, k in st:
        ring = sym_ring([(0.86 * k, zb), (0.98 * k, zb + 0.14), (1.00 * k, min(0.78, zt - 0.12)), (0.92 * k, zt)])
        rings.append([(x, y, z) for x, z in ring])
    s.loft(rings, "metal")
    # cab
    gh = [(1.05, 1.06, 0.80), (0.52, 1.86, 0.76), (0.44, 1.86, 0.76), (-0.02, 1.86, 0.76), (-0.12, 1.86, 0.76),
          (-0.40, 1.86, 0.76)]
    rings = []
    for y, zr, hr in gh:
        rings.append([(x, y, z) for x, z in [(-0.90, 1.04), (-hr - 0.05, zr - 0.14 if zr > 1.5 else zr - 0.02),
                                              (-hr, zr), (hr, zr), (hr + 0.05, zr - 0.14 if zr > 1.5 else zr - 0.02),
                                              (0.90, 1.04)]])

    def gmat(k, i):
        if i in (0, 4):
            return "plastic" if k in (2,) else "metal"
        if i == 2:
            return "plastic" if k == 0 else "metal"
        return "metal"

    s.loft(rings, "metal", gmat)
    s.box(-0.62, 0.62, -0.425, -0.40, 1.08, 1.60, "plastic")                                     # back window
    # bed: walls, floor, tailgate
    s.box(-1.02, 1.02, -2.70, -0.40, 0.30, 0.84, "metal")                                        # tub under the floor
    s.box(-1.02, -0.92, -2.70, -0.40, 0.80, 1.10, "metal")
    s.box(0.92, 1.02, -2.70, -0.40, 0.80, 1.10, "metal")
    s.box(-0.92, 0.92, -0.50, -0.40, 0.84, 1.10, "metal")
    s.box(-1.02, 1.02, -2.70, -2.60, 0.80, 1.10, "metal")                                        # tailgate
    s.box(-0.92, 0.92, -2.60, -0.50, 0.84, 0.86, "metal")                                        # bed floor
    for sx in (-1, 1):
        for y in (1.80, -1.55):
            wheel(m, sx * 0.93, y, 0.40, 0.40, 0.28, sx)
        if DETAIL < 2:
            s.box(sx * 1.00 - 0.04, sx * 1.00 + 0.04, 0.78, 0.92, 1.30, 1.40, "plastic")
    if DETAIL < 2:
        s.box(-0.45, 0.45, 2.55, 2.72, 0.50, 0.68, "plastic")                                    # grille
    s.box(-1.00, 1.00, 2.64, 2.80, 0.28, 0.40, "metal")                                          # bumpers
    s.box(-1.00, 1.00, -2.82, -2.66, 0.30, 0.42, "metal")
    m.hulls.append(box_pts(-0.88, 0.88, 1.05, 2.60, 0.0, 1.03) + [(x, 2.72, 0.40) for x in (-0.80, 0.80)]
                   + [(x, 2.72, 0.62) for x in (-0.80, 0.80)])
    m.hulls.append(box_pts(-0.92, 0.92, -0.40, 1.05, 0.0, 1.04) + [(x, y, 1.86) for x in (-0.76, 0.76)
                                                                    for y in (-0.40, 0.52)])
    m.hulls.append(box_pts(-1.02, 1.02, -2.70, -0.40, 0.0, 1.10))
    m.anchors.update({"front": (0.0, 3.2, 0.0), "interact": (0.0, -1.5, 1.10)})
    m.walk.update({"hood": (0.0, 1.85, 1.03, 1.7, 1.4), "cab_roof": (0.0, 0.05, 1.86, 1.5, 0.9),
                   "bed_rim": (0.0, -1.55, 1.10, 2.0, 2.3)})
    return m


def barrier():
    m = Model("jersey_barrier", "cover_barrier", ratios=(0.8, 0.55))
    s = m.s
    L = 3.05
    prof = [(0.0, 0.0), (0.305, 0.0), (0.305, 0.09), (0.285, 0.20), (0.255, 0.33), (0.165, 0.60), (0.08, 0.81)]
    ring = [(x, z) for x, z in prof] + [(-x, z) for x, z in reversed(prof[1:])]
    # a closed outline in x, z, pulled along y
    ring = [(-0.305, 0.0)] + [(x, z) for x, z in prof[1:]] + [(-x, z) for x, z in reversed(prof[1:])]
    ring = [(-0.305, 0.0)] + ring[1:]
    outline = [(x, z) for x, z in ring]
    chip = 0.05
    stations = []
    for y in (-L / 2, L / 2):
        stations.append([(x, y, z) for x, z in outline])
    s.loft(stations, "concrete")
    s.box(-0.06, 0.06, -1.15, -1.03, 0.80, 0.84, "metal")                                          # lifting pins
    s.box(-0.06, 0.06, 1.03, 1.15, 0.80, 0.84, "metal")
    s.box(-0.28, 0.28, L / 2 - 0.02, L / 2 + 0.02, 0.0, 0.06, "concrete")                             # tongue footings
    del chip
    m.hulls.append(box_pts(-0.305, 0.305, -L / 2, L / 2, 0.0, 0.09) + [(x, y, z) for x, z in
                   [(0.255, 0.33), (-0.255, 0.33), (0.08, 0.81), (-0.08, 0.81)] for y in (-L / 2, L / 2)])
    m.anchors.update({"front": (0.0, 0.0, 0.0), "interact": (0.0, 0.0, 0.81)})
    m.walk.update({"top": (0.0, 0.0, 0.81, 0.16, L)})
    return m


def dumpster(open_lid):
    mid = "dumpster_open" if open_lid else "dumpster_closed"
    m = Model(mid, "cover_dumpster", "open" if open_lid else "closed", "dumpster_closed" if open_lid else "dumpster_open",
              True, ratios=(0.55, 0.25))
    s = m.s
    W, D, H0, H1 = 0.92, 0.46, 0.20, 1.06          # half length, half depth at the bottom, floor, rim
    DT = 0.575                                      # half depth at the rim
    T = 0.04
    # tapered shell from five slabs (floor, two ends, front, back)
    def corner(sx, sy, z):
        k = (z - H0) / (H1 - H0)
        return (sx * (W + 0.03 * k), sy * (D + (DT - D) * k), z)
    s.box(-W, W, -D, D, H0 - 0.04, H0 + 0.02, "metal")
    for sy in (-1, 1):                                            # front and back walls
        bot = [corner(-1, sy, H0), corner(1, sy, H0), (corner(1, sy, H0)[0], corner(1, sy, H0)[1] - sy * T, H0),
               (corner(-1, sy, H0)[0], corner(-1, sy, H0)[1] - sy * T, H0)]
        top = [corner(-1, sy, H1), corner(1, sy, H1), (corner(1, sy, H1)[0], corner(1, sy, H1)[1] - sy * T, H1),
               (corner(-1, sy, H1)[0], corner(-1, sy, H1)[1] - sy * T, H1)]
        s.hexa(bot if sy < 0 else bot[::-1], top if sy < 0 else top[::-1], "metal")
    for sx in (-1, 1):                                            # end walls
        bot = [corner(sx, -1, H0), corner(sx, 1, H0), (corner(sx, 1, H0)[0] - sx * T, corner(sx, 1, H0)[1], H0),
               (corner(sx, -1, H0)[0] - sx * T, corner(sx, -1, H0)[1], H0)]
        top = [corner(sx, -1, H1), corner(sx, 1, H1), (corner(sx, 1, H1)[0] - sx * T, corner(sx, 1, H1)[1], H1),
               (corner(sx, -1, H1)[0] - sx * T, corner(sx, -1, H1)[1], H1)]
        s.hexa(bot if sx > 0 else bot[::-1], top if sx > 0 else top[::-1], "metal")
    # rim, ribs, fork pockets, casters
    s.box(-W - 0.05, W + 0.05, -DT - 0.04, -DT + 0.05, H1 - 0.02, H1 + 0.05, "metal")
    s.box(-W - 0.05, W + 0.05, DT - 0.05, DT + 0.04, H1 - 0.02, H1 + 0.05, "metal")
    s.box(-W - 0.07, -W + 0.03, -DT, DT, H1 - 0.02, H1 + 0.05, "metal")
    s.box(W - 0.03, W + 0.07, -DT, DT, H1 - 0.02, H1 + 0.05, "metal")
    for sy in (-1, 1):
        for x in (-0.70, -0.35, 0.0, 0.35, 0.70):
            yy = corner(1, sy, 0.62)[1]
            s.box(x - 0.025, x + 0.025, min(yy, yy + 0.05 * sy), max(yy, yy + 0.05 * sy), 0.28, 1.00, "metal")
        s.box(-W, W, corner(1, sy, 0.30)[1] - (0.05 if sy < 0 else -0.0), corner(1, sy, 0.30)[1] + (0.0 if sy < 0 else 0.05),
              0.24, 0.34, "metal")
    for sx in (-1, 1):
        for sy in (-1, 1):
            s.cyl((sx * 0.74, sy * 0.40, 0.085), "x", 0.085, 0.07, 8, "plastic")
            s.box(sx * 0.74 - 0.03, sx * 0.74 + 0.03, sy * 0.40 - 0.03, sy * 0.40 + 0.03, 0.12, H0 - 0.02, "metal")
    # two lids on a rear hinge
    hy, hz = -DT - 0.02, H1 + 0.06
    ang = math.radians(105.0 if open_lid else 0.0)
    ca, sa = math.cos(ang), math.sin(ang)

    def lid_pt(x, y, z):
        dy, dz = y - hy, z - hz
        return (x, hy + dy * ca - dz * sa, hz + dy * sa + dz * ca)

    lid_hull = []
    for x0, x1 in ((-W - 0.05, -0.01), (0.01, W + 0.05)):
        blocks = [(x0, x1, hy, DT + 0.06, hz, hz + 0.035),                       # top sheet
                  (x0, x1, DT + 0.03, DT + 0.06, hz - 0.05, hz),                 # front lip
                  (x0 + 0.04, x1 - 0.04, DT - 0.20, DT - 0.14, hz + 0.035, hz + 0.075)]   # handle bar
        for b in blocks:
            bottom = [lid_pt(b[0], b[2], b[4]), lid_pt(b[1], b[2], b[4]), lid_pt(b[1], b[3], b[4]), lid_pt(b[0], b[3], b[4])]
            top = [lid_pt(b[0], b[2], b[5]), lid_pt(b[1], b[2], b[5]), lid_pt(b[1], b[3], b[5]), lid_pt(b[0], b[3], b[5])]
            s.hexa(bottom, top, "metal")
        lid_hull += [lid_pt(x, y, z) for x in (x0, x1) for y in (hy, DT + 0.06) for z in (hz - 0.05, hz + 0.075)]
    top_z = hz + 0.075
    if open_lid:
        m.hulls.append(box_pts(-W - 0.07, W + 0.07, -DT - 0.04, DT + 0.04, 0.0, H1 + 0.05))
        m.hulls.append(lid_hull)
        m.anchors.update({"front": (0.0, 1.8, 0.0), "interact": (0.0, 0.0, H1 + 0.05), "hinge_lid": (0.0, hy, hz)})
        m.walk.update({"rim": (0.0, 0.0, H1 + 0.05, 2.0, 1.2)})
    else:
        m.hulls.append(box_pts(-W - 0.07, W + 0.07, -DT - 0.04, DT + 0.06, 0.0, top_z))
        m.anchors.update({"front": (0.0, 1.8, 0.0), "interact": (0.0, 0.0, top_z), "hinge_lid": (0.0, hy, hz)})
        m.walk.update({"lid": (0.0, 0.0, top_z, 1.9, 1.2)})
    return m


def container():
    m = Model("shipping_container", "cover_container", ratios=(1.0, 1.0))
    s = m.s
    HW, HL, H = 1.22, 3.03, 2.59           # half width, half length (20 ft), height
    pitch, depth = (0.30, 0.60, 12.0)[DETAIL], (0.035, 0.035, 0.0)[DETAIL]
    # corrugated side panels: a zig-zag in (x, y), pulled from rail to rail
    for sx in (-1, 1):
        outline = []
        n = max(1, int(round(2 * (HL - 0.16) / pitch)))
        y = -(HL - 0.16)
        for i in range(n):
            y0 = -(HL - 0.16) + i * 2 * (HL - 0.16) / n
            y1 = y0 + 2 * (HL - 0.16) / n
            q = (y1 - y0) / 4
            for yy, d in ((y0, 0), (y0 + q, 1), (y0 + 3 * q, 1), (y1, 0)):
                if not outline or abs(outline[-1][1] - yy) > 1e-6:
                    outline.append((sx * (HW - 0.04 + (depth if d else 0) * 1.0), yy))
                else:
                    outline[-1] = (sx * (HW - 0.04 + (depth if d else 0)), yy)
        outline = [(x, yy) for x, yy in outline]
        inner = [(sx * (HW - 0.12), outline[-1][1]), (sx * (HW - 0.12), outline[0][1])]
        poly = outline + inner
        if sx > 0:
            poly = poly[::-1]
        s.prism(poly, 0.18, H - 0.14, "metal")
    # rails and corner castings
    for sx in (-1, 1):
        s.box(sx * HW - 0.05 if sx > 0 else sx * HW - 0.05, sx * HW + 0.05, -HL, HL, 0.0, 0.18, "metal")      # bottom side rails
        s.box(sx * HW - 0.05, sx * HW + 0.05, -HL, HL, H - 0.14, H, "metal")                                # top side rails
    for yy in (-1, 1):
        s.box(-HW, HW, yy * HL - 0.05, yy * HL + 0.05, H - 0.14, H, "metal")                                # top end rails
        s.box(-HW, HW, yy * HL - 0.05, yy * HL + 0.05, 0.0, 0.18, "metal")                                   # bottom end rails
    for sx in (-1, 1):
        for sy in (-1, 1):
            s.box(sx * HW - 0.10 if sx < 0 else sx * HW - 0.10, sx * HW + 0.10, sy * HL - 0.10, sy * HL + 0.10, 0.0, H, "metal")
    # roof: ribs across x
    s.box(-HW + 0.05, HW - 0.05, -HL + 0.1, HL - 0.1, H - 0.10, H - 0.05, "metal")
    for i in range(1, (12, 5, 1)[DETAIL]):
        y = -HL + 0.1 + i * (2 * HL - 0.2) / (12, 5, 1)[DETAIL]
        s.box(-HW + 0.10, HW - 0.10, y - 0.05, y + 0.05, H - 0.05, H - 0.02, "metal")
    # rear end (flat panel, vertical ribs) and the door end (two leaves, rods, handles)
    s.box(-HW + 0.10, HW - 0.10, -HL + 0.04, -HL + 0.09, 0.18, H - 0.14, "metal")
    for i in range(1, (9, 4, 1)[DETAIL]):
        x = -HW + 0.10 + i * (2 * HW - 0.2) / (9, 4, 1)[DETAIL]
        s.box(x - 0.045, x + 0.045, -HL - 0.01, -HL + 0.04, 0.20, H - 0.16, "metal")
    for sx in (-1, 1):
        x0, x1 = (0.01, HW - 0.10) if sx > 0 else (-HW + 0.10, -0.01)
        s.box(x0, x1, HL - 0.09, HL - 0.04, 0.18, H - 0.14, "metal")
        for k in range(1, (4, 2, 1)[DETAIL]):
            x = x0 + k * (x1 - x0) / (4, 2, 1)[DETAIL]
            s.box(x - 0.04, x + 0.04, HL - 0.04, HL + 0.0, 0.20, H - 0.16, "metal")
        for rx in (sx * 0.26, sx * 0.90) if DETAIL < 2 else ():
            s.cyl((rx, HL + 0.05, 1.30), "z", 0.017, 2.30, 6, "metal")
            s.box(rx - 0.05, rx + 0.05, HL + 0.02, HL + 0.07, 0.12 + 0.10, 0.28, "metal")
            s.box(rx - 0.05, rx + 0.05, HL + 0.02, HL + 0.07, H - 0.32, H - 0.18, "metal")
        s.box(sx * 0.43 - 0.06, sx * 0.43 + 0.06, HL + 0.04, HL + 0.09, 1.00, 1.08, "metal")                  # handle
    s.box(-0.015, 0.015, HL - 0.05, HL + 0.01, 0.18, H - 0.14, "plastic")                                    # door gap
    # skid blocks so the floor never seems to float
    m.hulls.append(box_pts(-HW - 0.02, HW + 0.02, -HL, HL + 0.07, 0.0, H))
    m.anchors.update({"front": (0.0, HL + 2.0, 0.0), "interact": (0.0, HL + 0.1, 1.0)})
    m.walk.update({"roof": (0.0, 0.0, H, 2.3, 5.9)})
    return m


def sandbags():
    m = Model("sandbag_wall", "cover_sandbag", ratios=(0.5, 0.25))
    s = m.s
    L, bw, bh, bd, courses = 3.00, 0.75, 0.20, 0.34, 5
    for c in range(courses):
        z = c * bh + bh / 2
        off = 0.0 if c % 2 == 0 else bw / 2
        edges = [(-L / 2, -L / 2 + off + bw)] if off else [(-L / 2, -L / 2 + bw)]
        # cut points along the wall for this course
        cuts = [-L / 2]
        x = -L / 2 + (off if off else bw)
        while x < L / 2 - 1e-6:
            cuts.append(x)
            x += bw
        cuts.append(L / 2)
        del edges
        for row, y in enumerate((-bd / 2, bd / 2)):
            for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
                w = b - a
                j = jitter(c, row, i)
                j2 = jitter(i, c, row, 3)
                s.pillow(((a + b) / 2 + (j - 0.5) * 0.01, y + (j2 - 0.5) * 0.02, z + 0.008 + (j2 - 0.5) * 0.004),
                         (w - 0.01, bd - 0.01, bh - 0.004 if c < courses - 1 else bh - 0.004), "fabric",
                         spin=(j - 0.5) * 0.06, bulge=1.0)
    m.hulls.append(box_pts(-L / 2 + 0.01, L / 2 - 0.01, -bd + 0.03, bd - 0.03, 0.0, courses * bh - 0.005))
    m.anchors.update({"front": (0.0, 1.5, 0.0), "interact": (0.0, 0.0, courses * bh)})
    m.walk.update({"top": (0.0, 0.0, courses * bh - 0.005, L - 0.1, 2 * bd - 0.1)})
    return m


BUILDERS = {
    "sedan_wreck": sedan,
    "pickup_wreck": pickup,
    "jersey_barrier": barrier,
    "dumpster_closed": lambda: dumpster(False),
    "dumpster_open": lambda: dumpster(True),
    "shipping_container": container,
    "sandbag_wall": sandbags,
}
SHEET = [("sedan_wreck", "1. Rusted Sedan Wreck"), ("pickup_wreck", "2. Abandoned Pickup Truck"),
         ("jersey_barrier", "3. Concrete Jersey Barrier"), ("dumpster_pair", "4. Heavy Metal Dumpster (closed + open, lootable pair)"),
         ("shipping_container", "5. Shipping Container"), ("sandbag_wall", "6. Military Sandbag Wall")]


# ------------------------------------------------------------------ Blender side: LODs, UVs, export, checks

def finish(bm, name, mats, ratio=1.0):
    """The soup as one object: triangulated, optionally decimated, sharp edges by angle, UVs in metres."""
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for slot in SLOT_LIST:
        me.materials.append(mats[slot])
    if ratio < 1.0:
        mod = ob.modifiers.new("lod", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.delimit = {"MATERIAL"}
        mod.use_collapse_triangulate = True
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        ob.modifiers.clear()
        old = ob.data
        ob.data = new
        bpy.data.meshes.remove(old)
        me = new
        me.name = name
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(40))
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        u, v = [(1, 2), (0, 2), (0, 1)][a]
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co[u], co[v])
    return ob


def make_materials():
    out = {}
    for name, (grey, rough, metal) in SLOTS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (grey, grey, grey, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        out[name] = m
    return out


def hull_object(name, points):
    bm = convex_hull(points)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.display_type = "WIRE"
    bpy.context.scene.collection.objects.link(ob)
    return ob


def check_hull(ob):
    """Convex (no vertex ahead of any face plane), closed, normals outward, and small."""
    me = ob.data
    c = sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
    worst, inward = 0.0, 0
    for p in me.polygons:
        n, q = p.normal, me.vertices[p.vertices[0]].co
        worst = max(worst, max((n.dot(v.co - q) for v in me.vertices), default=0.0))
        if n.dot(c - q) > 1e-6:
            inward += 1
    bm = bmesh.new()
    bm.from_mesh(me)
    open_edges = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return {"verts": len(me.vertices), "faces": len(me.polygons), "worst_excess_m": round(worst, 6),
            "inward_faces": inward, "open_edges": open_edges,
            "ok": worst < 1e-4 and inward == 0 and open_edges == 0 and len(me.vertices) <= 64}


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_normals=True, export_texcoords=True,
                              export_vertex_color="NONE", export_materials="EXPORT", export_image_format="NONE",
                              export_extras=False, export_cameras=False, export_lights=False,
                              export_animations=False, export_skins=False, export_morph=False)


def bounds(ob):
    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def build_one(mid, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_materials()
    model = BUILDERS[mid]()
    info = {"id": mid, "group": model.group, "state": model.state, "pair": model.pair, "lootable": model.lootable,
            "slots": SLOT_LIST, "unreal_materials": {s: f"MP2_{s}" for s in SLOT_LIST}, "lods": {}}
    lods = {}
    global DETAIL
    for lod, ratio in enumerate((1.0,) + tuple(model.ratios)):
        DETAIL = lod
        built = BUILDERS[mid]() if lod else model
        bm = built.s.bm.copy()
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        ob = finish(bm, mid if lod == 0 else f"{mid}_lod{lod}", mats, ratio)
        bm.free()
        DETAIL = 0
        lods[lod] = ob
        info["lods"][f"lod{lod}"] = {"file": f"{mid}.glb" if lod == 0 else f"{mid}_lod{lod}.glb",
                                     "triangles": len(ob.data.loop_triangles) or len(ob.data.polygons)}
        ob.data.calc_loop_triangles()
        info["lods"][f"lod{lod}"]["triangles"] = len(ob.data.loop_triangles)
    lo, hi = bounds(lods[0])
    info["size_m"] = [round(hi[i] - lo[i], 3) for i in range(3)]
    info["min_z_m"] = round(lo[2], 4)
    info["bounds_m"] = {"min": [round(v, 3) for v in lo], "max": [round(v, 3) for v in hi]}
    hulls = [hull_object(f"UCX_{mid}_{i:02d}", pts) for i, pts in enumerate(model.hulls)]
    info["hulls"] = [dict(name=h.name, **check_hull(h)) for h in hulls]
    info["hull_count"] = len(hulls)
    info["walkable"] = {k: {"centre_m": [round(v, 3) for v in w[:3]], "size_xy_m": [round(w[3], 2), round(w[4], 2)]}
                        for k, w in model.walk.items()}
    empties = []
    for name, at in list(model.anchors.items()) + [(f"walk_{k}", w[:3]) for k, w in model.walk.items()]:
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.1
        e.location = at
        bpy.context.scene.collection.objects.link(e)
        empties.append(e)
    info["anchors"] = {e.name: [round(v, 3) for v in e.location] for e in empties}
    export([lods[0]] + hulls + empties, out / f"{mid}.glb")
    for lod in (1, 2):
        export([lods[lod]], out / f"{mid}_lod{lod}.glb")
    t = info["lods"]["lod0"]["triangles"]
    info["pass"] = {"lod0_tris_le_3500": t <= MAX_TRIS, "hulls_le_5": len(hulls) <= MAX_HULLS and len(hulls) >= 1,
                    "hulls_convex": all(h["ok"] for h in info["hulls"]), "grounded": abs(lo[2]) < 0.005,
                    "lods_descend": info["lods"]["lod0"]["triangles"] > info["lods"]["lod1"]["triangles"]
                    > info["lods"]["lod2"]["triangles"]}
    info["pass"]["all"] = all(info["pass"].values())
    print(f"cover {mid}: LOD {info['lods']['lod0']['triangles']}/{info['lods']['lod1']['triangles']}/"
          f"{info['lods']['lod2']['triangles']} tris, {len(hulls)} hulls, size {info['size_m']}, "
          f"min z {info['min_z_m']}, pass {info['pass']['all']}", flush=True)
    return info


# ------------------------------------------------------------------ pictures

def studio():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    sc.eevee.taa_render_samples = 48
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.30, 0.31, 0.33, 1)
    bg.inputs["Strength"].default_value = 0.9
    sc.world = w
    # grey ground that fades into the backdrop
    me = bpy.data.meshes.new("floor")
    me.from_pydata([(-60, -60, -0.002), (60, -60, -0.002), (60, 60, -0.002), (-60, 60, -0.002)], [], [(0, 1, 2, 3)])
    mt = bpy.data.materials.new("floor")
    mt.use_nodes = True
    b = mt.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.09, 0.09, 0.095, 1)
    b.inputs["Roughness"].default_value = 0.95
    me.materials.append(mt)
    fl = bpy.data.objects.new("floor", me)
    sc.collection.objects.link(fl)

    def light(kind, loc, energy, size, aim):
        d = bpy.data.lights.new(kind, kind)
        d.energy = energy
        if kind == "AREA":
            d.size = size
        o = bpy.data.objects.new(kind, d)
        o.location = loc
        sc.collection.objects.link(o)
        o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return o

    light("SUN", (6, -8, 12), 3.2, 0, (0, 0, 0)).data.angle = math.radians(8)
    light("AREA", (-7, -6, 5), 1400, 6, (0, 0, 1))
    light("AREA", (7, 7, 4), 600, 8, (0, 0, 1))


def shoot(mid, path, size=(960, 720), yaw=38, pitch=19, hulls=False, parts=None):
    """parts: [(file stem, x offset)] to put several models in one picture (default: the model itself)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    studio()
    sc = bpy.context.scene
    before = set(bpy.data.objects)
    for stem, dx in parts or [(mid, 0.0)]:
        n0 = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(OUT / f"{stem}.glb"))
        for o in set(bpy.data.objects) - n0:
            if o.parent is None:
                o.location.x += dx
    got = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in got if o.type == "MESH" and not o.name.startswith("UCX_")]
    for o in got:
        if o.name.startswith("UCX_"):
            if hulls:
                o.display_type = "WIRE"
                o.show_wire = True
                m = bpy.data.materials.new("h")
                m.use_nodes = True
                m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1.0, 0.25, 0.1, 1)
                m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.35
                m.surface_render_method = "BLENDED"
                o.data.materials.clear()
                o.data.materials.append(m)
            else:
                o.hide_render = True
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    centre = (lo + hi) / 2
    cd = bpy.data.cameras.new("cam")
    cd.lens = 70
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = size
    from bpy_extras.object_utils import world_to_camera_view
    ya, pi = math.radians(yaw), math.radians(pitch)
    away = Vector((math.sin(ya) * math.cos(pi), -math.cos(ya) * math.cos(pi), math.sin(pi)))
    dist = 2.0
    it = 0
    for it in range(2000):
        cam.location = centre + away * dist
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        for _ in range(3):      # slide the picture with the lens shift until the model sits in the middle
            bpy.context.view_layer.update()
            uv = [world_to_camera_view(sc, cam, p) for p in pts]
            us, vs = [p.x for p in uv], [p.y for p in uv]
            cd.shift_x += (min(us) + max(us)) / 2 - 0.5
            cd.shift_y += ((min(vs) + max(vs)) / 2 - 0.5) * size[1] / size[0]
        bpy.context.view_layer.update()
        uv = [world_to_camera_view(sc, cam, p) for p in pts]
        us, vs = [p.x for p in uv], [p.y for p in uv]
        if max(us) - min(us) < 0.88 and max(vs) - min(vs) < 0.88:
            break
        dist *= 1.03
    print(f"camera {mid}: {it} steps, distance {dist:.1f} m", flush=True)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print(f"rendered {mid} -> {path}", flush=True)


# ------------------------------------------------------------------ sheet (plain Python)

def compose(tiles_dir, out_path, info_path):
    from PIL import Image, ImageDraw, ImageFont
    info = {e["id"]: e for e in json.loads(Path(info_path).read_text(encoding="utf-8"))}

    def font(sz):
        for p in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    cols, rows, pad, hdr, lbl = 3, 2, 12, 64, 54
    ims = [Image.open(Path(tiles_dir) / f"{mid}.png").convert("RGB") for mid, _ in SHEET]
    tw, th = ims[0].size
    W, H = cols * tw + (cols + 1) * pad, hdr + rows * (th + lbl) + (rows + 1) * pad
    cv = Image.new("RGB", (W, H), (16, 18, 22))
    d = ImageDraw.Draw(cv)
    d.text((pad, 10), "Make Alive · P030 Street & Outskirts Cover Wrecks (wave 1 · grey, UVs in metres, UCX_ hulls)", fill=(235, 238, 242), font=font(22))
    d.text((pad, 40), "Tops a player can stand on: hoods, roofs, lids, rims, barrier and wall crowns · LOD0 / LOD1 / LOD2 triangles, convex hulls", fill=(158, 166, 178), font=font(14))
    for i, ((mid, nice), im) in enumerate(zip(SHEET, ims)):
        r, c = divmod(i, cols)
        x, y = pad + c * (tw + pad), hdr + pad + r * (th + lbl + pad)
        cv.paste(im, (x, y))
        d.rectangle([x, y + th, x + tw, y + th + lbl], fill=(24, 28, 34))
        e = info["dumpster_closed" if mid == "dumpster_pair" else mid]
        t = e["lods"]
        sz = e["size_m"]
        d.text((x + 10, y + th + 6), nice, fill=(228, 232, 238), font=font(17))
        extra = ""
        if mid == "dumpster_pair" and "dumpster_open" in info:
            extra = f" (open {info['dumpster_open']['lods']['lod0']['triangles']})"
        d.text((x + 10, y + th + 30), f"{sz[0]:.2f} x {sz[1]:.2f} x {sz[2]:.2f} m · {t['lod0']['triangles']} / {t['lod1']['triangles']} / "
               f"{t['lod2']['triangles']} tris{extra} · {e['hull_count']} hulls", fill=(160, 170, 184), font=font(14))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    cv.save(out_path)
    print(f"SHEET written: {out_path}")


# ------------------------------------------------------------------ entry

def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    out = {"only": None, "out": str(OUT), "tiles": None, "hulls": None}
    for k, v in zip(a[::2], a[1::2]):
        if k == "--only":
            out["only"] = v.split(",")
        elif k in ("--out", "--tiles", "--hulls"):
            out[k[2:]] = v
    return out


def main():
    a = args()
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    info_path = out / "street_cover.json"
    info = {}
    if info_path.exists():
        info = {e["id"]: e for e in json.loads(info_path.read_text(encoding="utf-8"))}
    ids = [i for i in BUILDERS if not a["only"] or i in a["only"]]
    for mid in ids:
        t = time.time()
        info[mid] = build_one(mid, out)
        print(f"cover {mid} done in {time.time() - t:.1f}s", flush=True)
    ordered = [info[k] for k in BUILDERS if k in info]
    info_path.write_text(json.dumps(ordered, indent=1) + "\n", encoding="utf-8", newline="\n")
    if a["tiles"]:
        Path(a["tiles"]).mkdir(parents=True, exist_ok=True)
        for mid in ids:
            shoot(mid, Path(a["tiles"]) / f"{mid}.png")
        if "dumpster_closed" in ids and "dumpster_open" in ids:     # the lootable pair in one picture
            shoot("dumpster_pair", Path(a["tiles"]) / "dumpster_pair.png", parts=[("dumpster_closed", -1.25), ("dumpster_open", 1.25)])
        for mid in ids:     # LOD2 beside LOD0 for a look at what the far version keeps
            if mid in ("sedan_wreck", "container", "shipping_container", "sandbag_wall", "pickup_wreck"):
                shoot(mid + "_lod2", Path(a["tiles"]) / f"{mid}_lod2.png", size=(640, 480), parts=[(mid + "_lod2", 0.0)])
    if a["hulls"]:
        Path(a["hulls"]).mkdir(parents=True, exist_ok=True)
        for mid in ids:
            shoot(mid, Path(a["hulls"]) / f"{mid}.png", hulls=True)
        if "dumpster_closed" in ids and "dumpster_open" in ids:
            shoot("dumpster_pair", Path(a["hulls"]) / "dumpster_pair.png", hulls=True, parts=[("dumpster_closed", -1.25), ("dumpster_open", 1.25)])


if __name__ == "__main__":
    if bpy is None:
        if len(sys.argv) >= 4 and sys.argv[1] == "--sheet":
            compose(sys.argv[2], sys.argv[3], Path(OUT) / "street_cover.json")
        else:
            print(__doc__)
    else:
        main()
