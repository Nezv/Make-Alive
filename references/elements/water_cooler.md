# water_cooler — the bottled water cooler (S193)

Family: `tools/models/props/office.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py water_cooler` · sketch: `python tools/models/props.py water_cooler --sketch` · rack: `--prop-rack=water_cooler` · review: `python tools/models/review.py water_cooler --round=N`

The water cooler: the white cabinet, its collar, the 18.9 l bottle upside down in it (ribbed), the blue and red taps, the drip tray, the cup dispenser on its side.

## References
Wikimedia Commons, `references/elements/water_cooler/`.

| file | what it shows | source | licence |
|---|---|---|---|
| `bebedouro.jpg` | bebedouro | [Bebedoro](https://commons.wikimedia.org/wiki/File:Bebedoro.JPG), Andrevruas | CC BY 3.0 |
| `broken.jpg` | broken | [BrokenWaterCooler RIS](https://commons.wikimedia.org/wiki/File:BrokenWaterCooler_RIS.jpg), ryan40parents | CC0 |

## Measurements
Cabinet 0.30 x 0.96 x 0.32; with its bottle 1.48.

- size (m): 0.38 x 1.48 x 0.40
- bottle 0.27 across

## Visible details
- [x] M cabinet, collar, bottle, taps, tray, cups (R1)
- [ ] B the bottle knocked off, a puddle (R3)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| white | white plastic |  |  | grime |
| water | blue bottle |  |  |  |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 670 | 1 | 10 m |
| 1 | 330 | 1 | 30 m |
| 2 | 160 | 1 | 90 m |

Repeated: MultiMesh (`PropModel.multimesh`).

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/elements/reviews/water_cooler_r1_sketch.png` (sketch close-ups; the rack's sheet waits for a windowed run: `python tools/models/review.py water_cooler --round=1`)
Differences from the references:
- no photo yet: Commons refused requests while this was made; fetch office photos for round 2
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
