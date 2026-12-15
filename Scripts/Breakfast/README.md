# 留食记 · 早餐打包和上盘

在 `/Game/Wu/AAA` 中运行。包装、蒸点、粥和工具在 `/Game/Liushiji/Breakfast`。本次做到实物上盘，不提交订单。

## 桌面操作

按住 `E` 抓取，使用鼠标、`WASD` 和 `R/F` 移动。松开 `E` 放手。使用夹子和锅铲时，左键负责操作食物。

1. 抓笼盖提钮，抬高超过 6 cm，移开后松手。大笼有五个包子，小笼有五个烧卖。把盖子放回笼口补货，开盖蒸汽有 3 秒冷却。
2. 抓夹子，将夹头对准食物，按住左键。移到包子牛皮纸袋或烧卖纸盒上方，边缘亮起时先松左键。包子每袋 1–4 个，烧卖每盒 1–6 个。要装满一盒烧卖，夹完第一笼后合盖补货。放错或超量会退回原处。
3. 要改数量，抓着夹子对准袋口或盒内，按住左键夹出一件，移到另一份同类包装或已开盖的同类蒸笼空位后松开。盘上包装被夹空时自动腾出位置。
4. 煎饼仍按原操作制作和铲起。把铲上的熟饼移到煎饼台旁带店标的防油纸上方，亮边后单击左键，每份一张。裸饼不能直接上盘。
5. 松开工具，按住 `E` 抓整份食品，移到餐盘对应空区上方约 3–8 cm 松手。包装成功上盘后原位自动补一个新包装。未放准会返回原位，盘上食物可以抓起换位。空包装不参与抓取。
6. 黑米粥用粥勺舀取，移至碗口上方约 10 cm，单击左键倒粥。移开停流，重新对准后再单击续倒。每勺 150 mL，盛满两勺后碗沿变绿。满碗与豆浆杯直接抓取上盘。

## 餐盘和包装数据

| 区域 | BP_ServingTray 组件 | 可放的食品 |
| --- | --- | --- |
| 大格 | ServingSlotLeft | 纸套煎饼、包子袋、烧卖盒 |
| 圆圈 | ServingSlotRight | 豆浆、满碗黑米粥 |
| 小格 | ServingSlotSide | 包子袋、烧卖盒、豆浆 |

每格吸附一个实体。后续对接订单时，在餐盘各个 `ServingSlot` 下读取包装根组件的 Owner。对 `BP_FoodContainer` 读取 `FoodType` 和 `CurrentCount`，按种类累加实际个数。例如，两只包子共占一个位置，数量为 2。煎饼纸套的吸附标签为 `Food.WrappedPancake`，内容仍记作 `Food.Pancake`。豆浆和粥仍按原有各自的蓝图处理。此处仅提供数据，不改变现有订单判定。

| 子蓝图 | Kind | FoodType | MaxCount |
| --- | --- | --- | --- |
| BP_BunBag | 0 | Food.Bun | 4 |
| BP_ShaomaiBox | 1 | Food.Shaomai | 6 |
| BP_PancakeBag | 2 | Food.Pancake | 1 |

蓝图在 BeginPlay 配置各类包装的网格、材质和碰撞。AAA 使用一台煎饼机，纸套自动找场景中的第一台 `BP_PancakeGriddle`。其他地图若要使用，需要放置对应包装及底座，并检查旧餐盘实例的标签和位置覆盖。仅用餐盘旧标签会导致煎饼绕过打包步骤。

## 编辑器复测

打开 AAA，退出运行模式，在编辑器底部 Cmd 中选择执行一行，等待 PIE 自动结束后再测下一项。项目迁移后请替换路径。

```text
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_breakfast.py" buns
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_breakfast.py" box
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_breakfast.py" combo
py "F:/Unreal Projects/LiuShiJI/Scripts/Breakfast/verify_breakfast.py" cycles
```

- `buns` 检查错放、装满、退回、E 键整袋抓取、两只包子加豆浆、换位。
- `box` 检查满盒、分盒、已占落点保护、三个烧卖加黑米粥、夹空腾位。
- `combo` 从倒浆开始制作并包装煎饼，再放一袋两个包子和一杯豆浆。省略参数时执行这一组。
- `cycles` 复测五轮蒸笼取放和五碗粥。

脚本使用 PIE 模拟手、抓取组件、左键和程序化移动，通过杯子的 AddLiquid 设置豆浆量，不检查豆浆机出液。测试期间请勿手动操作。结果和截图写入 `Saved/BreakfastChecks`，对应场景的 txt 文件末行应为 `FINISHED`。后台帧率低时脚本会降低测试世界的时间倍率。

