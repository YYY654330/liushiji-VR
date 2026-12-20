"""Configure the world-space progress panel shared by both steamers."""
import unreal as ue

ROOT = "/Game/Liushiji/Breakfast"
widget = ue.load_asset(ROOT + "/WBP_SteamProgress")
tree = ue.find_object(widget, "WidgetTree")
canvas = ue.find_object(tree, "OrderCanvas")
assert canvas


def place(child, x, y, width, height, layer=0):
    if child.get_parent() != canvas:
        child.remove_from_parent()
        slot = canvas.add_child_to_canvas(child)
    else:
        slot = child.slot
    slot.set_anchors(ue.Anchors(minimum=ue.Vector2D(0, 0), maximum=ue.Vector2D(0, 0)))
    slot.set_position(ue.Vector2D(x, y))
    slot.set_size(ue.Vector2D(width, height))
    slot.set_z_order(layer)


widget.modify()
tree.modify()
for name in ("RightPanel", "LeftOrderBlock", "RightOrderBlock", "RevenueBlock", "MessageBlock", "DebugHint"):
    ue.find_object(tree, name).set_visibility(ue.SlateVisibility.COLLAPSED)

panel = ue.find_object(tree, "LeftPanel")
panel.set_brush_color(ue.LinearColor(.018, .035, .038, .85))
place(panel, 0, 0, 400, 106)

label = ue.find_object(tree, "SteamStatus") or ue.new_object(ue.TextBlock, outer=tree, name="SteamStatus")
font = label.get_editor_property("font")
font.set_editor_property("size", 32)
label.set_font(font)
label.set_color_and_opacity(ue.SlateColor(specified_color=ue.LinearColor(.98, .98, .93, 1)))
label.set_editor_property("justification", ue.TextJustify.CENTER)
label.set_text(ue.Text("蒸制中"))
place(label, 8, 3, 384, 50, 1)

bar = ue.find_object(tree, "SteamBar") or ue.new_object(ue.ProgressBar, outer=tree, name="SteamBar")
bar.set_percent(0)
bar.set_fill_color_and_opacity(ue.LinearColor(.95, .65, .18, 1))
place(bar, 16, 60, 368, 32, 1)
ue.BlueprintEditorLibrary.compile_blueprint(widget)
assert ue.EditorAssetLibrary.save_loaded_asset(widget, False)

bp = ue.load_asset(ROOT + "/BP_Steamer")
subsys = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
lib = ue.SubobjectDataBlueprintFunctionLibrary
handles = subsys.k2_gather_subobject_data_for_blueprint(bp)
display = next((lib.get_object_for_blueprint(lib.get_data(h), bp) for h in handles
                if lib.get_object_for_blueprint(lib.get_data(h), bp).get_name() in
                ("SteamProgressDisplay", "SteamProgressDisplay_GEN_VARIABLE")), None)
if not display:
    root = next(h for h in handles if lib.get_object_for_blueprint(lib.get_data(h), bp).get_name() in
                ("DefaultSceneRoot", "DefaultSceneRoot_GEN_VARIABLE"))
    handle, reason = subsys.add_new_subobject(ue.AddNewSubobjectParams(
        parent_handle=root, new_class=ue.WidgetComponent, blueprint_context=bp))
    assert not str(reason), str(reason)
    subsys.rename_subobject(handle, ue.Text("SteamProgressDisplay"))
    display = lib.get_object_for_blueprint(lib.get_data(handle), bp)
display.set_editor_property("widget_class", widget.generated_class())
display.set_widget_space(ue.WidgetSpace.WORLD)
display.set_draw_size(ue.Vector2D(400, 106))
display.set_editor_property("relative_location", ue.Vector(0, 0, 45))
display.set_editor_property("relative_rotation", ue.Rotator(0, 0, 90))
display.set_absolute(False, False, True)
display.set_editor_property("relative_scale3d", ue.Vector(.075, .075, .075))
display.set_editor_property("pivot", ue.Vector2D(.5, .5))
display.set_editor_property("receive_hardware_input", False)
display.set_editor_property("window_focusable", False)
display.set_editor_property("redraw_time", .06)
display.set_editor_property("blend_mode", ue.WidgetBlendMode.TRANSPARENT)
display.set_two_sided(True)
display.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
display.set_visibility(False)
ue.BlueprintEditorLibrary.compile_blueprint(bp)
assert ue.EditorAssetLibrary.save_loaded_asset(bp, False)

ticket = ue.load_asset("/Game/Liushiji/Orders/WBP_OrderTicket")
digits = ue.find_object(ue.find_object(ticket, "WidgetTree"), "ClockDigits")
digits.set_text(ue.Text("04:00"))
ue.BlueprintEditorLibrary.compile_blueprint(ticket)
assert ue.EditorAssetLibrary.save_loaded_asset(ticket, False)
