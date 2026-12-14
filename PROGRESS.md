# Make Alive · Progress

A checklist, nothing else. Decisions, Nez's words and open questions go in `SPECS.md`; how the code works goes in
`CLAUDE.md`; reports and pictures go in `library/gated/<item>/`.

- Update this file on every task. Item: `### [ ] N.M.K · name` (`[~]` started, `[x]` done), then `> id | needs | size | tags`.
- Detail: `- [ ] N.M.K.D · text`. No notes, quotes or history. Every item has a wave tag.
- A new id is the highest one plus one. Ids never change.

**Now:** Gate 1 committed (P031 placements, B001 window light, Wave 3 tee/henley/cargo/leggings/skirt/sneakers, zombie data + pool subsystem + gaunt body, wounds, stumps; first compile of P035/P043 passes). Next: P036 zombie skin, P039-P041 outfits, P160-P162 jackets/flannel/hoodie rework, then Milestone 1 of characters (`S127`). Barkhead Wave 2 city stays for Nez's playtest. 

# 1 · Track A: Core Game

## 1.1 · Structural recovery
### [x] 1.1.1 · Clean PROGRESS.md and drop legacy Godot leftovers
> id: S120 | needs: none | size: S | tags: #tooling #wave1
### [x] 1.1.2 · `/Game/Authored/` and Git LFS content split
> id: S121 | needs: none | size: S | tags: #ue5 #tooling #wave1
### [x] 1.1.3 · `UMAOptionsSubsystem` and replicated `ALootContainer`
> id: S122 | needs: none | size: M | tags: #ue5 #multiplayer #wave1
### [x] 1.1.4 · Hybrid `UPrimaryDataAsset` schemas
> id: S123 | needs: none | size: S | tags: #ue5 #data #wave1
- [x] 1.1.4.1 · 26 authored `UPrimaryDataAsset`s in `/Game/Authored/Data/` (2 survivor presets, 9 weapons, 10 fabrics, 5 loot tables) wired into `Dice`, `Fabric`, `MASurvivorAttributes`, `NightJoin`/`NightGuns`, `Loot`, `MASurvivorCharacter`, and `rooms.py` (`#wave1`)
### [x] 1.1.5 · `MakeAliveAutomation` plugin decoupling
> id: S124 | needs: none | size: M | tags: #ue5 #tooling #wave1
### [x] 1.1.6 · One multiplayer-first `ASurvivorCharacter`: GAS, `Possess()` switching, `AIController`
> id: S125 | needs: S122, S123 | size: L | tags: #ue5 #player #multiplayer #wave1
### [x] 1.1.7 · Minimal replicated inventory and survival HUD
> id: S126 | needs: S122, S123, S125 | size: M | tags: #ue5 #ui #multiplayer #wave1

## 1.2 · Active UE 5.8 gameplay and polish
### [~] 1.2.1 · Unreal, Blender MCP and voices set up
> id: S037 | needs: none | size: M | tags: #ue5 #setup #wave1
### [~] 1.2.2 · City generator and buildings in Unreal, grey, no VFX
> id: S039 | needs: none | size: L | tags: #ue5 #buildings #wave1
### [x] 1.2.3 · Stairs and fire escapes walk to the roof
> id: S101 | needs: none | size: M | tags: #ue5 #player #buildings #wave1
### [ ] 1.2.4 · Upper floors, rendered and walkable
> id: S102 | needs: S101 | size: M | tags: #ue5 #buildings #wave1
### [x] 1.2.5 · Corridors and doors 10 to 15% different in width, at the next city render (SPECS 6.15)
> id: S106 | needs: S039 | size: S | tags: #buildings #render #wave1
### [~] 1.2.6 · New Game and Load Game
> id: S028 | needs: none | size: S | tags: #menu #survivors #wave1
- [ ] 1.2.6.1 · Load Game lists the saved games and starts the street with the one picked (SPECS 2.3)
### [~] 1.2.7 · Switching survivors with TAB; the camera move between them comes later
> id: S031 | needs: none | size: M | tags: #survivors #player #wave1
### [x] 1.2.8 · Third person, State of Decay 2's way
> id: S112 | needs: none | size: M | tags: #ue5 #player #wave2
### [x] 1.2.9 · Standard survivors, one mesh, three detail levels (retired per SPECS 5.34: MetaHumans are the single base)
> id: S098 | needs: none | size: L | tags: #survivors #models #wave3
### [~] 1.2.10 · MetaHuman hero at the reference's level
> id: S099 | needs: none | size: L | tags: #survivors #ue5 #wave4
- [ ] 1.2.10.1 · Game LODs and card hair, sheet beside the reference, GPU frame time, report of what is missing
### [~] 1.2.11 · Clothes and apocalypse wear, sewn; `wear` on clothes, skin and hair still to do in Unreal
> id: S100 | needs: S099 | size: L | tags: #survivors #ue5 #wave4
### [x] 1.2.12 · Rolling a survivor at runtime (the New Game dice)
> id: S104 | needs: S099 | size: M | tags: #survivors #ue5 #wave1
### [x] 1.2.13 · The male character, and men in the New Game roll
> id: S117 | needs: S104 | size: M | tags: #survivors #ue5 #wave1
### [ ] 1.2.14 · Shape controls for rolled survivors: weight, jaw, nose, eye spacing
> id: S108 | needs: S104 | size: L | tags: #survivors #ue5 #wave2
### [~] 1.2.15 · Hair made fast: a mesh whose length is a value
> id: S109 | needs: S104 | size: M | tags: #survivors #hair #wave2
- [x] 1.2.15.1 · Research hair solutions beyond plain cards/strands in UE 5.8 (`SPECS 5.21, 5.34`) -> `library/gated/characters/hair_research/report.md`
### [~] 1.2.16 · Survivor clothes, wave 2: fabrics, construction, wear
> id: S118 | needs: S100, S104, S117 | size: L | tags: #survivors #ue5 #wave2
- [x] 1.2.16.1 · Fabrics and neutral palettes
- [~] 1.2.16.2 · Jeans done, work trousers to do; tee, henley, flannel and polo wait for Nez's pass
- [~] 1.2.16.3 · Outer layers: long white wool overcoat (SPECS 5.26, 5.33), jackets, hoodie, walk-and-jog GIF
- [ ] 1.2.16.4 · Boots, belt, hardware; wear, dirt and wetness; then into the dice with LODs and skin hiding
- [ ] 1.2.16.5 · Torn and cut cloth: lost limbs take their cloth, zombies spawn torn and bloody (SPECS 5.22)
- [ ] 1.2.16.6 · Cloth test, coat as-is against Chaos Cloth, when Nez is home (SPECS 5.27, 5.28)
### [~] 1.2.17 · Survivor poses for the New Game screen
> id: S119 | needs: S104 | size: M | tags: #survivors #ue5 #wave1
- [ ] 1.2.17.1 · Melee poses 11 to 20: Nez picks, then into the game; gun and bare-handed poses are #wave2 (SPECS 2.14)
### [~] 1.2.18 · Room furniture, grey, with lootable pairs
> id: S107 | needs: none | size: L | tags: #props #blender #wave1
- [x] 1.2.18.1 · Batches 1 to 19 and 22; searching storage with E (S115); a room filled in Unreal
- [ ] 1.2.18.2 · Batches 20, 21 and 23 to 30, until every prop of `ref_furniture_1..13` is in (SPECS 6.25)
### [ ] 1.2.19 · Guns, wave two: compact, assault rifles, shotguns, sniper rifles
> id: S076 | needs: none | size: L | tags: #guns #models #wave2
### [ ] 1.2.20 · Melee weapons
> id: S080 | needs: none | size: M | tags: #guns #models #wave1
### [ ] 1.2.21 · Silencers and ammo
> id: S081 | needs: none | size: M | tags: #guns #models #wave1
### [~] 1.2.22 · Night lighting (`MALighting`)
> id: S089 | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.23 · Sound reverberation (`StreetAcoustics`, not joined to the game)
> id: S090 | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.24 · Scopes (`MakeAliveScope`)
> id: S091 | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.25 · Reflections and glass (`NightGlass`)
> id: S092 | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.26 · Ground water (`GroundWater`)
> id: S093 | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.27 · Rain (`NightRain`)
> id: S094 | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.28 · Working guns (`NightGuns`)
> id: S095 | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.29 · Gun sounds (`GunSounds`)
> id: S096 | needs: none | size: M | tags: #ue5 #wave1
### [ ] 1.2.30 · Night game packed: lamps on, guns firing
> id: S097 | needs: none | size: L | tags: #ue5 #wave1
### [~] 1.2.31 · Flashlight and night interiors (lighting wave 1 passed, SPECS 6.18)
> id: S105 | needs: none | size: M | tags: #render #ue5 #wave1
- [ ] 1.2.31.1 · Flashlight as a pick-up item; grimy rooms; a few fixtures, some `failing` (SPECS 6.17)
### [~] 1.2.32 · Virtual shadows and Lumen, SM6 on the options page; not yet in Nez's game (SPECS 6.28)
> id: S111 | needs: S105 | size: S | tags: #render #ue5 #wave2
### [x] 1.2.33 · Where the frame time goes, in the packaged game
> id: S113 | needs: S112 | size: S | tags: #render #ue5 #wave1
### [~] 1.2.34 · 60 FPS in the street
> id: S114 | needs: S113 | size: M | tags: #render #ue5 #wave2
- [ ] 1.2.34.1 · Nez passes the look; measured with a crowd, indoors, firing and hot
### [~] 1.2.35 · Settings page on Esc; camera, time of day and reset still to do
> id: S005 | needs: none | size: M | tags: #player #ui #wave1
### [~] 1.2.36 · NVIDIA DLSS; Nez still to try each mode on the laptop
> id: S116 | needs: S005 | size: S | tags: #render #ui #wave1
### [ ] 1.2.37 · Furniture textures, wave 2 (beside S107's grey wave 1; `MA.PropTex 0` puts it back)
> id: S133 | needs: S107 | size: M | tags: #props #textures #wave2
- [ ] 1.2.37.1 · Why the furniture looks worse in the game than in the Blender pictures (`library/gated/props_textures/report.md`)
- [ ] 1.2.37.2 · Six tiling surfaces (wood, fabric, paper, metal, plastic, enamel) and `/Game/Props/Materials/MP2_*`
- [ ] 1.2.37.3 · On all 107 props, closed and open pairs; in-game before/after sheet and close-ups for Nez

## 1.3 · Next wave: clothing (Mutable) and zombies (Mass Entity)
### [~] 1.3.1 · Survivor clothing on Mutable: merged, swappable, tearable
> id: S127 | needs: S118 | size: L | tags: #survivors #ue5 #wave3
- [ ] 1.3.1.1 · M1: Enable UE 5.8 `Mutable` plugin, `CO_Survivor_Pilot` on 1F+1M MetaHuman, skin hiding, tear/wear masks, smoother skin shader (`8B`), 1–2 draw calls
- [ ] 1.3.1.2 · M1: Pattern-draped hero pilot outfit in `/Game/Authored/` (Knit Polo, White Wool Overcoat, Straight Jeans + belt, Laced Combat Boots, LOD0–3, dismemberment tear zones)
- [ ] 1.3.1.3 · M1: In-game MetaHuman verification sheets in `library/gated/characters/M1_pilot/`, triangle (60–80k LOD0), draw-call & GPU/CPU frame-time gate
- [ ] 1.3.1.4 · M2: Full Wave 3 survivor roster (Crew Tee, Henley, Flannel, Work Jacket, Leather Jacket, Hoodie, Work Trousers, Leggings, Skirt, High-Top Sneakers, Knit Beanie)
- [ ] 1.3.1.5 · M3: Hybrid faces (3–4 DNA presets/sex) + body/face morphs (`S108`) + Tier 1 ML Deformer (NNE) & Tier 2 Chaos Cloth LOD0 coat
### [ ] 1.3.2 · Zombie models on the survivors' bodies (SPECS 4.5)
> id: S045 | needs: S118 | size: L | tags: #zombies #models #wave1
### [ ] 1.3.3 · Zombie variants: male, female, skeleton, wounds, cuts, outfits (SPECS 4.6)
> id: S047 | needs: S045 | size: L | tags: #zombies #models #wave1
### [ ] 1.3.4 · Zombie crowds on Mass Entity: 20 at 60 FPS (SPECS 4.1)
> id: S128 | needs: S045 | size: L | tags: #zombies #ue5 #performance #wave1
### [ ] 1.3.5 · Zombie AI: hearing, anger and cool-down (SPECS 4.1, 4.2, 4.9)
> id: S052 | needs: S128 | size: L | tags: #zombies #ai #wave1
### [ ] 1.3.6 · Player HUD and inventory, Minecraft-style item swap (SPECS 4.8)
> id: S053 | needs: S126 | size: L | tags: #ue5 #ui #wave1
### [ ] 1.3.7 · Zombie animations
> id: S054 | needs: S045 | size: L | tags: #zombies #ue5 #wave1
### [ ] 1.3.8 · Dismemberment, blood and gore; hit staggers and ragdolls (SPECS 4.7)
> id: S055 | needs: S047, S054 | size: L | tags: #zombies #ue5 #wave1
### [ ] 1.3.9 · Survivor dialogues and groups
> id: S056 | needs: S125 | size: L | tags: #survivors #ai #wave1
- [ ] 1.3.9.1 · The others live on their own and help fight; right-click to talk or say follow me (SPECS 2.7, 2.8)
### [ ] 1.3.10 · Materials, textures and colours
> id: S048 | needs: none | size: L | tags: #render #materials #wave1
### [ ] 1.3.11 · Weather, fog, particles and water (SPECS 6.3)
> id: S050 | needs: none | size: L | tags: #world #render #wave1
### [ ] 1.3.12 · Vegetation and ground, moving with the wind (SPECS 6.4)
> id: S051 | needs: S050 | size: L | tags: #world #wave1
### [ ] 1.3.13 · City outskirts
> id: S057 | needs: S051 | size: L | tags: #world #wave1
### [ ] 1.3.14 · Beaches and water bodies
> id: S058 | needs: S057 | size: L | tags: #world #wave1
### [ ] 1.3.15 · Farms
> id: S059 | needs: S057 | size: L | tags: #world #wave1
### [ ] 1.3.16 · Map creation
> id: S060 | needs: S057 | size: L | tags: #world #wave1
### [x] 1.3.17 · Barkhead full-topology city draft, Wave 2 archetype city, S051 HISM forest & Wave 3 provisions
> id: S132 | needs: S051, S057 | size: L | tags: #world #buildings #ue5 #wave2
### [~] 1.3.18 · Survivor minds: psychological archetypes and backgrounds (SPECS 2.15)
> id: S134 | needs: S056, S131 | size: L | tags: #survivors #ai #audio #wave2
- [x] 1.3.18.1 · Backgrounds and profiles (archetype, neuroticism, defence, id/ego/superego, mantra, shadow wound) for the 20 voice personas
- [ ] 1.3.18.2 · Persona data asset fed from the voice catalogues (P215)
- [ ] 1.3.18.3 · Rolled personas for new survivors and stray NPCs, shown on the TAB card (P216)
- [ ] 1.3.18.4 · Stress, panic and morale driven by the profile (P217)
- [ ] 1.3.18.5 · Companion behaviour shaped by archetype (P219)
- [ ] 1.3.18.6 · Conversation and recruitment shaped by background and psychology (P220)

# 2 · Track B: R&D Lab

## 2.1 · Research sandbox, kept apart from the game
### [ ] 2.1.1 · Cloth: NeDO against the UE 5.8 ML Deformer via NNE (NeDO paused, SPECS 5.32)
> id: S129 | needs: none | size: M | tags: #research #wave1
### [ ] 2.1.2 · MegaLights with NRC and NTC: look and cost on the laptop
> id: S130 | needs: none | size: M | tags: #research #render #wave1
### [~] 2.1.3 · Offline TTS voice banks for survivor lines
> id: S131 | needs: S037 | size: M | tags: #research #audio #wave1
- [x] 2.1.3.1 · 20 survivor line catalogues (m1-m10, f1-f10) with backgrounds and psychological profiles (`tools/voices/`)
- [ ] 2.1.3.2 · Render the voice banks with the Qwen3-TTS pipeline
- [ ] 2.1.3.3 · Import the lines and play them as barks in game
