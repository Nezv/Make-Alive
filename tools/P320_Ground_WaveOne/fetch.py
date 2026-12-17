"""The ground's photo textures (P320): six CC0 sets from Poly Haven, 2K JPG (colour, DirectX normal, roughness), 65 MB,
into assets/textures/ground/<surface>_<map>.jpg, each checked against Poly Haven's own checksum.

    python -I tools/P320_Ground_WaveOne/fetch.py

city_kit.py builds them into the game (tools\\city.ps1 -Only kit).
"""
import hashlib
import json
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "assets/textures/ground"
SETS = {"meadow": "grass_ground", "lawn": "leafy_grass", "dirt": "brown_mud_dry",
        "forest": "forrest_ground_01", "shore": "coast_sand_03", "rock": "aerial_rocks_02"}
MAPS = {"colour": "Diffuse", "normal": "nor_dx", "rough": "Rough"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ground-texture-fetch/1.0"}), timeout=120).read()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sources = {"license": "CC0", "from": "https://polyhaven.com", "sets": SETS}
    for surface, asset in SETS.items():
        files = json.loads(get(f"https://api.polyhaven.com/files/{asset}"))
        for name, key in MAPS.items():
            item = files[key]["2k"]["jpg"]
            path = OUT / f"{surface}_{name}.jpg"
            if not (path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == item["md5"]):
                data = get(item["url"])
                if hashlib.md5(data).hexdigest() != item["md5"]:
                    raise RuntimeError(f"checksum differs: {item['url']}")
                path.write_bytes(data)
            print(f"{path.name}  {path.stat().st_size / 1e6:.1f} MB")
    (OUT / "sources.json").write_text(json.dumps(sources, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
