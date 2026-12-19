# -*- coding: utf-8 -*-
"""路人系统：BP_WalkerSpawner + 7 个 BP_Walker_* 蓝图。

- BP_WalkerSpawner：每 Interval(5s) 判定一次，SpawnChance(0.5) 概率随机选 1/2 号线路，
  在 SpawnPoint1/2 生成随机角色路人（BP_Walker_*）。
- 路人 BeginPlay 读取生成器的 CurrentRoute，走向 ExitPoint1/ExitPoint2，到达后销毁。
- 路人 MoveSpeed=100（比顾客慢）。

用法（编辑器打开）：python Scripts/Anims/author_walker.py
"""
import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Orders"))
import graph_tools as b
import urllib.request

BASE = "http://127.0.0.1:8000/mcp"
WALKERS = ["BP_Walker", "BP_Walker_Ch31", "BP_Walker_Ch42", "BP_Walker_Ch50",
           "BP_Walker_Pete", "BP_Walker_Remy", "BP_Walker_Suzie"]
WALKER_DIR = "/Game/Liushiji/Customers/Walkers"


def _post(payload, sid=None, timeout=300):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if sid:
        headers["Mcp-Session-Id"] = sid
    r = urllib.request.urlopen(urllib.request.Request(BASE, data=json.dumps(payload).encode(), method="POST", headers=headers), timeout=timeout)
    return r.read().decode("utf-8", "replace"), (r.headers.get("Mcp-Session-Id") or sid)


def open_session():
    _, sid = _post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "pi", "version": "1"}}}, timeout=30)
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid, timeout=30)
    return sid


def write_dsl(sid, graph_path, code):
    bd, _ = _post({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                   "params": {"name": "call_tool",
                              "arguments": {"toolset_name": "editor_toolset.toolsets.blueprint.BlueprintTools",
                                            "tool_name": "write_graph_dsl",
                                            "arguments": {"graph": {"refPath": graph_path}, "code": code}}}}, sid)
    data = json.loads(bd)
    txt = data["result"]["content"][0]["text"]
    if '"returnValue"' not in txt and "returnValue" not in txt:
        raise RuntimeError("write_graph_dsl failed: " + txt[:300])
    return txt


WALKER_TEMPLATE = '''(event EventBeginPlay
  (bind sp (Utilities|Casting|CastToBP_WalkerSpawner :Object (Actor|GetActorOfClass :ActorClass "/Game/Liushiji/Customers/BP_WalkerSpawner.BP_WalkerSpawner_C"))
    (:then
      (if (== (Class|BPWalkerSpawner|GetCurrentRoute :self sp) 1)
        (Variables|Default|SetTargetLocation (Class|BPWalkerSpawner|GetExitPoint1 :self sp))
        (else
          (Variables|Default|SetTargetLocation (Class|BPWalkerSpawner|GetExitPoint2 :self sp))))
      (Variables|Default|SetHasTarget true))))
(event EventTick
  (if (== (Variables|Default|GetFaced) false)
    (Variables|Default|SetFacingRot (Math|Rotator|FindLookatRotation :Start (Transformation|GetActorLocation) :Target (Variables|Default|GetTargetLocation)))
    (Transformation|SetActorRotation :NewRotation (Math|Rotator|MakeRotator :Yaw (- (.yaw (Variables|Default|GetFacingRot)) 90.0)))
    (Variables|Default|SetFaced true))
  (if (Variables|Default|GetHasTarget)
    (if (> (Math|Vector|VectorLength (- (Variables|Default|GetTargetLocation) (Transformation|GetActorLocation))) (Variables|Default|GetStopDistance))
      (Transformation|AddActorLocalOffset
        :DeltaLocation (Math|Vector|MakeVector :X 0.0 :Y (* (Variables|Default|GetMoveSpeed) DeltaSeconds) :Z 0.0)
        :bSweep false
        :bTeleport false)
      (else
        (Actor|DestroyActor)))))'''


def spawn_case(i, name):
    code = ('(Game|SpawnActorfromClass :Class "/Game/Liushiji/Customers/Walkers/%s.%s_C" '
            ':SpawnTransform (Math|Transform|MakeTransform :Location (Variables|Default|GetSpawnLoc)))') % (name, name)
    return '(:%d %s)' % (i, code)


SPAWNER_CODE = '''(event EventTick
  (Variables|Default|SetCheckTimer (- (Variables|Default|GetCheckTimer) DeltaSeconds))
  (if (<= (Variables|Default|GetCheckTimer) 0.0)
    (Variables|Default|SetCheckTimer (Variables|Default|GetInterval)))
  (if (== (Variables|Default|GetCheckTimer) (Variables|Default|GetInterval))
    (if (< (Math|Random|RandomFloat) (Variables|Default|GetSpawnChance))
      (Variables|Default|SetCurrentRoute (Math|Random|RandomIntegerinRange :Min 1 :Max 2))
      (else
        (Variables|Default|SetCurrentRoute 0))))
  (if (== (Variables|Default|GetCheckTimer) (Variables|Default|GetInterval))
    (if (== (Variables|Default|GetCurrentRoute) 1)
      (Variables|Default|SetSpawnLoc (Variables|Default|GetSpawnPoint1))
      (else
        (Variables|Default|SetSpawnLoc (Variables|Default|GetSpawnPoint2)))))
  (if (and (== (Variables|Default|GetCheckTimer) (Variables|Default|GetInterval)) (> (Variables|Default|GetCurrentRoute) 0))
    (switch int (Math|Random|RandomIntegerinRange :Min 0 :Max 6)
      %s)))'''


def main():
    sid = open_session()
    for i, name in enumerate(WALKERS):
        path = "%s/%s" % (WALKER_DIR, name)
        # clean non-event nodes
        snap = b.request({'blueprint': path, 'action': 'inspect'})
        ev = [g for g in snap['graphs'] if g['name'] == 'EventGraph'][0]
        drop = [n['id'] for n in ev['nodes'] if n.get('class') != 'K2Node_Event']
        if drop:
            b.request({'blueprint': path, 'action': 'edit', 'operations': [{'op': 'remove_node', 'node': i2} for i2 in drop]})
        write_dsl(sid, "%s.%s:EventGraph" % (path, name), WALKER_TEMPLATE)
        # MoveSpeed default 100
        b.request({'blueprint': path, 'action': 'edit', 'operations': [{'op': 'default', 'name': 'MoveSpeed', 'value': '100.0'}]})
        r = b.request({'blueprint': path, 'action': 'compile'})
        print(name, 'cleaned', len(drop), 'compile', r['errors'], r['warnings'], flush=True)

    # spawner
    spath = '/Game/Liushiji/Customers/BP_WalkerSpawner'
    snap = b.request({'blueprint': spath, 'action': 'inspect'})
    ev = [g for g in snap['graphs'] if g['name'] == 'EventGraph'][0]
    drop = [n['id'] for n in ev['nodes'] if n.get('class') != 'K2Node_Event']
    if drop:
        b.request({'blueprint': spath, 'action': 'edit', 'operations': [{'op': 'remove_node', 'node': i2} for i2 in drop]})
    cases = "\n          ".join(spawn_case(i, WALKERS[i]) for i in range(6))
    cases += ('\n          (:Default (Game|SpawnActorfromClass :Class "/Game/Liushiji/Customers/Walkers/%s.%s_C" '
              ':SpawnTransform (Math|Transform|MakeTransform :Location (Variables|Default|GetSpawnLoc))))') % (WALKERS[6], WALKERS[6])
    write_dsl(sid, spath + '.BP_WalkerSpawner:EventGraph', SPAWNER_CODE % cases)
    for name, val in (('SpawnChance', '0.5'), ('Interval', '5.0'), ('CheckTimer', '5.0')):
        b.request({'blueprint': spath, 'action': 'edit', 'operations': [{'op': 'default', 'name': name, 'value': val}]})
    r = b.request({'blueprint': spath, 'action': 'compile'})
    print('BP_WalkerSpawner cleaned', len(drop), 'compile', r['errors'], r['warnings'], flush=True)


if __name__ == '__main__':
    main()
