"""Run in the Unreal Editor: create the reusable hanging order ticket assets."""
import unreal

ROOT = "/Game/Liushiji/Orders"
tools = unreal.AssetToolsHelpers.get_asset_tools()
ticket_path = ROOT + "/WBP_OrderTicket"
ticket = unreal.load_asset(ticket_path)
if not ticket:
    ticket = unreal.EditorAssetLibrary.duplicate_asset(ROOT + "/WBP_TwoQueueOrders", ticket_path)
assert ticket
tree = unreal.find_object(ticket, "WidgetTree")
canvas = unreal.find_object(tree, "OrderCanvas")
assert canvas

def place(widget, x, y, width, height, z=0):
    slot = widget.slot
    if not isinstance(slot, unreal.CanvasPanelSlot):
        slot = canvas.add_child_to_canvas(widget)
    slot.set_anchors(unreal.Anchors(minimum=unreal.Vector2D(0,0), maximum=unreal.Vector2D(0,0)))
    slot.set_alignment(unreal.Vector2D(0, 0))
    slot.set_position(unreal.Vector2D(x, y))
    slot.set_size(unreal.Vector2D(width, height))
    slot.set_z_order(z)
    return widget

def border(name, color, x, y, w, h, z=0):
    obj = unreal.find_object(tree, name) or unreal.new_object(unreal.Border, outer=tree, name=name)
    obj.set_brush_color(unreal.LinearColor(*color))
    return place(obj, x, y, w, h, z)

def label(name, text, size, x, y, w, h, color=(.10, .085, .06, 1)):
    obj = unreal.find_object(tree, name) or unreal.new_object(unreal.TextBlock, outer=tree, name=name)
    obj.set_text(unreal.Text(text))
    font = obj.get_editor_property("font")
    font.set_editor_property("size", size)
    obj.set_font(font)
    obj.set_color_and_opacity(unreal.SlateColor(specified_color=unreal.LinearColor(*color)))
    return place(obj, x, y, w, h, 3)

# Keep the original property bindings intact, but show just one receipt per widget.
for name in ["RightPanel", "RightOrderBlock", "RevenueBlock", "MessageBlock", "DebugHint"]:
    unreal.find_object(tree, name).set_visibility(unreal.SlateVisibility.COLLAPSED)
    unreal.find_object(tree, name).slot.set_position(unreal.Vector2D(-5000,-5000))
paper = unreal.find_object(tree, "LeftPanel")
paper.set_brush_color(unreal.LinearColor(.96, .935, .845, 1))
place(paper, 18, 24, 444, 730, 0)
border("PaperTopFold", (.86, .83, .72, 1), 18, 24, 444, 16, 1)
border("PaperLeftEdge", (.88, .85, .75, 1), 18, 40, 2, 714, 1)
border("PaperRightEdge", (.88, .85, .75, 1), 460, 40, 2, 714, 1)
for i in range(16):
    tooth = border("PaperTooth_%02d" % i, (.96, .935, .845, 1), 23+i*27, 742, 20, 20, 1)
    tooth.set_render_transform_angle(45)
label("TicketBrand", "留 食 记", 38, 50, 56, 380, 56)
label("TicketSubtitle", "早 餐 出 餐 单", 19, 52, 112, 380, 36, (.32, .29, .23, 1))
label("TicketHeaderLine", "--------------------------------", 18, 48, 157, 400, 30, (.42, .38, .30, 1))
main = unreal.find_object(tree, "LeftOrderBlock")
font = main.get_editor_property("font")
font.set_editor_property("size", 30)
main.set_font(font)
main.set_color_and_opacity(unreal.SlateColor(specified_color=unreal.LinearColor(.075,.065,.045,1)))
main.set_auto_wrap_text(False)
main.set_editor_property("line_height_percentage", 1.1)
place(main, 52, 198, 388, 440, 3)
label("TicketFooterLine", "--------------------------------", 18, 48, 654, 400, 30, (.42,.38,.30,1))
label("TicketFooter", "正确提交后 · 自动生成下一单", 17, 52, 697, 390, 34, (.32,.29,.23,1))
unreal.BlueprintEditorLibrary.compile_blueprint(ticket)
cdo = unreal.get_default_object(ticket.generated_class())
cdo.set_editor_property("LeftText", unreal.Text("订单1\n流水号 #1\n\n豆浆 × 0\n煎饼 × 0\n\n制作中"))
unreal.EditorAssetLibrary.save_loaded_asset(ticket, False)

def material(name, color, metallic=0):
    path = ROOT + "/" + name
    mat = unreal.load_asset(path)
    if mat:
        return mat
    mat = tools.create_asset(name, ROOT, unreal.Material, unreal.MaterialFactoryNew())
    base = unreal.MaterialEditingLibrary.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, 0)
    base.set_editor_property("constant", unreal.LinearColor(*color,1))
    unreal.MaterialEditingLibrary.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    for prop, value in [(unreal.MaterialProperty.MP_METALLIC, metallic), (unreal.MaterialProperty.MP_ROUGHNESS, .65)]:
        expr = unreal.MaterialEditingLibrary.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 160)
        expr.set_editor_property("r", value)
        unreal.MaterialEditingLibrary.connect_material_property(expr, "", prop)
    unreal.MaterialEditingLibrary.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat, False)
    return mat

paper_mat = material("M_OrderPaper", (.86,.82,.70))
clip_mat = material("M_OrderClip", (.10,.12,.115), .7)
bp_path = ROOT + "/BP_OrderTicket"
bp = unreal.load_asset(bp_path)
if not bp:
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", unreal.Actor)
    bp = tools.create_asset("BP_OrderTicket", ROOT, unreal.Blueprint, factory)
subsys = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
lib = unreal.SubobjectDataBlueprintFunctionLibrary
handles = subsys.k2_gather_subobject_data_for_blueprint(bp)

def component(name, cls):
    for handle in subsys.k2_gather_subobject_data_for_blueprint(bp):
        data = lib.get_data(handle)
        obj = lib.get_object_for_blueprint(data, bp)
        if obj and obj.get_name() in [name, name+"_GEN_VARIABLE"]:
            return obj
    handle, reason = subsys.add_new_subobject(unreal.AddNewSubobjectParams(
        parent_handle=handles[0], new_class=cls, blueprint_context=bp))
    assert not str(reason), str(reason)
    subsys.rename_subobject(handle, unreal.Text(name))
    return lib.get_object_for_blueprint(lib.get_data(handle), bp)

display = component("TicketDisplay", unreal.WidgetComponent)
display.set_editor_property("widget_class", ticket.generated_class())
display.set_widget_space(unreal.WidgetSpace.WORLD)
display.set_draw_size(unreal.Vector2D(480, 800))
display.set_editor_property("pivot", unreal.Vector2D(.5, 0))
display.set_editor_property("relative_location", unreal.Vector(.16, 0, -1.0))
display.set_editor_property("relative_scale3d", unreal.Vector(.055,.055,.055))
display.set_editor_property("receive_hardware_input", False)
display.set_editor_property("window_focusable", False)
display.set_editor_property("redraw_time", .1)
display.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
cube = unreal.load_asset("/Engine/BasicShapes/Cube")
for name, loc, scale, mat in [
    ("PaperBacking", unreal.Vector(-.08,0,-22.3), unreal.Vector(.0015,.2442,.4015), paper_mat),
    ("ClipJaw", unreal.Vector(.75,0,-.5), unreal.Vector(.018,.075,.028), clip_mat),
    ("ClipHook", unreal.Vector(-.15,0,1.25), unreal.Vector(.018,.045,.018), clip_mat),
]:
    comp = component(name, unreal.StaticMeshComponent)
    comp.set_static_mesh(cube)
    comp.set_material(0, mat)
    comp.set_editor_property("relative_location", loc)
    comp.set_editor_property("relative_scale3d", scale)
    comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
unreal.EditorAssetLibrary.save_loaded_asset(bp, False)
result = {"ticket_widget":ticket.get_path_name(),"ticket_actor":bp.get_path_name(),
    "components":[str(lib.get_object_for_blueprint(lib.get_data(h),bp)) for h in subsys.k2_gather_subobject_data_for_blueprint(bp)]}
