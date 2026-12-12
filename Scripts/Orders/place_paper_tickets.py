"""Place the two hanging tickets and connect them to the existing order manager."""
import unreal

editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().startswith("/Game/Wu/L_Liushiji_WalkUp_Greybox."), world.get_path_name()
actors = editor.get_all_level_actors()
manager_bp = unreal.load_asset("/Game/Liushiji/Orders/BP_OrderManager")
for name in ["Ticket1Actor", "Ticket2Actor", "Ticket1Display", "Ticket2Display", "bDebugKeysEnabled"]:
    unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(manager_bp, name, True)
unreal.BlueprintEditorLibrary.compile_blueprint(manager_bp)
actors = editor.get_all_level_actors()
ticket_class = unreal.load_class(None, "/Game/Liushiji/Orders/BP_OrderTicket.BP_OrderTicket_C")
manager_class = unreal.load_class(None, "/Game/Liushiji/Orders/BP_OrderManager.BP_OrderManager_C")
assert ticket_class and manager_class
managers = [a for a in actors if a.get_class() == manager_class]
assert len(managers) <= 1, "Multiple order managers: review before placing"
manager = managers[0] if managers else editor.spawn_actor_from_class(manager_class, unreal.Vector(0,110,0))
manager.set_actor_label("BP_OrderManager")
manager.set_folder_path("Liushiji/Orders")
opening = next(a for a in actors if a.get_actor_label() == "Street_Facade_Service_Opening")
placed=[]
for n, x in [(1,45),(2,-25)]:
    label="OrderTicket_%d" % n
    actor=next((a for a in actors if a.get_actor_label()==label),None)
    actor=actor or editor.spawn_actor_from_class(ticket_class,unreal.Vector(x,225,225),unreal.Rotator(pitch=0,yaw=-90,roll=0))
    actor.set_actor_label(label)
    actor.set_folder_path("Liushiji/Orders")
    actor.set_actor_location_and_rotation(unreal.Vector(x,225,225),unreal.Rotator(pitch=0,yaw=-90,roll=0),False,True)
    actor.attach_to_actor(opening,"",unreal.AttachmentRule.KEEP_WORLD,unreal.AttachmentRule.KEEP_WORLD,unreal.AttachmentRule.KEEP_WORLD,False)
    display=next(c for c in actor.get_components_by_class(unreal.WidgetComponent) if c.get_name()=="TicketDisplay")
    manager.set_editor_property("Ticket%dActor" % n,actor)
    # Resolve these at BeginPlay instead of serializing fragile component references.
    manager.set_editor_property("Ticket%dDisplay" % n,None)
    placed.append({"name":label,"location":str(actor.get_actor_location()),"display":display.get_path_name()})
# This actor is only used for keyboard/mouse testing; VR still uses the XR pawn.
desktop = [a for a in actors if a.get_class().get_path_name() == "/Game/Liushiji/Tests/BP_DesktopGrabTest.BP_DesktopGrabTest_C"]
if len(desktop) == 1:
    desktop[0].set_actor_location_and_rotation(unreal.Vector(10,25,155),unreal.Rotator(pitch=5,yaw=90,roll=0),False,True)
result={"map":world.get_path_name(),"manager":manager.get_path_name(),"tickets":placed}
