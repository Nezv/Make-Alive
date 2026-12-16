# S119 firearm set: references

Searched 2026-12-09 (no personal data in any search). Nothing was copied into the project; posture, weight and hand
placement only. "Read" = the page was fetched; "snippet" = only the search-result summary was available (the site
refused the fetch, 403).

## What I looked for
Real firearm ready and carry positions, rifle sling carries, hunters' field carries (long guns), everyday weight shifts,
and how games stand their survivors with a gun (State of Decay 2, The Last of Us, Left 4 Dead, Days Gone). The game
searches returned nothing usable (fan-mod pages, statues, store pages), so the game idles rest on the common
conventions only: weight on one leg, hip dropped on the free side, head not square to the chest, one hand busy.

## Sources and what they taught
- https://www.americanrifleman.org/articles/the-low-ready-position (read): low ready is the two-hand hold with the arms
  kept extended and the gun dropped below the eye line; eyes lead. Pose 1.
- https://cdn-fastly.thefirearmblog.com/blog/2020/04/08/rifle-positions-carry-positions/ (read): low carry (muzzle
  straight down, stock off the chest) and high carry (muzzle up, stock tucked low against the elbow and core, elbow
  low). Poses 6, 7, 10.
- https://gunmagwarehouse.com/blog/gunmag-school-ready-positions/ and
  https://www.guns.com/news/review/training-three-ready-positions-every-concealed-carrier-should-know (snippets): high
  ready at chest level with the muzzle slightly up; sul (muzzle at the feet, elbows tucked); compressed ready is the
  relaxed low ready. Poses 1, 6, 7, 10.
- https://www.ammoland.com/2011/11/the-high-port-right-tool-for-the-right-job/ (snippet): the high port. Pose 6.
- https://www.mass.gov/doc/lesson-11-field-carries-0/download (snippet): port arms, the gun held in both hands
  diagonally across the chest. Pose 5.
- https://tpwd.texas.gov/education/hunter-education/online-course/hunting-safety/safe-carries and
  https://www.nrafamily.org/content/6-ways-to-safely-carry-a-long-gun-afield/ (snippets): trail carry (one hand at the
  balance point, muzzle down and forward), shoulder carry (gun on the shoulder, one hand controlling it at the grip),
  cradle, sling carry with both hands free. Poses 4, 8, 9.
- https://nrawomen.com/content/three-handy-long-gun-carry-positions (snippet): the long-gun carries. Pose 9.
- https://www.thefirearmblog.com/blog/2020/03/05/rifle-positions-front-and-rear-sling/,
  https://cdn-fastly.thefirearmblog.com/blog/2020/05/20/rifle-sling-positions-ready-positions/ and
  https://www.luckygunner.com/lounge/how-to-use-a-rifle-sling/ (snippets): two-point sling, patrol carry across the
  front with the muzzle down. Pose 3.
- https://ccwsafe.com/resources/useful-handgun-ready-positions-for-concealed-carriers/ (snippet): handgun ready
  positions; the pistol kept low and close. Pose 2.
- https://www.thearmorylife.com/ready-up-three-ar-rifle-presentation-techniques/ and
  https://www.bluealphabelts.com/ready-positions-need-to-know/ (snippets): compressed and tucked rifle presentations.
  Poses 7, 10.
- Weight-shift and idle notes (animation course blogs and tutorials, snippets; they disagree on which hip rises, so the
  poses vary it): do not keep the hips level, put the weight over one foot, break the symmetry of both arms. All poses.

## Files and conventions (for whoever injects them)
- `poses_firearm.json`: per pose `bones` (her rotations, quaternion w,x,y,z, local, against the rest pose), `joints`,
  `held`; plus `bones_his`, `joints_his`, `held_his` solved on his rig, `floor_z_cm`, `miss_cm` (reach shortfall of each
  limb; 0 = reached).
- `held`: the glb of the gun (`assets/guns/<name>.glb`, as imported in Blender: X right of the gun, Y barrel, Z up) placed
  against `hand_r`. The support hand is not attached: it is solved onto the gun's `support` anchor (given in `held.anchors`).
  Pose 9 holds the barrel at `hold_local` (not an anchor). Pose 3's sling is a preview stand-in, not in `held`.
- Use `bones_his` on him: measured, her rotations on his rig put his support hand 2 to 3.5 cm off the intended spot on
  the foregrip in the two-handed poses (1, 5, 6, 7, 10; longer arms, wider shoulders); `bones_his` reaches it (pose 1's
  support hand is 1.1 cm short even so: his reach).
- The pictures `<id>_her.png` / `<id>_his.png` are three-quarter, `<id>_<who>_front.png` the front (what the screen sees).
  Sheets: `work/gated/S119/firearm_her_5x2.png`, `firearm_his_5x2.png` (and `_front_` versions).
- Rebuild: `python tools\night\turn.py -- <blender> -b --factory-startup --python tools\P259_NewGame_WaveTwo\characters\poses\firearm\make_firearm.py -- both`,
  then `python tools\P259_NewGame_WaveTwo\characters\poses\firearm\sheets.py`.
