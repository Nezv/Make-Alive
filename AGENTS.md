# Shared rules for every project

This part is identical, byte for byte, at the top of every project's `AGENTS.md`, the single source of its instructions; `CLAUDE.md` and `GEMINI.md` only point to it (`Instructions unified under AGENTS.md.` and `@AGENTS.md`). Never edit it in one project: edit `Workstation\work\agent-docs\preamble.lf` and run `python -I Workstation\work\agent-docs\sync.py` (`--check` only compares). The project's own instructions and memories start at the second `#` heading.

## Accounts and sessions

1. `claude auth status` says which account a session runs on: Main = the address ending in `.x`, Sub = the one ending in `.y` (before the @). Never write the addresses in a project file: some of the repos are public.
2. Before starting Ember or a `claude` process from a shell, clear the session's own variables so the new one does not inherit its account:
`Get-ChildItem env: | Where-Object Name -match '^(CLAUDE|ANTHROPIC)|^TRACEPARENT$' | ForEach-Object { [Environment]::SetEnvironmentVariable($_.Name, $null) }`

## Working in a shared folder

1. We shall keep only one tree. Multiple trees fill up the disk and get hard to merge later.
2. Attempt to wrap up when close to the usage limit.
3. Unless the user asks to fill up the weekly, do not start complex threads at 85% hourly limit.

## Done means

1. Check the work in the real thing the person will use (the running app, the game, the page), not only in a test or a render.
2. Could not check it (slot busy, not allowed, no access)? Say what was not checked and why. Never report it done.

## Orchestration workflow

1. Delegate the prompts:
2. Set a watcher with an expected timer and tell the workers to wake you up when finished.
3. Review and report according to the standard:

## Implementation by Waves W1, W2

1. Current wave: finish a shippable method to unlock other threads.
2. Next wave: implement better and more complex methods.

## Contract rules for deploying tasks

1. Agents share the folder, so claim your files before editing, in `<project>\CONTRACTS.md` (the project's own folder)
- Read it. Add one line: `- <item id> · <who you are> · <files or folders> · <what you are changing>`.
2. Need another file being used then wait.
3. Delete your line once your work is in `main`.

## Reports

<!-- REPORTS: reserved. Another worker delivers this section; replace this whole block, comment included, in preamble.lf and run sync.py. -->

# Make Alive: special instructions and memories

## Make Alive's lines of the shared Orchestration, Waves and Contract sections

These lines were part of those sections (now in the shared rules above) and are Make Alive's own.

Orchestration workflow, step 1 (Delegate the prompts):
An Orchestrator in Workstation starts them with `start_threads` and is told when each one ends (no watcher, step 2). From a terminal:
`cmd /c "claude -p --permission-mode auto --model sonnet --effort high --autocompact 400k < docs\prompts\<brief>.md > work\gated\<item>\<name>_out.txt 2>&1"`

Orchestration workflow, step 2 (Set a watcher):
`python tools\watchdog.py`

Orchestration workflow, step 3 (Review and report according to the standard):
The person reads this project in `reports\`, shown by Ember: one file per **division** (`D01` Zombies & Enemy Groups, `D02` City & Points of Interest, `D03` Survivors & Wardrobe, `D04` Buildings & Looting, `D05` Sound & Visual Effects, `D06` Quality & Performance, `D07` Weapons & Combat, `D08` Play & Controls), a **section** (`## S01 · Zombie Models`) per theme (Nez, 12-23). No other report files, no HTML page, no new division without Nez.
- When work lands: tick `PROGRESS.md`, rewrite the section it changes, commit both. Several agents may work on one section (faces, clothes, wounds are all `D01 S01`); animations are `S02`. A new theme takes the next free `S##`.
- A section says how things are now, short: the line `> 2026-12-23 · #<thread number>` under its heading, one to three sentences, then its pictures (`![what it shows](pictures/<name>.jpg)`, JPEG, at most 1400 px wide, in `reports\pictures\`), then `### Details` (tables, numbers) and `### Open` (what is left). No history, evidence or run folders.
- Chats are named in plain words, without `P###`; what they work on is their section (`section` when a worker is proposed or started). `P###` stays inside the plan and the tools' folders.

Implementation by Waves W1, W2, after step 2:
- i.e.: build the character first, design hair and clothes later.

Contract rules for deploying tasks, under rule 1:
- Item ids are `P###` only (the plan `docs\prompts\WEEKLY_200_MASTER_PLAN.md`); a new item takes the next free P and gets a plan entry. Old `S###`/`W###`/`E###`/`HS##`/`B###` ids resolve through `tools\id_aliases.json`.

Contract rules for deploying tasks, rule 4:
4. Before spawning, count what the window can pay for: `python tools\watchdog.py --can-spawn <main|sub> <n> --effort <high|medium>` (exit 0 = fits). It takes the average cost of recent finished threads (a high-effort thread is ~$2.6, ~16 points of a 5h window) and keeps half a task in reserve for each running thread. Never spawn more threads than it allows, even under 85% (Working in a shared folder, above).

## Sampling task for orchestrators

1. Sample both accounts once a day (`python tools\watchdog.py`, or `ember_ctl.py usage`).
2. Note where each account starts the day (hourly = 5h window, weekly, resets in).
3. Run the day's tasks.
4. Sample again before finishing.
5. Save both samples into the reading list below, then update the rates.

Reading list (Date Hour | Account | Hourly | Weekly | Resets in):

* 12-11 22:13 | Main | 0% | 56% | weekly 24.8 h
* 12-11 22:13 | Sub | 0% | 46% | weekly 106 h
* 12-11 23:31 | Main | 36% | 59% | weekly 23.5 h
* 12-11 23:31 | Sub | 29% | 48% | weekly 104.5 h
* 12-12 15:32 | Main | 81% | 83% | weekly 7.5 h
* 12-12 15:32 | Sub | 51% | 57% | weekly 88.5 h
* 12-13 00:09 | Main | 0% | 0% | weekly 0.0 h (just reset)
* 12-13 00:09 | Sub | 0% | 67% | weekly 79.8 h

Rates (measured 12-12 from 73 samples, 12-11 22:24 to 12-12 15:32, Sonnet workers; both accounts agree):

1. Main: one full 5h window = ~7.1% weekly (1% weekly = ~14% hourly; 295 hourly points cost 21 weekly)
2. Sub: one full 5h window = ~7.8% weekly (1% weekly = ~13% hourly; 102 hourly points cost 8 weekly)

## Where things live

`library\` holds two folders only: `outputs\` (filled by `tools\publish.py`, never by hand) and `references\` (Nez's)
Tools write to `work\gated\<item>\` or `assets\`
agent briefs and the plan are in `docs\prompts\`
A feature's scripts are in `tools\<tag>_<thread>_<wave>\`
Scripts every feature uses stay in `tools\` and `tools\unreal\`
`tools\id_aliases.json` still resolves old ids.

## Unreal rules for agents.

1. Work with Unreal through the chat's own tools (`tools\mcp\README.md`; each waits for its turn, keeps its log and brings its pictures back):
   - Read or change an asset, a material, a Blueprint, a level: Epic's tools first (`list_toolsets`, `describe_toolsets`, `describe_tools`, `call_tool`). Many assets at once or an import: `editor` (Python).
   - What a player sees: `look`. Gaits, companions, save, loot, camera: `check`. C++: `compile`. Models: `blender`.
   - Before the first save: `save_to` with the paths of your task. Everything outside them is refused; `undo_save` brings a file back.
   - A program without these tools: `python tools\mcp\door.py <tool> '<json>'`, or the commands below.
2. It runs the game with `-game -RenderOffScreen -unattended`, a private profile and a separate log.
3. Use `--show` only when a visible window is requested.
4. Leave other sessions and queued jobs alone.
5. Stop in case of a GPU crash and inspect the log before retrying.
6. Always set an expectation timer to wake yourself up, it'll unlock the queue in case renders halt and don't come back.

## Done means in the game

1. C++ changed: `tools\unreal.ps1 -Compile` passes.
2. Anything the player sees or hears: import it into the game (`-Build`, `-Dice`, etc.) and check it there with `python tools\verify.py`. A Blender render or a passing Python test is not proof.
3. Then commit your own paths and push. No "DONE (uncommitted)": `main` holds only work that compiles.
4. Could not compile or see it in the game (slot busy, not allowed)? Report `NOT IN GAME` and why. Never report it done.
5. While a `-Package` runs: change nothing in `unreal\` and start no Unreal build.

## Commands made by agents

| Command | What |
|---|---|
| `tools\unreal.ps1 -Compile` | The C++ for the editor. Needed before `-Build`, `-Check`, `-Render` |
| `tools\city.ps1` | **The seeded city's own build** (P312): `models\library`, `/Game/CityLib`, `CityKit` (trees, cover, barricade materials, water, ground surfaces, photo ground textures and grass clumps), `Props`, `Vehicles`, `Survivors`, the two maps, the plugins' content, then an audit that every model is there. `-Only kit,maps` for some steps. Nothing in it needs the old street |
| `python tools\P242_City_WaveFour\preview.py --seeds 7` | **City previews:** the game's own generator (C++, compiled editor) makes the layout and draws it, into `work\gated\city_preview\` (`1-5` for several, `--json <city.json>` draws a file). There is no Python city or world generator any more |
| `tools\unreal.ps1 -Build` | The **old fixed street** only (to be deleted): regenerates `Content\Street`, its map and `Survivors` from `models\street`, adds the street's props, then does `-Survivors` and `-Night`. The seeded city's content is kept. With `-CleanAll` it first deletes everything in `unreal\Content` except `Authored` (then run `city.ps1`, `-Hero` and `-Dice`) |
| `tools\unreal.ps1 -Survivors` | Rigs the standard survivors onto Unreal's mannequin and imports them. Bodies and faces are in `assets\bodies\` |
| `tools\unreal.ps1 -Night` | The plugins' content, and the lighting rig into the Street map |
| `tools\unreal.ps1 -Check` | Walks every front door, stair and fire escape |
| `python tools\verify.py` | **Verification routine** (P307): New Game, roll group, roll map, four teleports; six pictures from the game into `work\gated\verify\<run>\`. `--manual`: choose the teleports yourself from the rolled layout. `--packaged`: the installed game |
| `python tools\verify.py --world` | **Terrain routine** (P315): no dice screen, survivors, zombies or buildings; six views of the ground. Buildings back: `--buildings`, or `[MAWorld] bBuildings=True` in `DefaultGame.ini`. To fly it yourself: `tools\play.ps1 -World` (`-Seed 7`, `-Buildings`) |
| `tools\unreal.ps1 -Render` | Pictures into `work\gated\S039\` |
| `tools\unreal.ps1 -Package` | **What Nez plays:** `%LOCALAPPDATA%\Programs\MakeAlive` and the Desktop shortcut, checked first. Run after every change Nez should see. If the game is running, the new build stays in `MakeAlive.next` |
| `tools\unreal.ps1 -Hero` | The MetaHuman woman (S099). Needs Nez's Epic sign-in: `tools\P256_SurvivorBodies_WaveThree\characters\NOTES.md` |
| `tools\unreal.ps1 -Dice` | The new-game screen's content (S104): her clothes, hairstyles and dirt. After `-Hero` |
| `tools\dlss.ps1` | NVIDIA's DLSS plugins from the zip in Downloads into `unreal\Plugins\NVIDIA` (0.4 GB, not in git; S116), as source that `-Compile` builds. Once per PC and engine, before `-Compile`; without them the game builds with no DLSS lines |
| `python tools\P375_Port_WaveOne\optional_content.py --from <engine or kept folder> --copy` | The part of MetaHuman's optional content the game needs (hair, beards, brows: 1.1 GB, Epic's, not in git) into the engine. Once per PC and engine: without it the survivors are bald and the cook fails |
| `tools\buildings.ps1 -Street` | The street's buildings into `models\street\` (cached; `-Only <id>`, `-Fresh`, `-Check`) |
| `tools\guns.ps1` | The nine guns into `assets\guns\` (`-Only p19,ak47`, `-Sheet`) |
| `tools\standard_body.ps1` | The standard male body into `models\standard_body\` |
| `tools\props.ps1` | The room's furniture into `assets\props\` (`-Sheet`, `-Batch 1`; checks: `python tools\P168_Props_WaveThree\props\check.py`) |
| `python tools\P245_Lighting_WaveThree\lighting\run.py [in3\|out]` | The lighting comparisons (SPECS 6.22), 3x2 each (`sharp`: walked, FPS measured in a test copy of the game), into `work\gated\lighting\`. Nez's picks go into `[MALighting.Chosen]` of `unreal\Config\DefaultGame.ini` |
| `python tools\quick_check.py` | The building generator's plain-Python checks, about 10 s (`--full`: minutes) |
| `python tools\unreal\live.py run <script.py> [NAME=value]` | **The editor kept open, headless** (`-RenderOffScreen -unattended`: no window, the GPU still draws, so SceneCapture pictures and Simulate work): runs an editor script in it, opening it first if needed. `--show` for a window only when Nez asks to watch. `stop`, `status` |
| `python tools\night\turn.py --ue -- <exe> <args>` | Waits for the one Unreal slot (without `--ue`: one of three Blender slots) |
| `python tools\glb_info.py <glb...>` | Node, mesh and triangle counts |
| `python tools\publish.py` | **Run after any tool that made something:** links it from `work\gated` and `assets` into `library\outputs\<tag>_<thread>\<wave>\` (which folder is whose: `tools\threads.json`; a new item folder must be added there). `--check` only reports |

```powershell
& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
```

1. Unreal: `python tools\exe_paths.py unreal` (`$env:UNREAL`, else the version named in `unreal\MakeAlive.uproject`, wherever Epic's launcher put it). No tool names a version or a path of its own
2. Blender: `tools\blender.ps1`
3. Python: `tools\exe_paths.py`

## Unreal traps

- Street data is metres, Y up. Unreal is `(x, z, y) * 100`, and yaw is `-rot_y`.
- Nanite stays off on the buildings: the facades came out mangled.
- Drawn building meshes have no collision; each has an unseen `<id>_col` mesh. `prep.py` makes those two-sided, because the stair ramps are wound inwards.
- Fire escapes have no collision: the player follows an `AClimbRoute`.
- Always build with `-NoUBA`: UBA opens a port to the network.
- A commandlet has no mesh editor subsystems: set the asset's properties.
- A plugin's content mounts only if its `Content` folder exists at start.
- Both shader models are packaged (SPECS 6.28). The game starts with Lumen and virtual shadows off (the SM5 look, the `r.Shadow.CSM*` shadows); the options page's Lighting turns them on, at half the street's frame rate. Meshes in the virtual shadows' coarse pages stay off: on, they hang the GPU.
- The engine is 5.9 since 12-25. What its asset files save does not open in 5.8 any more; the last state for 5.8 is the git tag `last-ue5.8`.
- Mutable's merged mesh has no post-process animation of its own since 5.9: `UMutableWardrobeComponent::Build` puts the body's on the component. Without it MetaHuman's shoulders fold in and skin comes through the shirt.
- The cook sometimes dies in Mutable's task queue (`!HasWork()`, Pipe.h): `-Package` cooks a second time by itself. Clothes objects for tests go into `Authored\Characters\Mutable\Tests`, which is never cooked.
- `FString::Printf` and `UE_LOG` check their number formats when they compile: `%d` wants `RoundToInt32`, not `RoundToInt` of a double.
- A game window is only the screen's real pixels with `bAllowHighDPIInGameMode`. The `PICTURES` line of `shots.py` says what was drawn.
