"""Connect real serving trays to the existing order validation in BP_OrderManager."""
from graph_tools import BP, MATH, SYS, Graph, Ref, lane_fields, request


ACTOR = "/Script/Engine.Actor"
PRIMITIVE = "/Script/Engine.PrimitiveComponent"
GAMEPLAY = "/Script/Engine.GameplayStatics"
TRAY = "/Game/Liushiji/Blueprints/BP_ServingTray.BP_ServingTray_C"
PLACEABLE = "/Game/Liushiji/Blueprints/BP_TrayPlaceable.BP_TrayPlaceable_C"
CUP = "/Game/XRFramework/Blueprints/BP_GrabbableCup.BP_GrabbableCup_C"
GRAB = "/Game/XRFramework/Blueprints/BP_GrabComponent.BP_GrabComponent_C"
MEASUREMENTS = {
    "ScannedItems": ("int64", 0),
    "ScannedSoyMilk": ("int64", 0),
    "ScannedPancakes": ("int64", 0),
    "ScannedMinFill": ("real", 1),
    "bScannedUnknown": ("bool", False),
    "bScannedUnsettled": ("bool", False),
    "bScannedOverflow": ("bool", False),
}


def editor(action, **params):
    result = request(dict(blueprint=BP, action=action, **params))
    if result.get("success") is False:
        raise RuntimeError(result)
    return result


def prepare():
    before = editor("inspect")
    existing_variables = {v["name"] for v in before["variables"]}
    graphs = {g["name"] for g in before["graphs"]}
    variables = dict(MEASUREMENTS, bUsePhysicalServingTrays=("bool", False), NextTrayPickupCheck=("real", 0))
    ops = []
    for name, (kind, value) in variables.items():
        if name not in existing_variables:
            op = dict(op="variable", name=name, type=kind, value=str(value).lower())
            if kind == "real":
                op["subcategory"] = "double"
            ops.append(op)
    for n in (1, 2):
        name = f"ServingTray{n}"
        if name not in existing_variables:
            ops.append(dict(op="variable", name=name, type="object", type_object=TRAY, value="None"))
    tray = dict(name="Tray", type="object", type_object=TRAY)
    item = dict(name="Item", type="object", type_object=ACTOR)
    functions = {
        "ScanServingTray": [tray], "ScanServingTrayItem": [tray, item],
        "SubmitServingTray1": [], "SubmitServingTray2": [],
        "ConfirmEmptyTray1": [dict(name="ReportBlocked", type="bool")],
        "ConfirmEmptyTray2": [dict(name="ReportBlocked", type="bool")],
        "UpdateServingTrayPickup": [],
    }
    for name, inputs in functions.items():
        if name not in graphs:
            ops.append(dict(op="create_function", name=name, inputs=inputs))
    if ops:
        editor("edit", operations=ops)
    editor("compile")


class TrayGraph(Graph):
    def call(self, function, owner="self", /, **args):
        node = self.add("call", function=function, **{"class": owner})
        for pin, value in args.items():
            self.put(node, pin, value)
        return node

    def pure(self, function, owner=MATH, /, **args):
        return Ref(self.call(function, owner, **args), "ReturnValue")

    def object(self, node, pin, path):
        self.ops.append(dict(op="pin_object", node=node, pin=pin, value=path))

    def get_from(self, instance, owner, field):
        node = self.add("get", variable=field, owner_class=owner)
        self.put(node, "self", instance)
        return Ref(node, field)

    def component(self, actor, kind):
        node = self.call("GetComponentByClass", ACTOR, self=actor)
        self.object(node, "ComponentClass", kind)
        return Ref(node, "ReturnValue")

    def assign(self, previous, field, value):
        node = self.set(field, value)
        self.chain(previous, node)
        return node

    def increment(self, previous, field):
        return self.assign(previous, field, self.pure("Add_Int64Int64", A=self.get(field), B=1))

    def valid(self, ref):
        return self.pure("IsValid", SYS, Object=ref)

    def inverse(self, ref):
        return self.pure("Not_PreBool", A=ref)

    def both(self, a, b):
        return self.pure("BooleanAND", A=a, B=b)

    def either(self, a, b):
        return self.pure("BooleanOR", A=a, B=b)

    def commit(self):
        editor("edit", operations=[dict(op="clear_function", name=self.name), *self.ops])
        print(f"{self.name}: {len(self.ops)} graph operations", flush=True)


def scan_item():
    g = TrayGraph("ScanServingTrayItem")
    actor, tray = g.arg("Item"), g.arg("Tray")
    origin = g.pure("K2_GetActorLocation", ACTOR, self=actor)
    transform = g.pure("GetTransform", ACTOR, self=tray)
    local = g.pure("InverseTransformLocation", T=transform, Location=origin)
    axes = g.call("BreakVector", "/Script/Engine.KismetMathLibrary", InVec=local)
    inside_x = g.pure("LessEqual_DoubleDouble", A=g.pure("Abs", A=Ref(axes, "X")), B=20.5)
    inside_y = g.pure("LessEqual_DoubleDouble", A=g.pure("Abs", A=Ref(axes, "Y")), B=15.4)
    # Include a held or moving prop over the tray, then reject it as unsettled.
    inside_z = g.both(g.pure("GreaterEqual_DoubleDouble", A=Ref(axes, "Z"), B=1),
                      g.pure("LessEqual_DoubleDouble", A=Ref(axes, "Z"), B=16))
    nearby, _ = g.branch(g.both(g.both(inside_x, inside_y), inside_z), g.name + "::entry")

    grab, placeable, body = (g.component(actor, cls) for cls in (GRAB, PLACEABLE, PRIMITIVE))
    has_body, _ = g.branch(g.valid(body), nearby)
    physics = g.pure("IsSimulatingPhysics", "/Script/Engine.SceneComponent", self=body)
    candidate, _ = g.branch(g.either(g.either(g.valid(grab), g.valid(placeable)), physics), has_body)
    counted = g.increment(candidate, "ScannedItems")

    has_grab, no_grab = g.branch(g.valid(grab), counted)
    held, released = g.branch(g.get_from(grab, GRAB, "bIsHeld"), has_grab)
    g.assign(held, "bScannedUnsettled", True)
    resting = g.call("IsItemPlaced", TRAY, self=tray, ItemBody=body)
    g.chain(released, resting)
    g.chain(no_grab, resting)
    settled, unsettled = g.branch(Ref(resting, "Placed"), resting)
    g.assign(unsettled, "bScannedUnsettled", True)

    cup_cast = g.add("cast", **{"class": CUP})
    g.put(cup_cast, "Object", actor)
    g.chain(settled, cup_cast)
    cup = Ref(cup_cast, "AsBP Grabbable Cup")
    read_fill = g.call("GetFillFraction", CUP, self=cup)
    g.chain(cup_cast, read_fill)
    soy_counted = g.increment(read_fill, "ScannedSoyMilk")
    fill = g.pure("FMin", A=g.get("ScannedMinFill"), B=Ref(read_fill, "Fraction"))
    fill_saved = g.assign(soy_counted, "ScannedMinFill", fill)
    above_capacity = g.pure("Greater_DoubleDouble", A=g.get_from(cup, CUP, "FillAmountMl"), B=250)
    g.assign(fill_saved, "bScannedOverflow", g.either(g.get("bScannedOverflow"), above_capacity))

    has_food_tag, no_food_tag = g.branch(g.valid(placeable), Ref(cup_cast, "CastFailed"))
    type_matches = g.pure("EqualEqual_NameName", A=g.get_from(placeable, PLACEABLE, "FoodType"), B="Food.Pancake")
    pancake, other = g.branch(type_matches, has_food_tag)
    g.increment(pancake, "ScannedPancakes")
    unknown = g.assign(no_food_tag, "bScannedUnknown", True)
    g.chain(other, unknown)
    g.commit()


def scan_tray():
    g = TrayGraph("ScanServingTray")
    current = g.name + "::entry"
    for field, (_, value) in MEASUREMENTS.items():
        current = g.assign(current, field, value)
    actors = g.call("GetAllActorsOfClass", GAMEPLAY)
    g.object(actors, "ActorClass", ACTOR)
    g.chain(current, actors)
    loop = g.add("for_each")
    g.put(loop, "Array", Ref(actors, "OutActors"))
    g.put(loop, "Exec", Ref(actors, "then"))
    item = g.call("ScanServingTrayItem", Tray=g.arg("Tray"), Item=Ref(loop, "Array Element"))
    g.chain(Ref(loop, "LoopBody"), item)
    g.commit()


def confirm_pickup(n):
    g = TrayGraph(f"ConfirmEmptyTray{n}")
    tray = g.get(f"ServingTray{n}")
    pending, _ = g.branch(g.both(g.get(f"bOrder{n}PendingPickup"), g.valid(tray)), g.name + "::entry")
    scan = g.call("ScanServingTray", Tray=tray)
    g.chain(pending, scan)
    empty, occupied = g.branch(g.pure("EqualEqual_Int64Int64", A=g.get("ScannedItems"), B=0), scan)
    confirm = g.call("ConfirmPickup", OrderId=g.get(f"PendingPickupOrder{n}Id"), TrayId=n, bTrayCleared=True)
    g.chain(empty, confirm)
    report, _ = g.branch(g.arg("ReportBlocked"), occupied)
    g.report(f"{n}号盘还有物品，请先清空餐盘。", report)
    g.commit()


def submit_tray(n):
    g = TrayGraph(f"SubmitServingTray{n}")
    tray = g.get(f"ServingTray{n}")
    ready = g.require(g.valid(tray), g.name + "::entry", f"{n}号盘未绑定。")
    pickup = g.call(f"ConfirmEmptyTray{n}", ReportBlocked=False)
    g.chain(ready, pickup)
    available = g.require(g.inverse(g.get(f"bOrder{n}PendingPickup")), pickup,
                          f"{n}号盘还在等待取餐，请先清空餐盘。")
    scan = g.call("ScanServingTray", Tray=tray)
    g.chain(available, scan)
    ready = g.require(g.inverse(g.get("bScannedUnknown")), scan, f"{n}号盘有其他物品，请取出后重新提交。")
    order = lane_fields("Left" if n == 1 else "Right")["order"]
    deliver = g.call("TryDeliverTrayContents", OrderId=g.get(order), TrayId=n,
                     SoyMilkCount=g.get("ScannedSoyMilk"), PancakeCount=g.get("ScannedPancakes"),
                     MinSoyMilkFillRatio=g.get("ScannedMinFill"), bOverflow=g.get("bScannedOverflow"),
                     bHeld=g.get("bScannedUnsettled"))
    g.chain(ready, deliver)
    g.commit()


def update_pickup():
    g = TrayGraph("UpdateServingTrayPickup")
    pending = g.either(g.get("bOrder1PendingPickup"), g.get("bOrder2PendingPickup"))
    enabled, _ = g.branch(g.both(g.get("bUsePhysicalServingTrays"), pending), g.name + "::entry")
    now = g.pure("GetGameTimeInSeconds", SYS)
    due, _ = g.branch(g.pure("GreaterEqual_DoubleDouble", A=now, B=g.get("NextTrayPickupCheck")), enabled)
    current = g.assign(due, "NextTrayPickupCheck", g.pure("Add_DoubleDouble", A=now, B=.25))
    for n in (1, 2):
        pickup = g.call(f"ConfirmEmptyTray{n}", ReportBlocked=False)
        g.chain(current, pickup)
        current = pickup
    g.commit()


def route_input():
    graphs = {g["name"]: g for g in editor("inspect")["graphs"]}
    nodes = graphs["EventGraph"]["nodes"]
    g = TrayGraph("EventGraph")
    routes = {
        "Three": ("SubmitServingTray1", "DebugDeliverLeft"),
        "Four": ("SubmitServingTray2", "DebugDeliverRight"),
        "Five": ("ConfirmEmptyTray1", "DebugPickupLeft"),
        "Six": ("ConfirmEmptyTray2", "DebugPickupRight"),
        "Seven": (None, "DebugInsufficientLeft"),
    }
    for key in (n for n in nodes if n.get("key") in routes):
        new_name, old_name = routes[key["key"]]
        target = next(n for n in nodes if n.get("function") == old_name)
        pressed = next(p for p in key["pins"] if p["name"] == "Pressed")
        if not any(link["node"] == target["id"] for link in pressed["links"]):
            continue
        g.ops.append(dict(op="break", node=key["id"], pin="Pressed"))
        x, y = key["x"], key["y"]
        enabled = g.add("get", variable="bUsePhysicalServingTrays", x=x+230, y=y-48)
        branch = g.add("branch", x=x+490, y=y)
        g.put(branch, "Condition", Ref(enabled, "bUsePhysicalServingTrays"))
        g.chain(Ref(key["id"], "Pressed"), branch)
        if new_name:
            node = g.add("call", function=new_name, **{"class": "self"}, x=x+760, y=y-58)
            if new_name.startswith("Confirm"):
                g.put(node, "ReportBlocked", True)
            g.chain(branch, node)
        g.ops.append(dict(op="move", node=target["id"], x=x+760, y=y+95))
        g.chain(Ref(branch, "else"), target["id"])
    if g.ops:
        editor("edit", operations=g.ops)

    graph = graphs["UpdateOrderPatience"]
    if not any(node.get("function") == "UpdateServingTrayPickup" for node in graph["nodes"]):
        refresh = next(node for node in graph["nodes"] if node.get("function") == "RefreshOrderHUD")
        g = TrayGraph(graph["name"])
        call = g.add("call", function="UpdateServingTrayPickup", **{"class": "self"}, x=refresh["x"]+330, y=refresh["y"])
        g.chain(refresh["id"], call)
        editor("edit", operations=g.ops)


if __name__ == "__main__":
    prepare()
    scan_item()
    scan_tray()
    for n in (1, 2):
        confirm_pickup(n)
        submit_tray(n)
    update_pickup()
    route_input()
    print(editor("compile"), flush=True)
