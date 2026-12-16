# The head standard (S069): how hair, beards and hats are placed and sized

**Build a piece on the standard head, then `place()` it on the head that wears it.** No world coordinates, neck
measurements or sizes of your own: positions come from the calls below, so a new face, slider or head size needs only a
rebuild.

```python
import sys; sys.path.insert(0, r"<repo>/tools/P155_Hair_WaveOne/head")
import head_standard as hs                      # inside Blender (-b)

std = hs.standard("male")                       # the baseline face at rest; adds nothing to the scene
pts, faces = std.cap(around=24, rings=7, lift=0.003)     # clean quad cap, ring 0 on the hairline, fan at the crown
root, normal = std.at("scalp", around=90, up=20, lift=0.006)   # a lock's start
...                                             # loft your locks, in the standard head's coordinates

head = hs.load("male", wave=2, keys={"jaw_wide": 1}, scale=1.0, at=(0, 0.012, 0.132))   # appended into the scene
placed = hs.place(pts, head, "scalp", faces=faces)      # -> world points on that head
hs.place_object(obj, head, "scalp")             # the same, rewriting a mesh object built on the standard
```

## What a head gives (`std` or any loaded head; world coordinates of that head)

| Call | Gives |
|---|---|
| `surface("scalp" / "beard")` | vertices, smoothed normals, triangles. Dense (thousands): grow budget meshes from `cap`/`at`, or decimate a copy |
| `edge("scalp", n)` | **the hairline**: n evenly spaced points and normals, from the front middle toward the head's left (+x) |
| `edge("beard", n)` | the beard surface's outline, same way |
| `at(name, around, up, lift)` | surface point and normal seen from `pivot(name)`: around 0 front, 90 left, 180 back; up in degrees |
| `cap(around, rings, lift)` | the quad cap (scalp) |
| `width`, `depth`, `height` | measured on the scalp: across, front to back, lowest hairline to crown |
| `clearance(points)` | signed distance to the whole head, negative inside (for your `check.py`) |

For scale in your own tables (lock lengths, radii), write metres on the standard head: `place` scales them.

## Rules

- **Surface by piece:** hair and hats `"scalp"`; beards and moustaches `"beard"` (male only: the female has none).
- **Kept per point:** nearest triangle, barycentric position, offset along the smoothed normal (scaled by head size); a
  point past the surface's rim (long hair below the nape) also keeps the rest, scaled by width, depth, height.
- **No cutting:** points and face middles (pass `faces=`; `place_object` does) that are outside the standard head are
  pushed out if another head would swallow them (`gap=None` turns it off); points you bury more than 10 mm stay
  buried. Only those spots are guarded: keep faces short, and lift wide quads 3 mm or more.
- **Placing one piece on many heads:** `bound = std.bind(pts, "scalp", faces)` once, then `head.put(bound)` each.
- **Faces:** `wave` is `"baseline"` (the standard), `1` or `2`; `path=` takes any face file of the same topology,
  `hs.read(obj, sex)` any such object already in the scene. A different topology (a merged head and body) is refused.
- **On the body:** `at=` is where the face file's head sits: `HEAD_AT` in
  `tools/P256_SurvivorBodies_WaveTwo/survivors/rig.py`.
- The beard surface is the face's `beard` group less its nose and lips (the lips as wave two outlines them, so
  `models/standard_face/wave2/` must be there). The cheek, neck and back edges are `build.py`'s straight ones: shape your
  own line inside them with `at`.

## Test and pictures

```
blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/head/check.py -- male wave2    # one sex, one
blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/head/check.py -- female        # face file at a time
blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/head/render.py    # -> work/gated/S069/
```
`pieces.py` holds the test pieces and shows each call in use.
