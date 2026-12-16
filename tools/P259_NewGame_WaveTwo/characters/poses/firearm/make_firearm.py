"""S119 · the `firearm` set: ten poses of a survivor holding a firearm, for the New Game screen.

    python tools/night/turn.py -- <blender> -b --factory-startup --python tools/P259_NewGame_WaveTwo/characters/poses/firearm/make_firearm.py [-- her|his|both]

Builds the ten poses on her (models/dice/her_rig.blend) and on him (models/dice_male/his_rig.blend) with the same code: the
spine, head and feet are set by numbers, the hands are solved (two-bone IK) onto the gun's own anchors (grip, support, from
assets/guns/*.glb), the fingers curl round them. Writes poses_firearm.json (her rotations in `bones`, his in `bones_his`,
the gun placement against the hand in `held` / `held_his`) and the pictures in work/gated/S119/firearm/.

Axes (Blender world, the survivor faces -Y): left = +X, forward = -Y, up = +Z. Angles in degrees:
  yaw   + turns to the left        pitch + leans / nods / points down       roll + tilts to the left
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402
import view  # noqa: E402  (common put garments/ on the path)

ROOT = common.ROOT
OUT = ROOT / "work/gated/S119/firearm"
GUNS = ROOT / "assets/guns"
JSON = HERE / "poses_firearm.json"
D = math.radians
GUNGREY = (0.2, 0.21, 0.23)
STRAP = (0.12, 0.12, 0.13)


# ------------------------------------------------------------------ small maths
def rz(a): return Matrix.Rotation(D(a), 3, 'Z')
def rx(a): return Matrix.Rotation(D(a), 3, 'X')
def ry(a): return Matrix.Rotation(D(a), 3, 'Y')
def ypr(yaw, pitch, roll): return rz(yaw) @ rx(pitch) @ ry(roll)
def V(*a): return Vector(a)
def unit(v): return v.normalized()
def ortho(v, ref): return (v - ref * v.dot(ref)).normalized()
def swing(a, b): return a.normalized().rotation_difference(b.normalized()).to_matrix()


def cols(a, b, c):
    return Matrix((a, b, c)).transposed()


CHILD = {}
for _s in "lr":
    CHILD.update({f"upperarm_{_s}": f"lowerarm_{_s}", f"lowerarm_{_s}": f"hand_{_s}", f"hand_{_s}": f"middle_01_{_s}",
                  f"thigh_{_s}": f"calf_{_s}", f"calf_{_s}": f"foot_{_s}", f"foot_{_s}": f"ball_{_s}"})


# ------------------------------------------------------------------ the rig
class Rig:
    def __init__(self, who):
        self.who = who
        self.arm, self.skin = common.open_rig(who)
        self.P = self.arm.pose.bones
        bpy.context.view_layer.update()
        self.Rr = {pb.name: pb.matrix.to_3x3().copy() for pb in self.P}
        self.Hr = {pb.name: pb.head.copy() for pb in self.P}
        self.LA = {a: (self.Rr[a].inverted() @ (self.Hr[b] - self.Hr[a])).normalized() for a, b in CHILD.items()}
        self.sc = self.Hr["upperarm_r"].z / 1.352          # her = 1; his is taller
        self.hand, self.hs = {}, {}
        for s in "lr":
            f = unit(self.Hr[f"middle_01_{s}"] - self.Hr[f"hand_{s}"])
            t = ortho(self.Hr[f"index_01_{s}"] - self.Hr[f"pinky_01_{s}"], f)
            inward = V(-1 if s == "l" else 1, 0, 0)
            self.hs[s] = 1 if f.cross(t).dot(inward) > 0 else -1     # palm normal = hs * (f x t), facing the body at rest
            n = f.cross(t) * self.hs[s]
            inv = self.Rr[f"hand_{s}"].inverted()
            self.hand[s] = (inv @ f, inv @ t, inv @ n)
            print("HAND", who, s, "hs", self.hs[s], "rest palm normal", tuple(round(x, 2) for x in n))
        self._fingers()

    def _fingers(self):
        """Which local axis curls each finger bone towards the palm (and which brings the thumb across)."""
        axes = [V(0, 1, 0), V(0, -1, 0), V(0, 0, 1), V(0, 0, -1), V(1, 0, 0), V(-1, 0, 0)]
        self.flex, self.opp = {}, {}
        for s in "lr":
            lf, lt, ln = self.hand[s]
            Rh = self.Rr[f"hand_{s}"]
            nw, tw = Rh @ ln, Rh @ lt
            for fg in common.FINGERS:
                for j in (1, 2, 3):
                    nm = f"{fg}_{j:02d}_{s}"
                    pb = self.P[nm]
                    tail0 = pb.tail.copy()
                    res = []
                    for ax in axes:
                        pb.rotation_quaternion = Quaternion(ax, 0.4)
                        bpy.context.view_layer.update()
                        d = pb.tail - tail0
                        res.append((d.dot(nw), d.dot(-tw), ax))
                    pb.rotation_quaternion = (1, 0, 0, 0)
                    fl = max(res, key=lambda r: r[0])[2]
                    self.flex[nm] = fl
                    self.opp[nm] = max((r for r in res if abs(r[2].dot(fl)) < 0.5), key=lambda r: r[1])[2]
        bpy.context.view_layer.update()

    # ---- bones
    def set_mat(self, name, Rm):
        pb = self.P[name]
        pb.matrix = Matrix.Translation(pb.matrix.translation) @ Rm.to_4x4()
        bpy.context.view_layer.update()

    def turn(self, name, Rw):
        self.set_mat(name, Rw @ self.P[name].matrix.to_3x3())

    def pos(self, name):
        return self.P[name].head.copy()

    def off(self, l, f, u):
        """A displacement from the body's point of view (left, forward, up in metres, her size), scaled to this body."""
        return V(l, -f, u) * self.sc

    # ---- stance
    def stance(self, pelvis=(0, 0, -0.02), pel=(0, 0, 0), spine=(0, 0, 0), look=(0, 0, 0), shrug=(0, 0), feet=None,
               knee_out=0.15):
        sc = self.sc
        pb = self.P["pelvis"]
        pb.matrix = Matrix.Translation(self.Hr["pelvis"] + Vector(pelvis) * sc) @ (ypr(*pel) @ self.Rr["pelvis"]).to_4x4()
        bpy.context.view_layer.update()
        for nm, k in zip(("spine_01", "spine_02", "spine_03", "spine_04", "spine_05"), (0.18, 0.2, 0.22, 0.2, 0.2)):
            self.turn(nm, ypr(*[v * k for v in spine]))
        for nm, k in zip(("neck_01", "neck_02", "head"), (0.25, 0.3, 0.45)):
            self.turn(nm, ypr(*[v * k for v in look]))
        self.turn("clavicle_l", ry(-shrug[0]))
        self.turn("clavicle_r", ry(shrug[1]))
        feet = feet or {}
        self.miss = {}
        for s in "lr":
            dx, dy, yaw = feet.get(s, (0, 0, 0))
            ball0, foot0 = self.Hr[f"ball_{s}"], self.Hr[f"foot_{s}"]
            o = foot0 - ball0
            ankle = V(ball0.x + dx * sc, ball0.y + dy * sc, foot0.z) + rz(yaw) @ V(o.x, o.y, 0)
            pole = rz(yaw) @ V(knee_out if s == "l" else -knee_out, -1, 0)
            _, _, m = self.two_bone(f"thigh_{s}", f"calf_{s}", f"foot_{s}", ankle, pole, self.Rr[f"thigh_{s}"], self.Rr[f"calf_{s}"])
            self.miss["leg_" + s] = m
            self.set_mat(f"foot_{s}", rz(yaw) @ self.Rr[f"foot_{s}"])

    def two_bone(self, na, nb, nc, target, pole, fol_a, fol_b):
        A = self.P[na].head.copy()
        L1 = (self.Hr[nb] - self.Hr[na]).length
        L2 = (self.Hr[nc] - self.Hr[nb]).length
        d = target - A
        dist = d.length
        dn = d / dist
        reach = min(dist, (L1 + L2) * 0.997)
        x = (reach ** 2 + L1 ** 2 - L2 ** 2) / (2 * reach)
        h = math.sqrt(max(L1 * L1 - x * x, 0.0))
        po = ortho(pole, dn)
        E = A + dn * x + po * h
        C = A + dn * reach
        self.set_mat(na, swing(fol_a @ self.LA[na], E - A) @ fol_a)
        self.set_mat(nb, swing(fol_b @ self.LA[nb], C - E) @ fol_b)
        return E, C, dist - reach

    # ---- hands
    def hand_to(self, s, f, n, wrist, pole, blend=0.4):
        """Hand with its fingers along f, palm facing n, wrist joint at `wrist`; the arm solved to it."""
        f = unit(f)
        n = ortho(n, f)
        t = n.cross(f) if self.hs[s] > 0 else f.cross(n)
        W = cols(f, t, n)
        lf, lt, ln = self.hand[s]
        Rh = W @ cols(lf, lt, ln).transposed()
        ua, lo, hd = f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}"
        fol_b = Rh @ (self.Rr[hd].inverted() @ self.Rr[lo])
        qa = self.Rr[ua].to_quaternion()
        qb = (fol_b @ (self.Rr[lo].inverted() @ self.Rr[ua])).to_quaternion()
        if qa.dot(qb) < 0:
            qb.negate()
        fol_a = qa.slerp(qb, blend).to_matrix()
        _, C, miss = self.two_bone(ua, lo, hd, wrist, pole, fol_a, fol_b)
        self.set_mat(hd, Rh)
        self.miss["arm_" + s] = miss
        return miss

    def curl(self, s, spec):
        """spec: index/middle/ring/pinky -> (a, b, c) in 0..1 of a fist; thumb -> (flex1, oppose1, flex2, flex3)."""
        mx = (1.5, 1.8, 1.2)
        for fg in ("index", "middle", "ring", "pinky"):
            a = spec.get(fg, (0.2, 0.2, 0.15))
            for j in (1, 2, 3):
                nm = f"{fg}_{j:02d}_{s}"
                self.P[nm].rotation_quaternion = Quaternion(self.flex[nm], a[j - 1] * mx[j - 1])
        f1, o1, f2, f3 = spec.get("thumb", (0.1, 0.1, 0.1, 0.1))
        n1, n2, n3 = (f"thumb_{j:02d}_{s}" for j in (1, 2, 3))
        self.P[n1].rotation_quaternion = Quaternion(self.flex[n1], f1 * 0.7) @ Quaternion(self.opp[n1], o1 * 0.8)
        self.P[n2].rotation_quaternion = Quaternion(self.flex[n2], f2 * 0.9)
        self.P[n3].rotation_quaternion = Quaternion(self.flex[n3], f3 * 0.9)
        bpy.context.view_layer.update()


# finger presets (fractions of a fist)
FIST = {"index": (.9, 1, .8), "middle": (.95, 1, .85), "ring": (1, 1, .85), "pinky": (1, 1, .85), "thumb": (.5, .7, .5, .4)}
WRAP = {"index": (.7, .8, .6), "middle": (.8, .9, .7), "ring": (.85, .95, .75), "pinky": (.9, .95, .75), "thumb": (.3, .4, .3, .25)}
PISTOL_R = {"index": (.12, .08, .05), "middle": (.8, .95, .75), "ring": (.85, .95, .75), "pinky": (.9, .95, .75),
            "thumb": (.15, .15, .1, .05)}
PISTOL_L = {"index": (.8, .9, .7), "middle": (.85, .95, .75), "ring": (.9, 1, .8), "pinky": (.95, 1, .8), "thumb": (.1, .2, .1, .05)}
CUP = {"index": (.55, .7, .5), "middle": (.6, .75, .55), "ring": (.65, .8, .55), "pinky": (.7, .8, .55), "thumb": (.25, .45, .25, .2)}
LOOSE = {"index": (.25, .3, .2), "middle": (.3, .35, .25), "ring": (.38, .42, .3), "pinky": (.45, .5, .35), "thumb": (.12, .12, .1, .1)}
HOOK = {"index": (.85, .9, .6), "middle": (.9, .95, .65), "ring": (.95, 1, .7), "pinky": (1, 1, .7), "thumb": (.1, .1, .1, .1)}


# ------------------------------------------------------------------ guns
class Gun:
    def __init__(self, name):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(GUNS / f"{name}.glb"))
        new = [o for o in bpy.data.objects if o not in before]
        self.name = name
        self.anchor = {o.name.split(".")[0]: o.matrix_world.translation.copy() for o in new if o.type == 'EMPTY'}
        self.root = bpy.data.objects.new("gun_" + name, None)
        bpy.context.scene.collection.objects.link(self.root)
        for o in new:
            o.parent = self.root
        self.meshes = [o for o in new if o.type == 'MESH']
        for m in self.meshes:
            view.color(m, GUNGREY, 0.45)
        self.objs = new + [self.root]
        self.extra = []
        self.Rg = Matrix.Identity(3)

    def place(self, local, world, F, U):
        """Put the gun so that its local point `local` is at `world` and it points along F with its top towards U."""
        F = unit(F)
        U = ortho(U, F)
        Rt = F.cross(U)
        self.Rg = cols(Rt, F, U)
        self.F, self.U, self.Rt = F, U, Rt
        self.root.matrix_world = Matrix.Translation(world - self.Rg @ local) @ self.Rg.to_4x4()
        bpy.context.view_layer.update()

    def w(self, local):
        return self.root.matrix_world @ local

    def lowest(self):
        return min((self.root.matrix_world @ Vector(c)).z for m in self.meshes for c in m.bound_box)

    def cleanup(self):
        for o in self.objs + self.extra:
            me = o.data if o.type == 'MESH' else None
            bpy.data.objects.remove(o, do_unlink=True)
            if me is not None and me.users == 0:
                bpy.data.meshes.remove(me)


def fu(yaw, pitch, roll=0.0):
    """Gun direction (F) and top (U) from yaw/pitch (pitch + points down), rolled about F."""
    M = rz(yaw) @ rx(pitch)
    F, U = M @ V(0, -1, 0), M @ V(0, 0, 1)
    return F, Matrix.Rotation(D(roll), 3, F) @ U


def strap(points, width=0.032, thick=0.005):
    """A flat grey strap along a polyline: one box per segment, joined (a stand-in sling)."""
    objs = []
    for a, b in zip(points[:-1], points[1:]):
        d = b - a
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        o = bpy.context.active_object
        up = V(0, 0, 1) if abs(unit(d).z) < 0.9 else V(1, 0, 0)
        x = unit(d.cross(up))
        y = unit(x.cross(d))
        o.matrix_world = Matrix.Translation((a + b) / 2) @ cols(x, y, unit(d)).to_4x4() @ Matrix.Diagonal((width, thick, d.length, 1.0))
        objs.append(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = "sling"
    view.color(o, STRAP, 0.9)
    return o


# ------------------------------------------------------------------ the holds
POLE_R, POLE_L = V(-0.45, 0.45, -1), V(0.45, 0.45, -1)


def hold_right(R, g, anchor="grip", local=None, pole=POLE_R, palm=0.03, back=0.06, n=None, f=None, curl=PISTOL_R):
    """Right hand round the gun's grip: palm to the back strap and the right panel, thumb up the left side."""
    H = g.w(local if local is not None else g.anchor[anchor])
    n = unit(n) if n is not None else unit(-g.Rt * 0.85 + g.F * 0.45)
    f = ortho(f if f is not None else g.F * 0.8 - g.U * 0.5, n)
    R.hand_to("r", f, n, H - n * palm - f * back, pole)
    R.curl("r", curl)


def hold_left_pistol(R, g, pole=POLE_L, palm=0.03, back=0.055, curl=PISTOL_L):
    """Support hand on a pistol: palm on the left panel, fingers over the right hand's."""
    H = g.w(g.anchor["support"])
    n = unit(g.Rt)
    f = ortho(g.F * 0.8 - g.U * 0.5, n)
    R.hand_to("l", f, n, H - n * palm - f * back, pole)
    R.curl("l", curl)


def hold_left_under(R, g, along=0.0, pole=POLE_L, palm=0.034, back=0.055, curl=CUP):
    """Support hand cupped under the handguard / forend (a point `along` m further forward than the anchor)."""
    H = g.w(g.anchor["support"]) + g.F * along
    n = unit(g.U * 0.85 + g.Rt * 0.3)
    f = ortho(g.Rt * 0.7 + g.F * 0.3 + g.U * 0.1, n)
    R.hand_to("l", f, n, H - n * palm - f * back, pole)
    R.curl("l", curl)


def result(R, g, held_notes=None):
    """`held` for the entry: the gun's own origin against the right hand bone."""
    hb = R.P["hand_r"]
    Mh = (R.arm.matrix_world @ hb.matrix).inverted() @ g.root.matrix_world
    d = {"item": g.name, "file": f"assets/guns/{g.name}.glb", "bone": "hand_r",
         "loc": [round(v, 4) for v in Mh.translation], "rot": [round(v, 5) for v in Mh.to_quaternion()],
         "frame": "glb as imported in Blender (X right of the gun, Y barrel, Z up); loc/rot place the glb origin in hand_r's own axes",
         "anchors": {k: [round(v, 4) for v in g.anchor[k]] for k in ("grip", "support", "muzzle") if k in g.anchor}}
    if held_notes:
        d.update(held_notes)
    return d


# ------------------------------------------------------------------ the ten poses
# Each takes the Rig (already at rest), poses it and returns (the gun, extra objects, `held` entries).

def p01(R):
    R.stance(pelvis=(0, 0, -0.025), pel=(-8, 2, 0), spine=(12, 6, 0), look=(4, -10, 0), shrug=(1, 1),
             feet={"l": (-0.01, -0.10, 8), "r": (0.0, 0.07, -16)})
    g = Gun("p19")
    F, U = fu(3, 40)
    g.place(g.anchor["grip"], R.pos("upperarm_r") + R.off(0.085, 0.405, -0.335), F, U)
    hold_right(R, g)
    hold_left_pistol(R, g)
    return g, [], [result(R, g, {"note": "both hands, arms nearly straight, muzzle 40 deg down, finger off the trigger"})]


def p02(R):
    R.stance(pelvis=(0.045, 0, -0.03), pel=(6, 0, -6), spine=(-6, 9, 5), look=(-14, 12, 8), shrug=(0, -5),
             feet={"l": (0.0, -0.02, 6), "r": (-0.06, 0.05, -22)})
    g = Gun("p19")
    F, U = fu(8, 68)
    g.place(g.anchor["grip"], R.pos("upperarm_r") + R.off(-0.01, 0.06, -0.50), F, U)
    hold_right(R, g, pole=V(-0.6, 0.5, -1))
    R.hand_to("l", V(-0.15, -0.55, -0.8), V(-1, 0, 0.05), R.pos("thigh_l") + R.off(0.12, -0.02, 0.17), V(1, 0.6, -0.2))
    R.curl("l", LOOSE)
    return g, [], [result(R, g, {"note": "pistol hangs from one hand by the thigh, left hand on the hip"})]


def p03(R):
    R.stance(pelvis=(-0.035, 0, -0.02), pel=(-5, 0, 5), spine=(5, 6, -3), look=(-26, 6, -5), shrug=(0, 2),
             feet={"l": (0.03, -0.10, 14), "r": (0.0, 0.02, -8)})
    g = Gun("ak47")
    F, U = unit(V(0.18, -0.16, -0.97)), unit(V(-0.3, -0.95, -0.1))
    g.place(g.anchor["grip"], R.pos("upperarm_r") + R.off(0.20, 0.17, -0.40), F, U)
    hold_right(R, g, pole=V(-0.6, 0.5, -1), curl=WRAP)
    # left hand loosely hooked in the sling at the chest
    R.hand_to("l", V(-0.55, -0.7, -0.35), V(-0.1, 0.1, 0.95), R.pos("upperarm_l") + R.off(-0.02, 0.18, -0.25), V(0.7, 0.4, -1))
    R.curl("l", HOOK)
    c = R.pos("neck_01")
    sc = R.sc
    front = g.w(g.anchor["support"] + (g.anchor["muzzle"] - g.anchor["support"]) * 0.35)
    rear = g.w(g.anchor["grip"] + (g.anchor["grip"] - g.anchor["muzzle"]).normalized() * 0.24 + V(0, 0, 0.02))
    pts = [front, c + V(0.07, -0.05, -0.06) * sc, c + V(0.075, 0.0, 0.0) * sc, c + V(0, 0.075, -0.01) * sc, c + V(-0.075, 0.0, 0.0) * sc,
           c + V(-0.07, -0.04, -0.06) * sc, rear]
    s = strap(pts)
    g.extra.append(s)
    return g, [s], [result(R, g, {"note": "two-point sling round the neck (strap is a preview stand-in), right hand on the grip, left hand hooked in the strap"})]


def p04(R):
    R.stance(pelvis=(0.04, 0, -0.02), pel=(4, 0, 5), spine=(-4, 2, -7), look=(-8, 3, -12), shrug=(0, 6),
             feet={"l": (-0.01, -0.02, 6), "r": (-0.03, 0.09, -20)})
    g = Gun("dragunov")
    F, U = unit(V(0.03, 0.8, 0.28)), V(0, 0, 1)
    g.place(g.anchor["grip"], R.pos("upperarm_r") + R.off(0.02, 0.215, -0.045), F, U)
    hold_right(R, g, pole=V(-0.5, 0.55, -1), curl=WRAP)
    R.hand_to("l", V(0.0, -0.2, -1), V(-1, 0, 0), R.pos("upperarm_l") + R.off(0.07, 0.0, -0.46), V(0.4, 0.6, -0.5))
    R.curl("l", LOOSE)
    return g, [], [result(R, g, {"note": "rifle resting on the right shoulder, barrel up and behind, right hand on the grip, left arm hanging"})]


def p05(R):
    R.stance(pelvis=(0, 0, -0.035), pel=(2, 0, 0), spine=(-4, 7, 0), look=(8, -8, 0), shrug=(1, 1), knee_out=0.2,
             feet={"l": (0.02, -0.04, 10), "r": (0.0, 0.0, -10)})
    g = Gun("spas12")
    F, U = unit(V(0.5, -0.12, 0.86)), unit(V(-0.2, -1, 0.1))
    g.place(g.anchor["grip"], R.pos("upperarm_r") + R.off(0.14, 0.17, -0.30), F, U)
    hold_right(R, g, curl=WRAP)
    hold_left_under(R, g, 0.0)
    return g, [], [result(R, g, {"note": "port arms: shotgun diagonally across the chest, muzzle up and to the left"})]


def p06(R):
    R.stance(pelvis=(-0.02, 0, -0.04), pel=(-14, 4, 0), spine=(24, 5, 0), look=(-6, -2, 0), shrug=(2, 4), knee_out=0.1,
             feet={"l": (0.0, -0.14, 6), "r": (0.02, 0.09, -28)})
    g = Gun("type95")
    F, U = fu(6, -26)
    g.place(g.anchor["grip"], R.pos("upperarm_r") + R.off(0.11, 0.25, -0.21), F, U)
    hold_right(R, g, curl=WRAP)
    hold_left_under(R, g, 0.0)
    return g, [], [result(R, g, {"note": "high ready, rifle at the chest, muzzle 26 deg up, not shouldered; head turned to scan"})]


def p07(R):
    R.stance(pelvis=(-0.03, 0, -0.05), pel=(0, 6, 3), spine=(-8, 14, 0), look=(-18, 12, 6), shrug=(7, 8), knee_out=0.1,
             feet={"l": (-0.02, -0.04, 12), "r": (0.0, 0.03, -12)})
    g = Gun("p90")
    F, U = fu(-4, 66)
    g.place(g.anchor["grip"], R.pos("upperarm_r") + R.off(0.15, 0.13, -0.24), F, U)
    hold_right(R, g, curl=WRAP)
    hold_left_under(R, g, 0.0)
    return g, [], [result(R, g, {"note": "sul-ish: muzzle low and tucked, shoulders hunched, head down"})]


def p08(R):
    R.stance(pelvis=(-0.045, 0, -0.025), pel=(-4, 0, -6), spine=(5, -4, 4), look=(24, -22, 10), shrug=(-4, 0), knee_out=0.2,
             feet={"l": (0.04, -0.07, 18), "r": (-0.02, 0.0, -10)})
    g = Gun("usas12")
    F, U = fu(0, 56)
    g.place(g.anchor["grip"], R.pos("upperarm_r") + R.off(-0.04, 0.05, -0.47), F, U)
    hold_right(R, g, pole=V(-0.6, 0.5, -1), curl=WRAP)
    R.hand_to("l", V(0.05, -0.15, -1), V(-1, 0.1, 0.1), R.pos("upperarm_l") + R.off(0.075, 0.02, -0.46), V(0.5, 0.6, -0.4))
    R.curl("l", LOOSE)
    return g, [], [result(R, g, {"note": "trail carry: shotgun in one hand at the side, muzzle down and forward; head back, looking up"})]


def p09(R):
    R.stance(pelvis=(0.04, 0, -0.025), pel=(4, 0, 8), spine=(-5, 4, -8), look=(-16, 6, -14), shrug=(0, -3), knee_out=0.15,
             feet={"l": (-0.01, -0.01, 4), "r": (-0.04, 0.02, -26)})
    g = Gun("t5000")
    F, U = unit(V(0.06, -0.04, 1)), V(0, -1, 0)
    hand = R.pos("upperarm_r") + R.off(-0.02, 0.3, -0.40)
    loc = g.anchor["grip"] + (g.anchor["muzzle"] - g.anchor["grip"]) * 0.82
    g.place(loc, hand, F, U)
    dz = g.lowest() - 0.0
    g.place(loc, hand + V(0, 0, -dz), F, U)       # the butt rests on the floor, the hand slides to where the barrel is
    H = g.w(loc)
    R.hand_to("r", V(0.1, -0.9, -0.3), V(1, 0, 0.1), H - V(1, 0, 0.1).normalized() * 0.035 - V(0.1, -0.9, -0.3).normalized() * 0.05, V(-0.4, 0.6, -1))
    R.curl("r", WRAP)
    R.hand_to("l", V(-0.15, -0.5, -0.8), V(-1, 0.1, 0.05), R.pos("thigh_l") + R.off(0.12, -0.02, 0.17), V(1, 0.6, -0.2))
    R.curl("l", LOOSE)
    g.hold_local = loc
    return g, [], [result(R, g, {"note": "leaning on the rifle: butt on the floor by the right foot, right hand round the barrel, left hand on the hip; the hand holds the barrel at the glb-local point hold_local",
                                 "hold_local": [round(v, 4) for v in loc]})]


def p10(R):
    R.stance(pelvis=(0.0, 0.0, -0.10), pel=(8, 6, 0), spine=(-14, 14, 0), look=(-34, 2, 4), shrug=(3, 5), knee_out=0.25,
             feet={"l": (0.04, -0.12, 12), "r": (-0.04, 0.10, -30)})
    g = Gun("asval")
    F, U = fu(14, -38)
    g.place(g.anchor["grip"], R.pos("upperarm_r") + R.off(0.13, 0.15, -0.20), F, U)
    hold_right(R, g, curl=WRAP)
    hold_left_under(R, g, 0.0)
    return g, [], [result(R, g, {"note": "tight to the chest, muzzle up, knees bent (about 10 cm lower, a half-crouch, feet flat), head turned right to listen"})]


POSES = [
    ("pistol_low_ready", "Pistol, low ready", p01,
     "A woman or man who has been shot at before: both hands, arms nearly straight, muzzle on the ground ahead, eyes up.",
     ["https://www.americanrifleman.org/articles/the-low-ready-position", "https://www.guns.com/news/review/training-three-ready-positions-every-concealed-carrier-should-know",
      "https://gunmagwarehouse.com/blog/gunmag-school-ready-positions/"]),
    ("pistol_hip_hang", "Pistol hanging, hand on hip", p02,
     "Worn out, weight on one leg, the pistol forgotten at the thigh, the other hand on the hip, looking at the ground.",
     ["https://ccwsafe.com/resources/useful-handgun-ready-positions-for-concealed-carriers/", "https://www.americanrifleman.org/articles/the-low-ready-position"]),
    ("rifle_sling_patrol", "Rifle slung, patrol carry", p03,
     "On watch for hours: rifle on a sling across the front, one hand on the grip, the other hooked in the strap, glancing to the side.",
     ["https://www.thefirearmblog.com/blog/2020/03/05/rifle-positions-front-and-rear-sling/", "https://cdn-fastly.thefirearmblog.com/blog/2020/05/20/rifle-sling-positions-ready-positions/",
      "https://www.luckygunner.com/lounge/how-to-use-a-rifle-sling/"]),
    ("rifle_on_shoulder", "Rifle on the shoulder", p04,
     "A hunter's habit: rifle over the shoulder by the grip, the free arm loose, hip dropped, head cocked.",
     ["https://tpwd.texas.gov/education/hunter-education/online-course/hunting-safety/safe-carries", "https://www.nrafamily.org/content/6-ways-to-safely-carry-a-long-gun-afield/"]),
    ("shotgun_port_arms", "Shotgun, port arms", p05,
     "Wary but not aiming: shotgun across the chest, both hands on it, feet square, eyes ahead over it.",
     ["https://www.mass.gov/doc/lesson-11-field-carries-0/download", "https://tpwd.texas.gov/education/hunter-education/online-course/hunting-safety/safe-carries"]),
    ("rifle_high_ready", "Rifle, high ready", p06,
     "A fighter between rooms: rifle at the chest, muzzle up, body bladed, head turned to check the corner.",
     ["https://www.ammoland.com/2011/11/the-high-port-right-tool-for-the-right-job/", "https://gunmagwarehouse.com/blog/gunmag-school-ready-positions/",
      "https://cdn-fastly.thefirearmblog.com/blog/2020/04/08/rifle-positions-carry-positions/"]),
    ("smg_tucked_low", "SMG tucked, muzzle low", p07,
     "Scared and trying to be small: the compact gun pulled in, muzzle to the floor, shoulders up, head down.",
     ["https://cdn-fastly.thefirearmblog.com/blog/2020/04/08/rifle-positions-carry-positions/", "https://www.thearmorylife.com/ready-up-three-ar-rifle-presentation-techniques/"]),
    ("shotgun_trail_carry", "Shotgun, trail carry", p08,
     "Walking home: the shotgun hanging from one hand, muzzle forward and down, head back and looking at the sky.",
     ["https://www.nrafamily.org/content/6-ways-to-safely-carry-a-long-gun-afield/", "https://tpwd.texas.gov/education/hunter-education/online-course/hunting-safety/safe-carries",
      "https://www.mass.gov/doc/lesson-11-field-carries-0/download"]),
    ("rifle_butt_down", "Leaning on a rifle", p09,
     "The long watch: rifle butt on the ground, one hand round the barrel, hip out, the other hand on the belt.",
     ["https://www.nrafamily.org/content/6-ways-to-safely-carry-a-long-gun-afield/", "https://nrawomen.com/content/three-handy-long-gun-carry-positions"]),
    ("carbine_compressed", "Carbine, compressed ready", p10,
     "Hearing something: carbine pulled tight to the chest, knees bent, body turned, head round over the shoulder.",
     ["https://gunmagwarehouse.com/blog/gunmag-school-ready-positions/", "https://www.thearmorylife.com/ready-up-three-ar-rifle-presentation-techniques/",
      "https://www.bluealphabelts.com/ready-positions-need-to-know/"]),
]


def floor_z(skin):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = skin.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    return float(co.reshape(-1, 3)[:, 2].min())


def run(who, only=None):
    R = Rig(who)
    OUT.mkdir(parents=True, exist_ok=True)
    out = []
    for i, (pid, name, fn, story, refs) in enumerate(POSES):
        if only and pid not in only:
            continue
        common.rest(R.arm)
        g, extra, held = fn(R)
        bpy.context.view_layer.update()
        e = common.record(R.arm, id=pid, name=name, story=story, refs=refs, held=held)
        fz = floor_z(R.skin)
        miss = {k: round(v * 100, 1) for k, v in R.miss.items()}
        print("POSE", who, pid, "floor_z_cm", round(fz * 100, 1), "miss_cm", miss)
        e["floor_z_cm"] = round(fz * 100, 1)
        e["miss_cm"] = miss
        files = common.preview(R.arm, R.skin, g.meshes + extra, str(OUT / f"{pid}_{who}"), views=("three", "front"))
        os.replace(OUT / f"{pid}_{who}_three.png", OUT / f"{pid}_{who}.png")
        if os.environ.get("POSE_ZOOM"):      # a close look at the hands, for checking only (not part of the set)
            keep = [R.skin, bpy.data.objects["pose_head"], bpy.data.objects["pose_neck"]] + g.meshes + extra
            c = (R.pos("hand_r") + R.pos("hand_l")) / 2
            view.shoot(keep, os.environ["POSE_ZOOM"] + f"/z_{pid}_{who}", views=("three", "front"), size=380, focus=(tuple(c), 0.5))
        out.append(e)
        g.cleanup()
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    which = [a for a in argv if a in ("her", "his", "both")] or ["both"]
    only = [a for a in argv if a not in ("her", "his", "both")] or None
    whos = ("her", "his") if "both" in which else tuple(which)
    res = {w: run(w, only) for w in whos}
    if "her" in res:
        entries = res["her"]
        if "his" in res:
            for e, h in zip(entries, res["his"]):
                e["bones_his"], e["joints_his"], e["held_his"] = h["bones"], h["joints"], h["held"]
                e["floor_z_cm_his"], e["miss_cm_his"] = h["floor_z_cm"], h["miss_cm"]
        if not only:
            common.save(JSON, "firearm", entries)
        else:
            print("PARTIAL RUN: json not written")


main()
