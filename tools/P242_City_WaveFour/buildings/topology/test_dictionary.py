"""What the room dictionaries (rooms/*.json) may say, for the tests of the programs (P370)."""
# rooms/README.md, "Where a piece goes"
AGAINST = {"wall", "corner", "floor", "hung", "on", "rows", "wall-row", "wall-mid"}
# Made, and still in a room's `missing`: populate.py has no place for them. They are parts of a doorway, a stair, a
# ceiling, a shelf or a window, or lie under other furniture.
NO_PLACE = {"walk_in_door", "walk_in_cooler_door", "insulated_door", "vault_door", "automatic_door", "cash_office_door",
            "strip_curtain", "cell_door_grille", "service_window", "security_grille", "serving_hatch", "handrail",
            "stair_nosing", "fire_extinguisher", "floor_number_sign", "shelf_price_rail", "price_tag", "overhead_light",
            "mist_nozzle", "bakery_oven_hood", "curtains", "rug"}
