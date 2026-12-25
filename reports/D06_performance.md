# D06 · Quality & Performance

## S01 · Frame Time
> 2026-12-24 · #234

**In real play the start look runs at 66 to 70 FPS, the best look at 51 to 55**, with the laptop in performance mode. The game plays itself for this: it shoots zombies, reloads and switches survivor every 8 seconds. The laptop's mode matters more than any setting: a best-look run during which it went to Quiet fell to 27.5 FPS.

![Real play, start look](pictures/play_start.jpg)

![Real play, best look](pictures/play_best.jpg)

### Details

1920 x 1080 drawn at 73 % and scaled up (the default), city 2611, noon, 12 or more hunting zombies kept near, 60 seconds timed after 20 seconds of play. Acer mode Performance, fans 80 %, Windows plan Ultimate Performance, plugged in. A fresh cook of 12-24 with every fix below except the hay bales' last correction. Runs disturbed by another program are left out.

| Look | Average FPS, each run | Worst 1 % | Graphics card | Game code | Render thread | Video memory |
|---|---|---|---|---|---|---|
| **Start** | **69.8**, **65.6** | 41, 30 | 9.6 – 9.7 ms | 13.1 – 14.0 ms | 7.5 ms | 3.1 GB |
| **Best** | **54.6**, **51.4** | 25, 31 | 16.6 – 17.9 ms | 16.1 – 16.3 ms | 14.8 – 16.5 ms | 3.8 GB |

- Start look: the processor is the limit, at 99 °C. The card has room to spare.
- Best look: the card, the game code and the render thread all need about 16 to 18 ms, so no single change brings it to 60.
- Fans at 60 %, one run each on the installed game's content: 64.3 (start) and 53.2 (best) FPS, also at 99 °C.
- The 41 FPS of 12-22 was measured in another laptop mode and with other play: do not compare it with these.

### Open

- The worst 1 % is still 25 to 41 FPS. The largest freezes are the stray groups appearing (S06).

## S02 · Where the Time Goes
> 2026-12-22 · #195

Measured before the fixes of S03 and S05. In play the processor is the limit: physics upkeep and characters take most of it. In a quiet view it is the card, with surfaces and clouds.

### Details

| Side | Cost | Cause |
|---|---|---|
| Physics (game waits for it) | 8 – 13 ms in play | About 7 ms is upkeep of the physics search tree. All 321,800 bodies of the city are marked movable (231,505 are furniture), so they sit in the tree that is copied again and again: `MACityGameplay.cpp:149`, `MACityRuntimeParts.cpp:52`. Over 16.7 ms a frame does it twice (`bSubstepping`) |
| Characters | 9 – 14 ms in play | Ticks 4.4 – 7, movement 3 – 4, animation 2.4 – 3.5. The stray survivor groups stand far away and run in full: about 2.5 ms |
| Surfaces and depth pass | 5.5 ms street, 10 ms farm | Repeated meshes hidden behind buildings are drawn anyway |
| Clouds | 2.1 ms street, 4.3 ms farm | Sampled more finely than the picture shows |
| Lumen, best look | 5 – 8 ms | Full quality; the light version looks the same here |
| Virtual shadows, best look | 0.7 – 1.7 ms card, 3 – 6 ms processor, 600 MB | Drawing calls and page upkeep |
| Nanite on buildings | 0.6 – 0.8 ms, 460 MB; best look 3 ms of processor | It saved nothing in either look: off since P370 (12-23), with two lighter far versions instead |

## S03 · What to Fix First
> 2026-12-24 · #234

All the switches worth having are in the game. Old shadows in the best look stay out: they make the windows on the right and the crossing behind the pickup brighter.

![Virtual shadows on the crossing and shop windows](pictures/street_shadows_virtual.jpg)

![Old shadows on the same crossing and windows](pictures/street_shadows_old.jpg)

### Details

Gains measured by thread #232 against the build before each change, before the laptop was in performance mode: right in direction, not in size.

| Fix | Saves | Seen in the picture |
|---|---|---|
| Physics tree without its cache of overlapping bodies | about 3 ms of frame in a fight | nothing |
| One physics step a frame | about 1.5 ms of frame | ragdolls look the same |
| Repeated meshes hidden behind buildings not drawn | 1.6 ms of card | nothing pops in on a camera pan |
| Clouds and ambient occlusion sampled less finely | 0.6 ms of card | nothing |
| Lumen's light version, best look | about 8 ms of card | nothing |
| Stray groups appear one person a frame | no frame time; the freeze 0.6 → 0.35 s | nothing |
| Old shadows, best look | not landed | brighter windows, road and shaded walls |

DLSS Quality and Balanced, TSR, shorter view distance, grass, hair, decals and lower mesh detail gave no useful saving on 12-22. DLSS Performance in the best look, in real play: 55.3 FPS, inside the spread of the runs without it.

## S04 · Nanite & the Two Looks
> 2026-12-24 · #234

**Nanite costs frames here, in both looks, so it stays off.** With it the start look stays just above 60 FPS and the best look falls below 50. The reason is the windows: Nanite cannot draw see-through glass, and 117 of the 137 building models have it.

![Real play, best look with Nanite on the buildings](pictures/play_nanite.jpg)

### Details

Same routine and laptop settings as S01; Nanite on for all 137 building models in a separate cook. The game's own models are unchanged.

| Look | Without Nanite | With Nanite | Card, without → with | Video memory, without → with |
|---|---|---|---|---|
| Start | 69.8, 65.6 FPS | 61.2, 60.3 FPS | 9.6 → 11.5 ms | 3.1 → 3.6 GB |
| Best | 54.6, 51.4 FPS | 49.8, 48.5 FPS | 17.3 → 19.1 ms | 3.8 → 4.4 GB |

- The engine warns about the window glass on those models. Most likely it then draws those buildings the ordinary way, from their most detailed mesh; that was not measured by itself.
- "Start" and "best" are the options page's Lighting SM5 and SM6. Best adds Lumen's bounced light and reflections and sharper virtual shadows.

### Open

- Nanite could only pay off with the panes split from the buildings into their own meshes. That is a change to all 137 models with no promise of a gain: the start look is limited by the processor, which Nanite did not relieve.

## S05 · Fixes That Need Code
> 2026-12-24 · #234

Two of the four are in the game. City parts that never move no longer cost physics time, and zombies' paths are searched beside the game instead of in it. One pair of runs, before performance mode was on, gave 18.3 → 15.8 ms a frame for both together.

### Details

| Change | State |
|---|---|
| City parts static | In: buildings' unseen collision, furniture, litter, barricades, hay bales. Doors, cars and opened furniture still move |
| Paths asked for asynchronously | In for the crowd; a zombie walks its old path until the answer comes |
| Furniture bodies only near the player | Not done |
| Far zombies and survivors skip physics bones | Not done; expected 1 – 2 ms, and shots at far bodies must keep hitting the right zone |

Checked with both in: a minute of fighting several times over; walking (feet drift 0 to 1.4 cm a step running and sprinting, as before); save and load (10 doors, windows and containers and the car restored, none unmatched); the farms draw with their bales; the companions' fight check alone passes (66 of 66 rounds hit).

### Open

- The companions' full check fails in one line: 7 of 76 rounds hit a zombie in its fight scene. It was 6 of 77 before these changes, so they did not cause it.
- After loading a save one companion's gun reads "None"; it did so on the installed game that morning too.

## S06 · Hitches & Loading
> 2026-12-24 · #234

A few long frames when the stray groups appear, and 31 – 45 s from New Game to control.

### Details

| What | Cost | Fix |
|---|---|---|
| Stray groups appearing, 20 – 100 s after control | three to five frames of 50 – 180 ms | they come one a frame now; making each person beforehand, behind the loading screen, would remove it |
| Pathfinding peaks | 10 – 36 ms before 12-24 | the crowd's paths are asynchronous now (S05); not measured again by themselves |
| New Game to control | 31 – 45 s | navigation geometry 9 s, city actors 9 s, physics bodies 5 s, physics tree 4.5 s of game code: fewer bodies help all of them |

Video memory: 2.4 – 2.6 GB in the start look, 3.6 – 3.8 GB in the best one, of 6 GB; the installed game never reported "Video memory has been exhausted".

New Game crashed once in about 25 sessions (city 61485276) in `FRollCity::Arch`: a building type that was no longer in the list, because a refused swap removed the entry of a type still in use. The code that swapped types is gone (P370), and 200 cities in a row were generated without a crash.

## S07 · Timing a Build
> 2026-12-25 · #256

`play.py` times real play. The installed game has all its wall and window materials now; the grey checkerboard that some house walls had is gone.

### Details

| Check | How |
|---|---|
| Real play | `python tools\night\turn.py --ue -- python tools\P360_Performance_WaveOne\play.py <name> --look start` (or `best`). Three minutes; average FPS, worst 1 %, card, game code and pictures |
| Clean runs only | It names any program that took over 8 % of the processor, and Blender, an editor, a compile or an emulator, in the timed minute. Windows Defender alone caused freezes of 0.3 s |
| Laptop | The result notes the mode, fans and temperatures from Breeze. `tools\P375_Port_WaveOne\timed.py` sets Balanced and 40 %, times both looks and puts everything back |
| One switch at a time | `session.py`, city 2611 and group 7 |
| Materials | No "uncooked shader map" line for `M_Building` and `M_Glass` in the installed game |

## S08 · Unreal 5.9
> 2026-12-25 · #256

**The game runs on Unreal 5.9 and looks the same as on 5.8, about 6 % faster.** The crash that sometimes hit the first New Game of a new build is found and fixed on the way.

![The same street on both engines](pictures/engine59_street.jpg)

![The same three survivors on both engines](pictures/engine59_survivors.jpg)

### Details

One run each, one after the other: 1920 x 1080 drawn at 73 %, city 2611, noon, 60 seconds of fighting, laptop on **Balanced with fans at 40 %**. That mode is slower than the one in S01: compare the two engines, not the sections.

| Look | Engine | Average FPS | Worst 1 % | Graphics card | Game code | Render thread | Video memory |
|---|---|---|---|---|---|---|---|
| Start | 5.8 | 49.5 | 31 | 9.7 ms | 18.6 ms | 10.1 ms | 3.3 GB |
| Start | **5.9** | **52.3** | 33 | 9.4 ms | 17.7 ms | 9.4 ms | 3.2 GB |
| Best | 5.8 | 36.6 | 24 | 16.2 ms | 25.6 ms | 15.6 ms | 3.8 GB |
| Best | **5.9** | **38.9** | 25 | 18.5 ms | 24.1 ms | 16.4 ms | 3.8 GB |

- The best look costs the graphics card 2 ms more on 5.9. It does not show here, because the processor is the limit.
- **The crash:** leaving the menu, the game threw the dice screen away while the first picture of it was still being drawn. That only took long enough to matter on the first start of a new build. Before the fix 2 of 19 New Games on 5.9 crashed, after it 0 of 45, 28 of them such first starts.
- NVIDIA's DLSS is in, from their 5.9 plugin (8.9.1). NVIDIA calls it a beta, made for a preview of 5.9; it is compiled here for the released engine.
- Checked on 5.9: New Game, clothes and hair, fields and ground, cars, doors, looting with sound, walking, companions, a fight, save and load, both looks.
- Unreal 5.8 is off the disk. No asset was saved in 5.9 so far.
- How to move to the next version: `docs\ARCHITECTURE.md`.

### Open

- In the city, skin shows at the shoulders of some shirts and jackets, on both engines: the body there copies its pose and skips the joints that fill the shoulder.
- To make new MetaHuman people, 5.9 needs its "MetaHuman Creator Core Data" ticked in the Epic launcher. The game itself has what it needs.

## S09 · Epic's AI Tools
> 2026-12-25 · #259

**Every chat now works in Unreal with Epic's own AI tools: about 2,300 of them, for materials, meshes, animation, Mutable, levels and effects.** One small door of ours stands in front. It keeps the queue for the single Unreal, and it refuses to save anything outside the chat's own task. The first job done with them: city doors are real wooden doors now, no longer checkered blocks.

![Doors before and now](pictures/doors_wood.jpg)

![A paint colour changed with Epic's tools, seen in the game, and put back](pictures/tools_recolour.jpg)

### Details

| Job | The old way | Epic's tools |
|---|---|---|
| Why are doors checkered? | One script, 2 s | Two calls, about 1 s, no code. Same answer: the door was the engine's cube with its default material |
| Change a prop's paint, see it in the game | One script | Four calls, 9 s, 500 characters, no code. The picture from the game takes 3 to 5 minutes either way |
| Read an animation set-up | A 1.1 MB dump that only counts its parts | One call, 3 s: every state and every rule, on one page |
| Read a Mutable object (clothes) | A 1.8 MB dump | One call, 2 s: all 228 parts and their links, but 330 kB; the names inside need a call each |

- **Safety:** a chat saves nowhere until it names its paths. The file from before is kept (the newest 1.5 GB) and one call brings it back. Tried: a save without leave, one outside the paths by script and by Epic's tool, undo, delete.
- **Off for every chat:** files, shell, source control, project and plugin settings, asset delete and move.
- **Who can reach it:** this PC only (127.0.0.1), and only while our hidden editor is open. Web pages are turned away. Other programs on this PC can connect without a password; Epic built it that way.
- **Still ours:** playing the game for pictures and checks, compiling, Blender, and scripts for many assets at once. Epic's tools do not do these, or only inside the editor.

### Open

- The game installed now still has Epic's server built in, asleep: Unreal 5.9 adds it to every game by itself. The next package leaves it out.
- All doors look the same: one wood, one shape, also on garages and shops.
