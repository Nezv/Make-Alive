# D08 · Play & Controls

## S01 · Camera
> 2026-12-22 · #198

One camera on springs, third and first person (**T**), a focus on **G**. It reads what the survivor is doing and where, and glides to the framing for it. The mouse aim is never delayed, and the camera does not move a shot.

![The same places in the game, the earlier camera and this one](pictures/camera_before_after.jpg)

![Sprinting in through a front door, eight frames](pictures/camera_door_walk.jpg)

![First person, and G held](pictures/camera_views.jpg)

### Details

| Situation | Behind `cm` | To the side `cm` | Height against the eyes `cm` | Field of view |
|---|---|---|---|---|
| Walking | `245` | `45` | `−8` | `80` (option `75 – 100`) |
| Sprinting | `300`, looks into the turn | `45` | `0` | `88` |
| Crouched | `185` | `50` | `−24` | `77` |
| Up stairs or a slope | `220` | `48` | `−22`, view tips up `9°` | `80` |
| Down | `240` | `48` | `+28`, view tips down `18°` | `84` |
| At a high edge | `240` | `52` | `+30` | `84` |
| Crouched behind low cover | `190` | `55` | `+14` | `80` |
| Hurt or stressed | `205` | `45` | `−14`, a slow breath | `76` |
| Melee | `285` | `52` | `+12` | `84` |
| Zombies within `4.5` m (from `2`, full at `4`) | `345`, leans to their side | `40` | `+48` | `88` |
| Aiming | `122` | `41` | `+8` | `70` |
| Indoors or a narrow way | `75` | `40` | `+6` | `80` |
| Crouched under a low ceiling | `135` | `72` | `+12`, the crouched body whole in view | `86` |
| Back to a wall | what the wall leaves | `22` | `−7` | `92` |

| Thing | Current value |
|---|---|
| Shoulder | **Auto** takes the side that sees, after `0.5` s and at most every `1.5` s; **Right** or **Left** in the options win |
| Companions | the camera steps round them or comes in front; one it is inside is not drawn; a zombie is never hidden |
| Tipping on stairs | only when not aiming and the mouse has been still `1.5` s; the view goes back after |
| Weight | the camera trails the eyes, dips on landing, sways with the steps; it comes in and catches up at most `240` cm/s unless a wall says otherwise |
| Narrow place | under `220` cm from wall to wall or `220` cm of ceiling |
| Collision | swept sphere `12` cm; out slowly; the survivor hides only with the camera inside `30` cm of them |
| First person | **T**: field of view `95`, own body hidden, small bob and landing, level horizon |
| Focus | hold **G**: `0.75` s, field of view `−22 %`, `12 %` closer, calmer sway; not in a car |
| Recoil | `AddKick(pitch, yaw, strength)`, a spring on the view; aim returns where it was |
| Options | **Smart Camera** On / Off, **Shoulder** Auto / Right / Left, **Camera View**, **Camera Sway**, **Third-Person FOV** |
| Numbers | one row per situation, `Framings` in `[/Script/MakeAlive.MACameraSettings]` of `unreal/Config/DefaultGame.ini` |
| Speeds | walk `275`, run `500`, sprint `800`, crouch `250` cm/s |

| Largest camera jump in one frame | Earlier camera | Now |
|---|---|---|
| Walking through a front door, 60 / 25 FPS | `6.3` / `15.1` cm | `3.9` / `9.4` cm |
| Sprinting in through it, 60 / 25 FPS | `10.9` / `15.2` cm | `7.1` / `11.1` cm (12-24) |
| Corridor, room door, stairs | `8.7`, `16.7`, `8.7` cm | `3.8`, `4.6`, `4.6` cm |
| Turning `180°` in a second indoors (without the mouse's own swing) | `7.3` (`5.4`) cm | `10.6` (`6.2`) cm |
| Landing from a drop | `12.3` cm | `12.3` cm |
| Camera's cost a frame, both measured back to back | `0.10` ms | `0.10` ms; `0.16` ms on a busier PC |

### Open

- First person hides the whole body: arms and gun only, no legs when looking down.

## S02 · Health, Stamina & Stress
> 2026-12-19

Health and Stamina have ceilings that Trauma and Fatigue lower. Infection is lethal at 100.

![Health and Stamina ceilings, Infection and Bleeding](pictures/survivors_vitals.jpg)

![What raises and drains stress](pictures/survivors_stress.jpg)

### Details

| Vital | Current value |
|---|---|
| Health, Stamina | **100** each before skills; skills add `+6` per star (Fighting → Health, Cardio → Stamina) |
| Health ceiling | `max(Max − Trauma, Max × 0.10)` |
| Stamina ceiling | `max(Max − Fatigue, Max × 0.25)` |
| Trauma share of a wound | Claw `0.25` (only a hit ≥ 25% of Max), Bite `0.40`, Fall `0.50`, Explosion `0.60`, Bile `0` |
| Stamina cost | sprint `11`/s, ladder `8`/s, scope breath `10`/s, deep swimming `7.5`/s; regen `22`/s; exhausted `2.8` s |
| Infection | bite `+25`, bile `+10`, then `+0.05`/s; **100** lethal; symptoms from `50` |
| Bleeding | `1.5` Health/s, drip every `0.75` s; claws open a wound **30%** of the time, bites always |
| Stress | **0 – 100**; peak at `80`, re-arms below `55`, cooldown `15` s; bitten `+30`, near miss `+12`, companion dies `+35` |
| Persona | **20** base personas and **12** archetypes shown on the dice screen under each name |

## S03 · Skills & Traits
> 2026-12-19

Four skills in stars and two traits out of 24 for each survivor.

![XP per star, effects per star, and the 24 traits](pictures/survivors_skills.jpg)

### Details

| Thing | Current value |
|---|---|
| Cardio, per star | `+6` max Stamina, `−4%` sprint and swim cost |
| Wits, per star | `+12%` search speed, `−6%` crash risk when searching fast, `−5%` crouch noise |
| Fighting, per star | `+6` max Health, `−5%` melee stamina cost, `+6%` melee power |
| Shooting, per star | `−7%` recoil, `−6%` reload time, `−8%` scope sway |
| XP per star | 1→2 `100` · 2→3 `200` · 3→4 `350` · 4→5 `550` · 5→6 `800` · 6→7 `1200` (**3,200** in all) |
| XP awards | sprint `2`/s, climb `3`/s, swim `2`/s, search `10`, fast search `12`, stealth kill `25`, melee hit `6`, headshot `12` |
| Traits | **24**: 8 positive, 8 neutral, 8 flaws; each survivor rolls **2** that do not conflict |
| Examples | Steady Hands `+1` Shooting and recoil ×0.9; Pack Mule `+1` Cardio and `+15` Stamina; Former Medic `+1` Wits, `+10` Health, search ×1.15 |

## S04 · What E Does
> 2026-12-21

Every interaction goes through one system, and the prompt says what E will do.

### Details

| Thing | Prompt |
|---|---|
| Containers and furniture | search, over time |
| Items and guns | take |
| Doors and cars | open, close, get in |
| A fallen survivor's pack | Take pack |
| Fire escapes | Climb up, Climb down |
| Windows | Climb through: breaks the pane first, and the shards can cut |
| Companions and strangers | Talk |

## S05 · Save & Load
> 2026-12-24 · #229

**Load Game** on the title screen lists the saved games, newest first, and goes on with the one picked: the same city, the survivors with their packs and guns, searched containers, doors, broken windows, moved cars and the time of day. The game saves by itself while you play and when you leave, and the group's death deletes its save.

![The Load Game screen: one save whose last write was damaged, one good, one damaged, one from an older version](pictures/save_load_screen.jpg)

![The same spot before saving and after quitting and loading](pictures/save_load_before_after.jpg)

![Loaded while sitting in a driven car](pictures/save_load_in_car.jpg)

### Details

| Thing | Current value |
|---|---|
| When it saves | every `3` min, `10` s into a new game, `1` s after a death, on main menu, quit and closing the window; not behind the loading screen, not while nobody standing has health left |
| Each survivor | looks, clothes, traits, skills and XP, health, stamina, trauma, fatigue, infection, fever, bleeding, stress, pack, guns and ammunition, melee weapon, place, who you control, orders, car seat; the dead stay where they fell |
| The city | made again from its seed; kept: doors, broken windows, searched containers and what is left in them, searched car boots, dropped packs, driven or pushed cars (place, fuel, lights), time of day, time played, kills |
| Zombies | not saved: the streets fill round you as in a new game, none nearer than `12` m |
| Files | `%LOCALAPPDATA%\MakeAlive\SaveGames`, one per New Game, each with the save before it as a backup |
| Damaged or older file | listed with the reason and no Load button; a damaged last save offers the backup |
| Cost of a save | `1 – 7` ms on the game's thread, about `13` KB, written in the background |
| Checked | in the editor's build: New Game, one of each changed, process quit, loaded and compared (`65` values); only a guard's facing and a bleeding companion's health moved on. The installed game did the same on 12-24 (`67` values; a dead survivor lists no gun after loading). Check: `python tools\P119_SaveLoad_WaveOne\check.py`, with `--packaged` for the installed game |

### Open

- Strangers and their groups are not saved.
- Ammunition boxes and silencers lying on the street are there again after a load.
- There is no way to delete a save from the screen, and every New Game adds one.
- A save from the editor's build does not fit the installed game's city (`D02 S01`); what does not match is left out and logged.
- The gun plugin has no save and load of its own: the game reads its private rounds and silencers.

## S06 · Companions
> 2026-12-24 · #230

Your companions copy you: they sneak, walk, run, sprint and stop when you do, and draw or put away their weapon when you do, never by themselves. They carry their own guns, shoot, reload, and keep up after a fight. **H** puts your weapon away or draws it; aiming, firing or choosing a gun draws it too.

![In the city: a companion shoots beside the survivor who has drawn](pictures/companions_city.jpg)

![Walking, running, sprinting and sneaking together](pictures/companions_gaits.jpg)

![Weapons away, drawn, drawn while sneaking, and running after a TAB](pictures/companions_draw.jpg)

### Details

| Thing | Current value |
|---|---|
| Drawn | the gun stays in the hands, lowered, until you aim or fire; before, it went to the back `2` s after each shot |
| Put away | on the back, a pistol at the thigh; the screen says **H DRAW** |
| Copying a change | after `0.13 – 0.47` s, never two companions at once, and not always the same one first |
| Falling behind | from `3.3` m off their place, one gait faster until back; at most `880` cm/s; while you sneak they stay crouched |
| You stop | everyone within `6` m stops where they are; others come up first |
| A zombie near, weapons away | they shove and dodge; nobody draws |
| Weapons drawn, sneaking | nobody shoots before you do or a zombie attacks one of the group; then they are free to for `8` s |
| You fire a silenced gun while sneaking | only companions with silenced guns join in |
| Weapons drawn, not sneaking | they also shoot at zombies that are after the group, up to `20` m, never past a friend |
| You leave a fight | they leave it too: `12` m from you standing, `7` m walking, at once when you run |
| A friend is held | they get the zombie off, by a shot if nobody is in the way, else a shove: free after `0.2` to `0.7` s in four staged holds; in a fight it took `0.3` to `1.8` s, and a bite takes `1.8` s, so help can come too late |
| Bandage | one leaves their pack each time |
| Told to stay | they stay, and still draw and put away with you |
| TAB | the sneak and the drawn weapon go on with the next survivor |
| Strays | walk (`275` cm/s) instead of running everywhere |

| Checked in the game with real key presses | Result |
|---|---|
| `58` s of running and walking after a fight | `3.5` and `4.7` m from the player half the time, `7.2` m at most; before, `6.6` m, up to `14.6` m |
| Sneaking with weapons drawn, a zombie in plain sight | no shot in `7` s; both companions shot after the player did |
| A zombie `1.1` m away, weapons away | nobody drew |
| Rounds that hit a zombie, in that fight | `24` of `28` in one fight, after the last change to their aim; `6` of `77` in the full check just before it |
| Copying your gait, once a change is copied | always the same gait, or one faster to catch up |
| Save and Load | their guns, rounds and drawn weapon come back |

Check: `python tools\P372_Companions_WaveOne\check.py`

### Open

- Tried by script in the editor's build, not by hand; it is in the installed game since 12-24, where only one live shot was run.
- The full check has not run on the final build: only the holding-fire and fight scenes have, once.
- Never tested: strays walking, a stagger's slowdown kept while aiming, only silenced guns joining a silenced shot, and companions opening fire when a zombie attacks while you all sneak.
- The player could not be hurt in these checks, so they do not show whether the group survives a fight.
- Every survivor has the same nine guns and starts with the AK-47, so the companions look armed alike.
- Companions do not follow up fire escapes.
- A long coat shows spikes at the back when its wearer crouches.
