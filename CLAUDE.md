# Agents run as `claude` CLI tasks, on bruno.stuhler.y@gmail.com. Read this first.

Nez · chat 2026-12-09: "it will be just claude and it will trigger bruno.stuhler.y@gmail.com" (four pose agents spawned from the
desktop chat took its account to the 5-hour limit).

- **Never** start workers with the `Agent` tool, the `Workflow` tool or any subagent from the desktop chat: they spend the chat's
  account.
- **Only the jobs Nez names go to the `claude` command line** (Nez · chat 2026-12-10: "You only delegate to sub via CLI what I
  say."), one task per job. The chat does everything else itself, long iterations too.
- **First drop what the desktop app puts in the shell** (`CLAUDE*`, `ANTHROPIC*`, `TRACEPARENT`), or `claude` signs in as the app.
  In PowerShell, in the same call as the launch:
  `Get-ChildItem env: | Where-Object Name -match '^(CLAUDE|ANTHROPIC)|^TRACEPARENT$' | ForEach-Object { [Environment]::SetEnvironmentVariable($_.Name, $null) }`
  Then `claude auth status` must show bruno.stuhler.y@gmail.com; if it does not, start nothing and tell Nez.
- How: write the brief to a file in `library\prompts\` (it says what to read, what to touch, what done looks like, and that the
  task obeys every rule below), then run it in the background from the main folder:
  `cmd /c "claude -p --permission-mode auto --model sonnet --effort high --autocompact 150k < library\prompts\<brief>.md > library\gated\<item>\<name>_out.txt 2>&1"`
  Always name the model, the effort and the auto compact size (Nez · chat 2026-12-10: "Apply auto compact, model and effort."):
  never Opus; and before auto compact was set, one task grew to 366k tokens a call.
  Read the output file when it ends; its work is saved in the files it changed, so a task cut off by a limit is relaunched with
  the same brief plus "continue from the files as they are".
- Under 5 tasks at once, one per independent piece of work, never two on the same files (claims in `CONTRACTS.md`). A task
  commits nothing unless its brief says so; the Master reviews and commits.

@SPECS.md

# Make Alive

A zombie game in Unreal 5.8, grey models first. Single-player now; LAN co-op is intended. One C++ core, built
multiplayer-first and ready for a listen server (every survivor is an `ASurvivorCharacter` with Gameplay Ability System
attributes, and switching survivors is `Possess()`), paired with `/Game/Authored/` for what is made by hand in the editor:
`UPrimaryDataAsset`s, and later Blueprints, UMG and other assets, in git through Git LFS. No Blueprints so far.
The Godot version is gone: do not bring any of it back. Nez's decisions are in `SPECS.md`.

## Commands

| Command | What |
|---|---|
| `tools\unreal.ps1 -Compile` | The C++ for the editor. Needed before `-Build`, `-Check`, `-Render` |
| `tools\unreal.ps1 -Build` | Regenerates only the disposable folders of `unreal\Content` (`Street`, `Maps`, `Survivors`, `Props`) from `models\street`, then does `-Survivors` and `-Night`. Keeps `Authored` (Git LFS), `Characters` and `Dice`. With `-CleanAll` it first deletes everything in `unreal\Content` except `Authored` (then run `-Hero` and `-Dice` again) |
| `tools\unreal.ps1 -Survivors` | Rigs the standard survivors onto Unreal's mannequin and imports them. Bodies and faces are in `assets\bodies\` |
| `tools\unreal.ps1 -Night` | The plugins' content, and the lighting rig into the Street map |
| `tools\unreal.ps1 -Check` | Walks every front door, stair and fire escape |
| `tools\unreal.ps1 -Render` | Pictures into `library\gated\S039\` |
| `tools\unreal.ps1 -Package` | **What Nez plays:** `%LOCALAPPDATA%\Programs\MakeAlive` and the Desktop shortcut, checked first. Run after every change Nez should see. If the game is running, the new build stays in `MakeAlive.next` |
| `tools\unreal.ps1 -Hero` | The MetaHuman woman (S099). Needs Nez's Epic sign-in: `tools\unreal\characters\NOTES.md` |
| `tools\unreal.ps1 -Dice` | The new-game screen's content (S104): her clothes, hairstyles and dirt. After `-Hero` |
| `tools\dlss.ps1` | NVIDIA's DLSS plugins from the zip in Downloads into `unreal\Plugins\NVIDIA` (3.3 GB, not in git; S116). Once per PC, before `-Compile`; without them the game builds with no DLSS lines |
| `tools\buildings.ps1 -Street` | The street's buildings into `models\street\` (cached; `-Only <id>`, `-Fresh`, `-Check`) |
| `tools\guns.ps1` | The nine guns into `assets\guns\` (`-Only p19,ak47`, `-Sheet`) |
| `tools\standard_body.ps1` | The standard male body into `models\standard_body\` |
| `tools\props.ps1` | The room's furniture into `assets\props\` (`-Sheet`, `-Batch 1`; checks: `python tools\props\check.py`) |
| `python tools\unreal\lighting\run.py [in3\|out]` | The lighting comparisons (SPECS 6.22), 3x2 each (`sharp`: walked, FPS measured in a test copy of the game), into `library\gated\lighting\`. Nez's picks go into `[MALighting.Chosen]` of `unreal\Config\DefaultGame.ini` |
| `python tools\quick_check.py` | The building generator's plain-Python checks, about 10 s (`--full`: minutes) |
| `python tools\unreal\live.py run <script.py> [NAME=value]` | **The editor kept open:** runs an editor script in it, opening it first if needed. `stop`, `status` |
| `python tools\night\turn.py --ue -- <exe> <args>` | Waits for the one Unreal slot (without `--ue`: one of three Blender slots) |
| `python tools\glb_info.py <glb...>` | Node, mesh and triangle counts |

Nez presses these; agents never run them: `tools\unreal.ps1 -Play`, `-HeroSignIn`, and the play button:

```powershell
& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
```

Unreal is `$env:UNREAL` or `C:\Program Files\Epic Games\UE_5.8`. Blender comes from `tools\blender.ps1`
(Python: `tools\exe_paths.py`).

## Where things are

| Where | What |
|---|---|
| `unreal\Source\MakeAlive` | **Survivors:** `MASurvivorCharacter` (`ASurvivorCharacter`, the one survivor pawn, a player's or the AI's: GAS, third-person camera, climbing, looting), `MASurvivorAttributes` (`UMASurvivorAttributeSet`), `MAInventoryComponent` (replicated inventory), `MASurvivorPlayerController` (the TAB community switcher, owns the HUD), `MASurvivorHud` (health, stamina, inventory, search prompt), `MASurvivorAIController` (holds the survivors nobody is playing), `MAGameState` (the replicated community and the shared wardrobe), `Survivor` (the standard bodies; the walkers on the pavements) |
| | **New game and clothes:** `Dice` (the new-game screen's three, S104), `Cards` (survivor cards, there and in the TAB menu), `Fabric` (wave 2's fabrics and dyes, S118), `ClothCompare` (S118's cloth test) |
| | **World and game:** `Modes` (`AMenuMode`, `AStreetMode`: the shipping modes only), `Loot` (replicated `ALootContainer`, found by a spatial overlap), `ClimbRoute` (fire escapes), `Options` (`UMAOptionsSubsystem`: the options page on Esc and the FPS counter), `Speed` (the 60 FPS settings, `MA.Fast`, S114), and `NightJoin`, `WeatherJoin`, `ScopeJoin`, which connect the plugins |
| `unreal\Source\MakeAlive\Data` | The `UPrimaryDataAsset` classes: `UMASurvivorPresetData` (in `MASurvivorData`), `UMAWeaponData`, `UMAFabricData`, `UMALootTableData` |
| `unreal\Plugins` | `MALighting`, `NightGuns`, `GunSounds`, `MakeAliveScope`, `NightRain`, `GroundWater`, `NightGlass`, `StreetAcoustics` (not joined to the game), `MakeAliveAutomation` |
| `unreal\Plugins\MakeAliveAutomation` | The runs started from the command line, kept out of the game's code: the route check (`-MakeAliveCheck=`), pictures (`-MakeAliveShots=`), the dice sheet (`-MADiceSheet=`), group shots (`-MAGroupShots=`) and the walk benchmark, where the player walks a route by itself and FPS is measured (`-MAWalk=`, `tools\unreal\walk.py`) |
| `unreal\Content\Authored` | Assets made by hand in the editor (DataAssets, materials, AnimBPs, UMG, PCG, Mutable), in git through Git LFS (`git lfs install` once per PC). `-Build` never deletes them, with or without `-CleanAll`. What a script creates does not go here (`README.md` inside) |
| `tools\unreal` | Street and survivor import (`prep.py`, `build_street.py`, `routes.py`, `survivors\`), MetaHumans and garments (`characters\`) |
| `tools\night\S0xx` | One folder per item. **Not scratch:** `-Night` runs content scripts from S089, S091-S096 |
| `tools\buildings` | The generator: `spec.py`, `openings.py`, `exterior.py`, `interior.py`, `collision.py`, assembled by `build.py` |
| `tools\standard_*`, `body_head`, `wardrobe` | The Blender bodies, faces and clothes (READMEs and `INTEGRATE.md` inside) |
| `assets\` | Everything the game is built from that no script remakes, in git: bodies and faces, guns, sounds (`sounds\CREDITS.md`), the scope material |
| `library\reference` | **Nez's only.** Agents read it and never add, move or change anything in it |
| `library\prompts` | Item briefs and prompts written for agents. A new one goes here |
| `library\gated\<item>` | Pictures, GIFs and reports for Nez |
| `models\`, `renders\`, `unreal\Content` (all but `Authored`) | Generated, not in git. Change the scripts, not the assets |
| `PROGRESS.md` | The checklist, in two tracks: **Track A: Core Game** and **Track B: R&D Lab** (research, kept apart from the game) |

## Unreal traps

- Street data is metres, Y up. Unreal is `(x, z, y) * 100`, and yaw is `-rot_y`.
- Nanite stays off on the buildings: the facades came out mangled.
- Drawn building meshes have no collision; each has an unseen `<id>_col` mesh. `prep.py` makes those two-sided,
  because the stair ramps are wound inwards.
- Fire escapes have no collision: the player follows an `AClimbRoute`.
- Always build with `-NoUBA`: UBA opens a port to the network.
- A commandlet has no mesh editor subsystems: set the asset's properties.
- A plugin's content mounts only if its `Content` folder exists at start.
- Both shader models are packaged (SPECS 6.28). The game starts with Lumen and virtual shadows off (the SM5 look, the
  `r.Shadow.CSM*` shadows); the options page's Lighting turns them on, at half the street's frame rate. Meshes in the
  virtual shadows' coarse pages stay off: on, they hang the GPU.
- A game window is only the screen's real pixels with `bAllowHighDPIInGameMode`. The `PICTURES` line of `shots.py`
  says what was drawn.

## Waves

Nez · chat 2026-12-05: "we ought to carry different implementation waves, for example I made a female face model, shipped
it, the other agents can use it, render and so on, but then Wave Two could happen, and ship a new model, better."

- The first version Nez passes is in use: build on it, and do not keep polishing it.
- A better version is a new PROGRESS item tagged `#wave2` (and so on), naming the earlier one, which stays ticked.
- Never overwrite a shipped wave: build beside it until Nez passes the new one.
- Every new item carries a wave tag, `#wave1` unless it improves something shipped.

## One tree: the main folder

Nez · chat 2026-12-09: "We shall keep only one tree, remember that. No multiple duplicates of main, in fact if main is
pushed it should be a single tree in my computer, that runs the game and gets developed, no project tree should exist
outside/Make Alive." This replaces 12-06's "the tree is where they work, main is where I execute".

1. **There is one copy of the project on this PC: `C:\Users\Nez\Desktop\GitHub\Make Alive`**, on `main`. Work, build, run
   the editor and package there. Never `git worktree add`, never a branch checked out beside it, never a copy of the
   project anywhere else. The scratch folders in `.worktrees\` are not trees: leave them be.
2. Edit in place, on `main`, and commit your own paths when the work is finished and tested; push `main`. Work that is
   not finished stays uncommitted (or in a stash of your own): `main`'s history only gets finished work. Nez plays the
   packaged game, not the source folder, so edits in progress do no harm.
3. Other agents work in the same folder: claim your files first (Contract, below).

**`main` is error-free.** Only finished work goes in. Before it does: `python tools\quick_check.py` and `-Compile`
pass. After it does: `-Package`; it walks the routes itself, without a window. Whether it plays well is Nez's to judge.

**`-Check` is rare** (Nez · chat 2026-12-08: "It should be something like very rare imo"). It takes about 7 minutes in a
window. Run it only before work goes into `main`, once, and only if that work changes what it walks: buildings, doors,
stairs, fire escapes, collision, the player's movement, or the renderer's settings. Not to try a fix: use a shorter run.

**Contract.** Agents share the folder, so claim your files before editing, in
`C:\Users\Nez\Desktop\GitHub\Make Alive\CONTRACTS.md` (not in git):

1. Read it. Add one line: `- <item id> · <who you are> · <files or folders> · <what you are changing>`.
2. If a file you need is already claimed, do not edit it yet. Agree with that agent who changes which part, in what
   order, and what each side may rely on (function names, file formats, asset paths). Write the agreement under both
   lines. No agreement, or no answer: leave the file alone, do your other work, and tell Nez.
3. Keep to your claim. Need another file? Claim it first.
4. Commit only your own changes (`git add <paths>`, never `-A`). In a shared file, never commit, revert or reformat
   the other agent's unfinished lines.
5. Delete your line once your work is in `main`.

One Unreal build at a time on the PC: use `tools\night\turn.py --ue`.

## Rules

- **Unreal runs in a window Nez can watch** (Nez · chat 2026-12-06: "Edit CLAUDE.md to launch these kind of windows
  so I can see it working."). Every editor run that executes a script, imports, builds content, checks or takes
  pictures starts `UnrealEditor.exe`, never `UnrealEditor-Cmd.exe`, and without `-RenderOffScreen`, `-nullrhi` or
  `-unattended`: its window shows the work as it happens. Still one at a time, through `turn.py --ue`. Pictures are
  taken from the scene, not from the screen, so a covered or minimised window does not spoil them. Only compiling
  and packaging have no editor window. A dialog that blocks a run is a bug: fix the script, don't hide the window.
- **Test windows are maximized and in front** (Nez · chat 2026-12-08: "Ensure you maximize the screen when testing and
  it actually shows up in the monitor."). `shots.py`, `-Check` and `live.py` do it with `tools\unreal\window.py`,
  whose `WINDOW` line says whether the monitor really shows it: read it, and say so if it did not.
- **The editor stays open** (Nez · chat 2026-12-07: "Do that, keep the editor open, change the routine so that is standard.").
  Pictures, light tries and other editor scripts run through `tools\unreal\live.py`, not by starting Unreal each time;
  leave it open when the work is done. A script run there never calls `quit_editor` and keeps what it built in
  `LIVE.state` (`tools\unreal\live_editor.py`; example: `characters\preview_ref.py`). It holds the one Unreal slot and
  gives way by itself to `turn.py --ue`, `unreal.ps1` and `shots.py`. A MetaHuman rebuild starts from a fresh one
  (`live.py stop` first).
- **Dynamic Flows are preferred, but run as CLI tasks** (the rule at the top of this file: `claude` tasks, not the `Workflow` tool or subagents of the desktop chat) (Nez · chat 2026-12-07: "From now on you'll be able to spawn agents instead of
  talking to tabs."). Work that splits into parts (several checks, pictures, files or reviews) runs as a dynamic flow
  (the `Workflow` tool) or as subagents, not as long-lived chat tabs the Master has to message. One flow per task, small
  (under 5 agents) unless Nez asks for more. The flow still obeys every rule here: one Unreal slot through `turn.py --ue`,
  claims in `CONTRACTS.md`, one folder, `main` error-free. Its result goes to Nez as a picture, a finished thing or a
  question only he can answer.
- **Wrap up when close to the usage limit** (Nez · chat 2026-12-07). When the 5-hour or weekly use is near its limit
  (check `get_usage`; about 85% of the 5 hours, or 95% of the week), start nothing new. Finish or stop cleanly what is
  running: no Unreal or Blender run left half-done, no dialog left open, the slot released. Commit what passes to the
  tree, remove stale lines from `CONTRACTS.md`, tick `PROGRESS.md` and set its `**Now:**` line, and write a short
  hand-off (what is done, what is next, where the files are) so the next session resumes from it. Then tell Nez the
  limit's reset time.
- **Make Alive stands alone.** `SPECS.md` and `PROGRESS.md` are plain files, edited by hand: no outside planning tools
  (the `ws` / Workstation ones are deleted).
- **`library\reference` is Nez's** ("library/reference shall remain user only, not a dump for other stuff"). Briefs and
  prompts go in `library\prompts`, downloads in `models\`, pictures and reports in `library\gated\<item>`. `library\` is
  not in git.
- **Update `PROGRESS.md` on every task.** It is a checklist only: ticks, the `**Now:**` line, new items. Decisions and
  Nez's words go in `SPECS.md`.
- **Game assets live in `assets\`** (Nez · chat 2026-12-06: "game assets must be in source code, game or assets"). The
  build never reads from `library\`, and from `models\` only what a script in git remakes.
- `main` is public on GitHub (Nezv/Make-Alive) and holds source only; pushing it is fine (Nez · chat 2026-12-06).
  Never push another branch. The older branches hold the reference pictures: never merge one into `main`; bring a
  change over with `git cherry-pick -n <commit>` and unstage any pictures. A branch cut from today's `main` merges.
- Files keep their bytes (`.gitattributes`: no line-ending conversion).
- Older history of the project: `git\make-alive-all-branches.bundle`, on this PC only.
