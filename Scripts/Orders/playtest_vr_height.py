"""Simulate floor-space and eye-space head poses in the actual kitchen PIE level."""
import json
import time
import traceback
from pathlib import Path
import unreal as ue

worlds = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert not worlds.get_game_world()
assert worlds.get_editor_world().get_path_name() == "/Game/Wu/AAA.AAA"
report = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())) / "Tests/Orders/vr-height-calibration.json"
report.parent.mkdir(parents=True, exist_ok=True)
checks = []


def check(name, passed, observed=None):
    row = {"name": name, "passed": bool(passed)}
    if observed is not None:
        row["observed"] = observed
    checks.append(row)
    assert passed, (name, observed)


def xyz(v):
    return [round(v.x, 3), round(v.y, 3), round(v.z, 3)]


def run(w):
    pawn = ue.GameplayStatics.get_player_pawn(w, 0)
    components = pawn.get_components_by_class(ue.SceneComponent)
    camera = next(c for c in components if c.get_name() == "Camera")
    hand = next(c for c in components if c.get_name() == "MotionControllerLeftGrip")
    d = pawn.get_editor_property
    V = ue.Vector
    ground = V(158,82,0)
    check("desktop launch keeps its existing spawn and does not apply VR calibration",
          abs(pawn.get_actor_location().z-96)<.1 and not d("bVRHeightInitialized"),
          xyz(pawn.get_actor_location()))

    def simulate(pose, floor_origin, expected_offset, expected_height):
        camera.set_relative_location(pose, False, True)
        hand.set_relative_location(V(pose.x,pose.y,pose.z-55), False, True)
        pawn.call_method("ApplyVRHeightCalibration", (ground, pose, floor_origin))
        expected_hand = expected_height-55
        values = {"eye": xyz(camera.get_world_location()), "hand": xyz(hand.get_world_location()),
                  "offset": d("VRTrackingHeightOffset"), "pawn": xyz(pawn.get_actor_location())}
        return (abs(d("VRTrackingHeightOffset")-expected_offset)<.1 and
                abs(camera.get_world_location().z-expected_height)<.1 and
                abs(hand.get_world_location().z-expected_hand)<.1 and
                abs(camera.get_world_location().x-ground.x)<.1 and
                abs(camera.get_world_location().y-ground.y)<.1), values

    ok, observed = simulate(V(0,0,162),True,-3,159)
    check("correct floor origin applies the standing height adjustment to head and hands",ok,observed)
    camera.set_relative_location(V(0,0,100), False, True)
    check("crouching after calibration still changes eye height naturally",
          abs(camera.get_world_location().z-97)<.1)
    ok, observed = simulate(V(18,-12,150),True,-3,147)
    check("stage origin with horizontal tracking offset centers the actual spawn",ok,observed)
    ok, observed = simulate(V(0,0,0),False,162,162)
    check("eye-level runtime fallback restores sensible eye and controller height",ok,observed)
    ok, observed = simulate(V(0,0,42),True,120,162)
    check("implausibly low floor pose receives a one-time correction",ok,observed)
    ok, observed = simulate(V(0,0,125),True,-3,122)
    check("shorter standing height receives the same adjustment",ok,observed)

    # Exercise the actual projectile trace and actual teleport function, not a copied formula.
    ok, observed = simulate(V(0,0,0),False,162,162)
    check("local fallback ready for teleport",ok,observed)
    for name, point in (("出餐柜台前",V(156,126.5,0)), ("豆浆机前",V(277,-192,0))):
        # Kitchen art updates can obstruct the former fixed test point.
        # Exercise a reachable floor point nearby through the real teleport trace.
        valid = False
        for offset in (V(), V(-30,0,0), V(30,0,0), V(0,30,0), V(0,-30,0),
                       V(-60,0,0), V(60,0,0), V(0,60,0), V(0,-60,0)):
            pawn.call_method("StartTeleportTrace", ())
            pawn.call_method("TeleportTrace", (point+offset+V(0,0,100),V(0,0,-1)))
            valid=d("bValidTeleportLocation")
            if valid:
                break
        destination=d("ProjectedTeleportLocation")
        check(name+" teleport trace accepts a nearby kitchen floor point",valid,xyz(destination))
        pawn.call_method("EndTeleportTrace", ())
        pawn.call_method("TryTeleport", ())
        check(name+" teleport preserves the calibrated height and controller relation",
              abs(pawn.get_actor_location().z - destination.z - 162)<.1 and
              abs(camera.get_world_location().z - pawn.get_actor_location().z)<.1 and
              abs(camera.get_world_location().z-hand.get_world_location().z-55)<.1,
              {"pawn":xyz(pawn.get_actor_location()),"camera":xyz(camera.get_world_location()),
               "hand":xyz(hand.get_world_location()),"nav":xyz(destination)})


started=time.monotonic()


def tick(dt):
    w=worlds.get_game_world()
    if not w or time.monotonic()-started<2:
        return
    ue.unregister_slate_post_tick_callback(handle)
    try:
        run(w)
        result={"passed":True,"checks":checks}
    except Exception:
        result={"passed":False,"checks":checks,"error":traceback.format_exc()}
    report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    level.editor_request_end_play()


handle=ue.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
