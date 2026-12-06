"""F007: the pictures of the guns run (-NightGunsPictures=<folder>) made into sheets and GIFs for library/gated/F007/.

    python -I tools/night/F007/pictures.py <folder of the run> [<out folder>]     (default out: library/gated/F007)

Sheets: guns at the hip and aimed (day, night), the flash before and after (frames and one picture each), the
body from behind, the scopes and silencers, the supply on the street. GIFs: the flash before and after.
"""
import pathlib
import sys

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[3]
GUNS = ["p19", "p90", "type95", "ak47", "asval", "usas12", "spas12", "t5000", "dragunov"]


def open_(folder, name):
    path = folder / f"{name}.png"
    return Image.open(path).convert("RGB") if path.exists() else None


def labelled(im, text):
    im = im.copy()
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 8 + 7 * len(text), 18], fill=(0, 0, 0))
    d.text((4, 3), text, fill=(255, 255, 255))
    return im


def sheet(images, cols, width, out):
    images = [(n, im) for n, im in images if im is not None]
    if not images:
        return
    h = int(images[0][1].height * width / images[0][1].width)
    rows = (len(images) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * width, rows * h), (12, 12, 14))
    for i, (name, im) in enumerate(images):
        canvas.paste(labelled(im.resize((width, h)), name), ((i % cols) * width, (i // cols) * h))
    canvas.save(out)
    print("wrote", out)


def gif(folder, prefix, out, width=640, step=1):
    frames = sorted(folder.glob(f"{prefix}_0*.png"))[::step]
    if not frames:
        return
    ims = []
    for f in frames:
        im = Image.open(f).convert("RGB")
        ims.append(im.resize((width, int(im.height * width / im.width)), Image.LANCZOS))
    ims[0].save(out, save_all=True, append_images=ims[1:], duration=66, loop=0, optimize=True)
    print("wrote", out, len(ims), "frames")


def main():
    run = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "library/gated/F007"
    out.mkdir(parents=True, exist_ok=True)
    for when in ("night", "day"):
        pics = []
        for g in GUNS:
            pics += [(f"{g} hip", open_(run, f"hip_{g}_{when}")), (f"{g} aimed", open_(run, f"aim_{g}_{when}"))]
        sheet(pics, 4, 480, out / f"guns_hip_aimed_{when}.png")
    # the flash: the brightest frame of each film side by side, then the GIFs
    for tag in ("before", "after"):
        frames = sorted(run.glob(f"flash_{tag}_0*.png"))
        if frames:
            best = max(frames, key=lambda f: sum(Image.open(f).convert("L").resize((64, 36)).getdata()))
            Image.open(best).save(out / f"flash_{tag}_peak.png")
        gif(run, f"flash_{tag}", out / f"flash_{tag}.gif")
    sheet([("before: last night's flash", open_(out, "flash_before_peak") if (out / "flash_before_peak.png").exists() else None),
           ("after", open_(out, "flash_after_peak") if (out / "flash_after_peak.png").exists() else None),
           ("before, shotgun", open_(run, "flash_before_spas12")), ("after, shotgun", open_(run, "flash_after_spas12"))],
          2, 800, out / "flash_before_after.png")
    sheet([(g, open_(run, f"behind_{g}")) for g in ("p19", "p90", "ak47", "usas12", "spas12", "t5000")]
          + [("ak47 corner", open_(run, "behind_ak47_corner")), ("ak47 firing", open_(run, "behind_ak47_firing")),
             ("ak47 aimed", open_(run, "behind_ak47_aimed"))], 3, 640, out / "player_behind_with_gun.png")
    sheet([(n, open_(run, n)) for n in ("scoped_t5000", "scoped_t5000_silencer", "scoped_dragunov", "silencer_t5000_hip",
                                         "silencer_ak47_hip", "silencer_ak47_firing", "silencer_p19_hip")], 2, 800, out / "scopes_and_silencers.png")
    sheet([("supply on the street", open_(run, "loot_on_the_street"))], 1, 1280, out / "loot_on_the_street.png")


if __name__ == "__main__":
    sys.exit(main())
