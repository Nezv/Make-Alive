# Make Alive Â· Progress

A checklist, nothing else. Decisions, Nez's words and open questions go in `SPECS.md`; how the code works goes in
`CLAUDE.md`; reports and pictures go in `library/gated/<item>/`.

- Update this file on every task. Item: `### [ ] N.M.K Â· name` (`[~]` started, `[x]` done), then `> id | needs | size | tags`.
- Detail: `- [ ] N.M.K.D Â· text`. No notes, quotes or history. Every item has a wave tag.
- A new item takes the next free `P###` of the plan (`library/prompts/WEEKLY_200_MASTER_PLAN.md`); the old `S###` ids stay as `(was S###)` and in `tools/id_aliases.json`. Ids never change.

**Now:** Gate 1 committed (P031 placements, B001 window light, Wave 3 tee/henley/cargo/leggings/skirt/sneakers, zombie data + pool subsystem + gaunt body, wounds, stumps; first compile of P035/P043 passes). Next: P036 zombie skin, P039-P041 outfits, P160-P162 jackets/flannel/hoodie rework, then Milestone 1 of characters (`P006`, was S127). Barkhead Wave 2 city stays for Nez's playtest. 

# 1 Â· Track A: Core Game

## 1.1 Â· Structural recovery
### [x] 1.1.1 Â· Clean PROGRESS.md and drop legacy Godot leftovers
> id: P234 (was S120) | needs: none | size: S | tags: #tooling #wave1
### [x] 1.1.2 Â· `/Game/Authored/` and Git LFS content split
> id: P235 (was S121) | needs: none | size: S | tags: #ue5 #tooling #wave1
### [x] 1.1.3 Â· `UMAOptionsSubsystem` and replicated `ALootContainer`
> id: P236 (was S122) | needs: none | size: M | tags: #ue5 #multiplayer #wave1
### [x] 1.1.4 Â· Hybrid `UPrimaryDataAsset` schemas
> id: P237 (was S123) | needs: none | size: S | tags: #ue5 #data #wave1
- [x] 1.1.4.1 Â· 26 authored `UPrimaryDataAsset`s in `/Game/Authored/Data/` (2 survivor presets, 9 weapons, 10 fabrics, 5 loot tables) wired into `Dice`, `Fabric`, `MASurvivorAttributes`, `NightJoin`/`NightGuns`, `Loot`, `MASurvivorCharacter`, and `rooms.py` (`#wave1`)
### [x] 1.1.5 Â· `MakeAliveAutomation` plugin decoupling
> id: P238 (was S124) | needs: none | size: M | tags: #ue5 #tooling #wave1
### [x] 1.1.6 Â· One multiplayer-first `ASurvivorCharacter`: GAS, `Possess()` switching, `AIController`
> id: P239 (was S125) | needs: P236, P237 | size: L | tags: #ue5 #player #multiplayer #wave1
### [x] 1.1.7 Â· Minimal replicated inventory and survival HUD
> id: P240 (was S126) | needs: P236, P237, P239 | size: M | tags: #ue5 #ui #multiplayer #wave1

## 1.2 Â· Active UE 5.8 gameplay and polish
### [~] 1.2.1 Â· Unreal, Blender MCP and voices set up
> id: P241 (was S037) | needs: none | size: M | tags: #ue5 #setup #wave1
### [~] 1.2.2 Â· City generator and buildings in Unreal, grey, no VFX
> id: P242 (was S039) | needs: none | size: L | tags: #ue5 #buildings #wave1
### [x] 1.2.3 Â· Stairs and fire escapes walk to the roof
> id: P243 (was S101) | needs: none | size: M | tags: #ue5 #player #buildings #wave1
### [ ] 1.2.4 Â· Upper floors, rendered and walkable
> id: P175 (was S102) | needs: P243 | size: M | tags: #ue5 #buildings #wave1
### [x] 1.2.5 Â· Corridors and doors 10 to 15% different in width, at the next city render (SPECS 6.15)
> id: P013 (was S106) | needs: P242 | size: S | tags: #buildings #render #wave1
### [~] 1.2.6 Â· New Game and Load Game
> id: P119 (was S028) | needs: none | size: S | tags: #menu #survivors #wave1
- [ ] 1.2.6.1 Â· Load Game lists the saved games and starts the street with the one picked (SPECS 2.3)
### [~] 1.2.7 Â· Switching survivors with TAB; the camera move between them comes later
> id: P085 (was S031) | needs: none | size: M | tags: #survivors #player #wave1
### [x] 1.2.8 Â· Third person, State of Decay 2's way
> id: P255 (was S112) | needs: none | size: M | tags: #ue5 #player #wave2
### [x] 1.2.9 Â· Standard survivors, one mesh, three detail levels (retired per SPECS 5.34: MetaHumans are the single base)
> id: P256 (was S098) | needs: none | size: L | tags: #survivors #models #wave3
### [~] 1.2.10 Â· MetaHuman hero at the reference's level
> id: P257 (was S099) | needs: none | size: L | tags: #survivors #ue5 #wave4
- [ ] 1.2.10.1 Â· Game LODs and card hair, sheet beside the reference, GPU frame time, report of what is missing
### [~] 1.2.11 Â· Clothes and apocalypse wear, sewn; `wear` on clothes, skin and hair still to do in Unreal
> id: P258 (was S100) | needs: P257 | size: L | tags: #survivors #ue5 #wave4
### [x] 1.2.12 Â· Rolling a survivor at runtime (the New Game dice)
> id: P259 (was S104) | needs: P257 | size: M | tags: #survivors #ue5 #wave1
### [x] 1.2.13 Â· The male character, and men in the New Game roll
> id: P260 (was S117) | needs: P259 | size: M | tags: #survivors #ue5 #wave1
### [ ] 1.2.14 Â· Shape controls for rolled survivors: weight, jaw, nose, eye spacing
> id: P166 (was S108) | needs: P259 | size: L | tags: #survivors #ue5 #wave2
### [~] 1.2.15 Â· Hair made fast: a mesh whose length is a value
> id: P155 (was S109) | needs: P259 | size: M | tags: #survivors #hair #wave2
- [x] 1.2.15.1 Â· Research hair solutions beyond plain cards/strands in UE 5.8 (`SPECS 5.21, 5.34`) -> `library/gated/characters/hair_research/report.md`
### [~] 1.2.16 Â· Survivor clothes, wave 2: fabrics, construction, wear
> id: P261 (was S118) | needs: P258, P259, P260 | size: L | tags: #survivors #ue5 #wave2
- [x] 1.2.16.1 Â· Fabrics and neutral palettes
- [~] 1.2.16.2 Â· Jeans done, work trousers to do; tee, henley, flannel and polo wait for Nez's pass
- [~] 1.2.16.3 Â· Outer layers: long white wool overcoat (SPECS 5.26, 5.33), jackets, hoodie, walk-and-jog GIF
- [ ] 1.2.16.4 Â· Boots, belt, hardware; wear, dirt and wetness; then into the dice with LODs and skin hiding
- [ ] 1.2.16.5 Â· Torn and cut cloth: lost limbs take their cloth, zombies spawn torn and bloody (SPECS 5.22)
- [ ] 1.2.16.6 Â· Cloth test, coat as-is against Chaos Cloth, when Nez is home (SPECS 5.27, 5.28)
### [~] 1.2.17 Â· Survivor poses for the New Game screen
> id: P010 (was S119) | needs: P259 | size: M | tags: #survivors #ue5 #wave1
- [ ] 1.2.17.1 Â· Melee poses 11 to 20: Nez picks, then into the game; gun and bare-handed poses are #wave2 (SPECS 2.14)
### [~] 1.2.18 Â· Room furniture, grey, with lootable pairs
> id: P168 (was S107) | needs: none | size: L | tags: #props #blender #wave1
- [x] 1.2.18.1 Â· Batches 1 to 19 and 22; searching storage with E (S115); a room filled in Unreal
- [ ] 1.2.18.2 Â· Batches 20, 21 and 23 to 30, until every prop of `ref_furniture_1..13` is in (SPECS 6.25)
### [ ] 1.2.19 Â· Guns, wave two: compact, assault rifles, shotguns, sniper rifles
> id: P102 (was S076) | needs: none | size: L | tags: #guns #models #wave2
### [~] 1.2.20 Â· Melee weapons
> id: P097 (was S080) | needs: none | size: M | tags: #guns #models #wave1
- [x] 1.2.20.1 · The survivor carries the melee component and the keys reach it (W001): left mouse/Q light attack with a weapon in hand, middle mouse/Alt shove, V cycles the eight melee weapons and back to bare hands
- [ ] 1.2.20.2 · A held weapon mesh to swing (the procedural arc swings until then) and one held-weapon state shared with the guns
### [ ] 1.2.21 Â· Silencers and ammo
> id: P098 (was S081) | needs: none | size: M | tags: #guns #models #wave1
### [~] 1.2.22 Â· Night lighting (`MALighting`)
> id: P245 (was S089) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.23 Â· Sound reverberation (`StreetAcoustics`, not joined to the game)
> id: P009 (was S090) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.24 Â· Scopes (`MakeAliveScope`)
> id: P252 (was S091) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.25 Â· Reflections and glass (`NightGlass`)
> id: P246 (was S092) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.26 Â· Ground water (`GroundWater`)
> id: P247 (was S093) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.27 Â· Rain (`NightRain`)
> id: P248 (was S094) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.28 Â· Working guns (`NightGuns`)
> id: P253 (was S095) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.29 Â· Gun sounds (`GunSounds`)
> id: P254 (was S096) | needs: none | size: M | tags: #ue5 #wave1
### [ ] 1.2.30 Â· Night game packed: lamps on, guns firing
> id: P249 (was S097) | needs: none | size: L | tags: #ue5 #wave1
### [~] 1.2.31 Â· Flashlight and night interiors (lighting wave 1 passed, SPECS 6.18)
> id: P250 (was S105) | needs: none | size: M | tags: #render #ue5 #wave1
- [ ] 1.2.31.1 Â· Flashlight as a pick-up item; grimy rooms; a few fixtures, some `failing` (SPECS 6.17)
### [~] 1.2.32 Â· Virtual shadows and Lumen, SM6 on the options page; not yet in Nez's game (SPECS 6.28)
> id: P251 (was S111) | needs: P250 | size: S | tags: #render #ue5 #wave2
### [x] 1.2.33 Â· Where the frame time goes, in the packaged game
> id: P263 (was S113) | needs: P255 | size: S | tags: #render #ue5 #wave1
### [~] 1.2.34 Â· 60 FPS in the street
> id: P264 (was S114) | needs: P263 | size: M | tags: #render #ue5 #wave2
- [ ] 1.2.34.1 Â· Nez passes the look; measured with a crowd, indoors, firing and hot
### [~] 1.2.35 Â· Settings page on Esc; time of day still to do
> id: P120 (was S005) | needs: none | size: M | tags: #player #ui #wave1
- [x] 1.2.35.1 · Reset defaults and the extra tabs (P120); the camera reads the choices (W001): Third-Person FOV for the walking view, aim shoulder flips the offset, mouse sensitivity and invert Y, live from the page
- [ ] 1.2.35.2 · Time of day wired to the street (P178 weather); the audio volumes need a sound mix
### [~] 1.2.36 Â· NVIDIA DLSS; Nez still to try each mode on the laptop
> id: P265 (was S116) | needs: P120 | size: S | tags: #render #ui #wave1
### [ ] 1.2.37 Â· Furniture textures, wave 2 (beside S107's grey wave 1; `MA.PropTex 0` puts it back)
> id: P007 (was S133) | needs: P168 | size: M | tags: #props #textures #wave2
- [ ] 1.2.37.1 Â· Why the furniture looks worse in the game than in the Blender pictures (`library/gated/props_textures/report.md`)
- [ ] 1.2.37.2 Â· Six tiling surfaces (wood, fabric, paper, metal, plastic, enamel) and `/Game/Props/Materials/MP2_*`
- [ ] 1.2.37.3 Â· On all 107 props, closed and open pairs; in-game before/after sheet and close-ups for Nez
### [~] 1.2.38 Â· Stamina exertion economy and the Exhausted state
> id: P105 (was S135) | needs: P115 | size: S | tags: #ue5 #survivors #wave1
- [x] 1.2.38.1 Â· All exertion spends GAS Stamina: sprint 11/s, swings 12-20 by weapon weight, shove 14, climb 8/s, vault cost 10 ready; regen pauses 1.1 s then 22/s to the current cap
- [x] 1.2.38.2 Â· 0 Stamina gives State.Exhausted 2.8 s: no sprint, melee swing speed x0.6, OnExhaustedChanged delegate (panting / vignette hooks), IsExhausted flag for the P060 grapple
- [~] 1.2.38.3 Â· Callers for the hooks: scoped breath (SetSteadyScopeBreathing), deep swimming tiers (P134), the vault move itself (SpendStamina(VaultStaminaCost)); register the State.Exhausted gameplay tag (W002: registered in DefaultGameplayTags.ini)
- [ ] 1.2.38.3 (rest) Â· the hook callers above (scoped breath, deep swimming tiers, vault move); the tag itself is done
- [x] 1.2.38.4 · The HUD pulse (W001): sprint to empty and dark red edges breathe while Exhausted holds; the stamina bar shows the Fatigue-shrunk cap
### [~] 1.2.39 · Four survivor skills: Cardio, Wits, Fighting, Shooting (P108)
> id: P108 | needs: P104, P105 | size: M | tags: #ue5 #survivors #wave1
- [x] 1.2.39.1 · Replicated XP and stars 1-7 component (`UMASurvivorSkillsComponent`) starting from the rolled stars, one XP curve (100/200/350/550/800/1200), all per-star multipliers as getters; Cardio/Fighting cap bonuses applied on the GAS attributes; Cards show seven squares and a live-stars overload (compiled, untested in game)
- [x] 1.2.39.2 · Hookups landed (W004): skills component created in `ASurvivorCharacter` and initialised after the attributes seed; sprint/swim/climb drains scaled with Cardio XP in `TickStamina`, melee costs/power/XP (hits, severs, kills, shoves), search-completion Wits XP, Shooting XP + recoil/reload/sway multipliers through NightGuns, HUD `OnSkillImproved` toast ("Cardio Improved (...)") - compiled, untested in game (`library/gated/weekly/W004_oc_report.md`)
  - [ ] 1.2.39.2 (rest) · TAB card passes the live skills component (`MASurvivorPlayerController.cpp`, outside W004's claim); timed/fast search duration + crash risk (no timed search exists yet); stealth-kill Wits XP (no detector yet)
### [~] 1.2.40 · Rolled survivor traits on the dice and the TAB cards (P109)
> id: P109 | needs: P108 | size: M | tags: #ue5 #survivors #wave1
- [x] 1.2.40.1 · `FMASurvivorTrait` table of 24 (8 positive, 8 neutral, 8 flaw; no personal names, SPECS 2.10) on `UMASurvivorPresetData` plus a built-in default table, mirrored in `seed_authored_data.py`; the dice rolls 2 non-conflicting traits per survivor from the group seed and applies their star modifiers to the rolled stars (clamped 0-7) with cap points stored on the profile; New Game and TAB cards show the traits coloured by kind (compiled, untested in game)
- [x] 1.2.40.2 · Trait hookups landed (W004): cap points applied at spawn in `ASurvivorCharacter::SetSurvivorProfile` between the attributes seed and the skills init (same numbers the P109 report planned for `InitFromProfile`); summed modifiers cached on the pawn from the profile and composed once with the P108 getters at the stamina drains (incl. melee costs), melee power, gun recoil/reload/sway and crouch noise - compiled, untested in game (`library/gated/weekly/W004_oc_report.md`)
  - [ ] 1.2.40.2 (rest) · timed-search speed (no timed search exists yet); editor seed rerun so both presets carry the 24 traits (the built-in table stands in until then, so play is unchanged)
### [~] 1.2.41 · Plague fever and dead survivors rising with their gear (P107)
> id: P107 | needs: P045, P104 | size: M | tags: #ue5 #survivors #zombies #wave1
- [x] 1.2.41.1 · `UMAPlagueReanimationSubsystem` (server-only tickable world subsystem, new files only): at Infection 100 a 180 s fever (HUD seconds getter + changed/ended delegates), a cough on the acoustic bus every 25 s (12 m), MaxHealth cap drained 90% over the countdown through the ability system and put back by the only cure, `PlagueCureVial` (`TryUsePlagueCureVial`; a cure reaching the attributes any other way also ends it); a survivor dying of fever or bites rises 12 s after the collapse as a unique pooled zombie (deterministic index, `ActivateFromPool`) at the corpse carrying their whole inventory and rolled profile (`FMAPlagueTurnedInfo` on `OnTurnedRisen` for the appearance hookup), gear dropping at their death (or rescued from a pool release) and claimable into a survivor's inventory - compiled, untested in game (`library/gated/weekly/P107_oc_report.md`)
  - [x] 1.2.41.1 (hookups, W006) · survivor pawn: `HandleInfectionLethal` starts the fever instead of dying (death stays the fallback, `HasPlagueFever` covers the subsystem binding firing first), `BeginPlay` registers with the plague subsystem, `DieFromVitals` notifies the inferred death cause before the ragdoll, new pack entry `TryUsePlagueCureVial(ItemId)` calls the subsystem cure (authority, vial must be in the pack; spending it waits for P111's remove API, no item-use function existed); HUD: fifth status chip `Fever m:ss` polls the subsystem seconds each frame (listen-host exact, remote reads 0) - compile succeeded (forced rebuild of both TUs + link; first attempt's link was blocked by another agent's in-flight P217 stress files, not touched), untested in game (`library/gated/weekly/W006_oc_report.md`)
  - [ ] 1.2.41.1 (rest) · zombie appearance from `OnTurnedRisen` and loot/map from `OnTurnedDown`/`GetDroppedGear` (zombie/loot workers, outside W006 claim); vial spending with P111; remote-client fever badge needs a replicated mirror (P107 report Untested)
### [~] 1.2.42 · Permadeath: fallen survivors, the handoff and the wiped screen (P110)
> id: P110 | needs: P104, P107 | size: M | tags: #ue5 #survivors #wave1
- [x] 1.2.42.1 · `AMAGameState` permanently marks the fallen (replicated `FMAFallenSurvivor` records: inferred cause, time, place, whether P107 took the body): a server scan every 0.25 s reads Health 0 / the death ragdoll after a seen-alive check, drops a replicated backpack record plus a marker cube unless the plague subsystem scheduled the rising, and counts zombies killed (their `OnDied`), containers searched and time survived; the last living survivor falling sets the community-wiped flag (SPECS 2.1-2.2). The player controller plays a 2.5 s pull-back over the possessed corpse under a SURVIVOR LOST banner, then hands possession to the next living survivor by a server RPC without the living swap's ground guards; the TAB wheel shows the fallen crossed out in dark grey and steps over them. All dead: the HUD freezes the pulled-back view under a dark COMMUNITY WIPED / GAME LOST summary (time survived, zombies killed, containers searched, each death's cause) whose Return to Main Menu clears the active save slot file and travels to the menu - compiled, untested in game (`library/gated/weekly/P110_oc_report.md`)
  - [ ] 1.2.42.1 (rest) · exact death cause from the pawn (`DieFromVitals`/`ApplyFallDamage` call `AMAGameState::NotifySurvivorDied` with the cause they already know; the scan infers meanwhile); the low sting has its hook (`OnSurvivorFallen`) but no asset or playback yet; the backpack marker waits for P112's pickup actor to adopt `DeathBackpacks`; the save slot name waits for P119 (`SetActiveSaveSlot`)

## 1.3 Â· Next wave: clothing (Mutable) and zombies (Mass Entity)
### [~] 1.3.1 Â· Survivor clothing on Mutable: merged, swappable, tearable
> id: P006 (was S127) | needs: P261 | size: L | tags: #survivors #ue5 #wave3
- [ ] 1.3.1.1 Â· M1: Enable UE 5.8 `Mutable` plugin, `CO_Survivor_Pilot` on 1F+1M MetaHuman, skin hiding, tear/wear masks, smoother skin shader (`8B`), 1â€“2 draw calls
- [ ] 1.3.1.2 Â· M1: Pattern-draped hero pilot outfit in `/Game/Authored/` (Knit Polo, White Wool Overcoat, Straight Jeans + belt, Laced Combat Boots, LOD0â€“3, dismemberment tear zones)
- [ ] 1.3.1.3 Â· M1: In-game MetaHuman verification sheets in `library/gated/characters/M1_pilot/`, triangle (60â€“80k LOD0), draw-call & GPU/CPU frame-time gate
- [ ] 1.3.1.4 Â· M2: Full Wave 3 survivor roster (Crew Tee, Henley, Flannel, Work Jacket, Leather Jacket, Hoodie, Work Trousers, Leggings, Skirt, High-Top Sneakers, Knit Beanie)
- [ ] 1.3.1.5 Â· M3: Hybrid faces (3â€“4 DNA presets/sex) + body/face morphs (`S108`) + Tier 1 ML Deformer (NNE) & Tier 2 Chaos Cloth LOD0 coat
### [ ] 1.3.2 Â· Zombie models on the survivors' bodies (SPECS 4.5)
> id: P042 (was S045) | needs: P261 | size: L | tags: #zombies #models #wave1
### [ ] 1.3.3 Â· Zombie variants: male, female, skeleton, wounds, cuts, outfits (SPECS 4.6)
> id: P037 (was S047) | needs: P042 | size: L | tags: #zombies #models #wave1
### [ ] 1.3.4 Â· Zombie crowds on Mass Entity: 20 at 60 FPS (SPECS 4.1)
> id: P051 (was S128) | needs: P042 | size: L | tags: #zombies #ue5 #performance #wave1
### [ ] 1.3.5 Â· Zombie AI: hearing, anger and cool-down (SPECS 4.1, 4.2, 4.9)
> id: P056 (was S052) | needs: P051 | size: L | tags: #zombies #ai #wave1
- [x] 1.3.5.1 Â· P057 acoustic horde director (`MAHordeDirectorSubsystem`): 50 m heat grid fed by the acoustic bus (half-life 20 s), 160 dormant zombies seeded by district density (10 near Main Street), dormant pulled to the shooting via their stimulus goal, angry trickle from >=35 m outside the camera view, `MA.Zombie.ActiveCap` 20 (also set as the representation MaxHigh), `MA.Zombie.HordeDebug` â€” compiled, untested in game (`library/gated/weekly/P057_oc_report.md`)
- [x] 1.3.5.3 · P059 zombie C++ StateTree brain (`AMAZombieAIController` + `FMAZombieAngerEvaluator` + 8 tasks: dormant twitch/feed/wander, suspicious stimulus/look-around, hunting pursuit on the P054 ring slot, door bash, attack hook for P060) + `build_zombie_statetree.py` - compiled, untested in game; the `ST_ZombieBrain` asset itself must be built by hand in the StateTree editor, Python cannot create or author it in 5.8 (E001, `library/gated/weekly/E001_report.md`; `P059_oc_report.md`)
- [x] 1.3.5.4 · P060 zombie attacks (`UMAZombieCombatComponent` + `UMASurvivorGrappleComponent`): claw swipe (1.1 s, intact arm, swept capsule, P104 Claw wound + bleed roll + camera-punch hook), crawler ankle bite (damage + 3 s at 0.55x), bite grapple (Frenzied or close front lunge, 1.8 s lock, mash to break free with a shove, failing or Exhausted lands the neck bite via ApplyBite, any hit on the grappler breaks it, 12 s immunity) - compiled, untested in game; pawn hookups landed (W003), the in-game check is P063
  - [x] Hookups in the pawn files (W003): both components created in the pawn constructors (`Combat`/`Grapple` + getters), `Combat->ResetForPool()` in the zombie's `ResetToClean`, zombie `AIControllerClass = AMAZombieAIController` + auto-possess in the C++ defaults, and the E/Space struggle binding (E in `Search()`, Space via `JumpOrStruggle`) in `SetupPlayerInputComponent` (`library/gated/weekly/W003_oc_report.md`)
- [x] 1.3.5.5 · P061 special archetypes (`UMAZombieSpecialAbilities`): Screamer keeps 10-14 m, 1.6 s inhale telegraph (clean headshot cancels), 150 m acoustic shriek + flat +50 anger to hearers (Mass fragments and actor attributes, bus Hear test) + camera punch within 30 m, 8 s cooldown; HeavyBloated 2.2x body mass + hit-reaction impulse x0.45, killed by body shots ruptures into an 8 s bile cloud (one Bile dose + infection on entry, damage ticks inside, camera-punch hook) - compiled, untested in game; pawn hookups and animation/sound/cloud assets left (`library/gated/weekly/P061_oc_report.md`)
  - [x] 1.3.5.5.1 · Pawn hookups landed (W004): `SpecialAbilities` created in `AMAZombieCharacter` next to `Combat` (+ getter, self-gates on Screamer/HeavyBloated) and `ResetForPool()` called in `ResetToClean` - compiled, untested in game (`library/gated/weekly/W004_oc_report.md`)
- [~] 1.3.5.6 · P062 every noise source onto the acoustic bus + district-themed populations: NightGuns shots (once per round, by gun id: sniper/shotgun 145 m, rifle 125 m, pistol 90 m, suppressed 20 m), footsteps (crouch 2.5 m / walk 6 m / sprint 14 m / sprint-on-glass-or-metal 22 m, peak 0.3/0.65/1.0), clutter impacts (dB at 1 m to radius/peak), door creak 8 m + barge 35 m, breaking glass 55 m, explosions 180 m via the helper cue; director populations from one mix table (hospital medical, police + military security and ArmoredSecurity, downtown office + Screamers, harbour/industrial work + HeavyBloated, streets/farms civilians + runners), 3 police provision points added, seeding counts still sum to 160 - my six files compiled clean in the build, full compile blocked by `MASurvivorCharacter.cpp:224` (other worker's stress delegate signature), untested in game (`library/gated/weekly/P062_oc_report.md`)
  - [ ] 1.3.5.6 (rest) · full `-Compile` once the survivor file is fixed, then P063's in-game check (each source wakes zombies by its loudness, seeding counts per district in the log/`MA.Zombie.HordeDebug 1`); `MAExplosionHelper.cpp` itself still reports only to `UAISense_Hearing` (the bus gets explosions from its `OnCue` in `NightJoin.cpp`, whose file is outside this claim)
  - [ ] 1.3.5.5.1 (rest) · Blueprint binds: inhale/shriek animations and sounds to `OnInhaleStarted`/`OnInhaleCancelled`/`OnShriekPerformed`, the cloud visual to `OnBloatedRuptured`/`BloatedCloudSystem`; P054 ring spacing at 10-14 m for Mass/Low Screamers; raise `DA_Zombie_HeavyBloated` PoiseStaggerThreshold for the data side of stagger resistance
- [ ] 1.3.5.2 Â· Master: add the Mass setup to the level (world entity manager + movement/representation/anger(+perception) processors) so the director's seeding and pulls have entities to run on, check the heat numbers in play, and raise the actor pool size before using `MA.Zombie.ActiveCap` above 20
  - [~] W003: no Mass setup file exists or is needed in code — P052/P054/P056/P058 processors auto-register (perception now explicit) into the global list `UMassSimulationSubsystem` ticks in game worlds, and the horde director is already a game-world (non-client) tickable subsystem; P056's `MA.Zombie.SightRange`/`SightFov` CVars are marked retired/fallback-only. Left: confirm in game on Street that the director seeds (Mass manager + navmesh present) and raise the actor pool before `ActiveCap` above 20
  - [x] W005: zombie pool wired (`AStreetMode::BeginPlay`, authority only: `Configure` with `AMAZombieCharacter`, seed from `MASeed=`, `MA.Zombie.PoolSize` 56, `SKM_W2_Zombie` placeholder meshes, then `WarmUp`) + persona `PrimaryAssetTypesToScan` line in `DefaultGame.ini` — compiled, in-game first run pending (`library/gated/weekly/W005_oc_report.md`)
  - [ ] W005 (rest): first run on Street with `MA.Zombie.HordeDebug 1`: confirm the director seeds 160, pooled bodies get promoted and appear, and no "actor pool empty" warnings
### [ ] 1.3.6 Â· Player HUD and inventory, Minecraft-style item swap (SPECS 4.8)
- [x] 1.3.6.1 · Vitals on the HUD (W001): Health and Stamina bars use the effective caps (Trauma/Fatigue shrink them), small Trauma/Fatigue/Infection/Bleeding chips under the bars
- [x] 1.3.6.2 · P104 into the survivor (W002): AdvanceVitals every 0.25 s on the server, fall damage through ApplyWound (Fall) instead of the survivor's own Trauma float, OnBleedDrip/OnInfectionLethal bound
- [ ] 1.3.6.2 (rest) Â· one held weapon landed with it (W002: melee holsters the gun, drawing the gun clears melee) and State.Exhausted is registered; the blood-trail decals for OnBleedDrip still have no system (the binding is the hook)
> id: P115 (was S053) | needs: P240 | size: L | tags: #ue5 #ui #wave1
### [ ] 1.3.7 Â· Zombie animations
> id: P086 (was S054) | needs: P042 | size: L | tags: #zombies #ue5 #wave1
### [ ] 1.3.8 Â· Dismemberment, blood and gore; hit staggers and ragdolls (SPECS 4.7)
> id: P047 (was S055) | needs: P037, P086 | size: L | tags: #zombies #ue5 #wave1
### [ ] 1.3.9 Â· Survivor dialogues and groups
> id: P187 (was S056) | needs: P239 | size: L | tags: #survivors #ai #wave1
- [ ] 1.3.9.1 Â· The others live on their own and help fight; right-click to talk or say follow me (SPECS 2.7, 2.8)
### [ ] 1.3.10 Â· Materials, textures and colours
> id: P179 (was S048) | needs: none | size: L | tags: #render #materials #wave1
### [ ] 1.3.11 Â· Weather, fog, particles and water (SPECS 6.3)
> id: P178 (was S050) | needs: none | size: L | tags: #world #render #wave1
### [ ] 1.3.12 Â· Vegetation and ground, moving with the wind (SPECS 6.4)
> id: P142 (was S051) | needs: P178 | size: L | tags: #world #wave1
### [ ] 1.3.13 Â· City outskirts
> id: P146 (was S057) | needs: P142 | size: L | tags: #world #wave1
### [ ] 1.3.14 Â· Beaches and water bodies
> id: P129 (was S058) | needs: P146 | size: L | tags: #world #wave1
### [ ] 1.3.15 Â· Farms
> id: P145 (was S059) | needs: P146 | size: L | tags: #world #wave1
### [ ] 1.3.16 Â· Map creation
> id: P180 (was S060) | needs: P146 | size: L | tags: #world #wave1
### [x] 1.3.17 Â· Barkhead full-topology city draft, Wave 2 archetype city, S051 HISM forest & Wave 3 provisions
> id: P244 (was S132) | needs: P142, P146 | size: L | tags: #world #buildings #ue5 #wave2
### [~] 1.3.18 Â· Survivor minds: psychological archetypes and backgrounds (SPECS 2.15)
> id: P215 (was S134) | needs: P187, P197 | size: L | tags: #survivors #ai #audio #wave2
- [x] 1.3.18.1 Â· Backgrounds and profiles (archetype, neuroticism, defence, id/ego/superego, mantra, shadow wound) for the 20 voice personas
- [~] 1.3.18.2 Â· Persona data asset fed from the voice catalogues (P215): `UMASurvivorPersonaData` + `MAData::FindSurvivorPersona` compile; `seed_personas.py` joins every catalogue verbatim and derives band/neuroticism/primary archetype+defence, seed-authored job/district/skills/loss/Freud weights/suggested P109 traits (`library/gated/weekly/P215_oc_report.md`)
- [x] 1.3.18.2.1a · E001 ran `seed_personas.py`: 20 `/Game/Authored/Data/Personas` assets created and reloaded OK (uncommitted)
- [ ] 1.3.18.2.1 · Add the `MASurvivorPersona` scan entry to `DefaultGame.ini` so they cook, and confirm `DATA loaded: 20 personas` in a game run
- [~] 1.3.18.3 Â· Rolled personas for new survivors and stray NPCs, shown on the TAB card (P216): `MAPersonaRoller` (district-weighted background, archetype/defence agreeing with background + 2 rolled traits, skill nudges) rolls for every New Game survivor and stores `Persona` on `FRolledSurvivor`; the New Game and TAB cards show the background in one line and the archetype as one word; `Dice::ApplyPersonaRoll` is the stray-NPC hookup (no stray spawner yet, P118); compile passes, the 50-roll `MA.PersonaTest` print is unrun (needs a game run) (`library/gated/weekly/P216_oc_report.md`)
- [ ] 1.3.18.3 (rest) · spawned-survivor side verified and exposed (W006): street spawns go through `Dice::RollGroup` (nudges clamped onto the profile stars, `Persona` stored) into `SetSurvivorProfile`, and the pawn now answers `GetPersona()`/`GetPersonaId()` from the replicated profile for P217's stress and the voices; left: stray spawner (P118) calling `ApplyPersonaRoll` before spawn, the in-game `MA.PersonaTest` run, the no-wardrobe fallback profile carries no persona
- [~] 1.3.18.4 Â· Stress, panic and morale driven by the profile (P217)
- [x] 1.3.18.4.1 · Replicated stress 0-100 component (`UMASurvivorStressComponent`): bite/near-miss/companion-death events and hunger/darkness/exhaustion/near-presence feeds, safety decay, neuroticism rise scale 0.55-1.45, a peak reaction per defence mechanism (humour/suppression quiet/regression freeze/denial refuses retreat + 6 others) with aim-sway/stamina-regen/movement multipliers for the owning systems, mantra + defence voice hook by voice bank and catalogue line id, `OnStressChanged`/`OnPeakStarted`/`OnPeakEnded` delegates for HUD (P116) and companions (P185), `MA.StressTest` self-test (same ambush: m9 Denial 0.85 peaks at 5 s refusing retreat, f7 Suppression 0.20 never peaks) - compiled, untested in game (`library/gated/weekly/P217_oc_report.md`)
  - [~] 1.3.18.4.1 (rest, W007 hookups landed) · stress component created on the survivor pawn beside Skills and initialised from the profile in `SetSurvivorProfile`; feeds on the TickVitals cadence: darkness from the lighting rig's night amount, exhaustion from the Fatigue share, near miss + near-presence from the nearest living zombie actor under 1 m, bite stress from the survivor grapple's landed-bite delegate, companion-death stress to every other living survivor pawn in `DieFromVitals`; the guns read the stress sway multiplier composed in `TickGunSkillMultipliers` (into the existing NightGuns sway field, no plugin edit) and `TickStamina` scales regen by `ScaleStaminaRegen`; HUD polls a mauve Stress bar (collapsed while calm, hot red at the peak) and a heartbeat vignette at 65+ stress/peaking; the peak's mantra/line hook logs bank, line id, defence and mantra until P218 voices land - compiled, untested in game (`library/gated/weekly/W007_oc_report.md`); left: hunger feed (no hunger attribute exists yet, caller-fed 0), fast safety decay (no safehouse volume yet, P117), mass-zombie distance source (actor zombies only), `IsFrozen`/`IsRefusesRetreat` reads in the companion AI (P185/P219), voice playback (P218)
- [ ] 1.3.18.5 Â· Companion behaviour shaped by archetype (P219)
- [ ] 1.3.18.6 Â· Conversation and recruitment shaped by background and psychology (P220)
### [~] 1.3.19 · Street vehicles: vans, ambulance, 4x4, pickup (P202b, on P202a's kit)
- [x] 1.3.19.1 · Vans family: cargo van, ambulance, 4x4, pickup x intact/crashed/burned, LOD0-2 + UCX hulls + anchors in `assets/vehicles/` (`vans.json`); liveries in the trim atlas; imported to `/Game/Vehicles`, checks pass, ratios within 3% of refs 5 and 7
- [ ] 1.3.19.2 · Rear double doors are one island on the body mesh with a `rear_doors` hinge empty, not a separate node; split them out when doors open in game
### [x] 1.3.20 · Heavy vehicles: fire engine, city bus, 6x6 army truck + the fleet check (P202c, on P202a's kit)
- [x] 1.3.20.1 · `family_heavy.py` + `atlas_heavy.py`: 3 models x intact/crashed/burned, LOD0-2 + UCX hulls + anchors (`heavy.json`), imported to `/Game/Vehicles`, check 0 faults, ratios within 2.1% (fire engine read off ref 6)
- [x] 1.3.20.2 · Fleet row 10 types x 3 states from a 1.7 m eye: ~0.1 ms (noise level), 47 draw calls; `P202c_street_3x2.png`, `fleet_4x2.png`
- [ ] 1.3.20.3 · Nez decides whether `sedan_burned`/`sedan_crashed` and `pickup_burned` replace the old `sedan_wreck`/`pickup_wreck` cover props

# 2 Â· Track B: R&D Lab

## 2.1 Â· Research sandbox, kept apart from the game
### [ ] 2.1.1 Â· Cloth: NeDO against the UE 5.8 ML Deformer via NNE (NeDO paused, SPECS 5.32)
> id: P195 (was S129) | needs: none | size: M | tags: #research #wave1
### [ ] 2.1.2 Â· MegaLights with NRC and NTC: look and cost on the laptop
> id: P196 (was S130) | needs: none | size: M | tags: #research #render #wave1
### [~] 2.1.3 Â· Offline TTS voice banks for survivor lines
> id: P197 (was S131) | needs: P241 | size: M | tags: #research #audio #wave1
- [x] 2.1.3.1 Â· 20 survivor line catalogues (m1-m10, f1-f10) with backgrounds and psychological profiles (`tools/voices/`)
- [ ] 2.1.3.2 Â· Render the voice banks with the Qwen3-TTS pipeline
- [ ] 2.1.3.3 Â· Import the lines and play them as barks in game
