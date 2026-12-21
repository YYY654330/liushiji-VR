"""Align standing HTC VIVE tracking with the kitchen floor and preserve the offset when teleporting."""
from author_serving_trays import ACTOR, GAMEPLAY, TrayGraph
from graph_tools import MATH, Ref, STR, SYS, request

PAWN = "/Game/XRFramework/Blueprints/BP_XRPawn"
HMD = "/Script/XRBase.HeadMountedDisplayFunctionLibrary"
VECTOR = "/Script/CoreUObject.Vector"
SAMPLE_TIMER = "TryInitializeVRHeight"


def editor(action, **args):
    result = request(dict(blueprint=PAWN, action=action, **args))
    if result.get("success") is False:
        raise RuntimeError(result)
    return result


class HeightGraph(TrayGraph):
    def commit(self):
        editor("edit", operations=[dict(op="clear_function", name=self.name), *self.ops])

    def stop_timer(self, previous):
        self.chain(previous, self.call("K2_ClearTimer", SYS, FunctionName=SAMPLE_TIMER))


def prepare():
    snap = editor("inspect")
    names = {v["name"] for v in snap["variables"]}
    graphs = {g["name"] for g in snap["graphs"]}
    ops = []
    for name, kind, initial in (
        ("VRStandingEyeHeight", "real", 165), ("VRTrackingHeightOffset", "real", 0),
        ("VRStandingHeightAdjustment", "real", -3),
        ("VRHeightLastSampleZ", "real", 0), ("VRHeightSampleCount", "int64", 0),
        ("bVRHeightInitialized", "bool", "false"), ("bVRHeightTrackingOriginRequested", "bool", "false"),
    ):
        if name not in names:
            desc = dict(op="variable", name=name, type=kind, value=str(initial))
            if kind == "real":
                desc["subcategory"] = "double"
            ops.append(desc)
    location = lambda name: dict(name=name, type="struct", type_object=VECTOR)
    functions = {
        "ApplyVRHeightCalibration": [location("FloorLocation"), location("HeadTrackingPosition"),
                                     dict(name="bFloorOrigin", type="bool")],
        SAMPLE_TIMER: [],
    }
    for name, inputs in functions.items():
        if name not in graphs:
            ops.append(dict(op="create_function", name=name, inputs=inputs))
    if ops:
        editor("edit", operations=ops)
    editor("compile")


def apply_height():
    g = HeightGraph("ApplyVRHeightCalibration")
    floor = g.arg("FloorLocation")
    head = g.arg("HeadTrackingPosition")
    axes = g.call("BreakVector", MATH, InVec=head)
    head_z = Ref(axes, "Z")
    # The game starts standing. Preserve a plausible measured floor-space eye height.
    # Local/eye-level tracking and an implausible floor setup need a one-time offset.
    plausible = g.both(g.pure("GreaterEqual_DoubleDouble", A=head_z, B=100),
                       g.pure("LessEqual_DoubleDouble", A=head_z, B=240))
    floor_tracking = g.both(g.arg("bFloorOrigin"), plausible)
    fallback = g.pure("Subtract_DoubleDouble", A=g.get("VRStandingEyeHeight"), B=head_z)
    tracked_offset = g.pure("SelectFloat", A=0, B=fallback, bPickA=floor_tracking)
    offset = g.pure("Add_DoubleDouble", A=tracked_offset, B=g.get("VRStandingHeightAdjustment"))
    remembered = g.assign(g.name+"::entry", "VRTrackingHeightOffset", offset)
    # Match the existing teleport convention: center the tracked head on the intended floor point.
    horizontal = g.pure("MakeVector", X=Ref(axes, "X"), Y=Ref(axes, "Y"), Z=0)
    facing = g.call("BreakRotator", MATH, InRot=g.pure("K2_GetActorRotation", ACTOR))
    yaw = g.pure("MakeRotator", Roll=0, Pitch=0, Yaw=Ref(facing, "Yaw"))
    world_horizontal = g.pure("GreaterGreater_VectorRotator", A=horizontal, B=yaw)
    base = g.pure("Subtract_VectorVector", A=floor, B=world_horizontal)
    vertical = g.pure("MakeVector", X=0, Y=0, Z=g.get("VRTrackingHeightOffset"))
    location = g.pure("Add_VectorVector", A=base, B=vertical)
    move = g.call("K2_SetActorLocation", ACTOR, NewLocation=location, bSweep=False, bTeleport=True)
    g.chain(remembered, move)
    done, _ = g.branch(Ref(move, "ReturnValue"), move)
    initialized = g.assign(done, "bVRHeightInitialized", True)
    g.stop_timer(initialized)
    g.commit()


def initialize_height():
    g = HeightGraph(SAMPLE_TIMER)
    ready, stop = g.branch(g.inverse(g.get("bVRHeightInitialized")), g.name+"::entry")
    g.stop_timer(stop)
    level_call = g.call("GetCurrentLevelName", GAMEPLAY, bRemovePrefixString=True)
    g.chain(ready, level_call)
    level = Ref(level_call, "ReturnValue")
    kitchen = g.either(g.pure("EqualEqual_StrStr", STR, A=level, B="AAA"),
                       g.pure("EqualEqual_StrStr", STR, A=level, B="AAA_Customers"))
    in_kitchen, other = g.branch(kitchen, level_call)
    g.stop_timer(other)
    active, waiting = g.branch(g.pure("IsHeadMountedDisplayEnabled", HMD), in_kitchen)
    # A packaged OpenXR session can become available after BeginPlay on a slower PC.
    give_up, _ = g.branch(g.pure("GreaterEqual_DoubleDouble",
                                 A=g.pure("GetGameTimeInSeconds", SYS), B=15), waiting)
    g.stop_timer(give_up)
    requested, first = g.branch(g.get("bVRHeightTrackingOriginRequested"), active)
    set_origin = g.call("SetTrackingOrigin", HMD, Origin="LocalFloor")
    g.chain(first, set_origin)
    g.assign(set_origin, "bVRHeightTrackingOriginRequested", True)
    # Never calibrate against an untracked frame or a headset known to be unworn.
    worn = g.inverse(g.enum_is(g.pure("GetHMDWornState", HMD), "NotWorn"))
    tracked, _ = g.branch(g.both(worn, g.pure("HasValidTrackingPosition", HMD)), requested)
    pose = g.call("GetOrientationAndPosition", HMD)
    head = Ref(pose, "DevicePosition")
    axes = g.call("BreakVector", MATH, InVec=head)
    z = Ref(axes, "Z")
    delta = g.pure("Abs", A=g.pure("Subtract_DoubleDouble", A=z, B=g.get("VRHeightLastSampleZ")))
    stable = g.both(g.pure("Greater_Int64Int64", A=g.get("VRHeightSampleCount"), B=0),
                    g.pure("LessEqual_DoubleDouble", A=delta, B=8))
    consistent, changed = g.branch(stable, tracked)
    incremented = g.increment(consistent, "VRHeightSampleCount")
    restarted = g.assign(changed, "VRHeightSampleCount", 1)
    stored = g.assign(incremented, "VRHeightLastSampleZ", z)
    g.chain(restarted, stored)
    settled, _ = g.branch(g.pure("GreaterEqual_Int64Int64", A=g.get("VRHeightSampleCount"), B=3), stored)
    # Find the real tagged collision surface below the spawn point rather than using the
    # PlayerStart capsule center (96 cm above the kitchen tiles).
    origin = g.pure("K2_GetActorLocation", ACTOR)
    trace = g.call("LineTraceSingle", SYS,
                   Start=g.pure("Add_VectorVector", A=origin, B="0,0,20"),
                   End=g.pure("Add_VectorVector", A=origin, B="0,0,-350"),
                   TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                   DrawDebugType="None", bIgnoreSelf=True)
    g.chain(settled, trace)
    hit, _ = g.branch(Ref(trace, "ReturnValue"), trace)
    result = g.call("BreakHitResult", GAMEPLAY, Hit=Ref(trace, "OutHit"))
    actor = Ref(result, "HitActor")
    valid, _ = g.branch(g.valid(actor), hit)
    normal = g.call("BreakVector", MATH, InVec=Ref(result, "ImpactNormal"))
    is_floor = g.both(g.pure("ActorHasTag", ACTOR, self=actor, Tag="VR.KitchenFloor"),
                      g.pure("GreaterEqual_DoubleDouble", A=Ref(normal, "Z"), B=.65))
    grounded, _ = g.branch(is_floor, valid)
    tracking_origin = g.pure("GetTrackingOrigin", HMD)
    floor_space = g.either(g.enum_is(tracking_origin, "LocalFloor"), g.enum_is(tracking_origin, "Stage"))
    apply = g.call("ApplyVRHeightCalibration", FloorLocation=Ref(result, "ImpactPoint"),
                   HeadTrackingPosition=head, bFloorOrigin=floor_space)
    g.chain(grounded, apply)
    g.commit()


def patch_startup():
    nodes = next(g["nodes"] for g in editor("inspect")["graphs"] if g["name"]=="EventGraph")
    g = HeightGraph("EventGraph")
    begin = next(n for n in nodes if n["class"]=="K2Node_Event" and "BeginPlay" in n["title"])
    begin_links = next(p["links"] for p in begin["pins"] if p["name"]=="then")
    timer_node = next((n for n in nodes if n.get("function") == "K2_SetTimer" and
                       any(p["name"] == "FunctionName" and p["default"] == SAMPLE_TIMER for p in n["pins"])), None)
    if timer_node:
        timer = timer_node["id"]
        if any(link["node"] == timer for link in begin_links):
            return
        # Upgrade the earlier startup hook while preserving the existing tracking initialization.
        incoming = next(p["links"] for p in timer_node["pins"] if p["name"]=="execute")
        outgoing = next(p["links"] for p in timer_node["pins"] if p["name"]=="then")
        g.ops.append(dict(op="break", node=timer, pin="then"))
        for source in incoming:
            g.ops.append(dict(op="break", node=source["node"], pin=source["pin"]))
            for link in outgoing:
                g.put(link["node"], link["pin"], Ref(source["node"], source["pin"]))
    else:
        timer = g.call("K2_SetTimer", SYS, FunctionName=SAMPLE_TIMER, Time=.15,
                       InitialStartDelay=.35, bLooping=True, bMaxOncePerFrame=True)
    g.ops.append(dict(op="break", node=begin["id"], pin="then"))
    g.chain(begin["id"], timer)
    for link in begin_links:
        g.put(link["node"], link["pin"], Ref(timer, "then"))
    editor("edit", operations=g.ops)


def patch_teleport():
    nodes = next(g["nodes"] for g in editor("inspect")["graphs"] if g["name"]=="TryTeleport")
    if any(n["title"] == "Get VRTrackingHeightOffset" for n in nodes):
        return
    projected, = [n for n in nodes if n["title"] == "Get ProjectedTeleportLocation"]
    pin = next(p for p in projected["pins"] if p["name"] == "ProjectedTeleportLocation")
    g = HeightGraph("TryTeleport")
    g.ops.append(dict(op="break", node=projected["id"], pin="ProjectedTeleportLocation"))
    vertical = g.pure("MakeVector", X=0, Y=0, Z=g.get("VRTrackingHeightOffset"))
    corrected = g.pure("Add_VectorVector", A=Ref(projected["id"], "ProjectedTeleportLocation"), B=vertical)
    for link in pin["links"]:
        g.put(link["node"], link["pin"], corrected)
    editor("edit", operations=g.ops)


def build():
    prepare()
    apply_height()
    initialize_height()
    patch_startup()
    patch_teleport()
    result = editor("compile")
    assert result["errors"] == 0, result
    print(result, editor("save"), flush=True)


if __name__ == "__main__":
    build()
