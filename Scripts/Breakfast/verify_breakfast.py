"""UE editor PIE checks for AAA. Run from the Cmd box with py "path/to/verify_breakfast.py".
Choose tools, stock, combo (default), buns, box, cycles or steam_progress. Results and screenshots go to Saved/BreakfastChecks.
"""
import builtins
import math
import sys
import time
import traceback
from pathlib import Path

import unreal as ue

root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())) / 'BreakfastChecks'
root.mkdir(parents=True, exist_ok=True)
worlds = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
V = ue.Vector
scenario = sys.argv[1] if len(sys.argv) > 1 else 'combo'
assert scenario in ('tools', 'stock', 'combo', 'buns', 'box', 'cycles', 'steam_progress'), 'Expected tools, stock, combo, buns, box, cycles or steam_progress'
report = root / (scenario + '.txt')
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


def sim(x):
    return c(x, 'StaticMesh').is_simulating_physics()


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
    global fridge
    global w, pc, desktop, hand, cam, bao, mai, lid, small, tongs, spoon, pot, bowl, trays, slot0, slot1, jaws, tip, base, pan, lbase
    w = worlds.get_game_world()
    if ue.GameplayStatics.get_world_delta_seconds(w) > 0.1:
        ue.GameplayStatics.set_global_time_dilation(w, 0.18)
    pc = ue.GameplayStatics.get_player_controller(w, 0)
    desktop = actors('DesktopGrabTest')[0]
    hand = c(desktop, 'DebugHand')
    cam = ue.GameplayStatics.get_all_actors_of_class(w, ue.CameraActor)[0]
    bao, mai = sorted(actors('Steamer'), key=lambda a: a.get_actor_location().x)
    lid, small = [c(i, 'LidDock').child_actor for i in [bao, mai]]
    fridge = actors("IngredientFridge")[0]
    tongs = actors('DimSumTongs')[0]
    spoon = actors('CongeeLadle')[0]
    pot = actors('CongeePot')[0]
    bowl = min(actors('CongeeBowl'), key=lambda x: x.get_actor_location().x)
    trays = sorted(actors('ServingTray'), key=lambda a: a.get_actor_location().x)
    slot0, slot1 = [c(trays[0], n) for n in ('ServingSlotLeft', 'ServingSlotRight')]
    jaws = c(tongs, 'BowlMouth')
    tip = c(spoon, 'StaticMesh')
    base = c(bowl, 'StaticMesh')
    pan = c(pot, 'Soup')
    lbase = c(lid, 'StaticMesh')
    log('Loaded', w.get_path_name(), len(actors('BambooLid')))


def info():
    for a in [lid, small, tongs, bowl, spoon]:
        log(a.get_name(), v(a.get_actor_location()), sim(a), c(a, 'StaticMesh').get_collision_profile_name(), v(pos(c(a, 'GrabComponent'))))
    for s in [bao, mai]:
        log('Basket', gp(s, 'IsShaomai'), gp(s, 'Opened'), gp(s, 'Lid'), v(gp(s, 'ClosedCenter')), c(s, 'Hot0').static_mesh.get_name(), v(pos(c(s, 'Piece0'))))


def lidup(s, l):
    move(c(l, 'StaticMesh'), gp(s, 'ClosedCenter') + V(0, -19, 27))


def liddown(s, l):
    move(c(l, 'StaticMesh'), gp(s, 'ClosedCenter'))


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
            # A background editor can render only three frames per second.
            # Leave enough PIE frames between a forced input and its assertion.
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
    builtins._bf_test = tick
    level.editor_request_begin_play()


def loc(o):
    return o.get_actor_location()


def opened(s, l):
    grab(l)
    yield 0.2
    lidup(s, l)
    yield 0.21
    release(l)
    yield 0.22


def touch(pack):
    move(c(tongs, 'Carried'), loc(pack) + V(0, 0, 11))


def pinch(s, i):
    move(jaws, pos(c(s, 'Piece' + str(i))) + V(0, 0, 2.32))
    yield 0.18
    mouse(True)
    yield 0.23
    check('Pick', gp(tongs, 'Loaded'))


def deposit(pack):
    touch(pack)
    yield 0.27
    mouse(False)
    yield 0.37


def plate(pack, slot):
    grab(pack)
    yield 0.24
    move(c(pack, 'StaticMesh'), pos(slot) + V(0, 0, 5))
    yield 0.22
    release(pack)
    yield 0.36
    log('pack', v(loc(pack)), gp(pack, 'IsOnTray'), gp(pack, 'Replaced'), gp(pack, 'CurrentCount'))


def packages():
    return (actors('BunBag')[0], actors('ShaomaiBox')[0], actors('PancakeBag')[0], c(trays[0], 'ServingSlotSide'))


def make_pancake(wrap):
    station = actors('PancakeGriddle')[0]
    sp = gp(station, 'Spatula')
    lad = actors('BatterLadle')[0]
    source = c(gp(station, 'BatterBowl'), 'BowlBatter')
    head = c(lad, 'StaticMesh')
    blade = c(sp, 'BladeTip')
    center = pos(c(station, 'CookSurface'))
    carry = c(sp, 'CarriedPancake')
    radius = gp(station, 'PancakeRadius')

    def state():
        return gp(station, 'CookingState')
    grab(lad)
    yield 0.22
    move(head, pos(source) + V(0, 0, 2))
    yield 0.21
    move(head, center + V(0, 0, 16))
    yield 0.2
    mouse(True)
    yield 0.19
    mouse(False)
    yield 1.4
    check('Batter poured', state() == 1, state())
    release(lad)
    yield 0.3
    grab(sp)
    yield 0.24
    for i in range(7):
        ang = (i + 0.5) * math.pi / 4
        for r in (radius * 0.78, radius * 0.88):
            move(blade, center + V(math.cos(ang) * r, math.sin(ang) * r, 0.35))
            yield 0.12
    check('Heat', state() == 2, state())
    move(blade, center + V(32, 3, 15))
    yield 4.28
    check('Brush stage', state() == 4, state())
    move(blade, pos(c(station, 'SaucePool')))
    yield 0.29
    check('Dip', gp(station, 'SauceLoaded'))
    if scenario == 'tools':
        check('Visible sauce on new blade', vis(c(sp, 'SauceOnBlade')))
        move(blade, center + V(0, -6, 7))
        focus(center + V(0, 5, 4), V(16, 30, 40), 53)
        yield 0.3
        shot('spatula_sauce')
        yield 0.3
        check('No painting in air', gp(station, 'SauceCoverage') == 0)
    for n, row in enumerate((0.0, 0.28, 0.55, -0.28, -0.55, -0.78, 0.78)):
        y = row * radius
        edge = 0.9 * math.sqrt(radius ** 2 - y ** 2)
        for x in (-edge, 0.0, edge) if n % 2 == 0 else (edge, 0.0, -edge):
            if state() != 4:
                break
            move(blade, center + V(x, y, 0.03))
            yield 0.16
    check('Glaze', state() == 5, state(), gp(station, 'SauceCoverage'))
    yield 2.3
    check('Lift ready', state() == 3, state())
    display = c(station, 'CookedPancakeDisplay')
    lo, hi = display.get_local_bounds()
    edge = ue.MathLibrary.transform_location(display.get_world_transform(), V(hi.x, (lo.y + hi.y) * 0.5, 0))
    move(blade, V(edge.x, edge.y, center.z + 0.3))
    yield 0.19
    mouse(True)
    yield 0.22
    mouse(False)
    yield 0.29
    check('Cooked on spatula', gp(station, 'HasCarriedPancake') and vis(carry))
    if scenario == 'tools':
        move(blade, center + V(0, -4, 9))
        yield 0.28
        shot('spatula_lift')
        yield 0.3
    move(carry, pos(slot0) + V(0, 0, 6))
    yield 0.22
    mouse(True)
    yield 0.18
    mouse(False)
    yield 0.26
    check('No bare serving', gp(station, 'HasCarriedPancake') and slot0.get_num_children_components() == 0)
    move(carry, loc(wrap) + V(0, 0, 6))
    yield 0.29
    check('Wrapper highlighted', vis(c(wrap, 'Rim')))
    mouse(True)
    yield 0.21
    mouse(False)
    yield 0.34
    check('One wrapped pancake', not gp(station, 'HasCarriedPancake') and (not vis(carry)) and (gp(wrap, 'CurrentCount') == 1) and vis(c(wrap, 'Bing')) and vis(c(wrap, 'Stamp')), gp(wrap, 'CurrentCount'))
    move(blade, center + V(0, 0, 4))
    yield 0.15
    release(sp)
    yield 0.22
    focus(loc(wrap) + V(0, 0, 3), V(5, 34, 44), 46)
    yield 0.28
    shot('paper')
    yield 0.33
    yield from plate(wrap, slot0)
    check('Wrapped pancake on main slot', gp(wrap, 'IsOnTray') and c(wrap, 'StaticMesh').get_attach_parent() == slot0)


def add_cup():
    cup = min(actors('GrabbableCup'), key=lambda t: loc(t).y)
    cup.call_method('AddLiquid', (250.0,))
    grab(cup)
    yield 0.23
    move(c(cup, 'StaticMesh'), pos(slot1) + V(0, 0, 4))
    yield 0.16
    release(cup)
    yield 0.38
    check('Soy in drink slot', c(cup, 'StaticMesh').get_attach_parent() == slot1)


def check_combo():
    bag, box, wrap, side = packages()
    yield from make_pancake(wrap)
    yield from opened(bao, lid)
    grab(tongs)
    yield 0.24
    for i in (0, 1):
        yield from pinch(bao, i)
        yield from deposit(bag)
    release(tongs)
    yield 0.26
    yield from plate(bag, side)
    check('Bag side', gp(bag, 'CurrentCount') == 2 and c(bag, 'StaticMesh').get_attach_parent() == side)
    yield from add_cup()
    check('All three slots', all((s.get_num_children_components() == 1 for s in (slot0, side, slot1))))
    focus(loc(trays[0]) + V(0, 0, 5), V(5, -47, 58), 44)
    yield 0.39
    shot('combo')
    yield 0.45


def close_lid(s, l):
    grab(l)
    yield 0.18
    liddown(s, l)
    yield 0.19
    release(l)
    yield 0.3
    check('Lid closed', not gp(s, 'Opened'))


def take(pack):
    move(jaws, loc(pack) + V(0, 0, 3.2))
    yield 0.2
    mouse(True)
    yield 0.24
    check('Take from pack', gp(tongs, 'FromPack') and gp(tongs, 'Loaded'))


def put_back(s, i):
    move(c(tongs, 'Carried'), pos(c(s, 'Piece' + str(i))) + V(0, 0, 6))
    yield 0.23
    mouse(False)
    yield 0.36
    check('Returned to steamer', vis(c(s, 'Piece' + str(i))))


def count(pack):
    return gp(pack, 'CurrentCount')


def check_buns():
    bag, box, wrap, side = packages()
    check('Empty bag cannot grab', str(c(bag, 'StaticMesh').get_collision_profile_name()) == 'NoCollision')
    focus(loc(bag) + V(0, 0, 5.2), V(0, 36, 29), 45)
    yield 0.4
    shot('empty')
    yield 0.35
    yield from opened(bao, lid)
    grab(tongs)
    yield 0.22
    yield from pinch(bao, 0)
    yield from deposit(box)
    check('Wrong box rejected', vis(c(bao, 'Piece0')) and count(box) == 0)
    for i in range(4):
        yield from pinch(bao, i)
        touch(bag)
        yield 0.27
        check('Bag highlighted', vis(c(bag, 'Rim')))
        mouse(False)
        yield 0.4
        check('Add to bag', count(bag) == i + 1 and vis(c(bag, 'Item' + str(i))))
    check('Full bag', gp(bag, 'IsFull'))
    move(hand, loc(bag) + V(48, 10, 10))
    yield 0.32
    shot('buns4')
    yield 0.4
    yield from pinch(bao, 4)
    yield from deposit(bag)
    check('Fifth bun returned', count(bag) == 4 and vis(c(bao, 'Piece4')))
    yield from take(bag)
    yield from deposit(box)
    check('Restore after wrong destination', count(bag) == 4)
    for i in [0, 1]:
        yield from take(bag)
        yield from put_back(bao, i)
    check('Exactly two buns', count(bag) == 2 and (not gp(bag, 'IsFull')))
    release(tongs)
    yield 0.24
    shot('loaded')
    yield 0.4
    move(hand, pos(c(bag, 'GrabComponent')))
    yield 0.22
    e(True)
    yield 0.28
    check('Grab bag with E', gp(bag, 'HeldLast'))
    move(c(bag, 'StaticMesh'), pos(slot0) + V(0, 0, 5))
    yield 0.25
    e(False)
    yield 0.34
    check('Two buns on one slot', c(bag, 'StaticMesh').get_attach_parent() == slot0 and count(bag) == 2 and (len(actors('BunBag')) == 2))
    yield from add_cup()
    focus(loc(trays[0]) + V(0, 0, 5), V(6, -47, 58), 44)
    yield 0.35
    shot('twoSoy')
    yield 0.45
    yield from plate(bag, side)
    check('Reposition without duplicates', c(bag, 'StaticMesh').get_attach_parent() == side and len(actors('BunBag')) == 2)
    yield from close_lid(bao, lid)


def check_mai():
    bag, box, wrap, side = packages()
    focus(loc(box) + V(0, 0, 5.4), V(4, 33, 32), 46)
    yield 0.32
    yield from opened(mai, small)
    grab(tongs)
    yield 0.22
    for i in range(5):
        yield from pinch(mai, i)
        yield from deposit(box)
        check('Pack shaomai', count(box) == i + 1)
    release(tongs)
    yield 0.24
    yield from stock_basket(mai, small, [0, 1])
    yield from opened(mai, small)
    grab(tongs)
    yield 0.21
    yield from pinch(mai, 0)
    yield from deposit(box)
    move(hand, loc(box) + V(45, 18, 18))
    yield 0.31
    check('Full six', gp(box, 'IsFull') and count(box) == 6 and all((vis(c(box, 'Item' + str(i))) for i in range(6))))
    shot('mai6')
    yield 0.39
    yield from pinch(mai, 1)
    yield from deposit(box)
    check('Seventh rejected', count(box) == 6 and vis(c(mai, 'Piece1')))
    release(tongs)
    yield 0.25
    yield from plate(box, slot0)
    check('Box snapped', c(box, 'StaticMesh').get_attach_parent() == slot0 and len(actors('ShaomaiBox')) == 2)
    other = next((b for b in actors('ShaomaiBox') if b != box))
    grab(tongs)
    yield 0.22
    for i in range(3):
        yield from take(box)
        yield from deposit(other)
    check('Split into two boxes', count(box) == 3 and count(other) == 3)
    release(tongs)
    yield 0.28
    yield from plate(other, slot0)
    check('Occupied slot preserved', c(box, 'StaticMesh').get_attach_parent() == slot0 and (not gp(other, 'IsOnTray')) and ((loc(other) - gp(other, 'Home')).length() < 0.1))
    grab(spoon)
    yield 0.22
    for k in range(2):
        move(tip, pos(pan) + V(0, 0, 1))
        yield 0.24
        check('One ladle', gp(spoon, 'PortionMl') == 150)
        move(tip, pos(base) + V(0, 0, 18))
        yield 0.22
        mouse(True)
        yield 0.17
        mouse(False)
        yield 1.7
        check('Volume', gp(bowl, 'VolumeMl') == 150 * (k + 1))
    release(spoon)
    yield 0.3
    yield from plate_bowl()
    focus(loc(trays[0]) + V(0, 0, 4), V(-4, -44, 54), 47)
    yield 0.36
    shot('threeRice')
    yield 0.45
    yield from close_lid(mai, small)


def plate_bowl():
    grab(bowl)
    yield 0.23
    move(base, pos(slot1) + V(0, 0, 4))
    yield 0.21
    release(bowl)
    yield 0.42
    check('Porridge in drink slot', base.get_attach_parent() == slot1 and gp(bowl, 'OnTray'))


def check_empty_slot():
    box = next((x for x in actors('ShaomaiBox') if gp(x, 'IsOnTray')))
    other = next((x for x in actors('ShaomaiBox') if not gp(x, 'IsOnTray')))
    grab(tongs)
    yield 0.2
    for i in range(3):
        yield from take(box)
        yield from deposit(other)
    release(tongs)
    yield 0.24
    check('Empty pack removed from tray', slot0.get_num_children_components() == 0 and count(other) == 6 and (len(actors('ShaomaiBox')) == 1))
    yield from plate(other, slot0)
    check('Freed slot can be reused', c(other, 'StaticMesh').get_attach_parent() == slot0 and len(actors('ShaomaiBox')) == 2)


def check_steamers():
    check('Initial two closed baskets', not gp(bao, 'Opened') and (not gp(mai, 'Opened')) and (not gp(bao, 'IsShaomai')) and gp(mai, 'IsShaomai'))
    focus(V(-55, -249, 118), V(-5, 103, 67), 58)
    for k in range(5):
        log('Round', k + 1)
        for idx, (s, l) in enumerate([(bao, lid), (mai, small)]):
            name = 'Shaomai' if idx else 'Bun'
            piece = c(s, 'Piece' + str(k))
            check('Stock ' + name, all((vis(c(s, 'Piece' + str(j))) for j in range(5))) and (not gp(s, 'Opened')) and c(s, 'Leak0').is_active())
            grab(l)
            yield 0.18
            lidup(s, l)
            yield 0.24
            check('Jet ' + name, gp(s, 'Opened') and gp(s, 'BurstTime') > 0 and c(s, 'Jet1').is_active() and c(s, 'Wisp0').is_active())
            if k == 0 and (not idx):
                shot('steamOne')
                yield 0.21
                liddown(s, l)
                yield 0.08
                release(l)
                yield 0.21
                check('Rapid close', not gp(s, 'Opened'))
                grab(l)
                yield 0.18
                lidup(s, l)
                yield 0.25
                check('Burst cooldown', gp(s, 'Opened') and gp(s, 'Cooldown') < 2.3 and (gp(s, 'BurstTime') <= 0))
            release(l)
            yield 0.31
            check('Lid parked', gp(s, 'Opened') and (not sim(l)) and ((pos(c(l, 'StaticMesh')) - gp(s, 'ClosedCenter')).length() > 18))
            grab(tongs)
            yield 0.17
            if not k and (not idx):
                move(jaws, pos(piece) + V(0, 0, 15))
                mouse(True)
                yield 0.25
                check('Air pinch', not gp(tongs, 'Loaded'))
                mouse(False)
                yield 0.18
            move(jaws, pos(piece) + V(0, 0, 2.32))
            yield 0.12
            mouse(True)
            yield 0.23
            log('contact', gp(tongs, 'Loaded'), gp(tongs, 'Gripping'), gp(tongs, 'BestDist'), gp(tongs, 'CloseAlpha'), v(pos(jaws)), v(pos(piece)), gp(c(tongs, 'GrabComponent'), 'bIsHeld'), gp(tongs, 'Shaomai'), gp(s, 'Opened'))
            check('Pick ' + name, gp(tongs, 'Loaded') and gp(tongs, 'Shaomai') == bool(idx) and (not vis(piece)) and (sum((vis(c(s, 'Piece' + str(j))) for j in range(5))) == 4) and (gp(tongs, 'CloseAlpha') > 0.98))
            x = c(tongs, 'Carried').get_world_scale().x
            check('Compression', 0.94 < x < 0.976 if idx else 0.915 < x < 0.95, x)
            if k == 0 and (not idx):
                move(jaws, pos(piece) + V(0, 12, 25))
                yield 0.13
                mouse(False)
                yield 0.24
                check('Miss safely returned', not gp(tongs, 'Loaded') and vis(piece))
                move(jaws, pos(piece) + V(0, 0, 2.32))
                mouse(True)
                yield 0.23
            pack = actors('ShaomaiBox' if idx else 'BunBag')[0]
            yield from deposit(pack)
            check('Packed one ' + name, count(pack) == 1 and (not gp(tongs, 'Loaded')) and (not vis(piece)) and c(pack, 'PackHeat').is_active())
            yield from take(pack)
            yield from put_back(s, k)
            check('Empty pack', count(pack) == 0)
            release(tongs)
            yield 0.21
            check('Tongs home', (loc(tongs) - gp(tongs, 'Home')).length() < 0.1 and (not sim(tongs)))
            yield from close_lid(s, l)
        yield 2.5


def check_porridge():
    global bowl, base
    home = gp(bowl, 'Home')
    focus(V(123, -236, 104), V(0, 93, 75), 58)
    grab(spoon)
    yield 0.24
    move(tip, pos(base) + V(0, 0, 18))
    mouse(True)
    yield 0.25
    mouse(False)
    yield 0.22
    check('Empty spoon', gp(bowl, 'VolumeMl') == 0 and (not gp(spoon, 'Pouring')))
    for k in range(2 if scenario == 'tools' else 5):
        log('Round', k + 1)
        check('Fresh bowl', gp(bowl, 'VolumeMl') == 0 and (not vis(c(bowl, 'Surface'))) and (not gp(bowl, 'Full')))
        for j in range(2):
            if not gp(c(spoon, 'GrabComponent'), 'bIsHeld'):
                grab(spoon)
                yield 0.25
            move(tip, pos(pan) + V(0, 0, 1))
            yield 0.24
            check('Full spoon', gp(spoon, 'PortionMl') == 150 and vis(c(spoon, 'Rice')))
            if k == 0 and j == 0:
                if scenario == 'tools':
                    move(tip, pos(pan) + V(0, 0, 12))
                    focus(pos(tip) + V(0, 4, 4), V(33, 20, 24), 54)
                    yield 0.3
                    shot('ladle_full')
                    yield 0.3
                    move(tip, pos(base) + V(4, 0, 18))
                    yield 0.21
                    mouse(True)
                    yield 0.25
                    mouse(False)
                    yield 0.25
                    check('Lip outside bowl rejected', not gp(spoon, 'Pouring') and gp(spoon, 'PortionMl') == 150)
                    focus(pos(base) + V(0, 2, 14), V(35, 21, 18), 51)
                move(tip, pos(pan) + V(0, 0, 19))
                mouse(True)
                yield 0.18
                mouse(False)
                yield 0.24
                check('Off target ignored', gp(spoon, 'PortionMl') == 150 and (not gp(spoon, 'Pouring')))
            move(tip, pos(base) + V(0, 0, 18))
            yield 0.21
            mouse(True)
            yield 0.14
            mouse(False)
            yield 0.38
            check('Continues on click', 0 < gp(spoon, 'PortionMl') < 150 and gp(spoon, 'Pouring') and vis(c(spoon, 'Stream')) and (abs(gp(spoon, 'PortionMl') + gp(bowl, 'VolumeMl') - (j + 1) * 150) < 0.001))
            if k == 0 and j == 0:
                if scenario == 'tools':
                    check('Flow originates at lip', (gp(spoon, 'DropOrigin') - pos(c(spoon, 'PourLip'))).length() < 0.2)
                    shot('ladle_flow')
                    yield 0.15
                move(tip, pos(base) + V(-15, 0, 18))
                yield 0.1
                amt = gp(bowl, 'VolumeMl')
                check('Cut and drip', not gp(spoon, 'Pouring') and (not vis(c(spoon, 'Stream'))) and vis(c(spoon, 'Drop')))
                yield 0.44
                release(spoon)
                yield 0.34
                check('Preserve remainder', not vis(c(spoon, 'Drop')) and abs(gp(bowl, 'VolumeMl') - amt) < 0.001 and (abs(gp(spoon, 'PortionMl') + amt - 150) < 0.001) and ((pos(tip) - gp(spoon, 'Home')).length() < 0.1))
                grab(spoon)
                yield 0.27
                move(tip, pos(base) + V(0, 0, 21))
                yield 0.3
                check('Manual resume', not gp(spoon, 'Pouring'))
                mouse(True)
                yield 0.15
                mouse(False)
            yield 1.6
            check('Correct amount ' + str(j), abs(gp(bowl, 'VolumeMl') - (j + 1) * 150) < 0.01 and gp(spoon, 'PortionMl') < 0.001 and (not vis(c(spoon, 'Rice'))) and (gp(bowl, 'Full') == bool(j)) and (vis(c(bowl, 'FullRing')) == bool(j)) and vis(c(bowl, 'Surface')), gp(bowl, 'VolumeMl'))
            check('Surface height', abs(pos(c(bowl, 'Surface')).z - pos(base).z - (5.4 if j else 4.25)) < 0.04)
            if not k and (not j):
                release(spoon)
                yield 0.21
                grab(bowl)
                yield 0.19
                move(base, pos(slot1) + V(0, 0, 3))
                yield 0.18
                release(bowl)
                yield 0.32
                check('Half bowl not snapped', not gp(bowl, 'OnTray') and gp(bowl, 'VolumeMl') == 150)
                grab(bowl)
                yield 0.22
                move(base, home)
                yield 0.17
                release(bowl)
                yield 0.5
                check('Half still saved', gp(bowl, 'VolumeMl') == 150 and (pos(base) - home).length() < 2)
        if k == 0:
            move(tip, pos(pan) + V(0, 0, 1))
            yield 0.24
            move(tip, pos(base) + V(0, 0, 19))
            yield 0.16
            mouse(True)
            yield 0.2
            mouse(False)
            yield 0.29
            check('No overflow', gp(spoon, 'PortionMl') == 150 and (not gp(spoon, 'Pouring')) and (gp(bowl, 'VolumeMl') == 300))
        release(spoon)
        yield 0.35
        check('Ladle home', (pos(tip) - gp(spoon, 'Home')).length() < 0.1 and (not sim(spoon)))
        grab(bowl)
        yield 0.24
        move(base, pos(slot1) + V(0, 0, 4))
        yield 0.24
        release(bowl)
        yield 0.43
        check('Full bowl snapped', base.get_attach_parent() == slot1 and (not sim(bowl)) and gp(bowl, 'OnTray') and (gp(bowl, 'VolumeMl') == 300) and (str(gp(bowl, 'FoodType')) == 'Food.BlackRicePorridge'))
        check('Replacement in place', len(actors('CongeeBowl')) == 3 and gp(bowl, 'Replaced'), len(actors('CongeeBowl')))
        if k == 0:
            grab(bowl)
            yield 0.24
            other_slot = c(trays[1], 'ServingSlotRight')
            move(base, pos(other_slot) + V(0, 0, 3))
            yield 0.2
            release(bowl)
            yield 0.4
            check('Full bowl retained, only one refill', gp(bowl, 'VolumeMl') == 300 and base.get_attach_parent() == other_slot and (len(actors('CongeeBowl')) == 3))
        bowl.destroy_actor()
        yield 0.23
        bowl = min(actors('CongeeBowl'), key=lambda o: (o.get_actor_location() - home).length())
        base = c(bowl, 'StaticMesh')
    check('Clean station', len(actors('CongeeBowl')) == 2 and abs(gp(bowl, 'VolumeMl')) < 0.001)


def swing():
    target = not gp(fridge, 'IsOpen')
    handle = c(fridge, 'HandleDock').child_actor
    move(hand, pos(c(handle, 'GrabComponent')))
    yield 0.21
    e(True)
    yield 0.26
    log('handle', v(pos(hand)), v(pos(c(handle, 'StaticMesh'))), gp(fridge, 'DoorAlpha'))
    check('E on handle', gp(c(handle, 'GrabComponent'), 'bIsHeld'))
    e(False)
    yield 0.65
    check('Door opens' if target else 'Door shuts', gp(fridge, 'IsOpen') == target and abs(gp(fridge, 'DoorAlpha') - float(target)) < 0.01)


def stock_count(s, name='Piece'):
    return sum(vis(c(s, name + str(i))) for i in range(10 if name in ('Bun', 'Siu') else 6))


def transfer(s, src, i, accepted=True):
    source = c(fridge, src)
    move(jaws, pos(source))
    yield 0.19
    mouse(True)
    yield 0.22
    check('Cold pickup ' + src, gp(tongs, 'IsRaw') and gp(tongs, 'Loaded') and not vis(source) and not vis(c(fridge, src + 'Model')))
    check('Cold model', c(tongs, 'Morsel').static_mesh == c(fridge, src + 'Model').static_mesh and vis(c(tongs, 'Morsel')))
    move(c(tongs, 'Carried'), pos(c(s, 'Piece' + str(i))) + V(0, 0, 5))
    yield 0.23
    mouse(False)
    yield 0.32
    check('Delivery ' + src, gp(tongs, 'Delivered') == accepted and vis(source) != accepted, gp(tongs, 'Delivered'), vis(source))
    if accepted:
        raw = c(s, 'Raw' + str(i))
        check('Raw in basket', vis(raw) and raw.static_mesh == c(fridge, src + 'Model').static_mesh and not vis(c(s, 'Piece' + str(i))))


def stock_basket(s, l, indices):
    if not gp(fridge, 'IsOpen'):
        yield from swing()
    if not gp(s, 'Opened'):
        yield from opened(s, l)
    prefix = 'Siu' if s == mai else 'Bun'
    if stock_count(fridge, prefix) < len(indices):
        yield from swing()
        yield from swing()
    grab(tongs)
    yield 0.2
    for i in indices:
        index = next(j for j in range(10) if vis(c(fridge, prefix + str(j))))
        yield from transfer(s, prefix + str(index), i)
    release(tongs)
    yield 0.22
    yield from close_lid(s, l)
    yield gp(s, 'SteamSeconds') + 0.16
    check('Cooked supplied pieces', all(vis(c(s, 'Piece' + str(i))) for i in indices) and not stock_count(s, 'Raw'))


def check_stock():
    bag, box, wrap, side = packages()
    check('Empty at start', not any(stock_count(s, tag) for s in (bao, mai) for tag in ('Piece', 'Raw')))
    focus(loc(fridge) + V(-8, 36, 80), V(139, 18, 39), 52)
    yield 0.32
    shot('coldClosed')
    yield 0.32
    grab(tongs)
    yield 0.2
    move(jaws, pos(c(fridge, 'Bun0')))
    yield 0.18
    mouse(True)
    yield 0.26
    check('Closed door blocks pickup', not gp(tongs, 'Loaded'))
    mouse(False)
    yield 0.24
    release(tongs)
    yield 0.2
    yield from swing()
    shot('coldOpen')
    yield 0.35
    yield from opened(bao, lid)
    yield from close_lid(bao, lid)
    yield from opened(bao, lid)
    check('Empty lid cycle', stock_count(bao) == 0)
    yield from opened(mai, small)
    grab(tongs)
    yield 0.25
    move(jaws, pos(c(fridge, 'Bun0')))
    yield 0.22
    mouse(True)
    yield 0.23
    touch(bag)
    yield 0.34
    check('No raw package highlight', gp(tongs, 'IsRaw') and not vis(c(bag, 'Rim')))
    mouse(False)
    yield 0.3
    check('Raw not packable', count(bag) == 0 and vis(c(fridge, 'Bun0')))
    yield from transfer(mai, 'Bun0', 0, False)
    yield from transfer(bao, 'Bun0', 0)
    yield from transfer(bao, 'Bun1', 1)
    yield from transfer(mai, 'Siu0', 0)
    yield from transfer(mai, 'Siu1', 1)
    check('Stock reduced until closing', stock_count(fridge, 'Bun') == stock_count(fridge, 'Siu') == 8)
    move(jaws, pos(c(bao, 'Piece0')) + V(0, 0, 2))
    yield 0.22
    mouse(True)
    yield 0.23
    check('Cannot serve uncooked food', not gp(tongs, 'Loaded'))
    mouse(False)
    yield 0.24
    release(tongs)
    yield 0.2
    focus(loc(bao), V(4, 39, 53), 53)
    yield 0.25
    shot('rawBasket')
    yield 0.3
    yield from close_lid(bao, lid)
    yield from close_lid(mai, small)
    yield from opened(bao, lid)
    left = gp(bao, 'SteamLeft')
    yield 0.45
    check('Cooking paused', left > 0 and abs(gp(bao, 'SteamLeft') - left) < 0.01)
    yield from close_lid(bao, lid)
    yield from swing()
    check('Fridge restocked', stock_count(fridge, 'Bun') == stock_count(fridge, 'Siu') == 10)
    yield 3.1
    for s, l, pack, expected in [(bao, lid, bag, 'SM_baozi_shu'), (mai, small, box, 'SM_shaomai')]:
        yield from opened(s, l)
        yield 0.95
        check('Only two cooked', stock_count(s) == 2 and not stock_count(s, 'Raw') and stock_count(s, 'Hot') == 2)
        check('New model ' + expected, c(s, 'Hot0').static_mesh.get_name() == expected)
        focus(loc(s), V(3, 33, 46), 54)
        yield 0.25
        shot(expected)
        yield 0.33
        grab(tongs)
        yield 0.23
        yield from pinch(s, 0)
        check('Cooked in tongs', c(tongs, 'Morsel').static_mesh.get_name() == expected)
        yield from deposit(pack)
        check('Cooked in package', count(pack) == 1 and vis(c(pack, 'Packed0')) and c(pack, 'Packed0').static_mesh.get_name() == expected)
        release(tongs)
        yield 0.25
        yield from close_lid(s, l)
        yield from opened(s, l)
        check('No free food', stock_count(s) == 1)
        yield from plate(pack, slot0 if s == bao else side)
        check('On tray', gp(pack, 'IsOnTray'))
    focus(loc(trays[0]) + V(0, 0, 4), V(0, -36, 49), 48)
    yield 0.29
    shot('newPacks')
    yield 0.35


def check_tools():
    sp = actors('PancakeSpatula')[0]
    blade = c(sp, 'BladeTip')
    mouth = c(spoon, 'BowlMouth')
    for tool, visual, name, target, point in [
            (sp, 'SpatulaVisual', 'SM_Spatula', blade, V(0.27, 4.19, 28.71)),
            (spoon, 'LadleVisual', 'SM_zhou_ladle', mouth, V(-6, 1.02, 9.28))]:
        model = c(tool, visual)
        check(name, model.static_mesh.get_name() == name and vis(model) and not vis(c(tool, 'StaticMesh')))
        delta = (ue.MathLibrary.transform_location(model.get_world_transform(), point) - pos(target)).length()
        check('Contact point ' + name, delta < 0.2, delta)
        grip = c(tool, 'GrabComponent')
        log('initial', v(pos(grip)), v(pos(target)), v(loc(tool)))
        focus((pos(grip) + pos(target)) * 0.5, V(24, 21, 36), 59)
        yield 0.32
        shot(name + '_rest')
        yield 0.3
        move(hand, pos(grip))
        yield 0.28
        e(True)
        yield 0.35
        check('E grabs ' + name, gp(grip, 'bIsHeld'))
        if tool == spoon:
            move(mouth, pos(pan) + V(0, 0, 3))
            yield 0.2
            check('Hovering above pot rejected', gp(spoon, 'PortionMl') == 0)
            move(mouth, pos(pan) + V(18, 0, 0))
            yield 0.2
            check('Outside pot rejected', gp(spoon, 'PortionMl') == 0)
        e(False)
        yield 0.35
        check('Release ' + name, not gp(grip, 'bIsHeld'))
    yield from make_pancake(packages()[2])
    yield from check_porridge()


def check_steam_progress():
    manager = actors('OrderManager')[0]
    check('Four-minute orders and fifteen-minute business', gp(manager, 'OrderPatienceSeconds') == 240
          and gp(manager, 'BusinessDurationSeconds') == 900 and abs(gp(manager, 'BusinessDeadline') - 900) < 1)
    manager.call_method('RefillLeftOrder', ())
    manager.call_method('RefillRightOrder', ())
    yield 0.6
    for n in (1, 2):
        left = gp(manager, f'Order{n}Deadline') - clock()
        check(f'Order {n} deadline is four minutes', 238 <= left <= 241, left)

    def sample(s):
        display = c(s, 'SteamProgressDisplay')
        widget = display.get_user_widget_object()
        return vis(display), gp(gp(widget, 'SteamBar'), 'percent'), str(gp(widget, 'SteamStatus').get_text())

    if not gp(fridge, 'IsOpen'):
        yield from swing()
    for s, l, raw in ((bao, lid, 'Bun0'), (mai, small, 'Siu0')):
        kind = 'baozi' if s == bao else 'shaomai'
        check(kind + ' empty display hidden', not sample(s)[0], sample(s))
        yield from opened(s, l)
        grab(tongs)
        yield 0.24
        yield from transfer(s, raw, 0)
        release(tongs)
        yield 0.2
        check(kind + ' raw batch starts paused', sample(s)[0] and sample(s)[1] < .02 and '暂停' in sample(s)[2], sample(s))
        yield from close_lid(s, l)
        yield 0.5
        visible, before, label = sample(s)
        check(kind + ' live cooking bar', visible and 0 < before < 1 and '蒸制' in label, sample(s))
        focus(loc(s) + V(0, 0, 22), V(9, 76, 42), 60)
        yield 0.12
        shot(kind + '_steam_progress')
        yield from opened(s, l)
        paused = sample(s)[1]
        yield 0.35
        check(kind + ' opening pauses progress', paused >= before and abs(sample(s)[1] - paused) < .001
              and '暂停' in sample(s)[2], sample(s))
        yield from close_lid(s, l)
        yield gp(s, 'SteamSeconds')
        check(kind + ' completes and shows full bar', sample(s)[0] and sample(s)[1] == 1
              and '蒸熟' in sample(s)[2] and not gp(s, 'PendingRaw'), sample(s))
        yield from opened(s, l)
        grab(tongs)
        yield 0.2
        yield from pinch(s, 0)
        yield 0.2
        check(kind + ' removing last cooked piece hides bar', not sample(s)[0], sample(s))
        yield from deposit(packages()[0 if s == bao else 1])
        release(tongs)
        yield 0.2


def run():
    log('Scenario', scenario)
    if scenario in ('buns', 'combo', 'cycles'):
        yield from stock_basket(bao, lid, range(2 if scenario == 'combo' else 5))
    if scenario in ('box', 'cycles'):
        yield from stock_basket(mai, small, range(5))
    if scenario == 'steam_progress':
        yield from check_steam_progress()
    elif scenario == 'tools':
        yield from check_tools()
    elif scenario == 'stock':
        yield from check_stock()
    elif scenario == 'buns':
        yield from check_buns()
    elif scenario == 'box':
        yield from check_mai()
        yield from check_empty_slot()
    elif scenario == 'cycles':
        yield from check_steamers()
        yield from check_porridge()
    else:
        yield from check_combo()
start()
