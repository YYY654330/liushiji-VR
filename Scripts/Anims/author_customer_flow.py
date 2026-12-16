"""为 7 个顾客蓝图写 EventGraph：走向停靠点 -> 等订单结果 -> 情绪动画 -> 走向出口 -> 销毁。

走 8000 官方 MCP 的 write_graph_dsl（普通蓝图 K2 图，安全），之后编译保存。
    python Scripts/Anims/author_customer_flow.py
"""
import json
import urllib.request

BASE = "http://127.0.0.1:8000/mcp"


def _post(payload, sid=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if sid:
        headers["Mcp-Session-Id"] = sid
    request = urllib.request.Request(BASE, data=json.dumps(payload).encode(), method="POST", headers=headers)
    response = urllib.request.urlopen(request, timeout=120)
    return response.read().decode("utf-8", "replace"), (response.headers.get("Mcp-Session-Id") or sid)


def open_session():
    body, sid = _post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                       "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                  "clientInfo": {"name": "pi", "version": "1"}}})
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    return sid


def call(sid, toolset, tool, arguments):
    body, _ = _post({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                     "params": {"name": "call_tool",
                                "arguments": {"toolset_name": toolset, "tool_name": tool, "arguments": arguments}}}, sid)
    return json.loads(body)["result"]["content"][0]["text"]


TEMPLATE = """(event EventBeginPlay
  (Variables|Default|SetTargetLocation (Variables|Default|GetWaitPoint))
  (Variables|Default|SetStage 0)
  (Variables|Default|SetOrderResult 0)
  (Variables|Default|SetHasTarget true))
(event EventTick
  (if (Variables|Default|GetHasTarget)
    (if (> (Math|Vector|VectorLength (- (Variables|Default|GetTargetLocation) (Transformation|GetActorLocation))) (Variables|Default|GetStopDistance))
      (Transformation|AddActorLocalOffset
        :DeltaLocation (Math|Vector|MakeVector :X 0.0 :Y (* (Variables|Default|GetMoveSpeed) DeltaSeconds) :Z 0.0)
        :bSweep false
        :bTeleport false)
      (else
        (Variables|Default|SetHasTarget false)
        (if (== (Variables|Default|GetStage) 0)
          (Variables|Default|SetStage 1)
          (if (== (Variables|Default|GetSlot) 1)
            (Class|BPOrderManager|RefillLeftOrder :self (Variables|Default|GetOrderManager))
            (else
              (Class|BPOrderManager|RefillRightOrder :self (Variables|Default|GetOrderManager))))
          (else
            (if (== (Variables|Default|GetStage) 2)
              (Actor|DestroyActor)))))))
  (if (== (Variables|Default|GetStage) 1)
    (if (== (Variables|Default|GetSlot) 1)
      (if (Class|BPOrderManager|GetTicket1TimedOut :self (Variables|Default|GetOrderManager))
        (Variables|Default|SetOrderResult 2)
        (else
          (if (Class|BPOrderManager|GetOrder1PendingPickup :self (Variables|Default|GetOrderManager))
            (Variables|Default|SetOrderResult 1))))
      (else
        (if (Class|BPOrderManager|GetTicket2TimedOut :self (Variables|Default|GetOrderManager))
          (Variables|Default|SetOrderResult 2)
          (else
            (if (Class|BPOrderManager|GetOrder2PendingPickup :self (Variables|Default|GetOrderManager))
              (Variables|Default|SetOrderResult 1)))))))
  (if (and (== (Variables|Default|GetStage) 1) (> (Variables|Default|GetOrderResult) 0))
    (Variables|Default|SetStage 3)
    (bind m (Variables|Default|GetMesh))
    (Components|Animation|SetAnimationMode :self m :InAnimationMode "AnimationSingleNode")
    (if (== (Variables|Default|GetOrderResult) 1)
      (Components|Animation|PlayAnimation :self m :NewAnimToPlay "__SUCCESS__" :bLooping false)
      (else
        (Components|Animation|PlayAnimation :self m :NewAnimToPlay "__ANGER__" :bLooping false)))
    (if (== (Variables|Default|GetOrderResult) 1)
      (Variables|Default|SetEmotionTimer __SUCCESS_DUR__)
      (else
        (Variables|Default|SetEmotionTimer __ANGER_DUR__))))
  (if (== (Variables|Default|GetStage) 3)
    (Variables|Default|SetEmotionTimer (- (Variables|Default|GetEmotionTimer) DeltaSeconds))
    (if (<= (Variables|Default|GetEmotionTimer) 0.0)
      (bind m2 (Variables|Default|GetMesh))
      (Components|Animation|SetAnimationMode :self m2 :InAnimationMode "AnimationBlueprint")
      (Variables|Default|SetStage 2)
      (Variables|Default|SetTargetLocation (Variables|Default|GetExitPoint))
      (Variables|Default|SetHasTarget true))))"""

INFO = {
    "Ch07": ("Dancing", 2.45, 7.85), "Ch31": ("Salute", 2.85, 7.85),
    "Ch42": ("Salute", 2.85, 7.85), "Ch50": ("Salute", 2.85, 7.85),
    "Pete": ("Salute", 2.85, 7.85), "Remy": ("Salute", 2.85, 7.85),
    "Suzie": ("Dancing", 2.45, 7.85),
}


def main():
    session = open_session()
    for character, (success, success_dur, anger_dur) in INFO.items():
        name = "BP_Customer" if character == "Ch07" else "BP_Customer_" + character
        code = (TEMPLATE.replace("__SUCCESS__", "/Game/Wu/super_people/%s/Animations/A_%s_%s.A_%s_%s" % (character, character, success, character, success))
                .replace("__ANGER__", "/Game/Wu/super_people/%s/Animations/A_%s_Anger.A_%s_Anger" % (character, character, character))
                .replace("__SUCCESS_DUR__", str(success_dur)).replace("__ANGER_DUR__", str(anger_dur)))
        result = call(session, "editor_toolset.toolsets.blueprint.BlueprintTools", "write_graph_dsl",
                      {"graph": {"refPath": "/Game/Liushiji/Customers/%s.%s:EventGraph" % (name, name)}, "code": code})
        print(name, result[:100], flush=True)


if __name__ == "__main__":
    main()
