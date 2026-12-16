Guide curves for the parametric hair builder (P155 wave 2). One JSON per style, 8-14 guides:
`root` = scalp point, `ctrl` = 3-5 control points, `width` = clump width (m), `n` = locks grown round it.
Frame: [x (+ = character's left), y (negative = front), dz (m below the crown; negative = above the crown)], head of `unreal/Source_models/dice*/face.fbx` in metres.
Optional: `fan` [lo, hi] (fraction of half-width, + = the side of tangent x outward), `lw` lock width, `stagger` length variation, `converge`, `splay`, `clear` (min standoff from the head), `top`/`sway`, `group` (sway bone chain).
