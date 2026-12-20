"""Check the clock animation and its timeout transitions in AAA PIE."""
import json
from pathlib import Path
from time import monotonic
import traceback

import unreal


level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
assert editor.get_editor_world().get_path_name() == "/Game/Wu/AAA.AAA"
assert not unreal.EditorLevelLibrary.get_pie_worlds(False)
report_path = Path(unreal.Paths.project_saved_dir()) / "Tests/Orders/order-clock-runtime.json"
report_path.parent.mkdir(parents=True, exist_ok=True)
report = {"passed": False}
manager_class = unreal.load_asset("/Game/Liushiji/Orders/BP_OrderManager").generated_class()
manager = None
started_at = monotonic()
breathing = []
ringing = []
armed_second = False
slowed = False


def save():
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def clock(n):
    ticket = manager.get_editor_property(f"Ticket{n}Widget")
    clock_frame = ticket.get_editor_property("CountdownClock")
    transform = clock_frame.get_editor_property("render_transform")
    rim = ticket.get_editor_property("ClockRim").get_editor_property("color_and_opacity")
    return dict(ticket=ticket.get_path_name(), mode=ticket.get_editor_property("CountdownMotion"),
                text=str(ticket.get_editor_property("ClockDigits").get_text()),
                scale=transform.scale.x, angle=transform.angle,
                offset=transform.translation.x, red=rim.r)


def stop(world):
    if world:
        unreal.GameplayStatics.set_global_time_dilation(world, 1)
    unreal.unregister_slate_post_tick_callback(handle)
    level.editor_request_end_play()


def tick(delta):
    global manager, armed_second, slowed
    world = None
    try:
        assert monotonic() - started_at < 35, "Clock test exceeded the expected play time"
        worlds = unreal.EditorLevelLibrary.get_pie_worlds(False)
        if not worlds:
            return
        world = worlds[0]
        if manager is None:
            manager = unreal.GameplayStatics.get_actor_of_class(world, manager_class)
        if manager is None or not manager.get_editor_property("Ticket1Widget"):
            return

        now = unreal.SystemLibrary.get_game_time_in_seconds(world)
        left, right = clock(1), clock(2)
        if "start" not in report:
            assert left["text"] == right["text"] == "04:00", (left, right)
            assert left["mode"] == right["mode"] == 1
            report["start"] = [left, right]
        if .25 < now < 2:
            assert left["angle"] == right["angle"] == 0
            assert left["red"] < .05 and right["red"] < .05
            breathing.append(left["scale"])
        if now > 4 and not armed_second:
            assert max(breathing) - min(breathing) > .05, breathing
            report["breathing_scale_range"] = [min(breathing), max(breathing)]
            manager.set_editor_property("Order1Deadline", now + 56)
            manager.call_method("ArmOrderPatience2")
            manager.set_editor_property("Order2Deadline", now + 60)
            unreal.GameplayStatics.set_global_time_dilation(world, 10)
            armed_second = True
        if now > 54 and not slowed:
            unreal.GameplayStatics.set_global_time_dilation(world, 1.5)
            slowed = True
        if 55.25 < now < 58.5:
            assert left["mode"] == 2 and right["mode"] == 1, (now, left, right)
            assert left["red"] > .30 and right["red"] < .05
            assert right["angle"] == right["offset"] == 0
            ringing.append(left["angle"])
            report.setdefault("order1_warning", [left, right])
        if left["mode"] == 3:
            assert left["text"] == "00:00" and left["red"] > .30
            assert manager.get_editor_property("Ticket1Phase") == 1
            report.setdefault("order1_expired", left)
        if (manager.get_editor_property("CurrentOrderId") != 1
                and manager.get_editor_property("Ticket1Phase") == 0
                and left["text"] == "04:00"):
            assert left["mode"] == 1 and left["red"] < .05
            assert left["ticket"] != report["start"][0]["ticket"]
            assert right["mode"] == 2 and manager.get_editor_property("RightOrderId") == 2
            assert "order1_expired" in report and max(ringing) > 7 and min(ringing) < -7
            assert manager.get_editor_property("Revenue") == 0
            report["shake_angle_range"] = [min(ringing), max(ringing)]
            report["order1_reset_order2_warning"] = [left, right]
            report["passed"] = True
            save()
            stop(world)
    except Exception:
        report["error"] = traceback.format_exc()
        save()
        stop(world)
        raise


save()
handle = unreal.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
result = {"report": str(report_path)}
