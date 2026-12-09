# Make Alive · Progress

A checklist, nothing else. Decisions, Nez's words and open questions go in `SPECS.md`; how the code works goes in
`CLAUDE.md`; reports and pictures go in `library/gated/<item>/`.

**Update this file on every task:** the `**Now:** One chat until about 12-09 (7.16). The street is third person, two views (S112); New Game's three are all there and TAB switches between them (S031). Esc opens the options page, with smoothing, render scale and an FPS counter (S005, 1.11). The game starts on the SM5 look, about 62 FPS walking the street; SM6 is a switch on that page (6.28); not in `main` or Nez's game yet. Storage is searched with E (S115). On Nez's word: hair that answers to length (S109), shape controls (S108). Rain on at the start (S094, 6.13).
that has none.

- Item: `### [ ] N.M.K · name` (`[~]` started, `[x]` done), then `> id | needs | size | tags`.
- Detail: `- [ ] N.M.K.D · text`. No notes, quotes or history.
- A new id is the highest one plus one, and ids never change. Every item has a wave tag.

**Now:** One chat until about 12-09 (7.16). The street is third person, two views (S112); New Game's three are all there and TAB switches between them (S031). The street runs at 70 FPS (S114), for Nez to pass. The project is on Shader Model 6 (S111, 6.21): virtual shadows and Lumen are on, the screen is true 1080p; the lighting comparisons are waiting for Nez's picks (6.22); about 43 FPS in the editor's build; not in `main` yet. Storage is searched with E (S115). On Nez's word: hair that answers to length (S109), shape controls (S108). Rain on at the start (S094, 6.13). Clothes wave 2 (S118): step 1 is built (eight fabrics, palettes, true-scale weave; `MA.Clothes 2` or the new game's default stays wave 1) and waits for Nez's look at `library/gated/S118/`; step 2's jeans are on both bodies behind `MA.Clothes 2` (stitched seams, pockets, fly, rivets, a crop that ends above the boots; work trousers still to do; flaws: his waistband seam wrinkles, a gap at the fork) and wait for his look at `library/gated/S118/jeans_*_4x2.png`; steps 3 to 7 follow.

# 1 · Setup and tools
What is on the PC, and how the agents work.

## 1.1 · Unreal, Blender MCP and voices

### [~] 1.1.1 · Unreal, Blender MCP and voices set up
> id: S037 | needs: none | size: M | tags: #ue5 #setup #wave1
- [x] 1.1.1.1 · Unreal Engine 5.8 installed and starting (after Nez frees disk space; the Epic account sign-in is Nez's)
- [x] 1.1.1.2 · Forma (the Blender MCP tool in Rust) fetched, its code read before it is built, and tried without a Blender window
- [x] 1.1.1.3 · Qwen-TTS-3 fetched, its licence checked for a sold game, and a few sample character lines made on this laptop

## 1.2 · How the agents work

### [ ] 1.2.1 · Version history: Make Alive becomes a git repo
> id: S018 | needs: none | size: S | tags: #tooling #wave1
- [ ] 1.2.1.1 · The Unreal project in git with a first commit; generated output ignored, library/gated/ kept
- [ ] 1.2.1.2 · Files a run rewrites by itself are undone with one git command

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
- [ ] 1.2.5.1 · One command builds a single building of the street by id or seed
- [ ] 1.2.5.2 · The street build skips buildings whose spec and module code have not changed (a cache keyed by both); a second run with no change takes seconds
- [ ] 1.2.5.3 · The cached and the fresh build give identical files (checked)

### [ ] 1.2.6 · What the Make Alive threads spend tokens on that a script can do
> id: S036 | size: M | tags: #workstation #wave1
- [ ] 1.2.6.1 · The token spend of the Make Alive threads, ranked by what it went on
- [ ] 1.2.6.2 · The trivial, repeated work turned into scripts the threads are told to use

### [x] 1.2.7 · Full port: main is Unreal, Godot off the machine
> id: S062 | size: M | tags: #ue5 #setup #wave1
- [x] 1.2.7.1 · The Unreal project merged into main
- [x] 1.2.7.2 · Old folders inspected; Blender work and anything else worth keeping saved
- [x] 1.2.7.3 · What the Unreal build needs no longer comes from Godot
- [x] 1.2.7.4 · Godot, the Godot game and the old worktrees removed

# 2 · The port
The parts brought to Unreal.

## 2.1 · Launch menu

### [x] 2.1.1 · Launch menu
> id: S038 | needs: S037 | size: S | tags: #ue5 #wave1
- [x] 2.1.1.1 · A launch menu with just a Start button

### [x] 2.1.2 · Project skeleton and menu
> id: S001 | needs: S037 | size: S | tags: #setup #wave1
- [x] 2.1.2.1 · A fresh Unreal project beside the older folders, which it ignores
- [x] 2.1.2.2 · A black menu with one Start button in the middle
- [x] 2.1.2.3 · A check without a window that passes

## 2.2 · City generator and buildings, grey

### [~] 2.2.1 · City generator and buildings, grey
> id: S039 | needs: S038 | size: L | tags: #ue5 #wave1
- [ ] 2.2.1.1 · The city generator and its buildings in Unreal, all grey, no VFX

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
- [ ] 2.2.6.1 · One command builds a block of buildings from a seed: spec, openings, exterior, interior
- [ ] 2.2.6.2 · Clay render rig matching the references: soft sky light, ambient occlusion, an aerial three-quarter view, a street-level view, a cutaway
- [ ] 2.2.6.3 · A gated sheet: 15 buildings across the categories beside the three references; same seed twice is identical
- [ ] 2.2.6.4 · Each building exported as a model file, and loaded by Unreal without a window to prove it loads

### [ ] 2.2.7 · A street of lots, two rows facing the road
> id: S012 | needs: S038 | size: M | tags: #buildings #wave1
- [ ] 2.2.7.1 · `make_street(seed, length)` in spec.py: two rows of lots, fronts on the pavement line (x = ±7), backs away from the road; corner lots with two fronts at a side street halfway and at the far end
- [ ] 2.2.7.2 · A shop-street mix: mostly mixed and commercial, sizes 2–4, a few size 1 kiosks and one size 5; old town and centre sectors; neighbours never look alike (`looks_alike`)
- [ ] 2.2.7.3 · The street written to one data file in Unreal's axes: every building's id, seed, placement, street door and shopfront positions
- [ ] 2.2.7.4 · Plain-Python check over 200 seeds: lots never touch, fit between the street ends, every street door opens onto the pavement
- [ ] 2.2.7.5 · A top-down plan of the street, gated

### [ ] 2.2.8 · Build and export the whole street
> id: S013 | needs: S038 | size: M | tags: #buildings #render #wave1
- [ ] 2.2.8.1 · One command builds every building of the street from a seed and exports one model each
- [ ] 2.2.8.2 · A collision mesh per building, named for Unreal's import (walls, floor slabs, stairs, roof, parapets); glass not solid; doorways open
- [ ] 2.2.8.3 · A triangle budget for the whole street, checked; same seed twice identical
- [ ] 2.2.8.4 · Every building loads in Unreal without a window, with its collision shapes

### [ ] 2.2.9 · The new buildings in the game street
> id: S014 | needs: S038 | size: L | tags: #world #player #wave1
- [ ] 2.2.9.1 · The street places the buildings from the street data instead of the box shops
- [ ] 2.2.9.2 · Shop dressing moved onto the new fronts: name signs on the sign blanks, awnings over shopfronts, the snack bar (LANCHONETE) kept as one shop
- [ ] 2.2.9.3 · The end walls and the side street closed off so the street stays one walkable place
- [ ] 2.2.9.4 · A walk test without a window: from the spawn, through a street door, up the stairs to the roof and back out; zombies spawn only on the street and in ground floors

### [ ] 2.2.10 · Corridors and doors, about 10 to 15% different in width (SPECS 6.15)
> id: S106 | needs: S013 | size: S | tags: #buildings #render #wave1
- [ ] 2.2.10.1 · When the city render is next touched: corridor width (`CW` in `tools/buildings/interior.py`, 1.4 m) and the door sizes (hole 1.02 x 2.18 m) change by 10 to 15% (direction to confirm with Nez: wider is the guess, the corridors read narrow)
- [ ] 2.2.10.2 · The route check, the stair routes and the corridor pictures (`tools/unreal/lighting/in3_flashlight_corridor.txt`) redone on the new widths

## 2.3 · Building collision

### [ ] 2.3.1 · Building collision
> id: S040 | needs: S039 | size: M | tags: #ue5 #wave1
- [ ] 2.3.1.1 · A collision script for the buildings

## 2.4 · Guns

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
> id: S076 | needs: none | size: M | tags: #models #wave2
- [ ] 2.4.3.1 · Compact guns, wave two: models, picture sheet and turntable

### [ ] 2.4.4 · Assault rifles, wave two
> id: S077 | needs: none | size: M | tags: #models #wave2
- [ ] 2.4.4.1 · Assault rifles, wave two: models, picture sheet and turntable

### [ ] 2.4.5 · Shotguns, wave two
> id: S078 | needs: none | size: M | tags: #models #wave2
- [ ] 2.4.5.1 · Shotguns, wave two: models, picture sheet and turntable

### [ ] 2.4.6 · Sniper rifles, wave two
> id: S079 | needs: none | size: M | tags: #models #wave2
- [ ] 2.4.6.1 · Sniper rifles, wave two: models, picture sheet and turntable

### [ ] 2.4.7 · Melee weapons
> id: S080 | needs: none | size: M | tags: #models #wave1
- [ ] 2.4.7.1 · Melee weapons: models, picture sheet and turntable

### [ ] 2.4.8 · Silencers and ammo
> id: S081 | needs: none | size: M | tags: #models #wave1
- [ ] 2.4.8.1 · Silencers and ammo: models, picture sheet and turntable

### [ ] 2.4.9 · Night game packed: lamps on, guns firing
> id: S097 | needs: none | size: L | tags: #ue5 #wave1
- [ ] 2.4.9.1 · The night's work packed into the game the Desktop shortcut starts

## 2.5 · Props

### [ ] 2.5.1 · Props
> id: S042 | needs: S041 | size: M | tags: #ue5 #wave1
- [ ] 2.5.1.1 · The props in Unreal

### [~] 2.5.2 · Room furniture, grey, with lootable pairs
> id: S107 | needs: none | size: L | tags: #props #blender #wave1
- [x] 2.5.2.1 · Batch 1, three props (SPECS 6.19): a tall cabinet (closed and open), a bookshelf (full and empty), an armchair; grey, detailed, in `assets/props/` with `props.json`, the 3x2 sheet in `library/gated/S107`
- [x] 2.5.2.2 · Batch 2, three props: a chest of drawers (closed and open), a desk (closed and open), an office chair
- [x] 2.5.2.3 · Batch 3, three props: a sofa, a coffee table, a sideboard (closed and open)
- [ ] 2.5.2.4 · The rest of the room set from `ref_furniture_4.jpg` (boxes, filing cabinet, fridge ...) until one room is complete
- [x] 2.5.2.7 · Batches 4 to 8, fifteen props (SPECS 7.21): fridge, stove, kitchen base and wall cabinets, dining table and chair, bed, wardrobe, nightstand, toilet, washbasin, bathtub, floor lamp, TV, cardboard box
- [x] 2.5.2.8 · Batch 9 (SPECS 7.22): kitchen sink unit, washing machine, filing cabinet, each closed and open; the crossed copies of the references
- [ ] 2.5.2.9 · Every prop of `ref_furniture_1..13` (SPECS 6.25): batches 10 to 30, 73 pieces, 29 of them closed and open pairs; 35 pieces in (batches 10 to 19 and 22); 20, 21, 23 to 30 (38 pieces) after 12-09 8am
- [x] 2.5.2.10 · Searching storage (S115): E swaps the shut, full model for the open, empty one #wave1
- [ ] 2.5.2.5 · What each batch cost the sub account, noted here (the Master reads the transcript's tokens; Nez the weekly percentage). Batch 2: 5 hours +4%, week +0%, 6 min. Batch 3: 5 hours +4%, week +1% (to 94%), 4 min
- [x] 2.5.2.6 · A room filled with them in Unreal: the night interior lights measured again, and the looting test with the closed and open pairs

## 2.6 · Gun sounds

### [ ] 2.6.1 · Gun sounds
> id: S043 | needs: S042 | size: S | tags: #ue5 #wave1
- [ ] 2.6.1.1 · The gun sounds in Unreal

# 3 · After the port
What comes after the port.

## 3.1 · New game menu

### [ ] 3.1.1 · New game menu
> id: S044 | needs: S043 | size: L | tags: #ue5 #wave1

### [~] 3.1.2 · New Game and Load Game
> id: S028 | needs: S043 | size: S | tags: #menu #survivors #wave1
- [ ] 3.1.2.1 · The title screen's Start becomes two buttons, New Game and Load Game
- [x] 3.1.2.2 · New Game opens the new-game screen (S030) when it exists, else the street as Start did
- [ ] 3.1.2.3 · Load Game lists the saved games (user://saves/*.json: name and date), greyed out with a hint when there are none; picking one starts the street with it

### [~] 3.1.3 · New game: three survivors and the dice
> id: S030 | needs: S043 | size: L | tags: #survivors #menu #wave1
- [ ] 3.1.3.1 · A survivor as data, SOD2's way: name, age, four skills (Cardio, Wits, Fighting, Shooting) with stars, a fifth slot (a community skill or a quirk), traits with their effects, standing, health and stamina;
- [x] 3.1.3.2 · A roll makes three survivors from one seed: same seed, same group
- [x] 3.1.3.3 · The new-game screen: the three side by side, each a 3D body (stub until S029) with their stats; one dice at the bottom centre rolls all three; a button starts the game with them
- [ ] 3.1.3.4 · Starting saves the group (user://saves/) so Load Game finds it (not for now: SPECS 2.12)
- [x] 3.1.3.5 · Pictures of the new-game screen and rolls

### [~] 3.1.4 · Survivor bodies
> id: S029 | needs: S043 | size: L | tags: #survivors #models #wave1
- [ ] 3.1.4.1 · The body pipeline runs here and its models load in Unreal
- [ ] 3.1.4.2 · The look of the references: smooth finish on the bodies, flat colours, simple readable faces; skin tones and faces vary
- [ ] 3.1.4.3 · Everything the dice rolls varies: hair and its colour, beards, glasses, hats, tops, bottoms, shoes, colours; each garment fits all 14 bodies
- [ ] 3.1.4.4 · The body follows the survivor: sex and age from the data, the build from the stats (high Cardio lean, high Fighting heavy)
- [ ] 3.1.4.5 · The new-game screen's stand-in bodies (S030) swapped for these
- [ ] 3.1.4.6 · The standard male body, one variant, matching the ref_standard_male_ references
- [x] 3.1.4.7 · The standard female and male bodies, without heads: mass in between the first two passes, arms hanging nearly alike, one smooth finish
- [ ] 3.1.4.8 · The pair cleaned up and buildable from the project: the patch under the male's arm gone, the build scripts in tools/
- [x] 3.1.4.9 · The standard male and female faces, baseline: ready to use, not final (perfected in S061)

### [~] 3.1.5 · Switching survivors with TAB
> id: S031 | needs: S043 | size: M | tags: #survivors #player #wave1
- [x] 3.1.5.1 · All three spawn; holding TAB shows them, the mouse wheel picks, letting go switches at once and the one left stays standing (SPECS 2.6, 2.12)
- [ ] 3.1.5.2 · The switch is animated: the camera moves from one survivor to the other (later)

### [x] 3.1.6 · Player view: first and third person
> id: S064 | needs: S038 | size: M | tags: #ue5 #player #wave1
- [x] 3.1.6.1 · First and third person in the survivor's body, V between them

### [x] 3.1.7 · Stairs and ladders work
> id: S101 | needs: S038 | size: M | tags: #ue5 #player #buildings #wave1
- [x] 3.1.7.1 · Every inner stair walks from the ground floor onto the roof
- [x] 3.1.7.2 · Every fire escape climbs from the ground to the roof and back

### [ ] 3.1.8 · Upper floors, rendered and walkable
> id: S102 | needs: S101 | size: M | tags: #ue5 #buildings #wave1
- [ ] 3.1.8.1 · The upper floors rendered and walked through

### [x] 3.1.9 · Third person, State of Decay 2's way
> id: S112 | needs: S064 | size: M | tags: #ue5 #player #wave2
- [x] 3.1.9.1 · The game stays in third person: the default view and the closer one on the right button, from Nez's two pictures (SPECS 2.13)
- [x] 3.1.9.2 · The gun is carried (a rifle on the back, a pistol at the thigh) and comes up to aim or fire

## 3.2 · Zombie models

### [ ] 3.2.1 · Zombie models
> id: S045 | needs: S044 | size: L | tags: #ue5 #wave1

### [ ] 3.2.2 · Zombies on the survivors' bodies
> id: S034 | needs: S044 | size: M | tags: #zombies #models #wave1
- [ ] 3.2.2.1 · The zombies' outfits rebuilt on the 14 bodies, with the zombie skin, eyes, mouth and wounds on top

## 3.3 · Survivor variants and clothing

### [ ] 3.3.1 · Survivor variants and clothing
> id: S046 | needs: S045 | size: L | tags: #ue5 #wave1

### [~] 3.3.2 · Faces, wave two: the male and female perfected
> id: S061 | size: L | tags: #survivors #models #wave2
- [ ] 3.3.2.1 · The female closer to library/reference/ref_face_female.jpg: a rounder nose; younger; no expression built in, the eyes open
- [x] 3.3.2.2 · More variance: sliders for the eyes, brows, nose, mouth, cheeks, chin and forehead; eye colour
- [x] 3.3.2.3 · Eyeballs of about 1,100 triangles each, iris and pupil still round
- [ ] 3.3.2.4 · The game mesh: each face at level 1 with its sliders, exported for Unreal
- [ ] 3.3.2.5 · The male looked at again against library/reference/ref_face_male.jpg, with Nez's notes
- [x] 3.3.2.6 · The male's lip colour on his lips (wave one's lands inside the mouth)
- [ ] 3.3.2.7 · Brows and lashes for both, as elements put on the shells

### [~] 3.3.3 · Bodies with heads, wave two: proportions and one seamless mesh
> id: S063 | needs: S029 | size: L | tags: #survivors #models #wave2
- [ ] 3.3.3.1 · Head size, neck length and heads-tall measured on the references and matched, man and woman, shown side by side with them
- [ ] 3.3.3.2 · The neck upright as in the references, not carrying the head forward, standing and walking
- [ ] 3.3.3.3 · Head and body blend seamlessly: no gap, line or shading break at any joint, in any pose (the man first)

### [~] 3.3.4 · Female clothes: five uppers and five bottoms
> id: S065 | needs: S029 | size: L | tags: #survivors #models #wave1
- [ ] 3.3.4.1 · Five upper variants and five bottom variants, fitting the standard body and refitting when it changes

### [~] 3.3.5 · Female hair: three variants
> id: S066 | needs: S069 | size: L | tags: #survivors #models #wave1
- [ ] 3.3.5.1 · Three hair variants, fitting the standard body and refitting when it changes

### [~] 3.3.6 · Male clothes: five uppers and five bottoms
> id: S067 | needs: S029 | size: L | tags: #survivors #models #wave1
- [ ] 3.3.6.1 · Five upper variants and five bottom variants, fitting the standard body and refitting when it changes

### [~] 3.3.7 · Male hair and beards: three of each
> id: S068 | needs: S069 | size: L | tags: #survivors #models #wave1
- [ ] 3.3.7.1 · Three hair and three beard variants, fitting the standard body and refitting when it changes

### [~] 3.3.8 · The head standard: the scalp as the reference for hair and beards
> id: S069 | needs: S029 | size: M | tags: #survivors #models #wave1
- [ ] 3.3.8.1 · Per sex, the scalp and beard surfaces, hairline and head size that every hair, beard and hat is placed and sized by, following any head with no edits

### [ ] 3.3.9 · Female attempt: sculpted from the uncut base
> id: S085 | needs: none | size: M | tags: #survivors #models #wave3
- [ ] 3.3.9.1 · One female, head and body one surface, with a sheet beside the references and a turntable

### [ ] 3.3.10 · Female attempt: from the stylised base
> id: S086 | needs: none | size: M | tags: #survivors #models #wave3
- [ ] 3.3.10.1 · One female, head and body one surface, with a sheet beside the references and a turntable

### [ ] 3.3.11 · Female attempt: lofted from rings
> id: S087 | needs: none | size: M | tags: #survivors #models #wave3
- [ ] 3.3.11.1 · One female, head and body one surface, with a sheet beside the references and a turntable

### [ ] 3.3.12 · Female attempt: body and face fused by remeshing
> id: S088 | needs: none | size: M | tags: #survivors #models #wave3
- [ ] 3.3.12.1 · One female, head and body one surface, with a sheet beside the references and a turntable

### [~] 3.3.13 · The standard survivors: one uncut mesh for man and woman, three detail levels
> id: S098 | needs: S061, S063 | size: L | tags: #survivors #models #wave3
- [x] 3.3.13.1 · One mesh for both, uncut, with three detail levels
- [x] 3.3.13.2 · Proportions measured on the references and matched, shown side by side with them
- [x] 3.3.13.3 · Head and neck close-ups at each level, shaded and as wire; a turntable of each
- [ ] 3.3.13.4 · In the game: rigged and exported per level, as S063's INTEGRATE.md says

### [~] 3.3.14 · Playable characters, new pipeline: one MetaHuman hero at the reference's level
> id: S099 | needs: none | size: L | tags: #survivors #ue5 #wave4
- [x] 3.3.14.1 · The engine's MetaHuman plugins enabled in the project; their Python API found and written down
- [x] 3.3.14.2 · The hero's parameter file and the script that builds her from it (face blend, body, skin, eyes, groom)
- [ ] 3.3.14.3 · Her in the game as the player's body, on the game's skeleton with its animations, game LODs and card hair
- [ ] 3.3.14.4 · Sheet beside the reference (front, three-quarter, side, back) and the street at night and in rain
- [ ] 3.3.14.5 · GPU frame time at close, mid and far LOD; the REPORT with what is missing against the reference
- [x] 3.3.14.6 · Nez signs in to Epic once (`tools\unreal.ps1 -HeroSignIn`)

### [~] 3.3.15 · Playable characters: clothes and apocalypse wear, sewn and simulated
> id: S100 | needs: S099 | size: L | tags: #survivors #ue5 #wave4
- [x] 3.3.15.1 · The method chosen from the engine (Chaos Outfit Asset against Mutable) and written down
- [x] 3.3.15.2 · Sewing patterns as data and the solver: tee, jeans, shirt, skirt, hoodie, jacket, boots (women), the same cuts for men
- [x] 3.3.15.3 · Each garment on three builds: master mesh (100k+ triangles) and game mesh side by side, with counts
- [ ] 3.3.15.4 · Fabric textures (CC0), the colour parameter and the `wear` parameter 0 to 1: clothes, skin, hair (Blender version done, rough; Unreal material and hair not)
- [ ] 3.3.15.5 · One character at wear 0, 0.5, 1; four characters in the street at night in rain; frame cost of four dressed characters (pictures done in Blender; no frame cost, waits for S099 and Unreal)

### [x] 3.3.16 · Rolling a survivor at runtime: what can change when the dice is pressed
> id: S104 | needs: S099 | size: M | tags: #survivors #ue5 #wave1
- [x] 3.3.16.1 · The hero changed at runtime: height, skin and dirt, eye colour, hair, clothes, each marked with its limits (weight, jaw, nose and eye spacing: S108)
- [x] 3.3.16.2 · Sheets of the parts and of rolled people from the one hero, beside the reference
- [x] 3.3.16.3 · Frame time and disk size with the changes on; the REPORT recommends how many built bases and which parts are rolled on top

### [ ] 3.3.17 · Shape controls for rolled survivors: weight, jaw, nose, eye spacing
> id: S108 | needs: S104 | size: L | tags: #survivors #ue5 #wave2
- [ ] 3.3.17.1 · Weight, jaw, nose width and eye spacing change in the game on the built woman, each within a range that still looks normal; improves S104's roll

### [ ] 3.3.18 · Hair made fast: a mesh whose length is a value
> id: S109 | needs: S104 | size: M | tags: #survivors #hair #wave2
- [ ] 3.3.18.1 · A way chosen and tried on her: one hair mesh that follows a length value, moves, is not blocky and not too detailed; shown at three lengths beside a strand groom of S104
- [ ] 3.3.18.2 · What a new variant takes to make, and its cost in the game against the strand grooms

### [x] 3.3.19 · The male character, and men in the New Game roll
> id: S117 | needs: S099, S104 | size: M | tags: #survivors #ue5 #wave1
- [x] 3.3.19.1 · The man built beside the woman by the same script: `hero_male.json` (Victor and Trey, lean 1.80 m, `ref_body_male_proportions_2`, `ref_face_male`) into `MHC_HeroMale`; she is not touched
- [x] 3.3.19.2 · His clothes sewn on him, male hairstyles and beards bound to his head, in `/Game/Dice/Male` (`unreal.ps1 -Dice -DiceWho male`)
- [x] 3.3.19.3 · The roll draws women and men (height 1.68 to 1.92 m, beards, no skirts), on the New Game screen and in the street
- [x] 3.3.19.4 · Pictures: the man beside the reference, a men's sheet, a rolled New Game screen

### [~] 3.3.20 · Survivor clothes, wave 2: fabrics, construction, wear
> id: S118 | needs: S100, S104, S117 | size: L | tags: #survivors #ue5 #wave2 | improves S100's and S104's clothes, which stay ticked and playable until Nez passes this
> Plan: the doc "Survivor clothes, wave 2: plan" (claude.ai artifact 5a078f2f), the brief `library/prompts/S118_clothes_wave2.md`. Our own sewing pipeline, no bought outfits (Nez, 12-09). Each step ends with a sheet in `library/gated/S118/` for Nez to pass; the next starts after.
- [x] 3.3.20.1 · Step 1 (S): fabrics and colours on today's clothes, women and men: the tile generator (`garments/fabric/make.py`), `M_Garment` (`dice/fabrics.py`), the palettes and the dice rolling from them (`Fabric.cpp`, `MA.Clothes 1|2`); swatches 4x2, before and after 3x2, frame time; built 12-09, sheets in `library/gated/S118/`: wave 2 costs +0.2 ms a frame in the game window (14.1 against 13.9 ms), the packaged game's is measured after `-Package`; wave 1 stays the default
- [~] 3.3.20.2 · Step 2 (M): the construction kit and the jeans (the jeans are on both bodies behind `MA.Clothes 2`, sheets in `library/gated/S118`; work trousers still to do): seams, hems, pockets, fly, waistband in the pattern data, hardware kit v1 (rivets, shank button), solver fixes; work trousers on the same kit
- [ ] 3.3.20.3 · Step 3 (M): inner tops: tee, henley, flannel shirt, with collar, placket, cuffs, rib bands, buttons
- [ ] 3.3.20.4 · Step 4 (L): outer layers and layering: denim jacket, work jacket, leather jacket, hoodie, open flannel, linings, the tucked morph; a walk-and-jog GIF for poke-through
- [ ] 3.3.20.5 · Step 5 (M): boots and belt, and the rest of the hardware (zips, snaps, eyelets, buckles); alongside 3 and 4
- [ ] 3.3.20.6 · Step 6 (M): wear, dirt and wetness: the four masks, the Dirt roll on clothes, rain
- [ ] 3.3.20.7 · Step 7 (M): into the game: palettes and weights in the dice, the outer slot, detail levels, skin hiding; then wave 1's clothes and `MA.Clothes` come out once Nez has played and passed it
- [ ] 3.3.20.8 · Torn and cut cloth (Nez, 12-09; SPECS 5.22): built into steps 2 and 6, used by the zombies (S047). Every garment is skinned on the body's own skeleton with clean weights at the joints and its panel number in the vertex colours, so a lost limb takes its sleeve or trouser leg with it; the material tears and cuts anywhere (holes, a ragged cut edge, blood), so a zombie can spawn wounded. Shown on a sheet: a man with an arm lost, a woman torn at the hem and the shoulder

## 3.4 · Zombie variants, skeleton, wounds, clothing

### [ ] 3.4.1 · Zombie variants, skeleton, wounds, clothing
> id: S047 | needs: S046 | size: L | tags: #ue5 #wave1

### [ ] 3.4.2 · Zombie male
> id: S070 | needs: none | size: M | tags: #models #wave1
- [ ] 3.4.2.1 · Zombie male: models, picture sheet and turntable

### [ ] 3.4.3 · Zombie female
> id: S071 | needs: none | size: M | tags: #models #wave1
- [ ] 3.4.3.1 · Zombie female: models, picture sheet and turntable

### [ ] 3.4.4 · Zombie skeleton
> id: S072 | needs: none | size: M | tags: #models #wave1
- [ ] 3.4.4.1 · Zombie skeleton: models, picture sheet and turntable

### [ ] 3.4.5 · Wounds and bites
> id: S073 | needs: none | size: M | tags: #models #wave1
- [ ] 3.4.5.1 · Wounds and bites: models, picture sheet and turntable

### [ ] 3.4.6 · Dismemberment cuts
> id: S074 | needs: none | size: M | tags: #models #wave1
- [ ] 3.4.6.1 · Dismemberment cuts: models, picture sheet and turntable

### [ ] 3.4.7 · Zombie outfits
> id: S075 | needs: none | size: M | tags: #models #wave1
- [ ] 3.4.7.1 · Zombie outfits: models, picture sheet and turntable

## 3.5 · Materials

### [ ] 3.5.1 · Materials
> id: S048 | needs: S047 | size: L | tags: #ue5 #wave1

### [ ] 3.5.2 · Colours on the named slots
> id: S015 | needs: S047 | size: L | tags: #render #materials #wave1
- [ ] 3.5.2.1 · A palette per sector for wall, wall_alt, trim, frame, roof, metal, ground; each building picks from it by seed (the old WALLS colours as the start)
- [ ] 3.5.2.2 · Glass see-through and reflective; interior walls and floors plain
- [ ] 3.5.2.3 · The graphics effects still reach the buildings: decals, wet street, SSAO (the S006 test passes)
- [ ] 3.5.2.4 · Procedural PBR materials per slot: plaster, brick, stone, concrete, wood, metal, roof tiles and sheet; the shared library and weather include (world_contract.md)
- [ ] 3.5.2.5 · Wet, snow and dew from the weather globals; dry under cover
- [ ] 3.5.2.6 · Pictures of day, night, rain and snow; a material sheet

## 3.6 · Lighting and reflections

### [ ] 3.6.1 · Lighting and reflections
> id: S049 | needs: S048 | size: L | tags: #ue5 #wave1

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

### [ ] 3.6.4 · Flashlight and night interiors (SPECS 6.12, 6.14, 6.18: lighting wave 1 passed by Nez 12-07, better is #wave2)
> id: S105 | needs: S049 | size: M | tags: #render #ue5 #wave1
- [x] 3.6.4.1 · The beam in the lighting rig: key F, `MA.Flashlight`, tuned (22 cd, 5 to 18 degrees) so the dark rooms measure inside the 6.12 numbers (`tools/night/F006/measure.py`)
- [x] 3.6.4.2 · The model with the guns' kit in black, olive and orange (`tools/flashlight/`, `assets/flashlight/`, sheet in `library/gated/S105`)
- [x] 3.6.4.5 · The window routine without the rig's room lamps (3x2, `tools/unreal/views_window.txt`); every routine is Nx2 (SPECS 7.17)
- [x] 3.6.4.6 · Leftovers of F006 and F007 closed (12-07): rain costs about 0.3 ms a frame (`tools/unreal/views_rain_cost.txt`); the arms no longer glow white at night (their own warm light, `ng.ArmFill`); pick-ups are drawn 1.8 times larger with a light of their own. Still open from them: left hand short of some front grips, a rifle from behind reads small, the scope picture, the reverb unproven in the game, the first-frames cover unproven in a packaged run
- [x] 3.6.4.7 · The lamps that followed the player indoors are gone from the rig (SPECS 6.16); `DarkShaftWarm` lets the street's light come in warm through a window (`tools/unreal/views_window_spill.txt`, with and without, `library/gated/S105/window_spill.png`)
- [ ] 3.6.4.8 · Rooms lit by a few fixtures in the game, `failing` flicker on some of them, not all (SPECS 6.17); today fixtures exist only as test commands (`MA.Fixture`)
- [ ] 3.6.4.3 · The flashlight as an item in the game: in the hand (first and third person), the model in Unreal, a click on the switch, picked up in the world
- [ ] 3.6.4.4 · Grimy walls and furniture so the lit pool reads like the references (the rooms are bare and clean now)

### [~] 3.6.5 · Real virtual shadows (lighting wave 2, improves S105): tried, dropped for speed (6.27)
> id: S111 | needs: S105 | size: S | tags: #render #ue5 #wave2
- [x] 3.6.5.1 · The whole project on Shader Model 6: game, editor and scripts; compile and door and stair check pass (6.21)
- [x] 3.6.5.2 · The lighting comparisons (`tools/unreal/lighting/`) on the furnished floor, the old routines deleted (6.22)
- [x] 3.6.5.3 · Nez picks; the picks into `[MALighting.Chosen]` (`unreal/Config/DefaultGame.ini`)
- [x] 3.6.5.7 · The game's window drawn at the screen's own 1920 x 1080 (it was 1536 x 864, stretched); the GPU hang in the shadow maps fixed (`DefaultEngine.ini`)
- [x] 3.6.5.6 · Edge smoothing and resolution: the player picks them on the options page (6.27)
- [x] 3.6.5.8 · Shader Model 6 against 5, the street walked: 24 against 64 FPS (`library/gated/lighting/sm5_vs_sm6.png`) #wave1
- [x] 3.6.5.4 · Back to 60 FPS in the street: Shader Model 5 again, 64 FPS walking in the packaged game (6.27)
- [x] 3.6.5.9 · Lighting SM5 or SM6 switched on the options page, per PC: 62 and 29 FPS walking (6.28) #wave1
- [ ] 3.6.5.5 · In `main` and in the game Nez plays

### [x] 3.6.6 · Where the frame time goes, in the packaged game
> id: S113 | needs: S112 | size: S | tags: #render #ue5 #wave1
- [x] 3.6.6.1 · Traced and reported (`library/gated/S113`): 27 ms a frame, the graphics card is the limit

### [~] 3.6.7 · 60 FPS in the street (improves S105)
> id: S114 | needs: S113 | size: M | tags: #render #ue5 #wave2
- [x] 3.6.7.1 · TAA, flat-strip hair in the street, fewer and cached moon shadows: 27 to 14 ms a frame (`library/gated/S114`)
- [ ] 3.6.7.2 · Nez passes the look (`MA.Fast 0` shows the one before)
- [ ] 3.6.7.3 · Measured with a crowd, indoors, firing, and after ten minutes of heat

## 3.7 · Fog, particles, water

### [ ] 3.7.1 · Fog, particles, water
> id: S050 | needs: S049 | size: L | tags: #ue5 #wave1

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
> id: S089 | needs: none | size: M | tags: #ue5 #wave1
- [ ] 3.7.4.1 · Lighting: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.5 · Night prototype: sound reverberation
> id: S090 | needs: none | size: M | tags: #ue5 #wave1
- [ ] 3.7.5.1 · Sound reverberation: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.6 · Night prototype: scopes
> id: S091 | needs: none | size: M | tags: #ue5 #wave1
- [ ] 3.7.6.1 · Scopes: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.7 · Night prototype: reflections and glass
> id: S092 | needs: none | size: M | tags: #ue5 #wave1
- [ ] 3.7.7.1 · Reflections and glass: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.8 · Night prototype: ground water
> id: S093 | needs: none | size: M | tags: #ue5 #wave1
- [ ] 3.7.8.1 · Ground water: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.9 · Night prototype: rain
> id: S094 | needs: none | size: M | tags: #ue5 #wave1
- [ ] 3.7.9.1 · Rain: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.10 · Night prototype: working guns
> id: S095 | needs: none | size: M | tags: #ue5 #wave1
- [ ] 3.7.10.1 · Working guns: plugin, how it joins the game, pictures or sounds

### [ ] 3.7.11 · Night prototype: gun sounds
> id: S096 | needs: none | size: M | tags: #ue5 #wave1
- [ ] 3.7.11.1 · Gun sounds: plugin, how it joins the game, pictures or sounds

## 3.8 · Vegetation

### [ ] 3.8.1 · Vegetation
> id: S051 | needs: S050 | size: L | tags: #ue5 #wave1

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
- [ ] 3.8.2.5 · Pictures of the ground in each weather

## 3.9 · Zombie AI

### [ ] 3.9.1 · Zombie AI
> id: S052 | needs: S051 | size: L | tags: #ue5 #wave1

## 3.10 · Player HUD and inventory

### [ ] 3.10.1 · Player HUD and inventory
> id: S053 | needs: S052 | size: L | tags: #ue5 #wave1

## 3.11 · Zombie animations

### [ ] 3.11.1 · Zombie animations
> id: S054 | needs: S053 | size: L | tags: #ue5 #wave1

## 3.12 · Dismemberment, blood and gore

### [ ] 3.12.1 · Dismemberment, blood and gore
> id: S055 | needs: S054 | size: L | tags: #ue5 #wave1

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

### [ ] 3.13.1 · Survivor dialogues and groups
> id: S056 | needs: S055 | size: L | tags: #ue5 #wave1

### [ ] 3.13.2 · Survivors who live on their own
> id: S032 | needs: S055 | size: L | tags: #survivors #ai #wave1
- [ ] 3.13.2.1 · The others act like normal people and keep running the whole time, also when you're far away
- [ ] 3.13.2.2 · The space and the zombies around each survivor stay loaded
- [ ] 3.13.2.3 · They help kill nearby zombies when their stats allow

### [ ] 3.13.3 · Talking to survivors
> id: S033 | needs: S055 | size: M | tags: #survivors #wave1
- [ ] 3.13.3.1 · Right-click a survivor: they say hi; then talk on, or "Follow me"

## 3.14 · City outskirts

### [ ] 3.14.1 · City outskirts
> id: S057 | needs: S056 | size: L | tags: #ue5 #wave1

## 3.15 · Beaches and water bodies

### [ ] 3.15.1 · Beaches and water bodies
> id: S058 | needs: S057 | size: L | tags: #ue5 #wave1

## 3.16 · Farms

### [ ] 3.16.1 · Farms
> id: S059 | needs: S058 | size: L | tags: #ue5 #wave1

## 3.17 · Map creation

### [ ] 3.17.1 · Map creation
> id: S060 | needs: S059 | size: L | tags: #ue5 #wave1

# 4 · Not yet placed
Steps with no place in the sequence yet.

## 4.1 · Waiting for a place

### [ ] 4.1.1 · Street of shops, player, zombies, guns
> id: S003 | needs: none | size: L | tags: #world #player #zombies #guns #wave1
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

### [~] 4.1.3 · Settings page on Esc
> id: S005 | needs: S004 | size: M | tags: #player #ui #wave1
- [x] 4.1.3.4 · The page of `ref_menu_in-game.jpg` on Esc and on the title screen: the VIDEO tab, kept between launches (1.11) #wave1
- [x] 4.1.3.5 · FPS counter in the top left, switched on the page (1.11) #wave1
- [ ] 4.1.3.1 · Every camera option: sensitivity, invert Y, field of view, head bob, smoothing
- [ ] 4.1.3.2 · Daytime: time of day, and whether time passes
- [ ] 4.1.3.3 · Save as default and Reset; the game launches with the saved settings

### [~] 4.1.6 · NVIDIA DLSS
> id: S116 | needs: S005 | size: S | tags: #render #ui #wave1
- [x] 4.1.6.1 · NVIDIA's DLSS 4.5 plugins for UE 5.8 (v8.9.0) unpacked from Downloads by `tools\dlss.ps1` into `unreal\Plugins\NVIDIA`, not in git #wave1
- [x] 4.1.6.2 · The options page's NVIDIA DLSS (Off, DLAA, Quality, Balanced, Performance, Ultra Performance), Frame Generation (RTX 40 and later only) and NVIDIA Reflex, shown only where the card can #wave1
- [ ] 4.1.6.3 · Nez plays it: the look and the frame rate of each DLSS mode on the laptop #wave1

### [ ] 4.1.4 · Pictures, then Nez plays the new street
> id: S017 | needs: S014, S015, S016 | size: S | tags: #render #wave1
- [ ] 4.1.4.1 · The new street rendered, day and night, from the same spots as renders/street/street_day.png, beside the old pictures, gated
- [ ] 4.1.4.2 · VERIFY checks: the street at a glance, walking into a shop, climbing to a roof
- [ ] 4.1.4.3 · Played by Nez in a window

### [ ] 4.1.5 · 60 FPS on Nez's laptop
> id: S035 | needs: none | size: L | tags: #performance #wave1
- [ ] 4.1.5.1 · A frame-rate run: the street with zombies, a fixed walk-and-look route, each graphics preset at 1080p; it writes the average FPS, the 1% lows, CPU and GPU time per frame, draw calls, objects and triangles. It opens a window: the Master runs it, with Nez's OK
- [ ] 4.1.5.2 · Budgets as a test without a window: draw calls, objects and triangles on the street; CPU time per frame for the zombies, animation and physics
- [ ] 4.1.5.3 · The biggest costs cut, measured before and after: the tower's 1,546 objects (one per opening) merged; lighter copies by distance for buildings, props and zombies; shadows; far zombies animated less often
- [ ] 4.1.5.4 · The default preset holds 60 FPS or more on this laptop at 1080p, measured
