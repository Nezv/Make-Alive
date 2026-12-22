# Make Alive · Specs

A zombie game in Unreal 5.8. The player is a group of survivors, State of Decay 2's way: whoever dies is gone. It runs
at 60 FPS on Nez's laptop and is to be played with Nez's cousin over LAN.

Draft from `PROGRESS.md`, 2026-12-06. Quotes are Nez's words, with the day said (month-day). Replaced decisions are
left out; the full history is in git, in `PROGRESS.md` up to commit 2357c9c.

## 1 · The game

- **1.1** "A zombie game." (12-04)
- **1.2** "The game will definitely recycle a lot of other game mechanics, but shall have our owns, players survive,
  honestly don't worry I'll probably change my mind along the project." (12-05)
- **1.3** "a semirealistic cartoonish set sounds about right." (12-05) Not for bodies and clothes: 5.14.
- **1.4** "The game is set without a location for now, no Brazilian, no French" (12-05)
- **1.5** A very large open world, loaded piece by piece around the player. (12-04, as the agent noted it)
- **1.6** "Map creation, not just a city." (12-05)
- **1.7** Camera, first or third person: "Consider both." (12-05) Both, since 12-22: 2.13.
- **1.8** "60 FPS is a must" (12-05)
- **1.9** "I wish my game to be playable at at least 60-80 FPS in my laptop." (12-04)
- **1.10** "optimize, we need this." (12-08, with a State of Decay 2 picture of a crowd on a forest road,
  `work/gated/S114/ref_sod2_road.jpg`) The street gets its 60 FPS by `unreal/Source/MakeAlive/Speed.cpp`;
  the console's `MA.Fast 0` puts the look from before back.
- **1.11** "It measures no FPS in the picture, create an FPS display in the top left, considering it a feature of the
  game, wire a toggle to the settings page, which we can also implement, it has a reference in the library." (12-08)
  The page follows `library/references/ref_menu_in-game.jpg`: **Esc** in the street opens it over the paused game, with
  the way to the main menu on it, and the title screen has Options. VIDEO is the tab with settings. What the player
  changed is kept in `%LOCALAPPDATA%\MakeAlive\options.txt` (`unreal/Source/MakeAlive/Options.cpp`). The counter is
  on unless switched off.
- **1.12** "Single player first with AI. All characters need AI, even if they're around the city in AI only groups, NPCs that is." (12-14) Co-op replication stays in the code, untested; every survivor, companion and stray NPC group is AI-driven.
- **1.13** "Run the build if you will. Might spot some bug. But do not start 'walk through the whole city' routines." (12-14)
- **1.14** IDs: "Keep all P and ensure they're P. Rename all." (12-14) Every work item has a P number; the old S/F/W/E/HS ids are aliases only.

## 2 · Survivors

- **2.1** "Players were survivors, and we could hire them, if you died? Your group lost a survivor, that's it." (12-04)
- **2.2** A whole group dead: "Game is lost. For now nothing carries between sessions. But we'll mark that as tbd since
  the game should have a reward." (12-05)
- **2.3** "Start becomes New Game and Load Game buttons." (12-04)
- **2.4** "New game will show 3 survivors in the screen, 3D model plus their stats. One dice in the bottom center, rolls
  all 3 survivors." (12-04)
- **2.5** "They may have the same survivor logic as SOD2 for now, the skills and etc." (12-04)
- **2.6** "The player must be able to switch between characters and control all 3 using TAB, for now it can be instant
  but still open a menu, that enables the player to scroll the mouse wheel, releasing switches." (12-07) This replaces
  the Q of 12-04. "Switching should have some animation." (12-04) comes later.
- **2.7** "They need to be normal people and run full time. Space and zombies around the survivors are buffered. They'd
  help killing nearby zombies if their stats allow." (12-04)
- **2.8** "we can right click them to start a conversation, they respond hi and we might either continue the
  conversation or go straight up follow me." (12-04)
- **2.9** "Survivor dialogues, audio, voice lines, quests, interactions, groups, conflicts." (12-05)
- **2.10** "Survivor names, shall not be Brazilian, should not even exist since I didn't specify." (12-05)
- **2.11** "Unpause 104 and make the New Game button take us to the dice group role, let it run 3 characters, we'll have to
  think on how to balance multiplayer later." (12-07)
- **2.12** "It doesn't need to save the group for now but it must spawn all 3." (12-07)
- **2.13** The view: "Camera. It needs a revamp, a physics touch to it, both 1st and 3rd person so we can have broader
  options. Clicking F could zoom a bit, like a focus mode, slowly. And it should be able to handle 3rd person when moving
  close to walls/inside houses, close to the character, while shoulder surfing." (12-22, P364) Third person is the start;
  **T** goes to first person and back, **F** held zooms, the right mouse button aims in both. It replaces "Let's fix the
  game in 3rd person for now" (12-07, S112, whose two State of Decay 2 distances are still the walking and aiming ones).
- **2.14** The poses of the new-game menu (S119, 12-09). Of the thirty drafted (firearm 1-10, melee 11-20, bare-handed 21-30): "1-10 all have hand control issues, we'll ship without the gun poses, and gate until phase 2", "21-30 look all unnatural, gate to phase 2", "We'll keep only melee weapon poses for drafting characters". So the survivors' poses come from the melee set alone; the other two sets wait for wave 2. "They must look fierce and natural." Each melee pose is built from a saved reference picture: "save the reference it used for every pose of 11-20 melee weapons" (`work/gated/S119/refs/melee/`). Repairs: 13 "can't be no reference of that holding a knife" (a real hold of the machete); 14 "falls behind the almighty reference one, that's what we should aim towards"; 15 "keep a loose pose instead with knife to the lips, like a crazy psychopath"; 18 "leaning with the shovel below their arms"; 19 "holding it in a fighter position"; 20 "wearing it on his belt, with it's hand in the holder". Poses 11, 12, 16, 17 stay. Then of 19: "Replace the hokeystick by a katana, and find a new pose" (12-09): the hockey stick is out. And of all of them: "Also, all poses shall be facing the front, not sideways." (12-09)

- **2.15** Survivors and NPCs have minds (12-13): psychological archetypes and backgrounds. "include the aspects of
  psychological archetypes and backgrounds to NPC's/Survivors" and "They are specifications that I envision but haven't
  described much during the prompts." Each one has a background (who they were before, what they are good at, what they
  lost) and a profile: Jungian archetype, neuroticism, defence mechanism, id/ego/superego balance, a stress mantra and a
  shadow wound. It shapes their lines, how they break under stress, how they fight and follow, and how they talk when
  met or recruited. First draft: the 20 voice personas in `tools/P197_Voices_WaveOne/voices/` (S131). Plan: P215-P220.
- **2.16** Personas: "I plan more, 30-40 voices should be enough of a pool." "They get revealed with group time." (the background and psychology are not shown at first; they surface as the group spends time together). "No balance for now, we don't even have characters building correctly." (12-14)
- **2.17** Names (12-14, replaces 2.10's "should not even exist"): "create a name dictionary, French, English, Japanese and Chinese, all romanized." Every rolled survivor and stranger has a given and family name from one culture (`assets/names/names.json`; Japanese in Hepburn, Chinese in pinyin, family name first for both). Still no Brazilian names.

## 3 · Co-op

- **3.1** "playing with my cousin in LAN" (12-04)
- **3.2** "We shall share the same group at first, and have blocks to assume a survivor the other is playing, those
  mechanics need some thought indeed" (12-05)
- **3.3** "it's basically enter a world with a group and join the other, we might have to push the group number to two,
  so they merge and become 4 playable survivors shared." (12-05)

## 4 · Zombies and combat

- **4.1** "hordes should be a thing, not huge huge though, maybe sound based, the more we shoot, the angrier they
  become, and more appear, let's aim at 20 zombies for now" (12-05)
- **4.2** "anger does cool down, they will search a bit and if we stop it's cleared, we might define these behaviours
  with mathematical expressions later." (12-05)
- **4.3** "Ammo will be scarce, we'll define loot places for ammo" (12-05)
- **4.4** "Yes silencers, melee" (12-05)
- **4.5** "Zombie models, will inherit the body model in production." (12-05)
- **4.6** "Zombie variants + skeleton + skeleton underneath + wounds + clothing" (12-05)
- **4.7** "Dismemberment, blood and gore." (12-05) Fresh start, nothing ported.
- **4.8** "Player HUD, inventory, Minecraft style item swap." (12-05)
- **4.9** "Zombie AI, hearing sounds." (12-05)
- **4.10** "We'll keep nearly naked zombies for now, one single model until animations and behavior kick in." (12-14) The pool's body is SKM_W2_Zombie.

## 5 · Characters

- **5.1** "I want to achieve ref_body_female_proportions_3.jpg level of detail for playable characters." (12-06)
- **5.2** "Different faces. Different builds. Different clothing. All looking normal." (12-06)
- **5.3** "a bigger mesh that can be simplified later is better than a simple mesh that can't get more quality
  later." (12-06)
- **5.4** "I'm mainly worried with proportions and feel, also I might keep a higher level of detail for the game." (12-06)
- **5.5** "the mesh should blend seaminglessly." (12-05)
- **5.6** Bodies: "Consider smooth finish verified." (12-05)
- **5.7** Faces: "Ship it this way, as a baseline" (12-05); "they ought to be just ready to use."
- **5.8** "clothing models should fit body models and resize accordingly. I'd like them with hard edges like the male
  reference." (12-05) The hard edges are replaced by 5.14.
- **5.9** Hair and beards "should use the scalp as a reference for placement and size, so we don't need to rework
  anything." (12-05)
- **5.10** A "survivor standard face, which shall serve as a shell for all facial elements variance, hair, colour,
  etc." (12-05)
- **5.11** "We'll use level 1 for the game" (12-05, on the three detail levels)
- **5.12** "Face sliders? None of that." (12-05)
- **5.13** Clothes have real folds, seams and fabric, varied per character; worn, dirty, torn clothes and tired faces.
  (12-06, as the agent noted it)
- **5.14** "I just moved to a fixed reference that is not very cartoonish or polygonal, either we achieve this level of
  quality now or in a month is unclear" (12-06) And: "it's quality ref not model." Bodies and clothes aim at
  the quality of `library/references/ref_body_female_proportions_3.jpg`, not at copying that person or outfit.
- **5.15** Faces come from the variant generator (S100), not hand-made one by one: "If that thread is trying to build a
  "build_hero" function to provide us variants, doesn't creating a new model go completely against the flood? The
  threads task is my spec and that's what we need." And: "Ensure whatever the agents produce is closer to the
  reference." (12-06) Improvements go into the shared generator and picture scripts, judged on sheets beside the
  reference.
- **5.16** Characters are rolled in the game, not picked from a fixed pool: "why can't we roll, and change I don't know,
  their height/weight/colour/hair/clothes/jaw size, you know, random parts, that stay within some range, and all
  similar to our almighty reference". (12-06) S104 tests what can change at runtime.
- **5.17** "we'll halt all of this face/body thing going on." (12-06) The face and body variants (S100 pool, S103
  generator work, the runtime-roll test S104) are paused until Nez says to go on. Street and guns come first.

- **5.18** The plan: "The girl. Perfectly matched to the reference. Copy it if you must. One look for now. Girl in Meta Human.
  Look in OA. That's what we need, and it's shippable. Please run a test case to check if the plugins and engine work."
  (12-06) One MetaHuman woman matched to `ref_body_female_proportions_3.jpg`, copying it is allowed for her (this
  replaces "not copy" in 5.14 for this one character), wearing one outfit made as an Unreal Outfit Asset (OA). Variants,
  the pool and the roll wait (5.17).

- **5.19** The woman: "Run the pipeline and get her very proximate to the reference, no clothes for now, get skin colour and texture on for
  the preview, we'll keep them at 200k triangles." (12-07) The reference for her face and body is
  `ref_body_female_proportions_3.jpg` alone ("Refer to prop 3"), compared from the same camera, never stretched. Of the face blends he
  picked "U6" (MetaHuman Tuya 0.7, Etta 0.3).

- **5.20** "We'll design shape controls for the doubtful ones in characters wave 2. Get the dice going for the others." (12-07)
  The doubtful ones are weight, jaw, nose and eye spacing (S108). The others, rolled now: height, skin tone and dirt, eye
  colour, hair and clothes, swapped and recoloured (S104). The rest of 5.17 stays paused (S100, S103).
- **5.21** "Oh hair... the enemy of fast workflow... After the dice screen is running and working, find a way of building faster
  variants for hair, maybe a mesh that responds to lenght, it cannot be blocky, not static, neither too detailed." (12-07)
  S109, after S104's screen works.
- **5.22** What the clothes must be (12-09): "They must look like clothes, not necessarily a heavy tissue mesh with tissue
  physics, but certainly not blocks, if made of blocks they must look like clothes." "They must fit it any character."
  "They cannot blow up compute." And of the wave 2 plan: "as long as they are scalable to size, and allow tearing apart
  random parts. Remember zombies will lose parts of their bodies. As well as spawn with wounds." So: clothes are baked
  meshes on the body's own skeleton, with no cloth physics in the game; they scale with the body; and they can be torn or
  cut anywhere while the game runs: a lost limb takes its sleeve or trouser leg with it, and a zombie can spawn with
  torn, bloody places (S118; 4.6, 4.7).
- **5.23** Clothes colours (12-09): "Also prefer all neutral tones. Nothing green, blue or red, looks weird. Very dark tones are ok. Green pants look clownish." The wave 2 palettes (S118) are blacks, greys, off-whites and the low-saturation warm neutrals (brown, tan, khaki, oatmeal): no green, blue or red, no navy, olive, denim blue or plaid red. Wave 1's roll is left as shipped (CLAUDE.md, Waves) and goes when wave 2 replaces it.
- **5.24** Of the first wave 2 tops (12-09): "Those are not fixed. They don't look like normal clothes. Search for references and perfect them." Tops are judged beside photos of real clothes.
- **5.25** Of the remade tops (12-10). The flannel: "The third one is wrong, it's open like an elvis spresley shirt, you should make that collar more closed and bend around not keep it pointing up, also the pattern is too big, make it more detailed, other colours." The henley: "The second picture's first reference photo looks nice on the colar, we should open one button too." And: "these are only useful underneath. A protagonist looking character won't use plain shirts, it'll at max use one of those with a jacket and so on, we'll define that later, but then if used like this, they should be polo shirts. I'll get you some references". So the tee, henley and flannel are worn under a jacket; a character without one wears a polo shirt.
- **5.26** The long coat (12-10, with a picture of an open knee-length coat, `work/gated/S118/refs/coat/ref_coat_1.jpg`): "There's something else too, this. Send a Max Sonnet agent on sub for this one, it must fall like that."
- **5.27** Cloth physics (12-10): "I might want a clothing physics engine..." And: "Will we have to row back our methods and models if we migrate? I don't believe Chaos Cloth is optimized, prove to me, prepare a routine on both, for when the coat is finished." Not decided: the coat is measured both ways first.
- **5.28** The cloth test (12-10): "I'll enable high settings and thermals when I get home and you'll run both, only then, when I see the difference in FPS and quality for then, we'll decide. For now you just prepare the routine and engines. 1. As-is 2. NeDo 3. Chaos. No pictures, I'll watch it myself, it must be a walk in a plain place, no buildings. Take our female for it, with hair."
- **5.29** Of the first polo (12-10, with two pictures of one: `work/gated/S118/refs/polo/ref_polo_2_front.jpg` and `_side.jpg`): "I don't think it's there yet. Also do not use that female, she's the old one, refer to Met Human only. Ship the new clothes to the game so the routine also loads the most updated models." The polo follows those two pictures; pictures of clothes are taken in the game, on the MetaHumans; wave 2's clothes are what the game wears now (the console's `MA.Clothes 1` puts the first ones back).
- **5.30** Of the polo's collar (12-10): "Zoom the collar and attempt to match the geometric, it's the same piece but it folds downwards." As in 5.29's two pictures: a band up round the neck, rolled over at the top, the fall dropping steeply to two points.
- **5.31** Of that collar (12-10): "That's nearly a woman's V cut, please raise the collar, it closes way earlier." A short, narrow V; the collar closes high.
- **5.32** NeDO (12-10): "Don't worry about NeDo, just keep working on the clothes." Not pursued for now.
- **5.33** Of the coats (12-10): "Her and his coat are the same, they are not a coat it's a laboratory coat, not sure the name." The long coat is a wool overcoat as in 5.26's picture; it must not read as a lab coat. And: "It should fall very heavily like straight downwards." (12-10) The colour: "White." (12-10)
- **5.34** Characters & layered clothing deliverables locked (12-11, `work/gated/characters/questionnaire.md` & `answers.md`):
  - *Quality targets (`1A–3A`):* Realistic MetaHuman fidelity anchored to `ref_body_female_proportions_3.jpg` for bodies/faces and real garment refs (`S118/refs/polo/ref_polo_2_*.jpg`, `refs/coat/ref_coat_1.jpg`, `refs/tops/`). `ref_body_female_clothed.jpeg` and `ref_body_male_clothed.jpeg` govern silhouette/layering ideas only (rendered at MetaHuman realism). `ref_model_garment_zombies.png` governs occupation/silhouette variety and gore readability at MetaHuman fidelity.
  - *Bodies, faces & skin (`4A–7A, 8B`):* 1 Female + 1 Male MetaHuman base on disk with runtime body morphs / 4 everyday build presets per sex (slim, average, athletic/stocky, slightly heavy). Legacy Blender standard bodies (`S098`) are retired/archived. Hybrid face variety: 3–4 baked MetaHuman DNA face presets per sex (6–8 total, keeping U6) + subtle runtime morphs (`S108`: jaw, nose, brow/cheek, eye spacing). Skin (`8B`): slightly smoother, cleaner skin shader on the same MetaHuman mesh, with dirt and blood overlays only.
  - *Hair (`9`):* "Find a better hair solution." Research a better approach before committing (see 5.21: a mesh that responds to length, not blocky, not static, neither too detailed).
  - *Garments & layers (`10A–13A`):* 5 modular slots — Inner Top, Outer Layer (absent -> Polo per 5.25), Bottoms, Footwear, Headwear/Accessories — with automatic skin and under-layer hiding (retiring `OverJeans2`/`Under2` duplicates). Roster: Inner (Crew Tee, Long-Sleeve Henley, Button Flannel), Standalone (Knit Polo), Outer (White Wool Overcoat, Work/Utility Jacket, Leather Jacket, Hoodie), Bottoms (Straight Jeans, Work/Cargo Trousers, Fitted Leggings/Skinny Pants F, Pleated/A-Line Skirt F), Footwear (Laced Combat/Work Boots, High-Top Sneakers), Accessories (trouser belt + knit beanie; bags wait for `S053`). Keep neutral fabric materials (`fabrics_4x2.png` + `UMAFabricData`); rebuild garment meshes cleanly under the new authoring + Mutable pipeline.
  - *Authoring, Mutable & cloth tiers (`14A–17A`):* Runtime assembly on **UE 5.8 Mutable (`S127`)** (merged 1–2 draw calls, auto skin-hiding, morph fit, wear/blood/tear masks). Stop hand-coding garment vertex equations in Python `bmesh`; author clean pattern-draped garments in Blender (2D sewing patterns, cloth drape, quad retopo, sculpted folds/collars/hardware, baked Normal/AO) stored in `/Game/Authored/` (Git LFS). Cloth tiers: Tier 1 fitted/semi-fitted = clean skinning now, then UE 5.8 ML Deformer via NNE (<0.2 ms); Tier 2 hero flowing coat (white wool overcoat) = Chaos Cloth at LOD0 (<12–15 m), falling back to skinned/ML Deformer at LOD1+; Tier 3 zombies = zero cloth physics, Mutable masked tears + bone-driven tattered strips only. Drop NeDO from the character pipeline (keep `models\nedo\` untouched on disk; `S129` stays in Track B R&D).
  - *Zombies (`18A–21A`):* Same Mutable MetaHuman bases (pale/necrotic skin, sunken/wounded face overlays, gaunt morph) wearing torn/stained survivor wardrobe + 3–4 occupation sets (office/suit, work/hi-vis vest, police/security, medical scrubs). 5 primary dismemberment detach points (Head, L/R Arm, L/R Leg) with bloody flesh + exposed-bone stump caps and automatic sleeve/trouser-leg truncation. "Skeleton underneath" (`4.6`) via Mutable localized exposed-bone wound slots (ribcage, forearm/shin, jaw/cheek) + stump caps (no full nested skeleton). Zone-based Mutable/shader tearing & blood masks + optional bone-driven tattered hem strips.
  - *Budgets (`22A–24A`, overrides 5.19's 200k and 5.3):* Hold 60 FPS on the dev laptop (SM5 + TAA/DLSS) with 3 survivors + 20 active zombies while scaling cleanly to SM6/2027–2028 GPUs. Playable survivor: **LOD0 60–80k tris**, LOD1 ~30k, LOD2 ~12k, LOD3 ~5k, **1–2 draw calls** via Mutable (optional 150–200k only in the New Game close-up). Zombie: **LOD0 18–25k tris**, LOD1 ~9k, LOD2 ~4k, LOD3 ~1.5k, **1 draw call** via Mutable. Ceiling: **<= 5.5 ms GPU + <= 3.0 ms CPU** total for 3 survivors + 20 zombies at 1080p SM5, gated via `walk.py` / Unreal Insights.
  - *Sequencing (`25A, 26A`):* Milestone 1 = UE 5.8 Mutable Pilot (`S127`) on 1F+1M MetaHuman with 1 complete hero outfit (Knit Polo, Straight Jeans + belt, Laced Combat Boots, White Wool Overcoat) + smoother skin shader (`8B`) + skin hiding + wear/tear masks + LODs + draw-call/FPS gate. Run `S119` melee poses and `S109` hair research in parallel; then full wardrobe, hybrid faces/morphs (`S108`), and zombies (`S045`/`S047`).
- **5.35** Faces and hair: "Meta Human faces stay, they're good, except hair." The dice survivors wear Astra's parametric hair and the wave-2 bodies under the MetaHuman face (12-14).
- **5.36** Clothes: "What's mutable for you? For me it's a cloth that refits any character [...] if the clothes currently don't fit because the mutables were from the other bodies, then we tweak the mutables." Nez remodels the clothes; Astra refits; until then survivors wear no garments (MA.WearClothes 0). (12-14)
- **5.37** Cloth simulation: "We'll run NeDo." (12-14; models/nedo stays)

## 6 · World and looks

- **6.1** "I'll leave textures for the end, for now only grey 3D models" (12-05)
- **6.2** "I'd like the game to launch at night, with lamps on, and fire the guns." (12-05)
- **6.3** "we need at least winter, raining, sunny, dew, sunrise and sunshine." (12-03)
- **6.4** "Vegetation, grass, trees, should be generated together with the city, but allow wind
  movement/animation." (12-05)
- **6.5** "City outskirts, mountains, forests, cabins in the woods." (12-05)
- **6.6** "Beaches, sand, ocean, rivers." and "Farms, farm props, etc." (12-05)
- **6.7** Fire escapes "should be to the sides of the buildings, not on top of doors, neither facing the street." (12-03)
- **6.8** Shop name boards: "remove them all" (12-03)
- **6.9** "we'll start physics and textures from scratch." No workarounds ported from the old engine. (12-05)
- **6.10** "Lightning and reflections, NVidia support." (12-05)
- **6.11** "some guns shall have metal parts, you'll have to guarantee a bit of reflection." (12-03)
- **6.12** Night interiors look like `library/references/ref_ambience_night_inside_1.png` and `_2.png`: "Ensure it works until
  it fills the interior spec for light levels." (12-06) Mostly black rooms, a few pools of light with a fast falloff, light
  falling through windows, grimy surfaces. Measured on the two references: median brightness 0.03 and 0.06 (of 1), 62 to
  80% of pixels under 0.1, 5 to 14% over 0.5.

- **6.13** Rain at the start: "When I start the game right, rain on for now." (12-07) The street starts with rain at 1.0;
  `-MARain=<0..1>` or the console's `NightRain.Rain <0..1>` change it. The checks and the picture runs of the reports start
  dry, so their pictures stay comparable.
- **6.14** The flashlight: "try to match flashlight references, we'll need a flashlight model too in the same style as the
  guns, 3 colours though." (12-07) The references are 6.12's two interior pictures: a narrow beam, a bright pool, the rest
  of the room near black. Key F (console `MA.Flashlight 0|1`) lights it; the model is built with the guns' kit in black,
  olive and orange (`tools/P245_Lighting_WaveTwo/flashlight/`). Beam tuned to the 6.12 numbers.
  Nez · 12-07 on the beam: "too narrow" at 18 degrees; of 28, 38 and 50 degrees: "Good, we'll keep lvl 2 of spread." The
  beam is 38 degrees (14 inner), 9 candelas. Darkness levels: "I prefer 3 full black, but some rays of light should get in":
  the black level lets in rays through the nearest windows; a room with no light at all is `DarkSkyLeak 0`,
  `DarkShaftCandelas 0`.

- **6.15** "Put a task to tweak the corridor and door width by about 10-15% when we next touch the city render." (12-07)
  Nez · 12-11: "Corridors and doors 12% wider." Corridors widen from `1.4 m` to `1.57 m` and interior/entry doors widen `+12%` in `S106` / `S132` polish.

- **6.16** "There shall exist no lamps that follows the player, that would kill the entire game proposal." (12-07) The rig's
  eye fill and ceiling lamp that followed the player indoors are removed (`FillCandelas`, `IndoorLampCandelas`). What lights a
  room is the world's: street light through windows, a room's own fixtures, the flashlight in the hand. Only the gun's and the
  arms' own fills stay: they sit on their own lighting channels and light nothing but the gun and the arms.
- **6.17** Flicker for survivors' rooms: "Failing, not all rooms or lamps though." (12-07) The `failing` profile (mostly on, a
  buzz of dips), on some rooms and some lamps, not on every one.
- **6.18** "With it is, this is lightning verification wave 1, we might carry wave two but for now it's fine." (12-07) The
  night interiors, flashlight, windows, rain and gun lighting as they stand are lighting wave 1, passed, including the warm
  street light through windows (`DarkShaftWarm 1`, `DarkShaftCandelas 12`; 6 since 6.26). Anything
  better is a `#wave2` item that names this one and builds beside it (CLAUDE.md, Waves).
- **6.19** Props to fill a room: "pick a furniture reference, the most room complete one, and dispatch a sub account sonnet xhigh agent to
  create the props, detailed ones, for now just grey models. We'll use to fill a room internally and level up those light analyses from
  before. As well as testing the future inventory and looting system." (12-07) The reference is `library/references/ref_furniture_4.jpg`.
  Lootable props are made in pairs: "If it makes sense for it to be lootable, like a cabinet, a shelf, a freeze, then the props must
  be doubled, if there's something inside it shall be closed, if it's empty it shall be open, a door, missing boxes, books or whatever.
  Like in 7DTD looting." The closed one is the full container, the open one the same piece looted. A prop that cannot be looted is one model.

- **6.20, 6.21** Shader Model 6, for virtual shadows: not the default, for its speed (6.27, 6.28).
- **6.22** The lighting comparisons: "The idea is that we actually go back to our comparisons. We save this routine and
  it's subroutines for future runs and delete the existing light routines. We also create a definition of which settings
  were choosen. The pkayer won't be able to change much of the brightness." (12-08) Set up on Shader Model 6, on a floor
  that fills the spec, with the living room furniture rendered in it. Inside: lights on, 3 temperatures; lights off, 3
  brightnesses; the flashlight down a corridor, 3 apertures; the same corridor with one of its rooms lit and the door
  open ("Not sure what to vary"); light from outside into a dark room, how much the glass lets in, dispersion. Outside:
  lights on, 3 temperatures; lights off, 3 brightnesses; the flashlight into a gulley, the aperture chosen above. They
  are `tools/P245_Lighting_WaveThree/lighting/` (floor: the first of b2611080; picked for the lit room: its lamp's strength, with and
  without the flashlight). The chosen settings are `[MALighting.Chosen]` in `unreal/Config/DefaultGame.ini`, which the
  game starts with; the player has no brightness control.
- **6.23** "I'd rather have lower resolution and lower triangles but good AA and VXF than the other way around." (12-08)
  And: "there's a lot to do in the models themselves." Clean edges and effects come before pixels and triangle counts.
  `tools/P245_Lighting_WaveThree/lighting/sharp_aa_resolution.txt` is the comparison to pick the smoothing and resolution from. And:
  "You forgot to measure FPS in the AA analysis, carry the subroutine again measuring it, take pictures and walk
  around." (12-08) It is walked: a test copy of the packaged game, once per setting, the frame rate measured while the
  player walks the street and the furnished floor (`tools/unreal/walk.py`).
- **6.24** "You may try a kitchen or bedroom. References for those already exist btw." (12-08) A kitchen and a bedroom on
  the living room's floor are furnished beside it, from S107's batches 4 to 8. References: `ref_furniture_2.jpg` (bedroom),
  `ref_furniture_5.jpg` and `_7.jpg` (kitchen), in `library/references`.
- **6.25** "We have to ensure all props of ref_furniture_ are in, and that storage ones have both versions, open and
  closed, which will change in-game when searched, a visual aid that it has been looted." (12-08) Storage is placed shut
  and full; **E** searches the one in front and it shows its open, empty model (S115, `Loot.cpp`). What is left to model
  is `tools/P168_Props_WaveThree/props/batches.py`. A piece that differs only in colour or a little in shape from one already made counts as in.
- **6.26** The picks on Shader Model 6, in the order of the sheets: "2700K" (lamps inside), "-1 STOP" (dark
  inside), "38 Degrees" (flashlight), "Bright" (a lit room's lamp), "Little 6 cd" (light from the windows),
  "2700K (not in the picture, 2200K too yellow)" (street lamps), "-1 STOP outside as well" (12-08). They are in
  `[MALighting.Chosen]`. Not said: window light sharp or spread, which stays as it was.
- **6.27** After the street walked at 64 FPS on Shader Model 5 and 24 on 6: "Whoa that's good enough, so we can change
  AA in-game? Implement that and we'll stop these analyses." (12-08) The project is back on Shader Model 5 with S114's
  settings. The player picks the smoothing (Off, FXAA, TAA, TSR) and the render scale on the options page (1.11),
  which settles 6.23's comparison. No more lighting or speed comparisons unless Nez asks.
- **6.28** "Can't we switch in-game too? Per client." (12-08, of Shader Model 6.) The options page's Lighting, SM5 or
  SM6, turns Lumen and virtual shadows off or on at once, kept per PC. SM5 is the default. The shader model itself is
  fixed at startup, so a PC that can runs 6 either way; one that cannot has no such line. Walking the street on this
  laptop: about 62 FPS on SM5, 29 on SM6.
- **6.29** Barkhead Wave 2 city (`S132` + `S106`, 12-11): "No railings: in the water the player drowns or swims"; "Light the military
  outpost gate only. The farms stay dark"; "Fix the black map edge and the rain coverage now"; "Corridors and doors
  12% wider." City performance analysis, benchmarks, and 60 FPS tuning are deferred (**not now, later**). Town scale
  (`1.50 m/px`) stays pending playtest; after characters (`S118`/`S119`), next priority is zombies (`S045`/`S128`).
- **6.30** Furniture textures, wave 2 (`S133`, 12-11, naming S107): "handles textures across all furniture models we have. I remember
  their render in-game was very bad compared to the pictures sent to me." This is the time 6.1 left textures for, for the furniture
  only. Wave 1's flat grey stays (rooms.py's `GREY`; the console's `MA.PropTex 0` puts it back); wave 2 is six shared tiling
  surfaces (wood, fabric, paper, metal, plastic, enamel; neutral, worn, slightly dirty per 6.12) in material instances
  `/Game/Props/Materials/MP2_<slot>`, on the props' own UVs (metres) rather than triplanar, with no unique texture per prop. The
  causes and the pictures are in `work/gated/props_textures/report.md`.
- **6.31** Interiors: "on hold until building definitions, it'll follow the same as houses, kitchen? kitchen furniture. bedroom? bedroom furniture. So on." (12-14)
- **6.32** City: "Fully generated, I'll run the dice multiple times and we'll weight the city producer." (12-14) P204/P205 aim at a generated city from a seed, tuned by weighting.
- **6.33** Vehicles: "Loot and drive." (12-14) Doors, trunks and driving are planned.
- **6.34** Test space: "I've asked for a sunny test place before, or a dev space in settings, for tweaking the weather and conditions." (12-14) The red night of the new-game screen is not a review light.

## 7 · How the work goes

- **7.1** "I'll always specify what's the next task" (12-05)
- **7.2** "Work is not supposed to stall from now on, I'll be fully commanding it." (12-05)
- **7.3** "many things will get ready before say textures, we might even play with everything grey if it means it's
  good to play." The sequences are sketches, not a fixed order. (12-05)
- **7.4** "walking around and feel UE for the first time, then implement the zombies with variants and bites, then some
  more visual effects, then bring back guns." (12-05)
- **7.5** "if something ships now it's wave one" A better version later is wave two. (12-05)
- **7.6** "I'll mostly look at pictures and recordings" and "Playing is less often." No VERIFY checks. (12-05)
- **7.7** "you'll run, build, and I just execute the shortcut or executable." (12-05)
- **7.8** "I want a single tree." (12-05) How it works now: 7.13 and 7.14.
- **7.9** "game assets must be in source code, game or assets" (12-06)
- **7.10** "library/references shall remain user only, not a dump for other stuff" (12-05) "get briefs out of
  references" "maybe in library as prompts." (12-06)
- **7.11** "Do not delete files from 5/12 and 6/12 though." (12-06, said of the clean-up of old folders)
- **7.12** "it cannot exist more than a single tree in .worktrees, agents that are working on the same files should
  keep a contract between them." (12-06)
- **7.13** "The tree is where they work, main is where I execute to play and must be error-free, bug-free would be too
  much to ask since it's my task to verify functionality in-game." (12-06)
- **7.14** "New trees stay in .worktree" "If you are working on a .worktrees subbranch you finish and commit to the
  game src code." "If you finished the task and it's tests, and they are in one of those branches, delete after
  pushing to the executable official main." (12-06)
- **7.15** "Edit CLAUDE.md to launch these kind of windows so I can see it working." Unreal runs open the editor
  window, so Nez can watch. (12-06)

- **7.16** "We'll maintain a single chat until Wednesday or something, my sub account is near the weekly." (12-07) Until
  about Wednesday 12-09 the work runs in this one chat: no worker threads, no extra sessions.

- **7.17** "Keep all routines Nx2." (12-07) Every view routine's picture is N columns by two rows (levels 3x2, ambience 4x2,
  window 3x2; the comparisons of 6.22 are all 3x2). And on the window routine: "You may turn off internal light for that room." The window views set
  `RoomCandelas` (the lamp the rig puts in each lit window) to 0, so only the street lights it.
- **7.18** "You may send like just 3 props now. [...] That account is low on weekly so we'll check how much it takes for the 3 props and send more 3
  until it completes a room set." (12-07) The props (S107) go to an agent on the sub account, Sonnet at xhigh, three props at a time; what a
  batch costs is checked before the next one is sent. This one agent is the exception to 7.16.

- **7.19** "Do that, keep the editor open, change the routine so that is standard." (12-07) One Unreal editor stays open and
  takes the picture and light scripts (`tools/unreal/live.py`), instead of a new start for each.
- **7.20** "Ensure you maximize the screen when testing and it actually shows up in the monitor." (12-08) Test and
  picture runs open full screen and in front; each says whether the monitor shows it (`tools/unreal/window.py`).
- **7.21** "Let's assume it can do 3 per 1%, and keep a margin, pick 15 props not done yet and send off 3 per sub models,
  Sonnet High, 5 of them." (12-08) Five agents at once on the sub account, three props each (S107 batches 4 to 8: kitchen,
  dining, bedroom, bathroom, living room); another exception to 7.16.
- **7.22** "Send off another batch of props, and ensure the references have the crosses, as we did to the previous ones."
  (12-08) Batch 9: kitchen sink unit, washing machine, filing cabinet. Each furniture reference has a copy with a red X
  on what is already modelled, `work/gated/S107/ref_done_<n>.png` (reference 4's is `ref_done.png`). A new batch is
  given these copies, and they are crossed again when it lands.
- **7.23** The route check (`-Check`): "It should be something like very rare imo" (12-08). It runs only before work goes
  into `main`, and only when that work changes what it walks.
- **7.24** "We shall keep only one tree, remember that. No multiple duplicates of main, in fact if main is pushed it should
  be a single tree in my computer, that runs the game and gets developed, no project tree should exist outside/Make Alive"
  (12-09) One copy of the project, the main folder on `main`: it is built, developed, run and packaged there. No
  `.worktrees` tree, no copy elsewhere. This replaces 7.12 to 7.14's trees (the contract between agents on the same files stays).
- **7.25** "You only delegate to sub via CLI what I say." (12-10) A job goes to a `claude` task only when Nez names it; the chat does the rest itself.

## 8 · Open questions

- **8.3** The woman's head: by height the references' heads are not smaller than ours. Picked meanwhile: the size
  stays.
- **8.4** The woman's widths. Picked meanwhile: the reference's, measured from the front; the hips are a guess.
- **8.5** Skin feel. Settled in 5.34 (`8B`, 12-11): slightly smoother, cleaner skin shader on the same MetaHuman mesh, with dirt and blood overlays only.
- **8.6** The group of three in co-op: how to balance it (2.11, 3.2, 3.3). Later.
