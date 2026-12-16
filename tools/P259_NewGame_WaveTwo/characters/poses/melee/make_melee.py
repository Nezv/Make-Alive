"""S119 · the `melee` set: ten poses of a survivor holding a melee weapon, for the New Game screen. Blender only.

    blender -b --factory-startup --python tools/P259_NewGame_WaveTwo/characters/poses/melee/make_melee.py [-- --only id1,id2 --no-his --debug <dir>]
    (start it through tools/night/turn.py)

Poses are made on her (models/dice/her_rig.blend) with a small solver (two-bone IK for arms and legs, grips that close
round a weapon, spine/neck bends), recorded with common.record, then the same bone rotations are put on him
(models/dice_male/his_rig.blend), the weapon follows his hand with the same offset, and the grip misses on him are printed.
Characters' left is +X in the rig, front is -Y; P(left, forward, up) writes a point the way a person would say it.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402

ROOT = common.ROOT
PICS = ROOT / "work/gated/S119/melee"
JSON_OUT = HERE / "poses_melee.json"
DEG = math.pi / 180
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = ARGV[ARGV.index("--only") + 1].split(",") if "--only" in ARGV else None
NO_HIS = "--no-his" in ARGV
DEBUG = Path(ARGV[ARGV.index("--debug") + 1]) if "--debug" in ARGV else None
if "--json-out" in ARGV:   # a private test output, so runs of several agents do not overwrite each other
    JSON_OUT = ROOT / ARGV[ARGV.index("--json-out") + 1]
common.view.VIEWS["three_r"] = (-35.0, 8.0)   # the same three-quarter view from her right side

GA, GB = 0.056, 0.030    # wrist to the middle of a closed fist, her hand (m): along the fingers, towards the palm
FIST = {"index": (62, 82, 50), "middle": (68, 86, 50), "ring": (72, 86, 48), "pinky": (78, 86, 44)}
RELAX = {"index": (14, 22, 12), "middle": (22, 30, 14), "ring": (30, 36, 16), "pinky": (38, 40, 18)}
SPREAD = {"index": 4, "middle": 0, "ring": -3, "pinky": -8}   # degrees towards the thumb side when relaxed


def P(l, f, u):
    """A point as a person says it: left of the character, in front of the character, up."""
    return Vector((l, -f, u))


def rot(axis, deg):
    return Matrix.Rotation(deg * DEG, 3, Vector(axis).normalized())


def orth(v, a):
    """v with its part along a taken out, as a unit vector."""
    w = v - a * v.dot(a)
    return w.normalized() if w.length > 1e-6 else Vector((0, 0, 1)).cross(a).normalized()


# ---------------------------------------------------------------- weapons: grey proxies, butt at the origin, handle along +Z, working face +X
def _cyl(bm, z0, z1, r0, r1=None, x=0.0, y=0.0, seg=14):
    r1 = r0 if r1 is None else r1
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r0, radius2=r1, depth=z1 - z0,
                          matrix=Matrix.Translation((x, y, (z0 + z1) / 2)))


def _box(bm, c, s, ry=0.0, rx=0.0):
    M = Matrix.Translation(c) @ (Matrix.Rotation(ry * DEG, 4, 'Y') @ Matrix.Rotation(rx * DEG, 4, 'X')) @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=M)


def _bat(bm):
    _cyl(bm, 0.0, 0.02, 0.021, 0.016); _cyl(bm, 0.02, 0.30, 0.0125); _cyl(bm, 0.30, 0.62, 0.0125, 0.031)
    _cyl(bm, 0.62, 0.84, 0.031, 0.0335); _cyl(bm, 0.84, 0.86, 0.0335, 0.022)


def _crowbar(bm):
    _cyl(bm, 0.0, 0.71, 0.0125, seg=6)
    _box(bm, (0, 0, 0.02), (0.03, 0.012, 0.06))                   # flat chisel end
    for c, ry in (((0.0, 0, 0.72), 0), ((0.018, 0, 0.765), 35), ((0.05, 0, 0.79), 70)):   # the hook, curling towards +X
        _box(bm, c, (0.03, 0.02, 0.055), ry=ry)


def _flat(bm, verts):
    """The faces of a part just built get their own vertices, so that the pictures' smooth shading stays flat on them (a box must not look like a tube)."""
    bmesh.ops.split_edges(bm, edges=list({e for v in verts for e in v.link_edges}))


def _fbox(bm, c, s, ry=0.0, rx=0.0):
    M = Matrix.Translation(c) @ (Matrix.Rotation(ry * DEG, 4, 'Y') @ Matrix.Rotation(rx * DEG, 4, 'X')) @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
    _flat(bm, bmesh.ops.create_cube(bm, size=1.0, matrix=M)["verts"])


def _solid(bm, pts, faces):
    """A closed, flat-shaded solid: the points (x, y, z) and its faces as lists of indices."""
    vs = [bm.verts.new(p) for p in pts]
    bmesh.ops.recalc_face_normals(bm, faces=[bm.faces.new([vs[i] for i in f]) for f in faces])
    _flat(bm, vs)


def _slab(bm, pts, t):
    """A flat, flat-shaded piece: the outline `pts` (x, z) in the X-Z plane, t thick along Y."""
    n = len(pts)
    _solid(bm, [(x, -t / 2, z) for x, z in pts] + [(x, t / 2, z) for x, z in pts],
           [list(range(n)), list(range(2 * n - 1, n - 1, -1))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])


def _machete(bm):
    _cyl(bm, 0.0, 0.135, 0.0155, 0.0135, seg=10)                  # handle
    _cyl(bm, 0.0, 0.014, 0.0178, 0.0178, seg=10)                  # pommel
    # the blade, edge on +X: a straight spine, a belly widening to a clipped point
    _slab(bm, [(-0.022, 0.138), (0.022, 0.138), (0.027, 0.26), (0.040, 0.40), (0.046, 0.49), (0.034, 0.56), (0.004, 0.600), (-0.022, 0.588)], 0.003)
    _fbox(bm, (0, 0, 0.14), (0.018, 0.036, 0.010))                # small guard


def _axe(bm):
    _cyl(bm, 0.0, 0.90, 0.0185, 0.015, seg=10)                    # haft
    _cyl(bm, 0.0, 0.03, 0.0205, 0.0185, seg=10)                   # butt
    _fbox(bm, (0.0, 0, 0.84), (0.05, 0.042, 0.12))                # the eye the haft goes through
    b, e, hb, he = 0.025, 0.115, 0.060, 0.078                     # the blade: a wedge, edge on +X, flaring from the eye to the cutting edge
    _solid(bm, [(b, -0.021, 0.84 - hb), (b, 0.021, 0.84 - hb), (b, 0.021, 0.84 + hb), (b, -0.021, 0.84 + hb),
                (e, -0.0015, 0.84 - he), (e, 0.0015, 0.84 - he), (e, 0.0015, 0.84 + he), (e, -0.0015, 0.84 + he)],
           [(0, 1, 2, 3), (7, 6, 5, 4), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    _solid(bm, [(-0.025, -0.016, 0.815), (-0.025, 0.016, 0.815), (-0.025, 0.016, 0.865), (-0.025, -0.016, 0.865), (-0.115, 0.0, 0.84)],
           [(0, 1, 2, 3), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])   # the pick, on -X


def _plate(bm, pts, t):
    """A flat piece with the outline `pts` (x, z) in the X-Z plane, t thick along Y."""
    f = bm.faces.new([bm.verts.new((x, -t / 2, z)) for x, z in pts])
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, t, 0), verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))


def _knife(bm):
    _cyl(bm, 0.0, 0.12, 0.011, 0.011, seg=10)
    _box(bm, (0, 0, 0.125), (0.014, 0.03, 0.01))
    # a kitchen knife's blade (edge on +X, spine on -X, belly curving up to the point)
    _plate(bm, [(-0.016, 0.130), (0.024, 0.130), (0.025, 0.200), (0.021, 0.265), (0.010, 0.311), (-0.002, 0.335), (-0.012, 0.318), (-0.016, 0.280)], 0.0025)


def _pipe(bm):
    _cyl(bm, 0.0, 0.60, 0.0215, seg=16)


def _sledge(bm):
    _cyl(bm, 0.0, 0.90, 0.018, 0.016, seg=10)
    _box(bm, (0, 0, 0.885), (0.25, 0.085, 0.095))                 # head, striking faces on +-X
    _box(bm, (0, 0, 0.0), (0.036, 0.036, 0.02))


def _shovel(bm):
    # a T-grip digging shovel (S119 repair, agent C: the shaft 10 cm shorter, so the grip stands at hip height like the target's)
    _cyl(bm, 0.0, 0.72, 0.016, seg=10)
    _box(bm, (0, 0, 0.005), (0.032, 0.14, 0.032))                 # T grip
    _cyl(bm, 0.72, 0.80, 0.016, 0.026, seg=10)
    _box(bm, (0.014, 0, 0.93), (0.004, 0.215, 0.27))              # blade, face on +X
    _box(bm, (0.026, 0, 0.83), (0.035, 0.05, 0.03))


KAT_GRIP, KAT_GUARD, KAT_LEN, KAT_SORI = 0.27, 0.278, 0.985, 0.024   # the katana: grip length, guard top, whole length, the blade's curve (m)


def _katana_blade(bm):
    """The blade, edge on +X: a wedge (spine 6 mm thick, edge 1 mm), curving back towards the spine (sori), with an angled tip (kissaki)."""
    z0, z1, zk = KAT_GUARD + 0.03, KAT_LEN, KAT_LEN - 0.048          # from the collar to the tip; zk: where the tip's angled edge begins
    L = z1 - z0

    def c(z):                                                         # the blade's middle line bows to -X (the spine side) as it goes up
        u = (z - z0) / L
        return -KAT_SORI * u * u

    st = []
    n = 14
    for i in range(n + 1):
        z = z0 + (zk - z0) * i / n
        w = 0.031 - 0.007 * (z - z0) / (zk - z0)                      # 31 mm at the collar, 24 at the tip
        st.append((c(z) - w / 2, c(z) + w / 2, z))
    for f in (0.35, 0.65, 0.88):                                      # the tip: the edge sweeps up to meet the spine's point
        z = zk + (z1 - zk) * f
        w = 0.024 * (1 - f ** 1.6)
        st.append((c(z) - 0.012 * (1 - f) - 0.0005, c(z) - 0.012 * (1 - f) - 0.0005 + w, z))
    pts, faces = [], []
    for xs, xe, z in st:
        pts += [(xs, -0.003, z), (xe, -0.0005, z), (xe, 0.0005, z), (xs, 0.003, z)]
    tip = len(pts)
    pts.append((c(z1) - 0.013, 0.0, z1))
    faces.append((3, 2, 1, 0))
    for i in range(len(st) - 1):
        a, b = 4 * i, 4 * (i + 1)
        faces += [(a + k, a + (k + 1) % 4, b + (k + 1) % 4, b + k) for k in range(4)]
    a = 4 * (len(st) - 1)
    faces += [(a + k, a + (k + 1) % 4, tip) for k in range(4)]
    _solid(bm, pts, faces)


def _katana(bm):
    """A katana, about 1 m: an oval two-hand grip with a pommel cap, a small round guard, a collar and the curved blade."""
    me = bmesh.new()
    _cyl(me, 0.0, KAT_GRIP, 0.0150, 0.0135, seg=12)                  # the grip (tsuka), a little thinner towards the guard
    bmesh.ops.scale(me, vec=(1.0, 0.78, 1.0), verts=list(me.verts))   # oval: deep along the edge, flat on the sides
    _cyl(me, -0.012, 0.004, 0.0160, 0.0158, seg=12)                  # the pommel cap (kashira)
    _cyl(me, KAT_GRIP - 0.012, KAT_GRIP, 0.0148, 0.0148, seg=12)     # the collar at the guard (fuchi)
    bmesh.ops.scale(me, vec=(1.0, 0.85, 1.0), verts=list(me.verts))
    tmp = bpy.data.meshes.new("_kat_tmp")
    me.to_mesh(tmp)
    me.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)
    _cyl(bm, KAT_GRIP, KAT_GUARD, 0.039, 0.039, seg=24)              # the guard (tsuba), round, 78 mm
    _box(bm, (0.002, 0, KAT_GUARD + 0.016), (0.034, 0.010, 0.030))   # the blade collar (habaki)
    _katana_blade(bm)


def _tire_iron(bm):
    _cyl(bm, 0.0, 0.04, 0.0195, seg=12)                           # the socket end
    _cyl(bm, 0.04, 0.50, 0.0095, seg=8)
    _box(bm, (0.012, 0, 0.51), (0.035, 0.008, 0.05), ry=-20)      # flattened pry end


# her and his hips 2 cm above the pelvis joint, at rest (radius from the belt's middle every 15 degrees of atan2(y, x), the larger of
# the two bodies; 0 is her left, -90 her front): the belt is made to this, so it sits on both
HIP_R = {0: .171, 15: .167, 30: .158, 45: .154, 60: .147, 75: .135, 90: .122, 105: .135, 120: .147, 135: .154, 150: .158, 165: .167,
         180: .171, -165: .172, -150: .166, -135: .143, -120: .123, -105: .118, -90: .119, -75: .118, -60: .123, -45: .143,
         -30: .166, -15: .172}
BELT_GAP, BELT_H, BELT_T = 0.006, 0.038, 0.005
RING_ANG, RING_R, RING_DROP = -172, 0.021, 0.085   # the loop on her right hip, a little forward, on a tab like a hammer loop: 8.5 cm under the belt's middle


def _hip(a):
    k = int(round(a / 15.0)) * 15
    return HIP_R[180 if k == -180 else k]


def belt_ring():
    """The middle of the belt loop, in the belt's own frame (X her left, Y back, Z up, origin the belt's middle)."""
    a = RING_ANG * DEG
    r = _hip(RING_ANG) + BELT_GAP + BELT_T + 0.004 + RING_R
    return Vector((math.cos(a) * r, math.sin(a) * r, -RING_DROP))


def _belt(bm):
    """A plain belt round the hips and, on the right hip, a leather tab with a steel ring a tire iron hangs through."""
    n = 48
    rings = []
    for i in range(n):
        a = -180.0 + i * 360.0 / n
        a0, a1 = math.floor(a / 15) * 15, math.floor(a / 15) * 15 + 15
        t = (a - a0) / 15
        r = (1 - t) * _hip(a0) + t * _hip(a1) + BELT_GAP
        c, s = math.cos(a * DEG), math.sin(a * DEG)
        rings.append([bm.verts.new((c * rr, s * rr, z)) for rr, z in ((r, -BELT_H / 2), (r, BELT_H / 2),
                                                                     (r + BELT_T, BELT_H / 2), (r + BELT_T, -BELT_H / 2))])
    for i in range(n):
        u, v = rings[i], rings[(i + 1) % n]
        for k in range(4):
            bm.faces.new((u[k], v[k], v[(k + 1) % 4], u[(k + 1) % 4]))
    # the tab: from the belt's face down to the ring, 3 cm wide
    a = RING_ANG * DEG
    out = Vector((math.cos(a), math.sin(a), 0))
    side = Vector((0, 0, 1)).cross(out)
    r0 = _hip(RING_ANG) + BELT_GAP + BELT_T
    ring = belt_ring()
    top, bot = out * (r0 + 0.002) + Vector((0, 0, BELT_H / 2 - 0.004)), out * (r0 + 0.004) + Vector((0, 0, ring.z + 0.006))
    vs = [bm.verts.new(p) for p in (top - side * 0.016, top + side * 0.016, bot + side * 0.016, bot - side * 0.016,
                                    top - side * 0.016 + out * 0.004, top + side * 0.016 + out * 0.004,
                                    bot + side * 0.016 + out * 0.004, bot - side * 0.016 + out * 0.004)]
    for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        bm.faces.new([vs[j] for j in f])
    # the ring, flat, so the iron hangs down through it
    m, k = 16, 6
    tor = []
    for i in range(m):
        u = 2 * math.pi * i / m
        cu, su = math.cos(u), math.sin(u)
        tor.append([bm.verts.new(ring + Vector((cu * (RING_R + 0.0035 * math.cos(2 * math.pi * j / k)),
                                                su * (RING_R + 0.0035 * math.cos(2 * math.pi * j / k)),
                                                0.0035 * math.sin(2 * math.pi * j / k)))) for j in range(k)])
    for i in range(m):
        for j in range(k):
            bm.faces.new((tor[i][j], tor[(i + 1) % m][j], tor[(i + 1) % m][(j + 1) % k], tor[i][(j + 1) % k]))


WEAPONS = {
    # name: (builder, dims in metres for the real model that will replace the proxy, note)
    "baseball_bat": (_bat, {"length": 0.86, "handle_diameter": 0.025, "barrel_diameter": 0.067}, "wood, round"),
    "crowbar": (_crowbar, {"length": 0.76, "bar_width": 0.025, "hook_reach": 0.07}, "hook end at +Z, chisel end at the butt, hook curls to +X"),
    "machete": (_machete, {"length": 0.60, "blade_length": 0.45, "blade_width": 0.052, "blade_thickness": 0.003, "handle_length": 0.13}, "edge on +X"),
    "fire_axe": (_axe, {"length": 0.90, "head_width": 0.17, "head_height": 0.115, "handle_diameter": 0.034}, "edge on +X, pick on -X"),
    "kitchen_knife": (_knife, {"length": 0.335, "blade_length": 0.21, "blade_width": 0.04, "handle_length": 0.12}, "edge on +X"),
    "lead_pipe": (_pipe, {"length": 0.60, "diameter": 0.043}, "plain tube"),
    "sledgehammer": (_sledge, {"length": 0.93, "handle_length": 0.90, "head_size": [0.25, 0.085, 0.095]}, "striking faces on +-X"),
    "shovel": (_shovel, {"length": 1.07, "shaft_length": 0.72, "blade_width": 0.215, "blade_length": 0.28, "shaft_diameter": 0.032}, "T grip at the butt, blade face on +X"),
    "katana": (_katana, {"length": 0.997, "grip_length": 0.27, "blade_length": 0.70, "blade_width": 0.031, "curve_sori": 0.024, "guard_diameter": 0.078},
               "pommel at the butt, the grip to 0.27, round guard, curved blade, edge on +X"),
    "tire_iron": (_tire_iron, {"length": 0.52, "rod_diameter": 0.019, "socket_diameter": 0.039}, "socket at the butt, pry end at +Z"),
    "belt_loop": (_belt, {"belt_height": BELT_H, "belt_thickness": BELT_T, "ring_inner_diameter": 2 * RING_R - 0.007, "ring_drop": RING_DROP},
                  "belt round her hips (fits his too) with a tab and steel ring on the right hip; frame X her left, Y back, Z up"),
}


class Weapon:
    def __init__(self, kind):
        self.kind = kind
        build, self.dims, self.note = WEAPONS[kind]
        bm = bmesh.new()
        build(bm)
        me = bpy.data.meshes.new(kind)
        bm.to_mesh(me)
        bm.free()
        self.obj = bpy.data.objects.new(kind, me)
        bpy.context.scene.collection.objects.link(self.obj)
        common.view.color(self.obj, (0.2, 0.2, 0.22), 0.45)
        self.B, self.A, self.X = Vector(), Vector((0, 0, 1)), Vector((1, 0, 0))

    def place(self, B, A, front):
        """Butt at B, handle along A (butt to tip), the working face towards `front`."""
        self.B, self.A = Vector(B), Vector(A).normalized()
        self.X = orth(Vector(front), self.A)
        Y = self.A.cross(self.X)
        M = Matrix((self.X, Y, self.A)).transposed().to_4x4()
        M.translation = self.B
        self.obj.matrix_world = M

    def at(self, s):
        return self.B + self.A * s

    def held(self, rig, bone, grips):
        rel = rig.pb[bone].matrix.inverted() @ self.obj.matrix_world
        loc, q, _ = rel.decompose()
        return {"item": self.kind, "bone": bone, "loc": [round(v, 4) for v in loc], "rot": [round(v, 5) for v in q],
                "dims_m": self.dims, "proxy": "grey proxy: " + self.note, "grips": grips}


# ---------------------------------------------------------------- the rig and its solver
class Rig:
    def __init__(self, who):
        self.who = who
        self.arm, self.skin = common.open_rig(who)
        self.pb = self.arm.pose.bones
        self.skin.hide_viewport = True     # the solver updates the scene often: do not deform the skin each time
        self.R0 = {b.name: b.matrix.to_3x3().copy() for b in self.pb}
        self.H0 = {b.name: b.head.copy() for b in self.pb}
        kids = {}
        for s in "lr":
            kids.update({f"upperarm_{s}": f"lowerarm_{s}", f"lowerarm_{s}": f"hand_{s}", f"thigh_{s}": f"calf_{s}",
                         f"calf_{s}": f"foot_{s}", f"clavicle_{s}": f"upperarm_{s}", f"foot_{s}": f"ball_{s}"})
        self.A0 = {}
        for b, c in kids.items():
            self.A0[b] = (self.R0[b].inverted() @ (self.H0[c] - self.H0[b])).normalized()
        self.hs = (self.H0["middle_01_l"] - self.H0["hand_l"]).length / 0.0873   # hand size against hers
        self.log = []

    # -- basics
    def upd(self):
        bpy.context.view_layer.update()

    def reset(self):
        common.rest(self.arm)

    def world(self, n):
        return self.pb[n].matrix.to_3x3().copy()

    def setw(self, n, R, head=None):
        pb = self.pb[n]
        h = pb.head.copy() if head is None else head
        pb.matrix = Matrix.Translation(h) @ Matrix(R).to_4x4()
        self.upd()

    def turn_w(self, n, axis, deg):
        self.setw(n, rot(axis, deg) @ self.world(n))

    @staticmethod
    def frame_from(a_loc, s_loc, d, s_w):
        e1 = Vector(a_loc).normalized()
        e2 = orth(Vector(s_loc), e1)
        e3 = e1.cross(e2)
        f1 = Vector(d).normalized()
        f2 = orth(Vector(s_w), f1)
        f3 = f1.cross(f2)
        return Matrix((f1, f2, f3)).transposed() @ Matrix((e1, e2, e3))

    def lq(self, n, pitch=0.0, tilt=0.0, yaw=0.0):
        """Body-relative bend of a spine, neck or pelvis bone: forward lean, lean to her left, turn to her left (degrees)."""
        self.pb[n].rotation_quaternion = (Quaternion((1, 0, 0), yaw * DEG) @ Quaternion((0, 1, 0), tilt * DEG)
                                          @ Quaternion((0, 0, 1), -pitch * DEG))
        self.upd()

    # -- the body
    def pelvis(self, off, pitch=0.0, tilt=0.0, yaw=0.0):
        self.pb["pelvis"].location = self.R0["pelvis"].inverted() @ Vector(off)
        self.lq("pelvis", pitch, tilt, yaw)

    def spine(self, pitch=0.0, tilt=0.0, yaw=0.0):
        for n, w in (("spine_01", .12), ("spine_02", .18), ("spine_03", .25), ("spine_04", .25), ("spine_05", .20)):
            self.lq(n, pitch * w, tilt * w, yaw * w)

    def head(self, pitch=0.0, tilt=0.0, yaw=0.0):
        for n, w in (("neck_01", .2), ("neck_02", .3), ("head", .5)):
            self.lq(n, pitch * w, tilt * w, yaw * w)

    def clav(self, l_raise=0.0, r_raise=0.0, l_fwd=0.0, r_fwd=0.0):
        for s, up, fw in (("l", l_raise, l_fwd), ("r", r_raise, r_fwd)):
            self.pb[f"clavicle_{s}"].rotation_quaternion = Quaternion((0, 0, 1), -fw * DEG) @ Quaternion((0, 1, 0), -up * DEG)
        self.upd()

    # -- two-bone IK, the bend plane taken from the pole
    def ik2(self, a, b, c, target, pole):
        pa = self.pb[a].head.copy()
        L1 = (self.H0[b] - self.H0[a]).length
        L2 = (self.H0[c] - self.H0[b]).length
        v = Vector(target) - pa
        d = v.length
        u = v / d
        dd = max(min(d, (L1 + L2) * 0.995), abs(L1 - L2) * 1.05 + 0.01)
        A = math.acos(max(-1.0, min(1.0, (L1 * L1 + dd * dd - L2 * L2) / (2 * L1 * dd))))
        pv = Vector(pole) - u * Vector(pole).dot(u)
        pv = pv.normalized() if pv.length > 1e-4 else orth(Vector((0, 1, 0)), u)
        E = pa + (u * math.cos(A) + pv * math.sin(A)) * L1
        W = pa + u * dd
        d1, d2 = (E - pa).normalized(), (W - E).normalized()
        h = d2.cross(d1)
        h = h.normalized() if h.length > 1e-5 else u.cross(pv).normalized()
        self.setw(a, self.frame_from(self.A0[a], (0, 0, 1), d1, h))
        self.setw(b, self.frame_from(self.A0[b], (0, 0, 1), d2, h))
        miss = (self.pb[c].head - Vector(target)).length
        if miss > 0.004:
            self.log.append(f"   reach: {c} misses its target by {miss * 100:.1f} cm")
        return miss

    def foot(self, s, ankle, yaw=0.0, heel=0.0, pole=None):
        sg = 1 if s == "l" else -1
        a0, b0 = self.H0[f"foot_{s}"], self.H0[f"ball_{s}"]
        Ry = rot((0, 0, 1), yaw)
        lat = Ry @ Vector((1, 0, 0))
        Rf = rot(lat, heel) @ Ry
        flat = Vector((ankle[0], ankle[1], a0.z))
        if heel:
            ball = flat + Ry @ (b0 - a0)
            ball.z = b0.z
            tgt = ball + Rf @ (a0 - b0)
        else:
            tgt = flat
        self.ik2(f"thigh_{s}", f"calf_{s}", f"foot_{s}", tgt, pole or P(0.25 * sg, 1.0, 0.0))
        self.setw(f"foot_{s}", Rf @ self.R0[f"foot_{s}"])
        if heel:
            self.turn_w(f"ball_{s}", lat, -heel)

    # -- hands
    def arm_to(self, s, wrist, F, N, pole=None, k=0.55):
        sg = 1 if s == "l" else -1
        self.ik2(f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}", wrist, pole or P(0.7 * sg, -0.3, -0.6))
        F = Vector(F).normalized()
        N = orth(Vector(N), F)
        Rh = self.frame_from((1, 0, 0), (0, 1, 0), F * sg, N * sg)
        lo = f"lowerarm_{s}"
        Rl = self.world(lo)
        dax = Rl @ self.A0[lo]
        a, b = orth(Rl.col[1], dax), orth(Rh.col[2], dax)
        ang = math.atan2(dax.dot(a.cross(b)), a.dot(b))
        self.setw(lo, Matrix.Rotation(k * ang, 3, dax) @ Rl)
        self.setw(f"hand_{s}", Rh)

    def fingers(self, s, table, k=1.0, spread=1.0, thumb=(0, 0, 0), tadd=0.0):
        sg = 1 if s == "l" else -1
        h = self.world(f"hand_{s}")
        a = h.col[2].copy()          # the curl axis; turning about it by + takes the fingers towards the palm
        N = h.col[1] * sg
        for f, angs in table.items():
            self.turn_w(f"{f}_01_{s}", N, SPREAD[f] * spread * sg)
            for i, ang in enumerate(angs):
                self.turn_w(f"{f}_{i + 1:02d}_{s}", a, ang * k)
        if tadd:   # the thumb rests spread away from the hand: bring it in across the palm, then curl it
            self.turn_w(f"thumb_01_{s}", N, -sg * tadd)
        for i, ang in enumerate(thumb):
            self.turn_w(f"thumb_{i + 1:02d}_{s}", a, ang)

    def hang(self, s, wrist, F, palm, pole=None, curl=0.35, k=0.55):
        self.arm_to(s, Vector(wrist), F, palm, pole, k)
        self.fingers(s, RELAX, curl, 1.0, (8 * curl, 12 * curl, 10 * curl), tadd=18 * curl)

    def grip(self, s, w, along, tip="thumb", F=None, obl=22.0, pole=None, curl=1.0, k=0.55, tag=None):
        """Close the hand `s` round weapon `w` at `along` metres from its butt. tip: which side of the fist the weapon's tip is on."""
        sg = 1 if s == "l" else -1
        G, A = w.at(along), w.A
        if F is None:
            F = G - self.pb[f"upperarm_{s}"].head
        F = orth(Vector(F), A)
        sigma = 1 if (s == "r") == (tip == "thumb") else -1
        Zc = A * sigma
        N = Zc.cross(F)
        # the handle runs across the palm; a hand holds it a little obliquely: turn the hand about its palm normal to ease the wrist
        fa = (G - self.pb[f"upperarm_{s}"].head).normalized()
        best = max((F, rot(N, obl) @ F, rot(N, -obl) @ F), key=lambda v: v.dot(fa))
        F2 = best
        wrist = G - (F2 * GA + N * GB) * self.hs
        self.arm_to(s, wrist, F2, N, pole, k)
        self.fingers(s, FIST, curl * 0.85, 0.0, (18 * curl, 30 * curl, 30 * curl), tadd=42 * curl)
        return {"bone": f"hand_{s}", "s_m": round(along, 3), "tip": tip}

    def grip_centre(self, s):
        sg = 1 if s == "l" else -1
        R = self.world(f"hand_{s}")
        return self.pb[f"hand_{s}"].head + R @ (Vector((GA, GB, 0)) * (self.hs * sg))


def line_dist(p, B, A):
    return ((p - B).cross(A)).length


# ---------------------------------------------------------------- checks
def torso_clearance(r):
    """Smallest 'inside the torso' value of the elbows, wrists and hands (below 1 is inside an ellipse round the trunk)."""
    R = r.world("spine_03")
    lat, fwd = R.col[2], -R.col[1]
    c0, c1 = r.pb["spine_01"].head, r.pb["neck_01"].head
    k = r.hs
    worst = (9.0, "")
    for n in ("lowerarm_l", "lowerarm_r", "hand_l", "hand_r", "middle_01_l", "middle_01_r", "middle_03_l", "middle_03_r"):
        p = r.pb[n].head
        if not (c0.z - 0.05 < p.z < c1.z):
            continue
        t = (p.z - c0.z) / max(c1.z - c0.z, 0.01)
        c = c0 + (c1 - c0) * t
        d = p - c
        e = math.hypot(d.dot(lat) / (0.150 * k), d.dot(fwd) / (0.105 * k))
        if e < worst[0]:
            worst = (e, n)
    return worst


def feet_z(r):
    return min(r.pb[f"foot_{s}"].head.z - r.H0[f"foot_{s}"].z for s in "lr")


def facing(r):
    """How far the hips, the chest and the face are turned from the front camera (degrees, + to her left). Nez, 12-09: all poses face the
    front: hips and chest within about 10 degrees, the face looking at the viewer."""
    def yaw_lr(a, b):
        d = r.pb[a].head - r.pb[b].head
        return math.degrees(math.atan2(d.y, d.x))
    f = -r.world("head").col[1]                                       # the head bone's -Y is where the nose points (see shoot)
    return yaw_lr("thigh_l", "thigh_r"), yaw_lr("upperarm_l", "upperarm_r"), math.degrees(math.atan2(f.x, -f.y))


# ---------------------------------------------------------------- the ten poses (made on her)
REF = {
    "stand": "https://www.meshy.ai/pose-reference/standing",
    "stand2": "https://posemy.art/blog/drawing-standing-poses-guide/",
    "weapon": "https://posemy.art/blog/drawing-weapon-holding-poses-guide/",
    "weapon2": "https://posemy.art/weapon-pose-reference/",
    "hold": "https://wiki.facepunch.com/gmod/Hold_Types",
    "axe": "https://www.photo-reference-for-comic-artists.com/photos/showSet/id/5131/thumb/small/",
    "axe2": "https://kitsblox.com/product/greataxe-berserker-relaxed-axe-guard-r15-animation",
    "bat": "https://sabr.org/sabr-rucker-archive/musiast01_04/",
    "sword": "https://www.meshy.ai/pose-reference/sword",
}


def pose_bat(r):
    r.pelvis(P(0.035, 0, -0.015), 0, -4, -2)
    r.spine(-1, 3.5, -3)
    r.clav(l_raise=-1.5, r_raise=3.5)
    r.head(3, -3, 5)                                       # facing the front (Nez, 12-09)
    r.foot("l", (0.115, 0.0), 6)
    r.foot("r", (-0.19, 0.09), -20)
    w = Weapon("baseball_bat")
    G = P(-0.20, 0.16, 1.21)
    A = (P(-0.12, -0.03, 1.42) - G).normalized()          # through the top of the right shoulder
    s = 0.09
    w.place(G - A * s, A, P(1, 0, 0))
    g = r.grip("r", w, s, tip="thumb", pole=P(-0.6, -0.3, -0.8))
    r.hang("l", P(0.205, 0.05, 0.80), P(0.05, 0.35, -0.93), P(-1, 0, 0), P(1, -0.5, -0.3))
    return [w.held(r, "hand_r", [g])]


def pose_crowbar(r):
    r.pelvis(P(-0.035, 0, -0.015), 0, 4, 5)
    r.spine(2, -3.5, 4)
    r.clav(l_raise=1, r_raise=-1.5)
    r.head(5, 6, -9)                                       # facing the front (Nez, 12-09), the head cocked, listening
    r.foot("r", (-0.115, 0.0), -6)
    r.foot("l", (0.17, 0.10), 18, heel=12)
    w = Weapon("crowbar")
    A = P(0.0, 0.80, -0.60).normalized()
    s = 0.09
    w.place(P(-0.215, 0.08, 0.86) - A * s, A, P(0, -1, 0))
    g = r.grip("r", w, s, tip="thumb", pole=P(-0.5, -0.8, -0.2), obl=25)
    r.hang("l", P(0.215, 0.03, 0.80), P(0.0, 0.35, -0.93), P(-1, 0, 0.05), P(1, -0.4, -0.3), curl=0.25)
    return [w.held(r, "hand_r", [g])]


REF["pexels_14934136"] = "https://www.pexels.com/photo/shirtless-man-standing-in-rainforest-with-machete-14934136/"


def pose_machete(r):
    # S119 repair (agent A), after work/gated/S119/refs/melee/13_machete_hip/target.jpg: braced on the front leg, the weapon-side foot back and
    # out, shoulders square to the viewer, the machete hand at the hip with the forearm forward and the blade out to the side, the free arm hanging.
    # The knees give a little (the pelvis drops 3.5 cm), the chest leans forward over the hips, the upper arm hangs by the ribs and the forearm
    # comes forward, so the fist sits in front of the hip bone with the elbow bent near a right angle, as in the target.
    r.pelvis(P(0.03, 0, -0.035), 0, -5, -6)
    r.spine(7, 4, 7)
    r.clav(l_raise=-1.5, r_raise=-0.5, l_fwd=3, r_fwd=4)
    r.head(-3, -3, 0)                                      # facing the front (Nez, 12-09)
    r.foot("l", (0.13, -0.11), 8)
    r.foot("r", (-0.20, 0.10), -22)
    w = Weapon("machete")
    A = P(-0.90, 0.30, -0.22).normalized()                 # the blade out to her right, a little forward and down, its edge underneath
    s = 0.07
    G = P(-0.24, 0.25, 0.98)
    w.place(G - A * s, A, P(0, 0, -1))
    g = r.grip("r", w, s, tip="thumb", pole=P(-0.2, -0.5, -0.85), obl=15)
    r.hang("l", P(0.215, 0.04, 0.80), P(-0.05, 0.2, -0.97), P(-1, -0.1, 0.0), P(0.6, -0.6, -0.3), curl=0.45)
    return [w.held(r, "hand_r", [g])]


REF["pexels_29898851"] = "https://www.pexels.com/photo/rural-farmer-walking-in-field-with-axe-29898851/"


def pose_axe(r):
    # S119 repair (agent A), after work/gated/S119/refs/melee/14_axe_shoulder/target.jpg: stopped mid-stride, front foot ahead, the right fist at the
    # right shoulder, the haft across the back of the neck and the head hanging over the other shoulder, the free arm loose, a hard stare to the front.
    r.pelvis(P(0.03, 0, -0.012), 0, -3, -5)
    r.spine(0, 3, 6)
    r.clav(l_raise=-1, r_raise=4)
    r.head(4, -2, 0)
    r.foot("l", (0.115, -0.12), 6)
    r.foot("r", (-0.16, 0.12), -14, heel=8)
    w = Weapon("fire_axe")
    # The fist in front of the right shoulder at collar height, the forearm near upright and the upper arm hanging by the ribs (elbow down,
    # not out in front of the chest); the haft rests on the top of the right shoulder beside the neck, passes behind the nape at chin
    # height and the head rides behind the left shoulder at about nose height, clear of the head.
    A = P(0.83, -0.50, 0.27).normalized()
    s = 0.20                                               # the butt sticks out a hand's width past the fist, as in the target
    G = P(-0.28, 0.08, 1.385)
    w.place(G - A * s, A, P(0, 0, -1))                     # the blade hangs below the haft, its broad face to the front
    g = r.grip("r", w, s, tip="thumb", F=P(-0.1, -0.4, 0.9), pole=P(-0.3, 0.25, -1.0), obl=0)
    r.hang("l", P(0.215, 0.05, 0.86), P(-0.05, 0.25, -0.97), P(-1, 0.1, 0.0), P(0.6, -0.6, -0.3), curl=0.45)   # by the thigh, not over the groin
    return [w.held(r, "hand_r", [g])]


def _mouth(r, back=0.088, rise=0.012):
    """The middle of the lips on the stand-in head (head bone axes: X up, Y back, Z right): just under the nose, on the face."""
    M = r.world("head")
    return r.pb["head"].head + M.col[0] * rise - M.col[1] * back


def pose_knife(r):
    """15 knife_lips: slack and loose, the weight dumped on the left hip, the head dropped towards the knife hand, the blade stood up
    against the lips like a finger for 'shh'; the other arm hangs, wrist limp. Target: refs/melee/15_knife_lips (Chucky for the body, the
    lips picture for the knife)."""
    r.pelvis(P(0.07, 0.0, -0.025), 3, -7, 8)
    r.spine(8, 13, -11)
    r.clav(l_raise=-5, r_raise=4, l_fwd=3, r_fwd=5)
    r.head(12, -23, 4)                                     # facing the front (Nez, 12-09)
    r.foot("l", (0.115, 0.0), 4)
    r.foot("r", (-0.21, 0.04), -30, heel=10)
    w = Weapon("kitchen_knife")
    A = P(0.12, -0.45, 0.88).normalized()                  # up, the tip leaning in to the face, a little to her left
    T = _mouth(r) + P(-0.01, 0.0, 0.0)
    s = 0.06
    w.place(T - A * 0.34, A, P(1, 0, 0))                   # edge to her left, the flat of the blade to the front
    g = r.grip("r", w, s, tip="thumb", pole=P(-0.9, -0.2, -0.5), obl=20)
    r.hang("l", P(0.275, -0.01, 0.815), P(0.1, 0.7, -0.7), P(-1, 0, 0), P(0.5, -1.0, -0.3), curl=0.2)
    return [w.held(r, "hand_r", [g])]


REF.update({
    "chucky_commons": "https://commons.wikimedia.org/wiki/File:Female_Chucky_Cosplay_at_Comiccon_Brussels_2023_-_2.jpg",   # Miguel Discart, CC BY-SA 2.0
    "pexels_19315228": "https://www.pexels.com/photo/portrait-of-a-woman-in-a-costume-for-mexican-day-of-the-dead-19315228/",   # Wesley Souza, Pexels licence
    "pexels_10111580": "https://www.pexels.com/photo/a-man-in-black-hoodie-holding-a-knife-while-covering-his-eye-10111580/",   # Jayson Hinrichsen, Pexels licence
})


def pose_pipe(r):
    r.pelvis(P(0.0, 0.01, -0.020), 4, 0, 0)
    r.spine(7, 0, 0)
    r.clav(l_raise=-3, r_raise=-3, l_fwd=3, r_fwd=3)
    r.head(10, 0, 0)
    r.foot("l", (0.125, 0.0), 8)
    r.foot("r", (-0.125, 0.0), -8)
    w = Weapon("lead_pipe")
    A = P(1, 0, 0)
    w.place(P(-0.30, 0.20, 0.96), A, P(0, 0, 1))
    g1 = r.grip("r", w, 0.10, tip="thumb", pole=P(-0.8, -0.3, -0.5), obl=15)
    g2 = r.grip("l", w, 0.50, tip="pinky", pole=P(0.8, -0.3, -0.5), obl=15)
    return [w.held(r, "hand_r", [g1, g2])]


def pose_sledge(r):
    r.pelvis(P(0.0, 0.015, -0.015), 3, 0, 0)
    r.spine(14, 0, 0)
    r.clav(l_raise=-3, r_raise=-3, l_fwd=4, r_fwd=4)
    r.head(-4, 3, 0)
    r.foot("l", (0.12, 0.0), 10)
    r.foot("r", (-0.12, 0.0), -10)
    w = Weapon("sledgehammer")
    head = P(0.02, 0.50, 0.045)
    butt = P(0.02, 0.22, 0.88)
    A = (head - butt).normalized()
    w.place(butt, A, P(1, 0, 0))
    g1 = r.grip("r", w, 0.04, tip="pinky", pole=P(-0.8, -0.3, -0.5), obl=20)
    g2 = r.grip("l", w, 0.12, tip="pinky", pole=P(0.8, -0.3, -0.5), obl=20)
    return [w.held(r, "hand_r", [g1, g2])]


REF.update({
    "pexels_7299935": "https://www.pexels.com/photo/woman-in-white-long-sleeves-and-denim-shorts-leaning-on-shovel-7299935/",   # Anna Tarazevich, Pexels licence
    "pexels_40365036": "https://www.pexels.com/photo/elderly-man-in-winter-clothing-leaning-on-shovel-40365036/",   # Mesut Yalcin, Pexels licence
    "pexels_10584938": "https://www.pexels.com/photo/elderly-man-in-blue-shirt-holding-a-shovel-10584938/",   # Julio Hernandez, Pexels licence
})


class Bar:
    """A short straight bar (the shovel's T grip) for Rig.grip: at(s) walks along its axis A from its middle B."""
    def __init__(self, B, X):
        self.B, self.A = Vector(B), Vector(X).normalized()

    def at(self, s):
        return self.B + self.A * s


def pose_shovel(r):
    """18 shovel_lean (S119 repair, agent C), after refs/melee/18_shovel_lean/target.jpg: the shovel planted upright in front of her, both forearms laid
    on its T grip, the chest and the weight leaning on it; the weight on the shovel-side leg, the other leg stood wide, the shoulders tilted
    down to the shovel, the head turned away over the free shoulder."""
    r.pelvis(P(0.07, -0.01, -0.035), 6, 4, -6)
    r.spine(20, 8, -4)
    r.clav(l_raise=-3, r_raise=2, l_fwd=10, r_fwd=8)
    r.head(-6, -6, 11)                                     # facing the front (Nez, 12-09), not away over the shoulder
    r.foot("l", (0.15, -0.01), 8)
    r.foot("r", (-0.28, 0.03), -28)
    w = Weapon("shovel")
    Bc = P(0.15, 0.27, 1.065)                              # the top of the T grip at her belt, out in front of her left hip
    A = P(0.07, 0.07, -1.0).normalized()                   # planted out to her left-front, nearly upright
    w.place(Bc, A, P(0, 1, 0))
    bar = w.A.cross(w.X)                                   # the T grip's direction
    if bar.x < 0:
        bar = -bar                                         # towards her left
    gl = Bar(Bc, bar)
    g = r.grip("l", gl, 0.03, tip="pinky", F=P(0, 1, 0), pole=P(0.9, -0.2, -0.4), obl=15)   # the left hand grips the bar, palm down
    Gc = gl.at(0.03)                                       # the right hand lies on the back of the left, relaxed
    r.hang("r", Gc + P(-0.035, -0.045, 0.07), P(0.1, 1, -0.3), P(0, 0.3, -1), P(-1, -0.3, -0.2), curl=0.4)
    return [w.held(r, "hand_l", [g])]


REF.update({
    "pakutaso_K1_S4996": "https://www.pakutaso.com/en/20250400115post-43062.html",   # PAKUTASO free stock photo
    "pakutaso_PUBGIMGL8336": "https://www.pakutaso.com/en/20180401103post-15938.html",   # PAKUTASO free stock photo (the two-hand grip)
})


def pose_katana(r):
    """19 katana_low_guard (S119, task K), after refs/melee/19_katana_low_guard/target.jpg: square to what is coming, knees bent, the
    left foot a little ahead; the katana in both hands low in front of the right hip, right hand under the guard, left hand at the
    pommel, the blade reaching forward and out to her right with the tip rising to shoulder height, edge down; chin down, staring."""
    r.pelvis(P(0.0, 0.0, -0.06), 6, -1, 0)
    r.spine(10, 1, 0)
    r.clav(l_raise=-1, r_raise=-1, l_fwd=7, r_fwd=6)
    r.head(4, 0, 0)                                        # chin down, looking at the viewer from under the brows
    r.foot("l", (0.16, 0.12), 14)
    r.foot("r", (-0.17, -0.08), -18)
    w = Weapon("katana")
    A = P(-0.38, 0.55, 0.74).normalized()                  # forward, out to her right and up: the tip at face height, clear of it
    s1, s2 = 0.215, 0.065                                  # the right hand just under the guard, the left at the pommel
    Gr = P(-0.27, 0.42, 1.05)
    edge = A.cross(P(0, 1, 0))                             # the flat of the blade to the front, so its curve shows; the edge down
    w.place(Gr - A * s1, A, -edge if edge.z > 0 else edge)
    g1 = r.grip("r", w, s1, tip="thumb", pole=P(-0.6, -0.2, -0.8), obl=15)
    g2 = r.grip("l", w, s2, tip="thumb", pole=P(0.5, -0.2, -0.8), obl=15)
    return [w.held(r, "hand_r", [g1, g2])]


def _wear_belt(r):
    """Put the belt on the posed pelvis (it keeps its rest place against the pelvis bone); returns it and its ring's middle (world)."""
    b = Weapon("belt_loop")
    rest = Matrix.Translation(r.H0["pelvis"]) @ r.R0["pelvis"].to_4x4()
    C = r.H0["pelvis"] + Vector((0.0, -0.004, 0.02))
    b.obj.matrix_world = r.pb["pelvis"].matrix @ rest.inverted() @ Matrix.Translation(C)
    return b, b.obj.matrix_world @ belt_ring()


REF.update({
    "pexels_7714971": "https://www.pexels.com/photo/7714971/",     # officer with a baton hung through a belt ring; Pexels licence
    "pexels_7714979": "https://www.pexels.com/photo/7714979/",     # a hand resting on a holstered pistol at the belt; Pexels licence
    "pexels_12275025": "https://www.pexels.com/photo/12275025/",   # a hand on a sheathed knife at the belt; Pexels licence
})


def pose_tire_iron(r):
    """20 tireiron_belt (S119 repair, agent B), after refs/melee/20_tireiron_belt/target.jpg (left: the baton hung through a belt ring,
    right: the hand resting on the holstered gun): the tire iron hangs socket-up through a ring on the right hip, her hand closed on it
    under the socket, elbow back, as on a holstered weapon; the weight on that leg, the left foot forward, the head turned left to
    whatever is coming, not drawing it yet."""
    r.pelvis(P(-0.05, 0.0, -0.025), 3, 6, -8)
    r.spine(7, -10, 7)
    r.clav(l_raise=-2, r_raise=-3, l_fwd=4, r_fwd=-1)
    r.head(7, 4, -1)                                       # facing the front (Nez, 12-09)
    r.foot("r", (-0.10, 0.0), -12)
    r.foot("l", (0.17, 0.155), 18)
    belt, ring = _wear_belt(r)
    w = Weapon("tire_iron")
    A = P(0.03, -0.36, -0.93).normalized()                # tipped in the ring by her hand: the socket forward, the pry end back
    w.place(ring - A * 0.13, A, P(0, -1, 0))               # the ring 13 cm from the socket end, the pry end's bend to the back
    g = r.grip("r", w, 0.06, tip="pinky", F=P(0.1, 1, 0), pole=P(-0.3, -1, 0.1), obl=0)   # the forearm from behind, elbow back
    r.hang("l", P(0.215, 0.07, 0.83), P(0.05, 0.3, -0.95), P(-1, 0, 0), P(1, -0.5, -0.3), curl=0.55)
    return [w.held(r, "hand_r", [g]), belt.held(r, "pelvis", [])]


POSES = [
    # id, name, story, refs, cam, function
    ("bat_shoulder", "Bat on the shoulder", "Waiting, bored, the bat laid over one shoulder, the weight on one leg, the free hand loose.",
     ["stand", "bat", "weapon"], "three_r", pose_bat),
    ("crowbar_low", "Crowbar hanging", "Walks the corridor with the crowbar hanging by his side, listening to something to the left.",
     ["stand", "hold", "weapon"], "three_r", pose_crowbar),
    ("machete_hip", "Machete held at the hip", "Stands braced with the machete out at the hip, blade to the side, the free arm loose: ready, not swinging.",
     ["pexels_14934136"], "three_r", pose_machete),
    ("axe_shoulder", "Fire axe over the shoulder", "Stopped mid-stride with the axe over the shoulders, a fist at one shoulder and the haft behind the neck, staring: carrying it, not swinging it.",
     ["pexels_29898851"], "three_r", pose_axe),
    ("knife_lips", "Knife to the lips", "Slack and loose, the head dropped to one side and the weight on one hip, the blade stood up against the lips like a finger for 'shh', staring: not nervous, not right.",
     ["chucky_commons", "pexels_19315228", "pexels_10111580"], "three_r", pose_knife),
    ("pipe_low", "Pipe in two hands", "Carries the pipe across the hips with both hands, shoulders dropped, tired.",
     ["weapon", "hold"], "three", pose_pipe),
    ("sledge_rest", "Sledgehammer resting", "The sledgehammer head on the ground, both hands stacked on the end of the handle, leaning on it.",
     ["axe2", "stand2"], "three", pose_sledge),
    ("shovel_lean", "Leaning on a shovel", "The shovel planted upright in front of her, both forearms laid on its top, the chest and weight leaning on it, one leg stood wide, the head turned away: a long day.",
     ["pexels_7299935", "pexels_40365036", "pexels_10584938"], "three_r", pose_shovel),
    ("katana_low_guard", "Katana, low guard", "Squared up to what is coming, knees bent, the katana low in both hands, the blade reaching out and up towards it, chin down and staring: ready to cut.",
     ["pakutaso_K1_S4996", "pakutaso_PUBGIMGL8336"], "three", pose_katana),
    ("tireiron_belt", "Tire iron on the belt", "The tire iron hung through a ring on the belt, the hand closed on it like on a holstered gun, the weight on that leg, watching something to the left: not drawing it yet.",
     ["pexels_7714971", "pexels_7714979", "pexels_12275025"], "three_r", pose_tire_iron),
]


# ---------------------------------------------------------------- pictures
def shoot(r, extra, prefix, views, size=700, close=None):
    r.skin.hide_viewport = False
    arm, skin = r.arm, r.skin
    common.view.color(skin, (0.62, 0.6, 0.58), 0.8)
    common.place_head(arm)
    nose = bpy.data.objects.get("pose_nose")
    if nose is None:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=12, ring_count=8)
        nose = bpy.context.active_object
        nose.name = "pose_nose"
    Mh = (arm.matrix_world @ arm.pose.bones["head"].matrix).to_3x3()   # head bone axes: X up, Y back, Z right
    nose.matrix_world = (Matrix.Translation(bpy.data.objects["pose_head"].matrix_world.translation - Mh.col[1] * 0.105 - Mh.col[0] * 0.012)
                         @ Mh.to_4x4() @ Matrix.Diagonal((0.02, 0.03, 0.02, 1.0)))
    stand = [bpy.data.objects[n] for n in ("pose_head", "pose_neck", "pose_nose")]
    for o in stand:
        common.view.color(o, (0.62, 0.6, 0.58), 0.8)
    if close is not None:
        focus = (close, 0.4)
    else:
        top = max((arm.matrix_world @ arm.pose.bones["head"].tail).z + 0.23, 1.0)
        for o in extra:
            top = max(top, max((o.matrix_world @ Vector(c)).z for c in o.bound_box) + 0.04)
        focus = ((0, 0, top / 2), top * 1.12)
    out = common.view.shoot([skin] + stand + list(extra), prefix, views=views, size=size, focus=focus)
    r.skin.hide_viewport = True
    return out


def move(src, dst):
    src, dst = Path(src), Path(dst)
    if dst.exists():
        dst.unlink()
    src.replace(dst)


def apply_entry(r, entry):
    r.reset()
    for nm, d in entry["bones"].items():
        pb = r.pb.get(nm)
        if pb is None:
            continue
        pb.rotation_quaternion = Quaternion(d["rot"])
        if "loc" in d:
            pb.location = Vector(d["loc"])
    r.upd()


def main():
    PICS.mkdir(parents=True, exist_ok=True)
    todo = [p for p in POSES if ONLY is None or p[0] in ONLY]
    entries = {}
    if ONLY is not None and JSON_OUT.exists():
        entries = {e["id"]: e for e in json.loads(JSON_OUT.read_text())["poses"]}
    # ---- her
    her = Rig("her")
    for pid, name, story, refs, cam, fn in todo:
        her.reset()
        her.log = []
        held = fn(her)
        e = common.record(her.arm, pid, name, story, [REF[k] for k in refs], held)
        e["camera"] = cam
        ce, cn = torso_clearance(her)
        fh, fc, ff = facing(her)
        print(f"HER {pid}: feet z {feet_z(her) * 100:+.1f} cm, torso clearance {ce:.2f} ({cn}), facing hips {fh:+.0f} chest {fc:+.0f} face {ff:+.0f} deg")
        for ln in her.log:
            print(ln)
        for h in held:
            w = next(o for o in bpy.data.objects if o.name.startswith(h["item"]))
            for gi in h["grips"]:
                s = gi["bone"][-1]
                d = line_dist(her.grip_centre(s), w.matrix_world.translation, w.matrix_world.col[2].to_3d())
                print(f"   grip {gi['bone']} on {h['item']}: centre {d * 100:.1f} cm off the axis")
        entries[pid] = e
        shoot(her, [o for o in bpy.data.objects if any(o.name.startswith(h["item"]) for h in held)], str(PICS / f"{pid}_her"), (cam, "front"))
        move(PICS / f"{pid}_her_{cam}.png", PICS / f"{pid}_her.png")
        if DEBUG:
            DEBUG.mkdir(parents=True, exist_ok=True)
            for h in held:
                s = h["bone"][-1]
                shoot(her, [o for o in bpy.data.objects if o.name.startswith(h["item"])], str(DEBUG / f"{pid}_her_hand"), (cam,),
                      size=500, close=her.grip_centre(s))
        for o in [o for o in bpy.data.objects if o.name.startswith(tuple(WEAPONS))]:
            bpy.data.objects.remove(o)
    ordered = [entries[p[0]] for p in POSES if p[0] in entries]
    if NO_HIS:
        common.save(JSON_OUT, "melee", ordered)
        return
    # ---- him: the same bone rotations, the weapon follows his hand
    him = Rig("his")
    for pid, name, story, refs, cam, fn in todo:
        e = entries[pid]
        apply_entry(him, e)
        dz = feet_z(him)
        ce, cn = torso_clearance(him)
        print(f"HIS {pid}: feet z {dz * 100:+.1f} cm, torso clearance {ce:.2f} ({cn})")
        e["his"] = {"feet_dz_cm": round(dz * 100, 1), "torso_clearance": round(ce, 2), "grip_off_axis_cm": {}}
        objs = []
        for h in e["held"]:
            w = Weapon(h["item"])
            rel = Matrix.LocRotScale(Vector(h["loc"]), Quaternion(h["rot"]), Vector((1, 1, 1)))
            w.obj.matrix_world = him.pb[h["bone"]].matrix @ rel
            objs.append(w.obj)
            for gi in h["grips"]:
                s = gi["bone"][-1]
                d = line_dist(him.grip_centre(s), w.obj.matrix_world.translation, w.obj.matrix_world.col[2].to_3d())
                print(f"   grip {gi['bone']} on {h['item']}: centre {d * 100:.1f} cm off the axis")
                e["his"]["grip_off_axis_cm"][gi["bone"]] = round(d * 100, 1)
        shoot(him, objs, str(PICS / f"{pid}_his"), (cam, "front"))
        move(PICS / f"{pid}_his_{cam}.png", PICS / f"{pid}_his.png")
        if DEBUG:
            for h in e["held"]:
                for gi in h["grips"]:
                    shoot(him, objs, str(DEBUG / f"{pid}_his_{gi['bone']}"), (cam,), size=500, close=him.grip_centre(gi["bone"][-1]))
        for o in objs:
            bpy.data.objects.remove(o)
        him.log = []
    common.save(JSON_OUT, "melee", ordered)


if __name__ == "__main__":   # export_melee.py imports this file for its weapons, rig and solver
    main()
