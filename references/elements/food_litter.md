# food_litter — food litter on a floor (S196)

Family: `tools/models/props/clutter.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py food_litter` · sketch: `python tools/models/props.py food_litter --sketch` · rack: `--prop-rack=food_litter` · review: `python tools/models/review.py food_litter --round=N`

What people ate and dropped: crisp packets and wrappers (pillows crimped at both ends, a colour each), cans on their sides with one crushed, a takeaway cup and its lid, a plastic bag crumpled half flat, a pizza box with its lid open. No brands.

## References
Wikimedia Commons, `references/elements/food_litter/`.

| file | what it shows | source | licence |
|---|---|---|---|

## Measurements
Spread over 1.4 x 0.9 m.

- size (m): 1.40 x 0.32 x 0.94
- cans 0.116 x 0.066

## Visible details
- [x] M packets, cans, cup, lid, bag, pizza box (R1)
- [ ] B trodden flat, burnt (R3)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| wrapper | printed foil (four colours) |  |  |  |
| can | painted aluminium (three) |  |  | dents |
| bag | white plastic |  |  | dirt |
| board | cardboard |  |  | grease |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 1100 | 1 | 6 m |
| 1 | 450 | 1 | 20 m |
| 2 | 70 | 1 | 60 m |

Repeated: MultiMesh (`PropModel.multimesh`).

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/elements/reviews/food_litter_r1.jpg` (the game's rack; the sketch close-ups: `food_litter_r1_sketch.png`)
Differences from the references (no photos on the card yet, so against the card's description):
- far_50m: LOD 2 keeps a single can; the litter vanishes at 50 m (fine for litter, but the pizza box at least should survive)
- the wrappers are flat saturated blue and yellow with no print or crinkle; they read as plastic tiles
- the bag is a white crumpled heap that reads more like paper
- the states differ little apart from burnt
Fixed:
- -
Open:
- all of the above for round 2; the family code is unchanged in this pass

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
