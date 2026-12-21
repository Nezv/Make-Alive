"""Blender (background): Poly Haven's three pine_tree_01 variants as Make Alive card trees (P335).

    blender -b --factory-startup --python tools/P141_Foliage_WaveFour/pine_card_trees.py -- [--only pine_01_a]
    (make the trunks first: tools/P141_Foliage_WaveFour/extract_trunks.py)

Writes assets/trees/pine_01_{a,b,c}[_lod1|_lod2].glb and appends their entries to assets/trees/trees.json (existing
entries are left untouched). Same format as tools/P141_Foliage_WaveThree/card_trees.py: one mesh, slots `trunk` +
`needles`, folded card boughs textured by assets/trees/cards/T_Pine_Cards_CA.png (cards_pine.json rows), wind
vertex colours through tools/P141_Foliage_WaveOne/trees/common.py. The trunk is Poly Haven's own decimated trunk
(extract_trunks.py: real lean, root flare and UVs); boughs are attached to its measured axis so the crown follows the
trunk's actual bend.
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

# the card trees have two slots, `trunk` and `needles`: build_object and add_bark_tube read these module globals.
# Not "bark": the game's corridor trees (MACityCorridorProps.cpp TreeSlotKey) paint any slot named so flat grey.
common.SLOT_LIST = ["trunk", "needles"]
common.SLOT_IDX = {"trunk": 0, "bark": 0, "needles": 1}

OUT = ROOT / "assets/trees"
TRUNKS = ROOT / "work/gated/P335/trunks"
CARDS = json.loads((OUT / "cards/cards_pine.json").read_text(encoding="utf-8"))
ROWS = {s["id"]: s for s in CARDS["sprays"]}
SPRAY_ASPECT = 0.62  # card width / card length (the atlas rows are 1.24 x 0.62 m)

WIND_CHANNELS = {
    "R": "trunk_sway (height^1.75, 0 at roots)",
    "G": "branch_flex (radial limb/bough bend)",
    "B": "foliage_flutter (outer cluster micro-motion)",
    "A": "cluster_phase (per-bough async phase 0..1)",
}

# Crown proportions follow work/gated/P335/analyze.txt (crown start, needle reach, height of each Poly Haven variant).
# H: target height (source heights 20.32 / 14.79 / 17.46 m; a brought under 20 m)
# crown: (bottom, top) as fractions of H; radius: longest bough; taper/bulge: crown envelope
# whorls/boughs per LOD; pitch: bough angle at the bottom and the top in degrees; droop/upturn parts of length
SPECIES = {
    "pine_01_a": dict(H=19.35, col_r=0.30, col_h=5.8, crown=(0.295, 0.992), radius=4.25, taper=0.68, bulge=0.52,
                      whorls=(14, 10, 8), boughs=(7, 6, 5), pitch=(-7.0, 25.0), droop=0.16, upturn=0.16,
                      rows=("frond", "bough"), seed=1101),
    "pine_01_b": dict(H=14.79, col_r=0.28, col_h=4.7, crown=(0.31, 0.992), radius=4.05, taper=0.76, bulge=0.34,
                      whorls=(13, 9, 8), boughs=(7, 5, 5), pitch=(-5.0, 26.0), droop=0.15, upturn=0.14,
                      rows=("frond", "bough"), seed=1202),
    "pine_01_c": dict(H=17.46, col_r=0.30, col_h=4.5, crown=(0.25, 0.992), radius=4.15, taper=0.74, bulge=0.42,
                      whorls=(13, 9, 8), boughs=(7, 5, 5), pitch=(-8.0, 24.0), droop=0.17, upturn=0.16,
                      rows=("frond", "bough"), seed=1303),
}


def parse_args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = None
    for k, v in zip(a[::2], a[1::2]):
        if k == "--only":
            only = v.split(",")
    return only


def load_trunk(variant, lod):
    data = json.loads((TRUNKS / f"{variant}_lod{lod}.json").read_text(encoding="utf-8"))
    return data


def axis_at(trunk, z):
    """(x, y, r) of the trunk at height z, interpolated from extract_trunks.py's slice samples."""
    ax = trunk["axis"]
    if z <= ax[0][0]:
        return ax[0][1], ax[0][2], ax[0][3]
    if z >= ax[-1][0]:
        z0, x0, y0, r0 = ax[-2]
        z1, x1, y1, r1 = ax[-1]
        t = (z - z1) / max(z1 - z0, 1e-4)
        return x1 + (x1 - x0) * t, y1 + (y1 - y0) * t, max(0.02, r1 + (r1 - r0) * t)
    lo, hi = 0, len(ax) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ax[mid][0] <= z:
            lo = mid
        else:
            hi = mid
    z0, x0, y0, r0 = ax[lo]
    z1, x1, y1, r1 = ax[hi]
    t = (z - z0) / max(z1 - z0, 1e-4)
    return x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r0 + (r1 - r0) * t


def add_trunk_geometry(tb, trunk):
    """The decimated Poly Haven trunk into the TreeBuilder: slot `trunk`, its own UVs, bark wind weights (all 0)."""
    bm = tb.bm
    verts = []
    for x, y, z in trunk["verts"]:
        v = bm.verts.new((x, y, z))
        tb._set_vert_meta(v, 0.0, 0.0, 0.0, None, 0.0)
        verts.append(v)
    mat_i = common.SLOT_IDX["trunk"]
    for tri, uvc in zip(trunk["tris"], trunk["uvs"]):
        f = bm.faces.new([verts[i] for i in tri])
        f.material_index = mat_i
        f.smooth = True
        for lp, uv in zip(f.loops, uvc):
            lp[tb.uv_layer].uv = (uv[0], uv[1])


def envelope(spec, wf):
    return spec["radius"] * max(0.20, (1.0 - wf) ** spec["taper"]) * (1.0 + spec["bulge"] * math.sin(math.pi * wf)) \
        / (1.0 + spec["bulge"] * 0.5)


def add_card(tb, origin, d, length, roll, row, bough, segs, fold, wind, widen=1.0):
    """One folded strip from `origin` along `d` (the P325 card recipe, uv-mapped to a pine atlas row)."""
    up = Vector((0.0, 0.0, 1.0))
    right = d.cross(up)
    right = right.normalized() if right.length > 1e-4 else Vector((1.0, 0.0, 0.0))
    normal = right.cross(d).normalized()
    if normal.z < 0.0:
        normal, right = -normal, -right
    c, s = math.cos(roll), math.sin(roll)
    right, normal = right * c + normal * s, normal * c - right * s
    width = length * SPRAY_ASPECT * widen * (1.0 + 0.4 * max(0.0, 1.0 - length / 2.0))
    b_origin, b_len, droop, upturn, t0 = bough
    w0, w1, phase, crown = wind
    spray = ROWS[row]
    u0, u1, v0, v1 = spray["base_u"], spray["tip_u"], spray["v0"], spray["v1"]
    columns = ((-0.5, 1.0 - v0), (0.0, 1.0 - (v0 + v1) * 0.5), (0.5, 1.0 - v1)) if fold \
        else ((-0.5, 1.0 - v0), (0.5, 1.0 - v1))
    sections = []
    for k in range(segs + 1):
        t = k / segs
        tb_along = min(1.0, t0 + t * length / max(b_len, 1e-3))
        sag = Vector((0.0, 0.0, (-droop * tb_along ** 1.6 + upturn * tb_along ** 3.0) * b_len))
        sag -= Vector((0.0, 0.0, (-droop * t0 ** 1.6 + upturn * t0 ** 3.0) * b_len))
        centre = origin + d * (t * length) + sag
        bw = w0 + (w1 - w0) * tb_along
        fw = 0.35 + 0.65 * t
        row_verts = []
        for across, v in columns:
            edge = abs(across) * 2.0
            p = centre + right * (across * width * (0.55 + 0.45 * min(1.0, t * 3.0)))
            p -= normal * (fold * width * edge)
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


def build(tid, spec, lod, trunk):
    tb = common.TreeBuilder(tid, spec["H"], lod=lod, seed=spec["seed"])
    rng = tb.rng
    H = spec["H"]
    tb.trunk_radius_base = spec["col_r"]
    tb.trunk_col_height = spec["col_h"]
    add_trunk_geometry(tb, trunk)

    whorls, per_whorl = spec["whorls"][lod], spec["boughs"][lod]
    c0, c1 = spec["crown"]
    rows = spec["rows"]
    for wi in range(whorls):
        wf = wi / max(1, whorls - 1)
        fh = c0 + (c1 - c0) * (wf ** 0.95)
        z = fh * H
        ax, ay, ar = axis_at(trunk, z)
        origin = Vector((ax, ay, z))
        crown = Vector((ax, ay, z - 0.14 * H))
        base_len = envelope(spec, wf)
        pitch_deg = spec["pitch"][0] + (spec["pitch"][1] - spec["pitch"][0]) * wf
        n_b = max(3, int(round(per_whorl * (1.0 - 0.15 * wf))))
        for bi in range(n_b):
            yaw = wi * 2.39996 + bi / n_b * math.tau + rng.uniform(-0.25, 0.25)  # golden angle between whorls
            pitch = math.radians(pitch_deg + rng.uniform(-6.0, 6.0))
            horiz = Vector((math.cos(yaw), math.sin(yaw), 0.0))
            d = (horiz * math.cos(pitch) + Vector((0.0, 0.0, math.sin(pitch)))).normalized()
            L = base_len * rng.uniform(0.85, 1.12)
            b_origin = origin + horiz * (ar * 0.72 + 0.04) + Vector((0.0, 0.0, rng.uniform(-0.04, 0.04) * H / whorls * 4))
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
                             (b_origin, L, spec["droop"], spec["upturn"], t0), segs, fold, wind, (1.18, 1.3, 2.0)[lod])

    # the top: upright cards round the leader
    tz = 0.985 * H
    tx, ty, _ = axis_at(trunk, tz)
    top = Vector((tx, ty, tz))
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
        variant = tid.rsplit("_", 1)[1]
        t0 = time.time()
        lods, bounds = {}, None
        for lod in (0, 1, 2):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            trunk = load_trunk(variant, lod)
            tb = build(tid, spec, lod, trunk)
            ob = tb.build_object(f"{tid}_lod{lod}", bpy.context.scene.collection, materials())
            # Blender 5.3's BMesh.to_mesh clamps material_index to the mesh's (still empty) slot list, so every
            # face comes out as slot 0; restore the two slots (trunk faces were added first, cards after).
            n_trunk_polys = len(trunk["tris"])
            for pi, poly in enumerate(ob.data.polygons):
                poly.material_index = 0 if pi < n_trunk_polys else 1
            ob.data.update()
            fname = f"{tid}.glb" if lod == 0 else f"{tid}_lod{lod}.glb"
            export_glb(ob, OUT / fname)
            lods[f"lod{lod}"] = {"file": fname, "triangles": len(ob.data.loop_triangles), "vertices": len(ob.data.vertices)}
            if lod == 0:
                vs = [v.co for v in ob.data.vertices]
                bounds = {"width_m": round(max(p.x for p in vs) - min(p.x for p in vs), 2),
                          "depth_m": round(max(p.y for p in vs) - min(p.y for p in vs), 2),
                          "height_m": round(max(p.z for p in vs), 2), "min_z_m": round(min(p.z for p in vs), 2)}
        entry = {"id": tid, "lods": lods, "bounds": bounds,
                 "collision_capsule": {"radius_m": spec["col_r"], "height_m": spec["col_h"]},
                 "slots": list(common.SLOT_LIST), "wind_channels": WIND_CHANNELS,
                 "foliage": "cards", "atlas": CARDS["atlas"], "source": "Poly Haven pine_tree_01 (CC0)"}
        info[tid] = entry
        if tid not in order:
            order.append(tid)
        make[tid] = lods
        print(f"PINE {tid}: LOD0={lods['lod0']['triangles']} LOD1={lods['lod1']['triangles']} "
              f"LOD2={lods['lod2']['triangles']} tris | {bounds['width_m']}x{bounds['depth_m']}x{bounds['height_m']} m "
              f"(min_z {bounds['min_z_m']}) in {time.time() - t0:.1f}s", flush=True)
    info_path.write_text(json.dumps([info[k] for k in order], indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"PINETREES done: {len(make)}", flush=True)


main()
