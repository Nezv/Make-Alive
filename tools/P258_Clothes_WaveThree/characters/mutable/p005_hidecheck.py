import unreal
for g in ("polo", "jeans", "boots", "overcoat"):
    for s in "FM":
        sm = unreal.load_asset("/Game/Authored/Characters/Mutable/Wave3_M1/SM_hide_%s_%s" % (g, s))
        b = sm.get_bounds()
        n = sm.get_num_triangles(0) if hasattr(sm, "get_num_triangles") else unreal.EditorStaticMeshLibrary.get_number_verts(sm, 0)
        unreal.log("HIDECHK %s_%s origin=(%.1f,%.1f,%.1f) ext=(%.1f,%.1f,%.1f) n=%s nanite=%s" % (g, s, b.origin.x, b.origin.y, b.origin.z, b.box_extent.x, b.box_extent.y, b.box_extent.z, n, sm.get_editor_property("nanite_settings").enabled))
