"""What was measured on Nez's references, and the cameras fitted to them (written to refs.json).

Pixel positions are in the references' own pixels (u right, v down). The front and diagonal pictures
are one figure seen from two sides: their cameras (turn, distance, lens, centre) are fitted together
from points picked in both. The side picture is another figure, facing left, taken with a long lens.

    python tools/P256_SurvivorBodies_WaveOne/standard_body/measure.py
"""
import json
import os

import numpy as np
from scipy.optimize import least_squares

HERE = os.path.dirname(os.path.abspath(__file__))

# where the head comes off: a plane through these two points, front and back of the neck
NECK_FRONT = (0.0, -0.075, 1.552)
NECK_BACK = (0.0, 0.065, 1.603)

# name: first guess (x, y, z), how far the fit may move it, front pixel, diagonal pixel, side (+1 the
# character's left, -1 its right, 0 on the middle line)
POINTS = [
    ("head_top", (0, .02, 1.80), (.005, .03, .004), (120, 20), (205, 17), 0),
    ("chin", (0, -.085, 1.566), (.005, .02, .01), (121, 80), (188, 121), 0),
    ("notch", (0, -.06, 1.49), (.005, .02, .025), (115, 104), (205, 156), 0),
    ("pec_mid", (0, -.115, 1.34), (.005, .02, .03), (112, 141), (170, 221), 0),
    ("arch_top", (0, -.12, 1.28), (.005, .02, .03), (113, 160), (169, 246), 0),
    ("navel", (0, -.11, 1.13), (.005, .02, .03), (114, 197), (170, 309), 0),
    ("crotch", (0, -.04, .90), (.005, .04, .04), (115, 262), None, 0),
    ("acromion", (.215, .02, 1.465), (.03, .03, .03), (185, 107), (291, 153), 1),
    ("acromion", (.215, .02, 1.465), (.03, .03, .03), (60, 114), None, -1),
    ("deltoid_out", (.255, .01, 1.39), (.04, .04, .04), (189, 128), (296, 177), 1),
    ("deltoid_out", (.255, .01, 1.39), (.04, .04, .04), (54, 133), None, -1),
    ("deltoid_tip", (.25, .0, 1.33), (.04, .04, .04), (183, 143), (272, 215), 1),
    ("pec_corner", (.14, -.08, 1.35), (.04, .03, .03), (162, 128), (232, 193), 1),
    ("pec_corner", (.14, -.08, 1.35), (.04, .03, .03), (70, 130), None, -1),
    ("elbow", (.285, .04, 1.13), (.04, .04, .04), (187, 182), (295, 292), 1),
    ("elbow", (.285, .04, 1.13), (.04, .04, .04), (59, 183), None, -1),
    ("wrist", (.29, -.01, .90), (.05, .06, .05), (189, 256), (265, 404), 1),
    ("wrist", (.29, -.01, .90), (.05, .06, .05), (49, 260), (155, 421), -1),
    ("fist", (.29, -.03, .84), (.05, .06, .05), (183, 274), (255, 432), 1),
    ("fist", (.29, -.03, .84), (.05, .06, .05), (50, 279), (151, 445), -1),
]

# the outline of the front picture: row v, the leftmost and rightmost pixel of the figure (arms)
FRONT_OUTLINE = [(112, 66, None), (125, 54, 189), (135, 53.5, 188.5), (150, 53, 190), (160, 55, 193), (175, 52, 196),
                 (188, 50, 198), (200, 45, 201), (210, 42, 201), (225, 41, 200), (240, 40.5, 200), (255, 40.5, 199),
                 (270, 40, 196), (285, 41, 195), (300, 73, 169), (320, 76, 170), (333, 79, 171)]
# the side picture's outline: row y, the front (left) and back (right) pixel
SIDE_OUTLINE = [(240, 305, 435), (260, 293, 445), (282, 281, 450), (303, 272, 453), (325, 264, 455), (348, 253, 455),
                (370, 262, 447), (398, 251, 440), (427, 254, 438), (470, 261, 435), (498, 255, 432), (528, 258, 414),
                (550, 267, 410), (592, 278, 433), (620, 282, 437), (648, 283, 431), (680, 274, 409), (720, 276, 413),
                (750, 275, 416), (815, 292, 420), (850, 300, 412), (880, 305, 405), (920, 318, 405), (954, 317, 416),
                (1008, 338, 434), (1045, 344, 442), (1087, 348, 440), (1135, 350, 422), (1180, 350, 418),
                (1225, 348, 421), (1268, 262, 428), (1290, 232, 426)]
SIZES = {"front": (235, 333), "diagonal": (427, 506), "side": (736, 1432)}
FILES = {k: "references/ref_standard_male_%s.jpeg" % k for k in SIZES}
# the side figure: its middle at pixel column 360; the near foot's sole (12 cm towards the camera) at
# row 1302 and the head's top at row 11.5, from 6.5 m at 1.1 m high
SIDE_CAMERA = {"yaw": np.pi / 2, "distance": 6.5, "focal": 4607.0, "cx": 360.0, "cy": 507.6, "height": 1.1}


def project(cam, p):
    yaw, dist, f, cx, cy, zc = (cam[k] for k in ("yaw", "distance", "focal", "cx", "cy", "height"))
    eye = np.array([dist * np.sin(yaw), -dist * np.cos(yaw), zc])
    forward = np.array([-np.sin(yaw), np.cos(yaw), 0.0])
    right = np.array([np.cos(yaw), np.sin(yaw), 0.0])
    d = np.atleast_2d(p) - eye
    depth = d @ forward
    return np.stack([cx + f * (d @ right) / depth, cy - f * d[:, 2] / depth], 1)


def as_camera(v):
    return dict(zip(("yaw", "distance", "focal", "cx", "cy", "height"), v))


def fit():
    names = list(dict.fromkeys(p[0] for p in POINTS))
    guess = {p[0]: np.array(p[1], float) for p in POINTS}
    free = {p[0]: np.array(p[2], float) for p in POINTS}

    def unpack(x):
        return ({"front": as_camera(x[0:6]), "diagonal": as_camera(x[6:12])},
                {n: x[12 + 3 * i:15 + 3 * i] for i, n in enumerate(names)})

    def residual(x):
        cams, places = unpack(x)
        r = []
        for name, _, _, front, diagonal, side in POINTS:
            q = places[name].copy()
            if side:
                q[0] *= side
            for cam, seen, loose in (("front", front, 2.5), ("diagonal", diagonal, 4.0)):
                if seen is not None:
                    r.extend((project(cams[cam], q)[0] - seen) / loose)
        for n in names:
            r.extend((places[n] - guess[n]) / free[n])
        for c in cams.values():
            r.append((c["distance"] - 4.0) / 1.5)
            r.append((c["height"] - 1.2) / 0.3)
        return np.array(r)

    x0 = np.concatenate([[np.radians(14), 4.0, 1050, 117, 150, 1.25], [np.radians(55), 4.0, 1800, 213, 250, 1.25]]
                        + [guess[n] for n in names])
    sol = least_squares(residual, x0, loss="soft_l1")
    cams, places = unpack(sol.x)
    worst = 0.0
    for name, _, _, front, diagonal, side in POINTS:
        q = places[name] * (np.array((side or 1, 1, 1)))
        for cam, seen in (("front", front), ("diagonal", diagonal)):
            if seen is not None:
                worst = max(worst, float(np.linalg.norm(project(cams[cam], q)[0] - seen)))
    return cams, places, worst


def main():
    cams, places, worst = fit()
    cams["side"] = dict(SIDE_CAMERA)
    for k, c in cams.items():
        c["size"] = SIZES[k]
        c["file"] = FILES[k]
        print("%-9s turned %5.1f deg, %.2f m away, lens %4.0f px" % (k, np.degrees(c["yaw"]), c["distance"], c["focal"]))
    print("worst point %.1f px" % worst)
    data = {"cameras": {k: {n: (list(v) if isinstance(v, tuple) else (v if isinstance(v, str) else float(v)))
                            for n, v in c.items()} for k, c in cams.items()},
            "places": {n: [round(float(v), 4) for v in p] for n, p in places.items()},
            "front_outline": FRONT_OUTLINE, "side_outline": SIDE_OUTLINE}
    with open(os.path.join(HERE, "refs.json"), "w", newline="\n") as f:
        json.dump(data, f, indent=1)


if __name__ == "__main__":
    main()
