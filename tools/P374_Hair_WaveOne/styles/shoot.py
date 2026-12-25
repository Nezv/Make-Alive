"""Styles as Unreal draws them: npz -> Alembic -> groom -> pictures in HairLab, one sheet (a row for each head).

    python shoot.py F_loose M_curtains F:epic:Hair_L_Straight [--views front,quarter,side,back,play] [--tone dark] [--no-import] [--name pilots]

Uses thread A's lab as it is (../lab). `<sex>:epic:<name>` puts one of Epic's own beside ours, in the same light."""
import argparse
import json
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent / "lab"
sys.path.insert(0, str(LAB))
import groom_abc  # noqa: E402
import plans  # noqa: E402

WORK = plans.WORK

ap = argparse.ArgumentParser()
ap.add_argument("heads", nargs="+")
ap.add_argument("--views", default="front,quarter,side,back,play")
ap.add_argument("--tone", default="dark")
ap.add_argument("--name", default="styles")
ap.add_argument("--no-import", action="store_true")
ap.add_argument("--res", default="900x1000")
ap.add_argument("--profile", default="raw")
ap.add_argument("--dist", type=float, default=60)
a = ap.parse_args()
ours = [h for h in a.heads if ":" not in h]
if ours and not a.no_import:
    (WORK / "abc").mkdir(exist_ok=True)
    for h in ours:
        src, dst = WORK / f"styles/{h}.npz", WORK / f"abc/{h}.abc"
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            groom_abc.convert(src, dst)
heads, shots = [], []
W, H = map(int, a.res.split("x"))
want = a.views.split(",")
for i, h in enumerate(a.heads):
    sex, hair = (h.split(":", 1) if ":" in h else (h[0], h))
    heads.append(plans.head(sex, hair, tone=a.tone))
    low = -4 if any(k in h for k in ("loose", "straight", "Straight", "tide", "pony", "tails", "braids", "locs", "half", "mullet", "spirals")) else 0
    for v in plans.views(plans.mid(sex) + 2 + low, tag=f"{i}_", dist=a.dist + (18 if low else 4), fov=46, only=i):
        if v["name"].split("_")[1] in want:
            v["settle"] = 90 if not shots else 40
            shots.append(v)
plan = plans.write(a.name, heads, shots, res=[W, H])
steps = [f"play '{plan.as_posix()}'"]
if ours and not a.no_import:                                      # both in one turn of the slot
    steps.insert(0, f"editor '{(LAB / 'ue_groom.py').as_posix()}' STYLES={','.join(ours)} PROFILE={a.profile}")
subprocess.run([sys.executable, str(LAB / "ue.py"), "chain", *steps])
from PIL import Image  # noqa: E402

out = WORK / "runs" / a.name
sheet = Image.new("RGB", (len(want) * W // 2, len(heads) * H // 2))
for i in range(len(heads)):
    for j, v in enumerate(want):
        f = next(out.glob(f"{i}_{v}.*"), None)
        if f:
            sheet.paste(Image.open(f).convert("RGB").resize((W // 2, H // 2), Image.LANCZOS), (j * W // 2, i * H // 2))
sheet.save(out / "sheet.jpg", quality=92)
print("PICTURE", out / "sheet.jpg")
