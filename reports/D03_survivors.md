# D03 · Survivors & Wardrobe

## S01 · Bodies
> 2026-12-19

Every survivor is a MetaHuman, a woman or a man, scaled to the height the dice rolled. A new game rolls three.

![Three survivors on the dice screen](pictures/survivors_dice.jpg)

### Details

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

## S02 · Faces & Hair
> 2026-12-19

The dice change hair style, hair tone, eyes, beard, age and name.

![Ten faces from the dice screen](pictures/survivors_faces.jpg)

### Details

| Thing | Current value |
|---|---|
| Hair styles | **10** per sex, parametric meshes from `assets/hair/hair_roster.json` |
| Women's styles | spirals, loose, side pony, round bob, wolf, straight, short, braids, twin tails, buzz |
| Men's styles | quiff, ember, side sweep, curtains, razor shag, mullet, topknot, half tail, tide, locs |
| Hair tones | **8**: black, dark brown, brown, auburn, ginger, dark blonde, blonde, grey (black and dark brown are the most common) |
| Eyes | **5** colours (iris textures `/Game/Dice/Eyes/T_Iris...`) |
| Beards | men **55%** chance, **6** groomings; women none |
| Names | **4** cultures (French, English, Japanese, Chinese) in `Authored/Data/Names/names.json`, written in each culture's order |

## S03 · Clothes Worn
> 2026-12-22

One Mutable object per sex, with a slot per layer. Everyone gets the polo, jeans and boots, and the roll may add an outer layer. The jacket, sweatshirt and zippered jacket are their 3D source models themselves, reduced to 50,000 triangles near (20,000 / 8,000 / 3,000 further off), one per sex.

![In the game: the three outer garments, and each on a slim, a heavy and a broad body](pictures/survivors_clothes.jpg)

### Details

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

### Open

- The hat slot has no mesh.
- Everyone wears the same jeans and boots.
- The hood is always up, and hides the hair.
- The jacket's cloth stretches under a raised arm and can open in small slits there.

## S04 · Wardrobe Models
> 2026-12-22

18 garments exist as models and 7 are worn in the game. The picture is of the Blender models, from before the three Wave 4 garments were rebuilt.

![All 34 garment meshes, women and men (Blender)](pictures/survivors_wardrobe.jpg)

### Details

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

## S05 · Poses
> 2026-12-22 · #197

**48** poses on the dice screen, taken from photos of real people with Motion (P363). Each is a loop for her and one for him: they breathe, shift their weight, both feet stay down and the hands stay on the weapon.

![Four groups on the dice screen](pictures/survivors_poses.jpg)

### Details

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

## S06 · Walking
> 2026-12-24 · #228

Survivors sneak, walk, run and sprint, each with its own movement, and a foot stays where it is put down. Companions move their legs at every speed, and crouching is a real crouch, still or moving, with a gun or without.

![The player at each gait, before and now](pictures/walking_player.jpg)

![A companion at each gait, before and now](pictures/walking_companion.jpg)

![Crouching, and moving with the gun up](pictures/walking_crouch_gun.jpg)

![In the city: crouched, under a low ceiling, behind cover, and sprinting to a door](pictures/walking_city.jpg)

### Details

| Gait | When | Speed `cm/s` | The clip's own speed `cm/s` | Foot drift a step, player, before → now `cm` | Companion, before → now `cm` |
|---|---|---|---|---|---|
| Sneak | crouched | `250` | `289` | `12.9` → `0.0` | glided → `0.0` |
| Walk | **Caps Lock** on and off, aiming, staggered | `275` | `281` | `9.5` → `1.3` | glided → `1.3` |
| Run | the movement keys | `500` | `537` | `7.6` → `1.3` | glided → `0.4` |
| Sprint | **Shift** | `800` | `618` | `38.7` → `1.0` | glided → `1.1` |

Drift is the middle value over 4 to 8 steps, measured in the game on the test map at 60 frames. The companion column is the first companion; the second one's middle value running is `2.0`. Single steps still slip: the player up to `6` cm running and `16` cm sneaking, companions up to `21` cm running and `17.5` cm sneaking.

| Thing | Current value |
|---|---|
| What the animation follows | the body's real velocity, so keys, paths and the network all move the legs |
| Play rate | matches the ground speed: sneak `0.87`, walk `0.98`, run `0.93`, sprint `1.29` |
| Ways | eight walking and running, four sneaking; sprinting only ahead, sideways it is a fast run |
| Feet | held to the ground while they are down; standing, a foot is lifted and put right after a stop or a turn on the spot |
| Crouched | head at `80` cm still and `97` cm moving, against `146` cm standing; the crouched capsule is `110` cm high |
| A companion catching up | `880` cm/s, was `1000`: legs cannot follow more |
| Clips | Epic's mannequin ones; crouch from the engine's Mover examples; the sprint is made from their jog with a wider swing and a forward lean |
| Which gait a survivor is in | `ASurvivorCharacter::GetGait()`, how fast each is: `SpeedOf()`, walking on and off: `SetWalking()` |
| Set of clips | `/Game/Authored/Data/Survivors/DA_SurvivorGaits`, remade by `python tools\P362_Walking_WaveOne\make_gaits.py`; the clips themselves are not in git |
| Measure again | `python tools\night\turn.py --ue -- python tools\P362_Walking_WaveOne\gait_check.py` |

### Open

- Some of a companion's steps slip `14` to `21` cm, mostly when it starts, turns or runs at an angle.
- The overcoat's tails stand up behind the back of somebody crouched.
- Moving crouched, the hair reaches a little over the capsule, so it can touch a very low ceiling.
- Feet do not follow slopes or stairs.
- Climbing, going through a window and being grabbed still have no movement of their own.
