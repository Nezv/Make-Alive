"""Blender (background): the four conifers with card foliage (P325) into assets/trees/<id>[_lod1|_lod2].glb and their
entries in assets/trees/trees.json. Oak and birch keep their WaveOne models.

    blender -b --factory-startup --python tools/P141_Foliage_WaveThree/card_trees.py -- [--only spruce_tall,fir_dense]

Each tree is one mesh with two material slots, `trunk` and `needles`. The trunk is the WaveOne bark tube. Every bough is
one to three cards end to end, each a folded strip (left edge, stem, right edge) textured with one spray of the atlas
(assets/trees/cards/, bake_cards.py); LOD0 crosses two cards per place, rolled either way, LOD1 one, LOD2 one flat
card per bough on fewer whorls. Vertex colours carry the WaveOne wind weights (common.py), and the card normals lean
out from the crown so the tree shades as one volume.
"""
import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/P141_Foliage_WaveOne/trees"))
import common  # noqa: E402

# the card trees have two slots, `trunk` and `needles`: build_object and add_bark_tube read these module globals. Not
# "bark": the game's corridor trees (MACityCorridorProps.cpp TreeSlotKey) paint any slot named so flat grey.
common.SLOT_LIST = ["trunk", "needles"]
common.SLOT_IDX = {"trunk": 0, "bark": 0, "needles": 1}

OUT = ROOT / "assets/trees"
CARDS = json.loads((OUT / "cards/cards.json").read_text(encoding="utf-8"))
ROWS = {s["id"]: s for s in CARDS["sprays"]}

# crown: the part of the height with boughs; radius: the longest bough; taper: how fast boughs shorten upward
# (1 = a straight cone); bulge: a rounder middle; whorls/boughs per LOD; pitch: bough angle at the bottom and the top
# in degrees; droop/upturn: the bough's sag and its tip's lift, as parts of its length.
SPECIES = {
    "spruce_tall": dict(H=17.5, trunk_r=0.35, col_h=4.0, crown=(0.13, 0.96), radius=3.7, taper=0.85, bulge=0.12,
                        whorls=(17, 11, 7), boughs=(7, 5, 5), pitch=(-24.0, 14.0), droop=0.30, upturn=0.10,
                        rows=("bough", "bough", "frond"), seed=101),
    "pine_tall": dict(H=16.2, trunk_r=0.34, col_h=6.2, crown=(0.46, 0.97), radius=4.0, taper=0.70, bulge=0.55,
                      whorls=(11, 8, 5), boughs=(6, 5, 4), pitch=(-6.0, 26.0), droop=0.14, upturn=0.16,
                      rows=("frond", "bough"), seed=202),
    "fir_dense": dict(H=12.6, trunk_r=0.28, col_h=2.4, crown=(0.06, 0.95), radius=2.8, taper=0.75, bulge=0.20,
                      whorls=(16, 11, 7), boughs=(8, 6, 5), pitch=(-30.0, 10.0), droop=0.34, upturn=0.08,
                      rows=("bough",), seed=303),
    "pine_sapling": dict(H=5.0, trunk_r=0.11, col_h=1.6, crown=(0.05, 0.96), radius=1.55, taper=0.80, bulge=0.15,
                         whorls=(9, 6, 4), boughs=(6, 5, 4), pitch=(-12.0, 22.0), droop=0.20, upturn=0.12,
                         rows=("frond", "bough"), seed=606),
}
SPRAY_ASPECT = 0.62  # card width / card length: the atlas rows are 1.24 x 0.62 m with the spray across their length


def parse_args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = None
    for k, v in zip(a[::2], a[1::2]):
        if k == "--only":
            only = v.split(",")
    return only


def envelope(spec, wf):
    """The bough length at crown fraction wf (0 bottom, 1 top)."""
    return spec["radius"] * max(0.20, (1.0 - wf) ** spec["taper"]) * (1.0 + spec["bulge"] * math.sin(math.pi * wf)) \
        / (1.0 + spec["bulge"] * 0.5)


def add_card(tb, origin, d, length, roll, row, bough, segs, fold, wind, widen=1.0):
    """One folded strip from `origin` along `d`. bough = (bough origin, bough length, droop, upturn, start t on it):
    the card follows the bough's sag. wind = (branch_w0, branch_w1, phase, crown_ref)."""
    up = Vector((0.0, 0.0, 1.0))
    right = d.cross(up)
    right = right.normalized() if right.length > 1e-4 else Vector((1.0, 0.0, 0.0))
    normal = right.cross(d).normalized()
    if normal.z < 0.0:
        normal, right = -normal, -right
    c, s = math.cos(roll), math.sin(roll)
    right, normal = right * c + normal * s, normal * c - right * s
    # short cards are drawn wider than the spray: the tree's top would otherwise be a few thin slivers
    width = length * SPRAY_ASPECT * widen * (1.0 + 0.4 * max(0.0, 1.0 - length / 2.0))
    b_origin, b_len, droop, upturn, t0 = bough
    w0, w1, phase, crown = wind
    spray = ROWS[row]
    u0, u1, v0, v1 = spray["base_u"], spray["tip_u"], spray["v0"], spray["v1"]
    columns = ((-0.5, 1.0 - v0), (0.0, 1.0 - (v0 + v1) * 0.5), (0.5, 1.0 - v1)) if fold else ((-0.5, 1.0 - v0), (0.5, 1.0 - v1))
    sections = []
    for k in range(segs + 1):
        t = k / segs
        tb_along = min(1.0, t0 + t * length / max(b_len, 1e-3))  # where on the whole bough this section is
        sag = Vector((0.0, 0.0, (-droop * tb_along ** 1.6 + upturn * tb_along ** 3.0) * b_len))
        sag -= Vector((0.0, 0.0, (-droop * t0 ** 1.6 + upturn * t0 ** 3.0) * b_len))
        centre = origin + d * (t * length) + sag
        bw = w0 + (w1 - w0) * tb_along
        fw = 0.35 + 0.65 * t
        row_verts = []
        for across, v in columns:
            edge = abs(across) * 2.0
            p = centre + right * (across * width * (0.55 + 0.45 * min(1.0, t * 3.0)))  # narrower at the stem's base
            p -= normal * (fold * width * edge)  # the sides hang below the stem
            vert = tb.bm.verts.new(p)
            tb._set_vert_meta(vert, bw, min(1.0, fw + 0.15 * edge), phase, crown, 0.62)
            row_verts.append((vert, (u0 + (u1 - u0) * t, v)))
        sections.append(row_verts)
    mat = common.SLOT_IDX["needles"]
    for k in range(segs):
        a, b = sections[k], sections[k + 1]
        for j in range(len(a) - 1):
            quad = (a[j], a[j + 1], b[j + 1], b[j])
            f = tb.bm.faces.new([q[0] for q in quad])
            f.material_index = mat
            f.smooth = True
            for loop, (_, uv) in zip(f.loops, quad):
                loop[tb.uv_layer].uv = uv


def build(tid, spec, lod):
    tb = common.TreeBuilder(tid, spec["H"], lod=lod, seed=spec["seed"])
    rng = tb.rng
    H = spec["H"]
    tb.trunk_radius_base = spec["trunk_r"]
    tb.trunk_col_height = spec["col_h"]

    # trunk: a gently wandering, tapered tube to the very top
    lean = [Vector((rng.uniform(-0.015, 0.015) * H, rng.uniform(-0.015, 0.015) * H, 0.0)) for _ in range(3)]
    ctrl = [Vector((0, 0, -0.35)), Vector((0, 0, 0.12 * H)), Vector((0, 0, 0.4 * H)) + lean[0] * 0.5,
            Vector((0, 0, 0.7 * H)) + lean[1] * 0.6, Vector((0, 0, H)) + lean[2] * 0.4]
    n_seg = (12, 7, 4)[lod]
    sides = (10, 6, 5)[lod]
    pts = [common.eval_polyline(ctrl, i / (n_seg - 1)) for i in range(n_seg)]
    rads = [spec["trunk_r"] * ((1.0 - i / (n_seg - 1)) ** 0.92) + 0.02 * spec["trunk_r"] / 0.35 for i in range(n_seg)]
    tb.add_bark_tube(pts, rads, sides=sides, root_flare=0.42 if lod < 2 else 0.0, flare_lobes=5, bark_rough=0.05)

    whorls, per_whorl = spec["whorls"][lod], spec["boughs"][lod]
    c0, c1 = spec["crown"]
    rows = spec["rows"]
    for wi in range(whorls):
        wf = wi / max(1, whorls - 1)
        fh = c0 + (c1 - c0) * (wf ** 0.95)
        origin = common.eval_polyline(ctrl, fh)
        crown = Vector((origin.x, origin.y, origin.z - 0.12 * H))
        base_len = envelope(spec, wf)
        pitch_deg = spec["pitch"][0] + (spec["pitch"][1] - spec["pitch"][0]) * wf
        n_b = max(3, int(round(per_whorl * (1.0 - 0.15 * wf))))
        for bi in range(n_b):
            yaw = wi * 2.39996 + bi / n_b * math.tau + rng.uniform(-0.25, 0.25)  # golden angle between whorls
            pitch = math.radians(pitch_deg + rng.uniform(-6.0, 6.0))
            horiz = Vector((math.cos(yaw), math.sin(yaw), 0.0))
            d = (horiz * math.cos(pitch) + Vector((0.0, 0.0, math.sin(pitch)))).normalized()
            L = base_len * rng.uniform(0.85, 1.12)
            b_origin = origin + horiz * (rads[0] * 0.3) + Vector((0.0, 0.0, rng.uniform(-0.04, 0.04) * H / whorls * 4))
            phase = common.hash01((tid, wi, bi))
            wind = (0.12 + 0.25 * wf, 0.92, phase, crown)
            if lod == 2:
                pieces, rolls, segs, fold = 1, (rng.uniform(-0.2, 0.2),), 1, 0.0
            else:
                pieces = 1 if L < 1.7 else (2 if L < 3.2 else 3)
                if lod == 1:
                    rolls = (rng.uniform(-0.35, 0.35),)
                else:
                    r = rng.uniform(0.38, 0.55)
                    rolls = (r, -r)
                segs, fold = (3 if lod == 0 else 2), 0.14
            step = L / pieces
            for p in range(pieces):
                length = step * (1.35 if pieces > 1 else 1.0) if p < pieces - 1 else step * 1.0
                length = max(length, step)
                t0 = p * step / L * 0.92
                start = b_origin + d * (t0 * L)
                sag0 = (-spec["droop"] * t0 ** 1.6 + spec["upturn"] * t0 ** 3.0) * L
                start += Vector((0.0, 0.0, sag0))
                for roll in rolls:
                    add_card(tb, start, d, length, roll, rows[(wi + bi + p) % len(rows)],
                             (b_origin, L, spec["droop"], spec["upturn"], t0), segs, fold, wind, (1.0, 1.15, 1.5)[lod])

    # the top: upright cards round the leader
    top = common.eval_polyline(ctrl, 0.985)
    tip_len = min(2.2, 0.11 * H)
    n_top = (3, 2, 2)[lod]
    for k in range(n_top):
        tilt = Vector((math.cos(k * 2.1), math.sin(k * 2.1), 0.0)) * 0.12
        d = (Vector((0.0, 0.0, 1.0)) + tilt).normalized()
        start = top - Vector((0.0, 0.0, tip_len * 0.75))
        add_card(tb, start, d, tip_len, k * math.pi / n_top, rows[0], (start, tip_len, 0.0, 0.0, 0.0),
                 (2 if lod < 2 else 1), 0.0, (0.7, 1.0, 0.9, start - Vector((0.0, 0.0, 1.0))))
    return tb


def materials():
    out = {}
    for name, rgb in (("trunk", (0.09, 0.08, 0.07)), ("needles", (0.12, 0.16, 0.08))):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1.0)
        out[name] = m
    return out


def export_glb(ob, path):
    """As tools/P141_Foliage_WaveOne/trees/make.py: Y up, normals, UVs, the wind colours, material names only."""
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_normals=True, export_texcoords=True,
                              export_vertex_color="ACTIVE", export_materials="EXPORT", export_image_format="NONE",
                              export_extras=False, export_cameras=False, export_lights=False, export_animations=False,
                              export_skins=False, export_morph=False)


def main():
    only = parse_args()
    make = {}
    info_path = OUT / "trees.json"
    info = {e["id"]: e for e in json.loads(info_path.read_text(encoding="utf-8"))}
    order = list(info)
    for tid, spec in SPECIES.items():
        if only and tid not in only:
            continue
        t0 = time.time()
        lods, bounds = {}, None
        for lod in (0, 1, 2):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            tb = build(tid, spec, lod)
            ob = tb.build_object(f"{tid}_lod{lod}", bpy.context.scene.collection, materials())
            fname = f"{tid}.glb" if lod == 0 else f"{tid}_lod{lod}.glb"
            export_glb(ob, OUT / fname)
            lods[f"lod{lod}"] = {"file": fname, "triangles": len(ob.data.loop_triangles), "vertices": len(ob.data.vertices)}
            if lod == 0:
                vs = [v.co for v in ob.data.vertices]
                bounds = {"width_m": round(max(p.x for p in vs) - min(p.x for p in vs), 2),
                          "depth_m": round(max(p.y for p in vs) - min(p.y for p in vs), 2),
                          "height_m": round(max(p.z for p in vs), 2), "min_z_m": round(min(p.z for p in vs), 2)}
        entry = dict(info.get(tid, {"id": tid}))
        entry.update({"id": tid, "lods": lods, "bounds": bounds,
                      "collision_capsule": {"radius_m": spec["trunk_r"], "height_m": spec["col_h"]},
                      "slots": list(common.SLOT_LIST), "foliage": "cards", "atlas": CARDS["atlas"]})
        info[tid] = entry
        make[tid] = lods
        print(f"CARDTREE {tid}: LOD0={lods['lod0']['triangles']} LOD1={lods['lod1']['triangles']} "
              f"LOD2={lods['lod2']['triangles']} tris | {bounds['width_m']}x{bounds['depth_m']}x{bounds['height_m']} m "
              f"in {time.time() - t0:.1f}s", flush=True)
    info_path.write_text(json.dumps([info[k] for k in order], indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"CARDTREES done: {len(make)}", flush=True)


main()
