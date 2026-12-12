"""Editor-only authoring of the paper dissolve shader and instanced paper particles."""
import random
import unreal

assert not unreal.EditorLevelLibrary.get_pie_worlds(False), "Stop Play before authoring effect assets"

ROOT="/Game/Liushiji/Orders"
assets=unreal.AssetToolsHelpers.get_asset_tools()
lib=unreal.MaterialEditingLibrary

def material(name, blend):
    obj=unreal.load_asset(ROOT+"/"+name)
    if obj:
        lib.delete_all_material_expressions(obj)
    else:
        obj=assets.create_asset(name,ROOT,unreal.Material,unreal.MaterialFactoryNew())
    obj.set_editor_property("blend_mode",blend)
    obj.set_editor_property("two_sided",True)
    obj.set_editor_property("shading_model",unreal.MaterialShadingModel.MSM_UNLIT)
    if name=="M_OrderPaperParticles":obj.set_editor_property("used_with_instanced_static_meshes",True)
    return obj,True

def expression(mat, cls, **properties):
    obj=lib.create_material_expression(mat,cls)
    for key,value in properties.items():obj.set_editor_property(key,value)
    return obj

def custom(mat, names, code, output):
    inputs=[]
    for name in names:
        entry=unreal.CustomInput()
        entry.set_editor_property("input_name",name)
        inputs.append(entry)
    return expression(mat,unreal.MaterialExpressionCustom,inputs=inputs,code=code,output_type=output)

def link(a,out,b,pin):
    assert lib.connect_material_expressions(a,out,b,pin),(str(a),out,str(b),pin)

paper,created=material("M_OrderTicketDissolve",unreal.BlendMode.BLEND_MASKED)
if created:
    tex=expression(paper,unreal.MaterialExpressionTextureSampleParameter2D,
        parameter_name="SlateUI",texture=unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    uv=expression(paper,unreal.MaterialExpressionTextureCoordinate)
    progress=expression(paper,unreal.MaterialExpressionScalarParameter,parameter_name="DissolveProgress",default_value=0.0)
    dissolve=custom(paper,["UV","Color","Alpha","P"],
        "float2 cell=floor(UV*float2(72,112));\n"
        "float noise=frac(sin(dot(cell,float2(12.9898,78.233)))*43758.5453);\n"
        "float threshold=1.0-UV.y+(noise-0.5)*0.17;\n"
        "float cut=saturate(P)*1.2-0.1;\n"
        "float visible=step(cut,threshold);\n"
        "float edge=(1.0-smoothstep(0.0,0.045,abs(threshold-cut)))*step(0.001,P)*step(P,0.999);\n"
        "return float4(Color+edge*float3(0.45,0.25,0.05),Alpha*visible);",
        unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    link(uv,"",dissolve,"UV");link(tex,"RGB",dissolve,"Color");link(tex,"A",dissolve,"Alpha");link(progress,"",dissolve,"P")
    rgb=expression(paper,unreal.MaterialExpressionComponentMask,r=True,g=True,b=True,a=False)
    alpha=expression(paper,unreal.MaterialExpressionComponentMask,r=False,g=False,b=False,a=True)
    link(dissolve,"",rgb,"");link(dissolve,"",alpha,"")
    lib.connect_material_property(rgb,"",unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.connect_material_property(alpha,"",unreal.MaterialProperty.MP_OPACITY_MASK)
    lib.recompile_material(paper)
    unreal.EditorAssetLibrary.save_loaded_asset(paper,False)

dust,created=material("M_OrderPaperParticles",unreal.BlendMode.BLEND_TRANSLUCENT)
if created:
    time=expression(dust,unreal.MaterialExpressionTime)
    start=expression(dust,unreal.MaterialExpressionScalarParameter,parameter_name="StartTime",default_value=1000000.0)
    seed=expression(dust,unreal.MaterialExpressionPerInstanceRandom)
    color=expression(dust,unreal.MaterialExpressionConstant3Vector,constant=unreal.LinearColor(.95,.88,.68,1))
    motion=custom(dust,["T","Start","R"],
        "float age=max(0.0,T-Start-R*0.18);\n"
        "float a=saturate(age/0.72);\n"
        "float s=frac(sin(R*437.13+1.7)*1234.56);\n"
        "return float3((R-.5)*a*34.0,-(4.0+s*14.0)*a,(18.0+s*22.0)*a-8.0*a*a);",
        unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    opacity=custom(dust,["T","Start","R"],
        "float age=T-Start-R*0.18;\n"
        "return step(0.0,age)*pow(saturate(1.0-age/0.72),1.4);",
        unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    for node in [motion,opacity]:
        link(time,"",node,"T");link(start,"",node,"Start");link(seed,"",node,"R")
    lib.connect_material_property(color,"",unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.connect_material_property(motion,"",unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    lib.connect_material_property(opacity,"",unreal.MaterialProperty.MP_OPACITY)
    lib.recompile_material(dust)
    unreal.EditorAssetLibrary.save_loaded_asset(dust,False)

path=ROOT+"/BP_OrderPaperParticles"
bp=unreal.load_asset(path)
if not bp:
    factory=unreal.BlueprintFactory();factory.set_editor_property("parent_class",unreal.Actor)
    bp=assets.create_asset("BP_OrderPaperParticles",ROOT,unreal.Blueprint,factory)
sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
helper=unreal.SubobjectDataBlueprintFunctionLibrary
handles=sub.k2_gather_subobject_data_for_blueprint(bp)
comp=None
for handle in handles:
    obj=helper.get_object_for_blueprint(helper.get_data(handle),bp)
    if obj and obj.get_name() in ["PaperParticles","PaperParticles_GEN_VARIABLE"]:
        comp=obj
        break
if not comp:
    handle,reason=sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0],new_class=unreal.InstancedStaticMeshComponent,blueprint_context=bp))
    assert not str(reason),str(reason)
    assert sub.rename_subobject(handle,unreal.Text("PaperParticles"))
    comp=helper.get_object_for_blueprint(helper.get_data(handle),bp)
comp.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
comp.set_material(0,dust)
comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
comp.set_editor_property("cast_shadow",False)
comp.set_editor_property("can_ever_affect_navigation",False)
comp.clear_instances()
rng=random.Random(8327)
for row in range(16):
    for col in range(10):
        location=unreal.Vector(-11.5+col*2.55+rng.uniform(-.6,.6),rng.uniform(-.4,.4),-20+row*2.66+rng.uniform(-.6,.6))
        rotation=unreal.Rotator(pitch=rng.uniform(-20,20),yaw=rng.uniform(-25,25),roll=rng.uniform(-65,65))
        transform=unreal.Transform(location=location,rotation=rotation,scale=unreal.Vector(.009,.001,.011))
        comp.add_instance(transform,False)
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
unreal.EditorAssetLibrary.save_loaded_asset(bp,False)

# The world tickets use the same template. Keep unused compatibility controls
# outside its render target, including when the editor shows designer content.
widget=unreal.load_asset(ROOT+"/WBP_OrderTicket")
tree=unreal.find_object(widget,"WidgetTree")
for name in ["RightPanel","RightOrderBlock","RevenueBlock","MessageBlock","DebugHint"]:
    obj=unreal.find_object(tree,name)
    if obj:obj.slot.set_position(unreal.Vector2D(-5000,-5000))
unreal.find_object(tree,"TicketFooter").set_text(unreal.Text("正确提交后 · 自动生成下一单"))
unreal.BlueprintEditorLibrary.compile_blueprint(widget)
unreal.EditorAssetLibrary.save_loaded_asset(widget,False)
result={"dissolve_material":paper.get_path_name(),"particle_actor":bp.get_path_name(),"particle_count":160}
