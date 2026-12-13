"""Wire the two receipt clocks to order patience and animate their widgets."""
from author_paper_orders import TICKET, compile_bp, refresh, resolve_displays
from graph_tools import Graph, SYS, request


WIDGET = TICKET.split(".")[0]
UMG_WIDGET = "/Script/UMG.Widget"
UMG_IMAGE = "/Script/UMG.Image"
CLOCK_STROKES = ("ClockRim", "ClockLeftBell", "ClockRightBell", "ClockLeftFoot", "ClockRightFoot",
                 "ClockMinuteHand", "ClockHourHand")


def editor(action, **params):
    result = request(dict(blueprint=WIDGET, action=action, **params))
    if result.get("success") is False:
        raise RuntimeError(result)
    return result


def prepare():
    editor("expose_widgets", widgets=["CountdownClock", "ClockDigits", *CLOCK_STROKES])
    snapshot = editor("inspect")
    variables = {v["name"] for v in snapshot["variables"]}
    functions = {g["name"] for g in snapshot["graphs"]}
    operations = []
    if "CountdownMotion" not in variables:
        operations.append(dict(op="variable", name="CountdownMotion", type="int", value="0"))
    phase_type = dict(type="real", subcategory="double")
    if "CountdownPhaseOffset" not in variables:
        operations.append(dict(op="variable", name="CountdownPhaseOffset", value="0", **phase_type))
    if "SetCountdownClock" not in functions:
        inputs = [dict(name="DisplayTime", type="text"), dict(name="Mode", type="int"),
                  dict(name="PhaseOffset", **phase_type)]
        operations.append(dict(op="create_function", name="SetCountdownClock", inputs=inputs))
    if "AnimateCountdownClock" not in functions:
        operations.append(dict(op="create_function", name="AnimateCountdownClock", inputs=[]))
    if operations:
        editor("edit", operations=operations)
    editor("compile")


def save_graph(g):
    editor("edit", operations=[dict(op="clear_function", name=g.name), *g.ops])


def update_graph():
    g = Graph("SetCountdownClock")
    current = g.name + "::entry"
    for name, argument in (("CountdownMotion", "Mode"), ("CountdownPhaseOffset", "PhaseOffset")):
        node = g.set(name, g.arg(argument))
        g.chain(current, node)
        current = node

    # 0: paid and frozen, 1: breathing, 2: ringing, 3: expired and frozen.
    alert = g.pure("GreaterEqual_IntInt", A=g.arg("Mode"), B=2)

    def color(rgb):
        return g.pure("MakeColor", R=rgb[0], G=rgb[1], B=rgb[2], A=1)

    tint = g.pure("SelectColor", A=color((.68, .034, .022)), B=color((.027, .022, .018)), bPickA=alert)
    for name in CLOCK_STROKES:
        node = g.call("SetColorAndOpacity", UMG_IMAGE, InColorAndOpacity=tint)
        g.put(node, "self", g.get(name))
        g.chain(current, node)
        current = node

    needs_digits, _ = g.branch(g.pure("Greater_IntInt", A=g.arg("Mode"), B=0), current)
    label = g.call("SetText", "/Script/UMG.TextBlock", InText=g.arg("DisplayTime"))
    g.put(label, "self", g.get("ClockDigits"))
    g.chain(needs_digits, label)
    save_graph(g)


def motion_graph():
    g = Graph("AnimateCountdownClock")
    mode = g.get("CountdownMotion")
    breathe = g.pure("EqualEqual_IntInt", A=mode, B=1)
    ring = g.pure("EqualEqual_IntInt", A=mode, B=2)
    now = g.pure("GetGameTimeInSeconds", SYS)

    def wave(frequency, amplitude):
        cycle = g.pure("Multiply_DoubleDouble", A=now, B=frequency)
        phase = g.pure("Add_DoubleDouble", A=cycle, B=g.get("CountdownPhaseOffset"))
        return g.pure("Multiply_DoubleDouble", A=g.pure("Sin", A=phase), B=amplitude)

    def when_ringing(value, resting=0):
        return g.pure("SelectFloat", A=value, B=resting, bPickA=ring)

    def vector(x, y):
        return g.pure("MakeVector2D", X=x, Y=y)

    normal_scale = g.pure("Add_DoubleDouble", A=1, B=wave(3.9, .045))
    urgent_scale = g.pure("Add_DoubleDouble", A=1.03, B=wave(12, .025))
    scale = when_ringing(urgent_scale, g.pure("SelectFloat", A=normal_scale, B=1, bPickA=breathe))
    angle = when_ringing(g.pure("Add_DoubleDouble", A=wave(48, 9), B=wave(32, 3)))
    offset = vector(when_ringing(wave(58, 12)), when_ringing(wave(37, 5)))

    current = g.name + "::entry"
    clock = g.get("CountdownClock")
    for function, pin, value in (
        ("SetRenderScale", "Scale", vector(scale, scale)),
        ("SetRenderTransformAngle", "Angle", angle),
        ("SetRenderTranslation", "Translation", offset),
    ):
        node = g.call(function, UMG_WIDGET, **{pin: value})
        g.put(node, "self", clock)
        g.chain(current, node)
        current = node
    save_graph(g)


def connect_tick():
    event_graph = next(g for g in editor("inspect")["graphs"] if g["name"] == "EventGraph")
    if any(n.get("function") == "AnimateCountdownClock" for n in event_graph["nodes"]):
        return
    g = Graph("EventGraph")
    tick = g.add("event", event="Tick", x=0, y=560)
    motion = g.add("call", function="AnimateCountdownClock", **{"class": "self"}, x=320, y=560)
    g.chain(tick, motion)
    editor("edit", operations=g.ops)


if __name__ == "__main__":
    prepare()
    update_graph()
    motion_graph()
    connect_tick()
    print(editor("compile"), flush=True)
    refresh()
    resolve_displays()
    compile_bp()
