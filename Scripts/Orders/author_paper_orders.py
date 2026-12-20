"""Extend, rather than rebuild, the existing two-order Blueprint."""
import json
from pathlib import Path
import graph_tools as b
from graph_tools import request

BP = b.BP
TICKET = "/Game/Liushiji/Orders/WBP_OrderTicket.WBP_OrderTicket_C"
COMPONENT = "/Script/UMG.WidgetComponent"
DISSOLVE = "/Game/Liushiji/Orders/M_OrderTicketDissolve.M_OrderTicketDissolve"
MATH, STR, TEXT, SYS = b.MATH, b.STR, b.TEXT, b.SYS
Graph, Ref = b.Graph, b.Ref
MENU = [("SoyMilk", "豆浆"), ("Pancake", "煎饼"), ("Bun", "包子"), ("Shaomai", "烧卖"),
        ("Congee", "黑米粥"), ("PreservedEggPorkPorridge", "皮蛋瘦肉粥"), ("Youtiao", "油条")]
SINGLE_UNIT_PRODUCTS = {"Pancake", "Congee", "PreservedEggPorkPorridge", "Youtiao"}
LARGE_SLOT_PRODUCTS = {"Pancake", "Youtiao"}
PORRIDGE_PRODUCTS = {"Congee", "PreservedEggPorkPorridge"}
ROOT = Path(__file__).resolve().parents[2] / "Saved/Tests/Orders"
ROOT.mkdir(parents=True, exist_ok=True)

def edit(operations, label):
    result = request({"blueprint":BP,"action":"edit","operations":operations})
    if result.get("success") is False:
        raise RuntimeError((label,result))
    print(json.dumps({"batch":label,"operations":len(operations)}),flush=True)
    return result
b.edit = edit

def compile_bp():
    result = request({"blueprint":BP,"action":"compile"})
    print(json.dumps({"compile":result}),flush=True)
    assert result.get("success"),result

def clear(g):
    edit([{"op":"clear_function","name":g}],"clear-"+g)
    return Graph(g)

def fields(side):
    f = b.lane_fields(side)
    n=f["num"]
    f.update(label="订单"+str(n),soy=f"Order{n}SoyMilkCount",pancake=f"Order{n}PancakeCount",
        widget=f"Ticket{n}Widget",display=f"Ticket{n}Display")
    return f

CONTENTS = [
    {"name":"OrderId","type":"int64"}, {"name":"TrayId","type":"int64"},
    {"name":"SoyMilkCount","type":"int64"}, {"name":"PancakeCount","type":"int64"},
    {"name":"MinSoyMilkFillRatio","type":"real","subcategory":"double"},
    {"name":"bOverflow","type":"bool"}, {"name":"bHeld","type":"bool"},
]
EXTRA_MENU = MENU[2:]
BREAKFAST_CONTENTS = CONTENTS + [
    {"name": product+"Count", "type": "int64"} for product, _ in EXTRA_MENU if product != "Youtiao"
]
MENU_CONTENTS = BREAKFAST_CONTENTS + [{"name": "YoutiaoCount", "type": "int64"}]

def prepare():
    snapshot=request({"blueprint":BP,"action":"inspect"})
    existing={v["name"] for v in snapshot["variables"]}
    ops=[]
    for n in [1,2]:
        for product, _ in MENU:
            name=f"Order{n}{product}Count"
            if name not in existing:
                ops.append({"op":"variable","name":name,"type":"int64","value":"0"})
        for name,typ in [(f"Ticket{n}Widget",TICKET),(f"Ticket{n}Display",COMPONENT),(f"Ticket{n}Actor","/Script/Engine.Actor")]:
            if name not in existing:
                ops.append({"op":"variable","name":name,"type":"object","type_object":typ,"value":"None"})
        for name,typ,value in [(f"PendingPickupOrder{n}Id","int64","0"),(f"bOrder{n}PendingPickup","bool","false"),
            (f"Ticket{n}Phase","int64","0"),(f"Ticket{n}PhaseStartTime","real","0"),
            (f"Order{n}Deadline","real","0"),(f"bTicket{n}TimedOut","bool","false"),
            (f"bTicket{n}RejectedSubmission","bool","false")]:
            if name not in existing:
                desc={"op":"variable","name":name,"type":typ,"value":value}
                if typ=="real":desc["subcategory"]="double"
                ops.append(desc)
        for name,typ in [(f"Ticket{n}Backing","/Script/Engine.StaticMeshComponent"),(f"Ticket{n}Material","/Script/Engine.MaterialInstanceDynamic"),(f"Ticket{n}ParticleActor","/Script/Engine.Actor")]:
            if name not in existing:ops.append({"op":"variable","name":name,"type":"object","type_object":typ,"value":"None"})
    for name,typ,value in [("bTicketAnimationsEnabled","bool","true"),("TicketDissolveDuration","real","0.65"),("TicketGapDuration","real","0.12"),("TicketRevealDuration","real","0.25"),("OrderPatienceSeconds","real","240")]:
        if name not in existing:
            desc={"op":"variable","name":name,"type":typ,"value":value}
            if typ=="real":desc["subcategory"]="double"
            ops.append(desc)
    graphs={g["name"] for g in snapshot["graphs"]}
    for name in ("MenuFirstItem", "MenuSecondRank"):
        if name not in existing:
            ops.append({"op":"variable","name":name,"type":"int","value":"0"})
    if "TryDeliverBreakfastTray" not in graphs:
        ops.append({"op":"create_function","name":"TryDeliverBreakfastTray","inputs":BREAKFAST_CONTENTS})
    if "TryDeliverMenuTray" not in graphs:
        ops.append({"op":"create_function","name":"TryDeliverMenuTray","inputs":MENU_CONTENTS})
    for name in ["TryDeliverTrayContents","DeliverTrayOrder1","DeliverTrayOrder2"]:
        if name not in graphs:
            ops.append({"op":"create_function","name":name,"inputs":CONTENTS})
    for name in ["ReplaceOrderTicket1","ReplaceOrderTicket2","ResolveTicketDisplays","UpdateOrderPatience"]+[
        prefix+str(n) for n in [1,2] for prefix in ["StartTicketSwap","TickTicketSwap","FinishTicketSwap","EndTicketAnimation","SpawnTicketParticles","StopTicketParticles","ArmOrderPatience","CheckOrderPatience"]]:
        if name not in graphs:
            ops.append({"op":"create_function","name":name,"inputs":[]})
    if ops: edit(ops,"paper-prepare")
    compile_bp()

def refill(side):
    f=fields(side)
    g=clear("Refill"+side+"Order")
    n=f["num"]
    state=g.get(f["state"])
    allowed=g.pure("BooleanOR",A=g.enum_is(state,"NewEnumerator0"),B=g.enum_is(state,"NewEnumerator4"))
    prev,_=g.branch(allowed,g.name+"::entry")
    first=g.get("MenuFirstItem")
    rank=g.get("MenuSecondRank")
    offset=g.pure("SelectInt",A=1,B=0,bPickA=g.pure("GreaterEqual_IntInt",A=rank,B=first))
    other=g.pure("Add_IntInt",A=rank,B=offset)
    # Foods that need a dedicated physical slot cannot be served twice.
    duplicate=g.pure("EqualEqual_IntInt",A=rank,B=-2)
    for index,(product,_) in enumerate(MENU):
        if product in SINGLE_UNIT_PRODUCTS:
            duplicate=g.pure("BooleanAND",A=duplicate,B=g.pure("NotEqual_IntInt",A=first,B=index))
    second_candidate=g.pure("SelectInt",A=first,B=other,bPickA=duplicate)
    # The large slot and the porridge slot can each hold one serving.
    def uses_slot(choice, products):
        matches=False
        for index,(product,_) in enumerate(MENU):
            if product in products:
                matches=g.pure("BooleanOR",A=matches,B=g.pure("EqualEqual_IntInt",A=choice,B=index))
        return matches
    conflict=False
    for products in (LARGE_SLOT_PRODUCTS, PORRIDGE_PRODUCTS):
        same_slot=g.pure("BooleanAND",A=uses_slot(first, products),B=uses_slot(second_candidate, products))
        conflict=g.pure("BooleanOR",A=conflict,B=same_slot)
    second=g.pure("SelectInt",A=-1,B=second_candidate,bPickA=conflict)
    counts=[]
    for index,(product,_) in enumerate(MENU):
        first_match=g.pure("EqualEqual_IntInt",A=first,B=index)
        second_match=g.pure("EqualEqual_IntInt",A=second,B=index)
        count=g.pure("Add_IntInt",A=g.pure("SelectInt",A=1,B=0,bPickA=first_match),
            B=g.pure("SelectInt",A=1,B=0,bPickA=second_match))
        counts.append((f"Order{n}{product}Count",g.pure("Conv_IntToInt64",InInt=count)))
    for name,value in [
        (f["order"],g.get("NextOrderId")),
        ("NextOrderId",g.pure("Add_Int64Int64",A=g.get("NextOrderId"),B=1)),
        ("MenuFirstItem",g.pure("RandomIntegerInRange",Min=0,Max=len(MENU)-1)),
        ("MenuSecondRank",g.pure("RandomIntegerInRange",Min=-2,Max=len(MENU)-2)),
        *counts,
        (f"Order{n}Deadline",0),(f"bTicket{n}TimedOut",False),(f"bTicket{n}RejectedSubmission",False),
        (f["tray"],n),(f["paid"],False),(f["locked"],g.get(f"bOrder{n}PendingPickup")),(f["state"],"NewEnumerator2"),
    ]:
        node=g.set(name,value);g.chain(prev,node);prev=node
    replace=g.call(f"ReplaceOrderTicket{n}");g.chain(prev,replace)
    idle,revealing=g.branch(g.pure("EqualEqual_Int64Int64",A=g.get(f"Ticket{n}Phase"),B=0),replace)
    arm=g.call(f"ArmOrderPatience{n}");g.chain(idle,arm)
    report=g.report(f["label"]+"已生成新订单条，请按纸条数量制作。",arm)
    g.chain(revealing,report)
    g.submit()

def ticket_text(g,side):
    f=fields(side)
    n=f["num"]
    ready=g.pure("SelectString",A="制作中·待清盘",B="制作中",bPickA=g.get(f"bOrder{n}PendingPickup"))
    outgoing=g.pure("SelectString",A="订单超时",B="已收款",bPickA=g.get(f"bTicket{n}TimedOut"))
    outgoing=g.pure("SelectString",A="提交错误",B=outgoing,bPickA=g.get(f"bTicket{n}RejectedSubmission"))
    active=g.enum_is(g.get(f["state"]),"NewEnumerator2")
    status=g.pure("SelectString",A=ready,B=outgoing,bPickA=active)
    deadline=g.get(f"Order{n}Deadline")
    has_deadline=g.pure("Greater_DoubleDouble",A=deadline,B=0)
    seconds_left=g.pure("FMax",A=0,B=g.pure("Subtract_DoubleDouble",A=deadline,B=g.pure("GetGameTimeInSeconds",SYS)))
    duration=g.pure("FMax",A=1,B=g.get("OrderPatienceSeconds"))
    remaining=g.pure("SelectFloat",A=seconds_left,B=duration,bPickA=has_deadline)
    seconds=g.pure("FCeil64",A=remaining)
    minutes=g.pure("Divide_Int64Int64",A=seconds,B=60)
    sec_part=g.pure("Percent_Int64Int64",A=seconds,B=60)
    def padded(value):
        prefix=g.pure("SelectString",A="0",B="",bPickA=g.pure("Less_Int64Int64",A=value,B=10))
        return g.concat(prefix,g.as_string(value))
    timer=g.concat(g.concat(padded(minutes),":"),padded(sec_part))
    timer_line=g.pure("SelectString",A=g.concat("剩余 ",timer),B="",bPickA=active)
    order_number=g.as_string(g.get(f["order"]))
    details="\n"
    for product,label in MENU:
        count=g.get(f"Order{n}{product}Count")
        line=g.concat("\n"+label+" × ",g.as_string(count))
        details=g.concat(details,g.pure("SelectString",A=line,B="",
            bPickA=g.pure("Greater_Int64Int64",A=count,B=0)))
    details=g.concat(g.concat(details,"\n\n"),status)

    screen=g.concat(g.concat(f["label"]+"\n流水号 #",order_number),g.concat(g.concat("\n",timer_line),details))
    paper=g.concat(g.concat(f["label"]+"   #",order_number),details)
    urgent=g.pure("LessEqual_DoubleDouble",A=remaining,B=5)
    ticking=g.pure("SelectInt",A=2,B=1,bPickA=urgent)
    timeout=g.get(f"bTicket{n}TimedOut")
    stopped=g.pure("SelectInt",A=3,B=0,bPickA=timeout)
    mode=g.pure("SelectInt",A=ticking,B=stopped,bPickA=active)
    clock=g.pure("SelectString",A="00:00",B=timer,bPickA=timeout)
    def as_text(value):
        return g.pure("Conv_StringToText",TEXT,InString=value)
    return as_text(paper),as_text(screen),as_text(clock),mode

def refresh():
    ticket_snapshot=request({"blueprint":TICKET.split(".")[0],"action":"inspect"})
    has_clock=any(graph["name"]=="SetCountdownClock" for graph in ticket_snapshot["graphs"])
    g=clear("RefreshOrderHUD")
    texts={side:ticket_text(g,side) for side in ["Left","Right"]}
    prev=g.name+"::entry"
    # Each validity branch rejoins the next branch, so isolated state tests need no widgets.
    branches=[]
    for side in ["Left","Right"]:
        f=fields(side); widget=g.get(f["widget"])
        yes,no=g.branch(g.pure("IsValid",SYS,Object=widget),prev)
        paper,screen,clock,mode=texts[side]
        node=g.set("LeftText",paper if has_clock else screen,TICKET);g.put(node,"self",widget);g.chain(yes,node)
        prev=node
        if has_clock:
            update=g.call("SetCountdownClock",TICKET,DisplayTime=clock,Mode=mode,PhaseOffset=(f["num"]-1)*.84)
            g.put(update,"self",widget);g.chain(node,update)
            prev=update
        branches.append(no)
        if len(branches)>1:
            # Link previous invalid case to the current validity branch.
            current_branch=yes.node
            g.chain(branches[-2],current_branch)
    widget=g.get("OrderHUD")
    yes,no=g.branch(g.pure("IsValid",SYS,Object=widget),prev)
    g.chain(branches[-1],yes.node)
    prev=yes
    for side in ["Left","Right"]:
        node=g.set(side+"Text",texts[side][1],b.HUD_CLASS);g.put(node,"self",widget);g.chain(prev,node);prev=node
    revenue=g.concat("营业额：",g.as_string(g.get("Revenue")))
    revenue=g.concat(revenue," 元　已取餐：")
    revenue=g.concat(revenue,g.as_string(g.pure("Add_Int64Int64",A=g.get("LeftCompletedOrders"),B=g.get("RightCompletedOrders"))))
    for name,value in [("RevenueText",revenue),("MessageText",g.get("LastMessage"))]:
        node=g.set(name,g.pure("Conv_StringToText",TEXT,InString=value),b.HUD_CLASS)
        g.put(node,"self",widget);g.chain(prev,node);prev=node
    g.submit()

def create_widgets():
    g=clear("CreateOrderHUD")
    resolve=g.call("ResolveTicketDisplays");g.chain(g.name+"::entry",resolve)
    prev=resolve
    # Retain the existing screen HUD for the separate order test map.
    create=g.add("create_widget")
    g.ops.append({"op":"pin_object","node":create,"pin":"Class","value":b.HUD_CLASS})
    g.chain(prev,create)
    store=g.set("OrderHUD",Ref(create,"ReturnValue"));g.chain(create,store);prev=store
    timer=g.call("K2_SetTimer",SYS,FunctionName="UpdateOrderPatience",Time=.1,bLooping=True,bMaxOncePerFrame=True)
    g.chain(prev,timer);prev=timer
    world=g.pure("BooleanAND",A=g.pure("IsValid",SYS,Object=g.get("Ticket1Display")),B=g.pure("IsValid",SYS,Object=g.get("Ticket2Display")))
    yes,no=g.branch(world,prev)
    viewport=g.call("AddToViewport","/Script/UMG.UserWidget",ZOrder=10)
    g.put(viewport,"self",g.get("OrderHUD"));g.chain(no,viewport)
    g.submit()

def resolve_displays():
    g=clear("ResolveTicketDisplays")
    prev=g.name+"::entry"
    carry=None
    for n in [1,2]:
        actor=g.get(f"Ticket{n}Actor")
        yes,no=g.branch(g.pure("IsValid",SYS,Object=actor),prev)
        if carry is not None:g.chain(carry,yes.node)
        component=g.call("GetComponentByClass","/Script/Engine.Actor")
        g.put(component,"self",actor)
        g.ops.append({"op":"pin_object","node":component,"pin":"ComponentClass","value":COMPONENT})
        node=g.set(f"Ticket{n}Display",Ref(component,"ReturnValue"));g.chain(yes,node)
        redraw=g.call("SetRedrawTime",COMPONENT,InRedrawTime=1/30)
        g.put(redraw,"self",g.get(f"Ticket{n}Display"));g.chain(node,redraw)
        material=g.call("SetMaterial","/Script/Engine.PrimitiveComponent",ElementIndex=0)
        g.put(material,"self",g.get(f"Ticket{n}Display"))
        g.ops.append({"op":"pin_object","node":material,"pin":"Material","value":DISSOLVE})
        g.chain(redraw,material)
        mid=g.call("GetMaterialInstance",COMPONENT);g.put(mid,"self",g.get(f"Ticket{n}Display"))
        store=g.set(f"Ticket{n}Material",Ref(mid,"ReturnValue"));g.chain(material,store)
        backing=g.call("GetComponentByClass","/Script/Engine.Actor");g.put(backing,"self",actor)
        g.ops.append({"op":"pin_object","node":backing,"pin":"ComponentClass","value":"/Script/Engine.StaticMeshComponent"})
        back=g.set(f"Ticket{n}Backing",Ref(backing,"ReturnValue"));g.chain(store,back)
        prev=back;carry=no
    g.submit()

def replace_ticket(side):
    f=fields(side);g=clear("ReplaceOrderTicket"+str(f["num"]))
    yes,_=g.branch(g.pure("IsValid",SYS,Object=g.get(f["display"])),g.name+"::entry")
    create=g.add("create_widget")
    g.ops.append({"op":"pin_object","node":create,"pin":"Class","value":TICKET})
    g.chain(yes,create)
    store=g.set(f["widget"],Ref(create,"ReturnValue"));g.chain(create,store)
    bind=g.call("SetWidget",COMPONENT,Widget=g.get(f["widget"]))
    g.put(bind,"self",g.get(f["display"]));g.chain(store,bind)
    g.submit()

def deliver_contents(side):
    f=fields(side);g=clear("DeliverTrayOrder"+str(f["num"]))
    checks=[
        (g.enum_is(g.get(f["state"]),"NewEnumerator2"),"当前不接受交付，请等待取餐或新订单。"),
        (g.pure("EqualEqual_Int64Int64",A=g.arg("OrderId"),B=g.get(f["order"])),"订单流水号已失效。"),
        (g.pure("EqualEqual_Int64Int64",A=g.arg("TrayId"),B=g.get(f["tray"])),"请使用本订单对应的餐盘。"),
        (g.pure("Not_PreBool",A=g.arg("bHeld")),"请先松手，把餐品放稳。"),
        (g.pure("EqualEqual_Int64Int64",A=g.arg("SoyMilkCount"),B=g.get(f["soy"])),"豆浆数量与纸条不符。"),
        (g.pure("EqualEqual_Int64Int64",A=g.arg("PancakeCount"),B=g.get(f["pancake"])),"煎饼数量与纸条不符。"),
        (g.pure("Not_PreBool",A=g.get(f["paid"])),"本单已经收款。"),
        (g.pure("Not_PreBool",A=g.get(f["locked"])),"餐盘已锁定，请等待取餐。"),
        (g.pure("EqualEqual_Int64Int64",A=g.get(f"Ticket{f['num']}Phase"),B=0),"订单条正在更换，请稍候。"),
    ]
    # Enforce the deadline even when submission arrives before the next display tick.
    check_time=g.call(f"CheckOrderPatience{f['num']}");g.chain(g.name+"::entry",check_time)
    prev=check_time
    for cond,msg in checks:prev=g.require(cond,prev,f["label"]+"："+msg)
    has_soy=g.pure("Greater_Int64Int64",A=g.get(f["soy"]),B=0)
    # No liquid checks for orders requesting zero cups.
    liquid_valid=g.pure("BooleanAND",A=g.pure("Not_PreBool",A=g.arg("bOverflow")),B=g.pure("BooleanAND",A=g.pure("GreaterEqual_DoubleDouble",A=g.arg("MinSoyMilkFillRatio"),B=.8),B=g.pure("LessEqual_DoubleDouble",A=g.arg("MinSoyMilkFillRatio"),B=1)))
    prev=g.require(g.pure("BooleanOR",A=g.pure("Not_PreBool",A=has_soy),B=liquid_valid),prev,f["label"]+"：豆浆液位不足、超量或溢出，请检查所有杯子。")
    for name,value in [(f"bTicket{f['num']}TimedOut",False),(f["state"],"NewEnumerator3"),(f["locked"],True),(f["paid"],True),
        (f"PendingPickupOrder{f['num']}Id",g.get(f["order"])),(f"bOrder{f['num']}PendingPickup",True),
        ("Revenue",g.pure("Add_Int64Int64",A=g.get("Revenue"),B=g.get("OrderPrice")))]:
        node=g.set(name,value);g.chain(prev,node);prev=node
    report=g.report(f["label"]+"交付正确，已自动收款；旧纸条消散后生成新单。",prev)
    swap=g.call("StartTicketSwap"+str(f["num"]));g.chain(report,swap)
    g.submit()

def pickup(side):
    f=fields(side);n=f["num"];g=clear("Pickup"+side+"Order")
    checks=[
        (g.get(f"bOrder{n}PendingPickup"),"没有等待取餐的已提交订单。"),
        (g.pure("EqualEqual_Int64Int64",A=g.arg("OrderId"),B=g.get(f"PendingPickupOrder{n}Id")),"忽略旧回执，请使用餐盘上已提交订单的流水号。"),
        (g.pure("EqualEqual_Int64Int64",A=g.arg("TrayId"),B=g.get(f["tray"])),"取餐回执盘号不符。"),
        (g.arg("bTrayCleared"),"餐盘尚未清空。"),
        (g.get(f["locked"]),"盘位并未锁定。"),
    ]
    prev=g.name+"::entry"
    for condition,message in checks:prev=g.require(condition,prev,f["label"]+"："+message)
    for name,value in [("LastCompleted"+side+"OrderId",g.get(f"PendingPickupOrder{n}Id")),
        (f"bOrder{n}PendingPickup",False),(f["locked"],False),
        (side+"CompletedOrders",g.pure("Add_Int64Int64",A=g.get(side+"CompletedOrders"),B=1))]:
        node=g.set(name,value);g.chain(prev,node);prev=node
    g.report(f["label"]+"原餐品已取走，盘位已释放；当前新订单保持不变。",prev)
    g.submit()

def dispatch():
    g=clear("TryDeliverTrayContents")
    legacy=g.call("TryDeliverBreakfastTray",**{i["name"]:g.arg(i["name"]) for i in CONTENTS})
    g.chain(g.name+"::entry",legacy)
    g.submit()

    g=clear("TryDeliverBreakfastTray")
    legacy=g.call("TryDeliverMenuTray",YoutiaoCount=0,
                  **{i["name"]:g.arg(i["name"]) for i in BREAKFAST_CONTENTS})
    g.chain(g.name+"::entry",legacy)
    g.submit()

    g=clear("TryDeliverMenuTray")
    one,other=g.branch(g.pure("EqualEqual_Int64Int64",A=g.arg("TrayId"),B=1),g.name+"::entry")
    two,invalid=g.branch(g.pure("EqualEqual_Int64Int64",A=g.arg("TrayId"),B=2),other)
    for n,prev in [(1,one),(2,two)]:
        for product,label in EXTRA_MENU:
            matches=g.pure("EqualEqual_Int64Int64",A=g.arg(product+"Count"),B=g.get(f"Order{n}{product}Count"))
            prev=g.require(matches,prev,f"{n}号盘{label}数量与订单不符。")
        node=g.call("DeliverTrayOrder"+str(n),**{i["name"]:g.arg(i["name"]) for i in CONTENTS});g.chain(prev,node)
    g.report("无效盘号，请使用订单1或订单2对应的餐盘。",invalid)
    g.submit()

def legacy(side):
    # Preserve the old interface for teammates; it represents a single product type.
    g=clear("Deliver"+side+"Order")
    soy=g.pure("BooleanOR",A=g.pure("EqualEqual_NameName",A=g.arg("ProductId"),B="SoyMilk"),B=g.pure("EqualEqual_NameName",A=g.arg("ProductId"),B="Food.SoyMilk"))
    pancake=g.pure("BooleanOR",A=g.pure("EqualEqual_NameName",A=g.arg("ProductId"),B="Pancake"),B=g.pure("EqualEqual_NameName",A=g.arg("ProductId"),B="Food.Pancake"))
    s,other=g.branch(soy,g.name+"::entry")
    p,invalid=g.branch(pancake,other)
    for source,soy_count,pancake_count in [(s,g.arg("ItemCount"),0),(p,0,g.arg("ItemCount"))]:
        node=g.call("TryDeliverTrayContents",OrderId=g.arg("OrderId"),TrayId=g.arg("TrayId"),SoyMilkCount=soy_count,PancakeCount=pancake_count,MinSoyMilkFillRatio=g.arg("FillRatio"),bOverflow=g.arg("bOverflow"),bHeld=g.arg("bHeld"));g.chain(source,node)
    g.report("餐品类型不符，当前只接受豆浆和煎饼。",invalid);g.submit()

def debug_delivery(side):
    f=fields(side)
    slot=f["num"]
    g=clear("DebugDeliver"+side)
    enabled,_=g.branch(g.get("bDebugKeysEnabled"),g.name+"::entry")
    idle=g.pure("EqualEqual_Int64Int64",A=g.get(f"Ticket{slot}Phase"),B=0)
    active=g.enum_is(g.get(f["state"]),"NewEnumerator2")
    ready=g.pure("BooleanAND",A=idle,B=active)
    can_deliver,_=g.branch(ready,enabled)
    pending,clear_tray=g.branch(g.get(f"bOrder{slot}PendingPickup"),can_deliver)
    pickup=g.call("DebugPickup"+side)
    g.chain(pending,pickup)
    delivery=g.call("TryDeliverMenuTray",OrderId=g.get(f["order"]),TrayId=slot,
        **{product+"Count":g.get(f"Order{slot}{product}Count") for product,_ in MENU},
        MinSoyMilkFillRatio=.9,bOverflow=False,bHeld=False)
    g.chain(pickup,delivery)
    g.chain(clear_tray,delivery)
    g.submit()


def debug():
    for side in ["Left","Right"]:
        debug_delivery(side)
        f=fields(side)
        g=clear("DebugPickup"+side)
        prev,_=g.branch(g.get("bDebugKeysEnabled"),g.name+"::entry")
        node=g.call("ConfirmPickup",OrderId=g.get(f"PendingPickupOrder{f['num']}Id"),TrayId=f["num"],bTrayCleared=True)
        g.chain(prev,node);g.submit()
    g=clear("DebugInsufficientLeft")
    prev,_=g.branch(g.get("bDebugKeysEnabled"),g.name+"::entry")
    node=g.call("TryDeliverTrayContents",OrderId=g.get("CurrentOrderId"),TrayId=1,SoyMilkCount=g.pure("Add_Int64Int64",A=g.get("Order1SoyMilkCount"),B=1),PancakeCount=g.get("Order1PancakeCount"),MinSoyMilkFillRatio=.9,bOverflow=False,bHeld=False)
    g.chain(prev,node);g.submit()

if __name__=="__main__":
    prepare()
    for side in ["Left","Right"]: refill(side)
    for side in ["Left","Right"]: replace_ticket(side)
    resolve_displays()
    create_widgets();refresh()
    for side in ["Left","Right"]:deliver_contents(side)
    for side in ["Left","Right"]:pickup(side)
    dispatch()
    for side in ["Left","Right"]:legacy(side)
    debug()
    import author_ticket_effects
    author_ticket_effects.build()
    import author_order_patience
    author_order_patience.build()
    compile_bp()
    snap=request({"blueprint":BP,"action":"inspect"})
    (ROOT/"tickets-after-manager.json").write_text(json.dumps(snap,ensure_ascii=False,indent=2),encoding="utf-8")
