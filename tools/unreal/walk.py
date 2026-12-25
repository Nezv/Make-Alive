"""A comparison walked (SPECS 6.23): the game's own three walk a route by themselves, once per setting, the frame
rate is measured on the way and pictures are taken (unreal/Source/MakeAlive/Walk.h says what a route line does).

    python tools/unreal/walk.py <comparison file> <folder> [--package] [--editor] [--film]

The comparison file is the route, with `# columns: a|b`, `# walk: <cvar value,...>|<...>` (one per column) and
`# pictures: <shot> <shot>|<shot> <shot>` (one N x 2 sheet per group) in front.
The game is a packaged copy of this tree in unreal/Saved/Measure, never Nez's installed one: --package makes it anew.
--editor runs the editor's files instead (to try a route; its frame rate is not the game's). --film also records the
walk after a `film` line, with an even time step, and puts the settings side by side in one GIF.
"""
import csv
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import live
import window

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
ENGINE = unreal_dir()
MEASURE = ROOT / "unreal/Saved/Measure"
EXE = MEASURE / "Windows/MakeAlive/Binaries/Win64/MakeAlive.exe"
SHEET = ROOT / "tools/P245_Lighting_WaveThree/lighting/sheet.py"


def header(text, key):
    found = re.search(rf"^# {key}: (.*)$", text, re.M)
    return found.group(1).strip() if found else ""


def temperature():
    try:
        return int(subprocess.check_output(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"]))
    except (OSError, subprocess.CalledProcessError, ValueError):
        return 0


def package():
    subprocess.run([str(ENGINE / "Engine/Build/BatchFiles/RunUAT.bat"), "BuildCookRun",
                    f"-project={ROOT / 'unreal/MakeAlive.uproject'}", "-platform=Win64", "-clientconfig=Development", "-build",
                    "-cook", "-stage", "-pak", "-archive", f"-archivedirectory={MEASURE}", "-nodebuginfo", "-unattended",
                    "-ubtargs=-NoUBA", "-utf8output"], check=True)


def walk(file, folder, cvars, editor, film):
    """One run. Returns the log's WALK lines."""
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / ("film.log" if film else "run.log")
    log.unlink(missing_ok=True)
    cmd = [str(ENGINE / "Engine/Binaries/Win64/UnrealEditor.exe"), str(ROOT / "unreal/MakeAlive.uproject"), "-game"] \
        if editor else [str(EXE)]
    setting = cvars.split(",")  # one starting with - is a game argument (-sm5), the others are console commands
    cmd += [a for a in setting if a.startswith("-")]
    cmd += [f"-MAWalk={folder}", f"-MAWalkRoute={file}", "-MASeed=3", "-MARain=1", "-fullscreen", "-ResX=1920", "-ResY=1080",
            "-ForceRes", "-NoSound", "-NoVSync", "-nosplash", "-csvGpuStats", f"-abslog={log}",
            "-ExecCmds=" + ",".join(["DisableAllScreenMessages", "r.VSync 0", "t.MaxFPS 0", *[c for c in setting if not c.startswith("-")]])]
    if film:
        cmd += ["-MAWalkFilm", "-benchmark", "-fps=30"]
    game = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(window.show(game.pid, running=lambda: game.poll() is None) or "WINDOW none appeared", flush=True)
    deadline = time.monotonic() + 900
    while game.poll() is None:
        crashed = log.exists() and "GPU crash detected" in log.read_text(errors="replace")
        if crashed or time.monotonic() > deadline:
            time.sleep(30 if crashed else 0)
            game.kill()
            sys.exit(f"the walk {'hit a GPU crash' if crashed else 'hung'}; log: {log}")
        time.sleep(3)
    text = log.read_text(errors="replace") if log.exists() else ""
    lines = [m.group(1) for m in re.finditer(r"LogMAWalk: (?:Display: )?(WALK .*)", text)]
    if not any(line.startswith("WALK DONE") for line in lines):
        sys.exit(f"the walk did not finish; log: {log}")
    return lines


def passes(since):
    """The dearest GPU passes of the run just made, from the engine's CSV profiler (route: cmd csvprofile start/stop)."""
    made = [p for p in (MEASURE / "Windows/MakeAlive/Saved/Profiling/CSV").glob("*.csv") if p.stat().st_mtime > since]
    if not made:
        return ""
    csv.field_size_limit(10 ** 9)
    rows = list(csv.reader(open(max(made, key=lambda p: p.stat().st_mtime), errors="replace")))
    head = max((r for r in rows if "FrameTime" in r), key=len)
    body = [r for r in rows if r != head and len(r) > 5 and not r[0].startswith("[")]

    def number(r, at):
        try:
            return float(r[at])
        except (ValueError, IndexError):
            return 0.0
    spent = {name[4:]: statistics.mean(number(r, at) for r in body) for at, name in enumerate(head) if name.startswith("GPU/")}
    top = sorted(((ms, name) for name, ms in spent.items() if name != "Total"), reverse=True)[:12]
    return "GPU ms: " + ", ".join(f"{name} {ms:.1f}" for ms, name in top)


def font(size):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def side_by_side(folders, columns, name, out):
    """The recorded walk of every setting, the middle of the picture at its own pixels, in one GIF (two columns)."""
    count = min(len(list(f.glob(f"{name}_*.png"))) for f in folders)
    if not count:
        return
    frames = []
    for i in range(min(count, 60)):
        page = Image.new("RGB", (1280, 2 * 360), (0, 0, 0))
        draw = ImageDraw.Draw(page)
        for at, folder in enumerate(folders):
            picture = Image.open(folder / f"{name}_{i:03d}.png").convert("RGB")
            x, y = (picture.width - 640) // 2, (picture.height - 360) // 2 - 60
            place = (640 * (at % 2), 360 * (at // 2))
            page.paste(picture.crop((x, y, x + 640, y + 360)), place)
            draw.text((place[0] + 10, place[1] + 8), columns[at], fill=(255, 255, 255), font=font(22))
        frames.append(page)
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=33, loop=0)
    print("film ->", out)


def main():
    args = sys.argv[1:]
    flags = {a for a in args if a.startswith("--")}
    file, folder = (Path(a).resolve() for a in args if not a.startswith("--"))
    text = file.read_text()
    columns = header(text, "columns").split("|")
    settings = header(text, "walk").split("|")
    live.stop()  # one Unreal at a time
    if "--package" in flags:
        package()
    if "--editor" not in flags and not EXE.exists():
        sys.exit(f"no measurement copy of the game ({EXE}): run with --package")
    folders, said, warmed = [], [], set()
    for at, cvars in enumerate(settings):
        mine = folder / "abcdef"[at]
        game_args = tuple(a for a in cvars.split(",") if a.startswith("-"))
        if game_args not in warmed:  # a walk not counted first: new pipelines compiling would be counted against this one
            walk(file, folder / "warm", cvars, "--editor" in flags, False)
            warmed.add(game_args)
        for _ in range(60):  # each setting starts with a cool chip
            if temperature() <= 62:
                break
            time.sleep(5)
        began = temperature()
        since = time.time()
        lines = walk(file, mine, cvars, "--editor" in flags, False)
        costs = "" if "--editor" in flags else passes(since)
        (mine / "passes.txt").write_text(costs + "\n")
        print(f"== {columns[at]} (chip {began} C before, {temperature()} C after)")
        print("\n".join(lines + [costs]), flush=True)
        folders.append(mine)
        said.append(lines)

    fps = [{m.group(1): (m.group(2), m.group(3), m.group(4)) for line in lines
            if (m := re.match(r"WALK FPS (\w+): ([\d.]+) average, ([\d.]+) slowest 1%, ([\d.]+) ms", line))}
           for lines in said]
    parts = list(fps[0])
    table = ["| | " + " | ".join(columns) + " |", "|---" * (len(columns) + 1) + "|"]
    for part in parts:
        table.append(f"| {part}: FPS, slowest 1% | " + " | ".join(f"{f[part][0]} ({f[part][1]})" for f in fps) + " |")
    (folder / "fps.md").write_text("\n".join(table) + "\n")
    print("\n".join(table))

    # which part each picture was taken in, for its caption
    part_of, now = {}, "all"
    for line in text.splitlines():
        words = line.split()
        if words[:1] == ["part"]:
            now = words[1]
        elif words[:1] == ["shot"]:
            part_of[words[1]] = now
    for number, group in enumerate(header(text, "pictures").split("|")):
        shots = group.split()
        pictures = [str(f / f"{shot}.png") for shot in shots for f in folders]
        captions = [f"{part_of[shot]}: {f[part_of[shot]][0]} FPS (slowest 1%: {f[part_of[shot]][1]})" for shot in shots for f in fps]
        out = folder.parent / (f"{file.stem}.png" if number == 0 else f"{file.stem}_{number + 1}.png")
        subprocess.run([sys.executable, str(SHEET), str(out), str(len(columns)), "|".join(columns), *pictures,
                        "--captions", "|".join(captions)], check=True)
        if number == 0:  # the same, the middle of each picture enlarged twice: edges can be judged
            crops = []
            for p in map(Path, pictures):
                picture = Image.open(p)
                x, y = (picture.width - 480) // 2, (picture.height - 270) // 2 - 60
                crop = p.with_name(f"crop_{p.name}")
                picture.crop((x, y, x + 480, y + 270)).resize((960, 540), Image.NEAREST).save(crop)
                crops.append(str(crop))
            subprocess.run([sys.executable, str(SHEET), str(folder.parent / f"{file.stem}_crops.png"), str(len(columns)),
                            "|".join(columns), *crops, "--captions", "|".join(captions)], check=True)

    if "--film" in flags:
        for at, cvars in enumerate(settings):
            walk(file, folders[at], cvars, "--editor" in flags, True)
        for name in re.findall(r"^film (\w+)", text, re.M):
            side_by_side(folders, columns, name, folder.parent / f"{file.stem}_{name}.gif")


main()
