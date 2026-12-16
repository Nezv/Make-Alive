"""Every recording the S096 sounds are cut from: all CC0, from OpenGameArt (no account, no key).

    python -I tools/P253_Weapons_WaveThree/S096/sources.py      fetch and unpack into models/night/S096/cache/<key>/
"""
import os
import pathlib
import subprocess
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[3]
CACHE = ROOT / "models" / "night" / "S096" / "cache"
OGA = "https://opengameart.org/sites/default/files/"
UA = {"User-Agent": "game-audio-fetch/1.0"}  # generic on purpose

# key: (page slug, author, file)
SOURCES = {
    "firearms": ("the-free-firearm-sound-library",
                 "The Free Firearm Sound Library (Ben Jaszczak, Brian Nelson; OGA: bart)", "Prepared%20SFX%20Library.7z"),
    "handgun": ("handgun-reload-sound-effect", "zer0_sol", "reload.wav"),
    "shotgun": ("shotgun-reload-sound-effects", "zer0_sol", "shotgunsounds.zip"),
    "clicks": ("equipment-clicks-iii", "LFA", "equipment_clicks3.wav"),
    "kenney": ("50-rpg-sound-effects", "Kenney (kenney.nl)", "RPGsounds_Kenney.zip"),
    "woodmetal": ("100-cc0-metal-and-wood-sfx", "rubberduck", "100-CC0-wood-metal-SFX.zip"),
    "breaking": ("75-cc0-breaking-falling-hit-sfx", "rubberduck", "sfx_breaking_and_falling.zip"),
    "glassbreak": ("glass-break", "TinyWorlds", "glass_breaking.wav"),
    "cc0sfx": ("100-cc0-sfx", "rubberduck", "100-CC0-SFX_0.zip"),
}


def page(key):
    return "https://opengameart.org/content/" + SOURCES[key][0]


def fetch(key):
    """The folder with source `key`'s files, downloaded and unpacked."""
    folder = CACHE / key
    folder.mkdir(parents=True, exist_ok=True)
    url = OGA + SOURCES[key][2]
    name = urllib.parse.unquote(SOURCES[key][2])
    path = folder / name
    if not path.exists():
        for attempt in range(5):
            time.sleep(2 + 20 * attempt)
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r, \
                        open(f"{path}.part", "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
                os.replace(f"{path}.part", path)
                print("fetched", name, path.stat().st_size // 1024, "KB", flush=True)
                break
            except OSError as e:
                if attempt == 4:
                    raise
                print("retry", name, e, flush=True)
    done = folder / (name + ".done")
    if name.endswith((".zip", ".7z")) and not done.exists():
        tar = os.path.join(os.environ.get("SystemRoot", "C:/Windows"), "System32", "tar.exe")
        subprocess.run([tar, "-xf", str(path), "-C", str(folder)], check=True)
        done.write_text("")
        print("unpacked", name, flush=True)
    return folder


if __name__ == "__main__":
    for key in sorted(SOURCES, key=lambda k: k == "firearms"):  # the small ones first
        fetch(key)
    print("all fetched")
