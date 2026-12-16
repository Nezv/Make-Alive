"""Every check that needs no Blender, in seconds: python tools/quick_check.py.

    python tools/quick_check.py            run them side by side, one line each, then the total
    python tools/quick_check.py --full     the same checks at their own full number of seeds (minutes)

Any tools/P242_City_WaveFour/buildings/check_*.py that does not import bpy is picked up. The quick run asks the slow ones for fewer
seeds (QUICK below). A failing check prints the end of its output."""
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUICK = {"check_interior.py": ["--seeds", "20"], "check_street.py": ["--seeds", "20"], "check_city.py": ["--seeds", "10"]}
# check_openings stays at its 300: its spread of families only holds over that many


def run(script, full):
    args = [] if full else QUICK.get(script.name, [])
    started = time.time()
    r = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, errors="replace")
    return script.name, args, r.returncode, time.time() - started, (r.stdout + r.stderr).strip().splitlines()


def main(argv):
    full = "--full" in argv
    scripts = [p for p in sorted((HERE / "P242_City_WaveFour" / "buildings").glob("check_*.py"))
               if "import bpy" not in p.read_text(encoding="utf-8")
               and p.name != "check_population.py"]  # needs a city and its manifest: the build runs it before an import
    started = time.time()
    failed = 0
    with ThreadPoolExecutor(len(scripts) or 1) as pool:
        for name, args, code, took, lines in pool.map(lambda s: run(s, full), scripts):
            note = f"  ({' '.join(args)})" if args else ""
            print(f"{'ok  ' if code == 0 else 'FAIL'}  {name:<20} {took:5.1f} s{note}")
            if code != 0:
                failed += 1
                print("\n".join("      " + l for l in lines[-15:]))
    print(f"{len(scripts) - failed} of {len(scripts)} checks passed in {time.time() - started:.1f} s"
          + ("" if full else "  (quick: fewer seeds)"))
    return 1 if failed or len(scripts) < 2 else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
