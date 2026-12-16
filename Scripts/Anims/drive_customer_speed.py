"""给 7 个顾客 AnimBlueprint 的 EventGraph 接上 Speed 计算。

Speed = |这一帧的位置 - 上一帧的位置|（per-frame 位移），不依赖物理速度，
因为顾客是 AddActorLocalOffset 位移，GetVelocity 恒为 0。
停止时位移为 0 -> Speed = 0 -> 状态机自动回 Idle。

用系统 Python 运行（走 55557 桥），编辑器需打开：
    python Scripts/Anims/drive_customer_speed.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Orders"))

import graph_tools as b
from graph_tools import Graph, Ref

ROOT = "/Game/Wu/super_people"
CHARS = ["Ch07", "Ch31", "Ch42", "Ch50", "Pete", "Remy", "Suzie"]
OWN_FUNCTIONS = ("GetVelocity", "K2_GetActorLocation", "VSize", "Subtract_VectorVector", "VGeometry")


def wire(character):
    path = "%s/%s/ABP_%s" % (ROOT, character, character)
    b.request({"blueprint": path, "action": "compile"})
    snapshot = b.request({"blueprint": path, "action": "inspect"})
    graph = next(g for g in snapshot["graphs"] if g["name"] == "EventGraph")
    nodes = graph["nodes"]
    if any(n.get("function") == "Subtract_VectorVector" for n in nodes):
        return "skip"
    event = next(n for n in nodes if "UpdateAnimation" in (n.get("title") or ""))
    owner = next(n for n in nodes if n.get("function") == "GetOwningActor")
    g = Graph("EventGraph")
    for node in nodes:
        if node.get("function") in OWN_FUNCTIONS:
            g.ops.append({"op": "remove_node", "node": node["id"]})
        elif node.get("title") in ("Set Speed", "Set LastLocation", "Get LastLocation"):
            g.ops.append({"op": "remove_node", "node": node["id"]})
    location = g.call("K2_GetActorLocation", "/Script/Engine.Actor")
    g.put(location, "self", Ref(owner["id"], "ReturnValue"))
    last = g.get("LastLocation")
    delta = g.pure("Subtract_VectorVector", A=Ref(location, "ReturnValue"),
                   B=Ref(last.node, "LastLocation"))
    size = g.pure("VSize", A=Ref(delta.node, "ReturnValue"))
    set_speed = g.add("set", variable="Speed")
    g.put(set_speed, "Speed", size)
    set_last = g.add("set", variable="LastLocation")
    g.put(set_last, "LastLocation", Ref(location, "ReturnValue"))
    g.chain(Ref(event["id"], "then"), set_speed)
    g.chain(set_speed, set_last)
    b.request({"blueprint": path, "action": "edit", "operations": g.ops})
    return b.request({"blueprint": path, "action": "compile"})


for name in CHARS:
    print(name, wire(name), flush=True)
