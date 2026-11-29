# shelving — a bay of steel shelving (S193)

Family: `tools/models/props/office.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py shelving` · sketch: `python tools/models/props.py shelving --sketch` · rack: `--prop-rack=shelving` · review: `python tools/models/review.py shelving --round=N`

A bay of grey steel shelving: four angle posts, five shelves with folded lips, cross braces at the back, and on the shelves archive boxes with hand holes, binders leaning, flat stacks (seeded, coloured per unit).

## References
Wikimedia Commons, `references/elements/shelving/`.

| file | what it shows | source | licence |
|---|---|---|---|
| `steel_angle_posts.jpg` | steel angle posts | [Metal shelving parts and assembly instructions on a work table undefined](https://commons.wikimedia.org/wiki/File:Metal_shelving_parts_and_assembly_instructions_on_a_work_table_undefined.jpg), Shixart1985 | CC BY 2.0 |

## Measurements
1.0 x 2.0 x 0.4.

- size (m): 1.02 x 2.00 x 0.40
- shelves at 0.08, 0.56, 1.04, 1.52, 1.98

## Visible details
- [x] M posts, shelves, lips, braces, boxes, binders (R1)
- [ ] M the posts' holes and the shelves' clips (R2)
- [ ] B emptied, boxes on the floor (R3)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| steel | grey steel |  | rust | scratches |
| box | boxes and binders (six colours) |  |  | dust |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 790 | 1 | 15 m |
| 1 | 620 | 1 | 45 m |
| 2 | 160 | 1 | 150 m |

Repeated: MultiMesh (`PropModel.multimesh`).

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/elements/reviews/shelving_r1_sketch.png` (sketch close-ups; the rack's sheet waits for a windowed run: `python tools/models/review.py shelving --round=1`)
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
