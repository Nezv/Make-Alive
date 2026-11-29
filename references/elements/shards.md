# shards — broken glass on a floor (S196)

Family: `tools/models/props/clutter.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py shards` · sketch: `python tools/models/props.py shards --sketch` · rack: `--prop-rack=shards` · review: `python tools/models/review.py shards --round=N`

A window's glass on a floor: forty flat jagged shards thrown from -Z towards +Z, four large, a few standing on an edge.

## References
Wikimedia Commons, `references/elements/shards/`.

| file | what it shows | source | licence |
|---|---|---|---|
| `shattered_close.jpg` | shattered close | [2024-02-18 12 47 36 Shattered glass from a shower door inside a house in Ewing Township, Mercer County, New Jersey](https://commons.wikimedia.org/wiki/File:2024-02-18_12_47_36_Shattered_glass_from_a_shower_door_inside_a_house_in_Ewing_Township,_Mercer_County,_New_Jersey.jpg), Famartin | CC BY-SA 4.0 |
| `shattered_heap.jpg` | shattered heap | [2024-02-18 12 45 21 Shattered glass from a shower door inside a house in Ewing Township, Mercer County, New Jersey](https://commons.wikimedia.org/wiki/File:2024-02-18_12_45_21_Shattered_glass_from_a_shower_door_inside_a_house_in_Ewing_Township,_Mercer_County,_New_Jersey.jpg), Famartin | CC BY-SA 4.0 |
| `broken_shopfront.jpg` | broken shopfront | [2007.a. 27. aprill kauplus Pärnu mnt](https://commons.wikimedia.org/wiki/File:2007.a._27._aprill_kauplus_P%C3%A4rnu_mnt.jpg), Liilia Moroz | CC BY-SA 4.0 |

## Measurements
4 mm glass; the large shards 0.12 m, the rest 1.5 to 5 cm.

- size (m): 1.50 x 0.057 x 1.40
- spread 0.3 m across, 0.35 deep

## Visible details
- [x] M shards, some on edge (R1)
- [ ] M the large ones cracked across (R2)
- [ ] B dust and blood on them (R3)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| glass | window glass |  |  | dust |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 620 | 1 | 6 m |
| 1 | 280 | 1 | 15 m |
| 2 | 130 | 1 | 40 m |

Repeated: MultiMesh (`PropModel.multimesh`).

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/elements/reviews/shards_r1_sketch.png` (sketch close-ups; the rack's sheet waits for a windowed run: `python tools/models/review.py shards --round=1`)
Differences from the references:
- -
Fixed:
- -
Open:
- -

## Round 2 — structure
Sheet:
Differences:
-
Fixed:
-

## Round 3 — surface
Sheet:
Differences:
-
Fixed:
-

## Review
What is left, each item fixed or accepted with a reason.
