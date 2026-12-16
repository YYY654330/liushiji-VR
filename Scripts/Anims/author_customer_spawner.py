"""重写 BP_CustomerSpawner 的 EventGraph。

每秒 30% 概率：若 2 个顾客位有空位，就在 SpawnPoint 生成随机角色，
并把 spawner 的 WaitPoint/ExitPoint/Slot 写给新顾客（cast + setter）。

    python Scripts/Anims/author_customer_spawner.py
"""
import json
import urllib.request

BASE = "http://127.0.0.1:8000/mcp"
CLASSES = ["BP_Customer", "BP_Customer_Ch31", "BP_Customer_Ch42", "BP_Customer_Ch50",
           "BP_Customer_Pete", "BP_Customer_Remy", "BP_Customer_Suzie"]
TYPE_NAMES = ["BPCustomer", "BPCustomerCh31", "BPCustomerCh42", "BPCustomerCh50",
              "BPCustomerPete", "BPCustomerRemy", "BPCustomerSuzie"]


def _post(payload, sid=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if sid:
        headers["Mcp-Session-Id"] = sid
    request = urllib.request.Request(BASE, data=json.dumps(payload).encode(), method="POST", headers=headers)
    response = urllib.request.urlopen(request, timeout=120)
    return response.read().decode("utf-8", "replace"), (response.headers.get("Mcp-Session-Id") or sid)


def open_session():
    _, sid = _post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "pi", "version": "1"}}})
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    return sid


def call(sid, args):
    body, _ = _post({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                     "params": {"name": "call_tool",
                                "arguments": {"toolset_name": "editor_toolset.toolsets.blueprint.BlueprintTools",
                                              "tool_name": "write_graph_dsl", "arguments": args}}}, sid)
    return json.loads(body)["result"]["content"][0]["text"]


def spawn(index, slot):
    name, type_name = CLASSES[index], TYPE_NAMES[index]
    setter = "Variables|Default|SetCustomer%d" % slot
    lines = [
        f"(bind c{slot} (Utilities|Casting|CastTo{name} :Object (Game|SpawnActorfromClass :Class \"/Game/Liushiji/Customers/{name}.{name}_C\" :SpawnTransform (Math|Transform|MakeTransform :Location (Variables|Default|GetSpawnPoint))))",
        "        (:then",
        f"          ({setter} c{slot})",
        f"          (Class|{type_name}|SetSlot :self c{slot} :Slot {slot})",
        f"          (Class|{type_name}|SetWaitPoint :self c{slot} :WaitPoint (Variables|Default|GetWaitPoint))",
        f"          (Class|{type_name}|SetExitPoint :self c{slot} :ExitPoint (Variables|Default|GetExitPoint))",
        f"          (Class|{type_name}|SetTargetLocation :self c{slot} :TargetLocation (Variables|Default|GetWaitPoint))",
        f"          (Class|{type_name}|SetStage :self c{slot} :Stage 0)",
        f"          (Class|{type_name}|SetOrderResult :self c{slot} :OrderResult 0)",
        f"          (Class|{type_name}|SetOrderSeen :self c{slot} :OrderSeen false)",
        f"          (Class|{type_name}|SetHasTarget :self c{slot} :HasTarget true)",
        f"          (Class|{type_name}|SetOrderManager :self c{slot} :OrderManager (Variables|Default|GetOrderManager))))",
    ]
    return "\n".join(lines)


def case(index, label=None):
    return '''(:%s (if (== (Variables|Default|GetSlotPick) 0)
            %s
            (else
              %s)))''' % (label if label else index, spawn(index, 1), spawn(index, 2))


CODE = """(event EventBeginPlay
  (bind om (Utilities|Casting|CastToBP_OrderManager :Object (Actor|GetActorOfClass :ActorClass "/Game/Liushiji/Orders/BP_OrderManager.BP_OrderManager_C"))
    (:then
      (Variables|Default|SetOrderManager om))))
(event EventTick
  (Variables|Default|SetCheckTimer (- (Variables|Default|GetCheckTimer) DeltaSeconds))
  (if (<= (Variables|Default|GetCheckTimer) 0.0)
    (Variables|Default|SetCheckTimer 1.0)
    (if (< (Math|Random|RandomFloat) (Variables|Default|GetSpawnChance))
      (if (not (Utilities|IsValid (Variables|Default|GetCustomer1)))
        (Variables|Default|SetSlotPick 0)
        (else
          (if (not (Utilities|IsValid (Variables|Default|GetCustomer2)))
            (Variables|Default|SetSlotPick 1)
            (else
              (Variables|Default|SetSlotPick 2)))))
      (if (< (Variables|Default|GetSlotPick) 2)
        (switch int (Math|Random|RandomIntegerinRange :Min 0 :Max 6)
          %s)))))"""


def main():
    session = open_session()
    cases = "\n          ".join(case(i) for i in range(6))
    cases += "\n          " + case(6, "Default")
    result = call(session, {"graph": {"refPath": "/Game/Liushiji/Customers/BP_CustomerSpawner.BP_CustomerSpawner:EventGraph"},
                            "code": CODE % cases})
    print(result[:400])


if __name__ == "__main__":
    main()
