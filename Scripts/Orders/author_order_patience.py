"""Add independent order deadlines to the existing order manager."""
from author_ticket_effects import graph, now, setter, submit, SYS


def arm_deadline(slot):
    g = graph(f"ArmOrderPatience{slot}")
    state = "OrderState" if slot == 1 else "RightOrderState"
    active, _ = g.branch(g.enum_is(g.get(state), "NewEnumerator2"), g.name + "::entry")
    duration = g.pure("FMax", A=1, B=g.get("OrderPatienceSeconds"))
    setter(g, f"Order{slot}Deadline", g.pure("Add_DoubleDouble", A=now(g), B=duration), active)
    submit(g)


def check_deadline(slot):
    g = graph(f"CheckOrderPatience{slot}")
    state = "OrderState" if slot == 1 else "RightOrderState"
    active = g.enum_is(g.get(state), "NewEnumerator2")
    idle = g.pure("EqualEqual_Int64Int64", A=g.get(f"Ticket{slot}Phase"), B=0)
    can_expire = g.pure("BooleanAND", A=active, B=idle)
    deadline = g.get(f"Order{slot}Deadline")
    armed = g.pure("Greater_DoubleDouble", A=deadline, B=0)
    reached_deadline = g.pure("GreaterEqual_DoubleDouble", A=now(g), B=deadline)
    expired = g.pure("BooleanAND", A=armed, B=reached_deadline)
    yes, _ = g.branch(g.pure("BooleanAND", A=can_expire, B=expired), g.name + "::entry")
    timed_out = setter(g, f"bTicket{slot}TimedOut", True, yes)
    outgoing = setter(g, state, "NewEnumerator3", timed_out)
    report = g.report(f"订单{slot}超时，正在更换订单。", outgoing)
    swap = g.call(f"StartTicketSwap{slot}")
    g.chain(report, swap)
    submit(g)


def build():
    for slot in (1, 2):
        arm_deadline(slot)
        check_deadline(slot)
    g = graph("UpdateOrderPatience")
    first = g.call("CheckOrderPatience1")
    second = g.call("CheckOrderPatience2")
    refresh = g.call("RefreshOrderHUD")
    g.chain(g.name + "::entry", first)
    g.chain(first, second)
    g.chain(second, refresh)
    submit(g)
