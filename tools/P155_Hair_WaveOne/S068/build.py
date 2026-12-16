"""The male hair and beards (S068), inside Blender, no window:
    blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/S068/build.py --
        [--wave baseline|1|2] [--scale 1.0] [--keys jaw_wide=1,...] [--at x,y,z] [--only swept,boxed] [--out <folder>]
Each piece is built on the standard head and placed on the chosen head through the head standard; -> <out>/
male_hair_<name>.glb, male_beard_<name>.glb and hair.blend (the head with all six). --at is where the head file's
origin sits: HEAD_AT of tools/P256_SurvivorBodies_WaveTwo/survivors/rig.py unless given."""
import ast
import os
import re
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
import hair  # noqa: E402
import beards  # noqa: E402
from kit import hs  # noqa: E402

ROOT = hs._root()
BUDGET = {"hair": 2500, "beard": 1000}


def head_at(sex="male"):
    text = open(f"{ROOT}/tools/P256_SurvivorBodies_WaveTwo/survivors/rig.py", encoding="utf-8").read()
    table = re.search(r"HEAD_AT = \{(.*?)\}\n", text, re.S).group(1)
    return ast.literal_eval(re.search(rf'"{sex}": Vector\((\(.*?\))\)', table).group(1))


def make(only=None):
    """Every piece on the standard head: {name: (kind, Part)}; name is male_hair_x / male_beard_x."""
    style = kit.Style("male")
    out = {}
    for kind, variants in (("hair", hair.VARIANTS), ("beard", beards.VARIANTS)):
        for name, build in variants.items():
            if only is None or name in only:
                out[f"male_{kind}_{name}"] = (kind, build(style))
    return out


class Placing:
    """A piece bound once on the standard head, then put on any head."""

    def __init__(self, part):
        std = part.style.std
        p = part.points
        self.bound = std.bind(p, part.surface, [list(f) for f in part.faces])
        self.faces = part.faces
        # points along the faces' edges and between them and the middles, kept when they were outside the standard head
        rows, of = [], []
        for n, f in enumerate(part.faces):
            f = list(f)
            for k in range(len(f)):
                for t, pull in ((0.5, 0.0), (0.25, 0.5), (0.75, 0.5), (0.25, 0.0), (0.75, 0.0)):
                    row = np.zeros(len(p))
                    row[f[k]] += t
                    row[f[(k + 1) % len(f)]] += 1 - t
                    row *= 1 - pull
                    row[f] += pull / len(f)
                    rows.append(row)
                    of.append(n)
        tight = len(rows)                                   # from here on: middles and corners, held tighter
        for n, f in enumerate(part.faces):
            row = np.zeros(len(p))
            row[list(f)] = 1 / len(f)
            rows.append(row)
            of.append(n)
        for i in range(len(p)):
            row = np.zeros(len(p))
            row[i] = 1
            rows.append(row)
            of.append(-1 - i)
        self.w, self.of = np.array(rows), np.array(of)
        outside = std.clearance(self.w @ p) > 0.0002
        strict = np.arange(len(outside)) >= tight
        self.w, self.of, strict = self.w[outside], self.of[outside], strict[outside]
        self.deep = np.where(strict, 0.0004, 0.0012)          # how far in a spot may end before it is moved
        self.back = np.where(strict, 0.0001, 0.0006)          # and how deep it is left

    def on(self, head):
        """World points on `head`: the head standard's place(), and where a face's edge would still be swallowed
        (it guards corners and middles only) its corners move out by what is missing."""
        q = head.put(self.bound)
        local = head.to_local(q)
        for step in range(18):
            d, _, normal = head._signed(self.w @ local)
            wanted = self.of < 0 if step >= 14 else True    # the last rounds are the corners' alone
            bad = np.where((d < -self.deep) & (d > -0.02) & wanted)[0]
            if not len(bad):
                break
            move, most = np.zeros_like(local), np.zeros(len(local))
            for i in bad:
                short = -d[i] - self.back[i]
                for v in (self.faces[self.of[i]] if self.of[i] >= 0 else (-1 - self.of[i],)):
                    if short > most[v]:
                        most[v], move[v] = short, normal[i] * short
            local += move
        return head.to_world(local)


def placed(part, head):
    """The piece's points on a head (world)."""
    return Placing(part).on(head)


def dress(name, part, head):
    return kit.mesh_object(name, placed(part, head), part.faces, part.sharp)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

    def opt(name, default):
        return args[args.index(name) + 1] if name in args else default

    wave = opt("--wave", "baseline")
    wave = wave if wave == "baseline" else int(wave)
    keys = dict((k, float(v)) for k, v in (s.split("=") for s in opt("--keys", "").split(",") if s))
    at = tuple(float(x) for x in opt("--at", "").split(",")) if "--at" in args else head_at()
    only = opt("--only", "").split(",") if "--only" in args else None
    out = os.path.abspath(opt("--out", f"{ROOT}/models/wardrobe/S068"))
    os.makedirs(out, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    made = make(only)
    head = hs.load("male", wave, keys=keys, scale=float(opt("--scale", 1.0)), at=at)
    for name, (kind, part) in made.items():
        o = dress(name, part, head)
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.export_scene.gltf(filepath=f"{out}/{name}.glb", use_selection=True, export_format="GLB")
        print(f"BUILT {name}: {part.triangles()} triangles of {BUDGET[kind]}, {part.locks} locks", flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=f"{out}/hair.blend")


if __name__ == "__main__":
    main()
