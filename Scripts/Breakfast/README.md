# 留食记 · 早餐打包和上盘

在 `/Game/Wu/AAA` 中运行。包装、蒸点、粥和工具在 `/Game/Liushiji/Breakfast`。煎饼、包子、烧卖、豆浆、黑米粥、皮蛋瘦肉粥和油条可在上盘后按确认铃提交。

## 桌面操作

按住 `E` 抓取，使用鼠标、`WASD` 和 `R/F` 移动。松开 `E` 放手。使用夹子和锅铲时，左键负责操作食物。

1. 空手将模拟手靠近冰箱竖把手，按一下 `E` 打开，等门完全打开后取料。上层 6 根生油条（两排各 3 根），中层 10 个生包子、下层 10 个生烧卖（两排各 5 个）。再次抓把手关门，关到底时一次补满。放偏的原料会退回原位。
2. 两笼初始为空。抓笼盖提钮，移开超过 4 cm，移开后松手。拿蒸点夹，在冰箱里对准一件生料按住左键，移至已开盖的对应蒸笼上方松左键。大笼只收包子，小笼只收烧卖，每笼 6 个位置。合盖蒸 4 秒，提前开盖暂停，重新合盖续蒸。蒸笼上方的进度条会显示蒸制、暂停和蒸熟可取出的状态，取完熟食后隐藏。只蒸实际放入的生料，再次合盖不会增加数量。新补入一件生料会重新计满一批的蒸制时间，已熟的食物不受影响。开盖蒸汽有 3 秒冷却。
3. 蒸熟后开盖，拿蒸点夹按住左键夹取，移到包子牛皮纸袋或烧卖纸盒上方，边缘亮起时先松左键。包子每袋 1–4 个，烧卖每盒 1–6 个。一笼烧卖正好装满一盒。放错或超量会退回原处。
4. 要改数量，抓着夹子对准袋口或盒内，按住左键夹出一件，移到另一份同类包装或已开盖的同类蒸笼空位后松开。盘上包装被夹空时自动腾出位置。
5. 煎饼仍按原操作制作和铲起。把铲上的熟饼移到煎饼台旁带店标的防油纸上方，亮边后单击左键，每份一张。裸饼不能直接上盘。
6. 松开工具，按住 `E` 抓整份食品，移到餐盘对应空区上方约 3–8 cm 松手。包装成功上盘后原位自动补一个新包装。未放准会返回原位，盘上食物可以抓起换位。空包装不参与抓取。
7. 黑米粥用粥勺舀取，移至碗口上方约 10 cm，单击左键倒粥。移开停流，重新对准后再单击续倒。每勺 150 mL，盛满两勺后碗沿变绿。满碗与豆浆杯直接抓取上盘。

## 备料托盘

在冰箱和炸锅之间的小架上按住 `E` 拿起 `BP_PrepTray`。托盘由冰箱的 `PrepDock` 挂载，使用 `SM_DoughTray`。松手后连同剩余食材一起归架。生熟分盘，同一盘可以混装不同生料。包子、烧卖每个占 1 格，油条每根占 2 格，共 6 格。

- 在冰箱前用右键或 `Q` 开关门。门完全打开后，把托盘中心移到目标层高度，左键点取一份，按住连续取。关门补齐库存。
- 靠近蒸笼，右键或 `Q` 开合盖，开盖后左键一次卸下能放进该笼的所有对应生料。合盖蒸熟，开盖后用空盘左键收取。托盘装有生料时不会收取熟食。
- 从冰箱取出生油条后，把托盘移到炸锅右侧盖板上方，点左键卸料。盖板最多放 3 根，多出的留在托盘。用空托盘在空炸篮上方点左键，可将盖板上的面坯一起下锅。也可以用装有生油条的托盘直接向空炸篮投料。金黄后用托盘左键收取，或用夹子逐根取。焦条仍用夹子清理。
- 熟包子、烧卖在对应袋或盒上方左键单个装，长按连续装，满了就停。按原操作把包装移到出餐盘。熟油条在出餐盘空大格上方左键整份放下，按实际根数记录。

## 餐盘和包装数据

| 区域 | BP_ServingTray 组件 | 可放的食品 |
| --- | --- | --- |
| 大格 | ServingSlotLeft | 纸套煎饼、包子袋、烧卖盒、油条 |
| 圆圈 | ServingSlotRight | 豆浆、满碗黑米粥 |
| 小格 | ServingSlotSide | 包子袋、烧卖盒、豆浆 |

每格吸附一个实体。验单时，包装按 `CurrentCount` 累加实际个数。例如，两只包子共占一个位置，数量为 2。煎饼纸套的吸附标签为 `Food.WrappedPancake`，内容仍记作 `Food.Pancake`。豆浆和粥按杯与满碗计数。

| 子蓝图 | Kind | FoodType | MaxCount |
| --- | --- | --- | --- |
| BP_BunBag | 0 | Food.Bun | 4 |
| BP_ShaomaiBox | 1 | Food.Shaomai | 6 |
| BP_PancakeBag | 2 | Food.Pancake | 1 |

蓝图在 BeginPlay 配置各类包装的网格、材质和碰撞。AAA 使用一台煎饼机，纸套自动找场景中的第一台 `BP_PancakeGriddle`。其他地图若要使用，需要放置对应包装及底座，并检查旧餐盘实例的标签和位置覆盖。仅用餐盘旧标签会导致煎饼绕过打包步骤。

## 炸油条

炸锅右侧的盖板开局为空，由玩家从冰箱补料。在 `AAA` 中，先打开冰箱，再按住 `E` 拿起炸锅旁的长夹。用夹头对准冰箱上层的生油条，按住左键夹起，在盖板上方松开左键。盖板最多摆 3 根，放满后多出的面坯会回到原处。

把空夹或空备料托盘移到有红色把手的空炸篮上方，点一下左键，即可把盖板上的 1–3 根面坯一起下锅。也可以用夹子直接送一根入空炸篮。松开 `E` 会把夹子放回盖板。

面坯在锅内自动膨胀、浮起和上色，同一批共用火候。状态牌变绿并显示“金黄 · 可夹取”时，按住左键夹起中段，移到任一餐盘大格上方约 3–10 cm 松开左键。熟油条会带一张防油纸落盘，旁边可以放豆浆或配餐。无需沥油。最后一根取走后炸篮清空，可以开始下一锅。

面坯放偏时会回到原处。未熟不能夹起。熟油条没有放准或目标格已有其他食物时会回篮，重新进入金黄期。油条炸焦后提示牌变红，夹出后松开左键就能清掉焦条。

## 冰箱和模型

`Breakfast_IngredientFridge` 是场景中的交互冰箱，蓝图为 `BP_IngredientFridge`。柜身使用场景里的 `Fit_Cold`，移位时要一起移动。原静态门 `Fit_ColdDoor` 已隐藏，旧灰盒 `Back_Cold_Storage` 关闭了碰撞。新门的 `HandleDock` 使用 `BP_ColdHandle`。修改每笼蒸制时间可调 `BP_Steamer.SteamSeconds`。

六个网格直接引用 `/Game/Art_Assets/food` 下的生熟资产。食物逻辑点和显示网格分开，避免包子模型原点偏离影响夹取。蒸笼在 `Piece0–5` 下分别放置 `Raw0–5` 与 `Hot0–5`。夹子查看 `Carried → Morsel`，包装查看 `Item0–5 → Packed0–5`，炸锅查看 `Stick → RawStick / CookedStick`。原始资产保持不变。

工作区在 `BP_Fryer → BasketFrame → YoutiaoKitchen`。移动整台炸锅时会一起移动。资产在 `/Game/Liushiji/Breakfast/Youtiao`，按 AAA 内炸锅的 1.41 倍缩放校准。

| BP_YoutiaoStation 参数 | 默认秒数 | 作用 |
| --- | ---: | --- |
| CookSeconds | 5.8 | 从入锅到金黄 |
| GoldenSeconds | 6.5 | 金黄状态的保持时间 |
| CharSeconds | 3.0 | 逐渐变深至完全炸焦 |

`FryState` 为 0 等待、1 油炸、2 可夹取、3 炸焦。`BP_FryTongs` 在开局时由工作区生成，关卡里无需额外摆一把。`BP_YoutiaoServing` 记录 `FoodType = Food.Youtiao` 和 `CurrentCount = 1–3`。订单系统按实际根数计数，默认单价 3 元；正确或错误提交时均自动移除上盘的油条和防油纸。

在编辑器 Cmd 中执行以下命令可按默认时间参数测试两锅，包含夹取、错放、火候、占位保护、配豆浆和炸焦清理。测试时请让脚本控制桌面模拟手，豆浆通过 AddLiquid 预先加满。输出在 `Saved/BreakfastChecks/Youtiao`。

```text
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_youtiao.py"
```

## 锅铲与粥勺

`Griddle_Spreader2` 使用 `BP_PancakeSpatula`。显示网格在 `SpatulaVisual`，铲刃接触点为 `BladeTip`，蘸酱显示为 `SauceOnBlade`，起锅后的饼由 `CarriedPancake` 托住。摊浆、蘸酱、刷酱和起锅都使用铲刃位置。

`Breakfast_Ladle` 使用 `BP_CongeeLadle`。显示网格在 `LadleVisual`，舀粥判定读取 `BowlMouth`，选碗、倾倒中途对准检查和液柱起点读取 `PourLip`。移动时让勺口接近粥面，倒粥时将勺边对准碗中心。煎饼用的面浆勺仍由 `BP_BatterLadle` 管理。

两件工具的根组件 `StaticMesh` 使用隐藏的简单碰撞网格，分别为 `SM_SpatulaGrip` 和 `SM_CongeeLadleGrip`。调整外观时选择对应的显示组件。改尺寸后需同步核对 `GrabComponent`、工具接触点及碰撞范围。

## 编辑器复测

打开 AAA，退出运行模式，在编辑器底部 Cmd 中选择执行一行，等待 PIE 自动结束后再测下一项。项目迁移后请替换路径。

```text
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_prep_tray.py"
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_prep_tray.py" mixed
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_breakfast.py" tools
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_breakfast.py" stock
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_breakfast.py" buns
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_breakfast.py" box
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_breakfast.py" combo
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_breakfast.py" cycles
```

- `verify_prep_tray.py` 检查整盘取放、两笼各六份、三根同炸及出餐。参数 `mixed` 检查混装、部分转移、夹子交接和生熟隔离。结果在 `Saved/BreakfastChecks/PrepTray`。
- `tools` 检查两件工具的网格、接触点、E 键抓放、煎饼制作与包装、粥勺取粥、偏移停流、续倒和两碗粥上盘。
- `stock` 检查开关门、关门补货、错笼退回、合盖不增量、提前开盖暂停、两类生熟网格、夹取、包装和上盘。
- `buns` 检查错放、装满、退回、E 键整袋抓取、两只包子加豆浆、换位。
- `box` 检查满盒、分盒、已占落点保护、三个烧卖加黑米粥、夹空腾位。
- `combo` 从倒浆开始制作并包装煎饼，再放一袋两个包子和一杯豆浆。省略参数时执行这一组。
- `cycles` 复测五轮蒸笼取放和五碗粥。

脚本使用 PIE 模拟手、抓取组件、左键和程序化移动，通过杯子的 AddLiquid 设置豆浆量，不检查豆浆机出液。测试期间请勿手动操作。结果和截图写入 `Saved/BreakfastChecks`，对应场景的 txt 文件末行应为 `FINISHED`。后台帧率低时脚本会降低测试世界的时间倍率。

