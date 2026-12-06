"""The picture list for the plugin's shot runner: writes models/night/S092/shots_<set>.json.

    python tools/night/S092/shots.py            then: python tools/night/S092/scratch.py shots <that file>
Positions are Unreal's (cm, Z up): the street's x stays x, its z (it runs to -z) is y.
"""
import json
from pathlib import Path

WORK = Path(__file__).resolve().parents[3] / "models/night/S092"
OUT = WORK / "shots"
OUT.mkdir(parents=True, exist_ok=True)

LAMPS = [{"at": [x, y, 360], "candela": 55, "radius": 1600} for x, y in
         ((-520, -500), (520, -1300), (-520, -2200), (520, -2900), (-520, -5200), (520, -5900))]
BULBS = [{"mesh": "/Engine/BasicShapes/Sphere.Sphere", "at": l["at"], "scale": [0.22, 0.22, 0.22],
          "material": "/NightGlass/Materials/M_NG_Bulb.M_NG_Bulb"} for l in LAMPS]
# two warm lamps beside whatever is held up to the camera, and one cool
HAND = [{"at": [-40, -540, 215], "candela": 6, "radius": 300, "size": 6},
        {"at": [60, -690, 190], "candela": 3, "radius": 300, "size": 6, "color": [0.5, 0.65, 1.0]}]


def shot(name, eye, look, fov=75, **more):
    return dict(name=name, eye=eye, look=look, fov=fov, **more)


def pair(name, eye, look, fov=75, **more):
    return [shot(f"{name}_before", eye, look, fov, plain=True, **more), shot(f"{name}_after", eye, look, fov, **more)]


def gun(stem, yaw=0, at=(0, -600, 150), **more):
    return dict(mesh=f"/Game/NGTest/SM_{stem}.SM_{stem}", at=list(at), rot=[0, yaw, 0], **more)


street = []
street += pair("shopfront", [250, 150, 170], [1050, -900, 190])
street += pair("shop_close", [380, -5000, 165], [900, -5430, 160], 70)
street += pair("windows_up", [-250, -900, 170], [700, -2600, 560], 70)
street += pair("from_inside", [1210, -1520, 205], [0, -1250, 190], 80)
street += pair("night_shops", [-150, 100, 170], [700, -1500, 220], night=True, lamps=LAMPS, props=BULBS)

# guns held up to the camera: profile (yaw 90), three metres off, in the road
EYE_G, LOOK_G = [0, -300, 150], [0, -600, 150]
guns = []
for stem in ("ak47", "dragunov", "p90", "t5000"):
    guns += pair(f"gun_{stem}", EYE_G, LOOK_G, 28, props=[gun(stem, 90)])
guns += pair("spectacles", [0, -400, 150], [0, -600, 150], 22, props=[gun("spectacles", 0)])
for stem in ("ak47", "p19", "dragunov"):
    guns.append(shot(f"night_{stem}", EYE_G, LOOK_G, 28, night=True, lamps=HAND, props=[gun(stem, 60)]))

WALK = shot("walk", [420, -4500, 170], [900, -5100, 175], 70, eye2=[420, -5500, 170], look2=[900, -5600, 175], frames=30)


def write(name, shots):
    path = WORK / f"shots_{name}.json"
    path.write_text(json.dumps({"out": OUT.as_posix(), "shots": shots}, indent=1))
    print(path)


write("street", street)
write("guns", guns)
write("walk", [WALK, dict(WALK, name="walknight", night=True, lamps=LAMPS, props=BULBS)])
