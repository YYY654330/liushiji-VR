"""Run in a fresh PIE world; optionally set pause_for_visual=True before execution."""
import json
from pathlib import Path
import unreal
pause_for_visual=globals().get("pause_for_visual",False)

world=unreal.EditorLevelLibrary.get_pie_worlds(False)[0]
manager=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.load_class(None,"/Game/Liushiji/Orders/BP_OrderManager.BP_OrderManager_C"))[0]
pc=unreal.GameplayStatics.get_player_controller(world,0)
view=pc.get_view_target()
view.set_actor_tick_enabled(False)
camera=next(c for c in view.get_components_by_class(unreal.CameraComponent) if c.is_active() and not c.get_name().startswith("TRASH"))
camera.set_editor_property("use_pawn_control_rotation",False)
camera.set_world_location(unreal.Vector(10,70,198),False,True)
camera.set_world_rotation(unreal.Rotator(pitch=0,yaw=90,roll=0),False,True)
camera.set_field_of_view(60)
root=Path(unreal.Paths.project_saved_dir())/"Tests/Orders"
root.mkdir(parents=True,exist_ok=True)
report=root/"ticket-animation-runtime.json"

def snapshot():
    names=["CurrentOrderId","RightOrderId","Revenue","Order1SoyMilkCount","Order1PancakeCount","Order2SoyMilkCount","Order2PancakeCount","Ticket1Phase","Ticket2Phase","PendingPickupOrder1Id","bOrder1PendingPickup","bTrayLocked","LeftCompletedOrders"]
    data={name:str(manager.get_editor_property(name)) for name in names}
    for n in [1,2]:
        obj=manager.get_editor_property(f"Ticket{n}Widget")
        data[f"widget{n}"]=obj.get_path_name() if obj else None
        mid=manager.get_editor_property(f"Ticket{n}Material")
        data[f"progress{n}"]=mid.get_scalar_parameter_value("DissolveProgress") if mid else None
        display=manager.get_editor_property(f"Ticket{n}Display")
        data[f"live_progress{n}"]=display.get_material_instance().get_scalar_parameter_value("DissolveProgress")
        data[f"display_visible{n}"]=display.is_visible()
    particles=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.load_class(None,"/Game/Liushiji/Orders/BP_OrderCoins.BP_OrderCoins_C"))
    data["particle_actors"]=len(particles)
    data["particle_instances"]=[a.get_component_by_class(unreal.InstancedStaticMeshComponent).get_instance_count() for a in particles]
    return data

trace={"passed":False,"paused_for_visual":False,"samples":[],"initial":snapshot()}
assert trace["initial"]["CurrentOrderId"]=="1"
manager.call_method("DebugDeliverLeft")
immediate=snapshot()
assert immediate["Ticket1Phase"]=="1" and immediate["Revenue"]=="5"
assert immediate["particle_instances"]==[48]
assert immediate["CurrentOrderId"]=="1"
trace["immediate"]=immediate
report.write_text(json.dumps(trace,ensure_ascii=False,indent=2),encoding="utf-8")
last_phase=-1

def collect(delta):
    global last_phase, handle
    try:
        s=snapshot()
        phase=int(s["Ticket1Phase"])
        if phase!=2:assert abs(s["progress1"]-s["live_progress1"])<.001
        if phase==2:assert not s["display_visible1"] and s["widget1"] is None
        if phase!=last_phase:
            trace["samples"].append(s);last_phase=phase
        for key in ["RightOrderId","Order2SoyMilkCount","Order2PancakeCount","widget2"]:
            assert s[key]==trace["initial"][key],key
        if pause_for_visual and not trace["paused_for_visual"] and phase==1 and s["progress1"]>=.45:
            unreal.GameplayStatics.set_game_paused(world,True)
            trace["paused_for_visual"]=True
            trace["midpoint"]=s
        if phase==0 and s["CurrentOrderId"]=="3":
            assert s["widget1"]!=trace["initial"]["widget1"]
            assert s["bTrayLocked"]=="True" and s["PendingPickupOrder1Id"]=="1"
            before=s.copy()
            manager.call_method("TryDeliverTrayContents", args=(3,1,int(s["Order1SoyMilkCount"]),
                                int(s["Order1PancakeCount"]),.9,False,False))
            assert snapshot()==before
            manager.call_method("ConfirmPickup",args=(3,1,True))
            assert snapshot()==before
            manager.call_method("ConfirmPickup",args=(1,1,False))
            assert snapshot()==before
            manager.call_method("DebugPickupLeft")
            cleared=snapshot()
            assert cleared["bTrayLocked"]=="False" and cleared["bOrder1PendingPickup"]=="False"
            assert cleared["CurrentOrderId"]=="3" and cleared["LeftCompletedOrders"]=="1"
            for key in ["Order1SoyMilkCount","Order1PancakeCount","widget1"]:assert cleared[key]==before[key]
            manager.call_method("DebugPickupLeft")
            assert snapshot()==cleared
            assert {int(x["Ticket1Phase"]) for x in trace["samples"]}>={0,1,2,3}
            trace["cleared"]=cleared;trace["passed"]=True
            unreal.unregister_slate_post_tick_callback(handle)
        report.write_text(json.dumps(trace,ensure_ascii=False,indent=2),encoding="utf-8")
    except Exception as exc:
        trace["error"]=repr(exc)
        report.write_text(json.dumps(trace,ensure_ascii=False,indent=2),encoding="utf-8")
        unreal.unregister_slate_post_tick_callback(handle)
        raise
handle=unreal.register_slate_post_tick_callback(collect)
result={"started":True,"report":str(report),"immediate":immediate}
