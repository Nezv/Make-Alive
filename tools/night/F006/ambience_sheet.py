"""The interior night ambience routine's 4x2 picture: four views (columns), steady on top and in a flicker dip below.

    python tools/night/F006/ambience_sheet.py [<folder>] [<out.png>]
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "library/gated/S105/ambience"
out = sys.argv[2] if len(sys.argv) > 2 else str(ROOT / "library/gated/S105/interior_ambience.png")
names = ["s1", "s2", "s3", "s4"]
files = [str(folder / f"{n}_steady.png") for n in names] + [str(folder / f"{n}_dip.png") for n in names]
heads = "1. Window light, diagonal|2. Door light into the corridor|3. Light in a wall|4. Light in the ceiling"
subprocess.check_call([sys.executable, str(HERE / "grid_sheet.py"), out, "4", heads, *files,
                       "--rows", "steady|flicker dip", "--tile", "800"])
