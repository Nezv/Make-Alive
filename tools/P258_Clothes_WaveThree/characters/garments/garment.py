"""Build, drape and draw one garment on one body (S100). Plain Python; calls Blender and the solver.

  python tools/P258_Clothes_WaveThree/characters/garments/garment.py <sex> <pattern> <out dir> [h] [close] [drape]
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
BLENDER = os.environ.get("BLENDER") or r"C:\Users\Nez\AppData\Local\Programs\blender-5.3.0-windows-x64\blender.exe"


def blender(script, *args):
    cmd = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.join(HERE, script), "--", *args]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-2000:])
        raise SystemExit(f"{script} failed")
    return r.stdout


def main():
    sex, pat, out = sys.argv[1:4]
    h = sys.argv[4] if len(sys.argv) > 4 else "0.01"
    close = sys.argv[5] if len(sys.argv) > 5 else "300"
    drape = sys.argv[6] if len(sys.argv) > 6 else "500"
    refine = sys.argv[7] if len(sys.argv) > 7 else "0"
    os.makedirs(out, exist_ok=True)
    inp = os.path.join(out, f"{sex}_{pat}_in.npz")
    res = os.path.join(out, f"{sex}_{pat}_res.npz")
    t = time.time()
    o = blender("build.py", sex, pat, inp, h, close, drape, refine)
    print([l for l in o.splitlines() if l.startswith("[sim]")][-1], f"{time.time() - t:.0f}s", flush=True)
    t = time.time()
    subprocess.run([sys.executable, os.path.join(HERE, "xpbd.py"), inp, res], check=True)
    print("drape", f"{time.time() - t:.0f}s", flush=True)
    if not os.environ.get("NOSHOW"):
        blender("show.py", sex, inp, res, os.path.join(out, f"{sex}_{pat}"))
        print("pictures in", out)


main()
