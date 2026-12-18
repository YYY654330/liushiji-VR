"""Keep the XR hand pose input and object grabbing synchronized on all mapped controllers."""
from author_serving_trays import ACTOR, GAMEPLAY, GRAB, PRIMITIVE, SYS, TrayGraph
from graph_tools import Ref, request


PAWN = "/Game/XRFramework/Blueprints/BP_XRPawn"
HAND = "/Script/HeadMountedDisplay.MotionControllerComponent"
SCENE = "/Script/Engine.SceneComponent"
REACH_CM = 15
SEARCH_INTERVAL = .12


def editor(action, **args):
    result = request(dict(blueprint=PAWN, action=action, **args))
    if result.get("success") is False:
        raise RuntimeError(result)
    return result


class GrabGraph(TrayGraph):
    def commit(self):
        editor("edit", operations=[dict(op="clear_function", name=self.name), *self.ops])
        print(self.name, len(self.ops), flush=True)


def prepare():
    snap = editor("inspect")
    variables = {v["name"] for v in snap["variables"]}
    graphs = {g["name"] for g in snap["graphs"]}
    ops = []
    if "VRGrabResult" not in variables:
        ops.append(dict(op="variable", name="VRGrabResult", type="object", type_object=GRAB, value="None"))
    for name, value in [("VRGrabBestDistanceSquared", REACH_CM**2),
                        *[(f"VR{side}{field}", initial) for side in ("Left","Right")
                          for field,initial in (("NextGrabTime", 0), ("LastPoseTime", -100))]]:
        if name not in variables:
            ops.append(dict(op="variable", name=name, type="real", subcategory="double", value=str(value)))
    functions = {
        "FindVRGrabComponent": [dict(name="Hand", type="object", type_object=HAND)],
        **{f"HandleVRGrip{side}": [dict(name="Strength", type="real", subcategory="double"),
                                  dict(name="bPoseSample", type="bool")] for side in ("Left", "Right")},
    }
    for name, inputs in functions.items():
        if name not in graphs:
            ops.append(dict(op="create_function", name=name, inputs=inputs))
    if ops:
        editor("edit", operations=ops)
    editor("compile")


def available(g, ref):
    return g.both(g.inverse(g.get_from(ref, GRAB, "bIsHeld")),
                  g.inverse(g.enum_is(g.get_from(ref, GRAB, "GrabType"), "NewEnumerator0")))


def find_nearby():
    g = GrabGraph("FindVRGrabComponent")
    hand = g.arg("Hand")
    reset = g.assign(g.name+"::entry", "VRGrabResult", "None")
    distance_reset = g.assign(reset, "VRGrabBestDistanceSquared", REACH_CM**2)
    # Keep the original precise physical grab query as the first choice.
    precise = g.call("GetGrabComponentNearMotionController", MotionController=hand)
    g.chain(distance_reset, precise)
    candidate = Ref(precise, "NearestComponent")
    valid, missing = g.branch(g.valid(candidate), precise)
    ready, unavailable = g.branch(available(g, candidate), valid)
    g.assign(ready, "VRGrabResult", candidate)

    # The visible grip point can be displaced from the controller's pose by several
    # centimeters. Search actual enabled grab components only if the precise query missed.
    actors = g.call("GetAllActorsOfClass", GAMEPLAY)
    g.object(actors, "ActorClass", ACTOR)
    g.chain(missing, actors)
    g.chain(unavailable, actors)
    actor_loop = g.add("for_each")
    g.put(actor_loop, "Array", Ref(actors, "OutActors"))
    g.put(actor_loop, "Exec", Ref(actors, "then"))
    actor = Ref(actor_loop, "Array Element")
    grip = g.pure("K2_GetComponentLocation", SCENE, self=hand)
    actor_location = g.pure("K2_GetActorLocation", ACTOR, self=actor)
    distance = g.pure("Vector_DistanceSquared", V1=grip, V2=actor_location)
    nearby, _ = g.branch(g.pure("LessEqual_DoubleDouble", A=distance, B=120**2),
                          Ref(actor_loop, "LoopBody"))
    body = g.component(actor, PRIMITIVE)
    body_ok, _ = g.branch(g.valid(body), nearby)
    collision_on, _ = g.branch(g.pure("K2_IsQueryCollisionEnabled", PRIMITIVE, self=body), body_ok)
    components = g.call("K2_GetComponentsByClass", ACTOR, self=actor)
    g.object(components, "ComponentClass", GRAB)
    component_loop = g.add("for_each")
    g.put(component_loop, "Array", Ref(components, "ReturnValue"))
    g.put(component_loop, "Exec", collision_on)
    cast = g.add("cast", **{"class": GRAB})
    g.put(cast, "Object", Ref(component_loop, "Array Element"))
    g.chain(Ref(component_loop, "LoopBody"), cast)
    grab = Ref(cast, "AsBP Grab Component")
    eligible, _ = g.branch(available(g, grab), cast)
    point = g.pure("K2_GetComponentLocation", SCENE, self=grab)
    score = g.pure("Vector_DistanceSquared", V1=point, V2=grip)
    nearest, _ = g.branch(g.pure("LessEqual_DoubleDouble", A=score, B=g.get("VRGrabBestDistanceSquared")), eligible)
    saved = g.assign(nearest, "VRGrabBestDistanceSquared", score)
    g.assign(saved, "VRGrabResult", grab)
    g.commit()


def handle_grip(side):
    g = GrabGraph(f"HandleVRGrip{side}")
    from_pose = g.arg("bPoseSample")
    amount = g.arg("Strength")
    now = g.pure("GetGameTimeInSeconds", SYS)
    recent_pose = f"VR{side}LastPoseTime"
    next_grab = f"VR{side}NextGrabTime"
    held_name = f"HeldComponent{side}"
    held = g.get(held_name)
    pose, legacy = g.branch(from_pose, g.name+"::entry")
    remembered = g.assign(pose, recent_pose, now)
    age = g.pure("Subtract_DoubleDouble", A=now, B=g.get(recent_pose))
    fallback, _ = g.branch(g.pure("Greater_DoubleDouble", A=age, B=.25), legacy)
    down, not_down = g.branch(g.pure("GreaterEqual_DoubleDouble", A=amount, B=.5), remembered)
    g.chain(fallback, down.node)
    free, _ = g.branch(g.inverse(g.valid(held)), down)
    due, _ = g.branch(g.pure("GreaterEqual_DoubleDouble", A=now, B=g.get(next_grab)), free)
    throttled = g.assign(due, next_grab, g.pure("Add_DoubleDouble", A=now, B=SEARCH_INTERVAL))
    hand = g.get(f"MotionController{side}Grip")
    find = g.call("FindVRGrabComponent", Hand=hand)
    g.chain(throttled, find)
    candidate = g.get("VRGrabResult")
    ready, _ = g.branch(g.valid(candidate), find)
    attempt = g.call("TryGrab", GRAB, self=candidate, MotionController=hand)
    g.chain(ready, attempt)
    grabbed, _ = g.branch(Ref(attempt, "IsHeld"), attempt)
    g.assign(grabbed, held_name, candidate)
    up, _ = g.branch(g.pure("LessEqual_DoubleDouble", A=amount, B=.25), not_down)
    reset = g.assign(up, next_grab, 0)
    holding, _ = g.branch(g.valid(held), reset)
    release = g.call("TryRelease", GRAB, self=held)
    g.chain(holding, release)
    released, _ = g.branch(Ref(release, "bReleased"), release)
    g.assign(released, held_name, "None")
    g.commit()


def route_input():
    nodes = next(g["nodes"] for g in editor("inspect")["graphs"] if g["name"] == "EventGraph")
    g = GrabGraph("EventGraph")
    for side in ("Left", "Right"):
        helper = f"HandleVRGrip{side}"
        for label, callbacks in (
            (f"IA_Grab_{side}_Pressed", [("Triggered", 1, False)]),
            (f"IA_Grab_{side}_Released", [("Triggered", 0, False)]),
            (f"IA_Hand_Grasp_{side}", [("Triggered", None, True), ("Completed", 0, True), ("Canceled", 0, True)]),
        ):
            event, = [n for n in nodes if n["title"].endswith(label)]
            for pin_name, amount, pose in callbacks:
                pin = next(p for p in event["pins"] if p["name"] == pin_name)
                if any(next((n.get("function") for n in nodes if n["id"] == l["node"]), "") == helper for l in pin["links"]):
                    continue
                if pin["links"]:
                    g.ops.append(dict(op="break", node=event["id"], pin=pin_name))
                value = Ref(event["id"], "ActionValue") if amount is None else amount
                call = g.call(helper, Strength=value, bPoseSample=pose)
                g.chain(Ref(event["id"],pin_name), call)
                # Preserve the current hand animation branch. Existing legacy grab
                # nodes are superseded by the shared handlers.
                if pose:
                    for link in pin["links"]:
                        g.put(link["node"], link["pin"], Ref(call,"then"))
                for op in reversed(g.ops):
                    if op["op"]=="add" and op["id"]==call:
                        op["x"]=event["x"]+260
                        op["y"]=event["y"]+120*callbacks.index((pin_name,amount,pose))
                        break
    if g.ops:
        editor("edit", operations=g.ops)


def build():
    prepare()
    find_nearby()
    for side in ("Left","Right"):
        handle_grip(side)
    route_input()
    result=editor("compile")
    assert not result["warnings"],result
    print(result,flush=True)


if __name__=="__main__":
    build()
