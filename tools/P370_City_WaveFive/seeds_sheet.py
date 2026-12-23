#!/usr/bin/env python3
"""P370: the ten seeds of reports/D02_city.md as one picture, from a MACityMapPreview run, and their table row values.

    python tools/P370_City_WaveFive/seeds_sheet.py <run folder> <out.jpg> <values.json>"""
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ORDER = [4242, 710684, 1001, 88888, 123456, 2026, 55555, 31415, 77777, 99999]


def main():
    run, out, values = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    log = (run / "log.txt").read_text(encoding="utf8", errors="replace")
    seeds, checked = {}, []
    for line in log.splitlines():
        if m := re.search(r"CITYVALIDATE (errors=\d+ warnings=\d+)", line):
            checked.append(m.group(1))
        if m := re.search(r"MAPPREVIEW OK label=\S+ seed=(\d+) name=(\S+) .*?buildings=(\d+) .*?farms=(\d+) .*?out=(.+)", line):
            seeds[int(m.group(1))] = {"name": m.group(2), "buildings": int(m.group(3)), "farms": int(m.group(4)),
                                      "out": m.group(5).strip()}
    if len(checked) >= len(seeds):  # one check per city, in the same order (a line may be in the log twice)
        for (seed, row), check in zip(seeds.items(), checked[:: max(1, len(checked) // len(seeds))]):
            row["validate"] = check
    w, band, gap = 276, 20, 4
    sheet = Image.new("RGB", (5 * w + 4 * gap, 2 * (w + band) + gap), (222, 216, 196))
    draw, font = ImageDraw.Draw(sheet), ImageFont.truetype("segoeuib.ttf", 12)
    for i, seed in enumerate(ORDER):
        row = seeds[seed]
        picture = Path(row["out"])
        x, y = (i % 5) * (w + gap), (i // 5) * (w + band + gap)
        draw.rectangle((x, y, x + w, y + band), fill=(62, 88, 66) if i < 5 else (122, 90, 60))
        draw.text((x + 6, y + 2), f"{seed}  {row['name']}  |  {row['buildings']:,} buildings", font=font, fill="white")
        sheet.paste(Image.open(picture).convert("RGB").resize((w, w), Image.LANCZOS), (x, y + band))
    sheet.save(out, quality=88)
    data = json.loads(values.read_text(encoding="utf8")) if values.exists() else {}
    data["seeds"] = {str(s): {"buildings": r["buildings"], "validate": r.get("validate", "?")} for s, r in seeds.items()}
    values.write_text(json.dumps(data, indent=1), encoding="utf8")
    print(out, sheet.size, {s: (r["buildings"], r.get("validate")) for s, r in seeds.items()})


if __name__ == "__main__":
    main()
