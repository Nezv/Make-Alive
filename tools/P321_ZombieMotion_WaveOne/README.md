# P321 · Zombie motion

Wave One is the slow walker. Its source is the WaveFour Play rig with the diagnostic action removed. The authored clips are in place. The Mass steering system handles travel. The movement component supplies speed for nearby characters and the medium representation uses position differences. New ambient walkers enter standing, seated or lying. Rise flags live on Mass entities and are consumed on the first promotion. Knockdowns also use GettingUp.

Run the following from the Make Alive checkout. The Blender tools require Python, NumPy, Pillow and SciPy. The animation authoring scene and FBXs use centimetres and 30 fps.

```powershell
$d = 'tools/P321_ZombieMotion_WaveOne'
$b = & tools/blender.ps1
python tools/night/turn.py -- $b -b --factory-startup --python-exit-code 1 --python "$d/motion.py"
python tools/night/turn.py -- $b -b --factory-startup --python-exit-code 1 --python "$d/check.py"
python tools/night/turn.py -- $b -b --factory-startup --python-exit-code 1 --python "$d/audit.py"
python "$d/preview.py"
python tools/night/turn.py --ue --no-watch -- powershell.exe -NoProfile -File tools/unreal.ps1 -Compile
python tools/night/turn.py --ue --no-watch -- powershell.exe -NoProfile -File "$d/import.ps1"
python tools/verify.py --city-seed 7 --group-seed 19 --views "$d/views.json"
python tools/publish.py P321
```

Unreal packages live in /Game/Authored/Characters/SlowWalker. Use the normal RuntimeCity game mode. The terrain-only mode deliberately excludes actors. The optional walkers flag in a verification view treats cam as a camera offset in metres, uses a real active subject and leaves all gameplay transforms alone.

LODs (P324): `import_ue.py` ends by running `lods_ue.py`, which makes LOD1-3 with Unreal's skeletal reduction from `LOD_SlowWalker` (29,590 / 14,792 / 7,396 / 2,958 triangles; screen sizes 0.30, 0.15, 0.07). Medium actors are forced to LOD3. On its own: `python tools/unreal/live.py run tools/P321_ZombieMotion_WaveOne/lods_ue.py`.
