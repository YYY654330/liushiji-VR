# 葱花、香菜与薄脆 UE5 资产交付

2026-12-16，UE 5.8.4。从用户提供的 Ingredients.zip 中实际存在的 17 个 FBX 导入；未采用过时 README 或统计文件推断资产结构。

## 内容

- Scallion：1 Pile、1 Spread、4 Pieces。
- Coriander：1 Pile、1 Spread、4 Pieces。
- Baocui：1 Pile、1 Spread、3 Pieces。
- 每个 Pile 都包含来源 FBX 中的食材堆和容器，交付为一个完整 Static Mesh，保留钢材、食材、照片底层三个材质槽。
- 7 个共用 Material、7 张按 SHA-256 去重的 Texture2D；本次共 31 个 uasset。

模型路径为 `/Game/Art_Assets/03_Jianbing/Food/{Scallion,Coriander,Baocui}/{Pile,Spread,Pieces}`。
材质放在对应食材的 Materials，容器材质放在 Food/Common/Materials。
贴图放在 `/Game/Art_Assets/Textures/Ingredients/{Scallion,Coriander,Baocui,Common}`。
没有创建独立容器资产，没有添加蓝图、Nanite或复杂碰撞。

## 材质

同类食材 Pile 的立体部分、Spread 和 Pieces 共用一个材质；Pile 照片底层另用 Opaque 材质。
葱花为 Opaque、Metallic 0、Roughness 0.68；薄脆为 Opaque、Metallic 0、Roughness 0.72。
香菜立体叶片为双面 Masked，图集 RGB 接 Base Color、Alpha 接 Opacity Mask，阈值 0.5、Metallic 0、Roughness 0.72。
香菜照片底层保持 Opaque，保留源照片和原粗糙度 0.75。

容器使用原材质基础色 (0.58, 0.61, 0.63)、Metallic 1，并恢复 FBX 实际内嵌的 Steel_Roughness_1024 至 Common 贴图目录，以线性 Roughness 连接。旧清单中的 GN13 图片不是当前 FBX 的实际引用，未虚构或替换。
RGB 贴图使用 sRGB；钢材粗糙度关闭 sRGB 并使用 Masks 压缩。

## 比例、原点与 Spread

使用 FBX 标准单位转换为 UE 厘米，Import Uniform Scale=1，未修改 FBX，未重新摆放、缩放食材或更改 UV。
验收对照的是实际 FBX 顶点、UV、三角面和材质分区。

三个 Spread 的来源 FBX 属性均声明 SpreadDiameter_cm=42.75。所有实际顶点均位于以原点为中心、半径 21.375 cm 的设计圆内；设计圆包含空白区域，不要求食材铺满整圆。尤其薄脆只有两片，不能将其网格边界强行扩大至 42.75 cm。

## 来源授权

新增参数化食材来自交付包的制作成果。对于原配料盒和三张食材照片，用户于 2026-12-16 明确确认：“确认，配料盒及三张照片均允许这样使用和上传”，授权范围包含团队使用及当前 GitHub 仓库可见范围内的资产共享。记录为资产所有者的确认，未虚构第三方许可文件。

## 验证与协作

临时工程及正确 LiuShiJI.uproject 均须通过独立重启加载、顶点/UV/材质分区、Masked图连接、材质标量、Nanite关闭和依赖闭包验证后才提交。
香菜图集透明与不透明像素均存在，Opacity Mask 使用 Alpha 通道。
Git LFS 管理所有新增 uasset，上传后以独立缓存重新下载并验证 SHA-256。

沿用 feature/art-assets-111-20261215 与现有草稿 PR #8，不自动合入 main。本次提交说明为：Add scallion, coriander and baocui ingredient assets。
不提交整个 ZIP、预览图、过时统计或不存在的 Blender 源文件，不修改现有玩法系统或项目配置。
未进行 VR 头显或完整游戏运行验收。
