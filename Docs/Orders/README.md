# 双订单订单与交付后自动收款

管理蓝图：`/Game/Liushiji/Orders/BP_OrderManager`
订单板：`/Game/Liushiji/Orders/WBP_TwoQueueOrders`
测试地图：`/Game/Liushiji/Orders/Maps/Y_OrderTest`

## 当前规则

- Play 后自动生成订单1、订单2各显示一单，订单1绑定 1 号盘，订单2绑定 2 号盘。
- 当前每单为豆浆 ×1，新单直接进入 Preparing，不再预先确认收款。
- 交付核验通过后自动收款、锁定该侧盘位，进入 Called（等待取餐）。
- 顾客取走且餐盘清空后，只完成并补充对应侧订单，另一侧不变。
- 两队共用递增订单编号 NextOrderId 和营业额 Revenue。
- ConfirmPayment 和数字 1、2 的手动接单/收款绑定已移除。
- AcceptOrder 现为自动营业初始化函数，BeginPlay 自动调用且只生效一次。
- AwaitingPayment 枚举值为兼容旧资源保留，新流程不使用。

示例：初始左 #1、右 #2；订单1交付后自动计费，仍等待取餐；订单1清盘后补 #3，订单2仍为 #2。

## 无头显测试

运行测试地图并点击游戏画面，使用上排数字键：

| 按键 | 测试操作 |
| --- | --- |
| 3 | 模拟订单1正确交付并自动收款 |
| 4 | 模拟订单2正确交付并自动收款 |
| 5 | 模拟订单1取餐清盘，自动补订单1下一单 |
| 6 | 模拟订单2取餐清盘，自动补订单2下一单 |
| 7 | 模拟订单1豆浆不足，检查拒绝提示 |

按键是开发测试入口，不会让实际杯子装满，也不代表顾客已完成寻路。bDebugKeysEnabled 控制测试按键，接真实交互后关闭。OrderPrice 默认 5，仅为测试售价。

## 队友对接

陈子安的餐盘/铃铛调用：
`TryDeliverOrder(OrderId, TrayId, ProductId, ItemCount, FillRatio, bOverflow, bHeld)`

- OrderId、TrayId、ItemCount：Integer64；盘号 1 为订单1，2 为订单2。
- ProductId：Name，豆浆统一为 SoyMilk。
- FillRatio：Double，使用 0–1，0.8–1.0 合格。
- bOverflow、bHeld：Boolean；溢出或尚未松手不可交付。
- 数据须反映敲铃时实际盘内物品，失败不入账。成功更新订单锁盘状态，实际杯子的抓取锁定由餐盘模块执行。

夏天的顾客到正确盘位取走餐品、且餐盘实际清空后调用：
`ConfirmPickup(OrderId, TrayId, bTrayCleared)`

仅当前 Called、订单号和盘号一致、餐盘仍锁定且 bTrayCleared=true 时有效。通过后完成并补充对应队伍。重复或迟到回执不会改变新单。

左侧字段：OrderState、CurrentOrderId、AssignedTrayId、bRevenueRecorded、bTrayLocked。
右侧字段：RightOrderState、RightOrderId、RightTrayId、bRightRevenueRecorded、bRightTrayLocked。

当前完成的是订单模块和双列订单板；顾客模型、寻路、真实杯子及餐盘检测仍需队友接入。

## 验证结果

- 蓝图编译：0 错误、0 警告。
- 27 项状态测试通过：两个订单栏独立补单、重复交付、未清盘、旧回执、错盘、错菜、数量、液位边界、溢出与未松手。
- 独立游戏启动确认自动生成左右两单，未发现蓝图运行时错误。
- 状态测试使用临时 Actor，不修改场景中的订单状态。

修改前备份：
`C:/Users/Y/.codex/tools/unreal-mcp/backups/dual-queues-20261211-203228/Orders`
