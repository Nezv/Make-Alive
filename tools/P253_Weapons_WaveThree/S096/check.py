"""What numbers can prove about the S096 sounds:  python -I tools/P253_Weapons_WaveThree/S096/check.py"""
import itertools
import json
import pathlib
import sys

import numpy as np
import soundfile as sf

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "work" / "gated" / "S096"
WAV = ROOT / "assets" / "sounds" / "weapons"
SR = 48000

GUNS = list(json.loads((ROOT / "assets" / "guns" / "guns.json").read_text()))
failed = []


def check(ok, what):
    if not ok:
        failed.append(what)


def expected():
    """The names the plugin asks for (PartsOf and LoadAll in GunSoundSubsystem.cpp)."""
    out = []
    for g in GUNS:
        parts = ["shot", "far", "dry", "draw", "holster", "aim_in", "aim_out"]
        if g != "asval":
            parts.append("sup")
        if g == "spas12":
            parts += ["shell_in", "pump_back", "pump_fwd"]
        else:
            parts += ["mag_release", "mag_out", "mag_in", "mag_slap"]
            parts += ["bolt_rack"] + (["bolt_up", "bolt_back", "bolt_fwd", "bolt_down"] if g == "t5000" else [])
        if g not in ("p19", "spas12", "t5000", "dragunov"):
            parts.append("selector")
        out += [f"{g}/{g}_{p}" for p in parts]
    for ground in ("concrete", "metal", "wood", "dirt"):
        out += [f"casings/case_{c}_{ground}" for c in ("pistol", "rifle", "heavy", "shell")]
        out.append(f"casings/magdrop_{ground}")
    out += [f"impacts/impact_{s}" for s in ("concrete", "metal", "wood", "glass", "dirt", "water")]
    return out


def rms(x, seconds=0.2):
    return float(np.sqrt(np.mean(x[:int(seconds * SR)] ** 2)))


def centroid(x):
    p = np.abs(np.fft.rfft(x)) ** 2
    return float((np.fft.rfftfreq(len(x), 1 / SR) * p).sum() / p.sum())


def shape(x):
    """Loudness in 24 bands over 6 slices of the first 0.4 s: what a sound is like."""
    x = np.pad(x, (0, max(0, int(0.4 * SR) - len(x))))[:int(0.4 * SR)]
    edges = np.geomspace(60, 16000, 25)
    f = None
    out = []
    for part in np.array_split(x, 6):
        p = np.abs(np.fft.rfft(part * np.hanning(len(part)))) ** 2
        f = np.fft.rfftfreq(len(part), 1 / SR)
        out += [10 * np.log10(p[(f >= a) & (f < b)].sum() + 1e-6) for a, b in zip(edges, edges[1:])]
    return np.array(out)


def main():
    sounds = json.loads((OUT / "sounds.json").read_text())["sounds"]
    want = expected()
    check(not set(want) - set(sounds), f"missing: {sorted(set(want) - set(sounds))}")
    check(not set(sounds) - set(want), f"never asked for: {sorted(set(sounds) - set(want))}")
    data = {}
    latest = 0.0
    for key, entry in sounds.items():
        waves = []
        for rel in entry["files"]:
            info = sf.info(WAV / rel)
            check(info.samplerate == SR and info.channels == 1 and info.subtype == "PCM_16", f"{rel}: format")
            x, _ = sf.read(WAV / rel)
            waves.append(x)
            top = np.abs(x).max()
            check(0.1 < top <= 0.985, f"{rel}: peak {top:.2f}")
            check(abs(x.mean()) < 0.01, f"{rel}: DC {x.mean():.3f}")
            check(np.abs(x[-96:]).max() < 0.02, f"{rel}: ends with a click")
            check(abs(x[0]) < 0.05, f"{rel}: starts with a click")
            start = np.argmax(np.abs(x) > 0.15 * top) / SR
            name = key.split("/")[1]
            if name.endswith(("_shot", "_sup", "_dry")) or key.startswith(("impacts", "casings")):
                latest = max(latest, start)
                check(start < 0.03, f"{rel}: heard {start * 1000:.0f} ms late")
            check(len(x) / SR < 3.2, f"{rel}: {len(x) / SR:.1f} s long")
        check(len(waves) >= (3 if name.endswith("_shot") else 2), f"{key}: {len(waves)} variants")
        for a, b in itertools.combinations(waves, 2):
            check(len(a) != len(b) or np.abs(a - b).max() > 0.02, f"{key}: two variants are the same")
        data[key] = waves

    print(f"{len(sounds)} names, {sum(len(v) for v in data.values())} files, latest start {latest * 1000:.0f} ms")
    shot = {g: data[f"{g}/{g}_shot"][0] for g in GUNS}
    print("gun       rms(0.2s)  far/near centroid Hz  silenced rms")
    for g in GUNS:
        far = data[f"{g}/{g}_far"][0]
        sup = data[f"{g}/{g}_sup"][0] if g != "asval" else None
        check(centroid(far) < 0.6 * centroid(shot[g]) or g == "asval", f"{g}: the far report is not duller")
        if sup is not None:
            check(rms(sup) < 0.7 * rms(shot[g]), f"{g}: silenced is not quieter")
            check(rms(shot["asval"]) < rms(shot[g]), f"{g}: quieter than the suppressed AS Val")
        print(f"{g:9} {rms(shot[g]):.3f}      {centroid(far):5.0f} / {centroid(shot[g]):5.0f}        "
              f"{'-' if sup is None else f'{rms(sup):.3f}'}")
    for part in ("shot", "dry", "mag_in", "draw"):
        shapes = {g: shape(data[f"{g}/{g}_{part}"][0]) for g in GUNS if f"{g}/{g}_{part}" in data}
        d, a, b = min((float(np.abs(shapes[a] - shapes[b]).mean()), a, b) for a, b in itertools.combinations(shapes, 2))
        print(f"most alike {part}: {a} and {b}, {d:.1f} dB apart on average")
        check(d > 1.5, f"{part}: {a} and {b} sound the same")

    for f in failed:
        print("FAIL", f)
    print(f"CHECK DONE: {len(failed)} failed")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
