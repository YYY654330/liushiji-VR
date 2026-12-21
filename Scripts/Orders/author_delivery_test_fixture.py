"""Author the editor-only fixture used by the physical delivery regression test.

The fixture seeds deterministic quantities without relying on hand tracking or
changing the production Blueprints' defaults. Create its Actor Blueprint in
/Game/Developers/OrderQA before running this script; remove it after testing.
"""
from author_serving_trays import BOWL, YOUTIAO, TrayGraph
from graph_tools import BP, SYS, lane_fields, request

FIXTURE = "/Game/Developers/OrderQA/BP_OrderDeliveryFixture"
MANAGER = BP + ".BP_OrderManager_C"
PRODUCTS = ("SoyMilk", "Pancake", "Bun", "Shaomai", "Congee", "PreservedEggPorkPorridge", "Youtiao")


def editor(action, **params):
    result = request(dict(blueprint=FIXTURE, action=action, **params))
    if result.get("success") is False:
        raise RuntimeError(result)
    return result


def obj(name, kind):
    return dict(name=name, type="object", type_object=kind)


def assign(g, previous, instance, owner, name, value):
    node = g.set(name, value, owner)
    g.put(node, "self", instance)
    g.chain(previous, node)
    return node


def function(name, inputs):
    if name not in {x["name"] for x in editor("inspect")["graphs"]}:
        editor("edit", operations=[dict(op="create_function", name=name, inputs=inputs)])
        editor("compile")
    return TrayGraph(name)


def commit(g):
    editor("edit", operations=[dict(op="clear_function", name=g.name), *g.ops])


def seed_food():
    for name, kind, variable, setter, input_type in (
        ("FillBowl", BOWL, "VolumeMl", "RefreshSoup", dict(type="real", subcategory="double")),
        ("FillYoutiao", YOUTIAO, "CurrentCount", "ArrangeBatch", dict(type="int")),
    ):
        g = function(name, [obj("Item", kind), dict(name="Amount", **input_type)])
        previous = assign(g, g.name + "::entry", g.arg("Item"), kind, variable, g.arg("Amount"))
        g.chain(previous, g.call(setter, kind, self=g.arg("Item")))
        commit(g)


def seed_order():
    g = function("ConfigureOrder", [obj("Manager", MANAGER), dict(name="Tray", type="int64"),
                                  dict(name="OrderId", type="int64"),
                                  *[dict(name=food, type="int64") for food in PRODUCTS]])
    manager = g.arg("Manager")
    left, right = g.branch(g.pure("EqualEqual_Int64Int64", A=g.arg("Tray"), B=1), g.name + "::entry")
    for n, source in ((1, left), (2, right)):
        lane = lane_fields("Left" if n == 1 else "Right")
        fields = [(lane["state"], "NewEnumerator2"), (lane["order"], g.arg("OrderId")), (lane["tray"], n),
                  (lane["paid"], False), (lane["locked"], False), (f"bOrder{n}PendingPickup", False),
                  (f"Ticket{n}Phase", 0), (f"bTicket{n}TimedOut", False), (f"bTicket{n}RejectedSubmission", False),
                  (f"Order{n}Deadline", g.pure("Add_DoubleDouble", A=g.pure("GetGameTimeInSeconds", SYS), B=240))]
        fields += [(f"Order{n}{food}Count", g.arg(food)) for food in PRODUCTS]
        for field, value in fields:
            source = assign(g, source, manager, MANAGER, field, value)
    commit(g)

    g = function("UseFastAnimations", [obj("Manager", MANAGER)])
    assign(g, g.name + "::entry", g.arg("Manager"), MANAGER, "bTicketAnimationsEnabled", False)
    commit(g)

    g = function("FinishPickup", [obj("Manager", MANAGER), dict(name="Tray", type="int64")])
    manager = g.arg("Manager")
    left, right = g.branch(g.pure("EqualEqual_Int64Int64", A=g.arg("Tray"), B=1), g.name + "::entry")
    for n, source in ((1, left), (2, right)):
        previous = assign(g, source, manager, MANAGER, f"Tray{n}PickupReadyTime", 0)
        g.chain(previous, g.call(f"ConfirmEmptyTray{n}", MANAGER, self=manager, ReportBlocked=False))
    commit(g)


if __name__ == "__main__":
    seed_food()
    seed_order()
    print(editor("compile"), editor("save"), flush=True)
