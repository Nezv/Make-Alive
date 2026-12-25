# Hair lab (P374, part A)

A small Unreal 5.9 project with the game's two heads, a sun, a sky and a camera. It makes groom assets out of thread B's files, takes pictures and
times the card. It never opens the game's project. Everything it makes is in `work\gated\P374` (not in git).

| File | What |
|---|---|
| `project\` | The lab's own files: settings (the game's renderer settings) and one C++ class that plays a plan. Copied to `work\gated\P374\HairLab` with the game's heads |
| `ue.py` | Runs the lab headless in the one Unreal slot: `build`, `editor <script>`, `play <plan>`, or several in one turn with `chain "..." "..."` |
| `heads.sh` | Once: the heads and bodies as .blend for thread B, the stock grooms' numbers, the stock styles bound to our heads |
| `groom_abc.py` | A style's .npz into Alembic. With two numbers more (strands, points) the light version of it, wider so that it covers as much |
| `ue_groom.py` + `lods.json` | An Alembic file into the finished groom asset and its binding, with the profile's settings: `raw`, `play`, `crowd` |
| `cards.py` | Cards baked from the same groom. Works, not used: strands hold at every distance and cards look like cards |
| `plans.py` | Writes the plans: heads, cameras, settings, how many frames to time |
| `times.py` | The timings by pass, all put on one card clock (the laptop's quiet mode halves it at random), against the same shot without hair |
| `sheet.py` | Pictures side by side |

A style from file to asset (all the styles in one go are fine):

```
python tools/P374_Hair_WaveOne/lab/groom_abc.py work/gated/P374/styles/F_loose.npz work/gated/P374/abc/F_loose.abc
python tools/P374_Hair_WaveOne/lab/groom_abc.py work/gated/P374/styles/F_loose.npz work/gated/P374/abc/play/F_loose.abc 20000 12
python tools/P374_Hair_WaveOne/lab/ue.py editor tools/P374_Hair_WaveOne/lab/ue_groom.py STYLES=F_loose PROFILE=play "SRC=<full path>/abc/play" DEST=/Game/Play
```

`ue_groom.py` runs the same in the game's own editor: it needs only `STYLES`, `PROFILE`, `SRC`, `DEST` and the game's face meshes.

A plan is a JSON file: `heads` (face mesh, groom, binding, materials, place, tone, `set`), `shots` (name, set, count, camera, console settings, frames to
settle, frames to time, picture or not), `res`, `sun` (pitch, yaw, lux), `sky`, `lamp` (candela). The class says the rest: `HairLabMode.cpp`.
