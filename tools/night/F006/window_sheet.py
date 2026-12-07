"""The window routine's 3x2 picture: walking up to a window at night, touching it, then looking down the street.

    python tools/night/F006/window_sheet.py [<folder>] [<out.png>]
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "library/gated/S105/window"
out = sys.argv[2] if len(sys.argv) > 2 else str(ROOT / "library/gated/S105/window_routine.png")
names = ["w1_far", "w2_near", "w3_closer", "w4_close", "w5_touch", "w6_down"]
captions = "3.8 m from the glass|2.5 m|1.5 m|0.7 m|touching the glass|looking down the street"
subprocess.check_call([sys.executable, str(HERE / "grid_sheet.py"), out, "3", "Walking up to the window|Closer|Closer",
                       *[str(folder / f"{n}.png") for n in names], "--captions", captions, "--tile", "960"])
