"""Small client for the Blueprint graph extension shipped in UnrealMCP."""
from dataclasses import dataclass
import json
import socket

BP = "/Game/Liushiji/Orders/BP_OrderManager"
HUD = "/Game/Liushiji/Orders/WBP_TwoQueueOrders"
HUD_CLASS = HUD + ".WBP_TwoQueueOrders_C"
MATH = "/Script/Engine.KismetMathLibrary"
STR = "/Script/Engine.KismetStringLibrary"
TEXT = "/Script/Engine.KismetTextLibrary"
SYS = "/Script/Engine.KismetSystemLibrary"

def request(parameters):
    with socket.create_connection(("127.0.0.1", 55557), timeout=10) as connection:
        connection.settimeout(90)
        connection.sendall(json.dumps({"type":"blueprint_graph","params":parameters}).encode("utf-8"))
        payload = b""
        while True:
            block = connection.recv(65536)
            if not block:
                raise RuntimeError("Editor closed the connection before completing the response")
            payload += block
            try:
                response = json.loads(payload)
                break
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
    if response.get("status") != "success":
        raise RuntimeError(response)
    return response["result"]

def edit(operations, label):
    return request({"blueprint":BP,"action":"edit","operations":operations})

@dataclass
class Ref:
    node: str
    pin: str

class Graph:
    def __init__(self, name):
        self.name, self.ops, self.counter = name, [], 0

    def add(self, typ, **kwargs):
        self.counter += 1
        alias = f"{self.name}_{self.counter}"
        self.ops.append({"op":"add","graph":self.name,"id":alias,"type":typ,
            "x":((self.counter-1)%6)*340,"y":((self.counter-1)//6)*260,**kwargs})
        return alias

    def put(self, node, pin, value):
        if isinstance(value, Ref):
            self.ops.append({"op":"link","node":value.node,"pin":value.pin,"to_node":node,"to_pin":pin})
        else:
            if isinstance(value, bool): value = str(value).lower()
            self.ops.append({"op":"pin","node":node,"pin":pin,"value":str(value)})

    def chain(self, source, dest):
        if isinstance(source, str): source = Ref(source,"then")
        self.put(dest,"execute",source)

    def arg(self, name): return Ref(self.name+"::entry",name)
    def get(self, variable): return Ref(self.add("get",variable=variable),variable)

    def set(self, variable, value, owner=None):
        fields={"owner_class":owner} if owner else {}
        node=self.add("set",variable=variable,**fields)
        self.put(node,variable,value)
        return node

    def call(self, function, owner="self", **args):
        node=self.add("call",function=function,**{"class":owner})
        for pin,value in args.items(): self.put(node,pin,value)
        return node

    def pure(self, function, owner=MATH, **args):
        return Ref(self.call(function,owner,**args),"ReturnValue")

    def enum_is(self, value, state):
        node=self.add("enum_equal")
        self.put(node,"A",value); self.put(node,"B",state)
        return Ref(node,"ReturnValue")

    def branch(self, condition, source):
        node=self.add("branch")
        self.put(node,"Condition",condition); self.chain(source,node)
        return Ref(node,"then"),Ref(node,"else")

    def report(self, message, source):
        node=self.call("ReportOrderMessage",Message=message)
        self.chain(source,node)
        return node

    def require(self, condition, source, failure):
        yes,no=self.branch(condition,source)
        self.report(failure,no)
        return yes

    def concat(self, a, b): return self.pure("Concat_StrStr",STR,A=a,B=b)
    def as_string(self, value): return self.pure("Conv_Int64ToString",STR,InInt=value)
    def submit(self): return edit(self.ops,self.name)

def lane_fields(side):
    # Existing Blueprint field names are preserved for compatibility with teammates.
    if side == "Left":
        return dict(state="OrderState",order="CurrentOrderId",tray="AssignedTrayId",paid="bRevenueRecorded",locked="bTrayLocked",num=1)
    return dict(state="RightOrderState",order="RightOrderId",tray="RightTrayId",paid="bRightRevenueRecorded",locked="bRightTrayLocked",num=2)
