"""Run in the Unreal editor with AAA open; exercises the physical tray and the actual closing timer."""
import json
import time
import traceback
from pathlib import Path
from uuid import uuid4

import unreal as ue

worlds = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert not worlds.get_game_world()
assert worlds.get_editor_world().get_path_name() == "/Game/Wu/AAA.AAA"
root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())) / "Tests/Orders"
root.mkdir(parents=True, exist_ok=True)
report = root / "day-settlement-pie.json"
slot = "LSJ_DevSettlementPIE_" + uuid4().hex
checks = []
details = {"test_slot": slot}


def check(name, passed, observed=None):
    row = {"name": name, "passed": bool(passed)}
    if observed is not None:
        row["observed"] = observed
    checks.append(row)
    assert passed, (name, observed)


def prop(obj, key):
    return obj.get_editor_property(key)


def component(actor, name):
    return next(c for c in actor.get_components_by_class(ue.SceneComponent) if c.get_name() == name)


def run(world):
    actors = ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor)
    manager = next(a for a in actors if a.get_class().get_name() == "BP_OrderManager_C")
    pc = ue.GameplayStatics.get_player_controller(world, 0)
    def value(name):
        return prop(manager, name)

    # Each playtest uses its own fresh slot. Never write the real player history.
    manager.set_editor_property("BusinessSaveSlot", slot)
    manager.call_method("ReadBusinessHistory", ())
    check("business starts with the fifteen-minute deadline", value("bBusinessStarted") and
          abs(value("BusinessDeadline") - 900) < 1, value("BusinessDeadline"))
    check("current round has a unique saved identifier", bool(value("BusinessRoundId")))
    spawner = next((a for a in actors if a.get_class().get_name() == "BP_CustomerSpawner_C"), None)
    if spawner:
        spawner.set_actor_tick_enabled(False)

    manager.call_method("RefillLeftOrder", ())
    manager.call_method("RefillRightOrder", ())
    yield 1.5
    check("both orders are active before submission",
          value("Order1Deadline") > 0 and value("Order2Deadline") > 0,
          [value("Order1Deadline"), value("Order2Deadline")])
    order_id = value("CurrentOrderId")
    order_deadline = value("Order1Deadline")

    # Deliberately place an empty cup on the actual serving tray.
    tray = value("ServingTray1")
    cup = next(a for a in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor)
               if a.get_class().get_name() == "BP_GrabbableCup_C")
    cup_root = cup.root_component
    position = component(tray, "ServingSlotRight")
    cup_root.set_simulate_physics(False)
    cup.set_actor_location(position.get_world_location() + ue.Vector(0,0,5), False, True)
    rule = ue.AttachmentRule.KEEP_WORLD
    check("empty cup placed on the real serving tray",
          cup_root.attach_to_component(position, "None", rule, rule, rule, False))
    manager.call_method("SubmitServingTray1", ())
    check("the bad submission scans the actual cup", value("ScannedItems") >= 1, value("ScannedItems"))
    check("bad submission keeps the food on the tray", cup_root.get_attach_parent() == position)
    check("bad submission keeps order and original timer",
          value("CurrentOrderId") == order_id and value("Order1Deadline") == order_deadline and
          value("Revenue") == 0 and value("SuccessfulDeliveries") == 0)
    cup_root.detach_from_component(ue.DetachmentRule.KEEP_WORLD, ue.DetachmentRule.KEEP_WORLD,
                                  ue.DetachmentRule.KEEP_WORLD, False)
    cup.set_actor_location(ue.Vector(40,100,120), False, True)

    products = ("SoyMilk", "Pancake", "Bun", "Shaomai", "Congee", "PreservedEggPorkPorridge", "Youtiao")
    counts = [value("Order1"+food+"Count") for food in products]
    price = sum(count*value(food+"Price") for count,food in zip(counts,products))
    args = (order_id,1,*counts[:2],.95,False,False,*counts[2:])
    manager.call_method("TryDeliverMenuTray", args)
    check("corrected order earns exactly its price once",
          value("Revenue") == price and value("SuccessfulDeliveries") == 1, price)
    manager.call_method("TryDeliverMenuTray", args)
    check("repeated bell result does not pay again",
          value("Revenue") == price and value("SuccessfulDeliveries") == 1)

    # Accelerate only the development world. The production settings stay at 300s.
    ue.GameplayStatics.set_global_time_dilation(world, 20)
    started = time.monotonic()
    while not value("bBusinessClosed"):
        if time.monotonic() - started > 100:
            raise AssertionError(("business timer did not close", ue.GameplayStatics.get_time_seconds(world)))
        yield .3
    ue.GameplayStatics.set_global_time_dilation(world, 1)
    check("an actual expired order increments the timeout count", value("TimedOutOrders") >= 1,
          value("TimedOutOrders"))
    check("timer automatically closes without a debug key", value("bBusinessClosed"))
    check("timed-out orders earn nothing", value("Revenue") == price)
    check("completed business is saved exactly once", value("bSettlementSaved") and value("CumulativeRevenue") == price)
    widget = value("SettlementWidget")
    check("settlement widget is created and visible in desktop PIE", widget and widget.is_in_viewport())
    rendered = {}
    for name in ("SuccessfulValue","TimedOutValue","UnfinishedValue","DailyValue","TotalValue","SaveStatus"):
        rendered[name] = str(prop(widget, name).get_text())
    details["rendered"] = rendered
    check("the visible summary contains the actual success count and totals",
          rendered["SuccessfulValue"] == "1 单" and rendered["DailyValue"] == f"¥ {price}" and
          rendered["TotalValue"] == f"¥ {price}")
    check("the visible summary contains the actual timeout and unfinished counts",
          rendered["TimedOutValue"] == f'{value("TimedOutOrders")} 单' and
          rendered["UnfinishedValue"] == f'{value("UnfinishedOrders")} 单')
    # The in-game settlement page can be reopened without another commit.
    manager.call_method("EndBusiness", ())
    check("reopening summary leaves revenue unchanged", value("CumulativeRevenue") == price)
    history = ue.GameplayStatics.load_game_from_slot(slot,0)
    check("disk SaveGame contains the same total", history and prop(history,"CumulativeRevenue") == price)
    details["revenue"] = price
    ue.SystemLibrary.execute_console_command(world, "Shot SHOWUI", pc)
    yield .7


started = time.monotonic()
next_run = started + 2
iterator = None


def finish(error=None):
    world = worlds.get_game_world()
    if world:
        ue.GameplayStatics.set_global_time_dilation(world, 1)
    result = {"passed": error is None, "checks": checks, "details": details}
    if error:
        result["error"] = error
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    ue.unregister_slate_post_tick_callback(handle)
    level.editor_request_end_play()


def tick(delta):
    global iterator, next_run
    if time.monotonic() < next_run:
        return
    world = worlds.get_game_world()
    if not world:
        if time.monotonic()-started > 60:
            finish("PIE did not start")
        return
    try:
        if iterator is None:
            iterator = run(world)
        delay = next(iterator, None)
        if delay is None:
            finish()
        else:
            next_run = time.monotonic()+delay
    except Exception:
        finish(traceback.format_exc())


handle = ue.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
