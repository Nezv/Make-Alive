# reception_counter — the reception counter (S193)

Family: `tools/models/props/office.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py reception_counter` · sketch: `python tools/models/props.py reception_counter --sketch` · rack: `--prop-rack=reception_counter` · review: `python tools/models/review.py reception_counter --round=N`

A hall's reception counter: the laminate front in three panels on its dark plinth, the raised ledge for the visitor, the work top behind at desk height, a glass screen on two posts, a bell on the ledge.

## References
Wikimedia Commons, `references/elements/reception_counter/`.

| file | what it shows | source | licence |
|---|---|---|---|
| `accueil_wood.jpg` | accueil wood | [Accueil-maison-lacsaintpardoux](https://commons.wikimedia.org/wiki/File:Accueil-maison-lacsaintpardoux.jpg), M8723 | CC BY-SA 4.0 |
| `hospital_registration.jpg` | hospital registration | [2026-02-26 Открытие корпуса ГКБ имени Пирогова 07](https://commons.wikimedia.org/wiki/File:2026-02-26_%D0%9E%D1%82%D0%BA%D1%80%D1%8B%D1%82%D0%B8%D0%B5_%D0%BA%D0%BE%D1%80%D0%BF%D1%83%D1%81%D0%B0_%D0%93%D0%9A%D0%91_%D0%B8%D0%BC%D0%B5%D0%BD%D0%B8_%D0%9F%D0%B8%D1%80%D0%BE%D0%B3%D0%BE%D0%B2%D0%B0_07.jpg), Владимир Новиков / пресс-служба мэра и правительства Москвы | CC BY 4.0 |
| `counter_glass.jpg` | counter glass | [Anu- ja Mikko -patsaiden jakotilaisuus 1957 (KUVKOSKN9-15)](https://commons.wikimedia.org/wiki/File:Anu-_ja_Mikko_-patsaiden_jakotilaisuus_1957_(KUVKOSKN9-15).jpg), Kosken Kuvaamo | CC BY 4.0 |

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
