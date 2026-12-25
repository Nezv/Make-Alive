"""P363: the real new-game screen, one picture for each seed, from the editor build in -game, offscreen. Takes one Unreal turn for all of them:

    python tools/night/turn.py --ue -- python tools/P363_Poses_WaveOne/dice_shots.py [--seeds 1,2,3]

work/gated/P363/dice/<seed>/menu0.png (as the player gets it; the others are the menu probe's own), dice/<seed>.jpg, and what the log says of the poses."""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
OUT = ROOT / "work/gated/P363/dice"
EDITOR = unreal_dir() / "Engine/Binaries/Win64/UnrealEditor.exe"
ap = argparse.ArgumentParser()
ap.add_argument("--seeds", default="7,21,42,99,363,1222")
for seed in ap.parse_args().seeds.split(","):
    run = OUT / seed
    if run.is_dir():
        shutil.rmtree(run)
    run.mkdir(parents=True)
    log = run / "game.log"
    game = subprocess.Popen([str(EDITOR), str(ROOT / "unreal/MakeAlive.uproject"), "/Game/Maps/Menu", "-game", f"-MASeed={seed}", f"-MACharacterPreview={run}",
                             f"-abslog={log}", f"-UserDir={run / 'profile'}", "-ResX=1920", "-ResY=1080", "-ForceRes", "-unattended", "-CrashForUAT",
                             "-NoMetaHumanAccountPortalLoginFallback", "-nosplash", "-NoSound", "-RenderOffScreen"])
    try:
        code = game.wait(420)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/PID", str(game.pid), "/T", "/F"], capture_output=True)
        code = "timeout"
    text = log.read_text(errors="replace") if log.exists() else ""
    shot = run / "menu0.png"
    if shot.exists():
        Image.open(shot).convert("RGB").save(OUT / f"{seed}.jpg", quality=92)
    shutil.rmtree(run / "profile", ignore_errors=True)
    said = [m.strip() for m in re.findall(r"LogMAPose:.*|.*(?:Fatal error|Ensure condition).*", text)]
    print("DICE", seed, "exit", code, "picture", shot.exists(), "| poses:", " / ".join(said[:6]) or "no LogMAPose lines", flush=True)
