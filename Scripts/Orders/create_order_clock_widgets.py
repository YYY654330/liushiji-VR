"""Build the alarm clock and fit the receipt text around it in WBP_OrderTicket."""
import unreal


asset = unreal.load_asset("/Game/Liushiji/Orders/WBP_OrderTicket")
tree = unreal.find_object(asset, "WidgetTree")
canvas = unreal.find_object(tree, "OrderCanvas")
asset.modify()
tree.modify()


def widget(kind, name):
    return unreal.find_object(tree, name) or unreal.new_object(kind, outer=tree, name=name)


def place(parent, child, x, y, width, height, layer=0):
    if child.get_parent() != parent:
        child.remove_from_parent()
        slot = parent.add_child_to_canvas(child)
    else:
        slot = child.slot
    slot.set_anchors(unreal.Anchors(minimum=unreal.Vector2D(0, 0), maximum=unreal.Vector2D(0, 0)))
    slot.set_alignment(unreal.Vector2D(0, 0))
    slot.set_position(unreal.Vector2D(x, y))
    slot.set_size(unreal.Vector2D(width, height))
    slot.set_z_order(layer)


def rounded(name, x, y, w, h, radius, color, layer=0, angle=0):
    shape = widget(unreal.Image, name)
    brush = unreal.SlateBrush()
    brush.set_editor_property("draw_as", unreal.SlateBrushDrawType.ROUNDED_BOX)
    outline = brush.get_editor_property("outline_settings")
    outline.set_editor_property("rounding_type", unreal.SlateBrushRoundingType.FIXED_RADIUS)
    outline.set_editor_property("corner_radii", unreal.Vector4(radius, radius, radius, radius))
    brush.set_editor_property("outline_settings", outline)
    shape.set_brush(brush)
    shape.set_color_and_opacity(unreal.LinearColor(*color, 1))
    shape.set_render_transform_angle(angle)
    place(clock, shape, x, y, w, h, layer)


body = unreal.find_object(tree, "LeftOrderBlock")
body_font = body.get_editor_property("font")
body_font.set_editor_property("size", 35)
body.set_font(body_font)
body.set_editor_property("line_height_percentage", 1.08)
place(canvas, body, 52, 192, 382, 306, 3)

for name in ("TicketFooter", "TicketFooterLine"):
    unreal.find_object(tree, name).set_visibility(unreal.SlateVisibility.COLLAPSED)

clock = widget(unreal.CanvasPanel, "CountdownClock")
clock.set_visibility(unreal.SlateVisibility.HIT_TEST_INVISIBLE)
clock.set_render_transform_pivot(unreal.Vector2D(.5, .57))
place(canvas, clock, 53, 551, 374, 165, 5)

for name in ("ClockTopButton", "ClockShadow"):
    retired = unreal.find_object(tree, name)
    if retired:
        retired.remove_from_parent()

ink = (.027, .022, .018)
paper = unreal.find_object(tree, "LeftPanel").get_editor_property("brush_color")
rounded("ClockLeftBell", 13, 23, 38, 12, 6, ink, angle=-37)
rounded("ClockRightBell", 91, 23, 38, 12, 6, ink, angle=37)
rounded("ClockLeftFoot", 23, 121, 29, 11, 5, ink, angle=-50)
rounded("ClockRightFoot", 90, 121, 29, 11, 5, ink, angle=50)
rounded("ClockRim", 20, 33, 102, 102, 51, ink, layer=1)
rounded("ClockFace", 31, 44, 80, 80, 40, (paper.r, paper.g, paper.b), layer=2)
rounded("ClockMinuteHand", 66, 58, 10, 31, 5, ink, layer=3)
rounded("ClockHourHand", 68, 83, 27, 10, 5, ink, layer=3, angle=26)

digits = widget(unreal.TextBlock, "ClockDigits")
digits.set_text(unreal.Text("01:00"))
digits.set_editor_property("justification", unreal.TextJustify.CENTER)
digits.set_color_and_opacity(unreal.SlateColor(specified_color=unreal.LinearColor(*ink, 1)))
font = digits.get_editor_property("font")
font.set_editor_property("size", 83)
font.set_editor_property("typeface_font_name", unreal.Name("Bold"))
font.set_editor_property("letter_spacing", 18)
font.set_editor_property("force_monospaced", True)
font.set_editor_property("monospaced_width", .58)
digits.set_font(font)
place(clock, digits, 132, 29, 242, 112, 4)

result = {"widget": asset.get_path_name(), "clock_layers": clock.get_children_count()}
