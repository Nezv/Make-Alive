"""Shared tree geometry kit (S051): organic bark tubes, layered conifer bough sprays, full-volume LOD2
conifer skirts, multi-scale scalloped broadleaf foliage tufts, outward crown normal blending, and
per-vertex RGBA wind weight baking for GPU World Position Offset (WPO).

Coordinates inside Blender: metres, Z up, trunk base at (0, 0, 0) with root skirt down to z = -0.35 m so trees
never float on sloped terrain. Exported to glTF 2.0 (Y up), which Unreal 5.8 imports straight into Z-up cm.

Vertex Color (`WindWeights`, exported as COLOR_0):
  R: Trunk sway weight (0 at roots -> 1 at crown tip, height^1.75)
  G: Branch flex weight (0 on trunk axis -> 1 at outer limb/bough tips)
  B: Foliage flutter weight (0 on bark -> 0.35..1.0 on outer foliage tips)
  A: Per-branch/cluster phase offset (0..1) so boughs and leaf clusters move asynchronously
"""
import hashlib
import math
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

# Grey-model material slots (SPECS 6.1): clean value separation so silhouettes & depth read well day or night.
# slot -> (linear_rgb, roughness, metallic)
SLOTS = {
    "bark": ((0.085, 0.082, 0.078), 0.92, 0.0),
    "foliage_dark": ((0.145, 0.148, 0.146), 0.87, 0.0),
    "foliage_light": ((0.275, 0.278, 0.274), 0.81, 0.0),
}
SLOT_LIST = list(SLOTS.keys())
SLOT_IDX = {name: i for i, name in enumerate(SLOT_LIST)}


def hash01(seed_val):
    """Deterministic float in [0, 1) from any hashable value."""
    h = hashlib.md5(str(seed_val).encode("utf-8")).digest()
    return int.from_bytes(h[:4], "little") / 4294967296.0


def smooth_noise3(x, y, z, seed=0.0):
    """Smooth 3-octave deterministic trigonometric noise in [-1, 1]."""
    s = seed * 17.31
    v1 = (math.sin(x * 1.7 + s) * math.cos(y * 1.9 - s * 0.7) * math.sin(z * 1.5 + s * 0.3)
          + math.cos(x * 1.3 - y * 1.1 + s * 0.5) * math.sin(z * 2.1 + x * 0.8)) * 0.5
    v2 = (math.sin(x * 3.5 - z * 2.9 + s * 1.3) * math.cos(y * 3.7 + x * 1.4)) * 0.35
    v3 = (math.cos(x * 7.1 + y * 6.3 - z * 5.9 + s * 2.1)) * 0.15
    return max(-1.0, min(1.0, v1 + v2 + v3))


def eval_polyline(pts, t):
    """Evaluate a Catmull-Rom-smoothed 3D curve at t in [0, 1]."""
    n = len(pts)
    if n == 1:
        return pts[0].copy()
    u = max(0.0, min(1.0, t)) * (n - 1)
    i = min(int(u), n - 2)
    f = u - i
    p0 = pts[max(0, i - 1)]
    p1 = pts[i]
    p2 = pts[i + 1]
    p3 = pts[min(n - 1, i + 2)]
    f2 = f * f
    f3 = f2 * f
    return 0.5 * ((2.0 * p1)
                  + (-p0 + p2) * f
                  + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * f2
                  + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * f3)


def ortho_frame(tangent, prev_side=None):
    """Parallel-transported orthonormal frame (side, up) perpendicular to tangent."""
    t = tangent.normalized()
    if prev_side is None:
        ref = Vector((1.0, 0.0, 0.0)) if abs(t.x) < 0.85 else Vector((0.0, 1.0, 0.0))
        side = (ref - t * ref.dot(t)).normalized()
    else:
        side = prev_side - t * prev_side.dot(t)
        if side.length < 1e-5:
            ref = Vector((1.0, 0.0, 0.0)) if abs(t.x) < 0.85 else Vector((0.0, 1.0, 0.0))
            side = (ref - t * ref.dot(t)).normalized()
        else:
            side.normalize()
    up = t.cross(side).normalized()
    return side, up


class TreeBuilder:
    """Accumulates bark & foliage geometry with per-vertex wind metadata and custom crown normals."""

    def __init__(self, tree_id, height_hint, lod=0, seed=1):
        self.tree_id = tree_id
        self.height_hint = height_hint
        self.lod = lod
        self.seed = seed
        self.rng = random.Random(seed)
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.wind_layer = self.bm.verts.layers.float_vector.new("wind_rgb")
        self.phase_layer = self.bm.verts.layers.float.new("wind_a")
        self.crown_layer = self.bm.verts.layers.float_vector.new("crown_ref")
        self.blend_layer = self.bm.verts.layers.float.new("normal_blend")
        self.trunk_radius_base = 0.25
        self.trunk_col_height = 3.5

    def _set_vert_meta(self, v, branch_w, flutter_w, phase, crown_center=None, normal_blend=0.0):
        v[self.wind_layer] = Vector((0.0, max(0.0, min(1.0, branch_w)), max(0.0, min(1.0, flutter_w))))
        v[self.phase_layer] = max(0.0, min(1.0, phase))
        if crown_center is not None:
            v[self.crown_layer] = Vector(crown_center)
            v[self.blend_layer] = normal_blend
        else:
            v[self.crown_layer] = Vector((0.0, 0.0, 0.0))
            v[self.blend_layer] = 0.0

    def add_bark_tube(self, points, radii, sides=8, root_flare=0.0, flare_lobes=5,
                      bark_rough=0.04, branch_w0=0.0, branch_w1=0.0, phase=0.0,
                      cap_base=True, cap_tip=True, uv_scale=1.0):
        """Tapered organic trunk or branch tube along 3D spline points."""
        pts = [Vector(p) for p in points]
        n_rings = len(pts)
        rings = []
        side = None
        arc = [0.0]
        for i in range(1, n_rings):
            arc.append(arc[-1] + (pts[i] - pts[i - 1]).length)
        total_len = max(arc[-1], 1e-4)
        phase_ang = self.rng.uniform(0.0, math.tau)

        for i in range(n_rings):
            t = arc[i] / total_len
            if i == 0:
                tang = pts[1] - pts[0]
            elif i == n_rings - 1:
                tang = pts[-1] - pts[-2]
            else:
                tang = pts[i + 1] - pts[i - 1]
            if tang.length < 1e-6:
                tang = Vector((0.0, 0.0, 1.0))
            side, up = ortho_frame(tang, side)
            r = radii[i]
            bw = branch_w0 + (branch_w1 - branch_w0) * (t ** 1.35)
            ring = []
            for k in range(sides):
                ang = math.tau * k / sides
                rad = r
                if root_flare > 0.0 and pts[i].z < 1.35:
                    fz = max(0.0, 1.0 - max(0.0, pts[i].z) / 1.35)
                    lobe = 0.5 + 0.5 * math.cos(flare_lobes * ang + phase_ang + pts[i].z * 0.4)
                    rad *= 1.0 + root_flare * (fz ** 1.9) * (0.35 + 0.65 * (lobe ** 1.5))
                if bark_rough > 0.0:
                    nval = smooth_noise3(math.cos(ang) * 1.4, math.sin(ang) * 1.4, arc[i] * 0.9, self.seed + phase * 11.0)
                    rad *= 1.0 + bark_rough * nval
                p = pts[i] + (side * math.cos(ang) + up * math.sin(ang)) * rad
                v = self.bm.verts.new(p)
                self._set_vert_meta(v, bw, 0.0, phase, None, 0.0)
                ring.append(v)
            rings.append((ring, arc[i], r))

        mat_i = SLOT_IDX["bark"]
        for i in range(n_rings - 1):
            r0, a0, rad0 = rings[i]
            r1, a1, rad1 = rings[i + 1]
            circ = max(math.tau * 0.5 * (rad0 + rad1), 0.15)
            for k in range(sides):
                kn = (k + 1) % sides
                f = self.bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.material_index = mat_i
                f.smooth = True
                u0 = (k / sides) * circ * uv_scale
                u1 = ((k + 1) / sides) * circ * uv_scale
                v0 = a0 * uv_scale
                v1 = a1 * uv_scale
                for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    lp[self.uv_layer].uv = uv

        if cap_base and sides >= 3:
            f = self.bm.faces.new(list(reversed(rings[0][0])))
            f.material_index = mat_i
            f.smooth = False
        if cap_tip and sides >= 3:
            f = self.bm.faces.new(rings[-1][0])
            f.material_index = mat_i
            f.smooth = True

    def add_conifer_frond(self, origin, direction, length, width, thickness, droop=0.22,
                          upturn=0.10, slot="foliage_light", branch_w0=0.25, branch_w1=0.92,
                          flutter_base=0.40, phase=0.5, crown_ref=None):
        """Sculpted 3D organic conifer needle-bough pad: scalloped side profile, cambered dome,
        drooping mid-span and upturned feathery tip."""
        d = Vector(direction).normalized()
        world_up = Vector((0.0, 0.0, 1.0))
        right = d.cross(world_up)
        if right.length < 1e-4:
            right = Vector((1.0, 0.0, 0.0))
        else:
            right.normalize()
        up = right.cross(d).normalized()
        if up.z < 0.0:
            up = -up
            right = -right

        if self.lod == 0:
            profile = [
                (0.00, 0.30, 0.62),
                (0.24, 1.00, 1.00),
                (0.50, 0.78, 0.88),
                (0.75, 0.84, 0.76),
                (1.00, 0.00, 0.00),
            ]
        else:
            profile = [
                (0.00, 0.34, 0.65),
                (0.36, 1.00, 1.00),
                (0.72, 0.72, 0.74),
                (1.00, 0.00, 0.00),
            ]

        n_sec = len(profile)
        sections = []
        ref = Vector(crown_ref) if crown_ref is not None else (origin - Vector((0, 0, length * 0.35)))
        seed_f = self.seed * 3.1 + phase * 43.7

        for t, wf, hf in profile:
            z_off = -droop * length * (t ** 1.4) + upturn * length * (t ** 3.1)
            center = origin + d * (t * length) + Vector((0.0, 0.0, z_off))
            bw = branch_w0 + (branch_w1 - branch_w0) * t
            fw = flutter_base + (1.0 - flutter_base) * (t ** 0.85)

            if wf <= 1e-4:
                v = self.bm.verts.new(center)
                self._set_vert_meta(v, bw, min(1.0, fw * 1.1), phase, ref, 0.52)
                sections.append([v])
                continue

            n_l = smooth_noise3(center.x * 1.3, center.y * 1.3, center.z * 1.3, seed_f)
            n_r = smooth_noise3(center.x * 1.3 + 4.1, center.y * 1.3, center.z * 1.3, seed_f)
            wl = width * 0.5 * wf * (1.0 + 0.18 * n_l)
            wr = width * 0.5 * wf * (1.0 + 0.18 * n_r)
            ht = thickness * 0.66 * hf * (1.0 + 0.14 * n_l)
            hb = thickness * 0.42 * hf
            edge_drop = -0.22 * thickness * hf

            p_top = center + up * ht
            p_right = center + right * wr + up * edge_drop
            p_bot = center - up * hb
            p_left = center - right * wl + up * edge_drop

            ring = []
            for p, edge_boost in ((p_top, 0.9), (p_right, 1.15), (p_bot, 0.85), (p_left, 1.15)):
                v = self.bm.verts.new(p)
                self._set_vert_meta(v, bw, min(1.0, fw * edge_boost), phase, ref, 0.52)
                ring.append(v)
            sections.append(ring)

        mat_i = SLOT_IDX[slot]
        r0 = sections[0]
        f0 = self.bm.faces.new((r0[0], r0[3], r0[2], r0[1]))
        f0.material_index = mat_i
        f0.smooth = True

        for i in range(n_sec - 1):
            a, b = sections[i], sections[i + 1]
            t0, t1 = profile[i][0], profile[i + 1][0]
            if len(b) == 1:
                tip = b[0]
                for k in range(4):
                    kn = (k + 1) % 4
                    f = self.bm.faces.new((a[k], a[kn], tip))
                    f.material_index = mat_i
                    f.smooth = True
                    for lp, uv in zip(f.loops, [(k * 0.25, t0), ((k + 1) * 0.25, t0), ((k + 0.5) * 0.25, t1)]):
                        lp[self.uv_layer].uv = uv
            else:
                for k in range(4):
                    kn = (k + 1) % 4
                    f = self.bm.faces.new((a[k], a[kn], b[kn], b[k]))
                    f.material_index = mat_i
                    f.smooth = True
                    for lp, uv in zip(f.loops, [(k * 0.25, t0), ((k + 1) * 0.25, t0), ((k + 1) * 0.25, t1), (k * 0.25, t1)]):
                        lp[self.uv_layer].uv = uv

    def add_compound_bough(self, origin, direction, length, width, thickness, droop=0.22,
                           upturn=0.10, branch_w0=0.22, branch_w1=0.92, phase=0.5,
                           crown_ref=None, dark_under=True, side_fronds=True):
        """Full conifer bough spray: main central frond + drooping angled lateral fronds + dark shadow under-frond."""
        d = Vector(direction).normalized()
        world_up = Vector((0.0, 0.0, 1.0))
        right = d.cross(world_up)
        if right.length < 1e-4:
            right = Vector((1.0, 0.0, 0.0))
        else:
            right.normalize()
        up = right.cross(d).normalized()
        if up.z < 0.0:
            up = -up
            right = -right

        self.add_conifer_frond(
            origin, d, length, width, thickness, droop=droop, upturn=upturn,
            slot="foliage_light", branch_w0=branch_w0, branch_w1=branch_w1,
            flutter_base=0.40, phase=phase, crown_ref=crown_ref,
        )

        if dark_under and self.lod <= 1 and length > 0.65:
            under_orig = origin + d * (length * 0.06) - up * (thickness * 0.42)
            under_dir = (d - Vector((0.0, 0.0, 0.18))).normalized()
            self.add_conifer_frond(
                under_orig, under_dir, length * 0.80, width * 0.88, thickness * 0.88,
                droop=droop * 1.18, upturn=upturn * 0.4, slot="foliage_dark",
                branch_w0=branch_w0, branch_w1=branch_w1 * 0.85,
                flutter_base=0.32, phase=(phase + 0.17) % 1.0, crown_ref=crown_ref,
            )

        if side_fronds and self.lod <= 1 and length > 0.80:
            frac, l_mul, w_mul, deg = (0.30, 0.70, 0.82, 34.0) if self.lod == 0 else (0.34, 0.64, 0.80, 34.0)
            for sign in (-1.0, 1.0):
                ang = math.radians(deg * sign + self.rng.uniform(-7.0, 7.0))
                sub_dir = (d * math.cos(ang) + right * math.sin(ang) + up * self.rng.uniform(-0.12, 0.06)).normalized()
                z_drop = -droop * length * (frac ** 1.4)
                sub_orig = origin + d * (length * frac) + right * (sign * width * 0.14) + Vector((0, 0, z_drop))
                sub_phase = (phase + 0.13 * sign + frac * 0.2) % 1.0
                self.add_conifer_frond(
                    sub_orig, sub_dir, length * l_mul, width * w_mul, thickness * 0.78,
                    droop=droop * 0.90, upturn=upturn * 1.05,
                    slot="foliage_dark" if self.lod == 0 else "foliage_light",
                    branch_w0=branch_w0 + (branch_w1 - branch_w0) * frac,
                    branch_w1=min(1.0, branch_w1 * 1.05),
                    flutter_base=0.52, phase=sub_phase, crown_ref=crown_ref,
                )

    def add_conifer_skirt_tier(self, center, r_top, r_bot, height, lobes=7, jag=0.28,
                               slot="foliage_light", branch_w0=0.25, branch_w1=0.90,
                               phase=0.5, crown_ref=None):
        """Full-volume irregular jagged conifer bough skirt tier — ideal for lush LOD2 silhouettes
        and dense inner conifer core volume without thin gaps!"""
        c = Vector(center)
        n = lobes * 2  # alternating outer bough tips & inner notches
        ref = Vector(crown_ref) if crown_ref is not None else (c - Vector((0, 0, height * 0.4)))
        ang_off = phase * math.tau
        ring_top, ring_mid, ring_bot = [], [], []

        for k in range(n):
            ang = ang_off + math.tau * k / n
            is_tip = (k % 2 == 0)
            # Irregular bough reach per lobe
            jitter = 0.85 + 0.30 * hash01((self.seed, round(c.z, 2), k))
            lobe_mul = (1.0 + jag * 0.65) * jitter if is_tip else (1.0 - jag * 0.85) * jitter
            hx, hy = math.cos(ang), math.sin(ang)

            rt = max(0.06, r_top * (0.90 + 0.20 * (1.0 if is_tip else 0.0)))
            rm = max(0.10, (r_top * 0.38 + r_bot * 0.62) * lobe_mul)
            rb = max(0.12, r_bot * lobe_mul)
            z_drop = -0.18 * height * (1.0 if is_tip else 0.25)

            vt = self.bm.verts.new(c + Vector((hx * rt, hy * rt, height)))
            vm = self.bm.verts.new(c + Vector((hx * rm, hy * rm, height * 0.45)))
            vb = self.bm.verts.new(c + Vector((hx * rb, hy * rb, z_drop)))

            self._set_vert_meta(vt, branch_w0, 0.35, phase, ref, 0.60)
            self._set_vert_meta(vm, (branch_w0 + branch_w1) * 0.5, 0.60, phase, ref, 0.60)
            self._set_vert_meta(vb, branch_w1, 0.90 if is_tip else 0.65, phase, ref, 0.60)
            ring_top.append(vt)
            ring_mid.append(vm)
            ring_bot.append(vb)

        # Recessed bottom center vertex so underside is closed
        v_under = self.bm.verts.new(c + Vector((0.0, 0.0, height * 0.15)))
        self._set_vert_meta(v_under, branch_w0, 0.25, phase, ref, 0.40)

        mat_i = SLOT_IDX[slot]
        mat_dark = SLOT_IDX["foliage_dark"]
        for k in range(n):
            kn = (k + 1) % n
            f1 = self.bm.faces.new((ring_top[k], ring_mid[k], ring_mid[kn], ring_top[kn]))
            f1.material_index = mat_i
            f1.smooth = True
            f2 = self.bm.faces.new((ring_mid[k], ring_bot[k], ring_bot[kn], ring_mid[kn]))
            f2.material_index = mat_i
            f2.smooth = True
            f3 = self.bm.faces.new((ring_bot[k], v_under, ring_bot[kn]))
            f3.material_index = mat_dark
            f3.smooth = True

        # Top cap if narrow spire
        if r_top > 0.04:
            ft = self.bm.faces.new(list(reversed(ring_top)))
            ft.material_index = mat_i
            ft.smooth = True

    def add_leaf_cluster(self, center, radii, slot="foliage_light", branch_w=0.65,
                         flutter_w=0.75, phase=0.5, crown_ref=None, noise_amp=0.30,
                         flat_bottom=0.25, subdiv_override=None):
        """Sculpted organic multi-lobed foliage cluster with 3-octave lobing & outward crown normals."""
        c = Vector(center)
        rx, ry, rz = radii if isinstance(radii, (tuple, list)) else (radii, radii, radii)
        if subdiv_override is not None:
            subdiv = subdiv_override
        else:
            subdiv = 2 if self.lod == 0 else (1 if self.lod == 1 else 0)

        tmp = bmesh.new()
        bmesh.ops.create_icosphere(tmp, subdivisions=subdiv, radius=1.0)
        rot = Euler((self.rng.uniform(0, math.tau),
                     self.rng.uniform(0, math.tau),
                     self.rng.uniform(0, math.tau)), "XYZ").to_matrix()
        n_seed = self.seed * 7.3 + phase * 91.7
        ref = Vector(crown_ref) if crown_ref is not None else (c - Vector((0.0, 0.0, rz * 0.6)))

        vmap = {}
        for tv in tmp.verts:
            u = (rot @ tv.co).normalized()
            n = smooth_noise3(u.x * 1.85, u.y * 1.85, u.z * 1.85, n_seed)
            n2 = smooth_noise3(u.x * 3.6 + 2.3, u.y * 3.6 - 1.7, u.z * 3.6 + 0.9, n_seed + 5.0)
            disp = 1.0 + noise_amp * (0.68 * n + 0.32 * n2)
            lx = u.x * rx * disp
            ly = u.y * ry * disp
            lz = u.z * rz * disp
            if lz < 0.0:
                lz *= (1.0 - flat_bottom)
            pos = c + Vector((lx, ly, lz))
            nv = self.bm.verts.new(pos)
            outer_boost = 0.78 + 0.22 * max(0.0, disp - 0.7)
            self._set_vert_meta(nv, branch_w, min(1.0, flutter_w * outer_boost), phase, ref, 0.70)
            vmap[tv] = (nv, u)

        mat_i = SLOT_IDX[slot]
        for tf in tmp.faces:
            verts = [vmap[tv][0] for tv in tf.verts]
            f = self.bm.faces.new(verts)
            f.material_index = mat_i
            f.smooth = True
            for lp, tv in zip(f.loops, tf.verts):
                u = vmap[tv][1]
                lp[self.uv_layer].uv = (math.atan2(u.y, u.x) / math.tau + 0.5, u.z * 0.5 + 0.5)

        tmp.free()

    def add_foliage_bouquet(self, center, radius, height_ratio=0.72, count_lod0=6,
                            branch_w=0.68, phase=0.5, crown_ref=None, light_bias=0.55):
        """A cohesive multi-scale bouquet of overlapping organic foliage puffs (never reads as a single rock!).
        LOD0: core + satellite tufts; LOD1: tighter overlapping puffs; LOD2: merged lobed mass."""
        c = Vector(center)
        r = radius
        if self.lod == 2:
            self.add_leaf_cluster(
                c, (r * 1.18, r * 1.14, r * height_ratio * 1.10),
                slot="foliage_light", branch_w=branch_w, flutter_w=0.78,
                phase=phase, crown_ref=crown_ref, noise_amp=0.34, flat_bottom=0.28, subdiv_override=1,
            )
            return

        # Dark shadowed interior base mass
        self.add_leaf_cluster(
            c - Vector((0, 0, r * height_ratio * 0.26)),
            (r * 0.88, r * 0.84, r * height_ratio * 0.72),
            slot="foliage_dark", branch_w=branch_w * 0.82, flutter_w=0.55,
            phase=phase, crown_ref=crown_ref, noise_amp=0.32, flat_bottom=0.36, subdiv_override=1,
        )

        # Overlapping outer leaf tufts arranged around the bouquet volume
        n_tufts = count_lod0 if self.lod == 0 else max(3, count_lod0 // 2)
        for i in range(n_tufts):
            ang = phase * math.tau + i * 2.39996 + self.rng.uniform(-0.35, 0.35)
            elev = self.rng.uniform(-0.18, 0.65)
            dist = r * self.rng.uniform(0.32, 0.68)
            off = Vector((math.cos(ang) * dist, math.sin(ang) * dist, elev * r * height_ratio))
            tr = r * self.rng.uniform(0.42, 0.64)
            is_top = (off.z > -0.05 * r) and (self.rng.random() < light_bias + 0.30)
            # Use subdiv=2 on leading hero tufts at LOD0 so broadleaf crowns look sculpted, not faceted
            sd = 2 if (self.lod == 0 and i < 2) else 1
            self.add_leaf_cluster(
                c + off, (tr * 1.10, tr * 1.02, tr * height_ratio * 1.05),
                slot="foliage_light" if is_top else "foliage_dark",
                branch_w=min(1.0, branch_w + 0.14), flutter_w=0.88,
                phase=(phase + 0.17 * (i + 1)) % 1.0, crown_ref=crown_ref,
                noise_amp=0.34, flat_bottom=0.22, subdiv_override=sd,
            )

    def build_object(self, name, collection, mats):
        """Finalize vertex-color wind weights, custom outward-blended crown normals, and return Blender Object."""
        self.bm.verts.ensure_lookup_table()
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)

        max_z = max((v.co.z for v in self.bm.verts), default=1.0)
        max_z = max(max_z, 1.0)

        for v in self.bm.verts:
            h_norm = max(0.0, (v.co.z - 0.35) / max(max_z - 0.35, 0.5))
            r_sway = min(1.0, h_norm ** 1.75)
            gb = v[self.wind_layer]
            v[self.wind_layer] = Vector((r_sway, gb.y, gb.z))

        vert_wind = []
        vert_crown = []
        vert_blend = []
        for v in self.bm.verts:
            w = v[self.wind_layer]
            a = v[self.phase_layer]
            vert_wind.append((w.x, w.y, w.z, a))
            vert_crown.append(v[self.crown_layer].copy())
            vert_blend.append(v[self.blend_layer])

        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()

        me.materials.clear()
        for slot_name in SLOT_LIST:
            me.materials.append(mats[slot_name])

        col_attr = me.color_attributes.new(name="WindWeights", type="BYTE_COLOR", domain="CORNER")
        me.color_attributes.active_color = col_attr
        me.color_attributes.render_color_index = 0
        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                col_attr.data[li].color = vert_wind[vi]

        for p in me.polygons:
            p.use_smooth = True
        me.update()

        custom_normals = []
        for i, v in enumerate(me.vertices):
            gn = v.normal.copy()
            blend = vert_blend[i]
            if blend > 1e-4:
                out = v.co - vert_crown[i]
                if out.length > 1e-4:
                    out.normalize()
                    out = (out + Vector((0.0, 0.0, 0.30))).normalized()
                    n = gn * (1.0 - blend) + out * blend
                    n = n.normalized() if n.length > 1e-4 else gn
                else:
                    n = gn
            else:
                n = gn
            custom_normals.append(tuple(n))

        me.normals_split_custom_set_from_vertices(custom_normals)
        me.calc_loop_triangles()

        ob = bpy.data.objects.new(name, me)
        collection.objects.link(ob)
        return ob


def make_materials():
    """Create the 3 canonical grey-model materials (bark, foliage_dark, foliage_light)."""
    out = {}
    for name, (rgb, rough, metal) in SLOTS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        out[name] = m
    return out
