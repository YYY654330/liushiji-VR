"""检查并补齐 7 个顾客 AnimBlueprint 的状态连线。

- 状态图里把 SequencePlayer.Pose 接到 StateResult.Result
- 转换图里 bCanEnterTransition 没连线时先设成 true（临时，后续改为 Speed 驱动）
- 最后编译每个 ABP

用系统 Python 运行（走 55557 桥），编辑器需处于打开状态：
    python Scripts/Anims/wire_customer_abp.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Orders"))

import graph_tools as b

ROOT = "/Game/Wu/super_people"
CHARS = ["Ch07", "Ch31", "Ch42", "Ch50", "Pete", "Remy", "Suzie"]


def patch(character):
    path = "%s/%s/ABP_%s" % (ROOT, character, character)
    snapshot = b.request({"blueprint": path, "action": "inspect"})
    operations = []
    for graph in snapshot["graphs"]:
        for node in graph["nodes"]:
            klass = node.get("class", "")
            if klass.endswith("AnimGraphNode_StateResult"):
                if not any(p["name"] == "Result" and p.get("links") for p in node["pins"]):
                    player = next((n for n in graph["nodes"]
                                   if n.get("class", "").endswith("AnimGraphNode_SequencePlayer")), None)
                    if player:
                        operations.append({"op": "link", "node": player["id"], "pin": "Pose",
                                           "to_node": node["id"], "to_pin": "Result"})
            if klass.endswith("AnimGraphNode_TransitionResult"):
                for pin in node["pins"]:
                    if pin["name"] == "bCanEnterTransition" and not pin.get("links"):
                        operations.append({"op": "pin", "node": node["id"], "pin": pin["name"],
                                           "value": "true"})
    if operations:
        b.request({"blueprint": path, "action": "edit", "operations": operations})
    result = b.request({"blueprint": path, "action": "compile"})
    return len(operations), result


for name in CHARS:
    count, result = patch(name)
    print("%s patched=%d compile=%s" % (name, count, str(result)[:120]), flush=True)
