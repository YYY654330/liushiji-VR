"""重写 BP_CustomerSpawner 的 EventGraph。

每秒 30% 概率：若订单槽有空位（Order1Deadline / Order2Deadline 未激活），
就在 SpawnPoint 生成随机角色（7 选 1）。
顾客自己会在 BeginPlay 里读取 spawner 的 WaitPoint/ExitPoint。

    python Scripts/Anims/author_customer_spawner.py
"""
import json
import urllib.request

BASE = "http://127.0.0.1:8000/mcp"
CLASSES = ["BP_Customer", "BP_Customer_Ch31", "BP_Customer_Ch42", "BP_Customer_Ch50",
           "BP_Customer_Pete", "BP_Customer_Remy", "BP_Customer_Suzie"]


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


def spawn(index):
    name = CLASSES[index]
    return ('(Variables|Default|SetSpawnedCustomer (Game|SpawnActorfromClass :Class '
            '"/Game/Liushiji/Customers/{0}.{0}_C" :SpawnTransform '
            '(Math|Transform|MakeTransform :Location (Variables|Default|GetSpawnPoint))))').format(name)


CODE = """(event EventBeginPlay
  (bind om (Utilities|Casting|CastToBP_OrderManager :Object (Actor|GetActorOfClass :ActorClass "/Game/Liushiji/Orders/BP_OrderManager.BP_OrderManager_C"))
    (:then
      (Variables|Default|SetOrderManager om))))
(event EventTick
  (Variables|Default|SetCheckTimer (- (Variables|Default|GetCheckTimer) DeltaSeconds))
  (if (<= (Variables|Default|GetCheckTimer) 0.0)
    (Variables|Default|SetCheckTimer 1.0))
  (if (== (Variables|Default|GetCheckTimer) 1.0)
    (if (< (Math|Random|RandomFloat) (Variables|Default|GetSpawnChance))
      (if (or (<= (Class|BPOrderManager|GetOrder1Deadline :self (Variables|Default|GetOrderManager)) 0.0) (<= (Class|BPOrderManager|GetOrder2Deadline :self (Variables|Default|GetOrderManager)) 0.0))
        (if (== (Variables|Default|GetWait1Taken) false)
          (Variables|Default|SetSlotPick 0)
          (else
            (if (== (Variables|Default|GetWait2Taken) false)
              (Variables|Default|SetSlotPick 1)
              (else
                (Variables|Default|SetSlotPick 2)))))
        (else
          (Variables|Default|SetSlotPick 2)))
      (else
        (Variables|Default|SetSlotPick 2))))
  (if (and (== (Variables|Default|GetCheckTimer) 1.0) (< (Variables|Default|GetSlotPick) 2))
    (if (== (Variables|Default|GetSlotPick) 0)
      (Variables|Default|SetNextWaitSlot 1)
      (Variables|Default|SetWait1Taken true)
      (else
        (Variables|Default|SetNextWaitSlot 2)
        (Variables|Default|SetWait2Taken true))))
  (if (and (== (Variables|Default|GetCheckTimer) 1.0) (< (Variables|Default|GetSlotPick) 2))
    (switch int (Math|Random|RandomIntegerinRange :Min 0 :Max 6)
      %s)))"""


def main():
    session = open_session()
    cases = "\n          ".join("(:%d %s)" % (i, spawn(i)) for i in range(6))
    cases += "\n          (:Default %s)" % spawn(6)
    result = call(session, {"graph": {"refPath": "/Game/Liushiji/Customers/BP_CustomerSpawner.BP_CustomerSpawner:EventGraph"},
                            "code": CODE % cases})
    print(result[:400])


if __name__ == "__main__":
    main()
