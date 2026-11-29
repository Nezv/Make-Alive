# switch_socket — a switch and a socket (S194)

Family: `tools/models/props/fittings.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py switch_socket` · sketch: `python tools/models/props.py switch_socket --sketch` · rack: `--prop-rack=switch_socket` · review: `python tools/models/review.py switch_socket --round=N`

A light switch at 1.10 m and a double socket at 0.30 m with their wells and pins, joined by white trunking that runs on up the wall: the small things of every room the interiors (S246) place.

## References
Wikimedia Commons, `references/elements/switch_socket/`.

| file | what it shows | source | licence |
|---|---|---|---|

## Measurements
Plates 85 mm; the socket's 155 mm.

- size (m): 0.16 x 2.47 x 0.018 (the conduit, 18 mm)
- switch at 1.10
- socket at 0.30

## Visible details
- [x] M plates, rocker, wells, pins, trunking (R1)
- [ ] B grimy round the switch, a plate hanging (R3)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| plastic | white plastic |  |  | grime |
| black | wells and pins |  |  |  |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 340 | 1 | 6 m |
| 1 | 120 | 1 | 20 m |
| 2 | 60 | 1 | 60 m |

Repeated: MultiMesh (`PropModel.multimesh`).

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/elements/reviews/switch_socket_r1.jpg` (the game's rack; the sketch close-ups: `switch_socket_r1_sketch.png`)
Differences from the references (no photos on the card yet, so against the card's description):
- the rack frames the whole 2.47 m trunking, so the plates are a few pixels: the switch at 1.10 and the socket at 0.30 cannot be judged; close_1m looks up the trunking instead of at the plates
- the socket reads (two dark wells); the switch's rocker does not show at 10 m
- the states look alike at this framing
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
