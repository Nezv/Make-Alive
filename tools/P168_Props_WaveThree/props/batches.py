"""Batches 10 on: every prop of Nez's furniture references still to model (SPECS 7.23). Add a batch here and nowhere
else: make.py, pictures.py, sheet.py and props.ps1 read this. `name*` is storage, a pair: <name>_closed (full) and
<name>_open (searched, empty).

    python tools/P168_Props_WaveThree/props/batches.py 12     the ids of batch 12, comma separated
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
    21: "exercise_ball gym_mat plyo_box water_bottle wall_clock wall_sign",
    22: "sofa_corner ottoman pouf",
    23: "rocking_chair side_table stool",
    24: "table_round bar_stool table_lamp",
    25: "desk_lamp plant_stand books",
    26: "blender multicooker",
    27: "stereo laptop robot_vacuum",
    28: "air_conditioner mirror",
    29: "shower_corner shower_square jacuzzi",
    30: "towel_hooks paper_holder bath_mat",
    # 31 on (12-15): the props the room dictionaries list as missing (work/gated/runtime_city/props_todo.json)
    31: "cash_register* computer_monitor fire_extinguisher hand_dryer hand_truck locker* magazine_rack metal_shelving mirror_cabinet* mop_bucket notice_board plastic_tote",
    32: "printer staff_noticeboard stepladder telephone towel_dispenser waiting_bench whiteboard bench conference_phone dish_rack projector_screen range_hood",
    33: "safe* soap_dispenser toilet_brush toilet_stall coat_rack doormat security_camera mail_boxes anesthesia_machine archive_shelving* bedside_cabinet* body_freezer",
    34: "body_trolley boiler brochure_rack cctv_monitor cold_storage_rack* control_console controlled_drugs_safe* document_shredder electrical_panel exam_bed folding_table fuse_box",
    35: "generator glove_box_dispenser grab_rail hand_sanitizer_station hospital_bed imaging_monitor infusion_pump instrument_tray iv_stand janitor_cart key_cabinet* label_printer",
    36: "laundry_bin lead_apron_rack linen_cart linen_chute loading_bay_door med_cart medical_cabinet* medication_fridge* medicine_fridge* morgue_tray nurse_call_button nurse_counter",
    37: "office_phone operating_table otoscope overbed_table oxygen_outlet packing_table pallet_jack pharmacy_counter pill_counter pipe_manifold privacy_curtain privacy_screen",
    38: "queue_sign radiation_shield radio_charger reception_counter recovery_stretcher scanner scrub_sink scrub_station security_desk shower shower_stall step_stool",
    39: "sterile_towel_dispenser surgical_light surgical_monitor toolbox* vending_machine ventilator vital_signs_monitor waiting_chair washdown_sink weapon_locker* weighing_scale wheelchair",
    40: "workbench xray_machine xray_table ammo_cabinet* ammo_crate ammo_shelf* armor_stand bedside_lamp bench_mat bench_seating bench_vice briefing_table",
    41: "bunk_bed cable_reel changing_bench clothes_rack coat_hooks deep_fryer desk_microphone detergent_shelf drain_grate drying_rack duty_roster_board encryption_rack",
    42: "exam_table explosives_locker* footlocker* gear_locker* grinder gun_safe* hazard_bin ironing_board issue_terminal laundry_basket laundry_cart map_board",
    43: "map_table medicine_shelf* oxygen_tank pantry_cabinet* partition_screen parts_bin podium prep_table radiator radio_console rifle_cabinet* rifle_rack",
    44: "rug sealed_ammo_tin* sealed_crate* security_cage security_grille service_window serving_counter shower_head shredder sign_in_sheet signal_equipment tool_wall",
    45: "tray_rack utility_sink vault_door walk_in_cooler wall_hook wall_map water_dispenser weapon_rack welding_mask work_stool ball_cart basketball_hoop",
    46: "book_cart broom chalkboard cleaning_cart cleaning_supplies climbing_frame commercial_fryer computer_tower curtain_screen curtains drinking_fountain examination_couch",
    47: "exercise_bench eyewash_station first_aid_kit folding_chair food_warmer fume_hood glassware_cabinet* keyboard_mouse lab_bench lab_sink library_counter noticeboard",
    48: "reading_table safety_shower* sanitary_bin school_bell school_chair school_phone server_rack serving_hatch speaker_system sports_equipment stage student_desk",
    49: "teacher_desk toilet_paper_holder trestle_bench trophy_case urinal visitor_chair wall_sink water_fountain wet_floor_sign archive_cabinet* booking_counter cell_bench",
    50: "cell_door_grille cell_sink coffee_maker conference_table cubicle_partition dispatch_monitor evidence_bag* evidence_cage evidence_locker* fingerprint_station grab_bar gun_locker*",
    51: "headset holding_bench intercom lectern mugshot_board one_way_mirror paper_shredder projector radio_rack recording_unit rolling_ladder table_microphone",
    52: "aisle_sign automatic_door bagging_rack bakery_oven_hood bread_rack cake_display_case card_reader cart_corral cash_office_door cold_room_shelving conveyor_belt cooling_rack",
    53: "deli_counter floor_number_sign glass_display_case handrail insulated_door lost_and_found_bin lottery_terminal meat_slicer mist_nozzle origin_sign overhead_light price_sign",
    54: "price_tag produce_crate receipt_printer returns_bin security_monitor service_counter stair_nosing stock_crate store_directory strip_curtain thermometer ticket_printer",
    55: "weigh_scale delivery_notice dunnage_rack",
    56: "flour_sack_pallet heat_lamp high_chair menu_board napkin_dispenser pest_trap pickup_shelf pizza_cutter_station pizza_deck_oven pizza_peel pizza_stand pizza_warmer_case",
    57: "pos_register pot_sink queue_stanchion service_cart topping_bar walk_in_door wall_menu baby_change_table bag_in_box booth_seating bun_rack cold_shelf",
    58: "condiment_station dining_booth griddle hand_sanitizer keg_cooler knife_rack meat_rail order_screen patty_press pos_terminal sauce_box service_bell",
    59: "sneeze_guard staff_rota_board temperature_gauge tray_dispenser tray_stack wall_burger_sign warming_lamp age_check_sign atm baby_changing_station barcode_scanner booth_seat",
    60: "charging_outlet cigarette_rack cup_dispenser espresso_machine hot_food_warmer promo_banner schedule_board self_serve_counter shelf_price_rail slushie_machine staff_lockers* walk_in_cooler_door",
    61: "window_bar wire_shelving archive_trolley* coat_stand computer paper_towel_dispenser photocopier clothes_hamper entry_mirror picture_frame shoe_bench",
    # 62 on (12-24, P373): what the room lists (tools/P242_City_WaveFour/buildings/rooms) name as missing
    62: "church_pew altar wall_cross font candle_stand organ hymn_book donation_box robe_rack council_bench chandelier flag_on_pole marble_statue bicycle pram parcel",
    63: "cinema_seat cinema_screen wall_curtain popcorn_machine ticket_booth library_shelf_double_sided wall_speaker_large film_projector film_reel_can film_poster arcade_cabinet card_catalogue globe book_pile",
    64: "turnout_gear fire_hose_reel hose_rack breathing_apparatus fire_axe fire_pole dough_mixer dough_proofer dough_tray_rack flour_bin dishwasher_sprayer booth_bench condiment_caddy break_table time_clock",
    65: "car_lift tyre_stack tyre_rack tyre_changer engine_hoist air_compressor oil_drum car_battery oil_can jerry_can motor_oil_shelf* windscreen_bucket propane_cage wheel_stop ticket_barrier",
    66: "treadmill exercise_bike rowing_machine cable_machine barbell_rack punching_bag wall_mirror_large gym_bag towel turnstile reloading_press crossbow_display mounted_antlers target_poster hunting_clothes_rack",
    67: "beer_tap bottle_shelf* pool_table pan gas_range plate_stack kettle toaster coffee_machine water_cooler jukebox neon_sign dart_board beer_keg bottle_crate",
    68: "teller_window_glass safe_deposit_box_wall* mannequin fitting_cubicle cash_tray cash_bundle coin_bag writing_desk_with_pens folded_clothes_table shoe_rack hat_stand handbag_shelf potted_palm greeting_card_rack blood_pressure_machine pill_bottle_shelf*",
    69: "pallet_rack_tall forklift lathe machine_press drill_press strapping_roll robot_arm steel_vat steel_bar_rack welding_set overhead_crane timber_rack paint_can_shelf power_tool_display garden_tools_stand",
    70: "luggage_cart suitcase* towel_rail tumble_dryer_stacked water_heater vacuum_cleaner lawn_mower towel_stack bed_linen_stack luggage_rack ice_machine wall_air_conditioner coin_changer clothes_pile",
    71: "horse_stall tractor scaffold steel_beam rebar_bundle cement_mixer cement_bags brick_pallet wheelbarrow plastic_sheet hard_hat hi_vis_vest saddle_rack feed_trough milk_churn pitchfork hay_bale_indoors",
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
