"""F007: the pictures run (-NightGunsPictures=<folder>) into sheets and GIFs in work/gated/F007/.

    python -I tools/P253_Weapons_WaveOne/F007/pictures.py <run folder> [<out folder>]
"""
import pathlib
import sys

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[3]
GUNS = ["p19", "p90", "type95", "ak47", "asval", "usas12", "spas12", "t5000", "dragunov"]


def pic(folder, name):
    p = folder / f"{name}.png"
    return Image.open(p).convert("RGB") if p.exists() else None


def sheet(items, cols, width, out):
    items = [(n, im) for n, im in items if im is not None]
    if not items:
        return
    h = int(items[0][1].height * width / items[0][1].width)
    rows = (len(items) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * width, rows * h))
    for i, (n, im) in enumerate(items):
        im = im.resize((width, h))
        ImageDraw.Draw(im).text((6, 4), n, fill=(255, 255, 255))
        canvas.paste(im, ((i % cols) * width, (i // cols) * h))
    canvas.save(out)


def gif(folder, prefix, out):
    fr = sorted(folder.glob(f"{prefix}_0*.png"))
    if fr:
        ims = [Image.open(f).convert("RGB").resize((640, 360)) for f in fr]
        ims[0].save(out, save_all=True, append_images=ims[1:], duration=66, loop=0)


def main():
    run = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "work/gated/F007"
    out.mkdir(parents=True, exist_ok=True)
    for when in ("night", "day"):
        sheet([(f"{g} {k}", pic(run, f"{k}_{g}_{when}")) for g in GUNS for k in ("hip", "aim")], 4, 480, out / f"guns_hip_aimed_{when}.png")
    for tag in ("before", "after"):
        gif(run, f"flash_{tag}", out / f"flash_{tag}.gif")
    sheet([("before (last night)", pic(run, "flash_before_spas12")), ("after", pic(run, "flash_after_spas12"))], 2, 800, out / "flash_before_after.png")
    sheet([(g, pic(run, f"behind_{g}")) for g in ("p19", "p90", "ak47", "usas12", "spas12", "t5000")]
          + [(n, pic(run, f"behind_ak47_{n}")) for n in ("corner", "firing", "aimed")], 3, 640, out / "player_behind_with_gun.png")
    sheet([(n, pic(run, n)) for n in ("scoped_t5000", "scoped_t5000_silencer", "scoped_dragunov", "silencer_t5000_hip",
                                      "silencer_ak47_hip", "silencer_ak47_firing", "silencer_p19_hip", "loot_on_the_street")], 2, 800, out / "scopes_silencers_loot.png")


if __name__ == "__main__":
    sys.exit(main())
