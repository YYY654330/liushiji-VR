"""Run inside the UE editor with AAA open and play stopped."""
import json
from pathlib import Path
import traceback

import unreal


level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
assert editor.get_editor_world().get_path_name() == "/Game/Wu/AAA.AAA"
assert not unreal.EditorLevelLibrary.get_pie_worlds(False)
path = Path(unreal.Paths.project_saved_dir()) / "Tests/Orders/serving-tray-runtime.json"
path.parent.mkdir(parents=True, exist_ok=True)
report = {"passed": False, "checks": []}
measurement_fields = ("ScannedItems", "ScannedSoyMilk", "ScannedPancakes", "ScannedMinFill",
                      "bScannedUnsettled", "bScannedUnknown")
world = None
step = 0
level.editor_request_begin_play()


def save_report():
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def class_of(path):
    return unreal.load_asset(path).generated_class()


def prop(field):
    return manager.get_editor_property(field)


def submit(n, expected_revenue):
    manager.call_method(f"SubmitServingTray{n}")
    scan = {field: prop(field) for field in measurement_fields}
    assert prop("Revenue") == expected_revenue, (n, scan, prop("Revenue"), expected_revenue)
    return scan


def check(name, ok, observed=None):
    assert ok, (name, observed)
    report["checks"].append({"case": name, "observed": observed})
    save_report()


def tray(n):
    return prop(f"ServingTray{n}")


def place(item, n, slot_index):
    slot = sorted(tray(n).get_components_by_tag(unreal.SceneComponent, "ServingSlot"),
                  key=lambda component: component.get_name())[slot_index]
    item.root_component.detach_from_component()
    item.root_component.set_simulate_physics(True)
    item.set_actor_rotation(unreal.Rotator(), True)
    item.set_actor_location(slot.get_world_location() + unreal.Vector(0, 0, 3), False, True)
    item.root_component.set_physics_linear_velocity(unreal.Vector())
    item.root_component.set_physics_angular_velocity_in_degrees(unreal.Vector())
    placeable = item.get_component_by_class(placeable_class)
    placeable.call_method("PlaceAfterDrop")
    if item.root_component.get_attach_parent() != slot:
        food = placeable.get_editor_property("FoodType")
        offset = placeable.get_editor_property("PlacementOffset")
        matched = tray(n).call_method("FindMatchingSlot", args=(item.root_component, food, offset))
        raise AssertionError((item.get_name(), n, slot_index, str(item.get_actor_location()),
                              str(item.root_component.get_attach_parent()), item.root_component.is_simulating_physics(),
                              str(food), str(offset), str(matched), [c.get_name() for c in slot.get_children_components(False)]))


def remove(item, x):
    item.root_component.detach_from_component()
    item.set_actor_location(unreal.Vector(x, 168, 105), False, True)


def put_order(n):
    soy, cakes = (prop(f"Order{n}{food}Count") for food in ("SoyMilk", "Pancake"))
    foods = cups[:soy] + pancakes[:cakes]
    for i, food in enumerate(foods):
        place(food, n, i)
    return foods


def setup_test():
    global manager, cups, pancakes, placeable_class, old_revenue, price, served
    manager_class = class_of("/Game/Liushiji/Orders/BP_OrderManager")
    manager = unreal.GameplayStatics.get_actor_of_class(world, manager_class)
    food_path = "/Game/Liushiji/Blueprints"
    xr_path = "/Game/XRFramework/Blueprints"
    cups = unreal.GameplayStatics.get_all_actors_of_class(world, class_of(f"{xr_path}/BP_GrabbableCup"))
    pancakes = unreal.GameplayStatics.get_all_actors_of_class(world, class_of(f"{food_path}/BP_GrabbablePancake"))
    placeable_class = class_of(f"{food_path}/BP_TrayPlaceable")
    check("AAA binds distinct physical tray instances", prop("bUsePhysicalServingTrays") and tray(1) != tray(2))
    check("tray bindings follow the counter signs", tray(1).get_actor_location().x > tray(2).get_actor_location().x)
    positions = [round(item.get_actor_location().z, 2) for item in cups + pancakes]
    check("two cups and two pancakes stay on the worktop", len(cups) == len(pancakes) == 2 and all(96 < z < 110 for z in positions), positions)
    for cake in pancakes:
        mesh = cake.get_component_by_class(unreal.StaticMeshComponent)
        check("pancake mesh follows its grabbable body", mesh.is_visible() and mesh.get_attach_parent() == cake.root_component and mesh.get_world_scale().x > .1)

    old_revenue, price = prop("Revenue"), prop("OrderPrice")
    scan = submit(1, old_revenue)
    check("empty tray is refused", scan["ScannedItems"] == 0, scan)

    for cup, amount in zip(cups, (225.0, 190.0)):
        cup.call_method("AddLiquid", args=(amount,))
    for i, item in enumerate(cups):
        place(item, 1, i)
    for i, item in enumerate(pancakes):
        place(item, 2, i)
    scan = submit(1, old_revenue)
    check("scan reads the lower fill level for two real cups on the selected tray",
          scan["ScannedSoyMilk"] == 2 and abs(scan["ScannedMinFill"] - .76) < .001, scan)
    cups[1].call_method("AddLiquid", args=(35.0,))

    for i, food in enumerate(cups + pancakes):
        remove(food, 15 + i * 20)

    served = put_order(1)
    scan = submit(1, old_revenue + price)
    check("valid tray 1 is paid once and changes only order 1", scan["ScannedItems"] == len(served) and prop("Ticket1Phase") == 1 and prop("Ticket2Phase") == 0 and prop("PendingPickupOrder1Id") == 1, scan)
    submit(1, old_revenue + price)
    check("repeated submission is refused while the food is still present", prop("bTrayLocked") and not prop("bRightTrayLocked"))


def tick(delta):
    global world, step, served
    try:
        play_worlds = unreal.EditorLevelLibrary.get_pie_worlds(False)
        if not play_worlds:
            return
        world = play_worlds[0]
        now = unreal.SystemLibrary.get_game_time_in_seconds(world)
        assert now < 12, f"Timed out in test step {step}"
        if step == 0 and now >= 1.25:
            setup_test()
            step = 1
        elif step == 1 and prop("Ticket1Phase") == 0:
            check("new order appears with the old tray still occupied", prop("CurrentOrderId") == 3 and prop("RightOrderId") == 2 and prop("bTrayLocked"))
            for i, food in enumerate(served):
                remove(food, 35 + 20 * i)
            step = 2
        elif step == 2 and not prop("bTrayLocked"):
            check("empty tray unlocks automatically with no effect on the other order", prop("RightOrderId") == 2 and prop("LastCompletedLeftOrderId") == 1)
            served = put_order(2)
            scan = submit(2, old_revenue + price * 2)
            check("valid tray 2 is paid against the second order", scan["ScannedItems"] == len(served) and prop("PendingPickupOrder2Id") == 2, scan)
            for i, food in enumerate(served):
                remove(food, 35 + 20 * i)
            step = 3
        elif step == 3 and not prop("bRightTrayLocked"):
            served = put_order(1)
            scan = submit(1, old_revenue + price * 3)
            check("same tray can fulfill a second order", scan["ScannedItems"] == len(served) and prop("PendingPickupOrder1Id") == 3, scan)
            step = 4
        elif step == 4 and prop("Ticket2Phase") == 0:
            cake = pancakes[0]
            place(cake, 2, 0)
            tag = cake.get_component_by_class(placeable_class)
            tag.set_editor_property("FoodType", unreal.Name("Food.Other"))
            scan = submit(2, old_revenue + price * 3)
            check("unknown food is refused", scan["bScannedUnknown"], scan)
            report["passed"] = True
            save_report()
            unreal.unregister_slate_post_tick_callback(handle)
            level.editor_request_end_play()
    except Exception:
        report["error"] = traceback.format_exc()
        save_report()
        unreal.unregister_slate_post_tick_callback(handle)
        level.editor_request_end_play()
        raise


save_report()
handle = unreal.register_slate_post_tick_callback(tick)
result = {"report": str(path)}
