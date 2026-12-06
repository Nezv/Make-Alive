# Make Alive · Progress

The plan, as a tree: phases, areas, items (one piece of work one agent finishes in one session) and details (what an item must have, each ticked on its own). `ws progress` checks it and draws the progress page (`.ws/progress.html`); `ws progress --next` lists what can start now.

What the game is (Nez · chat 2026-12-04): "A zombie game."
- Nez · chat 2026-12-05: "library/reference shall remain user only, not a dump for other stuff, I'm refactoring it."
- Nez · chat 2026-12-05: "we only maintain a single worktree."
- Nez · chat 2026-12-05: "I want to pick things inside PROGRESS.md, I'll leave textures for the end, for now only grey 3D models, let's have the playable game, a way to launch from Desktop, you'll run, build, and I just execute the shortcut or executable."
- Nez · chat 2026-12-05: "I decided to port it to UE5.8". "The first step is unchecking all progress.md steps, and rewording in case it mentions Godot."
- Nez · chat 2026-12-05: "I want a fully compatible setup to UE so we'll not port workarounds, we'll start physics and textures from scratch. After these we'll keep going with the plan as usual."
  - note (Master): the older steps below sit under the step of the sequence they belong to; where their wording describes how the Godot version worked around something, it is not ported. Physics and textures start from scratch.
  - note (Master): how the Godot build did each step is kept in `library/reference/godot_build_notes.md`. The Godot game stays in the repo as it is.
- Nez · chat 2026-12-04: "State of Decay 2 mechanic that made it so great. Players were survivors, and we could hire them, if you died? Your group lost a survivor, that's it." What that game's survivors had: `library/reference/survivors_sod2.md`.
- Nez · chat 2026-12-04: "I intend to achieve 1 and 2, as well as playing with my cousin in LAN, please run an estimate of how long and how much tokens would cost to switch to UE5 or build those 1+2 tricks in Godot."
  - note (Master): 1 is a very large open world, loaded piece by piece around the player; 2 is huge zombie hordes; plus co-op over the home network with Nez's cousin. The game is single-player so far; the engine choice waits on Nez's reading of the estimate.

- Interview, Nez · chat 2026-12-05:
  - "The game will definitely recycle a lot of other game mechanics, but shall have our owns, players survive, honestly don't worry I'll probably change my mind along the project."
  - Co-op: "We shall share the same group at first, and have blocks to assume a survivor the other is playing, those mechanics need some thought indeed" "it's basically enter a world with a group and join the other, we might have to push the group number to two, so they merge and become 4 playable survivors shared."
  - "I don't believe we'll follow that sequence, I was sketching" "many things will get ready before say textures, we might even play with everything grey if it means it's good to play."
    - supersedes: the 2026-12-05 sequences as a fixed order.
  - "60 FPS is a must, hordes should be a thing, not huge huge though, maybe sound based, the more we shoot, the angrier they become, and more appear, let's aim at 20 zombies for now so we can give a mesh spec for the other workers."
    - supersedes: "huge zombie hordes" (2026-12-04).
  - "a semirealistic cartoonish set sounds about right. The game is set without a location for now, no Brazilian, no French, rename whatever we are using with those names."

- Interview, second batch, Nez · chat 2026-12-05:
  - Meshes: "The female looks good enough we'll reduce the male in the future."
    - note (Master): the female (17,000 triangles) is the size to aim for; the male (232,000) is to be reduced later.
  - Camera, first or third person: "Consider both."
  - A whole group dead: "Game is lost. For now nothing carries between sessions. But we'll mark that as tbd since the game should have a reward."
  - "Ammo will be scarce, we'll define loot places for ammo, we haven't even started with interiors yet. Yes silencers, melee, anger does cool down, they will search a bit and if we stop it's cleared, we might define these behaviours with mathematical expressions later. Behaviour Rules."
  - "Clear dead ones, if something ships now it's wave one, I'll start by halting development if something is bad, my \"ask to implement and verify later\" workflow was bad, had to restart, we can consider the verify logic deprecated. I'll mostly look at pictures and recordings, not sure if we can have gifs, should work nicely on remote access while I'm busy and the threads work, say daily. Playing is less often."
    - supersedes: leaving checks in VERIFY.md for Nez.

- Interview, third batch, Nez · chat 2026-12-05:
  - On dropping VERIFY: "Maybe all, I'm working only in Make Alive."
  - "Yes it's even preferable, I often consider things implemented and they are all living in lost trees, I want a single tree."
    - note (Master): finished work is merged into main by its worker without waiting for a check.
  - Milestones: "walking around and feel UE for the first time, then implement the zombies with variants and bites, then some more visual effects, then bring back guns." "from that, we'll be able to set everything up from ambience to noises, mechanics"
  - "I'll always specify what's the next task, I'll mostly ask you to run agents there and check their work, while I also tell main via the Claude app itself to run other important tasks."
  - "I'll just play and delegate. Work is not supposed to stall from now on, I'll be fully commanding it."
  - Nez · chat 2026-12-06: "There's no such a thing as Godot anymore."
    - note (Master): the game is the Unreal project; the play button starts it (F005). Godot's files are not deleted yet.
  - Nez · chat 2026-12-06: "game assets must be in source code, game or assets"
    - note (agent): whatever the game is built from lives in `assets/`, in git; nothing in `library/` or `models/` that a script cannot remake.

**Now:** S062 (the full port): the Godot game is removed from main; Godot itself, a few files other tools read and the 5-6 Dec worktrees are left. The grey game plays from the Desktop shortcut (S038).

- Nez · chat 2026-12-05: "we ought to carry different implementation waves, for example I made a female face model, shipped it, the other agents can use it, render and so on, but then Wave Two could happen, and ship a new model, better." "We might actually want to keep a Wave-one mark for everything in PROGRESS.md, agents will register Wave-two when they are approached."

## Format (ws progress reads this)

- `# N · name` is a phase, followed by one line of what it means.
- `## N.M · name` is an area; the line under it starting `?` is its question; `> tags: ...` its tags.
- `### [ ] N.M.K · name` is an item (`[x]` done, `[~]` started). The `> ` line under it is its data: `id`, `from`, `needs` (ids), `size` (S, M, L), `tags`, `test`, `see`, separated by ` | `.
- `- [ ] N.M.K.D · text #tag` is a detail; an indented `- [ ]` is a sub-detail; a plain `- ` bullet is a note.
- Waves: every item carries `#wave1` or `#wave2` (and so on) in its tags. A new item is `#wave1`. A later, better version of shipped work is a new item with the next wave's tag; the earlier item is not reopened. Rules in CLAUDE.md, Waves.
- A new item gets the next free id (`ws progress --next-id`); ids never change, display numbers may (`ws progress --renumber`).
- The `**Now:**` line above says what is being worked on; the agent keeps it current.

# 1 · Setup and tools
What has to be on the PC, and how the agents work.

## 1.1 · Unreal, Blender MCP and voices
? What has to be on the PC before the first part is ported?
> tags: #ue5

- Nez · chat 2026-12-05: "We don't need too much now, this is early development, I'll free disk space, well set up the following: 1. Unreal Engine 5.8 2. Fetch a Blender MCP tool in Rust so we can check if it helps https://github.com/wrong-nebula/forma 3. Fetch Qwen-TTS-3 so we can develop character lines. Then I'll port parts of the game one by one. I'll write down a more specified plan later."
### [~] 1.1.1 · Unreal, Blender MCP and voices set up
> id: S037 | needs: none | size: M | tags: #ue5 #setup #wave1
- [x] 1.1.1.1 · Unreal Engine 5.8 installed and starting (after Nez frees disk space; the Epic account sign-in is Nez's)
- [x] 1.1.1.2 · Forma (the Blender MCP tool in Rust) fetched, its code read before it is built, and tried without a Blender window
  - note (Master): dropped. Nez · chat 2026-12-05: "Get rid of forma then." Forma and its test prop are deleted; the official Blender MCP is the one to try.
- [x] 1.1.1.3 · Qwen-TTS-3 fetched, its licence checked for a sold game, and a few sample character lines made on this laptop

## 1.2 · How the agents work
? What saves the agents time?
> tags: #tooling

- From the 2026-12-03 review of how threads work (Nez · chat 2026-12-03).
### [ ] 1.2.1 · Version history: Make Alive becomes a git repo
> id: S018 | needs: none | size: S | tags: #tooling #wave1
- [ ] 1.2.1.1 · The Unreal project in git with a first commit; generated output ignored, library/gated/ kept
- [ ] 1.2.1.2 · Files a run rewrites by itself are undone with one git command
- 2026-12-03: 274 MB of files, the largest 14 MB. Left out: renders/, models/ (all of it, including the old element cards and props), git/, artifacts/evidence/ (420 MB of the old project's pictures).
- [ ] 1.2.1.3 · .worktrees/ ignored and ready: parallel threads each get a worktree on their own branch

### [ ] 1.2.2 · Find Unreal and Blender once
> id: S019 | needs: S018 | size: S | tags: #tooling #wave1
- [ ] 1.2.2.1 · One place finds Unreal and Blender: environment variable first, else a remembered path, searched for only when that path is gone
- [ ] 1.2.2.2 · Every script uses it; no recursive search left anywhere

### [ ] 1.2.3 · Make Alive's code map
> id: S020 | needs: S018 | size: S | tags: #tooling #wave1
- [ ] 1.2.3.1 · A CLAUDE.md: where each part lives, the commands to run, the tests, the rules (no windows, memory, gated pictures)

### [ ] 1.2.4 · Fast checks agents can rerun
> id: S021 | needs: S019 | size: M | tags: #tooling #wave1
- [ ] 1.2.4.1 · One quick command (seconds, no Blender, no Unreal) running every plain-Python check, with a short readable summary
- [ ] 1.2.4.2 · The test command takes a filter to run one test group; the full run stays as it is
- [ ] 1.2.4.3 · The one-off helpers threads kept rewriting become permanent tools (model triangle and node counts, rewritten-file report)

### [ ] 1.2.5 · Rebuild only what changed
> id: S022 | needs: S019 | size: M | tags: #tooling #buildings #wave1
- 2026-12-03: full street 14 s before; now 1 s with nothing changed, about 2 s for one small building (-Only), 18 s from scratch (-Fresh). Cached, partial and one-by-one builds are byte-identical to the old full build.
- [ ] 1.2.5.1 · One command builds a single building of the street by id or seed
- [ ] 1.2.5.2 · The street build skips buildings whose spec and module code have not changed (a cache keyed by both); a second run with no change takes seconds
- [ ] 1.2.5.3 · The cached and the fresh build give identical files (checked)

### [ ] 1.2.6 · What the Make Alive threads spend tokens on that a script can do
> id: S036 | size: M | tags: #workstation #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "Send one agent to optimize the Make Alive workflow, based on the Make Alive threads only, what did the agents spent more tokens with, that is trivial and scriptable?"
- [ ] 1.2.6.1 · The token spend of the Make Alive threads, ranked by what it went on
- [ ] 1.2.6.2 · The trivial, repeated work turned into scripts the threads are told to use

### [~] 1.2.7 · Full port: main is Unreal, Godot off the machine
> id: S062 | size: M | tags: #ue5 #setup #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "Commit to Make Alive main in GitHub the current UE implementation, we are not going back, inspect the old folders for anything of Blender or important stuff, we need to get rid of Godot space in the machine for a full port". This replaces "The Godot game stays in the repo as it is".
- [x] 1.2.7.1 · The Unreal project merged into main
- [x] 1.2.7.2 · Old folders inspected; Blender work and anything else worth keeping saved
- [ ] 1.2.7.3 · What the Unreal build needs no longer comes from Godot
- [ ] 1.2.7.4 · Godot, the Godot game and the old worktrees removed
- Nez · chat 2026-12-06: "Clear those and commit to GitHub. I believe most can be found in git anyway. Do not delete files from 5/12 and 6/12 though." Done: the Godot game, the old project's code and the older worktrees and test output. The Esc menu (S005) is saved on branch `ue5` (0d8d5cf), not yet on main.

# 2 · The port
Nez's first sequence: the parts brought to Unreal.

## 2.1 · Launch menu
? Is it in Unreal and passed by Nez?
> tags: #ue5

- Nez · chat 2026-12-05: "After it finishes and my usage meters come back we'll approach the unchecked to be implemented in a sequence. 1. Simple launch menu, just a Start button. 2. City Generator + buildings, all grey, no VFX. 3. Collision script for buildings. 4. 9 Guns. 5. Props. 6. Gun sounds."
- Nez · chat 2026-12-05: "What we don't port. We might implement, but with a fresh start. 1. Zombies, we'll rework. 2. Survivor names, shall not be Brazilian, should not even exist since I didn't specify. 3. Textures. (want your opinion, if the textures are portable they could be useful) 4. Scope, ragdoll and dismemberment mechanics."
  - note (Master): so the old steps on those four are not ported as written, and nothing Nez did not specify is added (survivor names are the example). Textures wait on Nez's verdict.
### [x] 2.1.1 · Launch menu
> id: S038 | needs: S037 | size: S | tags: #ue5 #wave1
- [x] 2.1.1.1 · A launch menu with just a Start button

A fresh start: one street of shops to walk, look at, and shoot in, with zombies wandering it.
### [x] 2.1.2 · Project skeleton and menu
> id: S001 | needs: S037 | size: S | tags: #setup #wave1
- [x] 2.1.2.1 · A fresh Unreal project beside the older folders, which it ignores
- [x] 2.1.2.2 · A black menu with one Start button in the middle
- [x] 2.1.2.3 · A check without a window that passes

## 2.2 · City generator and buildings, grey
? Is it in Unreal and passed by Nez?
> tags: #ue5

### [~] 2.2.1 · City generator and buildings, grey
> id: S039 | needs: S038 | size: L | tags: #ue5 #wave1
- [ ] 2.2.1.1 · The city generator and its buildings in Unreal, all grey, no VFX

- The shared rules all five items follow: library/reference/buildings_contract.md. References: library/reference/ref_quality_building_model_1..3.png.
- For now Blender scripts, clay renders and screenshots only, no colours; every picture is gated for Nez (library/gated/buildings/).

- 
### [ ] 2.2.2 · Categories, lots and building specs
> id: S007 | needs: S038 | size: M | tags: #buildings #wave1
- [ ] 2.2.2.1 · Categories: sector (old town, centre, modern, suburb, industrial), use (commercial, residential, mixed) and size 1–5, each changing the lot, height and look
- [ ] 2.2.2.2 · Lot size and footprint variation: rectangles, L, U, T, chamfered corners, setbacks; corner lots with two street fronts
- [ ] 2.2.2.3 · A block layout where lots never touch (a gap of at least 1.5 m) and every lot keeps a pavement apron
- [ ] 2.2.2.4 · Same seed, same building; a plain-Python check over 500 seeds (inside the lot, no touching, valid heights and core)
- [ ] 2.2.2.5 · A top-down plan sheet of 30 lots and footprints, gated

### [ ] 2.2.3 · Windows and doors
> id: S008 | needs: S038 | size: M | tags: #buildings #wave1
- [ ] 2.2.3.1 · Placement on every facade: bays and rhythm by sector and use, ground floor shopfronts, doors, garage and service doors, balcony doors; nothing overlaps a corner, a slab or another opening
- [ ] 2.2.3.2 · At least 12 window families and 8 door families, modelled with depth: frames, mullions, sills, lintels or arches, shutters, roll-down shop shutters, glazing bars; glass in its own slot
- [ ] 2.2.3.3 · Every building has a street door at least 1.0 × 2.2 m; doors are open or empty frames
- [ ] 2.2.3.4 · A kit sheet of every family, close up, gated

### [ ] 2.2.4 · Exterior model at the references' quality
> id: S009 | needs: S038 | size: L | tags: #buildings #wave1
- Fire escapes come on two in three old-town walk-ups, but S007 mostly puts them on the back wall (side gaps are too narrow), so front views rarely show them.
- [ ] 2.2.4.1 · Walls with thickness and real holes at every opening; plinth, string courses, cornices, quoins, pilasters, brick-coursed and panelled wall variants
- [ ] 2.2.4.2 · Roofs: parapets, rails, water tanks, stair boxes, hatches, vents, AC units, a setback penthouse on towers, hip roofs on houses
- [ ] 2.2.4.3 · Facade extras: fire escapes with ladders, balconies (hung and recessed), drain pipes, wall AC units, awnings, sign blanks, a curtain wall for towers
- [ ] 2.2.4.4 · The lot: pavement apron, curb, lamps, bins, grates, steps
- [ ] 2.2.4.5 · Clay renders beside the references, from their angles, gated

### [ ] 2.2.5 · Empty rooms inside, all open
> id: S010 | needs: S038 | size: L | tags: #buildings #wave1
- [ ] 2.2.5.1 · Floor slabs, ceilings, the stair core with real stairs from the street floor to the roof
- [ ] 2.2.5.2 · Rooms by use: shops and back rooms below, flats (living, bedrooms, kitchen, bath, hall) or offices above; corridors where needed
- [ ] 2.2.5.3 · Rooms obey the openings: every window on a room's outer wall, never on a partition or the core; inner doorways at least 0.9 × 2.1 m, all open
- [ ] 2.2.5.4 · Every room reachable from the street door (a room-graph check); clear height at least 2.6 m
- [ ] 2.2.5.5 · Cutaway renders (roof and front wall off) and floor plans, gated

### [ ] 2.2.6 · Assembly, export and the gated sheets
> id: S011 | needs: S038 | size: M | tags: #buildings #render #wave1
- 2026-12-02: pipeline, rig, sheet, export and check work with the real spec, windows and rooms. The outer shell (S009) had not landed, so a plain stand-in is used: 1.3.5.1 and 1.3.5.3 are ticked after the re-render with it.
- [ ] 2.2.6.1 · One command builds a block of buildings from a seed: spec, openings, exterior, interior
- [ ] 2.2.6.2 · Clay render rig matching the references: soft sky light, ambient occlusion, an aerial three-quarter view, a street-level view, a cutaway
- [ ] 2.2.6.3 · A gated sheet: 15 buildings across the categories beside the three references; same seed twice is identical
- [ ] 2.2.6.4 · Each building exported as a model file, and loaded by Unreal without a window to prove it loads

- Same street as before: road x in [-4, 4], pavements to x = ±7, about 92 m long, the spawn end at z = 6 (metres, Y up). Blender builds, the game only loads.
- Until Nez says otherwise the buildings get plain colours per slot (the old street had coloured shops); clay stays for the gated sheets.
### [ ] 2.2.7 · A street of lots, two rows facing the road
> id: S012 | needs: S038 | size: M | tags: #buildings #wave1
- 2026-12-02: 200 of 200 seeds pass. Seed 2611 (the game's): 11 buildings, one 16-floor tower. Lots are 10–30 m wide, so a 92 m street holds 9–11 buildings, mostly size 2–3; size 4 rarely fits.
- [ ] 2.2.7.1 · `make_street(seed, length)` in spec.py: two rows of lots, fronts on the pavement line (x = ±7), backs away from the road; corner lots with two fronts at a side street halfway and at the far end
- [ ] 2.2.7.2 · A shop-street mix: mostly mixed and commercial, sizes 2–4, a few size 1 kiosks and one size 5; old town and centre sectors; neighbours never look alike (`looks_alike`)
- [ ] 2.2.7.3 · The street written to one data file in Unreal's axes: every building's id, seed, placement, street door and shopfront positions
- [ ] 2.2.7.4 · Plain-Python check over 200 seeds: lots never touch, fit between the street ends, every street door opens onto the pavement
- [ ] 2.2.7.5 · A top-down plan of the street, gated

### [ ] 2.2.8 · Build and export the whole street
> id: S013 | needs: S038 | size: M | tags: #buildings #render #wave1
- Fixed in exterior.py on the way (S009's file): a flat roof whose stair core touched the outer wall got no stair box at all and the deck sealed the stairs; and the box door could face away from where the stairs arrive. Now every flat roof has a box, its door on the stair's landing side, and the deck is cut round it. The S011 sheet renders predate this.
- [ ] 2.2.8.1 · One command builds every building of the street from a seed and exports one model each
- [ ] 2.2.8.2 · A collision mesh per building, named for Unreal's import (walls, floor slabs, stairs, roof, parapets); glass not solid; doorways open
- [ ] 2.2.8.3 · A triangle budget for the whole street, checked; same seed twice identical
- [ ] 2.2.8.4 · Every building loads in Unreal without a window, with its collision shapes

### [ ] 2.2.9 · The new buildings in the game street
> id: S014 | needs: S038 | size: L | tags: #world #player #wave1
- The buildings' `wall` slot takes the old street's colours for now (S015 replaces this). The wall decals of S006 still sit on x = ±7, now in front of the lots (S015's 1.4.4.3).
- [ ] 2.2.9.1 · The street places the buildings from the street data instead of the box shops
- [ ] 2.2.9.2 · Shop dressing moved onto the new fronts: name signs on the sign blanks, awnings over shopfronts, the snack bar (LANCHONETE) kept as one shop
- Nez · chat 2026-12-03, on the old name boards ("DROGARIA", "ACOUGUE"): "remove them all". No name boards or hung shop signs on the street; the awnings and the snack bar's tables stay.
- Nez · chat 2026-12-03: "Those Brooklyn side stairs often are generated on top of doors, they should be to the sides of the buildings, not on top of doors, neither facing the street." Fire escapes now go only on walls that face no street (side walls first, else the back) and are left out where a ground-floor door would be under them.
- [ ] 2.2.9.3 · The end walls and the side street closed off so the street stays one walkable place
- [ ] 2.2.9.4 · A walk test without a window: from the spawn, through a street door, up the stairs to the roof and back out; zombies spawn only on the street and in ground floors

## 2.3 · Building collision
? Is it in Unreal and passed by Nez?
> tags: #ue5

### [ ] 2.3.1 · Building collision
> id: S040 | needs: S039 | size: M | tags: #ue5 #wave1
- [ ] 2.3.1.1 · A collision script for the buildings

## 2.4 · Guns
? Is it in Unreal and passed by Nez?
> tags: #ue5

### [ ] 2.4.1 · The nine guns
> id: S041 | needs: S040 | size: M | tags: #ue5 #wave1
- [ ] 2.4.1.1 · The nine guns in Unreal

### [ ] 2.4.2 · Weapon models at reference quality
> id: S026 | needs: S040 | size: L | tags: #guns #render #wave1
- [ ] 2.4.2.1 · The nine guns rebuilt to the quality reference (ref_quality_weapon_model_*.png), same silhouettes; magazine and action still separate parts
- [ ] 2.4.2.2 · Materials by slot: metal parts reflect the sky and the lamps; polymer, wood, rubber, optics glass; the same way the buildings define theirs
- [ ] 2.4.2.3 · Each scoped gun sets its scope's lens for the scope view (S025)
- [ ] 2.4.2.4 · Blender pictures of every gun, and pictures in the game

### [ ] 2.4.3 · Compact guns, wave two
> id: S076 | needs: none | size: M | tags: #models #wave2 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 2.4.3.1 · Compact guns, wave two: models, picture sheet and turntable

### [ ] 2.4.4 · Assault rifles, wave two
> id: S077 | needs: none | size: M | tags: #models #wave2 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 2.4.4.1 · Assault rifles, wave two: models, picture sheet and turntable

### [ ] 2.4.5 · Shotguns, wave two
> id: S078 | needs: none | size: M | tags: #models #wave2 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 2.4.5.1 · Shotguns, wave two: models, picture sheet and turntable

### [ ] 2.4.6 · Sniper rifles, wave two
> id: S079 | needs: none | size: M | tags: #models #wave2 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 2.4.6.1 · Sniper rifles, wave two: models, picture sheet and turntable

### [ ] 2.4.7 · Melee weapons
> id: S080 | needs: none | size: M | tags: #models #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 2.4.7.1 · Melee weapons: models, picture sheet and turntable

### [ ] 2.4.8 · Silencers and ammo
> id: S081 | needs: none | size: M | tags: #models #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 2.4.8.1 · Silencers and ammo: models, picture sheet and turntable

### [ ] 2.4.99 · Night game packed: lamps on, guns firing
> id: S097 | needs: none | size: L | tags: #ue5 #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "I'd like the game to launch at night, with lamps on, and fire the guns."
- [ ] 2.4.99.1 · The night's work packed into the game the Desktop shortcut starts

## 2.5 · Props
? Is it in Unreal and passed by Nez?
> tags: #ue5

### [ ] 2.5.1 · Props
> id: S042 | needs: S041 | size: M | tags: #ue5 #wave1
- [ ] 2.5.1.1 · The props in Unreal

## 2.6 · Gun sounds
? Is it in Unreal and passed by Nez?
> tags: #ue5

### [ ] 2.6.1 · Gun sounds
> id: S043 | needs: S042 | size: S | tags: #ue5 #wave1
- [ ] 2.6.1.1 · The gun sounds in Unreal

# 3 · After the port
Nez's sequence of 2026-12-05, generic statements to be polished.

## 3.1 · New game menu
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.1.1 · New game menu
> id: S044 | needs: S043 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "New game menu, rolling survivors, only numbers and the standard male/female models in production at first, dice at bottom centre, 3 survivors per new game."

The player is a group of survivors, State of Decay 2's way: a new game rolls three, you play one and switch between them, a survivor who dies is gone for good.
- Nez · chat 2026-12-04: "We'll start off with survivor building, the actual player model, we'd click a dice when starting the game. Which would roll all 3 survivors at once." "They may have the same survivor logic as SOD2 for now, the skills and etc." Bodies are stubs until S029 (the zombies' skeleton and default body) is talked over with Nez. What SOD2's survivors had: library/reference/survivors_sod2.md.
### [ ] 3.1.2 · New Game and Load Game
> id: S028 | needs: S043 | size: S | tags: #menu #survivors #wave1
- Nez · chat 2026-12-04: "Start becomes New Game and Load Game buttons."
- [ ] 3.1.2.1 · The title screen's Start becomes two buttons, New Game and Load Game
- [ ] 3.1.2.2 · New Game opens the new-game screen (S030) when it exists, else the street as Start did
- [ ] 3.1.2.3 · Load Game lists the saved games (user://saves/*.json: name and date), greyed out with a hint when there are none; picking one starts the street with it

### [ ] 3.1.3 · New game: three survivors and the dice
> id: S030 | needs: S043 | size: L | tags: #survivors #menu #wave1
- Nez · chat 2026-12-04: "New game will show 3 survivors in the screen, 3D model plus their stats. One dice in the bottom center, rolls all 3 survivors."
- [ ] 3.1.3.1 · A survivor as data, SOD2's way: name, age, four skills (Cardio, Wits, Fighting, Shooting) with stars, a fifth slot (a community skill or a quirk), traits with their effects, standing, health and stamina;
- [ ] 3.1.3.2 · A roll makes three survivors from one seed: same seed, same group
- [ ] 3.1.3.3 · The new-game screen: the three side by side, each a 3D body (stub until S029) with their stats; one dice at the bottom centre rolls all three; a button starts the game with them
- [ ] 3.1.3.4 · Starting saves the group (user://saves/) so Load Game finds it
- [ ] 3.1.3.5 · Pictures of the new-game screen and rolls

### [~] 3.1.4 · Survivor bodies
> id: S029 | needs: S043 | size: L | tags: #survivors #models #wave1
- Nez · chat 2026-12-05, on the male and female side by side, in two finishes: "Consider smooth finish verified."
  - supersedes: "faceted low-poly" for the bodies' finish.
  - note (agent): the verified pair is assets/bodies/<sex>_smooth.glb (headless, no rig; 1.60 m and 1.46 m to the neck cut; male 232,000 triangles, female 17,000). Not yet done on it: a small striped patch under the male's arm; the male's hands are fists and the female's open; its build scripts are in tools/standard_pair/ and tools/standard_body/ (S062; not re-run since).
- Nez · chat 2026-12-05: "I want you to take the blender male face model [...] And attempt at creating our survivor standard face, which shall serve as a shell for all facial elements variance, hair, colour, etc." Reference: library/reference/ref_face_male.jpg.
  - note (agent): first attempt in models/standard_face/male_face.blend (tools/standard_face/); pictures in library/gated/S029/face/, check s029-face-male.
- Nez · chat 2026-12-05, on that first attempt: "Perfect, mark as verified and approved."
  - note (agent): superseded the same day by "as a baseline" below: that face is in use, not final.
- Nez · chat 2026-12-05: "I want you to take the blender female face model [...] And attempt at creating our survivor standard face, which shall serve as a shell for all facial elements variance, hair, colour, etc." Reference: library/reference/ref_face_female.jpg.
  - note (agent): first attempt in models/standard_face/female_face.blend (tools/standard_face/); pictures in library/gated/S029/face_female/, check s029-face-female.
- Nez · chat 2026-12-05, on the female face: "Ship it this way, as a baseline, mark progress.md, but leave a wave-2 thread there so that we'll perfect both male and female models, spec again in case anything says they are the final faces, they ought to be just ready to use."
  - supersedes: any wording that either standard face is final. Both are baselines, ready to use; perfecting them is S061.
- Nez · chat 2026-12-05: "Render the faces on the bodies. Get UE skeleton nodes in them, set it up, so that we can ship to the game render and actually play with the models."
- Nez · chat 2026-12-05, to the UE City Render thread (relayed by it): "Face sliders? None of that. I agree looking at them should work, create the scene then, it runs as soon as I click start in the menu, the menu and executable should be working, then after judging them and possibly reworking, we should implement the actual player view, first and third person." "Start of with what you can, the scene maybe, them walking on a street walk."
  - supersedes: "Skeleton is a zombie prop, not something we use now" (the standard bodies carry Unreal's mannequin skeleton).
  - note (agent): the baseline faces are on the standard bodies, rigged to the mannequin skeleton (tools/unreal/survivors/), grey; from Start the two walk the pavements. No face sliders in the game models. The player's own first and third person body comes after Nez judges them (check s029-walking).
- [ ] 3.1.4.1 · The body pipeline runs here and its models load in Unreal
- [ ] 3.1.4.2 · The look of the references: smooth finish on the bodies, flat colours, simple readable faces; skin tones and faces vary
- [ ] 3.1.4.3 · Everything the dice rolls varies: hair and its colour, beards, glasses, hats, tops, bottoms, shoes, colours; each garment fits all 14 bodies
- [ ] 3.1.4.4 · The body follows the survivor: sex and age from the data, the build from the stats (high Cardio lean, high Fighting heavy)
- [ ] 3.1.4.5 · The new-game screen's stand-in bodies (S030) swapped for these
- [ ] 3.1.4.6 · The standard male body, one variant, matching the ref_standard_male_ references
- [x] 3.1.4.7 · The standard female and male bodies, without heads: mass in between the first two passes, arms hanging nearly alike, one smooth finish
- [ ] 3.1.4.8 · The pair cleaned up and buildable from the project: the patch under the male's arm gone, the build scripts in tools/
- [x] 3.1.4.9 · The standard male and female faces, baseline: ready to use, not final (perfected in S061)

### [ ] 3.1.5 · Switching survivors with Q
> id: S031 | needs: S043 | size: M | tags: #survivors #player #wave1
- Nez · chat 2026-12-04: "In-game control can be set to Q, clicking it should somehow display the other survivors and allow to switch. Switching should have some animation."
- [ ] 3.1.5.1 · Q (rebindable) shows the other survivors and lets you pick one
- [ ] 3.1.5.2 · The switch is animated: the camera moves from one survivor to the other

### [x] 3.1.6 · Player view: first and third person
> id: S064 | needs: S038 | size: M | tags: #ue5 #player #wave1
- Nez · chat 2026-12-05: "after judging them and possibly reworking, we should implement the actual player view, first and third person." Then, on the walking bodies: "For wave one that's fine the city thread needs to progress".
  - note (agent): the player wears the standard man; V switches views (Unreal's camera arm), movement is Unreal's own animation set. It ships no crouch animation, so the body stays upright when crouched.
- [x] 3.1.6.1 · First and third person in the survivor's body, V between them

### [x] 3.1.7 · Stairs and ladders work
> id: S065 | needs: S038 | size: M | tags: #ue5 #player #buildings #wave1
- Nez · chat 2026-12-05: "Good, I've tried it, they look ok. Make stairs and ladders work. We'll render the upper floors and I'll walk around them next."
  - note (agent): every inner stair is walked to the roof by the test. Ladders are the two fire escapes (walk in, hold to climb to the roof); the water tank's ladder leads nowhere standable and does not climb.
- [x] 3.1.7.1 · Every inner stair walks from the ground floor onto the roof
- [x] 3.1.7.2 · Every fire escape climbs from the ground to the roof and back

### [ ] 3.1.8 · Upper floors, rendered and walkable
> id: S066 | needs: S065 | size: M | tags: #ue5 #buildings #wave1
- Nez · chat 2026-12-05: "We'll render the upper floors and I'll walk around them next."
- [ ] 3.1.8.1 · The upper floors rendered and walked through

## 3.2 · Zombie models
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.2.1 · Zombie models
> id: S045 | needs: S044 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Zombie models, will inherit the body model in production."

### [ ] 3.2.2 · Zombies on the survivors' bodies
> id: S034 | needs: S044 | size: M | tags: #zombies #models #wave1
- Nez · chat 2026-12-04: "the zombie models will go under the same body variants, we might reuse their model, and tweak it to be more fitting/precise."
- [ ] 3.2.2.1 · The zombies' outfits rebuilt on the 14 bodies, with the zombie skin, eyes, mouth and wounds on top

## 3.3 · Survivor variants and clothing
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.3.1 · Survivor variants and clothing
> id: S046 | needs: S045 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Survivor variants, we'll start clothing model development."

### [~] 3.3.2 · Faces, wave two: the male and female perfected
> id: S061 | size: L | tags: #survivors #models #wave2
- note (agent): wave two of the faces shipped in S029; built beside them (tools/standard_face/wave2/, models/standard_face/wave2/), pictures in library/gated/S061/.
- Nez · chat 2026-12-05: "leave a wave-2 thread there so that we'll perfect both male and female models". The faces in use until then are the baselines of S029 (tools/standard_face/).
- Nez · chat 2026-12-05: "About the rework, female looks biased by expression, it doesn't allow much variance that way, specially the eyes, they shouldn't be so closed, the shapes overall can be more." "Start wave two here."
  - note (agent): read as: a neutral resting face with the eyes open, and more sliders that reach further.
- Nez · chat 2026-12-05, on the three detail levels: "We'll use level 1 for the game, you make bring eyes down yes."
- [ ] 3.3.2.1 · The female closer to library/reference/ref_face_female.jpg: a rounder nose; younger; no expression built in, the eyes open
- [x] 3.3.2.5 · More variance: sliders for the eyes, brows, nose, mouth, cheeks, chin and forehead; eye colour
- [x] 3.3.2.6 · Eyeballs of about 1,100 triangles each, iris and pupil still round
- [ ] 3.3.2.7 · The game mesh: each face at level 1 with its sliders, exported for Unreal
- [ ] 3.3.2.2 · The male looked at again against library/reference/ref_face_male.jpg, with Nez's notes
- [x] 3.3.2.3 · The male's lip colour on his lips (wave one's lands inside the mouth)
- [ ] 3.3.2.4 · Brows and lashes for both, as elements put on the shells

### [~] 3.3.3 · Bodies with heads, wave two: proportions and one seamless mesh
> id: S063 | needs: S029 | size: L | tags: #survivors #models #wave2
- note (agent): wave two of the man and woman walking the street (S029, branch ue5, tools/unreal/survivors/); built beside them. Their face work meets S061.
- Nez · chat 2026-12-05, on wave one in the game: "For wave one that's fine the city thread needs to progress"
- Nez · chat 2026-12-05: "For wave two, that's definitely not clean, female head looks big, neck bends it forward, male is unconnected, check the actual references proportions, we had a head in the body references before them, also the mesh should blend seaminglessly."
- Nez · chat 2026-12-05: "You may render then level 1 not 0. They have too little details that way I believe my GPU can handle."
  - note (agent): read as: the survivors at subdivision level 1, the head not simplified (about 29,000 triangles), the body raised to match (male 30,000; the female body file only holds 17,000). Replaces the 8,000 + 8,000 of wave one; the clothing budgets are unchanged.
  - note (agent): wave two is built beside wave one (tools/body_head/, models/body_head/S063/, levels 0 to 2), pictures in library/gated/S063/: one neck surface split along a ring both models share; the head 3.0 cm (man) and 3.6 cm (woman) lower, same size; the walk's neck lean 19 to 9 degrees. Not yet in the game: tools/body_head/INTEGRATE.md.
  - note (agent), open for Nez: by height the references' heads are not smaller than ours (woman 7.14 heads tall on the reference, 7.72 on wave two), so her head was not shrunk. Picked meanwhile: the size stays.
  - note (agent): references with heads: library/reference/ref_body_female_proportions_1.png, ref_body_female_lowpoly_1.jpg, ref_body_male_proportions_1.jpeg, _2.jpeg, _3.jpeg. Wave one seated each head on the cut neck by eye and never measured it against them.
- [ ] 3.3.3.1 · Head size, neck length and heads-tall measured on the references and matched, man and woman, shown side by side with them
- [ ] 3.3.3.2 · The neck upright as in the references, not carrying the head forward, standing and walking
- [ ] 3.3.3.3 · Head and body blend seamlessly: no gap, line or shading break at any joint, in any pose (the man first)

### [~] 3.3.4 · Female clothes: five uppers and five bottoms
> id: S065 | needs: S029 | size: L | tags: #survivors #models #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "Characterization wave 1." "clothing models should fit body models and resize accordingly. I'd like them with hard edges like the male reference." How: tools/wardrobe/BRIEF.md.
- [ ] 3.3.4.1 · Five upper variants and five bottom variants, fitting the standard body and refitting when it changes

### [~] 3.3.5 · Female hair: three variants
> id: S066 | needs: S069 | size: L | tags: #survivors #models #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "Characterization wave 1." "clothing models should fit body models and resize accordingly. I'd like them with hard edges like the male reference." How: tools/wardrobe/BRIEF.md.
- [ ] 3.3.5.1 · Three hair variants, fitting the standard body and refitting when it changes

### [~] 3.3.6 · Male clothes: five uppers and five bottoms
> id: S067 | needs: S029 | size: L | tags: #survivors #models #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "Characterization wave 1." "clothing models should fit body models and resize accordingly. I'd like them with hard edges like the male reference." How: tools/wardrobe/BRIEF.md.
- [ ] 3.3.6.1 · Five upper variants and five bottom variants, fitting the standard body and refitting when it changes

### [~] 3.3.7 · Male hair and beards: three of each
> id: S068 | needs: S069 | size: L | tags: #survivors #models #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "Characterization wave 1." "clothing models should fit body models and resize accordingly. I'd like them with hard edges like the male reference." How: tools/wardrobe/BRIEF.md.
- [ ] 3.3.7.1 · Three hair and three beard variants, fitting the standard body and refitting when it changes

### [~] 3.3.8 · The head standard: the scalp as the reference for hair and beards
> id: S069 | needs: S029 | size: M | tags: #survivors #models #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "I'd like to standardize the head first, they should use the scalp as a reference for placement and size, so we don't need to rework anything."
- [ ] 3.3.8.1 · Per sex, the scalp and beard surfaces, hairline and head size that every hair, beard and hat is placed and sized by, following any head with no edits

### [ ] 3.3.9 · Female attempt: sculpted from the uncut base
> id: S085 | needs: none | size: M | tags: #survivors #models #wave3 | from: Nez · chat 2026-12-05
- note (agent): held back from the 22:00 night run: not in Nez's list for it (chat 2026-12-05). Not started.
- Nez · chat 2026-12-05: "I found that merging separate models is hard, the female head and body looks so weird." A later wave of S063, one of four methods; the task: tools/night/launch.py and BRIEF.md.
- note (agent) 2026-12-06: S098 makes her this way (the uncut base, the face blended in), with the man on the same mesh; its sheets are in library/gated/S098/.
- [ ] 3.3.9.1 · One female, head and body one surface, with a sheet beside the references and a turntable

### [ ] 3.3.10 · Female attempt: from the stylised base
> id: S086 | needs: none | size: M | tags: #survivors #models #wave3 | from: Nez · chat 2026-12-05
- note (agent): held back from the 22:00 night run: not in Nez's list for it (chat 2026-12-05). Not started.
- A later wave of S063; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.3.10.1 · One female, head and body one surface, with a sheet beside the references and a turntable

### [ ] 3.3.11 · Female attempt: lofted from rings
> id: S087 | needs: none | size: M | tags: #survivors #models #wave3 | from: Nez · chat 2026-12-05
- note (agent): held back from the 22:00 night run: not in Nez's list for it (chat 2026-12-05). Not started.
- A later wave of S063; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.3.11.1 · One female, head and body one surface, with a sheet beside the references and a turntable

### [ ] 3.3.12 · Female attempt: body and face fused by remeshing
> id: S088 | needs: none | size: M | tags: #survivors #models #wave3 | from: Nez · chat 2026-12-05
- note (agent): held back from the 22:00 night run: not in Nez's list for it (chat 2026-12-05). Not started.
- A later wave of S063; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.3.12.1 · One female, head and body one surface, with a sheet beside the references and a turntable

### [~] 3.3.13 · The standard survivors: one uncut mesh for man and woman, three detail levels
> id: S098 | needs: S061, S063 | size: L | tags: #survivors #models #wave3 | from: Nez · chat 2026-12-06
- Nez · chat 2026-12-06: "I've created a few models on 3D. First bodies, then faces, they were fine results at their own and high meshes. But when merging them, and lowering triangles, they got worse. I'm wondering if you can fix them, or I might start new ones." "I wish they could be standardized. I'm mainly worried with proportions and feel, also I might keep a higher level of detail for the game."
- note (agent): repaired, not restarted. Both stand on one mesh, the realistic base (Blender Studio's Human Base Meshes, CC0): the same points and faces for man and woman, never cut, never decimated; the faces (S061) are blended into the bodies down the neck. The detail levels are its subdivision levels: 0 about 21,000 triangles, 1 about 85,000 (the game's), 2 about 339,000 (renders). Built beside S063, which stays in use: tools/standard_survivor/ (README.md), models/standard_survivor/<sex>.blend, pictures in library/gated/S098/.
- note (agent): the man is S029's approved body at his reference's 7.59 heads, his head raised 4.5 cm on the neck: as first joined here his shoulders came up to 1 cm under his chin (no neck from the front), the reference's pit having been read at the top of the shoulder that hides it. Now chin to pit is 0.36 of a head, a man's; he stands 1.82 m. The woman is the realistic base woman, lengthened to her reference (8.0 heads barefoot, 1.70 m; the boot heel taken off her legs, her neck read at the top of the shoulders since her collar hides the pit) and slimmed to its widths, part by part.
- note (agent), open for Nez: her widths. Picked meanwhile: the reference's, measured from the front (waist 18 cm, thigh 11 cm across), fuller than S029's woman and slimmer than the base. Her hips are under the skirt, so theirs is a guess.
- note (agent), open for Nez: feel. Picked meanwhile: the base's realistic detail (the face's lips, eyelids, the body's muscles); a smoother, stylised skin is possible on the same mesh.
- [x] 3.3.13.1 · One mesh for both, uncut, with three detail levels
- [x] 3.3.13.2 · Proportions measured on the references and matched, shown side by side with them
- [x] 3.3.13.3 · Head and neck close-ups at each level, shaded and as wire; a turntable of each
- [ ] 3.3.13.4 · In the game: rigged and exported per level, as S063's INTEGRATE.md says

### [~] 3.3.14 · Playable characters, new pipeline: one MetaHuman hero at the reference's level
> id: S099 | needs: none | size: L | tags: #survivors #ue5 #wave4 | from: Nez · chat 2026-12-06
- Nez · chat 2026-12-06: "I want to achieve ref_body_female_proportions_3.jpg level of detail for playable characters." Later, procedurally: "Different faces. Different builds. Different clothing. All looking normal." It's a zombie apocalypse: not clean studio renders in the street.
- note (agent): the brief is library/reference/briefs/characters_A_metahuman_hero.md. The old methods (S029, S061, S063, S065-S069, S098, agy_female_bust/) stay in use until Nez passes this; nothing of theirs is extended. Method: MetaHuman in Unreal 5.8 from a script and a parameter file (tools/unreal/characters/: NOTES.md, CREDITS.md, hero_female.json).
- note (agent), blocked on Nez: the MetaHuman rig and textures are made by Epic's cloud (auto-rig, texture download) and need an Epic account sign-in on this PC; none is saved ("Login Failed"). Steps: tools/unreal/characters/NOTES.md, "What Nez must do".
- [x] 3.3.14.1 · The engine's MetaHuman plugins enabled in the project; their Python API found and written down
- [ ] 3.3.14.2 · The hero's parameter file and the script that builds her from it (face blend, body, skin, eyes, groom)
- [ ] 3.3.14.3 · Her in the game as the player's body, on the game's skeleton with its animations, game LODs and card hair
- [ ] 3.3.14.4 · Sheet beside the reference (front, three-quarter, side, back) and the street at night and in rain
- [ ] 3.3.14.5 · GPU frame time at close, mid and far LOD; the REPORT with what is missing against the reference

### [~] 3.3.15 · Playable characters: clothes and apocalypse wear, sewn and simulated
> id: S100 | needs: S099 | size: L | tags: #survivors #ue5 #wave4 | from: Nez · chat 2026-12-06
- Nez · chat 2026-12-06 (the reference, `ref_body_female_proportions_3.jpg`): the clothes must have real folds, seams and fabric, varied per character; worn, dirty, torn clothes and tired faces keep them in the zombie apocalypse's tone. Nez · chat 2026-12-06 (brief C): "a bigger mesh that can be simplified later is better than a simple mesh that can't get more quality later."
- note (agent): the brief is library/reference/briefs/characters_C_outfits_wear.md. The old clothes and hair (S065-S069) are deprecated and not used. Method (tools/unreal/characters/garments/, written up in NOTES.md): sewing patterns as data (JSON panels and seams, sizes = the body's measurements plus ease), the panels laid around a measured body and sewn and draped by a cloth solver (position-based, rest lengths from the flat panels; Blender's own cloth proved unstable for a long sewing run), the draped mesh is the master, the game mesh is derived (decimated, normal map baked, skin weights transferred). Unreal's outfit system for fitting is the Chaos Outfit Asset (RBF resizing between sized sources); it needs S099's MetaHuman body, so that step waits for S099.
- [x] 3.3.15.1 · The method chosen from the engine (Chaos Outfit Asset against Mutable) and written down
- [ ] 3.3.15.2 · Sewing patterns as data and the solver: tee, jeans, shirt, skirt, hoodie, jacket, boots (women), the same cuts for men
- [ ] 3.3.15.3 · Each garment on three builds: master mesh (100k+ triangles) and game mesh side by side, with counts
- [ ] 3.3.15.4 · Fabric textures (CC0), the colour parameter and the `wear` parameter 0 to 1: clothes, skin, hair
- [ ] 3.3.15.5 · One character at wear 0, 0.5, 1; four characters in the street at night in rain; frame cost of four dressed characters

## 3.4 · Zombie variants, skeleton, wounds, clothing
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.4.1 · Zombie variants, skeleton, wounds, clothing
> id: S047 | needs: S046 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Zombie variants + skeleton + skeleton underneath + wounds + clothing"

### [ ] 3.4.2 · Zombie male
> id: S070 | needs: none | size: M | tags: #models #wave1 | from: Nez · chat 2026-12-05
- note (agent): held back from the 22:00 night run: not in Nez's list for it (chat 2026-12-05). Not started.
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 3.4.2.1 · Zombie male: models, picture sheet and turntable

### [ ] 3.4.3 · Zombie female
> id: S071 | needs: none | size: M | tags: #models #wave1 | from: Nez · chat 2026-12-05
- note (agent): held back from the 22:00 night run (Nez · chat 2026-12-05) until the female body is settled; its task text is in git, commit 965ff5e.
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 3.4.3.1 · Zombie female: models, picture sheet and turntable

### [ ] 3.4.4 · Zombie skeleton
> id: S072 | needs: none | size: M | tags: #models #wave1 | from: Nez · chat 2026-12-05
- note (agent): held back from the 22:00 night run (Nez · chat 2026-12-05) until the female body is settled; its task text is in git, commit 965ff5e.
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 3.4.4.1 · Zombie skeleton: models, picture sheet and turntable

### [ ] 3.4.5 · Wounds and bites
> id: S073 | needs: none | size: M | tags: #models #wave1 | from: Nez · chat 2026-12-05
- note (agent): held back from the 22:00 night run (Nez · chat 2026-12-05) until the female body is settled; its task text is in git, commit 965ff5e.
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 3.4.5.1 · Wounds and bites: models, picture sheet and turntable

### [ ] 3.4.6 · Dismemberment cuts
> id: S074 | needs: none | size: M | tags: #models #wave1 | from: Nez · chat 2026-12-05
- note (agent): held back from the 22:00 night run (Nez · chat 2026-12-05) until the female body is settled; its task text is in git, commit 965ff5e.
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 3.4.6.1 · Dismemberment cuts: models, picture sheet and turntable

### [ ] 3.4.7 · Zombie outfits
> id: S075 | needs: none | size: M | tags: #models #wave1 | from: Nez · chat 2026-12-05
- note (agent): held back from the 22:00 night run (Nez · chat 2026-12-05) until the female body is settled; its task text is in git, commit 965ff5e.
- Nez · chat 2026-12-05: "We could cover both zombies and guns." The task: tools/night/launch.py and BRIEF.md.
- [ ] 3.4.7.1 · Zombie outfits: models, picture sheet and turntable

## 3.5 · Materials
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.5.1 · Materials
> id: S048 | needs: S047 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Materials in UE."

### [ ] 3.5.2 · Colours on the named slots
> id: S015 | needs: S047 | size: L | tags: #render #materials #wave1
- [ ] 3.5.2.1 · A palette per sector for wall, wall_alt, trim, frame, roof, metal, ground; each building picks from it by seed (the old WALLS colours as the start)
- [ ] 3.5.2.2 · Glass see-through and reflective; interior walls and floors plain
- [ ] 3.5.2.3 · The graphics effects still reach the buildings: decals, wet street, SSAO (the S006 test passes)
- [ ] 3.5.2.4 · Procedural PBR materials per slot: plaster, brick, stone, concrete, wood, metal, roof tiles and sheet; the shared library and weather include (world_contract.md)
- [ ] 3.5.2.5 · Wet, snow and dew from the weather globals; dry under cover
- [ ] 3.5.2.6 · Pictures of day, night, rain and snow; a material sheet
- Under cover: until S024 gives a cover mask, faces that look down stay dry and snow-free (`weather_exposure` in the include is the one place to add the mask).
- Nez · chat 2026-12-03: "Vertical thread, handles house colours and material, glass, stone, roofs, etc." Colours and materials now: the buildings contract's "no colours yet" is over.

## 3.6 · Lighting and reflections
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.6.1 · Lighting and reflections
> id: S049 | needs: S048 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Lightning and reflections, NVidia support."

### [ ] 3.6.2 · AAA graphics: 22 effects on the Esc page, with presets
> id: S006 | needs: S048 | size: L | tags: #render #ui #wave1
- [ ] 3.6.2.1 · The page: a Graphics section of 101 options, a heading and a cost for each effect, a "Graphics preset" row (Low, Medium, High, Ultra, Custom); High is how the game starts; Save as default keeps them all
- [ ] 3.6.2.2 · 1 Tonemapping (4 tonemappers, exposure, white point) and 2 Auto exposure (speed, target, range)
- [ ] 3.6.2.3 · 4 SSAO, 9 Depth fog with aerial perspective, 10 Glow and bloom (strength, threshold, bloom, spread, blend)
- [ ] 3.6.2.4 · 14 Aberration, vignette, grain, sharpening (one full-screen shader that is hidden when all are off)
- [ ] 3.6.2.5 · 15 Anti-aliasing (none, FXAA, SMAA, TAA, MSAA 2x/4x/8x) and render scale with bilinear, FSR 1 or FSR 2
- [ ] 3.6.2.6 · 16 Shadows (map size, filter, splits, distance, lamp shadows) and 17 contact shadows and soft sun
- [ ] 3.6.2.7 · 22 Colour grading: brightness, contrast, saturation and four looks (neutral, bleak, warm, night cold, or automatic), the tables shipped in assets/luts/
- [ ] 3.6.2.8 · 3 SDFGI, 5 SSIL, 6 SSR with their quality choices
- [ ] 3.6.2.9 · 7 Wet street and puddles, 8 Volumetric fog with lamp shafts and low mist, 18 Decals (grime, leaks, cracks, blood on walls and road)
- [ ] 3.6.2.10 · 19 GPU particles with a switch per type (motes, ash, flies, steam, sparks, dust, blood mist) and an amount; 20 lamp and sign flicker and halos; 21 sky: cloud cover, stars, physical sky by day, reflection detail
- [ ] 3.6.2.11 · 11 Lens flare and dirt, 12 Depth of field (and the near blur when aiming, off by default), 13 Motion blur (off by default; a separate shader that reads depth only while it is on)
- [ ] 3.6.2.12 · A test without a window of every option, preset, save and load, and of "off draws nothing"
- [ ] 3.6.2.13 · Pictures of Low and Ultra without opening the game's window
- [ ] 3.6.2.14 · Looked at in a window by Nez, effect by effect (VERIFY.md)

### [ ] 3.6.3 · Night: lit windows and lamps on the new fronts
> id: S016 | needs: S048 | size: S | tags: #render #world #wave1
- [ ] 3.6.3.1 · Lamp posts and street furniture placed from the lots' pavement aprons, never in a doorway
- [ ] 3.6.3.2 · At night some windows glow (by seed), shop signs light up as before

## 3.7 · Fog, particles, water
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.7.1 · Fog, particles, water
> id: S050 | needs: S049 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "FOG and Particles, water."

### [ ] 3.7.2 · Weather: rain, winter, sun, dew, sunrise, sunshine
> id: S024 | needs: S049 | size: L | tags: #world #render #wave1
- [ ] 3.7.2.1 · One weather node writes the six globals; states sunny, rain, winter, dew, sunrise, sunshine; changes come as events (clouds roll in, rain starts and stops, puddles dry, snow builds and melts)
- [ ] 3.7.2.2 · Fog and mist per weather and hour; cloud cover dims the sun; sun rays through haze for sunshine
- [ ] 3.7.2.3 · Particles: rain, snow, splashes, drifting mist; none indoors or under cover (the occlusion the materials read)
- [ ] 3.7.2.4 · The Esc page picks the weather (Auto or one state); `--weather=` for tests and shots
- [ ] 3.7.2.5 · Pictures of each weather

### [ ] 3.7.3 · Weather, ground and buildings joined
> id: S027 | needs: S049 | size: S | tags: #world #render #wave1
- [ ] 3.7.3.1 · The building, glass, ground and grass shaders read the cover map: nothing wet, snowy or dewy under a roof, an awning or indoors
- [ ] 3.7.3.2 · One set of reflection probes along the street (S015 and S023 each added theirs), refreshed when the light changes
- [ ] 3.7.3.3 · Every weather shader compiles (a check that fails on a shader error)

### [ ] 3.7.4 · Night prototype: lighting
> id: S089 | needs: none | size: M | tags: #ue5 #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "The idea is to then have fully working guns, and a way to switch the map to nighttime, with lamposts working, shooting muzzle light working, sounds. so on" A plugin; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.7.4.1 · Lighting: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.5 · Night prototype: sound reverberation
> id: S090 | needs: none | size: M | tags: #ue5 #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "The idea is to then have fully working guns, and a way to switch the map to nighttime, with lamposts working, shooting muzzle light working, sounds. so on" A plugin; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.7.5.1 · Sound reverberation: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.6 · Night prototype: scopes
> id: S091 | needs: none | size: M | tags: #ue5 #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "The idea is to then have fully working guns, and a way to switch the map to nighttime, with lamposts working, shooting muzzle light working, sounds. so on" A plugin; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.7.6.1 · Scopes: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.7 · Night prototype: reflections and glass
> id: S092 | needs: none | size: M | tags: #ue5 #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "The idea is to then have fully working guns, and a way to switch the map to nighttime, with lamposts working, shooting muzzle light working, sounds. so on" A plugin; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.7.7.1 · Reflections and glass: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.8 · Night prototype: ground water
> id: S093 | needs: none | size: M | tags: #ue5 #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "The idea is to then have fully working guns, and a way to switch the map to nighttime, with lamposts working, shooting muzzle light working, sounds. so on" A plugin; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.7.8.1 · Ground water: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.9 · Night prototype: rain
> id: S094 | needs: none | size: M | tags: #ue5 #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "The idea is to then have fully working guns, and a way to switch the map to nighttime, with lamposts working, shooting muzzle light working, sounds. so on" A plugin; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.7.9.1 · Rain: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.10 · Night prototype: working guns
> id: S095 | needs: none | size: M | tags: #ue5 #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "The idea is to then have fully working guns, and a way to switch the map to nighttime, with lamposts working, shooting muzzle light working, sounds. so on" A plugin; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.7.10.1 · Working guns: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.11 · Night prototype: gun sounds
> id: S096 | needs: none | size: M | tags: #ue5 #wave1 | from: Nez · chat 2026-12-05
- Nez · chat 2026-12-05: "The idea is to then have fully working guns, and a way to switch the map to nighttime, with lamposts working, shooting muzzle light working, sounds. so on" A plugin; the task: tools/night/launch.py and BRIEF.md.
- [ ] 3.7.11.1 · Gun sounds: plugin, how it joins the game, pictures or sounds

## 3.8 · Vegetation
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.8.1 · Vegetation
> id: S051 | needs: S050 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Vegetation, grass, trees, should be generated together with the city, but allow wind movement/animation."

- Nez · chat 2026-12-03: "Terrain thread, to handle water, reflections and the soil, the roads, grass, puddles can come and go." "Weather thread, set occlusion, fog, particles and events for weather changes, we need at least winter, raining, sunny, dew, sunrise and sunshine." Five threads at once (S015, S023 to S026); what they share is library/reference/world_contract.md.
- Nez · chat 2026-12-03, on the in-game pictures: "You may run when all is done, then take screenshots during the night, raining, morning dew fog, the entire city should be textured." Once S025, S026 and S027 are merged, the Master runs the shots: night, rain, morning dew with fog, across the whole city; no surface left without its material.
### [ ] 3.8.2 · Terrain: ground, roads, grass, water and puddles
> id: S023 | needs: S050 | size: L | tags: #world #render #wave1
- [ ] 3.8.2.1 · Road, pavement, kerbs and soil as procedural PBR ground (asphalt, cobbles or slabs by sector, dirt)
  - [ ] Asphalt with wear in the wheel tracks, mended patches, cracks, oil, painted lines (in the shader now), concrete gutters, drain grates
  - [ ] Pavements by the sector of the building behind: concrete slabs (centre), granite setts or calçada portuguesa (old town); granite kerbs
  - [ ] Soil and gravel in the yards and along the side street; grass verges cut into the pavement by the kerb
- [ ] 3.8.2.2 · Grass and verges that move with the wind
- [ ] 3.8.2.3 · Water: puddles that fill and dry with the weather, ripples in rain, gutter water; reflections of the sky, the buildings and the lamps
  - [ ] A seeded ground map ranks the hollows: full puddles cover 22% of the road, 7% of the pavements, 16% of the soil; half full, half that; damp patches round them dry last
  - [ ] Reflection probes along the street (High every 24 m, Ultra every 12 m with shadows), captured again when the light changes
  - [ ] The Esc page's wet rows are now Water detail and Reflection probes: how finely, never whether it rains
- [ ] 3.8.2.4 · Wet, snow and dew on the ground from the weather globals; dry under cover
  - Under cover: both shaders have `cover_open` ready (1 now, up-facing only); they read S024's cover mask once it lands.
- [ ] 3.8.2.5 · Pictures of the ground in each weather

## 3.9 · Zombie AI
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.9.1 · Zombie AI
> id: S052 | needs: S051 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Zombie AI, hearing sounds."

## 3.10 · Player HUD and inventory
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.10.1 · Player HUD and inventory
> id: S053 | needs: S052 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Player HUD, inventory, Minecraft style item swap."

## 3.11 · Zombie animations
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.11.1 · Zombie animations
> id: S054 | needs: S053 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Zombie animations, workflow to be decided."

## 3.12 · Dismemberment, blood and gore
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.12.1 · Dismemberment, blood and gore
> id: S055 | needs: S054 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Dismemberment, blood and gore."

- Nez · chat 2026-12-03: "More ragdoll effect for zombies, scope zoom is currently a stub, and the aim animation can be better." "Weapon models, sending a reference for quality, you should check how other agents are defining materials, some guns shall have metal parts, you'll have to guarantee a bit of reflection."
### [ ] 3.12.2 · Ragdolls, scopes and aiming
> id: S025 | needs: S054 | size: L | tags: #zombies #guns #player #wave1
- [ ] 3.12.2.1 · Hits push zombies: a stagger by where the bullet lands, limbs react, death falls into a ragdoll along the shot
  - [ ] Every bullet pushes by the gun (a shotgun's pellets add up, the snipers hit hardest) and the body springs by where it lands: the head snaps, a shoulder spins, a leg buckles
  - [ ] Pushes add up on a stagger meter: one shotgun blast, a sniper round, or two or three rifle hits close together make it reel, away from the shot or down on the hit leg
  - [ ] The ragdoll takes over at the pose, each body moving as its limb was; the shot throws it along the bullet; joints bend only as far as a body does; it rests by itself (1 to 3 s, never twitching to the 5 s cutoff) and freezes, lands on older corpses; at most 10 simulate, 40 lie, old ones sink away
- [ ] 3.12.2.2 · Scoped guns look through a real scope (magnification per gun, the reticle, the scope's edge), not a plain field-of-view change
  - [ ] A second camera in the eyepiece (T-5000 6x duplex, Dragunov 4x PSO chevrons), the tube's black ring, the rest dimmed and blurred, the eye's shadow drifting with the sway; the mouse turns as many times slower
  - [ ] Graphics "23 · Rifle scopes", Scope picture: off on Low, the whole view zooms instead under the same eyepiece
- [ ] 3.12.2.3 · Aiming: a smooth raise to the sights lined up with the eye, sway and breathing, recoil that settles back
  - [ ] Per-gun raise and lower times (Weapons.GUN_ADS, lowering quicker), eased in and out; aimed the gun turns about its eye point, so the sight stays on the centre of the screen (every gun 0.00 px at 1080p)
  - [ ] Sway and breathing: the gun at the hip, the whole view aimed; less aimed, more moving and after a sprint, less crouched; a shot kicks the sight up and it settles back; a strafe tilts the gun
- [ ] 3.12.2.4 · Pictures of the guns aimed, the scopes, a stagger and a ragdoll

## 3.13 · Survivor dialogues and groups
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.13.1 · Survivor dialogues and groups
> id: S056 | needs: S055 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Survivor dialogues, audio, voice lines, quests, interactions, groups, conflicts."

### [ ] 3.13.2 · Survivors who live on their own
> id: S032 | needs: S055 | size: L | tags: #survivors #ai #wave1
- Nez · chat 2026-12-04: "Survivor AI. They need to be normal people and run full time. Space and zombies around the survivors are buffered. They'd help killing nearby zombies if their stats allow."
- [ ] 3.13.2.1 · The others act like normal people and keep running the whole time, also when you're far away
- [ ] 3.13.2.2 · The space and the zombies around each survivor stay loaded
- [ ] 3.13.2.3 · They help kill nearby zombies when their stats allow

### [ ] 3.13.3 · Talking to survivors
> id: S033 | needs: S055 | size: M | tags: #survivors #wave1
- Nez · chat 2026-12-04: "Interaction, we can right click them to start a conversation, they respond hi and we might either continue the conversation or go straight up follow me."
- [ ] 3.13.3.1 · Right-click a survivor: they say hi; then talk on, or "Follow me"

## 3.14 · City outskirts
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.14.1 · City outskirts
> id: S057 | needs: S056 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "City outskirts, mountains, forests, cabins in the woods."

## 3.15 · Beaches and water bodies
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.15.1 · Beaches and water bodies
> id: S058 | needs: S057 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Beaches, sand, ocean, rivers."

## 3.16 · Farms
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.16.1 · Farms
> id: S059 | needs: S058 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Farms, farm props, etc."

## 3.17 · Map creation
? Is it done and passed by Nez?
> tags: #ue5

### [ ] 3.17.1 · Map creation
> id: S060 | needs: S059 | size: L | tags: #ue5 #wave1
- Nez · chat 2026-12-05: "Map creation, not just a city."

# 4 · Not yet placed
Older steps the sequence does not name. Nez places or drops them.

## 4.1 · Waiting for a place
? Where do these go?
> tags: #ue5

### [ ] 4.1.1 · Street of shops, player, zombies, guns
> id: S003 | needs: S002 | size: L | tags: #world #player #zombies #guns #wave1
- [ ] 4.1.1.1 · A straight street lined with varied shops on both sides
- [ ] 4.1.1.2 · The player back: walk, sprint, jump
- [ ] 4.1.1.3 · Zombies back, wandering the street; they never chase or attack
- [ ] 4.1.1.4 · Sky, sun, day and night lighting, effects, lamp posts
- [ ] 4.1.1.5 · All 9 guns on a wall at the spawn end, taken and fired
- [ ] 4.1.1.6 · Played by Nez in a window

### [ ] 4.1.2 · Mouse look like any FPS
> id: S004 | needs: S003 | size: S | tags: #player #wave1
- [ ] 4.1.2.1 · Mouse captured on Start, turns the view; pitch clamped
- [ ] 4.1.2.2 · Esc frees the mouse; a click captures it again
- [ ] 4.1.2.3 · A test without a window feeds mouse motion

### [ ] 4.1.3 · Settings page on Esc
> id: S005 | needs: S004 | size: M | tags: #player #ui #wave1
- [ ] 4.1.3.1 · Every camera option: sensitivity, invert Y, field of view, head bob, smoothing
- [ ] 4.1.3.2 · Daytime: time of day, and whether time passes
- [ ] 4.1.3.3 · Save as default and Reset; the game launches with the saved settings

### [ ] 4.1.4 · Pictures, then Nez plays the new street
> id: S017 | needs: S014, S015, S016 | size: S | tags: #render #wave1
- [ ] 4.1.4.1 · The new street rendered, day and night, from the same spots as renders/street/street_day.png, beside the old pictures, gated
- [ ] 4.1.4.2 · VERIFY checks: the street at a glance, walking into a shop, climbing to a roof
- [ ] 4.1.4.3 · Played by Nez in a window

- Nez · chat 2026-12-04: "I'm not sure how SOTA gaming development handles meshes, I wish my game to be playable at at least 60-80 FPS in my laptop. I wouldn't mind changing engines, but I suppose UE5 is heavier." On the Master's offer of a frame-rate item: "Yes you can tell Sonnet to add it from main."
  - note (Master): target at least 60 FPS at 1080p on this laptop (RTX 3050 Laptop), on the default graphics preset, with zombies on the street. UE5's lighting and Nanite are built for stronger cards, so this is a risk to measure early.
### [ ] 4.1.5 · 60 FPS on Nez's laptop
> id: S035 | needs: none | size: L | tags: #performance #wave1
- [ ] 4.1.5.1 · A frame-rate run: the street with zombies, a fixed walk-and-look route, each graphics preset at 1080p; it writes the average FPS, the 1% lows, CPU and GPU time per frame, draw calls, objects and triangles. It opens a window: the Master runs it, with Nez's OK
- [ ] 4.1.5.2 · Budgets as a test without a window: draw calls, objects and triangles on the street; CPU time per frame for the zombies, animation and physics
- [ ] 4.1.5.3 · The biggest costs cut, measured before and after: the tower's 1,546 objects (one per opening) merged; lighter copies by distance for buildings, props and zombies; shadows; far zombies animated less often
- [ ] 4.1.5.4 · The default preset holds 60 FPS or more on this laptop at 1080p, measured
