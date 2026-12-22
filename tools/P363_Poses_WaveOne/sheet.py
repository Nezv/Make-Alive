"""P363: each pose beside its photo, from the game's pictures (shots.py): work/gated/P363/sheet_game_<n>.jpg. They stay in work/ (photos).

    python tools/P363_Poses_WaveOne/sheet.py [name ...]"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "work/gated/P363"
H, COLS, ROWS, GAP = 460, 4, 3, 10
font = ImageFont.truetype("arial.ttf", 17)
names = sys.argv[1:] or [f.stem for f in sorted((ROOT / "assets/poses/dictionary").glob("*.json"))]
tiles = []
for n in names:
    pose = json.loads((ROOT / f"assets/poses/dictionary/{n}.json").read_text(encoding="utf-8"))
    shots = [WORK / f"game/{w}/{n}.png" for w in ("her", "his")]
    if not all(s.exists() for s in shots):
        print(n, "has no picture from the game")
        continue
    photo = ImageOps.exif_transpose(Image.open(WORK / "refs/photos" / pose["source"]["photo"])).convert("RGB")
    parts = [ImageOps.contain(photo, (300, H))] + [ImageOps.contain(Image.open(s).convert("RGB"), (300, H)) for s in shots]
    tile = Image.new("RGB", (300 + parts[1].width + parts[2].width + 8, H + 28), "white")
    tile.paste(parts[0], ((300 - parts[0].width) // 2, (H - parts[0].height) // 2))
    tile.paste(parts[1], (304, 0))
    tile.paste(parts[2], (308 + parts[1].width, 0))
    ImageDraw.Draw(tile).text((6, H + 4), f"{pose['title']}  ({n}, {', '.join(pose['mood'])})", fill="black", font=font)
    tiles.append(tile)
for i in range(0, len(tiles), COLS * ROWS):
    page = tiles[i:i + COLS * ROWS]
    w = max(t.width for t in page) + GAP
    sheet = Image.new("RGB", (w * min(COLS, len(page)), (H + 28 + GAP) * ((len(page) + COLS - 1) // COLS)), "white")
    for k, t in enumerate(page):
        sheet.paste(t, ((k % COLS) * w, (k // COLS) * (H + 28 + GAP)))
    out = WORK / f"sheet_game_{i // (COLS * ROWS)}.jpg"
    sheet.save(out, quality=86)
    print(out, len(page))
