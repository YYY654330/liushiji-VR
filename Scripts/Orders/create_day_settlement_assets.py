"""Create the settlement widget and the persistent business-history SaveGame class."""
import unreal as ue

ROOT = "/Game/Liushiji/Orders"
LIB = ue.EditorAssetLibrary
ASSETS = ue.AssetToolsHelpers.get_asset_tools()

save = ue.load_asset(ROOT + "/BP_BusinessHistorySave")
if not save:
    factory = ue.BlueprintFactory()
    factory.set_editor_property("parent_class", ue.SaveGame)
    save = ASSETS.create_asset("BP_BusinessHistorySave", ROOT, ue.Blueprint, factory)
    assert save
    ue.BlueprintEditorLibrary.compile_blueprint(save)
    assert LIB.save_loaded_asset(save, False)

# Reuse the home screen's two working UMG click delegates and native VR cursor support.
widget = ue.load_asset(ROOT + "/WBP_DaySettlement")
if not widget:
    widget = LIB.duplicate_asset("/Game/Wu/MainMenu/UI/WBP_LSJ_Home", ROOT + "/WBP_DaySettlement")
assert widget
tree = ue.find_object(widget, "WidgetTree")
canvas = ue.find_object(tree, "HomeButtonCanvas")
widget.modify()
tree.modify()


def place(obj, x, y, w, h, layer=0):
    if obj.get_parent() != canvas:
        obj.remove_from_parent()
        slot = canvas.add_child_to_canvas(obj)
    else:
        slot = obj.slot
    slot.set_anchors(ue.Anchors(minimum=ue.Vector2D(.5, .5), maximum=ue.Vector2D(.5, .5)))
    slot.set_alignment(ue.Vector2D(0, 0))
    slot.set_position(ue.Vector2D(x, y))
    slot.set_size(ue.Vector2D(w, h))
    slot.set_z_order(layer)


def obj(kind, name):
    return ue.find_object(tree, name) or ue.new_object(kind, outer=tree, name=name)


def color(value):
    return ue.LinearColor(*value)


def panel(name, value, x, y, w, h, layer=0):
    view = obj(ue.Border, name)
    view.set_brush_color(color(value))
    place(view, x, y, w, h, layer)
    return view


def text(name, value, size, x, y, w, h, tint=(.94,.94,.88,1), right=False):
    view = obj(ue.TextBlock, name)
    view.set_text(ue.Text(value))
    font = view.get_editor_property("font")
    font.set_editor_property("size", size)
    view.set_font(font)
    view.set_color_and_opacity(ue.SlateColor(specified_color=color(tint)))
    view.set_editor_property("justification", ue.TextJustify.RIGHT if right else ue.TextJustify.LEFT)
    view.set_auto_wrap_text(False)
    view.set_visibility(ue.SlateVisibility.HIT_TEST_INVISIBLE)
    place(view, x, y, w, h, 2)
    return view


panel("SettlementBackground", (.035,.065,.06,.98), -250,-250,500,500)
panel("AccentLine", (.80,.58,.25,1), -250,-250,500,5,1)
text("SettlementTitle", "营业结算", 34, -215,-226,430,48, (.97,.86,.62,1))
panel("RevenueCard", (.10,.15,.12,1), -216,-160,432,104,1)
text("DailyLabel", "当日营业额", 20, -198,-150,240,30)
text("DailyValue", "¥ 0", 43, -198,-122,397,53, (1,.80,.38,1), True)

for key, label, y in (("Successful", "成功交付订单", -39),
                      ("TimedOut", "超时订单", 2),
                      ("Unfinished", "关店未完成订单", 43)):
    text(key+"Label", label, 22, -214,y,320,32)
    text(key+"Value", "0 单", 22, 90,y,124,32, (.97,.86,.62,1), True)

panel("TotalDivider", (.28,.32,.26,1), -216,83,432,2,1)
text("TotalLabel", "历史累计营业额", 20, -214,95,280,29)
text("TotalValue", "¥ 0", 27, 50,90,164,35, (1,.80,.38,1), True)
text("SaveStatus", "累计营业额已保存", 15, -214,134,428,25, (.75,.85,.72,1))


def button(name, caption, x, primary):
    view = ue.find_object(tree, name)
    assert view
    view.set_visibility(ue.SlateVisibility.VISIBLE)
    view.clear_children()
    label = obj(ue.TextBlock, name+"Caption")
    label.set_text(ue.Text(caption))
    font = label.get_editor_property("font")
    font.set_editor_property("size", 22)
    label.set_font(font)
    label.set_color_and_opacity(ue.SlateColor(specified_color=color((.06,.09,.065,1) if primary else (.94,.94,.88,1))))
    label.set_editor_property("justification", ue.TextJustify.CENTER)
    label.set_visibility(ue.SlateVisibility.HIT_TEST_INVISIBLE)
    view.add_child(label)
    style = view.get_editor_property("widget_style")
    tones = ((.91,.73,.37,1), (1,.85,.49,1), (.76,.56,.27,1)) if primary else (
             (.18,.27,.23,1), (.26,.39,.32,1), (.10,.18,.14,1))
    for field, tone in zip(("normal", "hovered", "pressed"), tones):
        brush = ue.SlateBrush()
        brush.set_editor_property("draw_as", ue.SlateBrushDrawType.ROUNDED_BOX)
        brush.set_editor_property("tint_color", ue.SlateColor(specified_color=color(tone)))
        outline = brush.get_editor_property("outline_settings")
        outline.set_editor_property("rounding_type", ue.SlateBrushRoundingType.FIXED_RADIUS)
        outline.set_editor_property("corner_radii", ue.Vector4(7,7,7,7))
        brush.set_editor_property("outline_settings", outline)
        style.set_editor_property(field, brush)
    view.set_style(style)
    place(view, x,172,208,50,3)


button("HomeStart", "重新营业", -216, True)
button("HomeQuit", "返回主菜单", 8, False)
ue.find_object(tree, "HomeTutorial").set_visibility(ue.SlateVisibility.COLLAPSED)
# author_day_settlement.py registers the new widget GUIDs before compiling
# and saves the complete widget with its click handlers.
result = {"widget": widget.get_path_name(), "save_game": save.get_path_name()}
