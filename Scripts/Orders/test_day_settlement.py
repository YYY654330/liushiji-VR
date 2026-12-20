"""Exercise the actual order-manager graphs and a dedicated development SaveGame slot."""
from author_day_settlement import BP, editor
from author_menu_prices import PRICES
from graph_tools import lane_fields
from uuid import uuid4

SLOT = "LSJ_DevSettlementTest_" + uuid4().hex
PRODUCTS = tuple(PRICES)


def step(function, setup=None, args=None, expect=None):
    result = {"function": function}
    for name, values in (("set", setup), ("args", args), ("expect", expect)):
        if values:
            result[name] = {key: str(value) for key, value in values.items()}
    return result


def order(slot, order_id, menu):
    lane = lane_fields("Left" if slot == 1 else "Right")
    setup = {
        lane["state"]: "NewEnumerator2", lane["order"]: order_id, lane["tray"]: slot,
        lane["paid"]: False, lane["locked"]: False, f"Ticket{slot}Phase": 0,
        f"bOrder{slot}PendingPickup": False, f"Order{slot}Deadline": 0,
        **{f"Order{slot}{food}Count": menu.get(food, 0) for food in PRODUCTS},
    }
    args = {"OrderId": order_id, "TrayId": slot, "MinSoyMilkFillRatio": .95,
            "bOverflow": False, "bHeld": False,
            **{f"{food}Count": menu.get(food, 0) for food in PRODUCTS}}
    return setup, args


def run(steps):
    result = editor(BP, "test", steps=steps)
    for i, row in enumerate(result["steps"]):
        assert row["passed"], (i, steps[i], row["values"])
    return result


def main():
    print("Test save slot", SLOT, flush=True)
    seed = {
        "bBusinessClosed": True, "bSettlementSaved": False, "BusinessRoundId": "seed-50",
        "BusinessSaveSlot": SLOT, "Revenue": 50,
    }
    # A fresh dedicated slot makes this test independent of the player's SaveGame.
    run([step("SaveBusinessResult", seed, expect={"CumulativeRevenue": 50, "bSettlementSaved": True})])
    steps = []
    menus = ({"SoyMilk": 2}, {"Pancake": 1}, {"Bun": 2},
             {"Shaomai": 1, "Congee": 1}, {"PreservedEggPorkPorridge": 1, "Youtiao": 1})
    revenue = 0
    for index, menu in enumerate(menus, 1):
        slot = 1 if index % 2 else 2
        order_id = 100 + index
        setup, args = order(slot, order_id, menu)
        if index == 1:
            setup.update(bBusinessClosed=False, bBusinessStarted=False, Revenue=0, SuccessfulDeliveries=0,
                         bCustomerDrivenOrders=True, bTicketAnimationsEnabled=False, bShowSettlementUI=False,
                         BusinessRoundId="day-43", BusinessSaveSlot=SLOT)
            wrong = {**args, "SoyMilkCount": 1}
            steps.append(step("TryDeliverMenuTray", setup, wrong,
                              {"Revenue": 0, "SuccessfulDeliveries": 0, "CurrentOrderId": order_id,
                               "OrderState": "NewEnumerator2"}))
            setup = None
        revenue += sum(PRICES[food] * count for food, count in menu.items())
        accepted = {"Revenue": revenue, "SuccessfulDeliveries": index,
                    f"PendingPickupOrder{slot}Id": order_id, f"bOrder{slot}PendingPickup": True}
        steps.append(step("TryDeliverMenuTray", setup, args, accepted))
        steps.append(step("TryDeliverMenuTray", args=args, expect=accepted))
        if index != len(menus):
            steps.append(step("ConfirmPickup", args={"OrderId": order_id, "TrayId": slot, "bTrayCleared": True},
                              expect={"Revenue": revenue, "SuccessfulDeliveries": index}))
    assert revenue == 43
    unfinished, _ = order(2, 200, {"Bun": 1})
    unfinished.update(BusinessDeadline=99999, bBusinessStarted=True)
    closed = {"Revenue": 43, "SuccessfulDeliveries": 5, "UnfinishedOrders": 1,
              "TimedOutOrders": 0, "bBusinessClosed": True, "CumulativeRevenue": 93,
              "bSettlementSaved": True}
    steps.append(step("EndBusiness", unfinished, expect=closed))
    steps.append(step("EndBusiness", expect=closed))
    steps.append(step("SaveBusinessResult", {"bSettlementSaved": False}, expect=closed))
    late_setup, late_args = order(2, 300, {"SoyMilk": 1})
    steps.append(step("TryDeliverMenuTray", late_setup, late_args, closed))
    run(steps)
    run([step("ReadBusinessHistory", {"BusinessSaveSlot": SLOT}, expect={"CumulativeRevenue": 93})])
    print("Settlement", len(steps)+2, "checks passed; example 50 + 43 = 93", flush=True)


if __name__ == "__main__":
    main()
