# 订单1、订单2：提交后消散换单

`/Game/Wu/AAA` 已绑定一号盘和二号盘。正确交付后自动收款并换单，新单使用该盘前需要清空原餐品。

## 当前行为

- 开始游戏后，窗口上沿的两张纸条分别显示订单1、订单2；夹子与悬挂位置固定。
- 订单1、订单2各自等概率抽取以下任一组合（豆浆份数，煎饼份数）：(0,1)、(0,2)、(1,0)、(1,1)、(2,0)。每种菜品可为0–2份，每单合计1–2份。
- 每张订单都有自己的四项数据：固定订单位置、全局流水号、豆浆数量、煎饼数量。数量只在生成新单时随机，不随显示刷新或失败交付改变。
- 独立随机允许出现相同结果；不会为了与另一张或上一张不同而强制重抽。
- 新纸条完全显现后从 `01:00` 开始倒计时。两张纸条各有简笔画闹钟和大号分秒数字，平时轻微缩放。最后 5 秒闹钟线条变红，连同数字快速摇晃。归零后显示 `00:00` 并随超时纸条烧毁。
- 正确交付后自动入账，旧纸条化为小金币，再显现新纸条。倒计时归零时，超时订单取消，旧纸条从下往上烧毁，随后补单。超时结算金额为0。
- 新单会在原餐品取走之前出现。原餐盘保持锁定，纸条显示“制作中·待清盘”；玩家可以准备新单，盘位清空前不能再次向该盘提交。
- 取餐清盘只释放原盘位并更新取餐完成数，不再生成纸条，不重抽当前新单。
- 保留每单测试价 `OrderPrice=5`，没有新增正式菜品定价或按数量计价。

例：订单1提交流水号#1后，旧纸条消散并生成流水号#3；订单2仍为#2。此时1号盘等待取走#1的餐品。收到#1的清盘回执后释放1号盘，#3的纸条和数量保持不变。

## 无头显测试

打开 `AAA`，点击播放，再点击游戏画面。视线对准物品，按住 `E` 拿起，把餐品移到目标餐盘再松开。柜台上有两只可接豆浆的杯和两份测试煎饼。使用键盘上排数字提交。

| 按键 | 操作 |
| --- | --- |
| 3 | 读取一号盘，按订单1核验并提交 |
| 4 | 读取二号盘，按订单2核验并提交 |
| 5 | 检查一号盘是否已清空 |
| 6 | 检查二号盘是否已清空 |

每杯豆浆需至少达到 80%。数量、品种或液位不符时会给出提示。正确交付后，移走该盘的旧餐品，盘位会自动释放。新纸条完全显示后，放入新订单的餐品，再按原来的提交键。放着任一单等到倒计时归零可查看烧毁与补单。

其它尚未启用 `bUsePhysicalServingTrays` 的联调关卡仍可使用原模拟键。`bDebugKeysEnabled` 控制这些模拟键。

## 主要资源

所有资源位于 `/Game/Liushiji/Orders`：

| 资源 | 用途 |
| --- | --- |
| `BP_OrderManager` | 订单倒计时、待取餐回执、交付核验、收款与换单 |
| `BP_OrderTicket` | 悬挂纸条、纸背、夹子与世界空间WidgetComponent |
| `WBP_OrderTicket` | 单张纸条的文字、锯齿纸边与状态 |
| `M_OrderTicketDissolve` | 金币消散、烧焦边缘及新纸条显现 |
| `BP_OrderCoins`、`M_OrderCoins` | 正确交付时的金币 |
| `BP_OrderFlames`、`M_OrderFlames` | 超时纸条燃烧特效 |
| `M_OrderPaper`、`M_OrderClip` | 纸背和夹子材质 |
| `WBP_TwoQueueOrders` | 独立订单测试地图的屏幕面板 |

金币和火焰采用实例化网格与材质动画，效果结束后自动清理。

关卡只有一个订单管理器。其 `Ticket1Actor`、`Ticket2Actor` 分别绑定 `OrderTicket_1`、`OrderTicket_2`。BeginPlay通过 `ResolveTicketDisplays` 获取显示组件、纸背与各自材质。不要把实例化动态材质共享给另一张纸条。

数量字段：`Order1SoyMilkCount`、`Order1PancakeCount`、`Order2SoyMilkCount`、`Order2PancakeCount`，均为Integer64。

待取餐字段：`PendingPickupOrder1Id`、`PendingPickupOrder2Id` 保存已提交的旧流水号；`bOrder1PendingPickup`、`bOrder2PendingPickup` 表示该盘仍有待取餐品。它们独立于正在显示的新订单。

为兼容队友，原内部字段名保留：订单1使用 `OrderState`、`CurrentOrderId`、`AssignedTrayId`、`bRevenueRecorded`、`bTrayLocked`；订单2使用对应的Right前缀字段。玩家界面统一显示订单1、订单2。

动画参数：`TicketDissolveDuration`、`TicketGapDuration`、`TicketRevealDuration`。每张纸条都有独立阶段、开始时间和计时器：0空闲，1旧纸消散，2空档，3新纸显现。`bTicketAnimationsEnabled`关闭或没有世界纸条时，订单逻辑直接补单，便于隔离测试。

耐心时长由 `OrderPatienceSeconds` 控制，默认60秒。`Order1Deadline` 和 `Order2Deadline` 分别保存截止时间。新单显现完成后开始计时，包含等待上一单清盘的时间。交付核验时也会检查截止时间，超时回执不能入账。

## 餐盘与顾客接口

`AAA` 的 `BP_OrderManager` 启用 `bUsePhysicalServingTrays`，在 `ServingTray1`、`ServingTray2` 中指定两个 `BP_ServingTray` 实例。交互入口为 `SubmitServingTray1()` 和 `SubmitServingTray2()`。提交时扫描餐盘范围内可抓取、可摆盘或参与物理模拟的物体，复用 `BP_ServingTray.IsItemPlaced` 检查放稳状态。豆浆以 `BP_GrabbableCup` 的实际液位计数，煎饼以 `BP_TrayPlaceable.FoodType = Food.Pancake` 计数。现有豆浆机在杯满时停止灌装。

待取餐的盘每隔约 0.25 秒检查一次。移走盘内物体后，管理器会用已提交订单的流水号确认清盘。`AAA` 的测试可手动取走餐品。

混合菜品交付：

`TryDeliverTrayContents(OrderId, TrayId, SoyMilkCount, PancakeCount, MinSoyMilkFillRatio, bOverflow, bHeld)`

- 前四项为Integer64；盘号1对应订单1，2对应订单2；OrderId为准备交付的当前流水号。
- 数量必须分别匹配纸条，盘位必须空闲，纸条不能正在更换。调用方还需先拒绝其他餐品。
- `MinSoyMilkFillRatio`为Double，传入所有豆浆杯的最低液位比例，需达到0.8。任一杯溢出或超过容量时，`bOverflow`必须为true。没有豆浆需求时跳过液位与溢出检查。
- 任一交付物尚未松手时，`bHeld=true`，拒绝交付。
- 成功时先保存待取餐的旧流水号、锁盘、入账，再启动消散换单。动画结束后显示新流水号，而盘中仍是旧订单的餐品。
- 餐盘/顾客模块必须在交付成功时缓存这个已提交的旧OrderId，后续取餐不要直接读取已经更新的CurrentOrderId。

兼容旧接口：

`TryDeliverOrder(OrderId, TrayId, ProductId, ItemCount, FillRatio, bOverflow, bHeld)`

该接口表示整盘只有一种餐品，另一种数量按0处理。支持 `SoyMilk`/`Food.SoyMilk`、`Pancake`/`Food.Pancake`；混合订单使用新接口。

取餐：

`ConfirmPickup(OrderId, TrayId, bTrayCleared)`

这里OrderId必须为餐盘中已提交订单的旧流水号，与对应PendingPickupOrderId匹配。仅待取餐标记有效、盘号匹配、盘位已锁定、`bTrayCleared=true`时释放盘位、更新取餐计数。它不再要求当前显示订单处于Called，也不会更换纸条。重复回执、过时回执、把新纸条流水号当作旧餐品回执均无效。

动画中提前取餐也可释放盘位；消散完成后只生成一次新单。场景中存在原餐品时，新单提交被锁盘状态拦截。

## 验证与维护

- 订单蓝图编译0错误、0警告。
- 261项蓝图检查通过，覆盖五种合法组合、独立随机、逾期交付拒绝、测试键连续交付、真实交付锁盘和液位边界。
- 在 `AAA` 实测纸条从 `01:00` 开始计时，按时出餐产生金币，另一张到60秒触发燃烧。两种情况下，新纸条显现后均重新开始60秒计时。
- 关卡实测完整动画阶段1→2→3→0；空档时旧Widget已清空且显示组件隐藏，新Widget与旧对象不同；另一张的流水号、数量和Widget保持不变。
- 两张纸条使用独立的倒计时和换单流程。已交付餐品仍用原流水号办理取餐。
- 订单1、订单2各采样100次，均覆盖全部五种组合，每单合计1–2份。
- `Scripts/Orders/author_paper_orders.py`与`author_ticket_effects.py`生成普通蓝图；`test_submit_orders.py`运行隔离检查；旧`test_paper_orders.py`转到新版检查。
- `playtest_ticket_animation.py`、`playtest_simultaneous_tickets.py`在编辑器Python中检查PIE中的真实计时器与Widget生命周期；报告位于 `Saved/Tests/Orders`。
- `author_serving_trays.py` 生成餐盘检测蓝图，`setup_serving_trays.py` 在编辑器中设置 `AAA` 引用和测试餐品。重建订单蓝图时，在耐心系统脚本之后运行餐盘脚本。`playtest_serving_trays.py` 在编辑器中检查真实盘内物品、收款及清盘流程。
- `create_order_clock_widgets.py` 在编辑器内排版闹钟。重建外观后运行 `author_order_clock.py`，再保存 `WBP_OrderTicket` 和 `BP_OrderManager`。`playtest_order_clock.py` 检查常态呼吸、最后 5 秒警示和超时换单重置。
- 普通运行只依赖已保存资源。建模、材质生成脚本用于维护，日常手工摆放无需重跑，运行脚本前停止播放。
- 修改前备份：`C:/Users/Y/.codex/tools/unreal-mcp/backups/submit-dissolve-20261212-220050`。
