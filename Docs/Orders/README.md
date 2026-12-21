# 订单1、订单2：提交后消散换单

`/Game/Wu/AAA` 已绑定一号盘和二号盘。正确提交会结算、清盘并换单；错误提交保留原订单、剩余时间与餐品，玩家可以调整后再次按铃。

## 当前行为

- 开始游戏后，窗口上沿的两张纸条分别显示订单1、订单2；夹子与悬挂位置固定。
- 两张订单各自从豆浆、煎饼、包子、烧卖、黑米粥、皮蛋瘦肉粥和油条中抽取 1–2 份，共 29 种可装盘组合。煎饼、黑米粥、皮蛋瘦肉粥和油条每单各至多一份，豆浆、包子和烧卖可点两份。煎饼与油条都需要大格，因此不会出现在同一张订单上；两种粥共用圆圈，也不会同时出现。
- 每张订单保存固定位置、全局流水号和七种餐品的数量。纸条只显示实际点到的餐品。数量只在生成新单时随机。
- 独立随机允许出现相同结果；不会为了与另一张或上一张不同而强制重抽。
- 新纸条完全显现后从 `04:00` 开始倒计时。两张纸条各有简笔画闹钟和大号分秒数字，平时轻微缩放。最后 5 秒闹钟线条变红，连同数字快速摇晃。归零后显示 `00:00` 并随超时纸条烧毁。
- 正确交付后自动入账，旧纸条化为小金币。错误提交时提示原因，超时才播放旧纸条烧毁效果，结算金额为 0。当前 `AAA` 绑定了顾客生成器，新订单由下一位顾客触发。
- 正确提交时只清空对应餐盘。已上盘的油条连防油纸移除，可补货的包装和粥碗移除旧件；需要复用的杯、包装、碗会清空，误放的工具会移到旁边的台面。手里仍握着的物件由玩家控制。
- 正确提交后会短暂保留已交付回执，让顾客识别取餐结果。系统确认盘面为空后自动释放盘位并更新取餐完成数。
- 结算按份计价。单价为豆浆 3 元、煎饼 8 元、包子 4 元、烧卖 6 元、黑米粥 5 元、皮蛋瘦肉粥 7 元、油条 3 元。七种单价均可在订单管理器蓝图中独立调整。

例：订单 1 的流水号 #1 正确提交时清空一号盘，并等待下一张订单；错误提交仍保留 #1。订单 2 独立处理。

## 无头显测试

打开 `AAA`，点击播放，再点击游戏画面。视线对准物品，按住 `E` 拿起，把餐品移到目标餐盘再松开。柜台上有两只可接豆浆的杯和两份测试煎饼。键盘也可测试铃声与按铃交单。

| 按键 | 操作 |
| --- | --- |
| E | 走到出餐柜台前，对准餐盘旁的铃轻按，播放铃声并提交对应餐盘 |
| 3 | 读取一号盘，按订单1核验并提交 |
| 4 | 读取二号盘，按订单2核验并提交 |
| 5 | 检查一号盘是否已清空 |
| 6 | 检查二号盘是否已清空 |
| F10 | 调试模式下立即收摊并打开结算页 |

每杯豆浆需至少达到 80%，黑米粥和皮蛋瘦肉粥需盛满一碗。两种粥按碗自身的 `Full` 状态验单，与绿色满碗提示一致（名义容量 300 mL，299.99 mL 以上即为满碗，以容纳倒粥时的浮点误差）。包子和烧卖按包装里的个数验单。品种、数量或液位不符时提示失败原因，可调整餐品后重新按铃。新纸条完全显示后，即可继续准备下一单。

其它尚未启用 `bUsePhysicalServingTrays` 的联调关卡仍可使用原模拟键。`bDebugKeysEnabled` 控制这些模拟键。

## 头显按铃交单

`AAA` 的两个餐盘旁各有一只出餐铃。摆好餐品并松手后，用任一手柄靠近对应的铃（约 18 cm），按一下食指扳机。铃声表示提交已经触发，纸条、提示和结算结果表示验单结果。长按扳机只触发一次，松开后可再次按铃。

两个铃都使用 `BP_ServingBell`，通过各自的盘号调用 `SubmitServingTray1` 或 `SubmitServingTray2`。正确交付入账并清盘，错误交付可重试。

## 营业结束与结算

- `BP_OrderManager.BusinessDurationSeconds` 默认 900 秒（15 分钟），可在关卡订单管理器实例中调整。到时自动收摊，停止新单和收款。
- `SuccessfulDeliveries` 在正确交单当天立即增加；顾客取餐使用原有独立回执计数。实际超过订单截止时间计入 `TimedOutOrders`，收摊时仍活动且未到截止时间的订单计入 `UnfinishedOrders`。
- `WBP_DaySettlement` 显示三种单数、当日营业额及累计营业额。桌面使用鼠标点击，VR 使用原有手柄菜单交互。
- `BP_BusinessHistorySave` 保存累计营业额和最后入账的营业轮次 ID，默认存档槽为 `LSJ_BusinessHistory_v1`。再次打开结算页、重新进入同一轮次的保存流程均不会重复累加。保存失败时点击结算按钮重试。
- 重建结算资源时先在编辑器运行 `create_day_settlement_assets.py`，再运行 `author_day_settlement.py`。`test_day_settlement.py` 检查文档的 50+43=93 示例，`playtest_day_settlement.py` 在真实关卡检查错误交单、营业结束和可见结算页。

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

每张订单的数量字段采用 `Order{1或2}{餐品}Count`，餐品包括 `SoyMilk`、`Pancake`、`Bun`、`Shaomai`、`Congee`、`PreservedEggPorkPorridge` 和 `Youtiao`，类型均为 Integer64。

待取餐字段：`PendingPickupOrder1Id`、`PendingPickupOrder2Id` 保存已提交的旧流水号；`bOrder1PendingPickup`、`bOrder2PendingPickup` 表示该盘仍有待取餐品。它们独立于正在显示的新订单。

为兼容队友，原内部字段名保留：订单1使用 `OrderState`、`CurrentOrderId`、`AssignedTrayId`、`bRevenueRecorded`、`bTrayLocked`；订单2使用对应的Right前缀字段。玩家界面统一显示订单1、订单2。

动画参数：`TicketDissolveDuration`、`TicketGapDuration`、`TicketRevealDuration`。每张纸条都有独立阶段、开始时间和计时器：0空闲，1旧纸消散，2空档，3新纸显现。`bTicketAnimationsEnabled`关闭或没有世界纸条时，订单逻辑直接补单，便于隔离测试。

耐心时长由 `OrderPatienceSeconds` 控制，默认240秒（4 分钟）。`Order1Deadline` 和 `Order2Deadline` 分别保存截止时间。新单显现完成后开始计时，包含等待上一单清盘的时间。交付核验时也会检查截止时间，超时回执不能入账。

## 餐盘与顾客接口

`AAA` 的 `BP_OrderManager` 启用 `bUsePhysicalServingTrays`，在 `ServingTray1`、`ServingTray2` 中指定两个 `BP_ServingTray` 实例。交互入口为 `SubmitServingTray1()` 和 `SubmitServingTray2()`。扫描支持已吸附到餐盘的物件，未吸附的物件由 `BP_ServingTray.IsItemPlaced` 检查是否放稳。煎饼纸套、包子袋和烧卖盒按 `CurrentCount` 计数，两种粥按满碗数计数，豆浆按杯计数并校验液位，熟油条读取 `BP_YoutiaoServing.CurrentCount` 的实际根数。

提交入口在验单结束后调用 `ClearSubmittedTray`。正确交付保留短暂的取餐窗口，之后约每 0.25 秒检查一次盘面，管理器用已提交订单的流水号自动确认清盘。

混合菜品交付：

`TryDeliverMenuTray` 接收订单流水号、盘号、七种餐品数量、最低豆浆液位、溢出状态和握持状态。

- 流水号、盘号和数量均为 Integer64。盘号 1 对应订单 1，盘号 2 对应订单 2。
- 数量必须分别匹配纸条，盘位必须空闲，纸条不能正在更换。调用方还需先拒绝其他餐品。
- `MinSoyMilkFillRatio`为Double，传入所有豆浆杯的最低液位比例，需达到0.8。任一杯溢出或超过容量时，`bOverflow`必须为true。没有豆浆需求时跳过液位与溢出检查。
- 任一交付物尚未松手时，`bHeld=true`，拒绝交付。
- 成功时先保存待取餐的旧流水号、锁盘和入账，再启动消散换单。餐盘提交入口随后清理实物。
- 餐盘/顾客模块必须在交付成功时缓存这个已提交的旧OrderId，后续取餐不要直接读取已经更新的CurrentOrderId。

兼容旧接口：

`TryDeliverOrder(OrderId, TrayId, ProductId, ItemCount, FillRatio, bOverflow, bHeld)`

该接口保留豆浆、煎饼单品调用。旧的 `TryDeliverTrayContents` 和 `TryDeliverBreakfastTray` 保留原参数，分别适用于原有两种餐品和主线不含油条的六种餐品。七种餐品使用 `TryDeliverMenuTray`。

取餐：

`ConfirmPickup(OrderId, TrayId, bTrayCleared)`

这里OrderId必须为餐盘中已提交订单的旧流水号，与对应PendingPickupOrderId匹配。仅待取餐标记有效、盘号匹配、盘位已锁定、`bTrayCleared=true`时释放盘位、更新取餐计数。它不再要求当前显示订单处于Called，也不会更换纸条。重复回执、过时回执、把新纸条流水号当作旧餐品回执均无效。

动画中提前取餐也可释放盘位；消散完成后只生成一次新单。场景中存在原餐品时，新单提交被锁盘状态拦截。

## 验证与维护

- 订单蓝图编译0错误、0警告。
- `Scripts/Orders/test_breakfast_orders.py` 覆盖两张订单各 29 种组合，以及数量、液位、握持状态、油条结算和重复提交检查。
- `playtest_full_menu_delivery.py` 在 AAA 的真实双餐盘上逐一交付 58 种盘位与订单组合，检查实际放盘、识别、入账、自动清盘及防重复提交。另用 299.98 mL 和 299.995 mL 回归两种粥碗的错误交付、纠正及铃铛提交，确认实际取餐计时结束后自动解锁。测试所需的临时 Fixture 与油条测试演员仅在编辑器中布置，勿保存到正式关卡。
- 纸条按配置时长开始计时，当前为 `04:00`。按时出餐产生金币，超时触发燃烧。两种情况下，新纸条显现后均重新开始4分钟计时。
- 关卡实测完整动画阶段1→2→3→0；空档时旧Widget已清空且显示组件隐藏，新Widget与旧对象不同；另一张的流水号、数量和Widget保持不变。
- 两张纸条使用独立的倒计时和换单流程。已交付餐品仍用原流水号办理取餐。
- `Scripts/Orders/author_paper_orders.py`与`author_ticket_effects.py`生成普通蓝图；`test_submit_orders.py`运行隔离检查；旧`test_paper_orders.py`转到新版检查。
- `playtest_ticket_animation.py`、`playtest_simultaneous_tickets.py`在编辑器Python中检查PIE中的真实计时器与Widget生命周期；报告位于 `Saved/Tests/Orders`。
- `author_serving_trays.py` 生成餐盘检测蓝图，`setup_serving_trays.py` 在编辑器中设置 `AAA` 引用和测试餐品。重建订单蓝图时，在耐心系统脚本之后运行餐盘脚本。`playtest_serving_trays.py` 在编辑器中检查真实盘内物品、收款及清盘流程。
- `author_vr_trigger.py` 将左右手的 Enhanced Input 扳机采样与主线的 `BP_XRPawn.GetToolTriggerValue` 合并，保留 Oculus、PICO、Valve Index、Vive 和 Mixed Reality 的直接输入备用路径；夹子、勺子、备料盘和出餐铃铛继续按对应手读取。重建相关蓝图的扳机读取逻辑后可重新运行，建议在空关卡中编译。
- `create_order_clock_widgets.py` 在编辑器内排版闹钟。重建外观后运行 `author_order_clock.py`，再保存 `WBP_OrderTicket` 和 `BP_OrderManager`。`playtest_order_clock.py` 检查常态呼吸、最后 5 秒警示和超时换单重置。
- 普通运行只依赖已保存资源。建模、材质生成脚本用于维护，日常手工摆放无需重跑，运行脚本前停止播放。
- 修改前备份：`C:/Users/Y/.codex/tools/unreal-mcp/backups/submit-dissolve-20261212-220050`。
