"""A tileable, soft, histogram-flat grey noise (the MetaHuman micro-tiling texture is a 0/1 mask, no use for blotches).
Writes tools/P258_Clothes_WaveThree/characters/mutable/T_Survivor_Noise.png: python make_noise.py"""
from pathlib import Path
import numpy as np
from PIL import Image

N = 512
rng = np.random.default_rng(127)
f = np.fft.fftfreq(N)[:, None] ** 2 + np.fft.fftfreq(N)[None, :] ** 2
spec = np.fft.fft2(rng.standard_normal((N, N))) / np.maximum(np.sqrt(f), 1.0 / N) ** 1.35  # ~1/f^1.35: blotches over several scales
img = np.real(np.fft.ifft2(spec))
rank = img.ravel().argsort().argsort().reshape(N, N)
img = rank / (N * N - 1.0)  # flat histogram: a threshold t clips exactly t of the area
Image.fromarray((img * 255).astype(np.uint8), "L").save(Path(__file__).with_name("T_Survivor_Noise.png"))
print("noise written")
