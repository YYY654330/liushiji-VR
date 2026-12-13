"""Run in the UE editor with AAA open to install the serving-tray bindings and samples."""
import unreal


ORDERS = "/Game/Liushiji/Orders"
XR = "/Game/XRFramework/Blueprints"
FOOD = "/Game/Liushiji/Blueprints"
editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
actor_editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
subobjects = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
data = unreal.SubobjectDataBlueprintFunctionLibrary
asset_library = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()


def sample_pancake():
    name = "BP_GrabbablePancake"

    material = unreal.load_asset(f"{FOOD}/M_PancakeSample") if asset_library.does_asset_exist(f"{FOOD}/M_PancakeSample") else None
    if material is None:
        material = asset_tools.create_asset("M_PancakeSample", FOOD, unreal.Material, unreal.MaterialFactoryNew())
        constant = unreal.MaterialEditingLibrary.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -300, 0)
        constant.set_editor_property("constant", unreal.LinearColor(0.58, 0.23, 0.056, 1))
        unreal.MaterialEditingLibrary.connect_material_property(constant, "", unreal.MaterialProperty.MP_BASE_COLOR)
        unreal.MaterialEditingLibrary.recompile_material(material)
        assert asset_library.save_loaded_asset(material, False)

    if asset_library.does_asset_exist(f"{FOOD}/{name}"):
        bp = unreal.load_asset(f"{FOOD}/{name}")
    else:
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", unreal.Actor)
        bp = asset_tools.create_asset(name, FOOD, unreal.Blueprint, factory)
    root_handle = subobjects.k2_gather_subobject_data_for_blueprint(bp)[0]

    def add(label, component_class, parent):
        for handle in subobjects.k2_gather_subobject_data_for_blueprint(bp):
            obj = data.get_object_for_blueprint(data.get_data(handle), bp)
            if obj and obj.get_name() in (label, label + "_GEN_VARIABLE"):
                return handle, obj
        handle, reason = subobjects.add_new_subobject(unreal.AddNewSubobjectParams(
            parent_handle=parent, new_class=component_class, blueprint_context=bp))
        if str(reason):
            raise RuntimeError(str(reason))
        subobjects.rename_subobject(handle, unreal.Text(label))
        obj = data.get_object_for_blueprint(data.get_data(handle), bp)
        return handle, obj

    body_handle, body = add("PancakeBody", unreal.BoxComponent, root_handle)
    if not data.is_root_component(data.get_data(body_handle)) and not subobjects.make_new_scene_root(root_handle, body_handle, bp):
        raise RuntimeError("Could not make PancakeBody the physics root")
    # Keep the physics shape unscaled. The thin visual cylinder is a separate mesh.
    body.set_box_extent(unreal.Vector(6.5, 6.5, .9), False)
    body.set_collision_profile_name("PhysicsActor")
    body.set_editor_property("generate_overlap_events", True)
    body.set_use_ccd(True)
    body.set_simulate_physics(True)
    _, mesh = add("Pancake", unreal.StaticMeshComponent, body_handle)
    mesh.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cylinder"))
    mesh.set_material(0, material)
    mesh.set_editor_property("relative_scale3d", unreal.Vector(.13, .13, .018))
    mesh.set_collision_profile_name("NoCollision")
    mesh.set_simulate_physics(False)
    grab_class = unreal.load_asset(f"{XR}/BP_GrabComponent").generated_class()
    placeable_class = unreal.load_asset(f"{FOOD}/BP_TrayPlaceable").generated_class()
    add("GrabComponent", grab_class, body_handle)
    _, placeable = add("TrayPlaceable", placeable_class, body_handle)
    placeable.set_editor_property("FoodType", unreal.Name("Food.Pancake"))
    placeable.set_editor_property("PlacementOffset", unreal.Vector(0, 0, .9))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    assert asset_library.save_loaded_asset(bp, False)
    return bp


def install():
    world = editor.get_editor_world()
    if world.get_path_name() != "/Game/Wu/AAA.AAA" or editor.get_game_world():
        raise RuntimeError("Open AAA and stop play before binding its serving trays")

    manager_blueprint = unreal.load_asset(f"{ORDERS}/BP_OrderManager")
    for field in ("ServingTray1", "ServingTray2", "bUsePhysicalServingTrays"):
        unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(manager_blueprint, field, True)
    unreal.BlueprintEditorLibrary.compile_blueprint(manager_blueprint)

    actors = {a.get_actor_label(): a for a in actor_editor.get_all_level_actors()}
    manager = actors["BP_OrderManager"]
    # The positive-X tray is beside the counter sign for order 1 in AAA.
    trays = [actors["BP_ServingTray2"], actors["BP_ServingTray"]]
    manager.modify()
    for number, tray in enumerate(trays, 1):
        manager.set_editor_property(f"ServingTray{number}", tray)
        for slot in tray.get_components_by_tag(unreal.SceneComponent, "ServingSlot"):
            tags = list(slot.get_editor_property("component_tags"))
            if unreal.Name("Food.Pancake") not in tags:
                slot.modify()
                slot.set_editor_property("component_tags", tags + [unreal.Name("Food.Pancake")])
    manager.set_editor_property("bUsePhysicalServingTrays", True)

    pancake = sample_pancake()
    cup = unreal.load_asset(f"{XR}/BP_GrabbableCup")

    def place(label, blueprint, position, scale=None):
        actor = actors.get(label)
        if actor is None:
            actor = actor_editor.spawn_actor_from_class(blueprint.generated_class(), unreal.Vector(*position))
            if not actor:
                raise RuntimeError(f"Could not place {label}")
            actor.set_actor_label(label)
        actor.modify()
        actor.set_actor_location(unreal.Vector(*position), False, True)
        if scale is not None:
            actor.set_actor_scale3d(scale)

    place("BP_GrabbableCup_2", cup, (124, 194, 111), actors["BP_GrabbableCup"].get_actor_scale3d())
    place("PancakeSample_1", pancake, (-111, 193, 108), unreal.Vector(1, 1, 1))
    place("PancakeSample_2", pancake, (-131, 193, 108), unreal.Vector(1, 1, 1))
    result = {"manager": manager.get_name(), "trays": [a.get_name() for a in trays]}
    return result


result = install()
