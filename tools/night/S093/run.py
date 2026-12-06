"""S093 from nothing to pictures:  python tools/night/S093/run.py [setup compile assets look shots pictures clean]

setup    the scratch project models/night/S093/proj (copy of unreal/, Content from the worktree, both plugins)
compile  build it            assets  the plugin's materials       look   the first pictures only
shots    all pictures        pictures  sheet and GIFs into library/gated/S093/
clean    delete the scratch Intermediate folders
Every Unreal run waits for the one Unreal turn (tools/night/turn.py --ue).
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT / "models/night/S093"
PROJ = WORK / "proj"
UPROJECT = PROJ / "MakeAlive.uproject"
SHOTS = WORK / "shots"
OUT = ROOT / "library/gated/S093"
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"


def turn(*cmd):
    return subprocess.call([sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--", *map(str, cmd)])


def free_gb():
    return shutil.disk_usage(ROOT).free / 2**30


def copy(src, dst):
    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("Developers", "Collections"))


def setup():
    PROJ.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "unreal/MakeAlive.uproject", UPROJECT)
    for part in ("Config", "Source"):
        copy(ROOT / "unreal" / part, PROJ / part)
    # The game's other night plugins are not in this scratch project: leave out the code that joins them.
    game = PROJ / "Source/MakeAlive"
    for joined in ("NightJoin", "ScopeJoin"):
        for ext in (".cpp", ".h"):
            (game / (joined + ext)).unlink(missing_ok=True)
    # Another worker may be changing the walker right now: use the committed one.
    committed = subprocess.run(["git", "show", "HEAD:unreal/Source/MakeAlive/Walker.cpp"], cwd=ROOT,
                               capture_output=True, check=True).stdout
    (game / "Walker.cpp").write_bytes(committed)
    build = game / "MakeAlive.Build.cs"
    text = build.read_text()
    for name in ("MALighting", "NightGuns", "GunSounds", "MakeAliveScope"):
        text = text.replace(f', "{name}"', "")
    build.write_text(text)
    if not (PROJ / "Content/Maps/Street.umap").exists():
        content = ROOT / ".worktrees/game/unreal/Content"
        for part in ("Maps", "Street"):
            copy(content / part, PROJ / "Content" / part)
    for source, name in ((HERE / "Plugin", "GroundWater"), (HERE / "ShotPlugin", "GroundWaterShots")):
        target = PROJ / "Plugins" / name
        for part in ("Source", "Shaders"):
            shutil.rmtree(target / part, ignore_errors=True)
        copy(source, target)
        (target / "Content").mkdir(exist_ok=True)  # the plugin's content mounts only if the folder exists


def compile_():
    if free_gb() < 8:
        raise SystemExit(f"only {free_gb():.0f} GB free: not building")
    code = turn(ENGINE / "Engine/Build/BatchFiles/Build.bat", "MakeAliveEditor", "Win64", "Development",
                f"-Project={UPROJECT}", "-WaitMutex", "-NoUBA")
    if code:
        raise SystemExit(f"compile failed ({code})")


def editor(log, *args):
    log = WORK / log
    log.unlink(missing_ok=True)
    code = turn(EDITOR, UPROJECT, *args, "-unattended", "-nosplash", "-nopause", "-NoSound", f"-abslog={log}")
    lines = log.read_text(errors="replace").splitlines()
    for line in lines:
        if any(w in line for w in ("GW ", "LogGWShots", "LogGroundWater", "LogPython: Error", "Fatal error",
                                   "Failed to compile Material", ".ush", "error X")):
            print(line.split("]", 2)[-1][:300])
    return code, lines


def assets():
    content = PROJ / "Plugins/GroundWater/Content"  # the editor does not see assets it has not scanned: start from an empty folder
    shutil.rmtree(content, ignore_errors=True)
    content.mkdir()
    script = (HERE / "build_assets.py").as_posix()
    code, lines = editor("assets.log", "-run=pythonscript", f"-script={script}", "-AllowCommandletRendering")
    if not any("GW assets built" in l for l in lines):
        raise SystemExit(f"assets failed ({code}); log: {WORK / 'assets.log'}")


def shots(look):
    SHOTS.mkdir(parents=True, exist_ok=True)
    for old in SHOTS.glob("*.png"):
        old.unlink()
    extra = ["-GWLook"] if look else []
    name = "look.log" if look else "shots.log"
    code, lines = editor(name, "/Game/Maps/Street", "-game", "-RenderOffScreen", "-ResX=960", "-ResY=540", "-ForceRes",
                         "-benchmark", "-fps=30", f"-GWShots={SHOTS}", *extra)
    if not any("SHOTS DONE" in l for l in lines):
        raise SystemExit(f"shots failed ({code}); log: {WORK / name}")


LABELS = {
    "1_dry": "dry", "2_rain_40s": "rain, 40 s: surface wet, hollows filling", "3_rain_4min": "rain, 4 min",
    "4_cover": "dry under the canopy", "5_gutter": "gutter water and drain", "6_puddle_calm": "rain stopped: reflections",
    "7_just_after": "just after the rain", "8_night": "night, lamps in the water",
    "9_drying_4min": "drying, 4 min", "10_drying_11min": "drying, 11 min", "11_dried": "36 min: dry again",
}


def pictures():
    from PIL import Image, ImageDraw, ImageFont
    OUT.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype("arial.ttf", 20)
    have = [n for n in LABELS if (SHOTS / f"{n}.png").exists()]
    w, h = 640, 360
    sheet = Image.new("RGB", (w * 2, h * ((len(have) + 1) // 2)), (20, 20, 20))
    for i, name in enumerate(have):
        im = Image.open(SHOTS / f"{name}.png").convert("RGB").resize((w, h), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, d.textlength(LABELS[name], font) + 16, 30), fill=(0, 0, 0))
        d.text((8, 4), LABELS[name], font=font, fill=(255, 255, 255))
        sheet.paste(im, ((i % 2) * w, (i // 2) * h))
    sheet.save(OUT / "ground_water_sheet.jpg", quality=88)
    for prefix, name, size, ms, label in (
            ("cycle", "fill_and_dry.gif", (640, 360), 220, True),
            ("ripple", "rain_ripples.gif", (480, 270), 66, False)):
        frames = []
        for i, path in enumerate(sorted(SHOTS.glob(f"{prefix}_*.png"))):
            im = Image.open(path).convert("RGB").resize(size, Image.LANCZOS)
            if label:
                text = "raining" if i < 14 else "drying"
                d = ImageDraw.Draw(im)
                d.rectangle((0, 0, 100, 28), fill=(0, 0, 0))
                d.text((8, 3), text, font=font, fill=(255, 255, 255))
            frames.append(im.quantize(128, method=Image.MEDIANCUT, dither=Image.NONE))
        if frames:
            frames[0].save(OUT / name, save_all=True, append_images=frames[1:], duration=ms, loop=0, optimize=True)
    print("pictures in", OUT)


def clean():
    for folder in [PROJ / "Intermediate", *PROJ.glob("Plugins/*/Intermediate")]:
        shutil.rmtree(folder, ignore_errors=True)


STEPS = {"setup": setup, "compile": compile_, "assets": assets, "look": lambda: shots(True),
         "shots": lambda: shots(False), "pictures": pictures, "clean": clean}

if __name__ == "__main__":
    for step in sys.argv[1:] or ["setup", "compile", "assets", "shots", "pictures"]:
        print(f"== {step} (free {free_gb():.0f} GB)", flush=True)
        STEPS[step]()
