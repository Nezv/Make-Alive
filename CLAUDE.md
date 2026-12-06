@SPECS.md

# Make Alive

A zombie game in Unreal 5.8 (C++, no Blueprints so far), grey models first. Single-player now; LAN co-op is intended.
The Godot version is gone: do not bring any of it back. Nez's decisions are in `SPECS.md`.

## Commands

| Command | What |
|---|---|
| `tools\unreal.ps1 -Compile` | The C++ for the editor. Needed before `-Build`, `-Check`, `-Render` |
| `tools\unreal.ps1 -Build` | Deletes and regenerates `unreal\Content` from `models\street`, then does `-Survivors` and `-Night` |
| `tools\unreal.ps1 -Survivors` | Rigs the standard survivors onto Unreal's mannequin and imports them. Bodies and faces are in `assets\bodies\` |
| `tools\unreal.ps1 -Night` | The plugins' content, and the lighting rig into the Street map |
| `tools\unreal.ps1 -Check` | No window: walks every front door, stair and fire escape |
| `tools\unreal.ps1 -Render` | Pictures into `library\gated\S039\` |
| `tools\unreal.ps1 -Package` | **What Nez plays:** `%LOCALAPPDATA%\Programs\MakeAlive` and the Desktop shortcut, checked first. Run after every change Nez should see. If the game is running, the new build stays in `MakeAlive.next` |
| `tools\unreal.ps1 -Hero` | The MetaHuman woman (S099). Needs Nez's Epic sign-in: `tools\unreal\characters\NOTES.md` |
| `tools\buildings.ps1 -Street` | The street's buildings into `models\street\` (cached; `-Only <id>`, `-Fresh`, `-Check`) |
| `tools\guns.ps1` | The nine guns into `assets\guns\` (`-Only p19,ak47`, `-Sheet`) |
| `tools\standard_body.ps1` | The standard male body into `models\standard_body\` |
| `python tools\quick_check.py` | The building generator's plain-Python checks, about 10 s (`--full`: minutes) |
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
| `unreal\Source\MakeAlive` | `Modes` (Start menu, the street, check and picture runs), `Walker` (player, first and third person), `Survivor`, `ClimbRoute` (fire escapes), `RouteCheck`, and `NightJoin`, `WeatherJoin`, `ScopeJoin`, which connect the plugins |
| `unreal\Plugins` | `MALighting`, `NightGuns`, `GunSounds`, `MakeAliveScope`, `NightRain`, `GroundWater`, `NightGlass`, `StreetAcoustics` (not joined to the game) |
| `tools\unreal` | Street and survivor import (`prep.py`, `build_street.py`, `routes.py`, `survivors\`), MetaHumans and garments (`characters\`) |
| `tools\night\S0xx` | One folder per item. **Not scratch:** `-Night` runs content scripts from S089, S091-S096 |
| `tools\buildings` | The generator: `spec.py`, `openings.py`, `exterior.py`, `interior.py`, `collision.py`, assembled by `build.py` |
| `tools\standard_*`, `body_head`, `wardrobe` | The Blender bodies, faces and clothes (READMEs and `INTEGRATE.md` inside) |
| `assets\` | Everything the game is built from that no script remakes, in git: bodies and faces, guns, sounds (`sounds\CREDITS.md`), the scope material |
| `library\reference` | Nez's references and the item briefs. For Nez only: add no other files |
| `library\gated\<item>` | Pictures, GIFs and reports for Nez |
| `models\`, `renders\`, `unreal\Content` | Generated, not in git. Change the scripts, not the assets |

## Unreal traps

- Street data is metres, Y up. Unreal is `(x, z, y) * 100`, and yaw is `-rot_y`.
- Nanite stays off on the buildings: the facades came out mangled.
- Drawn building meshes have no collision; each has an unseen `<id>_col` mesh. `prep.py` makes those two-sided,
  because the stair ramps are wound inwards.
- Fire escapes have no collision: the player follows an `AClimbRoute`.
- Always build with `-NoUBA`: UBA opens a port to the network.
- A commandlet has no mesh editor subsystems: set the asset's properties.
- A plugin's content mounts only if its `Content` folder exists at start.

## Waves

Nez · chat 2026-12-05: "we ought to carry different implementation waves, for example I made a female face model, shipped
it, the other agents can use it, render and so on, but then Wave Two could happen, and ship a new model, better."

- The first version Nez passes is in use: build on it, and do not keep polishing it.
- A better version is a new PROGRESS item tagged `#wave2` (and so on), naming the earlier one, which stays ticked.
- Never overwrite a shipped wave: build beside it until Nez passes the new one.
- Every new item carries a wave tag, `#wave1` unless it improves something shipped.

## One tree, and contracts

Nez · chat 2026-12-06: "it cannot exist more than a single tree in .worktrees, agents that are working on the same files
should keep a contract between them."

**One tree.** Edit only this folder, on `main`. Never run `git worktree add`, start an agent with worktree isolation,
or copy the project (scratch Unreal projects included). The trees still in `.worktrees\` are old: never edit or build
in them, and add none.

**Contract.** Agents share this tree, so claim your files in `CONTRACTS.md` (project root, not in git) before editing:

1. Read it. Add one line: `- <item id> · <who you are> · <files or folders> · <what you are changing>`.
2. If a file you need is already claimed, do not edit it yet. Agree with that agent who changes which part, in what
   order, and what each side may rely on (function names, file formats, asset paths). Write the agreement under both
   lines. No agreement, or no answer: leave the file alone, do your other work, and tell Nez.
3. Keep to your claim. Need another file? Claim it first.
4. Commit only your own changes (`git add <paths>`, never `-A`). In a shared file, never commit, revert or reformat
   the other agent's unfinished lines.
5. Delete your line once your work is committed.

One Unreal build at a time (`tools\night\turn.py --ue`); a build compiles everyone's edits, so a failure may not be yours.

## Rules

- **Update `PROGRESS.md` on every task.** It is a checklist only: ticks, the `**Now:**` line, new items. Decisions and
  Nez's words go in `SPECS.md`.
- **Game assets live in `assets\`** (Nez · chat 2026-12-06: "game assets must be in source code, game or assets"). The
  build never reads from `library\`, and from `models\` only what a script in git remakes.
- `main` is public on GitHub (Nezv/Make-Alive) and holds source only; pushing it is fine (Nez · chat 2026-12-06).
  Never push another branch or merge one into `main`: older branches hold the reference pictures. Bring a change over
  with `git cherry-pick -n <commit>` and unstage any pictures.
- Files keep their bytes (`.gitattributes`: no line-ending conversion).
- Older history of the project: `git\make-alive-all-branches.bundle`, on this PC only.
