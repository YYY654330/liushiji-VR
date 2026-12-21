"""Keep the looping background track playing across menu and kitchen travel."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Orders"))
from author_serving_trays import GAMEPLAY, TrayGraph
from graph_tools import Ref, request

ROOT = "/Game/Liushiji/Audio"
INSTANCE = ROOT + "/BP_LSJGameInstance"
INSTANCE_CLASS = INSTANCE + ".BP_LSJGameInstance_C"
PLAYER = ROOT + "/BP_BackgroundMusic"
SOUND = ROOT + "/S_LSJ_BackgroundMusic.S_LSJ_BackgroundMusic"
AUDIO_COMPONENT = "/Script/Engine.AudioComponent"


def edit(path, action, **params):
    result = request(dict(blueprint=path, action=action, **params))
    if result.get("success") is False:
        raise RuntimeError(result)
    return result


def author_instance():
    snapshot = edit(INSTANCE, "inspect")
    if not any(v["name"] == "BackgroundMusicComponent" for v in snapshot["variables"]):
        edit(INSTANCE, "edit", operations=[dict(op="variable", name="BackgroundMusicComponent",
             type="object", type_object=AUDIO_COMPONENT, value="None")])
        edit(INSTANCE, "compile")
    graph = next(g for g in edit(INSTANCE, "inspect")["graphs"] if g["name"] == "EventGraph")
    if not any(n.get("function") == "Stop" for n in graph["nodes"]):
        g = TrayGraph("EventGraph")
        shutdown = g.add("event", event="ReceiveShutdown")
        component = g.get("BackgroundMusicComponent")
        valid, _ = g.branch(g.valid(component), shutdown)
        stop = g.call("Stop", AUDIO_COMPONENT, self=component)
        g.chain(valid, stop)
        edit(INSTANCE, "edit", operations=g.ops)
    print(edit(INSTANCE, "compile"), edit(INSTANCE, "save"), flush=True)


def author_player():
    graph = next(g for g in edit(PLAYER, "inspect")["graphs"] if g["name"] == "EventGraph")
    if not any(n.get("function") == "SpawnSound2D" for n in graph["nodes"]):
        begin = next(n for n in graph["nodes"] if n["class"] == "K2Node_Event"
                     and "BeginPlay" in n["title"])
        g = TrayGraph("EventGraph")
        cast = g.add("cast", **{"class": INSTANCE_CLASS})
        g.put(cast, "Object", g.pure("GetGameInstance", GAMEPLAY))
        g.chain(begin["id"], cast)
        instance = Ref(cast, "AsBP LSJGame Instance")
        component = g.get_from(instance, INSTANCE_CLASS, "BackgroundMusicComponent")
        exists, missing = g.branch(g.valid(component), cast)
        _, stopped = g.branch(g.pure("IsPlaying", AUDIO_COMPONENT, self=component), exists)
        resume = g.call("Play", AUDIO_COMPONENT, self=component, StartTime=0)
        g.chain(stopped, resume)

        spawn = g.call("SpawnSound2D", GAMEPLAY, VolumeMultiplier=1, PitchMultiplier=1,
                       StartTime=0, bPersistAcrossLevelTransition=True, bAutoDestroy=False)
        g.object(spawn, "Sound", SOUND)
        g.chain(missing, spawn)
        save = g.set("BackgroundMusicComponent", Ref(spawn, "ReturnValue"), INSTANCE_CLASS)
        g.put(save, "self", instance)
        g.chain(spawn, save)
        edit(PLAYER, "edit", operations=g.ops)
    print(edit(PLAYER, "compile"), edit(PLAYER, "save"), flush=True)


if __name__ == "__main__":
    author_instance()
    author_player()
