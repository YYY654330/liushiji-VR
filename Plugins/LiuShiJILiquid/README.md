# 豆浆液体插件（Windows 编辑器）

项目随仓库提供 UE 5.8.4 Windows x64 编辑器模块，BuildId 为 `55116800`。使用相同引擎构建的成员拉取后可以直接打开 `LiuShiJI.uproject`，无需安装 Visual Studio 或手动编译插件。引擎安装盘符和项目路径可以不同。

如果提示 `LiuShiJILiquid` 模块缺失或引擎版本不匹配，请先确认本地 UE 版本及 BuildId。BuildId 在本地引擎目录下的 `Engine/Binaries/Win64/UnrealEditor.modules` 中。

不同引擎构建如需本机重新编译，请安装 Visual Studio 2022 的「使用 C++ 的游戏开发」工作负载及适用的 Windows SDK，关闭 UE，在项目根目录的 PowerShell 运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Plugins\LiuShiJILiquid\Build-Win64Editor.ps1
```

脚本会尝试发现 UE 5.8 的安装位置。如使用自定义安装目录，可追加 `-EngineRoot 'D:\Epic Games\UE_5.8'`，填入实际路径。默认在系统临时目录构建；若用户名或临时目录包含非 ASCII 字符导致编译失败，可追加 `-WorkRoot 'D:\UEPluginBuild'`，指定一个可写的纯英文路径。

插件源码更新后，使用团队约定的 UE 构建执行上述脚本并追加 `-Force`，同时提交 `Binaries/Win64` 下的 DLL 与 `UnrealEditor.modules`。其他构建产生的本地二进制文件请勿提交至团队分支。Windows 编辑器模块不包含其他平台的打包产物。
