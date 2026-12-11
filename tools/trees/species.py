"""Six open-world tree species builders (S051), engineered for outskirts forests & distant skylines
(ref_ambience_night_forest_1.jpeg + ref_sod2_road.jpg) while holding crisp grey-model quality up close.

Species (6 -> clean 3x2 sheet):
  1. spruce_tall   (~17.5 m) Tall northern spruce: full drooping layered whorls + dense spire crown
  2. pine_tall     (~16.2 m) Tall Scots/Ponderosa pine: clear lower trunk + sweeping tiered conifer crown
  3. fir_dense     (~12.5 m) Dense bushy forest fir: thick lumpy low-to-top bough wall (ref_ambience_night_forest_1)
  4. oak_broad     (~13.2 m) Broadleaf woodland oak: staggered gnarled limbs + lush multi-scale billowing dome
  5. birch_slender (~11.8 m) Slender twin-stem woodland birch with delicate airy foliage sprays
  6. pine_sapling  (~5.0 m)  Lush young forest pine / underbrush bridging ground to treeline edge
"""
import math
from mathutils import Vector

import common


def _spline_samples(ctrl_pts, n_samples):
    return [common.eval_polyline(ctrl_pts, i / max(1, n_samples - 1)) for i in range(n_samples)]


def _trunk_point(pts, frac):
    return common.eval_polyline(pts, max(0.0, min(1.0, frac)))


# ------------------------------------------------------------------ 1. Tall Northern Spruce

def build_spruce_tall(lod=0, seed=101):
    """Tall northern spruce (~17.5 m): straight tapered trunk, lower dead stubs, full overlapping drooping
    whorls from 16% to crown spire — zero bare flagpole top, full-volume jagged LOD2 skirts."""
    H = 17.5
    tb = common.TreeBuilder("spruce_tall", H, lod=lod, seed=seed)
    rng = tb.rng
    tb.trunk_radius_base = 0.35
    tb.trunk_col_height = 4.0

    ctrl = [
        Vector((0.0, 0.0, -0.35)),
        Vector((0.02, -0.01, 2.2)),
        Vector((0.12, 0.08, 6.5)),
        Vector((0.04, 0.14, 11.8)),
        Vector((-0.04, 0.08, 15.6)),
        Vector((0.0, 0.05, H)),
    ]
    n_seg = 12 if lod == 0 else (8 if lod == 1 else 5)
    sides = 10 if lod == 0 else (6 if lod == 1 else 5)
    t_pts = _spline_samples(ctrl, n_seg)
    t_rads = [0.35 * ((1.0 - i / (n_seg - 1)) ** 0.92) + 0.025 for i in range(n_seg)]
    tb.add_bark_tube(t_pts, t_rads, sides=sides, root_flare=0.46, flare_lobes=5, bark_rough=0.05)

    # Lower deadwood stubs on clear trunk base (LOD0)
    if lod == 0:
        for k in range(4):
            fh = 0.09 + k * 0.022
            ang = k * 2.4 + 0.5
            base = _trunk_point(ctrl, fh)
            d = Vector((math.cos(ang), math.sin(ang), -0.28)).normalized()
            L = rng.uniform(0.6, 1.15)
            tb.add_bark_tube([base, base + d * L * 0.55, base + d * L - Vector((0, 0, 0.16))],
                             [0.052, 0.030, 0.012], sides=5, branch_w0=0.04, branch_w1=0.20,
                             phase=common.hash01(("sstub", k)))

    # LOD2: full-volume overlapping jagged conical skirts (exact silhouette & height match at ~500 tris!)
    if lod == 2:
        tiers = 7
        for ti in range(tiers):
            tf = ti / (tiers - 1)
            fh = 0.14 + tf * 0.72
            c = _trunk_point(ctrl, fh)
            env = (1.0 - tf * 0.90) ** 0.84
            r_bot = 0.45 + 2.75 * env
            r_top = r_bot * (0.28 if ti < tiers - 1 else 0.04)
            th = (H * 0.78 / tiers) * 1.42
            tb.add_conifer_skirt_tier(
                c, r_top, r_bot, th, lobes=6 if tf < 0.7 else 5, jag=0.30,
                slot="foliage_light" if ti % 2 == 0 or tf > 0.6 else "foliage_dark",
                branch_w0=0.18 + 0.45 * tf, branch_w1=0.92,
                phase=common.hash01(("spruce_l2", ti)),
                crown_ref=Vector((c.x, c.y, c.z - 0.8)),
            )
        return tb

    # LOD0 & LOD1: dense overlapping whorls (tighter spacing near upper crown so no bare pole!)
    whorls = 14 if lod == 0 else 10
    for wi in range(whorls):
        wf = wi / max(1, whorls - 1)
        # Non-linear height packing: slightly denser in upper 50% for lush spire silhouette
        fh = 0.16 + (0.81 * (wf ** 0.92))
        origin = _trunk_point(ctrl, fh)
        # Classic spruce taper: wide drooping lower skirt, continuous fuller upper cone
        env = ((1.0 - wf * 0.94) ** 0.76) * (0.90 + 0.16 * math.sin(wf * math.pi))
        base_len = (0.65 + 3.25 * env) * rng.uniform(0.92, 1.08)
        base_w = 0.72 + 1.38 * env
        base_thick = 0.38 + 0.46 * env

        if lod == 0:
            n_boughs = max(4, int(round(6.6 - 2.4 * wf)))
        else:
            n_boughs = max(4, int(round(5.4 - 1.6 * wf)))

        # Steeper droop on lower/mid whorls so boughs shingle cleanly over the gap below!
        pitch_deg = -26.0 * (1.0 - wf) + 18.0 * (wf ** 1.6)
        droop = 0.28 * (1.0 - wf * 0.75) + 0.04
        upturn = 0.12 * (1.0 - wf * 0.6)

        for bi in range(n_boughs):
            ang = wi * 1.28 + (bi / n_boughs) * math.tau + rng.uniform(-0.20, 0.20)
            b_len = base_len * rng.uniform(0.84, 1.15)
            b_pitch = math.radians(pitch_deg + rng.uniform(-5.5, 5.5))
            horiz = Vector((math.cos(ang), math.sin(ang), 0.0))
            b_dir = (horiz * math.cos(b_pitch) + Vector((0.0, 0.0, math.sin(b_pitch)))).normalized()
            b_orig = origin + horiz * (0.10 * (1.0 - wf)) + Vector((0, 0, rng.uniform(-0.18, 0.18)))
            phase = common.hash01(("spruce", wi, bi))

            tb.add_compound_bough(
                b_orig, b_dir, b_len, base_w * rng.uniform(0.88, 1.12), base_thick,
                droop=droop, upturn=upturn,
                branch_w0=0.14 + 0.25 * wf, branch_w1=0.92,
                phase=phase, crown_ref=Vector((origin.x, origin.y, origin.z - 1.2)),
                dark_under=(wf < 0.75), side_fronds=(lod == 0 and wf < 0.65),
            )

    # Full lush spire apex cluster (5 tightly clustered upward fronds wrapping the tip)
    top = _trunk_point(ctrl, 0.94)
    for k in range(5):
        ang = k * math.tau / 5.0 + 0.3
        tilt = 0.28 if k < 4 else 0.05
        d = Vector((math.cos(ang) * tilt, math.sin(ang) * tilt, 1.0)).normalized()
        tb.add_conifer_frond(
            top - Vector((0, 0, 0.45)), d, 1.65 if k == 4 else 1.35, 0.72, 0.42,
            droop=0.02, upturn=0.02, slot="foliage_light",
            branch_w0=0.70, branch_w1=1.0, flutter_base=0.68,
            phase=0.85 + k * 0.03, crown_ref=top - Vector((0, 0, 1.1)),
        )
    return tb


# ------------------------------------------------------------------ 2. Tall Woodland / Scots Pine

def build_pine_tall(lod=0, seed=202):
    """Tall Scots / Ponderosa pine (~16.2 m): tall characterful curved trunk (lower 42% clear),
    heavy spreading upper limbs wrapped in lush compound conifer bough pads + cohesive crown canopy."""
    H = 16.2
    tb = common.TreeBuilder("pine_tall", H, lod=lod, seed=seed)
    rng = tb.rng
    tb.trunk_radius_base = 0.34
    tb.trunk_col_height = 6.2

    ctrl = [
        Vector((0.0, 0.0, -0.35)),
        Vector((0.08, -0.04, 2.5)),
        Vector((0.36, 0.14, 6.4)),
        Vector((0.16, 0.30, 10.6)),
        Vector((-0.14, 0.22, 13.8)),
        Vector((-0.05, 0.15, 15.5)),
    ]
    n_seg = 12 if lod == 0 else (8 if lod == 1 else 5)
    sides = 10 if lod == 0 else (6 if lod == 1 else 5)
    t_pts = _spline_samples(ctrl, n_seg)
    t_rads = [0.34 * ((1.0 - i / (n_seg - 1)) ** 0.72) + 0.055 for i in range(n_seg)]
    tb.add_bark_tube(t_pts, t_rads, sides=sides, root_flare=0.44, flare_lobes=5, bark_rough=0.055)

    # Lower snapped bark stubs for realism
    if lod == 0:
        for k, fh in enumerate((0.27, 0.37, 0.44)):
            ang = k * 2.15 + 0.7
            base = _trunk_point(ctrl, fh)
            d = Vector((math.cos(ang), math.sin(ang), 0.04)).normalized()
            L = rng.uniform(0.65, 1.15)
            tb.add_bark_tube([base, base + d * L * 0.58, base + d * L - Vector((0, 0, 0.12))],
                             [0.068, 0.042, 0.018], sides=5, branch_w0=0.08, branch_w1=0.25,
                             phase=common.hash01(("pstub", k)))

    crown_center = Vector((0.0, 0.16, 12.2))

    # Spreading heavy pine boughs from 54% to 94% height — layered into a cohesive terraced pine crown
    limbs = [
        # (frac_h, yaw_deg, pitch_deg, limb_len, scale)
        (0.55, 32.0, 14.0, 2.7, 1.00),
        (0.57, 152.0, 10.0, 3.1, 1.02),
        (0.60, 265.0, 12.0, 3.4, 1.06),
        (0.65, 88.0, 14.0, 3.3, 1.06),
        (0.69, 212.0, 16.0, 3.2, 1.02),
        (0.73, 332.0, 18.0, 3.2, 1.04),
        (0.78, 50.0, 22.0, 2.9, 1.00),
        (0.82, 175.0, 20.0, 2.9, 0.98),
        (0.86, 295.0, 25.0, 2.7, 0.96),
        (0.90, 115.0, 30.0, 2.3, 0.92),
    ]
    if lod == 2:
        limbs = limbs[::2] + [limbs[-1]]

    for idx, (fh, yaw_d, pitch_d, limb_len, pscale) in enumerate(limbs):
        base = _trunk_point(ctrl, fh)
        yaw = math.radians(yaw_d + rng.uniform(-9.0, 9.0))
        pitch = math.radians(pitch_d + rng.uniform(-4.0, 4.0))
        d = Vector((math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch))).normalized()
        mid = base + d * (limb_len * 0.54) + Vector((0, 0, -0.22 + rng.uniform(-0.12, 0.12)))
        tip = base + d * limb_len + Vector((0, 0, 0.18))
        phase = common.hash01(("pine_limb", idx))
        l_sides = 6 if lod == 0 else (5 if lod == 1 else 4)
        r0 = 0.135 * (1.1 - fh * 0.45)
        tb.add_bark_tube([base, mid, tip], [r0, r0 * 0.65, r0 * 0.28], sides=l_sides, bark_rough=0.04,
                         branch_w0=0.10, branch_w1=0.60, phase=phase)

        # Sweeping needle frond sprays along mid-to-tip + lush multi-tuft pine bouquet (never a single UFO!)
        if lod <= 1:
            tb.add_compound_bough(
                mid, (tip - mid).normalized(), limb_len * 0.72, 1.55 * pscale, 0.62 * pscale,
                droop=0.14, upturn=0.12, branch_w0=0.42, branch_w1=0.88,
                phase=phase, crown_ref=crown_center, dark_under=True, side_fronds=(lod == 0),
            )
        tb.add_foliage_bouquet(
            tip + Vector((0, 0, 0.22)), 1.55 * pscale, height_ratio=0.52,
            count_lod0=5, branch_w=0.74, phase=(phase + 0.19) % 1.0,
            crown_ref=crown_center, light_bias=0.62,
        )

    # Cohesive umbrella crown dome bridging the top branches
    top = _trunk_point(ctrl, 0.96)
    tb.add_foliage_bouquet(
        top + Vector((0.0, 0.0, 0.55)), 2.55, height_ratio=0.56,
        count_lod0=7, branch_w=0.86, phase=0.73, crown_ref=crown_center, light_bias=0.70,
    )
    return tb


# ------------------------------------------------------------------ 3. Dense Mid-Forest Fir

def build_fir_dense(lod=0, seed=303):
    """Dense evergreen fir (~12.6 m): thick, chunky, irregular snow-forest silhouette reaching low
    to the ground — directly echoes the dense brooding conifers in ref_ambience_night_forest_1.jpeg."""
    H = 12.6
    tb = common.TreeBuilder("fir_dense", H, lod=lod, seed=seed)
    rng = tb.rng
    tb.trunk_radius_base = 0.28
    tb.trunk_col_height = 2.4

    ctrl = [
        Vector((0.0, 0.0, -0.35)),
        Vector((-0.05, 0.04, 3.2)),
        Vector((0.06, -0.03, 7.8)),
        Vector((0.0, 0.02, H)),
    ]
    n_seg = 9 if lod == 0 else (6 if lod == 1 else 5)
    sides = 8 if lod == 0 else (6 if lod == 1 else 4)
    t_pts = _spline_samples(ctrl, n_seg)
    t_rads = [0.28 * ((1.0 - i / (n_seg - 1)) ** 0.90) + 0.02 for i in range(n_seg)]
    tb.add_bark_tube(t_pts, t_rads, sides=sides, root_flare=0.36, bark_rough=0.04)

    crown_center = Vector((0.0, 0.0, H * 0.44))

    # LOD2: stacked plump jagged skirts from ground to crown apex
    if lod == 2:
        tiers = 6
        for ti in range(tiers):
            tf = ti / (tiers - 1)
            fh = 0.08 + tf * 0.80
            c = _trunk_point(ctrl, fh)
            env = ((1.0 - tf * 0.88) ** 0.65) * (0.90 + 0.22 * math.sin(tf * math.pi))
            r_bot = 0.55 + 2.45 * env
            r_top = r_bot * (0.34 if ti < tiers - 1 else 0.06)
            th = (H * 0.90 / tiers) * 1.48
            tb.add_conifer_skirt_tier(
                c, r_top, r_bot, th, lobes=6 if tf < 0.7 else 5, jag=0.26,
                slot="foliage_light" if ti % 2 == 0 or tf > 0.55 else "foliage_dark",
                branch_w0=0.18 + 0.48 * tf, branch_w1=0.90,
                phase=common.hash01(("fir_l2", ti)), crown_ref=crown_center,
            )
        return tb

    # LOD0 & LOD1: chunky overlapping bough tiers + nestled organic needle-clump puffs right up to the spire
    tiers = 13 if lod == 0 else 9
    for ti in range(tiers):
        tf = ti / max(1, tiers - 1)
        fh = 0.08 + (0.85 * (tf ** 0.92))
        orig = _trunk_point(ctrl, fh)
        env = ((1.0 - tf * 0.90) ** 0.64) * (0.90 + 0.18 * math.sin(tf * math.pi))
        r_reach = 0.56 + 2.40 * env
        n_b = max(4, int(round((6.2 if lod == 0 else 4.8) - 1.6 * tf)))

        for bi in range(n_b):
            ang = ti * 1.42 + (bi / n_b) * math.tau + rng.uniform(-0.24, 0.24)
            horiz = Vector((math.cos(ang), math.sin(ang), 0.0))
            pitch = math.radians(-20.0 * (1.0 - tf) + 16.0 * (tf ** 1.4) + rng.uniform(-5.0, 5.0))
            b_dir = (horiz * math.cos(pitch) + Vector((0, 0, math.sin(pitch)))).normalized()
            phase = common.hash01(("fir", ti, bi))

            tb.add_compound_bough(
                orig + Vector((0, 0, rng.uniform(-0.16, 0.16))), b_dir,
                r_reach * rng.uniform(0.86, 1.16),
                0.78 + 1.05 * env, 0.42 + 0.36 * env,
                droop=0.22 * (1.0 - tf * 0.7) + 0.04, upturn=0.08,
                branch_w0=0.16 + 0.26 * tf, branch_w1=0.90,
                phase=phase, crown_ref=Vector((orig.x, orig.y, orig.z - 0.9)),
                dark_under=(tf < 0.70), side_fronds=False,
            )

            # Chunky irregular foliage puff sitting on the bough shoulder (gives ref_ambience_night_forest_1 volume!)
            if (bi + ti) % 2 == 0 and tf < 0.88:
                clump_pos = orig + b_dir * (r_reach * 0.56) + Vector((0, 0, 0.12))
                cr = 0.52 + 0.44 * env
                tb.add_leaf_cluster(
                    clump_pos, (cr * 1.15, cr * 1.05, cr * 0.78),
                    slot="foliage_light" if tf > 0.22 else "foliage_dark",
                    branch_w=0.45 + 0.45 * tf, flutter_w=0.72,
                    phase=(phase + 0.33) % 1.0, crown_ref=crown_center,
                    noise_amp=0.34, flat_bottom=0.26, subdiv_override=1,
                )

    # Seamless tapered conifer spire cap (4 clustered upward fronds — no floating onion!)
    top = _trunk_point(ctrl, 0.91)
    for k in range(4):
        ang = k * math.tau / 4.0 + 0.5
        tilt = 0.30 if k < 3 else 0.05
        d = Vector((math.cos(ang) * tilt, math.sin(ang) * tilt, 1.0)).normalized()
        tb.add_conifer_frond(
            top - Vector((0, 0, 0.35)), d, 1.55 if k == 3 else 1.25, 0.75, 0.45,
            droop=0.02, upturn=0.02, slot="foliage_light",
            branch_w0=0.72, branch_w1=1.0, flutter_base=0.72,
            phase=0.88 + k * 0.03, crown_ref=top - Vector((0, 0, 0.9)),
        )
    return tb


# ------------------------------------------------------------------ 4. Broadleaf Woodland Oak

def build_oak_broad(lod=0, seed=404):
    """Broadleaf woodland oak (~13.2 m): sturdy flared trunk with staggered gnarled limbs and a cohesive,
    multi-scale billowing dome of dozens of overlapping scalloped leaf-clusters (no separate rock balls!)."""
    H = 13.2
    tb = common.TreeBuilder("oak_broad", H, lod=lod, seed=seed)
    rng = tb.rng
    tb.trunk_radius_base = 0.48
    tb.trunk_col_height = 3.2

    # Continuous organic main trunk rising into the heart of the crown
    trunk_ctrl = [
        Vector((0.0, 0.0, -0.35)),
        Vector((0.06, -0.05, 1.4)),
        Vector((-0.08, 0.08, 3.2)),
        Vector((0.12, 0.14, 5.4)),
        Vector((-0.06, 0.05, 7.8)),
        Vector((0.08, -0.06, 9.8)),
    ]
    n_seg = 11 if lod == 0 else (7 if lod == 1 else 5)
    sides = 11 if lod == 0 else (7 if lod == 1 else 5)
    t_pts = _spline_samples(trunk_ctrl, n_seg)
    t_rads = [0.48 * ((1.0 - i / (n_seg - 1)) ** 0.78) + 0.08 for i in range(n_seg)]
    tb.add_bark_tube(t_pts, t_rads, sides=sides, root_flare=0.58, flare_lobes=5, bark_rough=0.065)

    crown_center = Vector((0.0, 0.0, 8.2))

    # Staggered primary gnarled limbs branching off at natural varying heights (34%..84%)
    limbs = [
        # (trunk_frac, yaw_deg, spread, rise, r_base, bouquet_r)
        (0.38, 18.0, 3.8, 4.1, 0.25, 2.40),
        (0.42, 145.0, 4.0, 4.0, 0.24, 2.30),
        (0.47, 258.0, 4.3, 3.6, 0.25, 2.40),
        (0.54, 72.0, 3.7, 4.3, 0.22, 2.30),
        (0.60, 204.0, 3.8, 4.1, 0.21, 2.20),
        (0.66, 322.0, 3.8, 4.3, 0.22, 2.30),
        (0.74, 15.0, 3.0, 3.8, 0.19, 2.25),
        (0.79, 130.0, 2.9, 3.6, 0.18, 2.15),
        (0.84, 240.0, 2.7, 3.4, 0.17, 2.10),
    ]

    for idx, (tf, yaw_d, spread, rise, rb, br) in enumerate(limbs):
        orig = _trunk_point(trunk_ctrl, tf)
        yaw = math.radians(yaw_d + rng.uniform(-11.0, 11.0))
        hx, hy = math.cos(yaw), math.sin(yaw)
        p0 = orig
        p1 = orig + Vector((hx * spread * 0.42, hy * spread * 0.42, rise * 0.48)) + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 0.15))
        p2 = orig + Vector((hx * spread * 0.78, hy * spread * 0.78, rise * 0.80))
        p3 = orig + Vector((hx * spread, hy * spread, rise))
        phase = common.hash01(("oak_limb", idx))

        if lod <= 1 or idx < 5:
            l_pts = _spline_samples([p0, p1, p2, p3], 7 if lod == 0 else (4 if lod == 1 else 3))
            l_rads = [rb * ((1.0 - i / (len(l_pts) - 1)) ** 0.75) + 0.035 for i in range(len(l_pts))]
            tb.add_bark_tube(l_pts, l_rads, sides=(6 if lod == 0 else 4), bark_rough=0.05,
                             branch_w0=0.08, branch_w1=0.58, phase=phase)

        # Primary billowing canopy bouquet at limb tip
        tb.add_foliage_bouquet(
            p3 + Vector((0, 0, 0.25)), br, height_ratio=0.72,
            count_lod0=6, branch_w=0.72, phase=phase, crown_ref=crown_center, light_bias=0.58,
        )
        # Mid-limb bridging foliage bouquet so the crown reads as one cohesive rich oak dome!
        if lod <= 1:
            tb.add_foliage_bouquet(
                p2 + Vector((0, 0, 0.45)), br * 0.78, height_ratio=0.68,
                count_lod0=4, branch_w=0.58, phase=(phase + 0.37) % 1.0,
                crown_ref=crown_center, light_bias=0.50,
            )

    # Full crown summit dome tying the oak silhouette together
    summit = _trunk_point(trunk_ctrl, 0.98) + Vector((0, 0, 1.35))
    tb.add_foliage_bouquet(
        summit, 2.75, height_ratio=0.72, count_lod0=7,
        branch_w=0.84, phase=0.61, crown_ref=crown_center, light_bias=0.72,
    )
    return tb


# ------------------------------------------------------------------ 5. Slender Woodland Birch

def build_birch_slender(lod=0, seed=505):
    """Slender twin-stem woodland birch (~12.0 m): graceful diverging stems wrapped in cohesive,
    layered oval foliage sprays — vertical elegance with soft sunlit crown silhouette."""
    H = 12.0
    tb = common.TreeBuilder("birch_slender", H, lod=lod, seed=seed)
    rng = tb.rng
    tb.trunk_radius_base = 0.22
    tb.trunk_col_height = 3.0

    stems = [
        ([Vector((0.0, 0.0, -0.35)), Vector((0.08, 0.04, 2.2)), Vector((0.28, 0.14, 5.6)),
          Vector((0.44, 0.22, 9.0)), Vector((0.32, 0.16, H))], 0.18, 1.0),
        ([Vector((-0.06, -0.04, -0.35)), Vector((-0.24, -0.14, 2.0)), Vector((-0.58, -0.30, 5.0)),
          Vector((-0.80, -0.40, 7.6)), Vector((-0.82, -0.42, 9.6))], 0.13, 0.84),
    ]

    crown_center = Vector((0.0, 0.0, 7.4))
    n_seg = 10 if lod == 0 else (7 if lod == 1 else 5)
    sides = 8 if lod == 0 else (6 if lod == 1 else 4)

    for s_idx, (ctrl, r0, scale) in enumerate(stems):
        pts = _spline_samples(ctrl, n_seg)
        rads = [r0 * ((1.0 - i / (n_seg - 1)) ** 0.82) + 0.018 for i in range(n_seg)]
        tb.add_bark_tube(pts, rads, sides=sides, root_flare=0.38 if s_idx == 0 else 0.28,
                         flare_lobes=4, bark_rough=0.03)

        # Cohesive layered oval foliage sprays clinging gracefully along upper 65% of each stem
        n_sprays = (8 if s_idx == 0 else 6) if lod < 2 else (4 if s_idx == 0 else 3)
        for bi in range(n_sprays):
            bf = bi / max(1, n_sprays - 1)
            fh = 0.34 + bf * 0.62
            orig = _trunk_point(ctrl, fh)
            ang = s_idx * 2.1 + bi * 2.39996 + rng.uniform(-0.24, 0.24)
            hx, hy = math.cos(ang), math.sin(ang)
            pitch = math.radians(30.0 + 18.0 * bf)
            d = Vector((hx * math.cos(pitch), hy * math.cos(pitch), math.sin(pitch))).normalized()
            # Graceful oval birch envelope: widest at mid-crown, tapering toward top and bottom
            env = math.sin(max(0.15, min(0.95, 0.18 + bf * 0.78)) * math.pi)
            L = (0.65 + 1.35 * env) * scale
            tip = orig + d * L
            phase = common.hash01(("birch", s_idx, bi))

            if lod <= 1:
                tb.add_bark_tube([orig, (orig + tip) * 0.5 + Vector((0, 0, 0.1)), tip],
                                 [0.040 * (1.0 - bf * 0.4), 0.022, 0.010], sides=4,
                                 branch_w0=0.14, branch_w1=0.72, phase=phase)

            cr = (0.85 + 0.65 * env) * scale
            tb.add_foliage_bouquet(
                tip + Vector((0, 0, 0.08)), cr, height_ratio=0.86,
                count_lod0=5, branch_w=0.45 + 0.45 * bf, phase=phase,
                crown_ref=crown_center, light_bias=0.66,
            )

        apex = _trunk_point(ctrl, 0.98)
        tb.add_foliage_bouquet(
            apex + Vector((0, 0, 0.35)), 1.15 * scale, height_ratio=1.05,
            count_lod0=5, branch_w=0.90, phase=0.82 + s_idx * 0.09,
            crown_ref=crown_center, light_bias=0.75,
        )
    return tb


# ------------------------------------------------------------------ 6. Young Pine Sapling / Underbrush

def build_pine_sapling(lod=0, seed=606):
    """Lush young forest pine / underbrush (~5.0 m): dense low-to-top drooping whorls that fill
    the lower treeline and break up trunk bases (like the foreground young pines in ref_ambience_night_forest_1)."""
    H = 5.0
    tb = common.TreeBuilder("pine_sapling", H, lod=lod, seed=seed)
    rng = tb.rng
    tb.trunk_radius_base = 0.11
    tb.trunk_col_height = 1.6

    ctrl = [
        Vector((0.0, 0.0, -0.25)),
        Vector((0.04, -0.03, 1.5)),
        Vector((-0.04, 0.04, 3.4)),
        Vector((0.02, 0.02, H)),
    ]
    n_seg = 7 if lod == 0 else (5 if lod == 1 else 4)
    sides = 7 if lod == 0 else (5 if lod == 1 else 4)
    t_pts = _spline_samples(ctrl, n_seg)
    t_rads = [0.11 * ((1.0 - i / (n_seg - 1)) ** 0.85) + 0.015 for i in range(n_seg)]
    tb.add_bark_tube(t_pts, t_rads, sides=sides, root_flare=0.25, bark_rough=0.04)

    if lod == 2:
        tiers = 5
        for ti in range(tiers):
            tf = ti / (tiers - 1)
            fh = 0.08 + tf * 0.78
            c = _trunk_point(ctrl, fh)
            env = (1.0 - tf * 0.86) ** 0.72
            r_bot = 0.32 + 1.38 * env
            r_top = r_bot * (0.28 if ti < tiers - 1 else 0.06)
            th = (H * 0.88 / tiers) * 1.48
            tb.add_conifer_skirt_tier(
                c, r_top, r_bot, th, lobes=5, jag=0.28,
                slot="foliage_light" if ti % 2 == 0 or tf > 0.5 else "foliage_dark",
                branch_w0=0.20 + 0.45 * tf, branch_w1=0.95,
                phase=common.hash01(("sap_l2", ti)), crown_ref=Vector((c.x, c.y, c.z - 0.5)),
            )
        return tb

    # Dense overlapping whorls from 8% height right up to 90% so no bare pole gaps!
    tiers = 9 if lod == 0 else 7
    for ti in range(tiers):
        tf = ti / max(1, tiers - 1)
        fh = 0.08 + tf * 0.82
        orig = _trunk_point(ctrl, fh)
        env = (1.0 - tf * 0.90) ** 0.70
        r_reach = 0.35 + 1.38 * env
        n_b = max(4, int(round((5.6 if lod == 0 else 4.5) - 1.4 * tf)))

        for bi in range(n_b):
            ang = ti * 1.52 + (bi / n_b) * math.tau + rng.uniform(-0.24, 0.24)
            horiz = Vector((math.cos(ang), math.sin(ang), 0.0))
            pitch = math.radians(-16.0 * (1.0 - tf) + 22.0 * (tf ** 1.3) + rng.uniform(-5.0, 5.0))
            b_dir = (horiz * math.cos(pitch) + Vector((0, 0, math.sin(pitch)))).normalized()
            phase = common.hash01(("sapling", ti, bi))

            tb.add_compound_bough(
                orig + Vector((0, 0, rng.uniform(-0.08, 0.08))), b_dir,
                r_reach * rng.uniform(0.86, 1.16),
                0.48 + 0.62 * env, 0.28 + 0.24 * env,
                droop=0.18 * (1.0 - tf * 0.6) + 0.03, upturn=0.10,
                branch_w0=0.18 + 0.30 * tf, branch_w1=0.95,
                phase=phase, crown_ref=Vector((orig.x, orig.y, orig.z - 0.5)),
                dark_under=(tf < 0.65), side_fronds=False,
            )

    top = _trunk_point(ctrl, 0.91)
    for k in range(4):
        ang = k * math.tau / 4.0 + 0.4
        tilt = 0.24 if k < 3 else 0.04
        d = Vector((math.cos(ang) * tilt, math.sin(ang) * tilt, 1.0)).normalized()
        tb.add_conifer_frond(
            top - Vector((0, 0, 0.22)), d, 0.85 if k == 3 else 0.68, 0.42, 0.28,
            droop=0.02, upturn=0.02, slot="foliage_light",
            branch_w0=0.72, branch_w1=1.0, flutter_base=0.75,
            phase=0.86 + k * 0.03, crown_ref=top - Vector((0, 0, 0.5)),
        )
    return tb


BUILDERS = {
    "spruce_tall": build_spruce_tall,
    "pine_tall": build_pine_tall,
    "fir_dense": build_fir_dense,
    "oak_broad": build_oak_broad,
    "birch_slender": build_birch_slender,
    "pine_sapling": build_pine_sapling,
}
