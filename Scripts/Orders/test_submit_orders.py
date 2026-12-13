"""Regression checks for submit-triggered tickets and separate pickup receipts."""
import json
from pathlib import Path
from graph_tools import request,BP

steps=[];labels=[]
VALID_ORDERS={(0,1),(0,2),(1,0),(1,1),(2,0)}
def check(label,function=None,args=None,setup=None,expect=None):
    step={}
    for key,value in [("function",function),("args",args),("set",setup),("expect",expect)]:
        if value is not None:step[key]={k:str(v) for k,v in value.items()} if isinstance(value,dict) else value
    labels.append(label);steps.append(step)
def delivery(order=1,tray=1,soy=1,pancake=1,**kwargs):
    data=dict(OrderId=order,TrayId=tray,SoyMilkCount=soy,PancakeCount=pancake,MinSoyMilkFillRatio=.9,bOverflow="False",bHeld="False")
    data.update(kwargs);return data
def pickup(order=1,tray=1,clear="True"):
    return dict(OrderId=order,TrayId=tray,bTrayCleared=clear)

base=dict(OrderState="NewEnumerator2",RightOrderState="NewEnumerator2",CurrentOrderId=1,RightOrderId=2,NextOrderId=3,Revenue=0)
counts=dict(Order1SoyMilkCount=1,Order1PancakeCount=1,Order2SoyMilkCount=2,Order2PancakeCount=0)
check("startup","AcceptOrder",expect=base)
check("initialization is idempotent","AcceptOrder",setup=counts,expect=dict(base,**counts))
check("no pickup before submit","ConfirmPickup",args=pickup(),expect=dict(base,**counts))
for label,kwargs in [
    ("wrong order",dict(OrderId=99)),("wrong tray",dict(TrayId=3)),
    ("few cups",dict(SoyMilkCount=0)),("extra cups",dict(SoyMilkCount=2)),
    ("few pancakes",dict(PancakeCount=0)),("extra pancakes",dict(PancakeCount=2)),
    ("empty tray",dict(SoyMilkCount=0,PancakeCount=0)),
    ("negative count",dict(SoyMilkCount=-1)),("held",dict(bHeld="True")),
    ("low liquid",dict(MinSoyMilkFillRatio=.79)),("over capacity",dict(MinSoyMilkFillRatio=1.01)),
    ("overflow",dict(bOverflow="True")),
]:check(label,"TryDeliverTrayContents",args=delivery(**kwargs),expect=dict(base,**counts))

new1=dict(OrderState="NewEnumerator2",RightOrderState="NewEnumerator2",CurrentOrderId=3,RightOrderId=2,NextOrderId=4,
    Revenue=5,bTrayLocked="True",bRevenueRecorded="False",bOrder1PendingPickup="True",PendingPickupOrder1Id=1,Ticket1Phase=0,
    LeftCompletedOrders=0,Order2SoyMilkCount=2,Order2PancakeCount=0)
check("submit immediately creates new ticket","TryDeliverTrayContents",args=delivery(),expect=new1)
check("old submission cannot charge again","TryDeliverTrayContents",args=delivery(),expect=new1)
check("cannot reroll active ticket","RefillLeftOrder",expect=new1)
check("display refresh cannot reroll","RefreshOrderHUD",expect=new1)
check("wrong current ticket pickup ignored","ConfirmPickup",args=pickup(order=3),expect=new1)
check("uncleared old tray stays locked","ConfirmPickup",args=pickup(clear="False"),expect=new1)
check("release old tray without creating another ticket","ConfirmPickup",args=pickup(),expect=dict(new1,bTrayLocked="False",bOrder1PendingPickup="False",LeftCompletedOrders=1,LastCompletedLeftOrderId=1))
check("duplicate pickup ignored","ConfirmPickup",args=pickup(),expect=dict(new1,bTrayLocked="False",bOrder1PendingPickup="False",LeftCompletedOrders=1))
check("order2 submits independently","DebugDeliverRight",expect=dict(CurrentOrderId=3,RightOrderId=4,NextOrderId=5,Revenue=10,bRightTrayLocked="True",bOrder2PendingPickup="True",PendingPickupOrder2Id=2))
check("debug pickup uses submitted id","DebugPickupRight",expect=dict(CurrentOrderId=3,RightOrderId=4,NextOrderId=5,Revenue=10,bRightTrayLocked="False",bOrder2PendingPickup="False",RightCompletedOrders=1))
check("new order1 submits after old tray clears","DebugDeliverLeft",expect=dict(CurrentOrderId=5,RightOrderId=4,NextOrderId=6,Revenue=15,PendingPickupOrder1Id=3,bOrder1PendingPickup="True"))
check("older pickup cannot clear newer food","ConfirmPickup",args=pickup(order=1),expect=dict(CurrentOrderId=5,Revenue=15,PendingPickupOrder1Id=3,bTrayLocked="True"))
check("duplicate animation completion ignored","FinishTicketSwap1",expect=dict(CurrentOrderId=5,NextOrderId=6,Revenue=15,Ticket1Phase=0))

for n in [1,2]:
    state="OrderState" if n==1 else "RightOrderState"
    order="CurrentOrderId" if n==1 else "RightOrderId"
    paid="bRevenueRecorded" if n==1 else "bRightRevenueRecorded"
    locked="bTrayLocked" if n==1 else "bRightTrayLocked"
    for soy,pancake in sorted(VALID_ORDERS):
        setup={state:"NewEnumerator2",order:100+n,paid:"False",locked:"False","Revenue":0,"NextOrderId":900,
            f"Order{n}SoyMilkCount":soy,f"Order{n}PancakeCount":pancake,f"bOrder{n}PendingPickup":"False",f"Ticket{n}Phase":0}
        args=delivery(order=100+n,tray=n,soy=soy,pancake=pancake)
        if soy==0:args.update(MinSoyMilkFillRatio=0,bOverflow="True")
        check(f"slot{n} menu {soy}+{pancake}","TryDeliverTrayContents",setup=setup,args=args,
            expect={state:"NewEnumerator2",order:900,"NextOrderId":901,"Revenue":5,locked:"True",paid:"False",f"bOrder{n}PendingPickup":"True",f"PendingPickupOrder{n}Id":100+n})
    setup={state:"NewEnumerator2",order:200+n,paid:"False",locked:"False","Revenue":0,"NextOrderId":800,f"Ticket{n}Phase":0,f"bOrder{n}PendingPickup":"False",f"Order{n}SoyMilkCount":3,f"Order{n}PancakeCount":0}
    check(f"legacy soy slot{n}","TryDeliverOrder",setup=setup,args=dict(OrderId=200+n,TrayId=n,ProductId="SoyMilk",ItemCount=3,FillRatio=.9,bOverflow="False",bHeld="False"),expect={order:800,"Revenue":5})
    setup.update({order:200+n,f"Order{n}PancakeCount":2})
    check(f"legacy cannot omit pancakes slot{n}","TryDeliverOrder",setup=setup,args=dict(OrderId=200+n,TrayId=n,ProductId="SoyMilk",ItemCount=3,FillRatio=.9,bOverflow="False",bHeld="False"),expect={order:200+n,"Revenue":0})
    check(f"unknown product slot{n}","TryDeliverOrder",args=dict(OrderId=200+n,TrayId=n,ProductId="Tea",ItemCount=3,FillRatio=.9,bOverflow="False",bHeld="False"),expect={order:200+n,"Revenue":0})
    check(f"reject submit while revealing slot{n}","DebugDeliverLeft" if n==1 else "DebugDeliverRight",setup={f"Ticket{n}Phase":3},expect={order:200+n,"Revenue":0})
    # Simulate the customer clearing food during the outgoing animation.
    check(f"pickup during dissolve slot{n}","ConfirmPickup",setup={state:"NewEnumerator3",locked:"True",paid:"True",order:300+n,"NextOrderId":700,f"bOrder{n}PendingPickup":"True",f"PendingPickupOrder{n}Id":300+n,f"Ticket{n}Phase":1},
        args=pickup(order=300+n,tray=n),expect={state:"NewEnumerator3",locked:"False",f"bOrder{n}PendingPickup":"False",f"Ticket{n}Phase":1})
    check(f"finish after early pickup slot{n}",f"FinishTicketSwap{n}",expect={state:"NewEnumerator2",order:700,"NextOrderId":701,locked:"False",f"Ticket{n}Phase":0})

check("disabled debug keys","DebugDeliverLeft",setup={"bDebugKeysEnabled":"False","Revenue":0},expect={"Revenue":0})
random_start=len(steps)
for side,n in [("Left",1),("Right",2)]:
    state="OrderState" if n==1 else "RightOrderState";other=3-n
    for i in range(100):
        check(f"independent random {n} {i}","Refill"+side+"Order",setup={state:"NewEnumerator4",f"Order{other}SoyMilkCount":0,f"Order{other}PancakeCount":2},expect={state:"NewEnumerator2",f"Order{other}SoyMilkCount":0,f"Order{other}PancakeCount":2})

check("late delivery cannot charge before timer update", "TryDeliverTrayContents", args=delivery(),
    setup=dict(base, **counts, Order1Deadline="0.00001", Ticket1Phase=0,
               bTrayLocked="False", bRevenueRecorded="False", bOrder1PendingPickup="False"),
    expect=dict(CurrentOrderId=3, RightOrderId=2, Revenue=0, bTrayLocked="False",
                bOrder1PendingPickup="False", Order2SoyMilkCount=2, Order2PancakeCount=0))
check("timeout keeps the previous paid order available for pickup", "CheckOrderPatience2",
    setup=base | counts | dict(Order2Deadline="0.00001", Ticket2Phase=0,
               bRightTrayLocked="True", bOrder2PendingPickup="True", PendingPickupOrder2Id=19, Revenue=5),
    expect=dict(CurrentOrderId=1, RightOrderId=3, Revenue=5, bRightTrayLocked="True",
                bOrder2PendingPickup="True", PendingPickupOrder2Id=19))

for slot, side, state, order, locked, completed in [
    (1, "Left", "OrderState", "CurrentOrderId", "bTrayLocked", "LeftCompletedOrders"),
    (2, "Right", "RightOrderState", "RightOrderId", "bRightTrayLocked", "RightCompletedOrders"),
]:
    setup = {
        state: "NewEnumerator2", order: 41, locked: "True", completed: 0,
        "NextOrderId": 42, "Revenue": 5, "bDebugKeysEnabled": "True",
        "bRevenueRecorded" if slot == 1 else "bRightRevenueRecorded": "False",
        f"Order{slot}SoyMilkCount": 1, f"Order{slot}PancakeCount": 1,
        f"Order{slot}Deadline": 0, f"bOrder{slot}PendingPickup": "True",
        f"PendingPickupOrder{slot}Id": 40, f"Ticket{slot}Phase": 3,
    }
    previous = {order: 41, "Revenue": 5, locked: "True", completed: 0, f"PendingPickupOrder{slot}Id": 40}
    debug_key = "DebugDeliver" + side
    check(f"slot{slot} debug submit during reveal does not clear tray", debug_key, setup=setup, expect=previous)
    check(f"slot{slot} real delivery still requires clearance", "TryDeliverTrayContents",
          setup={f"Ticket{slot}Phase": 0}, args=delivery(order=41, tray=slot), expect=previous)
    check(f"slot{slot} next debug submit clears and delivers", debug_key,
          expect={order: 42, "Revenue": 10, locked: "True", completed: 1, f"PendingPickupOrder{slot}Id": 41})
    check(f"slot{slot} third debug submit clears and delivers", debug_key,
          expect={order: 43, "Revenue": 15, locked: "True", completed: 2, f"PendingPickupOrder{slot}Id": 42})

result=request({"blueprint":BP,"action":"test","steps":steps})
failures=[labels[i] for i,s in enumerate(result["steps"]) if not s["passed"]]
stable_groups=[("submit immediately creates new ticket",["old submission cannot charge again","cannot reroll active ticket","display refresh cannot reroll","release old tray without creating another ticket","duplicate pickup ignored"])]
for initial,checks in stable_groups:
    before=result["steps"][labels.index(initial)]["values"]
    for label in checks:
        after=result["steps"][labels.index(label)]["values"]
        for key in ["Order1SoyMilkCount","Order1PancakeCount","CurrentOrderId"]:assert before[key]==after[key],(label,key)
coverage={}
for label,slots in [("startup",[1,2]),("submit immediately creates new ticket",[1]),("order2 submits independently",[2])]:
    values=result["steps"][labels.index(label)]["values"]
    for n in slots:
        pair=tuple(int(values[f"Order{n}{p}Count"]) for p in ["SoyMilk","Pancake"])
        assert pair in VALID_ORDERS,(label,n,pair)
for start,n in [(random_start,1),(random_start+100,2)]:
    samples=result["steps"][start:start+100]
    pairs=[]
    for item in samples:
        pair=tuple(int(item["values"][f"Order{n}{p}Count"]) for p in ["SoyMilk","Pancake"])
        assert pair in VALID_ORDERS,(n,pair)
        pairs.append(pair)
    assert set(pairs)==VALID_ORDERS,(n,set(pairs))
    coverage[f"Order{n}Combinations"]=sorted(set(pairs))
result["labels"]=labels;result["coverage"]=coverage
path=Path(__file__).resolve().parents[2]/"Saved/Tests/Orders/submit-order-test-results.json"
path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"passed":not failures,"cases":len(steps),"failures":failures,"coverage":coverage,"report":str(path)},ensure_ascii=True))
assert not failures,failures
