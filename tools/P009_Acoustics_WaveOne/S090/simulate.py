"""Blender: the real street's collision geometry, ray traced for sound. One impulse response per kind of place.

    python tools/night/turn.py -- <blender> -b --factory-startup --python tools/P009_Acoustics_WaveOne/S090/simulate.py

Writes into unreal/Plugins/StreetAcoustics/Resources/: IR/<space>.wav (stereo, wet only, 1.0 = the
direct sound 1 m from the source), spots.json (where each space was measured; the demo in Unreal listens
there). Coordinates in spots.json are Unreal's (cm, Z up).

Method: rays from the source bounce off the triangles; at every bounce the share that would reach the
listener is added to an energy-over-time histogram (diffuse rain), in three bands with their own
absorption. First-order mirror reflections (the slap off a facade) are added as sharp echoes.
"""
import json
import math
import random
import wave
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[3]
STREET = json.loads((ROOT / "models/street/street.json").read_text())
OUT = Path(__file__).resolve().parents[3] / "unreal/Plugins/StreetAcoustics/Resources"
SR = 48000
C = 343.0
RAYS = 4000
BOUNCES = 260
MAX_T = 2.6
BIN = 0.002
SCATTER = 0.5
# absorption per band: low (<500 Hz), mid, high (>2500 Hz)
MATERIALS = {
    "facade": (0.10, 0.12, 0.18),   # outside walls, with their frames and reveals
    "ground": (0.05, 0.08, 0.12),
    "room": (0.14, 0.18, 0.25),     # plaster, some furniture's worth
    "stair": (0.045, 0.055, 0.08),  # bare concrete
}
SPACES = ["open_street", "between_buildings", "room", "stairwell", "roof"]


def b_from_street(x, y, z):
    return Vector((x, -z, y))


def ue_from_b(p):
    # Blender (x, y, z) = street (x, z, -y); Unreal = street (x, z, y) * 100
    return [round(p.x * 100, 1), round(-p.y * 100, 1), round(p.z * 100, 1)]


class Soup:
    def __init__(self):
        self.verts, self.faces, self.kind = [], [], []

    def add(self, verts, faces, kind):
        base = len(self.verts)
        self.verts += verts
        for f in faces:
            self.faces.append([base + i for i in f])
            self.kind.append(kind)

    def box(self, x0, x1, z0, z1, top, thick, kind):  # street axes
        pts = [b_from_street(x, y, z) for y in (top - thick, top) for z in (z0, z1) for x in (x0, x1)]
        self.add(pts, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], kind)


def load_street():
    soup = Soup()
    for b in STREET["buildings"]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(ROOT / "models/street" / b["glb"]))
        at = b["placed"]
        origin = b_from_street(*at["origin"])
        turn = math.radians(at["rot_y"])  # about street Y = Blender Z
        cos, sin = math.cos(turn), math.sin(turn)
        for ob in bpy.context.scene.objects:
            if ob.type != "MESH" or "-colonly" not in ob.name:
                continue
            m = ob.matrix_world
            verts = []
            for v in ob.data.vertices:
                p = m @ v.co
                verts.append(Vector((cos * p.x - sin * p.y, sin * p.x + cos * p.y, p.z)) + origin)
            kind = "room" if any(g in ob.name for g in ("_col_inner", "_col_slabs", "_col_stairs")) else "facade"
            soup.add(verts, [list(p.vertices) for p in ob.data.polygons], kind)
    z0, z1 = STREET["end_z"], STREET["far_z"]
    soup.box(-60, 60, z1 - 20, z0 + 20, -0.02, 0.5, "ground")
    back = max(abs(p[0]) for b in STREET["buildings"] for p in b["lot"]) + 0.5
    back = max(back, STREET["front_x"] + 10.0)
    for z in (z0 + 0.3, z1 - 0.3):
        soup.box(-back, back, z - 0.3, z + 0.3, 3.0, 3.0, "facade")
    for x in (-back, back):
        soup.box(x - 0.3, x + 0.3, z1, z0, 3.0, 3.0, "facade")
    return soup


SOUP = load_street()
TREE = BVHTree.FromPolygons(SOUP.verts, SOUP.faces)


def cast(origin, direction, far=200.0):
    hit, normal, index, dist = TREE.ray_cast(origin, direction, far)
    if hit is None:
        return None
    if normal.dot(direction) > 0:
        normal = -normal
    return hit, normal, index, dist


def sphere(n):
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - z * z)
        a = i * 2.399963
        yield Vector((r * math.cos(a), r * math.sin(a), z))


def measure(p, n=96):
    """The same numbers the Unreal side probes: what is around a point."""
    horizontal, up_hit, up_all, slanted, hits, sky, sky_all = [], 0, 0, 0, 0, 0, 0
    for d in sphere(n):
        h = cast(p, d, 40.0)
        if d.z > 0.5:
            up_all += 1
            up_hit += bool(h and h[3] < 9.0)
            sky += h is None
        if abs(d.z) < 0.35:
            horizontal.append(h[3] if h else 40.0)
        if h:
            hits += 1
            slanted += 0.35 < abs(h[1].z) < 0.93
    horizontal.sort()
    down = cast(p, Vector((0, 0, -1)), 60.0)
    return {
        "roofed": up_hit / up_all,
        "sky": sky / up_all,
        "near_median": horizontal[len(horizontal) // 2],
        "near_quarter": horizontal[len(horizontal) // 4],
        "slanted": slanted / max(hits, 1),
        "floor_z": down[0].z if down else 0.0,
    }


def inside(poly, x, y):
    c = False
    for i in range(len(poly)):
        ax, ay = poly[i]
        bx, by = poly[i - 1]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            c = not c
    return c


STAIR_CORES = [([(p[0], p[1]) for p in b["core"]]) for b in STREET["buildings"] if b.get("core")]  # street x, z


def in_stairwell(p):
    return any(inside(core, p.x, -p.y) for core in STAIR_CORES) and p.z < 16


def pick_spots():
    random.seed(90)
    spots = {}
    spots["open_street"] = Vector((0.0, 40.0, 1.7))  # the crossroads
    side = STREET["side_street"]
    spots["open_street"].y = -(side[0] + side[1]) / 2
    buildings = sorted(STREET["buildings"], key=lambda b: -b["floors"])

    def score_best(kind, candidates, want):
        best, top = None, -1e9
        for p in candidates:
            m = measure(p, 64)
            s = want(p, m)
            if s is not None and s > top:
                best, top = p, s
        if best is None:
            raise RuntimeError(f"no spot for {kind}")
        spots[kind] = best

    rooms, wells, roofs, gaps = [], [], [], []
    for b in buildings:
        xs, zs = [p[0] for p in b["footprint"]], [p[1] for p in b["footprint"]]
        foot = [(p[0], p[1]) for p in b["footprint"]]
        core = [(p[0], p[1]) for p in b["core"]]
        cx, cz = sum(p[0] for p in core) / len(core), sum(p[1] for p in core) / len(core)
        floor_h, ground = b["spec"]["floor_h"], b["spec"]["ground_h"]
        for _ in range(160):
            x, z = random.uniform(min(xs), max(xs)), random.uniform(min(zs), max(zs))
            if inside(foot, x, z) and not inside(core, x, z):
                rooms.append(b_from_street(x, STREET["floor_y"] + ground + 1.6, z))
        for dx in (-0.9, -0.45, 0.0, 0.45, 0.9):
            for dz in (-1.8, -0.9, 0.0, 0.9, 1.8):
                for up in (1.2, 1.7, 2.3):
                    wells.append(b_from_street(cx + dx, STREET["floor_y"] + ground + up, cz + dz))
        for _ in range(40):
            x, z = random.uniform(min(xs), max(xs)), random.uniform(min(zs), max(zs))
            if inside(foot, x, z) and not inside(core, x, z) and b["roof"].startswith(("parapet", "flat")):
                roofs.append(b_from_street(x, STREET["floor_y"] + b["height"] + 1.8, z))
        lx, lz = [p[0] for p in b["lot"]], [p[1] for p in b["lot"]]
        for _ in range(120):
            x, z = random.uniform(min(lx) - 1, max(lx) + 1), random.uniform(min(lz) - 1, max(lz) + 1)
            if not inside(foot, x, z) and abs(x) > STREET["front_x"] + 1:
                gaps.append(b_from_street(x, 1.8, z))
    random.shuffle(rooms)
    random.shuffle(gaps)

    def room(p, m):
        if m["roofed"] < 0.9 or m["slanted"] > 0.03 or not 1.8 < m["near_median"] < 4.0 or in_stairwell(p):
            return None
        return m["roofed"] + m["near_quarter"] * 0.2

    def well(p, m):
        # standing room in the core, not wedged under a flight
        if m["roofed"] < 0.9 or m["slanted"] < 0.12 or not 0.9 < m["near_median"] < 2.8 or m["near_quarter"] < 0.6:
            return None
        return m["near_quarter"] + m["slanted"]

    def roof(p, m):
        down = cast(p, Vector((0, 0, -1)), 5.0)
        if m["sky"] < 0.85 or m["floor_z"] < 5 or down is None:
            return None
        return m["near_median"] * 0.1 + m["sky"]

    def gap(p, m):
        if m["roofed"] > 0.3 or m["floor_z"] > 1.0 or not 1.0 < m["near_median"] < 4.5:
            return None
        return -m["near_median"] - m["near_quarter"]

    score_best("room", rooms[:500], room)
    score_best("stairwell", wells, well)
    score_best("roof", roofs, roof)
    score_best("between_buildings", gaps[:600], gap)
    return spots


def listener_for(source):
    """3 m away if the space allows, else as far as it goes, in the longest free direction."""
    best, far = Vector((1, 0, 0)), 0.0
    for k in range(24):
        d = Vector((math.cos(k / 24 * 6.2832), math.sin(k / 24 * 6.2832), 0))
        h = cast(source, d, 40.0)
        dist = h[3] if h else 40.0
        if dist > far:
            best, far = d, dist
    return source + best * min(3.0, far * 0.7)


def material_of(index, point):
    if in_stairwell(point):
        return MATERIALS["stair"]
    return MATERIALS[SOUP.kind[index]]


def trace(source, ear):
    bins = int(MAX_T / BIN)
    energy = np.zeros((3, bins))
    rng = random.Random(1)
    for first in sphere(RAYS):
        p, d = source, first
        e = [1.0, 1.0, 1.0]
        length = 0.0
        for bounce in range(BOUNCES):
            h = cast(p, d)
            if h is None:
                break
            hit, normal, index, dist = h
            length += dist
            a = material_of(index, hit + normal * 0.05)
            e = [e[k] * (1 - a[k]) for k in range(3)]
            p = hit + normal * 0.004
            to = ear - p
            r = to.length
            facing = normal.dot(to) / max(r, 1e-6)
            if facing > 0 and cast(p, to / r, r - 0.01) is None:
                t = (length + r) / C
                if t < MAX_T:
                    # against the direct sound's energy at 1 m; the mirror share of the first bounce is added below
                    g = 4.0 * facing / (RAYS * max(r, 1.0) ** 2) * (SCATTER if bounce == 0 else 1.0)
                    air = math.exp(-0.006 * (length + r))
                    i = int(t / BIN)
                    energy[0, i] += e[0] * g
                    energy[1, i] += e[1] * g
                    energy[2, i] += e[2] * g * air
            if length / C > MAX_T or max(e) < 1e-5:
                break
            if rng.random() < SCATTER:  # diffuse: cosine around the normal
                v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
                d = (normal + v).normalized()
            else:
                d = (d - normal * 2 * d.dot(normal)).normalized()
    return energy


def mirrors(source, ear):
    """First-order reflections: (delay, amplitude per band, pan)."""
    seen, out = set(), []
    for d in sphere(1500):
        h = cast(source, d)
        if h is None:
            continue
        hit, n, index, _ = h
        key = (round(n.x * 4), round(n.y * 4), round(n.z * 4), round(n.dot(hit) * 4))
        if key in seen:
            continue
        seen.add(key)
        image = source - n * (2 * n.dot(source - hit))
        to = ear - image
        length = to.length
        back = cast(ear, -to / length, length)
        if back is None or abs(n.dot(back[0] - hit)) > 0.05:
            continue
        point = back[0] + back[1] * 0.01
        s = source - point
        if cast(point, s.normalized(), s.length - 0.02) is not None:
            continue
        a = material_of(index, point)
        amp = [math.sqrt((1 - a[k]) * (1 - SCATTER)) / max(length, 1.0) for k in range(3)]
        arrive = (back[0] - ear).normalized()
        right = (source - ear).normalized().cross(Vector((0, 0, 1)))
        out.append((length / C, amp, max(-1, min(1, arrive.dot(right)))))
    return out


def band_filters(n):
    f = np.fft.rfftfreq(n, 1 / SR)
    low = 1 / (1 + (f / 500) ** 6)
    high = 1 - 1 / (1 + (f / 2500) ** 6)
    mid = np.clip(1 - low - high, 0, 1)
    return [low, mid, high]


def synthesise(source, ear):
    energy = trace(source, ear)
    n = int(MAX_T * SR)
    per = int(BIN * SR)
    filters = band_filters(n)
    gen = np.random.default_rng(90)
    out = np.zeros((2, n))
    direct_delay = (source - ear).length / C
    for ch in range(2):
        noise = gen.standard_normal(n)
        spec = np.fft.rfft(noise)
        for k in range(3):
            carrier = np.fft.irfft(spec * filters[k], n)
            # unit power per sample inside each bin, so the bin carries exactly its energy
            power = np.add.reduceat(carrier ** 2, np.arange(0, n, per))[: energy.shape[1]]
            share = [filters[k].mean(), filters[k].mean(), filters[k].mean()][k]
            gain = np.sqrt(energy[k] * share / np.maximum(power, 1e-12))
            env = np.repeat(gain, per)[:n]
            env = np.convolve(env, np.ones(per) / per, "same")
            out[ch] += carrier * env
    echoes = mirrors(source, ear)
    for t, amp, pan in echoes:
        pulse = np.zeros(256)
        pulse[0] = 1.0
        spec = np.fft.rfft(pulse)
        f = band_filters(256)
        shaped = np.fft.irfft(spec * (amp[0] * f[0] + amp[1] * f[1] + amp[2] * f[2]), 256)
        i = int(t * SR)
        if i + 256 < n:
            for ch, side in enumerate((-1, 1)):
                out[ch, i:i + 256] += shaped * math.sqrt(0.5 * (1 + 0.8 * side * pan)) * 1.414
    # time zero is the direct sound's arrival: the game plays the direct sound itself
    skip = int(direct_delay * SR)
    out = np.concatenate([out[:, skip:], np.zeros((2, skip))], axis=1)
    return out, len(echoes)


def decay(ir):
    """Schroeder curve: RT60 from the -5 to -25 dB stretch."""
    e = np.cumsum((ir ** 2).sum(axis=0)[::-1])[::-1]
    db = 10 * np.log10(e / max(e[0], 1e-20) + 1e-20)
    a, b = np.argmax(db < -5), np.argmax(db < -25)
    return 3 * (b - a) / SR, db


def save(path, data):
    pcm = (np.clip(data.T, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


(OUT / "IR").mkdir(parents=True, exist_ok=True)
spots = pick_spots()
result = {}
for name in SPACES:
    source = spots[name]
    ear = listener_for(source)
    ir, echoes = synthesise(source, ear)
    rt, db = decay(ir)
    last = np.nonzero(db > -55)[0]
    length = min(ir.shape[1], (last[-1] if len(last) else SR // 2) + SR // 10)
    ir = ir[:, :length]
    fade = min(2400, length)
    ir[:, -fade:] *= np.linspace(1, 0, fade)
    peak = np.abs(ir).max()
    scale = min(1.0, 0.98 / max(peak, 1e-9))
    save(OUT / "IR" / f"{name}.wav", ir * scale)
    wet = float((ir ** 2).sum() / 2)
    result[name] = {
        "source": ue_from_b(source), "ear": ue_from_b(ear), "rt60": round(rt, 3),
        "seconds": round(length / SR, 3), "scale": round(float(scale), 4),
        "wet_db": round(10 * math.log10(wet + 1e-12), 2), "mirrors": echoes,
        "probe": {k: round(v, 3) for k, v in measure(source).items()},
    }
    print(f"SPACE {name}: {json.dumps(result[name])}")
(OUT / "spots.json").write_text(json.dumps(result, indent=1))
print("SIM done")
