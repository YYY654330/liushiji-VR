"""Create the bell assets and place one beside each of AAA's existing serving trays."""
from math import exp, sin, tau
from pathlib import Path
from tempfile import TemporaryDirectory
import struct
import wave

import unreal


ORDERS = "/Game/Liushiji/Orders"
BELL = f"{ORDERS}/BP_ServingBell"
SOUND = f"{ORDERS}/S_ServingBell"
MESH = "/Game/Art_Assets/Bell/SM_Bell"
LIBRARY = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
SUBOBJECTS = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
DATA = unreal.SubobjectDataBlueprintFunctionLibrary


def write_chime(path):
    """Synthesize a short metallic striker impact and its inharmonic decay."""
    rate = 48000
    partials = (
        (1398, .45, .235), (2217, .24, .176), (3019, .19, .108),
        (4055, .14, .087), (5220, .12, .058), (6718, .08, .039),
    )
    samples = []
    for i in range(round(rate*.82)):
        t = i/rate
        attack = min(1.0, t/.0014)
        tail = min(1.0, max(0.0, (.82-t)/.045))
        ringing = sum(level*exp(-t/decay)*sin(tau*frequency*t)
                      for frequency, level, decay in partials)
        strike = .14*exp(-t/.004)*sin(tau*3384*t)
        samples.append(attack*tail*(ringing+strike))
    gain = .64/max(abs(value) for value in samples)
    with wave.open(str(path), "wb") as target:
        target.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        target.writeframes(struct.pack(f"<{len(samples)}h",
                                        *(round(value*gain*32767) for value in samples)))


def load_sound():
    if LIBRARY.does_asset_exist(SOUND):
        return unreal.load_asset(SOUND)
    with TemporaryDirectory(prefix="liushiji-bell-") as folder:
        wav = Path(folder)/"S_ServingBell.wav"
        write_chime(wav)
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", str(wav))
        task.set_editor_property("destination_path", ORDERS)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", True)
        TOOLS.import_asset_tasks([task])
    sound = unreal.load_asset(SOUND)
    assert isinstance(sound, unreal.SoundWave), "Bell sound did not import"
    return sound


def prepare_assets():
    sound = load_sound()
    if LIBRARY.does_asset_exist(BELL):
        bp = unreal.load_asset(BELL)
    else:
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", unreal.Actor)
        bp = TOOLS.create_asset("BP_ServingBell", ORDERS, unreal.Blueprint, factory)
    assert bp

    def component(name, component_class, parent):
        for handle in SUBOBJECTS.k2_gather_subobject_data_for_blueprint(bp):
            current = DATA.get_object_for_blueprint(DATA.get_data(handle), bp)
            if current and current.get_name() in (name, name+"_GEN_VARIABLE"):
                return handle, current
        handle, reason = SUBOBJECTS.add_new_subobject(unreal.AddNewSubobjectParams(
            parent_handle=parent, new_class=component_class, blueprint_context=bp))
        assert not str(reason), str(reason)
        SUBOBJECTS.rename_subobject(handle, unreal.Text(name))
        return handle, DATA.get_object_for_blueprint(DATA.get_data(handle), bp)

    root = SUBOBJECTS.k2_gather_subobject_data_for_blueprint(bp)[0]
    mesh_handle, mesh = component("BellMesh", unreal.StaticMeshComponent, root)
    if not DATA.is_root_component(DATA.get_data(mesh_handle)):
        assert SUBOBJECTS.make_new_scene_root(root, mesh_handle, bp)
    assert mesh.set_static_mesh(unreal.load_asset(MESH)) or mesh.get_editor_property("static_mesh")
    mesh.set_collision_profile_name("NoCollision")
    mesh.set_editor_property("generate_overlap_events", False)
    _, target = component("DesktopTarget", unreal.BoxComponent, mesh_handle)
    target.set_box_extent(unreal.Vector(6.5, 6.5, 5), False)
    target.set_editor_property("relative_location", unreal.Vector(0, 0, 4))
    target.set_editor_property("generate_overlap_events", False)
    target.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY)
    target.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_DYNAMIC)
    target.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
    target.set_collision_response_to_channel(unreal.CollisionChannel.ECC_VISIBILITY,
                                             unreal.CollisionResponseType.ECR_BLOCK)
    _, audio = component("BellAudio", unreal.AudioComponent, mesh_handle)
    audio.set_editor_property("sound", sound)
    audio.set_editor_property("auto_activate", False)
    audio.set_editor_property("allow_spatialization", True)
    audio.set_editor_property("override_attenuation", True)
    attenuation = audio.get_editor_property("attenuation_overrides")
    attenuation.set_editor_property("attenuation_shape_extents", unreal.Vector(45, 0, 0))
    attenuation.set_editor_property("falloff_distance", 350.0)
    audio.set_editor_property("attenuation_overrides", attenuation)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    return bp


def place_bells():
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world = editor.get_editor_world()
    assert world.get_path_name() == "/Game/Wu/AAA.AAA" and not editor.get_game_world()
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    current = actors.get_all_level_actors()
    manager, = [a for a in current if a.get_class().get_name() == "BP_OrderManager_C"]
    assert manager.get_editor_property("bUsePhysicalServingTrays")
    bp = unreal.load_asset(BELL)
    for name in ("TrayNumber", "OrderManager"):
        unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(bp, name, True)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    assert LIBRARY.save_loaded_asset(bp, False)

    bounds = unreal.load_asset(MESH).get_bounding_box()
    positions = []
    for number, toward_center in ((1, -31), (2, 31)):
        tray = manager.get_editor_property(f"ServingTray{number}")
        assert tray
        base = tray.get_actor_location()
        spot = base + unreal.Vector(toward_center, -20, 0)
        trace = unreal.SystemLibrary.line_trace_single(world, spot+unreal.Vector(0, 0, 38),
            spot-unreal.Vector(0, 0, 25), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [],
            unreal.DrawDebugTrace.NONE, True)
        hit = trace.to_tuple() if trace else None
        assert hit and hit[9] and hit[9].get_actor_label() == "Kitchen_Pass_Countertop", (number, str(trace))
        spot.z = hit[5].z - bounds.min.z + .08
        label = f"ServingBell_{number}"
        bell = next((a for a in current if a.get_actor_label() == label), None)
        if bell is None:
            bell = actors.spawn_actor_from_class(bp.generated_class(), spot)
        else:
            assert bell.get_class() == bp.generated_class()
            bell.set_actor_location(spot, False, True)
        bell.set_actor_label(label)
        bell.set_editor_property("TrayNumber", number)
        bell.set_editor_property("OrderManager", manager)
        positions.append((label, tray.get_actor_label(), str(spot)))
    assert unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, False)
    return positions
