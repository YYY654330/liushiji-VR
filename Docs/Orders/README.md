# 订单1、订单2：提交后消散换单

主联调关卡：`/Game/Wu/L_Liushiji_WalkUp_Greybox`。本版按最新确认的规则：正确交付、自动收款后换单，无需等到取餐。

## 当前行为

- 开始游戏后，窗口上沿的两张纸条分别显示订单1、订单2；夹子与悬挂位置固定。
- 每张新订单分别独立抽取豆浆、煎饼数量，均为0–4，包含端点。0份也显示，允许两项都为0。
- 每张订单都有自己的四项数据：固定订单位置、全局流水号、豆浆数量、煎饼数量。数量只在生成新单时随机，不随显示刷新或失败交付改变。
- 独立随机允许出现相同结果；不会为了与另一张或上一张不同而强制重抽。
- 正确交付后自动入账一次，立即开始该张纸条的消散：约0.65秒从下往上碎散，同时散出纸屑；完全消失约0.12秒后创建新纸条，并在约0.25秒内显现。另一张订单不变。
- 新单会在原餐品取走之前出现。原餐盘保持锁定，纸条显示“制作中·待清盘”；玩家可以准备新单，盘位清空前不能再次向该盘提交。
- 取餐清盘只释放原盘位并更新取餐完成数，不再生成纸条，不重抽当前新单。
- 保留每单测试价 `OrderPrice=5`，没有新增正式菜品定价或按数量计价。

例：订单1提交流水号#1后，旧纸条消散并生成流水号#3；订单2仍为#2。此时1号盘等待取走#1的餐品。收到#1的清盘回执后释放1号盘，#3的纸条和数量保持不变。

## 无头显测试

打开店铺关卡，点击播放，再点击游戏画面，使用键盘上排数字：

| 按键 | 操作 |
| --- | --- |
| 3 | 模拟订单1正确交付并收款，观看订单1消散并自动出现新纸条 |
| 4 | 同上，测试订单2 |
| 5 | 模拟订单1原餐品取走、盘位清空；当前纸条保持不变 |
| 6 | 同上，测试订单2 |
| 7 | 模拟订单1豆浆数量错误，拒绝交付，不收款、不播放换单动画 |

先按3，等待约1秒观察新纸条，再按5释放盘位，之后可以再次按3。订单2使用4、6。两张可以同时提交、分别播放动画；重复按提交键不会多收费或多生成订单。

这些按键模拟订单事件，不会实际装满杯子、移除盘内食物或驱动顾客寻路。真实餐盘统计、物理锁盘和顾客取餐仍由对应模块对接。关闭 `bDebugKeysEnabled` 可停用测试键。

## 主要资源

所有资源位于 `/Game/Liushiji/Orders`：

| 资源 | 用途 |
| --- | --- |
| `BP_OrderManager` | 独立订单、待取餐回执、交付核验、收款及换单动画阶段 |
| `BP_OrderTicket` | 悬挂纸条、纸背、夹子与世界空间WidgetComponent |
| `WBP_OrderTicket` | 单张纸条的文字、锯齿纸边与状态 |
| `M_OrderTicketDissolve` | 逐段碎散及新纸条显现的材质遮罩 |
| `BP_OrderPaperParticles`、`M_OrderPaperParticles` | 160个实例化纸屑组成的短时粒子效果；自动清理，无碰撞 |
| `M_OrderPaper`、`M_OrderClip` | 纸背和夹子材质 |
| `WBP_TwoQueueOrders` | 独立订单测试地图的屏幕面板 |

纸屑采用实例化网格和材质动画实现，不依赖外部素材或运行时Python。

关卡只有一个订单管理器。其 `Ticket1Actor`、`Ticket2Actor` 分别绑定 `OrderTicket_1`、`OrderTicket_2`。BeginPlay通过 `ResolveTicketDisplays` 获取显示组件、纸背与各自材质。不要把实例化动态材质共享给另一张纸条。

数量字段：`Order1SoyMilkCount`、`Order1PancakeCount`、`Order2SoyMilkCount`、`Order2PancakeCount`，均为Integer64。

待取餐字段：`PendingPickupOrder1Id`、`PendingPickupOrder2Id` 保存已提交的旧流水号；`bOrder1PendingPickup`、`bOrder2PendingPickup` 表示该盘仍有待取餐品。它们独立于正在显示的新订单。

为兼容队友，原内部字段名保留：订单1使用 `OrderState`、`CurrentOrderId`、`AssignedTrayId`、`bRevenueRecorded`、`bTrayLocked`；订单2使用对应的Right前缀字段。玩家界面统一显示订单1、订单2。

动画参数：`TicketDissolveDuration`、`TicketGapDuration`、`TicketRevealDuration`。每张纸条都有独立阶段、开始时间和计时器：0空闲，1旧纸消散，2空档，3新纸显现。`bTicketAnimationsEnabled`关闭或没有世界纸条时，订单逻辑直接补单，便于隔离测试。

## 餐盘与顾客接口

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
- 291项隔离状态检查通过：全部0–4菜品数量组合、正确提交后立即补单、独立随机、重复交付、不清盘、错误回执、旧接口兼容、液位边界、动画中提前取餐等。
- 关卡实测完整动画阶段1→2→3→0；空档时旧Widget已清空且显示组件隐藏，新Widget与旧对象不同；另一张的流水号、数量和Widget保持不变。
- 两张同时提交实测通过，各自独立完成1→2→3→0，分别生成不同的新流水号；两份取餐回执仅清盘，未重抽纸条，结束后无残留纸屑Actor。
- 每个数量字段采样100次，覆盖0、1、2、3、4；随机数量不随取餐或刷新改变。
- `Scripts/Orders/author_paper_orders.py`与`author_ticket_effects.py`生成普通蓝图；`test_submit_orders.py`运行隔离检查；旧`test_paper_orders.py`转到新版检查。
- `playtest_ticket_animation.py`、`playtest_simultaneous_tickets.py`在编辑器Python中检查PIE中的真实计时器与Widget生命周期；报告位于 `Saved/Tests/Orders`。
- 普通运行只依赖已保存资源。建模、材质生成脚本用于维护，日常手工摆放无需重跑，运行脚本前停止播放。
- 修改前备份：`C:/Users/Y/.codex/tools/unreal-mcp/backups/submit-dissolve-20261212-220050`。
