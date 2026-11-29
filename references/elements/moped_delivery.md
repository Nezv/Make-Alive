# moped_delivery — a smaller moped with a square insulated delivery box on its rack (LIVRAISON (S183)

Family: `tools/models/props/two_wheels.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py moped_delivery` · sketch: `python tools/models/props.py moped_delivery --sketch` · rack: `--prop-rack=moped_delivery` · review: `python tools/models/review.py moped_delivery --round=N`

A smaller moped with a square insulated delivery box on its rack (LIVRAISON: an invented word, no brand), leaning on its side stand. Built on the vehicle kit (S179, `vehicle_kit.py`): its wheels, lamps, plates, mirrors.

## References
Wikimedia Commons, `references/elements/moped_delivery/` (none yet: the cloud session that made round 1 could not reach Commons).

| file | what it shows | source | licence |
|---|---|---|---|

## Measurements
1.75 m long, the box 0.44 x 0.40 x 0.40 m.

- size (m): 0.72 x 1.33 x 1.92
- the size is overall: mirrors, bumpers and plates included

## Visible details
- [x] M body sections, arches lined dark, glasshouse, pillars, bumpers, grille, lamps, plates, mirrors, wheels (R1)
- [ ] M door seams and shut lines as cuts, the fuel flap, the aerial (R2)
- [ ] B paint colours by seed, chips and parking dents, mud on the sills (R3)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| paint | the body colour | primer grey | steel | chips at edges, rust from the sills |
| glass | dark glass |  |  | cracks when damaged |
| trim | dark interior plastic and cloth |  |  | dust |
| tyre, rim, housing | the kit's |  |  |  |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 1900 | 1 | 10 m |
| 1 | 1460 | 1 | 30 m |
| 2 | 620 | 1 | 90 m |

Repeated: MultiMesh (`PropModel.multimesh`), placed by `PropPlacer`.

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/shots/sketch_moped_delivery.png` (sketch: every angle, the parts open, the LODs)
Differences from the references:
- no photo yet: Commons is not reachable from the cloud session; sizes are the class's usual numbers
Fixed:
- the doors first opened inward (sign of the hinge); the front seats stood through the roof
Open:
- the round 2 details above; geometry states (dents, shattered glass, no tyres when burnt, rolled) are S048's wreck variants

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
