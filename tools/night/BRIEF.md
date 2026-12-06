# Night wave: effects and working guns (S089 to S096) and gun models (S076 to S081)

Nez · chat 2026-12-05: "Lightining, sound reverberation, scopes, reflections, water in the ground, rain, glasses, guns. No zombies." Fourteen workers run at once on this PC, in this one folder.
Nez · chat 2026-12-05: "ensure they work alone, without waiting on Orchestrator".
The goal, Nez · chat 2026-12-05: "The idea is to then have fully working guns, and a way to switch the map to nighttime, with lamposts working, shooting muzzle light working, sounds. so on"

## The contract: every worker works alone
1. Write only in your own item's folders and commit only those files.
2. Never wait for a reply or a "continue". Where you would ask, pick an option and note it in your report.
3. Every Blender and Unreal run takes a turn through `tools\night\turn.py`. If memory or anything else kills a run, take a turn again and retry, smaller if it keeps dying.
4. Commit after each finished piece.
5. Keep `library/gated/S###/REPORT.md` current and commit it with your pictures: done, not done, choices made, and how to resume. Nobody collects your chat; this file is the report.
6. Nobody edits the plan during the run. One chat updates it from the reports afterwards.
7. Other workers' files, processes and uncommitted changes are not yours: leave them alone.

## Everyone
- Never open a window. No Godot. Gun models use Blender only (`& tools\blender.ps1`, always `-b`); S089 to S096 use Unreal as below.
- 24 GB of RAM is shared by all: run every Blender through `python tools\night\turn.py -- <blender> <args>` (three at a time). Renders 960 px wide at most.
- Your files: `tools/night/S###/` (scripts, committed), `models/night/S###/` (output, not in git), `library/gated/S###/` (one picture sheet, one turntable GIF, REPORT.md). Do not edit PROGRESS.md, VERIFY.md, FIXES.md, CLAUDE.md or another item's folder. Commit with explicit paths; on a git lock wait and retry. Commit after every finished piece: the usage limit can cut you off at any moment.
- Finish one piece well first. For each: render, compare with the reference, open the picture, name the three worst defects, fix, repeat. Use a `check.py` of your own for what numbers can prove.
- The window is meant to be used fully until 23:00: done early, take your weakest piece through another round. After 23:00 finish what is in hand, commit, report.
- Style: semirealistic, cartoonish, hard edges and flat planes (`library/reference/ref_body_male_clothed.jpeg`). Grey or a few flat colours by material slot, no textures. Nothing Brazilian or French by name.

## Effects and working guns (S089 to S096): Unreal 5.8
- Nez · chat 2026-12-05: "I want a fully compatible setup to UE so we'll not port workarounds, we'll start physics and textures from scratch." Use Unreal's own systems; Godot code is not ported (its numbers, in `game/`, may be read).
- **Never touch `unreal\`** or `.worktrees/game` (read only). Your code is a plugin of your own, kept in `tools/night/S###/Plugin/` (committed). Test it in a scratch project of your own, `models/night/S###/proj/` (not in git): a copy of `unreal\MakeAlive.uproject`, `Config`, `Source` (and `.worktrees/game/unreal/Content` if it is there), with your plugin copied into `Plugins/`.
- Compile and run only through the one Unreal turn: `python tools\night\turn.py --ue -- <exe> <args>`. Compile with `Engine\Build\BatchFiles\Build.bat ... -WaitMutex -NoUBA`; run `UnrealEditor-Cmd.exe` with `-unattended -nosplash -nopause`, pictures with `-RenderOffScreen` (see `tools\unreal.ps1` and `tools\unreal\render.py`). Never `-Play`, `-Package`, `UnrealEditor.exe`, or UBA.
- The turn is shared by eight: keep each run short, write code while others hold it, and commit code even before it has compiled (say so in your report).
- The disk has about 25 GB free: check before a build, stop building below 8 GB, delete your scratch `Intermediate` folder when done.
- The plugins will be joined into one game later. Gun events (shot, dry click, reload, impact, casing, each with its gun id and transform) belong to S095 and are what S090, S091 and S096 hook onto: write them down in your `INTEGRATE.md`, and don't depend on another plugin to compile. Gun ids are those of `assets/guns/guns.json`.
- Sounds: CC0 or public domain only (CC-BY with credit), no site that needs an account or key; synthesising is fine. Record each source in your report.
- The target is 60 FPS on an RTX 3050 laptop: say what your part costs.
- Deliver: the plugin, `INTEGRATE.md` beside it, pictures or a GIF (sounds: .wav files and plots) in `library/gated/S###/`.

## Gun models (S076 to S081)
- The nine: p19, p90, type95, ak47, asval, usas12, spas12, t5000, dragunov. No others.
- Wave two of the weapon models: start from `tools/guns/` (kit.py, models.py) and `assets/guns/guns.json`, copy what you change into your folder, never overwrite the shipped files.
- Quality reference: `library/reference/ref_quality_weapon_model_1.png`.
- Same silhouettes, real proportions in metres, the same origin, axes, anchor names and the split into body, magazine and action as today's `assets/guns/*.glb`. At most 15,000 triangles a gun, with a lighter copy of 4,000.
- Export one `.glb` a piece; the sheet shows old beside new.
