"""Which model wears which colour (P373): group -> {the slot its module builds with: the slot it is exported with}.
common.build applies it, so a pair stays byte for byte equal. Plain data: Blender (common.py) and the editor
(tools/unreal/prop_materials.py) both read PAINTS from here."""

# P373: colours and the three surfaces the six greys cannot be: name -> (colour, linear; roughness; metallic).
# PAINT below says which model wears which.
PAINTS = {
    "glass": ((0.55, 0.65, 0.68), 0.05, 0.0),
    "mirror": ((0.30, 0.34, 0.38), 0.10, 0.5),
    "neon_red": ((0.45, 0.04, 0.09), 0.12, 0.0),
    "neon_blue": ((0.04, 0.22, 0.45), 0.12, 0.0),
    "paint_red": ((0.23, 0.022, 0.018), 0.42, 0.0),
    "paint_yellow": ((0.52, 0.29, 0.015), 0.45, 0.0),
    "paint_blue": ((0.018, 0.065, 0.19), 0.45, 0.0),
    "felt_green": ((0.010, 0.11, 0.045), 0.95, 0.0),
    "leaf_green": ((0.030, 0.115, 0.018), 0.6, 0.0),
    "cloth_red": ((0.17, 0.012, 0.016), 0.9, 0.0),
    "cloth_tan": ((0.25, 0.15, 0.055), 0.9, 0.0),
    "straw": ((0.40, 0.28, 0.075), 0.85, 0.0),
    "terracotta": ((0.27, 0.075, 0.032), 0.8, 0.0),
    "glass_green": ((0.012, 0.085, 0.028), 0.07, 0.0),
    "glass_brown": ((0.085, 0.030, 0.006), 0.07, 0.0),
}

_FRAMES = {"enamel": "paint_red"}

PAINT = {
    # fire station
    "fire_hose_reel": {"fabric": "cloth_red", "metal": "paint_red"},
    "hose_rack": {"fabric": "cloth_red"},
    "fire_axe": {"enamel": "paint_red"},
    "turnout_gear": {"fabric": "cloth_tan"},
    # garage, warehouse, factory, building site, farm
    "car_lift": {"enamel": "paint_blue"},
    "engine_hoist": _FRAMES,
    "jerry_can": {"metal": "paint_red"},
    "oil_drum": {"metal": "paint_blue"},
    "forklift": {"enamel": "paint_yellow"},
    "overhead_crane": {"enamel": "paint_yellow", "metal": "paint_yellow"},
    "cement_mixer": {"enamel": "paint_yellow"},
    "hard_hat": {"enamel": "paint_yellow"},
    "hi_vis_vest": {"paper": "paint_yellow"},
    "tractor": {"enamel": "paint_red"},
    "lawn_mower": {"enamel": "paint_red"},
    "hay_bale_indoors": {"fabric": "straw", "paper": "straw"},
    # gym
    "cable_machine": _FRAMES,
    "barbell_rack": _FRAMES,
    "punching_bag": {"fabric": "cloth_red"},
    "gym_bag": {"fabric": "paint_blue"},
    "wall_mirror_large": {"metal": "mirror"},
    # bar, diner, cinema
    "pool_table": {"fabric": "felt_green"},
    "jukebox": {"fabric": "cloth_red"},
    "neon_sign": {"enamel": "neon_red", "paper": "neon_blue"},
    "bottle_shelf": {"fabric": "glass_green"},
    "bottle_crate": {"wood": "glass_brown", "fabric": "glass_green"},
    "water_cooler": {"fabric": "glass"},
    "cinema_seat": {"fabric": "cloth_red"},
    "wall_curtain": {"fabric": "cloth_red"},
    "popcorn_machine": {"fabric": "cloth_red"},
    # shops, bank, library
    "potted_palm": {"fabric": "leaf_green", "enamel": "terracotta"},
    "fitting_cubicle": {"fabric": "cloth_red"},
    "globe": {"enamel": "paint_blue"},
    "cash_bundle": {"paper": "leaf_green"},
    "coin_bag": {"fabric": "cloth_tan"},
}
