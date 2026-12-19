"""Author proximity- and task-aware VR hints without changing the tools' controls."""
from author_serving_trays import ACTOR, GAMEPLAY, GRAB, TrayGraph
from graph_tools import Ref, STR, TEXT, request

ROOT = "/Game/Liushiji/Interaction"
BP = ROOT + "/BP_VRInteractionHint"
WIDGET = ROOT + "/WBP_VRInteractionHint.WBP_VRInteractionHint_C"
PAWN = "/Game/XRFramework/Blueprints/BP_XRPawn.BP_XRPawn_C"
GRIDDLE = "/Game/Liushiji/Pancake/BP_PancakeGriddle.BP_PancakeGriddle_C"
BATTER_BOWL = "/Game/Liushiji/Pancake/BP_BatterBowl.BP_BatterBowl_C"
SYS = "/Script/Engine.KismetSystemLibrary"
SCENE = "/Script/Engine.SceneComponent"
CAMERA = "/Script/Engine.PlayerCameraManager"
WIDGET_COMPONENT = "/Script/UMG.WidgetComponent"
CHILD = "/Script/Engine.ChildActorComponent"
FRY_TONGS = "/Game/Liushiji/Breakfast/Youtiao/BP_FryTongs.BP_FryTongs_C"


def editor(action, **args):
    result = request(dict(blueprint=BP, action=action, **args))
    if result.get("success") is False:
        raise RuntimeError(result)
    return result


class HintGraph(TrayGraph):
    def commit(self):
        editor("edit", operations=[dict(op="clear_function", name=self.name), *self.ops])

    def location(self, component):
        return self.pure("K2_GetComponentLocation", SCENE, self=component)

    def hide(self, previous):
        self.chain(previous, self.call("HideHint"))

    def show(self, previous, key, message):
        self.chain(previous, self.call("ShowHint", Key=key, Message=message))

    def close_to(self, a, b, distance):
        return self.pure("LessEqual_DoubleDouble",
                         A=self.pure("Vector_DistanceSquared", V1=a, V2=b), B=distance**2)


def prepare():
    snap = editor("inspect")
    variables = {item["name"] for item in snap["variables"]}
    graphs = {item["name"] for item in snap["graphs"]}
    objects = {"TargetAnchor": SCENE, "ToolTip": SCENE, "TargetGrab": GRAB, "TargetDock": CHILD,
               "CookSurface": SCENE, "BatterSource": SCENE, "Griddle": GRIDDLE,
               "TargetActor": ACTOR, "BatterBowl": BATTER_BOWL}
    strings = {"GrabLabel": "", "UseKey": "Trigger · 扳机", "UseLabel": "",
               "CurrentKey": "", "CurrentMessage": "", "TargetDockName": ""}
    flags = ("bBell", "bBatterLadle", "bFryTongs", "bHintVisible")
    ops = [dict(op="variable", name=name, type="object", type_object=kind, value="None")
           for name, kind in objects.items() if name not in variables]
    ops.extend(dict(op="variable", name=name, type="string", value=value)
               for name, value in strings.items() if name not in variables)
    ops.extend(dict(op="variable", name=name, type="bool", value="false")
               for name in flags if name not in variables)
    funcs = {"UpdateHint": [], "HideHint": [], "ShowHeldHint": [], "ResolveDock": [], "ResolveSavedTarget": [],
             "BindTarget": [dict(name="Tool", type="object", type_object=ACTOR)],
             "ShowHint": [dict(name="Key", type="string"), dict(name="Message", type="string")]}
    ops.extend(dict(op="create_function", name=name, inputs=inputs)
               for name, inputs in funcs.items() if name not in graphs)
    if ops:
        editor("edit", operations=ops)
        editor("compile")


def hide_hint():
    g = HintGraph("HideHint")
    previous = g.assign(g.name + "::entry", "bHintVisible", False)
    node = g.call("SetVisibility", SCENE, self=g.get("HintDisplay"),
                  bNewVisibility=False, bPropagateToChildren=False)
    g.chain(previous, node)
    g.commit()


def show_hint():
    g = HintGraph("ShowHint")
    entry = g.name + "::entry"
    key, message = g.arg("Key"), g.arg("Message")
    display = g.get("HintDisplay")
    camera = g.pure("GetPlayerCameraManager", GAMEPLAY, PlayerIndex=0)
    head = g.pure("GetCameraLocation", CAMERA, self=camera)
    anchor = g.location(g.get("TargetAnchor"))
    position = g.pure("Add_VectorVector", A=anchor, B="0, 0, 26")
    facing = g.pure("FindLookAtRotation", Start=position, Target=head)
    transform = g.call("K2_SetWorldLocationAndRotation", SCENE,
                       self=display, NewLocation=position, NewRotation=facing,
                       bSweep=False, bTeleport=True)
    g.chain(entry, transform)
    visible = g.call("SetVisibility", SCENE, self=display,
                     bNewVisibility=True, bPropagateToChildren=False)
    g.chain(transform, visible)
    previous = g.assign(visible, "CurrentKey", key)
    previous = g.assign(previous, "CurrentMessage", message)
    previous = g.assign(previous, "bHintVisible", True)
    widget = g.add("cast", **{"class": WIDGET})
    g.put(widget, "Object", g.pure("GetUserWidgetObject", WIDGET_COMPONENT, self=display))
    g.chain(previous, widget)
    # The reusable panel has two independently bound text lines.
    instance = Ref(widget, "AsWBP VRInteraction Hint")
    previous = widget
    for field, value in (("LeftText", key), ("MessageText", message)):
        node = g.set(field, g.pure("Conv_StringToText", TEXT, InString=value), WIDGET)
        g.put(node, "self", instance)
        g.chain(previous, node)
        previous = node
    g.commit()


def held_hint():
    g = HintGraph("ShowHeldHint")
    ladle, regular = g.branch(g.get("bBatterLadle"), g.name + "::entry")
    g.show(regular, g.get("UseKey"), g.get("UseLabel"))
    has_station = g.both(g.valid(g.get("Griddle")), g.both(g.valid(g.get("CookSurface")), g.valid(g.get("BatterSource"))))
    station, no_station = g.branch(has_station, ladle)
    g.show(no_station, "Trigger · 扳机", "靠近电饼铛后倒面糊")
    tip = g.location(g.get("ToolTip"))
    surface_distance = g.pure("Vector_DistanceSquared", V1=tip,
                              V2=g.location(g.get("CookSurface")))
    bowl_distance = g.pure("Vector_DistanceSquared", V1=tip,
                           V2=g.location(g.get("BatterSource")))
    near_surface = g.both(g.pure("LessEqual_DoubleDouble", A=surface_distance, B=45**2),
                          g.pure("Less_DoubleDouble", A=surface_distance, B=bowl_distance))
    near_griddle, away = g.branch(near_surface, station)
    loaded = g.pure("Greater_DoubleDouble",
                    A=g.get_from(g.get("Griddle"), GRIDDLE, "LadleMl"), B=.5)
    full, empty = g.branch(loaded, near_griddle)
    g.show(full, "Trigger · 扳机", "按下扳机倒面糊")
    g.show(empty, "先舀取面糊", "将勺伸入面糊盆")
    near_bowl, away_bowl = g.branch(g.pure("LessEqual_DoubleDouble", A=bowl_distance, B=42**2), away)
    bowl_full, bowl_empty = g.branch(loaded, near_bowl)
    g.show(bowl_full, "已舀取面糊", "移动到电饼铛")
    g.show(bowl_empty, "靠近面糊盆", "将勺伸入面糊中")
    carrying, need_batter = g.branch(loaded, away_bowl)
    g.show(carrying, "移动煎饼勺", "靠近电饼铛后倒面糊")
    g.show(need_batter, "移动煎饼勺", "先到面糊盆舀取面糊")
    g.commit()


def update_hint():
    g = HintGraph("UpdateHint")
    resolve = g.call("ResolveDock")
    g.chain(g.name + "::entry", resolve)
    target_valid, invalid = g.branch(g.valid(g.get("TargetAnchor")), resolve)
    g.hide(invalid)
    pawn = g.add("cast", **{"class": PAWN})
    g.put(pawn, "Object", g.pure("GetPlayerPawn", GAMEPLAY, PlayerIndex=0))
    g.chain(target_valid, pawn)
    g.hide(Ref(pawn, "CastFailed"))
    player = Ref(pawn, "AsBP XRPawn")
    grab = g.get("TargetGrab")
    has_grab, no_grab = g.branch(g.valid(grab), pawn)
    holding, unheld = g.branch(g.get_from(grab, GRAB, "bIsHeld"), has_grab)
    g.chain(holding, g.call("ShowHeldHint"))

    near = []
    position = g.location(g.get("TargetAnchor"))
    for side in ("Left", "Right"):
        hand = g.get_from(player, PAWN, f"MotionController{side}Grip")
        free = g.inverse(g.valid(g.get_from(player, PAWN, f"HeldComponent{side}")))
        near.append(g.both(free, g.close_to(position, g.location(hand), 22)))
    close, away = g.branch(g.either(*near), unheld)
    g.chain(no_grab, close.node)
    g.hide(away)
    bell, tool = g.branch(g.get("bBell"), close)
    g.show(bell, "Trigger · 扳机", g.get("GrabLabel"))
    g.show(tool, "Grip · 握把键", g.get("GrabLabel"))
    g.commit()


def resolve_saved_target():
    """Resolve cross-actor component references after the level has been loaded."""
    g = HintGraph("ResolveSavedTarget")
    batter, other = g.branch(g.get("bBatterLadle"), g.name + "::entry")
    points, unavailable = g.branch(g.both(g.valid(g.get("Griddle")), g.valid(g.get("BatterBowl"))), batter)
    surface = g.assign(points, "CookSurface", g.get_from(g.get("Griddle"), GRIDDLE, "CookSurface"))
    source = g.assign(surface, "BatterSource", g.get_from(g.get("BatterBowl"), BATTER_BOWL, "BowlBatter"))
    target = g.get("TargetActor")
    known, _ = g.branch(g.valid(target), other)
    g.chain(source, known.node)
    g.chain(unavailable, known.node)
    named = g.inverse(g.pure("EqualEqual_StrStr", STR, A=g.get("TargetDockName"), B=""))
    docked, standalone = g.branch(named, known)

    missing_dock, _ = g.branch(g.inverse(g.valid(g.get("TargetDock"))), docked)
    components = g.call("K2_GetComponentsByClass", ACTOR, self=target)
    g.object(components, "ComponentClass", CHILD)
    loop = g.add("for_each")
    g.put(loop, "Array", Ref(components, "ReturnValue"))
    g.put(loop, "Exec", missing_dock)
    component = Ref(loop, "Array Element")
    name = g.pure("GetObjectName", SYS, Object=component)
    match, _ = g.branch(g.pure("EqualEqual_StrStr", STR, A=name, B=g.get("TargetDockName")), Ref(loop, "LoopBody"))
    g.assign(match, "TargetDock", component)

    missing_anchor, _ = g.branch(g.inverse(g.valid(g.get("TargetAnchor"))), standalone)
    bell, tool = g.branch(g.get("bBell"), missing_anchor)
    g.assign(bell, "TargetAnchor", g.pure("K2_GetRootComponent", ACTOR, self=target))
    g.chain(tool, g.call("BindTarget", Tool=target))
    g.commit()


def resolve_dock():
    g = HintGraph("ResolveDock")
    resolve = g.call("ResolveSavedTarget")
    g.chain(g.name + "::entry", resolve)
    valid, no_dock = g.branch(g.valid(g.get("TargetDock")), resolve)
    child = g.get_from(g.get("TargetDock"), CHILD, "ChildActor")
    spawned, missing = g.branch(g.valid(child), valid)
    g.assign(missing, "TargetAnchor", "None")
    existing, _ = g.branch(g.inverse(g.pure("EqualEqual_ObjectObject",
                                           A=g.get("ToolTip"),
                                           B=g.pure("K2_GetRootComponent", ACTOR, self=child))), spawned)
    g.chain(existing, g.call("BindTarget", Tool=child))
    dynamic, _ = g.branch(g.both(g.get("bFryTongs"), g.inverse(g.valid(g.get("TargetAnchor")))), no_dock)
    find = g.call("GetActorOfClass", GAMEPLAY)
    g.object(find, "ActorClass", FRY_TONGS)
    g.chain(dynamic, find)
    result = Ref(find, "ReturnValue")
    found, _ = g.branch(g.valid(result), find)
    g.chain(found, g.call("BindTarget", Tool=result))
    g.commit()


def bind_target():
    g = HintGraph("BindTarget")
    tool = g.arg("Tool")
    grab = g.add("cast", **{"class": GRAB})
    g.put(grab, "Object", g.component(tool, GRAB))
    g.chain(g.name + "::entry", grab)
    ref = Ref(grab, "AsBP Grab Component")
    previous = g.assign(grab, "TargetGrab", ref)
    previous = g.assign(previous, "TargetAnchor", ref)
    g.assign(previous, "ToolTip", g.pure("K2_GetRootComponent", ACTOR, self=tool))
    g.commit()


def tick():
    graph = next(g for g in editor("inspect")["graphs"] if g["name"] == "EventGraph")
    if any(node.get("function") == "UpdateHint" for node in graph["nodes"]):
        return
    g = HintGraph("EventGraph")
    event = g.add("event", event="ReceiveTick")
    g.chain(event, g.call("UpdateHint"))
    editor("edit", operations=g.ops)


def build():
    prepare()
    hide_hint()
    show_hint()
    held_hint()
    bind_target()
    resolve_saved_target()
    resolve_dock()
    update_hint()
    tick()
    result = editor("compile")
    assert result["errors"] == 0, result
    print(result, editor("save"), flush=True)


if __name__ == "__main__":
    build()
