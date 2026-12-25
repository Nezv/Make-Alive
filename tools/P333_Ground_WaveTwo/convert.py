"""P333 ground layers wave two: four CC0 surfaces from library/sources/textures converted to the ground sets' format
(2048 JPG colour / DirectX normal / roughness, the same layout as tools/P320_Ground_WaveOne/fetch.py) in
assets/textures/ground/, and their entries merged into sources.json.

    python -I tools/P333_Ground_WaveTwo/convert.py [--only gravel,forest_floor] [--force] [--keep] [--sources-only]

Sources (zips in library/sources/textures, or --downloads DIR; only the needed members are extracted):
    gravel_road_4k.blend.zip    gravel_road_diff_4k.jpg + nor_gl/rough EXR   -> gravel_{colour,normal,rough}.jpg
    forest_floor_4k.blend.zip   forest_floor_diff_4k.jpg + nor_gl/rough EXR  -> forest_floor_*
    worn_asphalt_4k.blend.zip   worn_asphalt_diff_4k.jpg + nor_gl/rough EXR  -> asphalt_worn_*
    AsphaltDamage001_2K-PNG.zip Color/NormalDX/Roughness PNG                 -> asphalt_damaged_*

The EXR maps are Poly Haven's float, OpenGL-normalised maps; Blender (headless, through tools/night/turn.py) only
decodes them to raw .npy buffers (exr_to_npy.py), then this script flips green (GL -> DX), renormalises, halves
4096 -> 2048, and writes the JPGs. AsphaltDamage001 ships as a presentation plate: Color/Opacity carry a flat grey
margin with a ragged outline (Opacity is that plate's cut-out, not a ground mask), so colour, normal and roughness
are cropped to the largest fully opaque rectangle (60, 116)-(1940, 1975) and resized to 2048. Its Opacity map is unused.

sources.json: the existing "sets", "pages", "md5" blocks are kept and the four new sets added to them; a "wave_two"
block records each zip, member and crop, so `--sources-only` can restore the entries if fetch.py rewrites the file
(fetch.py builds sources.json from scratch for the six P320/P326 sets).
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "assets/textures/ground"
WORK = ROOT / "work/gated/P333"
SRC = WORK / "src"
TMP = WORK / "tmp"
SIZE = 2048
BLENDER_HELPER = HERE / "exr_to_npy.py"
TURN = ROOT / "tools/night/turn.py"

# the four surfaces: the zip in library/sources/textures, the map member of each kind, and (asphalt_damaged only) the opaque crop
SETS = {
    "gravel": {
        "zip": "gravel_road_4k.blend.zip",
        "source": "gravel_road",
        "maps": {"colour": ("textures/gravel_road_diff_4k.jpg", "srgb"),
                 "normal": ("textures/gravel_road_nor_gl_4k.exr", "nor_gl"),
                 "rough": ("textures/gravel_road_rough_4k.exr", "rough_exr")},
        "note": "packed pale gravel road: farm tracks, dirt roads, road shoulders",
    },
    "forest_floor": {
        "zip": "forest_floor_4k.blend.zip",
        "source": "forest_floor",
        "maps": {"colour": ("textures/forest_floor_diff_4k.jpg", "srgb"),
                 "normal": ("textures/forest_floor_nor_gl_4k.exr", "nor_gl"),
                 "rough": ("textures/forest_floor_rough_4k.exr", "rough_exr")},
        "note": "leaf litter and soil under the trees (M_CityLand layer 7, blended where VC.g = wood)",
    },
    "asphalt_worn": {
        "zip": "worn_asphalt_4k.blend.zip",
        "source": "worn_asphalt",
        "maps": {"colour": ("textures/worn_asphalt_diff_4k.jpg", "srgb"),
                 "normal": ("textures/worn_asphalt_nor_gl_4k.exr", "nor_gl"),
                 "rough": ("textures/worn_asphalt_rough_4k.exr", "rough_exr")},
        "note": "weathered fine-aggregate asphalt: old road edges and lot aprons",
    },
    "asphalt_damaged": {
        "zip": "AsphaltDamage001_2K-PNG.zip",
        "source": "AsphaltDamage001",
        "maps": {"colour": ("AsphaltDamage001_2K-PNG_Color.png", "srgb"),
                 "normal": ("AsphaltDamage001_2K-PNG_NormalDX.png", "nor_dx"),
                 "rough": ("AsphaltDamage001_2K-PNG_Roughness.png", "rough_png")},
        "crop": (60, 116, 1940, 1975),  # left, top, right, bottom of the fully opaque plate interior
        "unused": {"AsphaltDamage001_2K-PNG_Opacity.png": "cut-out outline of the preview plate, not a ground mask"},
        "note": "cracked, patched grey asphalt: broken patches on road edges and lots",
    },
}
JPEG = {"colour": {"quality": 92, "subsampling": 0, "optimize": True},
        "normal": {"quality": 95, "subsampling": 0, "optimize": True},
        "rough": {"quality": 90, "optimize": True}}


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def blender_exe():
    sys.path.insert(0, str(ROOT / "tools"))
    import exe_paths
    return exe_paths.blender()


def extract(surface, sets, downloads, force):
    """Pull the needed members out of the zip into work/gated/P333/src (skipped when already there)."""
    spec = sets[surface]
    zpath = downloads / spec["zip"]
    if not zpath.is_file():
        raise SystemExit(f"missing {zpath} (pass --downloads DIR)")
    SRC.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath) as zf:
        for member, _ in spec["maps"].values():
            dst = SRC / Path(member).name
            if force or not dst.is_file() or dst.stat().st_mtime < zpath.stat().st_mtime:
                with zf.open(member) as s, open(dst, "wb") as f:
                    while True:
                        block = s.read(1 << 22)
                        if not block:
                            break
                        f.write(block)
                print(f"extracted {dst.name}  {dst.stat().st_size / 1e6:.1f} MB")


def decode_exrs(pending):
    """pending: [(exr, npy)]. One headless Blender call for all of them."""
    if not pending:
        return
    TMP.mkdir(parents=True, exist_ok=True)
    pairs = []
    for exr, npy in pending:
        pairs += [str(exr.resolve()), str(npy.resolve())]
    cmd = [sys.executable, str(TURN), "--", blender_exe(), "-b", "--factory-startup", "--python-exit-code", "1",
           "--python", str(BLENDER_HELPER), "--"] + pairs
    print("Blender: decoding %d EXR map(s)" % len(pending), flush=True)
    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        raise SystemExit(f"Blender EXR decode failed ({r.returncode})")
    for _, npy in pending:
        if not npy.is_file():
            raise SystemExit(f"Blender did not write {npy}")


def box2(a):
    """Exact 2x box filter of a (2h, 2w, ...) float array."""
    if a.shape[0] % 2 or a.shape[1] % 2:
        return None
    h, w = a.shape[0] // 2, a.shape[1] // 2
    if a.ndim == 2:
        return a.reshape(h, 2, w, 2).mean(axis=(1, 3))
    return a.reshape(h, 2, w, 2, a.shape[2]).mean(axis=(1, 3))


def shrink_float(a, size):
    """Float array (h, w[, 3]) to (size, size) in float: exact box for a halving, else Lanczos per channel."""
    if a.shape[0] == size * 2 and a.shape[1] == size * 2:
        return box2(a)
    if a.ndim == 2:
        return np.asarray(Image.fromarray(a.astype(np.float32), mode="F").resize((size, size), Image.LANCZOS), dtype=np.float32)
    out = np.stack([shrink_float(a[..., c], size) for c in range(a.shape[2])], axis=-1)
    return out


def to8(a):
    return np.clip(np.rint(a * 255.0), 0, 255).astype(np.uint8)


def save_jpg(array, path, kind):
    mode = "L" if array.ndim == 2 else "RGB"
    img = Image.fromarray(array, mode=mode)
    img.save(path, "JPEG", **JPEG[kind])
    print(f"wrote {path.name}  {img.size[0]}x{img.size[1]} {mode}  {path.stat().st_size / 1e6:.2f} MB")


def normal_from_gl(px, size):
    """Poly Haven nor_gl float EXR (encoded 0..1, green up) -> 8-bit DirectX normal (green down, unit length)."""
    n = px[..., :3].astype(np.float32) * 2.0 - 1.0
    n[..., 1] = -n[..., 1]
    n = shrink_float(n, size)
    length = np.sqrt((n * n).sum(axis=-1, keepdims=True))
    n = n / np.maximum(length, 1e-4)
    return to8(n * 0.5 + 0.5)


def normal_from_dx(path, crop, size):
    img = Image.open(path).convert("RGB")
    if crop:
        img = img.crop(crop)
    n = np.asarray(img.resize((size, size), Image.LANCZOS), dtype=np.float32) / 127.5 - 1.0
    length = np.sqrt((n * n).sum(axis=-1, keepdims=True))
    n = n / np.maximum(length, 1e-4)
    return to8(n * 0.5 + 0.5)


def convert_one(surface, spec, src_file, kind, out, keep):
    if kind == "srgb":
        img = Image.open(src_file).convert("RGB")
        crop = spec.get("crop")
        if crop:
            img = img.crop(crop)
        img = img.resize((SIZE, SIZE), Image.LANCZOS)
        save_jpg(np.asarray(img), out, "colour")
        return
    if kind == "nor_gl":
        npy = TMP / (Path(src_file).stem + ".npy")
        px = np.load(npy, mmap_mode="r")
        save_jpg(normal_from_gl(px, SIZE), out, "normal")
        del px
        if not keep:
            npy.unlink(missing_ok=True)
        return
    if kind == "rough_exr":
        npy = TMP / (Path(src_file).stem + ".npy")
        px = np.load(npy, mmap_mode="r")
        rough = shrink_float(px[..., 0].astype(np.float32), SIZE)
        save_jpg(to8(np.clip(rough, 0.0, 1.0)), out, "rough")
        del px
        if not keep:
            npy.unlink(missing_ok=True)
        return
    if kind == "rough_png":
        img = Image.open(src_file).convert("L")
        crop = spec.get("crop")
        if crop:
            img = img.crop(crop)
        img = img.resize((SIZE, SIZE), Image.LANCZOS)
        save_jpg(np.asarray(img), out, "rough")
        return
    if kind == "nor_dx":
        save_jpg(normal_from_dx(src_file, spec.get("crop"), SIZE), out, "normal")
        return
    raise ValueError(kind)


def update_sources(sets, outputs=None):
    """Merge the four sets into sources.json (existing entries untouched). outputs: dict name -> md5 (or re-hash)."""
    path = OUT / "sources.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    data.setdefault("sets", {})
    data.setdefault("pages", {})
    data.setdefault("md5", {})
    wave = data.setdefault("wave_two", {})
    wave["license"] = "CC0"
    wave["from"] = "user Downloads (Poly Haven 4k .blend zips, Poly Haven AsphaltDamage001 2K PNG)"
    wave["resolution"] = "2k"
    wave["format"] = "jpg (colour sRGB, normal DirectX, rough grey)"
    wave["converted_by"] = "tools/P333_Ground_WaveTwo/convert.py"
    for surface, spec in sets.items():
        data["sets"][surface] = spec["source"]
        data["pages"][surface] = f"https://polyhaven.com/a/{spec['source']}"
        entry = {"zip": spec["zip"], "source": spec["source"], "note": spec["note"],
                 "maps": {k: v[0] for k, v in spec["maps"].items()}}
        if spec.get("crop"):
            entry["crop"] = list(spec["crop"])
        if spec.get("unused"):
            entry["unused"] = spec["unused"]
        wave[surface] = entry
        for kind in ("colour", "normal", "rough"):
            name = f"{surface}_{kind}.jpg"
            file = OUT / name
            if outputs and name in outputs:
                data["md5"][name] = outputs[name]
            elif file.is_file():
                data["md5"][name] = md5(file)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"updated {path.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default="", help="comma separated surfaces of " + ",".join(SETS))
    ap.add_argument("--downloads", default=str(ROOT / "library/sources/textures"))
    ap.add_argument("--force", action="store_true", help="re-extract and reconvert even if the JPG exists")
    ap.add_argument("--keep", action="store_true", help="keep the decoded .npy EXR buffers in work/gated/P333/tmp")
    ap.add_argument("--sources-only", action="store_true", help="only re-merge the sources.json entries / checksums")
    args = ap.parse_args()
    downloads = Path(args.downloads)
    names = [s for s in args.only.split(",") if s] or list(SETS)
    bad = [s for s in names if s not in SETS]
    if bad:
        raise SystemExit(f"unknown surface(s) {bad}; known: {', '.join(SETS)}")

    if args.sources_only:
        update_sources({s: SETS[s] for s in names})
        return

    OUT.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for surface in names:
        spec = SETS[surface]
        extract(surface, SETS, downloads, args.force)
        pending = []
        for kind, (member, code) in spec["maps"].items():
            if code in ("nor_gl", "rough_exr"):
                exr = SRC / Path(member).name
                npy = TMP / (exr.stem + ".npy")
                out = OUT / f"{surface}_{kind}.jpg"
                if (args.force or not out.is_file()) and not npy.is_file():
                    pending.append((exr, npy))
        decode_exrs(pending)
        for kind, (member, code) in spec["maps"].items():
            out = OUT / f"{surface}_{kind}.jpg"
            if out.is_file() and not args.force:
                print(f"kept {out.name}")
            else:
                convert_one(surface, spec, SRC / Path(member).name, code, out, args.keep)
            outputs[out.name] = md5(out)
    update_sources(SETS, outputs)
    if not args.keep:
        for leftover in TMP.glob("*.npy") if TMP.is_dir() else []:
            leftover.unlink(missing_ok=True)
        if TMP.is_dir() and not any(TMP.iterdir()):
            TMP.rmdir()


if __name__ == "__main__":
    main()
