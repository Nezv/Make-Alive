"""S012 check: the shop street from make_street over many seeds. Plain Python, no Blender.

    python tools/P242_City_WaveFour/buildings/check_street.py [--seeds 200] [--first 1]

For every seed: two rows of lots with their fronts on the pavement line (x = +-7) and their backs away from the
road; the lots of each stretch fill it exactly, between the street's ends and clear of the side street; footprints
never touch (at least 1.5 m apart); corner lots at the side street and the far end, with a street edge that faces
it; the shop-street mix (old town and centre, one size 5, mostly mixed and commercial); neighbours never look
alike; every building has a street door, and every street door opens onto the pavement (nothing between the door
and the lot line in front of it). Same seed, same street.json. Prints FAIL lines and a summary; exit code 1 on any.
"""
import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import spec as S  # noqa: E402

EPS = 0.011


def _seg_cross(a, b, c, d):
    return S.segments_cross(a, b, c, d)


def check(seed: int, length: float = 92.0) -> list[str]:
    bad = []
    st = S.make_street(seed, length)
    js = S.street_json(st)
    again = S.street_json(S.make_street(seed, length))
    if json.dumps(js, sort_keys=True) != json.dumps(again, sort_keys=True):
        bad.append("same seed, different street")
    z0, z1 = js["end_z"], js["far_z"]
    side_hi, side_lo = js["side_street"]
    bs = js["buildings"]
    specs = st["buildings"]

    # the mix
    sizes = [b["size"] for b in bs]
    if sizes.count(5) != 1:
        bad.append(f"{sizes.count(5)} size 5 buildings, not one")
    if any(b["sector"] not in ("old_town", "centre") for b in bs):
        bad.append("a sector other than old town or centre")
    shops = sum(1 for b in bs if b["use"] in ("mixed", "commercial"))
    if shops < 0.7 * len(bs):
        bad.append(f"only {shops} of {len(bs)} mixed or commercial")
    if len(bs) < 8:
        bad.append(f"only {len(bs)} buildings")

    for row, sign in (("left", -1.0), ("right", 1.0)):
        for sec, (hi, lo) in enumerate(((z0, side_hi), (side_lo, z1))):
            lots = [(b, s) for b, s in zip(bs, specs) if b["row"] == row and b["section"] == sec]
            if not lots:
                bad.append(f"{row} {sec}: no lots")
                continue
            # lots in order from the spawn end, each one's z span right after the last
            z = hi
            for b, s in lots:
                xs = [p[0] for p in b["lot"]]
                zs = [p[1] for p in b["lot"]]
                front = min(xs) if sign > 0 else max(xs)
                if abs(front - sign * S.STREET_FRONT_X) > EPS:
                    bad.append(f"{b['id']}: lot front at x = {front}, not on the pavement line")
                if (max(xs) if sign > 0 else -min(xs)) < S.STREET_FRONT_X + 5:
                    bad.append(f"{b['id']}: lot does not go back from the road")
                if abs(max(zs) - z) > EPS:
                    bad.append(f"{b['id']}: lot starts at z = {max(zs)}, the last ended at {z}")
                z = min(zs)
                if max(zs) > z0 + EPS or min(zs) < z1 - EPS:
                    bad.append(f"{b['id']}: lot outside the street's ends")
                if min(zs) < side_hi - EPS and max(zs) > side_lo + EPS:
                    bad.append(f"{b['id']}: lot in the side street")
                for x, zz in b["footprint"]:
                    if not (min(xs) - EPS <= x <= max(xs) + EPS and min(zs) - EPS <= zz <= max(zs) + EPS):
                        bad.append(f"{b['id']}: footprint outside its lot")
                        break
                if (sign > 0 and min(p[0] for p in b["footprint"]) < S.STREET_FRONT_X) or \
                        (sign < 0 and max(p[0] for p in b["footprint"]) > -S.STREET_FRONT_X):
                    bad.append(f"{b['id']}: building on the pavement")
            if abs(z - lo) > EPS:
                bad.append(f"{row} {sec}: the lots end at z = {z}, not at {lo}")
            # corners: the last lot of each stretch, and the first by the side street
            want = {lots[-1][0]["id"]: -1.0}
            if sec == 1:
                want[lots[0][0]["id"]] = 1.0
            for b, s in lots:
                faces = []
                for e in s["street_edges"]:
                    a, c = S.edges_of(s["footprint"])[e]
                    n = S.street_dir(s, *S.outward(a, c))
                    faces.append(n)
                side_facing = [n for n in faces if abs(n[1]) > 0.7]
                front_facing = [n for n in faces if n[0] * sign < -0.7]
                if not front_facing:
                    bad.append(f"{b['id']}: no street edge faces the road")
                if b["id"] in want:
                    if not b["corner"]:
                        bad.append(f"{b['id']}: should be a corner lot")
                    elif not any(n[1] * want[b["id"]] > 0.7 for n in side_facing):
                        bad.append(f"{b['id']}: its second street edge does not face the corner")
                elif b["corner"]:
                    bad.append(f"{b['id']}: a corner lot away from a corner")
            for (a, sa), (b, sb) in zip(lots, lots[1:]):
                if S.looks_alike(sa, sb):
                    bad.append(f"{a['id']} and {b['id']}: neighbours look alike")

    # no two footprints touch, anywhere on the street
    for i, a in enumerate(specs):
        for b in specs[i + 1:]:
            d = S.footprint_distance(a, b)
            if d < S.MIN_GAP - 1e-6:
                bad.append(f"{a['id']} and {b['id']}: footprints {d:.2f} m apart")

    # street doors open onto the pavement
    polys = [b["footprint"] for b in bs]
    for b, s in zip(bs, specs):
        if not b["doors"]:
            bad.append(f"{b['id']}: no street door")
        for d in b["doors"]:
            if d["w"] < 1.0 - 1e-6 or d["h"] < 2.2 - 1e-6:
                bad.append(f"{b['id']} {d['id']}: door {d['w']} x {d['h']} m")
            if abs(d["at"][1] - S.STREET_FLOOR_Y) > EPS:
                bad.append(f"{b['id']} {d['id']}: door not at the street floor")
            p = (d["at"][0], d["at"][2])
            n = d["normal"]
            # straight out to where the lot meets the street: the pavement line, the side street or the far end
            if abs(n[0]) > 0.7:
                reach = (abs(p[0]) - S.STREET_FRONT_X) + 0.3
                if n[0] * p[0] > 0:
                    bad.append(f"{b['id']} {d['id']}: a front door facing away from the road")
            else:
                ends = [z0, side_hi, side_lo, z1]
                reach = min((abs(p[1] - e) for e in ends if (e - p[1]) * n[1] > 0), default=None)
                if reach is None:
                    bad.append(f"{b['id']} {d['id']}: a side door facing no street")
                    continue
                reach += 0.3
            q0 = (p[0] + n[0] * 0.05, p[1] + n[1] * 0.05)
            q1 = (p[0] + n[0] * reach, p[1] + n[1] * reach)
            for poly in polys:
                if S.inside(q0, poly) or any(_seg_cross(q0, q1, poly[k], poly[(k + 1) % len(poly)])
                                             for k in range(len(poly))):
                    bad.append(f"{b['id']} {d['id']}: something stands between the door and the pavement")
                    break
        for sb in b["sign_blanks"]:
            if sb["at"][1] < S.STREET_FLOOR_Y + 2.4:
                bad.append(f"{b['id']} {sb['id']}: sign blank only {sb['at'][1]:.2f} m up")
    return bad


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=200)
    ap.add_argument("--first", type=int, default=1)
    a = ap.parse_args(argv)
    fails = 0
    counts = {"buildings": 0, "doors": 0, "blanks": 0}
    for seed in range(a.first, a.first + a.seeds):
        try:
            bad = check(seed)
        except Exception as exc:  # a street that cannot be made at all
            bad = [f"make_street failed: {exc!r}"]
        else:
            js = S.street_json(S.make_street(seed))
            counts["buildings"] += len(js["buildings"])
            counts["doors"] += sum(len(b["doors"]) for b in js["buildings"])
            counts["blanks"] += sum(len(b["sign_blanks"]) for b in js["buildings"])
        for line in bad[:6]:
            print(f"FAIL seed {seed}: {line}")
        fails += 1 if bad else 0
    print(f"{a.seeds - fails} of {a.seeds} streets pass; {counts['buildings']} buildings, {counts['doors']} street doors, "
          f"{counts['blanks']} sign blanks")
    print("PASS" if fails == 0 else "FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
