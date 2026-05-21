# P0 — 积分管理重设计 验收条件

## L1 - 文件路径
1. ✅ `templates/parent/coin_overview.html` — 积分总览页（重设计）
2. ✅ `routes/parent.py` — coin_overview 路由扩展

## L2 - 行为契约
3. ✅ 顶部显示：学生总积分余额（大数字，金色，带💰图标）
4. ✅ 积分余额按学生显示：`SELECT student_id, name, COALESCE(SUM(amount),0) FROM coin_transactions JOIN students ... GROUP BY student_id`
5. ✅ 3 个 Tab 切换：📋积分流水 / 🎁手动奖励 / ✅消费审批
6. ✅ 「积分流水」Tab：显示筛选表格（学生、日期范围），同现有 coin_records.html
7. ✅ 「手动奖励」Tab：奖励表单（选择学生 + 选择原因 + 输入金额 + 提交）
8. ✅ 奖励原因从 COIN_REWARDS 字典加载（models.py）
9. ✅ 提交手动奖励 → POST 到 /parent/coin-reward 路由，写入 coin_transactions
10. ✅ 奖励成功后刷新余额显示 + flash 成功消息
11. ✅ 「消费审批」Tab：内嵌 coin_approvals.html 内容（当前待审批列表）
12. ✅ Tab 切换使用 JavaScript（tab切换类名 active/inactive，无需页面刷新）

## L3 - 边界覆盖
13. ✅ 无积分流水记录时显示「暂无记录」空态
14. ✅ 待审批为 0 时审批 Tab badge 不显示
15. ✅ 手动奖励金额验证：必须是正整数且 ≤ 1000
16. ✅ 不选择学生时提交奖励 → 显示错误提示
17. ✅ 现有路由不受影响（/parent/coin-records, /parent/coin-approvals 仍可用）
