"""Add one business round, end-of-day settlement, and durable cumulative revenue."""
from author_serving_trays import ACTOR, GAMEPLAY, TrayGraph
from graph_tools import BP, MATH, Ref, STR, SYS, TEXT, request
import author_menu_prices
import author_serving_trays

ROOT = "/Game/Liushiji/Orders"
MANAGER = BP + ".BP_OrderManager_C"
SAVE = ROOT + "/BP_BusinessHistorySave"
SAVE_CLASS = SAVE + ".BP_BusinessHistorySave_C"
WIDGET = ROOT + "/WBP_DaySettlement"
WIDGET_CLASS = WIDGET + ".WBP_DaySettlement_C"
PAWN = "/Game/XRFramework/Blueprints/BP_XRPawn.BP_XRPawn_C"
PAWN_BP = PAWN.split(".")[0]
MENU = "/Game/XRFramework/Blueprints/BP_Menu.BP_Menu_C"
CUSTOMER_SPAWNER = "/Game/Liushiji/Customers/BP_CustomerSpawner.BP_CustomerSpawner_C"
WIDGET_COMPONENT = "/Script/UMG.WidgetComponent"
USER_WIDGET = "/Script/UMG.UserWidget"
WIDGET_LIBRARY = "/Script/UMG.WidgetBlueprintLibrary"
TEXT_BLOCK = "/Script/UMG.TextBlock"
PLAYER_CONTROLLER = "/Script/Engine.PlayerController"
HMD = "/Script/XRBase.HeadMountedDisplayFunctionLibrary"
GUID = "/Script/Engine.KismetGuidLibrary"
VALUE_NAMES = ("SuccessfulValue", "TimedOutValue", "UnfinishedValue", "DailyValue", "TotalValue", "SaveStatus")
FIELDS = ("SuccessfulDeliveries", "TimedOutOrders", "UnfinishedOrders", "Revenue", "CumulativeRevenue")


def editor(path, action, **kwargs):
    result = request(dict(blueprint=path, action=action, **kwargs))
    if result.get("success") is False:
        raise RuntimeError((path, action, result))
    return result


class DayGraph(TrayGraph):
    def __init__(self, name, path=BP):
        super().__init__(name)
        self.path = path

    def commit(self):
        editor(self.path, "edit", operations=[dict(op="clear_function", name=self.name), *self.ops])
        print(self.name, flush=True)

    def now(self):
        return self.pure("GetGameTimeInSeconds", SYS)

    def ext_set(self, previous, target, owner, field, value):
        node = self.set(field, value, owner)
        self.put(node, "self", target)
        self.chain(previous, node)
        return node

    def exec_call(self, previous, function, owner="self", /, **kwargs):
        node = self.call(function, owner, **kwargs)
        self.chain(previous, node)
        return node


def declare(path, variables, functions):
    snap = editor(path, "inspect")
    existing = {v["name"] for v in snap["variables"]}
    graphs = {g["name"] for g in snap["graphs"]}
    ops = [dict(op="variable", **variable) for variable in variables if variable["name"] not in existing]
    ops.extend(dict(op="create_function", name=name, inputs=inputs)
               for name, inputs in functions.items() if name not in graphs)
    if ops:
        editor(path, "edit", operations=ops)
    editor(path, "compile")


def variable(name, kind, value, **kwargs):
    return dict(name=name, type=kind, value=str(value), **kwargs)


def prepare():
    declare(SAVE, [variable("CumulativeRevenue", "int64", 0), variable("LastCommittedRoundId", "string", "")], {})
    editor(SAVE, "save")
    inputs = [dict(name=field, type="int64") for field in FIELDS] + [dict(name="Status", type="string")]
    editor(WIDGET, "expose_widgets", widgets=list(VALUE_NAMES))
    declare(WIDGET, [], {"RefreshSettlement": inputs})
    declare(BP, [
        *[variable(n, "int64", 0) for n in ("SuccessfulDeliveries", "TimedOutOrders", "UnfinishedOrders", "CumulativeRevenue")],
        variable("BusinessDurationSeconds", "real", 300, subcategory="double"),
        variable("BusinessDeadline", "real", 0, subcategory="double"),
        variable("BusinessRoundId", "string", ""),
        variable("SettlementStatus", "string", ""),
        variable("BusinessSaveSlot", "string", "LSJ_BusinessHistory_v1"),
        variable("bBusinessStarted", "bool", "false"),
        variable("bBusinessClosed", "bool", "false"),
        variable("bSettlementSaved", "bool", "false"),
        variable("bShowSettlementUI", "bool", "true"),
        variable("BusinessHistory", "object", "None", type_object=SAVE_CLASS),
        variable("SettlementWidget", "object", "None", type_object=WIDGET_CLASS),
    ], {name: [] for name in ("StartBusiness", "UpdateBusiness", "EndBusiness", "ReadBusinessHistory",
                               "SaveBusinessResult", "RefreshSettlementUI", "ShowSettlement",
                               "ShowVRSettlement", "RestartBusiness", "ReturnToMainMenu", "ReopenSettlement")})


def read_history():
    g = DayGraph("ReadBusinessHistory")
    start = g.assign(g.name + "::entry", "BusinessHistory", "None")
    slot = g.get("BusinessSaveSlot")
    exists = g.exec_call(start, "DoesSaveGameExist", GAMEPLAY, SlotName=slot, UserIndex=0)
    present, absent = g.branch(Ref(exists, "ReturnValue"), exists)
    load = g.exec_call(present, "LoadGameFromSlot", GAMEPLAY, SlotName=slot, UserIndex=0)
    create = g.call("CreateSaveGameObject", GAMEPLAY)
    g.object(create, "SaveGameClass", SAVE_CLASS)
    g.chain(absent, create)
    for previous in (load, create):
        cast = g.add("cast", **{"class": SAVE_CLASS})
        g.put(cast, "Object", Ref(previous, "ReturnValue"))
        g.chain(previous, cast)
        save_ref = Ref(cast, "AsBP Business History Save")
        stored = g.assign(cast, "BusinessHistory", save_ref)
        g.assign(stored, "CumulativeRevenue", g.get_from(save_ref, SAVE_CLASS, "CumulativeRevenue"))
        g.assign(Ref(cast, "CastFailed"), "SettlementStatus", "历史存档读取失败，请重试")
    g.commit()


def start_business():
    g = DayGraph("StartBusiness")
    new, _ = g.branch(g.inverse(g.get("bBusinessStarted")), g.name + "::entry")
    previous = new
    for field, value in (
        ("bBusinessStarted", True), ("bBusinessClosed", False), ("bSettlementSaved", False),
        ("Revenue", 0), ("SuccessfulDeliveries", 0), ("TimedOutOrders", 0), ("UnfinishedOrders", 0),
        ("BusinessRoundId", g.pure("Conv_GuidToString", GUID, InGuid=g.pure("NewGuid", GUID))),
        ("BusinessDeadline", g.pure("Add_DoubleDouble", A=g.now(),
                                    B=g.pure("FMax", A=1, B=g.get("BusinessDurationSeconds")))),
    ):
        previous = g.assign(previous, field, value)
    history = g.exec_call(previous, "ReadBusinessHistory")
    g.exec_call(history, "K2_SetTimer", SYS, FunctionName="UpdateBusiness", Time=.1, bLooping=True,
                bMaxOncePerFrame=True)
    g.commit()


def update_business():
    g = DayGraph("UpdateBusiness")
    active = g.both(g.get("bBusinessStarted"), g.inverse(g.get("bBusinessClosed")))
    due = g.pure("GreaterEqual_DoubleDouble", A=g.now(), B=g.get("BusinessDeadline"))
    finish, _ = g.branch(g.both(active, due), g.name+"::entry")
    g.exec_call(finish, "EndBusiness")
    g.commit()


def stop_customers_and_tickets(g, previous):
    find = g.call("GetActorOfClass", GAMEPLAY)
    g.object(find, "ActorClass", CUSTOMER_SPAWNER)
    g.chain(previous, find)
    spawner = Ref(find, "ReturnValue")
    present, absent = g.branch(g.valid(spawner), find)
    disable = g.exec_call(present, "SetActorTickEnabled", ACTOR, self=spawner, bEnabled=False)
    previous = g.call("K2_ClearTimer", SYS, FunctionName="UpdateBusiness")
    g.chain(disable, previous)
    g.chain(absent, previous)
    for slot in (1, 2):
        previous = g.exec_call(previous, "K2_ClearTimer", SYS, FunctionName=f"TickTicketSwap{slot}")
        previous = g.exec_call(previous, f"StopTicketParticles{slot}")
        display = g.get(f"Ticket{slot}Display")
        has_display, missing = g.branch(g.valid(display), previous)
        hidden = g.exec_call(has_display, "SetVisibility", "/Script/Engine.SceneComponent", self=display,
                             bNewVisibility=False, bPropagateToChildren=False)
        reset = g.assign(hidden, f"Ticket{slot}Phase", 0)
        g.chain(missing, reset)
        previous = reset
    return previous


def end_business():
    g = DayGraph("EndBusiness")
    first, already = g.branch(g.inverse(g.get("bBusinessClosed")), g.name + "::entry")
    g.exec_call(already, "ReopenSettlement")
    previous = g.assign(first, "bBusinessClosed", True)
    for slot, state in ((1, "OrderState"), (2, "RightOrderState")):
        active, inactive = g.branch(g.enum_is(g.get(state), "NewEnumerator2"), previous)
        deadline = g.get(f"Order{slot}Deadline")
        armed = g.pure("Greater_DoubleDouble", A=deadline, B=0)
        # On a timer tick use the exact scheduled closing boundary, not a frame's overshoot.
        closing = g.pure("FMin", A=g.now(), B=g.get("BusinessDeadline"))
        due = g.pure("LessEqual_DoubleDouble", A=deadline, B=closing)
        expired, unfinished = g.branch(g.both(armed, due), active)
        counted_timeout = g.increment(expired, "TimedOutOrders")
        counted_unfinished = g.increment(unfinished, "UnfinishedOrders")
        fail = g.assign(counted_timeout, f"bTicket{slot}TimedOut", True)
        g.chain(counted_unfinished, fail)
        terminal = g.assign(fail, state, "NewEnumerator3")
        clear_deadline = g.assign(terminal, f"Order{slot}Deadline", 0)
        g.chain(inactive, clear_deadline)
        previous = clear_deadline
    previous = stop_customers_and_tickets(g, previous)
    saved = g.exec_call(previous, "SaveBusinessResult")
    g.exec_call(saved, "ShowSettlement")
    g.commit()


def save_result():
    g = DayGraph("SaveBusinessResult")
    eligible = g.both(g.get("bBusinessClosed"), g.inverse(g.get("bSettlementSaved")))
    pending, _ = g.branch(eligible, g.name + "::entry")
    # Load the last committed snapshot on every attempt, including retries after IO failure.
    read = g.exec_call(pending, "ReadBusinessHistory")
    history = g.get("BusinessHistory")
    valid, _ = g.branch(g.valid(history), read)
    round_id = g.get("BusinessRoundId")
    existing = g.get_from(history, SAVE_CLASS, "LastCommittedRoundId")
    same, fresh = g.branch(g.pure("EqualEqual_StrStr", STR, A=round_id, B=existing), valid)
    total = g.pure("Add_Int64Int64", A=g.get_from(history, SAVE_CLASS, "CumulativeRevenue"), B=g.get("Revenue"))
    changed = g.ext_set(fresh, history, SAVE_CLASS, "CumulativeRevenue", total)
    committed = g.ext_set(changed, history, SAVE_CLASS, "LastCommittedRoundId", round_id)
    write = g.exec_call(committed, "SaveGameToSlot", GAMEPLAY, SaveGameObject=history,
                        SlotName=g.get("BusinessSaveSlot"), UserIndex=0)
    saved, error = g.branch(Ref(write, "ReturnValue"), write)
    g.assign(error, "SettlementStatus", "保存失败，点击按钮可重试")
    copy_total = g.assign(saved, "CumulativeRevenue", g.get_from(history, SAVE_CLASS, "CumulativeRevenue"))
    g.chain(same, copy_total)
    mark = g.assign(copy_total, "bSettlementSaved", True)
    g.assign(mark, "SettlementStatus", "累计营业额已保存")
    g.commit()


def widget_values():
    g = DayGraph("RefreshSettlement", WIDGET)
    previous = g.name + "::entry"
    for field, widget_name in zip(FIELDS, VALUE_NAMES):
        value = g.as_string(g.arg(field))
        value = g.concat("¥ ", value) if field in ("Revenue", "CumulativeRevenue") else g.concat(value, " 单")
        node = g.call("SetText", TEXT_BLOCK, self=g.get(widget_name),
                      InText=g.pure("Conv_StringToText", TEXT, InString=value))
        g.chain(previous, node)
        previous = node
    g.exec_call(previous, "SetText", TEXT_BLOCK, self=g.get("SaveStatus"),
                InText=g.pure("Conv_StringToText", TEXT, InString=g.arg("Status")))
    g.commit()
    editor(WIDGET, "compile")


def refresh_ui():
    g = DayGraph("RefreshSettlementUI")
    visible, _ = g.branch(g.valid(g.get("SettlementWidget")), g.name+"::entry")
    args = {field: g.get(field) for field in FIELDS}
    g.exec_call(visible, "RefreshSettlement", WIDGET_CLASS, self=g.get("SettlementWidget"),
                Status=g.get("SettlementStatus"), **args)
    g.commit()


def show_settlement():
    g = DayGraph("ShowSettlement")
    enabled, _ = g.branch(g.both(g.get("bBusinessClosed"), g.get("bShowSettlementUI")), g.name+"::entry")
    pc = g.pure("GetPlayerController", GAMEPLAY, PlayerIndex=0)
    owner_ok, _ = g.branch(g.valid(pc), enabled)
    exists, missing = g.branch(g.valid(g.get("SettlementWidget")), owner_ok)
    create = g.add("create_widget")
    g.object(create, "Class", WIDGET_CLASS)
    g.put(create, "OwningPlayer", pc)
    g.chain(missing, create)
    retain = g.assign(create, "SettlementWidget", Ref(create, "ReturnValue"))
    refresh = g.exec_call(retain, "RefreshSettlementUI")
    g.chain(exists, refresh)
    vr, desktop = g.branch(g.pure("IsHeadMountedDisplayEnabled", HMD), refresh)
    g.exec_call(vr, "ShowVRSettlement")
    on_screen, off_screen = g.branch(g.pure("IsInViewport", USER_WIDGET, self=g.get("SettlementWidget")), desktop)
    add = g.exec_call(off_screen, "AddToViewport", USER_WIDGET, self=g.get("SettlementWidget"), ZOrder=100)
    cursor = g.ext_set(add, pc, PLAYER_CONTROLLER, "bShowMouseCursor", True)
    g.chain(on_screen, cursor)
    g.exec_call(cursor, "SetInputMode_UIOnlyEx", WIDGET_LIBRARY, PlayerController=pc, bFlushInput=True)
    g.commit()


def show_vr_settlement():
    g = DayGraph("ShowVRSettlement")
    valid, _ = g.branch(g.valid(g.get("SettlementWidget")), g.name+"::entry")
    pawn = g.add("cast", **{"class": PAWN})
    g.put(pawn, "Object", g.pure("GetPlayerPawn", GAMEPLAY, PlayerIndex=0))
    g.chain(valid, pawn)
    player = Ref(pawn, "AsBP XRPawn")
    menu = g.get_from(player, PAWN, "MenuReference")
    opened, absent = g.branch(g.valid(menu), pawn)
    toggle = g.exec_call(absent, "ToggleMenu", PAWN, self=player, bActiveMenuHandRight=False)
    ready, _ = g.branch(g.valid(menu), toggle)
    g.chain(opened, ready.node)
    display = g.get_from(menu, MENU, "Widget")
    g.exec_call(ready, "SetWidget", WIDGET_COMPONENT, self=display, Widget=g.get("SettlementWidget"))
    g.commit()


def reopen():
    g = DayGraph("ReopenSettlement")
    closed, _ = g.branch(g.get("bBusinessClosed"), g.name+"::entry")
    g.exec_call(closed, "ShowSettlement")
    g.commit()


def navigation(name, level):
    g = DayGraph(name)
    closed, _ = g.branch(g.get("bBusinessClosed"), g.name+"::entry")
    retry = g.exec_call(closed, "SaveBusinessResult")
    refresh = g.exec_call(retry, "RefreshSettlementUI")
    saved, _ = g.branch(g.get("bSettlementSaved"), refresh)
    travel = g.call("OpenLevelBySoftObjectPtr", GAMEPLAY, bAbsolute=True, Options="")
    g.object(travel, "Level", level + "." + level.rsplit("/", 1)[1])
    g.chain(saved, travel)
    g.commit()


def graph_snapshot(path, name):
    return next(graph for graph in editor(path, "inspect")["graphs"] if graph["name"] == name)


def pin(node, name):
    return next(p for p in node["pins"] if p["name"] == name)


def insert_after(g, node, output, inserted):
    links = pin(node, output)["links"]
    if links:
        g.ops.append(dict(op="break", node=node["id"], pin=output))
    g.chain(Ref(node["id"], output), inserted)
    return links


def reconnect(g, links, output):
    for link in links:
        g.put(link["node"], link["pin"], output)


def patch_existing():
    """Insert closure gates and counters into the real manager; preserve other graph wiring."""
    for name in (
        "AcceptOrder", "RefillLeftOrder", "RefillRightOrder", "CheckOrderPatience1", "CheckOrderPatience2",
        "SubmitServingTray1", "SubmitServingTray2", "DeliverTrayOrder1", "DeliverTrayOrder2",
        "FinishTicketSwap1", "FinishTicketSwap2", "ArmOrderPatience1", "ArmOrderPatience2",
    ):
        nodes = graph_snapshot(BP, name)["nodes"]
        if any(node["title"] == "Get bBusinessClosed" for node in nodes):
            continue
        entry = next(node for node in nodes if node["class"] == "K2Node_FunctionEntry")
        g = DayGraph(name)
        gate = g.add("branch")
        g.put(gate, "Condition", g.inverse(g.get("bBusinessClosed")))
        if name.startswith(("Deliver", "Submit", "Refill", "CheckOrderPatience")):
            tick = g.call("UpdateBusiness")
            links = insert_after(g, entry, "then", tick)
            g.chain(tick, gate)
        else:
            links = insert_after(g, entry, "then", gate)
        reconnect(g, links, Ref(gate, "then"))
        editor(BP, "edit", operations=g.ops)

    for slot in (1, 2):
        for name, marker, field in (
            (f"DeliverTrayOrder{slot}", "Set Revenue", "SuccessfulDeliveries"),
            (f"CheckOrderPatience{slot}", f"Set bTicket{slot}TimedOut", "TimedOutOrders"),
        ):
            nodes = graph_snapshot(BP, name)["nodes"]
            if any(node["title"] == f"Set {field}" for node in nodes):
                continue
            original = next(n for n in nodes if n["title"] == marker)
            g = DayGraph(name)
            update = g.set(field, g.pure("Add_Int64Int64", A=g.get(field), B=1))
            links = insert_after(g, original, "then", update)
            reconnect(g, links, Ref(update, "then"))
            editor(BP, "edit", operations=g.ops)
        # Keep all current versions of the submission graph's successful clearing chain.
        name = f"SubmitServingTray{slot}"
        nodes = graph_snapshot(BP, name)["nodes"]
        by_id = {n["id"]: n for n in nodes}
        clearer = next(n for n in nodes if n.get("function") == "ClearSubmittedTray")
        ops = []
        for link in pin(clearer, "execute")["links"]:
            source = by_id[link["node"]]
            if source["title"] == f"Set Tray{slot}PickupReadyTime":
                continue
            assert all(x["node"] == clearer["id"] for x in pin(source, link["pin"])["links"]), source["title"]
            ops.append(dict(op="break", node=source["id"], pin=link["pin"]))
        if ops:
            editor(BP, "edit", operations=ops)
        author_serving_trays.reject_submitted_order(slot)

    nodes = graph_snapshot(BP, "EventGraph")["nodes"]
    if not any(n.get("function") == "StartBusiness" for n in nodes):
        event = next(n for n in nodes if n["class"] == "K2Node_Event" and "BeginPlay" in n["title"])
        g = DayGraph("EventGraph")
        start = g.call("StartBusiness")
        links = insert_after(g, event, "then", start)
        reconnect(g, links, Ref(start, "then"))
        # A debug-only closing key lets desktop playtests check a whole round quickly.
        key = g.add("key", key="F10")
        debug, _ = g.branch(g.get("bDebugKeysEnabled"), Ref(key, "Pressed"))
        g.exec_call(debug, "EndBusiness")
        editor(BP, "edit", operations=g.ops)


def wire_widget_buttons():
    nodes = graph_snapshot(WIDGET, "EventGraph")["nodes"]
    g = DayGraph("EventGraph", WIDGET)
    for label, action in (("HomeStart", "RestartBusiness"), ("HomeQuit", "ReturnToMainMenu")):
        event = next(n for n in nodes if label in n["title"] and "On Clicked" in n["title"])
        if pin(event, "then")["links"]:
            g.ops.append(dict(op="break", node=event["id"], pin="then"))
        find = g.call("GetActorOfClass", GAMEPLAY)
        g.object(find, "ActorClass", MANAGER)
        g.chain(Ref(event["id"], "then"), find)
        cast = g.add("cast", **{"class": MANAGER})
        g.put(cast, "Object", Ref(find, "ReturnValue"))
        g.chain(find, cast)
        g.exec_call(cast, action, MANAGER, self=Ref(cast, "AsBP Order Manager"))
    # Retire the cloned menu's original disconnected click handlers.
    for node in nodes:
        if node["class"] not in ("K2Node_Event", "K2Node_ComponentBoundEvent"):
            g.ops.append(dict(op="remove_node", node=node["id"]))
    editor(WIDGET, "edit", operations=g.ops)
    editor(WIDGET, "compile")
    editor(WIDGET, "save")


def patch_menu_reopen():
    nodes = graph_snapshot(PAWN_BP, "ToggleMenu")["nodes"]
    if any(n.get("function") == "ReopenSettlement" for n in nodes):
        return
    menu_set = next(n for n in nodes if n["title"] == "Set MenuReference")
    g = DayGraph("ToggleMenu", PAWN_BP)
    find = g.call("GetActorOfClass", GAMEPLAY)
    g.object(find, "ActorClass", MANAGER)
    g.chain(menu_set["id"], find)
    cast = g.add("cast", **{"class": MANAGER})
    g.put(cast, "Object", Ref(find, "ReturnValue"))
    g.chain(find, cast)
    g.exec_call(cast, "ReopenSettlement", MANAGER, self=Ref(cast, "AsBP Order Manager"))
    editor(PAWN_BP, "edit", operations=g.ops)
    editor(PAWN_BP, "compile")
    editor(PAWN_BP, "save")


def build():
    prepare()
    author_menu_prices.prepare()
    author_menu_prices.patch_settlement()
    widget_values()
    read_history()
    start_business()
    update_business()
    end_business()
    save_result()
    refresh_ui()
    show_vr_settlement()
    show_settlement()
    reopen()
    navigation("RestartBusiness", "/Game/Wu/AAA")
    navigation("ReturnToMainMenu", "/Game/Wu/MainMenu/L_LSJ_Menu_Draft")
    patch_existing()
    editor(BP, "compile")
    editor(BP, "save")
    wire_widget_buttons()
    patch_menu_reopen()


if __name__ == "__main__":
    build()
