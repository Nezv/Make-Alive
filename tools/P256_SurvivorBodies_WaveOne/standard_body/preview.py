"""A quick clay view of the mesh in plain numpy, no Blender: evenly lit from the eye, no cast shadows,
so the forms read as they are. For looking while shaping.

    python tools/P256_SurvivorBodies_WaveOne/standard_body/preview.py <mesh.npz> <out.png> [torso torso34 torso_side hips_back ...]
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from measure import project  # noqa: E402

# name: turn (degrees, 0 from the front, 90 from its left), middle (x, y, z), height seen, size in pixels
VIEWS = {"front": (0, (0, 0, 0.83), 1.72, (420, 960)), "34": (40, (0, 0, 0.83), 1.72, (420, 960)),
         "side": (90, (0, 0, 0.83), 1.72, (420, 960)), "back": (180, (0, 0, 0.83), 1.72, (420, 960)),
         "torso": (0, (0, 0, 1.20), 0.70, (560, 640)), "torso34": (40, (0, 0, 1.20), 0.70, (560, 640)),
         "torso_side": (90, (0, 0, 1.18), 0.74, (560, 640)), "hips_front": (15, (0, 0, 0.98), 0.46, (560, 640)),
         "hips_back": (180, (0, 0.03, 0.96), 0.50, (560, 640)), "hips_back34": (145, (0, 0.03, 0.96), 0.50, (560, 640)),
         "hips_side": (90, (0, 0, 0.96), 0.50, (560, 640))}


def corner_normals(v, t, sharp):
    """Per corner: the point's smooth normal, or the face's own where the face turns past `sharp`."""
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    face = np.cross(b - a, c - a)
    mean = np.stack([np.bincount(t.ravel(), np.repeat(face[:, k], 3), len(v)) for k in range(3)], 1)
    mean /= np.maximum(np.linalg.norm(mean, axis=1, keepdims=True), 1e-15)
    face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-15)
    n = mean[t]
    hard = np.sum(n * face[:, None, :], axis=2) < math.cos(math.radians(sharp))
    n[hard] = np.broadcast_to(face[:, None, :], n.shape)[hard]
    return n


def draw(v, t, n, place, size, forward, right):
    """Splats every triangle finely, nearest last. place(points) gives pixel u, v and depth."""
    w, h = size
    u, vv, depth = place(v)
    tu, tv, td = u[t], vv[t], depth[t]
    span = np.maximum(np.ptp(tu, axis=1), np.ptp(tv, axis=1))
    seen = (tu.max(1) > 0) & (tu.min(1) < w) & (tv.max(1) > 0) & (tv.min(1) < h)
    steps = np.clip(np.ceil(span * 1.5).astype(int) + 1, 1, 600)       # big triangles filled too
    light = -0.42 * right + np.array((0, 0, 0.62)) - 0.66 * forward
    light /= np.linalg.norm(light)
    pix, key, tone = [], [], []
    for s in np.unique(steps[seen]):
        group = np.nonzero(seen & (steps == s))[0]
        i, j = np.meshgrid(np.arange(s + 1), np.arange(s + 1), indexing="ij")
        keep = i + j <= s
        bary = np.stack([i[keep], j[keep], s - i[keep] - j[keep]], 1) / s
        x = np.rint(tu[group] @ bary.T).astype(np.int64)
        y = np.rint(tv[group] @ bary.T).astype(np.int64)
        d = td[group] @ bary.T
        nn = np.einsum("pk,gkc->gpc", bary, n[group])
        nn /= np.maximum(np.linalg.norm(nn, axis=2, keepdims=True), 1e-12)
        shade = 0.20 + 0.56 * np.clip(nn @ light, 0, 1) + 0.24 * np.clip(-(nn @ forward), 0, 1)
        ok = (x >= 0) & (x < w) & (y >= 0) & (y < h)
        pix.append((y[ok] * w + x[ok]))
        key.append(d[ok])
        tone.append(shade[ok])
    pix, key, tone = np.concatenate(pix), np.concatenate(key), np.concatenate(tone)
    order = np.argsort(-key, kind="stable")
    image = np.full(w * h, 0.15)
    image[pix[order]] = tone[order] * 0.86
    return Image.fromarray((np.clip(image.reshape(h, w), 0, 1) * 255).astype(np.uint8))


def ortho(v, t, n, name, over=2):
    yaw, centre, tall, size = VIEWS[name]
    yaw = math.radians(yaw)
    forward = np.array((-math.sin(yaw), math.cos(yaw), 0.0))
    right = np.array((math.cos(yaw), math.sin(yaw), 0.0))
    w, h = size[0] * over, size[1] * over
    k = h / tall

    def place(p):
        q = p - np.array(centre, float)
        return w / 2 + (q @ right) * k, h / 2 - q[:, 2] * k, q @ forward
    return draw(v, t, n, place, (w, h), forward, right).resize(size, Image.LANCZOS)


def reference(v, t, n, name, scale, over=2):
    """From a reference's fitted camera (measure.py), `scale` times its size."""
    with open(os.path.join(HERE, "refs.json")) as f:
        cam = json.load(f)["cameras"][name]
    yaw = cam["yaw"]
    forward = np.array((-math.sin(yaw), math.cos(yaw), 0.0))
    right = np.array((math.cos(yaw), math.sin(yaw), 0.0))
    eye = np.array((cam["distance"] * math.sin(yaw), -cam["distance"] * math.cos(yaw), cam["height"]))
    size = (int(cam["size"][0] * scale), int(cam["size"][1] * scale))

    def place(p):
        uv = project(cam, p) * scale * over
        return uv[:, 0], uv[:, 1], (p - eye) @ forward
    return draw(v, t, n, place, (size[0] * over, size[1] * over), forward, right).resize(size, Image.LANCZOS)


def main():
    path, out = sys.argv[1], sys.argv[2]
    names = sys.argv[3:] or ["torso", "torso34", "torso_side"]
    m = np.load(path)
    v, t = m["verts"].astype(float), m["tris"]
    n = corner_normals(v, t, float(m["sharp"]))
    pictures = []
    for name in names:
        if name.startswith("ref_"):
            pictures.append(reference(v, t, n, name[4:], {"front": 3, "diagonal": 2, "side": 0.8}[name[4:]]))
        else:
            pictures.append(ortho(v, t, n, name))
    height = max(p.height for p in pictures)
    sheet = Image.new("L", (sum(p.width for p in pictures) + 8 * len(pictures), height), 12)
    x = 0
    for p in pictures:
        sheet.paste(p, (x, 0))
        x += p.width + 8
    sheet.thumbnail((1900, 1900))
    sheet.save(out)


if __name__ == "__main__":
    main()
