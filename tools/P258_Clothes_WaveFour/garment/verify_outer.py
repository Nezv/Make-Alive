"""The Wave Four garments in the game (P258), on the new-game stage: tools/verify.py's run with two ways of its own.

  python tools/P258_Clothes_WaveFour/garment/verify_outer.py [--outer Jacket+Sweatshirt+Zippered] [verify.py's options]
      the whole routine (dice screen, map, city) with survivor 1, 2, 3 in the three garments

  python tools/P258_Clothes_WaveFour/garment/verify_outer.py --garments ["F/Sweatshirt/Slim+Heavy+Broad;M/Jacket/Own"]
      clothes only: each round rolls three women (F) or men (M) in one outer layer with those body shapes and photographs each
      alone, near (front, side, back) and at the game's distance (front, back). Without a list: the three garments, both sexes,
      three shapes. One sheet per round, garment_<round>.png, with the source GLB's own render first (stages.py makes it).
      --poses: in the new-game screen's weapon poses instead of the idle
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import verify  # noqa: E402

ROUNDS = ";".join(f"{sex}/{item}/Slim+Heavy+Broad" for item in ("Sweatshirt", "Jacket", "Zippered") for sex in "FM")
VIEWS = ("near_front", "near_side", "near_back", "play_front", "play_back")
DIAG = ROOT / "work" / "gated" / "P258_fit" / "diag"


def option(name, default=None):
    """The option's value, taken out of sys.argv; `default` when it has none."""
    if name not in sys.argv:
        return None
    at = sys.argv.index(name)
    has = at + 1 < len(sys.argv) and not sys.argv[at + 1].startswith("--")
    value = sys.argv[at + 1] if has else default
    del sys.argv[at:at + 1 + has]
    return value


def source(item, degrees, height):
    """The source GLB's tile of stages.py's sheet (its first), cropped to `height`; None when there is no sheet."""
    from PIL import Image
    path = DIAG / f"{item}_F_stages_{degrees}.png"
    if not path.is_file():
        return None
    page = Image.open(path).convert("RGB")
    tile = page.crop((0, 0, page.width // 6, page.height))
    return tile.resize((tile.width * height // tile.height, height))


def sheets(run, rounds):
    """garment_<round>.png: a row per survivor, the source's front and back before their five pictures."""
    from PIL import Image, ImageDraw
    high = 540
    missing = 0
    for number, spec in enumerate(rounds.split(";")):
        sex, item, builds = spec.split("/")
        builds = builds.split("+")
        rows = []
        for who in range(3):
            cells = [s for s in (source(item.lower(), d, high) for d in (25, 205)) if s] if who == 0 else []
            for view in VIEWS:
                path = run / f"g{number}_{who}_{view}.png"
                if not path.is_file():
                    missing += 1
                    continue
                shot = Image.open(path).convert("RGB")
                side = (shot.width - shot.height) // 2
                cells.append(shot.crop((side, 0, side + shot.height, shot.height)).resize((high, high), Image.LANCZOS))
            rows.append(cells)
        lead = max(sum(c.width for c in row[:-5]) for row in rows)
        page = Image.new("RGB", (lead + high * len(VIEWS), high * 3), (24, 24, 24))
        draw = ImageDraw.Draw(page)
        for who, cells in enumerate(rows):
            x = 0 if who == 0 else lead
            for cell in cells:
                page.paste(cell, (x, who * high))
                x += cell.width
            draw.text((lead + 8, who * high + 8), f"{sex} {item} {builds[who % len(builds)]}", fill="white")
        page.save(run / f"garment_{number}.png")
        print(f"verify_outer: {run / f'garment_{number}.png'}")
    return missing


garments = option("--garments", ROUNDS)
outer = option("--outer") or "Jacket+Sweatshirt+Zippered"
idle = "--poses" not in sys.argv
if not idle:
    sys.argv.remove("--poses")
game_command = verify.game_command
if not garments:
    verify.game_command = lambda args: game_command(args) + [f"-ExecCmds=MA.Outer {outer}"]
    sys.exit(verify.main())

if "--out" not in sys.argv:
    import os
    import time
    sys.argv += ["--out", str(ROOT / "work" / "gated" / "P258_fit" / "game" / (time.strftime("%m-%d_%H%M%S") + f"_{os.getpid()}"))]
run = Path(sys.argv[sys.argv.index("--out") + 1])
verify.game_command = lambda args: game_command(args) + [f"-MAVerifyGarments={garments}"] + (["-ExecCmds=MA.MenuPoses 0"] if idle else [])
verify.main()  # its own verdict counts the city's pictures, which this run does not take
lost = sheets(run, garments)
print(f"verify_outer: {lost} pictures missing" if lost else "verify_outer: every picture is there")
sys.exit(1 if lost else 0)
