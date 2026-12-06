"""Start the night wave on the main account: python tools/night/launch.py [--at 22:00]"""
import argparse
import datetime
import pathlib
import subprocess
import sys
import time

WORKER = pathlib.Path.home() / "Desktop/GitHub/Workstation/worker.py"
JOBS = [
    ("S089", "Lighting", "Lighting in Unreal: sun and sky for noon, sunrise and night with one switch between day and night, working street lamps, lit windows, interiors that are dark but readable, exposure."),
    ("S090", "Sound reverberation", "Sound reverberation in Unreal: shots, steps and voices that change between the open street, between buildings, rooms, stairwells and roofs, with muffling through walls. Deliver rendered .wav comparisons and a plot of each space's tail."),
    ("S091", "Scopes", "Scopes in Unreal: a real picture-in-picture eyepiece for the T-5000 (6x) and Dragunov (4x), reticles, the black tube ring, slower mouse while scoped, and its cost in frame time."),
    ("S092", "Reflections and glass", "Reflections and glass in Unreal: see-through reflective windows, shop fronts, gun metal that reflects sky and lamps, scope and spectacle lenses."),
    ("S093", "Ground water", "Water on the ground in Unreal: wet road and pavement, puddles that fill and dry in the hollows, ripples, gutter water, reflections in them, dry under cover."),
    ("S094", "Rain", "Rain in Unreal: falling rain, splashes, drips off edges, no rain under roofs or indoors, lightning flashes with their light, and a wetness value other effects can read."),
    ("S095", "Working guns", "Fully working guns in Unreal: the nine guns of assets/guns/ taken in hand and switched, firing by each gun's mode and rate, recoil, aiming, reload with the magazine and action moving, ammo count, impacts, casings, and a muzzle flash that lights the surroundings."),
    ("S096", "Gun sounds", "Gun sounds: for each of the nine guns the shot, dry click, reload and handling sounds, plus casings and impacts, as .wav files and an Unreal plugin that plays them on the gun events."),
    ("S076", "Compact guns", "Wave two of the p19 pistol and the p90."),
    ("S077", "Assault rifles", "Wave two of the ak47, type95 and asval."),
    ("S078", "Shotguns", "Wave two of the usas12 and spas12, plus their shells as a piece."),
    ("S079", "Sniper rifles", "Wave two of the t5000 and dragunov, scopes as separate pieces with a clear lens."),
    ("S080", "Melee weapons", "Five melee weapons for quiet fighting: kitchen knife, machete, baseball bat, fire axe, crowbar. Origin at the grip, a named anchor for the hand and one along the striking edge. At most 5,000 triangles each."),
    ("S081", "Silencers and ammo", "Silencers for the guns that take one (muzzle anchors from guns.json), a pistol laser as in the reference, and ammo as loot props: loose rounds, boxes and magazines for every calibre of the nine guns, at most 1,500 triangles a prop."),
]

p = argparse.ArgumentParser()
p.add_argument("--at", help="HH:MM to wait for")
a = p.parse_args()
if a.at:
    h, m = map(int, a.at.split(":"))
    when = datetime.datetime.now().replace(hour=h, minute=m, second=20, microsecond=0)
    print(f"waiting until {when:%H:%M}", flush=True)
    while datetime.datetime.now() < when:
        time.sleep(15)
failed = 0
for item, title, task in JOBS:
    prompt = f"Read tools/night/BRIEF.md and follow it. Your item is {item}. {task}"
    failed += bool(subprocess.call([sys.executable, str(WORKER), "--account", "main", "start", "--item", item,
                                    "--title", title, "--parallel", "--prompt", prompt]))
print(f"started {len(JOBS) - failed} of {len(JOBS)}")
