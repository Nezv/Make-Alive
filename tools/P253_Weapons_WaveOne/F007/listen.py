"""F007: each gun's shots, reload and cases rendered offline into work/gated/F007/listen/ with loudness measured.

    python -I tools/P253_Weapons_WaveOne/F007/listen.py

Uses the sounds in assets/sounds/weapons at the game's own timing and gains (GunSoundSubsystem.cpp: handling 0.4,
cases 0.55). Writes <gun>_shot/_reload/_casings.wav and loudness.md (peak, RMS, BS.1770 LUFS). Needs numpy, scipy, soundfile.
"""
import pathlib
import sys

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = pathlib.Path(__file__).resolve().parents[3]
WAV = ROOT / "assets" / "sounds" / "weapons"
OUT = ROOT / "work" / "gated" / "F007" / "listen"
SR = 48000
HANDLING, CASING = 0.4, 0.55
GUNS = [("p19", 0.14, 1.4, False, "pistol", "semi"), ("p90", 0.067, 2.2, False, "pistol", "auto"),
        ("type95", 0.092, 2.4, False, "rifle", "auto"), ("ak47", 0.1, 2.5, False, "rifle", "auto"),
        ("asval", 0.067, 2.2, False, "rifle", "auto"), ("usas12", 0.24, 3.0, False, "shell", "auto"),
        ("spas12", 0.75, 0.5, True, "shell", "semi"), ("t5000", 1.3, 3.2, False, "heavy", "semi"),
        ("dragunov", 0.38, 2.8, False, "heavy", "semi")]


def pick(rng, folder, name):
    files = sorted((WAV / folder).glob(f"{name}_*.wav"))
    x, rate = sf.read(files[int(rng.integers(len(files)))])
    return x.mean(axis=1) if x.ndim > 1 else x


def put(buf, x, at, gain=1.0):
    i = int(at * SR)
    n = min(len(x), len(buf) - i)
    if n > 0:
        buf[i:i + n] += x[:n] * gain


def loudness(x):
    peak = 20 * np.log10(max(np.abs(x).max(), 1e-9))
    rms = 20 * np.log10(max(np.sqrt(np.mean(x ** 2)), 1e-9))
    y = signal.lfilter([1, -2, 1], [1, -1.99004745483398, 0.99007225036621],
                       signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585], x))
    b, s = int(0.4 * SR), int(0.1 * SR)
    y = np.pad(y, (0, max(0, b - len(y))))
    p = np.array([np.mean(y[i:i + b] ** 2) for i in range(0, len(y) - b + 1, s)])
    lu = lambda q: -0.691 + 10 * np.log10(np.maximum(q, 1e-12))
    keep = lu(p) > -70
    if not keep.any():
        return peak, rms, -70.0
    keep &= lu(p) > lu(p[keep].mean()) - 10
    return peak, rms, float(lu(p[keep].mean()))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = ["| file | seconds | peak dBFS | RMS dBFS | LUFS |", "|---|---|---|---|---|"]
    for gun, interval, secs, shells, case, mode in GUNS:
        rng = np.random.default_rng(sum(map(ord, gun)))
        shot = np.zeros(int((4 + (8 if mode == "auto" else 4) * (interval if mode == "auto" else 0.9)) * SR))
        put(shot, pick(rng, gun, f"{gun}_shot"), 0.2)
        at = 1.8
        for _ in range(8 if mode == "auto" else 4):
            put(shot, pick(rng, gun, f"{gun}_shot"), at)
            at += interval if mode == "auto" else 0.9
        if gun != "asval":
            put(shot, pick(rng, gun, f"{gun}_sup"), at + 0.5)
        rel = np.zeros(int((secs + 5) * SR))
        put(rel, pick(rng, gun, f"{gun}_dry"), 0.2, HANDLING)
        if shells:
            for k in range(6):
                put(rel, pick(rng, gun, f"{gun}_shell_in"), 0.8 + 0.5 * k, HANDLING)
            put(rel, pick(rng, gun, f"{gun}_pump_back"), 3.9, HANDLING)
            put(rel, pick(rng, gun, f"{gun}_pump_fwd"), 4.15, HANDLING)
        else:
            for share, part in [(0.05, "mag_release"), (0.13, "mag_out"), (0.5, "mag_in"), (0.62, "mag_slap"), (0.86, "bolt_rack")]:
                put(rel, pick(rng, gun, f"{gun}_{part}"), 0.8 + share * secs, HANDLING)
            put(rel, pick(rng, "casings", "magdrop_concrete"), 0.8 + 0.13 * secs + 0.45, CASING)
        cas = np.zeros(6 * SR)
        for k in range(5):
            put(cas, pick(rng, "casings", f"case_{case}_concrete"), 0.3 + 0.7 * k, CASING)
        for k in range(2):
            put(cas, pick(rng, "casings", f"case_{case}_metal"), 4.0 + 0.7 * k, CASING)
        for name, x in ((f"{gun}_shot", shot), (f"{gun}_reload", rel), (f"{gun}_casings", cas)):
            x = x / max(1.0, np.abs(x).max())
            sf.write(OUT / f"{name}.wav", x, SR, subtype="PCM_16")
            pk, rm, lf = loudness(x)
            rows.append(f"| {name}.wav | {len(x) / SR:.1f} | {pk:.1f} | {rm:.1f} | {lf:.1f} |")
    (OUT / "loudness.md").write_text("# Loudness of each rendered file\n\n" + "\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    sys.exit(main())
