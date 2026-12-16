"""为 Wu/super_people 的 7 个角色创建空壳 AnimBlueprint（已绑定目标骨架与预览网格）。

在编辑器 Output Log 运行（不连 55557，不会死锁）：
    py "E:/Unreal/liushiji-VR/Scripts/Anims/author_customer_abp.py"

动画图节点需要在编辑器里手动添加（State Machine + Sequence Player）。
"""
import unreal

ROOT = "/Game/Wu/super_people"
CHARS = ["Ch07", "Ch31", "Ch42", "Ch50", "Pete", "Remy", "Suzie"]

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
library = unreal.EditorAssetLibrary


def create(character):
    folder = "%s/%s" % (ROOT, character)
    asset_name = "ABP_%s" % character
    path = "%s/%s" % (folder, asset_name)
    if library.does_asset_exist(path):
        unreal.log("[ABP] already exists: %s" % path)
        return path
    skeleton = library.load_asset("%s/SK_%s_Skeleton" % (folder, character))
    mesh = library.load_asset("%s/SK_%s" % (folder, character))
    if not skeleton or not mesh:
        unreal.log_error("[ABP] missing skeleton or mesh for %s" % character)
        return None
    factory = unreal.AnimBlueprintFactory()
    factory.set_editor_property("target_skeleton", skeleton)
    factory.set_editor_property("preview_skeletal_mesh", mesh)
    factory.set_editor_property("parent_class", unreal.AnimInstance)
    blueprint = asset_tools.create_asset(asset_name, folder, unreal.AnimBlueprint, factory)
    if not blueprint:
        unreal.log_error("[ABP] create failed: %s" % path)
        return None
    library.save_loaded_asset(blueprint)
    unreal.log("[ABP] created: %s" % path)
    return path


def report_animations():
    for character in CHARS:
        folder = "%s/%s/Animations" % (ROOT, character)
        assets = library.list_assets(folder, recursive=False)
        names = sorted(a.split(".")[-1] for a in assets)
        unreal.log("[ANIM] %s: %s" % (character, ", ".join(names)))


for name in CHARS:
    create(name)
report_animations()
