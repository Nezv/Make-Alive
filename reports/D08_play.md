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
| Crouched under a low ceiling | `135` | `72` | `+12` | `86` |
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
| Speeds | walk `500`, sprint `800`, crouch `250` cm/s |

| Largest camera jump in one frame | Earlier camera | Now |
|---|---|---|
| Walking through a front door, 60 / 25 FPS | `6.3` / `15.1` cm | `3.9` / `9.4` cm |
| Sprinting in through it, 60 / 25 FPS | `10.9` / `15.2` cm | `9.6` / `8.3` cm |
| Corridor, room door, stairs | `8.7`, `16.7`, `8.7` cm | `3.8`, `4.6`, `4.6` cm |
| Turning `180°` in a second indoors (without the mouse's own swing) | `7.3` (`5.4`) cm | `10.6` (`6.2`) cm |
| Landing from a drop | `12.3` cm | `12.3` cm |
| Camera's cost a frame, both measured back to back | `0.10` ms | `0.10` ms; `0.16` ms on a busier PC |

### Open

- The body does not visibly crouch, so under a low ceiling the standing back fills the left of the view and the head is cut off.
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
