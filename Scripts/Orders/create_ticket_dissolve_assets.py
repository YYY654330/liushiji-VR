"""Build the ticket burn material and the two world-space effects in Unreal Editor."""
import random
import unreal

assert not unreal.EditorLevelLibrary.get_pie_worlds(False), "Stop Play before authoring effect assets"

ROOT = "/Game/Liushiji/Orders"
assets = unreal.AssetToolsHelpers.get_asset_tools()
materials = unreal.MaterialEditingLibrary


def material(name, blend, instanced=False):
    path = ROOT + "/" + name
    obj = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
    if obj:
        materials.delete_all_material_expressions(obj)
    else:
        obj = assets.create_asset(name, ROOT, unreal.Material, unreal.MaterialFactoryNew())
    obj.set_editor_property("blend_mode", blend)
    obj.set_editor_property("two_sided", True)
    obj.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    if instanced:
        obj.set_editor_property("used_with_instanced_static_meshes", True)
    return obj


def expression(mat, cls, **properties):
    obj = materials.create_material_expression(mat, cls)
    for key, value in properties.items():
        obj.set_editor_property(key, value)
    return obj


def custom(mat, names, code, output):
    inputs = []
    for name in names:
        entry = unreal.CustomInput()
        entry.set_editor_property("input_name", name)
        inputs.append(entry)
    return expression(mat, unreal.MaterialExpressionCustom, inputs=inputs, code=code, output_type=output)


def link(source, output, target, pin):
    assert materials.connect_material_expressions(source, output, target, pin), (source, output, target, pin)


def rgba_output(mat, rgba, opacity_property):
    rgb = expression(mat, unreal.MaterialExpressionComponentMask, r=True, g=True, b=True, a=False)
    alpha = expression(mat, unreal.MaterialExpressionComponentMask, r=False, g=False, b=False, a=True)
    link(rgba, "", rgb, "")
    link(rgba, "", alpha, "")
    assert materials.connect_material_property(rgb, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    assert materials.connect_material_property(alpha, "", opacity_property)


def save_mat(mat):
    materials.layout_material_expressions(mat)
    materials.recompile_material(mat)
    assert unreal.EditorAssetLibrary.save_loaded_asset(mat, False)


paper = material("M_OrderTicketDissolve", unreal.BlendMode.BLEND_MASKED)
tex = expression(paper, unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="SlateUI",
                 texture=unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
uv = expression(paper, unreal.MaterialExpressionTextureCoordinate)
progress = expression(paper, unreal.MaterialExpressionScalarParameter, parameter_name="DissolveProgress", default_value=0.0)
burn = expression(paper, unreal.MaterialExpressionScalarParameter, parameter_name="BurnMode", default_value=0.0)
dissolve = custom(paper, ["UV", "Color", "Alpha", "P", "Burn"], """
float2 cell = floor(UV * float2(68, 106));
float noise = frac(sin(dot(cell, float2(12.9898, 78.233))) * 43758.5453);
float wave = sin(UV.x * 44.0 + P * 12.0) * .037 + sin(UV.x * 78.0) * .023;
float threshold = 1.0 - UV.y + lerp((noise - .5) * .15, wave + (noise - .5) * .05, Burn);
float d = threshold - (saturate(P) * 1.24 - .12);
float active = step(.001, P) * step(P, .999);
float edge = (1.0 - smoothstep(.006, .055, abs(d))) * active;
float charBand = (1.0 - smoothstep(.015, .155, d)) * active;
float3 scorched = lerp(Color, float3(.08, .022, .008), charBand);
float3 fire = scorched + edge * float3(2.8, .62, .045);
float3 payment = Color + edge * float3(.45, .23, .035);
return float4(lerp(payment, fire, Burn), Alpha * step(0.0, d));
""", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
for source, output, name in [(uv, "", "UV"), (tex, "RGB", "Color"), (tex, "A", "Alpha"),
                             (progress, "", "P"), (burn, "", "Burn")]:
    link(source, output, dissolve, name)
rgba_output(paper, dissolve, unreal.MaterialProperty.MP_OPACITY_MASK)
save_mat(paper)

coin_motion = """
float age = max(0.0, T - Start - R * .14);
float a = saturate(age / .75);
float s = frac(sin(R * 437.13 + 1.7) * 1234.56);
return float3((R - .5) * a * 76.0, -(4.0 + s * 22.0) * a,
              (18.0 + s * 33.0) * a - 47.0 * a * a);
"""
coin_color = """
float age = T - Start - R * .14;
float spin = cos(max(0.0, age) * (10.0 + R * 12.0) + R * 18.0);
float2 p = UV * 2.0 - 1.0;
p.x /= .23 + .77 * abs(spin);
float radius = length(p);
float rim = smoothstep(.68, .75, radius) * (1.0 - smoothstep(.9, .95, radius));
float ridge = (1.0 - smoothstep(.38, .47, abs(p.x))) * (1.0 - smoothstep(.38, .47, abs(p.y)));
float hole = (1.0 - smoothstep(.21, .26, abs(p.x))) * (1.0 - smoothstep(.21, .26, abs(p.y)));
float glint = pow(saturate(.57 - p.x * .45 - p.y * .55), 3.0);
float3 gold = lerp(float3(.46, .18, .015), float3(1.65, .91, .19), rim + glint * (1.0 - rim));
gold += ridge * float3(.29, .14, .015);
float alpha = (1.0 - smoothstep(.91, .99, radius)) * (1.0 - hole);
alpha *= step(0.0, age) * (1.0 - smoothstep(.45, .76, age));
return float4(gold, alpha);
"""
fire_motion = """
float a = saturate((T - Start) / 1.05);
float s = frac(sin(R * 293.0) * 782.0);
return float3(sin(a * 10.0 + R * 19.0) * (1.6 + s * 2.0),
              -(1.7 + s * 3.0), a * 46.0);
"""
fire_color = """
float age = T - Start;
float y = 1.0 - UV.y;
float flicker = sin(T * (17.0 + R * 16.0) + R * 48.0);
float curl = sin(y * 10.0 + T * 13.0 + R * 33.0) * y * .23;
float width = .42 * pow(saturate(1.0 - y), .7);
float x = abs(UV.x - .5 + curl);
float shape = (1.0 - smoothstep(width * .36, width + .001, x)) * smoothstep(.0, .18, y);
float flickerTip = 1.0 - smoothstep(.62 + flicker * .21, .98, y);
float envelope = step(0.0, age) * smoothstep(0.0, .12, age) * (1.0 - smoothstep(.76, 1.12, age));
float hot = 1.0 - smoothstep(.10, .46, y + x * .55);
float3 color = lerp(float3(1.7, .15, .015), float3(4.0, 1.9, .23), hot);
return float4(color, saturate(shape * flickerTip * envelope * (.42 + .5 * hot)));
"""


def particle_material(name, motion_code, color_code):
    mat = material(name, unreal.BlendMode.BLEND_TRANSLUCENT, instanced=True)
    time = expression(mat, unreal.MaterialExpressionTime)
    start = expression(mat, unreal.MaterialExpressionScalarParameter, parameter_name="StartTime", default_value=1000000.0)
    seed = expression(mat, unreal.MaterialExpressionPerInstanceRandom)
    uv = expression(mat, unreal.MaterialExpressionTextureCoordinate)
    motion = custom(mat, ["T", "Start", "R"], motion_code, unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    color = custom(mat, ["T", "Start", "R", "UV"], color_code, unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    for node in (motion, color):
        link(time, "", node, "T")
        link(start, "", node, "Start")
        link(seed, "", node, "R")
    link(uv, "", color, "UV")
    assert materials.connect_material_property(motion, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    rgba_output(mat, color, unreal.MaterialProperty.MP_OPACITY)
    save_mat(mat)
    return mat


def particle_actor(name, mat, locations):
    path = ROOT + "/" + name
    bp = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
    if not bp:
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", unreal.Actor)
        bp = assets.create_asset(name, ROOT, unreal.Blueprint, factory)
    subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    helper = unreal.SubobjectDataBlueprintFunctionLibrary
    handles = subsystem.k2_gather_subobject_data_for_blueprint(bp)
    component = None
    for handle in handles:
        obj = helper.get_object_for_blueprint(helper.get_data(handle), bp)
        if obj and obj.get_name() in ["Particles", "Particles_GEN_VARIABLE"]:
            component = obj
            break
    if not component:
        handle, reason = subsystem.add_new_subobject(unreal.AddNewSubobjectParams(
            parent_handle=handles[0], new_class=unreal.InstancedStaticMeshComponent, blueprint_context=bp))
        assert not str(reason), str(reason)
        assert subsystem.rename_subobject(handle, unreal.Text("Particles"))
        component = helper.get_object_for_blueprint(helper.get_data(handle), bp)
    component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    component.set_material(0, mat)
    component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    component.set_editor_property("cast_shadow", False)
    component.set_editor_property("can_ever_affect_navigation", False)
    component.set_bounds_scale(3.0)
    component.clear_instances()
    for location, rotation, scale in locations:
        component.add_instance(unreal.Transform(location=location, rotation=rotation, scale=scale), False)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    assert unreal.EditorAssetLibrary.save_loaded_asset(bp, False)
    return bp.get_path_name()


rng = random.Random(8327)
coin_locations = []
for row in range(8):
    for column in range(6):
        pos = unreal.Vector(-10 + column * 4 + rng.uniform(-.7, .7), rng.uniform(-.7, .7),
                            -18 + row * 5 + rng.uniform(-.8, .8))
        rotation = unreal.Rotator(roll=90, pitch=rng.uniform(-32, 32), yaw=rng.uniform(-22, 22))
        size = rng.uniform(.020, .033)
        coin_locations.append((pos, rotation, unreal.Vector(size, size, 1)))
flame_locations = []
for column in range(12):
    pos = unreal.Vector(-12 + column * 2.18, rng.uniform(-1.5, 0), -18 + rng.uniform(-3.5, 2.0))
    rotation = unreal.Rotator(roll=90, pitch=rng.uniform(-10, 10))
    flame_locations.append((pos, rotation, unreal.Vector(rng.uniform(.065, .11), rng.uniform(.14, .23), 1)))

coins = particle_actor("BP_OrderCoins", particle_material("M_OrderCoins", coin_motion, coin_color), coin_locations)
flames = particle_actor("BP_OrderFlames", particle_material("M_OrderFlames", fire_motion, fire_color), flame_locations)

widget = unreal.load_asset(ROOT + "/WBP_OrderTicket")
tree = unreal.find_object(widget, "WidgetTree")
unreal.find_object(tree, "TicketFooter").set_text(unreal.Text("留意订单剩余时间"))
unreal.BlueprintEditorLibrary.compile_blueprint(widget)
assert unreal.EditorAssetLibrary.save_loaded_asset(widget, False)
result = {"paper": paper.get_path_name(), "coins": coins, "flames": flames,
          "coin_count": len(coin_locations), "flame_count": len(flame_locations)}
