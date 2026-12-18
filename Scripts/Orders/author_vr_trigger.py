"""Feed the mapped XR index-curl actions into kitchen tools and serving bells."""
from author_serving_trays import GAMEPLAY, TrayGraph
from graph_tools import Ref, request


PAWN = "/Game/XRFramework/Blueprints/BP_XRPawn"
PAWN_CLASS = PAWN + ".BP_XRPawn_C"
SIDES = ("Left", "Right")
CONTROLLER = "/Script/Engine.PlayerController"
TRIGGER_KEYS = ("OculusTouch", "PICO", "ValveIndex", "Vive", "MixedReality")
REFRESH = "RefreshVRTriggerSamples"
BREAKFAST = "/Game/Liushiji/Breakfast"
TOOLS = {
    f"{BREAKFAST}/BP_CongeeLadle": ("ReadTrigger",),
    f"{BREAKFAST}/BP_DimSumTongs": ("ReadTrigger",),
    f"{BREAKFAST}/BP_FoodContainer": ("WatchSpatula",),
    f"{BREAKFAST}/BP_PrepTray": ("ReadTrigger",),
    f"{BREAKFAST}/Youtiao/BP_FryTongs": ("ReadTrigger",),
    "/Game/Liushiji/Pancake/BP_PancakeGriddle": ("UpdateInput", "UpdateLadleInput"),
    "/Game/Liushiji/Orders/BP_ServingBell": ("PollBellHand",),
}


def editor(path, action, **args):
    result = request(dict(blueprint=path, action=action, **args))
    if result.get("success") is False:
        raise RuntimeError(result)
    return result


def value_name(side):
    return f"VRTrigger{side}Value"


def sample_name(side):
    return f"VRTrigger{side}Sample"


def record_name(side):
    return f"RecordVRTrigger{side}"


def prepare(path, variables, functions):
    snapshot = editor(path, "inspect")
    names = {v["name"] for v in snapshot["variables"]}
    graphs = {g["name"] for g in snapshot["graphs"]}
    operations = [
        dict(op="variable", name=name, type="real", subcategory="double", value="0")
        for name in variables if name not in names
    ]
    operations.extend(
        dict(op="create_function", name=name, inputs=inputs)
        for name, inputs in functions.items() if name not in graphs
    )
    if operations:
        editor(path, "edit", operations=operations)
        editor(path, "compile")


def node_pin(node, name):
    return next(p for p in node["pins"] if p["name"] == name)


def insert_after(g, node, pin_name, call):
    links = node_pin(node, pin_name)["links"]
    if links:
        g.ops.append(dict(op="break", node=node["id"], pin=pin_name))
    g.chain(Ref(node["id"], pin_name), call)
    for link in links:
        g.put(link["node"], link["pin"], Ref(call, "then"))


def reconnect_value(g, links, value):
    for link in links:
        g.put(link["node"], link["pin"], value)


def author_pawn():
    strength = dict(name="Strength", type="real", subcategory="double")
    prepare(PAWN, [value_name(side) for side in SIDES],
            {record_name(side): [strength] for side in SIDES})
    for side in SIDES:
        g = TrayGraph(record_name(side))
        g.assign(g.name + "::entry", value_name(side),
                 g.pure("FClamp", Value=g.arg("Strength"), Min=0, Max=1))
        editor(PAWN, "edit", operations=[dict(op="clear_function", name=g.name), *g.ops])

    nodes = next(g["nodes"] for g in editor(PAWN, "inspect")["graphs"] if g["name"] == "EventGraph")
    by_id = {node["id"]: node for node in nodes}
    g = TrayGraph("EventGraph")
    for side in SIDES:
        event, = [node for node in nodes if node["title"].endswith(f"IA_Hand_IndexCurl_{side}")]
        for callback in ("Triggered", "Completed", "Canceled"):
            if any(by_id[link["node"]].get("function") == record_name(side)
                   for link in node_pin(event, callback)["links"]):
                continue
            value = Ref(event["id"], "ActionValue") if callback == "Triggered" else 0
            call = g.call(record_name(side), Strength=value)
            insert_after(g, event, callback, call)
    if g.ops:
        editor(PAWN, "edit", operations=g.ops)
    editor(PAWN, "compile")


def author_central_trigger():
    """Keep the main branch's hand selection and include local event samples and controller axes."""
    graph = next((g for g in editor(PAWN, "inspect")["graphs"]
                  if g["name"] == "GetToolTriggerValue"), None)
    if graph is None:
        return
    nodes = graph["nodes"]
    g = TrayGraph(graph["name"])
    controller = g.pure("GetPlayerController", GAMEPLAY, PlayerIndex=0)
    for side in SIDES:
        if any(n.get("title") == f"Get {value_name(side)}" for n in nodes):
            continue
        action, = [node for node in nodes if node["title"].endswith(f"IA_Hand_IndexCurl_{side}")]
        original = node_pin(action, "ReturnValue")["links"]
        assert original, side
        g.ops.append(dict(op="break", node=action["id"], pin="ReturnValue"))
        combined = g.pure("FMax", A=Ref(action["id"], "ReturnValue"), B=g.get(value_name(side)))
        for key in TRIGGER_KEYS:
            raw = g.pure("GetInputAnalogKeyState", CONTROLLER, self=controller,
                         Key=f"{key}_{side}_Trigger_Axis")
            combined = g.pure("FMax", A=combined, B=raw)
        reconnect_value(g, original, g.pure("FClamp", Value=combined, Min=0, Max=1))
    if any(op["op"] == "break" for op in g.ops):
        editor(PAWN, "edit", operations=g.ops)
        editor(PAWN, "compile")


def author_refresh(path):
    prepare(path, [sample_name(side) for side in SIDES], {REFRESH: []})
    g = TrayGraph(REFRESH)
    previous = g.name + "::entry"
    for side in SIDES:
        previous = g.assign(previous, sample_name(side), 0)
    pawn = g.add("cast", **{"class": PAWN_CLASS})
    g.put(pawn, "Object", g.pure("GetPlayerPawn", GAMEPLAY, PlayerIndex=0))
    g.chain(previous, pawn)
    previous = pawn
    for side in SIDES:
        value = g.get_from(Ref(pawn, "AsBP XRPawn"), PAWN_CLASS, value_name(side))
        previous = g.assign(previous, sample_name(side), value)
    editor(path, "edit", operations=[dict(op="clear_function", name=g.name), *g.ops])


def author_readers(path, readers):
    snapshot = editor(path, "inspect")
    for name in readers:
        graph = next(graph for graph in snapshot["graphs"] if graph["name"] == name)
        nodes = graph["nodes"]
        if any(node.get("function") == REFRESH for node in nodes):
            continue
        g = TrayGraph(name)
        entry, = [node for node in nodes if node["title"] == name]
        insert_after(g, entry, "then", g.call(REFRESH))
        for side in SIDES:
            raw_keys = [node for node in nodes if node.get("function") == "GetInputAnalogKeyState"
                        and node_pin(node, "Key").get("default") == f"Vive_{side}_Trigger_Axis"]
            # Centralized readers already use the mapped action and direct controller axes.
            if not raw_keys:
                continue
            raw, = raw_keys
            g.ops.append(dict(op="break", node=raw["id"], pin="ReturnValue"))
            combined = g.pure("FMax", A=Ref(raw["id"], "ReturnValue"), B=g.get(sample_name(side)))
            reconnect_value(g, node_pin(raw, "ReturnValue")["links"], combined)
        for hmd in (node for node in nodes if node.get("function") == "IsHeadMountedDisplayEnabled"):
            # Active mapped XR input also identifies controller use when HMD detection is delayed.
            g.ops.append(dict(op="break", node=hmd["id"], pin="ReturnValue"))
            left = g.pure("Greater_DoubleDouble", A=g.get(sample_name("Left")), B=.01)
            right = g.pure("Greater_DoubleDouble", A=g.get(sample_name("Right")), B=.01)
            active = g.either(left, right)
            vr = g.either(Ref(hmd["id"], "ReturnValue"), active)
            reconnect_value(g, node_pin(hmd, "ReturnValue")["links"], vr)
        editor(path, "edit", operations=g.ops)
    editor(path, "compile")


def build():
    author_pawn()
    author_central_trigger()
    editor(PAWN, "save")
    print("XR trigger actions compiled", flush=True)
    for path, readers in TOOLS.items():
        graphs = {g["name"]: g["nodes"] for g in editor(path, "inspect")["graphs"]}
        active_readers = [name for name in readers
                          if any(node.get("function") in ("GetInputAnalogKeyState", "IsHeadMountedDisplayEnabled")
                                 for node in graphs[name])]
        if not active_readers:
            continue
        author_refresh(path)
        author_readers(path, active_readers)
        editor(path, "save")
        print(path, "compiled", flush=True)


if __name__ == "__main__":
    build()
