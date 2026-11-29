# desk_computer — a computer on a desk (S193)

Family: `tools/models/props/office.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py desk_computer` · sketch: `python tools/models/props.py desk_computer --sketch` · rack: `--prop-rack=desk_computer` · review: `python tools/models/review.py desk_computer --round=N`

What stands on a desk: a flat monitor on its neck and foot, a keyboard with its rows of keys, a mouse, a desk phone with its handset, the tower beside them with its drive bay and power light, the cables.

## References
Wikimedia Commons, `references/elements/desk_computer/`.

| file | what it shows | source | licence |
|---|---|---|---|
| `crt_office.jpg` | crt office | [Interior of a Caldera International office Murray Hill NJ June 2002](https://commons.wikimedia.org/wiki/File:Interior_of_a_Caldera_International_office_Murray_Hill_NJ_June_2002.jpg), Jonathan Schilling | CC BY-SA 4.0 |
| `office_1991.jpg` | office 1991 | [InterACT office scene view 1991](https://commons.wikimedia.org/wiki/File:InterACT_office_scene_view_1991.jpg), Jonathan Schilling | CC BY-SA 4.0 |

## Measurements
A 24-inch monitor; set on a desk top (y = 0 is the top).

- size (m): 1.04 x 0.48 x 0.53
- screen 0.54 x 0.34

## Visible details
- [x] M monitor, keyboard, mouse, phone, tower, cables (R1)
- [ ] M the screen lit or cracked (R2)
- [ ] B knocked off the desk (R3)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| plastic | black plastic |  |  | dust |
| screen | dark screen |  |  |  |
| panel | the power light (glows) |  |  |  |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 640 | 1 | 8 m |
| 1 | 280 | 1 | 25 m |
| 2 | 90 | 1 | 80 m |

Repeated: MultiMesh (`PropModel.multimesh`).

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/elements/reviews/desk_computer_r1_sketch.png` (sketch close-ups; the rack's sheet waits for a windowed run: `python tools/models/review.py desk_computer --round=1`)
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
