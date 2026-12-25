"""P047 W2: the dismemberment's in-game check (MADismemberTest.cpp) and its pictures.

    python tools/P047_Dismember_WaveTwo/run_test.py [--map /Game/Maps/Street] [--show] [--timeout 15]

Runs the editor build in -game (offscreen unless --show) through the Unreal slot, waits for "DISMEMBER TEST end", then
makes a GIF per hit and a contact sheet in work/gated/dismember/<run>/. Exit 0 when the run ended and every check line passed.
"""
import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402


def gifs(run):
    from PIL import Image
    groups = {}
    for png in sorted(run.glob('*.png')):
        m = re.match(r'(.+)_(\d)$', png.stem)
        if m:
            groups.setdefault(m.group(1), []).append(png)
    made = []
    for name, frames in groups.items():
        images = [Image.open(f).convert('RGB').resize((640, 360)) for f in frames]
        out = run / (name + '.gif')
        images[0].save(out, save_all=True, append_images=images[1:], duration=[400] * (len(images) - 1) + [1200], loop=0)
        made.append(out)
    stills = [p for p in sorted(run.glob('*.png')) if not re.search(r'_\d$', p.stem) or p.stem.endswith('_2')]
    if stills:
        w, h, cols = 480, 270, 4
        rows = (len(stills) + cols - 1) // cols
        page = Image.new('RGB', (w * cols, h * rows), 'black')
        for i, p in enumerate(stills):
            page.paste(Image.open(p).convert('RGB').resize((w, h)), ((i % cols) * w, (i // cols) * h))
        page.save(run / 'sheet.png')
        made.append(run / 'sheet.png')
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map', default='/Game/Maps/Street')
    ap.add_argument('--show', action='store_true')
    ap.add_argument('--timeout', type=float, default=15, help='minutes from the game start')
    ap.add_argument('--out')
    args = ap.parse_args()
    run = Path(args.out) if args.out else ROOT / 'work/gated/dismember' / time.strftime('run_%m-%d_%H%M%S')
    run = run.resolve()
    run.mkdir(parents=True, exist_ok=True)
    log = run / 'game.log'
    engine = unreal_dir()
    command = [str(engine / 'Engine/Binaries/Win64/UnrealEditor.exe'), str(ROOT / 'unreal/MakeAlive.uproject'), args.map, '-game',
               f'-MADismemberTest={run}', f'-abslog={log}', f'-UserDir={run / "profile"}', '-ResX=1280', '-ResY=720', '-ForceRes',
               '-unattended', '-nosplash', '-NoSound', '-NoMetaHumanAccountPortalLoginFallback',
               '-windowed' if args.show else '-RenderOffScreen']
    print('dismember test:', run, flush=True)
    process = subprocess.Popen([sys.executable, str(ROOT / 'tools/night/turn.py'), '--ue', '--wait-only', '--no-watch', '--'] + command, cwd=ROOT)
    started = None
    while process.poll() is None:
        time.sleep(2)
        if started is None and log.exists():
            started = time.time()
        if started and time.time() - started > args.timeout * 60:
            print('dismember test: TIMEOUT', flush=True)
            subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True)
            break
    text = log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''
    lines = [ln for ln in text.splitlines() if 'DISMEMBER TEST' in ln and ' shot ' not in ln]
    for ln in lines:
        print('  ' + ln.split('DISMEMBER TEST', 1)[1].strip())
    bad = [ln for ln in text.splitlines() if 'Fatal error' in ln or 'Ensure condition failed' in ln
           or ('Error' in ln and ('MADismember' in ln or 'Gore' in ln or 'WalkerCut' in ln or 'BootsCut' in ln))]
    for ln in bad[:12]:
        print('  ERROR ' + ln[:300])
    for p in gifs(run):
        print('  made', p)
    return 0 if 'DISMEMBER TEST end' in text and not bad else 1


if __name__ == '__main__':
    sys.exit(main())
