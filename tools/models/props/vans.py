"""Pickup, van and ambulance (S181, S182): bigger bodies on the cars' generator (`cars.py`), the
vehicle kit's wheels, lamps, plates, mirrors and seats. Cards: references/elements/<name>.md.

van: a mid-size panel van, 4.95 m: the short bonnet, the steep windscreen, blind panel sides, a
sliding side door (`door_*1` slides back), the rear door lifting.
pickup: a midsize double-cab pickup, 5.30 m, its bed under a flat cover.
ambulance: the van with a raised box behind the cab: white, a red-and-white chequer band, the word
AMBULANCE, blue lights at the box's front corners (a generic livery, no service's own).

Metres, Y up; forward is -Z; standing on y = 0, centred on the wheelbase.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cars as C  # noqa: E402

NONE = (2.0, 2.0)          # a span no station falls in: no such part

VAN = dict(
    C.HATCH, L=4.95, W=1.90, H=1.98, wb=3.00, fo=0.92, sill=0.32, track_in=0.15,
    deck=[(0.0, 0.62), (0.02, 0.72), (0.08, 0.86), (0.17, 1.00), (0.19, 1.05), (0.99, 1.08), (1.0, 1.0)],
    cabin=[(0.19, None), (0.25, None), (0.31, 1.95), (0.40, 1.98), (0.975, 1.98), (0.99, 1.95), (0.998, None)],
    pillars=[(0.37, 1.0)], doors=[(0.21, 0.37), (0.40, 0.60)], slide=(1,),
    bonnet=(0.02, 0.19), tailgate=(0.985, 0.998), tumble=0.05, roof_round=0.06,
    wheels="steel", paint=(0.86, 0.86, 0.84), seats_rear=False,
)
PICKUP = dict(
    C.HATCH, L=5.30, W=1.85, H=1.82, wb=3.10, fo=0.90, sill=0.42, track_in=0.12,
    deck=[(0.0, 0.78), (0.02, 0.86), (0.08, 0.98), (0.22, 1.08), (0.24, 1.12), (0.60, 1.14), (0.62, 1.12), (0.99, 1.12), (1.0, 1.04)],
    cabin=[(0.24, None), (0.30, None), (0.36, 1.80), (0.50, 1.82), (0.585, 1.79), (0.60, None)],
    pillars=[(0.43, 0.45)], doors=[(0.30, 0.44), (0.44, 0.585)],
    bonnet=(0.02, 0.24), tailgate=NONE, bed=(0.60, 1.0), tumble=0.10, roof_round=0.06,
    wheels="alloy", paint=(0.42, 0.44, 0.40), seats_rear=True,
)
AMBULANCE = dict(
    VAN, H=2.65, paint=(0.93, 0.93, 0.91),
    cabin=[(0.19, None), (0.25, None), (0.31, 1.95), (0.355, 1.97), (0.37, 2.62), (0.985, 2.62), (0.998, None)],
    pillars=[(0.355, 1.0)], bar=True, bar_f=0.39,
    livery="AMBULANCE", band_col=(0.72, 0.08, 0.07), chequer=True, band_y=(0.04, 0.28),
    word_col=(0.72, 0.08, 0.07), word_y=0.62, word_h=0.20, word_dz=0.55,
)

ELEMENTS = {
    "van": C._element(VAN),
    "pickup": C._element(PICKUP),
    "ambulance": C._element(AMBULANCE),
}
