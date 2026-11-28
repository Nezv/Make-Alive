"""Draw a compact map's plan (S323): every floor side by side, rooms filled by section, doorways as
gaps, doors to buy in red with their price, stairs hatched with where they lead, blocks, spawns.

    python tools/map_plan.py hospital      -> references/shots/hospital_plan.png

Reads scripts/world/plans/<name>.json (the format is at the top of scripts/world/map_plan.gd).
North (+z) is up, the street (z = 0) at the bottom of each floor.
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PX = 14            # pixels per metre
PAD = 40           # around each floor
HEAD = 70          # title band
LEGEND = 150
SECTION_COLOURS = ["#c9d8c5", "#c5d3e0", "#e3dcc2", "#e0c9c9", "#d6c9e0", "#c9e0de", "#e0d4c5", "#d9e0c5"]
FLOOR_NAMES = {0: "ground floor", 1: "first floor", 2: "roof", 3: "second floor"}


def font(size):
    for f in ("arial.ttf", "DejaVuSans.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main(name):
    plan = json.load(open(os.path.join(ROOT, "scripts", "world", "plans", name + ".json"), encoding="utf8"))
    rooms = {r["id"]: r for r in plan["rooms"]}
    floors = sorted({int(r["floor"]) for r in plan["rooms"]})
    colour = {s["id"]: SECTION_COLOURS[i % len(SECTION_COLOURS)] for i, s in enumerate(plan["sections"])}
    xs = [v for r in plan["rooms"] for v in (r["rect"][0], r["rect"][2])]
    zs = [v for r in plan["rooms"] for v in (r["rect"][1], r["rect"][3])]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    fw = int((x1 - x0) * PX) + PAD * 2
    fh = int((z1 - z0) * PX) + PAD * 2
    img = Image.new("RGB", (fw * len(floors), fh + HEAD + LEGEND), "#f4f2ec")
    d = ImageDraw.Draw(img)
    big, mid, small = font(26), font(15), font(12)
    d.text((PAD, 18), "%s — plan (%s)" % (plan.get("title", name), name), fill="#222", font=big)

    def to_px(fi, x, z):
        return (fi * fw + PAD + (x - x0) * PX, HEAD + PAD + (z1 - z) * PX)

    def box(fi, rect):
        a = to_px(fi, rect[0], rect[3])
        b = to_px(fi, rect[2], rect[1])
        return [a, b]

    for fi, fl in enumerate(floors):
        d.text((fi * fw + PAD, HEAD + 6), "%s (floor %d)" % (FLOOR_NAMES.get(fl, "floor"), fl), fill="#444", font=mid)
        for r in plan["rooms"]:
            if int(r["floor"]) != fl:
                continue
            outdoor = r["kind"] in ("yard", "roof") or r.get("outdoor")
            d.rectangle(box(fi, r["rect"]), fill=colour[r["section"]], outline="#333" if not outdoor else "#888", width=3 if not outdoor else 1)
            if r["kind"] == "stair":
                (ax, ay), (bx, by) = box(fi, r["rect"])
                k = ax
                while k < bx:
                    d.line([(k, ay), (k, by)], fill="#8a8578", width=1)
                    k += 6
            (ax, ay), (bx, by) = box(fi, r["rect"])
            label = r.get("name", r["id"])
            d.text(((ax + bx) / 2, (ay + by) / 2 - 8), label, fill="#222", font=small, anchor="mm")
            d.text(((ax + bx) / 2, (ay + by) / 2 + 8), r["section"], fill="#555", font=small, anchor="mm")
        for b in plan.get("blocks", []):
            if int(b["floor"]) == fl:
                d.rectangle(box(fi, b["rect"]), fill="#9c9a92" if not b.get("walkable") else "#b8c7a8", outline="#555")
                (ax, ay), (bx, by) = box(fi, b["rect"])
                d.text(((ax + bx) / 2, (ay + by) / 2), b.get("name", ""), fill="#222", font=small, anchor="mm")
        for o in plan["openings"]:
            a, b = rooms[o["a"]], rooms[o["b"]]
            if int(a["floor"]) != fl:
                continue
            x, z = o["at"]
            w = float(o["width"]) / 2
            ra = a["rect"]
            vertical = abs(x - ra[0]) < 0.05 or abs(x - ra[2]) < 0.05  # on a wall running north-south
            p, q = (to_px(fi, x, z - w), to_px(fi, x, z + w)) if vertical else (to_px(fi, x - w, z), to_px(fi, x + w, z))
            price = int(o.get("price", 0))
            d.line([p, q], fill="#c0261f" if price else "#f4f2ec", width=7 if price else 5)
            if price:
                c = to_px(fi, x, z)
                d.text((c[0] + 6, c[1] - 16), str(price), fill="#c0261f", font=mid)
        for k in plan["spawns"]:
            if int(rooms[k["room"]]["floor"]) != fl:
                continue
            cx, cy = to_px(fi, *k["at"])
            d.polygon([(cx, cy - 8), (cx - 7, cy + 6), (cx + 7, cy + 6)], fill="#2a2a2a")
        for l in plan.get("links", []):
            for end, other in ((l["a"], l["b"]), (l["b"], l["a"])):
                r = rooms[end]
                if int(r["floor"]) != fl:
                    continue
                (ax, ay), (bx, by) = box(fi, r["rect"])
                up = int(rooms[other]["floor"]) > fl
                d.text((ax + 4, ay + 4), ("up to %d" if up else "down to %d") % int(rooms[other]["floor"]), fill="#333", font=small)
    # Legend: sections and what they hold, the marks.
    y = HEAD + fh + 10
    x = PAD
    for s in plan["sections"]:
        d.rectangle([x, y, x + 18, y + 18], fill=colour[s["id"]], outline="#333")
        start = " (start, free)" if s["id"] == plan["start"] else ""
        d.text((x + 26, y + 1), "%s  %s%s" % (s["id"], s["name"], start), fill="#222", font=mid)
        d.text((x + 26, y + 20), ", ".join(s.get("holds", [])), fill="#555", font=small)
        x += 360
        if x + 360 > img.width:
            x = PAD
            y += 46
    y += 52
    d.line([(PAD, y + 8), (PAD + 30, y + 8)], fill="#c0261f", width=7)
    d.text((PAD + 40, y), "door to buy (points)", fill="#222", font=mid)
    d.polygon([(PAD + 262, y), (PAD + 255, y + 14), (PAD + 269, y + 14)], fill="#2a2a2a")
    d.text((PAD + 280, y), "zombies come in (window, vent, gate)", fill="#222", font=mid)
    d.text((PAD + 600, y), "hatched: stairs · grey: blocks · 1 m = %d px" % PX, fill="#222", font=mid)
    out = os.path.join(ROOT, "references", "shots", name + "_plan.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "hospital")
