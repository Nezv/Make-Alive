"""Build the infected audition bank. Pass the original scream MP3 as argument."""
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal, ndimage

from zombie_retouch_ui import SRC_DIR

SR = 48000


def level(x):
    power = ndimage.uniform_filter1d(x*x, SR // 9)
    return x / np.sqrt(np.maximum(power, np.mean(x*x) * .22))


def scream(x, duration, speed, pulse, bite, seed):
    rng = np.random.default_rng(seed)
    t = np.arange(round(duration * SR)) / SR

    def layer(rate, start):
        # Vary playback speed slightly so the throats drift independently.
        drift = np.interp(t, np.arange(0, duration + .09, .09),
                          rng.normal(1, .018, len(np.arange(0, duration + .09, .09))))
        pos = start * SR + np.cumsum(rate * drift)
        if pos[-1] >= len(x):
            raise ValueError("Layer exceeds the rough opening")
        return level(np.interp(pos, np.arange(len(x)), x))

    throat = layer(speed, 0)
    chest = layer(speed * .51, .29)
    rasp = layer(speed * 1.62, .12)
    phase = 2*np.pi*pulse*t + 1.4*np.sin(17*t) + .5*np.sin(32*t)
    grain = (.5 + .5*np.sin(phase))**3
    body = (.85*throat + .74*chest) * (.46 + .85*grain)
    y = np.tanh(.88*body + bite*rasp)
    y = signal.sosfilt(signal.butter(3, [65, 4700], fs=SR,
                                      btype="bandpass", output="sos"), y)
    y = level(y) * np.clip(np.minimum(t/.035, (duration-t)/.105), 0, 1)
    return .79 * y / np.max(np.abs(y))


def main(path):
    raw, sr = sf.read(path, always_2d=True)
    if sr != SR or len(raw) < 3.7*SR:
        raise ValueError("Expected the supplied 48 kHz scream")
    x = raw[round(2.09*SR):round(3.69*SR)].mean(axis=1)
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    for name, args in [
        ("01_rend", (3.45, .236, 39, .26, 1)),
        ("02_hollow", (4.4, .174, 27, .15, 2)),
        ("03_feral", (2.55, .309, 51, .39, 3)),
    ]:
        out = SRC_DIR / f"infected_{name}.ogg"
        sf.write(out, scream(x, *args), SR, subtype="VORBIS")
        y, rate = sf.read(out)
        rms = [np.std(a) for a in np.array_split(y[6000:-6000], 15)]
        print(out.name, len(y)/rate, "peak", round(max(abs(y)), 3),
              "body range dB", round(20*np.log10(max(rms)/min(rms)), 2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
