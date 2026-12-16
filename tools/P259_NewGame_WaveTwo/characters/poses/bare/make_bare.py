"""S119, set `bare`: ten poses of a survivor with empty hands, for the New Game screen. Blender only.

    python tools\\night\\turn.py -- <blender> -b --factory-startup --python tools\\P259_NewGame_WaveTwo\\characters\\poses\\bare\\make_bare.py

Builds the ten poses on her (models/dice/her_rig.blend) with a small IK (arms and legs, written here, not in common.py),
records them (common.record), replays the same local rotations on him (models/dice_male/his_rig.blend), checks both
(hands into the body, feet on the floor, wrist and elbow angles), draws both, and writes poses_bare.json and the
pictures into work/gated/S119/bare/. Rerunnable.

Frame of the rig: X = her left (screen right in the front view), Y = back (she faces -Y), Z up. Angles in degrees.
"""
import json
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import bpy  # noqa: E402
import common  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

ROOT = common.ROOT
OUT = ROOT / "work/gated/S119/bare"
JSON = HERE / "poses_bare.json"
D = math.radians
G = {}

REFS = {
    "weight": "https://posemy.art/blog/drawing-standing-poses-guide/",
    "contra": "https://www.meshy.ai/pose-reference/standing",
    "arms": "https://www.scienceofpeople.com/arm-body-language/",
    "hips": "https://www.scienceofpeople.com/hip-body-language/",
    "open": "https://www.changingminds.org/techniques/body/open_body.htm",
    "hands": "https://www.changingminds.org/techniques/body/parts_body_language/hands_body_language.htm",
    "soothe": "https://www.psychologytoday.com/us/basics/body-language",
    "expand": "https://www.bps.org.uk/research-digest/expansive-body-poses-dont-always-signal-dominance",
    "guide": "https://www.betterhelp.com/advice/body-language/a-body-language-guide-15-common-nonverbal-cues/",
    "fidget": "https://www.shortform.com/blog/body-language-fidgeting/",
}


# ----------------------------------------------------------------------------------------------------------------- rig
def PB(n):
    return G["arm"].pose.bones[n]


def upd():
    bpy.context.view_layer.update()


def wm(n):
    return G["arm"].matrix_world @ PB(n).matrix


def setwm(n, M):
    PB(n).matrix = G["arm"].matrix_world.inverted() @ M
    upd()


def Rw(pitch=0.0, roll=0.0, yaw=0.0):
    """World rotation, degrees: pitch about X (+ leans forward / looks down), roll about Y (+ tops toward her left), yaw about Z (+ turns to her left)."""
    return Matrix.Rotation(D(yaw), 3, "Z") @ Matrix.Rotation(D(roll), 3, "Y") @ Matrix.Rotation(D(pitch), 3, "X")


def rot_about(n, R3, pivot):
    M = wm(n)
    setwm(n, Matrix.Translation(pivot) @ R3.to_4x4() @ Matrix.Translation(-pivot) @ M)


def aim(n, d):
    cur = (wm(n).to_3x3() @ G["LIMB"][n]).normalized()
    q = cur.rotation_difference(d.normalized())
    rot_about(n, q.to_matrix(), wm(n).translation.copy())


def find_axis(n, child, want):
    """Local axis (Y or Z, signed) about which a positive turn of bone n moves `child` toward `want`."""
    base = wm(child).translation.copy()
    best = None
    for ax in (Vector((0, 1, 0)), Vector((0, 0, 1))):
        PB(n).rotation_quaternion = Quaternion(ax, 0.25)
        upd()
        d = wm(child).translation - base
        PB(n).rotation_quaternion = Quaternion((1, 0, 0, 0))
        s = d.dot(want)
        if best is None or abs(s) > abs(best[0]):
            best = (s, ax)
    upd()
    return best[1] * (1.0 if best[0] > 0 else -1.0)


def load(who):
    arm, skin = common.open_rig(who)
    G.clear()
    G.update(arm=arm, skin=skin, who=who)
    skin.modifiers[0].show_viewport = False
    upd()
    REST = {pb.name: (arm.matrix_world @ pb.matrix).copy() for pb in arm.pose.bones}
    G["REST"] = REST
    child = {}
    for s in "lr":
        child.update({f"clavicle_{s}": f"upperarm_{s}", f"upperarm_{s}": f"lowerarm_{s}", f"lowerarm_{s}": f"hand_{s}",
                      f"hand_{s}": f"middle_01_{s}", f"thigh_{s}": f"calf_{s}", f"calf_{s}": f"foot_{s}", f"foot_{s}": f"ball_{s}"})
        for f in ("index", "middle", "ring", "pinky", "thumb"):
            child[f"{f}_01_{s}"] = f"{f}_02_{s}"
            child[f"{f}_02_{s}"] = f"{f}_03_{s}"
    LIMB = {}
    for n, c in child.items():
        LIMB[n] = REST[n].to_3x3().inverted() @ (REST[c].translation - REST[n].translation).normalized()
    for s in "lr":
        for f in ("index", "middle", "ring", "pinky", "thumb"):
            LIMB[f"{f}_03_{s}"] = LIMB[f"{f}_02_{s}"]
    G["LIMB"] = LIMB
    HING, AX, PALM, PNLOC = {}, {}, {}, {}
    for s in "lr":
        f = (REST[f"middle_01_{s}"].translation - REST[f"hand_{s}"].translation).normalized()
        sp = REST[f"index_01_{s}"].translation - REST[f"pinky_01_{s}"].translation
        sp = (sp - f * sp.dot(f)).normalized()
        pn = f.cross(sp)
        if pn.dot(Vector((-1 if s == "l" else 1, 0, 0))) < 0:
            pn = -pn
        PALM[s] = (f, sp, pn)
        ell = LIMB[f"hand_{s}"]
        p = REST[f"hand_{s}"].to_3x3().inverted() @ pn
        PNLOC[s] = (p - ell * p.dot(ell)).normalized()
        HING[f"lowerarm_{s}"] = find_axis(f"lowerarm_{s}", f"hand_{s}", Vector((0, -0.6, 0.8)))
        HING[f"calf_{s}"] = find_axis(f"calf_{s}", f"foot_{s}", Vector((0, 1, 0.5)))
        for f_ in ("index", "middle", "ring", "pinky", "thumb"):
            for k in (1, 2):
                n, c = f"{f_}_{k:02d}_{s}", f"{f_}_{k + 1:02d}_{s}"
                flex = find_axis(n, c, pn)
                other = Vector((0, 1, 0)) if abs(flex.y) < 0.5 else Vector((0, 0, 1))
                abd = find_axis(n, c, sp)
                if abs(abd.dot(flex)) > 0.5:   # both tests chose the same axis: take the other one
                    abd = other * (1.0 if find_axis_sign(n, c, other, sp) > 0 else -1.0)
                AX[n] = (flex, abd)
            AX[f"{f_}_03_{s}"] = AX[f"{f_}_02_{s}"]
    G.update(HING=HING, AX=AX, PALM=PALM, PNLOC=PNLOC)
    # where the twist bones sit along the forearm (0 at the elbow, 1 at the wrist): the preview spreads the hand's roll on them
    G["TW"] = {}
    for s in "lr":
        e, w = REST[f"lowerarm_{s}"].translation, REST[f"hand_{s}"].translation
        for k in (1, 2):
            n = f"lowerarm_twist_0{k}_{s}"
            if n in REST:
                G["TW"][n] = max(0.0, min(1.0, (REST[n].translation - e).dot(w - e) / (w - e).length_squared))
    G["VG"] = {g.index: g.name for g in skin.vertex_groups}


def find_axis_sign(n, child, ax, want):
    base = wm(child).translation.copy()
    PB(n).rotation_quaternion = Quaternion(ax, 0.25)
    upd()
    d = wm(child).translation - base
    PB(n).rotation_quaternion = Quaternion((1, 0, 0, 0))
    upd()
    return d.dot(want)


def reset():
    common.rest(G["arm"])


# --------------------------------------------------------------------------------------------------- frames and targets
def attach(p, frame):
    """A point given in rest coordinates, carried along by a bone ('w': stays in the world)."""
    p = Vector(p)
    if frame == "w":
        return p
    return wm(frame) @ G["REST"][frame].inverted() @ p


def dirw(v, frame):
    v = Vector(v)
    if frame == "w":
        return v
    return wm(frame).to_3x3() @ G["REST"][frame].to_3x3().inverted() @ v


# ------------------------------------------------------------------------------------------------------- two-bone limb
def limb(upper, lower, end, T, pole, maxext):
    REST = G["REST"]
    S = wm(upper).translation.copy()
    L1 = (REST[lower].translation - REST[upper].translation).length
    L2 = (REST[end].translation - REST[lower].translation).length
    v = T - S
    d = v.length
    dmin = math.sqrt(L1 * L1 + L2 * L2 - 2 * L1 * L2 * math.cos(D(32)))     # the elbow or knee cannot fold more than about 148 degrees
    dc = min(max(d, dmin), (L1 + L2) * maxext)
    u = v / d
    a = (L1 * L1 - L2 * L2 + dc * dc) / (2 * dc)
    h = math.sqrt(max(L1 * L1 - a * a, 0.0))
    pp = pole - u * pole.dot(u)
    pp = pp.normalized() if pp.length > 1e-4 else Vector((0, 0, -1))
    E = S + u * a + pp * h
    Tc = S + u * dc
    aim(upper, E - S)
    u1, v1 = (E - S).normalized(), (Tc - E).normalized()
    nrm = u1.cross(v1)
    if nrm.length > 1e-4:
        nrm.normalize()
        h0 = wm(lower).to_3x3() @ G["HING"][lower]      # the lower bone's hinge, carried by the upper bone's roll
        ang = math.atan2(u1.dot(h0.cross(nrm)), h0.dot(nrm))
        rot_about(upper, Matrix.Rotation(ang, 3, u1), S)
    aim(lower, Tc - E)
    return E, Tc, d, dc


def orient_hand(s, f, pn):
    n = f"hand_{s}"
    ell = G["LIMB"][n]
    p = G["PNLOC"][s]
    b = ell.cross(p)
    f = f.normalized()
    pn = (pn - f * pn.dot(f)).normalized()
    bw = f.cross(pn)
    Lm = Matrix((ell, p, b)).transposed()
    Wm = Matrix((f, pn, bw)).transposed()
    M = (Wm @ Lm.inverted()).to_4x4()
    M.translation = wm(n).translation
    setwm(n, M)


def twist_preview(s):
    """Preview only: the hand's roll about the forearm is spread on the twist bones, so that the skin does not pinch. Not recorded."""
    la = wm(f"lowerarm_{s}")
    u = (la.to_3x3() @ G["LIMB"][f"lowerarm_{s}"]).normalized()
    exp = la.to_3x3() @ G["REST"][f"lowerarm_{s}"].to_3x3().inverted() @ G["REST"][f"hand_{s}"].to_3x3()
    q = (wm(f"hand_{s}").to_3x3() @ exp.inverted()).to_quaternion()
    phi = 2 * math.atan2(Vector((q.x, q.y, q.z)).dot(u), q.w)
    phi = (phi + math.pi) % (2 * math.pi) - math.pi
    for n, t in G["TW"].items():
        if n.endswith("_" + s):
            rot_about(n, Matrix.Rotation(phi * t, 3, u), wm(n).translation.copy())
    return math.degrees(phi)


# --------------------------------------------------------------------------------------------------------------- hands
SHAPES = {
    #           index         middle        ring          pinky     thumb: flex1, abd1, flex2, flex3     spread of the four at the knuckle
    "loose": dict(f=[(18, 28, 14), (24, 34, 16), (30, 40, 18), (36, 44, 20)], th=(8, 0, 12, 10), sp=(0, 0, 0, 0)),
    "loose2": dict(f=[(26, 36, 18), (32, 42, 20), (38, 46, 22), (42, 48, 24)], th=(14, 4, 16, 12), sp=(2, 0, -2, -4)),
    "flat": dict(f=[(4, 6, 3), (4, 6, 3), (5, 7, 3), (6, 8, 3)], th=(4, 0, 4, 3), sp=(0, 0, 0, 0)),
    "open": dict(f=[(2, 4, 2), (2, 4, 2), (3, 5, 2), (4, 6, 2)], th=(0, -20, 0, 0), sp=(8, 2, -5, -12)),
    "pocket": dict(f=[(10, 14, 8), (12, 16, 8), (14, 16, 8), (16, 18, 8)], th=(8, 0, 6, 4), sp=(0, 0, 0, 0)),
    "fist": dict(f=[(80, 100, 62), (86, 100, 62), (90, 100, 60), (92, 96, 56)], th=(52, 40, 46, 40), sp=(0, 0, 0, 0)),
    "grip": dict(f=[(48, 62, 38), (54, 66, 38), (58, 66, 36), (60, 62, 34)], th=(34, 22, 28, 24), sp=(0, 0, 0, 0)),
    "cup": dict(f=[(30, 40, 22), (34, 44, 22), (38, 46, 22), (42, 48, 22)], th=(10, -6, 14, 12), sp=(2, 0, -2, -4)),
    "hip": dict(f=[(8, 12, 6), (10, 14, 6), (12, 14, 6), (14, 16, 6)], th=(0, -32, 0, 0), sp=(2, 0, -2, -4)),
    "brow": dict(f=[(2, 4, 2), (2, 4, 2), (3, 5, 2), (4, 6, 2)], th=(2, 6, 4, 3), sp=(0, 0, 0, 0)),
}


def shape(s, name):
    sh = SHAPES[name]
    for i, f in enumerate(("index", "middle", "ring", "pinky")):
        for k in (1, 2, 3):
            n = f"{f}_0{k}_{s}"
            flex, abd = G["AX"][n]
            q = Quaternion(flex, D(sh["f"][i][k - 1]))
            if k == 1:
                q = q @ Quaternion(abd, D(sh["sp"][i]))
            PB(n).rotation_quaternion = q
    t = sh["th"]
    for k, (fl, ab) in enumerate(((t[0], t[1]), (t[2], 0), (t[3], 0)), start=1):
        n = f"thumb_0{k}_{s}"
        flex, abd = G["AX"][n]
        PB(n).rotation_quaternion = Quaternion(flex, D(fl)) @ Quaternion(abd, D(ab))
    upd()


# -------------------------------------------------------------------------------------------------------------- a pose
def foot_matrix(s, b, out, heel):
    ball0 = G["REST"][f"ball_{s}"].translation
    yaw = D(out if s == "l" else -out)
    R = (Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(D(heel), 3, "X")).to_4x4()
    return Matrix.Translation(Vector((b[0], b[1], ball0.z))) @ R @ Matrix.Translation(-ball0) @ G["REST"][f"foot_{s}"], yaw


def build(sp):
    reset()
    REST = G["REST"]
    feet = {}
    for s in "lr":
        fs = sp["feet"][s]
        M, yaw = foot_matrix(s, fs["b"], fs.get("out", 8), fs.get("heel", 0))
        feet[s] = (M, yaw, fs)
    # the pelvis: tilt, then over the supporting foot, then down until the supporting knee is slightly bent
    p = sp.get("pelvis", (0, 0, 0))
    rot_about("pelvis", Rw(*p), wm("pelvis").translation.copy())
    sup = sp.get("support")
    hips = {s: wm(f"thigh_{s}").translation.copy() for s in "lr"}
    off = Vector((0, 0, 0))
    if sup:
        A = feet[sup][0].translation
        off.x = sp.get("shift", 0.7) * (A.x - hips[sup].x)
        off.y = sp.get("shift", 0.7) * (A.y - hips[sup].y) * 0.4
    off.x += sp.get("pelvis_off", (0, 0))[0]
    off.y += sp.get("pelvis_off", (0, 0))[1]
    L = {s: (REST[f"calf_{s}"].translation - REST[f"thigh_{s}"].translation).length
            + (REST[f"foot_{s}"].translation - REST[f"calf_{s}"].translation).length for s in "lr"}
    dz = 9.0
    for s in "lr":
        A = feet[s][0].translation
        ratio = 0.996 if s == sup else 0.990
        hx, hy, hz = hips[s].x + off.x - A.x, hips[s].y + off.y - A.y, hips[s].z
        need = math.sqrt(max((L[s] * ratio) ** 2 - hx * hx - hy * hy, 0.0)) + A.z
        dz = min(dz, need - hz)
    off.z = dz
    setwm("pelvis", Matrix.Translation(off) @ wm("pelvis"))
    # the spine, a part of the bend on each bone
    sx = sp.get("spine", (0, 0, 0))
    for n, fr in zip(("spine_01", "spine_02", "spine_03", "spine_04", "spine_05"), (0.1, 0.2, 0.25, 0.25, 0.2)):
        rot_about(n, Rw(*[a * fr for a in sx]), wm(n).translation.copy())
    hd = sp.get("head", (0, 0, 0))
    for n, fr in zip(("neck_01", "neck_02", "head"), (0.25, 0.3, 0.45)):
        rot_about(n, Rw(*[a * fr for a in hd]), wm(n).translation.copy())
    for s in "lr":
        up, fw = sp.get("shoulders", {}).get(s, (0, 0))
        sg = -1 if s == "l" else 1
        R = Matrix.Rotation(D(sg * fw), 3, "Z") @ Matrix.Rotation(D(sg * up), 3, "Y")
        rot_about(f"clavicle_{s}", R, wm(f"clavicle_{s}").translation.copy())
    # the legs
    info = {}
    for s in "lr":
        M, yaw, fs = feet[s]
        fwd = Matrix.Rotation(yaw, 3, "Z") @ Vector((0, -1, 0))
        pole = fwd + Vector(((1 if s == "l" else -1) * fs.get("ko", 0.2), 0, 0))
        E, Tc, d, dc = limb(f"thigh_{s}", f"calf_{s}", f"foot_{s}", M.translation.copy(), pole, 0.999)
        M2 = M.copy()
        M2.translation = Tc
        setwm(f"foot_{s}", M2)
        heel = fs.get("heel", 0)
        if heel:
            ax = Matrix.Rotation(yaw, 3, "Z") @ Vector((1, 0, 0))
            rot_about(f"ball_{s}", Matrix.Rotation(-D(heel), 3, ax), wm(f"ball_{s}").translation.copy())
        info["knee_" + s] = round(math.degrees(math.acos(max(-1, min(1, (E - wm(f"thigh_{s}").translation).normalized().dot((Tc - E).normalized()))))), 1)
    # the arms, in the order given (a later one may reach for an earlier one)
    for s, a in sp["arms"]:
        fr = a.get("fr", "w")
        if callable(a["T"]):
            T = a["T"]()
        else:
            T = attach(a["T"], fr) + a.get("dT", Vector((0, 0, 0)))
        pole = dirw(a["pole"], fr)
        E, Tc, d, dc = limb(f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}", T, pole, 0.985)
        orient_hand(s, dirw(a["f"], fr), dirw(a["pn"], fr))
        shape(s, a.get("shape", "loose"))
        phi = twist_preview(s)
        fl = math.degrees(math.acos(max(-1, min(1, (E - wm(f"upperarm_{s}").translation).normalized().dot((Tc - E).normalized())))))
        wr = math.degrees(math.acos(max(-1, min(1, (wm(f"lowerarm_{s}").to_3x3() @ G["LIMB"][f"lowerarm_{s}"]).normalized().dot(
            (wm(f"hand_{s}").to_3x3() @ G["LIMB"][f"hand_{s}"]).normalized())))))
        info["arm_" + s] = dict(elbow_flex=round(fl, 0), wrist_bend=round(wr, 0), forearm_roll=round(phi, 0), reach_miss_cm=round((d - dc) * 100, 1))
    upd()
    return info


# ---------------------------------------------------------------------------------------------------------------- checks
ARMK = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist")


def evaluated():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = G["skin"].evaluated_get(dg)
    return ev, ev.to_mesh()


def inside(bvh, p):
    """Parity of the hits of a ray through the body: toward the back for points in front of it, else toward the middle."""
    d = Vector((0, 1, 0)) if p.y < -0.06 else Vector((-1 if p.x > 0 else 1, 0, 0))
    o, n = p.copy(), 0
    for _ in range(8):
        loc, nrm, idx, dist = bvh.ray_cast(o, d, 1.0)
        if loc is None:
            break
        n += 1
        o = loc + d * 1e-4
    return n % 2 == 1


def check():
    """Hand and forearm points against the body without its arms, the head ovoid, and the lowest point of each foot."""
    G["skin"].modifiers[0].show_viewport = True
    upd()
    common.place_head(G["arm"])
    ev, me = evaluated()
    names = G["VG"]
    arm_v = []
    foot = {"l": 9.0, "r": 9.0}
    for v in me.vertices:
        top = max(v.groups, key=lambda x: x.weight) if v.groups else None
        nm = names[top.group] if top else ""
        arm_v.append(any(k in nm for k in ARMK))
        if v.co.z < 0.15 and nm and any(k in nm for k in ("foot", "ball", "toe")) and nm[-2:] in ("_l", "_r"):
            foot[nm[-1]] = min(foot[nm[-1]], v.co.z)
    verts = [v.co.copy() for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons if not any(arm_v[i] for i in p.vertices)]
    bvh = BVHTree.FromPolygons(verts, polys)
    ev.to_mesh_clear()
    head = bpy.data.objects["pose_head"]
    hinv = head.matrix_world.inverted()
    res = {}
    bw, bn, hw, hn = 0.0, "", 0.0, ""
    fix = {}
    for s in "lr":
        pts = []
        el, wr = wm(f"lowerarm_{s}").translation, wm(f"hand_{s}").translation
        pts += [("elbow", el, 0.035), ("forearm", (el + wr) / 2, 0.03), ("wrist", wr, 0.028)]
        pts += [("palm", wm(f"middle_01_{s}").translation, 0.012)]
        for f in ("index", "middle", "ring", "pinky", "thumb"):
            for k in (1, 2, 3):
                n = f"{f}_0{k}_{s}"
                if f == "thumb" and k == 1:
                    continue
                pts.append((n, wm(n).translation, 0.009))
            n3 = f"{f}_03_{s}"
            tip = wm(n3).translation + (wm(n3).to_3x3() @ G["LIMB"][n3]).normalized() * 0.022
            pts.append((f + "_tip", tip, 0.008))
        for nm, p, r in pts:
            loc, nrm, idx, dist = bvh.find_nearest(p)
            sd = -dist if inside(bvh, p) else dist
            pen = r - sd
            if os.environ.get("DBG") and pen > 0.03:
                print("DBG", nm + "_" + s, [round(v, 3) for v in p], [round(v, 3) for v in loc], round(dist, 3), inside(bvh, p), round((p - loc).dot(nrm), 3))
            if pen > 0.004 and p.z < 1.27 and pen > fix.get(s, (0,))[0]:
                fix[s] = (pen, nrm.normalized() * (pen + 0.004))
            if pen > bw and p.z < 1.27:    # above that the mesh is open (the neck hole and shoulders): the inside test is unreliable
                bw, bn = pen, nm + "_" + s
            q = hinv @ p
            hp = (1.0 - q.length) * 0.09 + r if q.length < 1.0 + r / 0.09 else 0.0
            if hp > hw:
                hw, hn = hp, nm + "_" + s
    G["skin"].modifiers[0].show_viewport = False
    upd()
    return dict(body_pen_mm=round(bw * 1000, 1), body_at=bn, head_pen_mm=round(hw * 1000, 1), head_at=hn,
                foot_floor_cm={s: round(foot[s] * 100, 1) for s in "lr"}, _fix={k: v[1] for k, v in fix.items()})


# ---------------------------------------------------------------------------------------------------------- the ten
def mx(v):
    return (-v[0], v[1], v[2])


def hang(s, x=0.25, y=-0.03, z=0.885, shape_="loose", pn_tilt=0.0):
    sx = 1 if s == "l" else -1
    return (s, dict(fr="w", T=(sx * x, y, z), pole=(sx * 0.4, 0.9, -0.2), f=(sx * 0.22, -0.15, -1), pn=(-sx, pn_tilt, 0), shape=shape_))


POSES = [
    dict(id="hanging_tired", name="Hanging, tired", refs=["weight", "contra", "guide"],
         story="Worn out and waiting: weight sunk on the right leg, shoulders dropped, arms hanging, head down and turned a little away.",
         pelvis=(0, 3, 4), shift=0.7, support="r", spine=(9, -5, -5), head=(14, 4, -9),
         shoulders={"l": (-5, 6), "r": (-6, 6)},
         feet={"l": dict(b=(0.17, -0.17), out=16, heel=7, ko=0.3), "r": dict(b=(-0.13, -0.12), out=9, ko=0.1)},
         arms=[hang("l", shape_="loose"), hang("r", x=0.25, y=-0.06, z=0.895, shape_="loose2", pn_tilt=0.1)]),
    dict(id="hands_in_pockets", name="Hands in pockets", refs=["weight", "contra", "guide"],
         story="Both hands pushed into the front pockets, shoulders hunched and rounded, weight on the left leg, eyes on something off to the side.",
         pelvis=(0, -3, -3), shift=0.7, support="l", spine=(5, 3, 3), head=(8, -3, 16),
         shoulders={"l": (4, 7), "r": (4, 7)},
         feet={"l": dict(b=(0.14, -0.13), out=10, ko=0.1), "r": dict(b=(-0.16, -0.20), out=22, heel=6, ko=0.3)},
         arms=[("l", dict(fr="pelvis", T=(0.19, -0.12, 0.93), pole=(1, 0.8, 0.0), f=(-0.1, 0.0, -1), pn=(-0.6, 0.8, 0.0), shape="pocket")),
               ("r", dict(fr="pelvis", T=(-0.19, -0.12, 0.93), pole=(-1, 0.8, 0.0), f=(0.1, 0.0, -1), pn=(0.6, 0.8, 0.0), shape="pocket"))]),
    dict(id="arms_crossed", name="Arms crossed", refs=["arms", "guide", "contra"],
         story="Closed in on herself: forearms folded over the chest, hands tucked on the upper arms, weight on one leg, head tipped and looking away.",
         pelvis=(0, 2, 5), shift=0.6, support="r", spine=(5, -2, -6), head=(8, 5, -12),
         shoulders={"l": (3, 8), "r": (3, 8)},
         feet={"l": dict(b=(0.17, -0.20), out=20, ko=0.3), "r": dict(b=(-0.14, -0.12), out=8, ko=0.1)},
         arms=[("l", dict(fr="spine_04", T=(-0.03, -0.26, 1.20), pole=(0.2, -0.3, -1), f=(-1, -0.1, 0.1), pn=(0, 1, 0.2), shape="grip")),
               ("r", dict(fr="spine_04", T=(0.03, -0.20, 1.16), pole=(-0.2, -0.3, -1), f=(1, -0.1, 0.1), pn=(0, 1, 0.2), shape="grip"))]),
    dict(id="hands_on_hips", name="Hands on hips, catching breath", refs=["hips", "expand", "weight"],
         story="Bent over a little, hands on the hips, head hanging: someone who just stopped running and is catching a breath.",
         pelvis=(0, 0, -3), shift=0.0, support=None, spine=(14, 0, 4), head=(26, 0, 10),
         shoulders={"l": (-3, 4), "r": (-3, 4)},
         feet={"l": dict(b=(0.21, -0.15), out=16, ko=0.3), "r": dict(b=(-0.21, -0.11), out=14, ko=0.3)},
         arms=[("l", dict(fr="pelvis", T=(0.215, 0.0, 1.02), pole=(1, 0.6, 0.2), f=(-0.12, -0.9, -0.42), pn=(-0.85, 0.1, -0.5), shape="hip")),
               ("r", dict(fr="pelvis", T=(-0.215, 0.0, 1.02), pole=(-1, 0.6, 0.2), f=(0.12, -0.9, -0.42), pn=(0.85, 0.1, -0.5), shape="hip"))]),
    dict(id="open_palms", name="Open palms, not armed", refs=["open", "arms", "hands"],
         story="Hands up and open at the shoulders, weight back on the rear foot: 'I am not armed', ready to back away.",
         pelvis=(-2, 0, -4), shift=0.8, support="r", spine=(-3, 0, 2), head=(-5, 0, 0),
         shoulders={"l": (2, 0), "r": (2, 0)},
         feet={"l": dict(b=(0.15, -0.21), out=6, ko=0.1), "r": dict(b=(-0.13, 0.0), out=12, heel=4, ko=0.1)},
         arms=[("l", dict(fr="spine_05", T=(0.27, -0.27, 1.27), pole=(0.4, 0.5, -1), f=(0.15, -0.2, 1), pn=(-0.1, -1, 0.05), shape="open")),
               ("r", dict(fr="spine_05", T=(-0.27, -0.27, 1.27), pole=(-0.4, 0.5, -1), f=(-0.15, -0.2, 1), pn=(0.1, -1, 0.05), shape="open"))]),
    dict(id="fists_wary", name="Fists up, wary", refs=["arms", "open", "expand"],
         story="A civilian guard, not a boxer: fists at the chin, chin tucked, shoulders squared, one foot back on its toes.",
         pelvis=(0, 0, -10), shift=0.0, support=None, spine=(8, 0, -8), head=(10, 0, 8),
         shoulders={"l": (4, 8), "r": (4, 8)},
         feet={"l": dict(b=(0.19, 0.02), out=35, heel=14, ko=0.3), "r": dict(b=(-0.12, -0.20), out=0, ko=0.1)},
         arms=[("l", dict(fr="spine_05", T=(0.13, -0.27, 1.33), pole=(0.3, 0.2, -1), f=(-0.05, -0.35, 1), pn=(-0.9, 0.3, 0), shape="fist")),
               ("r", dict(fr="spine_05", T=(-0.13, -0.28, 1.33), pole=(-0.3, 0.2, -1), f=(0.05, -0.35, 1), pn=(0.9, 0.3, 0), shape="fist"))]),
    dict(id="rubbing_neck", name="Rubbing the neck", refs=["soothe", "fidget", "weight"],
         story="Tired and a little embarrassed: right hand rubbing the back of the neck, head tipped toward it, the other arm hanging.",
         pelvis=(0, -2, -4), shift=0.7, support="l", spine=(6, 4, 6), head=(12, -14, 8),
         shoulders={"l": (-3, 3), "r": (12, 0)},
         feet={"l": dict(b=(0.14, -0.12), out=8, ko=0.1), "r": dict(b=(-0.19, -0.15), out=26, heel=10, ko=0.3)},
         arms=[hang("l", x=0.245, y=-0.02, z=0.895, shape_="loose2"),
               ("r", dict(fr="neck_02", T=(-0.15, 0.12, 1.49), pole=(-1, -0.2, 0.4), f=(1, -0.25, 0.3), pn=(0.0, -1, 0.0), shape="cup"))]),
    dict(id="wringing_hands", name="Wringing hands", refs=["fidget", "guide", "soothe"],
         story="Nervous and looking down at her own hands, one rubbing over the other at the belt, shoulders sunk.",
         pelvis=(0, -2, 3), shift=0.6, support="l", spine=(8, 2, -3), head=(22, 0, -6),
         shoulders={"l": (-3, 6), "r": (-3, 6)},
         feet={"l": dict(b=(0.12, -0.13), out=6, ko=0.1), "r": dict(b=(-0.10, -0.22), out=4, heel=12, ko=0.2)},
         arms=[("l", dict(fr="spine_02", T=(0.045, -0.25, 1.11), pole=(0.6, 0.6, -1), f=(-0.25, -1, 0.1), pn=(0, 0, 1), shape="cup")),
               ("r", dict(fr="spine_02", T=(-0.045, -0.245, 1.17), pole=(-0.6, 0.6, -1), f=(0.25, -1, -0.05), pn=(0, 0, -1), shape="grip"))]),
    dict(id="holding_elbow", name="Holding her own arm", refs=["guide", "arms", "soothe"],
         story="Small and self-conscious: feet close, one arm hanging, the other hand reaching across the belly to hold it, head down.",
         pelvis=(0, 0, 2), shift=0.3, support=None, spine=(6, 0, -3), head=(14, -3, 14),
         shoulders={"l": (1, 4), "r": (3, 6)},
         feet={"l": dict(b=(0.09, -0.14), out=-8, ko=0.0), "r": dict(b=(-0.09, -0.14), out=-8, ko=0.0)},
         arms=[hang("l", x=0.245, y=-0.03, z=0.90, shape_="loose"),
               ("r", dict(fr="spine_02", T=(0.10, -0.235, 1.07), pole=(-0.6, 0.7, -0.6), f=(1, 0.15, 0.0), pn=(0, 1, 0.2), shape="cup"))]),
    dict(id="shading_eyes", name="Hand over the brow", refs=["weight", "contra", "expand"],
         story="Scanning the distance: right hand flat over the brow, the left hand on the hip, weight on the left leg, chin up.",
         pelvis=(0, -3, -2), shift=0.7, support="l", spine=(-2, -2, -10), head=(-6, 4, -20),
         shoulders={"l": (0, 0), "r": (4, 0)},
         feet={"l": dict(b=(0.15, -0.12), out=12, ko=0.1), "r": dict(b=(-0.20, -0.17), out=20, heel=3, ko=0.3)},
         arms=[("r", dict(fr="head", T=(-0.11, -0.14, 1.62), pole=(-0.3, -0.8, -0.5), f=(0.9, -0.2, 0.12), pn=(0.1, -0.3, -0.95), shape="brow")),
               ("l", dict(fr="pelvis", T=(0.215, 0.0, 1.02), pole=(1, 0.6, 0.2), f=(-0.12, -0.9, -0.42), pn=(-0.85, 0.1, -0.5), shape="hip"))]),
]


# ---------------------------------------------------------------------------------------------------------------- driver
def draw(entry_id, who, views):
    """Like common.preview, but framed to take the whole head (common.preview crops the top of the head ovoid)."""
    OUT.mkdir(parents=True, exist_ok=True)
    G["skin"].modifiers[0].show_viewport = True
    upd()
    view = common.view
    view.color(G["skin"], (0.62, 0.6, 0.58), 0.8)
    common.place_head(G["arm"])
    stand = [bpy.data.objects[n] for n in ("pose_head", "pose_neck")]
    for o in stand:
        view.color(o, (0.62, 0.6, 0.58), 0.8)
    files = view.shoot([G["skin"]] + stand, str(OUT / f"{entry_id}_{who}"), views=views, size=700, focus=((0, 0, 0.88), 1.86))
    G["skin"].modifiers[0].show_viewport = False
    for f in files:
        f = Path(f)
        if f.name.endswith("_three.png"):
            os.replace(f, f.with_name(f.name.replace("_three.png", ".png")))


def closeup(entry_id, side, folder):
    """Debug only (env CLOSE=<folder>): the hand of one side, from the front and from the side, outside the project."""
    G["skin"].modifiers[0].show_viewport = True
    upd()
    view = common.view
    view.color(G["skin"], (0.62, 0.6, 0.58), 0.8)
    c = wm(f"hand_{side}").translation + (wm(f"middle_01_{side}").translation - wm(f"hand_{side}").translation) * 1.2
    view.shoot([G["skin"]], str(Path(folder) / f"{entry_id}_{side}"), views=("front", "side"), size=500, focus=((c.x, c.y, c.z), 0.30))
    G["skin"].modifiers[0].show_viewport = False


def main():
    only = os.environ.get("ONLY")
    entries = []
    load("her")
    for sp in POSES:
        if only and sp["id"] not in only.split(","):
            continue
        for it in range(5):   # her hands are pushed out of her body until they clear it, then the same angles are used on him
            info = build(sp)
            chk = check()
            fx = chk.pop("_fix")
            if not fx:
                break
            for s_, a in sp["arms"]:
                if s_ in fx:
                    mv = fx[s_]
                    if mv.length > 0.04:
                        mv = mv.normalized() * 0.04
                    a["dT"] = a.get("dT", Vector((0, 0, 0))) + mv
        ent = common.record(G["arm"], id=sp["id"], name=sp["name"], story=sp["story"], refs=[REFS[k] for k in sp["refs"]], held=[])
        ent["check"] = {"her": dict(chk, **info)}
        entries.append(ent)
        print("CHECK her", sp["id"], json.dumps(ent["check"]["her"]))
        if os.environ.get("CLOSE"):
            closeup(sp["id"], "l", os.environ["CLOSE"])
            closeup(sp["id"], "r", os.environ["CLOSE"])
            continue
        draw(sp["id"], "her", ("three", "front"))
    load("his")
    for ent in entries:
        reset()
        for n, d in ent["bones"].items():
            pb = PB(n)
            pb.rotation_quaternion = d["rot"]
            if "loc" in d:
                pb.location = d["loc"]
        upd()
        chk = check()
        chk.pop("_fix")
        low = min(chk["foot_floor_cm"].values())
        if abs(low) > 0.5:   # his legs are longer: lower or raise the pelvis so that the lower foot touches the floor
            pb = PB("pelvis")
            M = wm("pelvis")
            setwm("pelvis", Matrix.Translation((0, 0, -low / 100.0)) @ M)
            ent["his_pelvis_loc"] = [round(v, 5) for v in PB("pelvis").matrix_basis.to_translation()]
            chk = check()
            chk.pop("_fix")
        ent["check"]["his"] = chk
        print("CHECK his", ent["id"], json.dumps(chk), "pelvis fix" if "his_pelvis_loc" in ent else "")
        draw(ent["id"], "his", ("three", "front"))
    if not only:
        common.save(JSON, "bare", entries)
    else:
        common.save(JSON.with_name("poses_bare_partial.json"), "bare", entries)


main()
