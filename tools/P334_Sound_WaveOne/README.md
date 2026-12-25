# P334: sound sampler picks (Wave One)

Picked the clips a realistic urban zombie-survival game needs out of the free
**Free Game Sound Effects Sampler** (Fab, 300 WAV = 150 sounds x 2 takes, 25
categories) and copied them unchanged into `assets/sounds/sampler/`.

- Source: `library/sources/sounds/freegamesoundeffectssampler_files.zip` (only the `/wav` files and `README.txt` are used)
- Licence: **Fab Standard License** (commercial and personal projects; not CC0, unlike the rest of `assets/sounds`)
- Copy: `assets/sounds/sampler/<Category>/<original name>.wav`, plus `manifest.json` and `LICENSE_FabSampler.txt` (the sampler's own README)
- Scripts: `tools/P334_Sound_WaveOne/extract.py` (pinned list, writes the copy) and `tools/P334_Sound_WaveOne/check.py` (verifies it)
- Output: **65 of 150 sounds, 130 files, 17 categories, 226.0 s, 19.9 MB**

Not in the game yet: these are files in `assets/sounds/sampler/` only. Importing them into Unreal, hooking them to the zombie/door/destruction events and hearing them in a build is the next wave (`NOT IN GAME`).

## Commands

From the repo root, plain Python 3.12, standard library only:

```powershell
python tools\P334_Sound_WaveOne\extract.py              # copy from library\sources\sounds\...zip into assets\sounds\sampler
python tools\P334_Sound_WaveOne\extract.py --check      # verify the folder against the zip, write nothing
python tools\P334_Sound_WaveOne\extract.py --list       # print the pinned list
python tools\P334_Sound_WaveOne\check.py                # check the folder alone: WAVs, levels, manifest, duplicates
python tools\P334_Sound_WaveOne\check.py --zip "library\sources\sounds\freegamesoundeffectssampler_files.zip" --json work\gated\P334\check.json
```

`extract.py` takes `--zip <path>` and `--out <dir>` if the download or the target moves. It overwrites the same files with the same bytes and touches nothing else under `assets/sounds`.

## What was picked and why

The sampler is 25 packs of 6 sounds. Picked the ones that read as real recorded
foley for a city overrun: bodies and gore, creature vocals, doors and locks,
breaking glass/wood/concrete, footsteps on hard surfaces, horror hits and
ambience, close and distant explosions, melee blows, weather, failing
electricity, water and barricade work. Left out whole genres that do not fit
(8-Bit, Cards, Christmas, Fantasy UI, Pickups, Sci-Fi, Aircraft, gun shots).

Every sound keeps both takes (`_01`, `_02`); the sampler README states they are
separate recordings, not pitched copies, and `check.py` confirms no two files
share bytes.

### Gore (6 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `flesh_hit_light` | Light hit into flesh: soft wet smack, a bullet or blunt hit on a body. | Gore Sound Effects |
| `stab_deep` | Blade driven deep into flesh: wet puncture, squelch and pull-out. | Gore Sound Effects |
| `bone_crunch` | Bone snapping under a hit: sharp crack with a dry grind. | Gore Sound Effects |
| `flesh_rip` | Flesh tearing off bone: fibrous rip for a limb coming away. | Gore Sound Effects |
| `meat_tenderize` | Repeated heavy wet blows into a body: dense, pulpy meat impacts. | Gore Sound Effects |
| `slime_gore` | Wet burst of rotten tissue: soft splatter with a liquid tail. | Gore Sound Effects |

### Monsters (5 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `zombie_idle` | Zombie idle vocal: low guttural moan and breath, no words. | Monster Sound Effects |
| `orc_roar` | Deep throaty roar: a brute zombie or the horde answering. | Monster Sound Effects |
| `ogre_attack` | Heavy creature attack grunt: a big body swinging a blow. | Monster Sound Effects |
| `spider_hurt` | High chittering screech on being hurt: crawler or swarm hit. | Monster Sound Effects |
| `wraith_idle` | Breathy, wavering spectral vocal: an unnatural presence in an empty building. | Monster Sound Effects |

### Horror (6 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `jumpscare_hit` | Sudden scare sting with a hit: sharp transient and a ringing tail. | Horror Sound Effects |
| `monster_growl` | Low menacing growl from a large creature, close and wet. | Horror Sound Effects |
| `door_slam` | Heavy door slammed shut: wood boom and the frame rattling. | Horror Sound Effects |
| `power_out` | Power cutting out: hum drops, relay clunk, dying whine. | Horror Sound Effects |
| `body_drag` | A body dragged over a floor: cloth and weight scraping along. | Horror Sound Effects |
| `apparition` | Eerie swelling presence: airy dissonant rise for a supernatural moment. | Horror Sound Effects |

### Doors (5 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `wood_door_open` | Old wooden door pulled open: latch click, hinge creak, wood groan. | Door Sound Effects |
| `wood_door_close` | Wooden door pushed shut: hinge creak and the frame thud. | Door Sound Effects |
| `key_insert` | Key pushed into a lock and turned: metal scrape and pin click. | Door Sound Effects |
| `light_switch` | Wall light switch flicked: small plastic click. | Door Sound Effects |
| `chest_open` | Wooden lid opened: creak and latch release; works for lockers and cupboards. | Door Sound Effects |

### Destruction (6 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `glass_bottle_break` | Glass bottle smashed: bright shatter with falling fragments. | Destruction Sound Effects |
| `wood_crate_smash` | Wooden crate broken apart: splintering boards and debris. | Destruction Sound Effects |
| `concrete_slab_crack` | Concrete slab cracking and breaking: heavy gritty fracture. | Destruction Sound Effects |
| `tile_crack` | Ceramic tile cracking: short sharp snap with a gritty crumble. | Destruction Sound Effects |
| `light_fixture_crash` | Light fixture torn down and crashing: metal and glass impact. | Destruction Sound Effects |
| `tower_fall` | Large structure collapsing: long rumble of falling masonry and debris. | Destruction Sound Effects |

### Footsteps (4 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `glass_run` | Running over broken glass: quick crunching steps. | Footstep Sound Effects Vol. 2 |
| `metal_stairs_sneak` | Sneaking on metal stairs: slow careful clangs and creaks. | Footstep Sound Effects Vol. 2 |
| `bushes_land` | Landing in bushes or scrub: rustle and a soft thump. | Footstep Sound Effects Vol. 2 |
| `boots_squeak` | Boots squeaking on a smooth indoor floor: rubber scuff. | Footstep Sound Effects Vol. 2 |

### Weather (5 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `thunder_close` | Close thunder: sharp crack rolling into a long low rumble. | Weather Sound Effects |
| `lightning_strike` | Lightning strike: electric crack with an immediate blast. | Weather Sound Effects |
| `rain_splash` | Single rain splash: short water tick on a wet surface. | Weather Sound Effects |
| `wind_gust` | Wind gust: airy swell through a street or between buildings. | Weather Sound Effects |
| `hail_burst` | Hail hitting a surface: dense rattling ice impacts. | Weather Sound Effects |

### Explosions (4 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `small_explosion` | Small explosion: sharp blast with debris, a grenade or a fuel can. | Explosion Sound Effects |
| `distant_echo_blast` | Distant blast echoing between buildings: deep boom and long tail. | Explosion Sound Effects |
| `shockwave` | Explosion shockwave: low pressure sweep after the blast. | Explosion Sound Effects |
| `dirt_rain` | Debris and dirt raining down after a blast: scattered small impacts. | Explosion Sound Effects |

### Combat (2 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `hit_spark` | Metal-on-metal spark hit: bright clink with a short ring. | Combat Sound Effects |
| `slash_horizontal` | Horizontal blade slash through air: fast whoosh with an edge. | Combat Sound Effects |

### Punches (4 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `jab` | Quick jab landing on a body: short tight impact. | Punch and Fight Sound Effects |
| `kick_heavy` | Heavy kick: body-weight impact with a thud. | Punch and Fight Sound Effects |
| `charged_punch_impact` | Charged heavy punch: big wind-up impact with a low thump. | Punch and Fight Sound Effects |
| `body_fall_ring` | A body falling to the ground: heavy thud and settle. | Punch and Fight Sound Effects |

### Swords (3 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `axe_hit_flesh` | Axe biting into flesh: heavy chop with a wet follow-through. | Sword Sound Effects |
| `finisher_impact` | Finishing heavy impact: crushing hit with a resonant tail. | Sword Sound Effects |
| `whoosh_blade` | Blade swung through air: fast airy whoosh for a machete or axe swing. | Sword Sound Effects |

### Electricity (3 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `short_circuit` | Short circuit: electrical crackle and a burst of sparks. | Electricity Sound Effects |
| `neon_tube_flicker` | Neon or fluorescent tube flickering: buzzing ticks and hum. | Electricity Sound Effects |
| `arc_zap_small` | Small electric arc: short sharp zap. | Electricity Sound Effects |

### Water (3 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `wading_fast` | Wading quickly through shallow water: splashing steps. | Water Sound Effects |
| `splash_small_object` | Small object dropped into water: compact splash. | Water Sound Effects |
| `sink_drain_gurgle` | Water draining and gurgling down a pipe. | Water Sound Effects |

### Cinematic (3 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `impact_heavy` | Heavy cinematic impact: big low hit with a boom tail. | Cinematic Sound Effects |
| `boom_distant` | Distant boom: low wide rumble far away. | Cinematic Sound Effects |
| `ticking_clock` | Clock ticking in a quiet room: steady mechanical ticks. | Cinematic Sound Effects |

### Alarms (2 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `police_siren_phaser` | Police siren wail: distant, echoing through streets. | Alarm and Siren Sound Effects |
| `firetruck_air_horn` | Fire truck air horn: loud low horn blast. | Alarm and Siren Sound Effects |

### Dungeon (2 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `chain_drag` | Chain dragged over stone or concrete: links scraping and clinking. | Dungeon Sound Effects |
| `crypt_breath` | Slow hollow breathing: a close presence in a dark space. | Dungeon Sound Effects |

### Crafting (2 sounds, 2 takes each)
| sound | what it is | full pack |
|---|---|---|
| `anvil_hammer_strike` | Hammer striking metal: bright clang with a ring. | Crafting Sound Effects |
| `place_metal_panel` | Metal panel set down: heavy clank and rattle, for boarding up. | Crafting Sound Effects |

## Skipped (looked at, not copied)

| from | left out | why |
|---|---|---|
| Guns (12 files) | all 6 sounds | `assets/sounds/weapons` already has 342 gun sounds |
| Footsteps | `concrete_walk` | `assets/sounds/steps_wav` already has 6 concrete steps; `glass_run` / `metal_stairs_sneak` / `bushes_land` / `boots_squeak` add run, sneak, landing and indoor squeak instead |
| Footsteps | `hay_jump` | no hay in the city |
| Monsters | `skeleton_death` | fantasy bone rattle |
| Doors | `pick_up_item` | UI-like pickup chime |
| Weather | `blizzard_gust` | snow storm, the city has no snow |
| Combat | `speed_lines`, `muzzle_flash` | stylised; gun fire is covered by `weapons` |
| Explosions | `airstrike`, `sand_blast` | military and desert, not the street |
| Punches | `ring_rope_bounce`, `parry_deflect` | boxing ring and gamey deflect |
| Swords | `sword_draw`, `spear_hit`, `shield_equip` | medieval weapons; kept `axe_hit_flesh`, `whoosh_blade`, `finisher_impact` |
| Electricity | `tesla_coil_burst`, `stun_gun`, `arc_zap_medium` | lab and weapon |
| Water | `fill_bottle`, `underwater_impact`, `water_spell_cast` | bottle fill, underwater and magic |
| Cinematic | `sparkle_reveal`, `cinematic_power_down`, `whoosh_airy` | UI and trailer sweeteners |
| Dungeon | `spike_trap`, `sarcophagus_lid`, `rune_door_unlock`, `bat_flutter` | fantasy set dressing; kept `chain_drag` and `crypt_breath` |
| Crafting | `hand_plane`, `potion_brew_bubble`, `spinning_wheel` | workshop and fantasy; kept `anvil_hammer_strike` and `place_metal_panel` |
| Alarms | `school_bell`, `game_countdown_beeps`, `police_pullover_chirp`, `submarine_dive_klaxon` | not city-street ambience |
| 8Bit, Cards, Christmas, FantasyUI, Pickups, SciFi, Aircraft (72 files) | all | wrong genre |

## How this complements the sounds already in the game

Existing folders were read only; nothing in them was changed.

| in the game now | what it covers | what the sampler adds |
|---|---|---|
| `assets/sounds/weapons/` (342 files, 11 folders) | 10 guns (shots, reloads, handling), `casings` 60, `impacts` 24 (concrete, dirt, glass, metal, water, wood x4) | **flesh** hits (`Gore/*`, `Punches/*`, `Swords/axe_hit_flesh`): `impacts` has no flesh at all. Also melee swing (`slash_horizontal`, `whoosh_blade`), sparks (`hit_spark`), explosions (`small_explosion`, `distant_echo_blast`, `shockwave`), breaks (`glass_bottle_break`, `wood_crate_smash`) |
| `assets/sounds/steps_wav/` (49 files = 8 surfaces x6 + `CREDITS.txt`) | asphalt, concrete, glass, grass, gravel, metal, puddle, wood, walk steps | run on glass (`glass_run`), sneaking on metal stairs (`metal_stairs_sneak`), landing in bushes (`bushes_land`), boot squeak indoors (`boots_squeak`), wading (`wading_fast`), water splash and drain |
| nothing yet | zombies/monsters, horror, doors, weather, ambience | `Monsters/*` (zombie moan, roar, heavy attack, screech, spectral idle), `Horror/*` (growl, door slam, power out, body drag, scare hit, apparition), `Doors/*`, `Weather/*`, `Alarms/*` siren and horn, `Cinematic/ticking_clock`, `Dungeon/crypt_breath`, `Electricity/*` |

Two differences to know when wiring them:

1. **Sample rate.** Existing sounds are 48 kHz (`steps_wav`, `weapons`); the sampler is 44.1 kHz. All mono 16-bit PCM. Unreal plays both, but resample to 48 kHz if anything mixes or compares them.
2. **Licence.** Existing sounds are CC0/public domain (`assets/sounds/CREDITS.md`). These are **Fab Standard License**: fine in the game, but the raw WAVs are not a public sound pack to hand out as such. Keep `LICENSE_FabSampler.txt` and the `licence` field in `manifest.json` with them.

## Check result (run 2026-12-20)

`extract.py --check`:

```
ok: 130 files match the zip, manifest and licence in assets\sounds\sampler
```

`check.py --zip ... --json work\gated\P334\check.json`: exit 0, no problems, no warnings. Every file is RIFF/WAVE with a `fmt ` chunk of PCM (tag 1), 1 channel, 44100 Hz, 16-bit, block align 2, byte rate 88200, and a `data` chunk that fits the RIFF size; 0 byte-level duplicates among the 130 files, none shared with `weapons` or `steps_wav`, manifest lists all 130 with name, path, category, description, source pack and licence, `LICENSE_FabSampler.txt` is byte-identical to the zip's `README.txt`.

| category | files | seconds | shortest | longest |
|---|---:|---:|---:|---:|
| Alarms | 4 | 15.9 | 3.524 | 4.372 |
| Cinematic | 6 | 24.6 | 2.333 | 5.784 |
| Combat | 4 | 1.8 | 0.385 | 0.546 |
| Crafting | 4 | 4.3 | 0.850 | 1.329 |
| Destruction | 12 | 21.1 | 0.405 | 5.453 |
| Doors | 10 | 8.2 | 0.197 | 1.713 |
| Dungeon | 4 | 11.1 | 1.864 | 3.872 |
| Electricity | 6 | 7.2 | 0.346 | 3.340 |
| Explosions | 8 | 27.2 | 1.614 | 7.735 |
| Footsteps | 8 | 4.1 | 0.272 | 0.886 |
| Gore | 12 | 10.8 | 0.304 | 2.109 |
| Horror | 12 | 24.3 | 0.961 | 3.195 |
| Monsters | 10 | 18.2 | 0.393 | 3.548 |
| Punches | 8 | 9.8 | 0.210 | 2.709 |
| Swords | 6 | 6.6 | 0.414 | 1.882 |
| Water | 6 | 9.5 | 0.547 | 2.605 |
| Weather | 10 | 21.2 | 0.115 | 6.781 |
| **total** | **130** | **226.0** | 0.115 | 7.735 |

All 130 clips peak between -12.7 dBFS (quietest: siren 01) and -1.0 dBFS (29163 of 32768, no clipped samples); DC offset is at most 1 LSB.

## Gaps (for Wave Two / the full packs)

- **No zombie pain, bite, or death vocal.** `Monsters` here is one idle, one roar, one attack grunt, one hurt screech, one spectral idle. A horde needs several takes per state (idle, alert, attack, hit, dying, crawling, eating); that means the full *Monster Sound Effects* pack or CC0 zombie vocals.
- **No looping ambience beds** (city wind, distant traffic/sirens, rain loop, room tone). `Weather` has close thunder and gusts, `Alarms` one siren and one horn, nothing sustained.
- **Indoor footsteps are thin**: only `boots_squeak`; no walking on wood, tile, stairs concrete or carpet in this sampler (existing `steps_wav` covers wood and concrete walk).
- **No car alarms, breaking car glass, doors of vehicles, barricades being hit**; only generic wood/concrete/tile/metal breaks and one `place_metal_panel`.
- **No rain loop and no zombie eating/chewing** in the sampler itself.
- **Formatting**: 44.1 kHz while the game's other sounds are 48 kHz (see above).
- **Not wired yet**: no Unreal `SoundWave` import, no `MetaSound` random-take setup, no event hook-up. The sampler ships a UE 5.8 version with Sound Cues and random-take MetaSounds on Fab; our copy is the plain WAVs.
- **Not heard by ear**: levels and headers were measured, and content was matched by the sampler README and file names; no one has listened to each clip in the engine yet.
- **Publishing**: `tools/threads.json` has no `P334_Sound_WaveOne` entry yet (not mine to edit), so `tools/publish.py` will not list this folder until the orchestrator adds it.
