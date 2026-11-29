# emergency_light — the emergency light block (S194)

Family: `tools/models/props/fittings.py` · registry: `scripts/models/elements.gd` · build: `tools\blender.ps1 tools\models\props.py emergency_light` · sketch: `python tools/models/props.py emergency_light --sketch` · rack: `--prop-rack=emergency_light` · review: `python tools/models/review.py emergency_light --round=N`

The BAES d'ambiance of French public buildings: a white box on the wall at 2.3 m, its diffuser underneath (lit), the green charge lamp on its face, the trunking bringing its cable down from the ceiling.

## References
Wikimedia Commons, `references/elements/emergency_light/`.

| file | what it shows | source | licence |
|---|---|---|---|
| `wall_box.jpg` | wall box | [Emergency light in a ScotRail train 2018](https://commons.wikimedia.org/wiki/File:Emergency_light_in_a_ScotRail_train_2018.JPG), Sargoth | CC0 |
| `exit_light_wall.jpg` | exit light wall | [SZ 深圳 Shenzhen 福田 Futian 石廈時代廣場 Shixia Times Square 商場 mall McDonald's Restaurant stair sign mind your head February 2024 R12S](https://commons.wikimedia.org/wiki/File:SZ_%E6%B7%B1%E5%9C%B3_Shenzhen_%E7%A6%8F%E7%94%B0_Futian_%E7%9F%B3%E5%BB%88%E6%99%82%E4%BB%A3%E5%BB%A3%E5%A0%B4_Shixia_Times_Square_%E5%95%86%E5%A0%B4_mall_McDonald%27s_Restaurant_stair_sign_mind_your_head_February_2024_R12S.jpg), Lanesihouemc POmeit | CC0 |

## Measurements
0.33 x 0.12 x 0.07.

- size (m): 0.33 x 0.67 x 0.074 (the body 0.07, the exit pictogram 4 mm proud of it)
- at 2.3 m

## Visible details
- [x] M box, diffuser, charge lamp, trunking (R1)
- [ ] B dead, hanging off the wall (S108)

## Materials
| tag | coat | under | bare | wear |
|---|---|---|---|---|
| plastic | white plastic |  |  | yellowed |
| tube | diffuser (glows) |  |  |  |
| exit | charge lamp (glows) |  |  |  |

## Budget
| LOD | triangles (max) | draws | drawn up to |
|---|---|---|---|
| 0 | 110 | 1 | 12 m |
| 1 | 60 | 1 | 36 m |
| 2 | 30 | 1 | 110 m |

Repeated: MultiMesh (`PropModel.multimesh`).

## Moving parts
None.

## States
clean · abandoned · damaged · burnt (the kit's paint layers).

## Round 1 — form (silhouette, proportions, real size)
Sheet: `references/elements/reviews/emergency_light_r1.jpg` (the game's rack; the sketch close-ups: `emergency_light_r1_sketch.png`)
Differences from the references (no photos on the card yet, so against the card's description):
- the rack's camera misses the element: every angle and state tile shows empty floor, only close_1m and far_50m frame it (it hangs at 2.3 m on its trunking, the camera aims at the floor): a rack framing issue, not the model
- close_1m: white box, diffuser strip underneath and green charge lamp all read; the exit pictogram on the face does not show from that view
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
