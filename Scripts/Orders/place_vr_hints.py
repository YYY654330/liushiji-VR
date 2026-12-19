"""Place interaction hints beside the real kitchen tools in AAA."""
import unreal as ue

world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name() == "/Game/Wu/AAA.AAA"
editor = ue.get_editor_subsystem(ue.EditorActorSubsystem)
actors = editor.get_all_level_actors()
blueprint = ue.load_asset("/Game/Liushiji/Interaction/BP_VRInteractionHint")
for field in ("TargetAnchor", "TargetGrab", "TargetDock", "ToolTip", "Griddle", "CookSurface",
              "BatterSource", "TargetActor", "TargetDockName", "BatterBowl", "GrabLabel", "UseKey", "UseLabel", "bBell", "bBatterLadle", "bFryTongs"):
    ue.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(blueprint, field, True)
ue.BlueprintEditorLibrary.compile_blueprint(blueprint)
ue.EditorAssetLibrary.save_loaded_asset(blueprint, False)
hint_class = blueprint.generated_class()
assert hint_class


def component(actor, name):
    return next(c for c in actor.get_components_by_class(ue.SceneComponent) if c.get_name() == name)


def one(name):
    return next(a for a in actors if a.get_class().get_name() == "BP_" + name + "_C")


griddle = one("PancakeGriddle")
bowl = one("BatterBowl")
descriptions = {
    "BatterLadle": ("拿起煎饼勺", "Trigger · 扳机", "靠近电饼铛后倒面糊"),
    "PancakeSpatula": ("拿起煎饼铲", "移动铲子 / Trigger 扳机", "摊平面糊，熟后按扳机铲起"),
    "DimSumTongs": ("拿起蒸点夹", "Trigger · 扳机", "按下夹取，松开放入餐盒"),
    "CongeeLadle": ("拿起黑米粥勺", "Trigger · 扳机", "舀粥后，对准碗按扳机倒出"),
    "PreservedEggPorkPorridgeLadle": ("拿起皮蛋瘦肉粥勺", "Trigger · 扳机", "舀粥后，对准碗按扳机倒出"),
    "PrepTray": ("拿起备料盘", "Trigger · 扳机", "靠近原料或熟食按扳机取料"),
    "GrabbableCup": ("拿起豆浆杯", "移动豆浆杯", "将杯口对准豆浆机出液口"),
    "BambooLid": ("拿起蒸笼盖", "Grip · 握把键", "移开蒸笼盖，松开握把放下"),
}
created = []


def hint(label, target, anchor, grab, key, message, grab_label, dock=None):
    name = "VR提示_" + label
    actor = next((a for a in actors if a.get_actor_label() == name), None)
    if actor is None:
        actor = editor.spawn_actor_from_class(hint_class, target.get_actor_location())
        actor.set_actor_label(name)
    actor.modify()
    actor.set_folder_path("VR Interaction Hints")
    actor.set_editor_property("TargetAnchor", anchor)
    actor.set_editor_property("TargetGrab", grab)
    actor.set_editor_property("TargetDock", dock)
    actor.set_editor_property("TargetActor", dock.get_owner() if dock else target)
    actor.set_editor_property("TargetDockName", dock.get_name() if dock else "")
    actor.set_editor_property("ToolTip", anchor)
    actor.set_editor_property("GrabLabel", grab_label)
    actor.set_editor_property("UseKey", key)
    actor.set_editor_property("UseLabel", message)
    created.append(actor)
    return actor


for target in actors:
    kind = target.get_class().get_name().removeprefix("BP_").removesuffix("_C")
    if kind in descriptions:
        grab_label, key, message = descriptions[kind]
        grab = component(target, "GrabComponent")
        parent = target.get_parent_component()
        dock = parent if isinstance(parent, ue.ChildActorComponent) else None
        if kind == "BatterLadle":
            dock = component(griddle, "LadleDock")
        actor = hint(target.get_actor_label(), target, grab if not dock else None,
                     grab if not dock else None, key, message, grab_label, dock=dock)
        if kind == "BatterLadle":
            actor.set_editor_property("bBatterLadle", True)
            actor.set_editor_property("ToolTip", component(target, "StaticMesh"))
            actor.set_editor_property("Griddle", griddle)
            actor.set_editor_property("BatterBowl", bowl)
            actor.set_editor_property("CookSurface", component(griddle, "CookSurface"))
            actor.set_editor_property("BatterSource", component(bowl, "BowlBatter"))
    elif kind == "ServingBell":
        number = target.get_editor_property("TrayNumber")
        actor = hint(target.get_actor_label(), target, component(target, "BellMesh"), None,
                     "Trigger · 扳机", "", f"提交{number}号餐盘订单")
        actor.set_editor_property("bBell", True)

# The oil station spawns a separate tongs actor during play.
oil = one("YoutiaoStation")
fry_hint = hint("油条夹", oil, None, None, "Trigger · 扳机", "按下夹取油条，松开放下",
                "拿起油条夹")
fry_hint.set_editor_property("bFryTongs", True)
fry_hint.set_editor_property("TargetActor", None)

level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert level.save_current_level()
result = {"count": len(created), "hints": [a.get_actor_label() for a in created]}
