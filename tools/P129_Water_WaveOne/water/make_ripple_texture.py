"""P129: the water's micro-ripple normal map, tileable, made here (no outside data: commercially clean).

    python tools/P129_Water_WaveOne/water/make_ripple_texture.py        -> assets/water/textures/T_WaterRipple_N.png (512 x 512, OpenGL-style
                                                              tangent normal, +Y up; the master reads only x and y)
Periodic noise from an FFT with a 1/f^1.7 spectrum (many small ripples riding on a few bigger ones), normal by periodic differences.
"""
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[3] / "assets/water/textures/T_WaterRipple_N.png"
N = 512
STRENGTH = 2.2


def main():
    rng = np.random.default_rng(1290)
    fx = np.fft.fftfreq(N)[:, None]
    fy = np.fft.fftfreq(N)[None, :]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    spectrum = 1.0 / f ** 1.7
    spectrum[0, 0] = 0.0
    spectrum *= (f < 0.35)  # nothing at the pixel scale: it would only shimmer
    phase = rng.uniform(0.0, 2.0 * np.pi, (N, N))
    height = np.real(np.fft.ifft2(spectrum * np.exp(1j * phase)))
    height /= np.abs(height).max()
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5 * STRENGTH * N / 64.0
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5 * STRENGTH * N / 64.0
    n = np.stack([-dx, -dy, np.ones_like(dx)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    rgb = ((n * 0.5 + 0.5) * 255.0 + 0.5).astype(np.uint8)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb, "RGB").save(OUT)
    print(OUT, "mean tilt", float(np.mean(np.hypot(n[..., 0], n[..., 1]))))


main()
