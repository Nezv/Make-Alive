"""Test pieces made on the standard head, only through the head standard: a cap with long locks and a hat band,
and for the male a beard. check.py measures them; render.py shows them."""
import bpy
import numpy as np

import head_standard as hs


def tube(spine, radius, sides=6):
    """A tapered lock along a curve. -> (points, faces)"""
    pts, faces = [], []
    for i, c in enumerate(spine):
        t = spine[min(i + 1, len(spine) - 1)] - spine[max(i - 1, 0)]
        t = t / np.linalg.norm(t)
        u = np.cross(t, (0.0, 0.0, 1.0)) if abs(t[2]) < 0.99 else np.array((1.0, 0.0, 0.0))
        u /= np.linalg.norm(u)
        w = np.cross(t, u)
        r = radius * (1 - 0.8 * i / (len(spine) - 1))
        for k in range(sides):
            a = 2 * np.pi * k / sides
            pts.append(c + r * (np.cos(a) * u + np.sin(a) * w))
    for i in range(len(spine) - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    faces.append(tuple(range(sides))[::-1])
    faces.append(tuple(range((len(spine) - 1) * sides, len(spine) * sides)))
    return np.array(pts), faces


def _hanging(head, name, around, up, length, out, steps=7, lift=0.008):
    """A curve starting on the surface and falling, drifting outward along the start's normal."""
    p, n = head.at(name, around, up, lift)
    flat = np.array([n[0], n[1], 0.0])
    flat /= max(np.linalg.norm(flat), 1e-9)
    t = np.linspace(0, 1, steps)[:, None]
    return p + t * np.array([0, 0, -length]) + np.sin(t * np.pi / 2) * flat * out


def thinned(v, faces, count):
    """A copy of a dense surface brought down to about `count` triangles, as a builder would under its budget."""
    me = bpy.data.meshes.new("thin")
    me.from_pydata(v.tolist(), [], faces)
    o = bpy.data.objects.new("thin", me)
    bpy.context.scene.collection.objects.link(o)
    o.modifiers.new("d", "DECIMATE").ratio = count / len(faces)
    low = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    out = np.array([q.co for q in low.vertices]), [tuple(p.vertices) for p in low.polygons]
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(low)
    return out


def make(sex):
    """{name: (points, faces, surface)} on the standard head."""
    std = hs.standard(sex)
    out = {}
    out["cap"] = (*std.cap(around=28, rings=8, lift=0.004), "scalp")
    pts, faces = [], []
    for around, up, length, drift in [(55, 25, 0.11, 0.035), (95, 22, 0.16, 0.030), (135, 5, 0.19, 0.025),
                                      (180, 0, 0.21, 0.025), (-135, 5, 0.19, 0.025), (-95, 22, 0.16, 0.030),
                                      (-55, 25, 0.11, 0.035), (20, 55, 0.05, 0.030)]:
        v, f = tube(_hanging(std, "scalp", around, up, length, drift), 0.014)
        faces += [tuple(i + len(pts) for i in q) for q in f]
        pts += list(v)
    out["locks"] = (np.array(pts), faces, "scalp")
    ring = []
    for height, push in [(0.0, 0.010), (0.022, 0.010)]:
        for k in range(32):
            p, n = std.at("scalp", k * 360 / 32, 24 + height * 900, push)
            ring.append(p)
    out["band"] = (np.array(ring), [(k, (k + 1) % 32, (k + 1) % 32 + 32, k + 32) for k in range(32)], "scalp")
    if "beard" in std.surfaces:
        v, n, tris = std.surface("beard")
        out["beard"] = (*thinned(v + n * 0.004, [tuple(int(i) for i in t) for t in tris], 900), "beard")
        pts, faces = [], []
        for around, up in [(0, -40), (24, -37), (-24, -37)]:
            v, f = tube(_hanging(std, "beard", around, up, 0.035, 0.008, 5, 0.007), 0.009)
            faces += [tuple(i + len(pts) for i in q) for q in f]
            pts += list(v)
        out["goatee"] = (np.array(pts), faces, "beard")
    return out
