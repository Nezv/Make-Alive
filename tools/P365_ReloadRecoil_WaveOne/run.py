"""P365: the guns' reloads and recoil in the game, without a window.

    python tools\\P365_ReloadRecoil_WaveOne\\run.py            the run (in the Unreal slot), then the strips
    python tools\\P365_ReloadRecoil_WaveOne\\run.py --strips   strips again from the last run

Pictures: work\\gated\\P365\\run\\ (only the last run is kept), strips beside it, numbers in run\\game.log.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
OUT = ROOT / "work" / "gated" / "P365"
RUN = OUT / "run"
MAP = "/Game/Maps/Test/ZombieTest"
MOST_SECONDS = 6900  # the wait for the slot counts too; turn.py itself stops a run whose log goes quiet


def play():
    shutil.rmtree(RUN, ignore_errors=True)
    RUN.mkdir(parents=True)
    engine = unreal_dir()
    command = [
        sys.executable, str(ROOT / "tools" / "night" / "turn.py"), "--ue", "--",
        str(engine / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"),
        str(ROOT / "unreal" / "MakeAlive.uproject"), MAP, "-game", "-RenderOffScreen", "-unattended",
        "-nosplash", "-nopause", "-NoSound", "-ResX=960", "-ResY=720", "-ForceRes", "-benchmark", "-fps=30",
        f"-NightGunsReload={RUN.as_posix()}", f"-UserDir={(RUN / 'user').as_posix()}", f"-abslog={RUN / 'game.log'}",
    ]
    try:
        subprocess.run(command, cwd=ROOT, timeout=MOST_SECONDS, check=False)
    except subprocess.TimeoutExpired:
        print(f"P365 run: stopped after {MOST_SECONDS} s")
    shutil.rmtree(RUN / "user", ignore_errors=True)


def report():
    log = RUN / "game.log"
    if not log.exists():
        sys.exit("P365 run: no log")
    wanted = re.compile(r"NG |SHOT |GunsJoin|LogNightGuns: (Warning|Error)|Fatal error")
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if wanted.search(line):
            print(re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", line))


def strips():
    from PIL import Image, ImageDraw

    def strip(files, name, across):
        if not files:
            return
        cell = (400, 300)
        sheet = Image.new("RGB", (cell[0] * across, cell[1] * ((len(files) + across - 1) // across)))
        for i, file in enumerate(files):
            picture = Image.open(file).convert("RGB")
            wide, high = picture.size
            picture = picture.resize((cell[0], round(cell[0] * high / wide)))
            sheet.paste(picture, ((i % across) * cell[0], (i // across) * cell[1]))
            ImageDraw.Draw(sheet).text(((i % across) * cell[0] + 6, (i // across) * cell[1] + 6), file.stem, fill=(255, 255, 0))
        sheet.save(OUT / name, quality=90)
        print(OUT / name)

    for gun in ("p19", "p90", "type95", "ak47", "asval", "usas12", "spas12", "t5000", "dragunov"):
        strip(sorted(RUN.glob(f"reload_{gun}_*.png")), f"reload_{gun}.jpg", 4)
    strip(sorted(RUN.glob("burst_*.png")), "burst_ak47.jpg", 4)
    strip(sorted(RUN.glob("walk_*.png")), "reload_walking.jpg", 4)


if __name__ == "__main__":
    if "--strips" not in sys.argv:
        play()
    report()
    strips()
