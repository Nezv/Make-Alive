"""S118, the cloth test (SPECS 5.27, 5.28), for Nez to watch: our woman walks a plain place in the long coat, and keys 1, 2, 3
change what moves the coat: 1 the bones, as all clothes are now; 2 NeDO; 3 Chaos Cloth. Left alone it goes through them in turn.

    python tools/P258_Clothes_WaveTwo/cloth_compare/run.py

Opens the game maximized and in front. The mouse goes round her, Esc quits, and the frame rates it saw are printed then.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
UNREAL = unreal_dir()


def main():
    if "--inside" not in sys.argv:  # one Unreal at a time on this PC
        sys.exit(subprocess.call([sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--", sys.executable, __file__, "--inside", *sys.argv[1:]]))
    log = ROOT / "unreal/Saved/ClothCompare.log"
    exe = UNREAL / "Engine/Binaries/Win64/UnrealEditor.exe"
    # -Name=value arguments go on to the game (-MAClothTest=<folder>: a run by itself, to check it)
    more = " ".join('{}="{}"'.format(*arg.split("=", 1)) for arg in sys.argv[1:] if "=" in arg)
    game = subprocess.Popen(f'"{exe}" "{ROOT / "unreal/MakeAlive.uproject"}" /Engine/Maps/Entry?game=/Script/MakeAlive.ClothCompareMode '
                            f'-game -fullscreen -ResX=1920 -ResY=1080 -ForceRes -nosplash -NoSound -abslog="{log}" {more}')
    subprocess.call([sys.executable, str(ROOT / "tools/unreal/window.py"), str(game.pid)])
    game.wait()
    said = [line[line.index("CLOTH "):] for line in log.read_text(errors="replace").splitlines() if "CLOTH " in line]
    print("\n".join(said) or f"Nothing was measured; the log: {log}")


if __name__ == "__main__":
    main()
