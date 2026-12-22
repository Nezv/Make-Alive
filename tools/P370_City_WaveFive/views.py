#!/usr/bin/env python3
"""P370: seven camera places in a rolled city, for pictures of the same spots before and after a change.

    python tools/P370_City_WaveFive/views.py work/gated/city_preview/city_4242.json work/gated/P370/views_4242.json
    python tools/verify.py --city-seed 4242 --group-seed 7 --views work/gated/P370/views_4242.json --out <run folder>

The first argument is a layout of preview.py (`--seeds 4242`). Two skylines (from 900 m and from 330 m), the street at the
start, and a street each of the thickest downtown, old town, residential and suburb parts, at eye level."""
import json
import math
import sys
from pathlib import Path


def pick(city):
    houses = [(centre(b["footprint"]), b) for b in city["buildings"]]
    roads = [r for r in city["surfaces"]["roads"] if r["kind"] == "asphalt" and math.dist(r["a"], r["b"]) > 18]
    downtown = [p for p, b in houses if b["world_district"] == "downtown"] or [p for p, b in houses if b["world_district"] == "old_town"]
    heart = thickest(downtown or [p for p, _ in houses], 180)
    out = []
    for name, far, up in (("skyline", 900, 42), ("skyline_near", 330, 60)):
        ring = []
        for k in range(24):
            a = 2 * math.pi * k / 24
            at = (heart[0] + math.cos(a) * far, heart[1] + math.sin(a) * far)
            near = sum(1 for p, _ in houses if math.dist(p, at) < 160)
            ring.append((near, k, at))
        _, _, at = min(ring)
        out.append({"name": name, "cam": [*r2(at), up], "look": [*r2(heart), 22.0], "fov": 60 if far > 500 else 75})
    s = city["spawn"]
    x, z, (ux, uz) = s["at"][0], s["at"][2], s["facing"]
    out.append(along("start", (x, z), (ux, uz)))
    for district in ("downtown", "old_town", "residential", "suburbs"):
        here = [p for p, b in houses if b["world_district"] == district]
        if len(here) < 6:
            continue
        mid = thickest(here, 120)
        r = min(roads, key=lambda r: math.dist(mid, ((r["a"][0] + r["b"][0]) / 2, (r["a"][1] + r["b"][1]) / 2)))
        n = math.dist(r["a"], r["b"])
        out.append(along(district, r["a"], ((r["b"][0] - r["a"][0]) / n, (r["b"][1] - r["a"][1]) / n)))
    return {"views": out}


def centre(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def thickest(points, reach):
    return max(points, key=lambda p: (sum(1 for q in points if math.dist(p, q) < reach), p))


def r2(p):
    return [round(p[0], 2), round(p[1], 2)]


def along(name, at, u):
    return {"name": name, "cam": [*r2(at), 2.4], "look": [*r2((at[0] + u[0] * 40, at[1] + u[1] * 40)), 7.0], "fov": 85,
            "stand": r2((at[0] + u[0] * 6 - u[1] * 1.5, at[1] + u[1] * 6 + u[0] * 1.5))}


if __name__ == "__main__":
    got = pick(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")))
    Path(sys.argv[2]).write_text(json.dumps(got, indent=1), encoding="utf-8")
    print(sys.argv[2], [v["name"] for v in got["views"]])
