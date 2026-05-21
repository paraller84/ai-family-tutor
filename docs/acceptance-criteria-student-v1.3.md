# 学生端 v1.3 原子验收条件

## L1-文件路径

| # | 条件 | 验证方式 |
|:-:|:----|:---------|
| 1.1 | routes/student.py 包含 /student/chinese 路由 | grep -n '@student_bp.route.*chinese' |
| 1.2 | routes/student.py 包含 /student/daily-practice 路由 | grep -n 'daily-practice' |
| 1.3 | routes/student.py 包含 /student/course-practice 路由 | grep -n 'course-practice' |
| 1.4 | routes/student.py 包含 /student/unit-practice 路由 | grep -n 'unit-practice' |
| 1.5 | routes/student.py 包含 /student/calendar 路由 | grep -n 'calendar' |
| 1.6 | routes/student.py 包含 /student/photo-correction 路由 | grep -n 'photo-correction' |
| 1.7 | templates/student/chinese.html 存在 | ls templates/student/chinese.html |
| 1.8 | templates/student/daily_practice.html 存在 | ls templates/student/daily_practice.html |
| 1.9 | templates/student/course_practice.html 存在 | ls templates/student/course_practice.html |
| 1.10 | templates/student/unit_practice.html 存在 | ls templates/student/unit_practice.html |
| 1.11 | templates/student/learning_calendar.html 存在 | ls templates/student/learning_calendar.html |
| 1.12 | templates/student/photo_correction.html 存在 | ls templates/student/photo_correction.html |

## L2-行为契约

| # | 条件 | 验证方式 |
|:-:|:----|:---------|
| 2.1 | GET /student/home 返回 200，内容含打卡日历月视图 | test_client GET → 检查 'calendar' / '月' 关键词 |
| 2.2 | GET /student/chinese 返回 200，含4卡片入口 | test_client GET → 检查 '每日练习'/'课程练习'/'单元练习'/'错题本' |
| 2.3 | GET /student/daily-practice 返回 200 | test_client GET → 200 |
| 2.4 | GET /student/course-practice 返回 200 | test_client GET → 200 |
| 2.5 | GET /student/unit-practice 返回 200 | test_client GET → 200 |
| 2.6 | GET /student/calendar 返回 200，含月视图 | test_client GET → 检查 'calendar' / 日期数字 |
| 2.7 | GET /student/photo-correction 返回 200，含学科选择 | test_client GET → 检查 '拍试卷'/'选学科' |
| 2.8 | 首页含拍照批改入口 📸 | 检查 home.html 含 '拍试卷' 或 '改错题' |
| 2.9 | 首页含学习日历入口 📅 | 检查 home.html 含 '学习日历' 或 '📅' |
| 2.10 | 首页含月日历12/16天统计 | 检查 home.html 含 '12/16' 或月度统计 |
| 2.11 | 首页无错题本入口（错题本在学科页内） | 检查 home.html 不含 '错题本' 链接 |
| 2.12 | schedule_practice.html 手写格改为120px | 检查 grid 或 cell 尺寸为 120px |

## L3-边界覆盖

| # | 条件 | 验证方式 |
|:-:|:----|:---------|
| 3.1 | 无练习计划时首页日历正常渲染（显示全灰） | 无数据学生 → GET /home → 200 |
| 3.2 | 拍照批改页未选学科时禁用上传按钮 | 检查 JS 逻辑或 disabled 属性 |
