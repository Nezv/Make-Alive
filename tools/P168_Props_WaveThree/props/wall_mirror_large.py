"""The gym's mirror wall (batch 66), not lootable: `wall_mirror_large`. 2.40 x 1.90 x 0.08 m.

It hangs on the wall: origin at its own bottom, flat backed, hung with its foot about 0.2 m up. Three tall glass panes
in a slim frame with thin joints, screw clips, and a wooden barre on three brackets at the foot of the glass."""
import common as c
import gym66kit as g

W, H, D = 2.40, 1.90, 0.08
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def wall_mirror_large():
    p = c.Prop("wall_mirror_large", "wall_mirror_large")
    g.box(p, -HW + 0.004, HW - 0.004, 0.004, H - 0.004, BACK, BACK + 0.012, "wood", 0.001)
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, BACK), (0.0, BACK + 0.030), (0.004, BACK + 0.034),
                                                  (0.030, BACK + 0.034), (0.034, BACK + 0.028), (0.034, BACK)], slot="enamel"))
    pane = (W - 0.068) / 3
    for i in range(3):
        x0 = -HW + 0.034 + i * pane
        g.box(p, x0 + 0.002, x0 + pane - 0.002, 0.034, H - 0.034, BACK + 0.012, BACK + 0.022, "metal", 0.0015)
        for x in (x0 + 0.060, x0 + pane - 0.060):
            for y in (0.075, H - 0.075):
                g.cyl(p, "z", BACK + 0.022, BACK + 0.028, (x, y), 0.014, "enamel", 12, 0.002)
                g.cyl(p, "z", BACK + 0.028, BACK + 0.030, (x, y), 0.005, "plastic", 8, 0)
    for x in (-0.950, 0.0, 0.950):
        g.box(p, x - 0.030, x + 0.030, 0.310, 0.390, BACK + 0.022, BACK + 0.034, "metal", 0.003)
        g.bar(p, [(x, 0.330, BACK + 0.030), (x, 0.340, FRONT - 0.022), (x, 0.366, FRONT - 0.022)], 0.010, "metal", 0.015, 8)
    g.cyl(p, "x", -HW + 0.100, HW - 0.100, (0.375, FRONT - 0.022), 0.022, "wood", 16, 0.004)
    return g.finish(p, W, H, D, 0.95)


BUILDERS = {"wall_mirror_large": wall_mirror_large}
