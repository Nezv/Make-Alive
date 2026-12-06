"""F007: are the cases electronic? The cases were sums of clean sine partials. Two numbers tell a pure tone from
a real struck thing, over the 1.5 to 16 kHz band, frame by frame in the loud part:

  flatness  geometric over arithmetic mean of the power spectrum (1 = noise, 0 = a few clean lines)
  peakiness the strongest bin over the median bin (a recording has a noisy floor; a sum of sines has none)

    python -I tools/night/F007/casing_check.py       writes library/gated/F007/listen/casings_check.md

Compared: recordings of small metal things struck (rubberduck's CC0 hits, the sources the new cases are cut from),
the cases before F007 (read from git, the commit before) and the cases now.
"""
import io
import pathlib
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = pathlib.Path(__file__).resolve().parents[3]
CASES = "library/gated/S096/wav/casings"
KINDS = ["case_pistol_concrete", "case_rifle_concrete", "case_heavy_concrete", "case_shell_concrete", "case_rifle_metal", "magdrop_concrete"]
REAL = ["metal_hit_01", "metal_hit_02", "metal_hit_03", "metal_hit_04", "metal_hit_05", "keys_01", "keys_04", "hammer_01", "hammer_02"]


def features(x, rate):
    if x.ndim > 1:
        x = x.mean(axis=1)
    x = x / max(np.abs(x).max(), 1e-9)
    f, _, s = signal.spectrogram(x, rate, nperseg=1024, noverlap=768)
    p = s + 1e-14
    band = (f > 1500) & (f < 16000)
    flat = np.exp(np.mean(np.log(p[band]), axis=0)) / np.mean(p[band], axis=0)
    loud = p.sum(axis=0) > p.sum(axis=0).max() * 0.01
    peaky = np.max(p[band], axis=0) / np.median(p[band], axis=0)
    return float(np.median(flat[loud])), float(np.median(peaky[loud]))


def from_git(rev, rel):
    out = subprocess.run(["git", "show", f"{rev}:{rel}"], cwd=ROOT, capture_output=True).stdout
    return sf.read(io.BytesIO(out)) if out else None


def mean_over(items):
    fl, pk = zip(*[features(*i) for i in items])
    return np.mean(fl), np.mean(pk)


def main():
    rows = []
    real = [sf.read(ROOT / "models/night/S096/cache/woodmetal" / f"{n}.ogg") for n in REAL
            if (ROOT / "models/night/S096/cache/woodmetal" / f"{n}.ogg").exists()]
    if real:
        fl, pk = zip(*[features(*r) for r in real])
        rows.append(("recorded small metal hits (the target)", f"{min(fl):.3f} to {max(fl):.3f}", f"{min(pk):.0f} to {max(pk):.0f}"))
    commit = subprocess.run(["git", "log", "--format=%H", "-n", "1", "--", "tools/night/F007/listen.py"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    before = f"{commit}~1" if commit else "HEAD"
    for kind in KINDS:
        olds = [from_git(before, f"{CASES}/{kind}_{k}.wav") for k in (1, 2, 3)]
        olds = [o for o in olds if o]
        news = [sf.read(ROOT / CASES / f"{kind}_{k}.wav") for k in (1, 2, 3)]
        if olds:
            f, p = mean_over(olds)
            rows.append((f"{kind}, before F007", f"{f:.3f}", f"{p:,.0f}"))
        f, p = mean_over(news)
        rows.append((f"{kind}, now", f"{f:.3f}", f"{p:,.0f}"))
    lines = ["# Are the cases electronic?", "", __doc__.split("Compared:")[0].strip().split("\n\n", 1)[1] if False else "",
             "Spectral flatness and peakiness over 1.5 to 16 kHz (higher flatness and lower peakiness is more like a recording).", "",
             "| sound | flatness | peakiness |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    out = ROOT / "library/gated/F007/listen/casings_check.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    sys.exit(main())
