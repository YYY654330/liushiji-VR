"""Exercise all 29 menu combinations on both actual AAA serving trays in PIE.

The temporary order fixture and spare fried portions are placed in the editor
before starting PIE. Do not save the level with these test actors.
"""
import json
import sys
import time
import traceback
from pathlib import Path
import unreal as ue

sys.path.insert(0, str(Path(ue.Paths.project_dir()).resolve() / "Scripts/Orders"))
from test_breakfast_orders import menu_combinations, PRODUCTS

editor = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert editor.get_editor_world().get_path_name() == "/Game/Wu/AAA.AAA"
report = Path(ue.Paths.project_saved_dir()) / "Tests/Orders/full-menu-delivery-pie.json"
report.parent.mkdir(parents=True, exist_ok=True)
checks = []
V = ue.Vector
CLASS = {
    "SoyMilk": "BP_GrabbableCup_C", "Pancake": "BP_PancakeBag_C", "Bun": "BP_BunBag_C",
    "Shaomai": "BP_ShaomaiBox_C", "Congee": "BP_CongeeBowl_C",
    "PreservedEggPorkPorridge": "BP_PreservedEggPorkPorridgeBowl_C", "Youtiao": "BP_YoutiaoServing_C",
}
SCANNED = dict(zip(PRODUCTS, ("ScannedSoyMilk", "ScannedPancakes", "ScannedBuns", "ScannedShaomai",
                            "ScannedCongee", "ScannedPreservedEggPorkPorridge", "ScannedYoutiao")))


def check(name, ok, observed=None):
    checks.append(dict(name=name, passed=bool(ok), observed=observed))
    assert ok, (name, observed)


def prop(obj, name):
    return obj.get_editor_property(name)


def actors(world, name):
    return [a for a in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor)
            if a.get_class().get_name() == name]


def slot(tray, suffix):
    return next(c for c in tray.get_components_by_class(ue.SceneComponent) if c.get_name() == "ServingSlot" + suffix)


def attach(item, target):
    rule = ue.AttachmentRule.KEEP_WORLD
    assert item.root_component.attach_to_component(target, "None", rule, rule, rule, False)


def free_item(world, food):
    candidates = actors(world, CLASS[food])
    for a in candidates:
        if a.root_component.get_attach_parent():
            continue
        if food == "SoyMilk" and prop(a, "FillAmountMl") > .01:
            continue
        if food in ("Pancake", "Bun", "Shaomai") and prop(a, "CurrentCount") != 0:
            continue
        if food in ("Congee", "PreservedEggPorkPorridge") and prop(a, "VolumeMl") > .01:
            continue
        return a
    raise AssertionError(("no free item", food, len(candidates)))


def prepare_item(world, fixture, food, count, target, volume=299.995):
    item = free_item(world, food)
    if food == "SoyMilk":
        item.call_method("AddLiquid", (225.0,))
    elif food in ("Pancake", "Bun", "Shaomai"):
        for _ in range(count):
            item.call_method("AddFood", ())
        check(food + " package count", prop(item, "CurrentCount") == count)
    elif food in ("Congee", "PreservedEggPorkPorridge"):
        fixture.call_method("FillBowl", (item, volume))
        check(food + " bowl green-ring full", prop(item, "Full") == (volume >= 299.99), prop(item, "VolumeMl"))
    else:
        fixture.call_method("FillYoutiao", (item, count))

    body = item.root_component
    if isinstance(body, ue.PrimitiveComponent):
        body.set_simulate_physics(False)
    item.set_actor_rotation(ue.Rotator(), True)
    item.set_actor_location(target.get_world_location() + V(0, 0, 4), False, True)
    if food == "SoyMilk":
        body.set_simulate_physics(True)
        body.set_physics_linear_velocity(V())
        body.set_physics_angular_velocity_in_degrees(V())
        placeable = next(c for c in item.get_components_by_class(ue.ActorComponent)
                         if c.get_class().get_name() == "BP_TrayPlaceable_C")
        placeable.call_method("PlaceAfterDrop", ())
    elif food in ("Pancake", "Bun", "Shaomai"):
        item.call_method("PlacePackage", ())
    elif food in ("Congee", "PreservedEggPorkPorridge") and volume >= 299.99:
        item.call_method("OnRelease", ())
    else:
        # The fryer serving routine attaches its created portion to the large slot.
        # Force an underfilled bowl onto a slot only for the rejection test.
        attach(item, target)
    check(food + " on correct serving slot", item.root_component.get_attach_parent() == target,
          str(item.root_component.get_attach_parent()))
    return item


def place_menu(world, fixture, tray, menu):
    used = set()
    for food in ("Congee", "PreservedEggPorkPorridge", "Pancake", "Youtiao", "Bun", "Shaomai", "SoyMilk"):
        count = menu.get(food, 0)
        if not count:
            continue
        allowed = ("Right",) if food in ("Congee", "PreservedEggPorkPorridge") else (
            ("Left",) if food in ("Pancake", "Youtiao") else (("Right", "Side") if food == "SoyMilk" else ("Left", "Side")))
        for _ in range(count if food == "SoyMilk" else 1):
            target = next(name for name in allowed if name not in used)
            used.add(target)
            prepare_item(world, fixture, food, 1 if food == "SoyMilk" else count, slot(tray, target))


def configure(fixture, manager, n, order_id, menu):
    fixture.call_method("ConfigureOrder", (manager, n, order_id, *(menu.get(food, 0) for food in PRODUCTS)))


def scan(manager, tray):
    manager.call_method("ScanServingTray", (tray,))
    return {food: prop(manager, field) for food, field in SCANNED.items()}


def run(world):
    fixture = actors(world, "BP_OrderDeliveryFixture_C")[0]
    manager = actors(world, "BP_OrderManager_C")[0]
    for spawner in actors(world, "BP_CustomerSpawner_C"):
        spawner.set_actor_tick_enabled(False)
    trays = {n: prop(manager, f"ServingTray{n}") for n in (1, 2)}
    prices = {food: prop(manager, f"{food}Price") for food in PRODUCTS}
    order_id = 1000

    # Replay the reported bowl problem and then correct the same order.
    for n, food in ((1, "Congee"), (2, "PreservedEggPorkPorridge")):
        order_id += 1
        configure(fixture, manager, n, order_id, {food: 1})
        bowl = prepare_item(world, fixture, food, 1, slot(trays[n], "Right"), volume=299.98)
        before = prop(manager, "Revenue")
        manager.call_method(f"SubmitServingTray{n}", ())
        check(food + " incomplete bowl rejected", prop(manager, "Revenue") == before and prop(manager, "bScannedUnsettled"))
        check(food + " wrong submission keeps same order and bowl", prop(manager, "CurrentOrderId" if n == 1 else "RightOrderId") == order_id
              and bowl.root_component.get_attach_parent() == slot(trays[n], "Right"))
        fixture.call_method("FillBowl", (bowl, 299.995))
        observed = scan(manager, trays[n])
        check(food + " near-capacity full bowl recognized", observed[food] == 1 and not prop(manager, "bScannedUnsettled"), observed)
        bell = next(b for b in actors(world, "BP_ServingBell_C") if prop(b, "TrayNumber") == n)
        bell.call_method("PressBell", ())
        check(food + " corrected bowl paid through actual bell", prop(manager, "Revenue") == before + prices[food], str(prop(manager, "LastMessage")))
        check(food + " automatically clears", not any(scan(manager, trays[n]).values()) and prop(manager, "ScannedItems") == 0)
        started_waiting = time.monotonic()
        while prop(manager, f"bOrder{n}PendingPickup") or prop(manager, f"Ticket{n}Phase") != 0:
            assert time.monotonic() - started_waiting < 30, (food, "automatic pickup or ticket animation timed out")
            yield .1
        check(food + " real pickup timer and ticket animation unlock tray",
              not prop(manager, "bTrayLocked" if n == 1 else "bRightTrayLocked"))

    fixture.call_method("UseFastAnimations", (manager,))
    for n in (1, 2):
        for menu in menu_combinations():
            order_id += 1
            label = f"tray {n} {menu}"
            configure(fixture, manager, n, order_id, menu)
            before = prop(manager, "Revenue")
            successes = prop(manager, "SuccessfulDeliveries")
            other_order = prop(manager, "RightOrderId" if n == 1 else "CurrentOrderId")
            place_menu(world, fixture, trays[n], menu)
            observed = scan(manager, trays[n])
            expected = {food: menu.get(food, 0) for food in PRODUCTS}
            check(label + " counts", observed == expected and not prop(manager, "bScannedUnsettled")
                  and not prop(manager, "bScannedUnknown"), observed)
            manager.call_method(f"SubmitServingTray{n}", ())
            price = sum(prices[food] * count for food, count in menu.items())
            check(label + " correct price and success", prop(manager, "Revenue") == before + price
                  and prop(manager, "SuccessfulDeliveries") == successes + 1, str(prop(manager, "LastMessage")))
            manager.call_method(f"SubmitServingTray{n}", ())
            check(label + " duplicate not paid", prop(manager, "Revenue") == before + price)
            scan(manager, trays[n])
            check(label + " automatic clearing", prop(manager, "ScannedItems") == 0)
            fixture.call_method("FinishPickup", (manager, n))
            check(label + " unlocked, other lane unchanged", not prop(manager, "bTrayLocked" if n == 1 else "bRightTrayLocked")
                  and prop(manager, "RightOrderId" if n == 1 else "CurrentOrderId") == other_order)
            yield .04


started = time.monotonic()
iterator = None
next_run = 0


def tick(dt):
    global iterator, next_run
    world = editor.get_game_world()
    if not world or time.monotonic() - started < 2 or time.monotonic() < next_run:
        return
    try:
        if iterator is None:
            iterator = run(world)
        next_run = time.monotonic() + next(iterator)
        return
    except StopIteration:
        result = dict(passed=True, checks=checks)
    except Exception:
        result = dict(passed=False, checks=checks, error=traceback.format_exc())
    ue.unregister_slate_post_tick_callback(handle)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    level.editor_request_end_play()


handle = ue.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
