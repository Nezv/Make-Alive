"""The lighting comparisons (SPECS 6.22): every file of this folder is one question, an N x 2 picture to choose from.

    python tools/P245_Lighting_WaveThree/lighting/run.py [name ...] [--out <folder>] [--size 1920 1080]

A name is a file's start: in3, out. Without names, all of them. One with a `# walk:` line is walked and its
frame rate measured (tools/unreal/walk.py). Pictures go to work/gated/lighting/<name>/ and the
sheet to work/gated/lighting/<name>.png, frame times beside each tile. What Nez picks is written into
unreal/Config/DefaultGame.ini, [MALighting.Chosen]; every comparison starts from those, so run them again after.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MAIN = ROOT.parents[1] if ROOT.parent.name == ".worktrees" else ROOT  # library/ is the main folder's


def header(text, key):
    return re.search(rf"^# {key}: (.*)$", text, re.M).group(1).strip()


def main():
    args = sys.argv[1:]
    out, size = MAIN / "work/gated/lighting", ["1920", "1080"]
    if "--out" in args:
        at = args.index("--out")
        out = Path(args[at + 1]).resolve()
        del args[at:at + 2]
    if "--size" in args:
        at = args.index("--size")
        size = args[at + 1:at + 3]
        del args[at:at + 3]
    views = [f for f in sorted(HERE.glob("*.txt")) if not args or any(f.stem.startswith(a) for a in args)]
    failed, sheets = [], []
    for file in views:
        folder = out / file.stem
        if re.search(r"^# walk: ", file.read_text(), re.M):  # walked: its own runner and sheets
            if subprocess.run([sys.executable, str(ROOT / "tools/unreal/walk.py"), str(file), str(folder), "--package"]).returncode:
                failed.append(file.stem)
            continue
        done = subprocess.run([sys.executable, str(ROOT / "tools/unreal/shots.py"), str(file), str(folder), *size],
                              capture_output=True, text=True)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "run.txt").write_text(done.stdout + done.stderr)
        if done.returncode:
            failed.append(file.stem)
            print(f"{file.stem}: FAILED\n{(done.stdout + done.stderr)[-2000:]}", flush=True)
            continue
        times = dict(re.findall(r"SHOT (\w\d): ([\d.]+) ms a frame", done.stdout))
        text = file.read_text()
        cols = header(text, "columns").split("|")
        names = [f"{c}{r}" for r in "12" for c in "abcdef"[:len(cols)]]
        rows = header(text, "rows").split("|")
        captions = [f"{rows[int(n[1]) - 1]}, {times.get(n, '?')} ms" for n in names]
        subprocess.run([sys.executable, str(HERE / "sheet.py"), str(out / f"{file.stem}.png"), str(len(cols)), "|".join(cols),
                        *[str(folder / f"{n}.png") for n in names], "--captions", "|".join(captions)], check=True)
        sheets.append(out / f"{file.stem}.png")
        print(f"{file.stem}: done", flush=True)
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


main()
