<!-- What the game is now, one `#` page per area, `##` sections with a `> as of` line. tools/page.py puts it into Make-Alive.html.
Rewrite a section in place when it changes: no history, evidence or run folders. What is left to do goes in PROGRESS.md.
Pictures: JPEG, at most 1400 px wide, in docs/pictures/. -->

# Survivors

## Bodies
> as of 2026-12-19

Every survivor is a MetaHuman, a woman or a man, scaled to the height the dice rolled. A new game rolls three.

![Three survivors on the dice screen](pictures/survivors_dice.jpg)

| Thing | Current value |
|---|---|
| Female body | `/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Body/SKM_MHC_HeroFemale_BodyMesh`, built height **169.8 cm** |
| Male body | `.../MHC_HeroMale/Body/SKM_MHC_HeroMale_BodyMesh`, built height **178.9 cm** |
| Rolled height | **162 – 168 cm**, both sexes (set by Nez: 165 ± 3); the body is scaled by rolled height ÷ built height |
| Age | **18 – 45** |
| Skin | **6** skin tones |
| Group | **3** survivors per roll; the sex of each is random |
| Capsule | radius **40**, half-height **90** cm (crouched **55**) |
| Presets | `DA_Survivor_Female`, `DA_Survivor_Male` in `Content/Authored/Data/Survivors/` |

## Faces and hair
> as of 2026-12-19

The dice change hair style, hair tone, eyes, beard, age and name.

![Ten faces from the dice screen](pictures/survivors_faces.jpg)

| Thing | Current value |
|---|---|
| Hair styles | **10** per sex, parametric meshes from `assets/hair/hair_roster.json` |
| Women's styles | spirals, loose, side pony, round bob, wolf, straight, short, braids, twin tails, buzz |
| Men's styles | quiff, ember, side sweep, curtains, razor shag, mullet, topknot, half tail, tide, locs |
| Hair tones | **8**: black, dark brown, brown, auburn, ginger, dark blonde, blonde, grey (black and dark brown are the most common) |
| Eyes | **5** colours (iris textures `/Game/Dice/Eyes/T_Iris...`) |
| Beards | men **55%** chance, **6** groomings; women none |
| Names | **4** cultures (French, English, Japanese, Chinese) in `Authored/Data/Names/names.json`, written in each culture's order |

## Clothes worn
> as of 2026-12-22

One Mutable object per sex, with a slot per layer. Everyone gets the polo, jeans and boots, and the roll may add an outer layer. The jacket, sweatshirt and zippered jacket are their 3D source models themselves, reduced to 50,000 triangles near (20,000 / 8,000 / 3,000 further off), one per sex.

![In the game: the three outer garments, and each on a slim, a heavy and a broad body](pictures/survivors_clothes.jpg)

| Slot | Options now |
|---|---|
| InnerTop | `Polo` |
| OuterLayer | `None`, `Overcoat`, `Sweatshirt`, `Jacket`, `Zippered` (hoodie roll → Sweatshirt, work-jacket roll → Overcoat, leather-jacket roll → Jacket or Zippered by dye) |
| Bottoms | `Jeans` |
| Footwear | `Boots` |
| Headwear | slot exists, **no mesh yet** (always `None`) |
| Other controls | `DirtAmount`, `BloodAmount`, `TearMaskStrength`, per-slot tints (`FabricTint`, `TintOuterLayer`, `TintBottoms`, `TintFootwear`), `BodySlim`, `BodyHeavy`, `BodyBroad` 0 – 1 |
| Any body | the body and every garment share the three shapes, so the cloth follows any mix at run time. **Rolled survivors do not use them yet**: they differ by sex and height only (try it: console `MA.Build Slim+Heavy+Broad`) |
| Build time | `0.1` – `0.7` s per survivor |
| Cost of an outer garment | on the dice stage, one survivor on screen, against polo only: `+1.5` – `3` ms GPU close up, `+0.4` – `1.3` ms at play distance (overcoat `+1.4` / `+0.4`); three 2048 px textures each, about `11` MB |
| Damage | the dismemberment cut zones (head, arms, legs) remove the sleeve or trouser leg |
| Content | `Authored/Characters/Mutable/Wave3_M1/` (polo, jeans, boots, overcoat), `Wave4/` (jacket, sweatshirt, zippered) |

Open:

- The hat slot has no mesh.
- Everyone wears the same jeans and boots.
- The hood is always up, and hides the hair.
- The jacket's cloth stretches under a raised arm and can open in small slits there.

## Wardrobe models
> as of 2026-12-22

18 garments exist as models and 7 are worn in the game. The picture is of the Blender models, from before the three Wave 4 garments were rebuilt.

![All 34 garment meshes, women and men (Blender)](pictures/survivors_wardrobe.jpg)

| Item | Wave | Sexes | LOD0 triangles | Slot in the game |
|---|---|---|---|---|
| Tee | Wave 3 | F, M | F `6,114` / M `7,349` | none yet |
| Polo | Wave 3 | F, M | F `9,675` / M `10,441` | InnerTop (always drawn) |
| Henley | Wave 3 | F, M | F `6,638` / M `7,463` | none yet |
| Flannel | Wave 3 | F, M | F `10,153` / M `10,628` | none yet |
| Hoodie | Wave 3 | F, M | F `12,734` / M `14,048` | none yet (a hoodie roll draws the Sweatshirt) |
| Leather jacket | Wave 3 | F, M | F `11,992` / M `11,281` | none (a leather-jacket roll draws Jacket or Zippered) |
| Work jacket | Wave 3 | F, M | F `10,786` / M `10,342` | none (a work-jacket roll draws the Overcoat) |
| Overcoat | Wave 3 | F, M | F `13,496` / M `13,496` | OuterLayer (rolled) |
| Jeans | Wave 3 | F, M | F `9,228` / M `9,488` | Bottoms (always drawn) |
| Cargo trousers | Wave 3 | F, M | F `7,622` / M `7,784` | none yet |
| Leggings | Wave 3 | F only | F `5,636` | none yet |
| Skirt | Wave 3 | F only | F `6,080` | none yet |
| Boots | Wave 3 | F, M | F `8,312` / M `8,164` | Footwear (always drawn) |
| Sneakers | Wave 3 | F, M | F `7,832` / M `7,812` | none yet |
| Beanie | Wave 3 | F, M | F `7,320` / M `7,320` | Headwear slot, **no mesh wired** |
| Jacket | Wave 4 | F, M | F `50,000` / M `50,000` | OuterLayer (rolled) |
| Sweatshirt | Wave 4 | F, M | F `50,000` / M `50,000` | OuterLayer (rolled) |
| Zippered | Wave 4 | F, M | F `50,000` / M `50,000` | OuterLayer (rolled) |

## Poses
> as of 2026-12-22

**48** poses on the dice screen, taken from photos of real people with Motion (P363). Each is a loop for her and one for him: they breathe, shift their weight, both feet stay down and the hands stay on the weapon.

![Four groups on the dice screen](pictures/survivors_poses.jpg)

| Weapon | Poses | Which |
|---|---|---|
| no weapon | 14 | Arms crossed; Boots apart; Hand at the chest; A hand at the coat; Fists up; Holding the arm; Hands taped, chin up; Hands in the pockets; Pointing; Sitting, leaning in; Out of breath; Squatting; Sitting, head down; Hand on the wound |
| baseball bat | 5 | Bat across the body; Bat in both hands; Bat, sitting high; Bat on the shoulder; Bat trailing |
| fire axe | 5 | Axe across the hips; Axe at the side; Axe held low; Axe on the shoulder; Axe upright |
| katana | 3 | Katana drawn across; Katana, point down; Katana by the shoulder |
| knife | 3 | Knife across the chest; Knife up, hand on the hip; Knife low |
| shovel | 3 | Shovel over the shoulder; Both hands on the shovel; Shovel planted |
| crowbar | 2 | Crowbar in both hands; Crowbar hanging |
| machete | 2 | Machete held out; Machete, low and wide |
| lead pipe | 2 | Pipe held out; Pipe on the shoulder |
| sledgehammer | 2 | Sledgehammer, on one knee; Sledgehammer, sitting |
| tire iron | 1 | Tire iron, hand on the hip |
| AK-47 | 3 | Rifle across the chest; Rifle, low ready; Rifle muzzle up |
| Dragunov | 1 | Rifle, on one knee |
| P19 pistol | 1 | Gun up, hand on the hip |
| SPAS-12 | 1 | Shotgun at the hips |

| Thing | Current value |
|---|---|
| Who gets which | by persona (what the archetype tends to, nerves, better with a gun or in a brawl); never the same pose twice in a group, seldom the same weapon |
| The weapon | the pose brings it: the roll gives nobody a starting weapon yet |
| Clothes | a weapon keeps **2.5 – 5 cm** from the skin, room for the jacket and the hooded sweatshirt |
| One pose | `assets/poses/dictionary/<name>.json`, described in `assets/poses/FORMAT.md` |
| In the game | `DA_PoseSet` (`UMAPoseSet`), clips in `Content/Authored/Animations/MenuPoses/`; `MA.MenuPoses 0` shows the idle |

Add a pose: Motion → Photos → drop the picture → drag what is wrong → tags → **Save to dictionary**. Then `python tools\P363_Poses_WaveOne\build_poses.py`, and `import_poses.py` in the editor (`tools\unreal\live.py run`).

## Health, stamina and stress
> as of 2026-12-19

Health and Stamina have ceilings that Trauma and Fatigue lower. Infection is lethal at 100.

![Health and Stamina ceilings, Infection and Bleeding](pictures/survivors_vitals.jpg)

![What raises and drains stress](pictures/survivors_stress.jpg)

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

## Skills and traits
> as of 2026-12-19

Four skills in stars and two traits out of 24 for each survivor.

![XP per star, effects per star, and the 24 traits](pictures/survivors_skills.jpg)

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

## Third-person camera
> as of 2026-12-22

One camera on springs, third and first person (**T**), a focus on **G**. It reads what the survivor is doing and where, and glides to the framing for it. The mouse aim is never delayed, and the camera does not move a shot.

![The same places in the game, the earlier camera and this one](pictures/camera_before_after.jpg)

![Sprinting in through a front door, eight frames](pictures/camera_door_walk.jpg)

![First person, and G held](pictures/camera_views.jpg)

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

Open:
- The body does not visibly crouch, so under a low ceiling the standing back fills the left of the view and the head is cut off.
- First person hides the whole body: arms and gun only, no legs when looking down.

## Walking looks wrong
> as of 2026-12-20

Survivors slide, because the speeds in the code do not match the animation clips, and AI survivors never leave the idle pose (P362).

| Thing | Value |
|---|---|
| Speeds the code asks for | walk 500, sprint 800, crouch 250, companion catching up 1000 cm/s |
| Clips there are | walk 300 and jog 600 cm/s; no sprint and no crouch clip |
| Clips sped up to match | no: the blend space stops at 600 cm/s |
| Companions | the animation needs an acceleration, and path following gives none, so they glide in the idle pose |
| Foot lock | off on every MetaHuman body, which has no IK foot bones |

# Weapons

## Reloading
> as of 2026-12-22

The hands work each gun's own magazine, bolt or loading port; the shoulders and head follow Unreal's reload clip while the legs keep walking. The magazine leaves and enters with the hand. An empty gun drops the old magazine and is racked; a part-used magazine is kept. The reload times did not change, and Shooting still shortens them.

![In the game: the P90, AK-47, bolt-action T-5000 and SPAS-12 being loaded](pictures/weapons_reload.jpg)

| Gun | Seconds | How it loads |
|---|---|---|
| P19 | `1.4` | magazine in the grip, slide |
| P90 | `2.2` | magazine along the top |
| Type 95 | `2.4` | bullpup: magazine behind the grip |
| AK-47 · AS Val · Dragunov | `2.5` · `2.2` · `2.8` | magazine in front of the grip, handle on the right |
| USAS-12 | `3.0` | drum of shells as a box magazine |
| SPAS-12 | `0.5` a shell | shell by shell from the belt, pump after an empty gun |
| Orsis T-5000 | `3.2` | box magazine; the right hand works the bolt |

## Recoil
> as of 2026-12-22

| Thing | Current value |
|---|---|
| Gun in the hands | kicks back, up and round on a spring; back in about a third of a second; shoulders and spine give with it |
| Aim | each shot climbs and drifts; `35%` stays until the burst ends, then `80%` of that comes back; the camera takes the rest as a jolt |
| Less when | aiming (`×0.6`), crouched (`×0.75`), Shooting stars (`−7%` each) |
| Cost | `0.02` – `0.08` ms of game thread a frame while firing, on average |

Open:

- Only the gun of the survivor you control is drawn: companions and other players show no gun, reload or recoil.
- The first-person reload was not looked at.
- In some reload frames a patch of skin and collar shows past the jacket at one shoulder.

# Zombies

## Models
> as of 2026-12-19

Every zombie is the same "SlowWalker" mesh with four levels of detail.

![A group at 4 m in the game](pictures/zombies_group.jpg)

| Thing | Current value |
|---|---|
| Mesh | `SK_SlowWalker` (+ `SK_SlowWalker_Skeleton`, `SK_SlowWalker_PhysicsAsset`) |
| Materials | `M_Walker`, `M_Boots`; textures `T_WalkerColor`, `T_WalkerLower`, `T_WalkerNormal` |
| LOD triangles | 29,590 · 14,792 · 7,396 · 2,958 |
| LOD screen sizes | 1.0 · 0.3 · 0.15 · 0.07 |
| Pool | 56 actors (`MA.Zombie.PoolSize`, clamp 0 – 128) |
| Capsule | radius 36 cm, half-height 88 cm standing, 38 cm crawling |
| Gear and parts | helmet and vest slots, severed-limb actors, gore (`MA.Gore` = 1) |

## Animations
> as of 2026-12-21

Five clips move the body, picked by state and speed. Attack, hit, notice, get-up and death clips were added on 12-21.

| Clip | Plays when | Rate |
|---|---|---|
| `AS_Idle` | speed at or under 5 cm/s (12 to leave Roaming) | 0.88 + 0.025 × (seed mod 10) |
| `AS_Roaming` | moving, not chasing | speed / 40, clamped 0.55 – 1.65 |
| `AS_Chasing` | chasing | speed / 90, clamped 0.64 – 1.55 |
| `AS_GettingUp` | after knockdown, or an ambient zombie lying | clip length / 6.5 s |
| `AS_GettingUpSit` | getting up from seated | clip length / 4.1 s |

## What they notice
> as of 2026-12-19

By sight, in a forward cone and a short ring all round, and by sound, with a radius for each sound. A closed wall cuts a sound to 45% of its radius.

![Sight cone and hearing radii](pictures/zombies_senses.jpg)

| Sight | Value |
|---|---|
| Cone | 18 m, 110° wide |
| All-round ring | 5 m |
| Flashlight on | ×2.2 → 39.6 m |
| Crouching | ×0.55 → 9.9 m |
| Torch and crouched | 21.8 m |
| Line of sight | needed (`ZombieSight` trace); 5 checks/s, at most 12 traces a frame |
| Flashlight in face | beam within 8° of the face, closer than 22 m: +25 anger at once |

| Sound | Radius |
|---|---|
| Explosion | 180 m |
| Shotgun / sniper | 145 m |
| Assault rifle | 125 m |
| Pistol | 90 m |
| Breaking glass | 55 m |
| Thrown bottle | 42 m |
| Door barge | 35 m |
| Suppressed shot | 20 m |
| Melee hit | 16 m |
| Sprint step / hard sprint | 14 m / 22 m |
| Walk step | 6 m |
| Crouch step | 2.5 m |

Open:

- Bushes do not hide anyone yet.

## Anger and behaviour
> as of 2026-12-19

Anger from 0 to 100 picks the state, and the state picks what the zombie does.

![The four anger states](pictures/zombies_anger.jpg)

| Thing | Current value |
|---|---|
| Thresholds | Suspicious 15 · Hunting 45 · Frenzied 80 (2 points of hysteresis going down) |
| Sound gain | 20 × energy × sensitivity / (1 + (d / R0)²), R0 = ¼ of the sound's radius |
| Sight gain | 14 anger/s; decay stops while the target is seen |
| Half-life | 18 s (scaled by archetype half-life / 12) |
| Forgetting | under 10 anger for 5 s drops the target |
| Groan | every 4 s while frenzied, 18 m, rallies others up to anger 60 |
| Activities | idle twitch 2–4 s · feeding 3–6 s · wander (1500 cm) · investigate · look around 8–12 s · pursue · bash door · attack |
| Move speed | wander ½ walk · suspicious walk · hunting chase · frenzied ×1.1 (defaults walk 90, chase 180 cm/s; Shambler actor caps 65 walk / 95 chase) |
| Crowd around a target | ring slots 95–220 cm, engage at 1500 cm, disengage at 1800 cm, separation 66 cm |

## Attacks
> as of 2026-12-19

A claw swipe, an ankle bite from crawlers and a bite that holds the survivor.

![Attack reach and the bite hold](pictures/zombies_attacks.jpg)

| Attack | Value |
|---|---|
| Claw | range 165 cm, cooldown 1.1 s, needs an arm |
| Attack trigger | within 155 cm |
| Ankle bite | range 125 cm, 0.8 × bite damage, victim slowed ×0.55 for 3 s |
| Front lunge | 115 cm, within 60° of facing |
| Bite grapple | lock 1.8 s, cooldown 8 s; frenzied (anger ≥ 80) or a close lunge |
| Grapple outcome | break free: shove 480 cm/s, 45 poise, 12 s immunity; or neck bite 2.2 × bite damage |
| Default damage | bite 15, claw 10, infection 10 per bite (default; each class has its own) |

## Damage and dismemberment
> as of 2026-12-20

Damage goes to a body zone, and the head, arms and legs can come off. Seen in the game in the editor build.

![Severing points and damage rules](pictures/zombies_damage.jpg)

| Thing | Current value |
|---|---|
| Health (default; each class has its own) | 100 |
| Headshot | ×3.5 |
| Head pop | one round ≥ 70, or ≥ 90 accumulated; the head comes off and kills |
| Limb threshold | 50 each (default; each class has its own) |
| Helmet | takes 0.15 × damage, 120 durability, then flies off |
| Vest | bullets 35 %, melee 65 % of the damage |
| Stagger / knockdown | stagger at 30 poise; knockdown at 2.5× that or a 30-damage blast; poise recovers 25/s |
| Knockdown time | ragdoll 2 s, get-up 6.5 s (4.1 s from sitting), 2.5 s before the next |
| Legs lost | one leg: speed ×0.3 and crawling; both: ×0.2; fall 1.1 s |

Open:

- Not checked over the network.

## Hordes
> as of 2026-12-19

Distant zombies are light crowd entities, and the near ones become full actors.

![Crowd rings around the player](pictures/zombies_horde.jpg)

| Thing | Current value |
|---|---|
| High (full actor) | under 40 m, leaves at 45 m, max 24 |
| Medium (pooled actor) | under 85 m, leaves at 90 m, max 24, 15 Hz, forced LOD3 |
| Low | Mass entity only |
| Classifying | 5 Hz, 4 promotions per pass; swaps keep limbs, health, armour, anger |
| Ambient seeding | up to 18 per explored area, 14–36 m from the player, ≥ 12.5 m from players, 2.6 m apart |
| Tracked / awake | 160 seeded (`SeedPopulationCount`) · 20 awake (`MA.Zombie.ActiveCap`) |
| Heat grid | 50 m cells; rifle 1.0, suppressed 0.15, melee 0.06, sprint step 0.025, explosion 1.6; half-life 20 s |
| Heat ≥ 3 | nearby zombies go to the loudest origin (anger 30) |
| Heat ≥ 6 | reinforcements (anger 55), one per 1.5 s, 35–90 m out of view and ≥ 35 m from the camera |

## Classes
> as of 2026-12-20

Six classes are loaded in the game, and the city rolls a mix of them. They all share one mesh for now.

![Values for each class](pictures/zombies_classes.jpg)

| Class | Health | Walk / chase (cm/s) | Hearing | Notes |
|---|---|---|---|---|
| Shambler | 100 | 90 / 150 | ×1.0 | limbs 40 / 45 / 45 / 55 / 55, stagger 25 |
| Fresh Runner | 70 | 130 / 480 | ×1.4 | |
| Crawler | 60 | 45 / 110 | ×0.8 | 85 % spawn pre-severed |
| Heavy Bloated | 300 | 70 / 140 | ×0.9 | bile rupture |
| Armored Security | 180 | 85 / 220 | ×1.1 | helmet and vest |
| Screamer | 65 | 100 / 200 | ×2.0 | shriek |

# World

## Cities
> as of 2026-12-23

A city is generated from its seed when a new game starts: streets, buildings, river, farms and forest. The same seed gives the same city on every computer.

![Skylines of three cities](pictures/city_skylines.jpg)

**The buildings: 137 models, from 1 to 40 floors** (before: 66, none of 8, 9 or above 10 floors).

![All 137 models side by side](pictures/city_library.jpg)

![Buildings by number of floors, before and after](pictures/city_floors.png)

| | Before | Now |
|---|---:|---:|
| Models | 66 | 137 |
| Tallest building, floors | 10 | 40 |
| Models used in one city | 40 – 42 | 115 – 122 |
| The same model among a building's 3 nearest | 37 – 41 % | 4 – 6 % |
| The same model within 70 m | 84 – 86 % | 52 – 55 % |

- **New kinds:** office and flat towers, a hotel, stepped towers, an unfinished tower, a parking garage, houses in several styles, row houses, a farmhouse and barns, a motel, bank, church, library, cinema, gym, diner, bar, laundromat, clothes, hardware and gun shops, pharmacy, garage, petrol station, warehouses, factory, fire station and town hall.
- **Heights** follow the distance to the centre, the street's rank and the district, with chance on top. The size of the city sets how high its middle may go. Towers stand apart, with middling buildings between them.
- **Neighbours:** no two equal models next to each other, except row houses, which repeat along their own side of the street but never next door. Corners get corner buildings, gaps become yards and car parks.
- **Facades:** 28 looks in real materials' weathered colours.
- **What you can enter:** every building's ground floor, every stair up to the roof, and every floor of buildings up to 7 floors. Two of ten floors are open too. In the other 25 of 8 and more floors these are the lobby, one to three floors above it, often one in the middle and the top one; in the unfinished tower 18 of 24. The other floors are shut: a locked steel door on the stair, a dead lift in the lobby, blinds in the windows.
- **From far away** each building has two lighter versions; the lightest is never hidden, so the skyline stays.

![A street before and after, from the same place](pictures/city_streets.jpg)

![Rooms in the new buildings](pictures/city_interiors.jpg)

![Three rooms and a shop, untouched and fully looted](pictures/city_looted.jpg)

**Speed**, the same street in Valanstead (seed 2611), start look, measured the same evening (editor build). The laptop's card changes its clock with heat, so the card's work is also given as time × clock:

| | Frame | Card's work | Triangles in view | Video memory |
|---|---:|---:|---:|---:|
| Old city, 2,011 buildings | 18.7 ms | 22.2 M cycles | 490,000 | 2,642 MB |
| New placement, still the old models, 1,437 buildings | 19.4 ms | 23.0 M cycles | 708,000 | 2,675 MB |
| Now, 1,996 buildings | 17.5 ms | 18.7 M cycles | 588,000 | 2,934 MB |

New Game gives control after 28 – 34 s instead of 45 – 61 s (editor build, three seeds).

200 cities in a row were generated and checked: no crash, no `CITYVALIDATE` error. In city 4242 a survivor walked from the street to the roof in 11 of 11 new buildings tried, up to 40 floors.

![Ten generated cities](pictures/world_seeds.jpg)

| Seed | City | Pattern | Wedge Angle | Farm Roads | Plots | Crop / Pasture / Orchard | Steads | Buildings | `CITYVALIDATE` |
|---:|---|---|---:|---:|---:|---|---:|---:|---|
| `4242` | Haleford | `#09 farmstead_estates` | 180° | 3 | **39** | 22 / 12 / 5 | 5 | 2,976 | `errors=0 warnings=0` |
| `710684` | Maribrook | `#09 farmstead_estates` | 0° | 3 | **31** | 18 / 7 / 6 | 6 | 2,576 | `errors=0 warnings=0` |
| `1001` | Ashormouth | `#09 farmstead_estates` | 210° | 3 | **35** | 18 / 10 / 7 | 7 | 2,645 | `errors=0 warnings=0` |
| `88888` | Valilmere | `#09 farmstead_estates` | 210° | 3 | **36** | 20 / 11 / 5 | 5 | 2,810 | `errors=0 warnings=0` |
| `123456` | Valiaby | `#09 farmstead_estates` | 150° | 3 | **36** | 17 / 12 / 7 | 7 | 1,570 | `errors=0 warnings=0` |
| `2026` | Garurmere | `#01 road_voronoi` | 300° | 4 | **33** | 24 / 9 / 0 | 8 | 3,730 | `errors=0 warnings=0` |
| `55555` | Ashershaw | `#01 road_voronoi` | 210° | 5 | **35** | 25 / 10 / 0 | 8 | 2,789 | `errors=0 warnings=0` |
| `31415` | Selenton | `#01 road_voronoi` | 270° | 2 | **27** | 20 / 7 / 0 | 6 | 3,088 | `errors=0 warnings=0` |
| `77777` | Halanham | `#01 road_voronoi` | 0° | 3 | **10** | 6 / 4 / 0 | 4 | 1,385 | `errors=0 warnings=0` |
| `99999` | Wenenholme | `#01 road_voronoi` | 0° | 2 | **8** | 8 / 0 / 0 | 1 | 2,354 | `errors=0 warnings=0` |

Open:

- Where a river pinches the farmland, few fields fit (seeds 77777 and 99999).
- Some rooms use stand-ins (benches as church pews, chairs as cinema seats): see Missing props.
- The decks of the parking garage have no cars: a car cannot stand indoors yet.
- The packaged game's street check cannot tell whether the game got slower. It starts a new game without a seed, so every package is timed in another random city with other people: 18.8 ms, 24.5 ms and 28.9 ms are three different streets. (The building counts once noted beside them are of the walk check, which is always city 2611.) It needs a fixed seed in `tools\unreal.ps1`.
- The laptop's processor slows down under load on some days, and then every build is slow. The same editor build, city and view took 17.5 ms on 12-23 at 02:53 and 35.3 ms at 12:42: the card did its part as fast as before, the processor took twice as long. Time a build only together with a control run of a known one.
- The packaged game in city 2611 has not been timed at the processor's full speed since the new buildings. On 12-23, slowed: 29.8 ms with a quiet street, 42.6 ms in play (before the new buildings, not slowed: 17.8 and 23.5 ms). The editor build was no faster in that hour. Video memory went from 2,457 to 2,692 MB.
- One seed gives slightly different cities in the packaged game and in the editor build (2611: 2,023 and 1,996 buildings). It was so before the new buildings (2,033 and 2,011). Cause not found.
- The editor build crashed twice on 12-23, both times inside the engine's own code (data cache, shaders) (01:32 in city 4242, 12:08 at the change from menu to city 2611). The second one was a damaged memory block, whose cause is not found. The generator made both cities under the engine's memory guard without a fault; the whole game does not fit in memory that way. Neither crash came back in later runs, and the packaged game has not shown it.

## In the game
> as of 2026-12-23

Maribrook, seed 710684: 2,576 buildings, 1,743 roads.

![Maribrook in the game: skyline, centre, streets](pictures/world_maribrook.jpg)

![Its map](pictures/world_maribrook_map.jpg)

Open:

- Courtyards inside tight blocks show bare yellowish ground.
- On the right bank a strip of dirt shows between the quay wall and the water.

## Interiors
> as of 2026-12-22

Rooms have their own walls, floors and ceilings (paint, wallpaper, tiles, brick, wood, carpet), and every building has a looted level from its seed: 0, 25, 50, 75 or 100 %. The level decides which containers are already searched, how much is left in the rest, whether furniture is shoved or tipped, how worn the surfaces are and what lies on the floor. Markets, pharmacies and gun shops are usually stripped, homes and schools less so (`[MACityLootedSettings]` in `DefaultGame.ini`).

![The same home, supermarket and office at 0, 25, 50, 75 and 100 % looted](pictures/interiors_levels.jpg)

The walls that looked burnt wore the outside walls' colours and grime: on screen they measured 4 to 7 of 255, the furniture 14 to 51. A clean wall now measures 39 to 49.

![The same office before and after](pictures/interiors_before_after.jpg)

| Buildings at | 0 % | 25 % | 50 % | 75 % | 100 % | All |
|---|---:|---:|---:|---:|---:|---:|
| Seed 4242 | 620 | 728 | 729 | 539 | 360 | 2,976 |
| Seed 710684 | 581 | 656 | 610 | 421 | 308 | 2,576 |

In a supermarket the old look ran at 34.9 FPS (GPU 27.6 ms) and a 100 % looted one runs at 30.0 FPS (GPU 31.9 ms). The new surfaces by themselves cost nothing (GPU 27.1 ms at 0 %). `-MALootedForce=4` shows every building at one level.

Open:

- Rooms are still dim: lighting is on hold.
- The mess costs about 4 ms of GPU time in a supermarket.

## Missing props
> as of 2026-12-22

What the rooms ask for and we do not have (163 room types, 34 programs). **Needed**: the room is not believable without it, or a plain stand-in is in its place. **Nice**: it would add to it. **Free model**: the name on Poly Haven (CC0); `-` = none there, so to be modelled.

| Prop | Building: room | Missed | Free model |
|---|---|---|---|
| Church pew | church: nave | needed | - |
| Altar, wall cross, font | church: nave, narthex | needed | - |
| Cinema seat (row), screen, wall curtain | cinema: auditorium | needed | `projector_screen` (small) |
| Popcorn machine, ticket booth | cinema: foyer | needed | - |
| Fire engine | fire station: engine bay | needed | - |
| Turnout gear rail, hose rack, hose reel | fire station: engine bay, gear room | needed | - |
| Car lift | garage: repair bay | needed | - |
| Tyre stack, tyre rack, tyre changer | garage: repair bay, parts store | needed | `old_tyre` |
| Treadmill, exercise bike, rowing machine | gym: floor | needed | - |
| Cable machine, barbell rack, punching bag | gym: floor | needed | - |
| Beer tap, bottle shelf | bar: bar room | needed | `wine_bottles_01` |
| Pool table | bar: bar room | needed | - |
| Parked cars that can stand indoors | parking garage: decks | needed | `covered_car` |
| Double-sided library shelf | library: stacks | needed | `wooden_bookshelf_worn` |
| Teller window glass | bank: hall | needed | - |
| Wall of deposit boxes | bank: vault | needed | - |
| Mannequin | clothes shop: floor, stock | needed | - |
| Fitting cubicle | clothes shop: fitting room | needed | - |
| Stacked tumble dryers | laundromat: floor | needed | - |
| Tall pallet rack, forklift | warehouse: floor | needed | - |
| Lathe, machine press, drill press | factory: floor, machine shop | needed | `drill_press_01`, `old_drill_press` |
| Horse stall, tractor | barn: floor | needed | - |
| Scaffold, steel beam, rebar bundle | unfinished tower: open floors | needed | - |
| Luggage cart, suitcase | hotel: lobby, corridor, rooms; motel | needed | `vintage_suitcase` |
| Water cooler | offices, police, hospital, warehouse, bank: 10 rooms | needed | - |
| Towel rail, towel | homes, gym, barracks, police: wet rooms | needed | - |
| Pan, gas range, plate stack | diner: kitchen, floor | needed | `brass_pan_01` |
| Kettle, toaster, coffee machine | staff rooms, homes, barracks | needed | `vintage_electric_kettle` |
| Curtains, rug (made; no way to hang or lay them yet) | homes, school hall, barracks | needed | made |
| Council bench | town hall: council chamber | nice | - |
| Chandelier | town hall, hotel: lobby | nice | `Chandelier_01` to `_03` |
| Flag on a pole, marble statue | town hall: hall, chamber | nice | `marble_bust_01` |
| Card catalogue, globe, book pile | library: hall, reading room | nice | `book_encyclopedia_set_01` |
| Organ, candle stand, hymn books, robe rack, donation box | church | nice | `brass_candleholders` |
| Arcade cabinet, film posters | cinema: foyer | nice | - |
| Film projector, reel cans, wall speaker | cinema: projection, auditorium | nice | `filmstrip_projector_8mm` |
| Jukebox, neon sign | bar, diner | nice | - |
| Dart board | bar: bar room | nice | `dartboard` |
| Beer keg, bottle crate | bar: keg room | nice | `wine_barrel_01` |
| Turnstile, large potted palm | office towers, gym, hotel: lobby | nice | `pachira_aquatica_01` |
| Bed linen stack, towel stack, luggage rack | hotel, motel | nice | - |
| Ice machine, wall air conditioner | hotel, motel | nice | `exterior_aircon_unit` |
| Large wall mirror, gym bag | gym; changing rooms | nice | `ornate_mirror_01` |
| Breathing apparatus, fire axe, fire pole | fire station | nice | `wooden_axe` |
| Engine hoist, air compressor, oil drum | garage; factory, warehouse | nice | `old_military_compressor`, `Barrel_01` |
| Car battery, oil can, motor oil shelf, jerry can, windscreen bucket | garage, petrol station, homes | nice | `small_oil_can_01`, `metal_jerrycan` |
| Propane cage | hardware shop, petrol station | nice | `propane_tank` |
| Timber rack, paint shelf, tool stand, power tools | hardware shop | nice | `tool_cart` |
| Cement mixer, cement bags, brick pallet, plastic sheet | unfinished tower | nice | `cement_bag` |
| Hard hat, hi-vis vest, wheelbarrow | unfinished tower: office, floors | nice | - |
| Overhead crane, robot arm, steel vat, steel bar rack | factory | nice | `overhead_crane` |
| Welding set | factory: machine shop | nice | `portable_welding_cart` |
| Strapping roll, shipping container indoors | warehouse | nice | made (container) |
| Ticket barrier, wheel stop, traffic cone | parking garage | nice | - |
| Greeting card rack, blood pressure machine, pill bottle shelf | pharmacy | nice | - |
| Folded clothes table, shoe rack, handbag shelf, hat stand | clothes shop | nice | - |
| Reloading press, crossbow, antlers, hunting clothes, target posters | gun shop | nice | `bull_head` |
| Coin changer, clothes pile | laundromat | nice | - |
| Cash tray, cash bundles, coin bags, writing desk | bank | nice | - |
| Saddle rack, feed trough, milk churn, pitchfork, indoor hay | barn | nice | `wooden_bucket_01` |
| Dough mixer, proofer, tray rack, flour bin, sprayer, condiments, booth bench | pizza | nice | - |
| Time clock | shops: staff rooms | nice | - |
| Bicycle, pram, parcels | homes: lobby, garage | nice | `cardboard_box_01` |
| Lawn mower, vacuum cleaner, water heater | homes, hospital | nice | - |
| Doors, grilles, hatches and strip curtains of shops, cells and vaults (made; doorways take only the standard doors) | supermarket, convenience, pizza, burger, police, military, school | nice | made |
| Handrail, stair edge, floor number (made; stairs take no props yet) | stairs of shops | nice | made |

## Farms
> as of 2026-12-22

Each fenced plot is a field with one thing in it, dealt from the city's seed; plots side by side differ.

| Field | Height | Zombie sight, standing / crouched in it |
| :-- | --: | :-- |
| Corn, sorghum | 2.2 to 3 m | 0.15 / 0.15 |
| Sunflowers | about 2 m | 0.15 / 0.15 |
| Wheat | about 1.25 m | 0.7 / 0.15 |
| Soy, cabbages, pumpkins | under 0.6 m | 1 / 0.45 |
| Stubble, ploughed earth, pasture with bales, orchard rows | | 1 / 1 |

Sight is the share of a zombie's range that is left. Bullets pass through crops. Cars flatten nothing.

- Ground: ploughed earth with furrows along the rows, wheel tracks, a bare headland at the fence, weeds only at the edges.
- Plants: whole plants to about 25 m, flat cards to about 85 m, then a textured roof of the crop's colour. They sway with the wind and bend away from survivors and zombies.
- Frame rate in the middle of a corn field (RTX 3050 laptop, editor game): 14 to 19 FPS, against 25 at the same spot with the crops hidden.

![Every field from the game at 1.7 m](pictures/farms_fields.jpg)

A zombie or a survivor 4 m from the eye, with the crop drawn and hidden. In wheat only the top of the crouched head and the rifle's tip still show. The game has no crouch pose yet, so the crouched figure is lowered to crouch height for the picture:

![With and without the crop](pictures/farms_hiding.jpg)

Still unlike a real field:

- Up close the leaves are flat, hard-edged shapes, and inside corn or sorghum it is dark, with no clear corridor along a row.
- Sunflower heads are flat, with no seed texture.
- From 60 m up a field reads as one even carpet: no tramlines, few patches.
- Bales are plain cylinders and pumpkins one flat orange.
- Pine trees of the countryside still stand in some plots, and the plot's tractor is a block model.

### Plot layouts

Two of ten designs are in the game: #01 and #09, half of the seeds each.

![The ten farm designs over Haleford](pictures/world_farms.jpg)

| # | Style | Plots | Rural Roads | Character / Best For |
| :-: | :--- | ---: | ---: | :--- |
| **`01`** | **Road-First Voronoi** | `101` | `5` | Barkhead-style jittered Voronoi quilt cleanly sliced by curving exit lanes & highway |
| **`02`** | **Strip Furlongs** | `73` | `3` | `ref_city_distribution.jpg` parallel strip blocks with alternating angles & hedgerow trees |
| **`03`** | **Contour Ribbons** | `74` | `5` | Flowing curved bands hugging Haleford's NW flank with contour-following crop rows |
| **`04`** | **Midwest Section Grid** | `36` | `20` | Clean aligned rural road grid & large bold rectangular fields (`12k–30k m²`) |
| **`05`** | **Radial Spokes & Rings** | `28` | `7` | 5 real street exits extended radially, tied by 2 curving rural ring roads |
| **`06`** | **Bocage Sunken Lanes** | `32` | `43` | Organic 5–6 sided cells; lanes follow edges ONLY (zero cuts through fields) + thick tree hedges |
| **`07`** | **Hierarchical BSP Roads** | `23` | `8` | Top BSP cuts become roads, lower cuts become zero-sliver fenced fields |
| **`08`** | **Dual-Spine Valleys** | `53` | `2` | 2 sweeping S-curve valley roads with bold 2-tier interlocking plots on both sides |
| **`09`** | **Farmstead Estates** | `47` | `3` | 6 distinct homestead barn compounds, mixed crop/pasture & dotted orchard grids |
| **`10`** | **Barkhead Carpet** | `120` | `5` | Unbroken tight-seam agricultural belt wrapping Haleford's entire dry NW+N rim |

## Cars
> as of 2026-12-22

The city's intact cars drive: `E` gets in and out, and each keeps its paint and its loot. Up to 4 cars within 50 m of you are live; the others stand still until you come near. A companion standing at the bumper no longer stops the car (it can pass through them), and the wheels never climb onto people; zombies can hold a car. Four live cars cost about 1 FPS (29 to 28).

| Model | Top speed in a 14 s run, km/h |
|---|---:|
| Pickup | 68 |
| Police | 66 |
| 4x4 | 63 |
| Taxi | 63 |
| Sedan | 62 |
| Van | 57 |
| Ambulance | 54 |
| Army truck | 42 |
| Fire truck | 39 |
| Bus | 38 |

Open:

- Car windows show a checker pattern instead of glass in places.
- Rain falls in the city, but the ground does not look wet.

## What E does
> as of 2026-12-21

Every interaction goes through one system, and the prompt says what E will do.

| Thing | Prompt |
|---|---|
| Containers and furniture | search, over time |
| Items and guns | take |
| Doors and cars | open, close, get in |
| A fallen survivor's pack | Take pack |
| Fire escapes | Climb up, Climb down |
| Windows | Climb through: breaks the pane first, and the shards can cut |
| Companions and strangers | Talk |

# Performance

## Frame time
> as of 2026-12-22

**In normal play the processor is the limit, at about 41 FPS with the start look. The changes below reached about 49 FPS together; 60 FPS (16.7 ms) in play needs the code changes at the end.** In a quiet view the graphics card is the limit. There the set brings the card under 16.7 ms even at full resolution, except on the farm and, with the best look, the overview.

Installed build of 12-21 15:44, 1920 x 1080, city 2611, noon, plugged in, Balanced power plan. "Start look" is the lighting a new player gets (no Lumen, drawn at 73 % and scaled up); "best" is Lumen with virtual shadows at the same 73 %.

| Quiet view, no zombies | Start look: frame / graphics card | Best: frame / graphics card |
|---|---|---|
| Street | 16.4 – 18.6 / 15.9 – 16.6 ms | 28.4 – 31.9 / 27.0 – 28.7 ms |
| Overview | 14.2 – 15.9 / 13.1 – 13.5 ms | 24.7 – 27.1 / 21.8 – 23.1 ms |
| Farm | 24.3 – 25.4 / 24.0 – 24.9 ms | 32.0 – 32.7 / 30.9 – 31.8 ms |
| Supermarket | 15.6 – 17.6 / 11.4 – 11.5 ms | 24.2 – 26.8 / 20.0 – 21.6 ms |
| **Street in normal play** (zombies, survivor groups) | **23.5 – 25.9** / 15.7 – 16.2 ms, game code 22.8 – 25.3 | not measured |

The laptop slows down as it heats up (the same quiet street went from 7.9 to 13.1 ms of game code in one session), and other jobs kept the processor full during the play sessions. Compare only runs made next to each other.

## Where the time goes
> as of 2026-12-22

| Side | Cost | Cause |
|---|---|---|
| Physics (game waits for it) | 8 – 13 ms in play | About 7 ms is upkeep of the physics search tree. All 321,800 bodies of the city are marked movable (231,505 are furniture), so they sit in the tree that is copied again and again: `MACityGameplay.cpp:149`, `MACityRuntimeParts.cpp:52`. Over 16.7 ms a frame does it twice (`bSubstepping`) |
| Characters | 9 – 14 ms in play | Ticks 4.4 – 7, movement 3 – 4, animation 2.4 – 3.5. The stray survivor groups stand far away and run in full: about 2.5 ms |
| Surfaces and depth pass | 5.5 ms street, 10 ms farm | Repeated meshes hidden behind buildings are drawn anyway |
| Clouds | 2.1 ms street, 4.3 ms farm | Sampled more finely than the picture shows |
| Lumen, best look | 5 – 8 ms | Full quality; the light version looks the same here |
| Virtual shadows, best look | 0.7 – 1.7 ms card, 3 – 6 ms processor, 600 MB | Drawing calls and page upkeep |
| Nanite on buildings | 0.6 – 0.8 ms, 460 MB; best look 3 ms of processor | It saved nothing in either look: off since P370 (12-23), with two lighter far versions instead |

## What to fix first
> as of 2026-12-22

Measured, each alone against the unchanged game before and after it; noise 0.4 – 1.0 ms.

| # | Fix | Saves | Quality lost | Where |
|---|---|---|---|---|
| 1 | Physics tree: `p.Chaos.AccelerationStructureCacheOverlappingLeaves 0`, or `p.Chaos.AccelerationStructureUseDynamicTree 0` | the wait for physics 9.1 → 4.1 or 4.9 ms; the frame only 0.6 – 0.8 ms, inside the noise | none seen; touching many bodies at once may cost more | `DefaultEngine.ini`, `[SystemSettings]` |
| 1b | One physics step a frame: `bSubstepping=False` | the wait 9.1 → 5.9 ms; the frame 1.2 ms, inside the noise | ragdolls less steady at low frame rates | `DefaultEngine.ini:63` |
| 2 | No stray groups far away (tested with `MA.NPC.Groups 0`) | the frame about 2.5 ms, and the 0.53 s freeze | none, if they appear when the player comes near | `MANPCGroupSubsystem.cpp:304` |
| 3 | `r.InstanceCulling.OcclusionCull 1` | card: street 4.2, overview 1.1, farm 7.8, supermarket 1.8 ms | none in stills; not checked in motion (it uses the last frame, so things may pop in for one frame) | `Speed.cpp:21` |
| 4 | Light Lumen: `sg.GlobalIlluminationQuality 1` (best look) | card: street 7.6, overview 4.9, farm 3.7, supermarket 8.3 ms; 370 – 420 MB | none seen | `Options.cpp:1209` |
| 5 | Old shadows instead of virtual ones (best look) | 2.5 – 6 ms of frame, 600 MB | shaded walls a little lighter | `Options.cpp:1209` |
| 6 | Clouds: `r.VolumetricCloud.DistanceToSampleMaxCount 45`; `r.AmbientOcclusionMaxQuality 20` | card: 1.8 ms | none seen | `Speed.cpp:21` |

Not worth it: DLSS below "Performance" (it costs 2.7 – 3.2 ms itself; "Quality" and "Balanced" are slower than now), TSR (+3.5 ms), shorter view distance (0 ms), grass, hair, decals, mesh detail (0 ms). Cutting distant buildings saves 3.3 ms but removes the skyline.

## The set together
> as of 2026-12-22

Rows 3 and 6 for the start look, rows 3 to 6 plus `sg.ReflectionQuality 2` for the best look, measured together. The card then has room for full resolution instead of 73 %.

| Quiet view | Start look, card | same at 100 % | Best look, card | same at 100 % | Best look, frame |
|---|---|---|---|---|---|
| Street | 15.8 → **10.4** ms | 13.6 | 28.4 → **12.0** ms | 15.3 | 21.8 |
| Overview | 13.3 → **11.6** ms | 16.1 | 22.2 → **12.9** ms | 18.4 | 19.8 |
| Farm | 24.4 → **14.4** ms | 20.3 | 31.3 → **15.1** ms | 20.3 | 22.5 |
| Supermarket | 11.5 → **9.3** ms | 11.9 | 20.8 → **10.3** ms | 13.0 | 20.4 |

**In normal play, street, start look** (`UseDynamicTree 0`, 1b, 2, 3 and 6 together): 24.1 → **20.2 ms, 41 → 49 FPS**; game code 23.5 → 17.2 ms, card 16.1 → 10.6 ms (13.9 ms at full resolution). The render thread then limits, at 20 ms. Fights differ between sessions, so trust this to about 2 ms. The best look with virtual shadows and all of this ran at 25 – 28 ms; old shadows were not tried in play.

![Street: the best look today and with the set at full resolution](pictures/performance_street_best.jpg)

![Farm: the start look today and with the set at full resolution](pictures/performance_farm.jpg)

## Estimated, needs code
> as of 2026-12-22

Read from the function times, not measured; do not add them up.

| Change | Files | Expected | Risk |
|---|---|---|---|
| City parts `Static` instead of `Movable`, set before they are registered; furniture bodies only near the player | `MACityGameplay.cpp:149`, `MACityRuntimeParts.cpp:52` | about the 4 – 5 ms of physics wait of row 1, and seconds of loading | a static part cannot be moved or change its mesh later |
| Far zombies and survivors skip physics bones (`SkipAllBones`) | `MAZombieCharacter.cpp:1800`, `MASurvivorCharacter.cpp:410` | 1 – 2 ms | shots at far bodies need the refresh that `EnsureFreshBonesForTrace` already does |
| Pathfinding asked for asynchronously | `MAZombieMovementProcessor.cpp:453`, the zombie AI's path calls | about 1 ms, and no 10 – 36 ms peaks | paths arrive a frame later |

## Hitches and loading
> as of 2026-12-22

| What | Cost | Fix |
|---|---|---|
| Stray groups placed 15 – 20 s after control | one freeze of about 0.53 s | `MANPCGroupSubsystem.cpp:304`: one survivor per frame, or behind the loading screen |
| Pathfinding peaks | 10 – 36 ms | asynchronous paths |
| New Game to control | 31 – 45 s | navigation geometry 9 s, city actors 9 s, physics bodies 5 s, physics tree 4.5 s of game code: fewer bodies help all of them |

Video memory: 2.4 – 2.6 GB in the start look, 3.6 – 3.8 GB in the best one, of 6 GB; the installed game never reported "Video memory has been exhausted".

New Game crashed once in about 25 sessions (city 61485276) in `FRollCity::Arch`: a building type that was no longer in the list, because a refused swap removed the entry of a type still in use. The code that swapped types is gone (P370), and 200 cities in a row were generated without a crash.
