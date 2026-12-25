"""P321 HR: the hit reactions' and the crawler's in-game check (MAHitReactTest.cpp) and its GIFs.

    python tools/P321_ZombieMotion_WaveTwo/hitreact_test.py [--map /Game/Maps/Street] [--show] [--timeout 15]

Runs the editor build in -game (offscreen unless --show) through the Unreal slot, waits for "HITREACT TEST end", then makes
a GIF per case (<case>_<n>.png frames) in work/gated/hitreact/<run>/. Exit 0 when the run ended without errors.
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
    for png in run.glob('*.png'):
        m = re.match(r'(.+)_(\d+)$', png.stem)
        if m:
            groups.setdefault(m.group(1), []).append((int(m.group(2)), png))
    made = []
    for name, frames in sorted(groups.items()):
        frames.sort()
        images = [Image.open(f).convert('RGB').resize((640, 360)) for _, f in frames]
        out = run / (name + '.gif')
        images[0].save(out, save_all=True, append_images=images[1:], duration=[120] * (len(images) - 1) + [1000], loop=0)
        made.append(out)
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map', default='/Game/Maps/Street')
    ap.add_argument('--show', action='store_true')
    ap.add_argument('--timeout', type=float, default=15, help='minutes from the game start')
    ap.add_argument('--out')
    ap.add_argument('--gifs-only', action='store_true', help='remake the GIFs of --out')
    args = ap.parse_args()
    run = Path(args.out) if args.out else ROOT / 'work/gated/hitreact' / time.strftime('run_%m-%d_%H%M%S')
    run = run.resolve()
    if args.gifs_only:
        for p in gifs(run):
            print('  made', p)
        return 0
    run.mkdir(parents=True, exist_ok=True)
    log = run / 'game.log'
    engine = unreal_dir()
    command = [str(engine / 'Engine/Binaries/Win64/UnrealEditor.exe'), str(ROOT / 'unreal/MakeAlive.uproject'), args.map, '-game',
               f'-MAHitReactTest={run}', f'-abslog={log}', f'-UserDir={run / "profile"}', '-ResX=1280', '-ResY=720', '-ForceRes',
               '-benchmark', '-fps=25', '-unattended', '-nosplash',  # fixed 25 Hz steps: smooth frames however slow the PC draws
                '-NoSound', '-NoMetaHumanAccountPortalLoginFallback',
               '-windowed' if args.show else '-RenderOffScreen']
    print('hitreact test:', run, flush=True)
    process = subprocess.Popen([sys.executable, str(ROOT / 'tools/night/turn.py'), '--ue', '--wait-only', '--no-watch', '--'] + command, cwd=ROOT)
    started = None
    while process.poll() is None:
        time.sleep(2)
        if started is None and log.exists():
            started = time.time()
        if started and time.time() - started > args.timeout * 60:
            print('hitreact test: TIMEOUT', flush=True)
            subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True)
            break
    text = log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''
    keep = ('HITREACT TEST', 'HitReact ', 'Crawler ')
    for ln in text.splitlines():
        if any(k in ln for k in keep):
            print('  ' + ln.split(']', 2)[-1].strip()[:400])
    bad = [ln for ln in text.splitlines() if 'Fatal error' in ln or 'Ensure condition failed' in ln
           or ('Error' in ln and ('MAHitReact' in ln or 'MAZombie' in ln or 'MARagdoll' in ln))]
    for ln in bad[:12]:
        print('  ERROR ' + ln[:300])
    for p in gifs(run):
        print('  made', p)
    return 0 if 'HITREACT TEST end' in text and not bad else 1


if __name__ == '__main__':
    sys.exit(main())
