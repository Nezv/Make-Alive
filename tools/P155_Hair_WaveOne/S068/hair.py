"""The three male hair variants (S068), each a table of locks on the standard head. Degrees `around`: 0 front, 90 the
head's left, 180 back. ("s", around, up, lift) on the scalp; ("c", around, height from the scalp's middle, distance
from its upright axis) for hair that hangs; ("k", around, height, lift) on the skin. Metres on the standard head."""
import numpy as np

import kit
from kit import lock, mirrored

# ---------------------------------------------------------------- the reference's swept medium-length hair
# parted on his left; the front swoops across to his right, both sides fall over the ears to the jaw


def swept(style):
    p = kit.Part(style, "scalp")
    kit.cap(p, ([(0, 0.0022, 0.009), (60, 0.0030, 0.012), (110, 0.005, 0.012), (180, 0.004, 0.010)], 0.012),
            around=24, rings=6)
    # the body of the hair behind and over the ears: (around, root up, bulge height, bulge r, end height, end r)
    back = [(76, 22, -0.052, 0.100, -0.100, 0.084), (90, 18, -0.058, 0.115, -0.116, 0.097),
            (104, 12, -0.062, 0.114, -0.112, 0.096), (118, 8, -0.060, 0.102, -0.122, 0.088),
            (134, 6, -0.064, 0.098, -0.114, 0.083), (150, 6, -0.066, 0.097, -0.122, 0.081),
            (165, 6, -0.068, 0.096, -0.114, 0.079), (180, 6, -0.070, 0.096, -0.124, 0.079)]
    cols = []
    for i, (a, up, mz, mr, ez, er) in enumerate(back):
        side = 1 if a <= 180 else -1
        a = a if a <= 180 else a - 360
        ez += 0.005 if side < 0 and i % 2 else 0.0
        cols.append([("s", a, up + 24, 0.003), ("s", a, up, 0.008), ("c", a, mz, mr * 0.95),
                     ("c", a, (mz + ez) / 2 - 0.006, (mr + er) / 2), ("c", a, ez, er)])
    kit.sheet(p, cols, thick=0.008, rows=6)

    # his right of the parting: three big sweeps across the top and down
    lock(p, [("s", 22, 11, 0.002), ("s", 2, 19, 0.017), ("s", -25, 18, 0.022), ("s", -50, 8, 0.020),
             ("c", -64, -0.034, 0.098), ("c", -75, -0.082, 0.107), ("c", -80, -0.120, 0.095),
             ("c", -92, -0.136, 0.108)], 0.042, 0.012, stations=9, widths=(0.35, 0.95, 1.0, 0.85, 0.62, 0.0))
    lock(p, [("s", 26, 30, 0.004), ("s", -2, 41, 0.021), ("s", -45, 38, 0.024), ("s", -75, 18, 0.024),
             ("c", -83, -0.045, 0.106), ("c", -90, -0.098, 0.106), ("c", -86, -0.140, 0.095)],
         0.050, 0.012, stations=9)
    lock(p, [("s", 30, 48, 0.004), ("s", -10, 62, 0.019), ("s", -70, 48, 0.021), ("c", -98, -0.004, 0.101),
             ("c", -103, -0.062, 0.115), ("c", -103, -0.112, 0.098), ("c", -112, -0.133, 0.103)],
         0.056, 0.012, stations=8, widths=(0.35, 0.95, 1.0, 0.75, 0.0))
    lock(p, [("s", 36, 66, 0.004), ("s", -70, 76, 0.016), ("s", -118, 45, 0.019), ("c", -122, -0.035, 0.108),
             ("c", -128, -0.095, 0.094), ("c", -122, -0.140, 0.086)], 0.054, 0.011, stations=8, widths=(0.3, 0.95, 1.0, 0.75, 0.0))
    # a short loose piece under the front swoop, at the temple
    lock(p, [("s", -35, 17, 0.006), ("s", -58, 12, 0.016), ("c", -63, -0.040, 0.088), ("c", -64, -0.074, 0.084)],
         0.022, 0.008, stations=6)

    # his left of the parting: the curtain beside the face and two behind it
    lock(p, [("s", 20, 11, 0.002), ("s", 31, 19, 0.018), ("s", 48, 14, 0.021), ("s", 63, 4, 0.019),
             ("c", 66, -0.040, 0.099), ("c", 73, -0.084, 0.108), ("c", 70, -0.118, 0.095),
             ("c", 79, -0.136, 0.101)], 0.039, 0.012, stations=9, widths=(0.35, 0.95, 1.0, 0.85, 0.62, 0.0))
    lock(p, [("s", 17, 29, 0.003), ("s", 45, 40, 0.022), ("s", 75, 27, 0.025), ("c", 83, -0.028, 0.105),
             ("c", 92, -0.082, 0.117), ("c", 90, -0.128, 0.098), ("c", 100, -0.146, 0.101)],
         0.047, 0.012, stations=9)
    lock(p, [("s", 14, 48, 0.003), ("s", 55, 61, 0.020), ("s", 98, 40, 0.022), ("c", 110, -0.024, 0.110),
             ("c", 114, -0.080, 0.108), ("c", 108, -0.136, 0.090)], 0.056, 0.012, stations=8, widths=(0.35, 0.95, 1.0, 0.75, 0.0))
    lock(p, [("s", 8, 70, 0.003), ("s", 90, 73, 0.016), ("s", 135, 44, 0.019), ("c", 138, -0.036, 0.108),
             ("c", 134, -0.096, 0.094), ("c", 140, -0.138, 0.090)], 0.054, 0.011, stations=8, widths=(0.3, 0.95, 1.0, 0.75, 0.0))

    # the back
    for a, end, turn in [(180, -0.146, 0), (158, -0.132, 4), (-157, -0.144, -4)]:
        lock(p, [("s", a - 120 if a > 0 else a + 120, 82, 0.005), ("s", a, 48, 0.022), ("c", a, -0.018, 0.106),
                 ("c", a, -0.074, 0.101), ("c", a + turn, end, 0.083)], 0.060, 0.011, stations=7, widths=(0.2, 0.9, 1.0, 0.75, 0.0))
    for a, end in [(125, -0.140), (169, -0.130), (-125, -0.136)]:
        lock(p, [("s", a, 22, 0.009), ("c", a, -0.046, 0.104), ("c", a, -0.092, 0.099), ("c", a + 5, end, 0.090)],
             0.040, 0.009, stations=6)
    return p


# ---------------------------------------------------------------- short crop
# close sides, a thick top of short pointed pieces pushed forward into a ragged fringe


def crop_line(deg, k):
    if deg < 48:
        return 0.0055 if k % 2 else 0.001                # the ragged forehead
    if 105 <= deg <= 140:
        return 0.012                                     # down behind the ear
    return 0.005 if deg > 150 and k % 2 else 0.0


def crop(style):
    p = kit.Part(style, "scalp")
    kit.cap(p, ([(0, 0.0045, 0.012), (45, 0.0045, 0.011), (75, 0.0035, 0.005), (110, 0.003, 0.0045),
                 (180, 0.0025, 0.0045)], 0.013), around=26, rings=7,
            hairline=crop_line)
    # fringe: short pieces from the top front down to the hairline, leaning to his right
    for a, end, w in [(40, 8, 0.025), (24, 12, 0.027), (8, 5, 0.029), (-8, 10, 0.028), (-24, 4, 0.028),
                      (-40, 9, 0.025)]:
        lock(p, [("s", a + 14, 47, 0.008), ("s", a + 5, 28, 0.019), ("s", a - 5, end + 5, 0.015),
                 ("s", a - 11, end - 3, 0.007)], w, 0.009, stations=6)
    # the top: two more rows behind, each overlapping the roots of the one before
    for a, w in [(48, 0.027), (20, 0.031), (-8, 0.031), (-36, 0.029), (-58, 0.024)]:
        lock(p, [("s", a + 22, 67, 0.007), ("s", a + 8, 52, 0.021), ("s", a - 4, 37, 0.017)], w, 0.009, stations=5)
    for a, up, w in [(90, 66, 0.030), (35, 78, 0.034), (-30, 76, 0.034), (-88, 64, 0.030)]:
        lock(p, [("s", 175, up - 6, 0.006), ("s", a * 1.7, 81, 0.020), ("s", a, up - 10, 0.015)], w, 0.009,
             stations=5)
    for a in (140, 180, -140):
        lock(p, [("s", a * 0.4, 86, 0.006), ("s", a, 68, 0.016), ("s", a, 49, 0.007)], 0.032, 0.008, stations=5)
    # close-cut pieces round the sides and back, barely proud of the cap
    for a, up, low, w in [(112, 36, 6, 0.024), (-112, 36, 6, 0.024), (140, 30, -10, 0.028), (-140, 30, -10, 0.028),
                          (168, 32, -8, 0.030), (-165, 31, -9, 0.030), (96, 45, 20, 0.022), (-96, 45, 20, 0.022),
                          (155, 5, -30, 0.026), (-155, 5, -30, 0.026), (180, 8, -26, 0.026)]:
        lock(p, [("s", a - 9 if a > 0 else a + 9, up + 9, 0.003), ("s", a, up - 4, 0.0078), ("s", a, low, 0.0035)],
             w, 0.0040, stations=5, widths=(0.7, 1.0, 0.8, 0.0))
    # sideburns, and two points at the nape
    for s in (1, -1):
        sideburn(p, s)
        lock(p, [("s", 168 * s, -16, 0.003), ("s", 166 * s, -30, 0.005), ("s", 163 * s, -43, 0.002)], 0.022, 0.004,
             stations=4)
    return p


def sideburn(p, s, length=-0.062):
    """In front of the ear: a wedge, wide in the temple, narrowing toward the beard. s: 1 his left, -1 right."""
    lock(p, [("s", 70 * s, 28, 0.002), ("s", 70 * s, 14, 0.0042), ("k", 71 * s, -0.022, 0.0038),
             ("k", 72 * s, -0.043, 0.0042), ("k", 72 * s, length, 0.003)], 0.046, 0.0035, stations=7,
         widths=(0.9, 1.0, 0.68, 0.46, 0.34, 0.0), curl=0.0, skew=0.0)


# ---------------------------------------------------------------- side part
# parted high on his left: a raised front swept over to his right, the rest combed down short


def side_part(style):
    p = kit.Part(style, "scalp")
    kit.cap(p, ([(0, 0.004, 0.011), (50, 0.0045, 0.010), (90, 0.004, 0.0075), (180, 0.003, 0.007)], 0.012),
            around=26, rings=7, hairline=lambda deg, k: float(np.interp(deg, [0, 14, 30, 46, 60], [0.0035, 0.002, -0.0, 0.0015, 0])))
    part = 34                                        # degrees around where the parting meets the hairline
    # the raised front: from the parting up and over to his right temple
    lock(p, [("s", part - 3, 12, 0.003), ("s", 18, 23, 0.027), ("s", -10, 28, 0.034), ("s", -38, 26, 0.025),
             ("s", -64, 19, 0.012), ("s", -88, 12, 0.005)], 0.033, 0.015, stations=9,
         widths=(0.45, 1.0, 1.0, 0.8, 0.55, 0.0))
    lock(p, [("s", part + 1, 22, 0.003), ("s", 12, 37, 0.025), ("s", -24, 43, 0.028), ("s", -58, 36, 0.018),
             ("s", -92, 23, 0.008), ("s", -118, 8, 0.004)], 0.036, 0.013, stations=9)
    lock(p, [("s", part + 4, 36, 0.003), ("s", 8, 55, 0.020), ("s", -40, 59, 0.022), ("s", -84, 45, 0.013),
             ("s", -120, 25, 0.006), ("s", -142, 4, 0.004)], 0.038, 0.011, stations=9)
    lock(p, [("s", part + 12, 50, 0.003), ("s", 15, 72, 0.016), ("s", -80, 72, 0.016), ("s", -130, 46, 0.009),
             ("s", -165, 20, 0.004)], 0.040, 0.010, stations=8)
    lock(p, [("s", 70, 66, 0.003), ("s", 160, 80, 0.013), ("s", -172, 52, 0.011), ("s", 176, 16, 0.005),
             ("s", 178, -14, 0.003)], 0.040, 0.009, stations=8)
    # low across the forehead, under the raised front: the hairline broken by their edges
    lock(p, [("s", part - 6, 11, 0.0025), ("s", 8, 14, 0.012), ("s", -22, 17, 0.015), ("s", -52, 11, 0.007),
             ("s", -70, 4, 0.003)], 0.022, 0.007, stations=7)
    lock(p, [("s", 12, 10, 0.0025), ("s", -10, 11, 0.009), ("s", -30, 6, 0.007), ("s", -42, 1, 0.003)], 0.015,
         0.006, stations=5)
    lock(p, [("s", part + 3, 11, 0.0025), ("s", 46, 14, 0.009), ("s", 62, 12, 0.007), ("s", 80, 6, 0.003)], 0.018,
         0.006, stations=5)
    # his left of the parting: combed down and back, close
    lock(p, [("s", part + 9, 13, 0.003), ("s", 56, 25, 0.012), ("s", 82, 24, 0.010), ("s", 108, 12, 0.006),
             ("s", 130, -6, 0.003)], 0.024, 0.007, stations=8)
    lock(p, [("s", part + 15, 27, 0.003), ("s", 68, 41, 0.012), ("s", 104, 33, 0.010), ("s", 136, 13, 0.006),
             ("s", 158, -12, 0.003)], 0.029, 0.007, stations=8)
    lock(p, [("s", part + 24, 45, 0.003), ("s", 86, 55, 0.011), ("s", 128, 40, 0.009), ("s", 160, 16, 0.005),
             ("s", 172, -15, 0.003)], 0.031, 0.007, stations=7)
    # lower back and sides
    for a in (-108, -135):
        lock(p, [("s", a + 28, 31, 0.004), ("s", a - 4, 15, 0.010), ("s", a - 24, -8, 0.003)], 0.027, 0.006,
             stations=5)
    for a, low in [(148, -38), (167, -43), (-170, -37), (-150, -40)]:
        lock(p, [("s", a, 4, 0.004), ("s", a + 2, -18, 0.007), ("s", a + 3, low, 0.002)], 0.027, 0.006, stations=5)
    for s in (1, -1):
        sideburn(p, s, -0.058)
    return p


VARIANTS = {"swept": swept, "crop": crop, "side_part": side_part}
