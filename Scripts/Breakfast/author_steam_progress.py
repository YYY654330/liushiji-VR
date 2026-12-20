"""Read the actual steamer timer and drive its world-space progress display."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Orders"))
from author_serving_trays import GAMEPLAY, TrayGraph
from graph_tools import TEXT, Ref, request

ROOT = "/Game/Liushiji/Breakfast"
WIDGET = ROOT + "/WBP_SteamProgress"
WIDGET_CLASS = WIDGET + ".WBP_SteamProgress_C"
STEAMER = ROOT + "/BP_Steamer"
SCENE = "/Script/Engine.SceneComponent"
WIDGET_COMPONENT = "/Script/UMG.WidgetComponent"
BAR = "/Script/UMG.ProgressBar"
LABEL = "/Script/UMG.TextBlock"


def edit(path, action, **params):
    result = request(dict(blueprint=path, action=action, **params))
    if result.get("success") is False:
        raise RuntimeError(result)
    return result


def ensure_function(path, name, inputs):
    if name not in {g["name"] for g in edit(path, "inspect")["graphs"]}:
        edit(path, "edit", operations=[dict(op="create_function", name=name, inputs=inputs)])
    edit(path, "compile")


def save_function(path, graph):
    edit(path, "edit", operations=[dict(op="clear_function", name=graph.name), *graph.ops])


def author_widget():
    edit(WIDGET, "expose_widgets", widgets=["SteamStatus", "SteamBar"])
    ensure_function(WIDGET, "SetSteamProgress", [
        dict(name="Progress", type="real", subcategory="double"),
        dict(name="Status", type="text"),
        dict(name="Tint", type="struct", type_object="/Script/CoreUObject.LinearColor"),
    ])
    g = TrayGraph("SetSteamProgress")
    percent = g.call("SetPercent", BAR, self=g.get("SteamBar"), InPercent=g.arg("Progress"))
    g.chain(g.name + "::entry", percent)
    color = g.call("SetFillColorAndOpacity", BAR, self=g.get("SteamBar"), InColor=g.arg("Tint"))
    g.chain(percent, color)
    label = g.call("SetText", LABEL, self=g.get("SteamStatus"), InText=g.arg("Status"))
    g.chain(color, label)
    save_function(WIDGET, g)
    print(edit(WIDGET, "compile"), edit(WIDGET, "save"), flush=True)


def author_steamer():
    ensure_function(STEAMER, "UpdateSteamProgress", [])
    g = TrayGraph("UpdateSteamProgress")
    display = g.get("SteamProgressDisplay")
    pending = g.get("PendingRaw")
    cooked = g.pure("IsVisible", SCENE, self=g.get("Piece0"))
    for n in range(1, 6):
        cooked = g.either(cooked, g.pure("IsVisible", SCENE, self=g.get(f"Piece{n}")))
    visible = g.either(pending, cooked)
    toggle = g.call("SetVisibility", SCENE, self=display, bNewVisibility=visible, bPropagateToChildren=False)
    g.chain(g.name + "::entry", toggle)
    showing, _ = g.branch(visible, toggle)

    camera = g.pure("GetPlayerCameraManager", GAMEPLAY, PlayerIndex=0)
    head = g.pure("GetCameraLocation", "/Script/Engine.PlayerCameraManager", self=camera)
    position = g.pure("K2_GetComponentLocation", SCENE, self=display)
    facing = g.pure("FindLookAtRotation", Start=position, Target=head)
    rotate = g.call("K2_SetWorldRotation", SCENE, self=display, NewRotation=facing,
                    bSweep=False, bTeleport=True)
    g.chain(showing, rotate)
    widget = g.add("cast", **{"class": WIDGET_CLASS})
    g.put(widget, "Object", g.pure("GetUserWidgetObject", WIDGET_COMPONENT, self=display))
    g.chain(rotate, widget)
    instance = Ref(widget, "AsWBP Steam Progress")

    duration = g.pure("FMax", A=g.get("SteamSeconds"), B=.001)
    elapsed = g.pure("Subtract_DoubleDouble", A=1, B=g.pure("Divide_DoubleDouble", A=g.get("SteamLeft"), B=duration))
    ratio = g.pure("FClamp", Value=elapsed, Min=0, Max=1)
    waiting, done = g.branch(pending, widget)
    paused, steaming = g.branch(g.get("Opened"), waiting)
    for source, progress, status, rgb in (
        (steaming, ratio, "蒸制中", (.95, .65, .18)),
        (paused, ratio, "已暂停 · 合盖续蒸", (.95, .65, .18)),
        (done, 1, "已蒸熟 · 可取出", (.27, .81, .42)),
    ):
        color = g.pure("MakeColor", R=rgb[0], G=rgb[1], B=rgb[2], A=1)
        call = g.call("SetSteamProgress", WIDGET_CLASS, self=instance, Progress=progress,
                      Status=g.pure("Conv_StringToText", TEXT, InString=status), Tint=color)
        g.chain(source, call)
    save_function(STEAMER, g)

    event = next(x for x in edit(STEAMER, "inspect")["graphs"] if x["name"] == "EventGraph")
    if not any(n.get("function") == "UpdateSteamProgress" for n in event["nodes"]):
        steam = next(n for n in event["nodes"] if n.get("function") == "SteamBatch")
        g = TrayGraph("EventGraph")
        g.chain(steam["id"], g.call("UpdateSteamProgress"))
        edit(STEAMER, "edit", operations=g.ops)
    print(edit(STEAMER, "compile"), edit(STEAMER, "save"), flush=True)


if __name__ == "__main__":
    author_widget()
    author_steamer()
