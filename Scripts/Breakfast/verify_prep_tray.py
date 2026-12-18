"""Desktop PIE tray checks in AAA. Pass mixed to test partial batches and tong handoff."""
import builtins
import sys
import time
import traceback
from pathlib import Path
import unreal as ue
root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())) / 'BreakfastChecks' / 'PrepTray'
root.mkdir(parents=True, exist_ok=True)
worlds = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
V = ue.Vector
mixed = 'mixed' in sys.argv[1:]
report = root / ('mixed.txt' if mixed else 'batch.txt')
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
    log('actors', [(i, len(actors(i))) for i in ['PrepTray', 'IngredientFridge', 'Steamer', 'BambooLid', 'YoutiaoStation', 'FryTongs']])
    check('one set', [len(actors(i)) for i in ['PrepTray', 'IngredientFridge', 'Steamer', 'BambooLid', 'YoutiaoStation', 'FryTongs']] == [1, 1, 2, 2, 1, 1])
    t = actors('PrepTray')[0]
    fr = actors('IngredientFridge')[0]
    k = actors('YoutiaoStation')[0]
    bun, siu = sorted(actors('Steamer'), key=lambda x: gp(x, 'IsShaomai'))

    def stock(n):
        return sum((vis(c(fr, n + str(i))) for i in range(6 if n == 'Cruller' else 10)))

    def pieces(a, n):
        return sum((vis(c(a, n + str(i))) for i in range(6)))

    def count():
        return [gp(t, n) for n in ['Buns', 'Sius', 'Sticks', 'Used', 'Cooked']]

    def over(a, dz=9):
        return loc(a) + V(0, 0, dz)

    def click(target, alt=False, hold=0.15):
        move(c(t, 'StaticMesh'), target)
        yield 0.15
        key = 'RightMouseButton' if alt else 'LeftMouseButton'
        cmd('Input.+key ' + key + ' 1')
        yield hold
        cmd('Input.-key ' + key)
        yield 0.16
        log('click', v(loc(t)), count(), gp(t, 'KindToTake'), gp(t, 'Matched'), gp(fr, 'IsOpen'), gp(k, 'FryState'), gp(k, 'BatchCount'))

    def photo(name, p, off, fov=53):
        focus(p, off, fov)
        yield 0.32
        shot(name)
        yield 0.29

    def pickup(a, offset=V(0, 0, 0)):
        move(hand, pos(c(a, 'GrabComponent')) + offset)
        yield 0.16
        e(True)
        yield 0.24
        check('E ' + a.get_name(), gp(c(a, 'GrabComponent'), 'bIsHeld'), gp(desktop, 'HeldGrab'))

    def putdown():
        e(False)
        yield 0.28
    mid = V(-264, -92, 118)
    top = V(-264, -92, 146)
    lower = V(-264, -92, 87)
    check('shelves', [stock(i) for i in ['Bun', 'Siu', 'Cruller']] == [10, 10, 6])
    check('two rows', all((abs(pos(c(fr, n + '0')).x - pos(c(fr, n + str(j))).x) > 12 for n, j in [('Bun', 5), ('Siu', 5), ('Cruller', 3)])))
    yield from photo('dock', loc(t), V(72, 28, 42))
    yield from pickup(t)
    yield from putdown()
    grab(t)
    yield 0.3
    if mixed:
        yield from click(mid)
        yield 0.56
        for target in [mid, lower, top, top, top]:
            yield from click(target)
        check('mixed', count() == [1, 1, 2, 6, False] and stock('Cruller') == 4, count())
        yield from photo('mixed', loc(t), V(46, 0, 52), 48)
        for a, used in [(bun, 5), (siu, 4)]:
            yield from click(over(a))
            yield from click(over(a))
            check('transfer only matching', gp(t, 'Used') == used and pieces(a, 'Raw') == 1)
        yield from click(over(bun))
        check('wrong basket', gp(t, 'Used') == 4 and pieces(bun, 'Raw') == 1)
        yield from click(over(k))
        check('two frying', gp(k, 'BatchCount') == 2 and vis(c(k, 'RawStick2')) and (not vis(c(k, 'RawStick3'))))
        yield from click(mid, hold=1.55)
        yield from click(over(bun))
        check('partial steam', count() == [1, 0, 0, 1, False] and pieces(bun, 'Raw') == 6)
        move(c(t, 'StaticMesh'), V(-130, -148, 120))
        yield from photo('sixfix', loc(bun), V(12, 35, 59), 48)
        release(t)
        yield 0.31
        tool = actors('FryTongs')[0]
        grab(tool)
        yield 0.24
        deadline = clock() + 10
        while gp(k, 'FryState') == 1 and clock() < deadline:
            yield 0.15
        check('two ready', gp(k, 'FryState') == 2)
        jaws = c(tool, 'BowlMouth')
        move(jaws, pos(c(k, 'CookedStick2')))
        yield 0.21
        mouse(True)
        yield 0.27
        check('lift one', gp(k, 'HeldFood') == 2)
        move(jaws, pos(slot0) + V(0, 0, 6))
        yield 0.28
        mouse(False)
        yield 0.36
        check('one remains', gp(k, 'BatchCount') == 1 and gp(k, 'FryState') == 2 and (not vis(c(k, 'CookedStick2'))) and vis(c(k, 'CookedStick')) and (len(actors('YoutiaoServing')) == 1))
        release(tool)
        yield 0.24
        grab(t)
        yield 0.26
        yield from click(over(k))
        check('raw and cooked separate', gp(t, 'Used') == 1 and gp(k, 'BatchCount') == 1)
        yield from click(over(bun), True)
        yield 4.38
        yield from click(over(bun))
        yield from click(over(bun))
        check('no overwrite', pieces(bun, 'Hot') == 6 and gp(t, 'Buns') == 1)
        release(t)
        yield 0.25
        a = actors('DimSumTongs')[0]
        grab(a)
        yield 0.25
        move(c(a, 'BowlMouth'), pos(c(bun, 'Piece5')) + V(0, 0, 2.4))
        yield 0.27
        mouse(True)
        yield 0.26
        check('sixth clippable', gp(a, 'Loaded') and (not vis(c(bun, 'Piece5'))))
        move(c(a, 'BowlMouth'), over(actors('BunBag')[0], 4))
        yield 0.28
        mouse(False)
        yield 0.37
        release(a)
        yield 0.22
        grab(t)
        yield 0.21
        yield from click(over(bun))
        check('last bun loaded', gp(t, 'Used') == 0 and pieces(bun, 'Raw') == 1 and (pieces(bun, 'Hot') == 5))
        release(t)
        yield 0.23
        return
    yield from click(mid)
    yield 0.5
    check('open', gp(fr, 'IsOpen'))
    move(c(t, 'StaticMesh'), V(-238, -38, 93))
    yield from photo('cold', V(-307, -92, 115), V(132, 0, 55), 56)
    yield from click(mid, hold=1.7)
    check('six buns', count() == [6, 0, 0, 6, False] and stock('Bun') == 4, count(), stock('Bun'))
    move(c(t, 'StaticMesh'), V(-230, -83, 116))
    yield from photo('tray', loc(t), V(48, 11, 51), 42)
    yield from click(top)
    check('no overflow', stock('Cruller') == 6)
    yield from click(over(bun))
    check('lid opens', gp(bun, 'Opened'))
    yield from click(over(bun))
    check('batch loaded', pieces(bun, 'Raw') == 6 and gp(t, 'Used') == 0, pieces(bun, 'Raw'))
    move(c(t, 'StaticMesh'), V(-163, -135, 101))
    yield from photo('six', loc(bun), V(13, 45, 58))
    yield from click(over(bun), True)
    check('lid closes', not gp(bun, 'Opened'))
    yield from click(lower, hold=1.7)
    check('six siu', count() == [0, 6, 0, 6, False] and stock('Siu') == 4)
    yield from click(over(siu))
    yield from click(over(siu))
    check('siu loaded', pieces(siu, 'Raw') == 6 and gp(t, 'Used') == 0)
    yield from click(over(siu), True)
    yield from click(top, hold=1.1)
    check('three sticks', count() == [0, 0, 3, 6, False] and stock('Cruller') == 3)
    yield from click(mid, True)
    yield 0.5
    check('refill', [stock(i) for i in ['Bun', 'Siu', 'Cruller']] == [10, 10, 6] and (not gp(fr, 'IsOpen')))
    yield from click(over(k))
    check('fry three', gp(k, 'BatchCount') == 3 and gp(k, 'FryState') == 1 and (gp(t, 'Used') == 0) and all((vis(c(k, n)) for n in ['RawStick', 'RawStick2', 'RawStick3'])))
    yield from click(over(k))
    check('reject early', gp(t, 'Used') == 0)
    move(c(t, 'StaticMesh'), V(-230, 50, 110))
    yield 1.7
    yield from photo('fry', loc(k), V(35, 4, 39), 45)
    yield 3.3
    yield from photo('gold', loc(k), V(35, 4, 39), 45)
    check('gold', gp(k, 'FryState') == 2 and all((vis(c(k, n)) for n in ['CookedStick', 'CookedStick2', 'CookedStick3'])))
    yield from click(over(k))
    check('collect batch', count() == [0, 0, 3, 6, True] and gp(k, 'FryState') == 0)
    yield from click(pos(slot0) + V(0, 0, 9))
    check('plate', gp(t, 'Used') == 0 and len(actors('YoutiaoServing')) == 1 and (gp(actors('YoutiaoServing')[0], 'CurrentCount') == 3))
    move(c(t, 'StaticMesh'), V(-111, 111, 110))
    yield from photo('serve', pos(slot0), V(12, -42, 54), 44)
    for a, kind, name in [(siu, 'Sius', 'ShaomaiBox'), (bun, 'Buns', 'BunBag')]:
        check('cooked ' + kind, pieces(a, 'Hot') == 6)
        yield from click(over(a))
        yield from click(over(a))
        check('collect ' + kind, gp(t, kind) == 6 and gp(t, 'Cooked') and (not pieces(a, 'Hot')))
        p = actors(name)[0]
        yield from click(over(p), hold=1.8)
        check('pack ' + name, gp(p, 'CurrentCount') == gp(p, 'MaxCount') and gp(t, kind) == 6 - gp(p, 'MaxCount'), gp(p, 'CurrentCount'))
    release(t)
    yield 0.33
    check('dock and keep', gp(t, 'Buns') == 2 and (loc(t) - gp(t, 'Home')).length() < 1)
    for a in [actors('DimSumTongs')[0], actors('FryTongs')[0], gp(bun, 'Lid')]:
        yield from pickup(a, V(6.2, 0, 0))
        yield from putdown()
start()
