"""The S009 gated sheet: clay renders of the outer shell beside the references (plain Python + Pillow; Blender runs
in the background through build.py, one run at a time).

    python tools/P242_City_WaveFour/buildings/exterior_sheet.py           the three fixtures and six seeds
    python tools/P242_City_WaveFour/buildings/exterior_sheet.py --seed 5  six other seeds

Writes work/gated/buildings/S009/: pair_<id>.png (reference | render) for every building, and sheet.png with
all nine. Each building is shot alone, aerial three-quarter, soft sky light and ambient occlusion (render.py's rig).
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "work" / "gated" / "buildings" / "S009"
REF = [ROOT / "library" / "references" / f"ref_quality_building_model_{n}.png" for n in (1, 2, 3)]

# (sector, use, size, which reference it answers)
SEEDED = [("old_town", "mixed", 3, 1), ("industrial", "commercial", 3, 1), ("modern", "residential", 4, 2),
          ("centre", "residential", 4, 2), ("centre", "commercial", 5, 3), ("modern", "commercial", 5, 3)]
FIXTURE_REF = {"fx_small": 1, "fx_walkup": 1, "fx_tower": 3}
H = 600  # tile height


def blender_exe():
    sys.path.insert(0, str(HERE.parents[1]))  # tools/
    import exe_paths
    return exe_paths.blender()


def shoot(args, folder):
    cmd = [blender_exe(), "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(HERE / "build.py"),
           "--", *args, "--strict", "--render", str(folder), "--views", "catalogue"]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in r.stdout.splitlines():
        if line.startswith(("BUILT", "RENDERED", "!!", "MODULE")):
            print(" ", line)
    if r.returncode != 0:
        sys.exit(f"Blender failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    index = json.loads((folder / "tiles" / "tiles.json").read_text(encoding="utf-8"))
    return [(folder / "tiles" / t["file"], t) for t in index]


def font(size):
    for name in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def pair(ref_n, tile_path, meta):
    ref = Image.open(REF[ref_n - 1]).convert("RGB")
    ref = ref.resize((round(ref.width * H / ref.height), H), Image.LANCZOS)
    tile = Image.open(tile_path).convert("RGB")
    tile = tile.resize((round(tile.width * H / tile.height), H), Image.LANCZOS)
    pad, band = 16, 64
    img = Image.new("RGB", (ref.width + tile.width + pad * 3, H + band + pad), (245, 245, 245))
    img.paste(ref, (pad, pad))
    img.paste(tile, (ref.width + pad * 2, pad))
    d = ImageDraw.Draw(img)
    d.text((pad, H + pad + 8), f"reference {ref_n}", fill=(90, 90, 90), font=font(20))
    d.text((ref.width + pad * 2, H + pad + 6), meta["title"], fill=(20, 20, 20), font=font(22))
    d.text((ref.width + pad * 2, H + pad + 34), meta["sub"], fill=(110, 110, 110), font=font(17))
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    work = Path(tempfile.mkdtemp(prefix="ma_s009_"))
    shots = []
    print("fixtures")
    for path, meta in shoot(["--fixtures"], work / "fixtures"):
        shots.append((FIXTURE_REF.get(meta["id"], 1), path, meta))
    for k, (sector, use, size, ref_n) in enumerate(SEEDED):
        seed = args.seed * 100 + k
        print(f"seed {seed}: {sector} {use} size {size}")
        got = shoot(["--seed", str(seed), "--count", "1", "--sector", sector, "--use", use, "--size", str(size)],
                    work / f"s{k}")
        shots += [(ref_n, path, meta) for path, meta in got]

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("pair_*.png"):
        old.unlink()
    pairs = []
    for ref_n, path, meta in shots:
        img = pair(ref_n, path, meta)
        img.save(OUT / f"pair_{meta['id']}.png")
        pairs.append(img)
    cols = 3
    w = max(p.width for p in pairs)
    h = max(p.height for p in pairs)
    rows = (len(pairs) + cols - 1) // cols
    head = 70
    sheet = Image.new("RGB", (w * cols, h * rows + head), (245, 245, 245))
    ImageDraw.Draw(sheet).text((20, 18), "S009 · exterior shells in clay, each beside the reference it answers",
                               fill=(20, 20, 20), font=font(30))
    for i, p in enumerate(pairs):
        sheet.paste(p, ((i % cols) * w, head + (i // cols) * h))
    sheet.save(OUT / "sheet.png")
    small = sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS)
    small.save(OUT / "sheet_small.png")
    shutil.rmtree(work, ignore_errors=True)
    print(f"SHEET {OUT / 'sheet.png'} ({len(pairs)} buildings)")


if __name__ == "__main__":
    main()
