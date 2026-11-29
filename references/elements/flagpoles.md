# flagpoles — the court's three flagpoles (S222)

Family: `tools/models/props/barracks_court.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py flagpoles` · sketch: `python tools/models/props.py flagpoles --sketch` · rack: `--prop-rack=flagpoles` · review: `python tools/models/review.py flagpoles --round=N`

Three white flagpoles in a row on stone bases, the middle one 10 m and the others 8 m: tapering poles, their trucks, the halyards down to cleats; a plain dark blue flag hanging limp from the middle one, folded by its own weight.

## References
Wikimedia Commons, `references/elements/flagpoles/`.

| file | what it shows | source | licence |
|---|---|---|---|

## Measurements
Poles 3 m apart.

- size (m): 6.70 x 10.12 x 0.70
- bases 0.7 m square

## Visible details
- [x] M bases, poles, trucks, halyards, cleats, flag (R1)
- [ ] M the flag stirring in the wind (R2)
- [ ] B the flag torn, a pole leaning (R3)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| white | white painted poles |  |  | rust spots |
| flag | dark blue cloth |  |  | faded, torn |
| stone | bases |  |  |  |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 680 | 1 | 40 m |
| 1 | 380 | 1 | 120 m |
| 2 | 190 | 1 | 400 m |

Repeated: MultiMesh (`PropModel.multimesh`).

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/elements/reviews/flagpoles_r1.jpg` (the game's rack; the sketch close-ups: `flagpoles_r1_sketch.png`)
Differences from the references (no photos on the card yet, so against the card's description):
- the flag is a stiff blue rectangle standing out from the pole like a pennant, not hanging limp and folded
- the halyards are not visible; the cleat is a black box (close_1m)
- far_10m: the side poles lean outward (lens at that distance); judge their plumb from a0
- the abandoned state's rust streaks run the whole pole evenly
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
