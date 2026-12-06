"""The ak47, type95 and asval, wave two (S077). Real overall lengths; grip, support, sight and mag_at stay where
wave one (tools/guns/models.py) has them, the muzzle moves to the real length. Coordinates: z back, y up, metres."""
import math

from parts import Gun, band, bez, box, cyl, lathe, pin, prism, section, side, sweep

# flat colours, linear
STEEL = (0.075, 0.078, 0.086)
STEEL_LIGHT = (0.125, 0.128, 0.138)
STEEL_DARK = (0.038, 0.040, 0.046)
BARE = (0.36, 0.36, 0.37)
POLY = (0.050, 0.054, 0.060)
POLY_DARK = (0.024, 0.026, 0.030)
POLY_LIGHT = (0.095, 0.102, 0.108)
WOOD = (0.230, 0.085, 0.028)
WOOD_DARK = (0.140, 0.048, 0.017)
PLUM = (0.150, 0.040, 0.016)
PLUM_DARK = (0.085, 0.022, 0.010)
RUBBER = (0.018, 0.018, 0.020)
BRASS = (0.55, 0.36, 0.10)

NAMES = ["type95", "ak47", "asval"]
LENGTHS = {"type95": 0.745, "ak47": 0.870, "asval": 0.875}  # the real guns, overall, metres


def M(tint=STEEL, **kw):
    return dict(slot="metal", tint=tint, **kw)


def B(tint=BARE, **kw):
    return dict(slot="metal_worn", tint=tint, **kw)


def P(tint=POLY, **kw):
    return dict(slot="polymer", tint=tint, **kw)


def W(tint=WOOD, **kw):
    return dict(slot="wood", tint=tint, **kw)


def R(**kw):
    return dict(slot="rubber", tint=RUBBER, **kw)


def trigger(g, z, y, drop=0.022, w=0.007, **kw):
    kw = kw or M(STEEL_LIGHT)
    g.body(sweep([(z, y + 0.006), (z - 0.004, y - drop * 0.45), (z - 0.001, y - drop * 0.85), (z + 0.006, y - drop)],
                 w, 0.0048, bev=0.0008, **kw))


def guard(g, z0, z1, y_top, depth, w=0.011, h=0.0034, **kw):
    kw = kw or M(STEEL_DARK)
    yb = y_top - depth
    g.body(sweep([(z0, y_top + 0.004), (z0 + 0.004, yb + 0.006), (z0 + 0.014, yb), (z1 - 0.008, yb),
                  (z1, yb + 0.012), (z1 + 0.002, y_top + 0.004)], w, h, bev=0.0006, **kw))


def vent(y0, y1, z0, z1, slant=0.0, half=0.06):
    """A slot cut right through, its ends slanted."""
    return prism([(z0, y0), (z1, y0), (z1 + slant, y1), (z0 + slant, y1)], -half, half, bev=0.0)


def curved_mag(g, p0, p1, p2, half, w, tint, slot="polymer", dark=None, rails=True, cross=0, shell=BRASS):
    """A curved box magazine: p0 top (in the well), p2 bottom; half: half its front-to-back, w: width."""
    from parts import LIGHT
    n = 5 if LIGHT else 9
    spine = bez(p0, p1, p2, n)
    dark = dark or tint
    kw = dict(slot=slot, tint=tint)
    g.mag(side(band(spine, half), w / 2, bev=0.0025, **kw))
    if rails:
        # raised spines on each side, front and back, leaving a groove between
        for off, hw in ((half * 0.52, half * 0.2), (-half * 0.2, half * 0.2)):
            shifted = []
            fine_spine = spine[2:]
            for i, p in enumerate(fine_spine):
                a = fine_spine[max(i - 1, 0)]
                b = fine_spine[min(i + 1, len(fine_spine) - 1)]
                tx, ty = b[0] - a[0], b[1] - a[1]
                L = math.hypot(tx, ty)
                shifted.append((p[0] - ty / L * off, p[1] + tx / L * off))
            g.mag(side(band(shifted[:-1], hw), w / 2 + 0.0016, bev=0.0009, slot=slot, tint=tint, fine=True))
    for k in range(cross):
        t = 0.3 + 0.55 * k / max(1, cross - 1)
        i = int(round(t * n))
        a, b = spine[max(i - 1, 0)], spine[min(i + 1, n)]
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        cz, cy = spine[i]
        nz, ny = -math.sin(ang), math.cos(ang)
        e = half - 0.003
        g.mag(sweep([(cz + nz * e, cy + ny * e), (cz - nz * e, cy - ny * e)], w + 0.0026, 0.0042, bev=0.0008,
                    slot=slot, tint=dark, fine=True))
    # floor plate
    a, b = spine[-2], spine[-1]
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    nz, ny = -t[1], t[0]
    hw = half + 0.0032

    def at(along, across):
        return (b[0] + t[0] * along + nz * across, b[1] + t[1] * along + ny * across)

    g.mag(side([at(-0.006, hw), at(0.006, hw - 0.001), at(0.006, -hw + 0.001), at(-0.006, -hw)], w / 2 + 0.0022,
               bev=0.0018, slot=slot, tint=dark))
    # the top round, between the lips
    cz, cy = p0
    g.mag(lathe([(cz - half * 0.9, 0.0), (cz - half * 0.55, 0.0036), (cz - half * 0.3, 0.0054),
                 (cz + half * 0.85, 0.0054), (cz + half * 0.85, 0.0)], (0, cy + 0.002), n=10,
                **B(shell, bev=0.0)))


def ak_receiver(g, z0, z1, top, bottom, half):
    """The shared Kalashnikov-pattern receiver: returns the box (to cut) and adds nothing."""
    rec = side([(z0, top), (z0, bottom, 0.003), (z1 - 0.014, bottom, 0.004), (z1, bottom + 0.014, 0.004), (z1, top)],
               half, bev=0.0018, **M())
    return rec


def charging_handle(g, z, y, x0):
    """On the bolt carrier's right: a stub and a hooked knob."""
    g.action(box(x0 - 0.008, x0 + 0.015, y - 0.0042, y + 0.0042, z - 0.005, z + 0.005, c=0.0018, **B(bev=0.0009)))
    g.action(prism([(z - 0.012, y - 0.0095, 0.003), (z + 0.003, y - 0.0085, 0.003), (z + 0.009, y + 0.005, 0.003),
                    (z - 0.006, y + 0.0065, 0.003)], x0 + 0.012, x0 + 0.025, bev=0.0024, **B()))


# ================================================================== AK-47

def ak47():
    g = Gun("ak47")
    yb = 0.014
    half = 0.0175
    # ---- receiver: milled, with the long relief cut above the magazine
    rec = ak_receiver(g, -0.118, 0.128, 0.036, -0.02, half)
    rec.cut(box(0.006, 0.03, 0.022, 0.04, -0.084, -0.016))                                      # ejection port
    for s in (-1, 1):
        rec.cut(side([(-0.1, -0.006, 0.003), (-0.036, -0.006, 0.003), (-0.036, 0.007, 0.003), (-0.1, 0.007, 0.003)],
                     0.004, bev=0.0008).move(s * 0.019))
    g.body(rec)
    g.both("body", prism([(-0.114, -0.0165), (0.108, -0.0165), (0.104, -0.012), (-0.114, -0.012)],
                         half - 0.001, half + 0.0011, bev=0.0006, fine=True, **M(STEEL_LIGHT)))  # lower ledge
    g.both("body", side([(0.07, -0.012), (0.074, 0.006, 0.003), (0.122, 0.006, 0.003), (0.122, -0.006, 0.004),
                         (0.11, -0.012)], 0.0009, bev=0.0006, fine=True, **M(STEEL_LIGHT)).move(half))   # rear boss
    # dust cover: faceted roof, a step at its back, the return spring button
    cover = section([(-half, 0.033), (half, 0.033), (half, 0.041, 0.002), (0.0095, 0.051, 0.002),
                     (-0.0095, 0.051, 0.002), (-half, 0.041, 0.002)], -0.092, 0.105, bev=0.001, **M((0.095, 0.098, 0.106)))
    cover.cut(box(0.004, 0.03, 0.028, 0.047, -0.084, -0.016))
    g.body(cover)
    g.body(section([(-half, 0.033), (half, 0.033), (half, 0.039, 0.002), (0.009, 0.048, 0.002),
                    (-0.009, 0.048, 0.002), (-half, 0.039, 0.002)], 0.104, 0.128, bev=0.0012, **M()))
    for z in (0.052, 0.066, 0.08):
        g.body(section([(-0.0182, 0.0345), (0.0182, 0.0345), (0.0182, 0.0418, 0.002), (0.01, 0.0522, 0.002),
                        (-0.01, 0.0522, 0.002), (-0.0182, 0.0418, 0.002)], z, z + 0.006, bev=0.0008, fine=True, **M()))
    g.body(box(-0.0055, 0.0055, 0.036, 0.047, 0.124, 0.134, c=0.002, **B()))
    # bolt carrier in the port, and the handle
    g.action(box(0.002, 0.0155, 0.0235, 0.0365, -0.083, -0.018, c=0.003, **B((0.24, 0.24, 0.25))))
    g.action(box(0.012, 0.0166, 0.027, 0.033, -0.078, -0.05, c=0.001, fine=True, **B()))
    charging_handle(g, -0.03, 0.029, 0.0175)
    # selector: the long lever, pivot at the back, thumb tab at the front
    g.body(prism([(-0.062, 0.012, 0.002), (-0.05, 0.019), (0.07, 0.019), (0.092, 0.021, 0.003),
                  (0.096, 0.01, 0.004), (0.084, 0.003, 0.003), (0.07, 0.01), (-0.052, 0.011)],
                 half - 0.0005, half + 0.0024, bev=0.0008, **M(STEEL_DARK)))
    g.body(box(half + 0.001, half + 0.0052, 0.007, 0.0115, -0.063, -0.05, c=0.001, **M(STEEL_DARK, bev=0.0008)))
    g.body(pin(0.083, 0.012, half + 0.0018, r=0.0042, side_=1, fine=False))
    for z, y in ((-0.108, 0.0), (-0.108, 0.026), (0.018, -0.01), (0.044, -0.01), (0.112, -0.008), (0.112, 0.024)):
        g.body(pin(z, y, half))
    # ---- rear sight: block, the leaf rising to its notch at the sight anchor, the slider
    block = side([(-0.152, 0.01), (-0.152, 0.052, 0.004), (-0.14, 0.058, 0.003), (-0.112, 0.058, 0.003),
                  (-0.092, 0.05, 0.003), (-0.09, 0.03), (-0.116, 0.01)], 0.0142, bev=0.0018, **M())
    g.body(block)
    g.both("body", side([(-0.15, 0.056), (-0.15, 0.064, 0.003), (-0.138, 0.064, 0.002), (-0.134, 0.056)], 0.002,
                        bev=0.0006, **M(STEEL_DARK)).move(0.01))
    g.body(side([(-0.146, 0.056), (-0.146, 0.062), (-0.108, 0.0712), (-0.108, 0.0655)], 0.0068, bev=0.0008,
                **M(STEEL_DARK)))
    leaf = side([(-0.11, 0.064), (-0.11, 0.0715), (-0.101, 0.0808, 0.001), (-0.094, 0.0808, 0.001), (-0.094, 0.056),
                 (-0.1, 0.056)], 0.0064, bev=0.0006, **M(STEEL_DARK))
    leaf.cut(box(-0.0024, 0.0024, 0.0766, 0.09, -0.12, -0.08))
    g.body(leaf)
    g.body(box(-0.0108, 0.0108, 0.0625, 0.0692, -0.128, -0.118, c=0.0015, fine=True, **M(STEEL_LIGHT, bev=0.0008)))
    # ---- handguards (wood) with their steel ferrules
    lower = section([(-0.013, -0.024, 0.004), (0.013, -0.024, 0.004), (0.0225, -0.012, 0.002), (0.0245, 0.003, 0.002),
                     (0.019, 0.013, 0.002), (0.019, 0.03, 0.002), (-0.019, 0.03, 0.002), (-0.019, 0.013, 0.002),
                     (-0.0245, 0.003, 0.002), (-0.0225, -0.012, 0.002)], -0.3, -0.13, bev=0.0025, **W())
    for s in (-1, 1):                                                                           # finger groove
        lower.cut(section([(s * 0.0185, 0.0165), (s * 0.035, 0.0125), (s * 0.035, 0.0255), (s * 0.0185, 0.0215)],
                          -0.285, -0.145, bev=0.0))
    g.body(lower)
    upper = section([(-0.016, 0.031), (0.016, 0.031), (0.016, 0.047, 0.002), (0.0085, 0.056, 0.002),
                     (-0.0085, 0.056, 0.002), (-0.016, 0.047, 0.002)], -0.292, -0.154, bev=0.002, **W(WOOD_DARK))
    for z in (-0.262, -0.222):
        upper.cut(box(-0.04, 0.04, 0.039, 0.0445, z, z + 0.026, c=0.0022, fine=True))
    g.body(upper)
    g.body(section([(-0.02, -0.0225, 0.007), (0.02, -0.0225, 0.007), (0.02, 0.033, 0.003), (-0.02, 0.033, 0.003)],
                   -0.309, -0.296, bev=0.0012, **M()))                                          # front ferrule
    g.body(section([(-0.017, 0.028), (0.017, 0.028), (0.017, 0.048, 0.004), (0.009, 0.0575, 0.003),
                    (-0.009, 0.0575, 0.003), (-0.017, 0.048, 0.004)], -0.298, -0.288, bev=0.001, **M()))
    g.body(section([(-0.0215, -0.023, 0.006), (0.0215, -0.023, 0.006), (0.0215, 0.032, 0.003), (-0.0215, 0.032, 0.003)],
                   -0.131, -0.115, bev=0.0012, **M(STEEL_DARK)))                                # rear ferrule
    g.body(prism([(-0.306, 0.002), (-0.3, 0.008, 0.002), (-0.282, 0.008, 0.002), (-0.282, -0.004)],
                 -0.0238, -0.0195, bev=0.0006, fine=True, **M(STEEL_LIGHT)))                    # ferrule lever
    # ---- gas tube, gas block, barrel
    g.body(cyl(0.0092, -0.35, -0.145, (0, 0.043), n=12, **M(STEEL_DARK, bev=0.0)))
    g.body(side([(-0.383, 0.006), (-0.383, 0.026), (-0.362, 0.054, 0.002), (-0.338, 0.054, 0.003), (-0.334, 0.036),
                 (-0.338, 0.006)], 0.0108, bev=0.0022, **M()))
    g.body(box(-0.0132, 0.0132, 0.003, 0.025, -0.375, -0.343, c=0.005, **M(STEEL_DARK)))
    g.body(pin(-0.36, 0.014, 0.0132, r=0.003))
    barrel = lathe([(-0.5, 0.0), (-0.5, 0.0078), (-0.38, 0.0078), (-0.376, 0.0092), (-0.115, 0.0095), (-0.115, 0.0)],
                   (0, yb), n=14, **M(STEEL_DARK, bev=0.0))
    g.body(barrel)
    # cleaning rod
    g.body(cyl(0.003, -0.497, -0.3, (0, -0.0025), n=8, **M(STEEL_LIGHT, bev=0.0)))
    g.body(cyl(0.0045, -0.503, -0.49, (0, -0.0025), n=8, **M(STEEL_LIGHT, bev=0.0008)))
    # ---- front sight: collar, tapered tower, post, ears
    g.body(box(-0.0125, 0.0125, -0.007, 0.027, -0.494, -0.462, c=0.007, **M()))
    g.body(side([(-0.49, 0.022), (-0.485, 0.058), (-0.484, 0.064), (-0.466, 0.064), (-0.462, 0.048),
                 (-0.45, 0.022)], 0.0062, bev=0.0018, **M()))
    g.body(cyl(0.0016, 0.06, 0.0795, (0, -0.475), "y", 8, **M(STEEL_DARK, bev=0.0)))
    ear = prism([(-0.483, 0.058), (-0.483, 0.085, 0.003), (-0.48, 0.092, 0.002), (-0.47, 0.092, 0.002),
                 (-0.467, 0.085, 0.003), (-0.467, 0.058)], 0.0062, 0.0098, bev=0.0008, **M())
    ear.cut(box(-0.03, 0.03, 0.069, 0.075, -0.479, -0.471, c=0.002, fine=True))
    g.both("body", ear)
    g.body(side([(-0.472, -0.005), (-0.466, -0.017, 0.002), (-0.45, -0.017, 0.002), (-0.45, -0.011),
                 (-0.462, -0.01), (-0.462, -0.005)], 0.0045, bev=0.001, **M(STEEL_DARK)))       # bayonet lug
    # slant brake
    brake = lathe([(-0.52, 0.0), (-0.52, 0.0108), (-0.512, 0.0118), (-0.497, 0.0118), (-0.495, 0.0098),
                   (-0.493, 0.0)], (0, yb), n=12, **M(STEEL_DARK, bev=0.0))
    brake.cut(cyl(0.0048, -0.54, -0.505, (0, yb), n=10))
    brake.cut(prism([(-0.53, yb + 0.004), (-0.512, yb + 0.004), (-0.503, yb + 0.03), (-0.53, yb + 0.03)],
                    -0.02, 0.02, bev=0.0))
    g.body(brake)
    # ---- trigger group
    guard(g, -0.024, 0.058, -0.019, depth=0.028, w=0.012, h=0.0032)
    trigger(g, 0.016, -0.019, drop=0.021)
    g.body(side([(-0.029, -0.018), (-0.029, -0.032), (-0.024, -0.044, 0.002), (-0.017, -0.043, 0.002),
                 (-0.019, -0.018)], 0.0058, bev=0.0012, **M(STEEL_LIGHT)))                      # magazine catch
    # ---- grip: bakelite, a faceted swell and base
    grip = side([(0.055, -0.016), (0.062, -0.045), (0.071, -0.08), (0.08, -0.117, 0.004), (0.116, -0.108, 0.006),
                 (0.106, -0.07, 0.01), (0.098, -0.036), (0.106, -0.018, 0.003)], 0.0148, bev=0.0055,
                **P(PLUM_DARK))
    g.body(grip)
    g.both("body", prism([(0.07, -0.038), (0.082, -0.098), (0.102, -0.095, 0.006), (0.09, -0.038, 0.004)],
                         0.0138, 0.0158, bev=0.0008, fine=True, **P(PLUM)))
    g.both("body", pin(0.087, -0.068, 0.0158, r=0.0036, side_=1))
    # ---- stock
    stock = side([(0.126, 0.031), (0.152, 0.033), (0.337, 0.008), (0.337, -0.103), (0.3, -0.093),
                  (0.2, -0.038, 0.03), (0.16, -0.018, 0.01), (0.126, -0.016)], 0.0178, bev=0.0065, **W())
    g.body(stock)
    g.body(side([(0.122, -0.02), (0.122, 0.036), (0.156, 0.036, 0.002), (0.158, 0.026), (0.135, -0.02)], 0.0186,
                bev=0.0012, **M(STEEL_DARK)))                                                   # tang collar
    g.body(side([(0.336, 0.01), (0.35, 0.009, 0.004), (0.35, -0.104, 0.004), (0.336, -0.1045)], 0.019,
                bev=0.0022, **M()))
    g.body(pin(0.344, -0.012, 0.019, r=0.004))
    g.body(pin(0.344, -0.082, 0.019, r=0.004))
    g.body(cyl(0.009, 0.347, 0.352, (0, -0.045), n=10, fine=True, **M(STEEL_LIGHT, bev=0.0008)))   # the trap's lid
    g.body(side([(-0.152, 0.03), (-0.148, 0.047, 0.002), (-0.138, 0.047, 0.002), (-0.13, 0.036), (-0.134, 0.03)],
                0.0012, bev=0.0006, fine=True, **B()).move(0.0152))                              # gas tube latch
    for z, y in ((-0.11, 0.013), (-0.103, -0.012), (-0.103, 0.028), (0.098, -0.012)):
        g.body(pin(z, y, half, r=0.0018))
    g.body(sweep([(0.27, -0.07), (0.276, -0.09), (0.296, -0.098), (0.304, -0.087)], 0.012, 0.0035,
                 **M(STEEL_DARK, bev=0.0006)))                                                  # sling loop
    g.body(sweep([(-0.378, 0.012), (-0.37, -0.004), (-0.354, -0.004), (-0.35, 0.012)], 0.0035, 0.003, x=-0.0148,
                 fine=True, **M(STEEL_DARK, bev=0.0)))
    # ---- magazine: the thirty-round banana
    curved_mag(g, (-0.06, -0.004), (-0.062, -0.112), (-0.14, -0.2), 0.031, 0.027, PLUM, dark=PLUM_DARK, cross=0)
    g.anchor(muzzle=(0, 0.014, -0.52), sight=(0, 0.079, -0.1), grip=(0, -0.065, 0.09), support=(0, -0.03, -0.2),
             mag_at=(0, -0.1, -0.075))
    return g


# ================================================================== Type 95

def type95():
    g = Gun("type95")
    yb = 0.012
    half = 0.0235
    # ---- the shell: handguard and receiver in one polymer body
    shell = side([(-0.232, 0.026, 0.008), (-0.232, -0.018, 0.006), (-0.214, -0.032), (-0.06, -0.032),
                  (-0.045, -0.027), (0.196, -0.027), (0.24, -0.05, 0.01), (0.298, -0.064), (0.298, 0.05),
                  (0.12, 0.05, 0.02), (0.096, 0.046), (-0.14, 0.046, 0.008), (-0.168, 0.034), (-0.215, 0.034)],
                 half, bev=0.0055, **P())
    shell.cut(box(0.012, 0.04, 0.004, 0.029, 0.09, 0.148, c=0.003))                              # ejection port
    shell.cut(box(-0.0155, 0.0155, -0.08, -0.004, 0.134, 0.199))                                 # magazine well
    for i in range(3):                                                                           # slanted vents
        z = -0.212 + i * 0.024
        shell.cut(vent(-0.006, 0.022, z, z + 0.01, slant=0.012))
    for s in (-1, 1):                                                                            # seam line
        shell.cut(box(s * half - 0.0014, s * half + 0.0014, -0.0105, -0.0085, -0.135, 0.285, fine=True))
    g.body(shell)
    # raised side panels: over the trigger group, and the rear action cover
    g.both("body", prism([(-0.128, -0.002), (-0.116, 0.034), (0.02, 0.034), (0.052, 0.022), (0.052, -0.002),
                          (0.034, -0.006), (-0.12, -0.006)], half - 0.001, half + 0.0022, bev=0.0016,
                         **P(POLY_DARK)))
    g.both("body", prism([(0.162, -0.018), (0.162, 0.034), (0.18, 0.042), (0.27, 0.042), (0.282, 0.03),
                          (0.282, -0.032), (0.246, -0.034), (0.226, -0.018)], half - 0.001, half + 0.0022,
                         bev=0.0016, **P(POLY_DARK)))
    for z in (0.196, 0.214, 0.232, 0.25):                                                        # grip ribs
        g.both("body", prism([(z, -0.008), (z + 0.008, 0.028), (z + 0.016, 0.028), (z + 0.008, -0.008)],
                             half + 0.001, half + 0.0036, bev=0.0008, fine=True, **P(POLY)))
    g.both("body", prism([(-0.228, -0.012), (-0.228, -0.002), (-0.138, -0.002), (-0.13, -0.012)],
                         half - 0.001, half + 0.0018, bev=0.001, fine=True, **P(POLY_LIGHT)))
    for z, y in ((-0.1, 0.028), (0.03, 0.026), (-0.02, -0.0), (0.176, 0.03), (0.262, 0.032), (0.268, -0.022),
                 (-0.14, 0.004)):
        g.body(pin(z, y, half + 0.0022, r=0.0034))
    # the port's frame and brass deflector, the bolt
    g.body(prism([(0.144, 0.0), (0.156, 0.004), (0.164, 0.03), (0.148, 0.033)], half - 0.002, half + 0.0075,
                 bev=0.0022, **P(POLY_DARK)))
    g.body(box(half - 0.002, half + 0.0014, 0.028, 0.0325, 0.086, 0.15, c=0.001, **M(STEEL_DARK, bev=0.0006)))
    g.action(box(0.008, 0.0195, 0.007, 0.026, 0.092, 0.146, c=0.003, **B((0.26, 0.26, 0.27))))
    g.action(box(0.017, 0.0207, 0.012, 0.021, 0.098, 0.116, c=0.001, fine=True, **B()))
    # ---- carry handle: front leg, bar, rear leg, and the rail under the bar
    handle = side([(-0.152, 0.042), (-0.142, 0.106, 0.008), (-0.128, 0.126, 0.006), (0.098, 0.126, 0.006),
                   (0.112, 0.108, 0.006), (0.12, 0.046)], 0.0112, bev=0.0035, **P(POLY_DARK))
    handle.cut(side([(-0.12, 0.057), (-0.116, 0.1, 0.006), (-0.106, 0.108, 0.004), (0.074, 0.108, 0.004),
                     (0.084, 0.099, 0.004), (0.092, 0.057)], 0.04, bev=0.0015))
    for s in (-1, 1):
        handle.cut(box(s * 0.0112 - 0.0015, s * 0.0112 + 0.0015, 0.114, 0.12, -0.11, 0.07, c=0.001, fine=True))
    g.body(handle)
    g.body(box(-0.0085, 0.0085, 0.124, 0.1295, -0.096, 0.066, c=0.002, **M(STEEL_DARK)))
    for k in range(9):
        z = -0.086 + k * 0.017
        g.body(box(-0.01, 0.01, 0.128, 0.1322, z, z + 0.009, c=0.0018, fine=True, **M(STEEL_DARK, bev=0.0006)))
    g.both("body", pin(-0.136, 0.062, 0.0112, r=0.004, side_=1))
    g.both("body", pin(0.105, 0.062, 0.0112, r=0.004, side_=1))
    # rear sight: a drum under the aperture block, on the handle's back
    g.body(box(-0.0095, 0.0095, 0.118, 0.136, 0.075, 0.104, c=0.003, **M()))
    g.body(cyl(0.0072, -0.0128, 0.0128, (0.13, 0.089), "x", 12, **M(STEEL_LIGHT, bev=0.0008)))
    rs = side([(0.08, 0.132), (0.083, 0.157, 0.004), (0.096, 0.157, 0.004), (0.1, 0.132)], 0.0085, bev=0.001, **M())
    rs.cut(cyl(0.0024, 0.05, 0.13, (0, 0.147), n=10))
    g.body(rs)
    # charging handle on top of the receiver, under the carry handle
    g.action(box(-0.007, 0.007, 0.042, 0.055, -0.074, -0.03, c=0.002, **M(STEEL_DARK)))
    g.action(side([(-0.072, 0.052), (-0.07, 0.07, 0.003), (-0.054, 0.07, 0.003), (-0.05, 0.052)], 0.0055,
                  bev=0.0016, **M(STEEL_LIGHT)))
    g.action(box(-0.0145, 0.0145, 0.063, 0.071, -0.071, -0.055, c=0.0025, **M(STEEL_LIGHT)))
    # ---- barrel, collar, gas block with the front sight tower, flash hider
    g.body(lathe([(-0.25, 0.0), (-0.25, 0.0145), (-0.238, 0.0165), (-0.225, 0.0165), (-0.225, 0.0)], (0, yb), n=12,
                 **M(bev=0.0)))
    g.body(lathe([(-0.39, 0.0), (-0.39, 0.0086), (-0.2, 0.0095), (-0.2, 0.0)], (0, yb), n=14,
                 **M(STEEL_DARK, bev=0.0)))
    tower = side([(-0.303, -0.004), (-0.303, 0.03), (-0.292, 0.126), (-0.29, 0.136), (-0.27, 0.136),
                  (-0.268, 0.122), (-0.254, 0.034), (-0.254, -0.004)], 0.0066, bev=0.0018, **M())
    tower.cut(side([(-0.29, 0.038), (-0.2815, 0.108), (-0.275, 0.108), (-0.266, 0.038)], 0.03, bev=0.0))
    g.body(tower)
    g.body(box(-0.0125, 0.0125, -0.002, 0.032, -0.306, -0.252, c=0.0065, **M()))
    g.body(cyl(0.0058, -0.268, -0.249, (0, 0.027), n=10, **M(STEEL_LIGHT, bev=0.0008)))
    hood = lathe([(-0.288, 0.0072), (-0.288, 0.0108), (-0.272, 0.0108), (-0.272, 0.0072)], (0, 0.1455), n=12,
                 closed=True, **M(bev=0.0008))
    g.body(hood)
    g.body(cyl(0.0013, 0.134, 0.147, (0, -0.28), "y", 8, **M(STEEL_DARK, bev=0.0)))
    g.body(box(-0.0048, 0.0048, -0.014, 0.004, -0.296, -0.264, c=0.0015, **M(STEEL_DARK)))      # bayonet lug
    fh = lathe([(-0.43, 0.0), (-0.43, 0.0102), (-0.425, 0.0118), (-0.39, 0.0118), (-0.387, 0.0132),
                (-0.378, 0.0132), (-0.376, 0.0)], (0, yb), n=12, **M(bev=0.0))
    fh.cut(cyl(0.0052, -0.45, -0.405, (0, yb), n=10))
    for k in range(3):
        fh.cut(box(-0.0018, 0.0018, yb - 0.02, yb + 0.02, -0.423, -0.397).rot("Z", k * math.pi / 3 + 0.5,
                                                                               (0, yb, -0.41)))
    g.body(fh)
    # ---- grip, the full-hand guard and the front grip post
    g.body(side([(-0.046, -0.024), (-0.04, -0.05), (-0.03, -0.085), (-0.022, -0.118, 0.003), (0.022, -0.116, 0.004),
                 (0.014, -0.09, 0.008), (0.004, -0.056, 0.008), (0.012, -0.036), (0.022, -0.024)], 0.015, bev=0.005,
                **P(POLY_DARK)))
    g.both("body", prism([(-0.032, -0.046), (-0.018, -0.104), (0.008, -0.102), (-0.006, -0.046)], 0.014, 0.0162,
                         bev=0.0008, **P(POLY)))
    g.body(sweep([(-0.012, -0.113), (-0.088, -0.121), (-0.15, -0.117), (-0.178, -0.103)], 0.022, 0.0095,
                 bev=0.0014, **P(POLY_DARK)))
    g.body(side([(-0.2, -0.028), (-0.192, -0.098), (-0.184, -0.117, 0.006), (-0.164, -0.117, 0.004),
                 (-0.158, -0.092), (-0.154, -0.028)], 0.0138, bev=0.0035, **P(POLY_DARK)))
    for k in range(4):
        y = -0.052 - k * 0.014
        g.body(box(-0.0152, 0.0152, y, y + 0.006, -0.193 + k * 0.0012, -0.162, c=0.002, fine=True, **P(POLY)))
    trigger(g, -0.066, -0.032, drop=0.028, w=0.01, **M(STEEL_LIGHT))
    for k in range(3):                                                                           # front strap grooves
        y = -0.056 - k * 0.017
        g.body(box(-0.0156, 0.0156, y, y + 0.006, -0.036 + k * 0.0045, -0.022 + k * 0.0045, c=0.0018, fine=True,
                   **P(POLY)))
    # ---- magazine housing, release, selector
    g.both("body", prism([(0.126, -0.018), (0.132, -0.044), (0.202, -0.042), (0.21, -0.018)], 0.015,
                         half + 0.0012, bev=0.0018, **P(POLY_DARK)))
    g.body(box(-0.016, 0.016, -0.042, -0.022, 0.1965, 0.208, c=0.003, **P(POLY_DARK)))
    g.body(side([(0.204, -0.024), (0.214, -0.056, 0.002), (0.222, -0.054, 0.002), (0.218, -0.024)], 0.0072,
                bev=0.0012, **M()))
    g.body(cyl(0.0062, -half - 0.005, -half + 0.001, (0.012, 0.222), "x", 10, **M(bev=0.0008)))
    g.body(prism([(0.218, 0.008), (0.242, 0.01, 0.002), (0.244, 0.016, 0.002), (0.218, 0.017)], -half - 0.0075,
                 -half - 0.0035, bev=0.0008, **M(STEEL_LIGHT)))
    # ---- cheek rest and butt pad
    g.body(side([(0.13, 0.046), (0.148, 0.065), (0.262, 0.065), (0.286, 0.046)], 0.0195, bev=0.0045,
                **P(POLY_DARK)))
    pad = side([(0.296, 0.053), (0.313, 0.05, 0.005), (0.313, -0.065, 0.005), (0.296, -0.068)], half + 0.0012,
               bev=0.003, **R())
    for k in range(6):
        pad.cut(box(-0.05, 0.05, -0.052 + k * 0.018, -0.045 + k * 0.018, 0.3095, 0.33, fine=True))
    g.body(pad)
    g.body(sweep([(0.246, -0.052), (0.25, -0.068), (0.268, -0.072), (0.274, -0.06)], 0.012, 0.0035,
                 **M(STEEL_DARK, bev=0.0006)))
    # ---- magazine behind the grip
    curved_mag(g, (0.166, -0.01), (0.173, -0.1), (0.143, -0.188), 0.0265, 0.027, POLY_LIGHT, dark=POLY, cross=0)
    g.anchor(muzzle=(0, 0.012, -0.43), sight=(0, 0.147, 0.09), grip=(0, -0.075, -0.015), support=(0, -0.07, -0.175),
             mag_at=(0, -0.12, 0.16))
    return g


# ================================================================== AS Val

def asval():
    g = Gun("asval")
    yb = 0.016
    half = 0.0178
    rec = ak_receiver(g, -0.09, 0.126, 0.035, -0.02, half)
    rec.cut(box(0.006, 0.03, 0.022, 0.04, -0.06, 0.002))
    g.body(rec)
    cover = section([(-half, 0.032), (half, 0.032), (half, 0.04, 0.002), (0.0095, 0.049, 0.002),
                     (-0.0095, 0.049, 0.002), (-half, 0.04, 0.002)], -0.036, 0.11, bev=0.001, **M(STEEL_LIGHT))
    cover.cut(box(0.004, 0.03, 0.028, 0.047, -0.06, 0.002))
    g.body(cover)
    g.body(section([(-half, 0.032), (half, 0.032), (half, 0.038, 0.002), (0.009, 0.046, 0.002),
                    (-0.009, 0.046, 0.002), (-half, 0.038, 0.002)], 0.109, 0.126, bev=0.0012, **M()))
    for z in (0.052, 0.068, 0.084):
        g.body(section([(-0.0185, 0.0335), (0.0185, 0.0335), (0.0185, 0.0408, 0.002), (0.01, 0.0502, 0.002),
                        (-0.01, 0.0502, 0.002), (-0.0185, 0.0408, 0.002)], z, z + 0.007, bev=0.0008, fine=True, **M()))
    g.body(box(-0.0055, 0.0055, 0.035, 0.045, 0.122, 0.132, c=0.002, **B()))
    g.action(box(0.002, 0.0158, 0.0235, 0.0355, -0.058, 0.0, c=0.003, **B((0.24, 0.24, 0.25))))
    charging_handle(g, -0.012, 0.0285, 0.0178)
    # selector, and the cross safety in the guard
    g.body(prism([(-0.042, 0.011, 0.002), (-0.03, 0.018), (0.055, 0.018), (0.075, 0.02, 0.003), (0.081, 0.009, 0.004),
                  (0.07, 0.002, 0.003), (0.056, 0.009), (-0.032, 0.01)], half - 0.0005, half + 0.0024, bev=0.0008,
                 **M(STEEL_DARK)))
    g.body(pin(0.068, 0.011, half + 0.0018, r=0.004, side_=1, fine=False))
    # the optic rail on the left side
    g.body(prism([(-0.062, -0.002), (-0.056, 0.016), (0.056, 0.016), (0.062, -0.002)], -half - 0.0032, -half + 0.001,
                 bev=0.001, **M()))
    g.body(prism([(-0.054, 0.002), (-0.054, 0.012), (0.054, 0.012), (0.054, 0.002)], -half - 0.0062, -half - 0.0025,
                 bev=0.0014, **M(STEEL_LIGHT)))
    for z, y in ((-0.078, -0.006), (-0.078, 0.022), (0.016, -0.01), (0.04, -0.01), (0.108, -0.006), (0.108, 0.024)):
        g.body(pin(z, y, half))
    g.both("body", prism([(-0.086, -0.0165), (0.1, -0.0165), (0.096, -0.012), (-0.086, -0.012)],
                         half - 0.001, half + 0.0011, bev=0.0006, fine=True, **M(STEEL_LIGHT)))
    # ---- the integral suppressor
    g.body(lathe([(-0.2, 0.0), (-0.2, 0.0165), (-0.088, 0.0165), (-0.088, 0.0)], (0, yb), n=16,
                 **M(STEEL_DARK, bev=0.0)))
    sup = lathe([(-0.465, 0.0), (-0.465, 0.0135), (-0.457, 0.0185), (-0.446, 0.0185), (-0.446, 0.0215),
                 (-0.422, 0.0215), (-0.42, 0.0203), (-0.214, 0.0203), (-0.212, 0.0222), (-0.196, 0.0222),
                 (-0.186, 0.0175), (-0.186, 0.0)], (0, yb), n=16, **M(bev=0.0))
    sup.cut(cyl(0.0058, -0.49, -0.443, (0, yb), n=10))
    g.body(sup)
    for z0, z1 in ((-0.236, -0.228), (-0.322, -0.314), (-0.386, -0.378)):
        g.body(lathe([(z0, 0.0198), (z0, 0.0216), (z1, 0.0216), (z1, 0.0198)], (0, yb), n=16, closed=True,
                     fine=True, **M(STEEL_DARK, bev=0.0)))
    for k in range(12):                                                                          # the grip collar
        g.body(box(-0.0022, 0.0022, yb + 0.0205, yb + 0.0234, -0.211, -0.197, c=0.0009, fine=True,
                   **M(STEEL_DARK, bev=0.0006)).rot("Z", (k + 0.5) * math.pi / 6, (0, yb, 0)))
    g.body(box(-0.0052, 0.0052, yb - 0.0255, yb - 0.017, -0.222, -0.196, c=0.0015, **M(STEEL_DARK)))  # latch
    # front sight: clamp on the suppressor, tower, post and ears
    g.body(lathe([(-0.444, 0.019), (-0.444, 0.0232), (-0.424, 0.0232), (-0.424, 0.019)], (0, yb), n=16, closed=True,
                 **M(STEEL_DARK, bev=0.0)))
    g.body(side([(-0.446, 0.034), (-0.442, 0.058), (-0.426, 0.058), (-0.418, 0.034)], 0.006, bev=0.0016, **M()))
    g.body(cyl(0.0015, 0.055, 0.0745, (0, -0.434), "y", 8, **M(STEEL_DARK, bev=0.0)))
    g.both("body", prism([(-0.442, 0.054), (-0.441, 0.081, 0.003), (-0.438, 0.087, 0.002), (-0.43, 0.087, 0.002),
                          (-0.427, 0.081, 0.003), (-0.426, 0.054)], 0.0058, 0.0092, bev=0.0008, **M()))
    # rear sight on the receiver's front
    g.body(side([(-0.09, 0.03), (-0.086, 0.052, 0.003), (-0.074, 0.058, 0.003), (-0.036, 0.058, 0.002),
                 (-0.03, 0.044), (-0.03, 0.032)], 0.0135, bev=0.0018, **M()))
    g.body(side([(-0.078, 0.056), (-0.078, 0.061), (-0.057, 0.0672), (-0.057, 0.0615)], 0.0065, bev=0.0008,
                **M(STEEL_DARK)))
    leaf = side([(-0.06, 0.059), (-0.06, 0.0662), (-0.052, 0.0756, 0.001), (-0.045, 0.0756, 0.001), (-0.045, 0.056),
                 (-0.05, 0.056)], 0.006, bev=0.0006, **M(STEEL_DARK))
    leaf.cut(box(-0.0022, 0.0022, 0.0716, 0.09, -0.07, -0.03))
    g.body(leaf)
    g.body(cyl(0.0042, -0.0168, 0.0168, (0.05, -0.066), "x", 10, fine=True, **M(STEEL_LIGHT, bev=0.0006)))
    # ---- handguard under the suppressor's back, with its ribs
    g.body(section([(-0.012, -0.022, 0.003), (0.012, -0.022, 0.003), (0.0235, -0.01), (0.0245, 0.016),
                    (0.02, 0.025), (0.013, 0.025), (0.013, 0.004), (-0.013, 0.004), (-0.013, 0.025), (-0.02, 0.025),
                    (-0.0245, 0.016), (-0.0235, -0.01)], -0.19, -0.086, bev=0.0022, **P()))
    for k in range(6):
        z = -0.178 + k * 0.0145
        g.both("body", prism([(z, -0.008), (z + 0.004, 0.014), (z + 0.011, 0.014), (z + 0.007, -0.008)],
                             0.0232, 0.0266, bev=0.0009, fine=True, **P(POLY_DARK)))
    g.body(box(-0.023, 0.023, -0.023, 0.028, -0.095, -0.083, c=0.006, **M(STEEL_DARK)))
    # ---- trigger group and grip
    guard(g, -0.016, 0.052, -0.019, depth=0.027, w=0.012, h=0.0032)
    trigger(g, 0.014, -0.019, drop=0.02)
    g.body(side([(-0.02, -0.018), (-0.019, -0.034), (-0.013, -0.042, 0.002), (-0.008, -0.04, 0.002),
                 (-0.011, -0.018)], 0.0056, bev=0.0012, **M(STEEL_LIGHT)))
    g.body(side([(0.048, -0.016), (0.056, -0.042), (0.059, -0.052), (0.063, -0.062), (0.07, -0.11, 0.003),
                 (0.109, -0.104, 0.005), (0.099, -0.07, 0.012), (0.092, -0.034), (0.1, -0.018, 0.003)], 0.0148,
                bev=0.0052, **P(POLY_DARK)))
    g.both("body", prism([(0.068, -0.036), (0.078, -0.096), (0.096, -0.094), (0.084, -0.036)], 0.0138, 0.016,
                         bev=0.0008, **P(POLY)))
    g.both("body", pin(0.081, -0.062, 0.016, r=0.0034, side_=1))
    # ---- the side-folding skeleton stock
    g.body(side([(0.124, -0.018), (0.124, 0.037), (0.15, 0.037, 0.003), (0.154, 0.02), (0.142, -0.018)], 0.0158,
                bev=0.002, **M()))
    g.body(cyl(0.0052, -0.022, 0.04, (-0.0165, 0.133), "y", 10, **B((0.18, 0.18, 0.19), bev=0.0008)))  # hinge
    g.body(sweep([(0.14, 0.027), (0.4, 0.027)], 0.0125, 0.0125, n=10, **M(STEEL_DARK, bev=0.0)))
    g.body(sweep([(0.136, -0.01), (0.399, -0.058)], 0.0125, 0.0125, n=10, **M(STEEL_DARK, bev=0.0)))
    g.body(side([(0.226, 0.021), (0.23, 0.036), (0.33, 0.036), (0.338, 0.021)], 0.0105, bev=0.0032,
                **P(POLY_DARK)))                                                                  # cheek sleeve
    g.body(side([(0.382, 0.037), (0.398, 0.046, 0.003), (0.398, -0.072, 0.003), (0.384, -0.068), (0.39, -0.03),
                 (0.39, 0.01)], 0.0105, bev=0.0022, **M()))
    pad = side([(0.397, 0.047), (0.41, 0.044, 0.004), (0.41, -0.07, 0.004), (0.397, -0.073)], 0.0128, bev=0.0025,
               **R())
    for k in range(6):
        pad.cut(box(-0.03, 0.03, -0.056 + k * 0.017, -0.05 + k * 0.017, 0.4072, 0.43, fine=True))
    g.body(pad)
    # ---- magazine: twenty rounds, ribbed polymer
    curved_mag(g, (-0.046, -0.004), (-0.049, -0.072), (-0.078, -0.128), 0.027, 0.027, POLY, dark=POLY_DARK,
               rails=False, cross=5, shell=BRASS)
    g.mag(side(band(bez((-0.046, -0.02), (-0.052, -0.074), (-0.076, -0.12), 5), 0.007), 0.0148, bev=0.001,
               **P(POLY_DARK)))
    g.anchor(muzzle=(0, 0.016, -0.465), sight=(0, 0.074, -0.05), grip=(0, -0.06, 0.075), support=(0, -0.03, -0.14),
             mag_at=(0, -0.08, -0.05))
    return g


BUILDERS = [type95, ak47, asval]
