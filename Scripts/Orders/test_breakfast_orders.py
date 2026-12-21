"""Exercise the cooked Blueprint logic through the editor's transient-actor harness."""
from author_menu_prices import PRICES
from author_paper_orders import MENU, SINGLE_UNIT_PRODUCTS, LARGE_SLOT_PRODUCTS, PORRIDGE_PRODUCTS
from graph_tools import lane_fields
from author_serving_trays import editor


PRODUCTS = tuple(product for product, _ in MENU)


def menu_combinations():
    for first, product in enumerate(PRODUCTS):
        yield {product: 1}
        for second in range(first, len(PRODUCTS)):
            other = PRODUCTS[second]
            if product == other and product in SINGLE_UNIT_PRODUCTS:
                continue
            if any(product in group and other in group for group in (LARGE_SLOT_PRODUCTS, PORRIDGE_PRODUCTS)):
                continue
            yield {product: 2} if product == other else {product: 1, other: 1}


def step(function, setup=None, args=None, expect=None):
    entry = {"function": function}
    for key, values in (("set", setup), ("args", args), ("expect", expect)):
        if values:
            entry[key] = {name: str(value) for name, value in values.items()}
    return entry


def verify_generation(side):
    lane = lane_fields(side)
    slot = lane["num"]
    fields = [f"Order{slot}{product}Count" for product in PRODUCTS]
    other = f"Order{3-slot}PancakeCount"
    refill = step(f"Refill{side}Order", {lane["state"]: "NewEnumerator0", other: 1},
                  expect={other: 1})
    result = editor("test", steps=[refill]*600)
    assert result["passed"], side
    actual = {tuple(int(row["values"][name]) for name in fields) for row in result["steps"]}
    expected = set()
    for first in range(len(PRODUCTS)):
        for second in range(-1, len(PRODUCTS)):
            if first == second and PRODUCTS[first] in SINGLE_UNIT_PRODUCTS:
                continue
            if second >= 0 and any(PRODUCTS[first] in group and PRODUCTS[second] in group
                                   for group in (LARGE_SLOT_PRODUCTS, PORRIDGE_PRODUCTS)):
                continue
            expected.add(tuple(int(i == first)+int(i == second) for i in range(len(PRODUCTS))))
    assert actual == expected, (side, expected-actual, actual-expected)
    return len(actual)


def verify_delivery(side):
    lane = lane_fields(side)
    slot = lane["num"]
    steps = []
    for menu in menu_combinations():
        setup = {
            lane["state"]: "NewEnumerator2", lane["order"]: 42, lane["tray"]: slot,
            lane["paid"]: "False", lane["locked"]: "False", "Revenue": 0,
            "bTicketAnimationsEnabled": "True", f"Ticket{slot}Phase": 0,
            f"bTicket{slot}TimedOut": "False", f"bOrder{slot}PendingPickup": "False",
            f"Order{slot}Deadline": 0,
            **{f"Order{slot}{food}Count": menu.get(food, 0) for food in PRODUCTS},
        }
        args = {
            "OrderId": 42, "TrayId": slot, "MinSoyMilkFillRatio": .9,
            "bOverflow": "False", "bHeld": "False",
            **{f"{food}Count": menu.get(food, 0) for food in PRODUCTS},
        }
        rejected = {"Revenue": 0, f"bOrder{slot}PendingPickup": "False"}
        steps.append(step("TryDeliverMenuTray", setup, {**args, "BunCount": menu.get("Bun", 0)+1}, rejected))
        steps.append(step("TryDeliverMenuTray", setup, {**args, "YoutiaoCount": 1-menu.get("Youtiao", 0)}, rejected))
        steps.append(step("TryDeliverMenuTray", setup, {**args, "PreservedEggPorkPorridgeCount": 1-menu.get("PreservedEggPorkPorridge", 0)}, rejected))
        steps.append(step("TryDeliverMenuTray", setup, {**args, "bHeld": "True"}, rejected))
        if "SoyMilk" in menu:
            steps.append(step("TryDeliverMenuTray", setup, {**args, "MinSoyMilkFillRatio": .79}, rejected))
        price = sum(PRICES[food]*count for food, count in menu.items())
        accepted = {"Revenue": price, f"PendingPickupOrder{slot}Id": 42, f"bOrder{slot}PendingPickup": "True"}
        steps.append(step("TryDeliverMenuTray", setup, args, accepted))
        steps.append(step("TryDeliverMenuTray", args=args, expect=accepted))
    result = editor("test", steps=steps)
    for index, row in enumerate(result["steps"]):
        assert row["passed"], (side, steps[index], row["values"].get("LastMessage"), row["values"].get("Revenue"))
    return len(steps)


if __name__ == "__main__":
    for side in ("Left", "Right"):
        print(f"{side}: {verify_generation(side)} order combinations, {verify_delivery(side)} delivery checks")
