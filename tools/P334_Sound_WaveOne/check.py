"""P334: check the picked sampler sounds in assets/sounds/sampler.

Runs on the folder alone (no zip needed): every WAV is opened and its RIFF/WAVE
structure, format, length and level are measured, the manifest is compared with
what is on disk, and identical files are reported. With --zip it also proves
the files are byte-identical to the sampler archive.

Usage (from the repo root):
  python tools/P334_Sound_WaveOne/check.py
  python tools/P334_Sound_WaveOne/check.py --json work/gated/P334/check.json
  python tools/P334_Sound_WaveOne/check.py --zip library/sources/sounds/freegamesoundeffectssampler_files.zip

Exit code 0 = every check passed, 1 = a problem was found, 2 = nothing to check.
"""

from __future__ import annotations

import argparse
import array
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = ROOT / "assets" / "sounds" / "sampler"
WANT = {"tag": 1, "channels": 1, "sample_rate": 44100, "bits": 16}  # PCM, mono, 16-bit
LICENCE = "Fab Standard License"
MIN_DURATION, MAX_DURATION = 0.05, 30.0
MIN_PEAK = 500  # -36 dBFS: below this a clip is almost certainly silent or broken


def parse_wav(path: Path) -> tuple[dict, bytes, list[str]]:
    """Walk the RIFF chunks the way a player would; return (info, data, warnings)."""
    problems: list[str] = []
    raw = path.read_bytes()
    if len(raw) < 44:
        return {}, b"", [f"{path.name}: only {len(raw)} bytes"]
    if raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        return {}, b"", [f"{path.name}: no RIFF/WAVE header"]
    riff_size = struct.unpack("<I", raw[4:8])[0]
    if riff_size + 8 != len(raw):
        problems.append(f"{path.name}: RIFF size {riff_size + 8} != file size {len(raw)}")

    pos, fmt, data, chunks = 12, None, None, []
    while pos + 8 <= len(raw):
        cid = raw[pos : pos + 4]
        size = struct.unpack("<I", raw[pos + 4 : pos + 8])[0]
        end = pos + 8 + size
        if end > len(raw):
            problems.append(f"{path.name}: {cid!r} chunk runs past the end of the file")
            break
        chunks.append(cid.decode("latin-1"))
        if cid == b"fmt ":
            if size < 16:
                problems.append(f"{path.name}: fmt chunk is {size} bytes")
            else:
                tag, ch, rate, br, ba, bits = struct.unpack("<HHIIHH", raw[pos + 8 : pos + 24])
                fmt = {
                    "tag": tag,
                    "channels": ch,
                    "sample_rate": rate,
                    "byte_rate": br,
                    "block_align": ba,
                    "bits": bits,
                }
        elif cid == b"data":
            data = raw[pos + 8 : end]
        pos = end + (size & 1)  # chunks are word aligned

    if fmt is None:
        return {}, data or b"", problems + [f"{path.name}: no fmt chunk"]
    if data is None:
        return fmt, b"", problems + [f"{path.name}: no data chunk"]

    block = fmt["channels"] * max(1, fmt["bits"] // 8)
    if block != fmt["block_align"]:
        problems.append(f"{path.name}: block align {fmt['block_align']} != {block}")
    if fmt["byte_rate"] != fmt["sample_rate"] * block:
        problems.append(f"{path.name}: byte rate {fmt['byte_rate']} != {fmt['sample_rate'] * block}")
    if len(data) % block:
        problems.append(f"{path.name}: data chunk is not a whole number of frames")
    fmt["frames"] = len(data) // block
    fmt["duration_s"] = fmt["frames"] / fmt["sample_rate"] if fmt["sample_rate"] else 0.0
    fmt["chunks"] = chunks
    return fmt, data, problems


def levels(data: bytes) -> tuple[int, float, float]:
    """Peak (sample units), peak dBFS and DC offset of 16-bit mono data."""
    if len(data) < 2:
        return 0, -math.inf, 0.0
    a = array.array("h")
    a.frombytes(data[: len(data) // 2 * 2])
    peak = max(max(a), -min(a))
    dc = sum(a) / len(a)
    dbfs = 20 * math.log10(peak / 32768) if peak else -math.inf
    return peak, round(dbfs, 2), round(dc, 1)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(root: Path, zip_path: Path | None) -> dict:
    problems: list[str] = []
    warnings: list[str] = []
    files = sorted(root.rglob("*.wav"))
    if not files:
        print(f"no WAV files under {root}", file=sys.stderr)
        raise SystemExit(2)

    manifest_path = root / "manifest.json"
    manifest = None
    if not manifest_path.exists():
        problems.append(f"missing {manifest_path}")
    else:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("licence") != LICENCE:
            problems.append(f"manifest licence {manifest.get('licence')!r} != {LICENCE!r}")

    licence = root / "LICENSE_FabSampler.txt"
    if not licence.exists():
        problems.append(f"missing {licence}")
    elif "Fab Standard License" not in licence.read_text(encoding="utf-8", errors="replace"):
        problems.append("LICENSE_FabSampler.txt does not name the Fab Standard License")

    # manifest entries, keyed by "<Category>/<name>.wav" so the check works on
    # any folder (the repo's assets/sounds/sampler or a fresh --out copy)
    listed: dict[str, dict] = {}
    if manifest:
        for entry in manifest.get("files", []):
            parts = entry.get("path", "").replace("\\", "/").split("/")
            listed["/".join(parts[-2:])] = entry
            for key in ("name", "path", "category", "description", "source", "licence"):
                if not entry.get(key):
                    problems.append(f"manifest entry {entry.get('path', '?')} has no {key}")
            if entry.get("licence") != LICENCE:
                problems.append(f"manifest entry {entry.get('name')} licence {entry.get('licence')!r}")

    rows, hashes, seen, total_bytes, total_s = [], {}, set(), 0, 0.0
    per_category: dict[str, dict] = {}
    for path in files:
        try:
            rel = path.relative_to(ROOT).as_posix()
        except ValueError:
            rel = path.relative_to(root).as_posix()
        info, data, wav_problems = parse_wav(path)
        problems.extend(wav_problems)
        if not info:
            continue
        peak, dbfs, dc = levels(data)
        name = path.stem
        category = path.parent.name
        total_bytes += path.stat().st_size
        total_s += info["duration_s"]

        for key, want in WANT.items():
            if info.get(key) != want:
                problems.append(f"{rel}: {key} {info.get(key)} != {want}")
        if not MIN_DURATION <= info["duration_s"] <= MAX_DURATION:
            problems.append(f"{rel}: duration {info['duration_s']:.3f}s outside {MIN_DURATION}-{MAX_DURATION}s")
        if peak < MIN_PEAK:
            warnings.append(f"{rel}: peak {peak} ({dbfs} dBFS) is nearly silent")
        if abs(dc) > 200:
            warnings.append(f"{rel}: DC offset {dc}")

        digest = sha256(path)
        if digest in hashes:
            problems.append(f"{rel}: same bytes as {hashes[digest]}")
        hashes[digest] = rel

        suffix = f"{category}/{path.name}"
        seen.add(suffix)
        entry = listed.get(suffix)
        if manifest is not None and entry is None:
            problems.append(f"{rel}: not listed in manifest.json")
        elif entry:
            if entry.get("name") != name:
                problems.append(f"{rel}: manifest name {entry.get('name')!r} != {name!r}")
            if entry.get("category") != category:
                problems.append(f"{rel}: manifest category {entry.get('category')!r} != {category!r}")
            if entry.get("duration_s") is not None and abs(entry["duration_s"] - info["duration_s"]) > 0.01:
                problems.append(f"{rel}: manifest duration {entry['duration_s']} != {info['duration_s']:.3f}")

        cat = per_category.setdefault(category, {"files": 0, "seconds": 0.0, "min_s": 9e9, "max_s": 0.0})
        cat["files"] += 1
        cat["seconds"] += info["duration_s"]
        cat["min_s"] = min(cat["min_s"], info["duration_s"])
        cat["max_s"] = max(cat["max_s"], info["duration_s"])

        rows.append(
            {
                "path": rel,
                "category": category,
                "duration_s": round(info["duration_s"], 3),
                "peak": peak,
                "peak_dbfs": dbfs,
                "sha256": digest,
            }
        )

    for suffix, entry in listed.items():
        if suffix not in seen:
            problems.append(f"manifest lists a missing file: {entry.get('path', suffix)}")

    # same audio already in the game's other sound folders?
    for other in (root.parent / "weapons", root.parent / "steps_wav"):
        if not other.is_dir():
            continue
        for path in other.rglob("*.wav"):
            digest = sha256(path)
            if digest in hashes:
                problems.append(
                    f"{path.relative_to(root.parent).as_posix()}: duplicates sampler file {hashes[digest]}"
                )

    if zip_path is not None:
        import zipfile

        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
            for row in rows:
                category = row["category"]
                target = root / category / Path(row["path"]).name
                src = f"wav/{category}/{Path(row['path']).name}"
                if src not in names:
                    problems.append(f"{row['path']}: {src} not in the zip")
                elif zf.read(src) != target.read_bytes():
                    problems.append(f"{row['path']}: differs from the zip")
            if licence.exists() and zf.read("README.txt") != licence.read_bytes():
                problems.append("LICENSE_FabSampler.txt differs from the zip's README.txt")

    report = {
        "root": str(root),
        "files": len(rows),
        "sounds": len(rows) // 2,
        "categories": len(per_category),
        "seconds": round(total_s, 1),
        "megabytes": round(total_bytes / 1e6, 1),
        "per_category": {k: {**v, "seconds": round(v["seconds"], 1)} for k, v in sorted(per_category.items())},
        "problems": problems,
        "warnings": warnings,
    }
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--zip", type=Path, default=None, help="also prove the files match this archive")
    ap.add_argument("--json", type=Path, default=None, help="write the report here")
    ap.add_argument("--quiet", action="store_true", help="only the totals and problems")
    args = ap.parse_args(argv)

    report = check(args.root, args.zip)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")

    print(f"root: {report['root']}")
    if not args.quiet:
        print(f"{'category':14s} {'files':>5s} {'seconds':>8s} {'shortest':>9s} {'longest':>8s}")
        for name, cat in report["per_category"].items():
            print(f"{name:14s} {cat['files']:5d} {cat['seconds']:8.1f} {cat['min_s']:9.3f} {cat['max_s']:8.3f}")
    print(
        f"total: {report['files']} files, {report['sounds']} sounds, {report['categories']} categories, "
        f"{report['seconds']} s, {report['megabytes']} MB"
    )
    for w in report["warnings"]:
        print(f"warning: {w}")
    for p in report["problems"]:
        print(f"PROBLEM: {p}", file=sys.stderr)
    if report["problems"]:
        print(f"{len(report['problems'])} problem(s)", file=sys.stderr)
        return 1
    print("ok: RIFF/WAVE, PCM 16-bit 44.1 kHz mono, manifest, licence, no duplicate files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
