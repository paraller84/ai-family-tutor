# P0 — 家长仪表盘增强 验收条件

## L1 - 文件路径
1. ✅ `templates/parent/dashboard.html` — 仪表盘模板
2. ✅ `routes/parent.py` — dashboard 路由

## L2 - 行为契约
3. ✅ 顶部栏显示：积分总余额（大数字，金色）+ 待审批数（红色badge）
4. ✅ 积分总余额 = `SELECT COALESCE(SUM(amount), 0) FROM coin_transactions`
5. ✅ 积分栏点击 → 跳转 `url_for('parent.coin_overview')`
6. ✅ 学习日历区域：42格网格（7列×6行），显示当月日期
7. ✅ 日历格子标识：有练习的日期用绿色圆点标记
8. ✅ 日历数据来源：`practice_schedule` 表按 schedule_date 统计
9. ✅ 科目图标保持 6 入口（学生管理/学习报告/积分管理/语文/数学/英语）
10. ✅ 语文入口点击 → showSubjectPicker 弹窗选学生（现行为式保持不变）
11. ✅ 学生选择弹窗现有功能不受影响

## L3 - 边界覆盖
12. ✅ 无积分记录时显示 0（非空白/NaN）
13. ✅ 当月无练习日程时日历正常显示（无绿色圆点）
14. ✅ 无学生时科目入口显示适当提示
15. ✅ 现有 3 个统计卡片（孩子数/今日练习/今日消费/待审批）保持
