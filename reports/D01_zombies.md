# D01 · Zombies & Enemy Groups

## S01 · Zombie Models
> 2026-12-19

Every zombie is the same "SlowWalker" mesh with four levels of detail.

![A group at 4 m in the game](pictures/zombies_group.jpg)

### Details

| Thing | Current value |
|---|---|
| Mesh | `SK_SlowWalker` (+ `SK_SlowWalker_Skeleton`, `SK_SlowWalker_PhysicsAsset`) |
| Materials | `M_Walker`, `M_Boots`; textures `T_WalkerColor`, `T_WalkerLower`, `T_WalkerNormal` |
| LOD triangles | 29,590 · 14,792 · 7,396 · 2,958 |
| LOD screen sizes | 1.0 · 0.3 · 0.15 · 0.07 |
| Pool | 56 actors (`MA.Zombie.PoolSize`, clamp 0 – 128) |
| Capsule | radius 36 cm, half-height 88 cm standing, 38 cm crawling |
| Gear and parts | helmet and vest slots, severed-limb actors, gore (`MA.Gore` = 1) |

## S02 · Zombie Animations
> 2026-12-21

Five clips move the body, picked by state and speed. Attack, hit, notice, get-up and death clips were added on 12-21.

### Details

| Clip | Plays when | Rate |
|---|---|---|
| `AS_Idle` | speed at or under 5 cm/s (12 to leave Roaming) | 0.88 + 0.025 × (seed mod 10) |
| `AS_Roaming` | moving, not chasing | speed / 40, clamped 0.55 – 1.65 |
| `AS_Chasing` | chasing | speed / 90, clamped 0.64 – 1.55 |
| `AS_GettingUp` | after knockdown, or an ambient zombie lying | clip length / 6.5 s |
| `AS_GettingUpSit` | getting up from seated | clip length / 4.1 s |

## S03 · What They Notice
> 2026-12-19

By sight, in a forward cone and a short ring all round, and by sound, with a radius for each sound. A closed wall cuts a sound to 45% of its radius.

![Sight cone and hearing radii](pictures/zombies_senses.jpg)

### Details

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

### Open

- Bushes do not hide anyone yet.

## S04 · Anger & Behaviour
> 2026-12-19

Anger from 0 to 100 picks the state, and the state picks what the zombie does.

![The four anger states](pictures/zombies_anger.jpg)

### Details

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

## S05 · Attacks
> 2026-12-19

A claw swipe, an ankle bite from crawlers and a bite that holds the survivor.

![Attack reach and the bite hold](pictures/zombies_attacks.jpg)

### Details

| Attack | Value |
|---|---|
| Claw | range 165 cm, cooldown 1.1 s, needs an arm |
| Attack trigger | within 155 cm |
| Ankle bite | range 125 cm, 0.8 × bite damage, victim slowed ×0.55 for 3 s |
| Front lunge | 115 cm, within 60° of facing |
| Bite grapple | lock 1.8 s, cooldown 8 s; frenzied (anger ≥ 80) or a close lunge |
| Grapple outcome | break free: shove 480 cm/s, 45 poise, 12 s immunity; or neck bite 2.2 × bite damage |
| Default damage | bite 15, claw 10, infection 10 per bite (default; each class has its own) |

## S06 · Damage & Dismemberment
> 2026-12-20

Damage goes to a body zone, and the head, arms and legs can come off. Seen in the game in the editor build.

![Severing points and damage rules](pictures/zombies_damage.jpg)

### Details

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

### Open

- Not checked over the network.

## S07 · Hordes
> 2026-12-19

Distant zombies are light crowd entities, and the near ones become full actors.

![Crowd rings around the player](pictures/zombies_horde.jpg)

### Details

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

## S08 · Zombie Classes
> 2026-12-20

Six classes are loaded in the game, and the city rolls a mix of them. They all share one mesh for now.

![Values for each class](pictures/zombies_classes.jpg)

### Details

| Class | Health | Walk / chase (cm/s) | Hearing | Notes |
|---|---|---|---|---|
| Shambler | 100 | 90 / 150 | ×1.0 | limbs 40 / 45 / 45 / 55 / 55, stagger 25 |
| Fresh Runner | 70 | 130 / 480 | ×1.4 | |
| Crawler | 60 | 45 / 110 | ×0.8 | 85 % spawn pre-severed |
| Heavy Bloated | 300 | 70 / 140 | ×0.9 | bile rupture |
| Armored Security | 180 | 85 / 220 | ×1.1 | helmet and vest |
| Screamer | 65 | 100 / 200 | ×2.0 | shriek |
