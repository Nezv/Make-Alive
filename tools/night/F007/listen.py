"""F007: the guns' sounds rendered offline, for someone to listen to, with their loudness measured.

    python -I tools/night/F007/listen.py

For each of the nine guns, into library/gated/F007/listen/:
  <gun>_shot.wav     the shots as the game plays them for the player's own gun: the near layer (the far report
                     is zero at the muzzle), a first lone shot, then the gun's own burst or rate of fire
  <gun>_reload.wav   what a reload sounds like, at the game's own timing (the parts of GunSoundSubsystem.cpp:
                     shares of the reload time), a dry click first, and the dropped magazine landing
  <gun>_casings.wav  five spent cases landing one after another on concrete (the game's Fall() delay), then metal
and loudness.md / loudness.json: peak, RMS, and BS.1770 loudness (LUFS, K-weighted) of each file.
The sound files are S096's (library/gated/S096/wav). Needs numpy, scipy, soundfile.
"""
import json
import pathlib
import sys

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = pathlib.Path(__file__).resolve().parents[3]
WAV = ROOT / "library" / "gated" / "S096" / "wav"
OUT = ROOT / "library" / "gated" / "F007" / "listen"
SR = 48000
HANDLING, CASING = 0.4, 0.55   # GunSoundSubsystem.cpp's gains: a reload part and a case landing sit under a shot

# GunSoundSubsystem.cpp: id, seconds between shots, reload seconds, cycle (self / pump / bolt), takes shells, case, modes
GUNS = [
    ("p19", 0.14, 1.4, "self", False, "pistol", "semi"),
    ("p90", 0.067, 2.2, "self", False, "pistol", "auto"),
    ("type95", 0.092, 2.4, "self", False, "rifle", "auto"),
    ("ak47", 0.1, 2.5, "self", False, "rifle", "auto"),
    ("asval", 0.067, 2.2, "self", False, "rifle", "auto"),
    ("usas12", 0.24, 3.0, "self", False, "shell", "auto"),
    ("spas12", 0.75, 0.5, "pump", True, "shell", "semi"),
    ("t5000", 1.3, 3.2, "bolt", False, "heavy", "semi"),
    ("dragunov", 0.38, 2.8, "self", False, "heavy", "semi"),
]


def load(rel):
    x, rate = sf.read(WAV / rel, always_2d=True)
    x = x.mean(axis=1)
    assert rate == SR, (rel, rate)
    return x


def variants(folder, name):
    out, n = [], 1
    while (WAV / folder / f"{name}_{n}.wav").exists():
        out.append(load(f"{folder}/{name}_{n}.wav"))
        n += 1
    return out


class Pick:
    """Never the same recording twice running, like the game."""

    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.last = {}

    def __call__(self, folder, name):
        v = variants(folder, name)
        if not v:
            raise SystemExit(f"no sound {folder}/{name}")
        i = int(self.rng.integers(len(v)))
        if len(v) > 1 and i == self.last.get(name):
            i = (i + 1) % len(v)
        self.last[name] = i
        return v[i]


def put(buf, x, at, gain=1.0):
    i = int(at * SR)
    n = min(len(x), len(buf) - i)
    if n > 0:
        buf[i:i + n] += x[:n] * gain


# --- loudness ---------------------------------------------------------------------------

def k_weight(x):
    """ITU-R BS.1770 K-weighting at 48 kHz: a high shelf and a high pass."""
    b1 = [1.53512485958697, -2.69169618940638, 1.19839281085285]
    a1 = [1.0, -1.69065929318241, 0.73248077421585]
    b2 = [1.0, -2.0, 1.0]
    a2 = [1.0, -1.99004745483398, 0.99007225036621]
    return signal.lfilter(b2, a2, signal.lfilter(b1, a1, x))


def loudness(x):
    """Peak (dBFS), RMS over the sound's own length (dBFS), integrated loudness (LUFS, gated as BS.1770-4)."""
    peak = 20 * np.log10(max(np.abs(x).max(), 1e-9))
    rms = 20 * np.log10(max(np.sqrt(np.mean(x ** 2)), 1e-9))
    y = k_weight(x)
    block, step = int(0.4 * SR), int(0.1 * SR)
    if len(y) < block:
        y = np.pad(y, (0, block - len(y)))
    powers = np.array([np.mean(y[i:i + block] ** 2) for i in range(0, len(y) - block + 1, step)])
    lufs_of = lambda p: -0.691 + 10 * np.log10(np.maximum(p, 1e-12))
    keep = lufs_of(powers) > -70.0
    if not keep.any():
        return peak, rms, -70.0, -70.0
    gate = lufs_of(powers[keep].mean()) - 10.0
    keep &= lufs_of(powers) > gate
    integrated = lufs_of(powers[keep].mean()) if keep.any() else -70.0
    short = lufs_of(powers.max())  # the loudest 400 ms
    return peak, rms, integrated, short


# --- the renders -----------------------------------------------------------------------

def shots(gun, interval, mode, pick):
    n = 8 if mode == "auto" else 4
    gap = interval if mode == "auto" else 0.9
    length = 1.2 + 0.9 + n * gap + 1.5
    buf = np.zeros(int(length * SR))
    put(buf, pick(gun, f"{gun}_shot"), 0.2)          # one shot alone first
    at = 1.8
    for _ in range(n):
        put(buf, pick(gun, f"{gun}_shot"), at)
        at += gap
    if gun != "asval":                               # and the same gun with its silencer on
        put(buf, pick(gun, f"{gun}_sup"), at + 0.5)
    return buf


def reload(gun, interval, seconds, cycle, shells, pick):
    buf = np.zeros(int((seconds + 2.5 + (6 * 0.55 if shells else 0)) * SR))
    t0 = 0.2
    put(buf, pick(gun, f"{gun}_dry"), t0, HANDLING)
    t0 += 0.6
    if shells:
        for k in range(6):                            # shell by shell, then the pump
            put(buf, pick(gun, f"{gun}_shell_in"), t0 + k * 0.5, HANDLING)
        put(buf, pick(gun, f"{gun}_pump_back"), t0 + 6 * 0.5 + 0.1, HANDLING)
        put(buf, pick(gun, f"{gun}_pump_fwd"), t0 + 6 * 0.5 + 0.35, HANDLING)
    else:
        for share, part in [(0.05, "mag_release"), (0.13, "mag_out"), (0.5, "mag_in"), (0.62, "mag_slap"), (0.86, "bolt_rack")]:
            put(buf, pick(gun, f"{gun}_{part}"), t0 + share * seconds, HANDLING)
        put(buf, pick("casings", "magdrop_concrete"), t0 + 0.13 * seconds + 0.45, CASING)  # the old magazine lands
    return buf


def casings(case, pick):
    buf = np.zeros(int(6.0 * SR))
    for k in range(5):
        put(buf, pick("casings", f"case_{case}_concrete"), 0.3 + k * 0.7, CASING)
    for k in range(2):
        put(buf, pick("casings", f"case_{case}_metal"), 4.0 + k * 0.7, CASING)
    return buf


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows, table = [], {}
    for gun, interval, seconds, cycle, shells, case, mode in GUNS:
        pick = Pick(hash(gun) & 0xFFFF)
        pick.rng = np.random.default_rng(sum(map(ord, gun)))
        made = {
            f"{gun}_shot": shots(gun, interval, mode, pick),
            f"{gun}_reload": reload(gun, interval, seconds, cycle, shells, pick),
            f"{gun}_casings": casings(case, pick),
        }
        for name, x in made.items():
            if np.abs(x).max() > 1.0:
                x = x / np.abs(x).max()
            sf.write(OUT / f"{name}.wav", x, SR, subtype="PCM_16")
            peak, rms, lufs, loud = loudness(x)
            table[name] = dict(peak_dBFS=round(peak, 1), rms_dBFS=round(rms, 1), lufs=round(lufs, 1), loudest_400ms_lufs=round(loud, 1),
                               seconds=round(len(x) / SR, 2))
            rows.append((name, peak, rms, lufs, loud, len(x) / SR))
    (OUT / "loudness.json").write_text(json.dumps(table, indent=1))
    lines = ["# Loudness of each rendered file", "",
             "Peak and RMS in dBFS; LUFS is BS.1770 integrated loudness (gated), `400 ms` the loudest 400 ms. "
             "Shots and reloads of the guns should sit near each other; a reload far louder than a shot is wrong.", "",
             "| file | seconds | peak dBFS | RMS dBFS | LUFS | loudest 400 ms |", "|---|---|---|---|---|---|"]
    for name, peak, rms, lufs, loud, sec in rows:
        lines.append(f"| {name}.wav | {sec:.1f} | {peak:.1f} | {rms:.1f} | {lufs:.1f} | {loud:.1f} |")
    (OUT / "loudness.md").write_text("\n".join(lines) + "\n")
    print(f"{len(rows)} files in {OUT}")
    for r in rows:
        print(f"{r[0]:20s} peak {r[1]:6.1f}  rms {r[2]:6.1f}  lufs {r[3]:6.1f}  400ms {r[4]:6.1f}")


if __name__ == "__main__":
    sys.exit(main())
