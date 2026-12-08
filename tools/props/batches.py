"""Batches 10 on: every prop of Nez's furniture references still to model (SPECS 7.23). Add a batch here and nowhere
else: make.py, pictures.py, sheet.py and props.ps1 read this. `name*` is storage, a pair: <name>_closed (full) and
<name>_open (searched, empty).

    python tools/props/batches.py 12     the ids of batch 12, comma separated
"""
import sys

MORE = {
    10: "microwave* mini_fridge* chest_freezer*",
    11: "media_unit* oven* dishwasher*",
    12: "bathroom_shelves* bath_bench* pedal_bin*",
    13: "shop_shelf* gondola* endcap_stand*",
    14: "drink_cooler* display_fridge* ice_chest*",
    15: "produce_stand* bin_counter* checkout_counter*",
    16: "scale_stand* shopping_cart* shopping_basket* grocery_bag*",
    17: "pallet pallet_load* crate_wheels* crate_legs*",
    18: "file_box* book_rack* cart_table",
    19: "dumbbell_rack* kettlebell_rack* weight_bench",
    20: "treadmill exercise_bike punching_bag",
    21: "exercise_ball gym_mat plyo_box water_bottle wall_clock wall_sign",
    22: "sofa_corner ottoman pouf",
    23: "rocking_chair side_table stool",
    24: "table_round bar_stool table_lamp",
    25: "desk_lamp plant_stand books",
    26: "toaster kettle blender coffee_machine multicooker",
    27: "stereo laptop vacuum_cleaner robot_vacuum water_heater",
    28: "water_cooler air_conditioner mirror",
    29: "shower_corner shower_square jacuzzi",
    30: "towel_rail towel_hooks paper_holder bath_mat",
}


def pieces(batch):
    """[(name, is a pair)]"""
    return [(n.rstrip("*"), n.endswith("*")) for n in MORE[batch].split()]


def rows(batch):
    """The sheet's two rows of picture names: closed over open, or a single one over its back."""
    top = [f"{n}_closed" if pair else n for n, pair in pieces(batch)]
    bottom = [f"{n}_open" if pair else f"{n}_back" for n, pair in pieces(batch)]
    return top, bottom


def ids(batch):
    return [i for n, pair in pieces(batch) for i in ([f"{n}_closed", f"{n}_open"] if pair else [n])]


if __name__ == "__main__":
    print(",".join(ids(int(sys.argv[1]))))
