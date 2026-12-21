"""In the menu level, verify music playback, looping and the real Start button travel."""
import json
import time
import traceback
from pathlib import Path
import unreal as ue

editor = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert editor.get_editor_world().get_path_name() == "/Game/Wu/MainMenu/L_LSJ_Menu_Draft.L_LSJ_Menu_Draft"
assert not editor.get_game_world()
report = Path(ue.Paths.project_saved_dir()) / "Tests/Orders/background-music-pie.json"
report.parent.mkdir(parents=True, exist_ok=True)
checks = []


def check(name, passed, observed=None):
    checks.append(dict(name=name, passed=bool(passed), observed=observed))
    assert passed, (name, observed)


def menu_widget(world):
    actors = ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor)
    for actor in actors:
        if actor.get_class().get_name() != "BP_Menu_C":
            continue
        for component in actor.get_components_by_class(ue.WidgetComponent):
            widget = component.get_user_widget_object()
            if widget and widget.get_class().get_name() == "WBP_LSJ_Home_C":
                return widget


started = time.monotonic()
stage = 0
music = None
instance = None
seeked_at = 0


def tick(dt):
    global stage, music, instance, seeked_at
    world = editor.get_game_world()
    if not world:
        return
    try:
        assert time.monotonic() - started < 40, "Menu or music did not reach the expected state"
        if stage == 0:
            if time.monotonic() - started < 2:
                return
            instance = ue.GameplayStatics.get_game_instance(world)
            check("custom game instance is active", instance.get_class().get_name() == "BP_LSJGameInstance_C")
            music = instance.get_editor_property("BackgroundMusicComponent")
            check("menu starts background music", music and music.is_playing(), str(music))
            sound = music.get_editor_property("sound")
            check("imported track loops at 30 percent volume", sound.get_name() == "S_LSJ_BackgroundMusic"
                  and sound.get_editor_property("looping") and abs(sound.get_editor_property("volume") - .3) < .001,
                  dict(sound=sound.get_name(), duration=sound.get_editor_property("duration")))
            # Seek close to the end so the looping behavior can be exercised quickly.
            music.play(sound.get_editor_property("duration") - 1)
            seeked_at = time.monotonic()
            stage = 1
        if stage == 1 and time.monotonic() - seeked_at >= 3:
            check("music is still playing after reaching the loop boundary", music.is_playing())
            widget = menu_widget(world)
            if not widget:
                return
            button = widget.get_editor_property("HomeStart")
            check("main menu Start button is present", bool(button))
            button.on_clicked.broadcast()
            stage = 2
            return
        if stage == 2 and ue.GameplayStatics.get_current_level_name(world, True) == "AAA":
            current = ue.GameplayStatics.get_game_instance(world)
            check("Start opens the kitchen", current == instance)
            check("same audio component is still playing in kitchen",
                  current.get_editor_property("BackgroundMusicComponent") == music and music.is_playing())
            ue.GameplayStatics.open_level(world, "/Game/Wu/MainMenu/L_LSJ_Menu_Draft")
            stage = 3
            return
        if stage != 3 or ue.GameplayStatics.get_current_level_name(world, True) != "L_LSJ_Menu_Draft":
            return
        check("returning to menu retains the same audio component",
              ue.GameplayStatics.get_game_instance(world).get_editor_property("BackgroundMusicComponent") == music
              and music.is_playing())
        result = dict(passed=True, checks=checks)
    except Exception:
        result = dict(passed=False, checks=checks, error=traceback.format_exc())
    ue.unregister_slate_post_tick_callback(handle)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    level.editor_request_end_play()


handle = ue.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
