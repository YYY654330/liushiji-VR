"""Blueprint transitions for coins, burning orders and new-ticket reveal."""
from graph_tools import Graph, Ref, request, BP, MATH, SYS

ACTOR="/Script/Engine.Actor"
SCENE="/Script/Engine.SceneComponent"
MID="/Script/Engine.MaterialInstanceDynamic"
WIDGET="/Script/UMG.WidgetComponent"
GAMEPLAY="/Script/Engine.GameplayStatics"
COINS="/Game/Liushiji/Orders/BP_OrderCoins"
FLAMES="/Game/Liushiji/Orders/BP_OrderFlames"

def graph(name, blueprint=BP):
    request({"blueprint":blueprint,"action":"edit","operations":[{"op":"clear_function","name":name}]})
    return Graph(name)

def submit(g, blueprint=BP):
    request({"blueprint":blueprint,"action":"edit","operations":g.ops})
    print("Authored "+g.name,flush=True)

def now(g):return g.pure("GetGameTimeInSeconds",SYS)

def setter(g, variable, value, source):
    node=g.set(variable,value);g.chain(source,node);return node

def progress(g,n,value,source,burning=0):
    # WidgetComponent may replace its MID while rebuilding its Slate window.
    # Resolve the live MID on every animation update rather than retaining a stale one.
    live=g.call("GetMaterialInstance",WIDGET);g.put(live,"self",g.get(f"Ticket{n}Display"))
    current=setter(g,f"Ticket{n}Material",Ref(live,"ReturnValue"),source)
    node=g.call("SetScalarParameterValue",MID,ParameterName="DissolveProgress",Value=value)
    g.put(node,"self",g.get(f"Ticket{n}Material"));g.chain(current,node)
    burn_mode=g.call("SetScalarParameterValue",MID,ParameterName="BurnMode",Value=burning)
    g.put(burn_mode,"self",g.get(f"Ticket{n}Material"));g.chain(node,burn_mode)
    return burn_mode

def visibility(g,n,value,source):
    node=g.call("SetVisibility",SCENE,bNewVisibility=value,bPropagateToChildren=False)
    g.put(node,"self",g.get(f"Ticket{n}Backing"));g.chain(source,node);return node

def display_visibility(g,n,value,source):
    node=g.call("SetVisibility",SCENE,bNewVisibility=value,bPropagateToChildren=False)
    g.put(node,"self",g.get(f"Ticket{n}Display"));g.chain(source,node);return node

def begin(n):
    g=graph(f"StartTicketSwap{n}")
    prev,_=g.branch(g.pure("EqualEqual_Int64Int64",A=g.get(f"Ticket{n}Phase"),B=0),g.name+"::entry")
    prev=setter(g,f"Ticket{n}Phase",1,prev)
    prev=setter(g,f"Ticket{n}PhaseStartTime",now(g),prev)
    animated=g.pure("BooleanAND",A=g.get("bTicketAnimationsEnabled"),B=g.pure("IsValid",SYS,Object=g.get(f"Ticket{n}Display")))
    yes,no=g.branch(animated,prev)
    prev=visibility(g,n,False,yes)
    prev=progress(g,n,0,prev)
    spawn=g.call(f"SpawnTicketParticles{n}");g.chain(prev,spawn)
    timer=g.call("K2_SetTimer",SYS,FunctionName=f"TickTicketSwap{n}",Time=.016667,bLooping=True,bMaxOncePerFrame=True)
    g.chain(spawn,timer)
    immediate=g.call(f"FinishTicketSwap{n}");g.chain(no,immediate)
    submit(g)

def finish(n):
    g=graph(f"FinishTicketSwap{n}")
    state="OrderState" if n==1 else "RightOrderState"
    phase=g.get(f"Ticket{n}Phase")
    active=g.pure("BooleanOR",A=g.pure("EqualEqual_Int64Int64",A=phase,B=1),B=g.pure("EqualEqual_Int64Int64",A=phase,B=2))
    yes,_=g.branch(g.pure("BooleanAND",A=active,B=g.enum_is(g.get(state),"NewEnumerator3")),g.name+"::entry")
    stop=g.call(f"StopTicketParticles{n}");g.chain(yes,stop)
    prev=setter(g,f"Ticket{n}Phase",3,stop)
    prev=setter(g,f"Ticket{n}PhaseStartTime",now(g),prev)
    prev=setter(g,state,"NewEnumerator4",prev)
    refill=g.call("RefillLeftOrder" if n==1 else "RefillRightOrder");g.chain(prev,refill)
    animated=g.pure("BooleanAND",A=g.get("bTicketAnimationsEnabled"),B=g.pure("IsValid",SYS,Object=g.get(f"Ticket{n}Display")))
    yes,no=g.branch(animated,refill)
    hidden=progress(g,n,1,yes)
    display_visibility(g,n,True,hidden)
    end=g.call(f"EndTicketAnimation{n}");g.chain(no,end)
    submit(g)

def end(n):
    g=graph(f"EndTicketAnimation{n}")
    yes,no=g.branch(g.pure("IsValid",SYS,Object=g.get(f"Ticket{n}Material")),g.name+"::entry")
    reset=progress(g,n,0,yes)
    yes2,no2=g.branch(g.pure("IsValid",SYS,Object=g.get(f"Ticket{n}Backing")),reset)
    g.chain(no,yes2.node)
    show=visibility(g,n,True,yes2)
    idle=setter(g,f"Ticket{n}Phase",0,show);g.chain(no2,idle)
    arm=g.call(f"ArmOrderPatience{n}");g.chain(idle,arm)
    clear=g.call("K2_ClearTimer",SYS,FunctionName=f"TickTicketSwap{n}");g.chain(arm,clear)
    refresh=g.call("RefreshOrderHUD");g.chain(clear,refresh)
    submit(g)

def tick(n):
    g=graph(f"TickTicketSwap{n}")
    phase=g.get(f"Ticket{n}Phase")
    out,other=g.branch(g.pure("EqualEqual_Int64Int64",A=phase,B=1),g.name+"::entry")
    gap,other=g.branch(g.pure("EqualEqual_Int64Int64",A=phase,B=2),other)
    appearing,_=g.branch(g.pure("EqualEqual_Int64Int64",A=phase,B=3),other)
    elapsed=g.pure("Subtract_DoubleDouble",A=now(g),B=g.get(f"Ticket{n}PhaseStartTime"))
    timed_out=g.get(f"bTicket{n}TimedOut")
    out_time=g.pure("FMax",A=g.pure("SelectFloat",A=1.05,B=g.get("TicketDissolveDuration"),bPickA=timed_out),B=.01)
    fade=g.pure("FClamp",Value=g.pure("Divide_DoubleDouble",A=elapsed,B=out_time),Min=0,Max=1)
    burn=g.pure("SelectFloat",A=1,B=0,bPickA=timed_out)
    prev=progress(g,n,fade,out,burning=burn)
    done,_=g.branch(g.pure("GreaterEqual_DoubleDouble",A=elapsed,B=out_time),prev)
    clear_widget=g.call("SetWidget",WIDGET);g.put(clear_widget,"self",g.get(f"Ticket{n}Display"));g.chain(done,clear_widget)
    hidden=display_visibility(g,n,False,clear_widget)
    prev=setter(g,f"Ticket{n}Widget","None",hidden)
    prev=setter(g,f"Ticket{n}Phase",2,prev)
    setter(g,f"Ticket{n}PhaseStartTime",now(g),prev)
    ready,_=g.branch(g.pure("GreaterEqual_DoubleDouble",A=elapsed,B=g.get("TicketGapDuration")),gap)
    replace=g.call(f"FinishTicketSwap{n}");g.chain(ready,replace)
    in_time=g.pure("FMax",A=g.get("TicketRevealDuration"),B=.01)
    reveal=g.pure("Subtract_DoubleDouble",A=1,B=g.pure("FClamp",Value=g.pure("Divide_DoubleDouble",A=elapsed,B=in_time),Min=0,Max=1))
    prev=progress(g,n,reveal,appearing)
    done,_=g.branch(g.pure("GreaterEqual_DoubleDouble",A=elapsed,B=in_time),prev)
    clear=g.call(f"EndTicketAnimation{n}");g.chain(done,clear)
    submit(g)

def particles(n):
    g=graph(f"SpawnTicketParticles{n}")
    actor=g.get(f"Ticket{n}Actor")
    yes,_=g.branch(g.pure("IsValid",SYS,Object=actor),g.name+"::entry")
    position=g.call("K2_GetActorLocation",ACTOR);g.put(position,"self",actor)
    location=Ref(position,"ReturnValue")
    location=g.pure("Add_VectorVector",A=location,B="(X=0,Y=-1,Z=-22)")
    transform=g.pure("MakeTransform",Location=location,Rotation="(Pitch=0,Yaw=0,Roll=0)",Scale="(X=1,Y=1,Z=1)")
    fire,coins=g.branch(g.get(f"bTicket{n}TimedOut"),yes)
    for source,asset in [(fire,FLAMES),(coins,COINS)]:
        spawn=g.call("BeginDeferredActorSpawnFromClass",GAMEPLAY,SpawnTransform=transform,CollisionHandlingOverride="AlwaysSpawn")
        g.ops.append({"op":"pin_object","node":spawn,"pin":"ActorClass","value":asset+"."+asset.rsplit("/",1)[-1]+"_C"})
        g.chain(source,spawn)
        complete=g.call("FinishSpawningActor",GAMEPLAY,Actor=Ref(spawn,"ReturnValue"),SpawnTransform=transform)
        g.chain(spawn,complete)
        setter(g,f"Ticket{n}ParticleActor",Ref(complete,"ReturnValue"),complete)
    submit(g)
    g=graph(f"StopTicketParticles{n}")
    yes,_=g.branch(g.pure("IsValid",SYS,Object=g.get(f"Ticket{n}ParticleActor")),g.name+"::entry")
    destroy=g.call("K2_DestroyActor",ACTOR);g.put(destroy,"self",g.get(f"Ticket{n}ParticleActor"));g.chain(yes,destroy)
    setter(g,f"Ticket{n}ParticleActor","None",destroy)
    submit(g)

def particle_blueprint(asset):
    g=graph("EventGraph",asset)
    begin=g.add("event",event="ReceiveBeginPlay")
    material=g.call("SetScalarParameterValueOnMaterials","/Script/Engine.MeshComponent",ParameterName="StartTime",ParameterValue=now(g))
    g.put(material,"self",g.get("Particles"));g.chain(begin,material)
    life=g.call("SetLifeSpan",ACTOR,InLifespan=1.5);g.chain(material,life)
    submit(g,asset)
    result=request({"blueprint":asset,"action":"compile"});assert result["success"],result
    result=request({"blueprint":asset,"action":"save"});assert result["saved"],result

def build():
    for asset in [COINS,FLAMES]:particle_blueprint(asset)
    for n in [1,2]:
        particles(n);begin(n);finish(n);end(n);tick(n)
