# D02 · City & Points of Interest

## S01 · City Generation
> 2026-12-23 · #200

A city is generated from its seed when a new game starts: streets, buildings, river, farms and forest. The same seed gives the same city on every computer.

![Skylines of three cities](pictures/city_skylines.jpg)

![Ten generated cities](pictures/world_seeds.jpg)

### Details

200 cities in a row were generated and checked: no crash, no `CITYVALIDATE` error. In city 4242 a survivor walked from the street to the roof in 11 of 11 new buildings tried, up to 40 floors.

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

### Open

- Where a river pinches the farmland, few fields fit (seeds 77777 and 99999).
- One seed gives slightly different cities in the packaged game and in the editor build (2611: 2,023 and 1,996 buildings). It was so before the new buildings (2,033 and 2,011). Cause not found.
- The editor build crashed twice on 12-23, both times inside the engine's own code (data cache, shaders) (01:32 in city 4242, 12:08 at the change from menu to city 2611). The second one was a damaged memory block, whose cause is not found. The generator made both cities under the engine's memory guard without a fault; the whole game does not fit in memory that way. Neither crash came back in later runs, and the packaged game has not shown it. **Again on 12-25 in the packaged game (Unreal 5.8):** damaged memory, half a minute after the start, before the city was made; the next three starts of the same build were fine. Cause still not found.

## S02 · Maribrook
> 2026-12-23

Maribrook, seed 710684: 2,576 buildings, 1,743 roads.

![Maribrook in the game: skyline, centre, streets](pictures/world_maribrook.jpg)

![Its map](pictures/world_maribrook_map.jpg)

### Open

- Courtyards inside tight blocks show bare yellowish ground.
- On the right bank a strip of dirt shows between the quay wall and the water.

## S03 · Farms
> 2026-12-22 · #202

Each fenced plot is a field with one thing in it, dealt from the city's seed; plots side by side differ.

![Every field from the game at 1.7 m](pictures/farms_fields.jpg)

![With and without the crop](pictures/farms_hiding.jpg)

![The ten farm designs over Haleford](pictures/world_farms.jpg)

### Details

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

A zombie or a survivor 4 m from the eye, with the crop drawn and hidden. In wheat only the top of the crouched head and the rifle's tip still show. The game has no crouch pose yet, so the crouched figure is lowered to crouch height for the picture:

**Plot layouts**

Two of ten designs are in the game: #01 and #09, half of the seeds each.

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

### Open

- Up close the leaves are flat, hard-edged shapes, and inside corn or sorghum it is dark, with no clear corridor along a row.
- Sunflower heads are flat, with no seed texture.
- From 60 m up a field reads as one even carpet: no tramlines, few patches.
- Bales are plain cylinders and pumpkins one flat orange.
- Pine trees of the countryside still stand in some plots, and the plot's tractor is a block model.

## S04 · Cars
> 2026-12-22

The city's intact cars drive: `E` gets in and out, and each keeps its paint and its loot. Up to 4 cars within 50 m of you are live; the others stand still until you come near. A companion standing at the bumper no longer stops the car (it can pass through them), and the wheels never climb onto people; zombies can hold a car. Four live cars cost about 1 FPS (29 to 28).

### Details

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

### Open

- Car windows show a checker pattern instead of glass in places.
- Rain falls in the city, but the ground does not look wet.
