"""价值链接入：按菜品单价结算，并提供简化调试键（1/2 直接核销、5 打印资金）。

运行方式（编辑器未处于 PIE，Python 插件已启用）：
    py "E:/Unreal/liushiji-VR/Scripts/Orders/author_menu_prices.py"

本脚本只打补丁，不重建蓝图；可重复运行。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import graph_tools as b
from graph_tools import Graph, Ref, request, STR

PRICES = {"SoyMilk": 3, "Pancake": 8, "Bun": 3, "Shaomai": 3, "Congee": 5, "PreservedEggPorkPorridge": 5, "Youtiao": 3}

def price_field(product):
    return "CongeePrice" if product == "PreservedEggPorkPorridge" else product + "Price"


def snapshot():
    return request({"blueprint": b.BP, "action": "inspect"})


def edit(operations, label):
    if not operations:
        return
    result = request({"blueprint": b.BP, "action": "edit", "operations": operations})
    if result.get("success") is False:
        raise RuntimeError((label, result))
    print(json.dumps({"batch": label, "operations": len(operations)}), flush=True)


def compile_bp():
    result = request({"blueprint": b.BP, "action": "compile"})
    assert result.get("success"), result
    print(json.dumps({"compile": "ok"}), flush=True)


def prepare():
    snap = snapshot()
    have = {v["name"] for v in snap["variables"]}
    operations = []
    for product, value in PRICES.items():
        name = price_field(product)
        if product == "PreservedEggPorkPorridge":
            continue
        if name not in have:
            operations.append({"op": "variable", "name": name, "type": "int64", "value": str(value)})
    if "DishMenu" not in have:
        operations.append({"op": "variable", "name": "DishMenu", "type": "object",
                           "type_object": "/Script/Engine.DataTable", "value": "None"})
    if "bUseDishMenu" not in have:
        operations.append({"op": "variable", "name": "bUseDishMenu", "type": "bool", "value": "false"})
    graphs = {g["name"] for g in snap["graphs"]}
    if "DebugPrintFunds" not in graphs:
        operations.append({"op": "create_function", "name": "DebugPrintFunds", "inputs": []})
    edit(operations, "menu-prepare")
    compile_bp()


def order_value(g, slot):
    """Sum the line totals for all menu items."""
    total = 0
    for product in PRICES:
        subtotal = g.pure("Multiply_Int64Int64", A=g.get(f"Order{slot}{product}Count"),
                          B=g.get(price_field(product)))
        total = g.pure("Add_Int64Int64", A=total, B=subtotal)
    return total


def patch_settlement():
    """结算处改为 Revenue = Revenue + 该单按量金额。"""
    snap = snapshot()
    graphs = {g["name"]: g for g in snap["graphs"]}
    for slot in (1, 2):
        nodes = graphs["DeliverTrayOrder%d" % slot]["nodes"]
        by_id = {node["id"]: node for node in nodes}
        target = next(node for node in nodes if node.get("title") == "Set Revenue")
        pin = next(p for p in target["pins"] if p["name"] == "Revenue")
        source = pin["links"][0]["node"] if pin.get("links") else None
        upstream_variables = set()
        remaining = [source] if source else []
        seen = set()
        while remaining:
            node_id = remaining.pop()
            if node_id in seen:
                continue
            seen.add(node_id)
            node = by_id[node_id]
            if node["class"] == "K2Node_VariableGet":
                upstream_variables.update(pin["name"] for pin in node["pins"] if pin["direction"] == "out")
            remaining.extend(link["node"] for pin in node["pins"] if pin["direction"] == "in"
                             for link in pin["links"])
        required = {"Revenue", *(price_field(product) for product in PRICES),
                    *(f"Order{slot}{product}Count" for product in PRICES)}
        if required <= upstream_variables:
            print(json.dumps({"skip": "DeliverTrayOrder%d already accumulates" % slot}), flush=True)
            continue
        source_title = by_id[source].get("title") if source else None
        source_function = by_id[source].get("function") if source else None
        known = source_function == "Add_Int64Int64" or source_title == "Get OrderPrice"
        if not known:
            raise RuntimeError(("DeliverTrayOrder%d unexpected source" % slot, source_title, source_function))
        g = Graph("DeliverTrayOrder%d" % slot)
        g.ops.append({"op": "break", "node": target["id"], "pin": "Revenue"})
        total = g.pure("Add_Int64Int64", A=g.get("Revenue"), B=order_value(g, slot))
        g.put(target["id"], "Revenue", total)
        g.submit()
        print(json.dumps({"patched": "DeliverTrayOrder%d" % slot}), flush=True)


def debug_funds():
    """5 号键：打印已完成订单累计入账金额。"""
    edit([{"op": "clear_function", "name": "DebugPrintFunds"}], "clear-DebugPrintFunds")
    g = Graph("DebugPrintFunds")
    enabled, _ = g.branch(g.get("bDebugKeysEnabled"), g.name + "::entry")
    message = g.pure("Concat_StrStr", STR, A="资金：",
                     B=g.pure("Conv_Int64ToString", STR, InInt=g.get("Revenue")))
    report = g.call("ReportOrderMessage", Message=message)
    g.chain(enabled, report)
    g.submit()


def route_keys():
    """1/2 直接核销提交（跳过物理校验），5 打印资金。"""
    snap = snapshot()
    nodes = next(g for g in snap["graphs"] if g["name"] == "EventGraph")["nodes"]
    existing = {node["key"]: node["id"] for node in nodes if node.get("key")}
    by_id = {node["id"]: node for node in nodes}
    g = Graph("EventGraph")
    for key, function in [("One", "DebugDeliverLeft"), ("Two", "DebugDeliverRight"),
                          ("Five", "DebugPrintFunds")]:
        alias = existing.get(key)
        if alias:
            g.ops.append({"op": "break", "node": alias, "pin": "Pressed"})
            source = Ref(alias, "Pressed")
        else:
            source = Ref(g.add("key", key=key), "Pressed")
        call = g.add("call", function=function, **{"class": "self"})
        g.chain(source, call)
    g.submit()
    print(json.dumps({"keys": {"1": "DebugDeliverLeft", "2": "DebugDeliverRight",
                               "5": "DebugPrintFunds"}}), flush=True)


if __name__ == "__main__":
    prepare()
    patch_settlement()
    debug_funds()
    route_keys()
    compile_bp()
