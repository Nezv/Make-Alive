"""The head standard's test (S069), headless:
    blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/head/check.py -- male [baseline|wave2]
(-- female likewise; both sexes and both face files if none is named; a line per head as it goes)
Test pieces built once on the standard heads are placed on every head: both face waves, every slider at both ends,
all sliders at once, random mixes, and heads 15% smaller (as an object, and with the mesh itself resized)."""
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import head_standard as hs  # noqa: E402
import pieces  # noqa: E402

CUT = 0.0005          # a point that was outside the standard head may end this deep inside another
CUT_FACE = 0.0005     # the same for the middle of a face
bpy.ops.wm.read_factory_settings(use_empty=True)
failures = []
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SEXES = [a for a in ARGS if a in ("male", "female")] or ["male", "female"]
FILES = [a for a in ARGS if a in ("baseline", "wave2")] or ["baseline", "wave2"]      # baseline: wave one's too
assert len(ARGS) == len([a for a in ARGS if a in SEXES + FILES]), f"unknown: {ARGS}"
START = time.time()


def say(*what):
    print(f"[{time.time() - START:6.1f}s]", *what, flush=True)


def empty():
    """Everything the last head brought in, gone."""
    for o in list(bpy.context.scene.collection.objects):
        data = o.data
        bpy.data.objects.remove(o)
        if data.users == 0:
            bpy.data.meshes.remove(data)
    bpy.data.orphans_purge(do_recursive=True)


def need(ok, what):
    if not ok:
        failures.append(what)
        print("FAIL", what, flush=True)


def middles(p, faces):
    return np.array([p[list(f)].mean(0) for f in faces])


def edges(faces):
    return np.array(sorted({tuple(sorted((f[k], f[(k + 1) % len(f)]))) for f in faces for k in range(len(f))}))


def surface_distance(head, name, p):
    s = head.surfaces[name]
    return np.array([s.bvh.find_nearest(Vector(x))[3] for x in head.to_local(p)])


for sex in SEXES:
    std = hs.standard(sex)
    made = pieces.make(sex)
    say(f"{sex}: standard head width {std.width:.4f} depth {std.depth:.4f} height {std.height:.4f}; "
          + ", ".join(f"{n} {len(s.v)} verts" for n, s in std.surfaces.items())
          + f"; hairline {len(std.surfaces['scalp'].patch.rim)} verts")
    need(("beard" in std.surfaces) == (sex == "male"), f"{sex}: surfaces {list(std.surfaces)}")
    base, bound = {}, {}
    for name, (p, faces, surface) in made.items():
        c = middles(p, faces)
        base[name] = (std.clearance(p), std.clearance(c), surface_distance(std, surface, p), edges(faces))
        bound[name] = std.bind(p, surface, faces)          # what place() keeps; made once, put on every head
        back = hs.place(p, std, surface, faces=faces)
        need(np.abs(back - p).max() < 1e-6, f"{sex} {name}: not the same on the standard head")
    for name in std.surfaces:
        loop = std.edge(name, 64)[0]
        need(surface_distance(std, name, loop).max() < 1e-4, f"{sex}: {name} edge off its surface")
    h = std.edge("scalp", 64)[0]
    need(abs(h[0, 0]) < 0.008 and h[:16, 0].mean() > 0.02, f"{sex}: hairline starts at {h[0]}, goes {h[8]}")

    targets = []
    for wave in ("baseline", 1, 2):
        probe = hs.load(sex, wave)
        keys = [k.name for k in probe.obj.data.shape_keys.key_blocks[1:]]
        targets.append((f"wave {wave}", wave, {}, 1.0))
        if wave == 1:
            continue
        targets += [(f"wave {wave} {k} {v:+.0f}", wave, {k: v}, 1.0) for k in keys for v in (1.0, -1.0)]
        targets += [(f"wave {wave} all {v:+.0f}", wave, {k: v for k in keys}, 1.0) for v in (1.0, -1.0)]
        rng = np.random.default_rng(69)
        targets += [(f"wave {wave} mix {i}", wave, {k: float(rng.choice([-1, 1])) for k in keys}, 1.0)
                    for i in range(6)]
        targets += [(f"wave {wave} object 85%", wave, {}, 0.85), (f"wave {wave} all +1, object 85%", wave,
                                                                  {k: 1.0 for k in keys}, 0.85)]
    targets += [(f"wave {w} mesh 85%", w, None, 0.85) for w in ("baseline", 2)]

    worst = {}
    targets = [t for t in targets if ("wave2" if t[1] == 2 else "baseline") in FILES]
    loaded = {}                                           # wave -> (head, how it was loaded)
    for number, (label, wave, keys, scale) in enumerate(targets, 1):
        if keys is None:                                  # the mesh itself resized, as a rebuilt head would be
            empty()
            loaded.clear()
            ref = hs.load(sex, wave)
            head = hs.load(sex, wave, scale=scale)
            bpy.ops.object.select_all(action="DESELECT")
            head.obj.select_set(True)
            bpy.context.view_layer.objects.active = head.obj
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            head = hs.read(head.obj, sex)
            need(np.allclose(head.obj.scale, 1), f"{sex} {label}: scale not applied")
            for a in ("width", "depth", "height"):
                need(abs(getattr(head, a) / getattr(ref, a) - scale) < 0.004,
                     f"{sex} {label}: {a} {getattr(head, a) / getattr(ref, a):.4f}")
        else:
            if wave not in loaded:                        # one load a face file, then its sliders are moved
                empty()
                loaded.clear()
                first = hs.load(sex, wave)
                loaded[wave] = (first.obj, first.obj.matrix_world.copy())
            obj, home = loaded[wave]
            for k in obj.data.shape_keys.key_blocks[1:]:
                k.value = keys.get(k.name, 0.0)
            obj.matrix_world = Matrix.Scale(scale, 4) @ home
            head = hs.read(obj, sex)
            ref = None
        grown = head.width / head.axes[0]                     # the object's own scale
        k = grown * head.size / std.size                       # all of its size
        for name, (p, faces, surface) in made.items():
            had, had_mid, off, e = base[name]
            q = head.put(bound[name])
            d, dm = head.clearance(q) * grown, head.clearance(middles(q, faces)) * grown
            cut = float(max(0, -d[had > 0].min(initial=0)))
            cut_mid = float(max(0, -dm[had_mid > 0].min(initial=0)))
            stretch = np.linalg.norm(q[e[:, 0]] - q[e[:, 1]], axis=1) \
                / np.maximum(np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1), 1e-9) / k
            w = worst.setdefault(name, [0, 0, 0, 1, 1, "", ""])
            if cut > w[0]:
                w[0], w[5] = cut, label
            if cut_mid > w[1]:
                w[1], w[6] = cut_mid, label
            w[3], w[4] = min(w[3], np.percentile(stretch, 1)), max(w[4], np.percentile(stretch, 99))
            need(cut <= CUT, f"{sex} {name} on {label}: cuts {cut * 1000:.2f} mm")
            need(cut_mid <= CUT_FACE, f"{sex} {name} on {label}: a face cuts {cut_mid * 1000:.2f} mm")
            if name in ("cap", "beard"):                  # still lying on its surface at the same height
                drift = np.abs(surface_distance(head, surface, q) * grown - off * k)
                w[2] = max(w[2], np.percentile(drift, 95))
                need(np.percentile(drift, 95) < 0.0015, f"{sex} {name} on {label}: lifted off {drift.max() * 1000:.2f} mm")
            if ref is not None:
                want = ref.put(bound[name]) * scale
                err = np.linalg.norm(q - want, axis=1).max()
                need(err < 0.0006, f"{sex} {name} on {label}: {err * 1000:.2f} mm from an exact 85%")
        say(f"{sex} {number}/{len(targets)} {label}: {len(failures)} failures so far")
    empty()
    say(f"{sex}: {len(targets)} heads")
    for name, w in worst.items():
        print(f"  {name:7} deepest point {w[0] * 1000:.2f} mm ({w[5] or '-'}), face {w[1] * 1000:.2f} mm "
              f"({w[6] or '-'}), off its height {w[2] * 1000:.2f} mm, edges {w[3]:.2f}-{w[4]:.2f} x", flush=True)

say("CHECK", " ".join(SEXES + FILES), "FAILED " + str(len(failures)) if failures else "PASSED")
sys.exit(1 if failures else 0)
