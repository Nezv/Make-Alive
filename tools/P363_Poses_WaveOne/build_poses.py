"""P363: the pose dictionary as moving poses, for both bodies. Plain Python and numpy, seconds.

    python tools/P363_Poses_WaveOne/build_poses.py [name ...]

Reads assets/poses/dictionary/*.json (assets/poses/FORMAT.md) and assets/poses/skeleton.json. Makes of each pose a loop of 8 s for her and for him:
breathing from the ribs, a slow shift of the weight, the head holding its gaze. Two-bone IK keeps the feet where they stand and each hand on what it
holds: the other hand on the weapon, a planted weapon on the ground, a hand on the hip on the hip. The photos are solved on the bare body: a weapon
that would sink into a jacket is moved out first, with the hands on it (CLOTHES).
Writes work/gated/P363/build/poses.json for import_poses.py (rotations against the rest pose, already in Unreal's axes) and checks what it wrote.
"""
import base64
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "work/gated/P363/build"
SKEL = json.loads((ROOT / "assets/poses/skeleton.json").read_text())
FPS, SECONDS = 5, 8
N = FPS * SECONDS + 1                       # the last key is the first again
T = np.arange(N) / (N - 1) * 2 * np.pi      # one turn is the loop
SIDES = ("l", "r")
# what the sitting ones sit on (props of the game, scaled to the seat's height), and how high it is
SEATS = {"bat_perched": "plastic_tote", "stairs_down": "plastic_tote", "seat_forward": "crate_wheels_closed", "sledge_seat": "crate_legs_closed"}
# the room a weapon leaves to the skin for the thickest clothes (the jacket and the hooded sweatshirt), metres
CLOTHES = {"spine": 0.05, "pelvis": 0.045, "clavicle": 0.025, "thigh": 0.03}
HOOD = 0.045
SEAT_HEIGHT = {"plastic_tote": 0.32, "crate_wheels_closed": 0.47, "crate_legs_closed": 0.55}


# quaternions w, x, y, z; every function takes arrays (..., 4) and (..., 3)
def mul(a, b):
    aw, ax, ay, az = np.moveaxis(np.asarray(a, float), -1, 0)
    bw, bx, by, bz = np.moveaxis(np.asarray(b, float), -1, 0)
    return np.stack([aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw], -1)


def inv(q):
    return np.asarray(q, float) * [1, -1, -1, -1]


def turn(q, v):
    q, v = np.asarray(q, float), np.asarray(v, float)
    t = 2 * np.cross(q[..., 1:], v)
    return v + q[..., :1] * t + np.cross(q[..., 1:], t)


def about(axis, angle):
    axis, angle = np.asarray(axis, float), np.asarray(angle, float)[..., None] / 2
    return np.concatenate([np.cos(angle), np.sin(angle) * axis], -1)


def part(q, k):
    """k of the turn q."""
    q = np.where(q[..., :1] < 0, -q, q)
    a = 2 * np.arctan2(np.linalg.norm(q[..., 1:], axis=-1), q[..., 0])
    ax = q[..., 1:] / np.maximum(np.linalg.norm(q[..., 1:], axis=-1, keepdims=True), 1e-12)
    return about(ax, a * k)


def between(a, b):
    """The shortest turn that takes direction a to direction b."""
    a = a / np.linalg.norm(a, axis=-1, keepdims=True)
    b = b / np.linalg.norm(b, axis=-1, keepdims=True)
    q = np.concatenate([1 + np.sum(a * b, -1, keepdims=True), np.cross(a, b)], -1)
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def smooth(deg):
    return np.radians(deg)


class Body:
    def __init__(self, who):
        self.bones = SKEL[who]["bones"]
        self.at = {b["name"]: b for b in self.bones}
        self.main = [b for b in self.bones if "twist" not in b["name"] and not b["name"].startswith(("thumb", "index", "middle", "ring", "pinky"))]

    def fk(self, d, pelvis, all_=False):
        """Every bone's place and turn, (N, 3) and (N, 4), from the turns d against rest. Fingers and twist bones only with all_."""
        p, q = {}, {}
        for b in self.bones if all_ else self.main:
            n, up = b["name"], b["parent"]
            r = np.broadcast_to(b["rot"], (N, 4))
            if up:
                p[n], q[n] = p[up] + turn(q[up], b["loc"]), mul(q[up], r)
            else:
                p[n], q[n] = pelvis, r
            if n in d:
                q[n] = mul(q[n], d[n])
        return p, q

    def reach(self, d, pelvis, chain, to_p, to_q):
        """Two-bone IK: the end of the chain (upper, lower, end) at to_p, turned as to_q. The joint in the middle bends about its own hinge (Z)."""
        a, b, c = chain
        lb, lc = np.array(self.at[b]["loc"]), np.array(self.at[c]["loc"])
        for _ in range(3):
            p, q = self.fk(d, pelvis)
            want = np.linalg.norm(to_p - p[a], axis=-1)
            base = mul(np.broadcast_to(self.at[b]["rot"], (N, 4)), d[b])   # the hinge turns after this

            def length(x):
                return np.linalg.norm(lb + turn(mul(base, about([0, 0, 1], x)), lc), axis=-1)
            x = np.zeros(N)
            for _ in range(12):
                f = length(x) - want
                g = (length(x + 1e-4) - length(x - 1e-4)) / 2e-4
                g = np.where(np.abs(g) < 0.02, np.sign(g + 1e-9) * 0.02, g)
                x -= np.clip(f / g, -0.1, 0.1)
            d[b] = mul(d[b], about([0, 0, 1], x))
            p, q = self.fk(d, pelvis)
            fix = between(p[c] - p[a], to_p - p[a])
            d[a] = mul(d[a], mul(mul(inv(q[a]), fix), q[a]))
        p, q = self.fk(d, pelvis)
        d[c] = mul(d[c], mul(inv(q[c]), to_q))
        return d


def lowest(one, p, q, pts):
    """How high the lowest point of the weapon is over the ground, metres."""
    h = "hand_" + one["side"]
    r = mul(q[h][0], one["rot"])
    return (p[h][0] + turn(q[h][0], one["loc"]) + turn(r, pts))[:, 2].min()


def clear(body, skin, pose, one, rot, pelvis, props):
    """Moves the weapon and the hands on it out of the clothes. Gives the turns, how deep it was and what is left (cm), and how far it moved."""
    if not pose["grips"]:
        return rot, 0.0, 0.0, 0.0
    sides = [g["side"] for g in pose["grips"]]
    h = f"hand_{sides[0]}"
    P, Q = body.fk(rot, pelvis)
    r = mul(Q[h][0], one["prop"]["rot"])
    pts = P[h][0] + turn(Q[h][0], one["prop"]["loc"]) + turn(r, props[pose["weapon"]])
    v, normal, need = skin.trunk(body, rot, pelvis[0])

    def lack(shift, pts, step=1):
        at, n, room = v[::step], normal[::step], need[::step]
        d = pts[:, None] + shift - at[None]
        near = np.argmin((d ** 2).sum(-1), 1)
        d = d[np.arange(len(pts)), near]
        out = (d * n[near]).sum(-1)
        beside = np.linalg.norm(d - out[:, None] * n[near], axis=-1) > 0.03   # past the body's edge
        return max(0.0, np.where(beside, 0, room[near] - out).max())
    first, shift = lack(np.zeros(3), pts), np.zeros(3)
    if first > 0.002:   # the shortest way out, forwards, sideways or up
        few = pts[::max(1, len(pts) // 300)]
        ways = [np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)]) for e in np.radians((-20, 0, 25, 50)) for a in np.radians(range(-90, 91, 15))]
        tries = ((lack(w * far, few, 2), far, w) for far in np.arange(0.01, 0.091, 0.01) for w in ways)
        best = min(tries, key=lambda t: max(t[0] - 0.003, 0) * 10 + t[1])
        shift = best[2] * best[1]
    if np.any(shift):
        for s in sides:
            k = f"hand_{s}"
            rot = body.reach(rot, pelvis, (f"upperarm_{s}", f"lowerarm_{s}", k), P[k] + shift, Q[k])
        now, _ = body.fk(rot, pelvis)
        miss = max(np.linalg.norm(now[f"hand_{s}"][0] - P[f"hand_{s}"][0] - shift) for s in sides)
        if miss > 0.004:
            print(f"   {pose['name']}: an arm is {miss * 100:.1f} cm short")
    return rot, first * 100, lack(shift, pts) * 100, np.linalg.norm(shift) * 100


def alive(body, skin, pose, who, props):
    one = pose["bodies"][who]
    rot = {k: np.broadcast_to(np.array(v) / np.linalg.norm(v), (N, 4)).copy() for k, v in one["rot"].items()}
    for b in body.bones:
        if b["name"] in ("ball_l", "ball_r") or "twist" in b["name"]:
            continue
        rot.setdefault(b["name"], np.broadcast_to([1.0, 0, 0, 0], (N, 4)).copy())
    pelvis = np.broadcast_to(np.array(one["pelvis"], float), (N, 3)).copy()
    rot, deep_was, deep_is, moved = clear(body, skin, pose, one, rot, pelvis, props)
    P0, Q0 = body.fk(rot, pelvis)
    still = {k: v.copy() for k, v in rot.items()}
    down = pose["support"] != "feet" or pose["stance"] in ("sitting", "crouched")
    hard = bool({"tired", "wounded", "threatening"} & set(pose["mood"]))
    seed = sum(map(ord, pose["name"])) % 97 / 97 * 2 * np.pi

    # breathing: a quicker breath in, a longer one out
    beat = (3 if hard else 2) * T + seed
    breath = 0.5 - 0.5 * np.cos(beat + 0.35 * np.sin(beat))
    late = 0.5 - 0.5 * np.cos(beat - 0.5 + 0.35 * np.sin(beat - 0.5))
    deep = 1.5 if hard else 1.0
    b0 = breath - breath.mean()
    X, Y, Z = np.eye(3)
    for n, deg in (("spine_02", 0.25), ("spine_03", 0.55), ("spine_04", 0.6), ("spine_05", 0.3)):
        rot[n] = mul(rot[n], about(Z, smooth(deg * deep * b0)))    # +Z of the spine: over backwards
    for s in SIDES:
        rot[f"clavicle_{s}"] = mul(rot[f"clavicle_{s}"], about(Y, smooth(-0.9 * deep * b0)))

    # the weight, from one foot towards the other and back
    sway = np.sin(T + seed * 0.7) + 0.3 * np.sin(2 * T + seed)
    side = turn(Q0["pelvis"][0], [0, 0, 1.0])
    side = np.array([side[0], side[1], 0]) / max(np.hypot(side[0], side[1]), 1e-6)
    k = 0.15 if down else 1.0
    pelvis = pelvis + side * (0.009 * k * sway)[:, None] + np.array([0, 0.003 * k, 0]) * np.sin(2 * T + seed)[:, None]
    roll = about(np.array([0, 1.0, 0]), smooth(0.5 * k * sway))
    rot["pelvis"] = mul(rot["pelvis"], mul(mul(inv(Q0["pelvis"]), roll), Q0["pelvis"]))
    # the chest stays over the feet: most of the pelvis' roll is taken back in the waist
    _, q = body.fk(rot, pelvis)
    rot["spine_01"] = mul(rot["spine_01"], mul(mul(inv(q["spine_01"]), about(np.array([0, 1.0, 0]), smooth(-0.35 * k * sway))), q["spine_01"]))

    # legs: the feet stay; the pelvis sinks where a leg would be too short
    legs = {s: (f"thigh_{s}", f"calf_{s}", f"foot_{s}") for s in SIDES}
    for s in SIDES:
        full = sum(np.linalg.norm(body.at[f"{b}_{s}"]["loc"]) for b in ("calf", "foot"))
        was = np.linalg.norm(P0[f"foot_{s}"][0] - P0[f"thigh_{s}"][0])
        most = max(was, full * 0.998)
        for _ in range(4):
            p, _q = body.fk(rot, pelvis)
            d = p[f"thigh_{s}"] - P0[f"foot_{s}"]
            flat = np.hypot(d[:, 0], d[:, 1])
            pelvis[:, 2] -= np.maximum(0, d[:, 2] - np.sqrt(np.maximum(most ** 2 - flat ** 2, 0)))
    for s in SIDES:
        rot = body.reach(rot, pelvis, legs[s], P0[f"foot_{s}"], Q0[f"foot_{s}"])

    # the head keeps looking where it looked, but wanders a little
    look = mul(about(Z, smooth(1.3 * np.sin(T + seed * 1.9) + 0.5 * np.sin(3 * T + seed))), about(X, smooth(0.5 * np.sin(2 * T + seed * 2.3))))
    goal = mul(look, Q0["head"])
    for n, share in (("neck_01", 1 / 3), ("neck_02", 1 / 2), ("head", 1.0)):
        _, q = body.fk(rot, pelvis)
        fix = part(mul(goal, inv(q["head"])), share)
        rot[n] = mul(rot[n], mul(mul(inv(q[n]), fix), q[n]))

    # arms
    grips = {g["side"]: g for g in pose["grips"]}
    main = pose["grips"][0]["side"] if grips else None
    low = lowest({**one["prop"], "side": main}, P0, Q0, props[pose["weapon"]]) if main else 1.0
    planted = main is not None and low < 0.03

    lift = np.array([0, 0, max(0.0, -low - 0.005)]) if planted else np.zeros(3)   # out of the ground

    def hold(s, frame):
        """The hand stays where it was in the frame of another bone (None: in the room)."""
        nonlocal rot
        h = f"hand_{s}"
        if frame is None:
            to_p, to_q = P0[h] + lift, Q0[h]
        else:
            p, q = body.fk(rot, pelvis)
            rel = mul(q[frame], inv(Q0[frame]))
            to_p, to_q = p[frame] + turn(rel, P0[h] - P0[frame]), mul(rel, Q0[h])
        rot = body.reach(rot, pelvis, (f"upperarm_{s}", f"lowerarm_{s}", h), to_p, to_q)

    on = {"hip": "pelvis", "pocket": "pelvis", "belly": "spine_02", "thigh": "thigh_", "knee": "thigh_"}
    order = ([main] if main else []) + [s for s in SIDES if s != main]
    held = {}
    for s in order:
        c = pose["contact"][s]
        if s in grips and s != main:
            hold(s, f"hand_{main}")
        elif s == main and (planted or down):
            hold(s, None)
        elif c in on:
            hold(s, on[c] + s if on[c].endswith("_") else on[c])
        elif down and c == "none":
            hold(s, None)
        elif c == "none" and s not in grips:   # a free arm swings a hair behind the breath
            rot[f"upperarm_{s}"] = mul(rot[f"upperarm_{s}"], about(Y, smooth(0.5 * deep * (late - late.mean()))))
            rot[f"lowerarm_{s}"] = mul(rot[f"lowerarm_{s}"], about(Z, smooth(-0.6 * np.sin(T + seed * 1.3))))
        held[s] = c

    p, q = body.fk(rot, pelvis)
    # what was asked: feet that do not slide, hands that do not leave the weapon
    checks = {"feet": max(np.linalg.norm(p[f"foot_{s}"] - P0[f"foot_{s}"], axis=-1).max() for s in SIDES) * 100, "grip": 0.0, "planted": planted, "prop_low": low * 100, "clothes": (deep_was, deep_is, moved),
              "moves": np.linalg.norm(p["head"] - p["head"][0], axis=-1).max() * 100,
              "loop": max(np.abs(rot[n][0] - rot[n][-1]).max() for n in rot)}
    if len(grips) == 2:
        o = f"hand_{[s for s in grips if s != main][0]}"
        m = f"hand_{main}"
        rel0, rel1 = turn(inv(Q0[m]), P0[o] - P0[m]), turn(inv(q[m]), p[o] - p[m])
        checks["grip"] = np.linalg.norm(rel1 - rel0, axis=-1).max() * 100
    # twist bones: the forearm's follow the hand, the upper arm's hold back the shoulder's turn (as Motion's view3d.ts)
    for s in SIDES:
        for limb, end, src in (("upperarm", f"lowerarm_{s}", f"upperarm_{s}"), ("lowerarm", f"hand_{s}", f"hand_{s}")):
            t = 2 * np.arctan2(rot[src][:, 1], rot[src][:, 0])
            t = (t + np.pi) % (2 * np.pi) - np.pi
            for i in ("01", "02"):
                n = f"{limb}_twist_{i}_{s}"
                w = body.at[n]["loc"][0] / body.at[end]["loc"][0]
                rot[n] = about(X, -t * (1 - w) if limb == "upperarm" else t * w)
    # the turn that brings the front to the camera
    yaw = about(Z, np.radians(np.full(N, float(pose["turn"]))))
    mid = np.array([one["pelvis"][0], one["pelvis"][1], 0])
    rest = np.array(body.at["pelvis"]["rot"])
    rot["pelvis"] = mul(inv(rest), mul(yaw, mul(rest, rot["pelvis"])))
    pelvis = mid * 0 + turn(yaw, pelvis)
    p, q = body.fk(rot, pelvis)
    checks["at"] = {n: np.round(ue_p(p[n][0]), 2).tolist() for n in ("head", "hand_l", "hand_r", "foot_l", "foot_r")}
    return rot, pelvis, checks, (P0, Q0, still)


def ue_q(q):
    """Blender's axes to Unreal's (Y the other way), as x, y, z, w."""
    q = np.asarray(q)
    return np.stack([-q[..., 1], q[..., 2], -q[..., 3], q[..., 0]], -1)


def ue_p(p):
    return np.asarray(p) * [100, -100, 100]


class Skin:
    """The light body mesh of Motion's 3D view: to see where somebody sits, and what a weapon would touch."""
    def __init__(self, who):
        f = json.loads((ROOT.parent / "Motion/ui/assets/bodies.json").read_text())[who]
        m = f["mesh"]
        self.v = np.frombuffer(base64.b64decode(m["pos"]), "<f4").reshape(-1, 3).astype(float)
        self.i = np.frombuffer(base64.b64decode(m["idx"]), "u1").reshape(-1, 4)
        self.w = np.frombuffer(base64.b64decode(m["wgt"]), "u1").reshape(-1, 4) / 255
        self.names = [b["name"] for b in f["bones"]]
        self.tri = np.frombuffer(base64.b64decode(m["tri"]), "<u2").reshape(-1, 3)
        first = np.array(self.names)[self.i[np.arange(len(self.i)), self.w.argmax(1)]]
        self.need = np.array([next((x for k, x in CLOTHES.items() if n.startswith(k)), 0.0) for n in first])

    def trunk(self, body, rot, pelvis):
        """The skin a weapon can lie against: its points, the way out, and the room clothes take there."""
        v = self.posed(body, rot, pelvis)
        a, b, c = (v[self.tri[:, k]] for k in range(3))
        face, normal = np.cross(b - a, c - a), np.zeros_like(v)
        for k in range(3):
            np.add.at(normal, self.tri[:, k], face)
        normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-12)
        on = self.need > 0
        # the mesh has no head: a ball where solve.ts has it
        p, q = body.fk(rot, np.broadcast_to(pelvis, (N, 3)))
        k = np.arange(300) + 0.5
        up, a = 1 - 2 * k / 300, k * np.pi * (1 + 5 ** 0.5)
        ball = np.stack([np.sqrt(1 - up ** 2) * np.cos(a), np.sqrt(1 - up ** 2) * np.sin(a), up], -1)
        head = p["head"][0] + turn(q["head"][0], [0.075, -0.02, 0]) + 0.1 * ball
        return np.concatenate([v[on], head]), np.concatenate([normal[on], ball]), np.concatenate([self.need[on], np.full(300, HOOD)])

    def posed(self, body, still, pelvis):
        rest = {b["name"]: np.broadcast_to([1.0, 0, 0, 0], (N, 4)) for b in body.bones}
        Pr, Qr = body.fk(rest, np.broadcast_to(body.at["pelvis"]["loc"], (N, 3)), True)
        P, Q = body.fk(still, np.broadcast_to(pelvis, (N, 3)), True)
        out = np.zeros_like(self.v)
        for k in range(4):
            for b in np.unique(self.i[:, k]):
                on, n = self.i[:, k] == b, self.names[b]
                r = mul(Q[n][0], inv(Qr[n][0]))
                out[on] += self.w[on, k, None] * (P[n][0] + turn(r, self.v[on] - Pr[n][0]))
        return out

    def seat(self, body, still, pelvis):
        out = self.posed(body, still, pelvis)
        near = (np.hypot(*(out[:, :2] - pelvis[:2]).T) < 0.16) & (out[:, 2] < pelvis[2])
        z = out[near][:, 2].min()
        flesh = out[near & (out[:, 2] < z + 0.03)]
        return np.array([flesh[:, 0].mean(), flesh[:, 1].mean(), z])


def main():
    only = sys.argv[1:]
    bodies = {w: Body(w) for w in ("her", "his")}
    skins = {w: Skin(w) for w in bodies}
    props = {k: np.frombuffer(base64.b64decode(v["pos"]), "<f4").reshape(-1, 3).astype(float) for k, v in json.loads((ROOT.parent / "Motion/ui/assets/props.json").read_text()).items()}
    files = [f for f in sorted((ROOT / "assets/poses/dictionary").glob("*.json")) if not only or any(o in f.stem for o in only)]
    out, bad = [], 0
    for f in files:
        pose = json.loads(f.read_text(encoding="utf-8"))
        row = {k: pose[k] for k in ("name", "title", "mood", "stance", "weapon", "hands")}
        row["clips"], row["items"] = {}, {}
        for who, body in bodies.items():
            rot, pelvis, c, (P0, Q0, still) = alive(body, skins[who], pose, who, props)
            fail = c["feet"] > 0.3 or c["grip"] > 0.3 or c["loop"] > 1e-6
            bad += fail
            print(f"{pose['name']:18}{who}  feet {c['feet']:.2f}  grip {c['grip']:.2f}  weapon's low end {c['prop_low']:6.1f} {'planted' if c['planted'] else '':8} head moves {c['moves']:.1f} cm  in the clothes {c['clothes'][0]:.1f} > {c['clothes'][1]:.1f}, moved {c['clothes'][2]:.1f}{'   FAIL' if fail else ''}")
            tracks = {}
            for n, q in rot.items():
                q = ue_q(q)
                q[np.sum(q * q[0], -1) < 0] *= -1
                still_ = np.abs(q - q[0]).max() < 1e-5
                if still_ and np.abs(q[0] - [0, 0, 0, 1]).max() < 1e-5:
                    continue
                tracks[n] = np.round(q[:1] if still_ else q, 6).tolist()
            row["clips"][who] = {"pelvis": np.round(ue_p(pelvis), 4).tolist(), "rot": tracks, "at": c["at"]}   # at: where bones must be at the first key, for shots.py
            items = []
            b = pose["bodies"][who]
            if pose["weapon"] != "none":
                items.append({"id": pose["weapon"], "bone": f"hand_{pose['grips'][0]['side']}", "loc": np.round(ue_p(b["prop"]["loc"]), 3).tolist(), "rot": np.round(ue_q(b["prop"]["rot"]), 6).tolist()})
            if pose["name"] in SEATS:
                at = skins[who].seat(body, still, np.array(b["pelvis"], float))
                yaw = about(np.array([0, 0, 1.0]), np.radians(float(pose["turn"])))
                at = turn(yaw, at)
                model = SEATS[pose["name"]]
                items.append({"id": model, "bone": "", "loc": np.round(ue_p([at[0], at[1] + 0.02, 0]), 2).tolist(), "rot": [0, 0, 0, 1], "scale": round(float((at[2] + 0.012) / SEAT_HEIGHT[model]), 3)})
                print("   sits at", np.round(at, 3), items[-1]["scale"])
            row["items"][who] = items
        out.append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "poses.json").write_text(json.dumps({"fps": FPS, "keys": N, "poses": out}, separators=(",", ":")))
    print(f"{len(out)} poses, {bad} clips fail, {(OUT / 'poses.json').stat().st_size / 1e6:.1f} MB")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
