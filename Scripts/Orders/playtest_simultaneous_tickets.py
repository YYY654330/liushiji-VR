"""Run after playtest_ticket_animation finishes, with order1's tray cleared."""
import json
from pathlib import Path
import unreal

w=unreal.EditorLevelLibrary.get_pie_worlds(False)[0]
m=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.load_class(None,"/Game/Liushiji/Orders/BP_OrderManager.BP_OrderManager_C"))[0]
path=Path(unreal.Paths.project_saved_dir())/"Tests/Orders/ticket-simultaneous-runtime.json"
def read():
    keys=["CurrentOrderId","RightOrderId","NextOrderId","Revenue","Ticket1Phase","Ticket2Phase","PendingPickupOrder1Id","PendingPickupOrder2Id","bTrayLocked","bRightTrayLocked","Order1SoyMilkCount","Order1PancakeCount","Order2SoyMilkCount","Order2PancakeCount"]
    data={k:str(m.get_editor_property(k)) for k in keys}
    for n in [1,2]:
        obj=m.get_editor_property(f"Ticket{n}Widget")
        data[f"widget{n}"]=obj.get_path_name() if obj else None
    return data
initial=read();assert initial["CurrentOrderId"]=="3" and initial["RightOrderId"]=="2"
m.call_method("DebugDeliverLeft");m.call_method("DebugDeliverRight")
submitted=read();assert submitted["Ticket1Phase"]==submitted["Ticket2Phase"]=="1"
assert submitted["Revenue"]=="15"
m.call_method("DebugDeliverLeft");m.call_method("DebugDeliverRight")
assert read()==submitted
report={"passed":False,"initial":initial,"submitted":submitted,"samples":[]}
last=None
def tick(delta):
    global handle,last
    try:
        data=read();phase=(data["Ticket1Phase"],data["Ticket2Phase"])
        if phase!=last:report["samples"].append(data);last=phase
        if phase==("0","0"):
            assert {data["CurrentOrderId"],data["RightOrderId"]}=={"4","5"}
            assert data["NextOrderId"]=="6" and data["Revenue"]=="15"
            assert data["PendingPickupOrder1Id"]=="3" and data["PendingPickupOrder2Id"]=="2"
            assert data["widget1"]!=initial["widget1"] and data["widget2"]!=initial["widget2"]
            for n in [1,2]:
                counts=[int(data[f"Order{n}{item}Count"]) for item in ["SoyMilk","Pancake"]]
                assert all(0<=count<=2 for count in counts) and 1<=sum(counts)<=2,(n,counts)
            m.call_method("DebugPickupLeft");m.call_method("DebugPickupRight")
            cleared=read();assert cleared["bTrayLocked"]==cleared["bRightTrayLocked"]=="False"
            for key in ["CurrentOrderId","RightOrderId","NextOrderId","Order1SoyMilkCount","Order1PancakeCount","Order2SoyMilkCount","Order2PancakeCount","widget1","widget2"]:
                assert cleared[key]==data[key],key
            report["finished"]=data;report["cleared"]=cleared;report["passed"]=True
            unreal.unregister_slate_post_tick_callback(handle)
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    except Exception as exc:
        report["error"]=repr(exc);path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        unreal.unregister_slate_post_tick_callback(handle);raise
handle=unreal.register_slate_post_tick_callback(tick)
path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
result={"started":True,"report":str(path)}
