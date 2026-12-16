"""Desktop PIE verification for the fryer in /Game/Wu/AAA. Uses simulated hand input and two batches."""
import builtins
import math
import sys
import time
import traceback
from pathlib import Path
import unreal as ue
root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())) / 'BreakfastChecks' / 'Youtiao'
root.mkdir(parents=True, exist_ok=True)
worlds = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
V = ue.Vector
report = root / 'test.txt'
assert not worlds.get_game_world()
assert worlds.get_editor_world().get_path_name() == '/Game/Wu/AAA.AAA'
assert not ue.HeadMountedDisplayFunctionLibrary.is_head_mounted_display_enabled(), 'Use desktop PIE for these checks'
report.write_text('Start\n')


def log(*s):
    with report.open('a', encoding='utf8') as f:
        print(*s, file=f)


def v(z):
    return tuple((round(x, 2) for x in (z.x, z.y, z.z)))


def check(name, ok, *d):
    log('PASS' if ok else 'FAIL', name, *d)
    if not ok:
        raise AssertionError(name)


def c(a, n):
    return next((x for x in a.get_components_by_class(ue.SceneComponent) if x.get_name() == n))


def gp(a, n):
    return a.get_editor_property(n)


def pos(x):
    return x.get_world_location()


def vis(x):
    return gp(x, 'visible')


def actors(name):
    return [a for a in ue.GameplayStatics.get_all_actors_of_class(w, ue.Actor) if a.get_class().get_name() == 'BP_' + name + '_C']


def grab(a):
    move(hand, pos(c(a, 'GrabComponent')))
    check('Grab ' + a.get_class().get_name(), c(a, 'GrabComponent').call_method('TryGrab', (hand,)))


def release(a):
    c(a, 'GrabComponent').call_method('TryRelease', ())


def cmd(s):
    ue.SystemLibrary.execute_console_command(w, s, pc)


def mouse(down):
    cmd('Input.+key LeftMouseButton 1' if down else 'Input.-key LeftMouseButton')


def e(down):
    cmd('Input.+key E 1' if down else 'Input.-key E')


def move(part, p):
    desktop.set_actor_location_and_rotation(desktop.get_actor_location() + p - pos(part), desktop.get_actor_rotation(), False, True)


def focus(q, offset=V(11, 72, 53), fov=55):
    cam.set_actor_location_and_rotation(q + offset, ue.MathLibrary.find_look_at_rotation(q + offset, q), False, True)
    pc.set_view_target_with_blend(cam)
    cam.get_component_by_class(ue.CameraComponent).set_field_of_view(fov)


def shot(n):
    destination = (root / (n + '.png')).as_posix()
    cmd(f'HighResShot 1000x720 filename="{destination}"')


def begin():
    global w, pc, desktop, hand, cam, trays, slot0, slot1
    w = worlds.get_game_world()
    if ue.GameplayStatics.get_world_delta_seconds(w) > 0.1:
        ue.GameplayStatics.set_global_time_dilation(w, 0.18)
    pc = ue.GameplayStatics.get_player_controller(w, 0)
    desktop = actors('DesktopGrabTest')[0]
    hand = c(desktop, 'DebugHand')
    cam = ue.GameplayStatics.get_all_actors_of_class(w, ue.CameraActor)[0]
    trays = sorted(actors('ServingTray'), key=lambda a: a.get_actor_location().x)
    slot0, slot1 = [c(trays[0], n) for n in ('ServingSlotLeft', 'ServingSlotRight')]
    log('loaded', w.get_path_name())


def clock():
    return ue.GameplayStatics.get_time_seconds(w)


def start():
    assert not worlds.get_game_world()

    def tick(dt):
        nonlocal mark, it
        if not worlds.get_game_world():
            if it is not None or time.monotonic() - requested > 55:
                ue.unregister_slate_post_tick_callback(h)
                log('Stopped before completion')
            return
        try:
            if it is None:
                begin()
                it = run()
                mark = clock() + 0.95
            dt_world = ue.GameplayStatics.get_world_delta_seconds(w)
            if dt_world > 0.115 and ue.GameplayStatics.get_global_time_dilation(w) > 0.2:
                ue.GameplayStatics.set_global_time_dilation(w, 0.18)
            if dt_world < 0.011 and ue.GameplayStatics.get_global_time_dilation(w) < 0.25:
                ue.GameplayStatics.set_global_time_dilation(w, 1.0)
            if clock() < mark:
                return
            delay = next(it, None)
            if delay is not None:
                mark = clock() + delay
                return
            log('FINISHED')
        except Exception:
            log(traceback.format_exc())
        ue.unregister_slate_post_tick_callback(h)
        try:
            mouse(False)
            e(False)
        except Exception:
            pass
        level.editor_request_end_play()
    requested = time.monotonic()
    mark = 0
    it = None
    h = ue.register_slate_post_tick_callback(tick)
    builtins._lsj_fry_test = tick
    level.editor_request_begin_play()


def loc(o):
    return o.get_actor_location()


def run():
    log('kitchen actors', [(a.get_name(), a.get_class().get_name()) for a in ue.GameplayStatics.get_all_actors_of_class(w, ue.Actor) if any(tag in a.get_class().get_name() for tag in ('Fry', 'Youtiao', 'Tongs'))])
    for actor in actors('YoutiaoStation'):
        log('station', v(loc(actor)), actor.get_parent_actor(), actor.get_attach_parent_actor(), actor.get_owner(), v(pos(c(actor,'TongsDock'))))
    check('One station and one pair of tongs', len(actors('YoutiaoStation')) == 1 and len(actors('FryTongs')) == 1)
    k = actors('YoutiaoStation')[0]
    t = actors('FryTongs')[0]
    jaws = c(t, 'BowlMouth')
    stick = c(k, 'Stick')
    cooked = c(k, 'CookedStick')
    check('Cooked mesh follows Stick', cooked.get_attach_parent() == stick)

    def golden():
        return vis(cooked) and not vis(raw) and not vis(stick)

    def shade():
        return cooked.get_material(0).get_scalar_parameter_value('Fry')
    center = loc(k)
    fridge = actors('IngredientFridge')[0]
    handle = c(fridge, 'HandleDock').child_actor
    dough = c(fridge, 'Cruller0')
    raw = c(k, 'RawStick')
    check('No counter stock', not vis(c(k, 'Dough')) and not vis(c(k, 'Tray')))
    check('Art mesh pair', raw.static_mesh.get_name() == 'SM_youtiao_raw' and cooked.static_mesh.get_name() == 'SM_youtiao')

    def toggle():
        grab(handle)
        yield 0.28
        release(handle)
        yield 0.56

    def state():
        return gp(k, 'FryState')

    def held():
        return gp(k, 'HeldFood')

    def clock_oil():
        return gp(k, 'SecondsInOil')

    def wait_oil(q):
        deadline = clock() + q + 1.5
        while clock_oil() < q and clock() < deadline:
            yield 0.07
        check('Heat advances to %.1fs' % q, clock_oil() >= q, state(), round(clock_oil(), 2))

    def reach(p):
        move(jaws, p)
        yield 0.18
        mouse(True)
        yield 0.32
        log('pinch', state(), held(), v(pos(jaws)), gp(t, 'Gripping'), gp(k, 'LastPress'), gp(t, 'Loaded'), gp(c(t, 'GrabComponent'), 'bIsHeld'), vis(stick), vis(dough))

    def drop(p):
        move(jaws, p)
        yield 0.2
        mouse(False)
        yield 0.36

    def start_batch():
        yield from reach(pos(dough))
        check('Pick raw dough', held() == 1 and (not vis(dough)) and vis(stick) and vis(raw) and not vis(cooked) and gp(t, 'Loaded'))
        move(jaws, center + V(0, 0, 11))
        yield 0.24
        check('Target bright', vis(c(k, 'AimL')) and vis(c(k, 'AimR')))
        mouse(False)
        yield 0.22
        check('Start sizzling', state() == 1 and held() == 0 and vis(c(k, 'Bubbles')) and c(k, 'OilPop0').is_active() and c(k, 'Sizzle').is_playing())
        move(jaws, center + V(15, -30, 21))
        yield 0.12

    def lift():
        yield from reach(pos(stick))
        check('Lift golden', held() == 2 and golden() and (not vis(c(k, 'Bubbles'))) and (not c(k, 'Sizzle').is_playing()))

    def snack():
        return [q for q in actors('YoutiaoServing') if c(q, 'DefaultSceneRoot').get_attach_parent() == slot0]
    log('Fryer', v(center), v(pos(dough)), v(pos(jaws)))
    check('Bound to basket', c(actors('Fryer')[0], 'YoutiaoKitchen').get_attach_parent().get_name() == 'BasketFrame')
    check('Station ready', gp(k, 'Utensil') == t and state() == 0 and vis(dough) and not vis(stick) and not vis(cooked))
    yield from toggle()
    check('Fridge open', gp(fridge, 'IsOpen'))
    focus(center + V(0, -27, 5), V(89, 5, 81), 58)
    yield 0.4
    shot('stage3')
    yield 0.34
    move(hand, pos(c(t, 'GrabComponent')))
    yield 0.23
    e(True)
    yield 0.32
    check('E grabs fryer tongs', gp(c(t, 'GrabComponent'), 'bIsHeld'))
    e(False)
    yield 0.34
    grab(t)
    yield 0.28
    yield from reach(pos(c(fridge, 'Bun0')))
    check('Fryer tongs reject buns', not held() and vis(c(fridge, 'Bun0')))
    mouse(False)
    yield 0.24
    yield from reach(pos(dough))
    yield from drop(center + V(1, -20, 6))
    log('miss', state(), held(), v(pos(jaws)), gp(t, 'Gripping'), gp(k, 'LastPress'))
    check('Miss restores raw dough', held() == state() == 0 and vis(dough) and (not vis(stick)))
    yield from start_batch()
    focus(center, V(35, 4, 39), 45)
    yield 0.23
    shot('splash3')
    yield 0.27
    small = stick.get_world_scale().z
    z = pos(stick).z
    yield from reach(pos(stick))
    check('Too early', held() == 0 and state() == 1)
    mouse(False)
    yield 0.22
    move(jaws, center + V(17, -34, 22))
    yield 0.16
    release(t)
    yield 0.28
    check('Tongs docked', (loc(t) - gp(t, 'Home')).length() < 0.2 and (not gp(c(t, 'GrabComponent'), 'bIsHeld')))
    yield from wait_oil(3.55)
    check('Rise and swell', pos(stick).z > z and stick.get_world_scale().z > small, small, z)
    shot('rise3')
    yield 0.38
    yield from wait_oil(5.95)
    check('Golden and ready', state() == 2 and 0.96 <= gp(k, 'FryColor') <= 1 and (not vis(c(k, 'Meter'))))
    check('Cooked model and color', golden() and abs(shade() - 0.98) < 0.01, shade())
    shot('gold3')
    yield 0.35
    focus(center + V(0, -12, 3), V(55, 2, 55), 45)
    yield 0.23
    shot('lamp')
    yield 0.29
    grab(t)
    yield 0.19
    yield from lift()
    move(jaws, center + V(0, 0, 13))
    yield 0.24
    check('Follows tongs', golden() and (pos(cooked) - pos(jaws)).length() < 1)
    shot('lift3')
    yield 0.3
    yield from drop(center + V(42, 13, 10))
    check('Missed plate restores food', held() == 0 and state() == 2 and golden() and abs(shade() - 0.98) < 0.01 and not snack())
    yield from lift()
    yield from drop(pos(slot0) + V(0, 0, 6))
    check('Served exactly one', len(snack()) == 1 and gp(snack()[0], 'CurrentCount') == 1 and (str(gp(snack()[0], 'FoodType')) == 'Food.Youtiao'))
    served = c(snack()[0], 'GoldenStick')
    check('Matching plated mesh', vis(served) and gp(served, 'static_mesh') == gp(cooked, 'static_mesh'))
    check('Basket empty after serving', not vis(cooked))
    check('Reset', state() == held() == 0 and not vis(dough) and (not vis(stick)) and (not vis(c(k, 'Bubbles'))) and (not c(k, 'Sizzle').is_playing()))
    release(t)
    yield 0.24
    cup = min(actors('GrabbableCup'), key=lambda a: loc(a).y)
    cup.call_method('AddLiquid', (250.0,))
    grab(cup)
    yield 0.24
    move(c(cup, 'StaticMesh'), pos(slot1) + V(0, 0, 4))
    yield 0.18
    release(cup)
    yield 0.4
    check('Soy and youtiao', c(cup, 'StaticMesh').get_attach_parent() == slot1 and len(snack()) == 1)
    focus(loc(trays[0]) + V(0, 0, 4), V(12, -42, 51), 47)
    yield 0.42
    shot('plate3')
    yield 0.4
    check('No automatic dough refill', not vis(dough))
    yield from toggle()
    check('Close refills crullers', vis(dough) and not gp(fridge, 'IsOpen'))
    yield from toggle()
    grab(t)
    yield 0.24
    yield from start_batch()
    focus(center, V(35, 4, 39), 45)
    yield from wait_oil(6.0)
    yield from lift()
    yield from drop(pos(slot0) + V(0, 0, 6))
    check('Occupied slot protected', len(snack()) == 1 and state() == 2 and (held() == 0) and (len(actors('YoutiaoServing')) == 1))
    move(jaws, center + V(32, 37, 18))
    yield 0.25
    deadline = clock() + 14
    while state() != 3 and clock() < deadline:
        yield 0.13
    log('Seconds until burnt', clock_oil())
    check('Frying stops when charred', 15.29 <= clock_oil() < 15.66 and (not vis(c(k, 'Bubbles'))))
    check('Burnt', state() == 3 and gp(k, 'FryColor') > 1.55)
    check('Only basket food charred', golden() and shade() > 1.55 and served.get_material(0) == gp(cooked, 'static_mesh').get_material(0), shade())
    shot('burn')
    yield 0.34
    yield from reach(pos(stick))
    check('Can remove burnt stick', held() == 3)
    yield from drop(pos(c(trays[1], 'ServingSlotLeft')) + V(0, 0, 6))
    check('Burnt discarded, reset', state() == 0 and held() == 0 and (len(actors('YoutiaoServing')) == 1) and not vis(dough))
    check('Cooked mesh hidden and color reset', not vis(cooked) and not vis(stick) and abs(shade() - 0.98) < 0.01)
    release(t)
    yield 0.31
start()
