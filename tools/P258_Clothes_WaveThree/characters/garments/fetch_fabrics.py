"""Downloads the fabric texture sets (CC0, ambientCG, 1K JPG: colour, normal GL, roughness) into models/garments/fabrics/.

  python -I tools/P258_Clothes_WaveThree/characters/garments/fetch_fabrics.py

The sets are named in fabrics.json ("texture"). About 60 MB of zips, 27 MB kept. The pictures are not in git.
"""
import io
import json
import os
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
UA = {"User-Agent": "asset-tool/1.0"}


def main():
    fab = json.load(open(os.path.join(HERE, "fabrics.json")))
    ids = sorted({v["texture"] for k, v in fab.items() if isinstance(v, dict) and "texture" in v})
    dst = os.path.join(ROOT, "models", "garments", "fabrics")
    for i in ids:
        out = os.path.join(dst, i)
        if os.path.isdir(out) and len(os.listdir(out)) >= 3:
            continue
        os.makedirs(out, exist_ok=True)
        data = urllib.request.urlopen(urllib.request.Request(f"https://ambientcg.com/get?file={i}_1K-JPG.zip", headers=UA), timeout=180).read()
        z = zipfile.ZipFile(io.BytesIO(data))
        for n in z.namelist():
            if n.endswith(("_Color.jpg", "_NormalGL.jpg", "_Roughness.jpg")):
                with open(os.path.join(out, os.path.basename(n)), "wb") as f:
                    f.write(z.read(n))
        print(i, "ok")


main()
