"""The built standard male body, checked without Blender: its budget, one closed mirrored piece, no
head, and its outline against the references'.

    python tools/P256_SurvivorBodies_WaveOne/standard_body/check.py [models/standard_body/standard_male_body.npz]
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
from measure import NECK_BACK, NECK_FRONT, project  # noqa: E402
from sheet import outline_error  # noqa: E402

BUDGET = 15000
OUTLINE_CM = {"front": 1.2, "side": 1.2}


def silhouette(cam, verts, tris):
    """The mesh's shape as the camera sees it, drawn flat (4 times the reference's size)."""
    w, h = (int(v) * 4 for v in cam["size"])
    p = project(cam, verts.astype(float)) * 4
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    for t in tris:
        d.polygon([tuple(p[i]) for i in t], fill=255)
    return im


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "models", "standard_body", "standard_male_body.npz")
    if not os.path.exists(path):
        print("no mesh at %s: run tools\\standard_body.ps1 first" % path)
        return 1
    m = np.load(path)
    v, t = m["verts"].astype(float), m["tris"]
    with open(os.path.join(HERE, "refs.json")) as f:
        refs = json.load(f)
    bad = []

    def expect(good, what):
        print("%s %s" % ("ok  " if good else "FAIL", what))
        if not good:
            bad.append(what)

    expect(len(t) <= BUDGET, "%d triangles, at most %d" % (len(t), BUDGET))
    edges = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    unique, count = np.unique(edges, axis=0, return_counts=True)
    expect(bool(np.all(count == 2)), "closed: every edge between two triangles (%d not)" % int(np.sum(count != 2)))
    graph = csr_matrix((np.ones(len(unique)), (unique[:, 0], unique[:, 1])), shape=(len(v), len(v)))
    parts = connected_components(graph, directed=False)[0]
    expect(parts == 1, "one connected piece (%d)" % parts)
    miss = cKDTree(v).query(v * (-1, 1, 1))[0].max() * 1000
    expect(miss < 0.1, "left and right match (%.2f mm)" % miss)
    along = np.subtract(NECK_BACK, NECK_FRONT)
    normal = np.array((0.0, -along[2], along[1])) / np.hypot(along[1], along[2])
    above = ((v - NECK_FRONT) @ normal).max() * 1000
    expect(above < 2.0, "no head: nothing more than 2 mm above the neck's cut (%.1f mm)" % above)
    expect(abs(v[:, 2].min()) < 0.002, "stands on the ground (lowest %.1f mm)" % (v[:, 2].min() * 1000))
    for name, most in OUTLINE_CM.items():
        errors = outline_error(refs, name, silhouette(refs["cameras"][name], v, t))
        mean = float(np.mean([abs(e) for _, _, e in errors]))
        expect(mean <= most, "%s outline off %.2f cm on average over %d points, at most %.1f"
               % (name, mean, len(errors), most))
    print("%d of the checks failed" % len(bad) if bad else "standard male body: all good")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
