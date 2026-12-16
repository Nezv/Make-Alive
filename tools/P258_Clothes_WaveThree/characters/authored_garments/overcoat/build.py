"""Stage 1: the coat's geometry for one sex, rendered on the body (Gate 1). `blender -b -P build.py -- F`"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
from mathutils import Vector
import okit, geo
from okit import unit


def orient(M, fit, sleeves):
    """Flip every face whose normal points into the garment."""
    V = np.array(M.V)
    nflip = 0
    for i, (vs, patch, uvs, mat, part) in enumerate(M.F):
        P = V[list(vs)]
        n = np.zeros(3)
        for a in range(len(P)):
            b = (a + 1) % len(P)
            n += np.cross(P[a], P[b])
        c = P.mean(0)
        if part in ("button",):
            continue
        if part.startswith("sleeve"):
            sl = sleeves[part[-1]]
            d = np.linalg.norm(sl.pos - c, axis=1)
            ctr = sl.pos[int(np.argmin(d))]
            out = c - ctr
        else:
            a_, yf, yb = fit.prof(c[2])
            out = c - np.array([0, 0.5 * (yf + yb), c[2]])
            out[2] = 0 if part in ("torso", "pocket") else out[2] * 0.2
        if np.dot(n, out) < 0:
            M.F[i] = (vs[::-1], patch, uvs[::-1], mat, part)
            nflip += 1
    return nflip


def to_object(M, name, with_uv=True):
    me = bpy.data.meshes.new(name)
    faces = [list(f[0]) for f in M.F]
    me.from_pydata(M.V, [], faces)
    me.update()
    lay = me.uv_layers.new(name="UV0")
    arr = []
    for f in M.F:
        for (u, v) in f[2]:
            arr.append((u / 0.10, v / 0.10))
    lay.data.foreach_set("uv", np.array(arr).ravel())
    for p, f in zip(me.polygons, M.F):
        p.material_index = f[3]
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def build_shell(body, res=1.0, pleats=True):
    fit = geo.Fit(body)
    M = geo.Mesh3()
    T = geo.Torso(fit, M, res, pleats=pleats)
    sl = {s: geo.Sleeve(fit, M, s, res, pleats=pleats) for s in "LR"}
    tree = T.surface_tree()
    for s in "LR":
        geo.lapel(M, fit, T, tree, s, res)
        geo.pocket(M, fit, tree, s, res)
    geo.collar(M, fit, T, tree, res)
    geo.buttons_and_holes(M, fit, tree, res)
    return fit, M, T, sl


def main():
    sex = okit.args()[0]
    body = okit.Body(sex)
    fit, M, T, sl = build_shell(body)
    n = orient(M, fit, sl)
    M = geo.solidify(M)
    okit.log("flipped", n, "faces", len(M.F), "verts", len(M.V))
    ob = to_object(M, "coat_raw")
    for nm, c in (("wool", (0.70, 0.70, 0.68)), ("lining", (0.55, 0.55, 0.54)), ("button", (0.40, 0.38, 0.35)), ("pocket", (0.12, 0.12, 0.12))):
        ob.data.materials.append(okit.make_mat(nm, c, 0.9))
    skin = body.skin
    skin.data.materials.clear()
    skin.data.materials.append(okit.make_mat("skin", (0.55, 0.42, 0.36), 0.6))
    okit.setup_render((560, 760))
    zc = 1.0 if sex == "F" else 1.05
    for nm, az, el in (("front", 0, 5), ("q", 35, 8), ("side", 90, 5), ("back", 180, 5)):
        okit.shoot(os.path.join(okit.WORK, f"t_{sex}_{nm}.png"), (0, 0, zc), az, el, 2.9, 60)
    zn = fit.z_neck
    okit.setup_render((700, 760))
    okit.shoot(os.path.join(okit.WORK, f"t_{sex}_close1.png"), (0, 0, zn - 0.12), 12, 18, 0.75, 70)
    okit.shoot(os.path.join(okit.WORK, f"t_{sex}_close2.png"), (0.1, 0, zn - 0.08), 150, 20, 1.1, 70)
    okit.shoot(os.path.join(okit.WORK, f"t_{sex}_close3.png"), (0.12, 0, fit.z_s), 25, 6, 1.0, 70)
    # the neck with the head on
    from bpy import data as D
    with D.libraries.load(okit.PLAIN[sex]) as (src, dst):
        dst.meshes = [m for m in src.meshes]
    pm = max(dst.meshes, key=lambda m: len(m.vertices))
    pb = D.objects.new("plainbody", pm)
    bpy.context.scene.collection.objects.link(pb)
    pm.materials.clear()
    pm.materials.append(okit.make_mat("skin2", (0.55, 0.42, 0.36), 0.6))
    skin.hide_render = True
    okit.setup_render((800, 800))
    for nm, az, el, dd in (("nfront", 0, 12, 0.9), ("nhigh", 20, 40, 0.8), ("nside", 90, 8, 0.9)):
        okit.shoot(os.path.join(okit.WORK, f"t_{sex}_{nm}.png"), (0, 0, zn - 0.05), az, el, dd, 60)
if __name__ == "__main__":
    main()
