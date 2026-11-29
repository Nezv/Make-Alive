# reception_counter — the reception counter (S193)

Family: `tools/models/props/office.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py reception_counter` · sketch: `python tools/models/props.py reception_counter --sketch` · rack: `--prop-rack=reception_counter` · review: `python tools/models/review.py reception_counter --round=N`

A hall's reception counter: the laminate front in three panels on its dark plinth, the raised ledge for the visitor, the work top behind at desk height, a glass screen on two posts, a bell on the ledge.

## References
Wikimedia Commons, `references/elements/reception_counter/`.

| file | what it shows | source | licence |
|---|---|---|---|

## Measurements
2.4 m long, the ledge at 1.12.

- size (m): 2.46 x 1.78 x 0.85
- work top at 0.75
- screen 1.24 x 0.52

## Visible details
- [x] M front, plinth, ledge, top, screen, posts, bell (R1)
- [ ] M a corner piece, the hospital's and the town hall's (R2)
- [ ] B the screen cracked, papers everywhere (R3)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| laminate | beech laminate |  |  | worn edge |
| glass | screen |  |  |  |
| chrome | posts, bell |  |  |  |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 300 | 1 | 15 m |
| 1 | 200 | 1 | 45 m |
| 2 | 100 | 1 | 150 m |

Repeated: MultiMesh (`PropModel.multimesh`).

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/elements/reviews/reception_counter_r1.jpg` (the game's rack; the sketch close-ups: `reception_counter_r1_sketch.png`)
Differences from the references (no photos on the card yet, so against the card's description):
- far_50m: LOD 2's front face renders black (normals or UVs lost in the far LOD)
- a135 / a180 / a225: a ragged dark band along the shelf and work top on the back (AO bake artifact at the shelf)
- the glass screen reads as an opaque grey board, not glass
- the open tile shows nothing open: the element has no moving part, so the tile repeats a45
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
