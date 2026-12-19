"""Create the translucent world-space interaction prompt and its reusable actor."""
import unreal as ue

ROOT = "/Game/Liushiji/Interaction"
assets = ue.AssetToolsHelpers.get_asset_tools()
widget = ue.load_asset(ROOT + "/WBP_VRInteractionHint")
assert widget, "Create the bound hint widget through the graph authoring tool first."
tree = ue.find_object(widget, "WidgetTree")
canvas = ue.find_object(tree, "OrderCanvas")
assert canvas


def place(obj, x, y, w, h, layer):
    slot = obj.slot
    slot.set_anchors(ue.Anchors(minimum=ue.Vector2D(0, 0), maximum=ue.Vector2D(0, 0)))
    slot.set_alignment(ue.Vector2D(0, 0))
    slot.set_position(ue.Vector2D(x, y))
    slot.set_size(ue.Vector2D(w, h))
    slot.set_z_order(layer)


for name in ("RightPanel", "RightOrderBlock", "RevenueBlock", "DebugHint"):
    obj = ue.find_object(tree, name)
    obj.set_visibility(ue.SlateVisibility.COLLAPSED)

panel = ue.find_object(tree, "LeftPanel")
panel.set_brush_color(ue.LinearColor(.018, .035, .038, .76))
place(panel, 0, 0, 480, 116, 0)

for name, size, color, y, height in (
    ("LeftOrderBlock", 28, (1, .82, .38, 1), 7, 39),
    ("MessageBlock", 30, (.97, .99, 1, 1), 49, 62),
):
    text = ue.find_object(tree, name)
    font = text.get_editor_property("font")
    font.set_editor_property("size", size)
    text.set_font(font)
    text.set_color_and_opacity(ue.SlateColor(specified_color=ue.LinearColor(*color)))
    text.set_auto_wrap_text(False)
    text.set_editor_property("justification", ue.TextJustify.CENTER)
    place(text, 12, y, 456, height, 1)

ue.BlueprintEditorLibrary.compile_blueprint(widget)
assert ue.EditorAssetLibrary.save_loaded_asset(widget, False)

bp = ue.load_asset(ROOT + "/BP_VRInteractionHint")
if not bp:
    factory = ue.BlueprintFactory()
    factory.set_editor_property("parent_class", ue.Actor)
    bp = assets.create_asset("BP_VRInteractionHint", ROOT, ue.Blueprint, factory)
subsys = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
lib = ue.SubobjectDataBlueprintFunctionLibrary
handles = subsys.k2_gather_subobject_data_for_blueprint(bp)
display = next((lib.get_object_for_blueprint(lib.get_data(h), bp) for h in handles
                if lib.get_object_for_blueprint(lib.get_data(h), bp).get_name() in
                ("HintDisplay", "HintDisplay_GEN_VARIABLE")), None)
if not display:
    handle, reason = subsys.add_new_subobject(ue.AddNewSubobjectParams(
        parent_handle=handles[0], new_class=ue.WidgetComponent, blueprint_context=bp))
    assert not str(reason), str(reason)
    subsys.rename_subobject(handle, ue.Text("HintDisplay"))
    display = lib.get_object_for_blueprint(lib.get_data(handle), bp)
display.set_editor_property("widget_class", widget.generated_class())
display.set_widget_space(ue.WidgetSpace.WORLD)
display.set_draw_size(ue.Vector2D(480, 116))
display.set_editor_property("relative_scale3d", ue.Vector(.075, .075, .075))
display.set_editor_property("pivot", ue.Vector2D(.5, .5))
display.set_editor_property("receive_hardware_input", False)
display.set_editor_property("window_focusable", False)
display.set_editor_property("redraw_time", .08)
display.set_editor_property("blend_mode", ue.WidgetBlendMode.TRANSPARENT)
display.set_two_sided(True)
display.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
display.set_visibility(False)
ue.BlueprintEditorLibrary.compile_blueprint(bp)
cdo = ue.get_default_object(bp.generated_class())
tick = cdo.get_editor_property("primary_actor_tick")
tick.set_editor_property("tick_interval", .08)
cdo.set_editor_property("primary_actor_tick", tick)
assert ue.EditorAssetLibrary.save_loaded_asset(bp, False)
result = {"widget": widget.get_path_name(), "actor": bp.get_path_name()}
