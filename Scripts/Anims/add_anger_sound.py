"""在 7 个顾客蓝图的「愤怒」动画节点之后接入 SFX_Customer_Anger 音效。

只做三件事：新建 PlaySound2D 节点、把 Sound 指向愤怒音效、把节点插进
PlayAnimation(Anger) 的执行链后面。可以重复执行（已接入的蓝图会被跳过）。
    python Scripts/Anims/add_anger_sound.py [BP_Customer ...]
"""
import json
import socket
import sys

BRIDGE = ("127.0.0.1", 55557)
SOUND = "/Game/Audio/SFX/SFX_Customer_Anger.SFX_Customer_Anger"
GAMEPLAY_STATICS = "/Script/Engine.GameplayStatics"
CUSTOMERS = ["BP_Customer", "BP_Customer_Ch31", "BP_Customer_Ch42", "BP_Customer_Ch50",
             "BP_Customer_Pete", "BP_Customer_Remy", "BP_Customer_Suzie"]


def request(params):
    with socket.create_connection(BRIDGE, timeout=10) as connection:
        connection.settimeout(180)
        connection.sendall(json.dumps({"type": "blueprint_graph", "params": params}).encode("utf-8"))
        payload = b""
        while True:
            block = connection.recv(65536)
            if not block:
                raise RuntimeError("Editor closed the connection before completing the response")
            payload += block
            try:
                response = json.loads(payload)
                break
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
    if response.get("status") != "success":
        raise RuntimeError(response)
    return response["result"]


def pin(node, name):
    for candidate in node.get("pins", []):
        if candidate["name"] == name:
            return candidate
    return None


def graph_nodes(bp, graph="EventGraph"):
    for item in request({"blueprint": bp, "action": "inspect"})["graphs"]:
        if item["name"] == graph:
            return item["nodes"]
    raise RuntimeError("%s: graph %s not found" % (bp, graph))


def anger_node(nodes):
    for node in nodes:
        if node.get("function") != "PlayAnimation":
            continue
        anim = pin(node, "NewAnimToPlay")
        if anim and "Anger" in str(anim.get("object", "")):
            return node
    return None


def already_wired(nodes):
    for node in nodes:
        if node.get("function") != "PlaySound2D":
            continue
        sound = pin(node, "Sound")
        if sound and str(sound.get("object", "")) == SOUND:
            return True
    return False


def main():
    targets = sys.argv[1:] or CUSTOMERS
    for name in targets:
        bp = "/Game/Liushiji/Customers/" + name
        nodes = graph_nodes(bp)
        if already_wired(nodes):
            print(name, "already wired", flush=True)
            continue
        anger = anger_node(nodes)
        if not anger:
            raise RuntimeError("%s: anger PlayAnimation node not found" % name)
        then = pin(anger, "then")
        downstream = [(link["node"], link["pin"]) for link in (then or {}).get("links", [])]
        operations = [
            {"op": "add", "graph": "EventGraph", "id": "anger_sfx", "type": "call",
             "class": GAMEPLAY_STATICS, "function": "PlaySound2D",
             "x": anger["x"] + 420, "y": anger["y"] + 220},
            {"op": "pin_object", "node": "anger_sfx", "pin": "Sound", "value": SOUND},
            {"op": "break", "node": anger["id"], "pin": "then"},
            {"op": "link", "node": anger["id"], "pin": "then",
             "to_node": "anger_sfx", "to_pin": "execute"},
        ]
        for node_id, pin_name in downstream:
            operations.append({"op": "link", "node": "anger_sfx", "pin": "then",
                               "to_node": node_id, "to_pin": pin_name})
        request({"blueprint": bp, "action": "edit", "operations": operations})
        compiled = request({"blueprint": bp, "action": "compile"})
        saved = request({"blueprint": bp, "action": "save"})
        print(name, "wired", "compile=%s" % compiled.get("success"), "saved=%s" % saved.get("saved"),
              flush=True)


if __name__ == "__main__":
    main()
