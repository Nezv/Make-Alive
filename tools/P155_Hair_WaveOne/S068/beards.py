"""The three male beards (S068), on the standard head. ("b", around, up, lift[, drop, forward]) is a point on the beard
surface seen from its pivot (behind the mouth): around 0 front, up in degrees (0 level with the nose's base)."""
import kit
from kit import lock, mirrored


def both(p, specs, *a, **k):
    lock(p, specs, *a, **k)
    lock(p, mirrored(specs), *a, hand=-1, **k)


def moustache(p, width, thick, droop, lift=0.0):
    """Two thick pieces from under the nose out past the mouth's corners. droop: the up-angle of their points."""
    both(p, [("b", -1.2, -7.0, 0.0046 + lift), ("b", 9, -6.6, 0.0083 + lift), ("b", 18, -8.5, 0.008 + lift),
             ("b", 25, -15, 0.0065 + lift), ("b", 29, droop, 0.004 + lift)], width, thick, stations=7,
         widths=(0.85, 1.0, 0.9, 0.65, 0.0), curl=0.16)


# ---------------------------------------------------------------- the reference's short boxed beard


def boxed(style):
    p = kit.Part(style, "beard")
    #      around, lower, upper, lift low, mid, up, drop
    kit.band(p, [(0, -50, -21.5, 0.0105, 0.0105, 0.0030, 0.007),
                 (11, -53, -21, 0.0105, 0.0100, 0.0030, 0.008),
                 (19, -58, -19, 0.0090, 0.0085, 0.0028, 0.006),
                 (27, -60, -9, 0.0070, 0.0070, 0.0020, 0.003),
                 (38, -61, -17, 0.0060, 0.0060, 0.0014, 0.001),
                 (55, -62, -19, 0.0055, 0.0055, 0.0014, 0.0),
                 (72, -60, -14, 0.0050, 0.0050, 0.0014, 0.0),
                 (83, -52, -3, 0.0035, 0.0040, 0.0014, 0.0)], columns=23, rows=6)
    moustache(p, 0.0150, 0.0080, -21, lift=0.0016)
    # the corners of the mouth down into the chin
    both(p, [("b", 27, -11, 0.0040), ("b", 28, -19, 0.0065), ("b", 22, -27, 0.0088), ("b", 13, -33, 0.0095)],
         0.012, 0.005, stations=5, widths=(0.6, 1.0, 0.9, 0.0))
    # soul patch under the lower lip
    lock(p, [("b", 0, -19.5, 0.0030), ("b", 0, -24, 0.0072), ("b", 0, -31, 0.0105)], 0.019, 0.005, stations=4,
         widths=(0.85, 1.0, 0.65, 0.0), curl=0.2)
    # the chin's blunt points
    lock(p, [("b", 0, -29, 0.0095), ("b", 0, -39, 0.0125), ("b", 0, -49, 0.0105, 0.012, 0.001)], 0.032, 0.008,
         stations=5, widths=(0.75, 1.0, 0.85, 0.0))
    both(p, [("b", 14, -31, 0.0085), ("b", 15, -43, 0.0108), ("b", 13, -55, 0.0085, 0.008)], 0.023, 0.007,
         stations=5, widths=(0.75, 1.0, 0.8, 0.0))
    return p


# ---------------------------------------------------------------- full beard


def full(style):
    p = kit.Part(style, "beard")
    kit.band(p, [(0, -50, -21.5, 0.017, 0.016, 0.0040, 0.020),
                 (12, -54, -21, 0.017, 0.0155, 0.0040, 0.020),
                 (20, -59, -19, 0.0155, 0.014, 0.0040, 0.017),
                 (27, -61, -7, 0.0135, 0.0125, 0.0030, 0.014),
                 (40, -63, -10, 0.0125, 0.0115, 0.0020, 0.011),
                 (57, -63, -9, 0.0115, 0.0100, 0.0020, 0.008),
                 (74, -62, -6, 0.0095, 0.0085, 0.0020, 0.005),
                 (85, -53, -2, 0.0065, 0.0065, 0.0020, 0.002)], columns=19, rows=6)
    moustache(p, 0.0200, 0.0120, -29, lift=0.003)
    both(p, [("b", 28, -12, 0.008), ("b", 29, -23, 0.014), ("b", 22, -35, 0.019), ("b", 14, -45, 0.020, 0.010)],
         0.022, 0.008, stations=5)
    lock(p, [("b", 0, -20, 0.004), ("b", 0, -27, 0.0125), ("b", 0, -37, 0.0165)], 0.026, 0.008, stations=4,
         widths=(0.8, 1.0, 0.0))
    # the ragged lower edge: broad points hanging below the chin and along the jaw, side by side
    lock(p, [("b", 0, -31, 0.016), ("b", 0, -45, 0.0165, 0.006), ("b", 0, -50, 0.008, 0.032)],
         0.052, 0.014, stations=6, widths=(0.6, 1.0, 0.75, 0.0))
    both(p, [("b", 18, -34, 0.015), ("b", 18, -52, 0.018, 0.014, 0.002), ("b", 14, -57, 0.015, 0.026, 0.002)],
         0.040, 0.011, stations=6, widths=(0.6, 1.0, 0.75, 0.0))
    both(p, [("b", 36, -28, 0.011), ("b", 35, -52, 0.0150, 0.008), ("b", 30, -62, 0.012, 0.019)], 0.034, 0.009,
         stations=5, widths=(0.55, 1.0, 0.8, 0.0))
    both(p, [("b", 56, -24, 0.009), ("b", 54, -48, 0.0125, 0.002), ("b", 48, -63, 0.010, 0.013)], 0.031, 0.008,
         stations=5, widths=(0.55, 1.0, 0.8, 0.0))
    both(p, [("b", 80, -12, 0.005), ("b", 76, -38, 0.0095), ("b", 70, -60, 0.008, 0.009)], 0.022, 0.007,
         stations=5, widths=(0.55, 1.0, 0.8, 0.0))
    return p


# ---------------------------------------------------------------- goatee with moustache


def goatee(style):
    p = kit.Part(style, "beard")
    kit.band(p, [(0, -50, -22, 0.0095, 0.0095, 0.0028, 0.006),
                 (10, -53, -22, 0.0090, 0.0090, 0.0028, 0.006),
                 (18, -56, -23, 0.0075, 0.0075, 0.0022, 0.004),
                 (24, -55, -29, 0.0050, 0.0055, 0.0015, 0.001),
                 (29, -51, -38, 0.0025, 0.0030, 0.0012, 0.0)], columns=15, rows=6)
    moustache(p, 0.0135, 0.0075, -23)
    # the arms of the ring, from the moustache's ends down into the chin
    both(p, [("b", 28, -12, 0.0040), ("b", 28.5, -21, 0.0062), ("b", 25, -31, 0.0085), ("b", 17, -40, 0.0100)],
         0.0200, 0.0055, stations=6, widths=(0.6, 1.0, 1.0, 0.0), curl=0.14)
    lock(p, [("b", 0, -20, 0.0028), ("b", 0, -26, 0.0072), ("b", 0, -34, 0.0105)], 0.017, 0.005, stations=4,
         widths=(0.85, 1.0, 0.0), curl=0.2)
    # one long point at the chin, a shorter one each side of it
    lock(p, [("b", 0, -31, 0.0090), ("b", 0, -45, 0.0100, 0.004), ("b", 0, -50, 0.005, 0.022)],
         0.042, 0.010, stations=6, widths=(0.65, 1.0, 0.7, 0.0))
    both(p, [("b", 13, -33, 0.0080), ("b", 14, -50, 0.0110, 0.005), ("b", 10, -55, 0.009, 0.014, 0.001)], 0.028,
         0.007, stations=5, widths=(0.6, 1.0, 0.75, 0.0))
    return p


VARIANTS = {"boxed": boxed, "full": full, "goatee": goatee}
