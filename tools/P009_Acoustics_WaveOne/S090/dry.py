"""The dry test sounds, 48 kHz mono, into the plugin's Resources/Dry/: a click, a shot, four steps, a shout.

    python tools/P009_Acoustics_WaveOne/S090/dry.py

The shot is the game's own CC0 one (assets/sounds/guns/shot_0_1.wav, see assets/sounds/CREDITS.md);
the click, the steps and the voice are made here from noise and filters: nothing borrowed.
"""
import wave
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[3] / "unreal/Plugins/StreetAcoustics/Resources/Dry"
SR = 48000
rng = np.random.default_rng(90)


def save(name, data, peak):
    data = data / np.abs(data).max() * peak
    pcm = (data * 32767).astype("<i2")
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def band(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def lead(x):
    return np.concatenate([np.zeros(SR // 10), x])


def click():
    x = np.zeros(SR // 20)
    x[:48] = np.hanning(48)
    return lead(x)


def shot():
    with wave.open(str(ROOT / "assets/sounds/guns/shot_0_1.wav")) as w:
        rate = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)
    x = signal.resample_poly(x, SR, rate)
    x[-SR // 20:] *= np.linspace(1, 0, SR // 20)
    return lead(x)


def steps():
    """Four walking steps: the heel's thud and grit, then the softer sole."""
    out = np.zeros(int(SR * 2.4))
    for n in range(4):
        for delay, level in ((0.0, 1.0), (0.085, 0.5)):
            length = int(SR * 0.09)
            t = np.arange(length) / SR
            thud = band(rng.standard_normal(length), 60, 320) * np.exp(-t / 0.018) * 2.0
            grit = band(rng.standard_normal(length), 1200, 6500) * np.exp(-t / 0.011) * 0.55
            i = int(SR * (0.1 + 0.55 * n + delay * rng.uniform(0.9, 1.1)))
            out[i:i + length] += (thud + grit) * level * rng.uniform(0.85, 1.0)
    return out


def voice():
    """A man's "hey! ... over here": a glottal pulse train through moving formants."""
    def syllable(seconds, pitch, vowels, breath=0.0):
        n = int(SR * seconds)
        t = np.linspace(0, 1, n)
        f0 = np.interp(t, np.linspace(0, 1, len(pitch)), pitch) * (1 + 0.012 * band(rng.standard_normal(n), 2, 12))
        phase = np.cumsum(f0 / SR) % 1.0
        glottal = np.where(phase < 0.6, 0.5 - 0.5 * np.cos(np.pi * phase / 0.6), np.cos(np.pi * (phase - 0.6) / 0.8).clip(0))
        source = np.diff(glottal, prepend=0.0) * 20 + 0.02 * rng.standard_normal(n)
        source[: int(SR * breath)] = 0.12 * rng.standard_normal(int(SR * breath))
        out = np.zeros(n)
        block = 480
        states = [np.zeros(2) for _ in range(3)]
        for i in range(0, n, block):
            for k, (bw, gain) in enumerate(((90, 1.0), (110, 0.6), (170, 0.3))):
                f = np.interp(i / n, np.linspace(0, 1, len(vowels)), [v[k] for v in vowels])
                r = np.exp(-np.pi * bw / SR)
                a = [1, -2 * r * np.cos(2 * np.pi * f / SR), r * r]
                y, states[k] = signal.lfilter([(1 - r) * gain * np.sqrt(f / 500)], a, source[i:i + block], zi=states[k])
                out[i:i + block] += y
        env = np.minimum(1, np.minimum(t * seconds / 0.025, (1 - t) * seconds / 0.07))
        return out * env

    eh, ee, oh, uh = (560, 1750, 2500), (310, 2200, 2900), (500, 900, 2400), (620, 1200, 2450)
    out = np.zeros(int(SR * 2.0))
    for at, level, s in ((0.1, 1.0, syllable(0.36, (150, 205, 170), (eh, eh, ee), breath=0.05)),
                         (0.85, 0.7, syllable(0.17, (140, 150), (oh, oh))),
                         (1.03, 0.65, syllable(0.15, (155, 140), (uh, uh))),
                         (1.25, 0.8, syllable(0.38, (170, 125), (ee, eh, uh), breath=0.04))):
        i = int(SR * at)
        out[i:i + len(s)] += s * level
    return out


OUT.mkdir(parents=True, exist_ok=True)
save("click", click(), 0.9)
save("shot", shot(), 0.8)
save("steps", steps(), 0.35)
save("voice", voice(), 0.45)
print("dry sounds written")
