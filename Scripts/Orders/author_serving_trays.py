"""Connect real serving trays to the existing order validation in BP_OrderManager."""
from graph_tools import BP, MATH, SYS, Graph, Ref, lane_fields, request


ACTOR = "/Script/Engine.Actor"
PRIMITIVE = "/Script/Engine.PrimitiveComponent"
GAMEPLAY = "/Script/Engine.GameplayStatics"
TRAY = "/Game/Liushiji/Blueprints/BP_ServingTray.BP_ServingTray_C"
PLACEABLE = "/Game/Liushiji/Blueprints/BP_TrayPlaceable.BP_TrayPlaceable_C"
CUP = "/Game/XRFramework/Blueprints/BP_GrabbableCup.BP_GrabbableCup_C"
GRAB = "/Game/XRFramework/Blueprints/BP_GrabComponent.BP_GrabComponent_C"
BREAKFAST = "/Game/Liushiji/Breakfast"
CONTAINER = f"{BREAKFAST}/BP_FoodContainer.BP_FoodContainer_C"
BOWL = f"{BREAKFAST}/BP_CongeeBowl.BP_CongeeBowl_C"
YOUTIAO = f"{BREAKFAST}/Youtiao/BP_YoutiaoServing.BP_YoutiaoServing_C"
MEASUREMENTS = {
    "ScannedItems": ("int64", 0),
    "ScannedSoyMilk": ("int64", 0),
    "ScannedPancakes": ("int64", 0),
    "ScannedBuns": ("int64", 0),
    "ScannedShaomai": ("int64", 0),
    "ScannedCongee": ("int64", 0),
    "ScannedPreservedEggPorkPorridge": ("int64", 0),
    "ScannedYoutiao": ("int64", 0),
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
    for n in (1, 2):
        variables[f"Tray{n}PickupReadyTime"] = ("real", 0)
        variables[f"Tray{n}SubmittedOrderId"] = ("int64", 0)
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
    offset = dict(name="RecoveryOffset", type="struct", type_object="/Script/CoreUObject.Vector")
    functions = {
        "ScanServingTray": [tray], "ScanServingTrayItem": [tray, item],
        "ClearSubmittedTray": [tray, offset], "ClearSubmittedTrayItem": [tray, item, offset],
        "MoveClearedTrayItem": [item, dict(name="Destination", type="struct", type_object="/Script/CoreUObject.Vector"),
                               dict(name="bResumePhysics", type="bool")],
        "SubmitServingTray1": [], "SubmitServingTray2": [],
        "ConfirmEmptyTray1": [dict(name="ReportBlocked", type="bool")],
        "ConfirmEmptyTray2": [dict(name="ReportBlocked", type="bool")],
        "UpdateServingTrayPickup": [],
    }
    for n in (1, 2):
        functions[f"RejectSubmittedOrder{n}"] = [dict(name="OrderId", type="int64")]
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


def tray_candidate(g):
    """Use the same physical scope for submission, pickup checks and cleanup."""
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
    parent = g.pure("GetAttachParentActor", ACTOR, self=actor)
    on_tray = g.pure("EqualEqual_ObjectObject", A=parent, B=tray)
    nearby, _ = g.branch(g.either(on_tray, g.both(g.both(inside_x, inside_y), inside_z)), g.name + "::entry")

    grab, placeable, body = (g.component(actor, cls) for cls in (GRAB, PLACEABLE, PRIMITIVE))
    has_body, _ = g.branch(g.valid(body), nearby)
    physics = g.pure("IsSimulatingPhysics", "/Script/Engine.SceneComponent", self=body)
    candidate, _ = g.branch(g.either(on_tray, g.either(g.either(g.valid(grab), g.valid(placeable)), physics)), has_body)
    return candidate, grab, placeable, body, on_tray, physics


def scan_item():
    g = TrayGraph("ScanServingTrayItem")
    actor, tray = g.arg("Item"), g.arg("Tray")
    candidate, grab, placeable, body, on_tray, _ = tray_candidate(g)
    counted = g.increment(candidate, "ScannedItems")

    has_grab, no_grab = g.branch(g.valid(grab), counted)
    held, released = g.branch(g.get_from(grab, GRAB, "bIsHeld"), has_grab)
    g.assign(held, "bScannedUnsettled", True)
    attached, loose = g.branch(on_tray, released)
    g.chain(no_grab, attached.node)
    resting = g.call("IsItemPlaced", TRAY, self=tray, ItemBody=body)
    g.chain(loose, resting)
    settled, unsettled = g.branch(Ref(resting, "Placed"), resting)
    g.assign(unsettled, "bScannedUnsettled", True)

    cup_cast = g.add("cast", **{"class": CUP})
    g.put(cup_cast, "Object", actor)
    g.chain(settled, cup_cast)
    g.chain(attached, cup_cast)
    cup = Ref(cup_cast, "AsBP Grabbable Cup")
    read_fill = g.call("GetFillFraction", CUP, self=cup)
    g.chain(cup_cast, read_fill)
    soy_counted = g.increment(read_fill, "ScannedSoyMilk")
    fill = g.pure("FMin", A=g.get("ScannedMinFill"), B=Ref(read_fill, "Fraction"))
    fill_saved = g.assign(soy_counted, "ScannedMinFill", fill)
    above_capacity = g.pure("Greater_DoubleDouble", A=g.get_from(cup, CUP, "FillAmountMl"), B=250)
    g.assign(fill_saved, "bScannedOverflow", g.either(g.get("bScannedOverflow"), above_capacity))

    unchecked = Ref(cup_cast, "CastFailed")
    for blueprint, cast_pin, field in (
        ("BP_PancakeBag", "AsBP Pancake Bag", "ScannedPancakes"),
        ("BP_BunBag", "AsBP Bun Bag", "ScannedBuns"),
        ("BP_ShaomaiBox", "AsBP Shaomai Box", "ScannedShaomai"),
    ):
        pack = g.add("cast", **{"class": f"{BREAKFAST}/{blueprint}.{blueprint}_C"})
        g.put(pack, "Object", actor)
        g.chain(unchecked, pack)
        count = g.get_from(Ref(pack, cast_pin), CONTAINER, "CurrentCount")
        packed, empty = g.branch(g.pure("Greater_IntInt", A=count, B=0), pack)
        g.assign(packed, field, g.pure("Add_Int64Int64", A=g.get(field), B=g.pure("Conv_IntToInt64", InInt=count)))
        g.assign(empty, "bScannedUnsettled", True)
        unchecked = Ref(pack, "CastFailed")

    bowl_cast = g.add("cast", **{"class": BOWL})
    g.put(bowl_cast, "Object", actor)
    g.chain(unchecked, bowl_cast)
    bowl = Ref(bowl_cast, "AsBP Congee Bowl")
    # RefreshSoup determines Full for both the green ring and bowl placement.
    # The ladle can finish just below 300 mL due to floating-point transfer.
    full, partial = g.branch(g.get_from(bowl, BOWL, "Full"), bowl_cast)
    food_type = g.get_from(bowl, BOWL, "FoodType")
    preserved, other_bowl = g.branch(g.pure("EqualEqual_NameName", A=food_type,
                                          B="Food.PreservedEggPorkPorridge"), full)
    black, unknown_bowl = g.branch(g.pure("EqualEqual_NameName", A=food_type,
                                        B="Food.BlackRicePorridge"), other_bowl)
    g.increment(preserved, "ScannedPreservedEggPorkPorridge")
    g.increment(black, "ScannedCongee")
    g.assign(unknown_bowl, "bScannedUnknown", True)
    g.assign(partial, "bScannedUnsettled", True)

    fried_cast = g.add("cast", **{"class": YOUTIAO})
    g.put(fried_cast, "Object", actor)
    g.chain(Ref(bowl_cast, "CastFailed"), fried_cast)
    portion = Ref(fried_cast, "AsBP Youtiao Serving")
    count = g.get_from(portion, YOUTIAO, "CurrentCount")
    valid_count = g.both(g.pure("Greater_IntInt", A=count, B=0), g.pure("LessEqual_IntInt", A=count, B=3))
    ready, empty = g.branch(valid_count, fried_cast)
    g.assign(ready, "ScannedYoutiao", g.pure("Add_Int64Int64", A=g.get("ScannedYoutiao"),
                                           B=g.pure("Conv_IntToInt64", InInt=count)))
    g.assign(empty, "bScannedUnsettled", True)

    has_food_tag, no_food_tag = g.branch(g.valid(placeable), Ref(fried_cast, "CastFailed"))
    type_matches = g.pure("EqualEqual_NameName", A=g.get_from(placeable, PLACEABLE, "FoodType"), B="Food.Pancake")
    pancake, other = g.branch(type_matches, has_food_tag)
    g.increment(pancake, "ScannedPancakes")
    unknown = g.assign(no_food_tag, "bScannedUnknown", True)
    g.chain(other, unknown)
    g.commit()


def for_each_tray_actor(g, current, function, **args):
    actors = g.call("GetAllActorsOfClass", GAMEPLAY)
    g.object(actors, "ActorClass", ACTOR)
    g.chain(current, actors)
    loop = g.add("for_each")
    g.put(loop, "Array", Ref(actors, "OutActors"))
    g.put(loop, "Exec", Ref(actors, "then"))
    item = g.call(function, Tray=g.arg("Tray"), Item=Ref(loop, "Array Element"), **args)
    g.chain(Ref(loop, "LoopBody"), item)


def scan_tray():
    g = TrayGraph("ScanServingTray")
    current = g.name + "::entry"
    for field, (_, value) in MEASUREMENTS.items():
        current = g.assign(current, field, value)
    for_each_tray_actor(g, current, "ScanServingTrayItem")
    g.commit()


def move_cleared_item():
    g = TrayGraph("MoveClearedTrayItem")
    actor = g.arg("Item")
    body = g.component(actor, PRIMITIVE)
    detached = g.call("K2_DetachFromActor", ACTOR, self=actor, LocationRule="KeepWorld",
                      RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.chain(g.name+"::entry", detached)
    stop = g.call("SetSimulatePhysics", PRIMITIVE, self=body, bSimulate=False)
    g.chain(detached, stop)
    moved = g.call("K2_SetActorLocationAndRotation", ACTOR, self=actor,
                   NewLocation=g.arg("Destination"), NewRotation="0, 0, 0", bSweep=False, bTeleport=True)
    g.chain(stop, moved)
    resume, _ = g.branch(g.arg("bResumePhysics"), moved)
    simulate = g.call("SetSimulatePhysics", PRIMITIVE, self=body, bSimulate=True)
    g.chain(resume, simulate)
    linear = g.call("SetPhysicsLinearVelocity", PRIMITIVE, self=body, NewVel="0, 0, 0")
    g.chain(simulate, linear)
    angular = g.call("SetPhysicsAngularVelocityInDegrees", PRIMITIVE, self=body, NewAngVel="0, 0, 0")
    g.chain(linear, angular)
    g.commit()


def clear_tray_item():
    g = TrayGraph("ClearSubmittedTrayItem")
    actor = g.arg("Item")
    candidate, grab, placeable, _, attached, physics = tray_candidate(g)
    has_grab, no_grab = g.branch(g.valid(grab), candidate)
    _, released = g.branch(g.get_from(grab, GRAB, "bIsHeld"), has_grab)

    def cast(owner, pin, previous):
        node = g.add("cast", **{"class": owner})
        g.put(node, "Object", actor)
        g.chain(previous, node)
        return node, Ref(node, pin), Ref(node, "CastFailed")

    def assign(previous, instance, owner, field, value):
        node = g.set(field, value, owner)
        g.put(node, "self", instance)
        g.chain(previous, node)
        return node

    def destroy(previous):
        node = g.call("K2_DestroyActor", ACTOR, self=actor)
        g.chain(previous, node)

    def move(previous, destination, simulate):
        node = g.call("MoveClearedTrayItem", Item=actor, Destination=destination, bResumePhysics=simulate)
        g.chain(previous, node)
        return node

    def reset_or_remove(previous, instance, owner, fields, refresh):
        replaced, reusable = g.branch(g.get_from(instance, owner, "Replaced"), previous)
        destroy(replaced)
        for field, value in fields:
            reusable = assign(reusable, instance, owner, field, value)
        refreshed = g.call(refresh, owner, self=instance)
        g.chain(reusable, refreshed)
        home = g.get_from(instance, owner, "Home")
        home_set = g.pure("Greater_DoubleDouble", A=g.pure("VSizeSquared", A=home), B=1)
        destination = g.pure("SelectVector", A=home, B=recovery, bPickA=home_set)
        move(refreshed, destination, g.inverse(home_set))

    cup_cast, cup, unchecked = cast(CUP, "AsBP Grabbable Cup", released)
    g.chain(no_grab, cup_cast)
    empty = assign(cup_cast, cup, CUP, "FillAmountMl", 0)
    refresh = g.call("AddLiquid", CUP, self=cup)
    g.chain(empty, refresh)
    origin = g.pure("K2_GetActorLocation", ACTOR, self=actor)
    recovery = g.pure("Add_VectorVector", A=origin, B=g.arg("RecoveryOffset"))
    move(refresh, recovery, True)

    pack_cast, pack, unchecked = cast(CONTAINER, "AsBP Food Container", unchecked)
    reset_or_remove(pack_cast, pack, CONTAINER,
                    [("CurrentCount", 0), ("PreviousCount", 0), ("IsOnTray", False), ("LastSlot", "None")],
                    "ChangeCount")
    bowl_cast, bowl, unchecked = cast(BOWL, "AsBP Congee Bowl", unchecked)
    reset_or_remove(bowl_cast, bowl, BOWL, [("VolumeMl", 0), ("OnTray", False)], "RefreshSoup")

    fried_cast, _, unchecked = cast(YOUTIAO, "AsBP Youtiao Serving", unchecked)
    destroy(fried_cast)

    has_tag, no_tag = g.branch(g.valid(placeable), unchecked)
    pancake, other = g.branch(g.pure("EqualEqual_NameName", A=g.get_from(placeable, PLACEABLE, "FoodType"),
                                     B="Food.Pancake"), has_tag)
    destroy(pancake)
    returned = move(other, recovery, g.either(attached, physics))
    # Both paths preserve reusable props and tools placed on the serving tray.
    g.chain(no_tag, returned)
    g.commit()


def clear_tray():
    g = TrayGraph("ClearSubmittedTray")
    for_each_tray_actor(g, g.name+"::entry", "ClearSubmittedTrayItem", RecoveryOffset=g.arg("RecoveryOffset"))
    g.commit()


def confirm_pickup(n):
    g = TrayGraph(f"ConfirmEmptyTray{n}")
    tray = g.get(f"ServingTray{n}")
    pending, _ = g.branch(g.both(g.get(f"bOrder{n}PendingPickup"), g.valid(tray)), g.name + "::entry")
    now = g.pure("GetGameTimeInSeconds", SYS)
    ready, _ = g.branch(g.pure("GreaterEqual_DoubleDouble", A=now,
                               B=g.get(f"Tray{n}PickupReadyTime")), pending)
    scan = g.call("ScanServingTray", Tray=tray)
    g.chain(ready, scan)
    empty, occupied = g.branch(g.pure("EqualEqual_Int64Int64", A=g.get("ScannedItems"), B=0), scan)
    confirm = g.call("ConfirmPickup", OrderId=g.get(f"PendingPickupOrder{n}Id"), TrayId=n, bTrayCleared=True)
    g.chain(empty, confirm)
    report, _ = g.branch(g.arg("ReportBlocked"), occupied)
    g.report(f"{n}号盘还有物品，请先清空餐盘。", report)
    g.commit()


def reject_submitted_order(n):
    g = TrayGraph(f"RejectSubmittedOrder{n}")
    lane = lane_fields("Left" if n == 1 else "Right")
    same_order = g.pure("EqualEqual_Int64Int64", A=g.arg("OrderId"), B=g.get(lane["order"]))
    active = g.enum_is(g.get(lane["state"]), "NewEnumerator2")
    idle = g.pure("EqualEqual_Int64Int64", A=g.get(f"Ticket{n}Phase"), B=0)
    reject, _ = g.branch(g.both(same_order, g.both(active, idle)), g.name+"::entry")
    # Leave the active order, deadline and food intact so the player can correct it.
    message = g.concat(g.get("LastMessage"), " 请调整餐品后重新按铃。")
    g.report(message, reject)
    g.commit()


def submit_tray(n):
    g = TrayGraph(f"SubmitServingTray{n}")
    tray = g.get(f"ServingTray{n}")
    ready = g.require(g.valid(tray), g.name + "::entry", f"{n}号盘未绑定。")
    pickup = g.call(f"ConfirmEmptyTray{n}", ReportBlocked=False)
    g.chain(ready, pickup)
    available, pending = g.branch(g.inverse(g.get(f"bOrder{n}PendingPickup")), pickup)
    g.report(f"{n}号盘正在结算取餐，请稍候。", pending)
    order = lane_fields("Left" if n == 1 else "Right")["order"]
    captured = g.assign(available, f"Tray{n}SubmittedOrderId", g.get(order))
    scan = g.call("ScanServingTray", Tray=tray)
    g.chain(captured, scan)
    ready, unknown = g.branch(g.inverse(g.get("bScannedUnknown")), scan)
    invalid = g.report(f"{n}号盘有其他物品，请按订单重新准备。", unknown)
    submitted_order = g.get(f"Tray{n}SubmittedOrderId")
    deliver = g.call("TryDeliverMenuTray", OrderId=submitted_order, TrayId=n,
                     SoyMilkCount=g.get("ScannedSoyMilk"), PancakeCount=g.get("ScannedPancakes"),
                     BunCount=g.get("ScannedBuns"), ShaomaiCount=g.get("ScannedShaomai"),
                     CongeeCount=g.get("ScannedCongee"), PreservedEggPorkPorridgeCount=g.get("ScannedPreservedEggPorkPorridge"),
                     YoutiaoCount=g.get("ScannedYoutiao"),
                     MinSoyMilkFillRatio=g.get("ScannedMinFill"), bOverflow=g.get("bScannedOverflow"),
                     bHeld=g.get("bScannedUnsettled"))
    g.chain(ready, deliver)
    # Let the waiting customer observe a successful order before releasing the lane.
    paid, rejected = g.branch(g.get(f"bOrder{n}PendingPickup"), deliver)
    fail_order = g.call(f"RejectSubmittedOrder{n}", OrderId=submitted_order)
    g.chain(rejected, fail_order)
    g.chain(invalid, fail_order)
    now = g.pure("GetGameTimeInSeconds", SYS)
    after_customer_tick = g.assign(paid, f"Tray{n}PickupReadyTime", g.pure("Add_DoubleDouble", A=now, B=.45))
    offset = "67, -22, 4" if n == 1 else "-67, -22, 4"
    cleared = g.call("ClearSubmittedTray", Tray=tray, RecoveryOffset=offset)
    g.chain(after_customer_tick, cleared)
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
    move_cleared_item()
    clear_tray_item()
    clear_tray()
    for n in (1, 2):
        confirm_pickup(n)
        reject_submitted_order(n)
        submit_tray(n)
    update_pickup()
    route_input()
    print(editor("compile"), flush=True)
