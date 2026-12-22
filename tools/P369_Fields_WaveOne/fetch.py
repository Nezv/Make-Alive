"""P369: the CC0 sources of the crops and the field soil, into work/gated/P369/dl (not in git).

    python -I tools/P369_Fields_WaveOne/fetch.py

Leaf and grass photo atlases from ambientCG, soil photos from Poly Haven. Both are CC0. What is built from them
(atlas.py) is in assets/textures/crops with sources.json beside it.
"""
import json
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DL = ROOT / "work/gated/P369/dl"

ATLASES = ("Foliage001", "Foliage002", "Foliage004", "Foliage008", "LeafSet006", "LeafSet009", "LeafSet014",
           "LeafSet022", "LeafSet023", "LeafSet025")
SOILS = ("brown_mud_02", "farm_soil")
MAPS = ("Diffuse", "nor_dx", "Rough")


def get(url, path):
    request = urllib.request.Request(url, headers={"User-Agent": "asset-fetch"})
    with urllib.request.urlopen(request, timeout=120) as answer:
        path.write_bytes(answer.read())


def main():
    DL.mkdir(parents=True, exist_ok=True)
    for name in ATLASES:
        folder = DL / name
        if list(folder.glob("*_Color.png")):
            continue
        archive = DL / f"{name}.zip"
        get(f"https://ambientcg.com/get?file={name}_1K-PNG.zip", archive)
        folder.mkdir(exist_ok=True)
        with zipfile.ZipFile(archive) as z:
            for member in z.namelist():
                if member.endswith(("_Color.png", "_Opacity.png")):
                    (folder / Path(member).name).write_bytes(z.read(member))
        archive.unlink()
        print("fetched", name)
    for name in SOILS:
        if all((DL / f"{name}_{m}.jpg").exists() for m in MAPS):
            continue
        request = urllib.request.Request(f"https://api.polyhaven.com/files/{name}", headers={"User-Agent": "asset-fetch"})
        with urllib.request.urlopen(request, timeout=60) as answer:
            files = json.load(answer)
        for m in MAPS:
            get(files[m]["1k"]["jpg"]["url"], DL / f"{name}_{m}.jpg")
        print("fetched", name)


if __name__ == "__main__":
    main()
