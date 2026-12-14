"""Recover bounded local facial relief from the supplied three-quarter view.
Run with system Python before grey.py. Coordinates are for the 736x905 JPG.
"""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.interpolate import LinearNDInterpolator

root = Path(__file__).resolve().parents[4]
im = np.asarray(Image.open(root/'library/reference/ref_body_zombie.jpg').convert('L'),float)
assert im.shape == (905,736)
# Measure the crown silhouette above the ear against the dark background.
rows = np.arange(85,141)
edges = np.array([np.flatnonzero(im[r,155:300]>86)[[0,-1]]+155 for r in rows])
width = np.diff(edges,axis=1).ravel()
# Linearized Lambertian shading. Fit the derivative along the upper-left
# light with screened least squares, damping unobservable transverse slopes.
# Remove slow albedo changes and bound dark occlusions before integration.
L = np.log(np.clip(im[120:260,160:320],47,206))
signal = gaussian_filter(L,1.15)-gaussian_filter(L,6)
ky,kx = np.meshgrid(*[2*np.pi*np.fft.fftfreq(n) for n in L.shape],indexing='ij')
D = 1j*(.48*kx+.88*ky)
depth = np.fft.ifft2(np.conj(D)*np.fft.fft2(signal)/(abs(D)**2+.11*(kx*kx+ky*ky)+.035)).real
# (lateral mm, height mm, image x, image y) on the visible hemiface.
# Anchor the orbit, alar wing, cheek arch and mouth corner separately.
marks = np.array([[0,1770,190,133],[50,1770,247,124],[76,1740,282,146],
 [0,1730,194,164],[32,1719,233,163],[55,1714,256,163],
 [0,1674,198,194],[17,1666,217,194],[35,1690,238,181],
 [62,1695,266,179],[76,1680,283,187],[0,1640,209,214],
 [19,1644,225,208],[34,1622,258,223],[56,1645,270,205],
 [70,1620,282,223],[44,1595,270,248],[0,1600,222,243]])
z,x = np.mgrid[1595:1771,0:77]
uv = LinearNDInterpolator(marks[:,:2],marks[:,2:],fill_value=-100)(x,z)
relief = map_coordinates(depth, [uv[:,:,1]-120,uv[:,:,0]-160],order=1)
out = root/'library/gated/characters/body_wave2/grey/reference.npz'
np.savez(out,relief=relief,rows=rows,width=width)
print(width[::10],np.percentile(relief,[2,98]))
