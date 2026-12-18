"""把 7 个角色每个动画的根骨骼朝向导出到 Saved/anim_root_report.txt（只读，不修改资产）。

在编辑器 Output Log 运行：
    py "E:/Unreal/liushiji-VR/Scripts/Anims/report_anim_root.py"
"""
import unreal

CHARS = ["Ch07", "Ch31", "Ch42", "Ch50", "Pete", "Remy", "Suzie"]
ANIMS = ["Idle", "Walking", "Anger", "Salute", "Dancing"]
OUT = "E:/Unreal/liushiji-VR/Saved/anim_root_report.txt"
EXT = getattr(unreal, "AnimPoseExtensions", None)
SPACE = unreal.AnimPoseSpaces.WORLD if EXT else None
LOCAL = unreal.AnimPoseSpaces.LOCAL if EXT else None


def to_rotator(value):
    if hasattr(value, "pitch"):
        return value
    for library in ("MathLibrary", "KismetMathLibrary"):
        lib = getattr(unreal, library, None)
        for name in ("quat_rotator", "Quat_Rotator"):
            fn = getattr(lib, name, None) if lib else None
            if fn:
                try:
                    return fn(value)
                except Exception:
                    pass
    # manual fallback (same as FQuat::Rotator)
    import math
    x, y, z, w = value.x, value.y, value.z, value.w
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, 2.0 * (w * y - z * x)))))
    yaw = math.degrees(math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z)))
    roll = math.degrees(math.atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y)))
    return unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw)


def fmt(r):
    r = to_rotator(r)
    return "pitch=%.1f yaw=%.1f roll=%.1f" % (r.pitch, r.yaw, r.roll)


def evaluate(anim, time):
    options = unreal.AnimPoseEvaluationOptions()
    try:
        options.set_editor_property("evaluation_type", unreal.AnimDataEvalType.RAW)
    except Exception:
        pass
    try:
        return EXT.get_anim_pose_at_time(anim, time, options)
    except Exception as first:
        try:
            pose = unreal.AnimPose()
            EXT.get_anim_pose_at_time(anim, time, options, pose)
            return pose
        except Exception as second:
            raise RuntimeError("get_anim_pose_at_time failed: %s / %s" % (first, second))


lines = []
for character in CHARS:
    for anim_name in ANIMS:
        path = "/Game/Wu/super_people/%s/Animations/A_%s_%s" % (character, character, anim_name)
        if not unreal.EditorAssetLibrary.does_asset_exist(path):
            continue
        try:
            anim = unreal.load_asset(path)
            pose = evaluate(anim, 0.0)
            names = []
            try:
                names = [str(n) for n in pose.get_bone_names()]
            except Exception:
                names = [str(n) for n in EXT.get_bone_names(pose)]
            root = next((n for n in names if n.lower() == "root"), names[0] if names else "root")
            def get(bone, space):
                try:
                    return pose.get_bone_pose(bone, space)
                except Exception:
                    return EXT.get_bone_pose(pose, bone, space)
            world = get(root, SPACE)
            local = get(root, LOCAL)
            lines.append("%s|%s|root=%s|bones=%d|world: %s|local: %s" % (
                character, anim_name, root, len(names), fmt(world.rotation), fmt(local.rotation)))
        except Exception as exc:
            lines.append("%s|%s|ERROR %s" % (character, anim_name, str(exc)[:200]))

# ---- compute suggested Mesh relative rotation per anim using UE math ----
def quat_of(rotator):
    try:
        return rotator.quaternion()
    except Exception:
        return unreal.MathLibrary.conv_rotator_to_quaternion(rotator)


def to_rot(q):
    try:
        return q.rotator()
    except Exception:
        return unreal.MathLibrary.quat_rotator(q)


def inverse(q):
    try:
        return q.inverse()
    except Exception:
        return unreal.Quat(-q.x, -q.y, -q.z, q.w)


try:
    mesh_mats = {}
    for line in lines:
        if "ERROR" in line or "world:" not in line:
            continue
        parts = line.split("|")
        character, anim_name = parts[0], parts[1]
        world = parts[4].split(":", 1)[1].strip()
        values = {}
        for kv in world.split():
            key, value = kv.split("=")
            values[key] = float(value)
        mesh_mats.setdefault(character, {})[anim_name] = unreal.Rotator(
            roll=values["roll"], pitch=values["pitch"], yaw=values["yaw"])
    for character, anims in mesh_mats.items():
        if "Walking" not in anims:
            continue
        base = quat_of(unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0)) * quat_of(anims["Walking"])
        for anim_name, rotator in anims.items():
            target = base * inverse(quat_of(rotator))
            r = to_rot(target)
            lines.append("SUGGEST|%s|%s|roll=%.1f|pitch=%.1f|yaw=%.1f" % (
                character, anim_name, r.roll, r.pitch, r.yaw))
except Exception as exc:
    lines.append("SUGGEST ERROR %s" % str(exc)[:200])

with open(OUT, "w", encoding="utf-8") as handle:
    handle.write("\n".join(lines))
unreal.log("[anim_root_report] wrote %d lines to %s" % (len(lines), OUT))
for line in lines:
    unreal.log("[anim_root_report] " + line)
