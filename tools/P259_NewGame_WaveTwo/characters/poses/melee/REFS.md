# S119 · melee set: references

What was searched (no personal data in any search): melee weapon stances and hold types, bat/axe carried on the shoulder,
relaxed standing posture and weight shift, leaning on a tool, how games hold a melee weapon at idle (State of Decay 2,
The Last of Us, Garry's Mod hold types, survival-game idle packs). Pictures were looked up for posture, weight and hand
placement only; nothing was copied into the project. The web tool returns text, so what counts below is what each source says
about posture.

| Source | What it taught |
|---|---|
| https://www.meshy.ai/pose-reference/standing | Relaxed standing is never even: one leg carries the weight, the other relaxes, turns out or bends; the ribcage leans the other way (poses 1, 2, 3, 4, 8, 10) |
| https://posemy.art/blog/drawing-standing-poses-guide/ | Contrapposto: the hip of the weight-bearing leg is higher, the opposite shoulder drops, a gentle S in the torso |
| https://posemy.art/blog/drawing-weapon-holding-poses-guide/ | A weapon in the hand pulls the shoulder, turns the torso, shifts the spine; the wrist is rarely straight; heavy tools (axe, hammer) exaggerate the weight shift; keep it asymmetric (all poses; grip `obliquity` of 15-28 degrees at the wrist) |
| https://posemy.art/weapon-pose-reference/ | Collection of weapon-holding poses, used for where hands sit on a shaft (two-handed holds 6, 7, 9) |
| https://wiki.facepunch.com/gmod/Hold_Types | Game melee hold types: "passive" (an idle), one-handed hold, two-handed hold (the split between 1-handed poses 1-5, 8, 10 and 2-handed 6, 7, 9) |
| https://www.photo-reference-for-comic-artists.com/photos/showSet/id/5131/thumb/small/ | Axe resting across the shoulder in a relaxed stance with strong weight shift (pose 4) |
| https://kitsblox.com/product/greataxe-berserker-relaxed-axe-guard-r15-animation | Relaxed axe guard idle: the weapon carried across the upper body, the other hand free (pose 4) |
| https://sabr.org/sabr-rucker-archive/musiast01_04/ | A bat laid over the shoulder between swings: hand near the knob, the barrel resting by the neck (pose 1) |
| https://www.meshy.ai/pose-reference/sword | Two-handed grips twist the torso; check it from the side (poses 6, 7, 9) |

Not found on the web: a character-select idle of State of Decay 2 with a melee weapon (only gameplay forum threads), so
the "normal people, tired, wary" tone comes from SPECS 2.7 and from the posture sources above. Real-life knowledge used for
the grips: a handle lies across the palm a little obliquely, the thumb wraps over the fingers, the free hand hangs relaxed
with a gentle curl (index least, little finger most); a shovel or hammer is leant on with the hands stacked on its end.

## The poses and what each took from where

1. `bat_shoulder` bat on the shoulder: SABR bat photos, meshy standing (weight on the left leg).
2. `crowbar_low` crowbar hanging by the side: Garry's Mod "passive" idea, weight on the right leg, head turned.
3. `machete_hip` machete low, other hand on the hip: weapon guide (asymmetry), akimbo hip.
4. `axe_shoulder` axe head resting on the shoulder: comic-artists axe set, Kitsblox relaxed axe guard, a hand in a pocket.
5. `knife_nervous` kitchen knife by the thigh, other hand on the neck: dropped shoulders and a lowered head, feet close.
6. `pipe_low` pipe across the hips in both hands: two-handed hold, forward lean.
7. `sledge_rest` sledgehammer head on the ground, hands stacked: leaning on a tool, rounded back.
8. `shovel_lean` leaning on a shovel: one hand on top, hip pushed out, head tilted.
9. `hockey_port` hockey stick in port arms: two-handed hold, torso twist.
10. `tireiron_hidden` tire iron kept low and back, other arm folded across the belly: a defensive, shy stance.

## P323 front-view direction

The older S119 list above is historical. These studies guide the new silhouettes. Roles describe the pose, independent of the rolled survivor's biography.

| Study | What I took from it |
|---|---|
| [The Last of Us cover](https://tvline.com/lists/the-last-of-us-video-games-how-to-play/) | A low weapon leaves the face and shoulders free to tell us who is watching for danger. The scout keeps the machete below the belt and raises the other palm. |
| [State of Decay 2 selection](https://www.techtudo.com.br/dicas-e-tutoriais/2018/05/state-of-decay-2-veja-dicas-para-mandar-bem-no-jogo.ghtml) | Read the people together at card size. Separate the pipe's rising diagonal, katana's high tip and planted tools from the legs. |
| [Days Gone, Deacon in rain](https://x.com/G_Assassin90/status/1478221972249067520) | An alert head turn can carry the action even with a weapon stowed. Give the axe carrier a sight line past the next doorway. |
| [The Walking Dead, Negan promo](https://www.tvguide.com/news/the-walking-dead-negan-promo-image/) | A weapon can sit casually on a shoulder while the other hand conducts the encounter. The bat carrier asks for payment. |
| [Hannibal, Savoureux](https://www.inverse.com/culture/hannibal-season-1-finale-10-year-anniversary) | Composure under pressure is unsettling. Give the knife a small, deliberate gesture and leave the opposite wrist slack. Keep the hammer still while the owner waits. |
| [Western duel](https://chadhowsefitness.com/2013/12/every-man-is-an-outlaw/) | The gap between elbow and flank makes the drawing arm legible. Freeze the sheriff a beat earlier with the iron still in its ring. |
| [National Galleries of Scotland, contrapposto](https://www.nationalgalleries.org/art-and-artists/glossary-terms/contrapposto) | Move the pelvis toward the supporting foot and counter the hip slope through the ribs. Let the trailing foot and head tilt distinguish the prowler from the gravedigger. |

### Rebuilding the poses

Run `make_melee.py` in Blender for both rigs, then `sheets.py melee` with system Python and `export_melee.py` in Blender. The male rig fits the second hand to the pipe and katana and lowers the hammer and shovel to the floor. The shovel check uses its crossbar. The per-foot measurements in `report.json` use the lower of the ankle and ball displacements from rest.

Run `sync_melee.py --write` with system Python to refresh the table in Dice.cpp. Omit `--write` to check for drift. The two rigs share each bone-local offset. The world positions in `attachments.json` record the Blender result for comparison. Using the local offset keeps the prop on the wrist during a wardrobe swap. Import both sets with `REPLACE=1` and compile before checking in the game.

### P323 game checks

Replay with `python tools/verify.py --group-seed N --city-seed 4242`. Each folder under `work/gated/verify/` contains `1_group.png`. The table lists the three slots from camera left to right. F and M identify the body. Seed 25 uses the second capture after sliding the axe through the fist so its blade clears the head in the right slot.

| Group seed | Folder | Left | Center | Right |
|---|---|---|---|---|
| 25 | `P323b_25` | 18 F `shovel_lean` | 11 M `bat_shoulder` | 14 M `axe_shoulder` |
| 15 | `P323_15` | 19 M `katana_low_guard` | 17 F `sledge_rest` | 15 F `knife_lips` |
| 22 | `P323_22` | 19 F `katana_low_guard` | 12 F `crowbar_low` | 16 M `pipe_low` |
| 24 | `P323_24` | 20 F `tireiron_belt` | 17 M `sledge_rest` | 18 M `shovel_lean` |
| 11 | `P323_11` | 12 M `crowbar_low` | 14 F `axe_shoulder` | 11 F `bat_shoulder` |
| 42 | `P323_42` | 13 F `machete_hip` | 15 M `knife_lips` | 18 F `shovel_lean` |
| 3 | `P323_3` | 15 F `knife_lips` | 16 F `pipe_low` | 14 F `axe_shoulder` |
| 7 | `P323_7` | 13 M `machete_hip` | 20 M `tireiron_belt` | 15 F `knife_lips` |
