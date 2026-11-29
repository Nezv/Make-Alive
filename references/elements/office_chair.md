# office_chair — the swivel office chair (S193)

Family: `tools/models/props/office.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py office_chair` · sketch: `python tools/models/props.py office_chair --sketch` · rack: `--prop-rack=office_chair` · review: `python tools/models/review.py office_chair --round=N`

The swivel chair: a five-star base of black plastic on castors, the gas column in its shroud, the mechanism, a fabric seat rounded at its front, the back on its support bar curving round the sitter, two armrests on uprights.

## References
Wikimedia Commons, `references/elements/office_chair/`.

| file | what it shows | source | licence |
|---|---|---|---|
| `swivel_side.jpg` | swivel side | [Buerostuhl (fcm)](https://commons.wikimedia.org/wiki/File:Buerostuhl_(fcm).jpg), Photograph:  Frank C. Müller, Baden-Baden | CC BY-SA 4.0 |
| `worn_blue.jpg` | worn blue | [Chair,wheels,Tamil Nadu445](https://commons.wikimedia.org/wiki/File:Chair,wheels,Tamil_Nadu445.jpeg), தகவலுழவன் | CC BY-SA 3.0 |
| `abandoned.jpg` | abandoned | [Busto Arsizio - chair](https://commons.wikimedia.org/wiki/File:Busto_Arsizio_-_chair.jpg), Tiia Monto | CC BY 4.0 |

## Measurements
Seat at 0.47, back to 1.02, base 0.64 across.

- size (m): 0.66 x 1.02 x 0.63
- seat 0.50 x 0.46
- castors 50 mm

## Visible details
- [x] M base, castors, column, seat, back, armrests (R1)
- [ ] M the levers under the seat (R2)
- [ ] B a torn seat, tipped over (R3)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| fabric | blue-grey fabric |  |  | stains |
| plastic | black plastic |  |  | scuffs |
| chrome | the column |  |  |  |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 890 | 1 | 10 m |
| 1 | 520 | 1 | 30 m |
| 2 | 190 | 1 | 90 m |

Repeated: MultiMesh (`PropModel.multimesh`).

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/elements/reviews/office_chair_r1_sketch.png` (sketch close-ups; the rack's sheet waits for a windowed run: `python tools/models/review.py office_chair --round=1`)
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
