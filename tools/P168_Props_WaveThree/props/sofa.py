"""The two-seater sofa (S107), not lootable: `sofa`. 1.65 x 0.95 x 0.90 m.

The armchair made 0.80 m wider, from its own functions: the same legs, frame, nails, rolled arms and leaning back, with
two seat cushions and two buttoned back cushions. The cushions are a little coarser than the armchair's, to stay under
the triangle limit, and the base front is flat, so it does not swallow the nails."""
import armchair as a
import common as c

W, H, D = 1.65, a.H, a.D
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DX = (W - a.W) / 2          # how much further out each side is than the armchair's
SEAT_X, SEAT_W = 0.3337, 0.650


def sofa():
    p = c.Prop("sofa", "sofa")
    a.frame(p, DX, base_flat=(14, 2, 8), nail_sides=6, nails_front=52, belly=0.0)
    a.arms(p, DX)
    a.back(p, DX)
    for s, side in ((-1, "l"), (1, "r")):
        a.seat(p, s * SEAT_X, SEAT_W, f"seat_cushion_{side}", flat=(11, 2, 12), round_=2, along=9, corner=3)
        a.back_cushion(p, s * SEAT_X, SEAT_W, f"back_cushion_{side}", flat=(14, 2, 10), round_=2, along=9, corner=3,
                       gap=0.170, sides=10)
    a.legs(p, DX)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.50, 0.30)
    # the seat with the arms, and the back
    p.col = [(-HW, HW, 0.0, 0.64, BACK, FRONT), (-0.355 - DX, 0.355 + DX, 0.64, H, BACK, -0.17)]
    return p


BUILDERS = {"sofa": sofa}
