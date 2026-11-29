# car_estate — the family estate (S180)

Family: `tools/models/props/cars.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py car_estate` · sketch: `python tools/models/props.py car_estate --sketch` · rack: `--prop-rack=car_estate` · review: `python tools/models/review.py car_estate --round=N`

The family estate: the roof carried back to a near-upright tailgate, roof rails, alloy wheels. Built on the vehicle kit (S179, `vehicle_kit.py`): its wheels, lamps, plates, mirrors, seats and dashboard.

## References
Wikimedia Commons, `references/elements/car_estate/` (none yet: the cloud session that made round 1 could not reach Commons).

| file | what it shows | source | licence |
|---|---|---|---|

## Measurements
4.60 m long, 1.78 m wide without mirrors, 1.50 m high, 2.70 m wheelbase.

- size (m): 2.16 x 1.55 x 4.76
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
| 0 | 13140 | 7 | 12 m |
| 1 | 5060 | 1 | 40 m |
| 2 | 2360 | 1 | 150 m |

Repeated: MultiMesh (`PropModel.multimesh`), placed by `PropPlacer`.

## Moving parts
- `door_l0`: front left door (hinged at its front edge, 62 degrees)
- `door_r0`: front right door
- `door_l1`: rear left door
- `door_r1`: rear right door
- `bonnet`: bonnet (hinged at the windscreen, 55 degrees)
- `tailgate`: tailgate (lifts 75 degrees)

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/shots/sketch_car_estate.png` (sketch: every angle, the parts open, the LODs)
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
