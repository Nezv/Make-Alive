# Make Alive · Progress

A checklist, nothing else. Ember's Map shows it. What the game
is now goes in `reports/` (one file per division, a section per theme), decisions and Nez's words in `SPECS.md`, how the code works in
`docs/ARCHITECTURE.md`, raw data and pictures in `work/gated/<item>/`. There are no other report files.

- Update this file on every task. Item: `### [ ] N.M.K · name` (`[~]` started, `[x]` done), then `> id | needs | size | tags`.
- Detail: `- [ ] N.M.K.D · text`. No notes, quotes or history. Every item has a wave tag.
- A new item takes the next free `P###` of the plan (`docs/prompts/WEEKLY_200_MASTER_PLAN.md`); the old `S###` ids stay as `(was S###)` and in `tools/id_aliases.json`. Ids never change.

**Now:** the rework, section 1.4: performance (P360).

# 1 · Track A: Core Game

## 1.1 · Structural recovery
### [x] 1.1.1 · Clean PROGRESS.md and drop legacy Godot leftovers
> id: P234 (was S120) | needs: none | size: S | tags: #tooling #wave1
### [x] 1.1.2 · `/Game/Authored/` and Git LFS content split
> id: P235 (was S121) | needs: none | size: S | tags: #ue5 #tooling #wave1
### [x] 1.1.3 · `UMAOptionsSubsystem` and replicated `ALootContainer`
> id: P236 (was S122) | needs: none | size: M | tags: #ue5 #multiplayer #wave1
### [x] 1.1.4 · Hybrid `UPrimaryDataAsset` schemas
> id: P237 (was S123) | needs: none | size: S | tags: #ue5 #data #wave1
- [x] 1.1.4.1 · 26 authored `UPrimaryDataAsset`s in `/Game/Authored/Data/` (2 survivor presets, 9 weapons, 10 fabrics, 5 loot tables) wired into `Dice`, `Fabric`, `MASurvivorAttributes`, `NightJoin`/`NightGuns`, `Loot`, `MASurvivorCharacter`, and `rooms.py` (`#wave1`)
### [x] 1.1.5 · `MakeAliveAutomation` plugin decoupling
> id: P238 (was S124) | needs: none | size: M | tags: #ue5 #tooling #wave1
### [x] 1.1.6 · One multiplayer-first `ASurvivorCharacter`: GAS, `Possess()` switching, `AIController`
> id: P239 (was S125) | needs: P236, P237 | size: L | tags: #ue5 #player #multiplayer #wave1
### [x] 1.1.7 · Minimal replicated inventory and survival HUD
> id: P240 (was S126) | needs: P236, P237, P239 | size: M | tags: #ue5 #ui #multiplayer #wave1

## 1.2 · Active UE 5.8 gameplay and polish
### [x] 1.2.1 · Unreal, Blender MCP and voices set up
> id: P241 (was S037) | needs: none | size: M | tags: #ue5 #setup #wave1
### [x] 1.2.2 · City generator and buildings in Unreal, grey, no VFX
> id: P242 (was S039) | needs: none | size: L | tags: #ue5 #buildings #wave1
### [x] 1.2.3 · Stairs and fire escapes walk to the roof
> id: P243 (was S101) | needs: none | size: M | tags: #ue5 #player #buildings #wave1
### [ ] 1.2.4 · Upper floors, rendered and walkable
> id: P175 (was S102) | needs: P243 | size: M | tags: #ue5 #buildings #wave1
### [x] 1.2.5 · Corridors and doors 10 to 15% different in width, at the next city render (SPECS 6.15)
> id: P013 (was S106) | needs: P242 | size: S | tags: #buildings #render #wave1
### [x] 1.2.6 · New Game and Load Game
> id: P119 (was S028) | needs: none | size: S | tags: #menu #survivors #wave1
- [x] 1.2.6.1 · Load Game lists the saved games and starts the street with the one picked (SPECS 2.3)
### [~] 1.2.7 · Switching survivors with TAB; the camera move between them comes later
> id: P085 (was S031) | needs: none | size: M | tags: #survivors #player #wave1
### [x] 1.2.8 · Third person, State of Decay 2's way
> id: P255 (was S112) | needs: none | size: M | tags: #ue5 #player #wave2
### [x] 1.2.9 · Standard survivors, one mesh, three detail levels (retired per SPECS 5.34: MetaHumans are the single base)
> id: P256 (was S098) | needs: none | size: L | tags: #survivors #models #wave3
### [~] 1.2.10 · MetaHuman hero at the reference's level
> id: P257 (was S099) | needs: none | size: L | tags: #survivors #ue5 #wave4
- [ ] 1.2.10.1 · Game LODs and card hair, sheet beside the reference, GPU frame time, report of what is missing
### [x] 1.2.11 · Outer garments that look like their models and follow any body shape (wear and dirt: 1.2.16.4; shapes in the roll: 1.2.14)
> id: P258 (was S100) | needs: P257 | size: L | tags: #survivors #ue5 #wave4
### [x] 1.2.12 · Rolling a survivor at runtime (the New Game dice)
> id: P259 (was S104) | needs: P257 | size: M | tags: #survivors #ue5 #wave1
### [x] 1.2.13 · The male character, and men in the New Game roll
> id: P260 (was S117) | needs: P259 | size: M | tags: #survivors #ue5 #wave1
### [ ] 1.2.14 · Shape controls for rolled survivors: weight, jaw, nose, eye spacing
> id: P166 (was S108) | needs: P259 | size: L | tags: #survivors #ue5 #wave2
### [~] 1.2.15 · Hair made fast: a mesh whose length is a value
> id: P155 (was S109) | needs: P259 | size: M | tags: #survivors #hair #wave2
- [x] 1.2.15.1 · Research hair solutions beyond plain cards/strands in UE 5.8 (`SPECS 5.21, 5.34`) -> `work/gated/characters/hair_research/report.md`
### [~] 1.2.16 · Survivor clothes, wave 2: fabrics, construction, wear
> id: P261 (was S118) | needs: P258, P259, P260 | size: L | tags: #survivors #ue5 #wave2
- [x] 1.2.16.1 · Fabrics and neutral palettes
- [~] 1.2.16.2 · Jeans done, work trousers to do; tee, henley, flannel and polo wait for Nez's pass
- [~] 1.2.16.3 · Outer layers: long white wool overcoat (SPECS 5.26, 5.33), jackets, hoodie, walk-and-jog GIF
- [ ] 1.2.16.4 · Boots, belt, hardware; wear, dirt and wetness; then into the dice with LODs and skin hiding
- [ ] 1.2.16.5 · Torn and cut cloth: lost limbs take their cloth, zombies spawn torn and bloody (SPECS 5.22)
- [ ] 1.2.16.6 · Cloth test, coat as-is against Chaos Cloth, when Nez is home (SPECS 5.27, 5.28)
### [~] 1.2.17 · Survivor poses for the New Game screen
> id: P010 (was S119) | needs: P259 | size: M | tags: #survivors #ue5 #wave1
- [ ] 1.2.17.1 · Melee poses 11 to 20: Nez picks, then into the game; gun and bare-handed poses are #wave2 (SPECS 2.14)
### [~] 1.2.18 · Room furniture, grey, with lootable pairs
> id: P168 (was S107) | needs: none | size: L | tags: #props #blender #wave1
- [x] 1.2.18.1 · Batches 1 to 19 and 22; searching storage with E (S115); a room filled in Unreal
- [ ] 1.2.18.2 · Batches 20, 21 and 23 to 30, until every prop of `ref_furniture_1..13` is in (SPECS 6.25)
- [x] P297 batch 32 (printer, staff_noticeboard, stepladder, telephone, towel_dispenser, waiting_bench, whiteboard, bench, conference_phone, dish_rack, projector_screen, range_hood): modelled, `check.py` clean (12 models, 0 faults); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`), painter preview at `work/gated/S107/batch32_oc_preview.png` (report `work/gated/weekly/P297_02_oc_report.md`)
- [x] P297 batch 33 (safe, soap_dispenser, toilet_brush, toilet_stall, coat_rack, doormat, security_camera, mail_boxes, anesthesia_machine, archive_shelving, bedside_cabinet, body_freezer): modelled, `check.py` clean (15 models, 0 faults; full check 149 models 0 faults); official Eevee sheet pending (same nvogl crash as batch 32), painter preview at `work/gated/S107/batch33_oc_preview.png` (report `work/gated/weekly/P297_03_oc_report.md`)
- [x] P297 batch 31 (cash_register, computer_monitor, fire_extinguisher, hand_dryer, hand_truck, locker, magazine_rack, metal_shelving, mirror_cabinet, mop_bucket, notice_board, plastic_tote): modelled, `check.py` clean (15 models, 0 faults); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, batch 8 crashes the same way), painter previews at `work/gated/S107/batch31_oc_preview.png` and `batch31_oc_close.png` (report `work/gated/weekly/P297_01_oc_report.md`)
- [x] P297 batch 35 (generator, glove_box_dispenser, grab_rail, hand_sanitizer_station, hospital_bed, imaging_monitor, infusion_pump, instrument_tray, iv_stand, janitor_cart, key_cabinet, label_printer): modelled, `check.py` clean (13 models, 0 faults; full check 176 models 0 faults); official Eevee sheet pending (same nvogl crash as batches 31-34), painter previews at `work/gated/S107/batch35_oc_preview.png` (report `work/gated/weekly/P297_05_oc_report.md`)
- [x] P297 batch 34 (body_trolley, boiler, brochure_rack, cctv_monitor, cold_storage_rack, control_console, controlled_drugs_safe, document_shredder, electrical_panel, exam_bed, folding_table, fuse_box): modelled, `check.py` clean (14 models, 0 faults; full check 176 models 0 faults); official Eevee sheet pending (same nvogl crash as batches 32-33), painter previews at `work/gated/S107/batch34_oc_preview.png` and `batch34_oc_preview_back.png` (report `work/gated/weekly/P297_04_oc_report.md`)
- [x] P298 (was P297_fix) batches 31-33 black-triangle fixes: every prop of batches 31-33 re-checked on its sheet; large layered faces tiled to the details on them (mail_boxes, doormat, soap_dispenser, whiteboard, notice boards, printer, tote, mirror, magazine rack, monitor, locker, cash register, telephone, shelving cartons, waiting bench, anesthesia panel, bedside top), toilet_stall rebuilt as a full-height cubicle (headrail, filler panels, louvred door with gap under), body_freezer rebuilt as a stainless morgue cooler (2x3 square doors); `check.py` scoped to batches 31-33 clean (45 models, 0 faults); official Eevee sheets attempted for all three batches, same nvogl crash, painter sheets at `work/gated/S107/batch31_fix_sheet.png`, `batch32_fix_sheet.png`, `batch33_fix_sheet.png` (report `work/gated/weekly/P297_fix_oc_report.md`)
- [x] P298 (runtime navmesh, Sonnet #113) runtime city navmesh in invoker mode: tiles only around survivors (40 m) and active zombies (15 m), built in ~5 s instead of 65 s+, first zombie path ~1 s after control on seeds 2611/730728/584070; `MA.City.NavMode 0` restores the old build; report `work/gated/P298/report.md`
- [x] P299 batches 21-25 (exercise_ball, gym_mat, plyo_box, water_bottle, wall_clock, wall_sign, rocking_chair, side_table, stool, table_round, bar_stool, table_lamp, desk_lamp, plant_stand, books; batch 22 already built): modelled, `check.py` 0 faults on all 15 (full check 258 models, 10 faults in other threads' props); no black triangles on any picture; sheets rendered with Cycles CPU (`work/gated/P299/render_shim.py`, EEVEE crashes in nvogl) at `work/gated/S107/batch{21,23,24,25}_{sheet,details}.png` (report `work/gated/P299/report.md`)
- [x] P297 batch 37 (office_phone, operating_table, otoscope, overbed_table, oxygen_outlet, packing_table, pallet_jack, pharmacy_counter, pill_counter, pipe_manifold, privacy_curtain, privacy_screen): modelled, `check.py` clean (12 models, 0 faults; full check 218 models 0 faults); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-35), painter previews at `work/gated/S107/batch37_oc_preview.png`, `batch37_oc_preview_back.png` and `batch37_oc_preview_high.png` (report `work/gated/weekly/P297_07_oc_report.md`)
- [x] P297 batch 38 (queue_sign, radiation_shield, radio_charger, reception_counter, recovery_stretcher, scanner, scrub_sink, scrub_station, security_desk, shower, shower_stall, step_stool): modelled, `check.py --only <batch 38>` clean (12 models, 0 faults; full check 230 models, 3 faults all in P297_fix's batch 31-33 files, none in batch 38); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-37), painter previews at `work/gated/S107/batch38_oc_preview.png`, `batch38_oc_preview_back.png` and `batch38_oc_preview_high.png` (report `work/gated/weekly/P297_08_oc_report.md`)
- [x] P297 batch 36 (laundry_bin, lead_apron_rack, linen_cart, linen_chute, loading_bay_door, med_cart, medical_cabinet, medication_fridge, medicine_fridge, morgue_tray, nurse_call_button, nurse_counter): modelled, `check.py` clean (15 models, 0 faults); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-35 and 37), painter previews at `work/gated/S107/batch36_oc_preview.png` and `batch36_oc_preview_high.png` (report `work/gated/weekly/P297_06_oc_report.md`)
- [x] P297 batch 39 (sterile_towel_dispenser, surgical_light, surgical_monitor, toolbox, vending_machine, ventilator, vital_signs_monitor, waiting_chair, washdown_sink, weapon_locker, weighing_scale, wheelchair): modelled, `check.py --only <batch 39>` clean (14 models, 0 faults, 0 degenerate triangles); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-38), painter preview at `work/gated/S107/batch39_oc_preview.png` (report `work/gated/weekly/P297_09_oc_report.md`)
- [x] P297 batch 40 (workbench, xray_machine, xray_table, ammo_cabinet, ammo_crate, ammo_shelf, armor_stand, bedside_lamp, bench_mat, bench_seating, bench_vice, briefing_table): modelled, `check.py` clean (14 models, 0 faults; full check 286 models 0 faults); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-39), Cycles CPU previews at `work/gated/S107/batch40_oc_preview.png` and `batch40_oc_preview_back.png` (report `work/gated/weekly/P297_10_oc_report.md`)
- [x] P297 batch 41 (bunk_bed, cable_reel, changing_bench, clothes_rack, coat_hooks, deep_fryer, desk_microphone, detergent_shelf, drain_grate, drying_rack, duty_roster_board, encryption_rack): modelled, `check.py --only <batch 41>` clean (12 models, 0 faults, 0 degenerate triangles); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-40), Cycles CPU previews in `renders/props/` and sheet at `work/gated/S107/batch41_sheet.png` (report `work/gated/weekly/P297_11_oc_report.md`)
- [x] P297 batch 42 (exam_table, explosives_locker, footlocker, gear_locker, grinder, gun_safe, hazard_bin, ironing_board, issue_terminal, laundry_basket, laundry_cart, map_board): modelled, `check.py --only <batch 42>` clean (16 models, 0 faults, 0 degenerate triangles); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-41), painter previews at `work/gated/S107/batch42_oc_preview.png`, `batch42_oc_preview_back.png` (report `work/gated/weekly/P297_12_oc_report.md`)
- [x] P297 batch 43 (map_table, medicine_shelf, oxygen_tank, pantry_cabinet, partition_screen, parts_bin, podium, prep_table, radiator, radio_console, rifle_cabinet, rifle_rack): modelled, `check.py` clean (15 models, 0 faults; full check 315 models 0 faults); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-42), Cycles CPU sheet at `work/gated/S107/batch43_sheet.png` (report `work/gated/weekly/P297_13_oc_report.md`)
- [x] P297 batch 44 (rug, sealed_ammo_tin, sealed_crate, security_cage, security_grille, service_window, serving_counter, shower_head, shredder, sign_in_sheet, signal_equipment, tool_wall): modelled, `check.py --only <batch 44>` clean (14 models, 0 faults, 0 degenerate triangles); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-43), Cycles CPU sheet at `work/gated/S107/batch44_sheet.png` (report `work/gated/weekly/P297_14_oc_report.md`)
- [x] P297 batch 45 (tray_rack, utility_sink, vault_door, walk_in_cooler, wall_hook, wall_map, water_dispenser, weapon_rack, welding_mask, work_stool, ball_cart, basketball_hoop): modelled, `check.py --only <batch 45>` clean (12 models, 0 faults; full check 339 models 0 faults, 0 degenerate triangles); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-44), Cycles CPU sheet at `work/gated/S107/batch45_sheet.png` (report `work/gated/weekly/P297_15_oc_report.md`)
- [x] P297 batch 46 (book_cart, broom, chalkboard, cleaning_cart, cleaning_supplies, climbing_frame, commercial_fryer, computer_tower, curtain_screen, curtains, drinking_fountain, examination_couch): modelled, `check.py --only <batch 46>` clean (12 models, 0 faults, 0 degenerate triangles); official Eevee sheet pending (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-45, reproduced on a batch-45 control), Cycles CPU sheet at `work/gated/S107/batch46_sheet.png` (report `work/gated/weekly/P297_16_oc_report.md`)
- [x] P297 batch 47 (exercise_bench, eyewash_station, first_aid_kit, folding_chair, food_warmer, fume_hood, glassware_cabinet, keyboard_mouse, lab_bench, lab_sink, library_counter, noticeboard): modelled, `check.py --only <batch 47>` clean (13 models, 0 faults; full check 402 models, 38 faults all outside batch 47); official Eevee sheet crashes (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-46), Cycles CPU sheet at `work/gated/S107/batch47_sheet.png` (report `work/gated/weekly/P297_17_oc_report.md`)
- [x] P297 batch 48 (reading_table, safety_shower, sanitary_bin, school_bell, school_chair, school_phone, server_rack, serving_hatch, speaker_system, sports_equipment, stage, student_desk): modelled, `check.py --only <batch 48>` clean (13 models, 0 faults; full check 402 models, 39 faults all outside batch 48); official Eevee sheet crashes (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-47), Cycles CPU sheet at `work/gated/S107/batch48_sheet.png` (report `work/gated/weekly/P297_18_oc_report.md`)
- [x] P297 batch 49 (teacher_desk, toilet_paper_holder, trestle_bench, trophy_case, urinal, visitor_chair, wall_sink, water_fountain, wet_floor_sign, archive_cabinet, booking_counter, cell_bench): modelled, `check.py --only <batch 49>` clean (13 models, 0 faults); official Eevee sheet crashes (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, reproduced on a batch-3 control), Cycles CPU sheet at `work/gated/S107/batch49_sheet.png` (report `work/gated/weekly/P297_19_oc_report.md`)
- [x] P297 batch 50 (cell_door_grille, cell_sink, coffee_maker, conference_table, cubicle_partition, dispatch_monitor, evidence_bag, evidence_cage, evidence_locker, fingerprint_station, grab_bar, gun_locker): modelled, `check.py --only <batch 50>` clean (15 models, 0 faults; full check 502 models, 17 faults none in batch 50); official Eevee sheet crashes (nvogl `EXCEPTION_ACCESS_VIOLATION` in `pictures.py`, same crash as batches 31-49), Cycles CPU sheet at `work/gated/S107/batch50_sheet.png` (report `work/gated/weekly/P297_20_oc_report.md`)
- [x] P297 batch 51 (headset, holding_bench, intercom, lectern, mugshot_board, one_way_mirror, paper_shredder, projector, radio_rack, recording_unit, rolling_ladder, table_microphone): modelled, `check.py --only <batch 51>` clean (12 models, 0 faults; 13 with the prefix-matched `projector_screen`); official `-Sheet -Batch 51` full build died in `make.py` on another agent's `computer` prop before rendering, Cycles CPU sheet at `work/gated/S107/batch51_sheet.png` (report `work/gated/weekly/P297_21_oc_report.md`)
- [x] P297 batch 52 (aisle_sign, automatic_door, bagging_rack, bakery_oven_hood, bread_rack, cake_display_case, card_reader, cart_corral, cash_office_door, cold_room_shelving, conveyor_belt, cooling_rack): modelled, `check.py --only <batch 52>` clean (12 models, 0 faults, 12 degenerate triangles total on card_reader); official Eevee sheet at `work/gated/S107/batch52_sheet.png` via `-Only` (the unscoped `-Sheet` build dies in `make.py` on another agent's batch-61 `computer` prop) (report `work/gated/weekly/P297_22_oc_report.md`)
- [x] P297 batch 53 (deli_counter, floor_number_sign, glass_display_case, handrail, insulated_door, lost_and_found_bin, lottery_terminal, meat_slicer, mist_nozzle, origin_sign, overhead_light, price_sign): modelled, `check.py --only <batch 53>` clean (12 models, 0 faults, 0 degenerate triangles; full check 514 models, 14 faults all outside batch 53); official Eevee sheet at `work/gated/S107/batch53_sheet.png` via `-Only <batch ids> -Sheet -Batch 53` (report `work/gated/weekly/P297_23_oc_report.md`)
- [x] P297 batch 54 (price_tag, produce_crate, receipt_printer, returns_bin, security_monitor, service_counter, stair_nosing, stock_crate, store_directory, strip_curtain, thermometer, ticket_printer): modelled, `check.py --only <batch 54>` clean (12 models, 0 faults, 0 degenerate triangles; full check 514 models, 11 faults all outside batch 54); official Eevee sheet at `work/gated/S107/batch54_sheet.png` via `-Only <batch ids> -Sheet -Batch 54` (report `work/gated/weekly/P297_24_oc_report.md`)
- [x] P301 room dictionaries use the new props: 11 `tools/P242_City_WaveFour/buildings/rooms/*.json` now place the real models (hung / on-a-surface / above rules in `populate.py`), `report` in `work/gated/P301/report.md`
### [~] 1.2.19 · Guns, wave two: compact, assault rifles, shotguns, sniper rifles
> id: P102 (was S076) | needs: none | size: L | tags: #guns #models #wave2
### [~] 1.2.20 · Melee weapons
> id: P097 (was S080) | needs: none | size: M | tags: #guns #models #wave1
- [x] 1.2.20.1 · The survivor carries the melee component and the keys reach it (W001): left mouse/Q light attack with a weapon in hand, middle mouse/Alt shove, V cycles the eight melee weapons and back to bare hands
- [ ] 1.2.20.2 · A held weapon mesh to swing (the procedural arc swings until then) and one held-weapon state shared with the guns
### [~] 1.2.21 · Silencers and ammo
> id: P098 (was S081) | needs: none | size: M | tags: #guns #models #wave1
### [~] 1.2.22 · Night lighting (`MALighting`)
> id: P245 (was S089) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.23 · Sound reverberation (`StreetAcoustics`, not joined to the game)
> id: P009 (was S090) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.24 · Scopes (`MakeAliveScope`)
> id: P252 (was S091) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.25 · Reflections and glass (`NightGlass`)
> id: P246 (was S092) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.26 · Ground water (`GroundWater`)
> id: P247 (was S093) | needs: none | size: M | tags: #ue5 #wave1
### [~] 1.2.27 · Rain (`NightRain`)
> id: P248 (was S094) | needs: none | size: M | tags: #ue5 #wave1
### [x] 1.2.28 · Working guns (`NightGuns`)
> id: P253 (was S095) | needs: none | size: M | tags: #ue5 #wave1
### [x] 1.2.29 · Gun sounds (`GunSounds`)
> id: P254 (was S096) | needs: none | size: M | tags: #ue5 #wave1
### [ ] 1.2.30 · Night game packed: lamps on, guns firing
> id: P249 (was S097) | needs: none | size: L | tags: #ue5 #wave1
### [~] 1.2.31 · Flashlight and night interiors (lighting wave 1 passed, SPECS 6.18)
> id: P250 (was S105) | needs: none | size: M | tags: #render #ue5 #wave1
- [ ] 1.2.31.1 · Flashlight as a pick-up item; grimy rooms; a few fixtures, some `failing` (SPECS 6.17)
### [x] 1.2.32 · Virtual shadows and Lumen, SM6 on the options page (SPECS 6.28)
> id: P251 (was S111) | needs: P250 | size: S | tags: #render #ue5 #wave2
### [x] 1.2.33 · Where the frame time goes, in the packaged game
> id: P263 (was S113) | needs: P255 | size: S | tags: #render #ue5 #wave1
### [~] 1.2.34 · 60 FPS in the street
> id: P264 (was S114) | needs: P263 | size: M | tags: #render #ue5 #wave2
- [ ] 1.2.34.1 · Nez passes the look; measured with a crowd, indoors, firing and hot
### [~] 1.2.35 · Settings page on Esc; time of day still to do
> id: P120 (was S005) | needs: none | size: M | tags: #player #ui #wave1
- [x] 1.2.35.1 · Reset defaults and the extra tabs (P120); the camera reads the choices (W001): Third-Person FOV for the walking view, aim shoulder flips the offset, mouse sensitivity and invert Y, live from the page
- [ ] 1.2.35.2 · Time of day wired to the street (P178 weather); the audio volumes need a sound mix
- [~] 1.2.35.3 · VFX page and fuller DEV page (P274): VFX after VIDEO with a Low/Medium/High/Custom preset over shadows (Speed.cpp's knobs are Medium), effects quality, bloom, motion blur (off), depth of field, film grain, lens flares, vignette, view distance, foliage density, texture quality, volumetric fog, rain particles, ground-water reflections and blood/gore, each row saved beside the others; DEV keeps P266's rows first, then god mode, zombies off, freeze zombies, fly/no-clip, infinite ammo, time scale, teleport spots (spawn, 18 district centres, each stair route) and the six debug-overlay CVars, each also as MA.Dev.*, session-only with a HUD DEV tag - code done, compile blocked at UHT by P273's Vehicles header (uncompiled), in-game check left (`work/gated/weekly/P274_oc_report.md`)
  - [ ] 1.2.35.3 (rest) · first `-Compile` once Vehicles\MADrivableVehicle.h builds, then Nez in-game: VFX preset look changes, DEV cheats and teleport list, HUD DEV tag; hooks still missing: camera vignette/film-grain intensities, NightRain particle density, gore Reduced level (report)
### [~] 1.2.36 · NVIDIA DLSS; Nez still to try each mode on the laptop
> id: P265 (was S116) | needs: P120 | size: S | tags: #render #ui #wave1
### [ ] 1.2.37 · Furniture textures, wave 2 (beside S107's grey wave 1; `MA.PropTex 0` puts it back)
> id: P007 (was S133) | needs: P168 | size: M | tags: #props #textures #wave2
- [ ] 1.2.37.1 · Why the furniture looks worse in the game than in the Blender pictures (`work/gated/props_textures/report.md`)
- [ ] 1.2.37.2 · Six tiling surfaces (wood, fabric, paper, metal, plastic, enamel) and `/Game/Props/Materials/MP2_*`
- [ ] 1.2.37.3 · On all 107 props, closed and open pairs; in-game before/after sheet and close-ups for Nez
### [~] 1.2.38 · Stamina exertion economy and the Exhausted state
> id: P105 (was S135) | needs: P115 | size: S | tags: #ue5 #survivors #wave1
- [x] 1.2.38.1 · All exertion spends GAS Stamina: sprint 11/s, swings 12-20 by weapon weight, shove 14, climb 8/s, vault cost 10 ready; regen pauses 1.1 s then 22/s to the current cap
- [x] 1.2.38.2 · 0 Stamina gives State.Exhausted 2.8 s: no sprint, melee swing speed x0.6, OnExhaustedChanged delegate (panting / vignette hooks), IsExhausted flag for the P060 grapple
- [~] 1.2.38.3 · Callers for the hooks: scoped breath (SetSteadyScopeBreathing), deep swimming tiers (P134), the vault move itself (SpendStamina(VaultStaminaCost)); register the State.Exhausted gameplay tag (W002: registered in DefaultGameplayTags.ini)
- [ ] 1.2.38.3 (rest) · the hook callers above (scoped breath, deep swimming tiers, vault move); the tag itself is done
- [x] 1.2.38.4 · The HUD pulse (W001): sprint to empty and dark red edges breathe while Exhausted holds; the stamina bar shows the Fatigue-shrunk cap
### [~] 1.2.39 · Four survivor skills: Cardio, Wits, Fighting, Shooting (P108)
> id: P108 | needs: P104, P105 | size: M | tags: #ue5 #survivors #wave1
- [x] 1.2.39.1 · Replicated XP and stars 1-7 component (`UMASurvivorSkillsComponent`) starting from the rolled stars, one XP curve (100/200/350/550/800/1200), all per-star multipliers as getters; Cardio/Fighting cap bonuses applied on the GAS attributes; Cards show seven squares and a live-stars overload (compiled, untested in game)
- [x] 1.2.39.2 · Hookups landed (W004): skills component created in `ASurvivorCharacter` and initialised after the attributes seed; sprint/swim/climb drains scaled with Cardio XP in `TickStamina`, melee costs/power/XP (hits, severs, kills, shoves), search-completion Wits XP, Shooting XP + recoil/reload/sway multipliers through NightGuns, HUD `OnSkillImproved` toast ("Cardio Improved (...)") - compiled, untested in game (`work/gated/weekly/W004_oc_report.md`)
  - [ ] 1.2.39.2 (rest) · TAB card passes the live skills component (`MASurvivorPlayerController.cpp`, outside W004's claim); timed/fast search duration + crash risk (no timed search exists yet); stealth-kill Wits XP (no detector yet)
### [~] 1.2.40 · Rolled survivor traits on the dice and the TAB cards (P109)
> id: P109 | needs: P108 | size: M | tags: #ue5 #survivors #wave1
- [x] 1.2.40.1 · `FMASurvivorTrait` table of 24 (8 positive, 8 neutral, 8 flaw; no personal names, SPECS 2.10) on `UMASurvivorPresetData` plus a built-in default table, mirrored in `seed_authored_data.py`; the dice rolls 2 non-conflicting traits per survivor from the group seed and applies their star modifiers to the rolled stars (clamped 0-7) with cap points stored on the profile; New Game and TAB cards show the traits coloured by kind (compiled, untested in game)
- [x] 1.2.40.2 · Trait hookups landed (W004): cap points applied at spawn in `ASurvivorCharacter::SetSurvivorProfile` between the attributes seed and the skills init (same numbers the P109 report planned for `InitFromProfile`); summed modifiers cached on the pawn from the profile and composed once with the P108 getters at the stamina drains (incl. melee costs), melee power, gun recoil/reload/sway and crouch noise - compiled, untested in game (`work/gated/weekly/W004_oc_report.md`)
  - [ ] 1.2.40.2 (rest) · timed-search speed (no timed search exists yet); editor seed rerun so both presets carry the 24 traits (the built-in table stands in until then, so play is unchanged)
### [~] 1.2.41 · Plague fever and dead survivors rising with their gear (P107)
> id: P107 | needs: P045, P104 | size: M | tags: #ue5 #survivors #zombies #wave1
- [x] 1.2.41.1 · `UMAPlagueReanimationSubsystem` (server-only tickable world subsystem, new files only): at Infection 100 a 180 s fever (HUD seconds getter + changed/ended delegates), a cough on the acoustic bus every 25 s (12 m), MaxHealth cap drained 90% over the countdown through the ability system and put back by the only cure, `PlagueCureVial` (`TryUsePlagueCureVial`; a cure reaching the attributes any other way also ends it); a survivor dying of fever or bites rises 12 s after the collapse as a unique pooled zombie (deterministic index, `ActivateFromPool`) at the corpse carrying their whole inventory and rolled profile (`FMAPlagueTurnedInfo` on `OnTurnedRisen` for the appearance hookup), gear dropping at their death (or rescued from a pool release) and claimable into a survivor's inventory - compiled, untested in game (`work/gated/weekly/P107_oc_report.md`)
  - [x] 1.2.41.1 (hookups, W006) · survivor pawn: `HandleInfectionLethal` starts the fever instead of dying (death stays the fallback, `HasPlagueFever` covers the subsystem binding firing first), `BeginPlay` registers with the plague subsystem, `DieFromVitals` notifies the inferred death cause before the ragdoll, new pack entry `TryUsePlagueCureVial(ItemId)` calls the subsystem cure (authority, vial must be in the pack; spending it waits for P111's remove API, no item-use function existed); HUD: fifth status chip `Fever m:ss` polls the subsystem seconds each frame (listen-host exact, remote reads 0) - compile succeeded (forced rebuild of both TUs + link; first attempt's link was blocked by another agent's in-flight P217 stress files, not touched), untested in game (`work/gated/weekly/W006_oc_report.md`)
  - [ ] 1.2.41.1 (rest) · zombie appearance from `OnTurnedRisen` and loot/map from `OnTurnedDown`/`GetDroppedGear` (zombie/loot workers, outside W006 claim); vial spending with P111; remote-client fever badge needs a replicated mirror (P107 report Untested)
### [~] 1.2.42 · Permadeath: fallen survivors, the handoff and the wiped screen (P110)
> id: P110 | needs: P104, P107 | size: M | tags: #ue5 #survivors #wave1
- [x] 1.2.42.1 · `AMAGameState` permanently marks the fallen (replicated `FMAFallenSurvivor` records: inferred cause, time, place, whether P107 took the body): a server scan every 0.25 s reads Health 0 / the death ragdoll after a seen-alive check, drops a replicated backpack record plus a marker cube unless the plague subsystem scheduled the rising, and counts zombies killed (their `OnDied`), containers searched and time survived; the last living survivor falling sets the community-wiped flag (SPECS 2.1-2.2). The player controller plays a 2.5 s pull-back over the possessed corpse under a SURVIVOR LOST banner, then hands possession to the next living survivor by a server RPC without the living swap's ground guards; the TAB wheel shows the fallen crossed out in dark grey and steps over them. All dead: the HUD freezes the pulled-back view under a dark COMMUNITY WIPED / GAME LOST summary (time survived, zombies killed, containers searched, each death's cause) whose Return to Main Menu clears the active save slot file and travels to the menu - compiled, untested in game (`work/gated/weekly/P110_oc_report.md`)
  - [ ] 1.2.42.1 (rest) · exact death cause from the pawn (`DieFromVitals`/`ApplyFallDamage` call `AMAGameState::NotifySurvivorDied` with the cause they already know; the scan infers meanwhile); the low sting has its hook (`OnSurvivorFallen`) but no asset or playback yet; the backpack marker waits for P112's pickup actor to adopt `DeathBackpacks`; the save slot name waits for P119 (`SetActiveSaveSlot`)

## 1.3 · Next wave: clothing (Mutable) and zombies (Mass Entity)
### [~] 1.3.1 · Survivor clothing on Mutable: merged, swappable, tearable
> id: P006 (was S127) | needs: P261 | size: L | tags: #survivors #ue5 #wave3
- [ ] 1.3.1.1 · M1: Enable UE 5.8 `Mutable` plugin, `CO_Survivor_Pilot` on 1F+1M MetaHuman, skin hiding, tear/wear masks, smoother skin shader (`8B`), 1–2 draw calls
- [ ] 1.3.1.2 · M1: Pattern-draped hero pilot outfit in `/Game/Authored/` (Knit Polo, White Wool Overcoat, Straight Jeans + belt, Laced Combat Boots, LOD0–3, dismemberment tear zones)
- [ ] 1.3.1.3 · M1: In-game MetaHuman verification sheets in `work/gated/characters/M1_pilot/`, triangle (60–80k LOD0), draw-call & GPU/CPU frame-time gate
- [ ] 1.3.1.4 · M2: Full Wave 3 survivor roster (Crew Tee, Henley, Flannel, Work Jacket, Leather Jacket, Hoodie, Work Trousers, Leggings, Skirt, High-Top Sneakers, Knit Beanie)
- [ ] 1.3.1.5 · M3: Hybrid faces (3–4 DNA presets/sex) + body/face morphs (`S108`) + Tier 1 ML Deformer (NNE) & Tier 2 Chaos Cloth LOD0 coat
### [~] 1.3.2 · Zombie models on the survivors' bodies (SPECS 4.5)
> id: P042 (was S045) | needs: P261 | size: L | tags: #zombies #models #wave1
### [~] 1.3.3 · Zombie variants: male, female, skeleton, wounds, cuts, outfits (SPECS 4.6)
> id: P037 (was S047) | needs: P042 | size: L | tags: #zombies #models #wave1
### [~] 1.3.4 · Zombie crowds on Mass Entity: 20 at 60 FPS (SPECS 4.1)
> id: P051 (was S128) | needs: P042 | size: L | tags: #zombies #ue5 #performance #wave1
### [~] 1.3.5 · Zombie AI: hearing, anger and cool-down (SPECS 4.1, 4.2, 4.9)
> id: P056 (was S052) | needs: P051 | size: L | tags: #zombies #ai #wave1
- [x] 1.3.5.1 · P057 acoustic horde director (`MAHordeDirectorSubsystem`): 50 m heat grid fed by the acoustic bus (half-life 20 s), 160 dormant zombies seeded by district density (10 near Main Street), dormant pulled to the shooting via their stimulus goal, angry trickle from >=35 m outside the camera view, `MA.Zombie.ActiveCap` 20 (also set as the representation MaxHigh), `MA.Zombie.HordeDebug` — compiled, untested in game (`work/gated/weekly/P057_oc_report.md`)
- [x] 1.3.5.3 · P059 zombie C++ StateTree brain (`AMAZombieAIController` + `FMAZombieAngerEvaluator` + 8 tasks: dormant twitch/feed/wander, suspicious stimulus/look-around, hunting pursuit on the P054 ring slot, door bash, attack hook for P060) + `build_zombie_statetree.py` - compiled, untested in game; the `ST_ZombieBrain` asset itself must be built by hand in the StateTree editor, Python cannot create or author it in 5.8 (E001, `work/gated/weekly/E001_report.md`; `P059_oc_report.md`)
- [x] 1.3.5.4 · P060 zombie attacks (`UMAZombieCombatComponent` + `UMASurvivorGrappleComponent`): claw swipe (1.1 s, intact arm, swept capsule, P104 Claw wound + bleed roll + camera-punch hook), crawler ankle bite (damage + 3 s at 0.55x), bite grapple (Frenzied or close front lunge, 1.8 s lock, mash to break free with a shove, failing or Exhausted lands the neck bite via ApplyBite, any hit on the grappler breaks it, 12 s immunity) - compiled, untested in game; pawn hookups landed (W003), the in-game check is P063
  - [x] Hookups in the pawn files (W003): both components created in the pawn constructors (`Combat`/`Grapple` + getters), `Combat->ResetForPool()` in the zombie's `ResetToClean`, zombie `AIControllerClass = AMAZombieAIController` + auto-possess in the C++ defaults, and the E/Space struggle binding (E in `Search()`, Space via `JumpOrStruggle`) in `SetupPlayerInputComponent` (`work/gated/weekly/W003_oc_report.md`)
- [x] 1.3.5.5 · P061 special archetypes (`UMAZombieSpecialAbilities`): Screamer keeps 10-14 m, 1.6 s inhale telegraph (clean headshot cancels), 150 m acoustic shriek + flat +50 anger to hearers (Mass fragments and actor attributes, bus Hear test) + camera punch within 30 m, 8 s cooldown; HeavyBloated 2.2x body mass + hit-reaction impulse x0.45, killed by body shots ruptures into an 8 s bile cloud (one Bile dose + infection on entry, damage ticks inside, camera-punch hook) - compiled, untested in game; pawn hookups and animation/sound/cloud assets left (`work/gated/weekly/P061_oc_report.md`)
  - [x] 1.3.5.5.1 · Pawn hookups landed (W004): `SpecialAbilities` created in `AMAZombieCharacter` next to `Combat` (+ getter, self-gates on Screamer/HeavyBloated) and `ResetForPool()` called in `ResetToClean` - compiled, untested in game (`work/gated/weekly/W004_oc_report.md`)
- [~] 1.3.5.6 · P062 every noise source onto the acoustic bus + district-themed populations: NightGuns shots (once per round, by gun id: sniper/shotgun 145 m, rifle 125 m, pistol 90 m, suppressed 20 m), footsteps (crouch 2.5 m / walk 6 m / sprint 14 m / sprint-on-glass-or-metal 22 m, peak 0.3/0.65/1.0), clutter impacts (dB at 1 m to radius/peak), door creak 8 m + barge 35 m, breaking glass 55 m, explosions 180 m via the helper cue; director populations from one mix table (hospital medical, police + military security and ArmoredSecurity, downtown office + Screamers, harbour/industrial work + HeavyBloated, streets/farms civilians + runners), 3 police provision points added, seeding counts still sum to 160 - my six files compiled clean in the build, full compile blocked by `MASurvivorCharacter.cpp:224` (other worker's stress delegate signature), untested in game (`work/gated/weekly/P062_oc_report.md`)
  - [ ] 1.3.5.6 (rest) · full `-Compile` once the survivor file is fixed, then P063's in-game check (each source wakes zombies by its loudness, seeding counts per district in the log/`MA.Zombie.HordeDebug 1`); `MAExplosionHelper.cpp` itself still reports only to `UAISense_Hearing` (the bus gets explosions from its `OnCue` in `NightJoin.cpp`, whose file is outside this claim)
  - [ ] 1.3.5.5.1 (rest) · Blueprint binds: inhale/shriek animations and sounds to `OnInhaleStarted`/`OnInhaleCancelled`/`OnShriekPerformed`, the cloud visual to `OnBloatedRuptured`/`BloatedCloudSystem`; P054 ring spacing at 10-14 m for Mass/Low Screamers; raise `DA_Zombie_HeavyBloated` PoiseStaggerThreshold for the data side of stagger resistance
- [x] 1.3.5.7 · P283 turned survivors act like zombies: P107 risings now build a `FMAZombieMassTag` Mass entity and promote it through the representation processor (State Tree controller, Mass anger/perception/movement), registered with the horde director; live demotion keeps the entity and gear, re-promotion rebinds the actor; an empty actor pool retries in 1 s without dropping gear or consuming the turned index - compiled, untested in game (`work/gated/weekly/P283_oc_report.md`)
- [x] 1.3.5.8 · P295 FLASH-04/05/06/12: FLASH-04 verified fixed by P283; FLASH-05 `UMAZombieRepresentationProcessor::DemoteAllActors` before `DespawnZombiesNow` parks actors (entity keeps its state); FLASH-06 the mesh pool settles on every finished job with `FillFallbackMeshes` bodies for failed variants and `ApplyVariantMesh` clears a stale body; FLASH-12 `FMAZombieAngerFragment::bHasStimulus` replaces the zero-vector sentinel; compile Succeeded, Flash tests pass (2 expected failures left, other areas); not played (`work/gated/P295/report.md`)
- [ ] 1.3.5.2 · Master: add the Mass setup to the level (world entity manager + movement/representation/anger(+perception) processors) so the director's seeding and pulls have entities to run on, check the heat numbers in play, and raise the actor pool size before using `MA.Zombie.ActiveCap` above 20
  - [~] W003: no Mass setup file exists or is needed in code — P052/P054/P056/P058 processors auto-register (perception now explicit) into the global list `UMassSimulationSubsystem` ticks in game worlds, and the horde director is already a game-world (non-client) tickable subsystem; P056's `MA.Zombie.SightRange`/`SightFov` CVars are marked retired/fallback-only. Left: confirm in game on Street that the director seeds (Mass manager + navmesh present) and raise the actor pool before `ActiveCap` above 20
  - [x] W005: zombie pool wired (`AStreetMode::BeginPlay`, authority only: `Configure` with `AMAZombieCharacter`, seed from `MASeed=`, `MA.Zombie.PoolSize` 56, `SKM_W2_Zombie` placeholder meshes, then `WarmUp`) + persona `PrimaryAssetTypesToScan` line in `DefaultGame.ini` — compiled, in-game first run pending (`work/gated/weekly/W005_oc_report.md`)
  - [ ] W005 (rest): first run on Street with `MA.Zombie.HordeDebug 1`: confirm the director seeds 160, pooled bodies get promoted and appear, and no "actor pool empty" warnings
### [~] 1.3.6 · Player HUD and inventory, Minecraft-style item swap (SPECS 4.8)
- [x] 1.3.6.1 · Vitals on the HUD (W001): Health and Stamina bars use the effective caps (Trauma/Fatigue shrink them), small Trauma/Fatigue/Infection/Bleeding chips under the bars
- [x] 1.3.6.2 · P104 into the survivor (W002): AdvanceVitals every 0.25 s on the server, fall damage through ApplyWound (Fall) instead of the survivor's own Trauma float, OnBleedDrip/OnInfectionLethal bound
- [ ] 1.3.6.2 (rest) · one held weapon landed with it (W002: melee holsters the gun, drawing the gun clears melee) and State.Exhausted is registered; the blood-trail decals for OnBleedDrip still have no system (the binding is the hook)
> id: P115 (was S053) | needs: P240 | size: L | tags: #ue5 #ui #wave1
### [~] 1.3.7 · Zombie animations
> id: P086 (was S054) | needs: P042 | size: L | tags: #zombies #ue5 #wave1
### [~] 1.3.8 · Dismemberment, blood and gore; hit staggers and ragdolls (SPECS 4.7)
> id: P047 (was S055) | needs: P037, P086 | size: L | tags: #zombies #ue5 #wave1
### [~] 1.3.9 · Survivor dialogues and groups
> id: P187 (was S056) | needs: P239 | size: L | tags: #survivors #ai #wave1
- [ ] 1.3.9.1 · The others live on their own and help fight; right-click to talk or say follow me (SPECS 2.7, 2.8)
- [~] 1.3.9.1 (P185 locomotion half) · `AMASurvivorAIController` is a C++ brain (no StateTree asset, UE 5.8 Python cannot author one): orders FollowLeader/HoldAndGuardSpot/RestAtSafehouse as one Tick update per state, staggered flank slot 2.8-4.5 m behind/beside the held survivor (never in the aim line or parked in a doorway), crouch/run mirroring, quiet door opening, idle look-around fidgets instead of freezing, zombie avoidance inside ~3 m backing toward the leader (combat is P186), persona/stress nudges to spacing and caution, regression-freeze and denial reads from P217, and the TAB hand-over entering FollowLeader with the pre-switch velocity restored; `MA.Companion.Debug/Enabled/SpacingScale` CVars - compiled, untested in game (`work/gated/weekly/P185_oc_report.md`); left: Street playtest (navmesh paths, TAB mid-stride, debug draw), safehouse spot choice (P117, no volume yet), flashlight mirroring (no survivor flashlight yet), help-fight and right-click talk (P186/P187)
- [~] 1.3.9.2 (P186 combat half) · companion combat on the same C++ brain (no StateTree): `UMACompanionCombatEvaluator` (`AI\MACompanionCombatEvaluator.h/.cpp`) scores each tick (rescue > bandage > shoot > fight > avoid) and three new brain states execute it - Fighting (silent melee + shove, engagement range scaled by Fighting stars, hurt/unarmed companions back off instead), Rescuing (the leader bite-grappled: sprint to the grappler, shove/swing it off; a suppressed gun may shoot it), Bandaging (bleeding or Health < 55% with a Bandage in the pack, out of swing range: 2 s stop, `Bandage()` stops the bleeding, one attempt per injury); gunfire noise discipline (suppressed, or after the player fired loud - tracked from the world gun events - or 4+ frenzied nearby; aim chest-to-head by Shooting stars) goes through the pawn's NightGuns path when the pawn has one, but the plugin puts that component only on the local player's pawn, so AI pawns today evaluate and log the shot and fall back to melee; a grappled companion does struggle taps; `MA.Companion.Debug` shows the combat decision, reason and target - compiled, untested in game (`work/gated/weekly/P186_oc_report.md`)
  - [x] 1.3.9.2 (rest) · companions carry, show, fire and reload their own guns, get a zombie off a friend, and spend the Bandage they use (P372)
  - [ ] 1.3.9.2 (rest 2) · painkillers do not exist
- [~] 1.3.9.3 (P187 dialogue half) · right-click (not aiming) / T talk within 3.2 m: `UI\MADialogueRadial` Slate card (HUD/Options style, no UMG assets) opens on the looked-at AI survivor, who pauses and faces you (`Talking` brain state, order resumes on close); a companion gets Follow me / Continue talking (exact vitals, traits, current order) / Hold & guard here / Head back to Safehouse & rest / Trade gear (two-column click-to-give/take-one swap, server-validated; `RemoveItem` added to the pack, none existed); a P269 stray gets the greeting, Continue talking (background line only, never the archetype), Join us? stub (logged, "Not now."), Trade unless their persona refuses it (Outlaw archetype today: no hostile flag exists in the persona data yet), Leave; greeting/status lines sit in one table (`MADialogueLines`) by archetype and state (bleeding, sick, stressed, tired), subtitles only until P218 voices - compiled, untested in game (`work/gated/weekly/P187_oc_report.md`)
  - [ ] 1.3.9.3 (rest) · Street playtest: RMB vs T opening (aiming gate), face-and-pause, each order landing, trade both ways between both packs, stray greeting/join-answer/trade refusal, Esc/range/death/death-cinematic closes; recruiting strays (Join us? is a stub) and voice playback are later items
### [~] 1.3.10 · Materials, textures and colours
> id: P179 (was S048) | needs: none | size: L | tags: #render #materials #wave1
### [~] 1.3.11 · Weather, fog, particles and water (SPECS 6.3)
> id: P178 (was S050) | needs: none | size: L | tags: #world #render #wave1
### [~] 1.3.12 · Vegetation and ground, moving with the wind (SPECS 6.4)
> id: P142 (was S051) | needs: P178 | size: L | tags: #world #wave1
### [~] 1.3.13 · City outskirts
> id: P146 (was S057) | needs: P142 | size: L | tags: #world #wave1
### [~] 1.3.14 · Beaches and water bodies
> id: P129 (was S058) | needs: P146 | size: L | tags: #world #wave1
### [~] 1.3.15 · Farms
> id: P145 (was S059) | needs: P146 | size: L | tags: #world #wave1
### [ ] 1.3.16 · Map creation
> id: P180 (was S060) | needs: P146 | size: L | tags: #world #wave1
### [x] 1.3.17 · Barkhead full-topology city draft, Wave 2 archetype city, S051 HISM forest & Wave 3 provisions
> id: P244 (was S132) | needs: P142, P146 | size: L | tags: #world #buildings #ue5 #wave2
### [~] 1.3.18 · Survivor minds: psychological archetypes and backgrounds (SPECS 2.15)
> id: P215 (was S134) | needs: P187, P197 | size: L | tags: #survivors #ai #audio #wave2
- [x] 1.3.18.1 · Backgrounds and profiles (archetype, neuroticism, defence, id/ego/superego, mantra, shadow wound) for the 20 voice personas
- [~] 1.3.18.2 · Persona data asset fed from the voice catalogues (P215): `UMASurvivorPersonaData` + `MAData::FindSurvivorPersona` compile; `seed_personas.py` joins every catalogue verbatim and derives band/neuroticism/primary archetype+defence, seed-authored job/district/skills/loss/Freud weights/suggested P109 traits (`work/gated/weekly/P215_oc_report.md`)
- [x] 1.3.18.2.1a · E001 ran `seed_personas.py`: 20 `/Game/Authored/Data/Personas` assets created and reloaded OK (uncommitted)
- [ ] 1.3.18.2.1 · Add the `MASurvivorPersona` scan entry to `DefaultGame.ini` so they cook, and confirm `DATA loaded: 20 personas` in a game run
- [~] 1.3.18.3 · Rolled personas for new survivors and stray NPCs, shown on the TAB card (P216): `MAPersonaRoller` (district-weighted background, archetype/defence agreeing with background + 2 rolled traits, skill nudges) rolls for every New Game survivor and stores `Persona` on `FRolledSurvivor`; the New Game and TAB cards show the background in one line and the archetype as one word; `Dice::ApplyPersonaRoll` is the stray-NPC hookup (no stray spawner yet, P118); compile passes, the 50-roll `MA.PersonaTest` print is unrun (needs a game run) (`work/gated/weekly/P216_oc_report.md`)
- [ ] 1.3.18.3 (rest) · spawned-survivor side verified and exposed (W006): street spawns go through `Dice::RollGroup` (nudges clamped onto the profile stars, `Persona` stored) into `SetSurvivorProfile`, and the pawn now answers `GetPersona()`/`GetPersonaId()` from the replicated profile for P217's stress and the voices; left: stray spawner (P118) calling `ApplyPersonaRoll` before spawn, the in-game `MA.PersonaTest` run, the no-wardrobe fallback profile carries no persona
- [~] 1.3.18.4 · Stress, panic and morale driven by the profile (P217)
- [x] 1.3.18.4.1 · Replicated stress 0-100 component (`UMASurvivorStressComponent`): bite/near-miss/companion-death events and hunger/darkness/exhaustion/near-presence feeds, safety decay, neuroticism rise scale 0.55-1.45, a peak reaction per defence mechanism (humour/suppression quiet/regression freeze/denial refuses retreat + 6 others) with aim-sway/stamina-regen/movement multipliers for the owning systems, mantra + defence voice hook by voice bank and catalogue line id, `OnStressChanged`/`OnPeakStarted`/`OnPeakEnded` delegates for HUD (P116) and companions (P185), `MA.StressTest` self-test (same ambush: m9 Denial 0.85 peaks at 5 s refusing retreat, f7 Suppression 0.20 never peaks) - compiled, untested in game (`work/gated/weekly/P217_oc_report.md`)
  - [~] 1.3.18.4.1 (rest, W007 hookups landed) · stress component created on the survivor pawn beside Skills and initialised from the profile in `SetSurvivorProfile`; feeds on the TickVitals cadence: darkness from the lighting rig's night amount, exhaustion from the Fatigue share, near miss + near-presence from the nearest living zombie actor under 1 m, bite stress from the survivor grapple's landed-bite delegate, companion-death stress to every other living survivor pawn in `DieFromVitals`; the guns read the stress sway multiplier composed in `TickGunSkillMultipliers` (into the existing NightGuns sway field, no plugin edit) and `TickStamina` scales regen by `ScaleStaminaRegen`; HUD polls a mauve Stress bar (collapsed while calm, hot red at the peak) and a heartbeat vignette at 65+ stress/peaking; the peak's mantra/line hook logs bank, line id, defence and mantra until P218 voices land - compiled, untested in game (`work/gated/weekly/W007_oc_report.md`); left: hunger feed (no hunger attribute exists yet, caller-fed 0), fast safety decay (no safehouse volume yet, P117), mass-zombie distance source (actor zombies only), `IsFrozen`/`IsRefusesRetreat` reads in the companion AI (P185/P219), voice playback (P218)
- [ ] 1.3.18.5 · Companion behaviour shaped by archetype (P219)
- [ ] 1.3.18.6 · Conversation and recruitment shaped by background and psychology (P220)
### [~] 1.3.19 · Street vehicles: vans, ambulance, 4x4, pickup (P202b, on P202a's kit)
- [x] 1.3.19.1 · Vans family: cargo van, ambulance, 4x4, pickup x intact/crashed/burned, LOD0-2 + UCX hulls + anchors in `assets/vehicles/` (`vans.json`); liveries in the trim atlas; imported to `/Game/Vehicles`, checks pass, ratios within 3% of refs 5 and 7
- [ ] 1.3.19.2 · Rear double doors are one island on the body mesh with a `rear_doors` hinge empty, not a separate node; split them out when doors open in game
### [x] 1.3.20 · Heavy vehicles: fire engine, city bus, 6x6 army truck + the fleet check (P202c, on P202a's kit)
- [x] 1.3.20.1 · `family_heavy.py` + `atlas_heavy.py`: 3 models x intact/crashed/burned, LOD0-2 + UCX hulls + anchors (`heavy.json`), imported to `/Game/Vehicles`, check 0 faults, ratios within 2.1% (fire engine read off ref 6)
- [x] 1.3.20.2 · Fleet row 10 types x 3 states from a 1.7 m eye: ~0.1 ms (noise level), 47 draw calls; `P202c_street_3x2.png`, `fleet_4x2.png`
- [ ] 1.3.20.3 · Nez decides whether `sedan_burned`/`sedan_crashed` and `pickup_burned` replace the old `sedan_wreck`/`pickup_wreck` cover props

### [~] 1.3.21 · Stray survivor groups: AI-only groups living in the city (SPECS 1.12)
> id: P269 | needs: P185, P186, P216 | size: M | tags: #survivors #ai #wave1
- [~] 1.3.21.1 · `UMANPCGroupSubsystem` (`AI\MANPCGroupSubsystem.h/.cpp`, tickable world subsystem, no Modes hook needed) places `MA.NPC.Groups` (default 4, clamped 0..6) groups of 2-4 at game start, after the horde seeds, in seeded districts >60 m from the spawn and 80 m apart, each member a `Dice::RollGroup` roll with a district-weighted persona, never registered in the community (TAB never selects them); spawns logged in one `NPC GROUPS placed ...` line per district. The leader (Ruler persona, then Wits) takes a new `Roam` order on the P185/P186 brain between district POIs (loot containers incl. vehicle spots, doors), searching loot through the player's path (`ALootContainer::TrySearch` + the pawn's loot roll, vehicle search noise included), opening closed doors quietly, resting, moving on; members FollowLeader on the AI leader (`SetFollowTarget` + formation-rank hint; a dead leader means nobody, never the player); groups hold and face at 20 m from the player's group and from each other (lower index proceeds); leader death promotes the first follower. Farther than 80 m from the player the brains suspend (`SetBrainSuspended`) and the group moves on a 1 Hz teleport-step timer, resuming inside 80 m; `MA.NPC.Debug 1` draws leader/goal/state - compiled, untested in game (`work/gated/weekly/P269_oc_report.md`)
  - [ ] 1.3.21.1 (rest) · Street playtest: start log line, a group over a few minutes (walk/search/rest, door creaks, vehicle noise), player approach (<20 m stop-and-face), two groups meeting, far-group movement across the 80 m line, follower combat/rescue around the AI leader; dedupe the mirrored district table by exposing `MAHordeDirectorSubsystem`'s (file-private there, outside P269's claim); talking/recruitment is P187

### [x] 1.3.22 - Survivors have names (P270, SPECS 2.17)
> id: P270 | needs: none | size: S | tags: #survivors #wave1
- [x] 1.3.22.1 - `MANames` (`Data\MANames.h/.cpp`) loads the staged `Content\Authored\Data\Names\names.json` once (built-in fallback if missing); `Dice::RollGroup` rolls each survivor a name right after sex from their own seeded stream (culture by weight, given by sex, family from the same culture, no shared family name in a group, re-rolled clash), stored on `FRolledSurvivor` (`GivenName`/`FamilyName`/`Culture`/`FullName()`, replicated with the profile); the name is the title line of the dice/TAB card (`Cards.h`), the HUD panel label (`MASurvivorHud.cpp`) and the dialogue header (companions always, strangers after Continue talking, `UI\MADialogueRadial.cpp`); `MA.Names.Sample [count]` logs seed names - compiled, untested in game (`work/gated/weekly/P270_oc_report.md`)
  - [ ] 1.3.22.1 (rest) - Nez checks in game: dice-screen names, accents/order, TAB card, HUD label, companion name at once, stranger "Stranger" then name after Continue talking, packaged game still names (staged file); stray groups roll per member (`RollGroup(MemberSeed)[0]` in `MANPCGroupSubsystem`, outside this claim) so two strays of one group can still share a family name

### [x] 1.3.23 - Build gate: doors, package, play-check (P272)
> id: P272 | needs: none | size: S | tags: #build #wave1
- [x] 1.3.23.1 - The 12-14 door/wall failures were the street layout checked against the city map: `unreal.ps1` now takes the built layout; RMB talk only with the crosshair on them, companions start at their slots and walk through their leader (`PassThroughLeader`); package `CHECK DONE: 0 failed of 68`, installed (`work\gated\P272\P272_report.md`)
  - [x] 1.3.23.1 (rest) - Companions keep up after the start fight (P372)
  - [ ] 1.3.23.1 (rest 2) - debug labels at font scale 13; no console key on ABNT2; T talk and the glovebox not tried by hand

### [x] 1.3.25 - Zombies stop hearing and tracking through walls (P282, FLASH-01/02)
> id: P282 | needs: none | size: M | tags: #zombies #ai #audio #wave1
- [x] 1.3.25.1 - FLASH-01: `UMAAcousticSubsystem::OnWorldBeginPlay` installs the gameplay indoor resolver (lighting-rig building footprints, roof-trace fallback); `UAcousticsJoinSubsystem` polls doors/windows and registers/unregisters their openings (open/broken doors, shattered panes). FLASH-02: `UMAZombieAngerProcessor::RunStep` clears `TargetActorWeak` on sight loss so pursuit falls back to `LastStimulusLocation`. `test_flash_ai` + `test_flash_audio` pass, compile succeeded; untested in play (`work/gated/weekly/P282_oc_report.md`)
  - [ ] 1.3.25.1 (rest) - In-game check: closed-building rifle shot damped outside, open/broken door or shattered window restores passage, zombie searches last-seen spot after breaking line of sight; the placed map must have the rig's `Buildings` footprints (else the roof-trace fallback runs)

### [~] 1.3.24 - Companions keep following the leader (P281)
> id: P281 | needs: P185, P186 | size: M | tags: #survivors #ai #wave1
- [~] 1.3.24.1 - `MASurvivorAIController`/`MACompanionCombatEvaluator` follow/combat fixes: re-path at most every 0.5 s (and clear the move-issued flag whenever a stop cancels the path), speed 1000 cm/s catch-up when > 8 m from the leader or the slot (sprint 800 when the leader runs), close in to ~2.4 m (arrival 55 cm -> under 3 m, P187 talk 3.2 m) when the leader stops, ignore pooled/hidden/inactive zombies (active + visible + collision), drop combat after 3 s with the target out of sight, drop ordinary combat when following > 12 m behind the leader (rescue/bandage still win), TAB hand-over resets stale combat/threat state and follows the new leader through `PassThroughLeader`, and `MA.Debug.Companions 1` logs one throttled line per companion (leader distance, state, target, action) - compiled (`Result: Succeeded`, `work/gated/weekly/P281_oc_report.md`), untested in game
  - [x] 1.3.24.1 (rest) - Following, TAB hand-over and leaving a fight played with `MA.Debug.Companions 1` in the editor's build (P372)
  - [ ] 1.3.24.1 (rest 2) - The same in the packaged game; stop and talk by hand

### [x] 1.3.26 - Python random.Random ported to C++ bit-exact (P284, RC-RNG)
> id: P284 | needs: none | size: M | tags: #world #gen #wave1
- [x] 1.3.26.1 - `FMAPyRandom` (`World/Gen/MAPyRandom.h/.cpp`): CPython 3.12 `random.Random` MT19937 with `init_by_array`, int seeds as little-endian 32-bit key words and str seeds via UTF-8 + local SHA-512 (version 2), `Random`/`GetRandBits`/`RandBelow`/`RandRange`/`RandInt`/`Choice`/`Shuffle`/`Uniform`/`Gauss` (cached next)/`ChoicesEqual`/`ChoicesWeighted`/`ChoicesCumulative`/`Sample`; `MAPyRandomCheck` commandlet replays the `tools/P242_City_WaveFour/world/pyrandom_vectors.py` vectors (7 seeds x 2000 draws) and printed `PYRANDOM OK 14000 of 14000` - compiled, no game runtime use yet (`work/gated/runtime_city/P284_report.md`)

### [x] 1.3.27 - Runtime city spawner v0: a city.json on the ground at runtime (P286, RC-SPAWN)
> id: P286 | needs: none | size: M | tags: #world #runtime #wave1
- [x] 1.3.27.1 - `FMACityLayout` (`World/Gen/MACityLayout.h/.cpp`: buildings+doors, roads, ground, plazas, farms, forest, lamps, barricades, spawn; `LoadFromJson`) and `UMACityRuntimeSubsystem` (`World/Runtime/MACityRuntime.h/.cpp`): HISM spawner with stage timings (ground, road/pavement/lot slabs, plazas, farm fields+crop rows, buildings per `/Game/CityLib/<id>/<id>`+`<id>_col` or grey footprint boxes until P287, trees per `/Game/Street/Trees/<species>/<species>` or cylinder fallback, lamp posts from engine shapes like `AMALightingRig`, barricade blockouts), console `MA.City.SpawnFromJson <path>`/`MA.City.Clear`, commandlet `MACitySpawnCheck [-in=] [-nav=0|1]`, runtime Dynamic navmesh via merged 40 m bounds and `SetBuildBounds`+`Build` behind `MA.City.RuntimeNav` (commented navmesh settings in `DefaultEngine.ini`); `models/city/city.json` seed 2611 spawned 236 buildings (455 doors, all grey boxes), 89 roads, 1174 pavements, 236 lot pads, 1 plaza, 6 farms/368 rows, 2759 trees (cylinder fallbacks, tree content absent in this build), 133 lamps, 178 barricades in ~0.6 s - compiled; untested in game, doors P291, barricade/vehicle/furniture models P290/P291 (`work/gated/runtime_city/P286_report.md`)
  - [ ] 1.3.27.1 (rest) - P287 `/Game/CityLib` meshes (then buildings draw real meshes + `_col` collision), tree content in `/Game/Street/Trees` (remove cylinder fallback check), live-game navmesh rebuild check (commandlet world has no navigation system so the Dynamic/bounded-rebuild path is compiled only), doors/furniture/barricade models in P291/P290, pavement water/coast clipping

### [x] 1.3.28 - world_roll.py ported to C++ with parity (P288, RC-WORLD)
> id: P288 | needs: P284 | size: L | tags: #world #gen #wave1
- [x] 1.3.28.1 - `MAWorldRoll` (`World/Gen/MAWorldRoll.h/.cpp`): plain structs for the exported world (grid, coast, terrain, lakes, rivers, settlements+districts, farms, POIs, roads, bridges, summary, clamped rules) and `MAWorldRoll::RollWorld` port of world_roll.roll_world (terrain, sea/beach, lakes, priority flood, rivers, forest + cleanup, settlements, districts, roads/bridges, farms, POIs) drawing from `FMAPyRandom` in Python order, own ordered-JSON rules parser (file key order preserved for types/districts/POIs/prefer), exact Python round(float, ndigit) for `r2`; `MACityWorldDump` commandlet (`-seed=N -out=<json>` or batch `-seeds=1-20 -out=<dir>`, `-rules=<path>`); `tools/P242_City_WaveFour/world/parity_world.py` compares Python vs commandlet JSON (floats 1e-6) and printed `20 of 20 seeds identical`; compiled (`work/gated/runtime_city/P288_report.md`)
  - [ ] 1.3.28.1 (rest) - P289 consumes the same world result for the runtime city layout; no game runtime use yet; rules are read from `world_rules.json` at generation time

### [x] 1.3.29 - Building library baked once for the runtime city (P285, RC-LIB)
> id: P285 | needs: none | size: M | tags: #world #buildings #wave1
- [x] 1.3.29.1 - `tools/P242_City_WaveFour/buildings/library.py` + `models/library/library.json` (66 entries from seeds 1-40: every style x use x size, civic programs school/hospital/police/military, businesses pizza/burger/supermarket/convenience, doors/shopfronts/sign blanks, footprint/lot/floors/height/roof/style/shape); `city_layout.py --library` / `make_city(seed, library=path)` library mode (nearest entry per role, per-building `library` id, storefront reconcile, default off; `quick_check.py` 6/6 pass); `tools/buildings.ps1 -Library` bakes 66 `<id>.glb` + 66 `<id>.json` sidecars (collision hulls, rooms, stairs, fire escape, 16,453 furniture items) with 3,943,592 triangles / 1,263,028 collision of 3x city budget 4,200,000 / 1,350,000: within; seed 2611 library city 78 lots, footprint distance mean 2.50 m max 7.38 m (`work/gated/runtime_city/P285_report.md`)
- [x] 1.3.29.2 - P293 civic and business exteriors: `tools/P242_City_WaveFour/buildings/civic.py` (program-driven, hooked from `exterior.build_exterior`): hospital canopy + bay + roof cross + plant, school fenced yard + canopy + window bands + clock blank, police sign + blue lamp + grilles + sally-port gate, military fence/gate/guard box/blast walls, pizza/burger dining fronts, supermarket vestibule + trolley bay, 24/7 single door + shutters; sign blanks are geometry with a UV rect (`<id>_signs`, `spec.program_blanks`); library rebaked 3,986,490 / 4,200,000 triangles, 1,260,226 / 1,350,000 collision: within; `quick_check` 6/6; `work/gated/P293/sheet_street.png`, `report.md`
  - [ ] 1.3.29.1 (rest) - P287 import into `/Game/CityLib` and P291 runtime doors/furniture/stairs/fire escapes; P289 C++ parity for library mode; no in-game check yet

### [x] 1.3.31 - Building library imported into Unreal as /Game/CityLib (P287, RC-IMPORT)
> id: P287 | needs: P285 | size: M | tags: #world #runtime #wave1
- [x] 1.3.31.1 - `tools/unreal/city_library.py` (plain-Python glb split of drawn + `-colonly` nodes with baked transforms into `<id>.glb` + two-sided `<id>_col.glb`, no Blender; Interchange import to exact `/Game/CityLib/<id>/<id>` and `<id>_col` via `_Import` + `rename_loaded_asset`, grey M_Building/M_Glass in `/Game/CityLib/Materials`, Nanite off from the start, LOD0, no Lumen cards/distance fields/fallback collision, bounds check against source glb) and `UMACityLibrary` (`World/Runtime/MACityLibrary.h/.cpp`: per id mesh/collision soft refs, footprint, spec basics, doors, stair route, fire-escape climbs/plans/hulls, rooms, links, entry room, furniture; local Unreal cm); `tools/unreal.ps1 -CityLib`, `/Game/CityLib` in `DefaultGame.ini` always-cook; full run 66 entries, 132 meshes + 2 materials + `CityLibrary` = 135 uassets, 3,263 doors, 66 stair routes, 11 fire-escape climbs/plans + 279 hulls, 3,070 rooms/3,077 links, 16,453 furniture in 697.5 s (split 35.1 s, import 653.7 s, asset 8.7 s); compiled, reload check 66/66 meshes load, LODs 1, Nanite off, `_col` complex-as-simple, all bounds ok (`work/gated/runtime_city/P287_report.md`)
  - [ ] 1.3.31.1 (rest) - P291 reads the data asset for runtime doors/furniture/stairs/fire escapes and builds fire-escape collision from `FireEscapeHulls`; P292 wires the runtime city; packaged/cook and live-game visual check not run

### [x] 1.3.30 - Library-mode city layout ported to C++ with parity (P289, RC-LAYOUT)
> id: P289 | needs: P288, P285, P286 | size: L | tags: #world #gen #wave1
- [x] 1.3.30.1 - `MACityGen` (`World/Gen/MACityGen.h/.cpp`, `MACityGenInternal.h`, `MACityGenCity.cpp`, `MACityGenCity2.cpp`, `MACityGenExport.cpp`): plain C++ port of `city_gen.py` + `city_layout.py` in library mode on top of `MAWorldRoll` (P288), picking baked library entries from `models/library/library.json` + sidecars (no spec making), filling the extended `FMACityLayout` (buildings/doors/windows/core/shopfronts/sign blanks/provision/check_door, roads, ground, plazas, farms+angled rows, forest, lamps, wave-3 lots, cover, clutter, water/land/urban polygons, military walls/gate, settlements/districts/POIs, spawn, library mode); all draws from `FMAPyRandom` in Python order, exact Python round for `_r`; `MACityLayoutDump` commandlet (`-seed=N -out=<json>` / `-seeds=1-20 -out=<dir>`, `-rules=`, `-library=`) and `tools/P242_City_WaveFour/world/parity_city.py` (Python library-mode reference vs C++ dump, numbers to 1e-6) printed `20 of 20 seeds identical` (and seed 2611 identical); seed 2611 generation `gen_ms=3322.1` (~3.3 s including world roll) - compiled (`work/gated/runtime_city/P289_report.md`)
  - [x] 1.3.30.1 (P290) - `barricades.py` ported to C++ (`World/Gen/MABarricadeGen.h/.cpp`, plain C++, `FMAPyRandom` per-kind streams, compensated `sum()`, exact Python rounding): fills `FMACityLayout.Barricades` plus the full counts/clusters/items block; `MACityBarricadeDump` commandlet (`-seed=`/`-seeds=`, `-rules=`/`-library=`) and `tools/P242_City_WaveFour/world/parity_barricades.py` printed `20 of 20 seeds identical` (barricade gen 0.12-0.63 s/seed); runtime spawner `World/Runtime/MACityBarricades` (vehicles `/Game/Vehicles`, cover `/Game/Street/Cover`, cube/cylinder blockouts like `place_barricades.py`) verified by `-run=MACityBarricadeSpawnCheck -seed=1` (165 placed: 59 real vehicle meshes, 106 blockouts) (`work/gated/runtime_city/P290_report.md`)
  - [ ] 1.3.30.1 (rest) - `MACityBarricades::Spawn` not yet swapped into `MACityRuntime::SpawnBarricades` (one call line in `MACityRuntime.cpp`, outside P292's claim; runtime blockouts + gameplay vehicle meshes cover barricades for now), city_plan PNG preview + weights_provenance hashes not ported

### [x] 1.3.32 - Runtime gameplay pieces: doors, stairs, fire escapes, furniture, loot, spawn (P291, RC-PLAY)
> id: P291 | needs: P286, P287 | size: M | tags: #world #runtime #gameplay #wave1
- [x] 1.3.32.1 - `UMACityGameplaySubsystem` (`World/Runtime/MACityGameplay.h/.cpp`): doors (`AMADoorActor` at every library door per lot, two leaves past 2.1 m; layout physics/outer doors as fallback), breakable window panes from the layout slots, `AClimbRoute` per fire-escape climb plus per-hull collision boxes (inner stair routes counted only, baked parity), furniture as HISM per prop model with lootable pieces as `ALootContainer` actors (pair mesh swap + loot table), real vehicle meshes (barricade vehicles + cover wrecks) with P267 glovebox/trunk/cargo spots attached, survivor `APlayerStart` from the layout, all with per-stage counts/times; `UMACitySubsystem` fed from the runtime layout (`SetFromRuntimeLayout`, `IsRuntimeCity`); console `MA.City.Gameplay`/`GameplayClear`, commandlet `MACityGameplayCheck` - compiled (`Result: Succeeded`); commandlet on seed 2611 legacy json printed `CITYGAMEPLAY OK buildings=236 door_slots=455 door_leaves=767 windows=0 fe_climbs=0 furniture=0 vehicles=79 vehicle_loot_spots=158 cover=0/0 spawn=1 total=2485.9 ms`; library-mode seed 2611 (237 buildings): 10716 door slots/11159 leaves, 3020 panes, 63 climbs, 1811 hull boxes, 48752 furniture (34087 searchable), 22 cover (`work/gated/runtime_city/P291_report.md`)
  - [ ] 1.3.32.1 (rest) - in-game check: door open/barge/bash, pane break/vault, fire-escape climb, inner stair walk, cabinet + car searches, spawn facing, frame time at 11k doors/34k containers; lacking vs baked: clutter, ground-glass masking, true fire-escape hull meshes, loader `world_physics` fill (outside claim), P286 vehicle blockout double-placement (one-place fix in `MACityRuntime.cpp`, outside P292's claim)

### [x] 1.3.33 - New Game rolls the city (P292, RC-NEWGAME)
> id: P292 | needs: P289, P290, P291 | size: M | tags: #world #runtime #wave1
- [x] 1.3.33.1 - city seed plumbing (`Dice::RollCitySeed` + `USurvivorGroup.CitySeed`; dice screen shows "City seed N" under the die and re-rolls it with R/die; typed on the Dev page via `MADevSpace::CitySeedOverride`/`SetCitySeed` + `MA.Dev.CitySeed`, saved `DevCitySeed`, wins over the roll; else `-MACitySeed=`, else the survivor seed); `UMACityLoaderSubsystem` + `AMACityRuntimeMode` (`World/Runtime/MACityLoader.h/.cpp`): staged build behind a progress line (Generate MACityGen -> Barricades data MABarricadeGen -> Runtime spawner incl. navmesh -> Gameplay incl. PlayerStart), the street mode's BeginPlay held until done/failed so the survivors spawn last; New Game Start loads `/Game/Maps/RuntimeCity` while `[MACity] bRuntimeCity` in DefaultGame.ini (default False; baked Street unchanged), which the loader's seed then overrides; `tools/unreal/make_runtime_city_map.py` made the empty map (lighting rig, `GameModeMapPrefixes` mode) and staged `Content/Authored/CityGen` (69 files, staged as UFS; loader prefers it, else repo defaults); `-run=MACityLoadCheck -seed=2611` printed `CITYLOADCHECK OK seed=2611 name=Valanstead buildings=237 roads=89 gen=3306.7 ms barricades=241.5 ms runtime=798.6 ms gameplay=24914.1 ms total=30343.9 ms` (237 library buildings, 11159 door leaves, 3020 panes, 79 vehicles looted, spawn placed); compiled (`work/gated/runtime_city/P292_report.md`)
  - [ ] 1.3.33.1 (rest) - in-game walkthrough untested (progress screen look/timing, survivor spawn facing, gate fade after the build, live navmesh rebuild time, zombie pathing); furniture places 0 until `/Game/Props` is imported in the build; `MACityBarricades::Spawn` swap in `MACityRuntime::SpawnBarricades` left (outside claim); packaged cook/stage not run; rerun `make_runtime_city_map.py` after library rebuilds so the staged CityGen copies stay current
- [x] 1.3.33.2 - P294 runtime city fast and playable: control after ~4 s of city work (seed 2611 was 30.3 s): doors/windows/containers stream nearest-first per frame (`UMACityGameplaySubsystem` ticks, `MA.City.GameplayBudgetMs/NearMs`), `SetActorLabel` dropped, vehicle wrecks `SetMobility(Movable)` before `SetStaticMesh`, navmesh created for the supported agent (bare RecastNavMesh failed registration); `MACityProbe` test subsystem (`-MACityProbe=<dir>`); played seeds 2611/730728/584070: street, door opens, stair climbs, fire escape reaches the roof, vehicle loot searched, navmesh paths ok after 1.5-3 min; props/cover/trees content missing, flag still off (`work/gated/P294/report.md`)

### [x] 1.3.34 - World roll FLASH-09/10/11 fixes, Python and C++ (P296, WORLD-FLASH)
> id: P296 | needs: P288, P289 | size: M | tags: #world #gen #wave1
- [x] 1.3.34.1 - FLASH-10 settlements reject any footprint sharing a cell with a placed one (suburb parent included); FLASH-11 POI labels suffix II/III/IV... until unused; FLASH-09 bridge landings must be dry, unused, off farm fields and inside the margin (nearest such cell to the middle crossing otherwise), in both `tools/P242_City_WaveFour/world/world_roll.py` and `MAWorldRoll.cpp`; `check_world` now asserts pairwise-disjoint settlements, unique POI names and no POI on a farm cell; `--check` seeds 1-10 OK, `test_flash_city` 6 pass (expected failures removed), `parity_world` 20 of 20, compile succeeded (`work/gated/weekly/P296_oc_report.md`)
  - [ ] 1.3.34.1 (rest) - `parity_city` 20 of 20 blocked by P293's in-progress `tools/P242_City_WaveFour/buildings/spec.py`/`civic.py` sign blanks (Python reference changed, C++ MACityGen not yet ported; building/road counts match all 20 seeds); rerun once P293 lands

## 1.4 · Rework: one mechanism per problem (`docs/ARCHITECTURE.md`)
### [x] 1.4.1 · Rework baseline: finished work committed, architecture page, pattern check
> id: P350 | needs: none | size: S | tags: #tooling #wave1
### [x] 1.4.2 · One interaction system for E: containers, items, doors, cars
> id: P351 | needs: P350 | size: M | tags: #ue5 #player #wave1
### [x] 1.4.3 · World kind: scope, rain and drivable cars in the city
> id: P352 | needs: P350 | size: M | tags: #ue5 #world #wave1
### [~] 1.4.4 · Sound slots, and the downloaded sounds in the game
> id: P353 | needs: P351 | size: M | tags: #ue5 #audio #wave1
### [ ] 1.4.5 · Merge Astra's layout and render branches, then the worktrees go
> id: P354 | needs: P350 | size: M | tags: #ue5 #world #wave1
### [x] 1.4.6 · Dropped packs, windows, fire escapes and talking on E
> id: P355 | needs: P351 | size: L | tags: #ue5 #player #wave1
### [ ] 1.4.7 · Forest kit from the downloaded pine forest
> id: P356 | needs: P350 | size: L | tags: #ue5 #world #wave2
### [ ] 1.4.8 · Backpack, jacket and vests worn and carried
> id: P357 | needs: P350 | size: M | tags: #ue5 #clothing #wave2
### [ ] 1.4.9 · Survivor character split into components
> id: P358 | needs: P355 | size: M | tags: #ue5 #player #wave2
### [ ] 1.4.10 · City generator and Dev as modules; the old street deleted
> id: P359 | needs: P352 | size: L | tags: #ue5 #tooling #wave2
### [~] 1.4.11 · 60 FPS pass, measured on the packaged game
> id: P360 | needs: P352 | size: L | tags: #ue5 #performance #wave2
- [x] 1.4.11.1 · Measured: where the frame goes and what to fix first (facts, Performance) (`#wave1`)
- [x] 1.4.11.2 · The switches: hidden instances out, physics tree, one physics step, clouds, light Lumen; old shadows change the look and stay out (`#wave2`)
- [~] 1.4.11.3 · The code: city parts static, stray groups only near the player and asynchronous paths are in, and play is measured again (start look 66 to 70 FPS); left: far bodies without physics bones, furniture bodies only near the player (`#wave2`)
### [ ] 1.4.12 · Zombie brain native only, the StateTree path deleted
> id: P361 | needs: P350 | size: S | tags: #ue5 #zombies #wave2
### [x] 1.4.13 · Survivors walk without sliding; companions leave the idle pose
> id: P362 | needs: P358 | size: M | tags: #ue5 #survivors #wave2
### [x] 1.4.14 · Survivor poses taken from photos with Motion: more of them, natural
> id: P363 | needs: P010 | size: L | tags: #ue5 #survivors #wave2
### [x] 1.4.15 · Camera with weight: first and third person, focus on G, close to walls and indoors
> id: P364 | needs: P350 | size: M | tags: #ue5 #player #wave2
### [x] 1.4.16 · Reload animations for the nine guns, and recoil that feels real
> id: P365 | needs: P253 | size: L | tags: #ue5 #guns #wave2
### [x] 1.4.17 · The camera reads the situation: framings for sprint, crouch, crowds, tight rooms
> id: P366 | needs: P364 | size: M | tags: #ue5 #player #wave2
### [x] 1.4.18 · Interiors: clean and wrecked surfaces, litter, five seeded looted levels
> id: P367 | needs: none | size: L | tags: #ue5 #world #wave2
### [x] 1.4.19 · Pictures of the hills and the farms
> id: P368 | needs: none | size: S | tags: #world #wave2
### [x] 1.4.20 · Farm plots: ploughed fields with dense corn, wheat and other crops
> id: P369 | needs: none | size: L | tags: #ue5 #world #wave2
### [x] 1.4.21 · City buildings, wave three: every height, more types, natural skylines, list of missing props
> id: P370 | needs: none | size: L | tags: #ue5 #world #buildings #wave2
### [x] 1.4.22 · Companions copy the player: draw, sneak, walk, run; they fight and keep up
> id: P372 | needs: P362 | size: L | tags: #ue5 #survivors #wave2
### [x] 1.4.23 · The 152 models the rooms still miss: modelled, then placed in the rooms and seen in the game
> id: P373 | needs: P370 | size: L | tags: #buildings #props #wave2
### [~] 1.4.24 · Strand hair near MetaHuman quality within the frame time: technique, styles, then into the game after the move to 5.9
> id: P374 | needs: none | size: L | tags: #ue5 #survivors #hair #wave2
### [x] 1.4.25 · The game on Unreal 5.9, and 5.8 off the disk
> id: P375 | needs: none | size: L | tags: #ue5 #tooling #wave2
### [ ] 1.4.26 · The strand hair in the game: every survivor, scalp colour, clothes, movement, within the frame time
> id: P376 | needs: P374, P375 | size: L | tags: #ue5 #survivors #hair #wave2
### [x] 1.4.27 · Epic's integrated AI tools (Unreal MCP, Toolsets) as the base of ours
> id: P377 | needs: P375 | size: L | tags: #ue5 #tooling #wave2
### [~] 1.4.28 · Layer preview: one running game from grey to the whole picture, layer by layer, with FPS and cost, as a video
> id: P378 | needs: P377 | size: L | tags: #ue5 #tooling #performance #wave1
### [~] 1.4.29 · Cheap reflections on windows, puddles and the river
> id: P379 | needs: none | size: M | tags: #ue5 #world #performance #wave1
### [~] 1.4.30 · Six zombie classes told apart by their shape, on one skeleton
> id: P380 | needs: none | size: L | tags: #zombies #characters #wave1
### [~] 1.4.31 · What the game sounds like: the map, the holes, a list of sources
> id: P381 | needs: none | size: M | tags: #sound #wave1

# 2 · Track B: R&D Lab

## 2.1 · Research sandbox, kept apart from the game
### [ ] 2.1.1 · Cloth: NeDO against the UE 5.8 ML Deformer via NNE (NeDO paused, SPECS 5.32)
> id: P195 (was S129) | needs: none | size: M | tags: #research #wave1
### [ ] 2.1.2 · MegaLights with NRC and NTC: look and cost on the laptop
> id: P196 (was S130) | needs: none | size: M | tags: #research #render #wave1
### [~] 2.1.3 · Offline TTS voice banks for survivor lines
> id: P197 (was S131) | needs: P241 | size: M | tags: #research #audio #wave1
- [x] 2.1.3.1 · 20 survivor line catalogues (m1-m10, f1-f10) with backgrounds and psychological profiles (`tools/P197_Voices_WaveOne/voices/`)
- [ ] 2.1.3.2 · Render the voice banks with the Qwen3-TTS pipeline
- [ ] 2.1.3.3 · Import the lines and play them as barks in game
