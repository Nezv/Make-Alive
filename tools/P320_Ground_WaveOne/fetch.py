"""The ground's photo textures (P320, sets re-picked in P326): six CC0 sets from Poly Haven, 2K JPG (colour, DirectX normal, roughness), 65 MB,
into assets/textures/ground/<surface>_<map>.jpg, each checked against Poly Haven's own checksum.

    python -I tools/P320_Ground_WaveOne/fetch.py

city_kit.py builds them into the game (tools\\city.ps1 -Only kit).
"""
import hashlib
import json
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "assets/textures/ground"
# P326, picked against library/references/ref_terrain_{1,2}.png: green grass, a pale stony trail, mossy forest floor,
# rounded river pebbles on the banks, layered dark rock on the cliffs (all 2-3 m across, real scale)
SETS = {"meadow": "forrest_ground_01",      # grass with a few twigs, the greenest Poly Haven grass
        "lawn": "leafy_grass",              # short green grass
        "dirt": "rocky_trail",              # pale gravel and stones: the country trail
        "forest": "forest_leaves_02",       # moss, leaves, twigs
        "shore": "ganges_river_pebbles",    # rounded river pebbles and cobbles, not beach sand
        "rock": "dark_rock_02"}             # fractured, stratified dark rock: the cliffs
MAPS = {"colour": "Diffuse", "normal": "nor_dx", "rough": "Rough"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ground-texture-fetch/1.0"}), timeout=120).read()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sources = {"license": "CC0", "from": "https://polyhaven.com", "resolution": "2k", "format": "jpg",
               "sets": SETS, "pages": {s: f"https://polyhaven.com/a/{a}" for s, a in SETS.items()}, "md5": {}}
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
            sources["md5"][path.name] = item["md5"]
            print(f"{path.name}  {asset}  {path.stat().st_size / 1e6:.1f} MB")
    (OUT / "sources.json").write_text(json.dumps(sources, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
