"""Author the reusable serving bell Blueprint with the existing order submission API."""
from graph_tools import BP, Ref, request
from author_serving_trays import ACTOR, GAMEPLAY, SYS, TrayGraph


BELL = "/Game/Liushiji/Orders/BP_ServingBell"
BELL_CLASS = f"{BELL}.BP_ServingBell_C"
DESKTOP_GRAB = "/Game/Liushiji/Tests/BP_DesktopGrabTest"
MANAGER = f"{BP}.BP_OrderManager_C"
XR_PAWN = "/Game/XRFramework/Blueprints/BP_XRPawn.BP_XRPawn_C"
CONTROLLER = "/Script/Engine.PlayerController"
HAND = "/Script/HeadMountedDisplay.MotionControllerComponent"
SCENE = "/Script/Engine.SceneComponent"
AUDIO = "/Script/Engine.AudioComponent"
# Match the trigger axes used by the existing cooking tools.
PROFILES = ("PICO", "OculusTouch", "ValveIndex", "Vive", "MixedReality")
REACH_CM = 18
PRESS_THRESHOLD = .60
RELEASE_THRESHOLD = .25
PRESS_COOLDOWN = .28
DESKTOP_REACH_CM = 115


def editor(action, blueprint=BELL, **args):
    result = request(dict(blueprint=blueprint, action=action, **args))
    if result.get("success") is False:
        raise RuntimeError(result)
    return result


class BellGraph(TrayGraph):
    def commit(self):
        if self.name != "EventGraph":
            self.ops.insert(0, dict(op="clear_function", name=self.name))
        editor("edit", operations=self.ops)
        print(f"{self.name}: {len(self.ops)} operations", flush=True)


def argument(name, kind, obj=None):
    result = dict(name=name, type=kind)
    if obj:
        result["type_object"] = obj
    if kind == "real":
        result["subcategory"] = "double"
    return result


def prepare():
    data = editor("inspect")
    variables = {v["name"] for v in data["variables"]}
    graphs = {g["name"] for g in data["graphs"]}
    ops = []
    for name, kind, value, obj in (
        ("TrayNumber", "int", "1", None), ("OrderManager", "object", "None", MANAGER),
        ("bLeftTriggerHeld", "bool", "false", None), ("bRightTriggerHeld", "bool", "false", None),
        ("NextBellPressTime", "real", "0", None),
    ):
        if name not in variables:
            ops.append(dict(op="variable", value=value, **argument(name, kind, obj)))
    for name, inputs in (
        ("PressBell", []),
        ("SampleBellTrigger", [argument("bLeftHand", "bool"), argument("bTracked", "bool"),
                               argument("HandLocation", "struct", "/Script/CoreUObject.Vector"),
                               argument("TriggerValue", "real")]),
        ("PollBellHand", [argument("bLeftHand", "bool"), argument("Hand", "object", HAND),
                          argument("Controller", "object", CONTROLLER)]),
    ):
        if name not in graphs:
            ops.append(dict(op="create_function", name=name, inputs=inputs))
    if ops:
        editor("edit", operations=ops)
    editor("compile")


def press_bell():
    g = BellGraph("PressBell")
    manager = g.get("OrderManager")
    number = g.get("TrayNumber")
    first = g.pure("EqualEqual_IntInt", A=number, B=1)
    second = g.pure("EqualEqual_IntInt", A=number, B=2)
    now = g.pure("GetGameTimeInSeconds", SYS)
    ready = g.pure("GreaterEqual_DoubleDouble", A=now, B=g.get("NextBellPressTime"))
    allowed, _ = g.branch(g.both(g.both(g.valid(manager), g.either(first, second)), ready), g.name+"::entry")
    next_press = g.assign(allowed, "NextBellPressTime",
                          g.pure("Add_DoubleDouble", A=now, B=PRESS_COOLDOWN))
    audio = g.call("Play", AUDIO, self=g.get("BellAudio"), StartTime=0)
    g.chain(next_press, audio)
    one, two = g.branch(first, audio)
    for lane, previous in ((1, one), (2, two)):
        node = g.call(f"SubmitServingTray{lane}", MANAGER, self=manager)
        g.chain(previous, node)
    g.commit()


def sample_trigger():
    g = BellGraph("SampleBellTrigger")
    left = g.arg("bLeftHand")
    value = g.arg("TriggerValue")
    was_pressed = g.either(g.both(left, g.get("bLeftTriggerHeld")),
                           g.both(g.inverse(left), g.get("bRightTriggerHeld")))
    held, up = g.branch(was_pressed, g.name+"::entry")
    released, _ = g.branch(g.pure("LessEqual_DoubleDouble", A=value, B=RELEASE_THRESHOLD), held)
    pressed, _ = g.branch(g.pure("GreaterEqual_DoubleDouble", A=value, B=PRESS_THRESHOLD), up)

    def latch(previous, down):
        one, two = g.branch(left, previous)
        return g.assign(one, "bLeftTriggerHeld", down), g.assign(two, "bRightTriggerHeld", down)

    latch(released, False)
    left_pressed, right_pressed = latch(pressed, True)
    reference = g.pure("K2_GetActorLocation", ACTOR)
    center = g.pure("Add_VectorVector", A=reference, B="0, 0, 4")
    distance = g.pure("Vector_DistanceSquared", V1=g.arg("HandLocation"), V2=center)
    nearby = g.pure("LessEqual_DoubleDouble", A=distance, B=REACH_CM**2)
    within_reach, _ = g.branch(g.both(nearby, g.arg("bTracked")), left_pressed)
    g.chain(right_pressed, within_reach.node)
    g.chain(within_reach, g.call("PressBell"))
    g.commit()


def poll_hand():
    g = BellGraph("PollBellHand")
    hand, controller = g.arg("Hand"), g.arg("Controller")
    valid, _ = g.branch(g.valid(hand), g.name+"::entry")
    left, right = g.branch(g.arg("bLeftHand"), valid)
    tracked = g.pure("IsTracked", HAND, self=hand)
    location = g.pure("K2_GetComponentLocation", SCENE, self=hand)
    for side, previous in (("Left", left), ("Right", right)):
        value = 0
        for profile in PROFILES:
            axis = g.pure("GetInputAnalogKeyState", CONTROLLER, self=controller,
                          Key=f"{profile}_{side}_Trigger_Axis")
            value = g.pure("FMax", A=value, B=axis)
        sample = g.call("SampleBellTrigger", bLeftHand=side=="Left", bTracked=tracked,
                        HandLocation=location, TriggerValue=value)
        g.chain(previous, sample)
    g.commit()


def tick():
    g = BellGraph("EventGraph")
    existing = next(graph for graph in editor("inspect")["graphs"] if graph["name"] == g.name)
    for node in existing["nodes"]:
        if node["class"] != "K2Node_Event":
            g.ops.append(dict(op="remove_node", node=node["id"]))
    event = g.add("event", event="ReceiveTick")
    controller = g.pure("GetPlayerController", GAMEPLAY, PlayerIndex=0)
    ready, _ = g.branch(g.valid(controller), event)
    player = g.pure("GetPlayerPawn", GAMEPLAY, PlayerIndex=0)
    pawn_cast = g.add("cast", **{"class": XR_PAWN})
    g.put(pawn_cast, "Object", player)
    g.chain(ready, pawn_cast)
    pawn = Ref(pawn_cast, "AsBP XRPawn")
    previous = pawn_cast
    for side in ("Left", "Right"):
        component = g.get_from(pawn, XR_PAWN, f"MotionController{side}Grip")
        node = g.call("PollBellHand", bLeftHand=side=="Left", Hand=component, Controller=controller)
        g.chain(previous, node)
        previous = node
    g.commit()


def hook_desktop_interaction():
    """Give a visible bell within reach priority over the existing E grab press."""
    snapshot = editor("inspect", DESKTOP_GRAB)
    graph = next(graph for graph in snapshot["graphs"] if graph["name"] == "EventGraph")
    nodes = graph["nodes"]
    if any(node.get("function") == "PressBell" for node in nodes):
        return
    e_key, = [node for node in nodes if node.get("function") == "IsInputKeyDown"
              and any(pin["name"] == "Key" and pin["default"] == "E" for pin in node["pins"])]
    gate, = [node for node in nodes if node["class"] == "K2Node_IfThenElse"
             and any(pin["name"] == "Condition" and any(link["node"] == e_key["id"] for link in pin["links"])
                     for pin in node["pins"])]
    [original_grab] = next(pin["links"] for pin in gate["pins"] if pin["name"] == "then")

    g = BellGraph(graph["name"])
    g.ops.append(dict(op="break", node=gate["id"], pin="then"))
    camera = g.get("DesktopCamera")
    start = g.pure("K2_GetComponentLocation", SCENE, self=camera)
    forward = g.pure("GetForwardVector", SCENE, self=camera)
    distance = g.pure("Multiply_VectorFloat", A=forward, B=DESKTOP_REACH_CM)
    end = g.pure("Add_VectorVector", A=start, B=distance)
    trace = g.call("SphereTraceSingle", SYS, Start=start, End=end, Radius=3,
                   TraceChannel="TraceTypeQuery1", bTraceComplex=False, DrawDebugType="None", bIgnoreSelf=True)
    g.chain(Ref(gate["id"], "then"), trace)
    hit = g.call("BreakHitResult", GAMEPLAY, Hit=Ref(trace, "OutHit"))
    bell = g.add("cast", **{"class": BELL_CLASS})
    g.put(bell, "Object", Ref(hit, "HitActor"))
    g.chain(trace, bell)
    g.chain(bell, g.call("PressBell", BELL_CLASS, self=Ref(bell, "AsBP Serving Bell")))
    g.put(original_grab["node"], original_grab["pin"], Ref(bell, "CastFailed"))
    for op in g.ops:
        if op["op"] == "add":
            op["x"] += gate["x"] + 300
            op["y"] += gate["y"] + 380
    editor("edit", DESKTOP_GRAB, operations=g.ops)
    result = editor("compile", DESKTOP_GRAB)
    assert not result["warnings"], result
    print(result, flush=True)


def build():
    prepare()
    press_bell()
    sample_trigger()
    poll_hand()
    tick()
    if any(graph["name"] == "PollBellKeyboard" for graph in editor("inspect")["graphs"]):
        editor("edit", operations=[dict(op="remove_function", name="PollBellKeyboard")])
    result = editor("compile")
    assert not result["warnings"], result
    print(result, flush=True)
    hook_desktop_interaction()


if __name__ == "__main__":
    build()
